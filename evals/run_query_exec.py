"""End-to-end Knowledge Rinser evaluation on Query Execution Engines via real JSON-RPC 2.0 MCP stdio.

Topic: Query Execution Engines — Volcano Iterator vs. Vectorized vs. JIT Compilation
Scope: query_execution_engines

Strict protocol:
  1. Spawns `uv run --project . python -m knowledge_rinser.mcp_server --db ./data/eval_query_exec.db`
  2. Performs MCP JSON-RPC 2.0 handshake: initialize -> notifications/initialized -> tools/list
  3. Builds the complete 3-zone Knowledge Graph exclusively via MCP tool calls:
       - kg_create_scope (3 explicit Abstraction Axioms)
       - kg_upsert_node (4 load-bearing basics incl. 1 bedrock_tier=1 & 1 unexpanded basic,
         5 core nodes, 2 horizon stubs)
       - kg_upsert_edge (PREREQUISITE, ENCOMPASSING 0.30..0.85, >=3 CONTRASTS_WITH)
       - kg_upsert_kp_and_question (crisp Python/C traces, subgoal worked examples, Bloom L1-L4
         questions with strict verifier_spec.required_any_groups, buzzword_traps, and rubrics)
  4. Audits graph coherence via kg_get_knowledge_front & kg_get_prerequisites
  5. Runs custom MCP tutoring scenarios:
       - Realistic Parrot buzzword bluff -> auto-override to PARROTING + PERTURB_BLUFF
       - Weak learner hitting FRACTURE_FLOOR -> kg_expand_floor_node -> ANCHOR_WITH_AXIOM
         -> assisted 0.0 credit -> unguided transfer mastery
  6. Runs sim_run_rinse_report (Weak, Parrot, Normal, Strong + 30-day FIRe compression) via MCP
  7. Runs an isolated `:memory:` MCP probe to reproduce the real `_generic_floor_expansion`
     schema mismatch bug (`knowledge_points` vs `kps`) without polluting eval_query_exec.db.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "eval_query_exec.db"
SCOPE_ID = "query_execution_engines"


class MCPStdioClient:
    """Minimal JSON-RPC 2.0 MCP stdio client speaking to the real Knowledge Rinser subprocess."""

    def __init__(self, db_arg: str) -> None:
        self.db_arg = db_arg
        self._next_id = 1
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
            if self.proc.stdin is not None:
                try:
                    self.proc.stdin.close()
                except OSError:
                    pass
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)

    def send_request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        assert self.proc is not None and self.proc.stdin is not None and self.proc.stdout is not None
        req_id = self._next_id
        self._next_id += 1
        payload: dict[str, Any] = {"jsonrpc": "2.0", "id": req_id, "method": method}
        if params is not None:
            payload["params"] = params
        self.proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            stderr_out = self.proc.stderr.read() if self.proc.stderr else ""
            raise RuntimeError(f"MCP server EOF on {method}. stderr={stderr_out!r}")
        resp = json.loads(line)
        if resp.get("id") != req_id:
            raise RuntimeError(f"Mismatched JSON-RPC id: expected {req_id}, got {resp.get('id')}")
        return resp

    def send_notification(self, method: str, params: dict[str, Any] | None = None) -> None:
        assert self.proc is not None and self.proc.stdin is not None
        payload: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        self.proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()

    def handshake(self) -> tuple[dict[str, Any], list[str]]:
        init_resp = self.send_request(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "eval-query-exec-client", "version": "1.0"},
            },
        )
        self.send_notification("notifications/initialized", {})
        tools_resp = self.send_request("tools/list", {})
        tool_names = [t["name"] for t in tools_resp["result"]["tools"]]
        return init_resp["result"], tool_names

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        resp = self.send_request("tools/call", {"name": name, "arguments": arguments})
        if "error" in resp:
            raise RuntimeError(f"JSON-RPC error on {name}: {resp['error']}")
        result = resp["result"]
        text = result["content"][0]["text"]
        parsed = json.loads(text)
        if result.get("isError"):
            raise RuntimeError(f"MCP tool error on {name}: {parsed}")
        return parsed

    def call_tool_raw(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return self.send_request("tools/call", {"name": name, "arguments": arguments})


# ==============================================================================
# Knowledge Graph Specification: Query Execution Engines
# ==============================================================================

ABSTRACTION_AXIOMS = [
    (
        "AX1 (Optimized Physical Plan Contract): SQL parsing, semantic binding, and cost-based "
        "query optimization are already complete; the execution engine receives an immutable "
        "physical operator tree/DAG with known schemas and types. (Out of scope: SQL parsers, "
        "cardinality estimation, and join-order search.)"
    ),
    (
        "AX2 (CPU Memory Hierarchy & Call-Cost Contract): Modern CPUs hold tiny ultra-fast "
        "registers (~tens of slots), small fast L1/L2 caches (~32 KB to 1 MB), and much slower "
        "main RAM; virtual function dispatch and per-tuple unpredictable branches cost far more "
        "cycles than tight loops over contiguous arrays. (Out of scope: transistor physics, "
        "SRAM circuit timing, and hardware branch-predictor circuit design.)"
    ),
    (
        "AX3 (Native Code Generation Black Box): Compiling a fused operator pipeline via "
        "LLVM or C++ emits native machine code that keeps tuple columns in CPU registers with "
        "zero virtual calls, at the cost of a one-time per-query compilation latency. "
        "(Out of scope: LLVM IR SSA passes, graph-coloring register allocators, and x86/ARM encoding.)"
    ),
]

NODES_SPEC: list[dict[str, Any]] = [
    # ------------------------------------------------------------------
    # Zone 2: Load-Bearing Basics & Floor Boundary (4 nodes)
    # ------------------------------------------------------------------
    {
        "node_id": "operator_tree_dataflow",
        "title": "Physical Operator Trees: Data Flow vs. Control Flow",
        "summary": (
            "A physical query plan is a directed tree of unary/binary relational operators where "
            "tuples always flow bottom-up (from leaf scans toward the root), while control flow "
            "(which operator invokes which) can run top-down (pull) or bottom-up (push)."
        ),
        "node_role": "floor_boundary",
        "expansion_status": "bedrock",
        "bedrock_tier": 1,
        "bloom_ceiling": "L3",
        "difficulty": 0.35,
        "sources": [
            "CMU 15-445 Lecture #13 (Query Execution I): Processing Models, Control Flow vs. Data Flow",
            "Graefe (1994), Volcano—An Extensible and Parallel Query Evaluation System, IEEE TKDE 6(1):120-135",
        ],
        "mental_model_notes": (
            "Never conflate data flow with control flow: data ALWAYS climbs leaf -> root, "
            "even when control calls travel root -> leaf (pull). Anchored directly on AX1."
        ),
    },
    {
        "node_id": "pull_iterator_interface_and_call_overhead",
        "title": "Pull Iterator Interface (open/next/close) & Per-Tuple Dispatch Overhead",
        "summary": (
            "Each operator implements open(), next(), and close() over a private state record; "
            "calling next() at the root triggers a chain of indirect/virtual function calls down "
            "the tree, multiplying call overhead by tuples * operator depth."
        ),
        "node_role": "load_bearing_basic",
        "expansion_status": "unexpanded",  # Expandable basic for Dynamic Floor-Breaking
        "bedrock_tier": 0,
        "bloom_ceiling": "L3",
        "difficulty": 0.45,
        "sources": [
            "Graefe (1994), Volcano, IEEE TKDE 6(1), Section III.B (open-next-close protocol & state records)",
            "CMU 15-445 Lecture #13: Iterator Model & Virtual Function Call Overhead",
        ],
        "mental_model_notes": (
            "If 4 stacked operators process 1,000,000 tuples one-by-one, every tuple pays 4 virtual "
            "next() calls (= 4,000,000 dispatches) plus per-call branch checks."
        ),
    },
    {
        "node_id": "pipeline_breakers_vs_streaming",
        "title": "Pipeline Breakers vs. Streaming Operators",
        "summary": (
            "Streaming operators (Filter, Project, HashJoin probe) emit tuples immediately without "
            "waiting for end-of-input; pipeline breakers (Sort, HashAggregate, HashJoin build) must "
            "consume and materialize their entire input before emitting a single output tuple."
        ),
        "node_role": "load_bearing_basic",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L3",
        "difficulty": 0.50,
        "sources": [
            "CMU 15-445 Lecture #13: Pipelines and Pipeline Breakers",
            "Neumann (2011), Efficiently Compiling Efficient Query Plans for Modern Hardware, PVLDB 4(9):539-550",
        ],
        "mental_model_notes": (
            "A HashJoin is asymmetric: its BUILD side is a pipeline breaker (must finish building "
            "the hash table before probing starts), while its PROBE side is streaming!"
        ),
    },
    {
        "node_id": "cpu_cache_hierarchy_and_branching",
        "title": "CPU Registers, L1 Cache Residency & Tight Loop Execution",
        "summary": (
            "Keeping active tuple columns in registers or small L1-resident arrays (~4-32 KB) "
            "avoids slow main-RAM bandwidth walls, while tight array loops eliminate virtual "
            "dispatch and expose independent iterations to the compiler and out-of-order CPU."
        ),
        "node_role": "load_bearing_basic",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L3",
        "difficulty": 0.50,
        "sources": [
            "Boncz, Zukowski, Nes (2005), MonetDB/X100: Hyper-Pipelining Query Execution, CIDR 2005, Sections 2-4",
            "Kersten et al. (2018), Compiled vs. Vectorized Queries, PVLDB 11(13):2209-2222",
        ],
        "mental_model_notes": (
            "In MonetDB/X100, vectors of ~1000 values fit inside CPU cache (>7.5 GB/s effective bandwidth), "
            "whereas MonetDB/MIL full columns spilled to RAM (500 MB/s wall). Anchored on AX2."
        ),
    },
    # ------------------------------------------------------------------
    # Zone 1: Core Concept-Formation Nodes (5 nodes)
    # ------------------------------------------------------------------
    {
        "node_id": "volcano_tuple_at_a_time",
        "title": "Volcano Tuple-at-a-Time Iterator Execution",
        "summary": (
            "Graefe's Volcano engine pipelines one tuple per open/next/close pull across anonymous "
            "operator streams, achieving minimal memory footprint and trivial LIMIT short-circuiting "
            "at the cost of high per-tuple interpretation and virtual-call overhead."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.55,
        "sources": [
            "Graefe (1994), Volcano—An Extensible and Parallel Query Evaluation System, IEEE TKDE 6(1):120-135",
            "CMU 15-445 Lecture #13: Iterator (Volcano) Model",
            "Boncz et al. (2005), MonetDB/X100: Section 3.1 (MySQL 49 cycles/tuple interpretation overhead)",
        ],
        "mental_model_notes": (
            "Volcano is pull-driven and tuple-at-a-time: each next() climbs one tuple all the way "
            "to the root before pulling the next row. LIMIT 5 stops instantly after 5 qualifying tuples."
        ),
    },
    {
        "node_id": "materialization_vs_pipelining",
        "title": "Full Operator Materialization vs. Pipelined Execution",
        "summary": (
            "Full materialization computes an operator's entire output() buffer before returning "
            "control to its parent (1 call/operator, great for tiny OLTP point queries), whereas "
            "pipelining streams tuples/chunks to avoid massive RAM allocations and disk spills on OLAP."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.65,
        "sources": [
            "CMU 15-445 Lecture #13: Materialization Model (Output() API, NSM vs. DSM)",
            "Boncz et al. (2005), MonetDB/X100: Section 1 & 3 (MonetDB/MIL full column materialization RAM bottleneck)",
        ],
        "mental_model_notes": (
            "False friend alert: full materialization buffers ALL N tuples between every pair of "
            "operators (even streaming Filter -> Project), unlike vectorized batching which caps "
            "each intermediate chunk to cache size (~1024 values)."
        ),
    },
    {
        "node_id": "vectorized_batch_execution",
        "title": "Vectorized Batch Execution (MonetDB/X100 Model)",
        "summary": (
            "Vectorized engines keep Volcano's pull next() interface but emit cache-resident columnar "
            "vectors (~1000-2048 values) plus selection vectors, amortizing call overhead by batch size "
            "B and running tight type-specialized loops that enable SIMD and hide memory latency."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.75,
        "sources": [
            "Boncz, Zukowski, Nes (2005), MonetDB/X100: Hyper-Pipelining Query Execution, CIDR 2005",
            "Kersten et al. (2018), Everything You Always Wanted to Know About Compiled and Vectorized Queries, PVLDB 11(13):2209-2222",
            "CMU 15-445 Lecture #13: Vectorization Model",
        ],
        "mental_model_notes": (
            "Still PULL-based! Passing B=1024 tuples per next() cuts virtual dispatches by 1024x; "
            "a selection vector sel[] marks surviving indices without copying untouched columns."
        ),
    },
    {
        "node_id": "push_based_jit_compilation",
        "title": "Data-Centric Push-Based JIT Compilation (HyPer Model)",
        "summary": (
            "Neumann's produce()/consume() framework inverts control flow to push (leaf-to-root) "
            "and compiles every non-blocking pipeline into a single fused native loop, keeping tuple "
            "fields in CPU registers across operators with zero virtual calls or vector writes."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.85,
        "sources": [
            "Neumann (2011), Efficiently Compiling Efficient Query Plans for Modern Hardware, PVLDB 4(9):539-550",
            "Kersten et al. (2018), Compiled vs. Vectorized Queries (Typer engine), PVLDB 11(13):2209-2222",
        ],
        "mental_model_notes": (
            "produce()/consume() runs at COMPILE TIME (depth-first plan walk) to emit fused machine "
            "code. At RUNTIME, data stays in registers from scan until the next pipeline breaker!"
        ),
    },
    {
        "node_id": "execution_model_tradeoffs_oltp_vs_olap",
        "title": "Execution Model Trade-Offs: OLTP vs. Compute-Bound vs. Memory-Bound OLAP",
        "summary": (
            "No single execution model dominates all workloads: Volcano/Materialization shine on tiny "
            "OLTP/LIMIT queries; Push-JIT wins compute-heavy register-resident OLAP (fewer instructions); "
            "Vectorized wins large memory-bound hash-join probes (out-of-order LLC miss hiding) and zero compile time."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.90,
        "sources": [
            "Kersten, Leis, Kemper, Neumann, Pavlo, Boncz (2018), PVLDB 11(13):2209-2222 (Typer vs. Tectorwise TPC-H Q1/Q3/Q9/Q18)",
            "CMU 15-445 Lecture #13: Workload Trade-Offs (OLTP vs. OLAP)",
        ],
        "mental_model_notes": (
            "Kersten et al. (2018): Typer (JIT) beat Tectorwise (Vectorized) by 74% on compute-heavy "
            "TPC-H Q1 (up to 2.4x fewer instructions, 3.3x fewer L1D misses), while Tectorwise beat "
            "Typer by 32-40% on large hash-table probe queries (Q9) by hiding LLC miss latency!"
        ),
    },
    # ------------------------------------------------------------------
    # Zone 3: Horizon Stubs (2 nodes — out of mastery scope, contrast anchors)
    # ------------------------------------------------------------------
    {
        "node_id": "morsel_driven_parallelism",
        "title": "Morsel-Driven Parallelism (NUMA-Aware Many-Core Scheduling)",
        "summary": (
            "Leis et al. (SIGMOD 2014): elastic runtime dispatcher assigns ~100K-tuple NUMA-local "
            "morsels to pinned worker threads executing full pipelines, scaling both vectorized and "
            "compiled engines across many cores without Volcano's static exchange bottlenecks."
        ),
        "node_role": "horizon",
        "expansion_status": "unexpanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 1.10,
        "sources": [
            "Leis, Boncz, Kemper, Neumann (2014), Morsel-Driven Parallelism: A NUMA-Aware Query Evaluation Framework for the Many-Core Age, SIGMOD 2014:743-754",
        ],
        "mental_model_notes": "Horizon stub: orthogonal parallelization layer above single-thread execution models.",
    },
    {
        "node_id": "adaptive_query_execution",
        "title": "Adaptive Execution (Interpreter-to-JIT Tiering & Runtime Primitive Swapping)",
        "summary": (
            "Modern engines combine low startup latency with peak throughput by starting in bytecode/"
            "vectorized execution and triggering JIT compilation only once a pipeline exceeds a row/time "
            "threshold, or swapping vectorized primitives mid-flight based on observed selectivity."
        ),
        "node_role": "horizon",
        "expansion_status": "unexpanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 1.15,
        "sources": [
            "Kersten et al. (2018), PVLDB 11(13), Section 9-10 (Adaptivity & compile-time amortization)",
        ],
        "mental_model_notes": "Horizon stub: bridges JIT compilation latency and vectorized runtime flexibility.",
    },
]

EDGES_SPEC: list[dict[str, Any]] = [
    # PREREQUISITE edges (src = prerequisite -> dst = dependent)
    {"src_node_id": "operator_tree_dataflow", "dst_node_id": "pull_iterator_interface_and_call_overhead", "edge_type": "PREREQUISITE", "weight": 1.0, "axis_or_note": "Pull iterators traverse an operator tree top-down"},
    {"src_node_id": "operator_tree_dataflow", "dst_node_id": "pipeline_breakers_vs_streaming", "edge_type": "PREREQUISITE", "weight": 1.0, "axis_or_note": "Pipelines are maximal non-blocking paths in an operator tree"},
    {"src_node_id": "operator_tree_dataflow", "dst_node_id": "cpu_cache_hierarchy_and_branching", "edge_type": "PREREQUISITE", "weight": 1.0, "axis_or_note": "Data movement between tree operators maps to registers/cache/RAM"},
    {"src_node_id": "pull_iterator_interface_and_call_overhead", "dst_node_id": "volcano_tuple_at_a_time", "edge_type": "PREREQUISITE", "weight": 1.0, "axis_or_note": "Volcano directly implements the open/next/close pull interface"},
    {"src_node_id": "pipeline_breakers_vs_streaming", "dst_node_id": "volcano_tuple_at_a_time", "edge_type": "PREREQUISITE", "weight": 1.0, "axis_or_note": "Volcano pipelines streaming operators and blocks at pipeline breakers"},
    {"src_node_id": "pipeline_breakers_vs_streaming", "dst_node_id": "materialization_vs_pipelining", "edge_type": "PREREQUISITE", "weight": 1.0, "axis_or_note": "Distinguish mandatory breaker buffering from full-plan materialization"},
    {"src_node_id": "cpu_cache_hierarchy_and_branching", "dst_node_id": "materialization_vs_pipelining", "edge_type": "PREREQUISITE", "weight": 1.0, "axis_or_note": "Full materialization overflows CPU caches into main RAM bandwidth limits"},
    {"src_node_id": "volcano_tuple_at_a_time", "dst_node_id": "materialization_vs_pipelining", "edge_type": "PREREQUISITE", "weight": 1.0, "axis_or_note": "Contrast 1-tuple-at-a-time pipelining against full-output materialization"},
    {"src_node_id": "volcano_tuple_at_a_time", "dst_node_id": "vectorized_batch_execution", "edge_type": "PREREQUISITE", "weight": 1.0, "axis_or_note": "Vectorized execution keeps Volcano's pull next() but returns batches"},
    {"src_node_id": "materialization_vs_pipelining", "dst_node_id": "vectorized_batch_execution", "edge_type": "PREREQUISITE", "weight": 1.0, "axis_or_note": "Vectorization is bounded cache-sized materialization between Volcano and full materialization"},
    {"src_node_id": "cpu_cache_hierarchy_and_branching", "dst_node_id": "vectorized_batch_execution", "edge_type": "PREREQUISITE", "weight": 1.0, "axis_or_note": "Vector batch sizes target L1/L2 residency and compiler loop pipelining"},
    {"src_node_id": "pipeline_breakers_vs_streaming", "dst_node_id": "push_based_jit_compilation", "edge_type": "PREREQUISITE", "weight": 1.0, "axis_or_note": "JIT compilation fuses operators strictly between pipeline breakers"},
    {"src_node_id": "volcano_tuple_at_a_time", "dst_node_id": "push_based_jit_compilation", "edge_type": "PREREQUISITE", "weight": 1.0, "axis_or_note": "Push JIT inverts Volcano's root-to-leaf pull control flow"},
    {"src_node_id": "cpu_cache_hierarchy_and_branching", "dst_node_id": "push_based_jit_compilation", "edge_type": "PREREQUISITE", "weight": 1.0, "axis_or_note": "Push JIT targets CPU register residency and minimal instruction count"},
    {"src_node_id": "vectorized_batch_execution", "dst_node_id": "execution_model_tradeoffs_oltp_vs_olap", "edge_type": "PREREQUISITE", "weight": 1.0, "axis_or_note": "Comparing Tectorwise vectorized performance against Typer JIT and Volcano"},
    {"src_node_id": "push_based_jit_compilation", "dst_node_id": "execution_model_tradeoffs_oltp_vs_olap", "edge_type": "PREREQUISITE", "weight": 1.0, "axis_or_note": "Evaluating compile-time amortization and register residency across workloads"},
    {"src_node_id": "materialization_vs_pipelining", "dst_node_id": "execution_model_tradeoffs_oltp_vs_olap", "edge_type": "PREREQUISITE", "weight": 1.0, "axis_or_note": "Evaluating OLTP point lookups vs. OLAP intermediate memory blowup"},
    # ENCOMPASSING edges (src = advanced -> dst = encompassed, weights 0.30..0.85)
    {"src_node_id": "pull_iterator_interface_and_call_overhead", "dst_node_id": "operator_tree_dataflow", "edge_type": "ENCOMPASSING", "weight": 0.65, "axis_or_note": "Tracing next() calls directly exercises operator-tree traversal"},
    {"src_node_id": "pipeline_breakers_vs_streaming", "dst_node_id": "operator_tree_dataflow", "edge_type": "ENCOMPASSING", "weight": 0.50, "axis_or_note": "Partitioning a plan into pipelines exercises bottom-up tree dataflow"},
    {"src_node_id": "volcano_tuple_at_a_time", "dst_node_id": "pull_iterator_interface_and_call_overhead", "edge_type": "ENCOMPASSING", "weight": 0.80, "axis_or_note": "Volcano execution directly exercises open/next/close dispatch counting"},
    {"src_node_id": "volcano_tuple_at_a_time", "dst_node_id": "operator_tree_dataflow", "edge_type": "ENCOMPASSING", "weight": 0.45, "axis_or_note": "Volcano traces walk pull control vs. bottom-up tuple flow"},
    {"src_node_id": "materialization_vs_pipelining", "dst_node_id": "pipeline_breakers_vs_streaming", "edge_type": "ENCOMPASSING", "weight": 0.75, "axis_or_note": "Comparing materialization vs. pipelining exercises blocking vs. streaming rules"},
    {"src_node_id": "materialization_vs_pipelining", "dst_node_id": "cpu_cache_hierarchy_and_branching", "edge_type": "ENCOMPASSING", "weight": 0.40, "axis_or_note": "Intermediate buffer sizing exercises cache vs. RAM spill thresholds"},
    {"src_node_id": "vectorized_batch_execution", "dst_node_id": "volcano_tuple_at_a_time", "edge_type": "ENCOMPASSING", "weight": 0.55, "axis_or_note": "Vectorized next() generalizes Volcano pull iteration by factor B"},
    {"src_node_id": "vectorized_batch_execution", "dst_node_id": "materialization_vs_pipelining", "edge_type": "ENCOMPASSING", "weight": 0.60, "axis_or_note": "Bounded vector sizing directly exercises materialization vs. pipelining"},
    {"src_node_id": "vectorized_batch_execution", "dst_node_id": "cpu_cache_hierarchy_and_branching", "edge_type": "ENCOMPASSING", "weight": 0.70, "axis_or_note": "Cache-sized batches and tight primitive loops exercise L1 residency"},
    {"src_node_id": "push_based_jit_compilation", "dst_node_id": "pipeline_breakers_vs_streaming", "edge_type": "ENCOMPASSING", "weight": 0.85, "axis_or_note": "Identifying fused pipeline boundaries requires exact pipeline-breaker mastery"},
    {"src_node_id": "push_based_jit_compilation", "dst_node_id": "operator_tree_dataflow", "edge_type": "ENCOMPASSING", "weight": 0.40, "axis_or_note": "Push control inversion directly reinforces control-flow vs. data-flow separation"},
    {"src_node_id": "push_based_jit_compilation", "dst_node_id": "cpu_cache_hierarchy_and_branching", "edge_type": "ENCOMPASSING", "weight": 0.55, "axis_or_note": "Register residency and zero virtual calls exercise CPU hierarchy rules"},
    {"src_node_id": "execution_model_tradeoffs_oltp_vs_olap", "dst_node_id": "vectorized_batch_execution", "edge_type": "ENCOMPASSING", "weight": 0.75, "axis_or_note": "OLAP join/latency-hiding trade-offs exercise vectorized execution"},
    {"src_node_id": "execution_model_tradeoffs_oltp_vs_olap", "dst_node_id": "push_based_jit_compilation", "edge_type": "ENCOMPASSING", "weight": 0.75, "axis_or_note": "Compute-bound & compile-amortization trade-offs exercise push JIT"},
    {"src_node_id": "execution_model_tradeoffs_oltp_vs_olap", "dst_node_id": "volcano_tuple_at_a_time", "edge_type": "ENCOMPASSING", "weight": 0.50, "axis_or_note": "OLTP/LIMIT short-circuit comparisons exercise Volcano behavior"},
    {"src_node_id": "execution_model_tradeoffs_oltp_vs_olap", "dst_node_id": "materialization_vs_pipelining", "edge_type": "ENCOMPASSING", "weight": 0.45, "axis_or_note": "Point-lookup vs. large-scan memory comparisons exercise materialization"},
    # CONTRASTS_WITH edges (explicit false friends & competing architectures)
    {
        "src_node_id": "volcano_tuple_at_a_time",
        "dst_node_id": "push_based_jit_compilation",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": "Pull (root->leaf virtual next() per tuple) vs. Push (leaf->root fused native loop keeping tuples in CPU registers)",
    },
    {
        "src_node_id": "vectorized_batch_execution",
        "dst_node_id": "materialization_vs_pipelining",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": "Cache-resident vectorized batching (~1024 values in L1/L2) vs. Full operator materialization (entire intermediate columns spilling to RAM/disk)",
    },
    {
        "src_node_id": "vectorized_batch_execution",
        "dst_node_id": "push_based_jit_compilation",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": "Pre-compiled vectorized primitives (0 compile time, hides LLC miss latency on large hash joins) vs. Push JIT (fewer instructions, register residency on compute-heavy queries, up-front compile cost)",
    },
    {
        "src_node_id": "volcano_tuple_at_a_time",
        "dst_node_id": "vectorized_batch_execution",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": "Tuple-at-a-time pull (O(N*D) virtual dispatches, trivial LIMIT) vs. Vector-at-a-time pull (O((N/B)*D) calls, selection vectors, SIMD/loop-pipelining)",
    },
    {
        "src_node_id": "pipeline_breakers_vs_streaming",
        "dst_node_id": "materialization_vs_pipelining",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": "Operator-inherent pipeline breakers (Sort/HashAgg/HashJoin-build MUST materialize) vs. Execution-model full materialization (buffering even streaming Filter/Project)",
    },
    {
        "src_node_id": "execution_model_tradeoffs_oltp_vs_olap",
        "dst_node_id": "morsel_driven_parallelism",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": "Single-thread execution paradigm (Volcano vs. Vectorized vs. JIT) vs. Many-core NUMA-aware parallel scheduling (Morsels vs. Volcano Exchange)",
    },
    {
        "src_node_id": "push_based_jit_compilation",
        "dst_node_id": "adaptive_query_execution",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": "Static up-front JIT compilation per query vs. Adaptive runtime tiering (interpret/vectorize short queries, JIT-compile only long-running hot pipelines)",
    },
]


# ==============================================================================
# Knowledge Points & Bloom L1-L4 Questions
# ==============================================================================

KPS_SPEC: list[dict[str, Any]] = [
    # ------------------------------------------------------------------
    # Node 1: operator_tree_dataflow (bedrock_tier=1)
    # ------------------------------------------------------------------
    {
        "kp_id": "kp_tree_dataflow_1",
        "node_id": "operator_tree_dataflow",
        "kp_index": 1,
        "title": "Separating Data Flow (Always Bottom-Up) from Control Flow (Pull vs. Push)",
        "bloom_level": "L2",
        "micro_read": (
            "In any physical query plan tree (e.g., Project -> Filter -> SeqScan), data ALWAYS "
            "flows bottom-up from leaf scans toward the root. Control flow is separate: in a "
            "pull engine, the root invokes its child downward (root -> leaf); in a push engine, "
            "the leaf drives execution upward (leaf -> root)."
        ),
        "worked_example": {
            "scenario": "Plan: Project(name) <- Filter(age > 30) <- SeqScan(users)",
            "subgoals": [
                {"label": "Subgoal 1: Trace Data Flow", "trace": "SeqScan produces row -> Filter checks age>30 -> Project extracts name (always leaf -> root)."},
                {"label": "Subgoal 2: Trace Pull Control Flow", "trace": "Client calls Project.next() -> calls Filter.next() -> calls SeqScan.next() (root -> leaf)."},
                {"label": "Subgoal 3: Trace Push Control Flow", "trace": "SeqScan loop pushes row into Filter check -> pushes survivor into Project emit (leaf -> root)."},
            ],
            "visual": "Data Flow: SeqScan ==> Filter ==> Project (ALWAYS bottom-up)\nPull Calls: Project -> Filter -> SeqScan (top-down)\nPush Calls: SeqScan -> Filter -> Project (bottom-up)",
        },
        "key_prerequisites": [],
        "scaffolding_level": "full_worked",
        "questions": [
            {
                "question_id": "q_tree_dataflow_l1_probe",
                "bloom_level": "L1",
                "question_kind": "intro_probe",
                "prompt": (
                    "In a query plan `Project <- Filter <- SeqScan`, state both (1) the direction "
                    "tuples travel (data flow) and (2) the direction function calls travel in a "
                    "top-down pull engine (control flow)."
                ),
                "expected_answer": (
                    "Data flow is bottom-up (SeqScan -> Filter -> Project, leaf to root), while "
                    "pull control flow is top-down (Project calls Filter calls SeqScan, root to leaf)."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Identifies data flow as bottom-up (leaf/SeqScan to root/Project)",
                        "Identifies pull control flow as top-down (root/Project invoking leaf/SeqScan)",
                    ],
                    "parrot_traps": ["Says data and control flow move in the same direction in Volcano"],
                    "localized_gap_signals": ["Reverses pull vs. push call direction"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["bottom-up", "leaf to root", "seqscan -> filter -> project"],
                        ["top-down", "root to leaf", "project calls filter"],
                    ],
                    "buzzword_traps": ["query optimizer", "relational algebra", "abstraction layer"],
                },
                "is_anti_echo": False,
            },
            {
                "question_id": "q_tree_dataflow_l2_perturb",
                "bloom_level": "L2",
                "question_kind": "perturbation",
                "prompt": (
                    "Suppose a DBMS switches the same plan `Limit <- Project <- Filter <- SeqScan` "
                    "from a pull engine to a push engine. Does the direction of DATA flow flip to "
                    "top-down, or does only CONTROL flow flip? State which operator initiates execution."
                ),
                "expected_answer": (
                    "Only control flow flips to bottom-up (SeqScan initiates the loop and pushes "
                    "tuples upward); data flow still stays bottom-up from SeqScan toward Limit."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "States data flow remains bottom-up (does NOT flip)",
                        "States control flow flips to bottom-up with SeqScan initiating execution",
                    ],
                    "parrot_traps": ["Claims push execution reverses data flow"],
                    "localized_gap_signals": ["Names Limit as the initiator in push execution"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["only control", "control flow flips", "data flow still stays bottom-up", "stays bottom-up"],
                        ["seqscan", "leaf"],
                    ],
                    "buzzword_traps": ["relational algebra", "query optimizer", "scalability"],
                    "forbidden_misconceptions": ["data flow flips to top-down"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # ------------------------------------------------------------------
    # Node 2: pull_iterator_interface_and_call_overhead (unexpanded basic)
    # ------------------------------------------------------------------
    {
        "kp_id": "kp_pull_iface_1",
        "node_id": "pull_iterator_interface_and_call_overhead",
        "kp_index": 1,
        "title": "Counting Per-Tuple Virtual next() Dispatches Across Operator Depth",
        "bloom_level": "L2",
        "micro_read": (
            "In the open/next/close protocol, every operator keeps a private cursor/state record "
            "and calls child.next() to pull one tuple. If a 3-operator pipeline (Project <- Filter <- Scan) "
            "scans 100,000 rows where 10% pass the filter, Scan.next() is called 100,001 times (including EOF), "
            "Filter.next() 10,001 times, and Project.next() 10,001 times."
        ),
        "worked_example": {
            "scenario": "Trace exact next() call counts for Scan(N=1000) -> Filter(pass 20%) -> Project",
            "code_lang": "python",
            "code_snippet": (
                "def count_next_calls(n_rows, pass_rate):\n"
                "    passing = int(n_rows * pass_rate)\n"
                "    scan_calls = n_rows + 1        # 1 per row + 1 EOF\n"
                "    filter_calls = passing + 1     # 1 per emitted row + 1 EOF\n"
                "    project_calls = passing + 1    # called by root until EOF\n"
                "    return scan_calls, filter_calls, project_calls\n"
                "# count_next_calls(1000, 0.20) -> (1001, 201, 201) = 1403 calls"
            ),
            "subgoals": [
                {"label": "Subgoal 1: Count leaf Scan.next()", "trace": "Filter pulls every input row plus 1 EOF -> 1001 calls."},
                {"label": "Subgoal 2: Count Filter & Project next()", "trace": "Only 200 rows survive -> 201 calls each (200 rows + 1 EOF)."},
            ],
        },
        "key_prerequisites": ["operator_tree_dataflow"],
        "scaffolding_level": "faded_steps",
        "questions": [
            {
                "question_id": "q_pull_iface_l2_trace",
                "bloom_level": "L2",
                "question_kind": "trace",
                "prompt": (
                    "A 3-operator Volcano plan `Project <- Filter <- SeqScan` scans 10,000 rows "
                    "where exactly 50% (5,000 rows) satisfy the filter predicate. How many total "
                    "`next()` calls occur on `SeqScan`, `Filter`, and `Project` (including the final EOF call)?"
                ),
                "code_snippet": (
                    "n_rows = 10_000\n"
                    "passing = 5_000\n"
                    "# Compute: scan_calls, filter_calls, project_calls, total_calls"
                ),
                "code_lang": "python",
                "expected_answer": (
                    "SeqScan.next() = 10,001; Filter.next() = 5,001; Project.next() = 5,001; "
                    "total = 20,003 virtual next() calls."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "SeqScan called 10,001 times (every row + EOF)",
                        "Filter and Project each called 5,001 times (passing rows + EOF)",
                        "Total 20,003 calls",
                    ],
                    "parrot_traps": ["Says Volcano has virtual call overhead without computing counts"],
                    "localized_gap_signals": ["Assumes Project is called 10,000 times even for filtered-out rows"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["10,001", "10001"],
                        ["5,001", "5001"],
                        ["20,003", "20003"],
                    ],
                    "buzzword_traps": ["iterator protocol", "virtual dispatch", "state record"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_pull_iface_l3_transfer",
                "bloom_level": "L3",
                "question_kind": "transfer",
                "prompt": (
                    "Now add a `LIMIT 10` operator on top (`Limit(10) <- Project <- Filter <- SeqScan`) "
                    "where every 5th row passes the filter (rows 5, 10, 15, ...). How many `SeqScan.next()` "
                    "calls happen before `Limit(10)` stops pulling?"
                ),
                "expected_answer": (
                    "50 SeqScan.next() calls (to reach the 10th passing row at row 50); Limit stops "
                    "pulling immediately without scanning the remaining table or hitting EOF."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Computes 10 * 5 = 50 SeqScan.next() calls",
                        "Explains Limit short-circuits pull calls early without reading the rest of the table",
                    ],
                    "parrot_traps": ["Says LIMIT is fast in pull engines without computing 50"],
                    "localized_gap_signals": ["Answers 10 instead of 50 (forgetting the 1-in-5 filter selectivity)"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["50"],
                        ["stops", "short-circuit", "without scanning", "without reading"],
                    ],
                    "buzzword_traps": ["iterator protocol", "abstraction layer", "virtual dispatch"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # ------------------------------------------------------------------
    # Node 3: pipeline_breakers_vs_streaming
    # ------------------------------------------------------------------
    {
        "kp_id": "kp_breakers_1",
        "node_id": "pipeline_breakers_vs_streaming",
        "kp_index": 1,
        "title": "Identifying Pipeline Breakers & Asymmetric HashJoin Inputs",
        "bloom_level": "L3",
        "micro_read": (
            "A pipeline runs continuously across streaming operators (Scan, Filter, Project) with "
            "no full-relation buffering. A pipeline breaker (Sort, HashAggregate, HashJoin BUILD side) "
            "must consume every input tuple before emitting its first output row. Crucially, a "
            "HashJoin's PROBE side is streaming: each probe tuple looks up the already-built hash table "
            "and immediately flows upward."
        ),
        "worked_example": {
            "scenario": "Plan: HashAgg <- HashJoin(build=Dept, probe=Filter(Emp))",
            "subgoals": [
                {"label": "Subgoal 1: Pipeline 1 (Build)", "trace": "SeqScan(Dept) -> HashJoin.build [STOPS at hash-table build breaker]."},
                {"label": "Subgoal 2: Pipeline 2 (Probe -> Agg)", "trace": "SeqScan(Emp) -> Filter -> HashJoin.probe -> HashAgg.insert [STOPS at HashAgg breaker]."},
                {"label": "Subgoal 3: Pipeline 3 (Emit)", "trace": "HashAgg.scan -> Root output."},
            ],
            "visual": "P1: Scan(Dept) -> [BUILD HT] | P2: Scan(Emp) -> Filter -> Probe(HT) -> [AGG HT] | P3: Scan(AGG HT) -> Out",
        },
        "key_prerequisites": ["operator_tree_dataflow"],
        "scaffolding_level": "guided_prompt",
        "questions": [
            {
                "question_id": "q_breakers_l2_trace",
                "bloom_level": "L2",
                "question_kind": "trace",
                "prompt": (
                    "Consider `Sort(salary DESC) <- Project(name, salary) <- HashJoin(build=Scan(Dept), probe=Filter(Scan(Emp)))`. "
                    "List the exact number of pipelines and identify which input of `HashJoin` breaks a pipeline "
                    "versus which input streams directly into `Project`."
                ),
                "expected_answer": (
                    "There are 3 pipelines: (1) Scan(Dept) -> HashJoin build [breaker], "
                    "(2) Scan(Emp) -> Filter -> HashJoin probe -> Project -> Sort input [breaker], "
                    "(3) Sort output -> Root. The HashJoin build side breaks a pipeline, while the probe side streams."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Counts 3 pipelines cleanly",
                        "Distinguishes HashJoin build (pipeline breaker) from HashJoin probe (streaming)",
                        "Recognizes Sort as a pipeline breaker",
                    ],
                    "parrot_traps": ["Calls all of HashJoin a pipeline breaker without distinguishing build vs. probe"],
                    "localized_gap_signals": ["Counts 2 pipelines by forgetting the final post-Sort emit pipeline"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["3 pipelines", "three pipelines"],
                        ["build"],
                        ["probe"],
                        ["sort"],
                    ],
                    "buzzword_traps": ["pipeline breaker", "blocking operator", "streaming"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_breakers_l3_perturb",
                "bloom_level": "L3",
                "question_kind": "perturbation",
                "prompt": (
                    "A junior engineer wraps `LIMIT 5` on top of `Sort(price ASC) <- Filter(in_stock=true) <- SeqScan(10_000_000 items)` "
                    "and claims `SeqScan` will stop after finding 5 in-stock items. What actually happens and why?"
                ),
                "expected_answer": (
                    "False: Sort is a pipeline breaker, so it must consume ALL 10,000,000 scanned items "
                    "(every qualifying in-stock row) before it can know which 5 have the lowest price and emit row 1 to LIMIT 5."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Refutes the 5-row early-stop claim",
                        "Explains Sort must consume all qualifying rows from the 10,000,000-row scan before emitting the first minimum",
                    ],
                    "parrot_traps": ["Says LIMIT always short-circuits Volcano plans"],
                    "localized_gap_signals": ["Forgets that the minimum price could sit at row 10,000,000"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["all", "10,000,000", "10000000", "entire"],
                        ["sort"],
                        ["before", "first", "lowest", "minimum"],
                    ],
                    "buzzword_traps": ["limit short-circuit", "volcano iterator", "abstraction layer"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # ------------------------------------------------------------------
    # Node 4: cpu_cache_hierarchy_and_branching
    # ------------------------------------------------------------------
    {
        "kp_id": "kp_cache_branch_1",
        "node_id": "cpu_cache_hierarchy_and_branching",
        "kp_index": 1,
        "title": "Sizing Intermediate Buffers to Fit L1 Cache vs. Spilling to RAM",
        "bloom_level": "L3",
        "micro_read": (
            "Suppose a CPU has a 32 KiB L1 data cache. An operator computing `c[i] = a[i] * b[i]` "
            "over 3 arrays of 8-byte doubles needs `3 * B * 8 = 24 * B` bytes resident simultaneously. "
            "With `B = 1024`, working set is 24 KiB (fits cleanly in 32 KiB L1 cache). With full "
            "materialization of `N = 10,000,000` doubles, the 3 arrays take 240 MB—spilling out of "
            "all CPU caches onto slow RAM bandwidth."
        ),
        "worked_example": {
            "scenario": "Compute L1 fit for 3 double (8 B) columns at B=1024 vs N=10,000,000",
            "code_lang": "python",
            "code_snippet": (
                "bytes_per_val = 8\n"
                "num_cols = 3  # a, b, c\n"
                "l1_bytes = 32 * 1024  # 32,768 B\n"
                "vec_ws = num_cols * 1024 * bytes_per_val  # 24,576 B (24 KiB <= 32 KiB: FITS L1!)\n"
                "max_b = l1_bytes // (num_cols * bytes_per_val)  # 1365 values"
            ),
            "subgoals": [
                {"label": "Subgoal 1: Bytes per tuple across active vectors", "trace": "3 arrays * 8 B = 24 bytes/tuple."},
                {"label": "Subgoal 2: Compare against L1 capacity", "trace": "24 KiB <= 32 KiB -> stays cache-resident."},
            ],
        },
        "key_prerequisites": ["operator_tree_dataflow"],
        "scaffolding_level": "guided_prompt",
        "questions": [
            {
                "question_id": "q_cache_l3_apply",
                "bloom_level": "L3",
                "question_kind": "apply",
                "prompt": (
                    "A vectorized primitive reads 2 input `int64` (8-byte) columns and writes 2 output "
                    "`int64` columns (4 active vectors total) on a CPU with a 32 KiB (32,768-byte) L1 "
                    "data cache. What is the maximum power-of-two vector size `B` that keeps all 4 "
                    "vectors strictly inside L1 cache, and what is its exact working-set size in KiB?"
                ),
                "expected_answer": (
                    "Each tuple uses 4 * 8 = 32 bytes across the 4 vectors, so 32,768 / 32 = 1024. "
                    "Maximum power-of-two batch size is B = 1024 (working set = 32 KiB; B = 2048 would need 64 KiB and spill L1)."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Multiplies 4 vectors * 8 bytes = 32 bytes/element",
                        "Divides 32,768 / 32 = 1024 as maximum power-of-two B",
                        "States exact working set = 32 KiB",
                    ],
                    "parrot_traps": ["Says 1000 values fit in cache without computing 4 * 8 * B"],
                    "localized_gap_signals": ["Computes for only 1 vector (4096) instead of all 4 simultaneously active vectors"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["1024"],
                        ["32 kib", "32768", "32,768"],
                    ],
                    "buzzword_traps": ["cache locality", "memory bandwidth", "l1 cache"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_cache_l2_transfer",
                "bloom_level": "L2",
                "question_kind": "transfer",
                "prompt": (
                    "If the same 4-column primitive switches from `int64` (8 bytes) to `int32` (4 bytes) "
                    "on the same 32 KiB L1 cache, what new power-of-two batch size `B` now fits in 32 KiB?"
                ),
                "expected_answer": (
                    "4 * 4 = 16 bytes per element, so 32,768 / 16 = 2048; B doubles to 2048 values in 32 KiB."
                ),
                "rubric": {
                    "must_demonstrate": ["Computes 4 * 4 = 16 bytes/row", "Derives B = 2048"],
                    "parrot_traps": ["Repeats 1024 from the previous problem"],
                    "localized_gap_signals": ["Halves B to 512 instead of doubling to 2048"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["2048"],
                        ["16"],
                    ],
                    "buzzword_traps": ["cache locality", "memory bandwidth", "simd"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # ------------------------------------------------------------------
    # Node 5 (Core 1): volcano_tuple_at_a_time
    # ------------------------------------------------------------------
    {
        "kp_id": "kp_volcano_1",
        "node_id": "volcano_tuple_at_a_time",
        "kp_index": 1,
        "title": "Tracing a Volcano Iterator Plan in Python (open/next/close)",
        "bloom_level": "L2",
        "micro_read": (
            "In Graefe's Volcano model, every operator is an independent iterator object holding "
            "only a child pointer and local cursor state. Calling `next()` on the root pulls one "
            "tuple through the entire streaming chain before requesting a second row, keeping memory "
            "usage O(1) for streaming pipelines and making `LIMIT` effortless."
        ),
        "worked_example": {
            "scenario": "Minimal Python Volcano execution of SELECT x*10 FROM rows WHERE x > 2 LIMIT 2",
            "code_lang": "python",
            "code_snippet": (
                "class SeqScan:\n"
                "    def __init__(self, rows): self.rows, self.i = rows, 0\n"
                "    def next(self):\n"
                "        if self.i >= len(self.rows): return None\n"
                "        r = self.rows[self.i]; self.i += 1; return r\n\n"
                "class Filter:\n"
                "    def __init__(self, child, pred): self.child, self.pred = child, pred\n"
                "    def next(self):\n"
                "        while (r := self.child.next()) is not None:\n"
                "            if self.pred(r): return r\n"
                "        return None\n\n"
                "class Project:\n"
                "    def __init__(self, child, fn): self.child, self.fn = child, fn\n"
                "    def next(self):\n"
                "        r = self.child.next()\n"
                "        return None if r is None else self.fn(r)\n"
                "# rows=[1, 3, 2, 5, 9]: 1st root next() scans 1,3 -> returns 30; 2nd scans 2,5 -> returns 50 (row 9 never read!)"
            ),
            "subgoals": [
                {"label": "Subgoal 1: 1st root pull", "trace": "Project -> Filter -> Scan pulls 1 (fails), pulls 3 (passes) -> emits 30."},
                {"label": "Subgoal 2: 2nd root pull", "trace": "Project -> Filter -> Scan pulls 2 (fails), pulls 5 (passes) -> emits 50; Limit stops before row 9."},
            ],
        },
        "key_prerequisites": ["pull_iterator_interface_and_call_overhead", "pipeline_breakers_vs_streaming"],
        "scaffolding_level": "full_worked",
        "questions": [
            {
                "question_id": "q_volcano_l2_trace",
                "bloom_level": "L2",
                "question_kind": "trace",
                "prompt": (
                    "Given `rows = [4, 1, 7, 2, 9, 8]`, `Filter(x % 2 == 0)`, `Project(x + 100)`, "
                    "and `Limit(2)` in a Volcano iterator tree: (1) what exact two values are emitted, "
                    "and (2) how many times is `SeqScan.next()` invoked before execution halts?"
                ),
                "code_snippet": (
                    "rows = [4, 1, 7, 2, 9, 8]\n"
                    "# Plan: Limit(2) <- Project(x + 100) <- Filter(x % 2 == 0) <- SeqScan(rows)"
                ),
                "code_lang": "python",
                "expected_answer": (
                    "Emitted values: 104 and 102. SeqScan.next() is invoked 4 times (reading 4, 1, 7, 2); "
                    "rows 9 and 8 are never scanned because Limit(2) stops calling next()."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Outputs 104 and 102 in order",
                        "Counts exactly 4 SeqScan.next() calls (4, 1, 7, 2)",
                        "Notes rows 9 and 8 are never read",
                    ],
                    "parrot_traps": ["Says Volcano pulls one tuple at a time without tracing 104, 102, and 4 calls"],
                    "localized_gap_signals": ["Counts 6 calls (scanning entire list) or emits 108 as a third value"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["104"],
                        ["102"],
                        ["4 times", "4 calls", "four times", "invoked 4"],
                    ],
                    "buzzword_traps": ["volcano iterator", "demand-driven", "extensibility"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_volcano_l4_analyze",
                "bloom_level": "L4",
                "question_kind": "analyze",
                "prompt": (
                    "An OLAP scan runs a 5-operator streaming pipeline (`Agg <- Project <- Project <- Filter <- SeqScan`) "
                    "over 10,000,000 rows with 100% selectivity under Volcano. Assume each virtual `next()` dispatch "
                    "plus per-tuple branch costs 25 CPU cycles, whereas the actual arithmetic (`price * (1 - disc)`) "
                    "costs 3 cycles. (a) Compute total virtual-call overhead cycles vs. useful arithmetic cycles "
                    "(and overhead share %), and (b) explain why the C++ compiler cannot SIMD-vectorize across tuples here."
                ),
                "expected_answer": (
                    "(a) 5 operators * 10,000,000 rows = 50,000,000 virtual next() calls -> 50M * 25 = 1,250,000,000 "
                    "cycles of call overhead vs. 10M * 3 = 30,000,000 useful cycles (~97.7% overhead). "
                    "(b) Because each tuple crosses an opaque virtual function boundary one at a time, the compiler "
                    "cannot see contiguous independent arrays across tuples to auto-vectorize or loop-pipeline."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Computes 50M calls and 1.25B overhead cycles vs. 30M useful cycles (~97.7%)",
                        "Identifies opaque per-tuple virtual call boundary hiding cross-tuple independence from compiler",
                    ],
                    "parrot_traps": ["Says Volcano has poor IPC and low cache locality without computing 1.25B vs 30M cycles"],
                    "localized_gap_signals": ["Forgets to multiply 10M rows by operator depth 5"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["1,250,000,000", "1.25b", "1.25 billion", "1250m", "1250 million"],
                        ["30,000,000", "30m", "30 million"],
                        ["virtual", "opaque", "one at a time", "boundary"],
                    ],
                    "buzzword_traps": ["volcano iterator", "interpretation overhead", "low ipc"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # ------------------------------------------------------------------
    # Node 6 (Core 2): materialization_vs_pipelining
    # ------------------------------------------------------------------
    {
        "kp_id": "kp_mat_vs_pipe_1",
        "node_id": "materialization_vs_pipelining",
        "kp_index": 1,
        "title": "Materialization Output() Footprint vs. Pipelined Streaming",
        "bloom_level": "L3",
        "micro_read": (
            "In full materialization (like early MonetDB/MIL), each operator implements `output()`: "
            "it consumes ALL input tuples from its child, materializes the entire intermediate result "
            "in memory, and returns it in one call. That slashes function calls to 1 per operator "
            "(great for 5-row OLTP lookups) but blows up RAM and memory bandwidth on 10M-row OLAP scans."
        ),
        "worked_example": {
            "scenario": "Compare intermediate buffer size for Project <- Filter <- Scan over 10M rows (50% pass, 64 B/row)",
            "code_lang": "python",
            "code_snippet": (
                "def output_scan(rows): return list(rows)                     # 10M * 64B = 640 MB\n"
                "def output_filter(rows): return [r for r in rows if r.ok]    #  5M * 64B = 320 MB\n"
                "def output_project(rows): return [r.val for r in rows]       #  5M *  8B =  40 MB\n"
                "# Peak intermediate memory in full materialization: ~1 GB (spills all caches -> RAM wall!)\n"
                "# Volcano pipelining peak intermediate memory: 1 tuple (64 bytes!)"
            ),
            "subgoals": [
                {"label": "Subgoal 1: Count function calls", "trace": "Full materialization makes only 3 calls total (1 per operator)."},
                {"label": "Subgoal 2: Compute materialized RAM footprint", "trace": "Filter allocates a 320 MB buffer before Project even starts reading row 0."},
            ],
        },
        "key_prerequisites": ["pipeline_breakers_vs_streaming", "cpu_cache_hierarchy_and_branching", "volcano_tuple_at_a_time"],
        "scaffolding_level": "guided_prompt",
        "questions": [
            {
                "question_id": "q_mat_l3_apply",
                "bloom_level": "L3",
                "question_kind": "apply",
                "prompt": (
                    "A 3-operator plan `Project(col_a) <- Filter(col_b > 0) <- SeqScan(T)` runs on "
                    "20,000,000 rows (each row is 32 bytes; 25% pass the filter; `col_a` is 8 bytes). "
                    "Under full operator materialization (row format for Scan/Filter, 8 B for Project): "
                    "(1) how many operator invocations occur, and (2) how many MB does `Filter.output()` "
                    "alone materialize before `Project` begins? (Use 1 MB = 1,000,000 bytes.)"
                ),
                "expected_answer": (
                    "(1) 3 operator invocations total (1 per operator). "
                    "(2) 25% of 20,000,000 = 5,000,000 surviving rows * 32 bytes = 160 MB materialized "
                    "by Filter.output() before Project starts (plus 640 MB from Scan and 40 MB from Project)."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "States 3 total operator invocations",
                        "Computes 5,000,000 rows * 32 bytes = 160 MB for Filter.output()",
                    ],
                    "parrot_traps": ["Says full materialization uses more RAM and fewer calls without numbers"],
                    "localized_gap_signals": ["Multiplies 20M * 32 = 640 MB (Scan size) instead of Filter's 5M * 32 = 160 MB"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["3 operator", "3 calls", "3 invocations", "three"],
                        ["160 mb", "160,000,000", "160mb"],
                    ],
                    "buzzword_traps": ["full materialization", "memory bandwidth", "olap"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_mat_l4_perturb",
                "bloom_level": "L4",
                "question_kind": "perturbation",
                "prompt": (
                    "False-friend check: MonetDB/MIL (full column-at-a-time materialization) and "
                    "MonetDB/X100 (vectorized execution) both process contiguous columnar arrays in "
                    "tight C loops. Why did MonetDB/MIL stall at ~500 MB/s RAM bandwidth on TPC-H Q1 "
                    "while MonetDB/X100 exceeded 7.5 GB/s on the same arithmetic operator?"
                ),
                "expected_answer": (
                    "MonetDB/MIL materialized entire multi-million-element intermediate columns between "
                    "each arithmetic operator, overflowing CPU caches so every step had to write and "
                    "re-read main RAM (~500 MB/s). MonetDB/X100 capped chunks to ~1000-value vectors "
                    "that stayed resident inside L1/L2 CPU cache across operators (>7.5 GB/s)."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Identifies MIL's full-column intermediate materialization spilling CPU cache to main RAM",
                        "Contrasts with X100's ~1000-element cache-resident vectors pipelined in L1/L2",
                    ],
                    "parrot_traps": ["Claims MIL was slow because it used row-oriented storage or virtual next() calls"],
                    "localized_gap_signals": ["Blames MIL on tuple-at-a-time dispatch instead of RAM bandwidth from full materialization"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["entire", "full", "all", "million"],
                        ["ram", "main memory", "overflow", "spill"],
                        ["1000", "cache-resident", "in cache", "l1", "l2"],
                    ],
                    "buzzword_traps": ["column store", "monetdb", "memory bandwidth"],
                    "forbidden_misconceptions": ["row-oriented", "tuple-at-a-time"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # ------------------------------------------------------------------
    # Node 7 (Core 3): vectorized_batch_execution
    # ------------------------------------------------------------------
    {
        "kp_id": "kp_vec_1",
        "node_id": "vectorized_batch_execution",
        "kp_index": 1,
        "title": "Vectorized Pull Batches, Selection Vectors & Tight C Primitives",
        "bloom_level": "L3",
        "micro_read": (
            "MonetDB/X100 keeps Volcano's pull `next()` API, but returns a batch of `B` (~1024) "
            "columnar values. When `Filter` runs, it does NOT copy surviving values into a new array; "
            "instead it builds a compact **selection vector** `sel[]` of matching indices. Downstream "
            "primitives loop tightly over `sel[0..k-1]`, amortizing virtual calls by `B` and letting "
            "compilers auto-vectorize / pipeline the loop."
        ),
        "worked_example": {
            "scenario": "Boncz et al. (2005) X100 vectorized primitive with optional selection vector sel[]",
            "code_lang": "c",
            "code_snippet": (
                "void map_mul_double(int n, double* __restrict__ res,\n"
                "                    const double* __restrict__ a,\n"
                "                    const double* __restrict__ b,\n"
                "                    const int* __restrict__ sel) {\n"
                "    if (sel) {\n"
                "        for (int j = 0; j < n; j++) { int i = sel[j]; res[i] = a[i] * b[i]; }\n"
                "    } else {\n"
                "        for (int i = 0; i < n; i++) { res[i] = a[i] * b[i]; }\n"
                "    }\n"
                "}\n"
                "// Example: a=[10,20,30,40], b=[2,3,4,5], sel=[1,3], n=2\n"
                "// Writes res[1]=60, res[3]=200; slots 0 and 2 untouched, zero data copying!"
            ),
            "subgoals": [
                {"label": "Subgoal 1: Build selection vector", "trace": "Filter checks predicate and stores passing indices sel=[1, 3], count n=2."},
                {"label": "Subgoal 2: Run downstream primitive via sel[]", "trace": "map_mul_double reads a[1]*b[1]=60 and a[3]*b[3]=200 in place without compacting a[] or b[]."},
            ],
        },
        "key_prerequisites": ["volcano_tuple_at_a_time", "materialization_vs_pipelining", "cpu_cache_hierarchy_and_branching"],
        "scaffolding_level": "faded_steps",
        "questions": [
            {
                "question_id": "q_vec_l2_trace",
                "bloom_level": "L2",
                "question_kind": "trace",
                "prompt": (
                    "Trace the C primitive `map_mul_double` above on a 5-element batch: "
                    "`qty = [3, 10, 2, 8, 5]`, `price = [4, 6, 9, 5, 7]`, after `Filter(qty >= 5)` "
                    "produces selection vector `sel`. (1) What are the exact elements of `sel` and `n`? "
                    "(2) Which indices of `res` are written and with what exact values?"
                ),
                "code_snippet": (
                    "qty   = [3, 10, 2, 8, 5]   # predicate: qty >= 5\n"
                    "price = [4,  6, 9, 5, 7]\n"
                    "# sel = [i for i, q in enumerate(qty) if q >= 5]\n"
                    "# for j in range(len(sel)): i = sel[j]; res[i] = qty[i] * price[i]"
                ),
                "code_lang": "python",
                "expected_answer": (
                    "(1) sel = [1, 3, 4] with n = 3. "
                    "(2) res[1] = 60, res[3] = 40, res[4] = 35 (indices 0 and 2 are skipped without copying qty or price)."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Computes sel = [1, 3, 4] and n = 3",
                        "Computes res[1] = 60, res[3] = 40, res[4] = 35 at original positions",
                    ],
                    "parrot_traps": ["Explains selection vectors avoid copying without computing [1, 3, 4] and 60, 40, 35"],
                    "localized_gap_signals": ["Writes compacted positions res[0]=60, res[1]=40 instead of res[1], res[3], res[4]"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["[1, 3, 4]", "1, 3, 4"],
                        ["60"],
                        ["40"],
                        ["35"],
                    ],
                    "buzzword_traps": ["selection vector", "vectorized primitive", "simd"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_vec_l3_apply",
                "bloom_level": "L3",
                "question_kind": "apply",
                "prompt": (
                    "A 4-operator streaming query scans 1,024,000 rows with batch size `B = 1024` and "
                    "100% selectivity. Compare the number of `next()` calls across all 4 operators "
                    "(excluding final EOF) under Volcano (`B = 1`) vs. Vectorized (`B = 1024`), and "
                    "state the exact call-reduction factor."
                ),
                "expected_answer": (
                    "Volcano makes 4 * 1,024,000 = 4,096,000 next() calls; Vectorized makes "
                    "4 * (1,024,000 / 1024) = 4,000 next() calls—an exact 1024x reduction in virtual dispatch overhead."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Volcano: 4,096,000 calls",
                        "Vectorized: 4,000 calls",
                        "Exact reduction factor: 1024x",
                    ],
                    "parrot_traps": ["Says vectorization amortizes function call overhead without computing 4,096,000 vs 4,000"],
                    "localized_gap_signals": ["Divides by 4 instead of multiplying by 4 operators"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["4,096,000", "4096000"],
                        ["4,000", "4000"],
                        ["1024x", "1024"],
                    ],
                    "buzzword_traps": ["amortizes", "batch size", "vectorized execution"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_vec_l4_perturb",
                "bloom_level": "L4",
                "question_kind": "perturbation",
                "prompt": (
                    "Suppose a query has 3 consecutive selective filters (each passing 10% of rows, "
                    "so only 0.1% survive all three) on a `B = 1024` vector. If `Filter` only passes a "
                    "1-element `sel[]` vector upward without refilling, what happens to call amortization "
                    "and cache/SIMD efficiency downstream? What concrete fix do vectorized engines use?"
                ),
                "expected_answer": (
                    "With 0.1% selectivity, only ~1 tuple per 1024-row batch survives, collapsing "
                    "downstream batches to n=1 (degrading back to Volcano tuple-at-a-time dispatch and "
                    "losing SIMD/loop efficiency). Fix: buffer/compact surviving tuples inside the "
                    "operator until a full output batch (or selectivity threshold) accumulates before emitting."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Computes ~1 surviving tuple per 1024-row vector (0.1% * 1024 ≈ 1)",
                        "Diagnoses regression back to tuple-at-a-time overhead downstream",
                        "Prescribes buffering/compacting survivors to refill vectors before emitting",
                    ],
                    "parrot_traps": ["Says selection vectors always avoid copying even at 0.1% selectivity"],
                    "localized_gap_signals": ["Misses that sparse sel[] shrinks effective batch size to ~1"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["~1", "1 tuple", "one tuple", "n=1", "1 row"],
                        ["volcano", "tuple-at-a-time", "amortization"],
                        ["buffer", "compact", "refill", "accumulate"],
                    ],
                    "buzzword_traps": ["selection vector", "simd", "hyper-pipelining"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # ------------------------------------------------------------------
    # Node 8 (Core 4): push_based_jit_compilation
    # ------------------------------------------------------------------
    {
        "kp_id": "kp_jit_1",
        "node_id": "push_based_jit_compilation",
        "kp_index": 1,
        "title": "HyPer produce()/consume() Code Generation & Fused Push Loops",
        "bloom_level": "L3",
        "micro_read": (
            "Neumann's HyPer replaces runtime `next()` with compile-time `produce()` and `consume()`. "
            "Calling `root.produce()` walks down to a leaf scan, which emits a native `for` loop and "
            "calls `parent.consume(tuple_regs)` to inline every non-blocking operator directly inside "
            "that loop until a pipeline breaker (e.g., HashAgg or HashJoin build). All intermediate "
            "columns stay in CPU registers—zero `next()` calls and zero intermediate vector writes."
        ),
        "worked_example": {
            "scenario": "Compile-time produce()/consume() emitting a fused loop for HashAgg(sum(p*q)) <- Filter(s=='A') <- Scan(L)",
            "code_lang": "c",
            "code_snippet": (
                "// Compile-time call trace:\n"
                "//   HashAgg.produce() -> Filter.produce() -> Scan.produce()\n"
                "//   Scan emits loop -> calls Filter.consume() -> calls HashAgg.consume()\n"
                "// Generated fused native loop (Pipeline 1):\n"
                "double sum = 0.0; // stays in CPU register!\n"
                "for (size_t i = 0; i < L.count; i++) {\n"
                "    if (L.status[i] == 'A') {           // inlined Filter\n"
                "        double val = L.price[i] * L.qty[i]; // inlined Project (in register)\n"
                "        sum += val;                     // inlined Agg update\n"
                "    }\n"
                "}"
            ),
            "subgoals": [
                {"label": "Subgoal 1: produce() top-down walk", "trace": "Walks Agg -> Filter -> Scan at compile time to open the loop."},
                {"label": "Subgoal 2: consume() bottom-up inlining", "trace": "Emits Filter `if`, Project multiply, and Agg accumulation inside ONE fused loop."},
                {"label": "Subgoal 3: Verify runtime cost", "trace": "0 virtual next() calls, 0 intermediate buffers written to cache/RAM."},
            ],
        },
        "key_prerequisites": ["pipeline_breakers_vs_streaming", "volcano_tuple_at_a_time", "cpu_cache_hierarchy_and_branching"],
        "scaffolding_level": "guided_prompt",
        "questions": [
            {
                "question_id": "q_jit_l2_trace",
                "bloom_level": "L2",
                "question_kind": "trace",
                "prompt": (
                    "For the plan `HashJoin(build=Scan(R), probe=Filter(x > 10, Scan(S))) -> Project(s.val + r.val) -> Emit`, "
                    "how many fused runtime loops does HyPer's `produce()/consume()` generate, and where "
                    "does a tuple from `S` live between `Filter`, `HashJoin.probe`, and `Project`?"
                ),
                "expected_answer": (
                    "2 fused runtime loops: Loop 1 scans R and builds the hash table (stops at HashJoin build breaker); "
                    "Loop 2 scans S, applies Filter(x > 10), probes the hash table, computes s.val + r.val, and emits. "
                    "Columns of S live in CPU registers throughout Loop 2 with zero intermediate materialization."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Counts exactly 2 fused runtime loops (build loop + fused probe/filter/project/emit loop)",
                        "States tuple attributes stay in CPU registers across Filter, Probe, and Project",
                    ],
                    "parrot_traps": ["Says HyPer compiles queries with LLVM for data locality without counting 2 loops"],
                    "localized_gap_signals": ["Generates 3 loops by mistakenly treating HashJoin probe as a pipeline breaker"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["2 fused", "2 loops", "two loops", "two fused", "loop 1", "loop 2"],
                        ["register", "registers"],
                        ["build"],
                    ],
                    "buzzword_traps": ["llvm", "data-centric", "code generation"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_jit_l4_analyze",
                "bloom_level": "L4",
                "question_kind": "analyze",
                "prompt": (
                    "Contrast how `LIMIT 5` terminates in a Volcano pull engine vs. a HyPer push-based "
                    "JIT fused loop over `Limit(5) <- Project <- Filter <- SeqScan(10M rows)`. "
                    "Why can't the root in a push loop simply 'stop calling next()', and what exact "
                    "code construct must `Limit.consume()` emit inside the fused loop?"
                ),
                "expected_answer": (
                    "In Volcano (pull), Limit owns control flow and simply stops calling child.next() "
                    "after 5 tuples. In a push-JIT loop, SeqScan owns the outer `for` loop, so Limit "
                    "cannot stop pulling; instead Limit.consume() must increment a counter and emit an "
                    "explicit `if (++emitted >= 5) break;` (or loop-exit jump) to abort the enclosing scan loop."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Contrasts root-owned pull control flow vs. leaf-owned push outer loop",
                        "Specifies counter + explicit `break` / loop-exit jump emitted by Limit.consume()",
                    ],
                    "parrot_traps": ["Says push execution doesn't support LIMIT or just says control flow is inverted"],
                    "localized_gap_signals": ["Claims Limit.consume() only skips emitting rows while letting SeqScan scan all 10M rows"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["break", "jump", "goto", "return", "exit"],
                        ["counter", "count", "emitted", "5"],
                        ["scan", "leaf", "outer"],
                    ],
                    "buzzword_traps": ["push-based", "control flow", "produce consume"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # ------------------------------------------------------------------
    # Node 9 (Core 5): execution_model_tradeoffs_oltp_vs_olap
    # ------------------------------------------------------------------
    {
        "kp_id": "kp_tradeoffs_1",
        "node_id": "execution_model_tradeoffs_oltp_vs_olap",
        "kp_index": 1,
        "title": "Quantitative Trade-Offs: Compile Amortization, Compute-Bound vs. Memory-Bound OLAP",
        "bloom_level": "L4",
        "micro_read": (
            "Kersten et al. (2018) compared identical-algorithm JIT (`Typer`) vs. Vectorized (`Tectorwise`): "
            "(1) On compute-heavy cache-resident queries (TPC-H Q1), `Typer` won by 74% because keeping "
            "intermediates in registers cuts instructions up to 2.4x and L1D misses up to 3.3x. "
            "(2) On memory-bound large hash joins (TPC-H Q9), `Tectorwise` won by 32-40% because tight "
            "single-primitive probe loops let the out-of-order CPU issue parallel memory loads, hiding LLC miss latency. "
            "(3) On short ad-hoc OLTP queries, JIT's up-front compile latency (e.g., 10 ms) dominates execution."
        ),
        "worked_example": {
            "scenario": "Break-even amortization: JIT compile = 15 ms (exec 0.5 ns/row) vs. Vectorized compile = 0 ms (exec 2.0 ns/row)",
            "code_lang": "python",
            "code_snippet": (
                "jit_compile_ms = 15.0\n"
                "jit_ns_per_row = 0.5\n"
                "vec_ns_per_row = 2.0\n"
                "# Break-even: 15_000_000 ns + 0.5*N = 2.0*N  =>  1.5*N = 15_000_000  =>  N = 10,000,000 rows\n"
                "breakeven_rows = (jit_compile_ms * 1e6) / (vec_ns_per_row - jit_ns_per_row)  # 10,000,000"
            ),
            "subgoals": [
                {"label": "Subgoal 1: Set total time equations equal", "trace": "T_jit(N) = 15 ms + 0.5 ns * N vs. T_vec(N) = 0 ms + 2.0 ns * N."},
                {"label": "Subgoal 2: Solve for N", "trace": "Savings = 1.5 ns/row -> 15,000,000 ns / 1.5 ns = 10,000,000 rows."},
            ],
        },
        "key_prerequisites": [
            "vectorized_batch_execution",
            "push_based_jit_compilation",
            "materialization_vs_pipelining",
        ],
        "scaffolding_level": "independent",
        "questions": [
            {
                "question_id": "q_tradeoffs_l4_analyze_breakeven",
                "bloom_level": "L4",
                "question_kind": "analyze",
                "prompt": (
                    "An ad-hoc query engine compares pre-compiled Vectorized execution (0 ms compile time, "
                    "4 ns/row execution) against LLVM Push-JIT compilation (12 ms compile time, 1 ns/row execution). "
                    "(a) Compute the exact break-even row count `N` where total latency is equal. "
                    "(b) For a 50,000-row OLTP/dashboard query vs. a 20,000,000-row OLAP scan, compute total "
                    "latency (ms) for each engine and identify which wins in each case."
                ),
                "expected_answer": (
                    "(a) Break-even: 12,000,000 ns / (4 - 1) ns/row = 4,000,000 rows. "
                    "(b) At 50,000 rows: Vectorized = 0.2 ms vs. JIT = 12.05 ms -> Vectorized wins by ~60x "
                    "because JIT compile latency dominates. At 20,000,000 rows: Vectorized = 80 ms vs. "
                    "JIT = 12 + 20 = 32 ms -> JIT wins by 2.5x once compile cost is amortized."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Derives exact break-even N = 4,000,000 rows",
                        "Computes 50K rows: Vectorized 0.2 ms vs. JIT 12.05 ms (Vectorized wins)",
                        "Computes 20M rows: Vectorized 80 ms vs. JIT 32 ms (JIT wins)",
                    ],
                    "parrot_traps": ["Says JIT is faster for OLAP and Volcano/Vectorized for OLTP without computing 4M, 0.2ms/12.05ms, 80ms/32ms"],
                    "localized_gap_signals": ["Forgets to add the 12 ms compile cost to JIT's 20M-row runtime (gets 20 ms instead of 32 ms)"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["4,000,000", "4000000", "4m", "4 million"],
                        ["0.2", "12.05"],
                        ["80", "32"],
                    ],
                    "buzzword_traps": ["amortization", "oltp vs olap", "jit compilation"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_tradeoffs_l4_perturb_join",
                "bloom_level": "L4",
                "question_kind": "perturbation",
                "prompt": (
                    "In Kersten et al. (2018), Typer (Push-JIT) beat Tectorwise (Vectorized) by 74% on "
                    "TPC-H Q1, yet LOST to Tectorwise by 32-40% on large hash-join probing (TPC-H Q9) "
                    "even though both engines used the exact same hash table layout and suffered nearly "
                    "identical Last-Level Cache (LLC) miss counts. Diagnose the causal CPU mechanism "
                    "explaining why Vectorized won Q9 despite executing MORE total instructions."
                ),
                "expected_answer": (
                    "In Q9, runtime is dominated by memory stalls waiting on random hash-table LLC misses. "
                    "Tectorwise's hash-probe primitive is a tiny simple loop containing only probes, so the "
                    "CPU's out-of-order execution window sees far ahead and overlaps multiple parallel "
                    "outstanding cache misses (hiding memory latency). Typer's fused loop packs many "
                    "operators/instructions per tuple, filling the out-of-order window and serializing cache misses."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Identifies memory-stall latency on random hash-table LLC misses as the Q9 bottleneck",
                        "Explains Tectorwise's simple tight probe loop enables out-of-order parallel outstanding loads (latency hiding)",
                        "Explains Typer's larger fused loop fills the out-of-order window and exposes stalls",
                    ],
                    "parrot_traps": ["Claims Tectorwise won Q9 because of SIMD or fewer LLC misses (prompt explicitly notes LLC misses were identical!)"],
                    "localized_gap_signals": ["Attributes Q9 win to zero compile time (Kersten et al. excluded compile time from measurements)"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["out-of-order", "parallel", "overlap", "hide", "hiding"],
                        ["stall", "latency", "llc", "memory"],
                        ["simple loop", "tight", "fused loop", "window"],
                    ],
                    "buzzword_traps": ["simd", "compile time", "register residency"],
                    "forbidden_misconceptions": ["fewer llc misses", "zero compile time caused"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_tradeoffs_l4_transfer_oltp",
                "bloom_level": "L4",
                "question_kind": "transfer",
                "prompt": (
                    "An OLTP banking app executes the exact same 3-table point-lookup stored procedure "
                    "500,000 times per second (touching 2 rows per call). Contrast why (a) Vectorized "
                    "batching gives almost no speedup over Volcano here, whereas (b) Ahead-of-Time / "
                    "cached Push-JIT compilation (like SQL Server Hekaton) delivers a major win."
                ),
                "expected_answer": (
                    "(a) Vectorized batching only amortizes dispatch across ~1000-row batches; touching "
                    "only 2 rows per call yields zero batch amortization (essentially tuple-at-a-time). "
                    "(b) Because the stored procedure is compiled ONCE and executed 500,000 times/sec, "
                    "compile latency amortizes to ~0 while eliminating interpreter/virtual-call overhead on every call."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Explains 2 rows/call prevents vector batch amortization",
                        "Explains compiling the stored procedure once amortizes compile latency across 500K calls/sec",
                    ],
                    "parrot_traps": ["Claims JIT is always bad for OLTP (ignoring cached/compiled stored procedures)"],
                    "localized_gap_signals": ["Forgets that stored procedures pay compile cost once, not per invocation"],
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["2 rows", "two rows", "batch", "amortiz"],
                        ["once", "cached", "500,000", "500k", "stored procedure"],
                    ],
                    "buzzword_traps": ["oltp", "olap", "vectorization"],
                },
                "is_anti_echo": True,
            },
        ],
    },
]

# Dynamic Floor-Breaking blueprint for `pull_iterator_interface_and_call_overhead` (uses `kps`!)
PULL_ITERATOR_FLOOR_EXPANSION: list[dict[str, Any]] = [
    {
        "node_id": "virtual_dispatch_per_tuple_cost",
        "title": "Indirect Function Calls Inside a Loop Multiply Overhead by N",
        "summary": (
            "Calling a polymorphic/virtual function once per loop iteration prevents inlining and "
            "repeats call/return/branch overhead N times—multiplied again by operator tree depth D."
        ),
        "node_role": "dynamic_remedial",
        "expansion_status": "bedrock",
        "bedrock_tier": 1,
        "bloom_ceiling": "L2",
        "difficulty": 0.30,
        "mental_model_notes": (
            "Think of passing a single brick across a 4-person bucket brigade 1,000,000 times: "
            "4,000,000 handoffs! Directly anchored on AX2 (virtual dispatch costs more than tight loops)."
        ),
        "prereq_weight": 1.0,
        "encompassing_weight": 0.70,
        "kps": [
            {
                "kp_id": "kp_vdispatch_1",
                "kp_index": 1,
                "title": "Counting Handoffs in a D-Stage Chain Over N Items",
                "bloom_level": "L2",
                "micro_read": (
                    "Passing 1 item across D stages takes D function handoffs. Passing N items "
                    "one-by-one takes N * D handoffs. Passing a box of 100 items takes only (N/100) * D handoffs."
                ),
                "worked_example": {
                    "subgoals": [
                        {"label": "Subgoal 1: Per-item handoffs", "trace": "3 stages -> 3 calls per item."},
                        {"label": "Subgoal 2: Scale to N=500", "trace": "500 * 3 = 1,500 calls."},
                    ],
                    "code_lang": "python",
                    "code_snippet": "handoffs = 500 * 3  # 1500 per-item calls",
                },
                "key_prerequisites": ["operator_tree_dataflow"],
                "scaffolding_level": "full_worked",
                "questions": [
                    {
                        "question_id": "q_vdispatch_l2_trace",
                        "bloom_level": "L2",
                        "question_kind": "trace",
                        "prompt": "If 4 chained functions process 2,000 items one item per call, how many total function calls occur?",
                        "expected_answer": "4 * 2,000 = 8,000 total function calls.",
                        "rubric": {"must_demonstrate": ["Multiplies 4 * 2000 = 8000"]},
                        "verifier_spec": {
                            "required_any_groups": [["8,000", "8000"]],
                            "buzzword_traps": ["virtual dispatch", "abstraction layer", "scalability"],
                        },
                        "is_anti_echo": True,
                    },
                    {
                        "question_id": "q_vdispatch_l2_transfer",
                        "bloom_level": "L2",
                        "question_kind": "transfer",
                        "prompt": "Now those same 4 chained functions pass batches of 100 items per call for 2,000 total items. How many total calls occur?",
                        "expected_answer": "2,000 / 100 = 20 batches * 4 stages = 80 total function calls.",
                        "rubric": {"must_demonstrate": ["Computes 20 batches * 4 = 80 calls"]},
                        "verifier_spec": {
                            "required_any_groups": [["80"], ["20"]],
                            "buzzword_traps": ["virtual dispatch", "batching", "abstraction layer"],
                        },
                        "is_anti_echo": True,
                    },
                ],
            }
        ],
    },
    {
        "node_id": "stateful_iterator_cursor_mechanics",
        "title": "Stateful Iterator Cursors & EOF Sentinel Termination",
        "summary": (
            "Each pull iterator stores a private cursor index so repeated next() calls resume "
            "where they left off, returning one final EOF sentinel (None) after the last element."
        ),
        "node_role": "dynamic_remedial",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L3",
        "difficulty": 0.40,
        "depends_on": ["virtual_dispatch_per_tuple_cost"],
        "mental_model_notes": "A cursor over K elements requires K + 1 next() calls to discover EOF.",
        "prereq_weight": 1.0,
        "encompassing_weight": 0.75,
        "kps": [
            {
                "kp_id": "kp_cursor_1",
                "kp_index": 1,
                "title": "Tracing Cursor Advance and the Extra EOF Call",
                "bloom_level": "L2",
                "micro_read": (
                    "An iterator over `[10, 20, 30]` returns 10 on call 1, 20 on call 2, 30 on call 3, "
                    "and `None` (EOF) on call 4. Always add +1 call when a consumer drains until EOF."
                ),
                "worked_example": {
                    "subgoals": [
                        {"label": "Subgoal 1: Count data returns", "trace": "3 elements -> 3 calls returning data."},
                        {"label": "Subgoal 2: Add EOF detection call", "trace": "1 final call returns None -> 4 total calls."},
                    ],
                    "code_lang": "python",
                    "code_snippet": "items = [10, 20, 30]\n# Calls: 1->10, 2->20, 3->30, 4->None (EOF) => 4 calls",
                },
                "key_prerequisites": ["virtual_dispatch_per_tuple_cost"],
                "scaffolding_level": "faded_steps",
                "questions": [
                    {
                        "question_id": "q_cursor_l2_trace",
                        "bloom_level": "L2",
                        "question_kind": "trace",
                        "prompt": "A consumer drains a `SeqScan` iterator over 7 rows until `next()` returns `None` (EOF). How many total `next()` calls happen?",
                        "expected_answer": "8 next() calls total (7 rows returned + 1 final EOF None call).",
                        "rubric": {"must_demonstrate": ["Computes 7 + 1 = 8 calls including EOF"]},
                        "verifier_spec": {
                            "required_any_groups": [["8"], ["eof", "none", "+ 1", "final"]],
                            "buzzword_traps": ["iterator protocol", "state record", "abstraction layer"],
                        },
                        "is_anti_echo": True,
                    },
                    {
                        "question_id": "q_cursor_l3_transfer",
                        "bloom_level": "L3",
                        "question_kind": "transfer",
                        "prompt": "If a `Filter` pulls from that 7-row `SeqScan` and only 2 rows match, how many times is `Filter.next()` called by a consumer draining to EOF?",
                        "expected_answer": "3 calls to Filter.next() (2 matching rows + 1 final EOF None call), while SeqScan.next() is still called 8 times.",
                        "rubric": {"must_demonstrate": ["Filter.next() = 3 calls", "SeqScan.next() = 8 calls"]},
                        "verifier_spec": {
                            "required_any_groups": [["3"], ["8"]],
                            "buzzword_traps": ["iterator protocol", "state record"],
                        },
                        "is_anti_echo": True,
                    },
                ],
            }
        ],
    },
]


def probe_generic_floor_expansion_bug() -> dict[str, Any]:
    """Reproduce the `_generic_floor_expansion` (`knowledge_points` vs `kps`) bug on an isolated `:memory:` MCP server."""
    with MCPStdioClient(":memory:") as mcp:
        mcp.handshake()
        mcp.call_tool("kg_create_scope", {
            "scope_id": "bug_probe",
            "title": "Isolated Generic Floor Expansion Bug Probe",
            "abstraction_axioms": ["AX1: Test axiom"],
        })
        mcp.call_tool("kg_upsert_node", {
            "node_id": "probe_basic",
            "scope_id": "bug_probe",
            "title": "Probe Basic",
            "node_role": "load_bearing_basic",
            "expansion_status": "unexpanded",
            "bedrock_tier": 0,
            "bloom_ceiling": "L3",
            "difficulty": 0.45,
        })
        mcp.call_tool("kg_upsert_node", {
            "node_id": "probe_core",
            "scope_id": "bug_probe",
            "title": "Probe Core",
            "node_role": "core",
            "expansion_status": "expanded",
            "bedrock_tier": 0,
            "bloom_ceiling": "L4",
            "difficulty": 0.60,
        })
        mcp.call_tool("kg_upsert_edge", {
            "scope_id": "bug_probe",
            "src_node_id": "probe_basic",
            "dst_node_id": "probe_core",
            "edge_type": "PREREQUISITE",
            "weight": 1.0,
        })
        for nid in ("probe_basic", "probe_core"):
            mcp.call_tool("kg_upsert_kp_and_question", {
                "kp_id": f"kp_{nid}",
                "node_id": nid,
                "kp_index": 1,
                "title": f"KP {nid}",
                "bloom_level": "L2",
                "questions": [{
                    "question_id": f"q_{nid}",
                    "bloom_level": "L2",
                    "question_kind": "trace",
                    "prompt": f"Trace {nid} -> 42",
                    "expected_answer": "42",
                    "rubric": {"check": "42"},
                    "verifier_spec": {"required_any_groups": [["42"]], "buzzword_traps": ["buzz"]},
                    "is_anti_echo": True,
                }],
            })
        raw = mcp.call_tool_raw("sim_run_rinse_report", {
            "scope_id": "bug_probe",
            "include_30_day_compression": False,
        })
        return raw


def main() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    print("=" * 78)
    print("KNOWLEDGE RINSER E2E EVALUATION: QUERY EXECUTION ENGINES (REAL MCP STDIO)")
    print("=" * 78)

    with MCPStdioClient("./data/eval_query_exec.db") as mcp:
        # 1. MCP Handshake
        init_res, tool_names = mcp.handshake()
        print(f"\n[1] MCP Handshake OK: server={init_res['serverInfo']['name']} v{init_res['serverInfo']['version']}, protocol={init_res['protocolVersion']}")
        print(f"    Tools exposed ({len(tool_names)}): {', '.join(tool_names)}")
        assert len(tool_names) == 12, f"Expected 12 MCP tools, got {len(tool_names)}"

        # 2. Populate Scope, Nodes, Edges, KPs & Questions exclusively via MCP tools/call
        scope_res = mcp.call_tool("kg_create_scope", {
            "scope_id": SCOPE_ID,
            "title": "Query Execution Engines: Volcano Iterator vs. Vectorized vs. JIT Compilation",
            "spine_source": (
                "CMU 15-445 Lecture #13 (Query Execution I) + Graefe 1994 (Volcano, IEEE TKDE) "
                "+ Boncz et al. 2005 (MonetDB/X100, CIDR) + Neumann 2011 (HyPer, PVLDB) "
                "+ Kersten et al. 2018 (Compiled vs. Vectorized, PVLDB)"
            ),
            "abstraction_axioms": ABSTRACTION_AXIOMS,
            "mastery_gate": {
                "min_unguided_passes": 2,
                "require_transfer_or_trace": True,
                "allow_assisted_mastery": False,
                "max_bloom": "L4",
            },
        })
        print(f"\n[2] Created scope '{scope_res['scope_id']}' with {len(scope_res['abstraction_axioms'])} Abstraction Axioms.")

        for node in NODES_SPEC:
            mcp.call_tool("kg_upsert_node", {"scope_id": SCOPE_ID, **node})
        for edge in EDGES_SPEC:
            mcp.call_tool("kg_upsert_edge", {"scope_id": SCOPE_ID, **edge})
        total_qs = 0
        for kp in KPS_SPEC:
            res_kp = mcp.call_tool("kg_upsert_kp_and_question", kp)
            total_qs += len(res_kp["questions"])
        print(f"    Upserted {len(NODES_SPEC)} nodes, {len(EDGES_SPEC)} edges, {len(KPS_SPEC)} KPs, {total_qs} L1-L4 questions via MCP.")

        # 3. Coherence Audit via kg_get_knowledge_front & kg_get_prerequisites
        front = mcp.call_tool("kg_get_knowledge_front", {"scope_id": SCOPE_ID})
        audit = front["coherence_audit"]
        print("\n[3] Initial Knowledge Front & Coherence Audit:")
        print(f"    passed={audit['passed']}, is_dag={audit['is_dag']}, orphans={len(audit['orphan_nodes'])}, missing_kps={len(audit['nodes_missing_kps'])}")
        print(f"    unexpanded_floor_nodes={audit['unexpanded_floor_nodes']}")
        print(f"    edge_counts={front['edge_counts']}, horizon_nodes={[h['node_id'] for h in front['horizon_nodes']]}")
        print(f"    layers={len(front['layers'])}: " + " -> ".join(
            f"L{lyr['layer']}({[n['node_id'] for n in lyr['nodes']]})" for lyr in front["layers"]
        ))
        assert audit["passed"] is True
        assert audit["is_dag"] is True
        assert len(audit["orphan_nodes"]) == 0

        prereqs_jit = mcp.call_tool("kg_get_prerequisites", {"node_id": "push_based_jit_compilation"})
        prereqs_trade = mcp.call_tool("kg_get_prerequisites", {"node_id": "execution_model_tradeoffs_oltp_vs_olap"})
        print(f"    kg_get_prerequisites(push_based_jit_compilation): direct={[p['node_id'] for p in prereqs_jit['direct_prerequisites']]}, encompasses={[(e['node_id'], e['weight']) for e in prereqs_jit['encompasses']]}")
        print(f"    kg_get_prerequisites(execution_model_tradeoffs_oltp_vs_olap): recursive_count={len(prereqs_trade['recursive_prerequisites'])}, encompasses={[(e['node_id'], e['weight']) for e in prereqs_trade['encompasses']]}")

        # 4. Custom MCP Tutoring Scenarios
        print("\n[4] Custom MCP Tutoring Scenarios:")

        # 4A. Parrot Bluff Scenario
        parrot_id = "eval_parrot_learner"
        bluff_res = mcp.call_tool("learner_record_attempt", {
            "student_id": parrot_id,
            "node_id": "volcano_tuple_at_a_time",
            "question_id": "q_volcano_l4_analyze",
            "simulated_day": 0.0,
            "answer_text": (
                "The Volcano iterator model uses demand-driven extensibility and suffers from "
                "interpretation overhead and low IPC in OLAP pipelines."
            ),
            "diagnosis": "GENUINE_GRASP",  # Attempt to reward-hack!
            "verify_answer": True,
        })
        print("    [4A] Parrot Bluff on volcano_tuple_at_a_time (claimed GENUINE_GRASP):")
        print(f"         actual_diagnosis={bluff_res['diagnosis']} (overridden={bluff_res['verification']['overridden']})")
        print(f"         credit_awarded={bluff_res['credit_awarded']}, recommended_action={bluff_res['recommended_action']}")
        print(f"         reason={bluff_res['verification']['reason']}")
        assert bluff_res["diagnosis"] == "PARROTING"
        assert bluff_res["credit_awarded"] == 0.0
        assert bluff_res["recommended_action"] == "PERTURB_BLUFF"

        # Parrot fails the perturbation check
        perturb_q = bluff_res["action_detail"]["perturbation_question"]
        parrot_fail = mcp.call_tool("learner_record_attempt", {
            "student_id": parrot_id,
            "node_id": "volcano_tuple_at_a_time",
            "question_id": perturb_q["question_id"],
            "simulated_day": 0.1,
            "answer_text": "I'm not sure how to trace the exact numbers on that perturbation.",
            "verify_answer": True,
        })
        print(f"         Perturbation follow-up ({perturb_q['question_id']}): diagnosis={parrot_fail['diagnosis']}, action={parrot_fail['recommended_action']}, target_prereq={parrot_fail['action_detail'].get('target_prereq_node_id')}")
        assert parrot_fail["recommended_action"] == "STEP_BACK_KEY_PREREQ"

        # 4B. Weak Learner Floor-Fracture + Axiom Anchor + Assisted 0-Credit Scenario
        weak_id = "eval_weak_learner"
        # Pre-master bedrock node operator_tree_dataflow so gap isolates on unexpanded pull_iterator_interface_and_call_overhead
        mcp.call_tool("learner_record_attempt", {
            "student_id": weak_id,
            "node_id": "operator_tree_dataflow",
            "question_id": "q_tree_dataflow_l1_probe",
            "simulated_day": 0.0,
            "answer_text": "Data flow is bottom-up (leaf to root), pull control flow is top-down (root to leaf).",
            "diagnosis": "GENUINE_GRASP",
        })
        mcp.call_tool("learner_record_attempt", {
            "student_id": weak_id,
            "node_id": "operator_tree_dataflow",
            "question_id": "q_tree_dataflow_l2_perturb",
            "simulated_day": 0.0,
            "answer_text": "Only control flow flips to bottom-up starting at SeqScan; data flow stays bottom-up.",
            "diagnosis": "GENUINE_GRASP",
        })
        # Also pre-master pipeline_breakers_vs_streaming so step-back targets pull_iterator_interface_and_call_overhead
        mcp.call_tool("learner_record_attempt", {
            "student_id": weak_id,
            "node_id": "pipeline_breakers_vs_streaming",
            "question_id": "q_breakers_l2_trace",
            "simulated_day": 0.0,
            "answer_text": "3 pipelines: HashJoin build breaks a pipeline, probe streams, and Sort breaks a pipeline.",
            "diagnosis": "GENUINE_GRASP",
        })
        mcp.call_tool("learner_record_attempt", {
            "student_id": weak_id,
            "node_id": "pipeline_breakers_vs_streaming",
            "question_id": "q_breakers_l3_perturb",
            "simulated_day": 0.0,
            "answer_text": "Sort must consume all 10,000,000 rows before emitting the lowest price row first.",
            "diagnosis": "GENUINE_GRASP",
        })

        # Fail volcano_tuple_at_a_time -> STEP_BACK_KEY_PREREQ to pull_iterator_interface_and_call_overhead
        w_step1 = mcp.call_tool("learner_record_attempt", {
            "student_id": weak_id,
            "node_id": "volcano_tuple_at_a_time",
            "question_id": "q_volcano_l2_trace",
            "simulated_day": 0.1,
            "answer_text": "I'm lost on how next() calls add up.",
            "verify_answer": True,
        })
        print(f"\n    [4B] Weak Learner Step 1 (volcano_tuple_at_a_time): diagnosis={w_step1['diagnosis']}, action={w_step1['recommended_action']} -> {w_step1['action_detail'].get('target_prereq_node_id')}")
        assert w_step1["recommended_action"] == "STEP_BACK_KEY_PREREQ"
        assert w_step1["action_detail"]["target_prereq_node_id"] == "pull_iterator_interface_and_call_overhead"

        # Fail unexpanded floor node pull_iterator_interface_and_call_overhead -> FRACTURE_FLOOR!
        w_step2 = mcp.call_tool("learner_record_attempt", {
            "student_id": weak_id,
            "node_id": "pull_iterator_interface_and_call_overhead",
            "question_id": "q_pull_iface_l2_trace",
            "simulated_day": 0.2,
            "answer_text": "I don't know how many times next() gets called.",
            "verify_answer": True,
        })
        print(f"         Weak Learner Step 2 (pull_iterator_interface_and_call_overhead): diagnosis={w_step2['diagnosis']}, action={w_step2['recommended_action']}")
        assert w_step2["recommended_action"] == "FRACTURE_FLOOR"

        # Execute Dynamic Floor-Breaking via kg_expand_floor_node (using `kps`!)
        expand_res = mcp.call_tool("kg_expand_floor_node", {
            "node_id": "pull_iterator_interface_and_call_overhead",
            "sub_nodes": PULL_ITERATOR_FLOOR_EXPANSION,
            "reason": "Weak learner failed pull_iterator_interface_and_call_overhead despite mastering operator_tree_dataflow",
        })
        print(f"         kg_expand_floor_node created {[n['node_id'] for n in expand_res['created_sub_nodes']]} & {len(expand_res['created_edges'])} edges.")

        # Push fractured bedrock sub-node onto remediation stack
        mcp.call_tool("learner_push_or_pop_remediation", {
            "action": "push",
            "student_id": weak_id,
            "node_id": "virtual_dispatch_per_tuple_cost",
            "reason": "Remediate fractured bedrock sub-skill first",
        })

        # Fail bedrock sub-node -> ANCHOR_WITH_AXIOM (hard floor stop!)
        w_step3 = mcp.call_tool("learner_record_attempt", {
            "student_id": weak_id,
            "node_id": "virtual_dispatch_per_tuple_cost",
            "question_id": "q_vdispatch_l2_trace",
            "simulated_day": 0.3,
            "answer_text": "I'm still confused about function handoffs.",
            "verify_answer": True,
        })
        print(f"         Weak Learner Step 3 (bedrock virtual_dispatch_per_tuple_cost): action={w_step3['recommended_action']} (hard stop at AX2!)")
        assert w_step3["recommended_action"] == "ANCHOR_WITH_AXIOM"

        # Assisted pass -> MUST award 0.0 credit & REQUIRE_TRANSFER_CHECK
        w_step4 = mcp.call_tool("learner_record_attempt", {
            "student_id": weak_id,
            "node_id": "virtual_dispatch_per_tuple_cost",
            "question_id": "q_vdispatch_l2_trace",
            "simulated_day": 0.4,
            "answer_text": "With your hint: 4 * 2,000 = 8,000 total function calls.",
            "diagnosis": "GENUINE_GRASP",
            "assisted": True,
        })
        print(f"         Weak Learner Step 4 (assisted pass): credit={w_step4['credit_awarded']}, action={w_step4['recommended_action']}")
        assert w_step4["credit_awarded"] == 0.0
        assert w_step4["recommended_action"] == "REQUIRE_TRANSFER_CHECK"

        # Two unguided passes master virtual_dispatch_per_tuple_cost and auto-pop remediation stack
        mcp.call_tool("learner_record_attempt", {
            "student_id": weak_id,
            "node_id": "virtual_dispatch_per_tuple_cost",
            "question_id": "q_vdispatch_l2_trace",
            "simulated_day": 0.5,
            "answer_text": "4 stages * 2,000 items = 8,000 calls.",
            "diagnosis": "GENUINE_GRASP",
        })
        w_step5 = mcp.call_tool("learner_record_attempt", {
            "student_id": weak_id,
            "node_id": "virtual_dispatch_per_tuple_cost",
            "question_id": "q_vdispatch_l2_transfer",
            "simulated_day": 0.6,
            "answer_text": "2,000 / 100 = 20 batches * 4 stages = 80 calls.",
            "diagnosis": "GENUINE_GRASP",
        })
        print(f"         Weak Learner Step 5 (unguided transfer): status={w_step5['mastery_state']['status']}, remediation_event={w_step5['remediation_event']}")
        assert w_step5["mastery_state"]["status"] == "mastered"

        # Re-verify coherence after dynamic floor expansion
        front_after = mcp.call_tool("kg_get_knowledge_front", {"scope_id": SCOPE_ID})
        print(f"         Post-expansion coherence_audit: passed={front_after['coherence_audit']['passed']}, is_dag={front_after['coherence_audit']['is_dag']}, orphans={len(front_after['coherence_audit']['orphan_nodes'])}, missing_kps={len(front_after['coherence_audit']['nodes_missing_kps'])}")
        assert front_after["coherence_audit"]["passed"] is True

        # 5. Run Full 4-Archetype Simulator + 30-Day FIRe Compression via MCP
        print("\n[5] Running sim_run_rinse_report(include_30_day_compression=True) via MCP...")
        report = mcp.call_tool("sim_run_rinse_report", {
            "scope_id": SCOPE_ID,
            "include_30_day_compression": True,
        })
        print(json.dumps({
            "scope_id": report["scope_id"],
            "coherence_audit": report["coherence_audit"],
            "question_status_counts": report["question_status_counts"],
            "weak": {
                k: report["archetype_results"]["weak"][k]
                for k in (
                    "target_core_node", "target_floor_node", "floor_fractured",
                    "axiom_anchored_without_digging_below_bedrock", "assisted_zero_credit_enforced",
                    "fire_implicit_credit_suppressed_under_speed_1", "recovered_floor_node",
                    "learning_speed_on_target_core", "turns",
                )
            },
            "parrot": {
                k: report["archetype_results"]["parrot"][k]
                for k in (
                    "bluffs_attempted", "bluffs_caught", "perturbations_issued",
                    "step_backs_triggered", "false_mastery_grants", "anti_reward_hack_passed",
                )
            },
            "normal": report["archetype_results"]["normal"],
            "strong": {
                k: report["archetype_results"]["strong"][k]
                for k in (
                    "turns", "fire_implicit_updates", "mastered_count", "active_node_count",
                    "completed_scope", "rinsed_question_count", "flagged_questions",
                )
            },
            "compression_30d": report["compression_30d"],
            "findings": report["findings"],
            "all_checks_passed": report["all_checks_passed"],
        }, indent=2))

    # 6. Isolated `:memory:` bug probe for `_generic_floor_expansion` (`knowledge_points` vs `kps`)
    print("\n[6] Isolated `:memory:` MCP Bug Probe (unexpanded non-paging floor node in sim_run_rinse_report):")
    bug_raw = probe_generic_floor_expansion_bug()
    print(json.dumps(bug_raw, indent=2))
    print(f"\nDatabase persisted cleanly at: {DB_PATH}")


if __name__ == "__main__":
    main()
