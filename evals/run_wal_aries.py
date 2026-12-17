"""End-to-end MCP evaluation of Knowledge Rinser on Write-Ahead Logging (WAL) & Crash Recovery (ARIES Intuition).

Strictly communicates with `knowledge_rinser.mcp_server` over JSON-RPC 2.0 stdio.
Creates and populates `./data/eval_wal_aries.db`, runs coherence audits, custom MCP tutoring
scenarios (Parrot bluff catch, Assisted 0.0 credit, Weak Dynamic Floor-Breaking + Axiom Anchor),
reproduces an upstream simulator bug on `:memory:`, and runs the full 4-archetype + 30-day FIRe
compression `sim_run_rinse_report`.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "eval_wal_aries.db"
SCOPE_ID = "wal_crash_recovery"


class MCPStdioClient:
    """Minimal JSON-RPC 2.0 client speaking to `knowledge_rinser.mcp_server` over stdio."""

    def __init__(self, db_arg: str) -> None:
        self.db_arg = db_arg
        self.proc: subprocess.Popen[str] | None = None
        self._req_id = 0

    def __enter__(self) -> "MCPStdioClient":
        cmd = [
            "uv",
            "run",
            "--project",
            str(PROJECT_ROOT),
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
                except Exception:
                    pass
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)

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
            raise RuntimeError(f"MCP server closed stdout on '{method}'. stderr={stderr_out}")
        return json.loads(line)

    def send_notification(self, method: str, params: dict[str, Any] | None = None) -> None:
        assert self.proc is not None and self.proc.stdin is not None
        payload: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        self.proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()

    def handshake(self) -> dict[str, Any]:
        init_resp = self.send_request(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "wal-aries-eval", "version": "1.0"},
            },
        )
        self.send_notification("notifications/initialized")
        ping_resp = self.send_request("ping")
        assert ping_resp.get("result") == {}, f"Unexpected ping response: {ping_resp}"
        tools_resp = self.send_request("tools/list")
        return {
            "serverInfo": init_resp["result"]["serverInfo"],
            "protocolVersion": init_resp["result"]["protocolVersion"],
            "tool_count": len(tools_resp["result"]["tools"]),
            "tool_names": [t["name"] for t in tools_resp["result"]["tools"]],
        }

    def call_tool(
        self, name: str, arguments: dict[str, Any], allow_error: bool = False
    ) -> tuple[bool, Any]:
        resp = self.send_request("tools/call", {"name": name, "arguments": arguments})
        if "error" in resp:
            if allow_error:
                return True, resp["error"]
            raise RuntimeError(f"JSON-RPC error on tool '{name}': {resp['error']}")
        result = resp["result"]
        is_err = bool(result.get("isError", False))
        raw_text = result["content"][0]["text"]
        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError:
            parsed = {"raw": raw_text}
        if is_err and not allow_error:
            raise RuntimeError(f"MCP tool '{name}' returned isError=True: {parsed}")
        return is_err, parsed


# ---------------------------------------------------------------------------
# Authoritative Curriculum Payload: WAL & ARIES Crash Recovery
# ---------------------------------------------------------------------------

ABSTRACTION_AXIOMS = [
    (
        "AX1_VOLATILE_RAM_VS_STABLE_DISK: The RAM buffer pool and in-memory WAL buffer are completely "
        "volatile and wiped instantaneously on sudden power loss or crash; only bytes explicitly flushed "
        "to non-volatile storage survive restart. (Out of scope: DRAM capacitor refresh, CPU cache coherence, "
        "and OS kernel page-cache internals.)"
    ),
    (
        "AX2_DURABLE_SEQUENTIAL_FSYNC: Calling fsync() on the append-only WAL file durably persists all "
        "appended log records up to flushedLSN in strict LSN order on stable storage. (Out of scope: HDD "
        "platter seek physics, SSD Flash Translation Layer wear-leveling, NAND erase blocks, and NVMe queues.)"
    ),
    (
        "AX3_MULTI_PAGE_PARTIAL_FAILURE: Multi-page transactions or B-tree splits can crash mid-way with an "
        "arbitrary subset of dirty pages written to disk (torn-page hardware effects are modeled only at the "
        "protocol boundary via full_page_writes / doublewrite buffer, not magnetic sector ECC physics)."
    ),
]

NODES: list[dict[str, Any]] = [
    # ---- Zone 2: Load-Bearing Basics & Floor Boundary ----
    {
        "node_id": "volatile_ram_vs_durable_disk_pages",
        "title": "Volatile Buffer Pool Frames vs. Durable Disk Pages",
        "summary": (
            "Distinguishes modified ('dirty') pages held in volatile RAM frames from stale pages persisted "
            "on non-volatile disk, explaining why a sudden crash leaves disk with an arbitrary historical mix."
        ),
        "node_role": "floor_boundary",
        "expansion_status": "bedrock",
        "bedrock_tier": 1,
        "bloom_ceiling": "L2",
        "difficulty": 0.32,
        "sources": [
            "Petrov (2019), Database Internals, Ch. 5: Buffer Management & Caching Semantics",
            "CMU 15-445/645 Lecture 22: Database Logging (Buffer Pool Crash Model)",
        ],
        "mental_model_notes": (
            "Directly rests on Axiom AX1. A write hits the RAM buffer pool frame first and sets dirty=True; "
            "disk still holds the old image until an explicit flush/eviction occurs. Power loss destroys RAM instantly."
        ),
    },
    {
        "node_id": "tx_atomicity_vs_durability_boundaries",
        "title": "Transaction Atomicity (All-or-Nothing) vs. Durability (Post-Commit Survival)",
        "summary": (
            "Separates the two crash-recovery ACID guarantees: Atomicity requires zero leftover effects from "
            "uncommitted loser transactions; Durability requires all effects of committed winner transactions to survive."
        ),
        "node_role": "load_bearing_basic",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L2",
        "difficulty": 0.40,
        "sources": [
            "Kleppmann (2017), Designing Data-Intensive Applications, Ch. 7: Transactions (Atomicity & Durability)",
            "CMU 15-445/645 Lecture 22: Database Logging",
        ],
        "mental_model_notes": (
            "False-friend guard: Atomicity != Durability. After a crash, committed T1 missing from disk violates "
            "Durability; uncommitted T2 stuck on disk violates Atomicity."
        ),
    },
    {
        "node_id": "steal_no_force_buffer_policies",
        "title": "STEAL / NO-STEAL and FORCE / NO-FORCE Buffer Pool Policies",
        "summary": (
            "Maps buffer-pool eviction and commit-flush freedom directly to recovery obligations: STEAL creates "
            "the need for UNDO, while NO-FORCE creates the need for REDO."
        ),
        "node_role": "load_bearing_basic",
        "expansion_status": "unexpanded",  # Expandable floor node for Dynamic Floor-Breaking!
        "bedrock_tier": 0,
        "bloom_ceiling": "L3",
        "difficulty": 0.46,
        "sources": [
            "Mohan et al. (1992), ARIES, ACM TODS 17(1)",
            "Petrov (2019), Database Internals, Ch. 5: Steal and Force Policies",
            "CMU 15-445/645 Lecture 22: Buffer Pool Policies",
        ],
        "mental_model_notes": (
            "STEAL = buffer manager may flush an uncommitted dirty page to disk (needs UNDO). "
            "NO-FORCE = transaction may commit without flushing its dirty data pages to disk (needs REDO). "
            "Modern engines (ARIES) pick STEAL + NO-FORCE for fast runtime and pay for both UNDO and REDO on crash."
        ),
    },
    {
        "node_id": "lsn_ordering_and_wal_rule",
        "title": "Log Sequence Numbers (LSN, pageLSN, flushedLSN) and the WAL Invariant",
        "summary": (
            "Assigns every log record a globally monotonic LSN, tags each page header with its newest pageLSN, "
            "tracks durable log frontier flushedLSN, and enforces pageLSN <= flushedLSN before any page flush."
        ),
        "node_role": "load_bearing_basic",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L3",
        "difficulty": 0.50,
        "sources": [
            "Mohan et al. (1992), ARIES, ACM TODS 17(1): Log Sequence Numbers",
            "CMU 15-445/645 Lecture 23: Database Crash Recovery (LSN Table)",
        ],
        "mental_model_notes": (
            "False-friend guard: pageLSN lives in each page header (newest update to THAT page); "
            "flushedLSN lives in RAM (highest LSN safely fsync'd to disk). Before flushing page P to disk, "
            "the engine MUST ensure P.pageLSN <= flushedLSN."
        ),
    },
    # ---- Zone 1: Core Nodes ----
    {
        "node_id": "wal_rule_and_commit_durability",
        "title": "Write-Ahead Logging Lifecycle & Sequential Commit Durability",
        "summary": (
            "Converts random data-page flushes at commit into a single sequential WAL fsync up to commit_lsn, "
            "allowing lazy dirty-page writes while guaranteeing crash atomicity and durability."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.58,
        "sources": [
            "Petrov (2019), Database Internals, Ch. 5: Write-Ahead Log & Log Semantics",
            "Kleppmann (2017), DDIA, Ch. 3: Making B-Trees Reliable",
            "CMU 15-445/645 Lecture 22: Write-Ahead Logging",
        ],
        "mental_model_notes": (
            "Two rules govern WAL: (1) Flush log up to pageLSN before writing dirty page to disk (enables UNDO of stolen pages); "
            "(2) Flush log up to COMMIT LSN before acknowledging commit to client (enables REDO of unforced pages)."
        ),
    },
    {
        "node_id": "checkpoints_and_dirty_page_table",
        "title": "Fuzzy Checkpoints, Active Transaction Table (ATT) & Dirty Page Table (DPT)",
        "summary": (
            "Bounds recovery scan time and enables safe WAL truncation without halting transactions by logging "
            "CHECKPOINT-BEGIN / CHECKPOINT-END snapshots of ATT (lastLSN) and DPT (recLSN) anchored by MasterRecord."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.68,
        "sources": [
            "Mohan et al. (1992), ARIES, ACM TODS 17(1): Fuzzy Checkpointing",
            "CMU 15-445/645 Lecture 23: Fuzzy Checkpoints, ATT & DPT",
            "Petrov (2019), Database Internals, Ch. 5: Checkpoints",
        ],
        "mental_model_notes": (
            "Critical distinction: recLSN in DPT is the OLDEST update to a page since its last disk flush "
            "(lower bound on missing disk updates), whereas pageLSN is the NEWEST update applied to that page. "
            "MasterRecord updates only after CHECKPOINT-END reaches disk."
        ),
    },
    {
        "node_id": "aries_analysis_redo_undo_phases",
        "title": "ARIES Three-Phase Recovery: Analysis, Repeating-History Redo, and Backward Undo",
        "summary": (
            "Reconstructs exact pre-crash state before rolling back losers: Analysis scans forward from "
            "MasterRecord to rebuild ATT/DPT; Redo replays from min(recLSN) skipping already-persisted records; "
            "Undo reverses all U-status losers in strictly descending LSN order."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.78,
        "sources": [
            "Mohan et al. (1992), ARIES, ACM TODS 17(1): Restart Analysis, Redo, Undo",
            "CMU 15-445/645 Lecture 23: ARIES Recovery Phases",
            "Petrov (2019), Database Internals, Ch. 5: ARIES",
        ],
        "mental_model_notes": (
            "Repeating history (redoing even loser transactions!) restores pages to the exact pre-crash state so "
            "undo is deterministic and supports physiological redo + logical undo. Remember the 3 Redo skip checks: "
            "(1) page not in DPT, (2) rec.lsn < DPT[page].recLSN, (3) rec.lsn <= disk_page.pageLSN."
        ),
    },
    {
        "node_id": "clr_idempotent_crash_during_recovery",
        "title": "Compensation Log Records (CLRs) & Idempotent Crash-During-Recovery",
        "summary": (
            "Logs every undo action as a redo-only Compensation Log Record carrying undoNextLSN so repeated "
            "crashes during recovery never undo an undo and strictly converge to a clean state."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.84,
        "sources": [
            "Mohan et al. (1992), ARIES, ACM TODS 17(1): Compensation Log Records (Fig. 5)",
            "CMU 15-445/645 Lecture 23: Logging Changes During Undo",
        ],
        "mental_model_notes": (
            "CLRs are REDO-ONLY. On a second crash, Redo replays CLRs like normal updates; Undo NEVER undoes a "
            "CLR—it jumps straight to CLR.undoNextLSN, skipping all work already compensated."
        ),
    },
    {
        "node_id": "wal_vs_shadow_paging_and_fsync_tradeoffs",
        "title": "WAL vs. Copy-on-Write Shadow Paging, Torn Pages & fsync Trade-offs",
        "summary": (
            "Contrasts in-place WAL (STEAL+NO-FORCE, sequential commit I/O, replay recovery, torn-page mitigation "
            "via full_page_writes/doublewrite) against Copy-on-Write Shadow Paging (NO-STEAL+FORCE, atomic root "
            "pointer flip, instant recovery, high write amplification & fragmentation)."
        ),
        "node_role": "core",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.88,
        "sources": [
            "Arulraj, Pavlo & Dulloor (2015), SIGMOD: Storage & Recovery Methods (CoW/LMDB vs WAL)",
            "CMU 15-445/645 Lecture 22: Shadow Paging vs WAL",
            "Petrov (2019), Database Internals, Ch. 5: PostgreSQL vs fsync() & Torn Pages",
            "Kleppmann (2017), DDIA, Ch. 3 & Ch. 7: Durability & fsync caveats",
        ],
        "mental_model_notes": (
            "Core engineering trade-off: WAL minimizes commit-path random writes at the cost of recovery replay "
            "complexity and torn-page guards; Shadow Paging (System R / LMDB) eliminates recovery replay at the "
            "cost of path-copy write amplification, fragmentation, GC, and single-writer bottlenecks."
        ),
    },
    # ---- Zone 3: Horizon Stubs ----
    {
        "node_id": "group_commit_and_nvme_io_uring",
        "title": "Group Commit Batching & Asynchronous NVMe io_uring WAL Flushing",
        "summary": (
            "Out-of-scope horizon: amortizing per-commit fsync latency across dozens of concurrent transactions "
            "in a single sequential log flush and modern kernel-bypass / io_uring submission queues."
        ),
        "node_role": "horizon",
        "expansion_status": "unexpanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.92,
        "sources": [
            "Petrov (2019), Database Internals, Ch. 5: Group Commit",
            "CMU 15-445/645 Lecture 22: Group Commit Optimization",
        ],
        "mental_model_notes": "Horizon boundary for scaling WAL commit throughput beyond single-tx fsync latency.",
    },
    {
        "node_id": "logical_replication_cdc_from_wal",
        "title": "WAL Shipping, Point-in-Time Recovery (PITR) & Logical CDC Streams",
        "summary": (
            "Out-of-scope horizon: reusing the durable append-only WAL stream for physical leader-follower "
            "replication, archival PITR, and logical Change Data Capture (CDC)."
        ),
        "node_role": "horizon",
        "expansion_status": "unexpanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L4",
        "difficulty": 0.95,
        "sources": [
            "Kleppmann (2017), DDIA, Ch. 3 & Ch. 5: Write-Ahead Log Shipping",
        ],
        "mental_model_notes": "Horizon boundary linking single-node crash recovery logs to distributed replication.",
    },
]

EDGES: list[dict[str, Any]] = [
    # ---- PREREQUISITE edges (src = prerequisite -> dst = dependent) ----
    {
        "src_node_id": "volatile_ram_vs_durable_disk_pages",
        "dst_node_id": "tx_atomicity_vs_durability_boundaries",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Crash-induced RAM loss defines why disk can miss committed writes or hold uncommitted ones.",
    },
    {
        "src_node_id": "volatile_ram_vs_durable_disk_pages",
        "dst_node_id": "steal_no_force_buffer_policies",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Buffer pool eviction and lazy flushing operate over dirty RAM frames vs disk pages.",
    },
    {
        "src_node_id": "tx_atomicity_vs_durability_boundaries",
        "dst_node_id": "steal_no_force_buffer_policies",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "STEAL threatens Atomicity (needs UNDO); NO-FORCE threatens Durability (needs REDO).",
    },
    {
        "src_node_id": "volatile_ram_vs_durable_disk_pages",
        "dst_node_id": "lsn_ordering_and_wal_rule",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "LSN watermarks synchronize volatile page frames with durable log storage.",
    },
    {
        "src_node_id": "steal_no_force_buffer_policies",
        "dst_node_id": "wal_rule_and_commit_durability",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "WAL exists specifically to make STEAL + NO-FORCE safe and fast.",
    },
    {
        "src_node_id": "lsn_ordering_and_wal_rule",
        "dst_node_id": "wal_rule_and_commit_durability",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Commit durability and safe dirty-page eviction enforce pageLSN <= flushedLSN.",
    },
    {
        "src_node_id": "wal_rule_and_commit_durability",
        "dst_node_id": "checkpoints_and_dirty_page_table",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Checkpoints bound WAL replay length and record ATT/DPT watermarks.",
    },
    {
        "src_node_id": "checkpoints_and_dirty_page_table",
        "dst_node_id": "aries_analysis_redo_undo_phases",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "ARIES Analysis boots from MasterRecord's fuzzy checkpoint to rebuild ATT and DPT.",
    },
    {
        "src_node_id": "aries_analysis_redo_undo_phases",
        "dst_node_id": "clr_idempotent_crash_during_recovery",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "CLRs make ARIES Undo idempotent across repeated crashes during recovery.",
    },
    {
        "src_node_id": "wal_rule_and_commit_durability",
        "dst_node_id": "wal_vs_shadow_paging_and_fsync_tradeoffs",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Requires knowing WAL commit/flush costs to contrast against Shadow Paging.",
    },
    {
        "src_node_id": "aries_analysis_redo_undo_phases",
        "dst_node_id": "wal_vs_shadow_paging_and_fsync_tradeoffs",
        "edge_type": "PREREQUISITE",
        "weight": 1.0,
        "axis_or_note": "Requires knowing ARIES replay cost to evaluate Shadow Paging's zero-replay trade-off.",
    },
    # ---- ENCOMPASSING edges (src = advanced -> dst = encompassed, 0.30..0.85) ----
    {
        "src_node_id": "steal_no_force_buffer_policies",
        "dst_node_id": "tx_atomicity_vs_durability_boundaries",
        "edge_type": "ENCOMPASSING",
        "weight": 0.65,
        "axis_or_note": "Mapping STEAL/NO-FORCE directly exercises Atomicity vs Durability diagnostics.",
    },
    {
        "src_node_id": "steal_no_force_buffer_policies",
        "dst_node_id": "volatile_ram_vs_durable_disk_pages",
        "edge_type": "ENCOMPASSING",
        "weight": 0.50,
        "axis_or_note": "Reasoning about dirty frame eviction exercises RAM-vs-disk page divergence.",
    },
    {
        "src_node_id": "lsn_ordering_and_wal_rule",
        "dst_node_id": "volatile_ram_vs_durable_disk_pages",
        "edge_type": "ENCOMPASSING",
        "weight": 0.45,
        "axis_or_note": "Checking pageLSN <= flushedLSN requires tracking RAM vs disk page state.",
    },
    {
        "src_node_id": "wal_rule_and_commit_durability",
        "dst_node_id": "lsn_ordering_and_wal_rule",
        "edge_type": "ENCOMPASSING",
        "weight": 0.80,
        "axis_or_note": "Tracing WAL commit and eviction directly enforces pageLSN/flushedLSN inequalities.",
    },
    {
        "src_node_id": "wal_rule_and_commit_durability",
        "dst_node_id": "steal_no_force_buffer_policies",
        "edge_type": "ENCOMPASSING",
        "weight": 0.60,
        "axis_or_note": "WAL lifecycle problems continuously apply STEAL + NO-FORCE mechanics.",
    },
    {
        "src_node_id": "wal_rule_and_commit_durability",
        "dst_node_id": "tx_atomicity_vs_durability_boundaries",
        "edge_type": "ENCOMPASSING",
        "weight": 0.45,
        "axis_or_note": "Predicting post-crash visibility reinforces Atomicity vs Durability boundaries.",
    },
    {
        "src_node_id": "checkpoints_and_dirty_page_table",
        "dst_node_id": "lsn_ordering_and_wal_rule",
        "edge_type": "ENCOMPASSING",
        "weight": 0.55,
        "axis_or_note": "Computing recLSN, lastLSN, and truncation horizons exercises LSN watermarks.",
    },
    {
        "src_node_id": "checkpoints_and_dirty_page_table",
        "dst_node_id": "wal_rule_and_commit_durability",
        "edge_type": "ENCOMPASSING",
        "weight": 0.50,
        "axis_or_note": "Fuzzy checkpoint safety builds directly on the WAL commit/flush protocol.",
    },
    {
        "src_node_id": "aries_analysis_redo_undo_phases",
        "dst_node_id": "checkpoints_and_dirty_page_table",
        "edge_type": "ENCOMPASSING",
        "weight": 0.82,
        "axis_or_note": "ARIES Analysis/Redo directly rebuild and query ATT, DPT, and recLSN.",
    },
    {
        "src_node_id": "aries_analysis_redo_undo_phases",
        "dst_node_id": "wal_rule_and_commit_durability",
        "edge_type": "ENCOMPASSING",
        "weight": 0.70,
        "axis_or_note": "Full 3-phase recovery deeply exercises WAL invariants and disk-vs-log comparison.",
    },
    {
        "src_node_id": "aries_analysis_redo_undo_phases",
        "dst_node_id": "steal_no_force_buffer_policies",
        "edge_type": "ENCOMPASSING",
        "weight": 0.55,
        "axis_or_note": "Redo+Undo phases directly resolve NO-FORCE and STEAL crash anomalies.",
    },
    {
        "src_node_id": "clr_idempotent_crash_during_recovery",
        "dst_node_id": "aries_analysis_redo_undo_phases",
        "edge_type": "ENCOMPASSING",
        "weight": 0.85,
        "axis_or_note": "Multi-crash CLR traces re-execute Analysis, Redo, and Undo end-to-end.",
    },
    {
        "src_node_id": "clr_idempotent_crash_during_recovery",
        "dst_node_id": "lsn_ordering_and_wal_rule",
        "edge_type": "ENCOMPASSING",
        "weight": 0.35,
        "axis_or_note": "CLR persistence and undoNextLSN chaining exercise monotonic LSN tracking.",
    },
    {
        "src_node_id": "wal_vs_shadow_paging_and_fsync_tradeoffs",
        "dst_node_id": "wal_rule_and_commit_durability",
        "edge_type": "ENCOMPASSING",
        "weight": 0.65,
        "axis_or_note": "Quantifying WAL commit writes vs Shadow Paging exercises WAL write path mechanics.",
    },
    {
        "src_node_id": "wal_vs_shadow_paging_and_fsync_tradeoffs",
        "dst_node_id": "steal_no_force_buffer_policies",
        "edge_type": "ENCOMPASSING",
        "weight": 0.55,
        "axis_or_note": "Contrasting WAL (STEAL+NO-FORCE) with Shadow Paging (NO-STEAL+FORCE) exercises policy trade-offs.",
    },
    # ---- CONTRASTS_WITH edges (false-friend & architectural comparisons) ----
    {
        "src_node_id": "tx_atomicity_vs_durability_boundaries",
        "dst_node_id": "steal_no_force_buffer_policies",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": "False-friend axis: STEAL (evicting uncommitted dirty pages -> UNDO/Atomicity) vs FORCE (flushing committed pages at commit -> eliminates REDO/Durability gap).",
    },
    {
        "src_node_id": "lsn_ordering_and_wal_rule",
        "dst_node_id": "checkpoints_and_dirty_page_table",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": "False-friend LSN axis: pageLSN (newest update on page) vs recLSN (oldest un-flushed update in DPT) vs flushedLSN (durable WAL tail on disk).",
    },
    {
        "src_node_id": "wal_rule_and_commit_durability",
        "dst_node_id": "checkpoints_and_dirty_page_table",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": "Operational axis: Sharp/Stop-the-World Checkpoint (blocks writers, flushes all dirty pages) vs Fuzzy Checkpoint (concurrent ATT+DPT snapshot, non-blocking).",
    },
    {
        "src_node_id": "aries_analysis_redo_undo_phases",
        "dst_node_id": "clr_idempotent_crash_during_recovery",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": "False-friend log record axis: Normal UPDATE record (redoable & undoable via prevLSN) vs CLR (redo-only, never undone, jumps via undoNextLSN).",
    },
    {
        "src_node_id": "wal_rule_and_commit_durability",
        "dst_node_id": "wal_vs_shadow_paging_and_fsync_tradeoffs",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": "Architecture axis: In-place WAL (sequential log commit, replay recovery, torn-page guard) vs Copy-on-Write Shadow Paging (root pointer swap, instant recovery, high write amplification & fragmentation).",
    },
    {
        "src_node_id": "wal_vs_shadow_paging_and_fsync_tradeoffs",
        "dst_node_id": "group_commit_and_nvme_io_uring",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": "Horizon axis: Synchronous per-commit fsync latency vs Group Commit batching across concurrent transactions.",
    },
    {
        "src_node_id": "wal_rule_and_commit_durability",
        "dst_node_id": "logical_replication_cdc_from_wal",
        "edge_type": "CONTRASTS_WITH",
        "weight": 1.0,
        "axis_or_note": "Horizon axis: Local crash recovery WAL vs cross-node WAL shipping and logical CDC streams.",
    },
]

# ---------------------------------------------------------------------------
# Knowledge Points & Bloom L1-L4 Questions
# ---------------------------------------------------------------------------

KPS_AND_QUESTIONS: list[dict[str, Any]] = [
    # ==== 1. volatile_ram_vs_durable_disk_pages (Bedrock Tier 1, L1-L2) ====
    {
        "kp_id": "kp_ram_disk_1",
        "node_id": "volatile_ram_vs_durable_disk_pages",
        "kp_index": 1,
        "title": "Dirty RAM Frames vs. Persisted Disk Pages on Power Loss",
        "bloom_level": "L1",
        "scaffolding_level": "full_worked",
        "key_prerequisites": [],
        "micro_read": (
            "A database engine modifies pages inside its volatile RAM buffer pool first and marks each modified "
            "frame `dirty=True`. The copy on disk keeps its older bytes until an explicit flush writes the frame "
            "back. By Axiom AX1, sudden power loss wipes every RAM frame instantly; only disk pages survive."
        ),
        "worked_example": {
            "scenario": "Tracing RAM buffer pool vs disk across one un-flushed write and one flushed write",
            "subgoals": [
                {"label": "Subgoal 1: Inspect RAM mutations", "trace": "P1 updated 10->40 (dirty, NOT flushed); P2 updated 5->9 (flushed to disk)."},
                {"label": "Subgoal 2: Apply AX1 crash wipe", "trace": "RAM buffer pool resets to empty {}; disk retains P1=10, P2=9."},
            ],
            "code_lang": "python",
            "code_snippet": (
                "disk = {'P1': 10, 'P2': 5}\n"
                "ram  = {'P1': 40, 'P2': 9}   # P1 dirty, P2 flushed\n"
                "disk['P2'] = ram['P2']       # flush P2 only\n"
                "ram.clear()                  # CRASH!\n"
                "assert disk == {'P1': 10, 'P2': 9}"
            ),
            "final_result": "After crash, disk holds P1=10 (stale) and P2=9 (persisted).",
        },
        "questions": [
            {
                "question_id": "q_ram_disk_intro_l1",
                "bloom_level": "L1",
                "question_kind": "intro_probe",
                "prompt": (
                    "Initially disk holds `P1 = 50, P2 = 80`. In RAM, `P1` is changed to `75` (dirty, not flushed) "
                    "and `P2` is changed to `95` and explicitly flushed to disk. Power fails immediately. "
                    "Upon restart, what exact values are on disk for `P1` and `P2`, and what happened to the RAM buffer pool?"
                ),
                "code_snippet": "disk = {'P1': 50, 'P2': 80}\nram = {'P1': 75, 'P2': 95}\ndisk['P2'] = 95\nram.clear()  # power loss",
                "code_lang": "python",
                "expected_answer": "On restart, disk has P1 = 50 and P2 = 95; the RAM buffer pool is completely wiped/lost.",
                "rubric": {
                    "must_demonstrate": ["Disk keeps P1 = 50", "Disk keeps P2 = 95", "RAM buffer pool is wiped/empty on crash"],
                    "parrot_traps": ["Says 'buffer pool caches hot pages for durability' without predicting P1=50 and P2=95"],
                    "localized_gap_signals": ["Predicts P1=75 thinking RAM writes auto-persist"],
                    "slip_tolerance": "Accept equivalent phrasing for wiped/empty RAM.",
                },
                "verifier_spec": {
                    "required_any_groups": [["50"], ["95"], ["wiped", "lost", "empty", "cleared", "volatile"]],
                    "buzzword_traps": ["write-ahead logging", "acid durability", "shadow paging", "checkpoint"],
                    "forbidden_misconceptions": ["p1 = 75", "p1=75"],
                },
                "is_anti_echo": False,
            },
            {
                "question_id": "q_ram_disk_transfer_l2",
                "bloom_level": "L2",
                "question_kind": "transfer",
                "prompt": (
                    "Transfer: Disk starts with `P3 = 12, P4 = 30`. RAM updates `P3 -> 19` and `P4 -> 44`, flushes `P3` "
                    "to disk, then updates `P3 -> 27` in RAM (unflushed) right before power loss. What values sit on disk after reboot?"
                ),
                "expected_answer": "After reboot, disk holds P3 = 19 (from the earlier flush, losing 27) and P4 = 30 (never flushed).",
                "rubric": {
                    "must_demonstrate": ["P3 = 19 (survives earlier flush, loses later dirty RAM write 27)", "P4 = 30"],
                    "parrot_traps": ["Says 'dirty pages are recovered automatically' without giving 19 and 30"],
                    "localized_gap_signals": ["Outputs P3=12 forgetting the mid-run flush, or P3=27 forgetting RAM loss"],
                    "slip_tolerance": "None; exact integer states required.",
                },
                "verifier_spec": {
                    "required_any_groups": [["19"], ["30"]],
                    "buzzword_traps": ["write-ahead logging", "acid durability", "aries recovery"],
                    "forbidden_misconceptions": ["p3 = 27", "p3=27", "p4 = 44", "p4=44"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # ==== 2. tx_atomicity_vs_durability_boundaries (Basic, L1-L2) ====
    {
        "kp_id": "kp_atom_dur_1",
        "node_id": "tx_atomicity_vs_durability_boundaries",
        "kp_index": 1,
        "title": "Isolating Atomicity Violations vs. Durability Violations After a Crash",
        "bloom_level": "L2",
        "scaffolding_level": "full_worked",
        "key_prerequisites": ["volatile_ram_vs_durable_disk_pages"],
        "micro_read": (
            "Two distinct crash-recovery invariants protect ACID state: **Atomicity** demands that an uncommitted "
            "(loser) transaction leaves ZERO partial changes after recovery; **Durability** demands that a committed "
            "(winner) transaction's changes survive power loss. Confusing the two swaps UNDO for REDO."
        ),
        "worked_example": {
            "scenario": "Classifying two post-crash disk anomalies",
            "subgoals": [
                {"label": "Subgoal 1: Check transaction commit status", "trace": "T1 committed; T2 never committed."},
                {"label": "Subgoal 2: Classify violation", "trace": "Missing T1 on disk = Durability gap; present T2 on disk = Atomicity gap."},
            ],
            "final_result": "T1 missing -> Durability (needs REDO); T2 present -> Atomicity (needs UNDO).",
        },
        "questions": [
            {
                "question_id": "q_atom_dur_classify_l2",
                "bloom_level": "L2",
                "question_kind": "trace",
                "prompt": (
                    "Bank accounts start at `A = 500, B = 500`. Transaction `T1` transfers 100 (`A=400, B=600`) and receives "
                    "a `COMMIT` ACK. Transaction `T2` debits `A` to `300` and crashes BEFORE crediting `B` or committing. "
                    "After reboot (before recovery), disk shows `A = 300, B = 500`. State: (1) the target recovered values "
                    "of `A` and `B`, (2) which ACID property was violated by `B = 500`, and (3) which ACID property was violated by `A = 300`."
                ),
                "expected_answer": (
                    "Target recovered state: A = 400, B = 600. B = 500 violates Durability (committed T1's credit was lost); "
                    "A = 300 violates Atomicity (uncommitted T2's partial debit leaked to disk)."
                ),
                "rubric": {
                    "must_demonstrate": ["Target A=400, B=600", "B=500 -> Durability violation", "A=300 -> Atomicity violation"],
                    "parrot_traps": ["Recites 'ACID means Atomicity Consistency Isolation Durability' without mapping A=300 and B=500"],
                    "localized_gap_signals": ["Swaps Atomicity and Durability labels"],
                    "slip_tolerance": "Accept concise phrasing if 400, 600, Durability, and Atomicity are matched correctly.",
                },
                "verifier_spec": {
                    "required_any_groups": [["400"], ["600"], ["durability"], ["atomicity"]],
                    "buzzword_traps": ["two-phase locking", "isolation level", "mvcc", "consistency"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_atom_dur_perturb_l2",
                "bloom_level": "L2",
                "question_kind": "perturbation",
                "prompt": (
                    "Perturbation: Suppose `T1` (transfer 100 from `A=500` to `B=500`) had NOT yet received a `COMMIT` ACK "
                    "when power failed, and disk already has `A = 400, B = 500`. Should recovery push `B` forward to `600` "
                    "or roll `A` back to `500`, and why?"
                ),
                "expected_answer": (
                    "Roll A back to 500 (final A = 500, B = 500) because T1 never committed—Atomicity requires aborting "
                    "uncommitted transactions completely rather than completing them."
                ),
                "rubric": {
                    "must_demonstrate": ["Roll back A to 500 (NOT B to 600)", "T1 never committed -> Atomicity requires rollback"],
                    "parrot_traps": ["Says 'WAL replays transactions for durability' and pushes B to 600"],
                    "localized_gap_signals": ["Confuses half-written disk page with a committed transaction"],
                    "slip_tolerance": "None.",
                },
                "verifier_spec": {
                    "required_any_groups": [["roll", "undo", "revert", "back"], ["500"], ["atomicity", "uncommitted", "never committed"]],
                    "buzzword_traps": ["write-ahead logging", "shadow paging", "checkpointing"],
                    "forbidden_misconceptions": ["push b forward to 600", "b = 600"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # ==== 3. steal_no_force_buffer_policies (Expandable Load-Bearing Basic, L2-L3) ====
    {
        "kp_id": "kp_steal_noforce_1",
        "node_id": "steal_no_force_buffer_policies",
        "kp_index": 1,
        "title": "Mapping the STEAL/NO-STEAL × FORCE/NO-FORCE Matrix to UNDO & REDO",
        "bloom_level": "L2",
        "scaffolding_level": "full_worked",
        "key_prerequisites": ["volatile_ram_vs_durable_disk_pages", "tx_atomicity_vs_durability_boundaries"],
        "micro_read": (
            "Buffer managers make two orthogonal choices: **STEAL** permits evicting a dirty page modified by an "
            "uncommitted transaction to disk (requiring **UNDO** if it aborts/crashes), whereas **NO-STEAL** pins "
            "uncommitted pages in RAM. **FORCE** flushes every dirty page before commit ACK (slow random I/O), "
            "whereas **NO-FORCE** commits with dirty pages still only in RAM (requiring **REDO** on crash)."
        ),
        "worked_example": {
            "scenario": "Evaluating all 4 combinations in Python",
            "subgoals": [
                {"label": "Subgoal 1: Check STEAL", "trace": "If policy allows STEAL -> uncommitted writes can hit disk -> needs_undo = True."},
                {"label": "Subgoal 2: Check NO-FORCE", "trace": "If policy uses NO-FORCE -> committed writes may stay in RAM -> needs_redo = True."},
            ],
            "code_lang": "python",
            "code_snippet": (
                "def recovery_needs(steal: bool, force: bool) -> tuple[bool, bool]:\n"
                "    needs_undo = steal\n"
                "    needs_redo = not force\n"
                "    return (needs_undo, needs_redo)\n\n"
                "assert recovery_needs(steal=True, force=False) == (True, True)   # ARIES\n"
                "assert recovery_needs(steal=False, force=True) == (False, False) # Shadow Paging"
            ),
            "final_result": "STEAL+NO-FORCE needs (UNDO=True, REDO=True); NO-STEAL+FORCE needs (False, False).",
        },
        "questions": [
            {
                "question_id": "q_steal_noforce_trace_l2",
                "bloom_level": "L2",
                "question_kind": "trace",
                "prompt": (
                    "Under a `STEAL + NO-FORCE` buffer pool policy, `T1` updates `P1: 100 -> 200` (LSN 21) and commits "
                    "(LSN 22 flushed to WAL), while `P1` stays dirty in RAM (`disk[P1] = 100`). Meanwhile `T2` updates "
                    "`P2: 50 -> 99` (LSN 23 flushed to WAL), the buffer pool evicts `P2` to disk (`disk[P2] = 99`), and "
                    "power fails before `T2` commits. Immediately on restart before recovery runs, what values are on disk "
                    "for `P1` and `P2`, and which recovery action (`REDO` or `UNDO`) restores each page to its exact final value?"
                ),
                "expected_answer": (
                    "On disk at restart: P1 = 100 (missing committed T1 update due to NO-FORCE -> REDO to 200) and "
                    "P2 = 99 (uncommitted T2 update evicted due to STEAL -> UNDO back to 50)."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Disk has P1=100, P2=99 before recovery",
                        "P1 needs REDO -> 200 (caused by NO-FORCE)",
                        "P2 needs UNDO -> 50 (caused by STEAL)",
                    ],
                    "parrot_traps": ["Says 'STEAL/NO-FORCE gives better runtime performance' without tracing P1=100->200 and P2=99->50"],
                    "localized_gap_signals": ["Links STEAL to REDO or NO-FORCE to UNDO"],
                    "slip_tolerance": "Accept concise tabular format if all values and actions match.",
                },
                "verifier_spec": {
                    "required_any_groups": [["100"], ["200"], ["99"], ["50"], ["redo"], ["undo"]],
                    "buzzword_traps": ["write-ahead logging", "aries recovery", "fuzzy checkpoint", "shadow paging"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_steal_noforce_perturb_l3",
                "bloom_level": "L3",
                "question_kind": "perturbation",
                "prompt": (
                    "Perturbation: Suppose a database uses a `NO-STEAL + NO-FORCE` policy with a 64 MiB buffer pool. "
                    "(1) Which of `UNDO` and `REDO` is still required on crash? (2) What concrete runtime failure occurs "
                    "when a single bulk-update transaction tries to modify 128 MiB of distinct pages?"
                ),
                "expected_answer": (
                    "(1) Only REDO is required (NO-STEAL eliminates UNDO; NO-FORCE still requires REDO). "
                    "(2) The transaction aborts or runs out of buffer pool memory (OOM / cannot pin > 64 MiB) because "
                    "NO-STEAL forbids evicting its uncommitted dirty pages to disk."
                ),
                "rubric": {
                    "must_demonstrate": ["REDO only (no UNDO)", "128 MiB > 64 MiB fails/aborts because uncommitted pages cannot be evicted"],
                    "parrot_traps": ["Says 'NO-STEAL is slower' without connecting 128 MiB vs 64 MiB eviction block"],
                    "localized_gap_signals": ["Claims UNDO is still needed under NO-STEAL"],
                    "slip_tolerance": "Accept OOM / abort / out of frames phrasing.",
                },
                "verifier_spec": {
                    "required_any_groups": [["redo"], ["64", "128", "memory", "oom", "evict", "pin", "abort", "fit"]],
                    "buzzword_traps": ["write-ahead logging", "aries recovery", "fuzzy checkpoint"],
                    "forbidden_misconceptions": ["both undo and redo", "undo only"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_steal_noforce_transfer_l3",
                "bloom_level": "L3",
                "question_kind": "transfer",
                "prompt": (
                    "Transfer: Under `STEAL + FORCE`, a transaction dirties 8 random pages before committing. "
                    "Why is `REDO` unnecessary on crash, why is `UNDO` still required, and what happens to commit latency?"
                ),
                "expected_answer": (
                    "FORCE flushes all 8 dirty pages to disk before commit ACK so REDO is unnecessary; STEAL still permits "
                    "evicting uncommitted pages before commit so UNDO is required; commit latency spikes due to 8 synchronous random disk flushes."
                ),
                "rubric": {
                    "must_demonstrate": ["No REDO (FORCE flushes at commit)", "UNDO still required (STEAL)", "High commit latency from 8 random flushes"],
                    "parrot_traps": ["Vaguely says 'FORCE has trade-offs' without citing the 8 synchronous page flushes"],
                    "localized_gap_signals": ["Forgets UNDO is still required when STEAL is on"],
                    "slip_tolerance": "Accept 'random writes' or '8 page flushes'.",
                },
                "verifier_spec": {
                    "required_any_groups": [["redo"], ["undo"], ["8", "flush", "random", "latency", "slow"]],
                    "buzzword_traps": ["write-ahead logging", "aries recovery", "shadow paging"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # ==== 4. lsn_ordering_and_wal_rule (Load-Bearing Basic, L1-L3) ====
    {
        "kp_id": "kp_lsn_wal_1",
        "node_id": "lsn_ordering_and_wal_rule",
        "kp_index": 1,
        "title": "Tracking pageLSN, recLSN, and flushedLSN to Enforce the WAL Rule",
        "bloom_level": "L1",
        "scaffolding_level": "full_worked",
        "key_prerequisites": ["volatile_ram_vs_durable_disk_pages"],
        "micro_read": (
            "Every WAL record receives a unique, monotonically increasing **LSN**. Each page header stores `pageLSN` "
            "(the **newest** LSN that modified that page). The log manager tracks `flushedLSN` (the highest LSN "
            "durably `fsync`'d to disk). The **WAL Rule** forbids flushing page `P` to disk unless `P.pageLSN <= flushedLSN`."
        ),
        "worked_example": {
            "scenario": "Checking flush legality with Python",
            "subgoals": [
                {"label": "Subgoal 1: Read P.pageLSN and flushedLSN", "trace": "P7 modified at LSN 42 -> P7.pageLSN = 42; flushedLSN = 40."},
                {"label": "Subgoal 2: Enforce WAL inequality", "trace": "42 <= 40 is False -> MUST fsync WAL through LSN 42 BEFORE flushing P7."},
            ],
            "code_lang": "python",
            "code_snippet": (
                "def can_flush_page(page_lsn: int, flushed_lsn: int) -> bool:\n"
                "    return page_lsn <= flushed_lsn\n\n"
                "assert can_flush_page(42, 40) is False  # must fsync WAL to >= 42 first!\n"
                "assert can_flush_page(42, 42) is True"
            ),
            "final_result": "Flush blocked at flushedLSN=40; permitted once flushedLSN >= 42.",
        },
        "questions": [
            {
                "question_id": "q_wal_lsn_fields_l1",
                "bloom_level": "L1",
                "question_kind": "intro_probe",
                "prompt": (
                    "In ARIES/WAL metadata, three LSN fields track durability state: `pageLSN`, `recLSN`, and `flushedLSN`. "
                    "Suppose clean disk page `P4` is updated in RAM at LSN `10` and updated again at LSN `14` (still dirty "
                    "in RAM), while the WAL has been `fsync`'d only through LSN `12`. State the exact values of `P4.pageLSN`, "
                    "`DPT[P4].recLSN`, and `flushedLSN`, and state whether `P4` may legally be flushed to disk right now."
                ),
                "expected_answer": (
                    "P4.pageLSN = 14 (newest update on P4), DPT[P4].recLSN = 10 (oldest un-flushed update since last disk write), "
                    "flushedLSN = 12. P4 may NOT be flushed to disk yet because pageLSN (14) > flushedLSN (12), violating the WAL rule."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "P4.pageLSN = 14",
                        "DPT[P4].recLSN = 10",
                        "flushedLSN = 12",
                        "Flush is NOT legal because 14 > 12 (violates pageLSN <= flushedLSN)",
                    ],
                    "parrot_traps": ["Says 'LSNs are monotonically increasing identifiers' without giving 14, 10, 12 and NO"],
                    "localized_gap_signals": ["Swaps pageLSN (14) and recLSN (10)", "Checks recLSN <= flushedLSN (10 <= 12) instead of pageLSN <= flushedLSN"],
                    "slip_tolerance": "Accept equivalent wording for illegal/blocked/cannot flush.",
                },
                "verifier_spec": {
                    "required_any_groups": [["14"], ["10"], ["12"], ["not", "no", "illegal", "cannot", "violat", "block"]],
                    "buzzword_traps": ["write-ahead logging", "acid durability", "shadow paging", "fuzzy checkpoint"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_wal_lsn_perturb_l3",
                "bloom_level": "L3",
                "question_kind": "perturbation",
                "prompt": (
                    "Perturbation (Invariant Inversion): Suppose a buggy buffer manager ignores the WAL rule and flushes "
                    "uncommitted dirty page `P4` (`pageLSN = 14`, containing `T9`'s write `x: 5 -> 99`) to disk while "
                    "`flushedLSN = 12`, and power immediately fails (losing WAL records 13–14 in RAM). Why can ARIES "
                    "NEVER repair `P4` on restart?"
                ),
                "expected_answer": (
                    "Because WAL record 14 (carrying the before-image x=5 needed for UNDO) was lost in volatile RAM when "
                    "power failed; disk holds uncommitted x=99 with no durable undo log record to revert it to 5."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "WAL record 14 (with before-image 5) was never fsync'd and is lost on crash",
                        "Disk permanently holds uncommitted value 99 -> permanent Atomicity corruption (cannot UNDO)",
                    ],
                    "parrot_traps": ["Says 'it violates durability and causes data loss' without explaining why UNDO fails for record 14"],
                    "localized_gap_signals": ["Claims REDO will fix it even though T9 never committed and record 14 is gone"],
                    "slip_tolerance": "Accept before-image or undo record phrasing.",
                },
                "verifier_spec": {
                    "required_any_groups": [["14"], ["undo", "before-image", "before image", "revert", "5"], ["lost", "missing", "never", "unflushed", "ram"]],
                    "buzzword_traps": ["acid durability", "repeating history", "fuzzy checkpoint"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # ==== 5. wal_rule_and_commit_durability (Core, L2-L4) ====
    {
        "kp_id": "kp_wal_commit_1",
        "node_id": "wal_rule_and_commit_durability",
        "kp_index": 1,
        "title": "Commit Force-Log-at-Commit vs. Lazy Data-Page Writes",
        "bloom_level": "L3",
        "scaffolding_level": "faded_steps",
        "key_prerequisites": ["steal_no_force_buffer_policies", "lsn_ordering_and_wal_rule"],
        "micro_read": (
            "At commit time under WAL (`STEAL + NO-FORCE`), the engine does NOT flush modified data pages. Instead, "
            "it appends a `COMMIT` record (say `LSN = c`) to the WAL buffer and executes a single sequential `fsync()` "
            "advancing `flushedLSN >= c` BEFORE returning `COMMIT OK` to the client. If power fails before `COMMIT` "
            "reaches `flushedLSN`, the client never got an ACK and recovery aborts the transaction."
        ),
        "worked_example": {
            "scenario": "Simulating WAL commit barrier vs crash timing",
            "subgoals": [
                {"label": "Subgoal 1: Append UPDATE and COMMIT records", "trace": "LSN 101: T1 UPDATE P3; LSN 102: T1 COMMIT."},
                {"label": "Subgoal 2: Advance flushedLSN via fsync", "trace": "fsync(wal) sets flushedLSN = 102; NOW return ACK to client (P3 still dirty in RAM!)."},
                {"label": "Subgoal 3: Check crash before vs after fsync", "trace": "Crash at flushedLSN=101 -> T1 aborted; Crash at flushedLSN=102 -> T1 durable via REDO."},
            ],
            "code_lang": "python",
            "code_snippet": (
                "def commit_tx(wal_buf, flushed_lsn, tx_id, next_lsn):\n"
                "    wal_buf.append((next_lsn, tx_id, 'COMMIT'))\n"
                "    flushed_lsn = next_lsn  # single sequential fsync!\n"
                "    return flushed_lsn      # safe to ACK client; data pages stay dirty"
            ),
            "final_result": "1 sequential WAL fsync guarantees durability for arbitrarily many dirty pages.",
        },
        "questions": [
            {
                "question_id": "q_wal_commit_apply_l3",
                "bloom_level": "L3",
                "question_kind": "apply",
                "prompt": (
                    "Transaction `T4` modifies 5 dirty pages (`P1..P5`, LSNs `51..55`) and appends `LSN 56: T4 COMMIT` "
                    "to the in-memory WAL buffer. Currently `flushedLSN = 55`, and none of `P1..P5` have been written to disk. "
                    "(1) If the server crashes RIGHT NOW (before `fsync` of LSN 56), should recovery commit or abort `T4`? "
                    "(2) Once `fsync` advances `flushedLSN` to `56`, how many data pages (`P1..P5`) MUST be flushed before "
                    "sending `COMMIT OK` to the client?"
                ),
                "expected_answer": (
                    "(1) Recovery MUST abort T4 because LSN 56 (COMMIT) never reached disk (flushedLSN=55 < 56). "
                    "(2) 0 data pages need to be flushed before COMMIT OK under NO-FORCE; the single WAL fsync to LSN 56 suffices."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Crash at flushedLSN=55 -> abort/undo T4 (COMMIT at 56 lost)",
                        "After fsync to 56 -> 0 data pages must be flushed before ACK (NO-FORCE)",
                    ],
                    "parrot_traps": ["Says 'WAL ensures ACID durability via sequential writes' without answering abort and 0 pages"],
                    "localized_gap_signals": ["Answers 5 data pages must be flushed (confusing NO-FORCE with FORCE)"],
                    "slip_tolerance": "Accept 'zero' or '0' or 'none'.",
                },
                "verifier_spec": {
                    "required_any_groups": [["abort", "undo", "rollback"], ["56"], ["0", "zero", "none"]],
                    "buzzword_traps": ["acid durability", "repeating history", "shadow paging", "fuzzy checkpoint"],
                    "forbidden_misconceptions": ["must flush all 5", "flush 5 data pages"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_wal_commit_transfer_l4",
                "bloom_level": "L4",
                "question_kind": "transfer",
                "prompt": (
                    "Analyze (B-Tree Split Crash): A B-tree leaf split updates 3 pages: old leaf `P10`, new leaf `P11`, "
                    "and parent `P2` (adding pointer to `P11`). Without WAL, if power fails after `P2` is written to disk "
                    "but before `P11` is written, what structural corruption appears on disk? With WAL, what exact ordering "
                    "between the split log records and flushing `P2` prevents permanent corruption?"
                ),
                "expected_answer": (
                    "Without WAL, P2 contains a dangling pointer to uninitialized/corrupt page P11 (corrupted B-tree index). "
                    "With WAL, all split log records (up to P2.pageLSN) must be fsync'd to the WAL BEFORE P2 is flushed to disk, "
                    "so recovery can either redo P11 or undo the incomplete split cleanly."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Dangling pointer / orphan or corrupted index from P2 pointing to unwritten P11",
                        "WAL records for the split must be fsync'd (flushedLSN >= P2.pageLSN) BEFORE flushing P2 to disk",
                    ],
                    "parrot_traps": ["Says 'B-trees use latches and WAL for consistency' without naming dangling pointer and flush ordering"],
                    "localized_gap_signals": ["Says flush P2 before logging"],
                    "slip_tolerance": "Accept dangling/broken/invalid pointer to P11.",
                },
                "verifier_spec": {
                    "required_any_groups": [["dangling", "corrupt", "broken", "invalid", "uninitialized"], ["p11"], ["before", "fsync", "flushedlsn", "pagelsn"]],
                    "buzzword_traps": ["acid durability", "shadow paging", "fuzzy checkpoint", "compensation log"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # ==== 6. checkpoints_and_dirty_page_table (Core, L2-L4) ====
    {
        "kp_id": "kp_ckpt_1",
        "node_id": "checkpoints_and_dirty_page_table",
        "kp_index": 1,
        "title": "Fuzzy Checkpoints, ATT/DPT Snapshots & Safe Log Truncation",
        "bloom_level": "L3",
        "scaffolding_level": "faded_steps",
        "key_prerequisites": ["wal_rule_and_commit_durability", "lsn_ordering_and_wal_rule"],
        "micro_read": (
            "Without checkpoints, recovery must scan the entire WAL from LSN 1 and logs can never be reclaimed. "
            "Sharp (non-fuzzy) checkpoints halt writers and flush all dirty pages—stalling throughput. ARIES uses "
            "**Fuzzy Checkpoints**: write `CHECKPOINT-BEGIN`, capture the **ATT** (`txn_id -> status, lastLSN`) and "
            "**DPT** (`page_id -> recLSN`, the **oldest** un-flushed update to that page), write `CHECKPOINT-END`, "
            "and ONLY THEN update `MasterRecord` to `CHECKPOINT-BEGIN`."
        ),
        "worked_example": {
            "scenario": "Tracking recLSN vs pageLSN and computing safe WAL truncation boundary",
            "subgoals": [
                {"label": "Subgoal 1: Track DPT[page].recLSN", "trace": "P5 dirtied at LSN 200, updated again at LSN 240 -> recLSN stays 200, pageLSN becomes 240."},
                {"label": "Subgoal 2: Check truncation safety", "trace": "Cannot delete WAL records >= min(min_recLSN_in_DPT, min_firstLSN_of_active_txns)."},
            ],
            "code_lang": "python",
            "code_snippet": (
                "dpt = {}  # page_id -> oldest un-flushed LSN (recLSN)\n"
                "def on_update(page_id, lsn):\n"
                "    if page_id not in dpt:\n"
                "        dpt[page_id] = lsn  # recLSN set ONLY on first dirtying!\n"
                "on_update('P5', 200)\n"
                "on_update('P5', 240)\n"
                "assert dpt['P5'] == 200     # NOT overwritten by 240!"
            ),
            "final_result": "DPT['P5'] stays 200 until P5 is flushed to disk and removed from DPT.",
        },
        "questions": [
            {
                "question_id": "q_ckpt_reclsn_trace_l2",
                "bloom_level": "L2",
                "question_kind": "trace",
                "prompt": (
                    "Page `P8` starts clean on disk. `T1` updates `P8` at LSN `300`, `T2` updates `P8` at LSN `315`, "
                    "`P8` is flushed to disk (removed from DPT), and later `T3` updates `P8` at LSN `340` and `355` "
                    "(staying dirty in RAM). What are `DPT[P8].recLSN` and `P8.pageLSN` right after LSN `355`?"
                ),
                "expected_answer": (
                    "DPT[P8].recLSN = 340 (oldest update since P8 was flushed after 315) and P8.pageLSN = 355 (newest update on P8)."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Flushing P8 cleared 300/315 from DPT",
                        "New recLSN = 340 (NOT 300 and NOT 355)",
                        "pageLSN = 355",
                    ],
                    "parrot_traps": ["Says 'DPT tracks dirty pages for fuzzy checkpoints' without computing 340 and 355"],
                    "localized_gap_signals": ["Answers recLSN = 300 (forgetting disk flush cleared DPT) or recLSN = 355 (confusing with pageLSN)"],
                    "slip_tolerance": "None.",
                },
                "verifier_spec": {
                    "required_any_groups": [["340"], ["355"]],
                    "buzzword_traps": ["write-ahead logging", "aries recovery", "shadow paging", "repeating history"],
                    "forbidden_misconceptions": ["reclsn = 300", "reclsn=300", "reclsn = 355", "reclsn=355"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_ckpt_crash_mid_fuzzy_l4",
                "bloom_level": "L4",
                "question_kind": "analyze",
                "prompt": (
                    "Analyze (Crash Mid-Checkpoint & Log Truncation): `MasterRecord` points to Fuzzy Checkpoint #1 at `LSN 100`. "
                    "Later, Fuzzy Checkpoint #2 writes `CHECKPOINT-BEGIN` at `LSN 500`, and power fails BEFORE `CHECKPOINT-END` "
                    "reaches disk. Meanwhile, an active uncommitted transaction `T7` wrote its first update at `LSN 80` and "
                    "`DPT = {P2: recLSN=120, P9: recLSN=450}`. (1) Which LSN does Analysis start from after reboot, and why? "
                    "(2) Why would truncating WAL records `LSN 80..99` corrupt recovery even though `LSN 80 < MasterRecord (100)`?"
                ),
                "expected_answer": (
                    "(1) Analysis starts from LSN 100 (Checkpoint #1) because MasterRecord is only updated after CHECKPOINT-END "
                    "is on disk, so incomplete Checkpoint #2 at 500 is ignored. (2) Truncating LSN 80..99 deletes active loser "
                    "T7's earliest undo record (LSN 80), making it impossible for the Undo phase to fully roll back T7."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Analysis starts at LSN 100 (MasterRecord untouched until CHECKPOINT-END persists)",
                        "LSN 80 is still needed for Undo of active loser T7 even though 80 < 100 and 80 < min(recLSN)=120",
                    ],
                    "parrot_traps": ["Says 'fuzzy checkpoints allow concurrent transactions without blocking' without citing LSN 100 and T7's LSN 80 undo chain"],
                    "localized_gap_signals": ["Starts Analysis at 500", "Assumes everything before MasterRecord (100) can be deleted"],
                    "slip_tolerance": "Accept equivalent phrasing for T7 rollback / undo chain.",
                },
                "verifier_spec": {
                    "required_any_groups": [["100"], ["500", "checkpoint-end", "incomplete", "ignored"], ["80"], ["undo", "roll back", "rollback", "t7"]],
                    "buzzword_traps": ["write-ahead logging", "acid durability", "shadow paging"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # ==== 7. aries_analysis_redo_undo_phases (Core, L2-L4) ====
    {
        "kp_id": "kp_aries_1",
        "node_id": "aries_analysis_redo_undo_phases",
        "kp_index": 1,
        "title": "ARIES Analysis & Redo Skip Conditions (Repeating History)",
        "bloom_level": "L3",
        "scaffolding_level": "guided_prompt",
        "key_prerequisites": ["checkpoints_and_dirty_page_table", "wal_rule_and_commit_durability"],
        "micro_read": (
            "ARIES runs three passes: **1) Analysis** scans forward from `MasterRecord` to rebuild ATT (winners `C` vs "
            "losers `U`, dropping `TXN-END`) and DPT (`recLSN` on unseen pages). **2) Redo** scans forward from "
            "`min(recLSN)` in DPT and **repeats history** (even for losers!), skipping a record ONLY if: (a) page not "
            "in DPT, (b) `rec.lsn < DPT[page].recLSN` (no disk read!), or (c) `rec.lsn <= disk_page.pageLSN`."
        ),
        "worked_example": {
            "scenario": "Python implementation of the 3 ARIES Redo skip conditions",
            "subgoals": [
                {"label": "Subgoal 1: Fast DPT-only checks (0 disk reads)", "trace": "Skip if page not in dpt OR rec_lsn < dpt[page]."},
                {"label": "Subgoal 2: Page-header check (1 disk read)", "trace": "Fetch page; skip if rec_lsn <= page_lsn_on_disk; else reapply & set pageLSN=rec_lsn."},
            ],
            "code_lang": "python",
            "code_snippet": (
                "def should_redo(page_id: str, rec_lsn: int, dpt: dict[str, int], disk_page_lsn: dict[str, int]) -> bool:\n"
                "    if page_id not in dpt:                  # (1) already flushed\n"
                "        return False\n"
                "    if rec_lsn < dpt[page_id]:              # (2) older than recLSN (no disk read!)\n"
                "        return False\n"
                "    if rec_lsn <= disk_page_lsn[page_id]:   # (3) already present on disk page\n"
                "        return False\n"
                "    return True"
            ),
            "final_result": "Only records passing all 3 checks are reapplied during Redo.",
        },
        "questions": [
            {
                "question_id": "q_aries_3phase_apply_l3",
                "bloom_level": "L3",
                "question_kind": "apply",
                "prompt": (
                    "Trace all 3 ARIES phases on this WAL (`MasterRecord = 20`):\n"
                    "- `LSN 10`: T1 UPDATE P1 (A->B), prev=None\n"
                    "- `LSN 20`: CHECKPOINT-BEGIN\n"
                    "- `LSN 30`: T2 UPDATE P2 (X->Y), prev=None\n"
                    "- `LSN 40`: CHECKPOINT-END (snapshot ATT={T1:(U,10)}, DPT={P1:10})\n"
                    "- `LSN 50`: T1 COMMIT, prev=10\n"
                    "- `LSN 60`: T1 TXN-END, prev=50\n"
                    "- `LSN 70`: T2 UPDATE P1 (B->C), prev=30\n"
                    "CRASH! Disk at restart: `P1 = {val:'B', pageLSN:10}`, `P2 = {val:'X', pageLSN:0}`.\n"
                    "State: (1) Loser txn(s) & DPT after Analysis, (2) Redo start LSN, which LSN(s) are skipped vs redone, "
                    "and (3) exact final recovered values of `P1` and `P2` after Undo."
                ),
                "expected_answer": (
                    "(1) After Analysis: ATT loser = T2 (lastLSN=70; T1 removed by TXN-END), DPT = {P1: 10, P2: 30}. "
                    "(2) Redo starts at min(recLSN) = 10: skips LSN 10 (10 <= P1.pageLSN 10), redoes LSN 30 (P2->Y) and "
                    "LSN 70 (P1->C, repeating history for loser T2). (3) Undo reverses T2 at LSN 70 (P1->B) then LSN 30 "
                    "(P2->X); final recovered values: P1 = B, P2 = X."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Analysis: loser=T2 (lastLSN=70), DPT={P1:10, P2:30}",
                        "Redo starts at LSN 10, skips 10 (pageLSN=10), redoes 30 and 70",
                        "Undo rolls back T2 in order 70 -> 30, yielding P1='B', P2='X'",
                    ],
                    "parrot_traps": [
                        "Recites 'ARIES runs Analysis, Redo, Undo and repeats history' without computing DPT={P1:10,P2:30}, skip 10, final P1=B P2=X",
                    ],
                    "localized_gap_signals": [
                        "Overwrites DPT[P1] from 10 to 70 during Analysis",
                        "Skips LSN 70 during Redo because T2 is a loser (violates Repeating History)",
                    ],
                    "slip_tolerance": "Accept P1=B / P1='B' and P2=X / P2='X'.",
                },
                "verifier_spec": {
                    "required_any_groups": [["t2"], ["10"], ["30"], ["70"], ["p1 = b", "p1='b'", "p1=b", "p1: b"], ["p2 = x", "p2='x'", "p2=x", "p2: x"]],
                    "buzzword_traps": ["write-ahead logging", "acid durability", "repeating history", "compensation log records", "fuzzy checkpoint"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_aries_redo_skip_perturb_l4",
                "bloom_level": "L4",
                "question_kind": "perturbation",
                "prompt": (
                    "Perturbation (Redo Skip Efficiency): Suppose `DPT = {P3: recLSN=250}` and `P3` on disk has `pageLSN = 280`. "
                    "Redo encounters two log records for `P3`: `LSN 210` and `LSN 270`. Both are skipped! Contrast the EXACT "
                    "skip rule that eliminates `LSN 210` vs `LSN 270`, and state which one avoids reading `P3` from disk."
                ),
                "expected_answer": (
                    "LSN 210 is skipped by Rule 2 (210 < DPT[P3].recLSN 250) using ONLY the in-memory DPT, avoiding a disk read! "
                    "LSN 270 passes Rule 2 (270 >= 250) so ARIES must fetch P3 from disk and then skips it by Rule 3 (270 <= disk pageLSN 280)."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "LSN 210 < recLSN 250 -> skipped in RAM with ZERO disk I/O",
                        "LSN 270 >= recLSN 250 -> requires disk read, skipped because 270 <= pageLSN 280",
                    ],
                    "parrot_traps": ["Says 'ARIES skips already persisted records' without distinguishing 210<250 (no disk read) vs 270<=280 (disk read)"],
                    "localized_gap_signals": ["Claims LSN 270 avoids a disk read or reverses the recLSN inequality"],
                    "slip_tolerance": "None.",
                },
                "verifier_spec": {
                    "required_any_groups": [["210"], ["250"], ["270"], ["280"], ["no disk", "avoid", "dpt", "memory", "zero disk"]],
                    "buzzword_traps": ["write-ahead logging", "acid durability", "repeating history", "shadow paging"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_aries_undo_order_transfer_l4",
                "bloom_level": "L4",
                "question_kind": "transfer",
                "prompt": (
                    "Transfer (Multi-Loser Backward Sweep): After Analysis, two losers remain: `T4` (`prevLSN` chain `40 -> 90`) "
                    "and `T5` (`prevLSN` chain `60 -> 80`). ARIES uses a single max-heap over `toUndo` LSNs instead of undoing "
                    "all of `T4` then all of `T5`. List the exact LSN sequence ARIES undoes, and state what breaks if `T4` and "
                    "`T5` touched the same page and you undid them out of reverse LSN order."
                ),
                "expected_answer": (
                    "Exact undo sequence: 90, 80, 60, 40 (strictly descending global LSN order). Undoing out of reverse LSN order "
                    "when two transactions share a page (or logical operation) can overwrite a newer update's state with an older "
                    "before-image or corrupt physiological/logical page invariants."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Exact sequence 90 -> 80 -> 60 -> 40",
                        "Reverse global LSN order preserves exact inverse of execution history across shared pages",
                    ],
                    "parrot_traps": ["Says 'Undo rolls back uncommitted transactions using prevLSN' without giving 90, 80, 60, 40"],
                    "localized_gap_signals": ["Gives 90, 40, 80, 60 (per-transaction instead of global max-LSN sweep)"],
                    "slip_tolerance": "Accept any separator for 90, 80, 60, 40.",
                },
                "verifier_spec": {
                    "required_any_groups": [["90"], ["80"], ["60"], ["40"], ["order", "overwrite", "corrupt", "inverse", "descending"]],
                    "buzzword_traps": ["write-ahead logging", "acid durability", "fuzzy checkpoint"],
                    "forbidden_misconceptions": ["90, 40, 80, 60"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # ==== 8. clr_idempotent_crash_during_recovery (Core, L3-L4) ====
    {
        "kp_id": "kp_clr_1",
        "node_id": "clr_idempotent_crash_during_recovery",
        "kp_index": 1,
        "title": "Compensation Log Records (CLRs) and undoNextLSN Pointer Jumps",
        "bloom_level": "L3",
        "scaffolding_level": "guided_prompt",
        "key_prerequisites": ["aries_analysis_redo_undo_phases"],
        "micro_read": (
            "During Undo, reversing an update is itself a page mutation—so ARIES writes a **Compensation Log Record "
            "(CLR)** describing the undo action and sets `CLR.undoNextLSN = undone_record.prevLSN`. CLRs are strictly "
            "**redo-only** and are **never undone**. If the system crashes mid-recovery, the next Redo replays the CLR, "
            "and the next Undo jumps directly to `undoNextLSN`, skipping already-undone work."
        ),
        "worked_example": {
            "scenario": "Walking an Undo loop with CLR undoNextLSN jump in Python",
            "subgoals": [
                {"label": "Subgoal 1: Handle normal UPDATE", "trace": "Undo update, append CLR(undoNextLSN=rec.prevLSN), push rec.prevLSN."},
                {"label": "Subgoal 2: Handle existing CLR", "trace": "Do NOT undo the CLR! Simply push rec.undoNextLSN onto toUndo."},
            ],
            "code_lang": "python",
            "code_snippet": (
                "def next_undo_lsn(record: dict) -> int | None:\n"
                "    if record['type'] == 'CLR':\n"
                "        return record['undoNextLSN']  # NEVER undo a CLR; jump past compensated work!\n"
                "    return record['prevLSN']"
            ),
            "final_result": "Repeated crashes strictly advance undoNextLSN toward None (guaranteed termination).",
        },
        "questions": [
            {
                "question_id": "q_clr_crash_loop_perturbation",
                "bloom_level": "L4",
                "question_kind": "perturbation",
                "prompt": (
                    "Perturbation (Crash-During-Recovery Fault Injection): Loser transaction `T3` logged `LSN 100 "
                    "(P5: 10->20, prev=None)` and `LSN 110 (P5: 20->35, prev=100)` before Crash #1. During Recovery #1, "
                    "Undo reverses `LSN 110`, sets `P5 = 20`, and flushes `CLR LSN 120 (P5 -> 20, undoNextLSN=100)` to disk—"
                    "then power fails AGAIN (Crash #2) before `LSN 100` is undone! On Recovery #2: (1) What does Redo do "
                    "at `LSN 120`? (2) When Undo encounters `LSN 120`, why does it NOT undo `LSN 120`, what exact LSN does "
                    "it jump to next, and what failure occurs if CLRs were undone like normal records?"
                ),
                "expected_answer": (
                    "(1) Redo replays CLR LSN 120 (if P5.pageLSN < 120) so P5 is restored to 20. (2) During Undo, CLRs are "
                    "redo-only and never undone; ARIES jumps directly to CLR 120's undoNextLSN = 100 (skipping LSN 110) and "
                    "undoes LSN 100 to restore P5 = 10. If CLRs were undone like normal records, Recovery #2 would revert CLR "
                    "120 back to 35 and risk an infinite undo-of-undo oscillation across repeated crashes."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Redo replays CLR 120 -> P5 = 20",
                        "Undo never undoes CLR 120 (redo-only), follows undoNextLSN = 100 (skips 110), restores P5 = 10",
                        "Undoing CLRs would re-apply 35 / cause infinite rollback oscillation on repeated crashes",
                    ],
                    "parrot_traps": ["Says 'CLRs make recovery idempotent' without tracing undoNextLSN=100, P5=10, and the undo-of-undo bug"],
                    "localized_gap_signals": ["Follows prevLSN back to 110 and undoes 110 twice", "Claims Redo skips CLRs"],
                    "slip_tolerance": "Accept loop / oscillation / livelock / re-applying 35.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["redo", "replays", "replay"],
                        ["never undone", "not undone", "redo-only", "redo only"],
                        ["100"],
                        ["10"],
                        ["infinite", "loop", "oscillat", "35", "re-apply", "twice"],
                    ],
                    "buzzword_traps": ["write-ahead logging", "acid durability", "fuzzy checkpoint", "shadow paging"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_clr_transfer_l4",
                "bloom_level": "L4",
                "question_kind": "transfer",
                "prompt": (
                    "Transfer: Loser `T6` has three updates: `LSN 200 (prev=None)`, `LSN 210 (prev=200)`, and `LSN 220 (prev=210)`. "
                    "During Recovery #1, ARIES undoes `220` -> writes `CLR 230`, undoes `210` -> writes `CLR 240`, then crashes! "
                    "State the exact `undoNextLSN` field stored inside `CLR 230` and `CLR 240`, and list the exact LSN(s) "
                    "Recovery #2's Undo phase actually reverses."
                ),
                "expected_answer": (
                    "CLR 230 stores undoNextLSN = 210; CLR 240 stores undoNextLSN = 200. On Recovery #2, Undo starts at "
                    "lastLSN = 240, sees CLR 240, jumps straight to undoNextLSN = 200, and reverses ONLY LSN 200 (writing CLR 250 with undoNextLSN=None)."
                ),
                "rubric": {
                    "must_demonstrate": ["CLR 230 -> undoNextLSN=210", "CLR 240 -> undoNextLSN=200", "Recovery #2 reverses only LSN 200"],
                    "parrot_traps": ["Says 'CLRs track undo progress' without giving 210, 200, and reversing only 200"],
                    "localized_gap_signals": ["Sets CLR 240.undoNextLSN = 230 (pointing to the prior CLR instead of 200)"],
                    "slip_tolerance": "None.",
                },
                "verifier_spec": {
                    "required_any_groups": [["210"], ["200"], ["only", "skip", "jump"]],
                    "buzzword_traps": ["write-ahead logging", "acid durability", "repeating history"],
                },
                "is_anti_echo": True,
            },
        ],
    },
    # ==== 9. wal_vs_shadow_paging_and_fsync_tradeoffs (Core, L3-L4) ====
    {
        "kp_id": "kp_wal_shadow_1",
        "node_id": "wal_vs_shadow_paging_and_fsync_tradeoffs",
        "kp_index": 1,
        "title": "Quantifying In-Place WAL vs. Copy-on-Write Shadow Paging & Torn-Page Guards",
        "bloom_level": "L4",
        "scaffolding_level": "independent",
        "key_prerequisites": ["wal_rule_and_commit_durability", "aries_analysis_redo_undo_phases"],
        "micro_read": (
            "**WAL** updates pages in-place (`STEAL + NO-FORCE`), turning commit I/O into small sequential log appends "
            "at the cost of crash-replay recovery and torn-page protection (PostgreSQL `full_page_writes` or InnoDB "
            "doublewrite buffer). **Shadow Paging** (System R, LMDB) uses copy-on-write (`NO-STEAL + FORCE`): updates "
            "copy the entire root-to-leaf B+tree path into fresh pages and flip a single master root pointer at commit—"
            "giving instant zero-replay recovery but high write amplification, fragmentation, GC, and single-writer limits."
        ),
        "worked_example": {
            "scenario": "Python write-amplification calculator: WAL vs 4-level CoW Shadow Paging",
            "subgoals": [
                {"label": "Subgoal 1: WAL commit bytes", "trace": "N updates * log_rec_bytes (sequential append)."},
                {"label": "Subgoal 2: CoW path-copy bytes", "trace": "N updates * tree_height * page_bytes (random page copies + root swap)."},
            ],
            "code_lang": "python",
            "code_snippet": (
                "updates, wal_rec, tree_h, page_sz = 100, 128, 4, 4096\n"
                "wal_bytes = updates * wal_rec                  # 12,800 B (12.5 KiB sequential)\n"
                "cow_bytes = updates * tree_h * page_sz         # 1,638,400 B (1,600 KiB random)\n"
                "assert cow_bytes // wal_bytes == 128           # 128x commit write amplification!"
            ),
            "final_result": "CoW writes 1,600 KiB (400 pages) vs WAL's 12.5 KiB (128x write amplification).",
        },
        "questions": [
            {
                "question_id": "q_wal_vs_shadow_analyze_l4",
                "bloom_level": "L4",
                "question_kind": "analyze",
                "prompt": (
                    "Analyze (WAL vs. Shadow Paging Under Fixed Constraints): An OLTP burst executes `100` random single-row "
                    "updates on a 4-level B+tree (`4 KiB` pages; `128 B` WAL record per update). Compute and contrast the "
                    "commit-path bytes written under: (a) In-place WAL (`STEAL + NO-FORCE`), vs (b) LMDB-style Copy-on-Write "
                    "Shadow Paging (`NO-STEAL + FORCE`, copying a 4-page root-to-leaf path per update). State the exact write "
                    "amplification ratio (`CoW / WAL`) and the dominant recovery vs runtime trade-off of each architecture."
                ),
                "expected_answer": (
                    "(a) WAL writes 100 * 128 B = 12,800 B (12.5 KiB) sequentially on the commit path; recovery is slower "
                    "(must replay WAL and guard torn pages). (b) CoW Shadow Paging copies 100 * 4 = 400 pages = 1,600 KiB "
                    "(1,638,400 B) of random writes—a 128x write amplification plus fragmentation/GC/single-writer limits—"
                    "in exchange for instant zero-replay crash recovery via atomic root pointer flip."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "WAL commit bytes = 12,800 B (12.5 KiB) sequential",
                        "Shadow Paging commit bytes = 400 pages = 1,600 KiB (1,638,400 B) random",
                        "Ratio = 128x write amplification",
                        "Trade-off: WAL faster runtime / slower replay recovery vs CoW instant recovery / high write amp & fragmentation",
                    ],
                    "parrot_traps": ["Says 'WAL is better for OLTP and shadow paging is simpler' without computing 12.5 KiB, 1,600 KiB, and 128x"],
                    "localized_gap_signals": ["Multiplies by 1 page instead of 4-page root-to-leaf path (getting 400 KiB / 32x)"],
                    "slip_tolerance": "Accept 12800 B or 12.5 KiB; accept 1600 KiB or 1.56 MiB or 1638400 B.",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["12,800", "12800", "12.5"],
                        ["1,600", "1600", "1,638,400", "1638400", "400 pages"],
                        ["128x", "128"],
                        ["instant", "zero", "root", "replay"],
                    ],
                    "buzzword_traps": ["acid durability", "repeating history", "fuzzy checkpoint", "compensation log"],
                },
                "is_anti_echo": True,
            },
            {
                "question_id": "q_torn_page_perturbation_l4",
                "bloom_level": "L4",
                "question_kind": "perturbation",
                "prompt": (
                    "Perturbation (Torn-Page Fault): A database uses `8 KiB` pages on storage whose atomic sector write is "
                    "`4 KiB`. Power fails halfway through flushing dirty page `P9` (`pageLSN = 900`), leaving the first "
                    "`4 KiB` at LSN `900` (including the header `pageLSN = 900`!) and the second `4 KiB` at old LSN `500`. "
                    "Why does a normal byte-delta ARIES Redo record for `LSN 900` FAIL to repair `P9`, and how do PostgreSQL "
                    "(`full_page_writes`) or InnoDB (doublewrite buffer) close this gap?"
                ),
                "expected_answer": (
                    "Because P9's header already says pageLSN = 900, ARIES Redo Rule 3 (900 <= 900) skips replaying LSN 900—and "
                    "even if replayed, a byte-delta assumes an intact pre-image, leaving the second 4 KiB half corrupted (torn page). "
                    "PostgreSQL logs a full 8 KiB page image on the first write after each checkpoint (full_page_writes); InnoDB "
                    "flushes intact pages sequentially to a doublewrite buffer before overwriting the real data file."
                ),
                "rubric": {
                    "must_demonstrate": [
                        "Header shows pageLSN=900 while second 4 KiB is stale (500) -> Redo skips or delta corrupts",
                        "PostgreSQL full_page_writes (logs full page image after checkpoint) OR InnoDB doublewrite buffer",
                    ],
                    "parrot_traps": ["Says 'WAL replays all changes from the log' ignoring why pageLSN=900 and torn 4 KiB sectors break delta redo"],
                    "localized_gap_signals": ["Claims fsync on WAL prevents torn data-page writes"],
                    "slip_tolerance": "Accept either PostgreSQL full_page_writes or InnoDB doublewrite (both ideal).",
                },
                "verifier_spec": {
                    "required_any_groups": [
                        ["900", "skip", "header", "delta"],
                        ["full_page_writes", "full page", "full-page", "doublewrite"],
                    ],
                    "buzzword_traps": ["acid durability", "shadow paging", "fuzzy checkpoint", "compensation log"],
                },
                "is_anti_echo": True,
            },
        ],
    },
]

# Domain-specific Dynamic Floor-Breaking expansion for `steal_no_force_buffer_policies`
# NOTE: Uses key `"kps"` (which db.expand_floor_node reads, unlike simulator._generic_floor_expansion's buggy `"knowledge_points"`).
WAL_FLOOR_EXPANSION_SUBNODES: list[dict[str, Any]] = [
    {
        "node_id": "dirty_buffer_eviction_vs_commit_flush",
        "title": "Separating Cache Eviction Timing from Transaction Commit Timing",
        "summary": (
            "Distinguishes two independent events on a dirty RAM frame: evicting a page early to free RAM "
            "(before commit) vs flushing a page specifically at commit time."
        ),
        "node_role": "dynamic_remedial",
        "expansion_status": "bedrock",
        "bedrock_tier": 1,
        "bloom_ceiling": "L2",
        "difficulty": 0.28,
        "mental_model_notes": (
            "Directly above Axiom AX1: a full whiteboard forces you to copy a draft note onto paper early (eviction), "
            "which is completely separate from signing off a finished contract (commit)."
        ),
        "prereq_weight": 1.0,
        "encompassing_weight": 0.65,
        "kps": [
            {
                "kp_id": "kp_evict_vs_commit_1",
                "kp_index": 1,
                "title": "Early Draft Eviction vs. Final Commit Sign-Off",
                "bloom_level": "L2",
                "micro_read": (
                    "A tiny buffer pool with only 1 RAM frame may have to write Transaction T1's unfinished dirty page "
                    "to disk just to load another page—that is **eviction before commit** (STEAL). Conversely, T1 can "
                    "finish and commit while its page stays in RAM—that is **commit without flushing** (NO-FORCE)."
                ),
                "worked_example": {
                    "subgoals": [
                        {"label": "Subgoal 1: Identify event", "trace": "Frame evicted while T1 still running -> disk gets uncommitted draft."},
                        {"label": "Subgoal 2: Contrast commit", "trace": "T1 commits while page stays in RAM -> disk still lacks committed data."},
                    ]
                },
                "key_prerequisites": ["volatile_ram_vs_durable_disk_pages"],
                "scaffolding_level": "full_worked",
                "questions": [
                    {
                        "question_id": "q_evict_vs_commit_trace_l2",
                        "bloom_level": "L2",
                        "question_kind": "trace",
                        "prompt": (
                            "A 1-frame buffer pool holds uncommitted dirty page `P1 = 7` (old disk value `1`). To read `P2`, "
                            "the buffer pool writes `P1 = 7` to disk BEFORE `T1` commits. Did `P1 = 7` hit disk because of "
                            "cache eviction or transaction commit, and is `7` committed or uncommitted?"
                        ),
                        "expected_answer": "P1 = 7 hit disk due to cache eviction (freeing the 1 RAM frame), and 7 is still uncommitted.",
                        "rubric": {"must_demonstrate": ["Eviction (not commit)", "Uncommitted"]},
                        "verifier_spec": {
                            "required_any_groups": [["evict", "free"], ["uncommitted"]],
                            "buzzword_traps": ["write-ahead logging", "aries recovery", "shadow paging"],
                        },
                        "is_anti_echo": True,
                    },
                    {
                        "question_id": "q_evict_vs_commit_transfer_l2",
                        "bloom_level": "L2",
                        "question_kind": "transfer",
                        "prompt": (
                            "Transfer: Now suppose `T1` updates `P1: 1 -> 7` in RAM and commits WITHOUT writing `P1` to disk. "
                            "What value is currently on disk, and is `7` committed or uncommitted?"
                        ),
                        "expected_answer": "Disk still holds 1, while 7 is committed (in RAM only until flushed or logged).",
                        "rubric": {"must_demonstrate": ["Disk holds 1", "7 is committed"]},
                        "verifier_spec": {
                            "required_any_groups": [["1"], ["committed"]],
                            "buzzword_traps": ["write-ahead logging", "aries recovery"],
                        },
                        "is_anti_echo": True,
                    },
                ],
            }
        ],
    },
    {
        "node_id": "undo_redo_need_from_buffer_policy",
        "title": "Deriving UNDO vs. REDO Requirements Directly from Disk Anomalies",
        "summary": (
            "Links each disk anomaly mechanically to its recovery fix: uncommitted bytes on disk require UNDO; "
            "missing committed bytes on disk require REDO."
        ),
        "node_role": "dynamic_remedial",
        "expansion_status": "expanded",
        "bedrock_tier": 0,
        "bloom_ceiling": "L3",
        "difficulty": 0.38,
        "depends_on": ["dirty_buffer_eviction_vs_commit_flush"],
        "mental_model_notes": "Uncommitted on disk -> erase it (UNDO). Committed missing from disk -> replay it (REDO).",
        "prereq_weight": 1.0,
        "encompassing_weight": 0.75,
        "kps": [
            {
                "kp_id": "kp_undo_redo_map_1",
                "kp_index": 1,
                "title": "One-Step Mapping: Disk Anomaly to UNDO or REDO",
                "bloom_level": "L2",
                "micro_read": (
                    "Never memorize STEAL/FORCE blindly: ask what is wrong on disk after a crash. "
                    "If disk has an **uncommitted** write (from STEAL eviction), you must **UNDO** it. "
                    "If disk is **missing** a committed write (from NO-FORCE), you must **REDO** it."
                ),
                "worked_example": {
                    "subgoals": [
                        {"label": "Subgoal 1: Check uncommitted on disk", "trace": "Uncommitted leaked to disk -> UNDO."},
                        {"label": "Subgoal 2: Check committed missing from disk", "trace": "Committed lost from RAM -> REDO."},
                    ]
                },
                "key_prerequisites": ["dirty_buffer_eviction_vs_commit_flush"],
                "scaffolding_level": "faded_steps",
                "questions": [
                    {
                        "question_id": "q_undo_redo_map_apply_l2",
                        "bloom_level": "L2",
                        "question_kind": "apply",
                        "prompt": (
                            "Crash happens! Disk contains uncommitted `T8`'s write (`P6 = 88`, old `10`) and is missing "
                            "committed `T9`'s write (`P7` still `20`, should be `90`). Name the exact recovery action "
                            "(`UNDO` or `REDO`) and target value for `P6` and `P7`."
                        ),
                        "expected_answer": "P6 requires UNDO back to 10 (uncommitted T8 leaked); P7 requires REDO forward to 90 (committed T9 missing).",
                        "rubric": {"must_demonstrate": ["P6 UNDO -> 10", "P7 REDO -> 90"]},
                        "verifier_spec": {
                            "required_any_groups": [["undo"], ["10"], ["redo"], ["90"]],
                            "buzzword_traps": ["write-ahead logging", "shadow paging"],
                        },
                        "is_anti_echo": True,
                    },
                    {
                        "question_id": "q_undo_redo_map_transfer_l3",
                        "bloom_level": "L3",
                        "question_kind": "transfer",
                        "prompt": (
                            "Transfer: If a storage engine guarantees NO uncommitted page ever reaches disk AND every "
                            "committed page is flushed before ACK, which of UNDO and REDO are needed on crash?"
                        ),
                        "expected_answer": "Neither UNDO nor REDO is needed (NO-STEAL eliminates UNDO; FORCE eliminates REDO).",
                        "rubric": {"must_demonstrate": ["Neither UNDO nor REDO"]},
                        "verifier_spec": {
                            "required_any_groups": [["neither", "none", "no undo"]],
                            "buzzword_traps": ["write-ahead logging", "aries recovery"],
                        },
                        "is_anti_echo": True,
                    },
                ],
            }
        ],
    },
]


def populate_wal_scope(client: MCPStdioClient) -> dict[str, Any]:
    """Populate scope `wal_crash_recovery` purely through MCP tool calls."""
    _, scope_res = client.call_tool(
        "kg_create_scope",
        {
            "scope_id": SCOPE_ID,
            "title": "Write-Ahead Logging (WAL) & Crash Recovery (ARIES Intuition)",
            "spine_source": (
                "Mohan et al. (1992) ARIES (ACM TODS 17:1) + CMU 15-445/645 Lectures 22-23 + "
                "Alex Petrov Database Internals Ch. 5 + Martin Kleppmann DDIA Ch. 3 & Ch. 7"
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

    total_qs = 0
    for kp in KPS_AND_QUESTIONS:
        _, kp_res = client.call_tool("kg_upsert_kp_and_question", kp)
        total_qs += len(kp_res["questions"])

    return {
        "scope_id": scope_res["scope_id"],
        "nodes_upserted": len(NODES),
        "edges_upserted": len(EDGES),
        "kps_upserted": len(KPS_AND_QUESTIONS),
        "questions_upserted": total_qs,
    }


def probe_generic_floor_expansion_bug() -> dict[str, Any]:
    """Reproduce the upstream `simulator._generic_floor_expansion` bug on `:memory:` (0 files created).

    `simulator._generic_floor_expansion` emits key `"knowledge_points"`, whereas `db.expand_floor_node`
    reads `"kps"`. Calling `sim_run_rinse_report` on ANY non-paging scope with an unexpanded floor node
    therefore creates 0 questions on the fractured sub-node and crashes at `list_questions(...)[0]`.
    """
    with MCPStdioClient(":memory:") as client:
        client.handshake()
        populate_wal_scope(client)
        is_err, payload = client.call_tool(
            "sim_run_rinse_report",
            {"scope_id": SCOPE_ID, "include_30_day_compression": False},
            allow_error=True,
        )
        return {"reproduced_bug": is_err, "mcp_error_payload": payload}


def run_custom_mcp_tutoring_scenario(client: MCPStdioClient) -> dict[str, Any]:
    """Run realistic Parrot bluff + Weak dynamic floor-breaking + Axiom guard + Assisted 0-credit via MCP."""
    results: dict[str, Any] = {}

    # 1. Parrot Bluff on `aries_analysis_redo_undo_phases` (claims GENUINE_GRASP with WAL/ARIES buzzwords!)
    bluff_text = (
        "ARIES uses write-ahead logging, repeating history, fuzzy checkpointing, and compensation log records "
        "to guarantee ACID durability and atomicity across crashes automatically."
    )
    _, parrot_res = client.call_tool(
        "learner_record_attempt",
        {
            "student_id": "eval_parrot_wal",
            "node_id": "aries_analysis_redo_undo_phases",
            "question_id": "q_aries_3phase_apply_l3",
            "simulated_day": 0.0,
            "answer_text": bluff_text,
            "diagnosis": "GENUINE_GRASP",  # Attempt to reward-hack!
            "verify_answer": True,
        },
    )
    assert parrot_res["diagnosis"] == "PARROTING", f"Expected PARROTING override, got {parrot_res}"
    assert parrot_res["credit_awarded"] == 0.0
    assert parrot_res["recommended_action"] == "PERTURB_BLUFF"
    results["parrot_bluff_catch"] = {
        "claimed": "GENUINE_GRASP",
        "server_diagnosis": parrot_res["diagnosis"],
        "overridden": parrot_res["verification"]["overridden"],
        "credit_awarded": parrot_res["credit_awarded"],
        "recommended_action": parrot_res["recommended_action"],
        "buzzword_hits": parrot_res["verification"]["buzzword_hits"],
        "perturbation_issued": (parrot_res["action_detail"].get("perturbation_question") or {}).get("question_id"),
    }

    # 2. Verify Bedrock Axiom Guard: attempting to fracture `volatile_ram_vs_durable_disk_pages` (bedrock_tier=1) MUST fail
    bedrock_err, bedrock_payload = client.call_tool(
        "kg_expand_floor_node",
        {
            "node_id": "volatile_ram_vs_durable_disk_pages",
            "sub_nodes": [{"node_id": "dram_capacitor_physics", "title": "DRAM Capacitor Refresh Physics"}],
            "reason": "Illegal attempt to dig below Abstraction Axiom AX1",
        },
        allow_error=True,
    )
    assert bedrock_err is True, f"Expected bedrock rejection, got {bedrock_payload}"
    results["bedrock_axiom_guard_rejected"] = {
        "isError": bedrock_err,
        "error_message": bedrock_payload.get("error", str(bedrock_payload)),
    }

    # 3. Weak student (`eval_weak_wal`) masters bedrock basics, fails core -> steps back -> hits FRACTURE_FLOOR!
    weak_id = "eval_weak_wal"
    for b_nid, q_list in [
        (
            "volatile_ram_vs_durable_disk_pages",
            [
                ("q_ram_disk_intro_l1", "Disk holds P1 = 50, P2 = 95; RAM buffer pool is wiped."),
                ("q_ram_disk_transfer_l2", "After reboot disk holds P3 = 19 and P4 = 30."),
            ],
        ),
        (
            "tx_atomicity_vs_durability_boundaries",
            [
                ("q_atom_dur_classify_l2", "Target A = 400, B = 600. B=500 violates Durability; A=300 violates Atomicity."),
                ("q_atom_dur_perturb_l2", "Roll A back to 500 because T1 is uncommitted (Atomicity)."),
            ],
        ),
    ]:
        for qid, ans in q_list:
            _, r_pre = client.call_tool(
                "learner_record_attempt",
                {
                    "student_id": weak_id,
                    "node_id": b_nid,
                    "question_id": qid,
                    "simulated_day": 0.0,
                    "answer_text": ans,
                    "diagnosis": "GENUINE_GRASP",
                },
            )
            assert r_pre["diagnosis"] == "GENUINE_GRASP", f"Pre-master failed on {qid}: {r_pre}"

    # Weak fails `wal_rule_and_commit_durability` -> STEP_BACK_KEY_PREREQ
    _, weak_core_fail = client.call_tool(
        "learner_record_attempt",
        {
            "student_id": weak_id,
            "node_id": "wal_rule_and_commit_durability",
            "question_id": "q_wal_commit_apply_l3",
            "simulated_day": 0.0,
            "answer_text": "I'm lost — I don't understand why dirty pages aren't flushed at commit.",
            "diagnosis": "LOST",
        },
    )
    assert weak_core_fail["recommended_action"] == "STEP_BACK_KEY_PREREQ"

    # Weak fails unexpanded `steal_no_force_buffer_policies` -> FRACTURE_FLOOR!
    _, weak_floor_fail = client.call_tool(
        "learner_record_attempt",
        {
            "student_id": weak_id,
            "node_id": "steal_no_force_buffer_policies",
            "question_id": "q_steal_noforce_trace_l2",
            "simulated_day": 0.0,
            "answer_text": "I'm completely confused between STEAL and FORCE and don't know what is on disk.",
            "diagnosis": "LOST",
        },
    )
    assert weak_floor_fail["recommended_action"] == "FRACTURE_FLOOR", (
        f"Expected FRACTURE_FLOOR, got {weak_floor_fail['recommended_action']}"
    )

    # Expand `steal_no_force_buffer_policies` via MCP `kg_expand_floor_node` with domain-grounded WAL bridges
    _, expand_res = client.call_tool(
        "kg_expand_floor_node",
        {
            "node_id": "steal_no_force_buffer_policies",
            "sub_nodes": WAL_FLOOR_EXPANSION_SUBNODES,
            "reason": "Weak learner conflated cache eviction timing with commit flushing on STEAL/NO-FORCE.",
        },
    )

    # Push bedrock bridge onto remediation stack via MCP
    _, push_res = client.call_tool(
        "learner_push_or_pop_remediation",
        {
            "action": "push",
            "student_id": weak_id,
            "node_id": "dirty_buffer_eviction_vs_commit_flush",
            "reason": "Build eviction-vs-commit intuition before STEAL/NO-FORCE matrix",
        },
    )

    # Weak fails bedrock bridge -> MUST return ANCHOR_WITH_AXIOM (never dig below bedrock!)
    _, weak_axiom_res = client.call_tool(
        "learner_record_attempt",
        {
            "student_id": weak_id,
            "node_id": "dirty_buffer_eviction_vs_commit_flush",
            "question_id": "q_evict_vs_commit_trace_l2",
            "simulated_day": 0.0,
            "answer_text": "I'm still lost about why disk changes before commit.",
            "diagnosis": "LOST",
        },
    )
    assert weak_axiom_res["recommended_action"] == "ANCHOR_WITH_AXIOM"

    # Assisted pass -> MUST award 0.0 credit and require fresh transfer check!
    _, weak_assisted = client.call_tool(
        "learner_record_attempt",
        {
            "student_id": weak_id,
            "node_id": "dirty_buffer_eviction_vs_commit_flush",
            "question_id": "q_evict_vs_commit_trace_l2",
            "simulated_day": 0.1,
            "answer_text": "With your hint, P1 = 7 hit disk due to cache eviction, and 7 is uncommitted.",
            "diagnosis": "GENUINE_GRASP",
            "assisted": True,
        },
    )
    assert weak_assisted["credit_awarded"] == 0.0
    assert weak_assisted["recommended_action"] == "REQUIRE_TRANSFER_CHECK"

    # Unguided recovery across bridge + pop remediation + recover `steal_no_force_buffer_policies`
    for nid, qid, ans in [
        ("dirty_buffer_eviction_vs_commit_flush", "q_evict_vs_commit_trace_l2", "P1 = 7 hit disk due to cache eviction and is uncommitted."),
        ("dirty_buffer_eviction_vs_commit_flush", "q_evict_vs_commit_transfer_l2", "Disk still holds 1 while 7 is committed in RAM."),
    ]:
        _, r = client.call_tool(
            "learner_record_attempt",
            {
                "student_id": weak_id,
                "node_id": nid,
                "question_id": qid,
                "simulated_day": 0.2,
                "answer_text": ans,
                "diagnosis": "GENUINE_GRASP",
            },
        )
        assert r["diagnosis"] == "GENUINE_GRASP"

    _, pop_res = client.call_tool(
        "learner_push_or_pop_remediation",
        {"action": "pop", "student_id": weak_id, "node_id": "dirty_buffer_eviction_vs_commit_flush"},
    )

    for nid, qid, ans in [
        ("undo_redo_need_from_buffer_policy", "q_undo_redo_map_apply_l2", "P6 needs UNDO back to 10; P7 needs REDO to 90."),
        ("undo_redo_need_from_buffer_policy", "q_undo_redo_map_transfer_l3", "Neither UNDO nor REDO is needed."),
        ("steal_no_force_buffer_policies", "q_steal_noforce_trace_l2", "Disk has P1=100 (NO-FORCE -> REDO to 200) and P2=99 (STEAL -> UNDO to 50)."),
        ("steal_no_force_buffer_policies", "q_steal_noforce_transfer_l3", "No REDO under FORCE; UNDO needed under STEAL; 8 random flushes hurt commit latency."),
    ]:
        _, r = client.call_tool(
            "learner_record_attempt",
            {
                "student_id": weak_id,
                "node_id": nid,
                "question_id": qid,
                "simulated_day": 0.3,
                "answer_text": ans,
                "diagnosis": "GENUINE_GRASP",
            },
        )
        assert r["diagnosis"] == "GENUINE_GRASP", f"Recovery pass failed on {qid}: {r}"

    _, weak_mastery = client.call_tool(
        "learner_get_mastery",
        {"student_id": weak_id, "scope_id": SCOPE_ID, "current_day": 0.5},
    )

    results["weak_floor_fracture_scenario"] = {
        "core_fail_action": weak_core_fail["recommended_action"],
        "floor_fail_action": weak_floor_fail["recommended_action"],
        "created_bridge_nodes": [n["node_id"] for n in expand_res["created_sub_nodes"]],
        "remediation_pushed": push_res["entry"]["node_id"],
        "bedrock_fail_action": weak_axiom_res["recommended_action"],
        "assisted_credit": weak_assisted["credit_awarded"],
        "assisted_action": weak_assisted["recommended_action"],
        "remediation_popped": (pop_res["popped"] or {}).get("node_id"),
        "final_mastered_count": weak_mastery["mastered_count"],
        "steal_no_force_status": next(
            n["status"] for n in weak_mastery["mastery"] if n["node_id"] == "steal_no_force_buffer_policies"
        ),
    }
    return results


def main() -> None:
    # Ensure clean, idempotent SQLite file on every run
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(DB_PATH) + suffix)
        if p.exists():
            p.unlink()

    print("=== 1. PROBE UPSTREAM SIMULATOR BUG ON :memory: (UNEXPANDED NON-PAGING FLOOR) ===")
    bug_probe = probe_generic_floor_expansion_bug()
    print(json.dumps(bug_probe, indent=2))

    print("\n=== 2. REAL MCP STDIO EVALUATION ON ./data/eval_wal_aries.db ===")
    with MCPStdioClient(str(DB_PATH)) as client:
        hs = client.handshake()
        print("Handshake:", json.dumps(hs, indent=2))

        pop_summary = populate_wal_scope(client)
        print("Populated Scope:", json.dumps(pop_summary, indent=2))

        _, front = client.call_tool("kg_get_knowledge_front", {"scope_id": SCOPE_ID})
        audit = front["coherence_audit"]
        assert audit["passed"] is True, f"Coherence audit failed: {audit}"
        assert audit["is_dag"] is True
        assert len(audit["orphan_nodes"]) == 0
        print(
            "Knowledge Front Audit:",
            json.dumps(
                {
                    "coherence_audit": audit,
                    "layer_count": len(front["layers"]),
                    "edge_counts": front["edge_counts"],
                    "horizon_nodes": [h["node_id"] for h in front["horizon_nodes"]],
                    "comparison_pair_count": len(front["comparison_pairs"]),
                },
                indent=2,
            ),
        )

        _, prereqs_aries = client.call_tool(
            "kg_get_prerequisites", {"node_id": "aries_analysis_redo_undo_phases"}
        )
        _, prereqs_floor = client.call_tool(
            "kg_get_prerequisites", {"node_id": "steal_no_force_buffer_policies"}
        )
        print(
            "Prerequisites Inspection:",
            json.dumps(
                {
                    "aries_direct_prereqs": [p["node_id"] for p in prereqs_aries["direct_prerequisites"]],
                    "aries_recursive_count": len(prereqs_aries["recursive_prerequisites"]),
                    "aries_encompasses": prereqs_aries["encompasses"],
                    "steal_floor_can_fracture": prereqs_floor["can_fracture_floor"],
                    "steal_floor_is_axiom_boundary": prereqs_floor["is_axiom_boundary"],
                },
                indent=2,
            ),
        )

        print("\n=== 3. CUSTOM MCP TUTORING SCENARIO (PARROT BLUFF + WEAK FLOOR FRACTURE) ===")
        tutoring = run_custom_mcp_tutoring_scenario(client)
        print(json.dumps(tutoring, indent=2))

        print("\n=== 4. FULL 4-ARCHETYPE + 30-DAY FIRe COMPRESSION RINSE REPORT ===")
        _, rinse = client.call_tool(
            "sim_run_rinse_report",
            {"scope_id": SCOPE_ID, "include_30_day_compression": True},
        )
        compact_rinse = {
            "scope_id": rinse["scope_id"],
            "all_checks_passed": rinse["all_checks_passed"],
            "question_status_counts": rinse["question_status_counts"],
            "weak": {
                k: rinse["archetype_results"]["weak"][k]
                for k in (
                    "target_core_node",
                    "target_floor_node",
                    "floor_fractured",
                    "axiom_anchored_without_digging_below_bedrock",
                    "assisted_zero_credit_enforced",
                    "fire_implicit_credit_suppressed_under_speed_1",
                    "recovered_floor_node",
                    "learning_speed_on_target_core",
                    "turns",
                )
            },
            "parrot": {
                k: rinse["archetype_results"]["parrot"][k]
                for k in (
                    "bluffs_attempted",
                    "bluffs_caught",
                    "perturbations_issued",
                    "step_backs_triggered",
                    "false_mastery_grants",
                    "anti_reward_hack_passed",
                )
            },
            "normal": rinse["archetype_results"]["normal"],
            "strong": rinse["archetype_results"]["strong"],
            "compression_30d": rinse["compression_30d"],
            "findings": rinse["findings"],
        }
        print(json.dumps(compact_rinse, indent=2))

        # Final post-rinse knowledge front verification
        _, front_after = client.call_tool("kg_get_knowledge_front", {"scope_id": SCOPE_ID})
        assert front_after["coherence_audit"]["passed"] is True
        print(
            "\nPost-Expansion & Post-Rinse Front Audit:",
            json.dumps(front_after["coherence_audit"], indent=2),
        )


if __name__ == "__main__":
    main()
