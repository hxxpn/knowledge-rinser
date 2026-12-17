# `confluentinc/librdkafka` C Internals Inventory

## 1. Threading & Shared-Nothing Message Passing (`rdkafka.c`, `rdkafka_broker.c`, `rdkafka_op.c`, `rdkafka_queue.c`)
- **Thread Topology per `rd_kafka_t`:**
  1. **`rdk:main` (`rd_kafka_thread_main`, `rdkafka.c:2076–2158`):** Serves `rk->rk_ops`, fires `rd_kafka_timers_run()` (metadata refresh, stats, PID/txn timeouts), drives `rd_kafka_cgrp_serve()` and `rdkafka_txnmgr.c`, and parses `MetadataResponse`.
  2. **Per-Broker Threads (`rd_kafka_broker_thread_main`, `rdkafka_broker.c:5499–5950`):**
     - 1 `RD_KAFKA_INTERNAL` (`:0/internal`, `nodeid=-1`) owning unassigned `rkt_ua` / leaderless toppars.
     - $B_{\text{boot}}$ `RD_KAFKA_CONFIGURED` bootstrap threads (decommissioned after cluster discovery).
     - $N$ `RD_KAFKA_LEARNED` persistent broker threads (1 TCP/TLS/SASL socket per broker; `sparse.connections=true` disconnects idle sockets).
     - 0–2 `RD_KAFKA_LOGICAL` coordinator threads (`rkcg_coord` & `rk_eos.txn_coord`), isolating `JoinGroup`/`ConsumerGroupHeartbeat`/`OffsetCommit`/`EndTxn` from `FetchRequest` head-of-line blocking!
  3. **Optional `rdk:bg` (`rdkafka_background.c`):** Drains `rk->rk_background.q` if `background_event_cb` is enabled.
  4. **Application Thread(s):** Call `rd_kafka_producev`, `rd_kafka_poll`, `rd_kafka_consumer_poll`, `rd_kafka_flush`.
- **`rd_kafka_op_t` & `rd_kafka_q_t`:**
  - `rd_kafka_op_t` (`rdkafka_op.h:62`): Tagged union with priority (`NORMAL`, `MEDIUM`, `HIGH`, `FLASH` sorted via `TAILQ_INSERT_SORTED`), monotonic barrier epoch `rko_version` (stale ops `< rktp_version` are silently dropped on pop!), and `rko_replyq` for actor RPC (`rd_kafka_op_req`).
  - `rd_kafka_q_t` (`rdkafka_queue.h:62`): `mtx_t` + `cnd_t` + `TAILQ` + recursive **queue forwarding (`rkq_fwdq` via `rd_kafka_q_fwd_set0`)** + optional OS wakeup pipe/socket (`rkq_qio`) on `0 -> 1` transitions so POSIX `poll(pfd, 2)` / Win32 `WSAWaitForMultipleEvents` wakes broker threads with zero spin.
  - `rd_kafka_poll_set_consumer` forwards `rk->rk_rep` -> `rkcg->rkcg_q`, merging rebalance/error/offset callbacks with fetched messages (`rd_kafka_consumer_poll` executes callbacks transparently and returns `OP_FETCH` as `rd_kafka_message_t *`).

## 2. C Memory Ownership, Scatter-Gather Buffers & Refcounting (`rdkafka_msg.c`, `rdbuf.c`, `rdkafka_msgset_reader.c`)
- **Producer Ownership Flags (`RD_KAFKA_MSG_F_*`):**
  - `RD_KAFKA_MSG_F_COPY` (`0x2`): Single `rd_malloc(sizeof(rd_kafka_msg_t) + payload_len + key_len)` copying payload+key inline after the struct header.
  - `RD_KAFKA_MSG_F_FREE` (`0x1`): Zero-copy transfer; `librdkafka` calls `rd_free(rkm_payload)` inside `rd_kafka_msg_destroy()` after `dr_msg_cb` fires (`COPY | FREE` returns `EINVAL`).
  - `msgflags == 0` (Zero-Copy Loan): `rkm_payload` aliases caller memory without freeing; caller MUST keep buffer alive until `dr_msg_cb` fires via `rd_kafka_poll()`.
  - `RD_KAFKA_MSG_F_BLOCK` (`0x4`): Blocks on `rk_curr_msgs.cnd` up to `max.block.ms` instead of returning `RD_KAFKA_RESP_ERR__QUEUE_FULL`.
- **Scatter-Gather `rd_buf_t` / `rd_slice_t` & `message.copy.max.bytes`:**
  - Uncompressed `ProduceRequest` payloads `> message.copy.max.bytes` (`65535` default, or `0`) use `rd_kafka_buf_push0` to splice a zero-copy `rd_segment_t` pointing straight to `rkm_payload`, gathered by kernel `sendmsg()` (`iovec`) / `WSASend()`.
