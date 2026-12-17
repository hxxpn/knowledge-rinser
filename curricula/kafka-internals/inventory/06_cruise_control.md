# LinkedIn Cruise Control (`<repos>/cruise-control`) Subsystem Inventory

## 0. Build & Kafka 4.x / KRaft Target
- Targets **Java 17** and **Apache Kafka `4.3.2`** (`gradle.properties`), with **100% of ZooKeeper code removed** (PR `#2244`).
- Modules: `cruise-control-metrics-reporter` (broker JAR), `cruise-control-core` (window aggregator & anomaly math), `cruise-control` (engine + Jetty 12 / Vert.x 4 server), `cruise-control-client` (Python `cccli` `202 Accepted` poller).

## 1. Metrics Collection & Per-Partition CPU Estimation (`cruise-control-metrics-reporter`, `monitor/sampling/`, `model/`)
- **`CruiseControlMetricsReporter`:** Daemon inside each Kafka broker scraping Yammer (`KafkaYammerMetrics`), `KafkaMetric`s, and JVM/cgroup CPU (`OperatingSystemMXBean.getProcessCpuLoad`) every 1m into `__CruiseControlMetrics` (`TOPIC_METRIC` keyed by `topic`, `BROKER`/`PARTITION_METRIC` keyed by `brokerId`).
- **63 `RawMetricType`s across 3 Scopes:**
  - `PARTITION` (**1 metric ONLY**): `PARTITION_SIZE` (`Log.Size`). Kafka does NOT expose per-partition byte/request/CPU metrics!
  - `TOPIC` (7 metrics/broker-topic): `TOPIC_BYTES_IN`, `TOPIC_BYTES_OUT`, `TOPIC_REPLICATION_BYTES_IN/OUT`, `PRODUCE/FETCH_REQUEST_RATE`, `MESSAGES_IN`.
  - `BROKER` (55 metrics): `BROKER_CPU_UTIL`, `ALL_TOPIC_*` (overwritten by sum of `TOPIC_*` in `BrokerLoad` to fix Yammer EWMA drift!), queue sizes, handler idle %, flush & Produce/Fetch p50/p999/mean/max latencies.
- **Topic-to-Partition Splitting & CPU Estimation (`SamplingUtils`, `ModelUtils`, `LinearRegressionModelParameters`):**
  - Splits `brokerLoad.topicMetrics(topic) / numLeadersOnBroker` evenly across that topic's leader partitions on that broker (`PrometheusMetricSampler` also supported).
  - **Static CPU Attribution (`use.linear.regression.model=false`, default):** Weights $0.70 \cdot \text{leaderIn} + 0.15 \cdot (\text{consumerOut} + \text{replOut}) + 0.15 \cdot \text{followerIn}$ apportion `numCpuCores * brokerCpuUtil` to each leader replica; follower CPU is derived via `0.15 * in / (0.70 * in + 0.15 * out)`.
  - **Trained OLS Linear Regression (`use.linear.regression.model=true`):** No-intercept `OLSMultipleLinearRegression` across CPU utilization buckets (`[LEADER_BYTES_IN, LEADER_BYTES_OUT, REPLICATION_BYTES_IN]`, dropping `LEADER_BYTES_OUT` if $>50\%$ of samples have collinear in/out ratios!).
- **`KafkaSampleStore`:** Persists derived `PartitionMetricSample`s (`__KafkaCruiseControlPartitionMetricSamples`) and `BrokerMetricSample`s because replaying raw `__CruiseControlMetrics` after leadership changes would misattribute load!

