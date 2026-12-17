# Apache Kafka Protocol, RecordBatch v2, Storage, Compaction, Tiered Storage, Network, Quotas & Security Inventory (`3.9.2` vs `trunk` vs Book 2nd Ed.)

## 1. Wire Protocol, Framing & Codegen (`clients/.../message/`, `clients/.../protocol/`, `generator/`)
- **Framing & Backpressure (`NetworkReceive.java`, `SimpleMemoryPool.java`):** 4-byte BE `INT32` size prefix `N` + `N` bytes (`Header` + `Body`). `memoryPool.tryAllocate` (`queued.max.request.bytes`) mutes `OP_READ` if `null`.
- **`MessageGenerator` JSON DSL:** Generates `*Data.java` POJOs, `ImplicitLinkedHashMultiCollection` (`"mapKey": true`), `"ignorable": false` (`UnsupportedVersionException`), `"zeroCopy": true` (`ByteBuffer` / `Records`), and DoS bounds (`MAX_TAGGED_FIELD_COUNT`, `MAX_PREALLOCATED_ARRAY_CAPACITY`).
- **Two-Pass Zero-Copy Serialization (`SendBuilder.java`, `ObjectSerializationCache.java`):** Pass 1 (`addSize`) computes `totalSize` & `sizeExcludingZeroCopy` caching UTF-8/tag lengths; Pass 2 (`write`) slices around `"zeroCopy": true` `MemoryRecords` / `FileRecords` (`MultiRecordsSend`) with zero payload copies.
- **Headers & `ApiVersions` Negotiation (`RequestHeader.json`, `ResponseHeader.json`, `ApiVersionsRequest.json`):**
  - `RequestHeader`: `v1` (`ApiKey`, `ApiVersion`, `CorrelationId`, 2-byte `INT16`-prefixed `ClientId`); `v2` (`flexibleVersions: "2+"`) adds `TAG_BUFFER` **while keeping `ClientId` non-flexible (`"flexibleVersions": "none"`)** so pre-negotiation brokers can parse `ApiVersions`; `v3` (`trunk`, KIP-1313) adds tag `0` `ClientInstanceId` UUID.
  - `ApiVersionsResponse` **always uses `ResponseHeader v0`** (no `TAG_BUFFER`) even in flexible `v3+`, falls back to `v0` with `UNSUPPORTED_VERSION` (`35`) for 1-RTT client downgrade (KIP-511), carries KIP-584 feature flags, and in `trunk` (`4.x`) spoofs `Produce` `minVersion=0` on broker listeners (`KAFKA-18659` `librdkafka` workaround) while actually rejecting `Produce v0–v2` (`validVersions: "3-14"`).
- **Three Distinct Varint Encodings (Critical False-Friend Axis):**
  1. KIP-482 `COMPACT_STRING`/`BYTES`/`ARRAY`/`RECORDS`: **Unsigned LEB128 `N + 1`** (`0` = `null`, `1` = empty `0`, `k` = `k - 1`).
  2. KIP-482 `TAGGED_FIELDS` count: **Unsigned LEB128 `N`** (`0` = 0 tags, NOT `N+1`), followed by ascending `[tag, size, bytes]`.
  3. `DefaultRecord` inner fields: **Signed Zig-Zag LEB128** (`-1` (`0x01`) = `null`, `0` (`0x00`) = empty, supports negative `TimestampDelta`).

## 2. `DefaultRecordBatch` (`magic=2`) & Compression (`clients/.../record/internal/`)
- **61-Byte Batch Header (`RECORD_BATCH_OVERHEAD = 61`):**
  - `[0..7] BaseOffset`, `[8..11] Length`, `[12..15] PartitionLeaderEpoch`, `[16] Magic=2`, `[17..20] CRC32C` (**covers `[21..end)` ONLY** — excludes `BaseOffset`, `Length`, `PartitionLeaderEpoch`, `Magic` so brokers assign offsets & epochs in-place without recomputing CRC!).
  - `[21..22] Attributes`: bits `0–2` codec (`NONE/GZIP/SNAPPY/LZ4/ZSTD`), bit `3` `TimestampType`, bit `4` `isTransactional`, bit `5` `isControlBatch` (`0=ABORT, 1=COMMIT, 2=LEADER_CHANGE, 3=SNAPSHOT_HEADER, 4=SNAPSHOT_FOOTER, 5=KRAFT_VERSION, 6=KRAFT_VOTERS`), **bit `6` (`0x40`) `DeleteHorizonFlag` (KIP-878)**.
  - `[23..26] LastOffsetDelta` (preserved across compaction for idempotent sequence continuity), `[27..34] BaseTimestamp` (or `deleteHorizonMs` when bit 6=1), `[35..42] MaxTimestamp`, `[43..50] ProducerId`, `[51..52] ProducerEpoch`, `[53..56] BaseSequence`, `[57..60] RecordsCount`.
