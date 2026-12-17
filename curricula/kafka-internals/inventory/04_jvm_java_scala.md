# Load-Bearing JVM, OS–JVM Boundary, Java, and Scala Mechanisms in Apache Kafka (`3.9` vs. `trunk`)

## 1. OS Page Cache, Memory-Mapped Files & Zero-Copy I/O on the JVM

### 1.1 Zero-Copy Send Path (`FileChannel.transferTo` / `sendfile`) vs. TLS User-Space Encryption (`SSLEngine`)
- **Files:**
  - `clients/src/main/java/org/apache/kafka/common/record/internal/FileRecords.java` (`3.9`: `common/record/FileRecords.java`)
  - `clients/src/main/java/org/apache/kafka/common/record/internal/RecordsSend.java` & `DefaultRecordsSend.java`
  - `clients/src/main/java/org/apache/kafka/common/network/TransferableChannel.java`
  - `clients/src/main/java/org/apache/kafka/common/network/PlaintextTransportLayer.java` (lines 212–221)
  - `clients/src/main/java/org/apache/kafka/common/network/SslTransportLayer.java` (lines 94–98, 252–255, 844–873, 1157–1242)
  - `clients/src/main/java/org/apache/kafka/common/network/SslNetWriteBuffer.java`
- **Mechanics:**
  - Plaintext `Fetch`: `FileRecords.writeTo` -> `PlaintextTransportLayer.transferFrom` -> `fileChannel.transferTo(position, count, socketChannel)` -> Linux `sendfile64(2)` (DMA Disk -> OS Page Cache -> NIC TX Ring; 0 user-space copies, 0 heap buffers, 2 context switches). Note: `SocketChannel` must NOT be wrapped in a custom decorator or JDK `FileChannelImpl.transferTo` (`target instanceof SelChImpl`) silently degrades to a user-space copy loop.
  - TLS `Fetch`: `javax.net.ssl.SSLEngine` encrypts in JVM user space (`sslEngine.wrap`), breaking `sendfile`. `SslTransportLayer.transferFrom` allocates a lazy 32 KiB `DirectByteBuffer` (`fileChannelBuffer`) per connection to avoid JDK's extra temporary `DirectByteBuffer -> heapBuf` copy inside `sun.nio.ch.IOUtil`, encrypts into heap `SslNetWriteBuffer` (~16 KiB), and unmaps `fileChannelBuffer` deterministically on close via `ByteBufferUnmapper.unmap`.
  - Failure Mode: `PlaintextTransportLayer.distinguishesFileReadFailures() == false` because `sendfile` combines disk read + socket write in one syscall; in `trunk`, `FileRecords.readFailure` explicitly re-reads into a 32 KiB buffer off-thread on `IOException` to distinguish broken client sockets from JBOD disk `EIO` failures.

### 1.2 Memory-Mapped Sparse Indexes (`MappedByteBuffer` / `mmap`), Warm-Tail Search & `ByteBufferUnmapper`
- **Files:**
  - `storage/src/main/java/org/apache/kafka/storage/internals/log/AbstractIndex.java`, `OffsetIndex.java` (8B entries: 4B relativeOffset + 4B physical position), `TimeIndex.java` (12B entries: 8B timestamp + 4B relativeOffset), `LazyIndex.java`
  - `clients/src/main/java/org/apache/kafka/common/utils/internals/ByteBufferUnmapper.java` (`3.9`: `common/utils/ByteBufferUnmapper.java`)
- **Mechanics:**
  - Off-heap packed binary structs mapped via `FileChannel.map(READ_WRITE)`. Readers call `mmap().duplicate()` under `remapLock.readLock()` for lock-free concurrent binary search without `read(2)` syscalls or JVM object headers.
  - **Warm-Tail Binary Search (`warmEntries = 8192 / entrySize`):** Standard binary search shifts pivot pages when an index grows (e.g., 12 -> 13 pages), touching cold middle pages evicted by OS LRU and triggering synchronous **major page faults** (>1s disk stalls). Splitting search at the last 8192 bytes (<= 3 x 4 KiB OS pages) keeps active tail lookups 100% resident in OS page cache.
  - **`LazyIndex`:** Defers `mmap(2)` until first lookup via double-checked locking to prevent multi-minute broker startup stalls and Linux `vm.max_map_count` (`65530` default) VMA exhaustion.
  - **`ByteBufferUnmapper`:** JDK omits `MappedByteBuffer.unmap()` to prevent use-after-unmap `SIGSEGV` (JDK-4724038). Kafka binds `Unsafe.invokeCleaner(ByteBuffer)` via `MethodHandle` (`trunk`; `3.9` also had Java 8 `Cleaner.clean()`) guarded by exclusive `remapLock.writeLock()` to avoid GC safepoint `munmap` stalls (`KAFKA-4614`) and Windows `MapViewOfFile` file-locking `IOException` on resize/delete.