## 2. Cyclic Rolling Windows & 4D `ClusterModel` (`cruise-control-core/.../aggregator/`, `model/`)
- **`MetricSampleAggregator` & `Extrapolation`:** `numWindows + 1` cyclic ring buffer (`N` immutable stable windows + `1` active write window). Extrapolation cascade when `count < M`: `NONE` -> `AVG_AVAILABLE` ($\ge \lfloor M/2 \rfloor$) -> `AVG_ADJACENT` (bridged by valid neighbors) -> `FORCED_INSUFFICIENT` -> `NO_VALID_EXTRAPOLATION` (invalidates partition if any window invalid or extrapolations $> \text{max}$). Live leader check drops samples if `sample.brokerId != currentLeader`.
- **`ModelGeneration` `(clusterGeneration, loadGeneration)`:** Invalidates cached proposals on topology/leadership change (`clusterGeneration`) or window roll/backfill (`loadGeneration`).
- **4D `ClusterModel` (`Rack -> Host -> Broker -> Disk [JBOD] -> Replica`):**
  - Resources: `CPU` (broker+host, window `avg`), `NW_IN` (**host-shared NIC**, window `avg`), `NW_OUT` (**host-shared NIC**, window `avg`), `DISK` (broker/JBOD disk, window `latest`).
  - **Relocation Physics (Key Contrast):**
    - **Leader Replica:** `DISK = size`, `NW_IN = leaderBytesIn`, `NW_OUT = consumerOut + leaderBytesIn * (RF - 1)`, `CPU = leaderCpu`.
    - **Follower Replica:** `DISK = size`, `NW_IN = leaderBytesIn`, `NW_OUT = 0`, `CPU = followerCpu`.
    - **`LEADERSHIP_MOVEMENT`:** Shifts **ONLY `NW_OUT` (100%) and `CPU` ($\Delta = \text{leaderCpu} - \text{followerCpu}$)** — `DISK = 0` and `NW_IN = 0` because both old and new leaders already store the log and ingest `leaderBytesIn`! Zero bytes copied!
    - **`INTER_BROKER_REPLICA_MOVEMENT`:** Shifts **all 4 resources** (`DISK`, `NW_IN`, `CPU`, and `NW_OUT` if leader) + `_potentialLeadershipLoadByBrokerId`, copying full partition log over network.
    - **`INTRA_BROKER_REPLICA_MOVEMENT` (JBOD):** Shifts **per-`Disk` `DISK` only** on the same broker via `alterReplicaLogDirs` (`Broker.State.BAD_DISKS` marks partition ineligible on a broker already hosting an offline replica of that same partition).

## 3. Goal-Based Optimization Cascade (`analyzer/`)
- **`GoalOptimizer` & Sequential Priority Cascade (`AbstractGoal`, `AnalyzerUtils`):**
  - Precomputes proposals in background (`ProposalCandidateComputer`) or runs on-demand.
  - Iterates `goalsByPriority` over a single mutable `ClusterModel`, adding each completed goal to `Set<Goal> optimizedGoals`.
  - **Acceptability Veto:** Every candidate move/swap in a lower-priority goal MUST pass `optimizedGoal.actionAcceptance(proposal, clusterModel)` (`ACCEPT` vs `REPLICA_REJECT` vs `BROKER_REJECT`) for **all** already-satisfied higher-priority goals!
- **Hard Goals vs. Soft Goals (23 Goals across Inter-Broker, Intra-Broker JBOD & KafkaAssigner families):**
  - **Hard Goals (`isHardGoal=true`):** `BrokerSetAwareGoal`, `RackAwareGoal`, `RackAwareDistributionGoal`, `MinTopicLeadersPerBrokerGoal`, `ReplicaCapacityGoal`, `{Disk,NetworkInbound,NetworkOutbound,Cpu}CapacityGoal`, `IntraBrokerDiskCapacityGoal`. Throw `OptimizationFailureException` (`UNDER_PROVISIONED`) if unsatisfiable, aborting execution; allowed to move native replicas off healthy brokers during self-healing; require 1 valid window (`includeAllTopics=true`).
  - **Soft Goals (`isHardGoal=false`):** `{Replica,DiskUsage,NetworkInboundUsage,NetworkOutboundUsage,CpuUsage,TopicReplica,LeaderReplica,LeaderBytesIn}DistributionGoal`, `PotentialNwOutGoal`, `PreferredLeaderElectionGoal`, `IntraBrokerDiskUsageDistributionGoal`. Best-effort (`_succeeded=false` without throwing, except un-evacuable offline replicas on dead brokers/disks); move `_immigrantReplicas` only on healthy brokers during self-healing; widened by `2.50x` multiplier in `GoalViolationDetector`.