- **`LogValidator` Streaming Validation:** When `sourceCompression == targetCompression`, uses `skipKeyValueIterator` (`PartialDefaultRecord`) to validate inner offsets/timestamps without allocating heap `ByteBuffer`s for values; `4.x` completely deletes legacy v0/v1 message down-conversion (`KIP-896`).

## 3. Storage Engine, Compaction & Tiered Storage (`storage/` in `trunk`, migrated from Scala `core` in `3.9.2`)
- **`UnifiedLog` + `LocalLog` + `LogSegment`:**
  - `UnifiedLog` tracks `logStartOffset`, `localLogStartOffset`, `highWatermarkMetadata`, `firstUnstableOffsetMetadata` (`LSO`), `highestOffsetInRemoteStorage`, `LeaderEpochFileCache`, `ProducerStateManager`.
  - `LogSegment.shouldRoll`: (1) `segment.bytes` (1 GiB), (2) `segment.ms` - jitter, (3) `OffsetIndex.isFull()` (10 MiB), (4) `TimeIndex.isFull()` (reserves 1 slot for roll), (5) `maxOffset - baseOffset > Integer.MAX_VALUE`. Trims `.index`/`.timeindex` on roll.
  - `.index` (`8B`), `.timeindex` (`12B`, strictly monotonic `maxTimestampSoFar`, `LazyIndex` deferred `mmap` + warm-tail 8192B binary search) vs `.txnindex` (`TransactionIndex` — unmapped lazy `FileChannel`, absent unless aborted txns exist!).
  - Crash recovery (`LogLoader`): `.clean_shutdown` marker + `recovery-point-offset-checkpoint` + `{offset}.snapshot` producer state files.
- **Log Compaction (`LogCleaner`, `LogCleanerManager`, `Cleaner`, `SkimpyOffsetMap`):**
  - `LogCleanerManager` (lock-synchronized state machine, NOT a thread!) picks highest `dirtyBytes / totalBytes` (`>= min.cleanable.dirty.ratio=0.5`), bounded below `min(activeSegment.baseOffset, LSO, minCompactionLag)`.
  - `SkimpyOffsetMap`: flat `ByteBuffer` open-addressed hash table (`24B/entry` = `16B MD5(key)` + `8B latestOffset`, 0.9 load factor); **partially maps** large dirty segments at `RecordBatch` boundaries (KIP-207).
  - `Cleaner.doClean` cleans **`[0, endOffset)` (BOTH clean and mapped dirty segments!)**, retaining `record.offset() >= map.get(key)`.
  - KIP-878 Tombstones & Empty Headers: Pass 1 sets `Attributes` bit 6 (`0x40`) + `BaseTimestamp = now + delete.retention.ms` (rewriting inner `TimestampDelta`s); Pass 2 drops tombstones once `now >= deleteHorizonMs`. Retains empty 61-byte headers (`RETAIN_EMPTY`) for active `producerId` last batches & HWM batch. Atomic swap via `.cleaned -> .swap -> .deleted`.
- **KIP-405 Tiered Storage (`RemoteLogManager`, `RemoteStorageManager`, `RemoteLogMetadataManager`, `RemoteIndexCache`, `TierStateMachine`):**
  - Uploads passive segments `< LSO` (+ 5 index files) via `RSM`, records lifecycle in `RLMM` (`__remote_log_metadata`), caches remote indexes in disk+Caffeine Window-TinyLFU `RemoteIndexCache`, serves cold reads via `DelayedRemoteFetch` (heap `InputStream`, isolating OS page cache; `delete` policy only, `compact` rejected).
  - `TierStateMachine`: Followers hitting `OFFSET_MOVED_TO_TIERED_STORAGE` download ONLY remote `LEADER_EPOCH` + `PRODUCER_SNAPSHOT` at `localLogStartOffset - 1` and jump straight to tail replication!

