# Apache Kafka Control-Plane (ZooKeeper vs. KRaft) & Data-Plane Replication Inventory (`3.9.2` vs `trunk` vs Book 2nd Ed.)

## 1. Legacy ZooKeeper Controller & KIP-866 Migration (`kafka-3.9` Only; Deleted in `trunk`)
- **Single-Threaded `ControllerEventManager` (`KafkaController.scala`):** Drains `QueuedEvent`s; on ZK session expiry, preempts queue and blocks until `onControllerResignation()`.
- **Atomic `/controller` + `/controller_epoch` Election & Storage-Layer Fencing (`KafkaZkClient.scala:123–172, 1981`):**
  - Submits an **atomic ZooKeeper `MultiRequest`** creating ephemeral `/controller` AND incrementing `/controller_epoch`.
  - Every subsequent controller znode write wraps a `MultiRequest` with `CheckOp("/controller_epoch", expectedZkVersion)` -> `ControllerMovedException` fences zombies **at ZooKeeper itself**!
  - Broker registration `/brokers/ids/<id>` uses ZK `czxid` as monotonic `brokerEpoch` (KIP-380). Registers $O(B + T)$ one-shot znode watches.
- **Push RPCs (`ControllerChannelManager.scala`), Cold Failover & 3-Way Divergence:**
  - Spawns **1 `RequestSendThread` + unbounded queue per broker** pushing `LeaderAndIsr` -> `UpdateMetadata` -> `StopReplica` (`validVersions: "none"` in `4.x`).
  - Standby brokers hold **zero** state: failover requires synchronous $O(\text{partitions})$ ZK `GetData` reload + full `UpdateMetadata` broadcast.
  - 3-way split-brain across ZK znodes, `ControllerContext`, and broker `ZkMetadataCache` when unbounded push queues stall or one-shot watches miss transitions.
- **KIP-866 Dual-Write Migration (`KRaftMigrationDriver.java`, `MigrationPropagator.scala` in `3.9`):**
  - Atomically replaces ephemeral `/controller` with **`CreateMode.PERSISTENT` `/controller`** (blocking ZK brokers from ever reclaiming leadership), imports ZK znodes inside a KIP-868 metadata transaction, and dual-writes KRaft `MetadataDelta`s back to ZK (`/migration` `zkVersion` check) + pushes `LeaderAndIsr` to unmigrated ZK brokers. Deleted in `4.x` (except `ZkMigrationRecord.json` for replay).

## 2. KRaft Pull-Based Raft Consensus (`raft/` in `3.9` & `trunk`)
- **Single-Threaded `KafkaRaftClient` & `QuorumState`:**
  - Dynamic Voter vs Observer via `lastVoterSet().isVoter(ReplicaKey(id, directoryId))` — brokers are Observers (`Unattached <-> Follower`), never voting or affecting HWM.
  - `LeaderState`: HWM advances to median voter `endOffset` iff `offset > epochStartOffset` (satisfied immediately on election via `LeaderChangeMessage` control record). **Self-fences** to `ResignedState` if a majority of voters fail to `Fetch` within `checkQuorumTimer = 1.5 * fetchTimeoutMs`.
  - `ResignedState`: Entered on graceful shutdown, `checkQuorumTimer` expiry, or reboot while persisted as current-epoch leader (preventing double-voting/offset reuse if unflushed tail was lost); pushes `EndQuorumEpoch` with `preferredSuccessors` sorted by fetch offset (`0 ms` backoff for most caught-up voter).
  - **KIP-996 Pre-Vote (`trunk` only — `ProspectiveState` & `NomineeState`):** Timeout enters `ProspectiveState` **without incrementing epoch**, sending `VoteRequest` v2 (`PreVote=true`); only bumps `epoch + 1` into `CandidateState` if a majority grants PreVotes!