### 1.3 OS Page Cache vs. JVM Heap & `BufferPool` / `MemoryPool`
- **Files:**
  - `clients/src/main/java/org/apache/kafka/clients/producer/internals/BufferPool.java` (`trunk` adds `AllocationMode.INCREMENTAL` / `allocateChunks`!)
  - `clients/src/main/java/org/apache/kafka/common/memory/MemoryPool.java`, `SimpleMemoryPool.java`, `GarbageCollectedMemoryPool.java` (`3.9`), `raft/.../BatchMemoryPool.java`
- **Mechanics:**
  - OS Page Cache avoids 2x–4x 64-bit HotSpot object-header bloat (12–16B header + references), avoids G1GC/ZGC Old-Gen marking/evacuation, preserves warm cache across JVM restarts, and enables `sendfile`.
  - Producer `BufferPool` recycles fixed `poolableSize` (`batch.size`) heap `ByteBuffer`s in `Deque<ByteBuffer> free`, uses a FIFO `Deque<Condition> waiters` (one `Condition` per blocked thread to prevent thundering herd & large-request starvation), allocates `ByteBuffer.allocate` *outside* `lock.unlock()`, and in `trunk` chunks oversized batches (`AllocationMode.INCREMENTAL`) to prevent G1GC Humongous Allocations ($\ge 50\%$ of `G1HeapRegionSize`).
  - Broker `SimpleMemoryPool` (`queued.max.bytes`) uses lock-free `AtomicLong` CAS accounting (no free-list because request sizes vary wildly) to return `null` when full, triggering `Selector` `OP_READ` muting.

## 2. Java NIO Non-Blocking Multiplexing
- **Files:** `Selector.java`, `KafkaChannel.java`, `NetworkReceive.java`, `NetworkSend.java`, `ByteBufferSend.java`, `SocketServer.scala` (`Acceptor` + `Processor`).
- **Mechanics:**
  - Multi-reactor: `Acceptor` (`OP_ACCEPT`) -> round-robin `Processor.newConnections` bounded queue + `Selector.wakeup()` -> `Processor` single-threaded `nioSelector` (`OP_READ` / `OP_WRITE` with `KafkaChannel` attached via `key.attach`).
  - Framing: `NetworkReceive` reads 4-byte big-endian size header then allocates exact payload via `MemoryPool`; `ByteBufferSend` uses `GatheringByteChannel.write(ByteBuffer[])` (`writev`) so `TCP_NODELAY=true` sends header+body in one segment without copying.
  - Level-triggered `OP_WRITE` toggling: enabled only while `KafkaChannel.send != null` to prevent 100% CPU busy-spin when idle.
  - 5-state `ChannelMuteState` FSM (`NOT_MUTED`, `MUTED`, `MUTED_AND_RESPONSE_PENDING`, `MUTED_AND_THROTTLED`, `MUTED_AND_THROTTLED_AND_RESPONSE_PENDING`) clears `OP_READ` for: (1) strict per-connection pipelined request ordering across concurrent handler threads, (2) quota throttling delays, and (3) `MemoryPool` OOM backpressure (filling kernel `SO_RCVBUF` -> `TCP ZeroWindow` backpressure to sender).
  - Edge cases: TLS `keysWithBufferedRead` (`SSLEngine.unwrap` buffering >1 request in `appReadBuffer` when socket has 0 unread bytes) vs `madeReadProgressLastPoll` OOM spin guard; `Collections.shuffle` under `<10%` `lowMemThreshold` to prevent `HashSet` iteration starvation.