- **Preferred-Leader Index-0 Invariant & `Provisioner`:** `AnalyzerUtils.getDiff` places target leader at `newReplicas.get(0)` so `ElectionType.PREFERRED` elects it; `ProvisionResponse` lattice (`UNDER_PROVISIONED > RIGHT_SIZED > OVER_PROVISIONED`).

## 4. Execution Engine, AIMD Concurrency & Safe Rollback (`executor/`)
- **Sampling Protection:** Switches `LoadMonitor` to `SamplingMode.ONGOING_EXECUTION` so transient reassignment replication traffic doesn't corrupt partition load windows!
- **3-Phase Pipeline (KRaft `Admin` APIs):**
  1. Inter-broker replica moves (`Admin.alterPartitionReassignments` + `listPartitionReassignments` + `ReplicationThrottleHelper` `incrementalAlterConfigs` byte-rate throttles).
  2. Intra-broker JBOD moves (`Admin.alterReplicaLogDirs` + `describeReplicaLogDirs` — never mingled with Phase 1).
  3. Leadership moves (`Admin.electLeaders(ElectionType.PREFERRED)`).
- **`ReplicaMovementStrategy` Chain:** Composable comparators (`PostponeUrp`, `PrioritizeMinIsrWithOfflineReplicas`, `PrioritizeOneAboveMinIsr`, `PrioritizeSmall/Large`, ending in `BaseReplicaMovementStrategy` FIFO).
- **AIMD `ConcurrencyAdjuster`:** Watches live broker metrics (p999 flush/fetch/produce local times, request queue size) and `TopicMinIsrCache`:
  - **`UnderMinISR`** (without offline replicas) -> **`STOP_EXECUTION`** (auto-aborts and rolls back in-flight reassignments via `alterPartitionReassignments(Optional.empty())`!).
  - **`AtMinISR`** or latency spike -> **Multiplicative Decrease**; healthy -> **Additive Increase** up to per-broker/cluster caps.

## 5. Anomaly Detection, Self-Healing & Async REST Control Plane (`detector/`, `servlet/`, `async/`)
- **6 Priority-Ordered Anomalies (`PriorityBlockingQueue<Anomaly>`):**
  `BROKER_FAILURE(0)` (persisted timestamps, 15m alert / 30m self-heal grace period, 10-broker / 40%-cluster circuit breaker!) > `MAINTENANCE_EVENT(1)` (preempts ongoing rebalances) > `DISK_FAILURE(2)` > `METRIC_ANOMALY(3)` (`SlowBrokerFinder` p999 log flush score >= 5 demote / == 50 remove, 10% cluster circuit breaker) > `GOAL_VIOLATION(4)` (hard goals by default) > `TOPIC_ANOMALY(5)`.
- **Async HTTP `UserTaskManager` + `OperationFuture`:**
  - Assigns `User-Task-ID` UUID, blocks HTTP thread up to `webserver.request.maxBlockTimeMs` (`10s`); if still running, releases HTTP thread and returns **`HTTP 202 Accepted`** with multi-step `OperationProgress` JSON (`cccli` polls until `200 OK`). Optional two-step approval `Purgatory` (`/review_board`).
- **Kafka 3.9/4.x KRaft Nuances & Gotchas:**
  1. `MetadataAdminClient` (`Admin.describeTopics`) lacks `offlineReplicas` for failed JBOD disks on alive brokers, so `LoadMonitor` retains raw `MetadataResponse` (`MetadataClient`) + `describeLogDirs`.
  2. `CruiseControlMetricsReporter` must NOT be enabled on isolated KRaft controller-only nodes, and `CONTROLLER` listener must not be listed first in `listeners` on combined nodes (`getBootstrapServers` picks `listeners[0]`).
  3. **KIP-392 Follower Fetching Blindspot:** Cruise Control sets `FOLLOWER_BYTES_OUT = 0` (`MonitorUtils.toFollowerMetricValues`), overestimating `NW_OUT` shift on leadership transfer when consumers fetch from rack-local followers.
