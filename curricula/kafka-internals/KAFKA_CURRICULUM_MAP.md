# Apache Kafka Internals — Master Curriculum Map (`KAFKA_CURRICULUM_MAP.md`)

> **Live Persisted Knowledge Graph in `knowledge-rinser` (`curricula/kafka-internals/kafka_internals.db`)**
> - **Campaign Totals:** **12 Scopes** · **48 Abstraction Axioms** · **141 Nodes** (`117` active + `24` horizon) · **457 Typed DAG Edges** (`170` `PREREQUISITE`, `179` `ENCOMPASSING`, `108` `CONTRASTS_WITH`) · **402 Knowledge Points** · **988 Rinsed Questions** (`0` flagged, `0` retired, `0` false Parrot passes)
> - **Ground-Truth Repositories Inspected:**
>   - `apache/kafka` **`3.9.2`** (`<repos>/kafka-3.9` — ZooKeeper + KRaft + KIP-866 migration)
>   - `apache/kafka` **`trunk` (`4.5.0-SNAPSHOT`)** (`<repos>/kafka-trunk` — 100% KRaft, ZK removed, KIP-848, KIP-853, KIP-890 `TV2`, KIP-892, KIP-932, KIP-939, KIP-966 `ELR`, KIP-996, KIP-1071)
>   - `confluentinc/librdkafka` (`<repos>/librdkafka` — commit `8aee0d5`)
>   - `linkedin/cruise-control` (`<repos>/cruise-control` — commit `a3e8e419`, targeting Kafka `4.3.2` KRaft)
> - **Secondary Cross-Check:** *Kafka: The Definitive Guide, 2nd Edition* (split chapters in `<local-book-chapters>\`). **Conflict Rule Enforced: Code Always Wins.**
> - **Pre-Existing Learner State Preserved:** `learner_1`'s active `kafka_controllers` progress (`5 / 10` nodes mastered per `kafka-controllers-handoff.md`) remains 100% intact.

---

## 1. Ordered Learning Path & Cross-Scope Prerequisite DAG

```text
  ┌─────────────────────────────────────────────────────────────────────────┐
  │ 0. kafka_00_jvm_scala_foundations                                       │
  │    [CODE-READING FEEDER — Explicitly JVM / Java / Scala-Specific]       │
  └───────────────────────────────────┬─────────────────────────────────────┘
                                      │ (feeds code-reading mental models)
                                      ▼
  ┌─────────────────────────────────────────────────────────────────────────┐
  │ 1. kafka_01_protocol_and_record_batch                (Language-Agnostic)│
  └───────────┬───────────────────────────────┬─────────────────────────────┘
              │                               │
     ┌────────┴────────┐                      ├─────────────────────────────┐
     ▼                 ▼                      ▼                             │
  ┌──────────────────┐ ┌────────────────────┐ ┌───────────────────────────┐ │
  │ 2. kafka_02_     │ │ 3. kafka_03_       │ │ 4. kafka_05_zk_controller │ │
  │ storage_         │ │ network_purgatory_ │ │ _and_migration (3.9->4.x) │ │
  │ compaction_tiered│ │ quotas_security    │ └─────────────┬─────────────┘ │
  └────────┬─────────┘ └─────────┬──────────┘               ▼               │
           │                     │            ┌───────────────────────────┐ │
           │                     │            │ 5. kafka_06_kraft_        │◄┘
           │                     │            │ consensus_and_metadata    │
           └──────────┬──────────┴────────────┴─────────────┬─────────────┘
                      ▼                                     │
           ┌────────────────────────────────────┐           │
           │ 6. kafka_04_replication_isr_elr    │           │
           └──────────┬─────────────────────────┴───┐       │
                      │                             ▼       ▼
                      ▼                       ┌─────────────────────────────┐
           ┌────────────────────────────────┐ │ 11. kafka_11_cruise_control │
           │ 7. kafka_07_producer_          │ │ _internals (Ops Track)      │
           │ idempotence_and_eos            │ └─────────────────────────────┘
           └──────────┬─────────────────────┘
                      ▼
           ┌────────────────────────────────┐
           │ 8. kafka_08_consumers_kip848_  │
           │ and_share_groups               │
           └────┬──────────────────────┬────┘
                ▼                      ▼
  ┌───────────────────────────┐  ┌──────────────────────────────────────────┐
  │ 9. kafka_09_connect_mm2_  │  │ 10. kafka_10_librdkafka_c_internals      │
  │ and_streams               │  │     [C CLIENT TRACK — Explicitly C]      │
  └───────────────────────────┘  └──────────────────────────────────────────┘
```

### How to Start or Resume Any Scope in OpenCode
> *"Load `@knowledge-rinser` and start Mode C adaptive tutoring for `learner_1` on scope `<scope_id>`."*

---

## 2. Live MCP Scope Inventory & Quality Gate Verification

Every scope below was sequentially ingested via the live `knowledge-rinser` MCP server and verified against `kg_get_knowledge_front` and sandboxed `sim_run_rinse_report(include_30_day_compression=true)`:

| # | `scope_id` | Role & Language Policy | Active + Horizon | Edges (`PRE` / `ENC` / `CON`) | KPs | Rinsed Qs (`Flagged`) | Coherence & DAG | 4-Archetype Rinse Gate | 30d FIRe Compression (`Weak` / `Normal` / `Strong`) |
| :-: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **0** | `kafka_00_jvm_scala_foundations` | **Code-Reading Feeder** (`Java/Scala/JVM`) | `10 + 2` (`12`) | `16 / 16 / 9` (`41`) | `37` | **`111`** (`0`) | `PASS` | `PASS` (`0` bluff leaks) | `1.00x / 1.32x / 1.33x` |
| **1** | `kafka_01_protocol_and_record_batch` | Core Path (`Language-Agnostic`) | `9 + 2` (`11`) | `14 / 13 / 8` (`35`) | `31` | **`72`** (`0`) | `PASS` | `PASS` (`0` bluff leaks) | `1.00x / 1.64x / 1.70x` |
| **2** | `kafka_02_storage_compaction_tiered` | Core Path (`Language-Agnostic`) | `10 + 2` (`12`) | `16 / 14 / 9` (`39`) | `32` | **`65`** (`0`) | `PASS` | `PASS` (`0` bluff leaks) | `1.00x / 1.85x / 2.00x` |
| **3** | `kafka_03_network_purgatory_quotas_security` | Core Path (`Language-Agnostic`) | `10 + 2` (`12`) | `13 / 14 / 8` (`35`) | `36` | **`73`** (`0`) | `PASS` | `PASS` (`0` bluff leaks) | `1.00x / 1.35x / 1.43x` |
| **4** | `kafka_05_zk_controller_and_migration` | Core Path (`Language-Agnostic`) | `9 + 2` (`11`) | `16 / 17 / 8` (`41`) | `32` | **`64`** (`0`) | `PASS` | `PASS` (`0` bluff leaks) | `1.00x / 2.09x / 2.56x` |
| **5** | `kafka_06_kraft_consensus_and_metadata` | Core Path (`Language-Agnostic`) | `10 + 2` (`12`) | `14 / 17 / 10` (`41`) | `38` | **`114`** (`0`) | `PASS` | `PASS` (`0` bluff leaks) | `1.00x / 1.94x / 2.29x` |
| **6** | `kafka_04_replication_isr_elr` | Core Path (`Language-Agnostic`) | `10 + 2` (`12`) | `17 / 18 / 12` (`47`) | `38` | **`114`** (`0`) | `PASS` | `PASS` (`0` bluff leaks) | `1.00x / 2.33x / 2.00x` |
| **7** | `kafka_07_producer_idempotence_and_eos` | Core Path (`Language-Agnostic`) | `10 + 2` (`12`) | `14 / 17 / 11` (`42`) | `37` | **`79`** (`0`) | `PASS` | `PASS` (`0` bluff leaks) | `1.00x / 1.53x / 1.36x` |
| **8** | `kafka_08_consumers_kip848_and_share_groups` | Core Path (`Language-Agnostic`) | `10 + 2` (`12`) | `13 / 11 / 7` (`31`) | `29` | **`79`** (`0`) | `PASS` | `PASS` (`0` bluff leaks) | `1.00x / 1.69x / 1.60x` |
| **9** | `kafka_09_connect_mm2_and_streams` | Core Path (`Language-Agnostic`) | `9 + 2` (`11`) | `11 / 12 / 8` (`31`) | `33` | **`99`** (`0`) | `PASS` | `PASS` (`0` bluff leaks) | `1.00x / 1.69x / 1.69x` |
| **10** | `kafka_10_librdkafka_c_internals` | **C Client Track** (`C-Specific`) | `10 + 2` (`12`) | `14 / 16 / 9` (`39`) | `30` | **`60`** (`0`) | `PASS` | `PASS` (`0` bluff leaks) | `1.00x / 1.60x / 1.82x` |
| **11** | `kafka_11_cruise_control_internals` | **Autonomous Ops Track** (`Agnostic`) | `10 + 2` (`12`) | `12 / 14 / 9` (`35`) | `29` | **`58`** (`0`) | `PASS` | `PASS` (`0` bluff leaks) | `1.00x / 1.64x / 1.92x` |
| **All** | **12 Scopes** | **Full Campaign** | **`117 + 24` (`141`)** | **`170 / 179 / 108` (`457`)** | **`402`** | **`988` (`0`)** | **`12 / 12`** | **`12 / 12`** | **FIRe `<1.0` Gate Verified** |

---

## 3. Detailed Node Map Across All 12 Scopes

### Scope 0 (`Order 0` — Feeder): `kafka_00_jvm_scala_foundations`
- **Cross-Scope Prerequisites:** `[]` *(Root Code-Reading Feeder)*
- **Dynamic Floor-Breaking Node (`unexpanded`):** `jvm_nio_buffers_and_readiness`
- **Active Nodes (10):**
  - `jvm_os_page_cache_vs_heap` (`floor_boundary`, `bedrock=1`, `L2`, `0.32`) — OS Page Cache vs. 64-Bit HotSpot Heap Object Headers & Old-Gen GC
  - `jvm_jmm_volatile_and_rwlocks` (`load_bearing_basic`, `bedrock=1`, `L3`, `0.38`) — JMM `volatile` Snapshot Publication & Non-Upgradable `ReentrantReadWriteLock`
  - `jvm_nio_buffers_and_readiness` (`load_bearing_basic`, `unexpanded`, `L3`, `0.45`) — Heap vs. Direct `ByteBuffer` & Level-Triggered NIO `Selector` Readiness
  - `jvm_zerocopy_sendfile_vs_tls` (`core`, `L4`, `0.60`) — `FileChannel.transferTo` (`sendfile`) vs. `SslTransportLayer` (`SSLEngine` + 32 KiB `DirectByteBuffer`)
  - `jvm_bufferpool_and_memorypool` (`core`, `L4`, `0.64`) — Producer `BufferPool` (FIFO `Deque<Condition>`, `4.x` `INCREMENTAL` Chunks vs. Humongous GC) vs. Broker `SimpleMemoryPool`
  - `jvm_mmap_indexes_and_unmapper` (`core`, `L4`, `0.66`) — `MappedByteBuffer` Sparse Indexes, Warm-Tail 8192B Search, `LazyIndex` & `ByteBufferUnmapper` (`Unsafe.invokeCleaner`)
  - `jvm_hierarchical_timing_wheels` (`core`, `L4`, `0.70`) — `TimingWheel` + `SystemTimer` ($O(1)$ Doubly-Linked Cancel & `DelayQueue<TimerTaskList>`)
  - `jvm_selector_muting_state_machine` (`core`, `L4`, `0.72`) — 5-State `ChannelMuteState` (`OP_READ` Muting -> `TCP ZeroWindow`, `writev`, TLS Buffered-Read Spin Guard)
  - `jvm_scala_idioms_and_java_migration` (`core`, `L4`, `0.75`) — Reading `core/` Scala (`MODULE$`, `trait Logging`, By-Name `=> T` Closures, `Option[Long]` Boxing, `.asScala` Live Views) & Why 75%+ Migrated to Java
  - `jvm_event_actors_and_timeline_mvcc` (`core`, `L4`, `0.80`) — Single-Writer Event Loops (`KafkaEventQueue`, `EventAccumulator`) & `SnapshotRegistry` / `TimelineHashMap` MVCC
- **Horizon Nodes (2):** `jvm_ktls_and_io_uring_horizon`, `jvm_virtual_threads_backpressure_horizon`

### Scope 1 (`Order 1`): `kafka_01_protocol_and_record_batch`
- **Cross-Scope Prerequisites:** `["kafka_00_jvm_scala_foundations"]`
- **Dynamic Floor-Breaking Node (`unexpanded`):** `proto_varint_and_zigzag_encodings`
- **Active Nodes (9):**
  - `proto_tcp_length_framing_and_correlation` (`floor_boundary`, `bedrock=1`, `L2`, `0.32`)
  - `proto_envelope_and_interbroker_rpcs` (`load_bearing_basic`, `bedrock=1`, `L3`, `0.40`) — `ApiKeys` Registry (`0..94`), `(ApiKey, ApiVersion)` Header-Version Mapping & Tombstoned ZK RPCs
  - `proto_varint_and_zigzag_encodings` (`load_bearing_basic`, `unexpanded`, `L3`, `0.44`) — 3 Varint Conventions (`N+1` Compact vs. `N` Tag Count vs. Signed Zig-Zag)
  - `proto_apiversions_and_feature_negotiation` (`core`, `L3`, `0.55`) — 1-RTT Downgrade, `ResponseHeader v0` Pinning, KIP-584 Features & `4.x` `Produce` `minVersion=0` Spoof
  - `proto_flexible_versions_and_tagged_fields` (`core`, `L4`, `0.62`) — KIP-482 Flexible Versions, Non-Flexible `ClientId`, Tagged Fields & `"ignorable": false`
  - `proto_codegen_and_twopass_zerocopy_send` (`core`, `L4`, `0.66`) — `MessageGenerator` (`mapKey`, DoS Bounds) & Two-Pass `SendBuilder` Zero-Copy Serialization
  - `proto_recordbatch_v2_header_and_crc_scope` (`core`, `L4`, `0.68`) — 61-Byte `DefaultRecordBatch` Layout & `[21..end)` CRC-32C Scope for Zero-Rehash Offset/Epoch Assignment
  - `proto_inner_records_and_attributes_flags` (`core`, `L4`, `0.72`) — `DefaultRecord` Deltas, `Attributes` Bitmask, 7 `ControlRecordType`s & KIP-878 `DeleteHorizonFlag`
  - `proto_batch_compression_and_logvalidator` (`core`, `L4`, `0.78`) — Batch Compression, `LogValidator` `skipKeyValueIterator` & `4.x` KIP-896 Removal of Down-Conversion
- **Horizon Nodes (2):** `proto_schema_registry_external_serialization_horizon`, `proto_kip714_client_telemetry_push_horizon`

### Scope 2 (`Order 2`): `kafka_02_storage_compaction_tiered`
- **Cross-Scope Prerequisites:** `["kafka_00_jvm_scala_foundations", "kafka_01_protocol_and_record_batch"]`
- **Dynamic Floor-Breaking Node (`unexpanded`):** `store_segment_rolling_and_trimming`
- **Active Nodes (10):**
  - `store_partition_dirs_and_segment_files` (`floor_boundary`, `bedrock=1`, `L2`, `0.32`), `store_flush_watermarks_and_crash_recovery` (`load_bearing_basic`, `bedrock=1`, `L3`, `0.40`), `store_segment_rolling_and_trimming` (`load_bearing_basic`, `unexpanded`, `L3`, `0.44`)
  - `store_sparse_offset_and_time_indexes` (`0.60`), `store_txnindex_and_retention_deletion` (`0.64`), `store_compaction_triggers_and_skimpy_map` (`0.70`), `store_cleaner_execution_and_atomic_swap` (`0.76`), `store_tombstone_horizons_and_empty_batches` (`0.78`), `store_tiered_storage_lifecycle_and_reads` (`0.82`), `store_tiered_follower_bootstrap_statemachine` (`0.85`)
- **Horizon Nodes (2):** `store_compacted_tiered_storage_horizon`, `store_jbod_cordoned_dirs_horizon`

### Scope 3 (`Order 3`): `kafka_03_network_purgatory_quotas_security`
- **Cross-Scope Prerequisites:** `["kafka_00_jvm_scala_foundations", "kafka_01_protocol_and_record_batch"]`
- **Dynamic Floor-Breaking Node (`unexpanded`):** `net_connection_storms_and_rate_quotas`
- **Active Nodes (10):**
  - `net_multi_reactor_acceptor_processor` (`floor_boundary`, `bedrock=1`, `L2`, `0.34`), `net_connection_storms_and_rate_quotas` (`load_bearing_basic`, `unexpanded`, `L3`, `0.45`)
  - `net_controller_forwarding_envelope` (`0.58`), `net_request_channel_and_mute_ordering` (`0.60`), `net_sharded_fetch_session_cache` (`0.66`), `net_client_and_replication_rate_quotas` (`0.70`), `net_purgatory_shards_and_race_safety` (`0.72`), `net_controller_mutation_token_bucket` (`0.74`), `net_authn_tls_sasl_reauth_pipeline` (`0.76`), `net_kraft_standard_authorizer_aclcache` (`0.80`)
- **Horizon Nodes (2):** `net_custom_authorizer_and_rbac_horizon`, `net_mtls_principal_mapping_rotation_horizon`

### Scope 5 (`Order 4`): `kafka_05_zk_controller_and_migration`
- **Cross-Scope Prerequisites:** `["kafka_00_jvm_scala_foundations", "kafka_01_protocol_and_record_batch"]`
- **Dynamic Floor-Breaking Node (`unexpanded`):** `zkc_znodes_watches_and_multirequest`
- **Active Nodes (9):**
  - `zkc_control_plane_and_fencing_epochs` (`floor_boundary`, `bedrock=1`, `L2`, `0.32`), `zkc_znodes_watches_and_multirequest` (`load_bearing_basic`, `unexpanded`, `L3`, `0.44`)
  - `zkc_atomic_election_and_zk_write_fencing` (`0.58`), `zkc_event_thread_and_session_preemption` (`0.60`), `zkc_partition_and_replica_statemachines` (`0.66`), `zkc_per_broker_push_channels_and_ordering` (`0.70`), `zkc_cold_failover_o_partitions_reload` (`0.74`), `zkc_three_way_metadata_divergence` (`0.80`), `zkc_kip866_dual_write_migration_and_4x_removal` (`0.84`)
- **Horizon Nodes (2):** `zkc_external_zab_vs_embedded_kraft_horizon`, `zkc_zk_direct_admin_tools_deprecation_horizon`

### Scope 6 (`Order 5`): `kafka_06_kraft_consensus_and_metadata`
- **Cross-Scope Prerequisites:** `["kafka_00_jvm_scala_foundations", "kafka_01_protocol_and_record_batch", "kafka_05_zk_controller_and_migration"]`
- **Dynamic Floor-Breaking Node (`unexpanded`):** `kraft_voters_vs_broker_observers`
- **Active Nodes (10):**
  - `kraft_majority_quorum_and_log_matching` (`floor_boundary`, `bedrock=1`, `L2`, `0.34`), `kraft_voters_vs_broker_observers` (`load_bearing_basic`, `unexpanded`, `L3`, `0.45`)
  - `kraft_pull_replication_and_epoch_rpcs` (`0.60`), `kraft_kip996_prevote_and_resigned_reboot` (`0.66`), `kraft_inline_divergence_and_fetch_snapshot` (`0.70`), `kraft_hot_standby_and_metadata_transactions` (`0.74`), `kraft_kip853_dynamic_voter_reconfiguration` (`0.76`), `kraft_metadata_loader_and_atomic_image_swap` (`0.76`), `kraft_broker_heartbeat_fencing_and_shutdown` (`0.78`), `kraft_quorum_controller_speculative_mvcc` (`0.82`)
- **Horizon Nodes (2):** `kraft_combined_vs_isolated_controllers_horizon`, `kraft_multi_raft_metadata_sharding_horizon`

### Scope 4 (`Order 6`): `kafka_04_replication_isr_elr`
- **Cross-Scope Prerequisites:** `["kafka_00_jvm_scala_foundations", "kafka_01_protocol_and_record_batch", "kafka_02_storage_compaction_tiered", "kafka_03_network_purgatory_quotas_security", "kafka_06_kraft_consensus_and_metadata"]`
- **Dynamic Floor-Breaking Node (`unexpanded`):** `rep4_leader_endpoints_and_fetcher_pool`
- **Active Nodes (10):**
  - `rep4_replica_watermarks_total_order` (`floor_boundary`, `bedrock=1`, `L2`, `0.34`), `rep4_leader_endpoints_and_fetcher_pool` (`load_bearing_basic`, `unexpanded`, `L3`, `0.45`)
  - `rep4_twortt_hwm_and_delayed_ops` (`0.60`), `rep4_min_isr_gates_and_hwm_freeze` (`0.64`), `rep4_caughtup_clock_and_isr_shrink` (`0.68`), `rep4_isr_expand_and_alter_partition` (`0.72`), `rep4_rack_aware_follower_fetching` (`0.76`), `rep4_hwm_truncation_flaws_vs_leader_epoch` (`0.78`), `rep4_unclean_election_and_leader_recovery` (`0.80`), `rep4_kip966_elr_and_clean_shutdown_proof` (`0.84`)
- **Horizon Nodes (2):** `rep4_witness_replicas_and_stretch_clusters_horizon`, `rep4_diskless_object_storage_replication_horizon`

### Scope 7 (`Order 7`): `kafka_07_producer_idempotence_and_eos`
- **Cross-Scope Prerequisites:** `["kafka_00_jvm_scala_foundations", "kafka_01_protocol_and_record_batch", "kafka_04_replication_isr_elr"]`
- **Dynamic Floor-Breaking Node (`unexpanded`):** `prod_accumulator_and_sender_callbacks`
- **Active Nodes (10):**
  - `prod_send_pipeline_and_timeout_budget` (`floor_boundary`, `bedrock=1`, `L2`, `0.34`), `prod_accumulator_and_sender_callbacks` (`load_bearing_basic`, `unexpanded`, `L3`, `0.45`)
  - `prod_builtin_adaptive_sticky_partitioner` (`0.60`), `prod_idempotence_and_5batch_dedup_window` (`0.66`), `prod_out_of_order_seq_and_kip360_bump` (`0.70`), `prod_txn_coordinator_and_epoch_fencing` (`0.72`), `prod_ctp_offsets_and_kip447_scalability` (`0.78`), `prod_twophase_markers_and_lso_isolation` (`0.80`), `prod_kip890_part1_verification_guard` (`0.82`), `prod_kip890_tv2_implicit_add_and_epoch_bump` (`0.86`)
- **Horizon Nodes (2):** `prod_kip939_external_2pc_horizon`, `prod_cross_cluster_transactional_bounds_horizon`

### Scope 8 (`Order 8`): `kafka_08_consumers_kip848_and_share_groups`
- **Cross-Scope Prerequisites:** `["kafka_00_jvm_scala_foundations", "kafka_01_protocol_and_record_batch", "kafka_04_replication_isr_elr", "kafka_07_producer_idempotence_and_eos"]`
- **Dynamic Floor-Breaking Node (`unexpanded`):** `cons_poll_liveness_and_offset_reset_semantics`
- **Active Nodes (10):**
  - `cons_partition_cursor_vs_record_queue_model` (`floor_boundary`, `bedrock=1`, `L2`, `0.32`), `cons_poll_liveness_and_offset_reset_semantics` (`load_bearing_basic`, `unexpanded`, `L3`, `0.44`)
  - `cons_classic_barrier_join_sync_protocol` (`0.60`), `cons_eager_vs_cooperative_and_static_members` (`0.66`), `cons_kip848_async_client_and_heartbeat_rpc` (`0.72`), `cons_eventsourced_coordinator_runtime` (`0.74`), `cons_classic_to_kip848_online_migration` (`0.76`), `cons_kip848_target_vs_current_reconciliation` (`0.80`), `cons_kip932_share_partition_record_locks` (`0.82`), `cons_share_coordinator_state_persistence` (`0.84`)
- **Horizon Nodes (2):** `cons_share_groups_vs_transactions_horizon`, `cons_push_webhooks_vs_pull_longpoll_horizon`

### Scope 9 (`Order 9`): `kafka_09_connect_mm2_and_streams`
- **Cross-Scope Prerequisites:** `["kafka_00_jvm_scala_foundations", "kafka_02_storage_compaction_tiered", "kafka_07_producer_idempotence_and_eos", "kafka_08_consumers_kip848_and_share_groups"]`
- **Dynamic Floor-Breaking Node (`unexpanded`):** `pipe_copartitioning_and_repartition_topics`
- **Active Nodes (9):**
  - `pipe_stateless_client_vs_stateful_runtime` (`floor_boundary`, `bedrock=1`, `L2`, `0.34`), `pipe_copartitioning_and_repartition_topics` (`load_bearing_basic`, `unexpanded`, `L3`, `0.45`)
  - `pipe_connect_herder_and_internal_logs` (`0.62`), `pipe_streams_time_sync_and_rocksdb_changelogs` (`0.68`), `pipe_connect_cooperative_rebalance_and_eos` (`0.70`), `pipe_mm2_offset_syncs_and_checkpoint_translation` (`0.74`), `pipe_streams_standby_tasks_and_state_updater` (`0.74`), `pipe_streams_iqv2_and_kip1071_streams_group` (`0.80`), `pipe_streams_eos_v2_and_transactional_rocksdb` (`0.82`)
- **Horizon Nodes (2):** `pipe_broker_native_mirror_coordinator_horizon`, `pipe_embedded_streams_vs_flink_cluster_horizon`

### Scope 10 (`Order 10` — C Client Track): `kafka_10_librdkafka_c_internals`
- **Cross-Scope Prerequisites:** `["kafka_01_protocol_and_record_batch", "kafka_07_producer_idempotence_and_eos", "kafka_08_consumers_kip848_and_share_groups"]`
- **Dynamic Floor-Breaking Node (`unexpanded`):** `rdk_op_envelopes_and_priority_queues`
- **Active Nodes (10):**
  - `rdk_c_lifetime_and_intrusive_refcounts` (`floor_boundary`, `bedrock=1`, `L2`, `0.35`), `rdk_op_envelopes_and_priority_queues` (`load_bearing_basic`, `unexpanded`, `L3`, `0.46`)
  - `rdk_actor_thread_topology_and_logical_coords` (`0.62`), `rdk_nonblocking_wakeup_and_iovec_transport` (`0.66`), `rdk_producer_msgflags_and_iovec_splicing` (`0.70`), `rdk_counter_backpressure_and_broker_batching` (`0.72`), `rdk_consumer_zerocopy_and_refcnt_pinning` (`0.74`), `rdk_prefetch_flow_control_and_seek_barriers` (`0.78`), `rdk_idempotence_wrap_and_resumable_txns` (`0.80`), `rdk_twostage_offsets_and_kip848_reconcile` (`0.82`)
- **Horizon Nodes (2):** `rdk_ffi_event_api_bindings_horizon`, `rdk_kip932_c_share_consumer_horizon`

### Scope 11 (`Order 11` — Autonomous Ops Track): `kafka_11_cruise_control_internals`
- **Cross-Scope Prerequisites:** `["kafka_00_jvm_scala_foundations", "kafka_03_network_purgatory_quotas_security", "kafka_04_replication_isr_elr", "kafka_06_kraft_consensus_and_metadata"]`
- **Dynamic Floor-Breaking Node (`unexpanded`):** `cc_metric_scopes_and_sample_store`
- **Active Nodes (10):**
  - `cc_partition_count_skew_vs_4d_load` (`floor_boundary`, `bedrock=1`, `L2`, `0.34`), `cc_metric_scopes_and_sample_store` (`load_bearing_basic`, `unexpanded`, `L3`, `0.45`)
  - `cc_partition_cpu_attribution_and_ols` (`0.64`), `cc_cyclic_windows_extrapolation_and_gen` (`0.68`), `cc_clustermodel_relocation_physics` (`0.74`), `cc_hard_vs_soft_goals_and_provisioning` (`0.76`), `cc_sequential_goal_cascade_and_veto` (`0.78`), `cc_three_phase_executor_and_strategies` (`0.78`), `cc_anomaly_priority_and_self_healing_guards` (`0.80`), `cc_aimd_concurrency_and_safe_rollback` (`0.82`)
- **Horizon Nodes (2):** `cc_brokerset_blast_radius_isolation_horizon`, `cc_tiered_storage_rebalance_cost_horizon`

---

## 4. Key `CONTRASTS_WITH` Engineering Axes Across the Curriculum (`108` Persisted Contrast Edges)

1. **ZooKeeper Control Plane (`kafka_05`) vs. KRaft Control Plane (`kafka_06`):**
   - External mutable ZNode tree (`ZAB`) + cold $O(\text{partitions})$ failover znode reload + per-broker unbounded push queues (`LeaderAndIsr` / `UpdateMetadata` / `StopReplica` -> 3-way split-brain) **vs.** self-managed pull-based Raft log (`__cluster_metadata-0`) + hot-standby MVCC `TimelineHashMap` ($O(1)$ `claim()` failover) + broker observer `Fetch`/`FetchSnapshot` pull + `BrokerHeartbeat` fencing/controlled shutdown (`lowestActiveOffset >= controlledShutdownOffset`).
2. **Standard Push-Based Raft (`AppendEntries`) vs. KIP-595 Pull-Based KRaft (`Fetch` / `FetchSnapshot`) (`kafka_06`):**
   - Leader-pushed heartbeats & step-back `nextIndex` probing **vs.** follower-pulled zero-copy `Fetch` + `BeginQuorumEpoch` instant election discovery + `checkQuorumTimer` (`1.5 * fetchTimeoutMs`) leader self-fencing + one-shot `validateOffsetAndEpoch` (`DivergingEpoch` / `SnapshotId`) + `4.x` KIP-996 `ProspectiveState` Pre-Vote.
3. **HWM Truncation vs. Leader Epoch Truncation & Classic ISR vs. KIP-966 `ELR` (`kafka_04`):**
   - 2-RTT follower HWM lag causes silent data loss or divergent tails under local-HWM truncation **vs.** `(epoch -> startOffset)` `LeaderEpochFileCache` deterministic truncation (`4.x` inline `FetchResponse.DivergingEpoch` with 0 extra RTT).
   - Classic ISR refuses to shrink to `[]` (stranding partitions or risking unclean data loss when `min.insync.replicas` freezes HWM) **vs.** KIP-966 `ELR` preserving clean-shutdown evicted replicas (verified via `.kafka_cleanshutdown` `PreviousBrokerEpoch`) while allowing `ISR = []` for zero-data-loss failover.
4. **Data Transfer Paths — Plaintext `sendfile` vs. TLS `SSLEngine` vs. KIP-405 Tiered Storage (`kafka_00`, `kafka_02`):**
   - Plaintext `FileChannel.transferTo` (`sendfile`, 0 JVM copies, requires `FileRecords.readFailure` re-read to distinguish disk `EIO` from broken pipe) **vs.** TLS `SslTransportLayer` (32 KiB off-heap `DirectByteBuffer` + user-space `SSLEngine.wrap`) **vs.** Tiered Storage `DelayedRemoteFetch` (async heap `InputStream` sacrificing zero-copy to isolate the OS page cache from historical backfill scans).
5. **Three Incompatible Varint Conventions & `mmap` vs. Unmapped Indexes (`kafka_01`, `kafka_02`):**
   - KIP-482 `COMPACT_*` unsigned `N+1` varint **vs.** `TAGGED_FIELDS` unsigned `N` varint **vs.** `DefaultRecord` signed Zig-Zag varint (`-1` = `null`).
   - Pre-allocated 10 MiB `mmap` `.index`/`.timeindex` (`LazyIndex` + warm-tail 8192B binary search + `Unsafe.invokeCleaner` unmap) **vs.** lazy unmapped `FileChannel` `.txnindex` (absent on disk unless aborted transactions exist).
6. **Classic `JoinGroup`/`SyncGroup` vs. KIP-848 `ConsumerGroupHeartbeat` vs. KIP-932 Share Groups (`kafka_08`):**
   - Classic stop-the-world / 2-barrier client-leader assignment on the caller's `poll()` thread **vs.** KIP-848 2-thread `AsyncKafkaConsumer` + zero-barrier event-sourced `GroupCoordinatorShard` (`TimelineHashMap` optimistic writes, Group Epoch -> Target Assignment -> async per-member reconciliation) **vs.** KIP-932 `SharePartition` (`N > P` multi-consumer sharing of one partition via 30s per-record acquisition locks and `cleanup.policy=delete` `__share_group_state`).
7. **EOS v1 & Transaction V0/V1 vs. EOS v2 (KIP-447) & KIP-890 `TV2` (`kafka_07`, `kafka_09`):**
   - Producer-per-partition `transactional.id` + explicit client `AddPartitionsToTxn`/`AddOffsetsToTxn` RTTs + static epoch across transactions (vulnerable to late-retry hanging transactions) + RocksDB wipe-on-abort **vs.** 1 thread-producer (`ConsumerGroupMetadata` fencing) + `4.x` `TV2` implicit broker partition addition + per-transaction `producerEpoch` bump in `EndTxn` v5 + `4.x` KIP-892 `RocksDBTransactionBuffer`.
8. **`librdkafka` C Actor Runtime vs. Java `kafka-clients` (`kafka_10` vs. `kafka_00`/`07`/`08`):**
   - Dedicated OS thread per broker + `RD_KAFKA_LOGICAL` coordinator threads + `rk_curr_msgs.{cnt,size}` counter backpressure + broker-thread framing/compression + refcounted `rkbuf` zero-copy aliasing (`rd_kafka_message_destroy` pinning hazard) + two-stage `offset_store`/`offset_commit` **vs.** Java's single `Sender` NIO selector + caller-thread `BufferPool` slab serialization + GC-managed deserialized `ConsumerRecord`s + single-stage auto-commit.
9. **Cruise Control Relocation Physics & Hard vs. Soft Goal Cascade (`kafka_11`):**
   - `LEADERSHIP_MOVEMENT` (shifts **only `NW_OUT` + $\Delta\text{CPU}$**, `0` disk/inbound shift, 0 bytes copied; blind to KIP-392 follower fetching) **vs.** `INTER_BROKER_REPLICA_MOVEMENT` (shifts all 4 resources + full network log copy + `Optional.empty()` rollback) **vs.** `INTRA_BROKER_REPLICA_MOVEMENT` (per-JBOD `DISK` only via `alterReplicaLogDirs`).
   - Hard Goals (`OptimizationFailureException` abort, native replica moves, 1-window gate, `actionAcceptance` veto over all lower goals) **vs.** Soft Goals (best-effort, `_immigrantReplicas`-only self-healing, `2.5x` anomaly band).

---

## 5. Master Code-vs-Book & `3.9.2`-vs-`4.x` Discrepancy Registry (Code Always Wins)

| # | Book Citation (*Definitive Guide, 2nd Ed.*) | Book Claim | Authoritative Code Truth (`apache/kafka` `3.9.2` & `trunk` `4.x`) | Scope(s) |
| :-: | :--- | :--- | :--- | :--- |
| **1** | Ch. 6, PDF p.258 | `LogCleaner` only reads *clean* segments and copies records whose key *does not exist* in the offset map. | **Critical algorithmic error.** `Cleaner.doClean` (`Cleaner.java:192–200, 603–626`) cleans **`[0, endOffset)` (both clean AND mapped dirty segments)** and retains records where **`record.offset() >= foundOffset`**. | `kafka_02` |
| **2** | Ch. 6, PDF p.256–258 | `log.cleaner.enabled` starts a `LogCleanerManager` thread; $\ge 1$ full segment must fit in `SkimpyOffsetMap`; null keys fail compaction; `delete.and.compact` policy. | Config is **`log.cleaner.enable`** (`@Deprecated` for removal in `4.1+`); `LogCleanerManager` is a **passive lock-guarded state machine** (not a thread); `SkimpyOffsetMap` **partially maps** dirty segments at `RecordBatch` granularity (KIP-207); stray null keys increment `invalidMessage` and drop without failing; syntax is **`cleanup.policy=compact,delete`**. | `kafka_02` |
| **3** | Ch. 6, PDF p.252–260 | Lists 4 attribute flags in `RecordBatch` v2 and only 2 control record types (`0=abort, 1=commit`). | `Attributes` bit 6 (`0x40`, **KIP-878 `DeleteHorizonFlag`**) stores `deleteHorizonMs` in `BaseTimestamp` on Pass 1; `ControlRecordType` defines **7 types** (`0..6`: `ABORT`, `COMMIT`, `LEADER_CHANGE`, `SNAPSHOT_HEADER`, `SNAPSHOT_FOOTER`, `KRAFT_VERSION`, `KRAFT_VOTERS`). | `kafka_01`, `kafka_02` |
| **4** | Ch. 6, PDF p.227, 242, 254 | KRaft uses a `"MetadataFetch"` API; 61 APIs exist; brokers down-convert v2 batches to v0/v1 for old consumers. | **No `MetadataFetch` API exists** — KRaft uses standard **`Fetch` (`apiKey=1`) + `FetchSnapshot` (`apiKey=59`)**. `ApiKeys` has `89` (`3.9.2`) / `95` (`4.x`) IDs. In `4.x`, **v0/v1 down-conversion is completely deleted** (KIP-896), and `Produce` `minVersion=0` is spoofed on broker `ApiVersionsResponse` (`KAFKA-18659`) while rejecting `v0–v2`. | `kafka_01`, `kafka_06` |
| **5** | Ch. 6, PDF p.223–224, 230 & Ch. 7, p.268–271 | Failover picks "simply the next replica"; ZK election is 2 separate ops; `default.replication.factor=3`; `unclean.leader.election.enable` is broker-only; `replica.selector.class` defaults to `LeaderSelector`. | Failover picks **first live replica from index 0 of `replicas` in `ISR` (or `ELR`)**; ZK election uses one atomic `MultiRequest` + `CheckOp("/controller_epoch")` fencing **at ZooKeeper itself**; **`REPLICATION_FACTOR_DEFAULT = 1`**; `unclean.leader.election.enable` is a dynamic **per-topic** config; `replica.selector.class` defaults to **`null`** (no `LeaderSelector` class exists); `FUTURE_LOCAL_REPLICA_ID = -3`; **KIP-966 `ELR`** solves the last-standing-ISR trap. | `kafka_04`, `kafka_05` |
| **6** | Ch. 11, PDF p.434–479 | ZK `AclAuthorizer` / `SimpleAclAuthorizer`; `OAUTHBEARER` is unsecured/non-prod; SCRAM/Tokens require ZK; `InitProducerId` requires `Cluster:IdempotentWrite`; all post-handshake TLS key updates rejected. | `StandardAuthorizer` stores ACLs in `__cluster_metadata` (+ CIDR host ACLs in `4.x`); `OAUTHBEARER` ships production OIDC/JWKS (KIP-768 + KIP-1139 JWT assertions in `4.x`); SCRAM/Tokens live in `__cluster_metadata`; `InitProducerId` accepts **`Topic:Write`** (KIP-679); **TLS 1.3 `KeyUpdate` is allowed** (`<1.3` renegotiation rejected). | `kafka_03` |
| **7** | Ch. 3, PDF p.102, 103, 109, 124 | Producer callbacks run in the *"producer's main thread"*; `acks=1` default; `linger.ms=0`; `DefaultPartitioner` / `UniformStickyPartitioner`. | **Factually wrong thread:** callbacks execute on the background **`Sender` I/O thread** (`KafkaProducer.java:1135`); **`acks=all` + `enable.idempotence=true`** are default (KIP-679; `4.x` throws `ConfigException` if `max.in.flight > 5`); **`linger.ms=5`** in `4.x` (KIP-1030); legacy partitioners replaced by CFT queue-weighted **`BuiltInPartitioner` (KIP-794)** and deleted in `4.x`. | `kafka_07` |
| **8** | Ch. 8, PDF p.298, 309, 322–323 | `OutOfOrderSequence` ignored with gaps; `transaction.timeout.ms` defaults to 15m; `AddOffsetsToTxn` sends offsets to `TransactionCoordinator` which commits to `GroupCoordinator`. | `OutOfOrderSequence` triggers **KIP-360 client epoch bump + seq 0 reset**; client `transaction.timeout.ms = 1m` (`15m` is broker `transaction.max.timeout.ms`); `AddOffsetsToTxn` carries **zero offsets** — **the producer client itself** sends `TxnOffsetCommit` to `GroupCoordinator`! In `4.x` `TV2` (KIP-890 Part 2), client skips `AddPartitionsToTxn`/`AddOffsetsToTxn` completely and `EndTxn` v5 bumps `producerEpoch` on every commit/abort; KIP-939 adds external 2PC. | `kafka_07` |
| **9** | Ch. 4, p.145–163 & Ch. 9/10/14 | `session.timeout.ms=10s`; Classic single-thread consumer only; regex always fetches all-topic metadata client-side; no per-record queue acks; MM2 EOS in draft; Streams `exactly_once` (`EOS_V1`) & blocking restore. | `session.timeout.ms=45s` (KIP-735); **KIP-848** 2-thread `AsyncKafkaConsumer` + server-side RE2J regex (`4.x`); `auto.offset.reset=by_duration` (`4.x`); **KIP-932 Share Groups** add per-record locks/acks; **KIP-618** Connect/MM2 EOS shipped; `EOS_V1` deleted in `4.x` (`exactly_once_v2` only); **KIP-869** `DefaultStateUpdater`, **KIP-892** `RocksDBTransactionBuffer`, & **KIP-1071** `StreamsGroup`. | `kafka_08`, `kafka_09` |
| **10** | Cruise Control vs. Kafka `3.9`/`4.x` | Legacy Cruise Control docs reference `zookeeper.connect`, `/admin/reassign_partitions`, and `kubernetes.mode=true`. | `cruise-control` `HEAD` builds on **Kafka `4.3.2` with 100% ZK removal** (`alterPartitionReassignments`, `electLeaders`, `incrementalAlterConfigs`); `Admin.describeTopics` lacks failed-JBOD `offlineReplicas` (retaining `MetadataClient`); CC assumes `FOLLOWER_BYTES_OUT = 0` (under-modeling KIP-392 follower fetching); Java 17+ makes cgroup v1 `kubernetes.mode=true` obsolete/broken on cgroups v2. | `kafka_11` |
