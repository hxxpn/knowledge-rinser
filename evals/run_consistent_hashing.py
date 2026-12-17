"""End-to-end Knowledge Rinser evaluation on Consistent Hashing & Virtual Nodes.

Exercises the REAL Knowledge Rinser JSON-RPC 2.0 MCP stdio server subprocess:
  1. Handshake: initialize -> notifications/initialized -> ping -> tools/list
  2. Authoring: kg_create_scope -> kg_upsert_node -> kg_upsert_edge -> kg_upsert_kp_and_question
  3. Auditing: kg_get_knowledge_front -> kg_get_prerequisites
  4. Custom MCP Tutoring Scenarios:
       - Parrot buzzword bluff caught & overridden -> PERTURB_BLUFF (0.0 credit)
       - Weak learner hitting STEP_BACK_KEY_PREREQ -> FRACTURE_FLOOR -> kg_expand_floor_node
       - Bedrock rejection (kg_expand_floor_node rejects bedrock_tier=1)
       - ANCHOR_WITH_AXIOM on bedrock sub-node
       - Assisted pass -> 0.0 credit & REQUIRE_TRANSFER_CHECK -> unguided transfer recovery
  5. Simulator Rinsing & 30-Day FIRe Compression:
       - Pass 1: Call sim_run_rinse_report directly on unmodified graph (captures real
         simulator._generic_floor_expansion 'knowledge_points' vs 'kps' bug if hit!)
       - Pass 2: Repair any KP-less fractured sub-nodes via MCP kg_upsert_kp_and_question
         and re-run sim_run_rinse_report to collect full Weak/Parrot/Normal/Strong +
         30-day FIRe compression numbers.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "eval_consistent_hashing.db"
SCOPE_ID = "consistent_hashing_vnodes"


class MCPStdioClient:
    """Minimal JSON-RPC 2.0 client speaking over stdio to knowledge_rinser.mcp_server."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._next_id = 1
        self.proc = subprocess.Popen(
            [
                "uv",
                "run",
                "--project",
                str(PROJECT_ROOT),
                "python",
                "-m",
                "knowledge_rinser.mcp_server",
                "--db",
                str(db_path),
            ],
            cwd=str(PROJECT_ROOT),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        assert self.proc.stdin is not None and self.proc.stdout is not None

    def send_request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        req_id = self._next_id
        self._next_id += 1
        payload: dict[str, Any] = {"jsonrpc": "2.0", "id": req_id, "method": method}
        if params is not None:
            payload["params"] = params
        assert self.proc.stdin is not None and self.proc.stdout is not None
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            stderr_txt = self.proc.stderr.read() if self.proc.stderr else ""
            raise RuntimeError(f"MCP EOF on {method}; stderr={stderr_txt}")
        return json.loads(line)

    def send_notification(self, method: str, params: dict[str, Any] | None = None) -> None:
        payload: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()

    def call_tool(
        self, name: str, arguments: dict[str, Any], allow_error: bool = False
    ) -> tuple[bool, Any]:
        resp = self.send_request("tools/call", {"name": name, "arguments": arguments})
        if "error" in resp:
            if allow_error:
                return True, resp["error"]
            raise RuntimeError(f"JSON-RPC error on {name}: {resp['error']}")
        result = resp["result"]
        is_error = bool(result.get("isError", False))
        text = result["content"][0]["text"]
        if is_error:
            if allow_error:
                return True, text
            raise RuntimeError(f"MCP tool '{name}' returned error: {text}")
        return False, json.loads(text)

    def close(self) -> int:
        if self.proc.stdin and not self.proc.stdin.closed:
            self.proc.stdin.close()
        rc = self.proc.wait(timeout=15)
        stderr_out = self.proc.stderr.read() if self.proc.stderr else ""
        if rc != 0:
            raise RuntimeError(f"MCP server exited with code {rc}; stderr={stderr_out}")
        return rc


# =============================================================================
# Curriculum Content: Consistent Hashing & Virtual Nodes
# =============================================================================

ABSTRACTION_AXIOMS = [
    (
        "AX1 [Deterministic Uniform Hash Function]: A pure deterministic hash function "
        "h(x) -> [0, 2^32 - 1] (or 128-bit MD5 ring) maps keys and node labels uniformly "
        "across a fixed integer space; cryptographic hash internals (Merkle-Damgard rounds, "
        "avalanche bit physics, collision proofs) are strictly out of scope."
    ),
    (
        "AX2 [Addressable Network Hosts & Ring Membership View]: Physical storage/cache "
        "servers are reachable by host ID over RPC and each router holds a sorted ring view; "
        "TCP/IP packet framing, gossip convergence protocols, and failure-detector tuning are "
        "strictly out of scope."
    ),
    (
        "AX3 [Modular Arithmetic & Sorted-Array Search]: Integer modulo (x % N), clockwise "
        "wrap-around on a circle of size M, and O(log K) binary search (bisect) over sorted "
        "positions are primitive operations; CPU ALU gate circuits and cache-line hardware "
        "microarchitecture are strictly out of scope."
    ),
]

NODES: list[dict[str, Any]] = [
    # --- Zone 2: Load-Bearing Basics & Floor Boundary ---
    {
        "node_id": "hash_mapping_and_modulo_basics",
        "title": "Deterministic Hash Projection & Modulo Bucket Mapping",
        "summary": (
            "A deterministic hash maps any key string to a large integer h(k) in [0, M-1], "
            "and h(k) % N projects that integer onto one of N buckets 0..N-1."
        ),
        "node_role": "floor_boundary",
        "expansion_status": "bedrock",
        "bedrock_tier": 1,
        "bloom_ceiling": "L2",
        "difficulty": 0.35,
        "sources": [
            "Kleppmann (2017) DDIA Ch. 6: Partitioning by Hash of Key (deterministic cross-process hash)",
            "Karger et al. (STOC 1997) Consistent Hashing and Random Trees (§1)",
        ],
        "mental_model_notes": (
            "Rests directly on AX1 & AX3. Every client must compute the exact same integer h(k) "
            "across processes (unlike randomized Python hash() or Java Object.hashCode()), then "
            "take remainder h(k) % N to pick a bucket in 0..N-1."
        ),
    },
    {
        "node_id": "modulo_rehash_storm",
        "title": "Why Modulo Hashing (h(k) % N) Causes a Rehash Storm on Resize",
        "summary": (
            "Changing N to N+1 alters the modulus for almost every key (~N/(N+1) relocate), "
            "triggering massive cache misses or cross-node data shuffles."
        ),
        "node_role": "load_bearing_basic",
        "expansion_status": "unexpanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L3",
        "difficulty": 0.45,
        "sources": [
            "Kleppmann (2017) DDIA Ch. 6: How Not to Do It: hash mod N (123456 mod 10/11/12)",
            "Karger et al. (STOC 1997) §1; Lamping & Veach (2014) Jump Consistent Hash §1",
        ],
        "mental_model_notes": (
            "Adding 1 server to a 9-server cluster only *needs* 1/10 (10%) of keys to move for "
            "balance, yet h(k) % N moves ~9/10 (90%) because remainders shift modulo N+1."
        ),
    },
    {
        "node_id": "circular_ring_clockwise_walk",
        "title": "Circular Hash Ring, Clockwise Walk & Wrap-Around Ownership",
        "summary": (
            "Connecting M-1 back to 0 turns [0, M-1] into a circle where each token owns the "
            "half-open counter-clockwise arc (pred, self] and lookups wrap from end to index 0."
        ),
        "node_role": "load_bearing_basic",
        "expansion_status": "unexpanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L3",
        "difficulty": 0.50,
        "sources": [
            "DeCandia et al. (SOSP 2007) Amazon Dynamo §4.2 Partitioning Algorithm",
            "Karger et al. (STOC 1997) §4.2 Unit-Circle Construction",
        ],
        "mental_model_notes": (
            "Sorted token positions plus bisect_left(positions, key_pos) % len(positions) implement "
            "clockwise ring search in O(log K) time; keys past the last token wrap to positions[0]."
        ),
    },
    # --- Zone 1: Core Nodes ---
    {
        "node_id": "hash_ring_key_placement",
        "title": "Consistent Hash Ring: Co-Locating Nodes & Keys for O(log K) Routing",
        "summary": (
            "Both servers and keys hash into the same circular space [0, M-1]; each key routes "
            "to the first server clockwise via binary search over sorted ring positions."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L3",
        "difficulty": 0.62,
        "sources": [
            "Karger et al. (STOC 1997) Theorem 4.1",
            "DeCandia et al. (SOSP 2007) Dynamo §4.2",
        ],
        "mental_model_notes": (
            "Decoupling key positions from server count N lets servers join or leave the ring "
            "without changing h(key). Routing cost is one hash plus O(log K) bisect."
        ),
    },
    {
        "node_id": "node_join_leave_minimal_movement",
        "title": "Monotonicity: Minimal Key Movement on Node Join & Leave",
        "summary": (
            "Inserting or removing a server only splits or merges its immediate clockwise arc "
            "(~1/(N+1) keys moved); zero keys ever move between unaffected existing servers."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.72,
        "sources": [
            "Karger et al. (STOC 1997) §4.1 Monotonicity & Smoothness",
            "DeCandia et al. (SOSP 2007) Dynamo §4.2 & §4.9 Adding/Removing Storage Nodes",
        ],
        "mental_model_notes": (
            "Inserting X between P and S splits (P, S] into (P, X] and (X, S]: only (P, X] "
            "migrates from S to X. Removing X merges (P, X] straight into S."
        ),
    },
    {
        "node_id": "virtual_nodes_load_balance_and_heterogeneity",
        "title": "Virtual Nodes (Tokens): Variance Reduction, Failover Spread & Heterogeneity",
        "summary": (
            "Mapping each physical host to V ring tokens cuts arc-share skew by ~1/sqrt(V), "
            "disperses failure/join transfer across many peers, and weights heterogeneous hardware."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.80,
        "sources": [
            "Karger et al. (STOC 1997) §4.2 O(log N) points per bucket -> O(1/N) balance",
            "DeCandia et al. (SOSP 2007) Dynamo §4.2 Virtual Nodes (tokens)",
            "Lamping & Veach (2014) Fig. 2 (1/10/100/1000 points std error); Tom White (2007)",
        ],
        "mental_model_notes": (
            "False-friend warning: virtual nodes equalize hash-ring load and allow capacity-weighted "
            "token counts, at O(NV) metadata cost—they provide ZERO replication or fault durability!"
        ),
    },
    {
        "node_id": "replication_preference_list_distinct_physical",
        "title": "Replication Preference Lists & Skipping Duplicate Physical Hosts",
        "summary": (
            "To store R fault-tolerant replicas on a vnode ring, walk clockwise and select the "
            "first R distinct physical hosts, skipping consecutive tokens owned by already-chosen hosts."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.86,
        "sources": [
            "DeCandia et al. (SOSP 2007) Amazon Dynamo §4.3 Replication & Preference List",
        ],
        "mental_model_notes": (
            "Consecutive vnode tokens frequently belong to the same physical machine. Taking the "
            "next R ring tokens without physical-host deduplication silently collapses durability."
        ),
    },
    {
        "node_id": "consistent_vs_rendezvous_and_range_partitioning",
        "title": "Trade-Off Analysis: Ring+Vnodes vs Rendezvous (HRW), Jump Hash & Range Partitioning",
        "summary": (
            "Compare hash rings against Rendezvous (HRW) O(N) stateless argmax, Jump Hash O(1)-memory "
            "sequential buckets, and Key-Range Partitioning (range scans vs monotonic write hotspots)."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.90,
        "sources": [
            "Thaler & Ravishankar (1996/1998) Rendezvous / Highest Random Weight (HRW) Hashing",
            "Lamping & Veach (2014) A Fast, Minimal Memory, Consistent Hash Algorithm (Jump Hash)",
            "Kleppmann (2017) DDIA Ch. 6: Key-Range vs Hash Partitioning & Fixed Partitions",
        ],
        "mental_model_notes": (
            "Every scheme hits the ~1/N relocation floor; they diverge on lookup cost O(log NV) vs O(N), "
            "metadata O(NV) vs O(1), arbitrary node removal (Jump cannot remove mid-buckets), and range scans."
        ),
    },
    # --- Zone 3: Horizon Stubs (Out of Mastery Scope) ---
    {
        "node_id": "bounded_loads_consistent_hashing",
        "title": "Consistent Hashing with Bounded Loads (Hot-Key Concurrency Cap)",
        "summary": (
            "Mirrokni, Thorup & Zadimoghaddam (SODA 2018; HAProxy/Vimeo): caps each server at "
            "ceil(c * m / n) by forwarding clockwise past full nodes to tame Zipfian hot keys."
        ),
        "node_role": "horizon",
        "expansion_status": "unexpanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 1.15,
        "sources": [
            "Mirrokni, Thorup & Zadimoghaddam (2016 / SODA 2018) Consistent Hashing with Bounded Loads",
            "Rodland (Vimeo / HAProxy 1.7) hash-balance-factor c=1.25",
        ],
        "mental_model_notes": (
            "Horizon contrast: vnodes balance static key-space width, whereas bounded loads cap "
            "live request concurrency when a single celebrity key attracts disproportionate traffic."
        ),
    },
    {
        "node_id": "gossip_ring_membership",
        "title": "Gossip-Based Decentralized Ring Membership & Split-View Convergence",
        "summary": (
            "Decentralized gossip (Dynamo §4.8, SWIM) disseminates token additions/departures "
            "without a central coordinator, trading transient split views for high availability."
        ),
        "node_role": "horizon",
        "expansion_status": "unexpanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 1.20,
        "sources": [
            "DeCandia et al. (SOSP 2007) Dynamo §4.8 Membership and Failure Detection",
            "Karger et al. (STOC 1997) §4.1 Spread & Load under inconsistent client views",
        ],
        "mental_model_notes": "Horizon boundary covered by AX2; gossip convergence proofs are out of scope.",
    },
]

EDGES: list[dict[str, Any]] = [
    # --- PREREQUISITE DAG (src = prereq -> dst = dependent) ---
    {
        "src_node_id": "hash_mapping_and_modulo_basics",
        "dst_node_id": "modulo_rehash_storm",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Must understand h(k) % N bucket projection before analyzing why changing N relocates ~N/(N+1) keys.",
    },
    {
        "src_node_id": "hash_mapping_and_modulo_basics",
        "dst_node_id": "circular_ring_clockwise_walk",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Fixed hash integer range [0, M-1] wraps end-to-start to form the circular ring.",
    },
    {
        "src_node_id": "modulo_rehash_storm",
        "dst_node_id": "hash_ring_key_placement",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Rehash storm motivates decoupling key hash positions from server count N.",
    },
    {
        "src_node_id": "circular_ring_clockwise_walk",
        "dst_node_id": "hash_ring_key_placement",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Ring placement uses clockwise bisect_left + wrap-around to assign keys to nodes.",
    },
    {
        "src_node_id": "hash_ring_key_placement",
        "dst_node_id": "node_join_leave_minimal_movement",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Arc ownership (pred, self] determines the exact key slice moved on join/leave.",
    },
    {
        "src_node_id": "node_join_leave_minimal_movement",
        "dst_node_id": "virtual_nodes_load_balance_and_heterogeneity",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Single-token arc skew and single-neighbor failover directly motivate virtual nodes.",
    },
    {
        "src_node_id": "virtual_nodes_load_balance_and_heterogeneity",
        "dst_node_id": "replication_preference_list_distinct_physical",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Multiple tokens per physical host create duplicate-host collisions during clockwise replica selection.",
    },
    {
        "src_node_id": "virtual_nodes_load_balance_and_heterogeneity",
        "dst_node_id": "consistent_vs_rendezvous_and_range_partitioning",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "O(NV) ring metadata and O(log NV) lookup form the comparison baseline against HRW/Jump/Range.",
    },
    {
        "src_node_id": "replication_preference_list_distinct_physical",
        "dst_node_id": "consistent_vs_rendezvous_and_range_partitioning",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Contrasts ring vnode-skipping replica selection against HRW top-R distinct ranking.",
    },
    # --- ENCOMPASSING DAG (src = advanced -> dst = encompassed, 0.30..0.85) ---
    {
        "src_node_id": "modulo_rehash_storm",
        "dst_node_id": "hash_mapping_and_modulo_basics",
        "edge_type": "ENCOMPASSING",
        "weight": 0.70,
        "axis_or_note": "Computing resize movement directly exercises h(k) % N projection.",
    },
    {
        "src_node_id": "circular_ring_clockwise_walk",
        "dst_node_id": "hash_mapping_and_modulo_basics",
        "edge_type": "ENCOMPASSING",
        "weight": 0.60,
        "axis_or_note": "Ring wrap-around uses modulo indexing over the sorted ring.",
    },
    {
        "src_node_id": "hash_ring_key_placement",
        "dst_node_id": "circular_ring_clockwise_walk",
        "edge_type": "ENCOMPASSING",
        "weight": 0.80,
        "axis_or_note": "Every key placement executes a clockwise ring bisect walk.",
    },
    {
        "src_node_id": "hash_ring_key_placement",
        "dst_node_id": "modulo_rehash_storm",
        "edge_type": "ENCOMPASSING",
        "weight": 0.40,
        "axis_or_note": "Routing contrast reinforces why ring placement avoids mod-N dependence.",
    },
    {
        "src_node_id": "node_join_leave_minimal_movement",
        "dst_node_id": "hash_ring_key_placement",
        "edge_type": "ENCOMPASSING",
        "weight": 0.78,
        "axis_or_note": "Tracing join/leave splits exercises full ring ownership intervals.",
    },
    {
        "src_node_id": "node_join_leave_minimal_movement",
        "dst_node_id": "modulo_rehash_storm",
        "edge_type": "ENCOMPASSING",
        "weight": 0.55,
        "axis_or_note": "Monotonicity comparisons directly contrast 1/(N+1) vs N/(N+1) movement.",
    },
    {
        "src_node_id": "virtual_nodes_load_balance_and_heterogeneity",
        "dst_node_id": "node_join_leave_minimal_movement",
        "edge_type": "ENCOMPASSING",
        "weight": 0.72,
        "axis_or_note": "Each vnode join/leave applies the arc-split rule across V token intervals.",
    },
    {
        "src_node_id": "virtual_nodes_load_balance_and_heterogeneity",
        "dst_node_id": "hash_ring_key_placement",
        "edge_type": "ENCOMPASSING",
        "weight": 0.50,
        "axis_or_note": "Vnode rings reuse identical bisect lookup over N*V tokens.",
    },
    {
        "src_node_id": "replication_preference_list_distinct_physical",
        "dst_node_id": "virtual_nodes_load_balance_and_heterogeneity",
        "edge_type": "ENCOMPASSING",
        "weight": 0.75,
        "axis_or_note": "Preference-list construction traverses a multi-vnode ring and distinguishes tokens from hosts.",
    },
    {
        "src_node_id": "replication_preference_list_distinct_physical",
        "dst_node_id": "circular_ring_clockwise_walk",
        "edge_type": "ENCOMPASSING",
        "weight": 0.55,
        "axis_or_note": "Walking clockwise past the end of the ring exercises wrap-around indexing.",
    },
    {
        "src_node_id": "consistent_vs_rendezvous_and_range_partitioning",
        "dst_node_id": "virtual_nodes_load_balance_and_heterogeneity",
        "edge_type": "ENCOMPASSING",
        "weight": 0.60,
        "axis_or_note": "Contrasts ring+vnodes O(NV) state and O(log NV) search against HRW and Jump Hash.",
    },
    {
        "src_node_id": "consistent_vs_rendezvous_and_range_partitioning",
        "dst_node_id": "node_join_leave_minimal_movement",
        "edge_type": "ENCOMPASSING",
        "weight": 0.50,
        "axis_or_note": "Evaluates arbitrary-node removal monotonicity across ring, HRW, and Jump Hash.",
    },
    {
        "src_node_id": "consistent_vs_rendezvous_and_range_partitioning",
        "dst_node_id": "modulo_rehash_storm",
        "edge_type": "ENCOMPASSING",
        "weight": 0.35,
        "axis_or_note": "Anchors why all consistent schemes avoid the ~N/(N+1) mod-N storm.",
    },
    # --- CONTRASTS_WITH (False Friends & Competing Designs) ---
    {
        "src_node_id": "modulo_rehash_storm",
        "dst_node_id": "hash_ring_key_placement",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": (
            "Resize key movement: modulo hashing h(k) % N remaps ~N/(N+1) keys globally on resize, "
            "whereas a consistent hash ring remaps only ~1/(N+1) keys on adjacent arcs."
        ),
    },
    {
        "src_node_id": "virtual_nodes_load_balance_and_heterogeneity",
        "dst_node_id": "replication_preference_list_distinct_physical",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": (
            "False-friend separation: Virtual nodes multiply ring tokens on ONE physical host for "
            "load balance & capacity weighting (zero durability); Replication copies data across R "
            "distinct physical hosts for fault tolerance."
        ),
    },
    {
        "src_node_id": "hash_ring_key_placement",
        "dst_node_id": "consistent_vs_rendezvous_and_range_partitioning",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": (
            "Lookup vs metadata vs ordering: Ring+vnodes O(log NV) lookup & O(NV) metadata vs "
            "Rendezvous/HRW O(N) hashes & stateless node list vs Key-Range preserving sorted range scans."
        ),
    },
    {
        "src_node_id": "node_join_leave_minimal_movement",
        "dst_node_id": "consistent_vs_rendezvous_and_range_partitioning",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": (
            "Arbitrary failure removal: Consistent Hash Rings and Rendezvous (HRW) remove any failed "
            "node cleanly, whereas Jump Consistent Hash can only shrink from the highest bucket N-1."
        ),
    },
    {
        "src_node_id": "virtual_nodes_load_balance_and_heterogeneity",
        "dst_node_id": "bounded_loads_consistent_hashing",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": (
            "Key-space uniformity vs hot-key traffic caps: Vnodes equalize static ring arc widths, "
            "while Bounded Loads caps live concurrency ceil(c*m/n) for Zipfian hot keys."
        ),
    },
    {
        "src_node_id": "replication_preference_list_distinct_physical",
        "dst_node_id": "gossip_ring_membership",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": (
            "Replica placement vs view dissemination: Preference lists select R distinct hosts from "
            "the current ring view, whereas gossip propagates view updates asynchronously."
        ),
    },
]