- **Consumer Zero-Copy `FetchResponse` & Refcount Pinning Hazard:**
  - Uncompressed `OP_FETCH` ops embed `rd_kafka_msg_t` (`container_of` via `rd_kafka_message2rko`) whose `rkm_payload`/`rkm_key` point directly inside the network `rd_kafka_buf_t *rkbuf` (or decompressed shadow `rkbufz`), incrementing `rkbuf->rkbuf_refcnt` (`rd_kafka_buf_keep`).
  - **Memory Pinning Hazard:** Forgetting `rd_kafka_message_destroy()` on even **one** `rd_kafka_message_t` keeps `rkbuf_refcnt > 0` and pins the entire multi-megabyte `FetchResponse` buffer on the C heap!

## 3. Producer Batching, Backpressure, Idempotence & Transactions (`rdkafka_partition.c`, `rdkafka_idempotence.c`, `rdkafka_txnmgr.c`)
- **Two-Dimensional Counter Backpressure:** Atomic `rk_curr_msgs.{cnt, size}` checked against `queue.buffering.max.messages` (`100,000`) and `queue.buffering.max.kbytes` (`1 GiB`) — unlike Java's fixed 32 MiB `BufferPool` slab arena, `librdkafka` defers `RecordBatch` v2 framing, hardware CRC32C, and LZ4/Zstd compression off the application thread onto the per-broker thread!
- **Ordering (`msgid`) & Retries:** `rd_kafka_toppar_enq_msg` stamps monotonic 64-bit `msgid` into `rktp_msgq` -> broker-private `rktp_xmit_msgq` (`linger.ms=5`, `batch.size=1MB`, `batch.num.messages=10000`). Retries (`rd_kafka_retry_msgq`) re-insert failed batches into `rktp_xmit_msgq` sorted by `msgid`.
- **Idempotence (`rdkafka_idempotence.c`):** `RD_KAFKA_IDEMP_MAX_INFLIGHT = 5`; maps `(msgid - epoch_base_msgid) & INT32_MAX` to 31-bit wire `BaseSequence`. Handles `DUPLICATE_SEQUENCE_NUMBER` as ack; handles `OUT_OF_ORDER_SEQUENCE_NUMBER` / truncated `UNKNOWN_PRODUCER_ID` via KIP-360 `DRAIN_BUMP` (drains `inflight_toppar_cnt == 0`, bumps epoch via `InitProducerId`, resets `epoch_base_msgid`).
- **Transactions (`rdkafka_txnmgr.c`):** Dedicated `txn_coord` logical broker; **resumable timeout-bounded blocking APIs** (`txn_curr_api` lets callers re-invoke `rd_kafka_commit_transaction` after `ERR__TIMED_OUT`); holds `ProduceRequest`s until `AddPartitionsToTxn` completes (`RD_KAFKA_TOPPAR_F_IN_TXN`), sends `TxnOffsetCommit` to group coordinator, flushes, and sends `EndTxn`.

## 4. Consumer Prefetching, Queue Forwarding, Two-Stage Offsets & Classic/KIP-848/KIP-932 (`rdkafka_fetcher.c`, `rdkafka_cgrp.c`, `rdkafka_offset.c`)
- **Background Prefetching & Forwarding Flow Control:** Broker threads continuously prefetch into `rktp_fetchq` -> forwarded via `rkq_fwdq` to `rkcg_q`. Because `rd_kafka_q_len`/`size` follow `rkq_fwdq`, `queued.min.messages` (`100k`) and `queued.max.messages.kbytes` (`64 MiB`) act across the destination `rkcg_q` (backing off partitions for `fetch.queue.backoff.ms=1000` when full).
- **Seek/Revoke Epoch Barriers:** `rd_kafka_toppar_op_version_bump()` increments `rktp_version` and injects a `PRIO_FLASH` `RD_KAFKA_OP_BARRIER`, purging stale pre-seek/pre-revoke `OP_FETCH` ops already sitting in `rkcg_q`.
- **Two-Stage Offset Management (`rdkafka_offset.c`):** Decouples in-memory `rktp_stored_pos` (`enable.auto.offset.store`, `rd_kafka_offset_store()`) from periodic `rdk:main` `OffsetCommitRequest` (`enable.auto.commit`), enabling at-least-once processing with background auto-commits!
- **Consumer Group FSMs on `rdk:main` (`rdkafka_cgrp.c`):**
  - Classic (`JoinGroup`/`SyncGroup`, eager `rd_kafka_assign` vs cooperative `rd_kafka_incremental_[un]assign`, background `HeartbeatRequest` + `max.poll.interval.ms` `ts_poll` check).
  - **KIP-848 (`group.protocol=consumer`):** Client-generated UUIDv4 `MemberId`, delta-compressed `ConsumerGroupHeartbeat`, 3-list reconciliation (`current`, `target`, `next_target`) blocking on unknown `TopicId` metadata and strictly sequencing revocations -> immediate heartbeat -> additions.
  - Preview **KIP-932 (`rdkafka_share.c`)** share consumer support.