- **Pull Replication (`Fetch` + `FetchSnapshot`, KIP-595/630) & KIP-853 Dynamic Quorum:**
  - Followers/observers pull `__cluster_metadata-0` via `FetchRequest` (voters `log.flush(false)` before advancing fetch offset; `trunk` v18 piggybacks `HighWatermark` per KIP-1166); new leaders push `BeginQuorumEpoch` for instant discovery.
  - `validateOffsetAndEpoch`: returns `SnapshotId` (follower streams raw chunks via `FetchSnapshotRequest` `apiKey=59` and `truncateToLatestSnapshot`), `DivergingEpoch` (one-shot truncation), or `VALID`.
  - `BatchAccumulator` (`delayDrain=true` barrier until `QuorumController` replays records).
  - **KIP-853 Dynamic Voters (`KRaftControlRecordStateMachine`):** Tracks `VoterSetHistory` up to **uncommitted LEO** using **`ReplicaKey(id, directoryId UUID)`** (fencing reformatted disks with same `node.id`); single-voter `AddRaftVoter` / `RemoveRaftVoter` / `UpdateRaftVoter` (`80/81/82`).

## 3. KRaft `QuorumController` & `MetadataImage` (`metadata/` & `server-common/timeline/`)
- **Speculative MVCC Execution (`QuorumController.java`, `SnapshotRegistry.java`, `TimelineHashMap.java`):**
  - Single-threaded `KafkaEventQueue`: `ControllerWriteEvent` generates records, calls `prepareAppend`, **immediately replays records into `Timeline*` state**, snapshots `SnapshotRegistry(lastOffset)`, and defers response in `DeferredEventQueue` until Raft `lastStableOffset >= offset`.
  - `ControllerReadEvent` reads committed MVCC tier at `lastStableOffset`.
  - Hot-standby controllers continuously replay committed batches -> **$O(1)$ failover** (`claim()`); on `renounce()`, `snapshotRegistry.revertToSnapshot(lastStableOffset)` rolls back uncommitted speculative writes in $O(\Delta)$!
- **`BrokerHeartbeatManager` Fencing & Controlled Shutdown (KIP-631 / KIP-841):**
  - New `RegisterBrokerRecord` starts **`fenced = true`** (`newBrokerEpoch = logOffset`). Unfences on `BrokerHeartbeatRequest` iff `currentMetadataOffset >= registerBrokerRecordOffset`.
  - Session timeout (`broker.session.timeout.ms = 9000`, interval `2000`; `trunk` adds lock-free `BrokerHeartbeatTracker` off the event thread) fences stale brokers one per event.
  - **Controlled Shutdown (`wantShutDown=true` in `BrokerHeartbeat` — no `ControlledShutdownRequest` RPC!):** Removes leaderships/ISRs at `controlledShutdownOffset` and waits until `!hasLeaderships` **AND `controlledShutdownOffset <= lowestActiveOffset()`** across all active brokers before returning `SHUTDOWN_NOW`!
- **`MetadataLoader` & Atomic `MetadataImage` + Snapshots:**
  - `MetadataLoader` suppresses publishing until caught up to `highWaterMark - 1`, respects KIP-868 metadata transaction boundaries, atomically swaps `@volatile currentImage` in `KRaftMetadataCache`, and generates `.checkpoint` snapshots every `20 MiB` / `1h` (`SnapshotGenerator`).

## 4. Data-Plane Replication (`ReplicaManager`, `Partition`, `AbstractFetcherThread`, KIP-966 `ELR`)
- **`LeaderEndPoint`:** `RemoteLeaderEndPoint` (`ReplicaFetcherThread` inter-broker TCP + sharded `FetchSessionCache` where follower sessions are `privileged=true`) vs `LocalLeaderEndPoint` (`ReplicaAlterLogDirsThread` intra-broker JBOD `FUTURE_LOCAL_REPLICA_ID = -2` swap).
- **Watermarks (`logStartOffset <= lowWatermark <= LSO <= HWM <= LEO`) & 2-RTT HWM:**
  - Leader advances HWM across `maximalIsr` + caught-up ISR-eligible replicas (**halted completely when `isr.size < effectiveMinIsr`!**).
  - **2-RTT HWM Propagation:** RTT 1 fetches `[10..15]` (`leader` sees `fetchOffset=10`, keeps `HWM=10`); RTT 2 sends `fetchOffset=16` -> `leader.HWM=16` (unblocks `DelayedProduce` `acks=all`) and returns `HighWatermark=16` -> `follower.HWM=16` (unblocks follower `DelayedFetch`).
  - `min.insync.replicas` dual gate: pre-append `NOT_ENOUGH_REPLICAS` vs post-append purgatory `NOT_ENOUGH_REPLICAS_AFTER_APPEND`.