## 3. JVM Concurrency, Timing Wheels & Event-Sourced MVCC Actors
- **JMM & Locks:**
  - Immutable `MetadataImage` published via `volatile` in `KRaftMetadataCache.java` (lock-free local-variable snapshot per request).
  - `Partition.leaderIsrUpdateLock` (`ReentrantReadWriteLock`) -> `UnifiedLog.lock` hierarchy: hot `Produce`/`Fetch` take `readLock`; `UnifiedLog.read` is lock-free via `ConcurrentSkipListMap<Long, LogSegment>`; `maybeExpandIsr` uses 3-tier `@volatile` -> `readLock` -> release -> `writeLock` re-check (since JDK `ReentrantReadWriteLock` cannot upgrade `readLock -> writeLock` without deadlocking).
- **Hierarchical Timing Wheels (`server-common/.../timer/TimingWheel.java`, `SystemTimer.java`, `TimerTaskList.java`):**
  - Doubly-linked cyclic `TimerTaskList` buckets give $O(1)$ insert and $O(1)$ cancel (crucial since $>99\%$ of Purgatory timers cancel early), while `DelayQueue<TimerTaskList>` tracks only ~$O(B)$ non-empty buckets instead of $O(N)$ tasks, avoiding `ScheduledThreadPoolExecutor`'s global $O(\log N)$ heap lock.
- **Single-Threaded Event Loops + In-Memory MVCC (`KafkaEventQueue`, `CoordinatorRuntime`, `EventAccumulator`, `SnapshotRegistry`, `TimelineHashMap`):**
  - `QuorumController` uses single-threaded `KafkaEventQueue`; `CoordinatorRuntime` uses `MultiThreadedEventProcessor` + `EventAccumulator` (`inflightKeys` guarantees serial single-writer execution per `__consumer_offsets` / `__share_group_state` partition across $N$ threads).
  - Optimistic execution mutates `TimelineHashMap` / `TimelineLong` at `LATEST_EPOCH` before Raft/ISR commit; `SnapshotRegistry` lazily copies overwritten entries into epoch `HashTier`s, enabling (1) non-blocking reads at `lastCommittedOffset`, (2) instant $O(\Delta)$ rollback (`revertToSnapshot`) on append failure, transaction abort, or leader renounce, and (3) `BaseHashTable` zero-wrapper open addressing (`Object[]` collision arrays) + `WeakReference` cleanup.

## 4. Java vs. Scala Idiosyncrasies & Module Migration (`3.9` vs. `trunk`)
- **Quantitative Migration:** `:core` shrank from **206** Scala files (`3.9`) to **50** (`trunk`, `-75.7%`); Scala 2.12 dropped in `trunk` (only 2.13.18); Java floor raised from 8 (`3.9`) to 11 (`:clients`/`:streams`) and 17 (server modules). `:storage`, `:server`, `:server-common`, `:metadata`, `:raft`, `:coordinator-common`, `:group-coordinator`, `:transaction-coordinator`, `:share-coordinator` are 100% pure Java.
- **Why Migrated:** Eliminate `scala-library` binary-incompatibility (`_2.12` vs `_2.13`) from `kafka-clients`, speed up `javac` vs `scalac`/Zinc builds, and guarantee predictable unboxed/closure-free bytecode without needing `-opt:l:inline` (`inline-kafka`).
- **Scala Idioms Remaining in `core/`:**
  1. `object Foo` companion singletons -> `Foo$.MODULE$` static singleton.
  2. Stateful `trait Logging` mixins -> synthesized fields + `synchronized` `lazy val` bitmap DCL in implementing classes.
  3. By-name parameters (`msg: => String`, `inLock(lock) { ... }`) -> `Function0` heap closures unless inlined by `-opt:l:inline`, plus `NonLocalReturnControl` (`ControlThrowable`) hazards on `return` inside closures.
  4. `scala.Option[Long]` -> double heap boxing (`java.lang.Long` + `scala.Some`) vs Java `OptionalLong`; `Option(x)` null-safe vs `Some(null)` trap.
  5. `scala.jdk.CollectionConverters` (`.asScala` / `.asJava`) -> live mutable wrapper views (`JMapWrapper`), NOT defensive copies!
  6. `sealed trait` + `case object` exhaustive `match` (`-Xlint:strict-unsealed-patmat`) vs Java 17 exhaustive `switch` expressions.
  7. `@volatile var` backing field `ACC_VOLATILE` + `_` zero-value initialization.
