# Apache Kafka Internals — Complete Curriculum Plan (`KAFKA_CURRICULUM_PLAN.md`)

> **Phase 1 Deliverable — Codebase-First Subsystem Inventory & Modular Scope Architecture**
> - **Authoritative Codebases Inspected:**
>   1. `apache/kafka` **`3.9.2`** (`<repos>/kafka-3.9` — dual ZooKeeper + KRaft + KIP-866 migration)
>   2. `apache/kafka` **`trunk` (`4.5.0-SNAPSHOT`)** (`<repos>/kafka-trunk` — 100% KRaft, ZK removed, KIP-848, KIP-853, KIP-890 TV2, KIP-892, KIP-932, KIP-939, KIP-966 ELR, KIP-996, KIP-1071)
>   3. `confluentinc/librdkafka` (`<repos>/librdkafka` — commit `8aee0d5`)
>   4. `linkedin/cruise-control` (`<repos>/cruise-control` — commit `a3e8e419`, targeting Kafka `4.3.2` KRaft)
> - **Secondary Conceptual Cross-Check:** *Kafka: The Definitive Guide (2nd Edition)* split into `<local-book-chapters>\` (`INDEX.md` + 20 chapters). **Code Always Wins** on every conflict.
> - **Phase 1 Detailed Sub-Inventories:** `C:\projects\research\staging\phase1_inventory\01_*.md` through `06_*.md`.

---

## 1. Cross-Scope Curriculum Topology & Language Policy

```text
  [kafka_00_jvm_scala_foundations]  (Code-Reading Feeder — Explicitly JVM/Java/Scala-Specific)
         │  (feeds code-reading mental models into all JVM Kafka & Cruise Control scopes)
         ▼
  [kafka_01_protocol_and_record_batch]  (Language-Agnostic Core)
         ├──────────────────────────────────────────┬────────────────────────────────────────┐
         ▼                                          ▼                                        ▼
  [kafka_02_storage_compaction_tiered]   [kafka_03_network_purgatory_quotas_security]   [kafka_05_zk_controller_and_migration]
         │                                          │                                        │
         └────────────────────┬─────────────────────┘                                        ▼
                              ▼                                                 [kafka_06_kraft_consensus_and_metadata]
                 [kafka_04_replication_isr_elr] ◄────────────────────────────────────────────┘
                              │
              ┌───────────────┼───────────────────────────────┐
              ▼               ▼                               ▼
  [kafka_07_producer_idempotence_and_eos]      [kafka_11_cruise_control_internals]
              │               │                  (Language-Agnostic; Kafka 4.x KRaft Admin)
              ▼               ▼
  [kafka_08_consumers_kip848_and_share_groups]
              │               │
              ▼               ▼
  [kafka_09_connect_mm2_and_streams]           [kafka_10_librdkafka_c_internals]
    (Language-Agnostic Processing/Pipelines)     (Explicitly C-Specific Client Internals)