- **Asymmetric ISR Shrink vs. Expand (`AlterPartitionManager` KIP-497/841/903):**
  - Two-fetch `lastCaughtUpTimeMs` rule (`followerFetchOffset >= leaderLEO` OR `>= lastFetchLeaderLEO` under continuous writes!).
  - **Shrink (`maybeShrinkIsr`):** Every `replica.lag.time.max.ms / 2` (`15s` for `30s` max lag); uses `PendingShrinkIsr` (`maximalIsr = isr`, conservative until controller commits).
  - **Expand (`maybeExpandIsr`):** Inline on `Fetch` when `followerLEO >= HWM` AND **`followerLEO >= leaderEpochStartOffset`** AND matching `brokerEpoch`; uses `PendingExpandIsr` (`maximalIsr = isr + follower` immediately to hold back HWM!).
- **Leader Epoch Divergence Truncation (KIP-101/279/320/595):**
  - Solves both HWM-truncation silent data loss and uncommitted tail divergence via `(epoch -> startOffset)` in `LeaderEpochFileCache`: truncates to `min(followerEpochEndOffset, leaderEpochEndOffset, replicaLEO)`. In `trunk` (`4.x`), explicit follower `OffsetsForLeaderEpoch` phase is removed in favor of 0-extra-RTT inline `FetchResponse.DivergingEpoch`.
- **KIP-966 Eligible Leader Replicas (`ELR` / `LastKnownElr`) & KIP-704 `LeaderRecoveryState`:**
  - When `ISR.size < effectiveMinIsr`, HWM is frozen; replicas leaving `ISR` enter **`ELR`** (and `ISR` can shrink to `[]`!), enabling clean zero-data-loss leader election from `ELR` even if the last `ISR` broker dies!
  - Unclean OS/power crashes are detected via missing `.kafka_cleanshutdown` (`previousBrokerEpoch != storedBrokerEpoch` in `trunk`), purging the broker from **both `ISR` and `ELR`**. True unclean elections set `LeaderRecoveryState = RECOVERING (1)`, blocking ISR expansion until the new leader truncates/recovers (`RECOVERED`).
- **Rack-Aware Follower Fetching (KIP-392):** `RackAwareReplicaSelector` redirects `client.rack` consumers via `PreferredReadReplica` (skipping leader disk read!) to same-rack ISR followers bounded by follower `HWM`/`LSO`.

## 5. Key Code-vs-Book Discrepancies (Ch. 6 & Ch. 7 vs `3.9.2` / `trunk`)
1. **No `"MetadataFetch"` API (Ch. 6, p.227):** KRaft uses `Fetch` (`1`) + `FetchSnapshot` (`59`).
2. **Failover Leader Selection (Ch. 6, p.224):** Picks **first live replica from index 0 of `replicas` in `ISR` (or `ELR`)**, NOT "simply the next replica".
3. **ZK Election & Fencing (Ch. 6, p.223):** `/controller` + `/controller_epoch` use a single atomic ZK `MultiRequest`, and every ZK write checks `expectedControllerEpochZkVersion` at ZooKeeper itself.
4. **`unclean.leader.election.enable` Scope (Ch. 7, p.271):** False claim that it's broker-only — it is a dynamic **per-topic** config (`TopicConfig.UNCLEAN_LEADER_ELECTION_ENABLE_CONFIG`) with broker default.
5. **`default.replication.factor` (Ch. 7, p.268–269):** Book claims default is `3`; code `REPLICATION_FACTOR_DEFAULT = 1`!
6. **Non-existent `LeaderSelector` (Ch. 6, p.230):** `replica.selector.class` defaults to `null`, NOT `LeaderSelector`.
7. **Timeouts & KIP-966 ELR (Ch. 6/7):** `replica.lag.time.max.ms=30s`, `zookeeper.session.timeout.ms=18s` (`3.9`), KRaft `broker.session.timeout.ms=9s` (`heartbeat=2s`), plus KIP-966 `ELR` solving the `min.insync.replicas` last-ISR trap.