# =============================================================================
# Knowledge Points & Bloom L1-L4 Questions
# =============================================================================

KPS_AND_QUESTIONS: list[dict[str, Any]] = [
    # -------------------------------------------------------------------------
    # NODE 1: hash_mapping_and_modulo_basics (Bedrock L1-L2)
    # -------------------------------------------------------------------------
    {
        "kp_id": "kp_hash_mod_1",
        "node_id": "hash_mapping_and_modulo_basics",
        "kp_index": 1,
        "title": "Deterministic Hash-to-Bucket Projection",
        "bloom_level": "L1",
        "micro_read": (
            "To route keys without a central directory, every client hashes a key string to a "
            "deterministic integer h(k) in [0, 2^32 - 1] and projects it onto N servers with "
            "bucket = h(k) % N. The hash MUST be deterministic across processes and restarts "
            "(unlike Python's randomized built-in hash() or Java's Object.hashCode())."
        ),
        "worked_example": {
            "scenario": "Route key 'user:42' with h('user:42') = 107 across N = 4 servers.",
            "subgoals": [
                {"label": "Subgoal 1: Read deterministic integer hash", "trace": "h('user:42') = 107"},
                {"label": "Subgoal 2: Project into 0..N-1 via modulo", "trace": "107 % 4 = 3 (since 4 * 26 = 104, remainder 3)"},
            ],
            "code_lang": "python",
            "code_snippet": "h_key = 107\nN = 4\nbucket = h_key % N  # 3",
            "final_result": "bucket = 3",
        },
        "key_prerequisites": [],
        "scaffolding_level": "full_worked",
        "questions": [
            {
                "question_id": "q_hash_mod_intro",
                "bloom_level": "L1",
                "question_kind": "intro_probe",
                "prompt": (
                    "Why can a distributed cache NOT use Python's default built-in hash(key) "
                    "across two separate web servers to route keys via hash(key) % N?"
                ),
                "expected_answer": (
                    "Python randomizes its per-process hash seed on startup, so two separate "
                    "processes compute different integers for the same key and route it to different servers."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Identifies per-process hash randomization / non-determinism across processes",
                        "Connects non-determinism to routing the same key to different servers (cache misses)",
                    ],
                    "parrot_traps": ["Says 'hashing improves scalability and uniformity' without naming cross-process determinism"],
                    "localized_gap_signals": ["Mentions collisions instead of cross-process seed differences"],
                    "slip_tolerance": "Accept equivalent wording for per-process salt/seed randomization.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["different", "random", "non-deterministic", "seed"],
                        ["process", "server", "route", "servers"],
                    ],
                    "buzzword_traps": ["consistent hashing", "virtual nodes", "scalability", "uniform distribution"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_hash_mod_trace",
                "bloom_level": "L2",
                "question_kind": "trace",
                "prompt": (
                    "Given deterministic hash h('cart:19') = 118 and N = 5 servers numbered 0..4, "
                    "which exact server index stores 'cart:19', and what is the quotient/remainder check?"
                ),
                "code_snippet": "h_key = 118\nserver_idx = h_key % 5",
                "code_lang": "python",
                "expected_answer": "server 3 (since 5 * 23 = 115 and 118 - 115 = 3, so 118 % 5 = 3)",
                "rubric": {
                    "must_demonstrate": ["Computes 118 % 5 = 3", "Verifies 5 * 23 + 3 = 118"],
                    "parrot_traps": ["Repeats 107 % 4 = 3 from the worked example without using 118 or 5"],
                    "localized_gap_signals": ["Computes integer division 23 instead of remainder 3"],
                    "slip_tolerance": "None on single-step remainder.",
                },
                "verifier_spec": {
                    "required_any_groups": [["server 3", "= 3", "index 3", "3"], ["115", "23", "118 % 5"]],
                    "buzzword_traps": ["consistent hashing", "hash ring", "load balancing", "scalability"],
                    "forbidden_misconceptions": ["server 23"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_hash_mod_transfer",
                "bloom_level": "L2",
                "question_kind": "transfer",
                "prompt": (
                    "Transfer check: h('order:99') = 107. When N changes from 4 to 5, what are the "
                    "old bucket (107 % 4) and new bucket (107 % 5)?"
                ),
                "code_snippet": "old_b = 107 % 4\nnew_b = 107 % 5",
                "code_lang": "python",
                "expected_answer": "old bucket = 3 (107 % 4 = 3), new bucket = 2 (107 % 5 = 2)",
                "rubric": {
                    "must_demonstrate": ["Old bucket 3", "New bucket 2"],
                    "parrot_traps": ["Says 'it rehashes' without giving 3 and 2"],
                    "localized_gap_signals": ["Gets one remainder right and slips on the second"],
                    "slip_tolerance": "None.",
                },
                "verifier_spec": {
                    "required_any_groups": [["3"], ["2"]],
                    "buzzword_traps": ["consistent hashing", "virtual nodes", "scalability"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # -------------------------------------------------------------------------
    # NODE 2: modulo_rehash_storm (Expandable Basic L2-L3)
    # -------------------------------------------------------------------------
    {
        "kp_id": "kp_mod_storm_1",
        "node_id": "modulo_rehash_storm",
        "kp_index": 1,
        "title": "Counting Relocated Keys When N Grows to N+1",
        "bloom_level": "L2",
        "micro_read": (
            "Under bucket = h(k) % N, changing the server count N changes the divisor for every "
            "key. For Kleppmann's example h(k) = 123456: mod 10 -> node 6, mod 11 -> node 3, "
            "mod 12 -> node 0. Only keys with h(k) < N (plus rare LCM coincidences) stay put; "
            "roughly N/(N+1) of all keys relocate."
        ),
        "worked_example": {
            "scenario": "Trace 12 keys with h(k) in 0..11 when scaling from N = 3 to N = 4.",
            "subgoals": [
                {"label": "Subgoal 1: Identify keys where h % 3 == h % 4", "trace": "Only h in {0, 1, 2} keep the same bucket (0->0, 1->1, 2->2)."},
                {"label": "Subgoal 2: Count moved keys", "trace": "h in {3..11} all change bucket -> 9 of 12 keys (75%) move!"},
            ],
            "code_lang": "python",
            "code_snippet": "moved = sum(1 for h in range(12) if (h % 3) != (h % 4))\n# moved == 9 (75.0%)",
            "final_result": "9 of 12 keys (75%) move, versus ideal 1/4 = 25% (3 keys).",
        },
        "key_prerequisites": ["hash_mapping_and_modulo_basics"],
        "scaffolding_level": "full_worked",
        "questions": [
            {
                "question_id": "q_mod_storm_trace",
                "bloom_level": "L2",
                "question_kind": "trace",
                "prompt": (
                    "Trace Kleppmann's key h(k) = 123456 as a modulo-hashed cluster scales from "
                    "N = 10 to N = 11 to N = 12. Give all three assigned server indices."
                ),
                "code_snippet": "for n in (10, 11, 12):\n    print(n, 123456 % n)",
                "code_lang": "python",
                "expected_answer": "N=10 -> node 6, N=11 -> node 3, N=12 -> node 0 (moves on every single resize)",
                "rubric": {
                    "must_demonstrate": ["123456 % 10 = 6", "123456 % 11 = 3", "123456 % 12 = 0"],
                    "parrot_traps": ["Says 'modulo hashing causes a rehash storm' without computing 6, 3, 0"],
                    "localized_gap_signals": ["Computes % 10 correctly but errs on % 11 or % 12"],
                    "slip_tolerance": "Allow minor arithmetic slip on % 11 if 11*11223=123453 is checked.",
                },
                "verifier_spec": {
                    "required_any_groups": [["6"], ["3"], ["0"]],
                    "buzzword_traps": ["rehash storm", "consistent hashing", "cache miss storm", "virtual nodes"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_mod_storm_perturb",
                "bloom_level": "L3",
                "question_kind": "perturbation",
                "prompt": (
                    "Anti-echo perturbation: A cache cluster scales from N = 9 to N = 10 servers "
                    "across 10,000 uniformly hashed keys. Compare (a) the approximate number of keys "
                    "relocated by h(k) % N versus (b) the theoretical minimum needed for balance, "
                    "and state why a 90% cache-miss storm occurs."
                ),
                "expected_answer": (
                    "Modulo hashing relocates ~9/10 = 90% (~9,000 keys) because almost every remainder "
                    "changes mod 9 vs mod 10, whereas the ideal minimum is only 1/10 = 10% (~1,000 keys) "
                    "moved into the new 10th server."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Modulo hashing moves ~90% (~9,000 keys / 9/10)",
                        "Ideal minimum moves 10% (~1,000 keys / 1/10) to the new server",
                    ],
                    "parrot_traps": ["Repeats 75% (9/12) from the N=3->4 worked example instead of 90% / 10%"],
                    "localized_gap_signals": ["Confuses 1/9 vs 1/10 or omits the ideal minimum"],
                    "slip_tolerance": "Accept 9/10 or 90% or 9,000 and 1/10 or 10% or 1,000.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["90%", "9/10", "9,000", "9000"],
                        ["10%", "1/10", "1,000", "1000"],
                    ],
                    "buzzword_traps": ["rehash storm", "consistent hashing", "scalability", "virtual nodes"],
                    "forbidden_misconceptions": ["75%"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_mod_storm_transfer",
                "bloom_level": "L3",
                "question_kind": "transfer",
                "prompt": (
                    "Transfer check: For keys with h(k) in 0..19 (20 keys), how many keys STAY on "
                    "the exact same bucket when scaling from N = 4 to N = 5 under h(k) % N, and how many MOVE?"
                ),
                "code_snippet": "stay = [h for h in range(20) if h % 4 == h % 5]",
                "code_lang": "python",
                "expected_answer": "4 keys stay (h = 0, 1, 2, 3), and 16 keys (80%) move.",
                "rubric": {
                    "must_demonstrate": ["Exactly 4 keys stay (0,1,2,3)", "16 keys (80%) move"],
                    "parrot_traps": ["Claims 0 keys stay or repeats 9/12"],
                    "localized_gap_signals": ["Forgets h=0 stays"],
                    "slip_tolerance": "None.",
                },
                "verifier_spec": {
                    "required_any_groups": [["4 keys stay", "4 stay", "0, 1, 2, 3"], ["16", "80%"]],
                    "buzzword_traps": ["rehash storm", "consistent hashing", "scalability"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # -------------------------------------------------------------------------
    # NODE 3: circular_ring_clockwise_walk (Expandable Basic L2-L3)
    # -------------------------------------------------------------------------
    {
        "kp_id": "kp_ring_walk_1",
        "node_id": "circular_ring_clockwise_walk",
        "kp_index": 1,
        "title": "Half-Open Arcs (pred, self] & Clockwise Wrap-Around Bisect",
        "bloom_level": "L2",
        "micro_read": (
            "Imagine the integer range [0, M-1] bent into a clock face where M-1 wraps back to 0. "
            "Place sorted token positions on the circle. Walking clockwise from key position p finds "
            "the first token >= p via idx = bisect_left(positions, p). If p exceeds the largest "
            "token, idx == len(positions), so idx % len(positions) wraps cleanly to positions[0]."
        ),
        "worked_example": {
            "scenario": "Ring M = 100 (0..99) with tokens [(15, 'A'), (45, 'B'), (80, 'C')].",
            "subgoals": [
                {"label": "Subgoal 1: Compute arc widths", "trace": "B owns (15, 45]=30; C owns (45, 80]=35; A owns (80, 99] U [0, 15]=19+16=35. Sum=100."},
                {"label": "Subgoal 2: Lookup pos = 81", "trace": "bisect_left([15, 45, 80], 81) == 3; 3 % 3 == 0 -> wraps to (15, 'A')."},
            ],
            "code_lang": "python",
            "code_snippet": (
                "from bisect import bisect_left\n"
                "ring = [(15, 'A'), (45, 'B'), (80, 'C')]\n"
                "positions = [p for p, _ in ring]\n"
                "def owner(pos):\n"
                "    idx = bisect_left(positions, pos) % len(ring)\n"
                "    return ring[idx][1]\n"
                "assert owner(45) == 'B' and owner(81) == 'A'"
            ),
            "final_result": "owner(45)='B', owner(81)='A' (wrap-around).",
        },
        "key_prerequisites": ["hash_mapping_and_modulo_basics"],
        "scaffolding_level": "full_worked",
        "questions": [
            {
                "question_id": "q_ring_walk_trace",
                "bloom_level": "L2",
                "question_kind": "trace",
                "prompt": (
                    "On ring M = 100 with sorted tokens [(15, 'A'), (45, 'B'), (80, 'C')], trace "
                    "bisect_left(positions, pos) % len(ring) for pos = 99 and pos = 15. Name the "
                    "returned index before modulo, after modulo, and the owning node for each."
                ),
                "code_snippet": "positions = [15, 45, 80]\n# Trace pos = 99 and pos = 15",
                "code_lang": "python",
                "expected_answer": (
                    "pos=99: bisect_left=3, 3%3=0 -> wraps to node A (at 15). "
                    "pos=15: bisect_left=0, 0%3=0 -> lands directly on node A (at 15)."
                ),
                "rubric": {
                    "must_demonstrate": ["pos=99 gives idx 3 -> wraps via %3 to 0 -> node A", "pos=15 gives idx 0 -> node A"],
                    "parrot_traps": ["Says 'it walks clockwise on the ring' without giving index 3 -> 0 and node A"],
                    "localized_gap_signals": ["Assigns pos=99 to C (counter-clockwise) or triggers IndexError"],
                    "slip_tolerance": "Accept bisect_right only if explicitly noted that pos=15 would then map to B.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["3", "wraps", "wrap"],
                        ["node a", "'a'", "to a", "on a"],
                        ["0"],
                    ],
                    "buzzword_traps": ["consistent hashing", "virtual nodes", "clockwise ring", "load balancing"],
                    "forbidden_misconceptions": ["node c", "indexerror"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_ring_walk_perturb",
                "bloom_level": "L3",
                "question_kind": "perturbation",
                "prompt": (
                    "Anti-echo perturbation: What exact bug occurs in Python if a developer writes "
                    "`ring[bisect_left(positions, pos)][1]` WITHOUT `% len(ring)`, and for which "
                    "exact key positions on `ring = [(15, 'A'), (45, 'B'), (80, 'C')]` (M=100) does it crash?"
                ),
                "code_snippet": "# Buggy lookup:\ndef buggy_owner(pos):\n    return ring[bisect_left(positions, pos)][1]",
                "code_lang": "python",
                "expected_answer": (
                    "Raises IndexError (list index out of range, idx=3) for every key position "
                    "strictly greater than 80, i.e. pos in [81, 99], because wrap-around to index 0 is missing."
                ),
                "rubric": {
                    "must_demonstrate": ["Identifies IndexError / out of range at idx=3", "Specifies exact failing range 81..99 (> 80)"],
                    "parrot_traps": ["Says 'it causes load imbalance' instead of IndexError on 81..99"],
                    "localized_gap_signals": ["Says >= 80 (forgetting pos=80 returns idx=2 which is valid)"],
                    "slip_tolerance": "Accept '> 80' or '81..99' or '81 to 99'.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["indexerror", "out of range", "out of bounds"],
                        ["81", "> 80", "greater than 80", "81..99"],
                    ],
                    "buzzword_traps": ["load imbalance", "virtual nodes", "consistent hashing", "scalability"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_ring_walk_transfer",
                "bloom_level": "L3",
                "question_kind": "transfer",
                "prompt": (
                    "Transfer check: On a ring of size M = 360 (0..359) with tokens "
                    "[(30, 'S1'), (150, 'S2'), (290, 'S3')], which server owns pos = 310, and how "
                    "many total integer positions are in S1's wrap-around arc?"
                ),
                "expected_answer": "S1 owns pos = 310 (wraps past 290 to 30); S1's arc (290, 359] U [0, 30] has 69 + 31 = 100 positions.",
                "rubric": {
                    "must_demonstrate": ["Owner of 310 is S1", "S1 arc width is 100 positions (69 + 31 or 360 - 290 + 30)"],
                    "parrot_traps": ["Repeats 35 positions from M=100 example"],
                    "localized_gap_signals": ["Off-by-one 99 or 101 on wrap-around count"],
                    "slip_tolerance": "None on 100 since (360 - 290) + 30 = 100.",
                },
                "verifier_spec": {
                    "required_any_groups": [["s1"], ["100"]],
                    "buzzword_traps": ["consistent hashing", "virtual nodes", "hash ring"],
                    "forbidden_misconceptions": ["s3"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # -------------------------------------------------------------------------
    # NODE 4: hash_ring_key_placement (Core L1-L3)
    # -------------------------------------------------------------------------
    {
        "kp_id": "kp_placement_1",
        "node_id": "hash_ring_key_placement",
        "kp_index": 1,
        "title": "Co-Locating Servers and Keys on a Shared Hash Ring",
        "bloom_level": "L2",
        "micro_read": (
            "Consistent hashing maps BOTH servers (`h(server_id)`) and data keys (`h(key)`) onto "
            "the same fixed ring `[0, M-1]`. Unlike `h(key) % N`, the key's ring position never "
            "depends on the server count `N`. To locate a key, compute `h(key)` once and binary-"
            "search the sorted server ring in `O(log K)` time (where `K` is the number of ring tokens)."
        ),
        "worked_example": {
            "scenario": "Ring M = 1000 with [(120, 'NodeA'), (410, 'NodeB'), (760, 'NodeC')].",
            "subgoals": [
                {"label": "Subgoal 1: Hash key to ring coordinate", "trace": "h('session:1') = 415; h('session:2') = 820"},
                {"label": "Subgoal 2: Binary search clockwise with wrap", "trace": "415 -> bisect_left=2 -> NodeC (760); 820 -> bisect_left=3 -> 3%3=0 -> NodeA (120)"},
            ],
            "code_lang": "python",
            "code_snippet": (
                "from bisect import bisect_left\n"
                "ring = [(120, 'NodeA'), (410, 'NodeB'), (760, 'NodeC')]\n"
                "pos = [p for p, _ in ring]\n"
                "route = lambda hk: ring[bisect_left(pos, hk) % len(ring)][1]\n"
                "assert route(415) == 'NodeC' and route(820) == 'NodeA'"
            ),
            "final_result": "415 -> NodeC, 820 -> NodeA; O(log K) lookup.",
        },
        "key_prerequisites": ["modulo_rehash_storm", "circular_ring_clockwise_walk"],
        "scaffolding_level": "faded_steps",
        "questions": [
            {
                "question_id": "q_placement_intro",
                "bloom_level": "L2",
                "question_kind": "trace",
                "prompt": (
                    "Given ring M = 1000 with sorted servers [(120, 'NodeA'), (410, 'NodeB'), (760, 'NodeC')], "
                    "route three keys with hashes h(k1)=120, h(k2)=759, and h(k3)=761, and state the "
                    "lookup time complexity for K tokens on the ring."
                ),
                "code_snippet": "ring = [(120, 'NodeA'), (410, 'NodeB'), (760, 'NodeC')]\n# Route 120, 759, 761",
                "code_lang": "python",
                "expected_answer": (
                    "h=120 -> NodeA, h=759 -> NodeC, h=761 -> NodeA (wraps around to 120). "
                    "Lookup complexity is O(log K) via binary search."
                ),
                "rubric": {
                    "must_demonstrate": ["120 -> NodeA", "759 -> NodeC", "761 -> NodeA (wrap)", "O(log K) lookup"],
                    "parrot_traps": ["Says 'consistent hashing routes keys on a ring in logarithmic time' without routing 120, 759, 761"],
                    "localized_gap_signals": ["Routes 761 to NodeC instead of wrapping to NodeA"],
                    "slip_tolerance": "Accept O(log N) if K=N is stated.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["nodea"],
                        ["nodec"],
                        ["wrap", "761 -> nodea", "761 to nodea"],
                        ["o(log", "log k", "log n", "binary search"],
                    ],
                    "buzzword_traps": ["consistent hashing", "virtual nodes", "scalability", "minimal movement"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_placement_perturb",
                "bloom_level": "L3",
                "question_kind": "perturbation",
                "prompt": (
                    "Anti-echo perturbation: Why does `h(key)` itself NOT change when a 4th server "
                    "joins the ring (unlike `h(key) % N`), and if a ring holds 500 physical servers "
                    "with 200 virtual nodes each (K = 100,000 tokens), approximately how many binary-"
                    "search comparisons does one lookup take?"
                ),
                "expected_answer": (
                    "h(key) maps onto the fixed ring [0, M-1] independent of server count N, so server "
                    "joins only insert token points rather than changing key coordinates. With K=100,000 "
                    "tokens, binary search takes ~ceil(log2(100,000)) = 17 comparisons (O(log(NV)))."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Key hash coordinate is independent of N (fixed ring size M)",
                        "Computes log2(100,000) ~ 17 comparisons (O(log(NV)))",
                    ],
                    "parrot_traps": ["Says 'consistent hashing is O(log N) and avoids rehashing' without ~17 comparisons or fixed ring M"],
                    "localized_gap_signals": ["Computes log2(500)=9 forgetting the 200 vnodes per server"],
                    "slip_tolerance": "Accept 16 or 17 comparisons.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["fixed", "independent of", "does not depend on n"],
                        ["17", "16.6", "log2(100,000)", "log2(100000)"],
                    ],
                    "buzzword_traps": ["consistent hashing", "rehash storm", "load balancing", "virtual nodes"],
                    "forbidden_misconceptions": ["o(1) without", "100,000 comparisons"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_placement_transfer",
                "bloom_level": "L3",
                "question_kind": "transfer",
                "prompt": (
                    "Transfer check: On ring M = 1000 with [(200, 'X'), (550, 'Y'), (900, 'Z')], "
                    "what is the exact ownership interval of X and which node owns h(k) = 905?"
                ),
                "expected_answer": "X owns (900, 999] U [0, 200] (300 positions), and h(k) = 905 wraps clockwise to X.",
                "rubric": {
                    "must_demonstrate": ["X owns (900, 200] wrap-around interval (300 positions)", "905 maps to X"],
                    "parrot_traps": ["Assigns 905 to Z or repeats NodeA/120 from worked example"],
                    "localized_gap_signals": ["Computes X's arc as [0, 200] forgetting (900, 999]"],
                    "slip_tolerance": "None.",
                },
                "verifier_spec": {
                    "required_any_groups": [["900", "300"], ["to x", "node x", "owns", "x"]],
                    "buzzword_traps": ["consistent hashing", "virtual nodes", "scalability"],
                    "forbidden_misconceptions": ["maps to z", "owns 905 is z"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # -------------------------------------------------------------------------
    # NODE 5: node_join_leave_minimal_movement (Core L2-L4)
    # -------------------------------------------------------------------------
    {
        "kp_id": "kp_join_leave_1",
        "node_id": "node_join_leave_minimal_movement",
        "kp_index": 1,
        "title": "Exact Arc Split on Join & Arc Merge on Leave",
        "bloom_level": "L3",
        "micro_read": (
            "Karger et al. (1997) call consistent hashing's core guarantee Monotonicity: when a "
            "new server X joins between predecessor P and clockwise successor S, X splits (P, S] "
            "into (P, X] and (X, S]. ONLY keys in (P, X] migrate from S to X; zero keys move "
            "between any other servers. When X leaves, ONLY (P, X] transfers clockwise to S."
        ),
        "worked_example": {
            "scenario": "Ring M = 1000: [(100, 'A'), (400, 'B'), (750, 'C')]. Insert NodeD at 550.",
            "subgoals": [
                {"label": "Subgoal 1: Locate enclosing arc", "trace": "550 falls inside NodeC's arc (400, 750]."},
                {"label": "Subgoal 2: Split arc & identify moved keys", "trace": "NodeD takes (400, 550] from NodeC; NodeC keeps (550, 750]. NodeA and NodeB move 0 keys."},
                {"label": "Subgoal 3: Check sample keys [120, 450, 620, 880]", "trace": "Only 450 moves (NodeC -> NodeD); 120 stays B, 620 stays C, 880 stays A."},
            ],
            "code_lang": "python",
            "code_snippet": (
                "before = [(100, 'A'), (400, 'B'), (750, 'C')]\n"
                "after  = [(100, 'A'), (400, 'B'), (550, 'D'), (750, 'C')]\n"
                "# Keys [120, 450, 620, 880]: only 450 moves (C -> D)"
            ),
            "final_result": "Only (400, 550] moves from C to D (key 450).",
        },
        "key_prerequisites": ["hash_ring_key_placement"],
        "scaffolding_level": "guided_prompt",
        "questions": [
            {
                "question_id": "q_join_leave_trace",
                "bloom_level": "L3",
                "question_kind": "apply",
                "prompt": (
                    "Starting from ring M = 1000: [(100, 'A'), (400, 'B'), (550, 'D'), (750, 'C')], "
                    "suppose NodeB (at 400) crashes and is removed. (1) What exact hash range must be "
                    "reassigned, (2) which single node receives those keys, and (3) for keys "
                    "[90, 250, 410, 800], which exact key(s) change owner?"
                ),
                "code_snippet": "ring_before = [(100, 'A'), (400, 'B'), (550, 'D'), (750, 'C')]\n# Remove (400, 'B'); check keys [90, 250, 410, 800]",
                "code_lang": "python",
                "expected_answer": (
                    "(1) Range (100, 400] is reassigned, (2) strictly to clockwise successor NodeD (at 550), "
                    "(3) only key 250 moves (NodeB -> NodeD); 90 stays A, 410 stays D, 800 stays A."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Range (100, 400] moves",
                        "Receiver is NodeD (clockwise successor at 550, NOT NodeA)",
                        "Only key 250 changes owner",
                    ],
                    "parrot_traps": ["Says 'only adjacent neighbors are affected' without naming (100, 400], NodeD, and key 250"],
                    "localized_gap_signals": ["Sends B's keys counter-clockwise to NodeA"],
                    "slip_tolerance": "None on NodeD vs NodeA direction.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["(100, 400]", "100, 400", "101..400"],
                        ["noded", "node d", "to d"],
                        ["250"],
                    ],
                    "buzzword_traps": ["monotonicity", "minimal movement", "consistent hashing", "virtual nodes"],
                    "forbidden_misconceptions": ["to nodea", "to node a", "key 410 moves"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_join_leave_perturb",
                "bloom_level": "L3",
                "question_kind": "perturbation",
                "prompt": (
                    "Anti-echo perturbation: On ring M = 1000: [(100, 'A'), (400, 'B'), (750, 'C')], "
                    "insert NodeE at position 900 (in the wrap-around zone!). Which existing node "
                    "loses keys, what exact range moves to NodeE, and does key h = 50 move?"
                ),
                "expected_answer": (
                    "NodeA (at 100) loses keys in (750, 900] to NodeE. Key h = 50 stays on NodeA "
                    "because NodeA retains (900, 999] U [0, 100]."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "NodeA loses keys (NOT NodeC)",
                        "Moved range is (750, 900]",
                        "Key h=50 stays on NodeA",
                    ],
                    "parrot_traps": ["Says 'NodeC loses keys' because 900 is numerically closest to 750"],
                    "localized_gap_signals": ["Thinks h=50 moves to NodeE across 0"],
                    "slip_tolerance": "None.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["nodea", "node a"],
                        ["750, 900", "(750, 900]"],
                        ["50 stays", "stays on nodea", "stays on a", "does not move"],
                    ],
                    "buzzword_traps": ["monotonicity", "consistent hashing", "minimal movement", "wrap-around"],
                    "forbidden_misconceptions": ["nodec loses", "node c loses", "50 moves"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    {
        "kp_id": "kp_join_leave_2",
        "node_id": "node_join_leave_minimal_movement",
        "kp_index": 2,
        "title": "Analyzing Monotonicity vs Modulo Rehashing Under Scale-Out",
        "bloom_level": "L4",
        "micro_read": (
            "Formally (Karger et al. §4.1), a ranged hash is monotone if adding servers can only "
            "move a key from an old server to a newly added server—never from old server i to old "
            "server j. Under N -> N+1 scale-out, consistent hashing moves ~1/(N+1) keys strictly "
            "into the newcomer, whereas h(k) % N violates monotonicity and shuffles ~N/(N+1) keys."
        ),
        "worked_example": {
            "scenario": "Scale a 4-node cluster holding 100,000 keys to 5 nodes.",
            "subgoals": [
                {"label": "Subgoal 1: Consistent hashing migration", "trace": "~1/5 = 20% (~20,000 keys) move strictly from old nodes to new node #5; 0 old-to-old transfers."},
                {"label": "Subgoal 2: Modulo hashing h(k) % N migration", "trace": "~4/5 = 80% (~80,000 keys) move, including ~60,000 old-to-old transfers that violate monotonicity."},
            ],
            "final_result": "Consistent hashing: 20k moves (0 old->old); Modulo: 80k moves (massive old->old shuffle).",
        },
        "key_prerequisites": ["modulo_rehash_storm", "hash_ring_key_placement"],
        "scaffolding_level": "independent",
        "questions": [
            {
                "question_id": "q_join_leave_l4_analyze",
                "bloom_level": "L4",
                "question_kind": "analyze",
                "prompt": (
                    "A 4-node in-memory cache holding 200,000 keys scales out to 5 nodes. Compare "
                    "modulo hashing `h(k) % N` against a consistent hash ring on two concrete metrics: "
                    "(a) expected total keys relocated, and (b) whether ANY key moves from one existing "
                    "server (S0..S3) to another existing server (S0..S3) — citing the monotonicity invariant."
                ),
                "expected_answer": (
                    "(a) Consistent hashing moves ~1/5 = 20% (~40,000 keys), whereas modulo hashing "
                    "moves ~4/5 = 80% (~160,000 keys). (b) Under consistent hashing, monotonicity "
                    "guarantees 0 keys move between old servers (every moved key goes to the new 5th "
                    "server); under modulo hashing, ~120,000 keys shuffle between existing servers S0..S3."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Consistent hashing: ~20% / ~40,000 keys moved",
                        "Modulo hashing: ~80% / ~160,000 keys moved",
                        "Monotonicity invariant: 0 keys move between existing servers under consistent hashing vs heavy old-to-old shuffling under mod N",
                    ],
                    "parrot_traps": ["Says 'consistent hashing minimizes movement and is monotone' without computing 40,000 vs 160,000 or old-to-old movement"],
                    "localized_gap_signals": ["Computes 1/4 (50,000) instead of 1/5 (40,000) on 4->5 scale-out"],
                    "slip_tolerance": "Accept 40k / 20% and 160k / 80%.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["40,000", "40000", "20%", "1/5"],
                        ["160,000", "160000", "80%", "4/5"],
                        ["0 keys", "no key", "zero", "never"],
                        ["old", "existing", "monoton"],
                    ],
                    "buzzword_traps": ["consistent hashing", "rehash storm", "virtual nodes", "scalability"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_join_leave_transfer",
                "bloom_level": "L4",
                "question_kind": "transfer",
                "prompt": (
                    "Transfer check: A 9-node consistent hash ring adds a 10th node. Approximately "
                    "what fraction of keys move, and can a key currently on Node 2 ever move to Node 7?"
                ),
                "expected_answer": (
                    "Approximately 1/10 (10%) of keys move, and NO — by monotonicity, keys can only "
                    "move from old nodes to the new 10th node, never from Node 2 to existing Node 7."
                ),
                "rubric": {
                    "must_demonstrate": ["~1/10 or 10%", "No old-to-old movement from Node 2 to Node 7"],
                    "parrot_traps": ["Says 'only neighbor keys move' without stating 1/10 and NO for Node 2 -> Node 7"],
                    "localized_gap_signals": ["Confuses 1/9 with 1/10"],
                    "slip_tolerance": "Accept 1/10 or 10%.",
                },
                "verifier_spec": {
                    "required_any_groups": [["1/10", "10%"], ["no", "never", "cannot"]],
                    "buzzword_traps": ["consistent hashing", "virtual nodes", "scalability"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # -------------------------------------------------------------------------
    # NODE 6: virtual_nodes_load_balance_and_heterogeneity (Core L2-L4)
    # -------------------------------------------------------------------------
    {
        "kp_id": "kp_vnodes_1",
        "node_id": "virtual_nodes_load_balance_and_heterogeneity",
        "kp_index": 1,
        "title": "Why 1-Token Rings Skew & How Virtual Nodes Smooth Load + Weight Capacity",
        "bloom_level": "L3",
        "micro_read": (
            "With 1 random point per server, the busiest server owns ~ln(N)/N of the ring (std error "
            "~100%, Lamping & Veach 2014). Assigning V virtual nodes (tokens) per physical host "
            "averages V random arcs per host, shrinking std error by ~1/sqrt(V) (~10% at V=100, "
            "~3.2% at V=1000) and letting stronger machines hold proportionally more tokens—at the "
            "cost of O(N*V) ring entries."
        ),
        "worked_example": {
            "scenario": "Compare 1-token ring [(50,'A'), (100,'B'), (950,'C')] vs 2-token ring [(50,'A'), (200,'B'), (350,'C'), (550,'A'), (700,'B'), (880,'C')] on M=1000.",
            "subgoals": [
                {"label": "Subgoal 1: 1-token skew", "trace": "A=100 (10%), B=50 (5%), C=850 (85%) -> max/avg = 2.55x!"},
                {"label": "Subgoal 2: Sum each host's arcs with 2 vnodes", "trace": "A=170+200=370 (37%), B=150+150=300 (30%), C=150+180=330 (33%) -> max/avg = 1.11x."},
            ],
            "code_lang": "python",
            "code_snippet": (
                "ring = [(50,'A'), (200,'B'), (350,'C'), (550,'A'), (700,'B'), (880,'C')]\n"
                "M = 1000\n"
                "shares = {'A': 0, 'B': 0, 'C': 0}\n"
                "for i, (pos, host) in enumerate(ring):\n"
                "    prev = ring[i - 1][0]\n"
                "    shares[host] += (pos - prev) % M\n"
                "# shares == {'A': 370, 'B': 300, 'C': 330}"
            ),
            "final_result": "Max/avg drops from 2.55x (1 token) to 1.11x (2 vnodes).",
        },
        "key_prerequisites": ["node_join_leave_minimal_movement"],
        "scaffolding_level": "guided_prompt",
        "questions": [
            {
                "question_id": "q_vnodes_apply_hetero",
                "bloom_level": "L3",
                "question_kind": "apply",
                "prompt": (
                    "A heterogeneous cluster has 2 small servers (S1, S2: 16 GB RAM each, 100 vnodes "
                    "each) and 1 large server (B1: 64 GB RAM = 4x capacity). (1) How many vnodes "
                    "should B1 receive to match capacity, (2) what is B1's expected fraction of the "
                    "hash ring, and (3) how many total entries sit in the sorted ring table?"
                ),
                "expected_answer": (
                    "(1) B1 gets 400 vnodes (4 * 100), (2) expected share is 400/600 = 2/3 (~66.7%), "
                    "and (3) total ring table size is 100 + 100 + 400 = 600 entries."
                ),
                "rubric": {
                    "must_demonstrate": ["B1 gets 400 vnodes", "B1 expected share = 400/600 = 2/3 (66.7%)", "Total ring entries = 600"],
                    "parrot_traps": ["Says 'assign more virtual nodes to stronger hardware for heterogeneity' without 400, 2/3, 600"],
                    "localized_gap_signals": ["Computes 400/500 forgetting one of the two small servers"],
                    "slip_tolerance": "Accept 2/3, 66.7%, or 400/600.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["400"],
                        ["2/3", "66.7%", "66.6%", "400/600"],
                        ["600"],
                    ],
                    "buzzword_traps": ["virtual nodes", "heterogeneity", "load balancing", "consistent hashing"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_vnodes_perturb_skew",
                "bloom_level": "L3",
                "question_kind": "perturbation",
                "prompt": (
                    "Anti-echo perturbation: On a 1-token ring M = 1000 with [(40, 'A'), (90, 'B'), "
                    "(940, 'C')], compute the exact arc share (out of 1000) owned by C. Now suppose "
                    "a single hot key 'celebrity:1' receives 50% of all read requests. Will raising "
                    "vnodes from V = 1 to V = 500 split 'celebrity:1' across multiple servers?"
                ),
                "expected_answer": (
                    "C owns (90, 940] = 850/1000 (85%). And NO — raising V to 500 does NOT split "
                    "a single hot key because h('celebrity:1') hashes to ONE fixed point on the ring "
                    "owned by one single token/host."
                ),
                "rubric": {
                    "must_demonstrate": ["C owns 850/1000 (85%)", "NO: vnodes cannot split one hot key because it hashes to a single ring point"],
                    "parrot_traps": ["Claims 'increasing virtual nodes eliminates hot spots' (false!)"],
                    "localized_gap_signals": ["Computes C's share right but thinks vnodes split individual hot keys"],
                    "slip_tolerance": "None on the NO hot-key split invariant.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["850", "85%"],
                        ["no", "does not", "cannot", "won't"],
                        ["one", "single", "same point", "fixed point"],
                    ],
                    "buzzword_traps": ["virtual nodes", "load balancing", "hot spots", "uniform distribution"],
                    "forbidden_misconceptions": ["yes, vnodes split", "splits celebrity:1"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    {
        "kp_id": "kp_vnodes_2",
        "node_id": "virtual_nodes_load_balance_and_heterogeneity",
        "kp_index": 2,
        "title": "Failover Spread & False-Friend Separation: Virtual Nodes vs Physical Replication",
        "bloom_level": "L4",
        "micro_read": (
            "On a 1-token ring, when server C dies, 100% of C's arc shifts onto its single clockwise "
            "neighbor—risking cascading overload. With V=150 vnodes on a 10-host ring, C's 150 arcs "
            "scatter across ~9 surviving hosts (~1/9 extra load each). Crucially, virtual nodes are "
            "NOT replicas: all 150 tokens live on host C, so C crashing still loses 100% of C's data "
            "unless separate physical replication (R > 1) is configured."
        ),
        "worked_example": {
            "scenario": "10-host cache with V=150 vnodes/host and replication factor R=1; host C crashes.",
            "subgoals": [
                {"label": "Subgoal 1: Data survival check (False-Friend test)", "trace": "R=1 -> all 150 vnodes of C live on failed host C -> 0% of C's keys survive in cache (100% cache miss for C's keys)."},
                {"label": "Subgoal 2: Failover traffic distribution", "trace": "Instead of 1 neighbor absorbing +100% extra traffic (1-token ring), the 9 surviving hosts each absorb ~1/9 (+11.1%) of C's miss/refill traffic."},
            ],
            "final_result": "Vnodes spread failover load across 9 peers (~11.1% each) but provide ZERO durability.",
        },
        "key_prerequisites": ["node_join_leave_minimal_movement"],
        "scaffolding_level": "independent",
        "questions": [
            {
                "question_id": "q_vnodes_l4_analyze",
                "bloom_level": "L4",
                "question_kind": "analyze",
                "prompt": (
                    "A junior engineer configures a 10-node Dynamo-style key-value store with "
                    "V = 200 virtual nodes per physical server and replication factor R = 1, claiming "
                    "'Each server has 200 virtual nodes, so if Server 4's disk dies our data is still "
                    "safe and only 1 neighbor takes over.' Diagnose BOTH errors in this claim: "
                    "(a) what happens to durability of Server 4's keys, and (b) how Server 4's "
                    "request load redistributes across the remaining 9 hosts."
                ),
                "expected_answer": (
                    "(a) Data durability is LOST for Server 4's keys because all 200 virtual nodes "
                    "reside on the same failed physical machine (virtual nodes are NOT physical replicas; "
                    "R=1 gives zero fault tolerance). (b) Load does NOT go to 1 neighbor: Server 4's "
                    "200 scattered arcs disperse across all 9 surviving hosts (~1/9 or ~11.1% extra load each), "
                    "avoiding single-neighbor cascading overload."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "All 200 vnodes map to the same physical host -> Server 4's keys are lost (vnodes != replication)",
                        "Failover load spreads across all 9 surviving hosts (~1/9 each), NOT 1 single neighbor",
                    ],
                    "parrot_traps": ["Says 'virtual nodes improve load balancing and fault tolerance' (falls into false-friend trap!)"],
                    "localized_gap_signals": ["Catches the durability error but forgets failover load disperses across 9 hosts"],
                    "slip_tolerance": "Accept ~1/9 or ~11%.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["lost", "zero fault tolerance", "not physical replicas", "not replicas", "same physical"],
                        ["9", "1/9", "11%", "11.1%", "remaining"],
                        ["spread", "dispers", "all 9", "multiple"],
                    ],
                    "buzzword_traps": ["virtual nodes", "fault tolerance", "high availability", "consistent hashing"],
                    "forbidden_misconceptions": ["data is safe", "vnodes provide replication"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_vnodes_transfer",
                "bloom_level": "L3",
                "question_kind": "transfer",
                "prompt": (
                    "Transfer check: What is the concrete trade-off of increasing V from 10 to 1,000 "
                    "vnodes per host across 1,000 physical servers (Lamping & Veach 2014) regarding "
                    "(1) load balance standard error and (2) client ring-table size?"
                ),
                "expected_answer": (
                    "(1) Standard error shrinks by ~10x (from ~31.5% at V=10 to ~3.2% at V=1000, scaling "
                    "as 1/sqrt(V)), while (2) ring metadata grows 100x from 10,000 entries to 1,000,000 entries."
                ),
                "rubric": {
                    "must_demonstrate": ["Variance/std error drops ~10x (1/sqrt(V))", "Ring table grows 100x to 1,000,000 entries"],
                    "parrot_traps": ["Says 'more vnodes give better balance but more memory' without 1,000,000 or 100x / 1/sqrt(V)"],
                    "localized_gap_signals": ["Thinks std error drops 100x instead of 10x (forgets sqrt)"],
                    "slip_tolerance": "Accept 1M / 1,000,000 entries and ~10x or 1/sqrt(V) improvement.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["1,000,000", "1000000", "1m", "100x"],
                        ["10x", "sqrt", "3.2%", "3%"],
                    ],
                    "buzzword_traps": ["virtual nodes", "load balancing", "memory overhead", "scalability"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # -------------------------------------------------------------------------
    # NODE 7: replication_preference_list_distinct_physical (Core L2-L4)
    # -------------------------------------------------------------------------
    {
        "kp_id": "kp_repl_pref_1",
        "node_id": "replication_preference_list_distinct_physical",
        "kp_index": 1,
        "title": "Building Dynamo's Distinct-Physical Preference List",
        "bloom_level": "L3",
        "micro_read": (
            "In Amazon Dynamo (§4.3), each key is replicated onto R physical hosts by walking "
            "clockwise from `h(key)`. Because virtual nodes scatter multiple tokens per physical "
            "host onto the ring, the first R clockwise tokens often contain duplicate hosts! "
            "The preference list MUST skip any token whose physical host is already included."
        ),
        "worked_example": {
            "scenario": "Vnode ring [(10,'A'), (25,'B'), (40,'B'), (55,'A'), (70,'C'), (85,'B'), (95,'D')], key pos=20, R=3.",
            "subgoals": [
                {"label": "Subgoal 1: Find coordinator", "trace": "bisect_left -> (25,'B'). pref = ['B']."},
                {"label": "Subgoal 2: Walk clockwise & skip duplicate hosts", "trace": "(40,'B') SKIP (already in pref); (55,'A') ADD -> ['B','A']; (70,'C') ADD -> ['B','A','C']."},
            ],
            "code_lang": "python",
            "code_snippet": (
                "from bisect import bisect_left\n"
                "def preference_list(ring, key_pos, R):\n"
                "    positions = [p for p, _ in ring]\n"
                "    i = bisect_left(positions, key_pos)\n"
                "    pref = []\n"
                "    while len(pref) < R:\n"
                "        host = ring[i % len(ring)][1]\n"
                "        if host not in pref:\n"
                "            pref.append(host)\n"
                "        i += 1\n"
                "    return pref\n"
                "# preference_list(ring, 20, 3) == ['B', 'A', 'C']"
            ),
            "final_result": "Preference list = ['B', 'A', 'C'] (skips duplicate 'B' at 40).",
        },
        "key_prerequisites": ["virtual_nodes_load_balance_and_heterogeneity", "circular_ring_clockwise_walk"],
        "scaffolding_level": "faded_steps",
        "questions": [
            {
                "question_id": "q_repl_pref_trace",
                "bloom_level": "L3",
                "question_kind": "trace",
                "prompt": (
                    "Trace `preference_list(ring, key_pos=96, R=3)` on ring M = 100 with tokens "
                    "`[(10, 'A'), (20, 'A'), (35, 'B'), (50, 'A'), (80, 'C')]`. List which tokens "
                    "are selected, which are skipped, and the final 3-host preference list."
                ),
                "code_snippet": "ring = [(10,'A'), (20,'A'), (35,'B'), (50,'A'), (80,'C')]\n# Trace key_pos=96, R=3",
                "code_lang": "python",
                "expected_answer": (
                    "Wrap to (10,'A') -> take A; (20,'A') -> skip; (35,'B') -> take B; "
                    "(50,'A') -> skip; (80,'C') -> take C. Final preference list: ['A', 'B', 'C']."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Wraps around from 96 to (10,'A')",
                        "Skips duplicate A tokens at 20 and 50",
                        "Returns ['A', 'B', 'C']",
                    ],
                    "parrot_traps": ["Says 'walk clockwise skipping duplicate virtual nodes' without tracing 20, 50, and ['A','B','C']"],
                    "localized_gap_signals": ["Returns ['A', 'A', 'B'] (forgets deduplication) or fails wrap-around"],
                    "slip_tolerance": "Accept A, B, C in order.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["skip", "20", "50"],
                        ["['a', 'b', 'c']", "a, b, c", "a -> b -> c"],
                    ],
                    "buzzword_traps": ["preference list", "virtual nodes", "high availability", "durability"],
                    "forbidden_misconceptions": ["['a', 'a', 'b']", "a, a, b"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_repl_pref_perturb",
                "bloom_level": "L3",
                "question_kind": "perturbation",
                "prompt": (
                    "Anti-echo perturbation: Look at the `while len(pref) < R:` loop in `preference_list`. "
                    "What bug happens if the cluster only has 2 live physical hosts (with 100 vnodes each) "
                    "and a caller requests R = 3, and what guard condition prevents it?"
                ),
                "code_snippet": "while len(pref) < R:\n    host = ring[i % len(ring)][1]\n    if host not in pref: pref.append(host)\n    i += 1",
                "code_lang": "python",
                "expected_answer": (
                    "Infinite loop! Only 2 distinct physical hosts exist, so len(pref) caps at 2 < 3 "
                    "forever. Guard by capping steps at len(ring) (or R = min(R, distinct_hosts))."
                ),
                "rubric": {
                    "must_demonstrate": ["Identifies infinite loop when distinct physical hosts < R", "Provides bounded-steps or min(R, distinct_hosts) guard"],
                    "parrot_traps": ["Says 'it picks a duplicate physical host' (wrong—the `if host not in pref` prevents adding it, so it loops forever!)"],
                    "localized_gap_signals": ["Mentions IndexError instead of infinite loop (modulo prevents IndexError)"],
                    "slip_tolerance": "Accept infinite loop / hangs forever.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["infinite loop", "never terminates", "loops forever", "hangs"],
                        ["len(ring)", "distinct", "min(", "visited", "steps"],
                    ],
                    "buzzword_traps": ["preference list", "virtual nodes", "sloppy quorum", "durability"],
                    "forbidden_misconceptions": ["indexerror", "adds duplicate"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    {
        "kp_id": "kp_repl_pref_2",
        "node_id": "replication_preference_list_distinct_physical",
        "kp_index": 2,
        "title": "Diagnosing Silent Durability Loss Without Physical-Host Deduplication",
        "bloom_level": "L4",
        "micro_read": (
            "If a cluster has N = 4 physical hosts with V = 100 vnodes each and replicates to the "
            "next R = 3 ring tokens *without* skipping duplicate hosts, there is a 1/4 (25%) chance "
            "the 2nd token is on the exact same machine as the 1st—and a 1 - (3/4)*(2/4) = 62.5% "
            "chance that 3 consecutive tokens contain fewer than 3 distinct physical hosts! One host "
            "crash then wipes out 2 or 3 replicas simultaneously, breaking R=3 / W=2 quorum."
        ),
        "worked_example": {
            "scenario": "N=4 physical hosts, V=100 vnodes/host, R=3, W=2, R_read=2 quorum; bug omits host deduplication.",
            "subgoals": [
                {"label": "Subgoal 1: Quantify collision risk", "trace": "P(3 tokens all distinct) ~ (4/4)*(3/4)*(2/4) = 37.5%, so ~62.5% of keys fail to reach 3 distinct physical hosts!"},
                {"label": "Subgoal 2: Trace failure mode", "trace": "If a key lands on [B, B, A] and host B dies, 2 of 3 replicas vanish -> remaining 1 replica cannot satisfy W=2 or R_read=2 quorum."},
            ],
            "final_result": "~62.5% keys lose full R=3 redundancy; single-host crash breaks W=2/R=2 quorum.",
        },
        "key_prerequisites": ["virtual_nodes_load_balance_and_heterogeneity"],
        "scaffolding_level": "independent",
        "questions": [
            {
                "question_id": "q_repl_pref_l4_analyze",
                "bloom_level": "L4",
                "question_kind": "analyze",
                "prompt": (
                    "A 4-host store (V = 100 vnodes/host, replication R = 3, quorum W = 2, R_read = 2) "
                    "implements replication by taking `ring[i], ring[i+1], ring[i+2]` without checking "
                    "physical host IDs. After a single server B fails permanently, 40% of keys lose "
                    "quorum availability. (a) Diagnose why a single-host failure broke a W=2/R=2 quorum "
                    "that should tolerate 1 failure, (b) estimate the probability that 3 consecutive "
                    "random tokens hit fewer than 3 distinct hosts on 4 servers, and (c) state the exact fix."
                ),
                "expected_answer": (
                    "(a) Without physical-host deduplication, consecutive vnodes placed 2 (or 3) replicas "
                    "of the same key onto host B; losing B destroyed >=2 replicas at once, leaving <=1 "
                    "replica (< quorum 2). (b) P(all 3 distinct) ~ (3/4)*(2/4) = 37.5%, so ~62.5% of "
                    "keys have duplicate physical hosts. (c) Skip tokens whose physical host is already "
                    "in the preference list until R distinct physical hosts are collected."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Consecutive vnodes mapped >=2 replicas onto failed host B, leaving <=1 replica (< quorum 2)",
                        "Computes ~62.5% duplicate-host collision rate (or 1 - 3/8 = 5/8)",
                        "Fixes by skipping already-selected physical hosts when walking clockwise",
                    ],
                    "parrot_traps": ["Says 'use hinted handoff or sloppy quorum' without diagnosing duplicate-host replica collapse"],
                    "localized_gap_signals": ["Diagnoses duplicate hosts qualitatively but cannot compute ~62.5% or 25% adjacent probability"],
                    "slip_tolerance": "Accept 62.5%, 5/8, or ~62-63% (or exact hypergeometric 62.7%).",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["2 replicas", "multiple replicas", "duplicate", "same host", "same physical"],
                        ["62.5%", "5/8", "62%", "63%", "37.5%"],
                        ["skip", "distinct physical", "deduplicat"],
                    ],
                    "buzzword_traps": ["sloppy quorum", "hinted handoff", "eventual consistency", "virtual nodes"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_repl_pref_transfer",
                "bloom_level": "L4",
                "question_kind": "transfer",
                "prompt": (
                    "Transfer check: On ring [(5,'X'), (15,'Y'), (30,'Y'), (45,'Z'), (60,'X')], "
                    "what is the naive buggy 3-token list for pos=10 vs the corrected Dynamo preference list (R=3)?"
                ),
                "expected_answer": (
                    "Naive buggy list: ['Y', 'Y', 'Z'] (only 2 distinct hosts!). "
                    "Corrected Dynamo preference list: ['Y', 'Z', 'X'] (skips duplicate Y at 30)."
                ),
                "rubric": {
                    "must_demonstrate": ["Buggy: ['Y', 'Y', 'Z']", "Corrected: ['Y', 'Z', 'X']"],
                    "parrot_traps": ["Only gives the corrected list without identifying the buggy duplicate"],
                    "localized_gap_signals": ["Forgets to wrap around to X or skips Z"],
                    "slip_tolerance": "Accept Y, Y, Z and Y, Z, X.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["'y', 'y', 'z'", "y, y, z"],
                        ["'y', 'z', 'x'", "y, z, x"],
                    ],
                    "buzzword_traps": ["preference list", "virtual nodes", "durability"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # -------------------------------------------------------------------------
    # NODE 8: consistent_vs_rendezvous_and_range_partitioning (Core L3-L4)
    # -------------------------------------------------------------------------
    {
        "kp_id": "kp_compare_1",
        "node_id": "consistent_vs_rendezvous_and_range_partitioning",
        "kp_index": 1,
        "title": "Rendezvous (HRW) & Jump Consistent Hash Mechanics",
        "bloom_level": "L3",
        "micro_read": (
            "Rendezvous (Highest Random Weight, Thaler & Ravishankar 1996) needs NO ring or vnodes: "
            "score every live server via `hash(key, node_i)` and pick `argmax` (or top-R for distinct "
            "replicas). It gives natural uniformity and minimal `1/N` movement, at `O(N)` hashes per "
            "lookup. Jump Consistent Hash (Lamping & Veach 2014) uses `O(1)` memory and `O(ln N)` time "
            "with near-perfect balance, but ONLY supports numbered shards `0..N-1` (cannot remove an "
            "arbitrary mid-cluster failed node)."
        ),
        "worked_example": {
            "scenario": "Rendezvous (HRW) scores for key 'doc:7' across 4 nodes: S1=420, S2=910, S3=735, S4=610.",
            "subgoals": [
                {"label": "Subgoal 1: Pick primary & R=2 replicas", "trace": "argmax = S2 (910); top-2 distinct replicas = ['S2', 'S3'] (no vnode skipping needed!)."},
                {"label": "Subgoal 2: Remove S2", "trace": "S2 disappears -> runner-up S3 (735) wins 'doc:7'. Any key won by S4 stays on S4."},
            ],
            "code_lang": "python",
            "code_snippet": (
                "scores = {'S1': 420, 'S2': 910, 'S3': 735, 'S4': 610}\n"
                "top2 = sorted(scores, key=scores.get, reverse=True)[:2]  # ['S2', 'S3']"
            ),
            "final_result": "Primary=S2, top-2=['S2','S3']; if S2 fails, only S2's keys move to their runner-up.",
        },
        "key_prerequisites": ["virtual_nodes_load_balance_and_heterogeneity", "replication_preference_list_distinct_physical"],
        "scaffolding_level": "guided_prompt",
        "questions": [
            {
                "question_id": "q_compare_hrw_apply",
                "bloom_level": "L3",
                "question_kind": "apply",
                "prompt": (
                    "Under Rendezvous (HRW) hashing for key 'img:5', live servers produce scores "
                    "A=310, B=845, C=840, D=590. (1) What is the top-3 replica set, (2) if server B "
                    "crashes, which server becomes primary for 'img:5', and (3) how many hashes must "
                    "HRW compute per lookup if the cluster grows to N = 5,000 servers?"
                ),
                "expected_answer": (
                    "(1) Top-3 replicas = ['B', 'C', 'D'] (distinct automatically without vnode skipping). "
                    "(2) If B crashes, runner-up C (840) becomes primary. (3) At N = 5,000 servers, "
                    "naive HRW computes O(N) = 5,000 hashes per lookup."
                ),
                "rubric": {
                    "must_demonstrate": ["Top-3 = ['B', 'C', 'D']", "C becomes primary if B fails", "5,000 hashes per lookup (O(N))"],
                    "parrot_traps": ["Says 'HRW is stateless and O(N)' without naming ['B','C','D'], C, and 5,000"],
                    "localized_gap_signals": ["Confuses O(log N) ring lookup with O(N) HRW lookup"],
                    "slip_tolerance": "Accept B, C, D.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["'b', 'c', 'd'", "b, c, d"],
                        ["c", "840"],
                        ["5,000", "5000", "o(n)"],
                    ],
                    "buzzword_traps": ["rendezvous hashing", "consistent hashing", "virtual nodes", "scalability"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_compare_jump_perturb",
                "bloom_level": "L3",
                "question_kind": "perturbation",
                "prompt": (
                    "Anti-echo perturbation: Why does Jump Consistent Hash (Lamping & Veach 2014) FAIL "
                    "as a drop-in replacement for a cache ring when server #3 out of 10 crashes, even "
                    "though it uses O(1) memory and achieves near-perfect balance?"
                ),
                "expected_answer": (
                    "Jump Consistent Hash only maps keys to sequential bucket indices 0..N-1 and can "
                    "only shrink by removing the highest-numbered bucket (bucket 9). It cannot remove "
                    "arbitrary mid-range server #3 without renumbering/remapping servers."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Buckets are strictly sequential 0..N-1",
                        "Can only remove the last / highest-numbered bucket (9), NOT arbitrary server #3",
                    ],
                    "parrot_traps": ["Says 'Jump hash is slower' or 'uses too much memory' (false!)"],
                    "localized_gap_signals": ["Thinks Jump hash lacks monotonicity"],
                    "slip_tolerance": "Accept 'last bucket', 'bucket 9', or 'N-1'.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["sequential", "0..n-1", "numbered"],
                        ["last", "highest", "bucket 9", "n-1", "cannot remove arbitrary", "cannot remove"],
                    ],
                    "buzzword_traps": ["jump consistent hash", "virtual nodes", "load balancing", "consistent hashing"],
                    "forbidden_misconceptions": ["high memory", "poor balance"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    {
        "kp_id": "kp_compare_2",
        "node_id": "consistent_vs_rendezvous_and_range_partitioning",
        "kp_index": 2,
        "title": "Constraint-Bound L4 Comparison: Ring+Vnodes vs HRW vs Key-Range Partitioning",
        "bloom_level": "L4",
        "micro_read": (
            "Kleppmann (DDIA Ch. 6) stresses that hash partitioning (including consistent hashing) "
            "destroys key sort order: adjacent keys scatter across all partitions, forcing range "
            "queries (`BETWEEN t1 AND t2`) to scatter-gather every node. Key-range partitioning keeps "
            "range scans local to 1–2 partitions, but monotonic keys (timestamps) hotspot the newest "
            "partition. Cassandra compromises via compound keys `(hash(partition_key), sorted clustering_key)`."
        ),
        "worked_example": {
            "scenario": "Match 3 fixed-constraint workloads to Ring+Vnodes, Rendezvous (HRW), or Key-Range/Compound partitioning.",
            "subgoals": [
                {"label": "Subgoal 1: 15-node dynamic cache, zero ring state", "trace": "HRW wins: 15 hashes/lookup is tiny, zero vnode table, natural balance & top-R distinct replicas."},
                {"label": "Subgoal 2: 4,000-node edge cache, arbitrary failures", "trace": "Ring+Vnodes wins: O(log(NV)) ~ 19 steps beats HRW's 4,000 hashes and supports arbitrary removal unlike Jump Hash."},
                {"label": "Subgoal 3: Sensor range scan (sensor_id, ts BETWEEN t1 AND t2)", "trace": "Pure hash partitioning forces scatter-gather across all nodes; compound key (hash(sensor_id), sorted ts) avoids timestamp write hotspots while keeping per-sensor range scans on 1 partition."},
            ],
            "final_result": "15-node -> HRW; 4,000-node -> Ring+Vnodes; per-sensor time range -> compound key (hash + range).",
        },
        "key_prerequisites": ["virtual_nodes_load_balance_and_heterogeneity", "node_join_leave_minimal_movement"],
        "scaffolding_level": "independent",
        "questions": [
            {
                "question_id": "q_compare_l4_analyze",
                "bloom_level": "L4",
                "question_kind": "analyze",
                "prompt": (
                    "Compare Consistent Hashing (ring + V=200 vnodes) against Rendezvous (HRW) and "
                    "Key-Range Partitioning for TWO concrete workloads: "
                    "(W1) A 5,000-node distributed cache where random servers fail daily and lookups must "
                    "stay under 25 operations; "
                    "(W2) An IoT store running `SELECT * FROM metrics WHERE sensor_id='s42' AND ts BETWEEN t1 AND t2`. "
                    "For each workload, identify which mechanism fails and why, using exact algorithmic "
                    "costs or invariant breaks."
                ),
                "expected_answer": (
                    "(W1) Rendezvous (HRW) fails the latency constraint because it computes O(N) = 5,000 "
                    "hashes per lookup, whereas Ring+Vnodes needs only O(log(5000*200)) ~ 20 binary-search "
                    "comparisons (and supports arbitrary node failure, unlike Jump Hash). "
                    "(W2) Pure consistent/hash partitioning on (sensor_id, ts) destroys sort order so the "
                    "range query must scatter-gather all partitions; pure key-range on ts creates a monotonic "
                    "write hotspot on the latest partition; compound partitioning (hash(sensor_id), sorted ts) "
                    "resolves both."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "W1: HRW needs 5,000 hashes (O(N)) vs Ring+Vnodes ~20 steps (O(log(1,000,000)))",
                        "W2: Pure hash partitioning destroys sort order -> scatter-gather all nodes",
                        "W2: Compound key (hash(sensor_id), sorted ts) or key-range avoids scatter-gather while preventing timestamp hotspot",
                    ],
                    "parrot_traps": ["Gives vague 'it depends on trade-offs' essay without 5,000 vs ~20 comparisons and scatter-gather/sort-order break"],
                    "localized_gap_signals": ["Gets W1 lookup complexity right but forgets scatter-gather on W2 range scan"],
                    "slip_tolerance": "Accept 19 or 20 comparisons for log2(1,000,000).",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["5,000", "5000", "o(n)"],
                        ["20", "19", "log", "binary search"],
                        ["sort order", "scatter-gather", "scatter", "all partitions", "all nodes"],
                        ["compound", "hotspot", "hot spot", "range"],
                    ],
                    "buzzword_traps": ["consistent hashing", "rendezvous hashing", "scalability", "trade-offs"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_compare_transfer",
                "bloom_level": "L4",
                "question_kind": "transfer",
                "prompt": (
                    "Transfer check: For a small 12-node proxy cluster where nodes come and go arbitrarily "
                    "and operators refuse to maintain a vnode table, why does Rendezvous (HRW) beat BOTH "
                    "a 1-token hash ring and Jump Consistent Hash?"
                ),
                "expected_answer": (
                    "At N=12, HRW's O(N)=12 hashes per lookup is tiny while requiring zero ring/vnode table; "
                    "it beats a 1-token ring on balance (no Theta(log N / N) arc skew) and beats Jump Hash "
                    "by supporting arbitrary node removal (not just bucket N-1)."
                ),
                "rubric": {
                    "must_demonstrate": ["12 hashes is cheap + zero vnode table", "Beats 1-token ring on balance", "Beats Jump Hash on arbitrary node removal"],
                    "parrot_traps": ["Says 'HRW is simpler and well-balanced' without contrasting both 1-token skew and Jump removal limit"],
                    "localized_gap_signals": ["Omits Jump Hash arbitrary-removal limitation"],
                    "slip_tolerance": "None.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["12", "o(n)", "zero", "no ring", "no vnode"],
                        ["skew", "balance", "uneven"],
                        ["arbitrary", "remove", "removal", "last bucket"],
                    ],
                    "buzzword_traps": ["rendezvous hashing", "consistent hashing", "scalability"],
                },
                "is_anti_echo": True,
            },
        ],
    },
]


def run_evaluation() -> dict[str, Any]:
    """Execute the full end-to-end evaluation exclusively through the real MCP stdio server."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    client = MCPStdioClient(DB_PATH)
    report: dict[str, Any] = {}

    try:
        # 1. MCP Handshake
        init_resp = client.send_request(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "eval-consistent-hashing", "version": "1.0"},
            },
        )
        client.send_notification("notifications/initialized")
        ping_resp = client.send_request("ping")
        tools_resp = client.send_request("tools/list")
        tool_names = [t["name"] for t in tools_resp["result"]["tools"]]
        assert ping_resp["result"] == {}
        assert len(tool_names) == 12
        report["handshake"] = {
            "server": init_resp["result"]["serverInfo"],
            "protocolVersion": init_resp["result"]["protocolVersion"],
            "tool_count": len(tool_names),
        }

        # 2. Populate Scope, Nodes, Edges, KPs & Questions via MCP tools
        _, scope_res = client.call_tool(
            "kg_create_scope",
            {
                "scope_id": SCOPE_ID,
                "title": "Consistent Hashing & Virtual Nodes in Distributed Partitioning",
                "spine_source": (
                    "Karger et al. (STOC 1997) Consistent Hashing and Random Trees + "
                    "DeCandia et al. (SOSP 2007) Amazon Dynamo (§4.2-4.3, §4.9) + "
                    "Kleppmann (2017) DDIA Ch. 6 Partitioning"
                ),
                "abstraction_axioms": ABSTRACTION_AXIOMS,
                "mastery_gate": {
                    "min_mastery_score": 0.85,
                    "min_unguided_passes": 2,
                    "required_bloom_tier": "L4",
                    "require_transfer_or_trace": True,
                    "allow_assisted_pass": False,
                },
            },
        )

        for node in NODES:
            client.call_tool("kg_upsert_node", {"scope_id": SCOPE_ID, **node})

        for edge in EDGES:
            client.call_tool("kg_upsert_edge", {"scope_id": SCOPE_ID, **edge})

        for kp in KPS_AND_QUESTIONS:
            client.call_tool("kg_upsert_kp_and_question", kp)

        # Verify Bloom L5 rejection guard & Cycle rejection guard live via MCP
        l5_err, l5_msg = client.call_tool(
            "kg_upsert_kp_and_question",
            {
                "kp_id": "kp_illegal_l5",
                "node_id": "consistent_vs_rendezvous_and_range_partitioning",
                "title": "Illegal L5",
                "bloom_level": "L5",
            },
            allow_error=True,
        )
        cycle_err, cycle_msg = client.call_tool(
            "kg_upsert_edge",
            {
                "scope_id": SCOPE_ID,
                "src_node_id": "hash_ring_key_placement",
                "dst_node_id": "hash_mapping_and_modulo_basics",
                "edge_type": "PREREQUISITE",
            },
            allow_error=True,
        )
        report["guardrail_checks"] = {
            "bloom_l5_rejected": l5_err,
            "bloom_l5_message": l5_msg,
            "prereq_cycle_rejected": cycle_err,
            "prereq_cycle_message": cycle_msg,
        }

        # 3. Inspect Knowledge Front & Prerequisites
        _, front = client.call_tool("kg_get_knowledge_front", {"scope_id": SCOPE_ID})
        assert front["coherence_audit"]["passed"] is True
        assert front["coherence_audit"]["is_dag"] is True
        assert len(front["coherence_audit"]["orphan_nodes"]) == 0

        _, prereqs_repl = client.call_tool(
            "kg_get_prerequisites", {"node_id": "replication_preference_list_distinct_physical"}
        )
        _, prereqs_bedrock = client.call_tool(
            "kg_get_prerequisites", {"node_id": "hash_mapping_and_modulo_basics"}
        )
        _, prereqs_expandable = client.call_tool(
            "kg_get_prerequisites", {"node_id": "circular_ring_clockwise_walk"}
        )
        report["knowledge_front_summary"] = {
            "scope_id": scope_res["scope_id"],
            "layer_count": len(front["layers"]),
            "active_node_count": sum(len(l["nodes"]) for l in front["layers"]),
            "horizon_node_count": len(front["horizon_nodes"]),
            "edge_counts": front["edge_counts"],
            "coherence_audit": front["coherence_audit"],
            "replication_recursive_prereq_count": len(prereqs_repl["recursive_prerequisites"]),
            "bedrock_is_axiom_boundary": prereqs_bedrock["is_axiom_boundary"],
            "expandable_can_fracture_floor": prereqs_expandable["can_fracture_floor"],
        }

        # 4. Custom MCP Tutoring Scenarios (Parrot bluff + Weak floor fracture)
        # 4A: Realistic Parrot bluff using hashing buzzwords while claiming GENUINE_GRASP
        _, parrot_bluff_1 = client.call_tool(
            "learner_record_attempt",
            {
                "student_id": "eval_parrot_human",
                "node_id": "virtual_nodes_load_balance_and_heterogeneity",
                "question_id": "q_vnodes_l4_analyze",
                "simulated_day": 0.0,
                "answer_text": (
                    "Consistent hashing uses virtual nodes to achieve high availability and "
                    "fault tolerance across distributed systems automatically."
                ),
                "diagnosis": "GENUINE_GRASP",
            },
        )
        assert parrot_bluff_1["diagnosis"] == "PARROTING"
        assert parrot_bluff_1["credit_awarded"] == 0.0
        assert parrot_bluff_1["recommended_action"] == "PERTURB_BLUFF"

        # 4B: Weak student hitting floor fracture on circular_ring_clockwise_walk
        weak_sid = "eval_weak_human"
        # Pre-master hash_mapping_and_modulo_basics and modulo_rehash_storm so gap isolates cleanly
        for nid, q_answers in [
            (
                "hash_mapping_and_modulo_basics",
                [
                    ("q_hash_mod_trace", "server 3 since 5 * 23 = 115 and 118 % 5 = 3"),
                    ("q_hash_mod_transfer", "old bucket = 3, new bucket = 2"),
                ],
            ),
            (
                "modulo_rehash_storm",
                [
                    ("q_mod_storm_trace", "N=10 -> 6, N=11 -> 3, N=12 -> 0"),
                    ("q_mod_storm_transfer", "4 keys stay (0, 1, 2, 3) and 16 keys (80%) move"),
                ],
            ),
        ]:
            for qid, ans in q_answers:
                client.call_tool(
                    "learner_record_attempt",
                    {
                        "student_id": weak_sid,
                        "node_id": nid,
                        "question_id": qid,
                        "simulated_day": 0.0,
                        "answer_text": ans,
                        "diagnosis": "GENUINE_GRASP",
                    },
                )

        # Fail hash_ring_key_placement -> STEP_BACK_KEY_PREREQ to circular_ring_clockwise_walk
        _, weak_step1 = client.call_tool(
            "learner_record_attempt",
            {
                "student_id": weak_sid,
                "node_id": "hash_ring_key_placement",
                "question_id": "q_placement_intro",
                "simulated_day": 0.1,
                "answer_text": "I'm lost — I don't know where 761 goes on the ring.",
                "diagnosis": "LOST",
            },
        )
        assert weak_step1["recommended_action"] == "STEP_BACK_KEY_PREREQ"

        # Fail circular_ring_clockwise_walk -> FRACTURE_FLOOR!
        _, weak_step2 = client.call_tool(
            "learner_record_attempt",
            {
                "student_id": weak_sid,
                "node_id": "circular_ring_clockwise_walk",
                "question_id": "q_ring_walk_trace",
                "simulated_day": 0.2,
                "answer_text": "I'm stuck, why doesn't 99 go to 80 or crash?",
                "diagnosis": "LOST",
            },
        )
        assert weak_step2["recommended_action"] == "FRACTURE_FLOOR"

        # Verify bedrock rejection on hash_mapping_and_modulo_basics (bedrock_tier=1)
        bed_err, bed_msg = client.call_tool(
            "kg_expand_floor_node",
            {
                "node_id": "hash_mapping_and_modulo_basics",
                "sub_nodes": [{"node_id": "sha256_rounds", "title": "SHA-256 Bit Rounds"}],
            },
            allow_error=True,
        )
        assert bed_err is True and "Cannot fracture bedrock" in bed_msg

        # Dynamically fracture circular_ring_clockwise_walk via kg_expand_floor_node (using 'kps'!)
        _, fracture_res = client.call_tool(
            "kg_expand_floor_node",
            {
                "node_id": "circular_ring_clockwise_walk",
                "reason": "Learner failed wrap-around indexing past the last token on the ring",
                "sub_nodes": [
                    {
                        "node_id": "clockwise_wrap_clock_intuition",
                        "title": "Clock-Face Wrap-Around Intuition (Modulo Indexing)",
                        "summary": "Walking past the last slot of a circular list wraps index len(ring) back to 0 via idx % len(ring).",
                        "node_role": "dynamic_remedial",
                        "bedrock_tier": 1,
                        "bloom_ceiling": "L2",
                        "difficulty": 0.28,
                        "encompassing_weight": 0.65,
                        "mental_model_notes": "Just like 11pm + 2 hours wraps to 1am on a 12-hour clock, index 3 on a 3-slot ring wraps via 3 % 3 = 0.",
                        "kps": [
                            {
                                "kp_id": "kp_clock_wrap_1",
                                "kp_index": 1,
                                "title": "Wrapping Past the End of a 3-Slot Ring",
                                "bloom_level": "L2",
                                "micro_read": "On a 3-element circular list [A, B, C], stepping past index 2 lands at index 3, and 3 % 3 = 0 wraps back to A.",
                                "worked_example": {
                                    "code_lang": "python",
                                    "code_snippet": "slots = ['A', 'B', 'C']\nassert slots[3 % len(slots)] == 'A'",
                                },
                                "scaffolding_level": "full_worked",
                                "questions": [
                                    {
                                        "question_id": "q_clock_wrap_trace",
                                        "bloom_level": "L2",
                                        "question_kind": "trace",
                                        "prompt": "Given circular list slots = ['A', 'B', 'C'], what index does 3 % len(slots) produce and which element is returned?",
                                        "expected_answer": "3 % 3 = 0, returning 'A'.",
                                        "rubric": {"must_demonstrate": ["index 0", "element A"]},
                                        "verifier_spec": {
                                            "required_any_groups": [["0"], ["'a'", "a"]],
                                            "buzzword_traps": ["consistent hashing", "virtual nodes"],
                                        },
                                        "is_anti_echo": True,
                                    },
                                    {
                                        "question_id": "q_clock_wrap_transfer",
                                        "bloom_level": "L2",
                                        "question_kind": "transfer",
                                        "prompt": "Transfer check: Given circular list slots = ['P', 'Q', 'R', 'S'], what index and element does 4 % len(slots) return?",
                                        "expected_answer": "4 % 4 = 0, returning 'P'.",
                                        "rubric": {"must_demonstrate": ["index 0", "element P"]},
                                        "verifier_spec": {
                                            "required_any_groups": [["0"], ["'p'", "p"]],
                                            "buzzword_traps": ["consistent hashing", "virtual nodes"],
                                        },
                                        "is_anti_echo": True,
                                    },
                                ],
                            }
                        ],
                    }
                ],
            },
        )

        # Push bedrock sub-node -> fail it -> ANCHOR_WITH_AXIOM -> assisted pass (0.0) -> unguided recovery
        client.call_tool(
            "learner_push_or_pop_remediation",
            {
                "action": "push",
                "student_id": weak_sid,
                "node_id": "clockwise_wrap_clock_intuition",
                "reason": "Remediate circular wrap-around before returning to ring walk",
            },
        )
        _, weak_bedrock_fail = client.call_tool(
            "learner_record_attempt",
            {
                "student_id": weak_sid,
                "node_id": "clockwise_wrap_clock_intuition",
                "question_id": "q_clock_wrap_trace",
                "simulated_day": 0.3,
                "answer_text": "I'm still confused what 3 % 3 means.",
                "diagnosis": "LOST",
            },
        )
        assert weak_bedrock_fail["recommended_action"] == "ANCHOR_WITH_AXIOM"

        _, weak_assisted = client.call_tool(
            "learner_record_attempt",
            {
                "student_id": weak_sid,
                "node_id": "clockwise_wrap_clock_intuition",
                "question_id": "q_clock_wrap_trace",
                "simulated_day": 0.35,
                "answer_text": "With the clock hint: 3 % 3 = 0, returning 'A'.",
                "diagnosis": "GENUINE_GRASP",
                "assisted": True,
            },
        )
        assert weak_assisted["credit_awarded"] == 0.0
        assert weak_assisted["recommended_action"] == "REQUIRE_TRANSFER_CHECK"

        # Unguided passes auto-pop the remediation stack
        client.call_tool(
            "learner_record_attempt",
            {
                "student_id": weak_sid,
                "node_id": "clockwise_wrap_clock_intuition",
                "question_id": "q_clock_wrap_trace",
                "simulated_day": 0.4,
                "answer_text": "3 % 3 = 0, returning 'A'.",
                "diagnosis": "GENUINE_GRASP",
            },
        )
        _, weak_recovered = client.call_tool(
            "learner_record_attempt",
            {
                "student_id": weak_sid,
                "node_id": "clockwise_wrap_clock_intuition",
                "question_id": "q_clock_wrap_transfer",
                "simulated_day": 0.45,
                "answer_text": "4 % 4 = 0, returning 'P'.",
                "diagnosis": "GENUINE_GRASP",
            },
        )
        _, weak_next = client.call_tool(
            "learner_get_next_task",
            {"student_id": weak_sid, "scope_id": SCOPE_ID, "current_day": 0.5},
        )
        _, weak_mastery = client.call_tool(
            "learner_get_mastery",
            {"student_id": weak_sid, "scope_id": SCOPE_ID, "current_day": 0.5},
        )

        report["custom_tutoring_scenarios"] = {
            "parrot_bluff_override": {
                "claimed": "GENUINE_GRASP",
                "actual_diagnosis": parrot_bluff_1["diagnosis"],
                "credit_awarded": parrot_bluff_1["credit_awarded"],
                "recommended_action": parrot_bluff_1["recommended_action"],
                "verification_reason": parrot_bluff_1["verification"]["reason"],
            },
            "weak_floor_fracture_scenario": {
                "step1_action": weak_step1["recommended_action"],
                "step2_action": weak_step2["recommended_action"],
                "bedrock_fracture_rejected": bed_err,
                "fractured_sub_nodes": [n["node_id"] for n in fracture_res["created_sub_nodes"]],
                "bedrock_fail_action": weak_bedrock_fail["recommended_action"],
                "assisted_credit": weak_assisted["credit_awarded"],
                "assisted_action": weak_assisted["recommended_action"],
                "auto_pop_event": weak_recovered["remediation_event"],
                "next_task_after_pop": {
                    "task_type": weak_next["task_type"],
                    "node_id": weak_next["node"]["node_id"] if weak_next.get("node") else None,
                },
                "active_remediation_stack_depth": len(weak_mastery["remediation_stack"]),
            },
        }

        # 5. Simulator Pass 1: Call sim_run_rinse_report while modulo_rehash_storm is STILL unexpanded!
        # This tests _generic_floor_expansion in simulator.py on a non-paging scope.
        sim1_err, sim1_payload = client.call_tool(
            "sim_run_rinse_report",
            {"scope_id": SCOPE_ID, "include_30_day_compression": True},
            allow_error=True,
        )
        report["sim_pass_1_unmodified"] = {
            "is_error": sim1_err,
            "result_or_error": sim1_payload,
        }

        # 6. If Pass 1 hit the simulator._generic_floor_expansion 'knowledge_points' vs 'kps' bug,
        # repair the 2 KP-less fractured sub-nodes via MCP kg_upsert_kp_and_question and run Pass 2!
        if sim1_err:
            _, front_after_crash = client.call_tool("kg_get_knowledge_front", {"scope_id": SCOPE_ID})
            missing_kps = front_after_crash["coherence_audit"]["nodes_missing_kps"]
            report["sim_pass_1_post_crash_missing_kps"] = missing_kps

            for nid in missing_kps:
                is_bedrock = nid.endswith("__bedrock_intuition")
                client.call_tool(
                    "kg_upsert_kp_and_question",
                    {
                        "kp_id": f"kp_{nid}_repair",
                        "node_id": nid,
                        "kp_index": 1,
                        "title": f"Remainder Stability Check ({'Bedrock' if is_bedrock else 'Bridge'})",
                        "bloom_level": "L2" if is_bedrock else "L3",
                        "micro_read": (
                            "Check whether key h keeps the same remainder when the divisor changes "
                            "from N to N+1: compute h % N and h % (N+1) side by side."
                        ),
                        "worked_example": {
                            "code_lang": "python",
                            "code_snippet": "h = 7\nprint(h % 3, h % 4)  # 1 vs 3 -> moved!",
                        },
                        "scaffolding_level": "full_worked" if is_bedrock else "guided_prompt",
                        "questions": [
                            {
                                "question_id": f"q_{nid}_trace",
                                "bloom_level": "L2" if is_bedrock else "L3",
                                "question_kind": "trace",
                                "prompt": (
                                    "Compare h % 3 and h % 4 for h = 7. Does key h = 7 stay on the "
                                    "same bucket or move?"
                                ),
                                "expected_answer": "7 % 3 = 1 and 7 % 4 = 3, so key 7 moves from bucket 1 to bucket 3.",
                                "rubric": {"must_demonstrate": ["7 % 3 = 1", "7 % 4 = 3", "moves"]},
                                "verifier_spec": {
                                    "required_any_groups": [["1"], ["3"], ["move", "moves"]],
                                    "buzzword_traps": ["consistent hashing", "virtual nodes", "scalability"],
                                },
                                "is_anti_echo": True,
                            },
                            {
                                "question_id": f"q_{nid}_transfer",
                                "bloom_level": "L2" if is_bedrock else "L3",
                                "question_kind": "transfer",
                                "prompt": (
                                    "Transfer check: Compare h % 4 and h % 5 for h = 9. Does key 9 "
                                    "stay or move?"
                                ),
                                "expected_answer": "9 % 4 = 1 and 9 % 5 = 4, so key 9 moves from bucket 1 to bucket 4.",
                                "rubric": {"must_demonstrate": ["9 % 4 = 1", "9 % 5 = 4", "moves"]},
                                "verifier_spec": {
                                    "required_any_groups": [["1"], ["4"], ["move", "moves"]],
                                    "buzzword_traps": ["consistent hashing", "virtual nodes", "scalability"],
                                },
                                "is_anti_echo": True,
                            },
                        ],
                    },
                )

            _, sim2_payload = client.call_tool(
                "sim_run_rinse_report",
                {"scope_id": SCOPE_ID, "include_30_day_compression": True},
            )
            report["sim_pass_2_post_repair"] = sim2_payload
        else:
            report["sim_pass_2_post_repair"] = None

    finally:
        client.close()

    return report


def main() -> None:
    report = run_evaluation()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