```

| Order | Scope ID | ID Prefix | Title | Language Policy | Active Nodes | Horizon Nodes | Total Nodes |
| :---: | :--- | :---: | :--- | :--- | :---: | :---: | :---: |
| **0** | `kafka_00_jvm_scala_foundations` | `jvm_` | JVM, OS–JVM Boundary, Java NIO & Scala Foundations for Reading Kafka | **Java / Scala / JVM-Specific** (Feeder) | 10 | 2 | **12** |
| **1** | `kafka_01_protocol_and_record_batch` | `proto_` | Wire Protocol, Flexible Schemas & RecordBatch v2 Format | **Language-Agnostic** | 9 | 2 | **11** |
| **2** | `kafka_02_storage_compaction_tiered` | `store_` | Broker Storage Engine, Sparse Indexes, Log Compaction & Tiered Storage | **Language-Agnostic** | 10 | 2 | **12** |
| **3** | `kafka_03_network_purgatory_quotas_security` | `net_` | Broker Network Reactor, Purgatory, Quotas & Security Plane | **Language-Agnostic** | 10 | 2 | **12** |
| **4** | `kafka_04_replication_isr_elr` | `rep4_` | Data-Plane Replication, Leader Epoch Truncation & KIP-966 ELR | **Language-Agnostic** | 10 | 2 | **12** |
| **5** | `kafka_05_zk_controller_and_migration` | `zkc_` | ZooKeeper Controller Mode, Push Propagation & KIP-866 Migration | **Language-Agnostic** | 9 | 2 | **11** |
| **6** | `kafka_06_kraft_consensus_and_metadata` | `kraft_` | KRaft Pull-Based Consensus, QuorumController MVCC & Metadata Image | **Language-Agnostic** | 10 | 2 | **12** |
| **7** | `kafka_07_producer_idempotence_and_eos` | `prod_` | Producer Internals, Idempotence, Transactions & KIP-890 EOS | **Language-Agnostic** | 10 | 2 | **12** |
| **8** | `kafka_08_consumers_kip848_and_share_groups` | `cons_` | Consumer Internals, CoordinatorRuntime, KIP-848 & KIP-932 Share Groups | **Language-Agnostic** | 10 | 2 | **12** |
| **9** | `kafka_09_connect_mm2_and_streams` | `pipe_` | Kafka Connect, MirrorMaker 2 & Kafka Streams Internals | **Language-Agnostic** | 9 | 2 | **11** |
| **10** | `kafka_10_librdkafka_c_internals` | `rdk_` | `librdkafka` C Internals: Actor Queues, Zero-Copy Memory, EOS & KIP-848 | **C-Specific** | 10 | 2 | **12** |
| **11** | `kafka_11_cruise_control_internals` | `cc_` | LinkedIn Cruise Control: Workload Modeling, Goal Cascade, AIMD & Self-Healing | **Language-Agnostic** | 10 | 2 | **12** |
| **Total** | **12 Modular Scopes** | — | — | — | **117** | **24** | **141** |

*(Note: Pre-existing `kafka_controllers` and `kafka_replication` scopes in SQLite are preserved undisturbed so `learner_1`'s active session in `kafka-controllers-handoff.md` remains intact, with minor self-verifier bugfixes applied in Phase 3 if needed.)*

---

## 2. Detailed Per-Scope Atomic Node Specifications (8–14 Nodes / Scope, Zero Wrapper Nodes)

### Scope 0: `kafka_00_jvm_scala_foundations` (Prefix: `jvm_`)
- **Role:** Code-Reading Feeder (**Explicitly Java/Scala/JVM-Specific**).
- **Primary Sources:** `PlaintextTransportLayer.java`, `SslTransportLayer.java`, `FileRecords.java`, `AbstractIndex.java`, `ByteBufferUnmapper.java`, `BufferPool.java`, `SimpleMemoryPool.java`, `Selector.java`, `KafkaChannel.java`, `TimingWheel.java`, `KafkaEventQueue.java`, `CoordinatorRuntime.java`, `SnapshottableHashTable.java`, `Partition.scala`, `Logging.scala`, `build.gradle`.
- **Nodes (12):**
  1. `jvm_os_page_cache_vs_heap` (`floor_boundary`, `bedrock_tier=1`, `L2`, `0.32`): OS Page Cache vs. 64-Bit HotSpot Object Header Bloat & Old-Gen GC Marking.
  2. `jvm_jmm_volatile_and_rwlocks` (`load_bearing_basic`, `bedrock_tier=1`, `L3`, `0.38`): JMM `volatile` Acquire/Release Snapshot Publication & Non-Upgradable `ReentrantReadWriteLock` (`readLock -> writeLock` Deadlock Trap).
  3. `jvm_nio_buffers_and_readiness` (`load_bearing_basic`, `bedrock_tier=0`, `unexpanded`, `L3`, `0.45`): Heap vs. Direct `ByteBuffer` Copy Mechanics & Level-Triggered NIO `Selector` Interest Bits (`OP_ACCEPT`, `OP_READ`, `OP_WRITE`).
  4. `jvm_zerocopy_sendfile_vs_tls` (`core`, `L4`, `0.60`): `FileChannel.transferTo` (`sendfile`) vs. `SslTransportLayer` (`SSLEngine` User-Space Encryption, 32 KiB `DirectByteBuffer`, `SelChImpl` Unwrap, & `FileRecords.readFailure` Disk-vs-Socket Disambiguation).
  5. `jvm_mmap_indexes_and_unmapper` (`core`, `L4`, `0.66`): `MappedByteBuffer` Packed Binary Search, Warm-Tail 8192B Page-Fault Prevention, `LazyIndex`, & `ByteBufferUnmapper` (`Unsafe.invokeCleaner` under `remapLock.writeLock()`).
  6. `jvm_bufferpool_and_memorypool` (`core`, `L4`, `0.64`): Producer `BufferPool` (FIFO `Deque<Condition>`, Post-Unlock Allocation, `4.x` `AllocationMode.INCREMENTAL` vs. G1GC Humongous Allocations) vs. Broker `SimpleMemoryPool` (`AtomicLong` CAS Backpressure).
  7. `jvm_selector_muting_state_machine` (`core`, `L4`, `0.72`): `KafkaChannel` 5-State `ChannelMuteState` (`OP_READ` Muting -> Kernel `TCP ZeroWindow`, `writev` `ByteBufferSend`, & TLS `keysWithBufferedRead` vs. `madeReadProgressLastPoll` Spin Guard).
  8. `jvm_hierarchical_timing_wheels` (`core`, `L4`, `0.70`): `TimingWheel` + `SystemTimer` ($O(1)$ Doubly-Linked `TimerTaskEntry` Cancel + `DelayQueue<TimerTaskList>` Bucket Amortization vs. $O(\log N)$ Heap Timers).
  9. `jvm_event_actors_and_timeline_mvcc` (`core`, `L4`, `0.80`): Single-Writer Event Loops (`KafkaEventQueue` & Key-Sharded `EventAccumulator`) + `SnapshotRegistry` / `TimelineHashMap` In-Memory MVCC (`BaseHashTable` Zero-Node Layout & $O(\Delta)$ `revertToSnapshot`).
  10. `jvm_scala_idioms_and_java_migration` (`core`, `L4`, `0.75`): Reading `core/` Scala & Why 75%+ Migrated to Pure Java (`object MODULE$`, Stateful `trait Logging`, By-Name `=> T` Closures + `-opt:l:inline` + `NonLocalReturnControl`, `Option[Long]` Double-Boxing, & `.asScala` Live Mutable Views).
  11. `jvm_ktls_and_io_uring_horizon` (`horizon`, `1.10`): Kernel TLS (`kTLS`) & `io_uring` vs. JDK `SSLEngine` & `epoll`.
  12. `jvm_virtual_threads_backpressure_horizon` (`horizon`, `1.10`): JDK 21+ Virtual Threads vs. NIO `OP_READ` Socket Muting for Heap OOM Defense.

---

### Scope 1: `kafka_01_protocol_and_record_batch` (Prefix: `proto_`)
- **Role:** Core Foundation (**Language-Agnostic**).
- **Primary Sources:** `clients/src/main/resources/common/message/*.json`, `MessageDataGenerator.java`, `SendBuilder.java`, `ApiKeys.java`, `Type.java`, `TaggedFields.java`, `ByteUtils.java`, `DefaultRecordBatch.java`, `DefaultRecord.java`, `ControlRecordType.java`, `LogValidator.java`; Book Ch. 6 (`08_6_kafka_internals.md`).
- **Nodes (11):**
  1. `proto_tcp_length_framing_and_correlation` (`floor_boundary`, `bedrock_tier=1`, `L2`, `0.32`): 4-Byte Big-Endian Frame Sizing, `CorrelationId` Multiplexing & Per-Connection FIFO Pipelining Contract.
  2. `proto_varint_and_zigzag_encodings` (`load_bearing_basic`, `bedrock_tier=0`, `unexpanded`, `L3`, `0.44`): Three Incompatible Varint Encodings in One Packet (`N+1` Unsigned Compact Length vs. `N` Unsigned Tag Count vs. Signed Zig-Zag LEB128).
  3. `proto_apiversions_and_feature_negotiation` (`core`, `L3`, `0.55`): `ApiVersions` 1-RTT Downgrade (KIP-511), `ResponseHeader v0` Pinning Exception, KIP-584 Feature Flags, & `4.x` `Produce` `minVersion=0` Spoof (`KAFKA-18659`).
  4. `proto_flexible_versions_and_tagged_fields` (`core`, `L4`, `0.62`): KIP-482 Flexible Versions, Non-Flexible `RequestHeader.ClientId` Bootstrap Rule, Optional Tagged Fields, & `"ignorable": false` Safety.
  5. `proto_codegen_and_twopass_zerocopy_send` (`core`, `L4`, `0.66`): JSON Schema Codegen (`mapKey` `ImplicitLinkedHashMultiCollection`, DoS Bounds) & `SendBuilder` Two-Pass Zero-Copy `ObjectSerializationCache`.
  6. `proto_recordbatch_v2_header_and_crc_scope` (`core`, `L4`, `0.68`): 61-Byte `DefaultRecordBatch` (`magic=2`) Layout & Why CRC-32C Covers Only `[21..end)` (`Attributes..Payload`) for Zero-Rehash Offset/Epoch Assignment.
  7. `proto_inner_records_and_attributes_flags` (`core`, `L4`, `0.72`): Inner `DefaultRecord` Delta Encoding, `Attributes` Bitmask, 7 `ControlRecordType`s (Txn + KRaft), & KIP-878 `DeleteHorizonFlag` (`0x40`).
  8. `proto_batch_compression_and_logvalidator` (`core`, `L4`, `0.78`): Batch-Payload Compression vs. Per-Record Compression, `LogValidator` `skipKeyValueIterator` Zero-Value-Allocation Validation, & KIP-896 Removal of v0/v1 Down-Conversion in `4.x`.
  9. `proto_envelope_and_interbroker_rpcs` (`load_bearing_basic`, `bedrock_tier=1`, `L3`, `0.40`): `ApiKeys` Registry (`0..94`), `(ApiKey, ApiVersion)` Header-Version Mapping, Listener Scopes, & Tombstoned ZK Push RPCs (`validVersions: "none"` in `4.x`, Deduplicated from `kafka_03` KIP-590 Tunneling).
  10. `proto_schema_registry_external_serialization_horizon` (`horizon`, `1.05`): Broker-Opaque Key/Value Payload Schemas (Avro/Protobuf/JSON Schema) vs. Kafka Wire-Protocol Schema Evolution.
  11. `proto_kip714_client_telemetry_push_horizon` (`horizon`, `1.10`): KIP-714 OpenTelemetry Metrics Push (`GetTelemetrySubscriptions` / `PushTelemetry`) vs. `ApiVersions` Static Client Software Tags.

---

### Scope 2: `kafka_02_storage_compaction_tiered` (Prefix: `store_`)
- **Role:** Core Broker Storage (**Language-Agnostic**).
- **Primary Sources:** `UnifiedLog.java`, `LocalLog.java`, `LogSegment.java`, `AbstractIndex.java`, `OffsetIndex.java`, `TimeIndex.java`, `TransactionIndex.java`, `LogLoader.java`, `LogCleaner.java`, `LogCleanerManager.java`, `Cleaner.java`, `SkimpyOffsetMap.java`, `RemoteLogManager.java`, `RemoteIndexCache.java`, `TierStateMachine.java`; Book Ch. 6 (`08_6_kafka_internals.md`).
- **Nodes (12):**
  1. `store_partition_dirs_and_segment_files` (`floor_boundary`, `bedrock_tier=1`, `L2`, `0.32`): Partition Directories (`-delete`, `-future`, `-stray`), 20-Digit Base-Offset Segment Files, & `UnifiedLog` vs. `LocalLog` Split.
  2. `store_segment_rolling_and_trimming` (`load_bearing_basic`, `bedrock_tier=0`, `unexpanded`, `L3`, `0.44`): Active `LogSegment` 5 Roll Triggers (`segment.bytes`, `segment.ms`, Full Indexes, `Int32` Relative-Offset Overflow) & Pre-Allocated Index Trim-on-Roll.
  3. `store_flush_watermarks_and_crash_recovery` (`load_bearing_basic`, `bedrock_tier=1`, `L3`, `0.40`): Unflushed Page-Cache Durability, `recoveryPoint` Checkpoint, `.clean_shutdown`, `{offset}.snapshot` Producer State, & `LogLoader` Tail Truncation/Rebuild.
  4. `store_sparse_offset_and_time_indexes` (`core`, `L4`, `0.60`): 8-Byte `OffsetIndex` (`index.interval.bytes`) vs. Strictly Monotonic 12-Byte `TimeIndex`, `LazyIndex`, & Warm-Tail Binary Search.
  5. `store_txnindex_and_retention_deletion` (`core`, `L4`, `0.64`): Lazy Unmapped `TransactionIndex` (`.txnindex`) vs. `mmap` Indexes, Prefix `DeleteRecords` (`logStartOffset`), & Time/Size Segment Retention.
  6. `store_compaction_triggers_and_skimpy_map` (`core`, `L4`, `0.70`): Passive `LogCleanerManager` Dirty-Ratio Selection (Bounded by `min(activeSegment, LSO, minCompactionLag)`) & 24-Byte MD5 `SkimpyOffsetMap` Partial Segment Mapping (KIP-207).
  7. `store_cleaner_execution_and_atomic_swap` (`core`, `L4`, `0.76`): `Cleaner.doClean` Over `[0, endOffset)` (Both Clean + Mapped Dirty Segments, Retaining `offset >= foundOffset` — Correcting Book Ch. 6 Error) & Crash-Safe `.cleaned -> .swap -> .deleted` Replacement.
  8. `store_tombstone_horizons_and_empty_batches` (`core`, `L4`, `0.78`): KIP-878 Two-Pass Tombstone `deleteHorizonMs` (`Attributes` Bit 6) & Empty 61-Byte Batch Header Retention (`RETAIN_EMPTY`) for Producer Sequences and HWM.
  9. `store_tiered_storage_lifecycle_and_reads` (`core`, `L4`, `0.82`): KIP-405 `RemoteLogManager`, `RSM` + `__remote_log_metadata` (`RLMM`), Caffeine Window-TinyLFU `RemoteIndexCache`, & `DelayedRemoteFetch` Page-Cache Isolation (`delete`-Only Policy).
  10. `store_tiered_follower_bootstrap_statemachine` (`core`, `L4`, `0.85`): `TierStateMachine` Handling `OFFSET_MOVED_TO_TIERED_STORAGE` (Bootstrapping via Remote `LEADER_EPOCH` + `PRODUCER_SNAPSHOT` Without Downloading Historical Segments).
  11. `store_compacted_tiered_storage_horizon` (`horizon`, `1.10`): Why Compacted Topics Are Excluded from KIP-405 Tiered Storage & Future Remote Compaction Trade-Offs.
  12. `store_jbod_cordoned_dirs_horizon` (`horizon`, `1.05`): `4.x` `cordoned.log.dirs` & `LogDirFailureChannel` Offline JBOD Directory Evacuation vs. Whole-Broker Failure.

---

### Scope 3: `kafka_03_network_purgatory_quotas_security` (Prefix: `net_`)
- **Role:** Core Broker Request/Security Plane (**Language-Agnostic**).
- **Primary Sources:** `SocketServer.scala`, `RequestChannel.scala`, `KafkaRequestHandler.scala`, `KafkaApis.scala`, `ControllerApis.scala`, `ForwardingManagerImpl.java`, `FetchSessionCacheShard.java`, `DelayedOperationPurgatory.java`, `ClientQuotaManager.java`, `ControllerMutationQuotaManager.java`, `SaslServerAuthenticator.java`, `StandardAuthorizer.java`; Book Ch. 6 & Ch. 11.
- **Nodes (12):**
  1. `net_multi_reactor_acceptor_processor` (`floor_boundary`, `bedrock_tier=1`, `L2`, `0.34`): `SocketServer` Multi-Reactor Topology (`Acceptor` -> `Processor` NIO Threads -> `KafkaRequestHandlerPool` I/O Threads, & Removal of `ControlPlaneAcceptor` in `4.x`).
  2. `net_connection_storms_and_rate_quotas` (`load_bearing_basic`, `bedrock_tier=0`, `unexpanded`, `L3`, `0.45`): `ConnectionQuotas` Per-IP/Listener Caps, KIP-612 Token-Bucket Connection Creation Rate, & `DelayedCloseSocket` Anti-Retry-Storm Backoff.
  3. `net_request_channel_and_mute_ordering` (`core`, `L4`, `0.60`): Shared Bounded `requestQueue` (`1:M`) + Priority `callbackQueue` vs. Per-Processor Unbounded `responseQueue` (`1:1` Bounded to 1 In-Flight Response per Connection by Channel Muting).
  4. `net_controller_forwarding_envelope` (`core`, `L3`, `0.58`): `KafkaApis` vs. `ControllerApis` Dispatch & KIP-590 `ForwardingManager` `EnvelopeRequest` Principal/Context Tunneling.
  5. `net_sharded_fetch_session_cache` (`core`, `L4`, `0.66`): KIP-227 Incremental Fetch Sessions (`toSend`, `toForget`, Omitted Unchanged Partitions) & 8-Shard `FetchSessionCacheShard` Privileged Follower Eviction Rules.
  6. `net_purgatory_shards_and_race_safety` (`core`, `L4`, `0.72`): 512-Shard `DelayedOperationPurgatory` `WatcherList`s, Double-Checked `safeTryCompleteOrElse` Completion Race Prevention, & Tombstone Reaper.
  7. `net_client_and_replication_rate_quotas` (`core`, `L4`, `0.70`): Quota Precedence Hierarchy, Sliding-Window Byte/Request-CPU `Rate`, KIP-219 Immediate-Response + Post-Response Channel Muting, & KIP-73 Replication Throttles.
  8. `net_controller_mutation_token_bucket` (`core`, `L4`, `0.74`): KIP-599 `ControllerMutationQuotaManager` `TokenBucket` Burst Accounting (`Strict` Upfront `THROTTLING_QUOTA_EXCEEDED` Rejection vs. `Permissive` Channel Mute).
  9. `net_authn_tls_sasl_reauth_pipeline` (`core`, `L4`, `0.76`): TLS 1.3 `KeyUpdate` (vs. Rejected `<1.3` Renegotiation), KIP-152 `SaslHandshake`/`SaslAuthenticate`, KRaft-Stored SCRAM/Delegation Tokens, OIDC/JWKS `OAUTHBEARER` (KIP-768/1139), & KIP-368 Session Expiry Re-Authentication.
  10. `net_kraft_standard_authorizer_aclcache` (`core`, `L4`, `0.80`): KRaft `StandardAuthorizer` (`__cluster_metadata` Sync, `early.start.listeners` Bootstrap Gate, Reverse-Sorted `AclCache` Single-`tailSet` Prefix+Literal Lookup, `4.x` CIDR Host Matching, & KIP-679 `InitProducerId` `Topic:Write` Rule).
  11. `net_custom_authorizer_and_rbac_horizon` (`horizon`, `1.05`): Pluggable External RBAC / Policy-Engine `Authorizer`s & Async Authorization (`CompletionStage`) vs. In-Memory `StandardAuthorizer`.
  12. `net_mtls_principal_mapping_rotation_horizon` (`horizon`, `1.05`): Zero-Downtime Dynamic SSL Keystore Reloading & X.509 `SslPrincipalMapper` Rules vs. Short-Lived OAuthBearer JWTs.

---

### Scope 4: `kafka_04_replication_isr_elr` (Prefix: `rep4_`)
- **Role:** Core Data-Plane Replication (**Language-Agnostic**).
- **Primary Sources:** `ReplicaManager.scala`, `Partition.scala`, `Replica.java`, `AbstractFetcherThread.scala`, `RemoteLeaderEndPoint.scala`, `LocalLeaderEndPoint.scala`, `DefaultAlterPartitionManager.java`, `LeaderEpochFileCache.java`, `PartitionChangeBuilder.java`, `RackAwareReplicaSelector.java`; Book Ch. 6 & Ch. 7.
- **Nodes (12):**
  1. `rep4_replica_watermarks_total_order` (`floor_boundary`, `bedrock_tier=1`, `L2`, `0.34`): Partition Offset Invariant (`logStartOffset <= lowWatermark <= LSO <= HWM <= LEO`) & `FetchIsolation` Visibility Rules.
  2. `rep4_leader_endpoints_and_fetcher_pool` (`load_bearing_basic`, `bedrock_tier=0`, `unexpanded`, `L3`, `0.45`): Follower-Pull `ReplicaFetcherThread` Pool (`RemoteLeaderEndPoint`) vs. Intra-Broker JBOD `ReplicaAlterLogDirsThread` (`LocalLeaderEndPoint`, `FUTURE_LOCAL_REPLICA_ID = -2`).
  3. `rep4_twortt_hwm_and_delayed_ops` (`core`, `L4`, `0.60`): Exact 2-RTT Follower HWM Propagation, Leader `DelayedProduce` (`acks=all`) Unblocking on RTT 2 Request, & Follower `DelayedFetch` Unblocking on RTT 2 Response.
  4. `rep4_min_isr_gates_and_hwm_freeze` (`core`, `L4`, `0.64`): `min.insync.replicas` Dual Gate (Pre-Append `NOT_ENOUGH_REPLICAS` vs. Post-Append `NOT_ENOUGH_REPLICAS_AFTER_APPEND`), Why `default.replication.factor = 1` in Code (vs. Book Claim `3`), & HWM Freeze When `isUnderMinIsr`.
  5. `rep4_caughtup_clock_and_isr_shrink` (`core`, `L4`, `0.68`): Two-Fetch `lastCaughtUpTimeMs` Rule Under Continuous Writes & Conservative `PendingShrinkIsr` (`maximalIsr = isr` Until Controller Commits).
  6. `rep4_isr_expand_and_alter_partition` (`core`, `L4`, `0.72`): Inline `maybeExpandIsr` Gates (`HWM` + `leaderEpochStartOffset` + KIP-903 `brokerEpoch`), Eager `PendingExpandIsr` HWM Hold-Back (`maximalIsr = isr + follower`), & `AlterPartition` Epoch Fencing (KIP-497).
  7. `rep4_hwm_truncation_flaws_vs_leader_epoch` (`core`, `L4`, `0.78`): Why Legacy HWM Truncation Suffers Silent Data Loss & Divergence vs. `LeaderEpochFileCache` Truncation (`OffsetsForLeaderEpoch` KIP-101/279 vs. `4.x` 0-Extra-RTT `FetchResponse.DivergingEpoch`).
  8. `rep4_kip966_elr_and_clean_shutdown_proof` (`core`, `L4`, `0.84`): KIP-966 Eligible Leader Replicas (`ELR` / `LastKnownElr` Solving the Last-Standing-ISR Trap, Allowing `ISR = []`, & `.kafka_cleanshutdown` `PreviousBrokerEpoch` Unclean-Crash Eviction).
  9. `rep4_unclean_election_and_leader_recovery` (`core`, `L4`, `0.80`): Per-Topic `unclean.leader.election.enable` (Correcting Book Ch. 7 Claim), KIP-704 `LeaderRecoveryState.RECOVERING` Blocking ISR Expansion, & Consumer KIP-320 `LogTruncationException`.
  10. `rep4_rack_aware_follower_fetching` (`core`, `L4`, `0.76`): KIP-392 `RackAwareReplicaSelector` (`PreferredReadReplica` Redirect Skipping Leader Disk Read, Same-Rack ISR Eligibility, & Follower HWM Lag Trade-Off).
  11. `rep4_witness_replicas_and_stretch_clusters_horizon` (`horizon`, `1.10`): Multi-Region Stretch Clusters (`min.insync.replicas` Quorum Across AZs) & Observer/Async Replicas vs. Synchronous ISR.
  12. `rep4_diskless_object_storage_replication_horizon` (`horizon`, `1.15`): Leader-Replicated Local Logs + Tiered Storage vs. Shared-Storage Diskless Kafka Architectures (KIP-1150).

---

### Scope 5: `kafka_05_zk_controller_and_migration` (Prefix: `zkc_`)
- **Role:** Legacy ZooKeeper Control Plane & Migration (`3.9.2` Ground Truth -> `4.x` Removal, **Language-Agnostic**).
- **Primary Sources (`kafka-3.9`):** `KafkaController.scala`, `ControllerEventManager.scala`, `ControllerChannelManager.scala`, `PartitionStateMachine.scala`, `ReplicaStateMachine.scala`, `KafkaZkClient.scala`, `ZkData.scala`, `KRaftMigrationDriver.java`, `KRaftMigrationZkWriter.java`, `MigrationPropagator.scala`; Book Ch. 6 (`08_6_kafka_internals.md`).
- **Nodes (11):**
  1. `zkc_control_plane_and_fencing_epochs` (`floor_boundary`, `bedrock_tier=1`, `L2`, `0.32`): Control Plane vs. Data Plane Independence & Monotonic Fencing Epochs (`controller_epoch`, `leader_epoch`, `zkVersion`, `brokerEpoch`).
  2. `zkc_znodes_watches_and_multirequest` (`load_bearing_basic`, `bedrock_tier=0`, `unexpanded`, `L3`, `0.44`): ZooKeeper Ephemeral ZNodes (`czxid`), One-Shot Watches (Missed-Intermediate-State Hazard), & Atomic `MultiRequest` (`CheckOp` Conditional Writes).
  3. `zkc_atomic_election_and_zk_write_fencing` (`core`, `L4`, `0.58`): Atomic `MultiRequest` `/controller` + `/controller_epoch` Election & Storage-Layer Zombie Fencing via `CheckOp("/controller_epoch", expectedZkVersion)` on Every ZNode Write (Correcting Book Ch. 6).
  4. `zkc_event_thread_and_session_preemption` (`core`, `L3`, `0.60`): Single-Threaded `ControllerEventManager` Queue & Session-Expiration `clearAndPut(Expire)` Preemption Latch (`onControllerResignation`).
  5. `zkc_partition_and_replica_statemachines` (`core`, `L4`, `0.66`): 4-State `ZkPartitionStateMachine` (Index-0 Live-ISR Failover Rule — Correcting Book's "Next Replica" Claim) & 7-State `ZkReplicaStateMachine` Topic Deletion Lifecycle.
  6. `zkc_per_broker_push_channels_and_ordering` (`core`, `L4`, `0.70`): `ControllerChannelManager` ($B$ Dedicated `RequestSendThread`s + Unbounded Queues) & Strict Batch Ordering (`LeaderAndIsr` -> `UpdateMetadata` -> `StopReplica`).
  7. `zkc_cold_failover_o_partitions_reload` (`core`, `L4`, `0.74`): Zero-State Standby Brokers, $O(\text{partitions})$ Pipelined ZNode Reload Bottleneck (`zookeeper.max.in.flight.requests = 10`), & Full-Cluster `UpdateMetadata` Broadcast Storm.
  8. `zkc_three_way_metadata_divergence` (`core`, `L4`, `0.80`): Diagnosing 3-Way Metadata Split-Brain Across ZooKeeper ZNodes, `ControllerContext`, and Broker `ZkMetadataCache` Under Slow-Broker Queue Stall & Watch Drops.
  9. `zkc_kip866_dual_write_migration_and_4x_removal` (`core`, `L4`, `0.84`): KIP-866 Online ZK-to-KRaft Migration (`CreateMode.PERSISTENT /controller` Lockout, KIP-868 Transactional Metadata Import, `/migration` Dual-Write + `MigrationPropagator`, & Complete Deletion in Kafka `4.x`).
  10. `zkc_external_zab_vs_embedded_kraft_horizon` (`horizon`, `1.05`): Operational Blast Radius of External ZooKeeper (`ZAB` + `tlsmute`/session mismatch) vs. Self-Managed KRaft Quorum.
  11. `zkc_zk_direct_admin_tools_deprecation_horizon` (`horizon`, `1.05`): Why Direct `--zookeeper` CLI ZNode Mutations Bypassed Controller Validation & Quota Enforcement.

---

### Scope 6: `kafka_06_kraft_consensus_and_metadata` (Prefix: `kraft_`)
- **Role:** Modern KRaft Consensus & `QuorumController` Internals (`3.9.2` & `4.x`, **Language-Agnostic**).
- **Primary Sources:** `KafkaRaftClient.java`, `QuorumState.java`, `ProspectiveState.java`, `LeaderState.java`, `RaftLog.java`, `BatchAccumulator.java`, `KRaftControlRecordStateMachine.java`, `AddVoterHandler.java`, `QuorumController.java`, `OffsetControlManager.java`, `SnapshotRegistry.java`, `ReplicationControlManager.java`, `BrokerHeartbeatManager.java`, `MetadataLoader.java`, `KRaftMetadataCache.java`.
- **Nodes (12):**
  1. `kraft_majority_quorum_and_log_matching` (`floor_boundary`, `bedrock_tier=1`, `L2`, `0.34`): Majority Quorum Intersection ($\lfloor N/2 \rfloor + 1$), Term/Epoch Ordering, & Current-Epoch Commit Rule (`offset > epochStartOffset` via `LeaderChangeMessage`).
  2. `kraft_voters_vs_broker_observers` (`load_bearing_basic`, `bedrock_tier=0`, `unexpanded`, `L3`, `0.45`): Dynamic `QuorumState` Voters (`Leader`/`Candidate`/`Follower`/`Resigned`) vs. Non-Voting Broker `Observer`s (`Unattached <-> Follower` Never Blocking HWM).
  3. `kraft_pull_replication_and_epoch_rpcs` (`core`, `L4`, `0.60`): KIP-595 Pull-Based Raft via Standard `Fetch` (`apiKey=1`, `4.x` v18 HWM Piggyback) — Correcting Book's `"MetadataFetch"` Myth — Plus `BeginQuorumEpoch`, `EndQuorumEpoch` (`preferredSuccessors`), & `checkQuorumTimer` Leader Self-Fencing.
  4. `kraft_kip996_prevote_and_resigned_reboot` (`core`, `L4`, `0.66`): `4.x` KIP-996 `ProspectiveState` Pre-Vote (Stopping Partitioned Voters from Disrupting Quorum Epochs) & Why Rebooted Leaders Enter `ResignedState` (`quorum-state` Persistence).
  5. `kraft_inline_divergence_and_fetch_snapshot` (`core`, `L4`, `0.70`): `validateOffsetAndEpoch` One-Shot `DivergingEpoch` Truncation vs. `SnapshotId` Redirection (`FetchSnapshot` `apiKey=59` Raw Chunk Streaming & `truncateToLatestSnapshot`).
  6. `kraft_kip853_dynamic_voter_reconfiguration` (`core`, `L4`, `0.76`): KIP-853 `ReplicaKey(id, directoryId UUID)` Disk-Wipe Fencing, Uncommitted-LEO `VoterSetHistory`, & Single-Step `AddRaftVoter` / `RemoveRaftVoter` / `UpdateRaftVoter` (`kraft.version=1`).
  7. `kraft_quorum_controller_speculative_mvcc` (`core`, `L4`, `0.82`): `QuorumController` Single-Writer Event Loop, `BatchAccumulator` `delayDrain` Barrier, Optimistic `TimelineHashMap` Replay + `DeferredEventQueue`, & Instant $O(\Delta)$ `revertToSnapshot(lastStableOffset)` on Renounce.
  8. `kraft_hot_standby_and_metadata_transactions` (`core`, `L4`, `0.74`): Continuous Standby `handleCommit` Replay ($O(1)$ `claim()` Failover vs. ZK Cold Reload) & KIP-868 Metadata Transactions (`Begin`/`End`/`AbortTransactionRecord`).
  9. `kraft_broker_heartbeat_fencing_and_shutdown` (`core`, `L4`, `0.78`): Persistent `BrokerRegistration` (`fenced=true` Startup -> Catch-Up Unfencing), `9s` Session Fencing (`4.x` Lock-Free `BrokerHeartbeatTracker`), & `wantShutDown` Waiting for `lowestActiveOffset >= controlledShutdownOffset`.
  10. `kraft_metadata_loader_and_atomic_image_swap` (`core`, `L4`, `0.76`): `MetadataLoader` `highWaterMark - 1` Catch-Up Gate, Immutable Copy-on-Write `MetadataImage` / `MetadataDelta` `@volatile` Swap in `KRaftMetadataCache`, & `20 MiB`/`1h` `.checkpoint` Snapshot Generation.
  11. `kraft_combined_vs_isolated_controllers_horizon` (`horizon`, `1.05`): Production Dedicated Controller Nodes (`process.roles=controller`) vs. Combined Mode Contention & Why Metadata Quorum Stays Small (3–5 Voters).
  12. `kraft_multi_raft_metadata_sharding_horizon` (`horizon`, `1.15`): Single-Partition `__cluster_metadata-0` Total Order Invariant vs. Multi-Shard Raft Partitioning Trade-Offs at Million-Partition Scale.

---

### Scope 7: `kafka_07_producer_idempotence_and_eos` (Prefix: `prod_`)
- **Role:** Core Write Path & Transactions (**Language-Agnostic**).
- **Primary Sources:** `KafkaProducer.java`, `BuiltInPartitioner.java`, `RecordAccumulator.java`, `ProducerBatch.java`, `Sender.java`, `TransactionManager.java`, `ProducerStateManager.java`, `TransactionCoordinator.scala`, `TransactionStateManager.scala`, `TransactionMarkerChannelManager.scala`, `AddPartitionsToTxnManager.java`; Book Ch. 3 & Ch. 8.
- **Nodes (12):**
  1. `prod_send_pipeline_and_timeout_budget` (`floor_boundary`, `bedrock_tier=1`, `L2`, `0.34`): Producer Send Pipeline (`onSend` -> `waitOnMetadata` -> Serialize -> Partition -> Append), `max.block.ms` vs. End-to-End `delivery.timeout.ms >= linger.ms + request.timeout.ms`, & `4.x` `linger.ms=5` Default (KIP-1030).
  2. `prod_accumulator_and_sender_callbacks` (`load_bearing_basic`, `bedrock_tier=0`, `unexpanded`, `L3`, `0.45`): Per-Partition `Deque<ProducerBatch>` Batching, Round-Robin `Sender` Drain, Compressed-Batch `splitAndReenqueue`, & Why `Callback.onCompletion` Runs on the `Sender` I/O Thread (Correcting Book Ch. 3 Error!).
  3. `prod_builtin_adaptive_sticky_partitioner` (`core`, `L4`, `0.60`): `murmur2` Key Hashing vs. KIP-794 `BuiltInPartitioner` (`batch.size` Byte-Threshold Switching, Inverse Queue-Depth CFT Binary Search, Broker Availability Exclusion, & `4.x` Deletion of `DefaultPartitioner`/`UniformStickyPartitioner`).
  4. `prod_idempotence_and_5batch_dedup_window` (`core`, `L4`, `0.66`): Default `acks=all` + `enable.idempotence=true` (KIP-679), `(ProducerId, ProducerEpoch, BaseSequence)`, Broker `ProducerStateEntry` 5-Batch Ring Buffer (`max.in.flight <= 5`), & `DUPLICATE_SEQUENCE_NUMBER` Idempotent Ack.
  5. `prod_out_of_order_seq_and_kip360_bump` (`core`, `L4`, `0.70`): Retrying In-Flight Sequence Failures (Partition Muting + Ordered Re-Insert) & KIP-360 Automatic Client-Side Epoch Bump + Sequence-0 Reset on `OutOfOrderSequence` (Correcting Book Ch. 8).
  6. `prod_txn_coordinator_and_epoch_fencing` (`core`, `L4`, `0.72`): `TransactionCoordinator` Hashing on Compacted `__transaction_state` (`coordinatorEpoch`), `InitProducerId` Zombie Fencing via `PrepareEpochFence` (`CONCURRENT_TRANSACTIONS`), & Client `transaction.timeout.ms=1m` vs. Broker `transaction.max.timeout.ms=15m` (Correcting Book Ch. 8).
  7. `prod_ctp_offsets_and_kip447_scalability` (`core`, `L4`, `0.78`): Consume-Transform-Produce Atomic Offset Commit (`AddOffsetsToTxn` Carries Zero Offsets; **Producer Client** Sends `TxnOffsetCommit` to `GroupCoordinator` — Correcting Book Ch. 8!) & KIP-447 `ConsumerGroupMetadata` Generation Fencing.
  8. `prod_twophase_markers_and_lso_isolation` (`core`, `L4`, `0.80`): `EndTxn` (`PREPARE_COMMIT`/`ABORT` Immediate Client Ack -> Async `WriteTxnMarkers` -> `COMPLETE_*`), `.txnindex` Aborted Ranges, & Why One Open/Hanging Txn Stalls `read_committed` Consumers at `LSO`.
  9. `prod_kip890_part1_verification_guard` (`core`, `L4`, `0.82`): How Late Network Retries Across Transactions Create Hanging Transactions & KIP-890 Part 1 Broker-Side `VerificationGuard` (`AddPartitionsToTxn(VerifyOnly=true)`).
  10. `prod_kip890_tv2_implicit_add_and_epoch_bump` (`core`, `L4`, `0.86`): `4.x` `transaction.version=2` (KIP-890 Part 2): Eliminating Client `AddPartitionsToTxn`/`AddOffsetsToTxn` RTTs via Implicit Leader Addition & Per-Transaction `producerEpoch` Bump in `EndTxn` v5 (`markerEpoch > currentEpoch`).
  11. `prod_kip939_external_2pc_horizon` (`horizon`, `1.10`): `4.x` KIP-939 External Two-Phase Commit (`prepareTransaction() -> PreparedTxnState`, `keepPreparedTxn=true`, Non-Expiring Prepared Txns) for Dual-Database Atomic Commits.
  12. `prod_cross_cluster_transactional_bounds_horizon` (`horizon`, `1.05`): Why Native Kafka Transactions Cannot Span Separate KRaft Clusters Without Coordinator Coupling.

---

### Scope 8: `kafka_08_consumers_kip848_and_share_groups` (Prefix: `cons_`)
- **Role:** Core Read Path, Group Coordinators & Share Queues (**Language-Agnostic**).
- **Primary Sources:** `ClassicKafkaConsumer.java`, `AsyncKafkaConsumer.java`, `ConsumerNetworkThread.java`, `ConsumerMembershipManager.java`, `CooperativeStickyAssignor.java`, `CoordinatorRuntime.java`, `GroupCoordinatorShard.java`, `ConsumerGroup.java`, `CurrentAssignmentBuilder.java`, `KafkaShareConsumer.java`, `SharePartition.java`, `ShareCoordinatorShard.java`; Book Ch. 4 (`06_4_...md`).
- **Nodes (12):**
  1. `cons_partition_cursor_vs_record_queue_model` (`floor_boundary`, `bedrock_tier=1`, `L2`, `0.32`): Exclusive Partition-Cursor Consumption (`<= 1` Member/Partition, Contiguous Offset Watermark) vs. Shared Record-Queue Consumption (`N > P` Concurrent Members, Per-Record Locks).
  2. `cons_poll_liveness_and_offset_reset_semantics` (`load_bearing_basic`, `bedrock_tier=0`, `unexpanded`, `L3`, `0.44`): `session.timeout.ms=45s` Heartbeat Liveness vs. `max.poll.interval.ms=5m` Processing Liveness (Proactive `LeaveGroup`, KIP-62), Delivery Semantics (`commitSync`/`Async` Timing), & `auto.offset.reset` (`earliest`/`latest`/`none` + `4.x` `by_duration` KIP-1106).
  3. `cons_classic_barrier_join_sync_protocol` (`core`, `L4`, `0.60`): Classic Group Coordinator Global Barrier (`PreparingRebalance -> CompletingRebalance -> Stable`), Client-Leader Assignment Computation in `SyncGroup`, & Why One Slow Member Stalls the Entire Group.
  4. `cons_eager_vs_cooperative_and_static_members` (`core`, `L4`, `0.66`): Stop-the-World `EAGER` Revocation vs. `CooperativeStickyAssignor` (KIP-429 Two-Barrier Incremental Diff) & Static Membership (`group.instance.id`, KIP-345).
  5. `cons_eventsourced_coordinator_runtime` (`core`, `L4`, `0.74`): `CoordinatorRuntime` (`coordinator-common` in `4.x`): 1:1 `__consumer_offsets` Partition-to-`GroupCoordinatorShard` Single-Writer Actor, `TimelineHashMap` Optimistic Writes + `DeferredEventQueue` HWM Commit, & Non-Blocking Reads at `committedOffset`.
  6. `cons_kip848_async_client_and_heartbeat_rpc` (`core`, `L4`, `0.72`): `AsyncKafkaConsumer` Two-Thread Split (`ApplicationEventHandler` <-> `ConsumerNetworkThread`), Unified `ConsumerGroupHeartbeat` Delta RPC, Client-Generated UUID `MemberId` (KIP-1082), & `4.x` Server-Side RE2J Regex Resolution.
  7. `cons_kip848_target_vs_current_reconciliation` (`core`, `L4`, `0.80`): Decoupling Group Epoch -> Server-Computed Target Assignment (`Uniform`/`Range`) -> Asynchronous Per-Member `CurrentAssignmentBuilder` (`STABLE`, `UNREVOKED_PARTITIONS`, `UNRELEASED_PARTITIONS`) Fenced by `currentPartitionEpoch`.
  8. `cons_classic_to_kip848_online_migration` (`core`, `L4`, `0.76`): `ClassicGroupConverter` & `BIDIRECTIONAL` Online Rolling Upgrade/Downgrade Between Classic and KIP-848 Consumer Groups Without Downtime.
  9. `cons_kip932_share_partition_record_locks` (`core`, `L4`, `0.82`): KIP-932 `SharePartition` In-Flight Window `[SPSO, SPEO]`, Per-Record/Batch State Machine (`AVAILABLE -> ACQUIRED -> ACKNOWLEDGED / ARCHIVING / ARCHIVED`), 30s Acquisition Lock Timers (`RENEW` KIP-1222), & `deliveryCount` Limit + DLQ (KIP-1191).
  10. `cons_share_coordinator_state_persistence` (`core`, `L4`, `0.84`): `ShareCoordinatorShard` Persisting `ShareUpdate` Deltas + Periodic `ShareSnapshot`s in `__share_group_state` — Why `cleanup.policy=delete` + `DeleteRecords` Pruning Is Mandatory Instead of Log Compaction!
  11. `cons_share_groups_vs_transactions_horizon` (`horizon`, `1.05`): Why KIP-932 Share Groups Provide At-Least-Once Queue Delivery with Per-Record Locks Rather Than Ordered Partition-Stream EOS.
  12. `cons_push_webhooks_vs_pull_longpoll_horizon` (`horizon`, `1.05`): Broker Push Queues (AMQP/SQS Push) vs. Kafka Pull Long-Polling (`Fetch` / `ShareFetch` Backpressure & Batching).

---

### Scope 9: `kafka_09_connect_mm2_and_streams` (Prefix: `pipe_`)
- **Role:** Core Data Pipelines, Cross-Cluster Mirroring & Stream Processing (**Language-Agnostic**).
- **Primary Sources:** `DistributedHerder.java`, `IncrementalCooperativeAssignor.java`, `ExactlyOnceWorkerSourceTask.java`, `MirrorSourceTask.java`, `MirrorCheckpointTask.java`, `OffsetSyncStore.java`, `StreamThread.java`, `StreamTask.java`, `StandbyTask.java`, `DefaultStateUpdater.java`, `RocksDBStore.java`, `RocksDBTransactionBuffer.java`, `StreamsProducer.java`, `StreamsGroup.java`; Book Ch. 9, 10, 14.
- **Nodes (11):**
  1. `pipe_stateless_client_vs_stateful_runtime` (`floor_boundary`, `bedrock_tier=1`, `L2`, `0.34`): Raw Producer/Consumer Clients vs. Managed Connector Workers (Connect) and Embedded Co-Partitioned Stateful DAGs (Kafka Streams).
  2. `pipe_copartitioning_and_repartition_topics` (`load_bearing_basic`, `bedrock_tier=0`, `unexpanded`, `L3`, `0.45`): Subtopology DAG Splitting, Co-Partitioning Invariant for Stream Joins/Aggregations, & `<appId>-*-repartition` Auto-Purged Internal Topics (`TaskId(subtopology, partition)`).
  3. `pipe_connect_herder_and_internal_logs` (`core`, `L4`, `0.62`): `DistributedHerder` State Backed by 3 Compacted Topics (Why `config.storage.topic` **Must Have 1 Partition** for Total Ordering + HMAC-SHA256 Sessioned `CONNECT_PROTOCOL_V2` Forwarding).
  4. `pipe_connect_cooperative_rebalance_and_eos` (`core`, `L4`, `0.70`): KIP-415 Incremental Cooperative Connector/Task Rebalancing (`scheduled.rebalance.max.delay.ms=300s`) & KIP-618 `ExactlyOnceWorkerSourceTask` (Transactional Source Record + Offset Commit with Config-Topic Zombie Fencing).
  5. `pipe_mm2_offset_syncs_and_checkpoint_translation` (`core`, `L4`, `0.74`): MirrorMaker 2 Active/Active Topic Naming, Bounded-Divergence `mm2-offset-syncs` (`offset.lag.max`), & `OffsetSyncStore` Consumer-Group Offset Translation Across Non-1:1 Cluster Offsets.
  6. `pipe_streams_time_sync_and_rocksdb_changelogs` (`core`, `L4`, `0.68`): Event-Time Synchronization (`PartitionGroup` `max.task.idle.ms`), `NamedCache` Record Caching, & `RocksDBStore` Backed by Compacted `<store>-changelog` Topics (`compact,delete` for Window Stores).
  7. `pipe_streams_standby_tasks_and_state_updater` (`core`, `L4`, `0.74`): Active `StreamTask` vs. Hot `StandbyTask` + Warmup Replicas (`HighAvailabilityTaskAssignor` KIP-441) & Asynchronous Background `DefaultStateUpdater` (`StateUpdaterThread`, KIP-869).
  8. `pipe_streams_eos_v2_and_transactional_rocksdb` (`core`, `L4`, `0.82`): `exactly_once_v2` Thread-Producer Architecture (`EOS_V1` Deleted in `4.x`, `commit.interval.ms=100ms`) & Wipe-on-Abort vs. `4.x` KIP-892 `RocksDBTransactionBuffer` (`enable.transactional.statestores`).
  9. `pipe_streams_iqv2_and_kip1071_streams_group` (`core`, `L4`, `0.80`): Position-Bound Interactive Queries (`IQv2` `Position` + `READ_COMMITTED` Isolation, KIP-796) & `4.x` KIP-1071 Broker-Side `StreamsGroup` (`StreamsGroupHeartbeat` Replacing Client-Side `StreamsPartitionAssignor`).
  10. `pipe_broker_native_mirror_coordinator_horizon` (`horizon`, `1.05`): `4.x` `mirror-coordinator/` (`MirrorPartitionState`) vs. External Connect-Based MirrorMaker 2 Workers.
  11. `pipe_embedded_streams_vs_flink_cluster_horizon` (`horizon`, `1.10`): Library-Embedded Partition-Sharded State (`KafkaStreams`) vs. Dedicated JobManager/TaskManager Chandy-Lamport Distributed Barrier Checkpointing (Apache Flink).

---

### Scope 10: `kafka_10_librdkafka_c_internals` (Prefix: `rdk_`)
- **Role:** Native C Client Architecture (**Explicitly C-Specific**).
- **Primary Sources (`librdkafka/src/`):** `rdkafka.c`, `rdkafka_int.h`, `rdkafka_op.c`, `rdkafka_queue.c`, `rdkafka_broker.c`, `rdkafka_transport.c`, `rdbuf.c`, `rdkafka_buf.c`, `rdkafka_msg.c`, `rdkafka_msgset_writer.c`, `rdkafka_msgset_reader.c`, `rdkafka_partition.c`, `rdkafka_idempotence.c`, `rdkafka_txnmgr.c`, `rdkafka_fetcher.c`, `rdkafka_cgrp.c`, `rdkafka_offset.c`.
- **Nodes (12):**
  1. `rdk_c_lifetime_and_intrusive_refcounts` (`floor_boundary`, `bedrock_tier=1`, `L2`, `0.35`): Manual C Heap Lifetimes, Atomic Intrusive `rd_refcnt_t` (`_keep` / `_destroy`), & `container_of` Embedded Struct Recovery (`rd_kafka_message2rko`).
  2. `rdk_op_envelopes_and_priority_queues` (`load_bearing_basic`, `bedrock_tier=0`, `unexpanded`, `L3`, `0.46`): Shared-Nothing `rd_kafka_op_t` Tagged-Union Envelopes (`PRIO_NORMAL..PRIO_FLASH`), Monotonic `rko_version` Stale-Op Drop, & `rd_kafka_q_t` Recursive Queue Forwarding (`rkq_fwdq`).
  3. `rdk_actor_thread_topology_and_logical_coords` (`core`, `L4`, `0.62`): Per-`rd_kafka_t` OS Thread Topology (`rdk:main`, `:0/internal`, Per-Broker `rdk:broker<id>` vs. Java's Single `Sender` Selector, & Dedicated `RD_KAFKA_LOGICAL` Coordinator Threads Preventing `Fetch` HOL Blocking).
  4. `rdk_nonblocking_wakeup_and_iovec_transport` (`core`, `L4`, `0.66`): Zero-Spin Socket+Queue Multiplexing (POSIX `poll(pfd, 2)` Wakeup Pipe & Win32 `WSAWaitForMultipleEvents`) & Scatter-Gather `sendmsg`/`WSASend` (`rkb_outbufs` -> `rkb_waitresps`).
  5. `rdk_producer_msgflags_and_iovec_splicing` (`core`, `L4`, `0.70`): Producer Ownership Contracts (`MSG_F_COPY` Single-Block Inline Malloc vs. `MSG_F_FREE` Ownership Transfer vs. `0` Zero-Copy Loan Until `dr_msg_cb` in `rd_kafka_poll`) & Foreign Segment `iovec` Splicing (`> message.copy.max.bytes`).
  6. `rdk_consumer_zerocopy_and_refcnt_pinning` (`core`, `L4`, `0.74`): Consumer `FetchResponse` Zero-Copy Aliasing Into `rkbuf` / Shadow Decompressed `rkbufz` & Why Skipping `rd_kafka_message_destroy` on One Message Pins the Entire Multi-MB `FetchResponse` in RAM!
  7. `rdk_counter_backpressure_and_broker_batching` (`core`, `L4`, `0.72`): Two-Dimensional Atomic Backpressure (`rk_curr_msgs.{cnt,size}` + `MSG_F_BLOCK` vs. Java's Fixed `BufferPool` Arena), Offloading Framing/CRC32C/Compression to Broker Threads, & `msgid`-Sorted Retry Re-Insertion.
  8. `rdk_idempotence_wrap_and_resumable_txns` (`core`, `L4`, `0.80`): 64-Bit `msgid` to 31-Bit Wire `BaseSequence` Mapping, KIP-360 `DRAIN_BUMP` Epoch Recovery (`inflight_toppar_cnt == 0`), & Resumable Timeout-Bounded Blocking C Transaction APIs (`txn_curr_api`).
  9. `rdk_prefetch_flow_control_and_seek_barriers` (`core`, `L4`, `0.78`): Continuous Background Prefetching (`rktp_fetchq -> rkcg_q`, Consumer-Wide `queued.min.messages` / `queued.max.messages.kbytes` Backoff) & `PRIO_FLASH` `OP_BARRIER` (`rktp_version` Bump) Purging Pre-Seek/Pre-Revoke Queued Messages.
  10. `rdk_twostage_offsets_and_kip848_reconcile` (`core`, `L4`, `0.82`): Two-Stage `offset_store` (`enable.auto.offset.store=false` At-Least-Once With Auto-Commit!) vs. `offset_commit`, Unified `rd_kafka_consumer_poll`, & `rdk:main` Classic + KIP-848 3-List Reconciliation (`current`, `target`, `next_target`).
  11. `rdk_ffi_event_api_bindings_horizon` (`horizon`, `1.05`): Polling Raw `rd_kafka_event_t` (`rd_kafka_queue_poll`) in Python/Go/Rust/.NET Bindings to Avoid Cross-Runtime C Callback Re-Entrancy & GIL Deadlocks.
  12. `rdk_kip932_c_share_consumer_horizon` (`horizon`, `1.10`): Preview `rdkafka_share.c` C Share Consumer (`ShareFetch` / `ShareAcknowledge`) vs. `rkcg_q` Partition Consumer Queues.

---

### Scope 11: `kafka_11_cruise_control_internals` (Prefix: `cc_`)
- **Role:** Autonomous Cluster Workload Balancing & Self-Healing (**Language-Agnostic**, Grounded in `cruise-control` on Kafka `4.x` KRaft).
- **Primary Sources (`<repos>/cruise-control`):** `CruiseControlMetricsReporter.java`, `RawMetricType.java`, `SamplingUtils.java`, `ModelUtils.java`, `LinearRegressionModelParameters.java`, `KafkaSampleStore.java`, `MetricSampleAggregator.java`, `Extrapolation.java`, `ClusterModel.java`, `GoalOptimizer.java`, `AbstractGoal.java`, `AnalyzerUtils.java`, `Executor.java`, `ExecutionTaskPlanner.java`, `ReplicationThrottleHelper.java`, `AnomalyDetectorManager.java`, `SlowBrokerFinder.java`, `UserTaskManager.java`.
- **Nodes (12):**
  1. `cc_partition_count_skew_vs_4d_load` (`floor_boundary`, `bedrock_tier=1`, `L2`, `0.34`): Why Partition-Count Tools (`kafka-reassign-partitions`) & KIP-848 Consumer Rebalance Fail on Skewed Broker Workloads vs. 4D Empirical Resource Modeling (`CPU`, `NW_IN`, `NW_OUT`, `DISK`).
  2. `cc_metric_scopes_and_sample_store` (`load_bearing_basic`, `bedrock_tier=0`, `unexpanded`, `L3`, `0.45`): Kafka's Metric Granularity Gap (Only `PARTITION_SIZE` Is Per-Partition; 7 Topic + 55 Broker Metrics, Yammer EWMA Sum Fix) & Why `KafkaSampleStore` Must Persist Derived Samples Before Leadership Changes.
  3. `cc_partition_cpu_attribution_and_ols` (`core`, `L4`, `0.64`): Estimating Per-Replica CPU Without Kernel Per-Partition Counters (`0.70 / 0.15 / 0.15` Static Weights vs. No-Intercept OLS Linear Regression & Collinearity Feature Drop).
  4. `cc_cyclic_windows_extrapolation_and_gen` (`core`, `L4`, `0.68`): `numWindows + 1` Cyclic Aggregator, 5-Tier `Extrapolation` Cascade (`NONE` -> `AVG_AVAILABLE` -> `AVG_ADJACENT` -> `FORCED_INSUFFICIENT` -> `INVALID`), Live-Leader Sample Filtering, & `ModelGeneration` Proposal Cache Invalidation.
  5. `cc_clustermodel_relocation_physics` (`core`, `L4`, `0.74`): Hierarchical `ClusterModel` (`Rack -> Host [Shared NIC] -> Broker -> JBOD Disk -> Replica`), Why `LEADERSHIP_MOVEMENT` Shifts **Only `NW_OUT` + $\Delta\text{CPU}$** (`DISK=0, NW_IN=0`), & KIP-392 Follower-Fetching `FOLLOWER_BYTES_OUT=0` Blindspot.
  6. `cc_sequential_goal_cascade_and_veto` (`core`, `L4`, `0.78`): `GoalOptimizer` Sequential Priority Cascade Over a Single Mutable `ClusterModel` & `optimizedGoals` Acceptability Veto (`ACCEPT` vs. `REPLICA_REJECT` vs. `BROKER_REJECT`).
  7. `cc_hard_vs_soft_goals_and_provisioning` (`core`, `L4`, `0.76`): Hard Goals (`OptimizationFailureException`, Native Replica Moves, 1-Window Gate) vs. Soft Goals (Best-Effort, `_immigrantReplicas`-Only Self-Healing, `2.5x` Detector Band), Preferred-Leader Index-0 Swap, & `Provisioner` Right-Sizing Lattice.
  8. `cc_three_phase_executor_and_strategies` (`core`, `L4`, `0.78`): `SamplingMode.ONGOING_EXECUTION` Load-Window Protection, Non-Mingled 3-Phase KRaft `Admin` Execution (`alterPartitionReassignments` -> `alterReplicaLogDirs` -> `electLeaders`), Dynamic `incrementalAlterConfigs` Throttles, & `ReplicaMovementStrategy` Comparator Chains.
  9. `cc_aimd_concurrency_and_safe_rollback` (`core`, `L4`, `0.82`): Closed-Loop AIMD `ConcurrencyAdjuster` (p999 Broker Flush/Fetch/Produce Latency Feedback, `AtMinISR` Multiplicative Decrease, & `UnderMinISR -> STOP_EXECUTION` Auto-Abort With `alterPartitionReassignments(Optional.empty())` Rollback).
  10. `cc_anomaly_priority_and_self_healing_guards` (`core`, `L4`, `0.80`): 6-Priority `AnomalyDetectorManager` (`BROKER_FAILURE` 15m Alert / 30m Self-Heal Grace & 40% Blast-Radius Circuit Breaker, `SlowBrokerFinder` p999 Flush Scoring, & `MetadataClient` vs. `Admin.describeTopics` Failed-JBOD Offline-Replica Gotcha) + Async `HTTP 202 Accepted` `UserTaskManager` Progress Protocol.
  11. `cc_brokerset_blast_radius_isolation_horizon` (`horizon`, `1.05`): Logical Sub-Cluster Fault Domains (`BrokerSetAwareGoal` + `brokerSets.json`) Inside a Single Multi-Tenant KRaft Cluster.
  12. `cc_tiered_storage_rebalance_cost_horizon` (`horizon`, `1.10`): How KIP-405 Tiered Storage (`local.retention.bytes` << Total Partition Size) Changes Inter-Broker Replica Movement Cost & `DISK` Capacity Modeling.

---

## 3. Authoritative Code-vs-Book Discrepancy Registry (Must Be Explicitly Noted in `mental_model_notes` / `CONTRASTS_WITH`)

| # | Target Scope | *Kafka: The Definitive Guide (2nd Ed.)* Claim | Authoritative Code Reality (`3.9.2` & `4.x` `trunk`) |
| :---: | :--- | :--- | :--- |
| **1** | `kafka_02` | Ch. 6 (PDF p.258): `LogCleaner` only reads *clean* segments and copies records whose key *does not exist* in the offset map. | **Critical algorithmic error.** `Cleaner.doClean` (`Cleaner.java:192–200, 603–612`) cleans **`[0, endOffset)` (both clean AND mapped dirty segments)** and retains records where **`record.offset() >= foundOffset`**. |
| **2** | `kafka_02` | Ch. 6 (PDF p.257–258): `log.cleaner.enabled` starts a `LogCleanerManager` thread; at least 1 full segment must fit in `SkimpyOffsetMap`; null keys fail compaction; `delete.and.compact` policy. | Config is **`log.cleaner.enable`** (deprecated for removal in `4.1+`); `LogCleanerManager` is a **passive lock-guarded object** (not a thread); `SkimpyOffsetMap` **partially maps** segments at `RecordBatch` granularity (KIP-207); `Cleaner` drops stray null-key records (`invalidMessage`); policy syntax is **`cleanup.policy=compact,delete`**. |
| **3** | `kafka_01`, `kafka_02` | Ch. 6 (PDF p.252–260): Lists 4 attribute flags in `RecordBatch` v2 and only 2 control record types (`0=abort, 1=commit`). | `Attributes` bit 6 (`0x40`, **KIP-878 `DeleteHorizonFlag`**) stores exact `deleteHorizonMs` in `BaseTimestamp`; `ControlRecordType` defines **7 types** (`ABORT`, `COMMIT`, `LEADER_CHANGE`, `SNAPSHOT_HEADER`, `SNAPSHOT_FOOTER`, `KRAFT_VERSION`, `KRAFT_VOTERS`). |
| **4** | `kafka_01`, `kafka_06` | Ch. 6 (PDF p.227, 254): KRaft uses a `"MetadataFetch"` API; brokers down-convert v2 batches to v0/v1 for old consumers. | No `MetadataFetch` API exists — KRaft uses **`Fetch` (`apiKey=1`) + `FetchSnapshot` (`apiKey=59`)**. In `4.x` (`trunk`), **v0/v1 message down-conversion is completely deleted** (KIP-896). |
| **5** | `kafka_03` | Ch. 11 (PDF p.434–479): ZK `AclAuthorizer` / `SimpleAclAuthorizer`; OAUTHBEARER is unsecured/non-prod; SCRAM/Tokens require ZK; `InitProducerId` requires `Cluster:IdempotentWrite`; all TLS key updates rejected. | `StandardAuthorizer` stores ACLs in `__cluster_metadata` (+ CIDR host matching in `4.x`); OAUTHBEARER has production OIDC/JWKS (KIP-768/1139); SCRAM/Tokens live in `__cluster_metadata`; `InitProducerId` accepts **`Topic:Write`** (KIP-679); **TLS 1.3 `KeyUpdate` is allowed**. |
| **6** | `kafka_04`, `kafka_05` | Ch. 6 (p.223–224, 230) & Ch. 7 (p.268–271): Failover picks "simply the next replica"; ZK election is 2 separate ops; `default.replication.factor=3`; `unclean.leader.election.enable` is broker-only; `replica.selector.class` defaults to `LeaderSelector`. | Failover picks **first live replica from index 0 in `ISR` (or `ELR`)**; ZK election uses a single atomic `MultiRequest` + `CheckOp` fencing at ZK; **`REPLICATION_FACTOR_DEFAULT = 1`**; `unclean.leader.election.enable` is a dynamic **per-topic** config; `replica.selector.class` defaults to **`null`** (`LeaderSelector` does not exist); plus **KIP-966 `ELR`** solves the `min.insync.replicas` last-standing-ISR trap. |
| **7** | `kafka_07` | Ch. 3 (PDF p.102, 103, 109, 124): Producer callbacks run in the "main thread"; `acks=1` default; `linger.ms=0`; `DefaultPartitioner` / `UniformStickyPartitioner`. | Callbacks execute on the **`Sender` I/O thread** (`KafkaProducer.java:1135`); **`acks=all` + `enable.idempotence=true`** are default (KIP-679); **`linger.ms=5`** in `4.x` (KIP-1030); legacy partitioners replaced by queue-weighted **`BuiltInPartitioner` (KIP-794)** and deleted in `4.x`. |
| **8** | `kafka_07` | Ch. 8 (PDF p.298, 309, 322–323): `OutOfOrderSequence` ignored with gaps; `transaction.timeout.ms` defaults to 15m; `AddOffsetsToTxn` sends offsets to `TransactionCoordinator` which commits to `GroupCoordinator`. | `OutOfOrderSequence` triggers **KIP-360 epoch bump + seq 0 reset**; client `transaction.timeout.ms = 1m` (`15m` is broker `transaction.max.timeout.ms`); `AddOffsetsToTxn` carries **no offsets** — **the producer client itself** sends `TxnOffsetCommit` to `GroupCoordinator`! In `4.x` `TV2` (KIP-890 Part 2), client skips `AddPartitionsToTxn`/`AddOffsetsToTxn` completely and `EndTxn` v5 bumps `producerEpoch` on every transaction. |
| **9** | `kafka_08`, `kafka_09` | Ch. 4 (p.145–163) & Ch. 9/10/14: `session.timeout.ms=10s`; Classic single-thread consumer only; regex always fetches all-topic metadata client-side; no per-record queue acks; MM2 EOS in draft; Streams `exactly_once` (`EOS_V1`) & blocking restore. | `session.timeout.ms=45s`; **KIP-848** 2-thread `AsyncKafkaConsumer` + server-side RE2J regex (`4.x`); **KIP-932 Share Groups** add per-record locks/acks; **KIP-618** Connect/MM2 EOS shipped; `EOS_V1` deleted in `4.x` (`exactly_once_v2` only); **KIP-869** async `DefaultStateUpdater`, **KIP-892** `RocksDBTransactionBuffer`, & **KIP-1071** `StreamsGroup`. |
