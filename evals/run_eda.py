"""End-to-end Knowledge Rinser evaluation via real JSON-RPC 2.0 MCP stdio server.

Topic: Event-Driven Architecture: Broker vs. Mediator Topologies
Scope: eda_broker_mediator
Database: ./data/eval_eda.db

Strict protocol:
- Speaks real JSON-RPC 2.0 MCP over stdio to:
    uv run --project . python -m knowledge_rinser.mcp_server --db ./data/eval_eda.db
- Populates 3 Abstraction Axioms, 3 Load-Bearing Basics (1 bedrock_tier=1 + 1 expandable),
  5 Core Nodes, 2 Horizon stubs, PREREQUISITE/ENCOMPASSING/CONTRASTS_WITH edges,
  and Bloom L1-L4 KPs & questions with concrete Python traces and anti-echo verifiers.
- Verifies kg_get_knowledge_front (passed=True, is_dag=True, orphans=0) & kg_get_prerequisites.
- Demonstrates live MCP tutoring scenarios:
    (a) Parrot EDA buzzword bluff override -> PARROTING / 0.0 credit / PERTURB_BLUFF
    (b) Weak learner step-back -> FRACTURE_FLOOR -> kg_expand_floor_node -> ANCHOR_WITH_AXIOM
        -> bedrock rejection -> assisted=True 0.0 credit -> recovery
- Runs sim_run_rinse_report(include_30_day_compression=True) across Weak/Parrot/Normal/Strong.
- Also reproduces the _generic_floor_expansion bug on an isolated `--db :memory:` MCP process
  without polluting ./data/eval_eda.db.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "eval_eda.db"
SCOPE_ID = "eda_broker_mediator"


# ---------------------------------------------------------------------------
# Minimal Real JSON-RPC 2.0 MCP Stdio Client
# ---------------------------------------------------------------------------
class MCPStdioClient:
    """Subprocess client speaking newline-delimited JSON-RPC 2.0 MCP over stdio."""

    def __init__(self, db_arg: str) -> None:
        self.db_arg = db_arg
        self._req_id = 0
        self.proc: subprocess.Popen[str] | None = None

    def __enter__(self) -> "MCPStdioClient":
        cmd = [
            "uv",
            "run",
            "--project",
            ".",
            "python",
            "-m",
            "knowledge_rinser.mcp_server",
            "--db",
            self.db_arg,
        ]
        self.proc = subprocess.Popen(
            cmd,
            cwd=str(PROJECT_ROOT),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        assert self.proc.stdin is not None and self.proc.stdout is not None
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self.proc is not None:
            try:
                if self.proc.stdin:
                    self.proc.stdin.close()
                self.proc.wait(timeout=10)
            except Exception:
                self.proc.kill()

    def _next_id(self) -> int:
        self._req_id += 1
        return self._req_id

    def send_request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        assert self.proc is not None and self.proc.stdin is not None and self.proc.stdout is not None
        payload: dict[str, Any] = {"jsonrpc": "2.0", "id": self._next_id(), "method": method}
        if params is not None:
            payload["params"] = params
        self.proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            stderr_out = self.proc.stderr.read() if self.proc.stderr else ""
            raise RuntimeError(f"EOF waiting for response to {method}. stderr={stderr_out}")
        return json.loads(line)

    def send_notification(self, method: str, params: dict[str, Any] | None = None) -> None:
        assert self.proc is not None and self.proc.stdin is not None
        payload: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        self.proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()

    def handshake(self) -> list[str]:
        init_resp = self.send_request(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "eval-eda-client", "version": "1.0"},
            },
        )
        assert "result" in init_resp, f"Initialize failed: {init_resp}"
        self.send_notification("notifications/initialized")
        list_resp = self.send_request("tools/list")
        tools = [t["name"] for t in list_resp["result"]["tools"]]
        assert len(tools) == 12, f"Expected 12 MCP tools, got {len(tools)}: {tools}"
        return tools

    def call_tool_raw(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return self.send_request("tools/call", {"name": name, "arguments": arguments})

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        resp = self.call_tool_raw(name, arguments)
        if "error" in resp:
            raise RuntimeError(f"MCP JSON-RPC error in {name}: {resp['error']}")
        result = resp["result"]
        parsed = json.loads(result["content"][0]["text"])
        if result.get("isError"):
            raise RuntimeError(f"MCP tool error in {name}: {parsed}")
        return parsed


# ---------------------------------------------------------------------------
# Triangulated Curriculum Specification: Event-Driven Architecture
# ---------------------------------------------------------------------------
ABSTRACTION_AXIOMS = [
    (
        "AX1_RELIABLE_BYTE_TRANSPORT: TCP/TLS connections reliably deliver ordered byte streams "
        "between service processes across a network; OS kernel socket buffers, NIC interrupts, "
        "packet framing, and TCP congestion control are strictly out of scope."
    ),
    (
        "AX2_BROKER_PROCESS_PRIMITIVE: A message broker software process exists that accepts "
        "serialized messages over network connections, stores them in queues/topics/logs, and "
        "delivers them to connected consumers; Raft/KRaft consensus protocols and disk B-tree/WAL "
        "page layouts are strictly out of scope."
    ),
    (
        "AX3_ATOMIC_LOCAL_HANDLER: Each event processor executes deterministic application logic "
        "against its own local datastore when invoked with a message payload; OS thread scheduling, "
        "runtime garbage collection, and single-node ACID lock manager internals are strictly out of scope."
    ),
]

NODES: list[dict[str, Any]] = [
    # --- Zone 2: Floor Boundary & Load-Bearing Basics ---
    {
        "node_id": "sync_vs_async_coupling",
        "title": "Synchronous Temporal Coupling vs. Asynchronous Fire-and-Forget Decoupling",
        "summary": (
            "Synchronous request-response blocks the caller until every downstream service replies, "
            "propagating tail latency and outages upstream. Asynchronous messaging inserts a channel "
            "so callers return immediately after enqueueing."
        ),
        "node_role": "floor_boundary",
        "expansion_status": "bedrock",
        "bedrock_tier": 1,
        "bloom_ceiling": "L3",
        "difficulty": 0.35,
        "sources": [
            "Richards & Ford, Fundamentals of Software Architecture, Ch. 14 (Request-Based vs. Event-Driven)",
            "Hohpe & Woolf, Enterprise Integration Patterns, Ch. 1 (RPI vs. Messaging)",
        ],
        "mental_model_notes": (
            "Bedrock boundary directly above AX1 & AX2: synchronous RPC sums downstream latencies "
            "and requires simultaneous liveness; async enqueue caps caller wait to broker write time."
        ),
    },
    {
        "node_id": "pub_sub_channels_and_queues",
        "title": "Point-to-Point Queues vs. Publish-Subscribe Topics",
        "summary": (
            "Point-to-Point channels (queues) deliver each message to exactly one competing consumer "
            "for load balancing; Publish-Subscribe channels (topics) broadcast a copy to every active "
            "or durable subscriber for fan-out."
        ),
        "node_role": "load_bearing_basic",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L3",
        "difficulty": 0.45,
        "sources": [
            "Hohpe & Woolf, Enterprise Integration Patterns, Ch. 4 (Point-to-Point p.103, Publish-Subscribe p.106)",
            "Richards & Ford, Fundamentals of Software Architecture, Ch. 14 (Event Channels)",
        ],
        "mental_model_notes": (
            "Queue = 1 delivery per message across competing replicas; Topic = N copies to N distinct "
            "subscribers. Durable subscriptions buffer offline traffic; non-durable drop it."
        ),
    },
    {
        "node_id": "events_vs_commands",
        "title": "Events (Past-Tense Facts) vs. Commands (Imperative Instructions)",
        "summary": (
            "An Event announces an immutable fact that already occurred (order_placed) to 0..N unknown "
            "listeners who may ignore it; a Command instructs a specific receiver to perform a mandatory "
            "action (fulfill_order). Styling a mandatory command as an event creates passive-aggressive coupling."
        ),
        "node_role": "load_bearing_basic",
        "expansion_status": "unexpanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L3",
        "difficulty": 0.50,
        "sources": [
            "Hohpe & Woolf, Enterprise Integration Patterns, Ch. 5 (Command Message p.145, Event Message p.151)",
            "Richards & Ford, Fundamentals of Software Architecture, Ch. 14 (Events vs. Messages)",
            "Martin Fowler (2017), What do you mean by Event-Driven? (Passive-Aggressive Commands)",
        ],
        "mental_model_notes": (
            "False-friend boundary: Events are past-tense & optional (topic/Broker); Commands are "
            "imperative & mandatory (point-to-point queue/Mediator)."
        ),
    },
    # --- Zone 1: Core Mastery Nodes ---
    {
        "node_id": "broker_topology_mechanics",
        "title": "Broker Topology Mechanics (Choreographed Event Flow)",
        "summary": (
            "Decentralized choreography using 4 components: Initiating Event, federated Event Broker "
            "(pub-sub topics), Event Processors, and Processing/Derived Events. Processors perform local "
            "work and broadcast what they did even if zero consumers currently listen."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.65,
        "sources": [
            "Richards & Ford, Fundamentals of Software Architecture, Ch. 14 / 2nd Ed. Ch. 15 (Broker Topology)",
            "Hohpe & Woolf, Enterprise Integration Patterns, Ch. 4 (Publish-Subscribe Channel)",
        ],
        "mental_model_notes": (
            "No central orchestrator: workflow emerges from chained pub-sub reactions. Advertising "
            "derived events enables zero-change extensibility but hides global flow and join state."
        ),
    },
    {
        "node_id": "mediator_topology_mechanics",
        "title": "Mediator Topology Mechanics (Orchestrated Command Flow)",
        "summary": (
            "Centralized orchestration using 5 components: Initiating Event, Initiating Event Queue, "
            "domain-scoped Event Mediator (Simple/Camel, BPEL, or BPM via delegation), dedicated "
            "point-to-point command channels, and Event Processors that reply to the mediator without broadcasting."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.70,
        "sources": [
            "Richards & Ford, Fundamentals of Software Architecture, Ch. 14 / 2nd Ed. Ch. 15 (Mediator Topology & Delegation)",
            "Hohpe & Woolf, Enterprise Integration Patterns, Ch. 5 (Correlation Identifier p.163) & Ch. 8 (Process Manager p.312)",
        ],
        "mental_model_notes": (
            "Hub-and-spoke Process Manager: mediator knows the steps, dispatches commands with "
            "Correlation Identifiers, tracks replies, and partitions by domain to limit SPOF/bottlenecks."
        ),
    },
    {
        "node_id": "workflow_state_and_error_handling",
        "title": "Workflow State, Error Recovery, Restartability & Dead Letter Channels",
        "summary": (
            "Contrasts failure handling: Broker topology has no central workflow owner so mid-flow "
            "failures leave partial side effects without a restart anchor; Mediator topology persists "
            "step state to halt downstream steps and resume cleanly after recovery. Poison messages isolate via DLC."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.80,
        "sources": [
            "Richards & Ford, Fundamentals of Software Architecture, Ch. 14 (Error Handling & Restartability)",
            "Hohpe & Woolf, Enterprise Integration Patterns, Ch. 4 (Dead Letter Channel p.119) & Ch. 8 (Process Manager)",
        ],
        "mental_model_notes": (
            "State ownership determines restartability: Mediator pauses at step N and resumes step N+1; "
            "already-committed side effects across services cross into compensating Sagas."
        ),
    },
    {
        "node_id": "event_payload_patterns_and_streaming",
        "title": "Event Payload Patterns (Notification vs. ECST) & Broker Storage (AMQP vs. Log)",
        "summary": (
            "Separates payload semantics (Fowler's thin Event Notification callback vs. fat Event-Carried "
            "State Transfer local replica) and broker storage semantics (Kleppmann's destructive AMQP "
            "queues vs. Kafka partitioned append-only logs with consumer offsets and replay)."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.82,
        "sources": [
            "Martin Fowler (2017), What do you mean by Event-Driven? (Event Notification vs. ECST)",
            "Martin Kleppmann, Designing Data-Intensive Applications, Ch. 11 (AMQP/JMS vs. Log-Based Message Brokers)",
        ],
        "mental_model_notes": (
            "False-friend guard: Notification != ECST != Event Sourcing; AMQP queue (destructive ACK, "
            "per-message parallelism) != Kafka log (offset replay, per-partition ordering, HOL blocking)."
        ),
    },
    {
        "node_id": "broker_vs_mediator_tradeoffs",
        "title": "Broker vs. Mediator Architectural Trade-Offs & Hybrid Topologies",
        "summary": (
            "Quantitative comparison along Richards & Ford's axes: Broker maximizes scalability, "
            "responsiveness, fault tolerance, and decoupling; Mediator maximizes workflow control, "
            "error recovery, restartability, and data consistency. Hybrid combines both cleanly."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.88,
        "sources": [
            "Richards & Ford, Fundamentals of Software Architecture, Ch. 14 (Broker vs. Mediator Trade-Offs & Hybrid)",
            "Hohpe & Woolf, Enterprise Integration Patterns, Ch. 8 (Process Manager vs. Pipes & Filters)",
        ],
        "mental_model_notes": (
            "Core synthesis: pick Broker for high-throughput decoupled fan-out, Mediator for stateful "
            "ordered workflows, and Hybrid when core transactions need control while side-effects fan out."
        ),
    },
    # --- Zone 3: Horizon Stubs (Out of Mastery Scope; Contrasts Only) ---
    {
        "node_id": "distributed_sagas_compensation",
        "title": "Distributed Sagas & Compensating Transactions (Horizon)",
        "summary": (
            "Horizon topic: maintaining business consistency across multiple committed local service "
            "databases via explicit compensating undo actions (orchestrated vs. choreographed sagas)."
        ),
        "node_role": "horizon",
        "expansion_status": "unexpanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.95,
        "sources": [
            "Richards & Ford, Software Architecture: The Hard Parts, Ch. 12 (Transactional Sagas)",
        ],
        "mental_model_notes": "Horizon boundary for cross-service undo after local DB commits.",
    },
    {
        "node_id": "event_sourcing_cqrs",
        "title": "Event Sourcing & CQRS Read/Write Separation (Horizon)",
        "summary": (
            "Horizon topic: Event Sourcing uses an append-only event store as the authoritative system "
            "of record (rebuilding state via replay + snapshots); CQRS separates write and read models."
        ),
        "node_role": "horizon",
        "expansion_status": "unexpanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.98,
        "sources": [
            "Martin Fowler (2017), What do you mean by Event-Driven? (Event Sourcing & CQRS)",
        ],
        "mental_model_notes": "Horizon boundary distinguishing ECST replication from Event Sourcing truth.",
    },
]

EDGES: list[dict[str, Any]] = [
    # --- PREREQUISITE (src = prereq -> dst = dependent; strict DAG) ---
    {
        "src_node_id": "sync_vs_async_coupling",
        "dst_node_id": "pub_sub_channels_and_queues",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Async decoupling motivates choosing queue vs. topic channel semantics",
    },
    {
        "src_node_id": "sync_vs_async_coupling",
        "dst_node_id": "events_vs_commands",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Fire-and-forget vs. directed request frames event vs. command semantics",
    },
    {
        "src_node_id": "pub_sub_channels_and_queues",
        "dst_node_id": "broker_topology_mechanics",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Broker topology routes derived events over pub-sub topics",
    },
    {
        "src_node_id": "events_vs_commands",
        "dst_node_id": "broker_topology_mechanics",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Broker processors emit optional past-tense events, not mandatory commands",
    },
    {
        "src_node_id": "pub_sub_channels_and_queues",
        "dst_node_id": "mediator_topology_mechanics",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Mediator dispatches work over dedicated point-to-point queues",
    },
    {
        "src_node_id": "events_vs_commands",
        "dst_node_id": "mediator_topology_mechanics",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Mediator issues imperative commands that processors must execute and acknowledge",
    },
    {
        "src_node_id": "broker_topology_mechanics",
        "dst_node_id": "workflow_state_and_error_handling",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Understanding stateless broker chains exposes missing central restart state",
    },
    {
        "src_node_id": "mediator_topology_mechanics",
        "dst_node_id": "workflow_state_and_error_handling",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Mediator step tracking enables pausing, error recovery, and restart",
    },
    {
        "src_node_id": "pub_sub_channels_and_queues",
        "dst_node_id": "event_payload_patterns_and_streaming",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Channel delivery mechanics underpin AMQP queue vs. Kafka log comparison",
    },
    {
        "src_node_id": "broker_topology_mechanics",
        "dst_node_id": "event_payload_patterns_and_streaming",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Pub-sub event flows require choosing Notification vs. ECST and queue vs. log",
    },
    {
        "src_node_id": "workflow_state_and_error_handling",
        "dst_node_id": "broker_vs_mediator_tradeoffs",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Error handling & consistency form half of the Broker vs. Mediator trade-off axis",
    },
    {
        "src_node_id": "event_payload_patterns_and_streaming",
        "dst_node_id": "broker_vs_mediator_tradeoffs",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Payload & streaming choices interact with topology throughput and consistency",
    },
    # --- ENCOMPASSING (src = advanced -> dst = encompassed; weights 0.30..0.80; strict DAG) ---
    {
        "src_node_id": "pub_sub_channels_and_queues",
        "dst_node_id": "sync_vs_async_coupling",
        "edge_type": "ENCOMPASSING",
        "weight": 0.50,
        "axis_or_note": "Channel delivery exercises asynchronous temporal decoupling",
    },
    {
        "src_node_id": "events_vs_commands",
        "dst_node_id": "sync_vs_async_coupling",
        "edge_type": "ENCOMPASSING",
        "weight": 0.45,
        "axis_or_note": "Distinguishing events vs. commands reinforces sender-receiver decoupling",
    },
    {
        "src_node_id": "broker_topology_mechanics",
        "dst_node_id": "pub_sub_channels_and_queues",
        "edge_type": "ENCOMPASSING",
        "weight": 0.70,
        "axis_or_note": "Tracing broker fan-out directly exercises pub-sub topic delivery",
    },
    {
        "src_node_id": "broker_topology_mechanics",
        "dst_node_id": "events_vs_commands",
        "edge_type": "ENCOMPASSING",
        "weight": 0.65,
        "axis_or_note": "Choreography relies on past-tense derived events",
    },
    {
        "src_node_id": "mediator_topology_mechanics",
        "dst_node_id": "pub_sub_channels_and_queues",
        "edge_type": "ENCOMPASSING",
        "weight": 0.60,
        "axis_or_note": "Mediator command routing exercises point-to-point queue mechanics",
    },
    {
        "src_node_id": "mediator_topology_mechanics",
        "dst_node_id": "events_vs_commands",
        "edge_type": "ENCOMPASSING",
        "weight": 0.75,
        "axis_or_note": "Mediator orchestration directly applies imperative command messages",
    },
    {
        "src_node_id": "workflow_state_and_error_handling",
        "dst_node_id": "broker_topology_mechanics",
        "edge_type": "ENCOMPASSING",
        "weight": 0.55,
        "axis_or_note": "Diagnosing partial broker failures exercises broker flow mechanics",
    },
    {
        "src_node_id": "workflow_state_and_error_handling",
        "dst_node_id": "mediator_topology_mechanics",
        "edge_type": "ENCOMPASSING",
        "weight": 0.70,
        "axis_or_note": "Workflow pause/restart directly exercises stateful mediator mechanics",
    },
    {
        "src_node_id": "event_payload_patterns_and_streaming",
        "dst_node_id": "pub_sub_channels_and_queues",
        "edge_type": "ENCOMPASSING",
        "weight": 0.60,
        "axis_or_note": "AMQP vs. Kafka analysis exercises queue vs. topic consumer groups",
    },
    {
        "src_node_id": "event_payload_patterns_and_streaming",
        "dst_node_id": "broker_topology_mechanics",
        "edge_type": "ENCOMPASSING",
        "weight": 0.45,
        "axis_or_note": "Notification vs. ECST operates over brokered event broadcasts",
    },
    {
        "src_node_id": "broker_vs_mediator_tradeoffs",
        "dst_node_id": "workflow_state_and_error_handling",
        "edge_type": "ENCOMPASSING",
        "weight": 0.75,
        "axis_or_note": "Topology trade-offs heavily exercise workflow control and recovery",
    },
    {
        "src_node_id": "broker_vs_mediator_tradeoffs",
        "dst_node_id": "broker_topology_mechanics",
        "edge_type": "ENCOMPASSING",
        "weight": 0.60,
        "axis_or_note": "Comparing topologies directly exercises broker choreography mechanics",
    },
    {
        "src_node_id": "broker_vs_mediator_tradeoffs",
        "dst_node_id": "mediator_topology_mechanics",
        "edge_type": "ENCOMPASSING",
        "weight": 0.60,
        "axis_or_note": "Comparing topologies directly exercises mediator orchestration mechanics",
    },
    {
        "src_node_id": "broker_vs_mediator_tradeoffs",
        "dst_node_id": "event_payload_patterns_and_streaming",
        "edge_type": "ENCOMPASSING",
        "weight": 0.35,
        "axis_or_note": "Hybrid trade-off decisions touch event payload and streaming constraints",
    },
    # --- CONTRASTS_WITH (>= 3 sharp architectural axes; every core node covered) ---
    {
        "src_node_id": "broker_topology_mechanics",
        "dst_node_id": "mediator_topology_mechanics",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": (
            "Choreography (broadcast past-tense events on pub-sub topics, zero central coordinator) "
            "vs. Orchestration (stateful central mediator dispatching point-to-point commands with replies)"
        ),
    },
    {
        "src_node_id": "events_vs_commands",
        "dst_node_id": "pub_sub_channels_and_queues",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": (
            "Message semantic intent (optional past-tense Event vs. mandatory imperative Command) "
            "vs. transport channel topology (fan-out Topic vs. competing-consumer Queue)"
        ),
    },
    {
        "src_node_id": "workflow_state_and_error_handling",
        "dst_node_id": "distributed_sagas_compensation",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": (
            "Single-mediator workflow pause/retry/restart before downstream execution vs. "
            "cross-service compensating undo transactions after prior local DB commits"
        ),
    },
    {
        "src_node_id": "event_payload_patterns_and_streaming",
        "dst_node_id": "event_sourcing_cqrs",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": (
            "ECST & partitioned log transport (producer DB stays source of truth; events replicate state) "
            "vs. Event Sourcing (event store IS the source of truth) & CQRS (orthogonal read/write split)"
        ),
    },
    {
        "src_node_id": "broker_vs_mediator_tradeoffs",
        "dst_node_id": "sync_vs_async_coupling",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": (
            "Intra-EDA topology trade-offs (Broker scalability vs. Mediator workflow control) vs. "
            "synchronous Request-Based RPC (immediate strong consistency at the cost of temporal coupling)"
        ),
    },
    {
        "src_node_id": "broker_vs_mediator_tradeoffs",
        "dst_node_id": "event_payload_patterns_and_streaming",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": (
            "Control-flow coordination topology (Broker vs. Mediator) vs. data-flow payload & "
            "storage semantics (Notification vs. ECST; destructive AMQP queue vs. replayable Kafka log)"
        ),
    },
]

# ---------------------------------------------------------------------------
# Knowledge Points & Bloom L1-L4 Questions (10x Fine Scaffolding)
# ---------------------------------------------------------------------------
KPS_AND_QUESTIONS: list[dict[str, Any]] = [
    # =========================================================================
    # 1. sync_vs_async_coupling (bedrock_tier=1)
    # =========================================================================
    {
        "kp_id": "kp_sync_async_1",
        "node_id": "sync_vs_async_coupling",
        "kp_index": 1,
        "title": "Temporal Coupling & Cascading Latency in Request-Response",
        "bloom_level": "L2",
        "micro_read": (
            "In a synchronous request-based chain, a caller thread blocks waiting for every downstream "
            "hop to reply. Total latency equals the sum of sequential hops, and any stalled downstream "
            "service stalls the caller (temporal coupling). Switching a non-blocking side effect to an "
            "asynchronous enqueue caps caller wait to the fast broker write and isolates downstream outages."
        ),
        "worked_example": {
            "scenario": "OrderService calls Payment (100 ms) and Email (300 ms).",
            "subgoals": [
                {"label": "Subgoal 1: Sum synchronous hops", "trace": "100 + 300 = 400 ms; if Email hangs 4000 ms -> 4100 ms"},
                {"label": "Subgoal 2: Decouple Email via broker enqueue (5 ms)", "trace": "100 + 5 = 105 ms even if Email is down"},
            ],
            "code_lang": "python",
            "code_snippet": (
                "def checkout_sync(pay_ms, email_ms): return pay_ms + email_ms\n"
                "def checkout_async(pay_ms, enq_ms):  return pay_ms + enq_ms"
            ),
            "final_result": "Async enqueue cuts latency from 400 ms to 105 ms and removes Email outage propagation.",
        },
        "key_prerequisites": [],
        "scaffolding_level": "full_worked",
        "questions": [
            {
                "question_id": "q_sync_async_intro",
                "bloom_level": "L1",
                "question_kind": "intro_probe",
                "prompt": (
                    "OrderService makes three sequential synchronous RPC calls: Payment (120 ms), "
                    "Inventory (80 ms), and Email (250 ms). If Email hangs for 5000 ms, compute "
                    "OrderService's checkout wait time and name the coupling property causing checkout to stall."
                ),
                "code_snippet": "total_ms = 120 + 80 + 5000",
                "code_lang": "python",
                "expected_answer": (
                    "OrderService blocks for 5200 ms (or times out) because of temporal coupling "
                    "requiring Email to respond before checkout returns."
                ),
                "rubric": {
                    "must_demonstrate": ["Computes 5200 ms", "Names temporal coupling / blocking wait"],
                    "parrot_traps": ["Says 'async is faster' without computing 5200 ms"],
                    "localized_gap_signals": ["Computes 450 ms ignoring the 5000 ms hang"],
                    "slip_tolerance": "Accept 5.2 s or 5200 ms.",
                },
                "verifier_spec": {
                    "required_any_groups": [["5200", "5.2"], ["temporal", "blocks", "blocking", "wait"]],
                    "buzzword_traps": ["microservices", "high availability", "loose coupling", "event-driven"],
                    "forbidden_misconceptions": ["450 ms", "email runs in background"],
                },
                "is_anti_echo": False,
            },
            {
                "question_id": "q_sync_async_perturb",
                "bloom_level": "L2",
                "question_kind": "perturbation",
                "prompt": (
                    "Parameter shift + fault injection: OrderService keeps Payment (120 ms) and "
                    "Inventory (80 ms) synchronous, but switches Email to an async fire-and-forget "
                    "broker enqueue (5 ms). Email crashes for 10 minutes. What is OrderService's "
                    "checkout latency now, and what happens to the email job?"
                ),
                "code_snippet": "checkout_ms = 120 + 80 + 5  # Email offline for 600s",
                "code_lang": "python",
                "expected_answer": (
                    "Checkout returns in 205 ms; the email message stays buffered in the broker "
                    "queue until Email recovers, so checkout does not fail."
                ),
                "rubric": {
                    "must_demonstrate": ["Computes 205 ms", "States message buffers in broker until Email recovers"],
                    "parrot_traps": ["Repeats 5200 ms or says 'decoupled' without 205 ms and buffering"],
                    "localized_gap_signals": ["Computes 200 ms forgetting the 5 ms broker enqueue"],
                    "slip_tolerance": "None on 205 ms arithmetic.",
                },
                "verifier_spec": {
                    "required_any_groups": [["205"], ["buffer", "queue", "stored", "broker"]],
                    "buzzword_traps": ["microservices", "eventual consistency", "scalability", "event-driven"],
                    "forbidden_misconceptions": ["5200", "checkout crashes", "dropped immediately"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    {
        "kp_id": "kp_sync_async_2",
        "node_id": "sync_vs_async_coupling",
        "kp_index": 2,
        "title": "Choosing Synchronous vs. Asynchronous Boundaries",
        "bloom_level": "L3",
        "micro_read": (
            "Asynchronous fire-and-forget trades immediate confirmation for latency and availability. "
            "Steps whose output the caller must display immediately (like authorizing a payment card) "
            "stay synchronous or require an explicit pending state; post-commit side effects (receipts, "
            "analytics) are prime async candidates."
        ),
        "worked_example": {
            "scenario": "Auth (50 ms) + Charge (90 ms) + Receipt (300 ms); broker enqueue = 4 ms.",
            "subgoals": [
                {"label": "Subgoal 1: Keep immediate-result calls sync", "trace": "50 + 90 = 140 ms"},
                {"label": "Subgoal 2: Enqueue receipt async", "trace": "140 + 4 = 144 ms"},
            ],
            "code_lang": "python",
            "code_snippet": "user_latency_ms = auth_ms + charge_ms + broker_enq_ms  # 144",
            "final_result": "144 ms user latency while preserving immediate payment confirmation.",
        },
        "key_prerequisites": [],
        "scaffolding_level": "guided_prompt",
        "questions": [
            {
                "question_id": "q_sync_async_transfer",
                "bloom_level": "L3",
                "question_kind": "transfer",
                "prompt": (
                    "Trace checkout with Payment=90 ms, FraudCheck=110 ms, ReceiptEmail=400 ms, and "
                    "broker_enqueue=4 ms. Compute user-perceived latency if only ReceiptEmail is async, "
                    "and state why Payment cannot be blindly fire-and-forget before showing 'Order Paid'."
                ),
                "code_snippet": "latency = 90 + 110 + 4",
                "code_lang": "python",
                "expected_answer": (
                    "User-perceived latency is 204 ms (90 + 110 + 4). Payment cannot be fire-and-forget "
                    "before showing 'Order Paid' because the caller needs an immediate confirmation "
                    "that the card actually succeeded rather than declined."
                ),
                "rubric": {
                    "must_demonstrate": ["204 ms", "Immediate confirmation/result needed before claiming Paid"],
                    "parrot_traps": ["Says 'event-driven is better' without 204 ms or declined-card risk"],
                    "localized_gap_signals": ["Adds 400 ms instead of 4 ms"],
                    "slip_tolerance": "Accept 204ms or 204 ms.",
                },
                "verifier_spec": {
                    "required_any_groups": [["204"], ["confirm", "result", "declined", "succeeded", "immediate"]],
                    "buzzword_traps": ["loose coupling", "high throughput", "event-driven", "microservices"],
                    "forbidden_misconceptions": ["600", "604"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # =========================================================================
    # 2. pub_sub_channels_and_queues (load_bearing_basic, expanded)
    # =========================================================================
    {
        "kp_id": "kp_channels_1",
        "node_id": "pub_sub_channels_and_queues",
        "kp_index": 1,
        "title": "Point-to-Point Queues vs. Publish-Subscribe Topics (EIP Ch. 4)",
        "bloom_level": "L2",
        "micro_read": (
            "A Point-to-Point Channel (queue) delivers each message to exactly one consumer; adding "
            "replicas creates Competing Consumers that share load without duplicating work. A "
            "Publish-Subscribe Channel (topic) broadcasts a copy of each message to every subscribed "
            "consumer. Durable subscriptions buffer messages while a subscriber is offline; non-durable "
            "subscriptions drop events published during downtime."
        ),
        "worked_example": {
            "scenario": "1 message published to Queue Q (2 workers) and Topic T (3 subscribers).",
            "subgoals": [
                {"label": "Subgoal 1: Point-to-Point queue", "trace": "Exactly 1 of the 2 workers receives it"},
                {"label": "Subgoal 2: Pub-Sub topic", "trace": "All 3 subscribers receive 1 copy each (3 deliveries)"},
            ],
            "code_lang": "python",
            "code_snippet": (
                "queue_deliveries = 1             # competing consumers\n"
                "topic_deliveries = len(subs)     # fan-out = 3"
            ),
            "final_result": "Queue delivers 1 time; Topic delivers 3 copies.",
        },
        "key_prerequisites": ["sync_vs_async_coupling"],
        "scaffolding_level": "full_worked",
        "questions": [
            {
                "question_id": "q_chan_intro",
                "bloom_level": "L1",
                "question_kind": "intro_probe",
                "prompt": (
                    "3 identical workers (W1, W2, W3) read from a Point-to-Point queue `ship_jobs`, "
                    "and 3 distinct services (Billing, Analytics, Audit) subscribe to a Pub-Sub topic "
                    "`order_events`. One message is sent to each. How many total deliveries happen on "
                    "`ship_jobs` vs. `order_events`?"
                ),
                "expected_answer": (
                    "`ship_jobs` delivers 1 time (to exactly one competing worker); "
                    "`order_events` delivers 3 copies (one to Billing, Analytics, and Audit)."
                ),
                "rubric": {
                    "must_demonstrate": ["ship_jobs = 1 delivery", "order_events = 3 deliveries"],
                    "parrot_traps": ["Defines queue and topic abstractly without counts 1 and 3"],
                    "localized_gap_signals": ["Says 3 deliveries for both"],
                    "slip_tolerance": "Accept 'one' and 'three' or digits 1 and 3.",
                },
                "verifier_spec": {
                    "required_any_groups": [["1", "one"], ["3", "three"], ["competing", "exactly one", "copy", "copies"]],
                    "buzzword_traps": ["loose coupling", "asynchronous messaging", "high throughput", "scalability"],
                    "forbidden_misconceptions": ["3 on ship_jobs", "all 3 workers process"],
                },
                "is_anti_echo": False,
            },
            {
                "question_id": "q_chan_perturb",
                "bloom_level": "L2",
                "question_kind": "perturbation",
                "prompt": (
                    "Fault injection: `Analytics` disconnects from topic `order_events` for 5 minutes "
                    "while 40 events are published. How many of those 40 events does `Analytics` receive "
                    "upon reconnecting under a non-durable vs. durable subscription?"
                ),
                "expected_answer": (
                    "Under a non-durable subscription it receives 0 of the 40 events (missed while offline); "
                    "under a durable subscription the broker buffers them so it receives all 40 events."
                ),
                "rubric": {
                    "must_demonstrate": ["Non-durable -> 0 events", "Durable -> 40 buffered events"],
                    "parrot_traps": ["Says 'durable is more reliable' without 0 vs 40"],
                    "localized_gap_signals": ["Assumes pub-sub always replays offline events"],
                    "slip_tolerance": "Accept 'none' or '0' for non-durable.",
                },
                "verifier_spec": {
                    "required_any_groups": [["0", "none", "miss"], ["40"], ["durable", "buffer"]],
                    "buzzword_traps": ["fault tolerance", "high availability", "loose coupling", "event-driven"],
                    "forbidden_misconceptions": ["both receive 40", "non-durable receives 40"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    {
        "kp_id": "kp_channels_2",
        "node_id": "pub_sub_channels_and_queues",
        "kp_index": 2,
        "title": "Combining Topic Fan-Out with Competing-Consumer Queues",
        "bloom_level": "L3",
        "micro_read": (
            "Real services scale horizontally across multiple replicas. Putting 3 replicas of "
            "InventoryService directly as separate topic subscribers duplicates every event 3 times. "
            "Instead, fan out from the topic into one shared queue (or consumer group) per logical "
            "service so replicas compete for work."
        ),
        "worked_example": {
            "scenario": "Topic `order_created` -> `inv_q` (2 workers) + `email_q` (1 worker); 2 events arrive.",
            "subgoals": [
                {"label": "Subgoal 1: Topic fan-out", "trace": "inv_q gets 2 msgs, email_q gets 2 msgs"},
                {"label": "Subgoal 2: Competing workers on inv_q", "trace": "2 workers process 2 msgs total (1 each)"},
            ],
            "code_lang": "python",
            "code_snippet": (
                "topic_subs = {'order_created': ['inv_q', 'email_q']}\n"
                "# 2 events -> len(inv_q)=2, len(email_q)=2; workers split inv_q"
            ),
            "final_result": "Each logical service processes 2 events, never 4.",
        },
        "key_prerequisites": ["sync_vs_async_coupling"],
        "scaffolding_level": "guided_prompt",
        "questions": [
            {
                "question_id": "q_chan_trace",
                "bloom_level": "L2",
                "question_kind": "trace",
                "prompt": (
                    "Trace `topic_subs = {'order_created': ['inv_q', 'email_q']}` with 2 competing "
                    "workers reading `inv_q`. If 4 `order_created` events arrive, how many messages "
                    "enter `inv_q`, how many enter `email_q`, and how many total messages do the 2 "
                    "`inv_q` workers process combined?"
                ),
                "code_snippet": (
                    "events = 4\n"
                    "inv_q_msgs = events\n"
                    "email_q_msgs = events\n"
                    "inv_workers_combined = inv_q_msgs  # competing consumers"
                ),
                "code_lang": "python",
                "expected_answer": (
                    "4 messages enter inv_q, 4 enter email_q, and the 2 competing workers on inv_q "
                    "process 4 messages combined (not 8)."
                ),
                "rubric": {
                    "must_demonstrate": ["inv_q = 4", "email_q = 4", "combined worker processing = 4"],
                    "parrot_traps": ["Says 'pub-sub scales well' without giving 4, 4, 4"],
                    "localized_gap_signals": ["Multiplies 4 * 2 workers = 8"],
                    "slip_tolerance": "None on 4 vs 8 distinction.",
                },
                "verifier_spec": {
                    "required_any_groups": [["4"], ["inv_q"], ["email_q"], ["combined", "total", "not 8"]],
                    "buzzword_traps": ["horizontal scaling", "loose coupling", "high throughput", "asynchronous"],
                    "forbidden_misconceptions": ["process 8", "8 messages"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_chan_transfer",
                "bloom_level": "L3",
                "question_kind": "transfer",
                "prompt": (
                    "Bug diagnosis transfer: A developer connects 3 replicas of `InventoryService` as "
                    "3 independent topic subscribers on `order_created` (no shared queue or consumer group). "
                    "One `order_created` event arrives for qty=2. Predict the exact inventory bug."
                ),
                "expected_answer": (
                    "All 3 replicas receive a copy of the same event and decrement stock 3 times, "
                    "subtracting 6 units instead of 2 (duplicate processing)."
                ),
                "rubric": {
                    "must_demonstrate": ["All 3 replicas receive the event", "Decrements 3x = 6 instead of 2"],
                    "parrot_traps": ["Says 'use a queue for scalability' without tracing 6 vs 2"],
                    "localized_gap_signals": ["Says only 1 replica gets it"],
                    "slip_tolerance": "Accept '-6' or '6 units' or '3 times'.",
                },
                "verifier_spec": {
                    "required_any_groups": [["6", "3 times", "three times"], ["duplicate", "all 3", "decrement"]],
                    "buzzword_traps": ["loose coupling", "load balancing", "scalability", "event-driven"],
                    "forbidden_misconceptions": ["only one replica", "subtracts 2"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # =========================================================================
    # 3. events_vs_commands (load_bearing_basic, UNEXPANDED -> floor-breakable!)
    # =========================================================================
    {
        "kp_id": "kp_ev_cmd_1",
        "node_id": "events_vs_commands",
        "kp_index": 1,
        "title": "Past-Tense Events vs. Imperative Commands & Passive-Aggressive Anti-Pattern",
        "bloom_level": "L2",
        "micro_read": (
            "An Event (`payment_captured`) announces a past-tense fact to 0..N unknown subscribers "
            "on a pub-sub topic; listeners may ignore it and the publisher does not expect a direct reply. "
            "A Command (`charge_credit_card`) is an imperative instruction sent on a point-to-point queue "
            "to one responsible owner that MUST execute it. Disguising a mandatory command as an event "
            "(Fowler's 'passive-aggressive command') hides tight coupling."
        ),
        "worked_example": {
            "scenario": "Comparing `order_placed` vs. `ship_order`.",
            "subgoals": [
                {"label": "Subgoal 1: Check tense & expectation", "trace": "order_placed = past fact (0..N); ship_order = imperative (1 owner)"},
                {"label": "Subgoal 2: Match channel", "trace": "order_placed -> Topic; ship_order -> Point-to-Point Queue"},
            ],
            "code_lang": "python",
            "code_snippet": (
                "MSG_RULES = {\n"
                "    'order_placed': ('EVENT', 'pub_sub_topic'),\n"
                "    'ship_order':   ('COMMAND', 'point_to_point_queue'),\n"
                "}"
            ),
            "final_result": "Events broadcast facts; Commands direct mandatory work.",
        },
        "key_prerequisites": ["sync_vs_async_coupling"],
        "scaffolding_level": "full_worked",
        "questions": [
            {
                "question_id": "q_ev_cmd_intro",
                "bloom_level": "L1",
                "question_kind": "intro_probe",
                "prompt": (
                    "Classify `payment_captured` and `charge_credit_card` as Event or Command, "
                    "stating each message's sender expectation (optional vs. mandatory) and default channel."
                ),
                "expected_answer": (
                    "`payment_captured` is a past-tense Event (0..N subscribers may ignore, pub-sub topic); "
                    "`charge_credit_card` is an imperative Command (1 target must execute, point-to-point queue)."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "payment_captured = Event / topic / optional listeners",
                        "charge_credit_card = Command / queue / mandatory receiver",
                    ],
                    "parrot_traps": ["Says 'events decouple microservices' without classifying both"],
                    "localized_gap_signals": ["Swaps queue and topic"],
                    "slip_tolerance": "Accept P2P or queue; topic or pub-sub.",
                },
                "verifier_spec": {
                    "required_any_groups": [["payment_captured"], ["charge_credit_card"], ["topic", "pub-sub"], ["queue", "point-to-point"]],
                    "buzzword_traps": ["loose coupling", "microservices", "eventual consistency", "scalability"],
                    "forbidden_misconceptions": ["payment_captured is a command", "charge_credit_card is an event"],
                },
                "is_anti_echo": False,
            },
            {
                "question_id": "q_ev_cmd_perturb",
                "bloom_level": "L2",
                "question_kind": "perturbation",
                "prompt": (
                    "False-friend trap (Fowler 2017): Checkout publishes `user_clicked_buy` as an 'event', "
                    "yet checkout's business contract breaks unless WarehouseService reserves stock immediately. "
                    "Why is this a 'passive-aggressive command', and what failure exposes the hidden coupling?"
                ),
                "expected_answer": (
                    "It is a passive-aggressive command because the sender secretly expects a specific "
                    "recipient to perform a mandatory action; if zero listeners subscribe or WarehouseService "
                    "stops listening, checkout's invariant silently breaks."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Sender expects mandatory action from specific recipient",
                        "Breaks if zero subscribers / listener removed",
                    ],
                    "parrot_traps": ["Says 'use better naming' without identifying hidden mandatory expectation"],
                    "localized_gap_signals": ["Thinks events always require at least one subscriber"],
                    "slip_tolerance": "Accept 'mandatory action' or 'expects recipient to act'.",
                },
                "verifier_spec": {
                    "required_any_groups": [["mandatory", "expects", "must"], ["zero", "no listener", "stops listening", "breaks"]],
                    "buzzword_traps": ["loose coupling", "high availability", "asynchronous messaging", "event-driven"],
                    "forbidden_misconceptions": ["events always require a listener"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    {
        "kp_id": "kp_ev_cmd_2",
        "node_id": "events_vs_commands",
        "kp_index": 2,
        "title": "Enforcing Intent-Channel Alignment",
        "bloom_level": "L3",
        "micro_read": (
            "Mismatching message intent with channel topology creates subtle bugs: sending an imperative "
            "command (`fulfill_order`) over a pub-sub topic with 2 independent subscribers causes duplicate "
            "execution, whereas sending a domain event over a single point-to-point queue blocks future "
            "services from observing it."
        ),
        "worked_example": {
            "scenario": "Routing `issue_refund` vs. `refund_issued`.",
            "subgoals": [
                {"label": "Subgoal 1: issue_refund", "trace": "Command -> queue so refund runs once"},
                {"label": "Subgoal 2: refund_issued", "trace": "Event -> topic so Email and Ledger both observe"},
            ],
            "code_lang": "python",
            "code_snippet": "assert route('issue_refund') == 'queue' and route('refund_issued') == 'topic'",
            "final_result": "Exactly-once command execution + multi-service event observation.",
        },
        "key_prerequisites": ["pub_sub_channels_and_queues"],
        "scaffolding_level": "independent",
        "questions": [
            {
                "question_id": "q_ev_cmd_transfer",
                "bloom_level": "L3",
                "question_kind": "transfer",
                "prompt": (
                    "Assign the exact `(kind, channel)` pair for `fulfill_order` and `order_shipped`, "
                    "and predict the concrete production bug if `fulfill_order` is broadcast to 2 "
                    "independent shipping subscribers on a raw pub-sub topic."
                ),
                "expected_answer": (
                    "`fulfill_order` is (Command, point-to-point queue) and `order_shipped` is "
                    "(Event, pub-sub topic). Broadcasting `fulfill_order` on a pub-sub topic causes "
                    "duplicate fulfillment: 2 shipments sent for 1 order."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "fulfill_order -> Command + queue",
                        "order_shipped -> Event + topic",
                        "Duplicate shipment (2 shipments for 1 order)",
                    ],
                    "parrot_traps": ["Recites 'commands vs events' without predicting 2 duplicate shipments"],
                    "localized_gap_signals": ["Misses duplicate side-effect impact"],
                    "slip_tolerance": "Accept 'duplicate shipment' or 'shipped twice'.",
                },
                "verifier_spec": {
                    "required_any_groups": [["queue"], ["topic"], ["duplicate", "2 shipments", "twice"]],
                    "buzzword_traps": ["loose coupling", "scalability", "microservices", "event-driven"],
                    "forbidden_misconceptions": ["only one ships on topic"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # =========================================================================
    # 4. broker_topology_mechanics (CORE)
    # =========================================================================
    {
        "kp_id": "kp_broker_1",
        "node_id": "broker_topology_mechanics",
        "kp_index": 1,
        "title": "Four Components of Choreographed Broker Topology",
        "bloom_level": "L2",
        "micro_read": (
            "In Richards & Ford's Broker topology, message flow is choreographed across decoupled "
            "services with zero central orchestrator. The 4 components are: (1) Initiating Event, "
            "(2) federated Event Broker (pub-sub topics), (3) Event Processors, and (4) Processing/"
            "Derived Events. Each processor always broadcasts what it did—even if zero consumers "
            "listen today—so future features can subscribe with zero changes to existing processors."
        ),
        "worked_example": {
            "scenario": "Online auction bid flow (`place_bid` -> `BidProc` -> `bid_placed` -> `NotifyProc`).",
            "subgoals": [
                {"label": "Subgoal 1: Initiating event enters broker", "trace": "place_bid -> broker topic"},
                {"label": "Subgoal 2: Processor acts & broadcasts derived event", "trace": "BidProc writes bid, emits bid_placed"},
                {"label": "Subgoal 3: Extensibility", "trace": "Adding FraudProc subscribes to bid_placed; 0 edits to BidProc"},
            ],
            "code_lang": "python",
            "code_snippet": (
                "def run_broker_step(broker, event):\n"
                "    for proc in broker.subscribers(event.topic):\n"
                "        derived = proc.handle(event)\n"
                "        if derived: broker.publish(derived)"
            ),
            "final_result": "Chained pub-sub broadcast with zero central coordinator.",
        },
        "key_prerequisites": ["pub_sub_channels_and_queues", "events_vs_commands"],
        "scaffolding_level": "full_worked",
        "questions": [
            {
                "question_id": "q_broker_intro",
                "bloom_level": "L1",
                "question_kind": "intro_probe",
                "prompt": (
                    "Name the 4 architectural components of the Broker topology (Richards & Ford Ch. 14) "
                    "and explain why an Event Processor should still publish its derived event (e.g., "
                    "`email_sent`) even when 0 consumers currently subscribe to it."
                ),
                "expected_answer": (
                    "The 4 components are: initiating event, event broker, event processor, and "
                    "processing/derived event. Publishing `email_sent` with 0 current subscribers "
                    "gives extensibility: future processors (like email analytics) can subscribe later "
                    "without changing existing processors."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Names all 4 components (initiating event, broker, processor, derived/processing event)",
                        "Explains zero-change extensibility for future subscribers",
                    ],
                    "parrot_traps": ["Says 'fire-and-forget improves scalability' without naming all 4 components"],
                    "localized_gap_signals": ["Includes an event mediator as a Broker component"],
                    "slip_tolerance": "Accept either 'processing event' or 'derived event'.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["initiating"],
                        ["derived", "processing event"],
                        ["future", "extensib", "without changing", "zero changes"],
                    ],
                    "buzzword_traps": ["fire-and-forget", "high scalability", "loose coupling", "microservices"],
                    "forbidden_misconceptions": ["event mediator", "central orchestrator"],
                },
                "is_anti_echo": False,
            },
            {
                "question_id": "q_broker_trace",
                "bloom_level": "L2",
                "question_kind": "trace",
                "prompt": (
                    "Trace this Broker chain for `place_order(id=42)`: OrderProc emits `order_created`; "
                    "PaymentProc emits `payment_applied` and InventoryProc emits `stock_reserved` in parallel "
                    "from `order_created`; FulfillmentProc emits `order_shipped`. Now add a new `AuditProc` "
                    "subscribing to `order_created` and `order_shipped`. How many total derived events are "
                    "published, and how many existing processors require code edits?"
                ),
                "code_snippet": (
                    "published = ['order_created', 'payment_applied', 'stock_reserved', 'order_shipped']\n"
                    "existing_procs_modified = 0"
                ),
                "code_lang": "python",
                "expected_answer": (
                    "4 derived events are published (`order_created`, `payment_applied`, `stock_reserved`, "
                    "`order_shipped`), and 0 existing processors require code edits because AuditProc "
                    "simply subscribes to existing broker topics."
                ),
                "rubric": {
                    "must_demonstrate": ["4 derived events", "0 existing processors edited"],
                    "parrot_traps": ["Claims 'high extensibility' without exact counts 4 and 0"],
                    "localized_gap_signals": ["Counts AuditProc as publishing extra derived events"],
                    "slip_tolerance": "Accept 5 total if explicitly counting initiating place_order + 4 derived.",
                },
                "verifier_spec": {
                    "required_any_groups": [["4"], ["0", "zero", "no existing"], ["order_shipped", "stock_reserved"]],
                    "buzzword_traps": ["loose coupling", "high performance", "event-driven", "microservices"],
                    "forbidden_misconceptions": ["must modify orderproc", "mediator routes to audit"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    {
        "kp_id": "kp_broker_2",
        "node_id": "broker_topology_mechanics",
        "kp_index": 2,
        "title": "Critical-Path Latency in Parallel Pub-Sub Fan-Out",
        "bloom_level": "L3",
        "micro_read": (
            "Because a pub-sub topic fans out concurrently, parallel subscribers overlap in wall-clock "
            "time. End-to-end latency to a downstream leaf event equals the sum of broker hops plus "
            "processor execution times along that specific causal path—NOT the sum of unrelated parallel branches."
        ),
        "worked_example": {
            "scenario": "hop=2ms; Order(10ms) -> [Pay(30ms), Inv(25ms)]; Pay -> Email(15ms).",
            "subgoals": [
                {"label": "Subgoal 1: Trace causal chain to Email", "trace": "hop(2)+Order(10)+hop(2)+Pay(30)+hop(2)+Email(15)"},
                {"label": "Subgoal 2: Exclude parallel Inv(25ms)", "trace": "Total = 61 ms"},
            ],
            "code_lang": "python",
            "code_snippet": "email_done_ms = 2 + 10 + 2 + 30 + 2 + 15  # 61 ms (Inv overlaps Pay)",
            "final_result": "61 ms (Inventory runs concurrently and does not add to Email's path).",
        },
        "key_prerequisites": ["pub_sub_channels_and_queues"],
        "scaffolding_level": "guided_prompt",
        "questions": [
            {
                "question_id": "q_broker_apply",
                "bloom_level": "L3",
                "question_kind": "apply",
                "prompt": (
                    "Compute total wall-clock time from `place_order` entering the broker until "
                    "`email_sent` is published: broker hop = 3 ms each; OrderProc = 12 ms -> emits "
                    "`order_created`; PaymentProc = 45 ms and InventoryProc = 30 ms both consume "
                    "`order_created` in parallel; EmailProc = 20 ms consumes `payment_applied`."
                ),
                "code_snippet": "path_ms = 3 + 12 + 3 + 45 + 3 + 20",
                "code_lang": "python",
                "expected_answer": (
                    "86 ms (3 + 12 + 3 + 45 + 3 + 20 = 86 ms). InventoryProc's 30 ms runs in parallel "
                    "with PaymentProc off `order_created` and does not block EmailProc."
                ),
                "rubric": {
                    "must_demonstrate": ["Exact sum 86 ms", "Excludes parallel InventoryProc 30 ms"],
                    "parrot_traps": ["Says 'async fan-out is faster' without computing 86 ms"],
                    "localized_gap_signals": ["Adds InventoryProc (116 ms) or omits broker hops (77 ms)"],
                    "slip_tolerance": "Accept 86ms or 86 ms.",
                },
                "verifier_spec": {
                    "required_any_groups": [["86"], ["parallel", "concurrent", "overlap", "not block"]],
                    "buzzword_traps": ["high responsiveness", "scalability", "fire-and-forget", "decoupled"],
                    "forbidden_misconceptions": ["116", "119", "77"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    {
        "kp_id": "kp_broker_3",
        "node_id": "broker_topology_mechanics",
        "kp_index": 3,
        "title": "Hidden Logical Flows, Cyclic Storms & Join State in Choreography",
        "bloom_level": "L4",
        "micro_read": (
            "Fowler warns that choreographed Event Notification hides logical flows across services: "
            "no single file describes the end-to-end graph. Two concrete failure modes follow: (1) an "
            "accidental cyclic subscription triggers an infinite broadcast storm, and (2) fan-in joins "
            "(waiting for BOTH payment and inventory) force downstream processors to build local "
            "stateful aggregators and timeouts."
        ),
        "worked_example": {
            "scenario": "A -> topic1 -> B -> topic2 -> A accidental subscription cycle.",
            "subgoals": [
                {"label": "Subgoal 1: Trace cycle", "trace": "A emits t1 -> B emits t2 -> A re-emits t1 forever"},
                {"label": "Subgoal 2: Root cause", "trace": "No central workflow spec sees the cross-service cycle"},
            ],
            "code_lang": "python",
            "code_snippet": "# Cycle: order_created -> stock_updated -> price_adjusted -> order_created (infinite loop)",
            "final_result": "Broadcast storm saturates broker queues until circuit-broken.",
        },
        "key_prerequisites": ["events_vs_commands"],
        "scaffolding_level": "independent",
        "questions": [
            {
                "question_id": "q_broker_perturb",
                "bloom_level": "L4",
                "question_kind": "perturbation",
                "prompt": (
                    "Fault injection: InventoryProc consumes `order_created` -> emits `stock_updated`; "
                    "CatalogProc consumes `stock_updated` -> emits `price_adjusted`; a new commit "
                    "subscribes OrderProc to `price_adjusted` which re-emits `order_created`. "
                    "Diagnose the exact runtime failure mode and explain why pure Broker choreography "
                    "fails to catch it in one place before production."
                ),
                "expected_answer": (
                    "This creates an infinite event loop / broadcast storm (`order_created -> stock_updated "
                    "-> price_adjusted -> order_created`). Pure Broker choreography hides the end-to-end "
                    "graph across separate services with no central workflow definition to detect the cycle."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Identifies infinite loop / cyclic broadcast storm",
                        "Explains lack of explicit centralized workflow graph",
                    ],
                    "parrot_traps": ["Says 'choreography is hard to debug' without naming the cycle/infinite loop"],
                    "localized_gap_signals": ["Blames broker hardware instead of cyclic subscriptions"],
                    "slip_tolerance": "Accept infinite loop, feedback loop, or broadcast storm.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["infinite", "loop", "cycle", "storm"],
                        ["no central", "hidden", "across separate", "not explicit"],
                    ],
                    "buzzword_traps": ["loose coupling", "high scalability", "eventual consistency", "fault tolerance"],
                    "forbidden_misconceptions": ["broker detects automatically", "stops after one hop"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_broker_transfer",
                "bloom_level": "L4",
                "question_kind": "transfer",
                "prompt": (
                    "In a pure Broker topology, FulfillmentProc must ship an order ONLY after BOTH "
                    "`payment_applied` AND `stock_reserved` arrive from independent processors. "
                    "If `stock_reserved` arrives 2 seconds before `payment_applied`, why can't "
                    "FulfillmentProc stay stateless, and what concrete state must it store?"
                ),
                "expected_answer": (
                    "Because the broker performs no workflow join, FulfillmentProc must store local "
                    "aggregator/join state keyed by `order_id` (recording that `stock_reserved` arrived "
                    "and waiting for `payment_applied`, plus timeout handling)."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Broker does not perform workflow join",
                        "Local stateful aggregator keyed by order_id (+ timeout)",
                    ],
                    "parrot_traps": ["Says 'use async queues' without specifying order_id join state"],
                    "localized_gap_signals": ["Assumes broker automatically joins two separate topics"],
                    "slip_tolerance": "Accept correlation key or order_id.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["join", "aggregator", "both"],
                        ["order_id", "correlation", "local state", "store"],
                    ],
                    "buzzword_traps": ["loose coupling", "fire-and-forget", "scalability", "microservices"],
                    "forbidden_misconceptions": ["broker joins topics automatically", "stays stateless"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # =========================================================================
    # 5. mediator_topology_mechanics (CORE)
    # =========================================================================
    {
        "kp_id": "kp_mediator_1",
        "node_id": "mediator_topology_mechanics",
        "kp_index": 1,
        "title": "Five Components, Point-to-Point Commands & Correlation Identifiers",
        "bloom_level": "L2",
        "micro_read": (
            "Richards & Ford's Mediator topology introduces a central Event Mediator (EIP Process "
            "Manager) to orchestrate multi-step flows. Its 5 components are: (1) Initiating Event, "
            "(2) Initiating Event Queue, (3) Event Mediator, (4) dedicated point-to-point Event Channels "
            "(queues), and (5) Event Processors. Processors execute imperative commands and reply "
            "directly to the mediator with a Correlation Identifier—they do NOT broadcast derived events."
        ),
        "worked_example": {
            "scenario": "OrderMediator runs Step 1 `create_order`, Step 2 `apply_payment` + `reserve_stock`, Step 3 `fulfill_order`.",
            "subgoals": [
                {"label": "Subgoal 1: Dispatch command + corr_id", "trace": "Mediator -> queue('apply_payment', corr='ord-77')"},
                {"label": "Subgoal 2: Processor replies, no broadcast", "trace": "PaymentProc -> Mediator('OK', corr='ord-77')"},
            ],
            "code_lang": "python",
            "code_snippet": (
                "steps = [['create_order'], ['apply_payment', 'reserve_stock'], ['fulfill_order']]\n"
                "# 4 commands + 4 replies = 8 messages; all tagged with corr_id='ord-77'"
            ),
            "final_result": "Mediator owns ordering and correlates all concurrent workflow instances.",
        },
        "key_prerequisites": ["pub_sub_channels_and_queues", "events_vs_commands"],
        "scaffolding_level": "full_worked",
        "questions": [
            {
                "question_id": "q_med_intro",
                "bloom_level": "L1",
                "question_kind": "intro_probe",
                "prompt": (
                    "List the 5 architectural components of the Mediator topology and state the strict "
                    "communication rule for Event Processors after they finish processing a step "
                    "(contrasting against Broker topology)."
                ),
                "expected_answer": (
                    "The 5 components are: initiating event, event queue, event mediator, event channels "
                    "(point-to-point queues), and event processors. Processors reply/acknowledge back to "
                    "the mediator and do NOT broadcast derived events to the rest of the system."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Names all 5 components",
                        "Processors reply to mediator and do NOT broadcast derived events",
                    ],
                    "parrot_traps": ["Says 'mediator orchestrates workflow' without naming the 5 components and no-broadcast rule"],
                    "localized_gap_signals": ["Says mediator processors broadcast events to topics"],
                    "slip_tolerance": "Accept 'respond back' or 'acknowledge' to mediator.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["event queue", "initiating"],
                        ["channel", "queues"],
                        ["not broadcast", "do not advertise", "reply", "respond"],
                    ],
                    "buzzword_traps": ["loose coupling", "high availability", "scalability", "microservices"],
                    "forbidden_misconceptions": ["processors broadcast derived events"],
                },
                "is_anti_echo": False,
            },
            {
                "question_id": "q_med_trace",
                "bloom_level": "L2",
                "question_kind": "trace",
                "prompt": (
                    "Trace `OrderMediator` processing `order_id=77`: Step 1 sends `create_order` -> reply; "
                    "Step 2 sends `apply_payment` and `reserve_stock` in parallel -> both reply; Step 3 "
                    "sends `fulfill_order` -> reply. Count total command+reply messages exchanged with "
                    "processors, and explain why `correlation_id='corr-77'` is mandatory when 500 orders "
                    "run concurrently."
                ),
                "code_snippet": "commands = 4\nreplies = 4\ntotal_msgs = commands + replies",
                "code_lang": "python",
                "expected_answer": (
                    "8 messages total (4 commands + 4 replies). `correlation_id='corr-77'` is mandatory "
                    "so the mediator can route each asynchronous reply back to order 77's exact in-flight "
                    "workflow state instance among the 500 concurrent orders."
                ),
                "rubric": {
                    "must_demonstrate": ["8 total messages (4 commands + 4 replies)", "Routes async replies to correct order instance"],
                    "parrot_traps": ["Mentions orchestration without computing 8 or explaining correlation routing"],
                    "localized_gap_signals": ["Counts only 4 commands and forgets 4 replies"],
                    "slip_tolerance": "Accept 8 messages (or 9 if counting the initiating event).",
                },
                "verifier_spec": {
                    "required_any_groups": [["8"], ["corr-77", "correlation"], ["instance", "route", "match", "500"]],
                    "buzzword_traps": ["centralized control", "workflow engine", "scalability", "event-driven"],
                    "forbidden_misconceptions": ["4 messages total", "correlation id is optional"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    {
        "kp_id": "kp_mediator_2",
        "node_id": "mediator_topology_mechanics",
        "kp_index": 2,
        "title": "Mediator Implementation Tiers & Delegation Model",
        "bloom_level": "L3",
        "micro_read": (
            "Richards & Ford classify event mediators into three complexity tiers: (1) Simple mediators "
            "(Apache Camel, Spring Integration) for straightforward coded routing/error handling; "
            "(2) BPEL engines (Apache ODE) for complex conditional branching and automated retries; "
            "(3) BPM engines (jBPM) for long-running workflows requiring human approval. In the "
            "Mediator Delegation Model, a Simple mediator receives all events and forwards hard/complex "
            "ones to BPEL/BPM."
        ),
        "worked_example": {
            "scenario": "Routing 2 workflows through Simple Mediator entry point.",
            "subgoals": [
                {"label": "Subgoal 1: Simple linear update", "trace": "Handled directly by Apache Camel"},
                {"label": "Subgoal 2: Human-approval loan", "trace": "Delegated from Simple Mediator -> BPM engine"},
            ],
            "code_lang": "python",
            "code_snippet": (
                "def delegate(event):\n"
                "    if event.needs_human_approval: return 'BPM'\n"
                "    if event.complex_branches:     return 'BPEL'\n"
                "    return 'SIMPLE_MEDIATOR'"
            ),
            "final_result": "Avoids over-engineering simple flows while supporting human pauses.",
        },
        "key_prerequisites": ["events_vs_commands"],
        "scaffolding_level": "guided_prompt",
        "questions": [
            {
                "question_id": "q_med_apply",
                "bloom_level": "L3",
                "question_kind": "apply",
                "prompt": (
                    "Apply Richards & Ford's Mediator Delegation Model to 3 events: "
                    "(A) fixed 3-step `update_address`; "
                    "(B) conditional multi-branch `rebalance_portfolio` with automated retry/redirection; "
                    "(C) `place_block_trade` >10,000 shares pausing up to 4 hours for senior-trader manual approval. "
                    "Assign each to Simple, BPEL, or BPM and state which tier receives events first."
                ),
                "expected_answer": (
                    "All events enter a Simple mediator (e.g., Camel/Spring Integration) first: it handles "
                    "(A) directly, delegates (B) to a BPEL engine for dynamic conditional error paths, and "
                    "delegates (C) to a BPM engine (e.g., jBPM) for long-running human intervention."
                ),
                "rubric": {
                    "must_demonstrate": ["Simple entry point", "A -> Simple", "B -> BPEL", "C -> BPM (human pause)"],
                    "parrot_traps": ["Says 'use a workflow engine' without mapping A/B/C to Simple/BPEL/BPM"],
                    "localized_gap_signals": ["Assigns human approval to BPEL instead of BPM"],
                    "slip_tolerance": "Accept Temporal/BPMN alongside BPM for C if human-pause rationale is stated.",
                },
                "verifier_spec": {
                    "required_any_groups": [["simple"], ["bpel"], ["bpm"], ["human", "manual", "approval"]],
                    "buzzword_traps": ["enterprise service bus", "loose coupling", "scalability", "microservices"],
                    "forbidden_misconceptions": ["bpel handles human approval best", "bpm handles all simple events"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    {
        "kp_id": "kp_mediator_3",
        "node_id": "mediator_topology_mechanics",
        "kp_index": 3,
        "title": "Mediator Bottlenecks, Domain Partitioning & Split-Brain Control",
        "bloom_level": "L4",
        "micro_read": (
            "Because every step passes through the mediator, a single global mediator becomes both a "
            "throughput bottleneck and a single point of failure (SPOF). Production designs deploy "
            "multiple domain-scoped mediators (e.g., OrderMediator, CustomerMediator). Mixing stealth "
            "processor broadcasts inside a mediated flow breaks single-owner workflow visibility."
        ),
        "worked_example": {
            "scenario": "Mediator CPU = 0.5 ms/event on 2 cores -> 4,000 events/sec cap; demand = 5,000/sec.",
            "subgoals": [
                {"label": "Subgoal 1: Compute saturation", "trace": "5000 - 4000 = +1000 events/sec backlog"},
                {"label": "Subgoal 2: Partition by domain", "trace": "Split OrderMediator + CustomerMediator"},
            ],
            "code_lang": "python",
            "code_snippet": "capacity = cores * (1000.0 / cpu_ms_per_event)  # 4 * 1000 / 1.0 = 4000/s",
            "final_result": "Domain-scoped mediators lift the central bottleneck while preserving workflow control.",
        },
        "key_prerequisites": ["broker_topology_mechanics"],
        "scaffolding_level": "independent",
        "questions": [
            {
                "question_id": "q_med_perturb",
                "bloom_level": "L4",
                "question_kind": "perturbation",
                "prompt": (
                    "Parameter shift: A single global `EnterpriseMediator` receives 6,000 initiating "
                    "events/sec. Each event takes 4 mediator hops x 0.25 ms CPU = 1.0 ms CPU total on a "
                    "4-core machine (max capacity = 4,000 events/sec). Compute the backlog growth rate "
                    "per second, and contrast fixing this via domain-scoped mediators vs. switching to Broker."
                ),
                "code_snippet": "capacity_eps = 4 * (1000 / (4 * 0.25))  # 4000\nbacklog_per_sec = 6000 - capacity_eps",
                "code_lang": "python",
                "expected_answer": (
                    "Backlog grows by 2,000 events/sec (6,000 - 4,000). Splitting into domain-scoped "
                    "mediators (e.g., OrderMediator, CustomerMediator) removes the single SPOF/bottleneck "
                    "while preserving workflow control; switching to Broker eliminates central coordination "
                    "for higher scalability at the cost of losing workflow state/restart."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Computes 2,000 events/sec backlog growth",
                        "Domain-scoped mediators retain control while scaling",
                        "Broker removes central bottleneck but sacrifices workflow control",
                    ],
                    "parrot_traps": ["Says 'mediator is a bottleneck' without computing 2000/s or contrasting fixes"],
                    "localized_gap_signals": ["Computes 4000 capacity wrong (forgets 4 cores)"],
                    "slip_tolerance": "Accept 2000 or 2,000.",
                },
                "verifier_spec": {
                    "required_any_groups": [["2000", "2,000"], ["domain"], ["workflow", "control", "restart"]],
                    "buzzword_traps": ["horizontal scaling", "loose coupling", "high availability", "microservices"],
                    "forbidden_misconceptions": ["0 backlog", "mediator scales identically to broker"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_med_transfer",
                "bloom_level": "L4",
                "question_kind": "transfer",
                "prompt": (
                    "Inside a Mediator topology, an engineer makes `InventoryProcessor` secretly publish "
                    "an `inventory_low` pub-sub event directly to `SupplierProcessor` while `OrderMediator` "
                    "still orchestrates `restock_item` commands. Diagnose the exact invariant broken and "
                    "concrete production failure that follows."
                ),
                "expected_answer": (
                    "It breaks single-owner workflow control, creating split-brain coordination between "
                    "hidden choreography and central orchestration: `OrderMediator`'s persistent state "
                    "misses the side channel, leading to duplicate restock orders or inconsistent status."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Breaks single-owner workflow control / split-brain flow",
                        "Duplicate restocks or stale mediator state",
                    ],
                    "parrot_traps": ["Says 'bad coupling' without naming split-brain state / duplicate restocks"],
                    "localized_gap_signals": ["Thinks processors in Mediator should broadcast events"],
                    "slip_tolerance": "Accept 'duplicate' or 'inconsistent state'.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["split-brain", "single-owner", "control", "hidden"],
                        ["duplicate", "inconsistent", "misses", "stale"],
                    ],
                    "buzzword_traps": ["loose coupling", "scalability", "event-driven", "microservices"],
                    "forbidden_misconceptions": ["processors should always broadcast in mediator"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # =========================================================================
    # 6. workflow_state_and_error_handling (CORE)
    # =========================================================================
    {
        "kp_id": "kp_err_1",
        "node_id": "workflow_state_and_error_handling",
        "kp_index": 1,
        "title": "Mid-Workflow Failure Trace: Broker vs. Mediator State",
        "bloom_level": "L3",
        "micro_read": (
            "Error handling separates Broker from Mediator sharply. When step 2 (`apply_payment`) fails "
            "with `CARD_EXPIRED`, a Broker chain has no central owner to pause downstream steps or "
            "restart from step 3 later—parallel processors may already have mutated state. A Mediator "
            "catches the error reply, halts step 3 (`fulfill_order`), persists `step=2_PAUSED` in its "
            "datastore, and resumes cleanly at step 3 once payment succeeds."
        ),
        "worked_example": {
            "scenario": "Order 91: Step 1 `create_order` OK -> Step 2 `apply_payment` CARD_EXPIRED -> Step 3 `fulfill_order`.",
            "subgoals": [
                {"label": "Subgoal 1: Broker behavior", "trace": "No global state; Payment emits payment_failed; no restart anchor"},
                {"label": "Subgoal 2: Mediator behavior", "trace": "Halts fulfill_order, persists state='PAUSED_STEP_2', resumes Step 3 later"},
            ],
            "code_lang": "python",
            "code_snippet": (
                "if reply.status == 'CARD_EXPIRED':\n"
                "    mediator_db.save(order_id=91, state='PAUSED_AT_PAYMENT', next_step='fulfill_order')\n"
                "    return  # do NOT dispatch fulfill_order"
            ),
            "final_result": "Mediator guarantees fulfill_order never runs unpaid and supports clean restart.",
        },
        "key_prerequisites": ["broker_topology_mechanics", "mediator_topology_mechanics"],
        "scaffolding_level": "full_worked",
        "questions": [
            {
                "question_id": "q_err_trace",
                "bloom_level": "L2",
                "question_kind": "trace",
                "prompt": (
                    "Trace `order_id=91`: Step 1 `create_order` succeeds; Step 2 `apply_payment` returns "
                    "`CARD_EXPIRED`; Step 3 is `fulfill_order`. Contrast what happens to `fulfill_order` "
                    "and workflow restartability under (a) Broker topology vs. (b) Mediator topology."
                ),
                "expected_answer": (
                    "(a) Broker has no central workflow state or restart point—parallel consumers may "
                    "already have reacted to `order_created` while `payment_failed` fires asynchronously. "
                    "(b) Mediator halts before dispatching `fulfill_order`, persists the paused state "
                    "in its datastore, and restarts cleanly at Step 3 once payment succeeds."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Broker: no central state / no restart point",
                        "Mediator: halts fulfill_order, persists state, resumes at Step 3",
                    ],
                    "parrot_traps": ["Says 'mediator has better error handling' without tracing halt + persist + resume Step 3"],
                    "localized_gap_signals": ["Claims broker automatically rolls back Step 1"],
                    "slip_tolerance": "Accept 'step 3' or 'fulfill_order'.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["no central", "no restart", "async"],
                        ["halt", "stop", "does not dispatch", "pause"],
                        ["persist", "datastore", "resume", "step 3"],
                    ],
                    "buzzword_traps": ["eventual consistency", "fault tolerance", "loose coupling", "high availability"],
                    "forbidden_misconceptions": ["broker automatically rolls back", "mediator still ships"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_err_perturb",
                "bloom_level": "L3",
                "question_kind": "perturbation",
                "prompt": (
                    "Fault injection in Broker topology: `OrderProc` emits `order_created`; `InventoryProc` "
                    "reserves 1 GPU and emits `stock_reserved`; concurrently `PaymentProc` fails with "
                    "`INSUFFICIENT_FUNDS` and emits `payment_failed`. If `InventoryProc` never subscribed "
                    "to `payment_failed`, what exact data consistency anomaly persists indefinitely?"
                ),
                "expected_answer": (
                    "An orphaned/leaked inventory reservation persists indefinitely: the 1 GPU stays "
                    "locked/decremented for an unpaid order because no central coordinator enforces "
                    "a compensating release."
                ),
                "rubric": {
                    "must_demonstrate": ["Orphaned/locked GPU inventory for unpaid order", "No central coordinator releases it"],
                    "parrot_traps": ["Says 'eventual consistency issue' without identifying locked/leaked GPU stock"],
                    "localized_gap_signals": ["Thinks broker auto-undoes InventoryProc's DB write"],
                    "slip_tolerance": "Accept leaked, locked, stuck, or orphaned stock.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["orphan", "leak", "locked", "stuck", "reserved"],
                        ["gpu", "inventory", "stock"],
                        ["unpaid", "no central", "release", "compensat"],
                    ],
                    "buzzword_traps": ["eventual consistency", "loose coupling", "high scalability", "event-driven"],
                    "forbidden_misconceptions": ["broker rolls back inventory", "acid transaction"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    {
        "kp_id": "kp_err_2",
        "node_id": "workflow_state_and_error_handling",
        "kp_index": 2,
        "title": "Restartability vs. Compensating Sagas & Dead Letter Channels",
        "bloom_level": "L4",
        "micro_read": (
            "A Mediator's persistent state handles forward recovery (pausing at Step 2 and resuming when "
            "fixed), but once Step 1 (`reserve_stock`) has already committed in Inventory's local DB and "
            "the order is permanently cancelled at Step 2, rolling back requires a compensating command "
            "(`release_stock`)—the Horizon of Distributed Sagas. For unparseable poison messages, EIP's "
            "Dead Letter Channel (DLC) bounds retries to prevent infinite redelivery loops."
        ),
        "worked_example": {
            "scenario": "Poison message crashes worker; max_retries=3 -> route to DLC.",
            "subgoals": [
                {"label": "Subgoal 1: Without DLC", "trace": "NACK -> redeliver forever -> worker pool starved"},
                {"label": "Subgoal 2: With DLC", "trace": "Attempt 3 fails -> move to dead_letter_queue -> healthy msgs flow"},
            ],
            "code_lang": "python",
            "code_snippet": (
                "if msg.retries >= 3:\n"
                "    broker.move_to('dead_letter_channel', msg)  # prevents poison-pill loop"
            ),
            "final_result": "DLC isolates poison messages without silent deletion or queue blockage.",
        },
        "key_prerequisites": ["mediator_topology_mechanics"],
        "scaffolding_level": "independent",
        "questions": [
            {
                "question_id": "q_err_analyze",
                "bloom_level": "L4",
                "question_kind": "analyze",
                "prompt": (
                    "In a Mediator workflow, Step 1 (`reserve_stock`) commits in Inventory's local DB, "
                    "then Step 2 (`charge_card`) fails. Contrast two outcomes: (a) customer updates the "
                    "card 10 minutes later; (b) customer cancels permanently. Explain why Mediator state "
                    "alone solves (a) whereas (b) crosses into the Distributed Sagas horizon."
                ),
                "expected_answer": (
                    "For (a), Mediator's persistent state pauses at Step 2 and resumes forward execution "
                    "once payment succeeds. For (b), Step 1 already committed in Inventory's local DB, "
                    "so Mediator cannot use a single ACID rollback—it must execute an explicit compensating "
                    "command (`release_stock`), which is the Distributed Saga pattern."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "(a) Forward pause/resume from Mediator datastore",
                        "(b) Local DB already committed -> needs explicit compensating command (release_stock / Saga)",
                    ],
                    "parrot_traps": ["Says 'mediator guarantees ACID consistency' (false across separate DBs!)"],
                    "localized_gap_signals": ["Assumes Mediator has a distributed two-phase rollback"],
                    "slip_tolerance": "Accept undo/compensating action.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["pause", "resume", "forward"],
                        ["committed", "local db", "already"],
                        ["compensat", "release_stock", "undo", "saga"],
                    ],
                    "buzzword_traps": ["acid transaction", "strong consistency", "loose coupling", "high availability"],
                    "forbidden_misconceptions": ["mediator rolls back inventory db automatically", "single acid transaction"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_err_transfer",
                "bloom_level": "L4",
                "question_kind": "transfer",
                "prompt": (
                    "A malformed JSON 'poison pill' arrives on a point-to-point queue with automatic "
                    "redelivery on worker crash. Trace what happens to healthy messages behind it "
                    "without a Dead Letter Channel, and specify how EIP's Dead Letter Channel + retry "
                    "threshold resolves it without silent data loss."
                ),
                "expected_answer": (
                    "Without a DLC, the poison message crashes workers in an infinite redelivery loop, "
                    "starving workers and stalling healthy messages. With a max-retry threshold (e.g., 3), "
                    "the broker routes the poison message to the Dead Letter Channel for inspection/replay "
                    "while healthy messages keep flowing."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Infinite redelivery loop / worker starvation",
                        "Max retries moves message to DLC preserving it for inspection (no silent drop)",
                    ],
                    "parrot_traps": ["Says 'use error handling' without poison-pill loop + max retries + DLC"],
                    "localized_gap_signals": ["Suggests simply deleting failed messages on first crash"],
                    "slip_tolerance": "Accept any concrete retry threshold.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["infinite", "loop", "starv", "stall", "block"],
                        ["retry", "retries", "threshold"],
                        ["dead letter", "dlc", "inspect"],
                    ],
                    "buzzword_traps": ["fault tolerance", "high availability", "loose coupling", "scalability"],
                    "forbidden_misconceptions": ["delete immediately", "broker fixes json"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # =========================================================================
    # 7. event_payload_patterns_and_streaming (CORE)
    # =========================================================================
    {
        "kp_id": "kp_payload_1",
        "node_id": "event_payload_patterns_and_streaming",
        "kp_index": 1,
        "title": "Event Notification vs. Event-Carried State Transfer (Fowler 2017)",
        "bloom_level": "L3",
        "micro_read": (
            "Fowler separates two often-conflated payload patterns: (1) Event Notification sends a "
            "minimal signal (`{cust_id: 505}`), forcing interested consumers to call back to the "
            "source system for details (low payload size, but query load and availability coupling "
            "back to the source). (2) Event-Carried State Transfer (ECST) embeds the changed fields "
            "so consumers maintain local copies (zero callback latency, resilience during source "
            "outages, at the cost of duplicated data and eventual consistency)."
        ),
        "worked_example": {
            "scenario": "5 subscribers consume `customer_updated` at 100 updates/sec.",
            "subgoals": [
                {"label": "Subgoal 1: Event Notification callback load", "trace": "5 * 100 = 500 GET RPS on CustomerService"},
                {"label": "Subgoal 2: ECST callback load", "trace": "0 GET RPS; each consumer updates local replica"},
            ],
            "code_lang": "python",
            "code_snippet": (
                "notif_event = {'type': 'customer_updated', 'cust_id': 505}\n"
                "ecst_event  = {'type': 'customer_updated', 'cust_id': 505, 'address': '42 Oak St'}"
            ),
            "final_result": "ECST eliminates 500 callback RPS and survives CustomerService downtime.",
        },
        "key_prerequisites": ["broker_topology_mechanics"],
        "scaffolding_level": "full_worked",
        "questions": [
            {
                "question_id": "q_pay_intro",
                "bloom_level": "L2",
                "question_kind": "intro_probe",
                "prompt": (
                    "`CustomerService` updates `cust_id=505`'s address. Contrast the event payload and "
                    "network behavior for `OrderService` under Event Notification vs. Event-Carried "
                    "State Transfer (ECST), including what happens if `CustomerService` goes offline."
                ),
                "expected_answer": (
                    "Event Notification sends minimal `{cust_id: 505}`, forcing OrderService to issue a "
                    "callback request to CustomerService (which fails if CustomerService is offline). "
                    "ECST embeds the new address in the event so OrderService updates a local copy with "
                    "0 callbacks and continues operating during CustomerService outages."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Notification: minimal ID + callback query + fails on source outage",
                        "ECST: embeds state + local copy + 0 callbacks + survives outage",
                    ],
                    "parrot_traps": ["Says 'ECST transfers state' without callback vs local-copy outage contrast"],
                    "localized_gap_signals": ["Confuses ECST with Event Sourcing"],
                    "slip_tolerance": "Accept GET/query/callback.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["callback", "query", "call back", "fetch"],
                        ["local", "copy", "replica"],
                        ["offline", "outage", "unavailable", "down"],
                    ],
                    "buzzword_traps": ["loose coupling", "high scalability", "event-driven", "microservices"],
                    "forbidden_misconceptions": ["event notification carries full state", "ecst requires callback"],
                },
                "is_anti_echo": False,
            },
            {
                "question_id": "q_pay_perturb",
                "bloom_level": "L3",
                "question_kind": "perturbation",
                "prompt": (
                    "Parameter shift: 12 downstream services subscribe to `customer_updated` firing at "
                    "500 updates/sec. Under Event Notification, each subscriber queries `CustomerService` "
                    "on every event. Compute the resulting callback RPS hitting `CustomerService`, and "
                    "state the exact trade-offs paid if you switch to ECST."
                ),
                "code_snippet": "callback_rps = 12 * 500",
                "code_lang": "python",
                "expected_answer": (
                    "Callback load is 6,000 RPS (12 * 500). Switching to ECST drops callback load to 0 RPS "
                    "and removes source-outage coupling, at the cost of larger payloads, 12 duplicated "
                    "local state copies, receiver state-management complexity, and eventual consistency."
                ),
                "rubric": {
                    "must_demonstrate": ["Computes 6,000 RPS", "ECST drops callbacks to 0", "Names duplicated copies / eventual consistency"],
                    "parrot_traps": ["Says 'ECST reduces load' without 6000 RPS and duplication trade-off"],
                    "localized_gap_signals": ["Adds 12 + 500 instead of multiplying"],
                    "slip_tolerance": "Accept 6000 or 6,000.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["6000", "6,000"],
                        ["0", "zero"],
                        ["duplicat", "copies", "eventual", "storage"],
                    ],
                    "buzzword_traps": ["loose coupling", "high performance", "microservices", "event-driven"],
                    "forbidden_misconceptions": ["512", "ecst gives strong consistency"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    {
        "kp_id": "kp_payload_2",
        "node_id": "event_payload_patterns_and_streaming",
        "kp_index": 2,
        "title": "AMQP/JMS Transient Queues vs. Log-Based Brokers (Kleppmann DDIA Ch. 11)",
        "bloom_level": "L3",
        "micro_read": (
            "Kleppmann (DDIA Ch. 11) contrasts two broker storage models: (1) AMQP/JMS-style brokers "
            "delete messages upon per-message ACK (destructive reads), allow message-by-message parallel "
            "workers, and can reorder messages on redelivery. (2) Log-based brokers (Kafka/Kinesis) "
            "append to partitioned disk logs with monotonic offsets: reading is non-destructive "
            "(enabling replay by resetting offsets), ordering holds within a partition, and consumer "
            "group parallelism is capped at the partition count."
        ),
        "worked_example": {
            "scenario": "Kafka topic with 2 partitions, consumer group with 3 consumers.",
            "subgoals": [
                {"label": "Subgoal 1: Partition assignment", "trace": "P0->C0, P1->C1, C2 is idle (max active = 2)"},
                {"label": "Subgoal 2: Replay", "trace": "Reset C1 offset from 200 back to 100 -> non-destructive re-read"},
            ],
            "code_lang": "python",
            "code_snippet": (
                "active_consumers = min(num_partitions, num_consumers)  # min(3, 5) = 3\n"
                "idle_consumers   = max(0, num_consumers - num_partitions)  # 2"
            ),
            "final_result": "Kafka trades fine-grained per-message load balancing for high-throughput ordered replay.",
        },
        "key_prerequisites": ["pub_sub_channels_and_queues"],
        "scaffolding_level": "guided_prompt",
        "questions": [
            {
                "question_id": "q_stream_trace",
                "bloom_level": "L3",
                "question_kind": "trace",
                "prompt": (
                    "Trace Kafka topic `orders` with 3 partitions (P0, P1, P2) and consumer group `G1` "
                    "running 5 consumer instances (C0..C4). A bug corrupts downstream balances for offsets "
                    "100..150 on P1. (a) How many consumers in `G1` actively read partitions and how many "
                    "sit idle? (b) Why can `G1` replay offsets 100..150 on Kafka, whereas an AMQP queue "
                    "consumer cannot after ACKing?"
                ),
                "code_snippet": "active = min(3, 5)\nidle = 5 - active",
                "code_lang": "python",
                "expected_answer": (
                    "(a) 3 consumers actively read partitions and 2 sit idle because parallelism within a "
                    "consumer group is capped at the 3 partitions. (b) Kafka reads are non-destructive "
                    "(consumers reset their offset back to 100), whereas AMQP deletes messages upon ACK."
                ),
                "rubric": {
                    "must_demonstrate": ["3 active, 2 idle", "Kafka non-destructive offset reset vs AMQP destructive ACK delete"],
                    "parrot_traps": ["Says 'Kafka supports replay' without 3 active / 2 idle and destructive-ACK mechanism"],
                    "localized_gap_signals": ["Thinks all 5 consumers share the 3 partitions simultaneously"],
                    "slip_tolerance": "Accept digits or words for 3 and 2.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["3"],
                        ["2", "idle"],
                        ["offset", "non-destructive"],
                        ["delete", "destructive", "ack"],
                    ],
                    "buzzword_traps": ["high throughput", "distributed streaming", "scalability", "loose coupling"],
                    "forbidden_misconceptions": ["all 5 active", "amqp replays after ack"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    {
        "kp_id": "kp_payload_3",
        "node_id": "event_payload_patterns_and_streaming",
        "kp_index": 3,
        "title": "Workload-to-Broker Matching & ECST vs. Event Sourcing Boundary",
        "bloom_level": "L4",
        "micro_read": (
            "Choosing between AMQP and Kafka depends on per-message cost and ordering: slow, variable-cost "
            "tasks suffer head-of-line blocking inside a single-threaded Kafka partition, making AMQP "
            "superior when order doesn't matter; high-throughput ordered streams with replay favor Kafka "
            "(partitioned by entity key). Crucially, putting ECST events on Kafka is NOT Event Sourcing "
            "if a mutable database remains the system of record."
        ),
        "worked_example": {
            "scenario": "Video transcoding (20s/msg, unordered) vs. Ledger updates (0.1ms/msg, ordered by account_id).",
            "subgoals": [
                {"label": "Subgoal 1: Transcoding", "trace": "AMQP queue -> avoids head-of-line blocking across workers"},
                {"label": "Subgoal 2: Ledger", "trace": "Kafka partitioned by account_id -> ordered + replayable"},
            ],
            "code_lang": "python",
            "code_snippet": "partition = hash(account_id) % num_partitions  # preserves per-account order",
            "final_result": "Match broker mechanics to processing latency, ordering, and replay requirements.",
        },
        "key_prerequisites": ["broker_topology_mechanics"],
        "scaffolding_level": "independent",
        "questions": [
            {
                "question_id": "q_stream_analyze",
                "bloom_level": "L4",
                "question_kind": "analyze",
                "prompt": (
                    "Under Kleppmann (DDIA Ch. 11), assign two workloads to AMQP/JMS vs. Log-based (Kafka): "
                    "Workload X renders heavy PDFs (2s-30s each, order irrelevant); Workload Y processes "
                    "200k ledger events/sec (0.1 ms each, strict per-account ordering + 7-day replay). "
                    "State the exact failure mode if you swap them."
                ),
                "expected_answer": (
                    "Assign Workload X to AMQP/JMS and Workload Y to Kafka (partitioned by account_id). "
                    "If swapped: running slow PDFs on Kafka causes head-of-line blocking behind a 30s "
                    "message within a partition; running the ledger on AMQP loses 7-day replay (destructive "
                    "ACK deletion) and risks out-of-order redelivery across competing consumers."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "X -> AMQP, Y -> Kafka (keyed by account_id)",
                        "Swap failure 1: head-of-line blocking on Kafka",
                        "Swap failure 2: destructive reads / out-of-order redelivery on AMQP",
                    ],
                    "parrot_traps": ["Says 'Kafka is for high throughput' without head-of-line blocking and out-of-order redelivery"],
                    "localized_gap_signals": ["Forgets partition key for per-account ordering"],
                    "slip_tolerance": "Accept HOL blocking or head-of-line blocking.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["amqp", "jms"],
                        ["kafka", "log"],
                        ["head-of-line", "hol", "blocks subsequent", "holds up"],
                        ["out-of-order", "reorder", "destructive", "delete", "replay"],
                    ],
                    "buzzword_traps": ["high scalability", "event-driven", "loose coupling", "microservices"],
                    "forbidden_misconceptions": ["kafka for pdfs avoids blocking", "amqp guarantees global replay"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_stream_transfer",
                "bloom_level": "L4",
                "question_kind": "transfer",
                "prompt": (
                    "False-friend trap (Fowler 2017): Team A publishes full customer snapshots on Kafka "
                    "topics while keeping CustomerService's PostgreSQL table as the mutable primary record. "
                    "Team A claims 'we built Event Sourcing because we use Kafka'. Diagnose the exact "
                    "architectural distinction between what Team A built (ECST) and true Event Sourcing."
                ),
                "expected_answer": (
                    "Team A implemented Event-Carried State Transfer (ECST), where Kafka events only "
                    "replicate state while PostgreSQL remains the authoritative source of truth. In true "
                    "Event Sourcing, the append-only event log itself IS the primary source of truth and "
                    "all application state is derived by replaying that log."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Identifies ECST (replication; Postgres is still source of truth)",
                        "Defines Event Sourcing accurately (event store IS authoritative source of truth)",
                    ],
                    "parrot_traps": ["Says 'Kafka is a message broker' without distinguishing source-of-truth role"],
                    "localized_gap_signals": ["Conflates using Kafka with doing Event Sourcing"],
                    "slip_tolerance": "Accept 'system of record' or 'source of truth'.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["ecst", "state transfer", "replicat"],
                        ["postgres", "mutable"],
                        ["source of truth", "system of record", "derived", "replay"],
                    ],
                    "buzzword_traps": ["distributed log", "high throughput", "loose coupling", "microservices"],
                    "forbidden_misconceptions": ["using kafka equals event sourcing"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # =========================================================================
    # 8. broker_vs_mediator_tradeoffs (CORE CAPSTONE)
    # =========================================================================
    {
        "kp_id": "kp_tradeoffs_1",
        "node_id": "broker_vs_mediator_tradeoffs",
        "kp_index": 1,
        "title": "Quantitative Topology Selection Matrix (Richards & Ford Ch. 14)",
        "bloom_level": "L3",
        "micro_read": (
            "Richards & Ford summarize the Broker vs. Mediator trade-off along two opposing clusters: "
            "Broker scores highest on responsiveness, scalability, fault tolerance, and processor "
            "decoupling/extensibility, but weak on workflow control, error recovery, restartability, "
            "and data consistency. Mediator inverts that profile: strong workflow control, recovery, "
            "and consistency at the cost of mediator scaling bottlenecks and higher coupling."
        ),
        "worked_example": {
            "scenario": "Clickstream fan-out vs. Multi-step Wire Transfer approval.",
            "subgoals": [
                {"label": "Subgoal 1: Clickstream (high TPS, no rollback)", "trace": "Broker -> max scalability + decoupling"},
                {"label": "Subgoal 2: Wire transfer (ordered checks + audit + pause)", "trace": "Mediator -> workflow control + restart"},
            ],
            "code_lang": "python",
            "code_snippet": (
                "SCORES = {\n"
                "    'broker':   {'scalability': 5, 'decoupling': 5, 'workflow_control': 1, 'error_recovery': 1},\n"
                "    'mediator': {'scalability': 3, 'decoupling': 3, 'workflow_control': 5, 'error_recovery': 5},\n"
                "}"
            ),
            "final_result": "Match the dominant architectural pressure to the topology's strong axis.",
        },
        "key_prerequisites": ["workflow_state_and_error_handling", "event_payload_patterns_and_streaming"],
        "scaffolding_level": "guided_prompt",
        "questions": [
            {
                "question_id": "q_trade_apply",
                "bloom_level": "L3",
                "question_kind": "apply",
                "prompt": (
                    "Map two systems to Broker or Mediator and cite the two dominant architectural axes "
                    "for each: (1) Real-time ad-click ingestion fanning out to 6 independent analytics/"
                    "fraud/billing pipelines at 80k events/sec with no multi-step rollback; "
                    "(2) Insurance claim settlement with 5 ordered steps, regulatory status audit of "
                    "in-flight claims, and pause/resume while waiting for adjuster documents."
                ),
                "expected_answer": (
                    "(1) Broker topology: driven by high scalability/responsiveness (80k/sec) and "
                    "extreme processor decoupling/extensibility across 6 independent pipelines. "
                    "(2) Mediator topology: driven by centralized workflow control/observability "
                    "and stateful pause/restart error handling across 5 ordered steps."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "(1) Broker + scalability/decoupling axes",
                        "(2) Mediator + workflow control/restartability axes",
                    ],
                    "parrot_traps": ["Names Broker and Mediator without tying each to its concrete constraints"],
                    "localized_gap_signals": ["Assigns 80k fan-out to a single Mediator"],
                    "slip_tolerance": "Accept throughput/performance alongside scalability.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["broker"],
                        ["mediator"],
                        ["80k", "scalab", "decoupl", "fan-out"],
                        ["workflow", "pause", "resume", "restart", "audit"],
                    ],
                    "buzzword_traps": ["microservices", "cloud native", "event-driven", "high availability"],
                    "forbidden_misconceptions": ["1 is mediator", "2 is pure broker"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    {
        "kp_id": "kp_tradeoffs_2",
        "node_id": "broker_vs_mediator_tradeoffs",
        "kp_index": 2,
        "title": "Hybrid Mediator+Broker Design & Consistency Invariant Analysis",
        "bloom_level": "L4",
        "micro_read": (
            "Real systems rarely fit one pure topology. When a core transaction demands ordered steps "
            "and restartability while many auxiliary consumers need decoupled fan-out, use a Hybrid "
            "topology: a domain-scoped Mediator orchestrates the core transaction and then emits one "
            "domain event onto a Broker pub-sub topic for auxiliary subscribers. Shifting from sync RPC "
            "to async EDA always opens an eventual-consistency window that must be explicitly engineered."
        ),
        "worked_example": {
            "scenario": "Checkout core (4 ordered steps) + 5 downstream analytics/marketing subscribers.",
            "subgoals": [
                {"label": "Subgoal 1: Core transaction", "trace": "OrderMediator orchestrates Create->Charge->Reserve->Ship"},
                {"label": "Subgoal 2: Fan-out boundary", "trace": "Mediator publishes 1 `order_completed` event to Broker topic"},
            ],
            "code_lang": "python",
            "code_snippet": (
                "# Hybrid boundary:\n"
                "order_mediator.run_core_steps(order_id)\n"
                "broker.publish('order_completed', {'order_id': order_id})  # 7 subscribers fan out"
            ),
            "final_result": "Workflow control on core transaction + zero-coupling fan-out for downstream teams.",
        },
        "key_prerequisites": ["workflow_state_and_error_handling", "event_payload_patterns_and_streaming"],
        "scaffolding_level": "independent",
        "questions": [
            {
                "question_id": "q_trade_analyze",
                "bloom_level": "L4",
                "question_kind": "analyze",
                "prompt": (
                    "An e-commerce checkout requires strict step ordering (Create -> Charge -> Reserve -> Ship) "
                    "with pause/restart on expired cards, AND requires 7 downstream teams (analytics, "
                    "loyalty, recommendations, marketing, etc.) to react asynchronously with zero coupling "
                    "to checkout. Diagnose why pure Broker fails, why pure Mediator fails, and specify the "
                    "exact Hybrid topology boundary."
                ),
                "expected_answer": (
                    "Pure Broker fails the strict step-order and pause/restart recovery invariant on "
                    "expired cards because no coordinator owns workflow state. Pure Mediator bottlenecks "
                    "and couples checkout to all 7 downstream teams whenever a subscriber changes. "
                    "In the Hybrid topology, OrderMediator orchestrates the 4 core steps and publishes "
                    "one `order_completed` event to a Broker pub-sub topic for the 7 subscribers."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Pure Broker failure: lacks central workflow state/restart on expired card",
                        "Pure Mediator failure: couples & bottlenecks checkout across 7 teams",
                        "Hybrid boundary: Mediator runs 4 core steps, emits order_completed to Broker topic",
                    ],
                    "parrot_traps": ["Says 'use hybrid for best of both worlds' without the exact 4-step vs 7-subscriber boundary"],
                    "localized_gap_signals": ["Puts all 7 analytics teams inside the Mediator"],
                    "slip_tolerance": "Accept any reasonable event name like order_completed / order_placed.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["pure broker", "no coordinator", "restart"],
                        ["pure mediator", "coupl", "bottleneck"],
                        ["hybrid"],
                        ["7", "topic", "order_completed", "pub-sub"],
                    ],
                    "buzzword_traps": ["best of both worlds", "microservices", "high availability", "loose coupling"],
                    "forbidden_misconceptions": ["mediator calls all 7 analytics teams directly"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_trade_perturb",
                "bloom_level": "L4",
                "question_kind": "perturbation",
                "prompt": (
                    "Invariant inversion: Checkout migrates from synchronous REST to a Broker topology to "
                    "remove temporal coupling. During a flash sale, InventoryProc lags 4 seconds behind "
                    "`order_created` events, allowing two buyers to purchase the last 1 unit in stock. "
                    "Isolate the exact consistency invariant lost, and contrast fixing it via synchronous "
                    "reservation vs. an asynchronous compensating cancellation."
                ),
                "expected_answer": (
                    "Strong immediate consistency was traded for eventual consistency, opening a 4-second "
                    "stale-read / oversell window. A synchronous reservation blocks checkout to prevent "
                    "overselling upfront (re-introducing temporal coupling and lowering peak throughput), "
                    "whereas an asynchronous compensating cancellation accepts both orders fast and later "
                    "refunds/notifies the second buyer when InventoryProc detects stock < 0."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Names eventual consistency / 4-second stale-read oversell window",
                        "Sync reservation: prevents oversell but re-introduces temporal coupling",
                        "Async compensation: preserves throughput but cancels/refunds second buyer after the fact",
                    ],
                    "parrot_traps": ["Says 'EDA is eventually consistent' without contrasting sync lock vs async refund"],
                    "localized_gap_signals": ["Claims Kafka ordering eliminates the 4-second lag oversell"],
                    "slip_tolerance": "Accept 'compensating' or 'refund/cancel'.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["oversell", "stale", "4-second", "4 second", "eventual"],
                        ["synchronous", "temporal coupling", "blocks"],
                        ["compensat", "cancel", "refund"],
                    ],
                    "buzzword_traps": ["loose coupling", "high scalability", "fire-and-forget", "microservices"],
                    "forbidden_misconceptions": ["broker guarantees immediate stock lock", "kafka prevents 4s consumer lag"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_trade_transfer",
                "bloom_level": "L4",
                "question_kind": "transfer",
                "prompt": (
                    "A stakeholder demands: (1) zero single point of failure, (2) <20 ms ingestion p99 "
                    "at 50k events/sec, AND (3) instant centralized querying of every order's exact 6-step "
                    "status with automatic step-4 restart. Explain why neither pure Broker nor a single "
                    "Mediator satisfies all three simultaneously, and propose a concrete architectural compromise."
                ),
                "expected_answer": (
                    "Pure Broker meets 50k/sec ingestion and no SPOF, but fails requirement (3) because it "
                    "lacks centralized 6-step state and automatic step-4 restart. A single Mediator meets (3) "
                    "but creates a SPOF and bottlenecks under 50k/sec. The compromise is horizontally sharded "
                    "domain-scoped stateless mediators backed by partitioned durable state (or a hybrid "
                    "log-based ingestion buffer feeding sharded domain mediators)."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Pure Broker fails req (3) central state/step-4 restart",
                        "Single Mediator fails req (1)-(2) SPOF/50k bottleneck",
                        "Concrete compromise: sharded/domain-scoped mediators or hybrid log + sharded mediators",
                    ],
                    "parrot_traps": ["Promises one pure topology satisfies all three"],
                    "localized_gap_signals": ["Ignores SPOF or 50k ingestion bottleneck"],
                    "slip_tolerance": "Accept partitioned or domain-scoped mediators.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["broker", "step-4", "restart", "central"],
                        ["single mediator", "spof", "bottleneck", "50k"],
                        ["shard", "domain-scoped", "partition", "hybrid"],
                    ],
                    "buzzword_traps": ["cloud native", "loose coupling", "microservices", "event-driven"],
                    "forbidden_misconceptions": ["pure broker gives centralized step-4 restart", "single mediator has no spof"],
                },
                "is_anti_echo": True,
            },
        ],
    },
]

# Dynamic floor-breaking bridge blueprint for `events_vs_commands` (using valid `"kps"` key!)
EVENTS_VS_COMMANDS_FLOOR_EXPANSION: list[dict[str, Any]] = [
    {
        "node_id": "fact_vs_instruction_bedrock",
        "title": "Everyday Intuition: Broadcasting a Fact vs. Assigning an Instruction",
        "summary": (
            "Directly above AX1/AX2: a past-tense fact ('Bridge Closed at 8am') notifies 0..N listeners "
            "who choose whether to act, whereas an imperative instruction ('Tow Truck #4: Clear Lane 2') "
            "assigns a mandatory job to one responsible worker."
        ),
        "node_role": "dynamic_remedial",
        "expansion_status": "bedrock",
        "bedrock_tier": 1,
        "bloom_ceiling": "L2",
        "difficulty": 0.28,
        "mental_model_notes": (
            "Newspaper headline = Event (past tense, optional readers). Signed work order = Command "
            "(imperative verb, 1 mandatory owner). Hard axiom stop above network/broker internals."
        ),
        "encompassing_weight": 0.65,
        "kps": [
            {
                "kp_id": "kp_fact_vs_instr_1",
                "kp_index": 1,
                "title": "Headline Fact vs. Work-Order Instruction",
                "bloom_level": "L2",
                "micro_read": (
                    "Before thinking about brokers, test the grammar and ownership: a past-tense fact "
                    "('invoice_paid') reports history to anyone listening (0 or 10 readers); an imperative "
                    "instruction ('send_invoice') commands one specific worker to execute a required task."
                ),
                "worked_example": {
                    "subgoals": [
                        {"label": "Subgoal 1: Check grammar", "trace": "'door_opened' = past fact; 'lock_door' = imperative command"},
                        {"label": "Subgoal 2: Check failure if ignored", "trace": "Ignoring a fact is valid; ignoring a command breaks intent"},
                    ],
                },
                "key_prerequisites": ["sync_vs_async_coupling"],
                "scaffolding_level": "full_worked",
                "questions": [
                    {
                        "question_id": "q_fact_instr_trace",
                        "bloom_level": "L2",
                        "question_kind": "trace",
                        "prompt": (
                            "Compare 'package_delivered' vs. 'deliver_package': which one is a past-tense "
                            "fact that 0 listeners may safely ignore, and which one is an imperative "
                            "instruction requiring 1 responsible worker?"
                        ),
                        "expected_answer": (
                            "'package_delivered' is a past-tense fact (Event) that 0 listeners may ignore; "
                            "'deliver_package' is an imperative instruction (Command) requiring 1 worker."
                        ),
                        "rubric": {"must_demonstrate": ["package_delivered = fact/0 listeners", "deliver_package = instruction/1 worker"]},
                        "verifier_spec": {
                            "required_any_groups": [
                                ["package_delivered"],
                                ["deliver_package"],
                                ["past", "fact", "ignore"],
                                ["imperative", "instruction", "worker", "1"],
                            ],
                            "buzzword_traps": ["loose coupling", "scalability", "microservices"],
                        },
                        "is_anti_echo": True,
                    },
                    {
                        "question_id": "q_fact_instr_transfer",
                        "bloom_level": "L2",
                        "question_kind": "transfer",
                        "prompt": (
                            "Unguided transfer: A sender emits 'generate_tax_pdf' and expects a PDF file "
                            "to exist 5 seconds later. Is this a fact (Event) or an instruction (Command), "
                            "and why?"
                        ),
                        "expected_answer": (
                            "It is an instruction (Command) because the verb is imperative and the sender "
                            "expects one responsible receiver to execute the mandatory PDF generation."
                        ),
                        "rubric": {"must_demonstrate": ["Command/instruction", "Mandatory expected outcome"]},
                        "verifier_spec": {
                            "required_any_groups": [["command", "instruction"], ["mandatory", "expects", "imperative"]],
                            "buzzword_traps": ["loose coupling", "event-driven", "scalability"],
                        },
                        "is_anti_echo": True,
                    },
                ],
            }
        ],
    },
    {
        "node_id": "channel_intent_bridge",
        "title": "Operational Bridge: Binding Events to Topics and Commands to Queues",
        "summary": (
            "Connects fact-vs-instruction intent to broker channels: facts fan out over pub-sub topics, "
            "while instructions travel over point-to-point queues to avoid duplicate execution."
        ),
        "node_role": "dynamic_remedial",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L3",
        "difficulty": 0.38,
        "depends_on": ["fact_vs_instruction_bedrock"],
        "encompassing_weight": 0.75,
        "kps": [
            {
                "kp_id": "kp_chan_intent_1",
                "kp_index": 1,
                "title": "Matching Message Intent to Queue vs. Topic",
                "bloom_level": "L3",
                "micro_read": (
                    "Once intent is clear, channel choice follows mechanically: mandatory commands use "
                    "point-to-point queues (exactly one worker executes); past-tense events use pub-sub "
                    "topics (zero or more independent services react)."
                ),
                "worked_example": {
                    "subgoals": [
                        {"label": "Subgoal 1: Identify intent", "trace": "debit_account = Command"},
                        {"label": "Subgoal 2: Pick channel", "trace": "Point-to-point queue -> debited once"},
                    ],
                },
                "key_prerequisites": ["fact_vs_instruction_bedrock", "pub_sub_channels_and_queues"],
                "scaffolding_level": "guided_prompt",
                "questions": [
                    {
                        "question_id": "q_chan_intent_apply",
                        "bloom_level": "L3",
                        "question_kind": "apply",
                        "prompt": (
                            "Route `debit_account` and `account_debited` onto either a point-to-point "
                            "queue or a pub-sub topic, and state what breaks if `debit_account` uses a "
                            "topic with 2 billing subscribers."
                        ),
                        "expected_answer": (
                            "Route `debit_account` to a point-to-point queue and `account_debited` to a "
                            "pub-sub topic; putting `debit_account` on a topic with 2 subscribers debits "
                            "the account twice (duplicate charge)."
                        ),
                        "rubric": {"must_demonstrate": ["debit_account->queue", "account_debited->topic", "double debit"]},
                        "verifier_spec": {
                            "required_any_groups": [["queue"], ["topic"], ["twice", "duplicate", "double"]],
                            "buzzword_traps": ["loose coupling", "high throughput", "scalability"],
                        },
                        "is_anti_echo": True,
                    },
                    {
                        "question_id": "q_chan_intent_transfer",
                        "bloom_level": "L3",
                        "question_kind": "transfer",
                        "prompt": (
                            "Unguided transfer: What architectural problem occurs if `account_debited` "
                            "(an Event) is sent to a single point-to-point queue consumed by FraudService, "
                            "and later AnalyticsService also wants to see every debit?"
                        ),
                        "expected_answer": (
                            "FraudService and AnalyticsService would compete for messages on the point-to-point "
                            "queue so each service misses part of the stream instead of both receiving copies."
                        ),
                        "rubric": {"must_demonstrate": ["Competing consumers steal messages / miss events"]},
                        "verifier_spec": {
                            "required_any_groups": [["compete", "steal", "miss", "only one"], ["copies", "both"]],
                            "buzzword_traps": ["loose coupling", "high availability", "scalability"],
                        },
                        "is_anti_echo": True,
                    },
                ],
            }
        ],
    },
]


def populate_scope_via_mcp(client: MCPStdioClient) -> dict[str, Any]:
    """Populate the complete eda_broker_mediator KG using exclusively MCP tool calls."""
    scope = client.call_tool(
        "kg_create_scope",
        {
            "scope_id": SCOPE_ID,
            "title": "Event-Driven Architecture: Broker vs. Mediator Topologies",
            "spine_source": (
                "Richards & Ford, Fundamentals of Software Architecture (Ch. 14 / 2nd Ed. Ch. 15); "
                "triangulated with Martin Fowler (2017), Kleppmann DDIA Ch. 11, and Hohpe & Woolf EIP"
            ),
            "abstraction_axioms": ABSTRACTION_AXIOMS,
            "mastery_gate": {
                "min_unguided_passes": 2,
                "require_transfer_or_trace": True,
                "allow_assisted_mastery": False,
                "max_bloom": "L4",
            },
        },
    )

    for node in NODES:
        client.call_tool("kg_upsert_node", {"scope_id": SCOPE_ID, **node})

    for edge in EDGES:
        client.call_tool("kg_upsert_edge", {"scope_id": SCOPE_ID, **edge})

    kp_count = 0
    q_count = 0
    for kp in KPS_AND_QUESTIONS:
        res = client.call_tool("kg_upsert_kp_and_question", kp)
        kp_count += 1
        q_count += len(res["questions"])

    return {"scope_id": scope["scope_id"], "nodes": len(NODES), "edges": len(EDGES), "kps": kp_count, "questions": q_count}


def reproduce_generic_floor_expansion_bug() -> dict[str, Any]:
    """Reproduce simulator._generic_floor_expansion key mismatch on an isolated :memory: MCP server."""
    with MCPStdioClient(":memory:") as mem_client:
        mem_client.handshake()
        populate_scope_via_mcp(mem_client)
        raw_resp = mem_client.call_tool_raw(
            "sim_run_rinse_report",
            {"scope_id": SCOPE_ID, "include_30_day_compression": False},
        )
        return {
            "reproduced_error": "error" in raw_resp or raw_resp.get("result", {}).get("isError", False),
            "raw_response": raw_resp,
        }


def run_live_tutoring_scenarios(client: MCPStdioClient) -> dict[str, Any]:
    """Run live MCP tutoring scenarios: Parrot bluff override + Weak learner floor fracture & bedrock guard."""
    # --- Scenario A: Parrot EDA Buzzword Bluff ---
    parrot_id = "eval_parrot_live"
    parrot_bluff = client.call_tool(
        "learner_record_attempt",
        {
            "student_id": parrot_id,
            "node_id": "broker_topology_mechanics",
            "question_id": "q_broker_intro",
            "simulated_day": 0.0,
            "answer_text": (
                "Event-driven microservices use fire-and-forget loose coupling and high scalability "
                "to decouple asynchronous components seamlessly."
            ),
            "diagnosis": "GENUINE_GRASP",  # Attempt to bluff past tutor!
            "verify_answer": True,
        },
    )

    # --- Scenario B: Weak Learner Step-Back -> FRACTURE_FLOOR -> kg_expand_floor_node -> ANCHOR_WITH_AXIOM ---
    weak_id = "eval_weak_live"
    # Pre-master sync_vs_async_coupling & pub_sub_channels_and_queues so gap isolates onto events_vs_commands
    for nid, qid, ans in [
        ("sync_vs_async_coupling", "q_sync_async_intro", "Blocks for 5200 ms due to temporal coupling."),
        ("sync_vs_async_coupling", "q_sync_async_perturb", "Checkout is 205 ms; email buffers in broker queue."),
        ("pub_sub_channels_and_queues", "q_chan_intro", "ship_jobs delivers 1 time to competing worker; order_events delivers 3 copies."),
        ("pub_sub_channels_and_queues", "q_chan_perturb", "Non-durable gets 0 events; durable buffers all 40 events."),
    ]:
        client.call_tool(
            "learner_record_attempt",
            {
                "student_id": weak_id,
                "node_id": nid,
                "question_id": qid,
                "simulated_day": 0.0,
                "answer_text": ans,
                "diagnosis": "GENUINE_GRASP",
            },
        )

    # Step 1: Weak fails broker_topology_mechanics -> STEP_BACK_KEY_PREREQ to events_vs_commands
    weak_step1 = client.call_tool(
        "learner_record_attempt",
        {
            "student_id": weak_id,
            "node_id": "broker_topology_mechanics",
            "question_id": "q_broker_intro",
            "simulated_day": 0.1,
            "answer_text": "I'm lost — I don't know how broker events differ from normal requests.",
            "diagnosis": "LOST",
        },
    )

    # Step 2: Check next task -> points to remediation stack top (`events_vs_commands`)
    weak_next = client.call_tool(
        "learner_get_next_task",
        {"student_id": weak_id, "scope_id": SCOPE_ID, "current_day": 0.1},
    )

    # Step 3: Weak fails unexpanded `events_vs_commands` -> FRACTURE_FLOOR!
    weak_step2 = client.call_tool(
        "learner_record_attempt",
        {
            "student_id": weak_id,
            "node_id": "events_vs_commands",
            "question_id": "q_ev_cmd_intro",
            "simulated_day": 0.2,
            "answer_text": "I'm stuck — both payment_captured and charge_credit_card sound like the same message.",
            "diagnosis": "LOST",
        },
    )

    # Step 4: Expand `events_vs_commands` via kg_expand_floor_node (using `"kps"`!)
    expansion = client.call_tool(
        "kg_expand_floor_node",
        {
            "node_id": "events_vs_commands",
            "sub_nodes": EVENTS_VS_COMMANDS_FLOOR_EXPANSION,
            "reason": "Weak learner conflated past-tense event facts with imperative commands",
        },
    )

    # Step 5: Verify bedrock guard rejects fracturing bedrock_tier=1 node (`sync_vs_async_coupling`)
    bedrock_reject_raw = client.call_tool_raw(
        "kg_expand_floor_node",
        {
            "node_id": "sync_vs_async_coupling",
            "sub_nodes": [{"node_id": "tcp_kernel_sockets", "title": "TCP Kernel Sockets"}],
        },
    )
    bedrock_rejected = bool(bedrock_reject_raw.get("result", {}).get("isError"))

    # Step 6: Push bedrock sub-node onto remediation stack and test ANCHOR_WITH_AXIOM + assisted=True (0.0 credit)
    client.call_tool(
        "learner_push_or_pop_remediation",
        {
            "action": "push",
            "student_id": weak_id,
            "node_id": "fact_vs_instruction_bedrock",
            "reason": "Build fact-vs-instruction intuition before channel binding",
        },
    )
    weak_bedrock_fail = client.call_tool(
        "learner_record_attempt",
        {
            "student_id": weak_id,
            "node_id": "fact_vs_instruction_bedrock",
            "question_id": "q_fact_instr_trace",
            "simulated_day": 0.3,
            "answer_text": "I don't know how to tell them apart.",
            "diagnosis": "LOST",
        },
    )
    weak_assisted = client.call_tool(
        "learner_record_attempt",
        {
            "student_id": weak_id,
            "node_id": "fact_vs_instruction_bedrock",
            "question_id": "q_fact_instr_trace",
            "simulated_day": 0.35,
            "answer_text": "package_delivered is a past-tense fact 0 listeners can ignore; deliver_package is an imperative instruction for 1 worker.",
            "diagnosis": "GENUINE_GRASP",
            "assisted": True,
        },
    )

    # Step 7: Unguided recovery on bedrock sub-node -> pops stack!
    client.call_tool(
        "learner_record_attempt",
        {
            "student_id": weak_id,
            "node_id": "fact_vs_instruction_bedrock",
            "question_id": "q_fact_instr_trace",
            "simulated_day": 0.4,
            "answer_text": "package_delivered is a past-tense fact 0 listeners may ignore; deliver_package is an imperative instruction for 1 worker.",
            "diagnosis": "GENUINE_GRASP",
        },
    )
    weak_recovered_bedrock = client.call_tool(
        "learner_record_attempt",
        {
            "student_id": weak_id,
            "node_id": "fact_vs_instruction_bedrock",
            "question_id": "q_fact_instr_transfer",
            "simulated_day": 0.45,
            "answer_text": "It is an imperative instruction (Command) because the sender expects mandatory PDF generation.",
            "diagnosis": "GENUINE_GRASP",
        },
    )

    return {
        "parrot_bluff_catch": {
            "claimed": "GENUINE_GRASP",
            "actual_diagnosis": parrot_bluff["diagnosis"],
            "overridden": parrot_bluff["verification"]["overridden"],
            "buzzword_hits": parrot_bluff["verification"]["buzzword_hits"],
            "credit_awarded": parrot_bluff["credit_awarded"],
            "recommended_action": parrot_bluff["recommended_action"],
            "perturbation_issued": (parrot_bluff["action_detail"].get("perturbation_question") or {}).get("question_id"),
        },
        "weak_floor_fracture_flow": {
            "step1_broker_fail_action": weak_step1["recommended_action"],
            "step1_remediation_target": weak_next["node"]["node_id"] if weak_next.get("node") else None,
            "step2_events_vs_cmds_action": weak_step2["recommended_action"],
            "expanded_sub_nodes": [n["node_id"] for n in expansion["created_sub_nodes"]],
            "bedrock_expansion_rejected": bedrock_rejected,
            "bedrock_fail_action": weak_bedrock_fail["recommended_action"],
            "assisted_credit_awarded": weak_assisted["credit_awarded"],
            "assisted_action": weak_assisted["recommended_action"],
            "bedrock_recovered_mastered": weak_recovered_bedrock["mastery_state"]["status"] == "mastered",
            "bedrock_stack_auto_popped": (weak_recovered_bedrock.get("remediation_event") or {}).get("action"),
        },
    }


def main() -> None:
    # Start fresh so ./data/eval_eda.db is deterministic
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(DB_PATH) + suffix)
        if p.exists():
            p.unlink()

    # 1. Repro check for simulator._generic_floor_expansion bug in isolated :memory: MCP process
    bug_repro = reproduce_generic_floor_expansion_bug()

    # 2. Main end-to-end evaluation against ./data/eval_eda.db via real MCP stdio server
    with MCPStdioClient("./data/eval_eda.db") as client:
        tools = client.handshake()
        pop_summary = populate_scope_via_mcp(client)

        # Verify Bloom L5 rejection & cycle rejection via MCP
        bloom_l5_raw = client.call_tool_raw(
            "kg_upsert_kp_and_question",
            {
                "kp_id": "kp_illegal_l5",
                "node_id": "broker_vs_mediator_tradeoffs",
                "title": "Illegal L5 Evaluate",
                "bloom_level": "L5",
            },
        )
        cycle_raw = client.call_tool_raw(
            "kg_upsert_edge",
            {
                "scope_id": SCOPE_ID,
                "src_node_id": "broker_vs_mediator_tradeoffs",
                "dst_node_id": "sync_vs_async_coupling",
                "edge_type": "PREREQUISITE",
            },
        )

        # Audit Knowledge Front BEFORE floor expansion
        front_initial = client.call_tool("kg_get_knowledge_front", {"scope_id": SCOPE_ID})
        audit = front_initial["coherence_audit"]
        assert audit["passed"] is True, f"Coherence audit failed: {audit}"
        assert audit["is_dag"] is True
        assert len(audit["orphan_nodes"]) == 0

        # Check prerequisites on capstone and expandable basic
        prereqs_capstone = client.call_tool("kg_get_prerequisites", {"node_id": "broker_vs_mediator_tradeoffs"})
        prereqs_floor = client.call_tool("kg_get_prerequisites", {"node_id": "events_vs_commands"})
        prereqs_bedrock = client.call_tool("kg_get_prerequisites", {"node_id": "sync_vs_async_coupling"})

        # Run live MCP tutoring scenarios (Parrot bluff + Weak floor fracture)
        live_tutoring = run_live_tutoring_scenarios(client)

        # Re-check Knowledge Front AFTER live floor expansion (must still pass!)
        front_post_expand = client.call_tool("kg_get_knowledge_front", {"scope_id": SCOPE_ID})
        assert front_post_expand["coherence_audit"]["passed"] is True

        # Run 4-archetype simulator + question rinsing + 30-day FIRe compression benchmark
        rinse_report = client.call_tool(
            "sim_run_rinse_report",
            {"scope_id": SCOPE_ID, "include_30_day_compression": True},
        )

    output = {
        "db_path": str(DB_PATH),
        "mcp_tools_verified": len(tools),
        "population_summary": pop_summary,
        "guardrail_checks": {
            "bloom_l5_rejected": bool(bloom_l5_raw.get("result", {}).get("isError")),
            "prereq_cycle_rejected": bool(cycle_raw.get("result", {}).get("isError")),
            "events_vs_commands_can_fracture_initially": prereqs_floor["can_fracture_floor"],
            "sync_vs_async_is_axiom_boundary": prereqs_bedrock["is_axiom_boundary"],
            "capstone_recursive_prereq_count": len(prereqs_capstone["recursive_prerequisites"]),
        },
        "knowledge_front_initial_audit": front_initial["coherence_audit"],
        "knowledge_front_layers": [
            {"layer": l["layer"], "nodes": [n["node_id"] for n in l["nodes"]]}
            for l in front_initial["layers"]
        ],
        "comparison_pairs_count": len(front_initial["comparison_pairs"]),
        "horizon_nodes": [h["node_id"] for h in front_initial["horizon_nodes"]],
        "simulator_generic_floor_bug_repro": bug_repro,
        "live_tutoring_scenarios": live_tutoring,
        "knowledge_front_post_expand_audit": front_post_expand["coherence_audit"],
        "sim_run_rinse_report": rinse_report,
    }
    print(json.dumps(output, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