## 4. Broker Network/Request Plane, Purgatory, Quotas & Security
- **Network & Request Plane (`SocketServer.scala`, `RequestChannel.scala`, `KafkaRequestHandler.scala`):**
  - `Acceptor` (`ConnectionQuotas`: per-IP, listener max, KIP-612 `max.connection.creation.rate` token bucket + `DelayedCloseSocket`) -> `Processor` (`Selector` + immediate `MUTED_AND_RESPONSE_PENDING` channel muting) -> shared bounded `RequestChannel.requestQueue` (`500`) + priority `callbackQueue` -> `KafkaRequestHandlerPool` (`KafkaApis` / `ControllerApis` + KIP-590 `EnvelopeRequest` `ForwardingManager`) -> per-`Processor` unbounded `responseQueue` (bounded to `<= 1` per connection by channel muting!). `FetchSessionCache` is 8-way sharded (`FetchSessionCacheShard`).
- **`DelayedOperationPurgatory` & `SystemTimer` (`server-common`):** 512-way sharded `WatcherList`s + `safeTryCompleteOrElse` double-checked lock + hierarchical `TimingWheel` (`tickMs=1, wheelSize=20`, $O(1)$ cancel, `DelayQueue<TimerTaskList>` over buckets).
- **Quotas (`server/.../quota/`):**
  - `ClientQuotaManager` / `ClientRequestQuotaManager`: sliding-window `Rate`; KIP-219 returns response **immediately** with `ThrottleTimeMs` and mutes channel via `StartThrottlingResponse`.
  - `ControllerMutationQuotaManager` (KIP-599): `TokenBucket`; `StrictControllerMutationQuota` **rejects** excess partition mutations upfront (`THROTTLING_QUOTA_EXCEEDED`).
  - `ReplicationQuotaManager` (KIP-73): `SimpleRate` cap on `*.replication.throttled.replicas`.
- **Security & KRaft `StandardAuthorizer`:**
  - TLS 1.2/1.3 (rejects `<1.3` renegotiation, allows TLS 1.3 `KeyUpdate`), SASL `SaslHandshake v1` + `SaslAuthenticate` (KIP-152), SCRAM/Delegation Tokens in `__cluster_metadata`, OAuthBearer OIDC/JWKS (KIP-768 + KIP-1139 JWT assertions in `trunk`), KIP-368 session re-auth (`connections.max.reauth.ms`).
  - `StandardAuthorizer` (`AclCache`): lock-free reverse-sorted `PCollectionsImmutableNavigableSet` evaluating both `LITERAL` and `PREFIXED` ACLs in one `tailSet` jump (`DENY` > `ALLOW` > default `DENIED`; `trunk` adds CIDR host matching; KIP-679 allows `InitProducerId` with `Topic:Write` without requiring `Cluster:IdempotentWrite`).

## 5. Key Code-vs-Book Discrepancies (Ch. 6 & Ch. 11 vs `3.9.2` / `trunk`)
1. **Compaction Algorithm Bug in Book (Ch. 6, PDF p.258):** Book claims cleaner only reads *clean* segments and retains keys *not* in the map; code cleans **`[0, endOffset)` (clean + dirty)** and retains **`offset >= map.get(key)`**!
2. **`LogCleanerManager` & `SkimpyOffsetMap` (Ch. 6, PDF p.257–258):** Config is `log.cleaner.enable` (not `enabled`); `LogCleanerManager` is a passive lock-guarded object (not a thread); `SkimpyOffsetMap` partially maps segments (does not fail if 1 segment exceeds buffer); `cleanup.policy=compact,delete` (not `delete.and.compact`); null keys encountered by `Cleaner` are dropped (`invalidMessage`), not fatal.
3. **KIP-878 Delete Horizon & Control Records (Ch. 6, PDF p.252–260):** `Attributes` bit 6 (`0x40`) stores `deleteHorizonMs` in `BaseTimestamp`; 7 `ControlRecordType`s exist (not just `0=ABORT, 1=COMMIT`).
4. **Protocol & KRaft Fetch (Ch. 6, PDF p.225–254):** KRaft uses `Fetch` (`1`) + `FetchSnapshot` (`59`), NOT `"MetadataFetch"`; `4.x` removes all ZK code and v0/v1 message down-conversion (KIP-896); follower fetching (KIP-392) serves non-leader `Fetch`; `LazyIndex` avoids opening/mmapping inactive indexes at startup.
5. **Security & Authorizer (Ch. 11, PDF p.434–479):** ZK `AclAuthorizer` replaced by KRaft `StandardAuthorizer` (+ CIDR host ACLs in `trunk`); `OAUTHBEARER` has built-in production OIDC/JWKS (KIP-768/1139); SCRAM/Delegation Tokens live in `__cluster_metadata` (zero ZK); TLS 1.3 `KeyUpdate` is allowed; `InitProducerId` no longer requires `Cluster:IdempotentWrite` (KIP-679).
