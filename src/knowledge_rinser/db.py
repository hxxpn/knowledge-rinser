"""SQLite Knowledge Graph & Learner State storage layer for Knowledge Rinser."""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VALID_BLOOM_LEVELS = ("L1", "L2", "L3", "L4")
BLOOM_ORDER = {"L1": 1, "L2": 2, "L3": 3, "L4": 4}
VALID_NODE_ROLES = (
    "core",
    "load_bearing_basic",
    "floor_boundary",
    "dynamic_remedial",
    "horizon",
)
VALID_EXPANSION_STATUSES = ("unexpanded", "expanded", "bedrock")
VALID_EDGE_TYPES = ("PREREQUISITE", "ENCOMPASSING", "CONTRASTS_WITH")
VALID_QUESTION_KINDS = (
    "intro_probe",
    "trace",
    "fill_in",
    "apply",
    "analyze",
    "perturbation",
    "transfer",
)
VALID_RINSE_STATUSES = ("draft", "rinsed", "flagged", "retired")
VALID_ARCHETYPES = ("human", "weak", "parrot", "normal", "strong")
VALID_MASTERY_STATUSES = (
    "unseen",
    "border_probing",
    "struggling",
    "remediating",
    "mastered",
)
VALID_DIAGNOSES = ("GENUINE_GRASP", "PARROTING", "LOST", "LOCALIZED_GAP", "SLIP")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS scopes (
    scope_id TEXT PRIMARY KEY,
    title TEXT,
    spine_source TEXT,
    abstraction_axioms_json TEXT,
    mastery_gate_json TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS nodes (
    node_id TEXT PRIMARY KEY,
    scope_id TEXT NOT NULL REFERENCES scopes(scope_id) ON DELETE CASCADE,
    title TEXT,
    summary TEXT,
    node_role TEXT CHECK(node_role IN ('core','load_bearing_basic','floor_boundary','dynamic_remedial','horizon')),
    expansion_status TEXT CHECK(expansion_status IN ('unexpanded','expanded','bedrock')),
    bedrock_tier INTEGER DEFAULT 0,
    bloom_ceiling TEXT CHECK(bloom_ceiling IN ('L1','L2','L3','L4')),
    difficulty REAL DEFAULT 0.5,
    sources_json TEXT,
    mental_model_notes TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS edges (
    edge_id INTEGER PRIMARY KEY AUTOINCREMENT,
    scope_id TEXT NOT NULL REFERENCES scopes(scope_id) ON DELETE CASCADE,
    src_node_id TEXT NOT NULL REFERENCES nodes(node_id) ON DELETE CASCADE,
    dst_node_id TEXT NOT NULL REFERENCES nodes(node_id) ON DELETE CASCADE,
    edge_type TEXT CHECK(edge_type IN ('PREREQUISITE','ENCOMPASSING','CONTRASTS_WITH')),
    weight REAL DEFAULT 1.0,
    axis_or_note TEXT,
    UNIQUE(src_node_id, dst_node_id, edge_type)
);

CREATE TABLE IF NOT EXISTS knowledge_points (
    kp_id TEXT PRIMARY KEY,
    node_id TEXT NOT NULL REFERENCES nodes(node_id) ON DELETE CASCADE,
    kp_index INTEGER,
    title TEXT,
    bloom_level TEXT CHECK(bloom_level IN ('L1','L2','L3','L4')),
    micro_read TEXT,
    worked_example_json TEXT,
    key_prerequisites_json TEXT,
    scaffolding_level TEXT
);

CREATE TABLE IF NOT EXISTS questions (
    question_id TEXT PRIMARY KEY,
    kp_id TEXT NOT NULL REFERENCES knowledge_points(kp_id) ON DELETE CASCADE,
    bloom_level TEXT CHECK(bloom_level IN ('L1','L2','L3','L4')),
    prompt TEXT,
    code_snippet TEXT,
    code_lang TEXT,
    question_kind TEXT CHECK(question_kind IN ('intro_probe','trace','fill_in','apply','analyze','perturbation','transfer')),
    expected_answer TEXT,
    rubric_json TEXT,
    verifier_spec_json TEXT,
    is_anti_echo INTEGER DEFAULT 0,
    rinse_status TEXT CHECK(rinse_status IN ('draft','rinsed','flagged','retired')) DEFAULT 'draft'
);

CREATE TABLE IF NOT EXISTS students (
    student_id TEXT PRIMARY KEY,
    name TEXT,
    archetype TEXT CHECK(archetype IN ('human','weak','parrot','normal','strong')),
    ability REAL DEFAULT 1.0,
    working_memory_slots INTEGER DEFAULT 4,
    slip_rate REAL DEFAULT 0.05,
    bluff_tendency REAL DEFAULT 0.0,
    forgetting_rate REAL DEFAULT 1.0
);

CREATE TABLE IF NOT EXISTS mastery_state (
    student_id TEXT NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
    node_id TEXT NOT NULL REFERENCES nodes(node_id) ON DELETE CASCADE,
    status TEXT CHECK(status IN ('unseen','border_probing','struggling','remediating','mastered')),
    reps REAL DEFAULT 0.0,
    mastery_score REAL DEFAULT 0.0,
    due_day REAL DEFAULT 0.0,
    last_seen_day REAL,
    consecutive_unguided_passes INTEGER DEFAULT 0,
    failure_notes_json TEXT,
    PRIMARY KEY(student_id, node_id)
);

CREATE TABLE IF NOT EXISTS attempts (
    attempt_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id TEXT NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
    node_id TEXT NOT NULL REFERENCES nodes(node_id) ON DELETE CASCADE,
    kp_id TEXT,
    question_id TEXT,
    simulated_day REAL,
    answer_text TEXT,
    diagnosis TEXT CHECK(diagnosis IN ('GENUINE_GRASP','PARROTING','LOST','LOCALIZED_GAP','SLIP')),
    assisted INTEGER DEFAULT 0,
    credit_awarded REAL DEFAULT 0.0,
    notes TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS remediation_stack (
    stack_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id TEXT NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
    node_id TEXT NOT NULL REFERENCES nodes(node_id) ON DELETE CASCADE,
    kp_id TEXT,
    reason TEXT,
    depth INTEGER DEFAULT 0,
    active INTEGER DEFAULT 1,
    created_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_nodes_scope ON nodes(scope_id);
CREATE INDEX IF NOT EXISTS idx_edges_scope_type ON edges(scope_id, edge_type);
CREATE INDEX IF NOT EXISTS idx_edges_src ON edges(src_node_id);
CREATE INDEX IF NOT EXISTS idx_edges_dst ON edges(dst_node_id);
CREATE INDEX IF NOT EXISTS idx_kps_node ON knowledge_points(node_id);
CREATE INDEX IF NOT EXISTS idx_questions_kp ON questions(kp_id);
CREATE INDEX IF NOT EXISTS idx_attempts_student_node ON attempts(student_id, node_id);
CREATE INDEX IF NOT EXISTS idx_remediation_student_active ON remediation_stack(student_id, active);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _to_json(val: Any, default: Any) -> str:
    if val is None:
        return json.dumps(default)
    if isinstance(val, str):
        # Allow passing already-serialized JSON string if valid
        try:
            json.loads(val)
            return val
        except json.JSONDecodeError:
            return json.dumps(val)
    return json.dumps(val)


def _from_json(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def validate_bloom(level: str, field_name: str = "bloom_level") -> str:
    if level not in VALID_BLOOM_LEVELS:
        raise ValueError(
            f"Invalid {field_name} '{level}'. Knowledge Rinser strictly caps Bloom taxonomy at L1..L4 "
            f"(L5/L6 are rejected for concept-formation scopes)."
        )
    return level


class KnowledgeRinserDB:
    """SQLite-backed Knowledge Graph, learner mastery, and remediation store."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self.conn.execute("PRAGMA busy_timeout = 5000;")
        if self.db_path != ":memory:":
            self.conn.execute("PRAGMA journal_mode = WAL;")
        self._init_schema()

    def _init_schema(self) -> None:
        self.conn.executescript(SCHEMA_SQL)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "KnowledgeRinserDB":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Scope operations
    # ------------------------------------------------------------------
    def create_scope(
        self,
        scope_id: str,
        title: str,
        spine_source: str = "",
        abstraction_axioms: list[str] | None = None,
        mastery_gate: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if not scope_id or not scope_id.strip():
            raise ValueError("scope_id must be non-empty")
        default_gate = {
            "min_unguided_passes": 2,
            "require_transfer_or_trace": True,
            "allow_assisted_mastery": False,
            "max_bloom": "L4",
        }
        gate = {**default_gate, **(mastery_gate or {})}
        if "max_bloom" in gate:
            validate_bloom(gate["max_bloom"], "mastery_gate.max_bloom")
        now = utc_now()
        self.conn.execute(
            """
            INSERT INTO scopes(scope_id, title, spine_source, abstraction_axioms_json, mastery_gate_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(scope_id) DO UPDATE SET
                title = excluded.title,
                spine_source = excluded.spine_source,
                abstraction_axioms_json = excluded.abstraction_axioms_json,
                mastery_gate_json = excluded.mastery_gate_json
            """,
            (
                scope_id,
                title,
                spine_source,
                _to_json(abstraction_axioms, []),
                _to_json(gate, default_gate),
                now,
            ),
        )
        self.conn.commit()
        return self.get_scope(scope_id)  # type: ignore[return-value]

    def get_scope(self, scope_id: str) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM scopes WHERE scope_id = ?", (scope_id,)).fetchone()
        if row is None:
            return None
        return {
            "scope_id": row["scope_id"],
            "title": row["title"],
            "spine_source": row["spine_source"],
            "abstraction_axioms": _from_json(row["abstraction_axioms_json"], []),
            "mastery_gate": _from_json(row["mastery_gate_json"], {}),
            "created_at": row["created_at"],
        }

    def list_scopes(
        self, student_id: str | None = None, current_day: float = 0.0
    ) -> dict[str, Any]:
        """List all scopes in SQLite with node/question counts and optional cross-scope learner progress."""
        scope_rows = self.conn.execute("SELECT * FROM scopes ORDER BY created_at ASC, scope_id ASC").fetchall()
        scopes_out: list[dict[str, Any]] = []
        for s in scope_rows:
            sid = s["scope_id"]
            nodes = self.list_nodes(sid)
            active_nodes = [n for n in nodes if n["node_role"] != "horizon"]
            q_total = 0
            q_rinsed = 0
            for n in nodes:
                for q in self.list_questions(node_id=n["node_id"]):
                    q_total += 1
                    if q["rinse_status"] == "rinsed":
                        q_rinsed += 1
            entry: dict[str, Any] = {
                "scope_id": sid,
                "title": s["title"],
                "spine_source": s["spine_source"],
                "node_count": len(nodes),
                "active_node_count": len(active_nodes),
                "question_count": q_total,
                "rinsed_question_count": q_rinsed,
                "created_at": s["created_at"],
            }
            if student_id:
                mastered = 0
                due = 0
                in_progress = 0
                for n in active_nodes:
                    st = self.conn.execute(
                        "SELECT status, due_day FROM mastery_state WHERE student_id = ? AND node_id = ?",
                        (student_id, n["node_id"]),
                    ).fetchone()
                    if st is None:
                        continue
                    if st["status"] == "mastered":
                        mastered += 1
                        if float(st["due_day"]) <= float(current_day):
                            due += 1
                    elif st["status"] != "unseen":
                        in_progress += 1
                entry["learner_progress"] = {
                    "student_id": student_id,
                    "mastered_count": mastered,
                    "in_progress_count": in_progress,
                    "active_node_count": len(active_nodes),
                    "due_review_count": due,
                }
            scopes_out.append(entry)

        human_students = [
            {"student_id": r["student_id"], "name": r["name"], "ability": r["ability"]}
            for r in self.conn.execute(
                "SELECT student_id, name, ability FROM students WHERE archetype = 'human' ORDER BY student_id"
            ).fetchall()
        ]
        return {"scopes": scopes_out, "scope_count": len(scopes_out), "human_students": human_students}

    def get_node_detail(self, node_id: str) -> dict[str, Any]:
        """Return full single-node detail: metadata, sources, edges, KPs, and all questions."""
        node = self.get_node(node_id)
        if node is None:
            raise ValueError(f"Node '{node_id}' does not exist.")
        prereqs = self.get_prerequisites(node_id)
        contrasts = [
            {
                "other_node_id": e["dst_node_id"] if e["src_node_id"] == node_id else e["src_node_id"],
                "axis_or_note": e["axis_or_note"],
            }
            for e in self.list_edges(node["scope_id"], "CONTRASTS_WITH")
            if e["src_node_id"] == node_id or e["dst_node_id"] == node_id
        ]
        kps_full = []
        for kp in self.list_kps(node_id):
            kps_full.append({**kp, "questions": self.list_questions(kp_id=kp["kp_id"])})
        return {
            "node": node,
            "direct_prerequisites": prereqs["direct_prerequisites"],
            "encompasses": prereqs["encompasses"],
            "encompassed_by": prereqs["encompassed_by"],
            "contrasts_with": contrasts,
            "is_axiom_boundary": prereqs["is_axiom_boundary"],
            "can_fracture_floor": prereqs["can_fracture_floor"],
            "knowledge_points": kps_full,
            "question_count": sum(len(k["questions"]) for k in kps_full),
        }

    def search_kg(
        self, query: str, scope_id: str | None = None, limit: int = 20
    ) -> dict[str, Any]:
        """Keyword search across nodes, KPs, questions, and citations (optionally filtered by scope)."""
        q_like = f"%{query.strip()}%"
        lim = max(1, min(int(limit), 100))

        if scope_id:
            node_rows = self.conn.execute(
                """
                SELECT node_id, scope_id, title, summary, node_role, bloom_ceiling
                FROM nodes
                WHERE scope_id = ?
                  AND (title LIKE ? OR summary LIKE ? OR mental_model_notes LIKE ? OR sources_json LIKE ? OR node_id LIKE ?)
                LIMIT ?
                """,
                (scope_id, q_like, q_like, q_like, q_like, q_like, lim),
            ).fetchall()
            q_rows = self.conn.execute(
                """
                SELECT q.question_id, q.kp_id, kp.node_id, n.scope_id, q.bloom_level, q.question_kind, q.prompt
                FROM questions q
                JOIN knowledge_points kp ON kp.kp_id = q.kp_id
                JOIN nodes n ON n.node_id = kp.node_id
                WHERE n.scope_id = ? AND (q.prompt LIKE ? OR q.expected_answer LIKE ?)
                LIMIT ?
                """,
                (scope_id, q_like, q_like, lim),
            ).fetchall()
        else:
            node_rows = self.conn.execute(
                """
                SELECT node_id, scope_id, title, summary, node_role, bloom_ceiling
                FROM nodes
                WHERE title LIKE ? OR summary LIKE ? OR mental_model_notes LIKE ? OR sources_json LIKE ? OR node_id LIKE ?
                LIMIT ?
                """,
                (q_like, q_like, q_like, q_like, q_like, lim),
            ).fetchall()
            q_rows = self.conn.execute(
                """
                SELECT q.question_id, q.kp_id, kp.node_id, n.scope_id, q.bloom_level, q.question_kind, q.prompt
                FROM questions q
                JOIN knowledge_points kp ON kp.kp_id = q.kp_id
                JOIN nodes n ON n.node_id = kp.node_id
                WHERE q.prompt LIKE ? OR q.expected_answer LIKE ?
                LIMIT ?
                """,
                (q_like, q_like, lim),
            ).fetchall()

        return {
            "query": query,
            "scope_id": scope_id,
            "node_matches": [dict(r) for r in node_rows],
            "question_matches": [dict(r) for r in q_rows],
            "total_matches": len(node_rows) + len(q_rows),
        }

    def get_attempt_history(
        self,
        student_id: str,
        scope_id: str | None = None,
        node_id: str | None = None,
        limit: int = 25,
    ) -> dict[str, Any]:
        """Inspect recent learner attempts with diagnosis breakdown."""
        lim = max(1, min(int(limit), 200))
        clauses = ["a.student_id = ?"]
        params: list[Any] = [student_id]
        if scope_id:
            clauses.append("n.scope_id = ?")
            params.append(scope_id)
        if node_id:
            clauses.append("a.node_id = ?")
            params.append(node_id)
        where = " AND ".join(clauses)
        rows = self.conn.execute(
            f"""
            SELECT a.attempt_id, n.scope_id, a.node_id, n.title AS node_title, a.kp_id, a.question_id,
                   a.simulated_day, a.diagnosis, a.assisted, a.credit_awarded, a.notes, a.created_at
            FROM attempts a
            JOIN nodes n ON n.node_id = a.node_id
            WHERE {where}
            ORDER BY a.attempt_id DESC
            LIMIT ?
            """,
            (*params, lim),
        ).fetchall()
        items = [dict(r) for r in rows]
        diag_counts: dict[str, int] = {}
        for it in items:
            d = it["diagnosis"]
            diag_counts[d] = diag_counts.get(d, 0) + 1
        return {
            "student_id": student_id,
            "scope_id": scope_id,
            "node_id": node_id,
            "count": len(items),
            "diagnosis_counts": diag_counts,
            "attempts": items,
        }

    def export_session_summary(
        self, student_id: str, scope_id: str, current_day: float = 0.0
    ) -> dict[str, Any]:
        """Return grounded session data for Mode E flashcard & recap exercise sheet generation."""
        scope = self.get_scope(scope_id)
        if scope is None:
            raise ValueError(f"Scope '{scope_id}' does not exist.")
        student = self.get_student(student_id)
        ability = float(student["ability"]) if student else 1.0

        nodes = self.list_nodes(scope_id)
        node_map = {n["node_id"]: n for n in nodes}
        touched_ids: set[str] = set()
        mastered_nodes: list[dict[str, Any]] = []
        fragile_or_gated_nodes: list[dict[str, Any]] = []
        misconceptions: list[dict[str, Any]] = []

        for n in nodes:
            if n["node_role"] == "horizon":
                continue
            st = self.conn.execute(
                "SELECT * FROM mastery_state WHERE student_id = ? AND node_id = ?",
                (student_id, n["node_id"]),
            ).fetchone()
            if st is None or st["status"] == "unseen":
                continue
            touched_ids.add(n["node_id"])
            ls = round(ability / max(float(n["difficulty"]), 0.05), 4)
            fnotes = _from_json(st["failure_notes_json"], [])
            info = {
                "node_id": n["node_id"],
                "title": n["title"],
                "node_role": n["node_role"],
                "status": st["status"],
                "mastery_score": st["mastery_score"],
                "reps": st["reps"],
                "learning_speed": ls,
                "fire_gated": ls < 1.0,
                "mental_model_notes": n["mental_model_notes"],
            }
            if st["status"] == "mastered" and not fnotes and ls >= 1.0:
                mastered_nodes.append(info)
            else:
                if st["status"] == "mastered":
                    mastered_nodes.append(info)
                fragile_or_gated_nodes.append({**info, "failure_notes": fnotes})
            for fn in fnotes:
                misconceptions.append({"node_id": n["node_id"], "title": n["title"], **fn})

        # Contrast axes relevant to touched nodes
        contrast_edges = [
            {
                "src_node_id": e["src_node_id"],
                "src_title": node_map[e["src_node_id"]]["title"],
                "dst_node_id": e["dst_node_id"],
                "dst_title": node_map[e["dst_node_id"]]["title"],
                "axis": e["axis_or_note"],
            }
            for e in self.list_edges(scope_id, "CONTRASTS_WITH")
            if e["src_node_id"] in touched_ids or e["dst_node_id"] in touched_ids
        ]

        attempts = [
            dict(r)
            for r in self.conn.execute(
                """
                SELECT a.node_id, a.kp_id, a.question_id, a.diagnosis, a.assisted, a.credit_awarded, a.notes
                FROM attempts a
                JOIN nodes n ON n.node_id = a.node_id
                WHERE a.student_id = ? AND n.scope_id = ?
                ORDER BY a.attempt_id ASC
                """,
                (student_id, scope_id),
            ).fetchall()
        ]
        return {
            "scope_id": scope_id,
            "scope_title": scope["title"],
            "student_id": student_id,
            "current_day": float(current_day),
            "abstraction_axioms": scope["abstraction_axioms"],
            "touched_node_count": len(touched_ids),
            "mastered_nodes": mastered_nodes,
            "fragile_or_gated_nodes": fragile_or_gated_nodes,
            "misconceptions_and_parrots": misconceptions,
            "contrast_axes_touched": contrast_edges,
            "active_remediation_stack": self.get_active_remediation_stack(student_id),
            "attempt_count": len(attempts),
            "attempts": attempts[-25:],
        }

    # ------------------------------------------------------------------
    # Node operations
    # ------------------------------------------------------------------
    def upsert_node(
        self,
        node_id: str,
        scope_id: str,
        title: str,
        summary: str = "",
        node_role: str = "core",
        expansion_status: str = "expanded",
        bedrock_tier: int = 0,
        bloom_ceiling: str = "L4",
        difficulty: float = 0.5,
        sources: list[str] | None = None,
        mental_model_notes: str = "",
    ) -> dict[str, Any]:
        if node_role not in VALID_NODE_ROLES:
            raise ValueError(f"Invalid node_role '{node_role}'. Must be one of {VALID_NODE_ROLES}.")
        if expansion_status not in VALID_EXPANSION_STATUSES:
            raise ValueError(
                f"Invalid expansion_status '{expansion_status}'. Must be one of {VALID_EXPANSION_STATUSES}."
            )
        validate_bloom(bloom_ceiling, "bloom_ceiling")
        if difficulty <= 0.0:
            raise ValueError("difficulty must be > 0.0")
        if self.get_scope(scope_id) is None:
            raise ValueError(f"Scope '{scope_id}' does not exist.")
        if bedrock_tier >= 1:
            expansion_status = "bedrock"
        now = utc_now()
        self.conn.execute(
            """
            INSERT INTO nodes(
                node_id, scope_id, title, summary, node_role, expansion_status,
                bedrock_tier, bloom_ceiling, difficulty, sources_json, mental_model_notes, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(node_id) DO UPDATE SET
                scope_id = excluded.scope_id,
                title = excluded.title,
                summary = excluded.summary,
                node_role = excluded.node_role,
                expansion_status = excluded.expansion_status,
                bedrock_tier = excluded.bedrock_tier,
                bloom_ceiling = excluded.bloom_ceiling,
                difficulty = excluded.difficulty,
                sources_json = excluded.sources_json,
                mental_model_notes = excluded.mental_model_notes
            """,
            (
                node_id,
                scope_id,
                title,
                summary,
                node_role,
                expansion_status,
                int(bedrock_tier),
                bloom_ceiling,
                float(difficulty),
                _to_json(sources, []),
                mental_model_notes,
                now,
            ),
        )
        self.conn.commit()
        return self.get_node(node_id)  # type: ignore[return-value]

    def _row_to_node(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "node_id": row["node_id"],
            "scope_id": row["scope_id"],
            "title": row["title"],
            "summary": row["summary"],
            "node_role": row["node_role"],
            "expansion_status": row["expansion_status"],
            "bedrock_tier": row["bedrock_tier"],
            "bloom_ceiling": row["bloom_ceiling"],
            "difficulty": row["difficulty"],
            "sources": _from_json(row["sources_json"], []),
            "mental_model_notes": row["mental_model_notes"],
            "created_at": row["created_at"],
        }

    def get_node(self, node_id: str) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM nodes WHERE node_id = ?", (node_id,)).fetchone()
        return self._row_to_node(row) if row else None

    def list_nodes(self, scope_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM nodes WHERE scope_id = ? ORDER BY created_at, node_id",
            (scope_id,),
        ).fetchall()
        return [self._row_to_node(r) for r in rows]

    # ------------------------------------------------------------------
    # Edge operations with strict DAG cycle rejection
    # ------------------------------------------------------------------
    def _would_create_cycle(
        self, scope_id: str, src_node_id: str, dst_node_id: str, edge_type: str
    ) -> bool:
        if src_node_id == dst_node_id:
            return True
        # Check if src_node_id is already reachable from dst_node_id along edges of `edge_type`.
        rows = self.conn.execute(
            "SELECT src_node_id, dst_node_id FROM edges WHERE scope_id = ? AND edge_type = ?",
            (scope_id, edge_type),
        ).fetchall()
        adj: dict[str, list[str]] = defaultdict(list)
        for r in rows:
            adj[r["src_node_id"]].append(r["dst_node_id"])

        visited: set[str] = set()
        queue: deque[str] = deque([dst_node_id])
        while queue:
            cur = queue.popleft()
            if cur == src_node_id:
                return True
            if cur in visited:
                continue
            visited.add(cur)
            for nxt in adj.get(cur, ()):
                if nxt not in visited:
                    queue.append(nxt)
        return False

    def upsert_edge(
        self,
        scope_id: str,
        src_node_id: str,
        dst_node_id: str,
        edge_type: str,
        weight: float = 1.0,
        axis_or_note: str = "",
    ) -> dict[str, Any]:
        if edge_type not in VALID_EDGE_TYPES:
            raise ValueError(f"Invalid edge_type '{edge_type}'. Must be one of {VALID_EDGE_TYPES}.")
        if src_node_id == dst_node_id:
            raise ValueError(f"Self-loop rejected on node '{src_node_id}' ({edge_type}).")

        src = self.get_node(src_node_id)
        dst = self.get_node(dst_node_id)
        if src is None or dst is None:
            raise ValueError(
                f"Both src_node_id ('{src_node_id}') and dst_node_id ('{dst_node_id}') must exist."
            )
        if src["scope_id"] != scope_id or dst["scope_id"] != scope_id:
            raise ValueError("Source and destination nodes must belong to the given scope_id.")

        if edge_type in ("PREREQUISITE", "ENCOMPASSING"):
            if not (0.0 < weight <= 1.0):
                raise ValueError(f"Edge weight for {edge_type} must be in (0.0, 1.0], got {weight}.")
            if self._would_create_cycle(scope_id, src_node_id, dst_node_id, edge_type):
                raise ValueError(
                    f"Cycle detected! Adding {edge_type} edge '{src_node_id}' -> '{dst_node_id}' "
                    f"would violate DAG acyclicity in scope '{scope_id}'."
                )

        self.conn.execute(
            """
            INSERT INTO edges(scope_id, src_node_id, dst_node_id, edge_type, weight, axis_or_note)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(src_node_id, dst_node_id, edge_type) DO UPDATE SET
                scope_id = excluded.scope_id,
                weight = excluded.weight,
                axis_or_note = excluded.axis_or_note
            """,
            (scope_id, src_node_id, dst_node_id, edge_type, float(weight), axis_or_note),
        )
        self.conn.commit()
        row = self.conn.execute(
            "SELECT * FROM edges WHERE src_node_id = ? AND dst_node_id = ? AND edge_type = ?",
            (src_node_id, dst_node_id, edge_type),
        ).fetchone()
        return dict(row)

    def list_edges(self, scope_id: str, edge_type: str | None = None) -> list[dict[str, Any]]:
        if edge_type is not None:
            rows = self.conn.execute(
                "SELECT * FROM edges WHERE scope_id = ? AND edge_type = ? ORDER BY edge_id",
                (scope_id, edge_type),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM edges WHERE scope_id = ? ORDER BY edge_id",
                (scope_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Knowledge Points & Questions
    # ------------------------------------------------------------------
    def upsert_kp_and_question(
        self,
        kp_id: str,
        node_id: str,
        kp_index: int,
        title: str,
        bloom_level: str,
        micro_read: str = "",
        worked_example: dict[str, Any] | list[Any] | None = None,
        key_prerequisites: list[str] | None = None,
        scaffolding_level: str = "medium",
        question: dict[str, Any] | None = None,
        questions: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        node = self.get_node(node_id)
        if node is None:
            raise ValueError(f"Node '{node_id}' does not exist.")
        validate_bloom(bloom_level, "kp.bloom_level")
        if BLOOM_ORDER[bloom_level] > BLOOM_ORDER[node["bloom_ceiling"]]:
            raise ValueError(
                f"KP '{kp_id}' Bloom level '{bloom_level}' exceeds node '{node_id}' ceiling '{node['bloom_ceiling']}'."
            )

        q_list: list[dict[str, Any]] = []
        if question is not None:
            q_list.append(question)
        if questions:
            q_list.extend(questions)

        # Validate every question before mutating the DB
        for q in q_list:
            q_bloom = q.get("bloom_level", bloom_level)
            validate_bloom(q_bloom, "question.bloom_level")
            if BLOOM_ORDER[q_bloom] > BLOOM_ORDER[node["bloom_ceiling"]]:
                raise ValueError(
                    f"Question '{q.get('question_id')}' Bloom level '{q_bloom}' exceeds node ceiling '{node['bloom_ceiling']}'."
                )
            q_kind = q.get("question_kind", "apply")
            if q_kind not in VALID_QUESTION_KINDS:
                raise ValueError(
                    f"Invalid question_kind '{q_kind}'. Must be one of {VALID_QUESTION_KINDS}."
                )
            r_status = q.get("rinse_status", "draft")
            if r_status not in VALID_RINSE_STATUSES:
                raise ValueError(
                    f"Invalid rinse_status '{r_status}'. Must be one of {VALID_RINSE_STATUSES}."
                )

        self.conn.execute(
            """
            INSERT INTO knowledge_points(
                kp_id, node_id, kp_index, title, bloom_level, micro_read,
                worked_example_json, key_prerequisites_json, scaffolding_level
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(kp_id) DO UPDATE SET
                node_id = excluded.node_id,
                kp_index = excluded.kp_index,
                title = excluded.title,
                bloom_level = excluded.bloom_level,
                micro_read = excluded.micro_read,
                worked_example_json = excluded.worked_example_json,
                key_prerequisites_json = excluded.key_prerequisites_json,
                scaffolding_level = excluded.scaffolding_level
            """,
            (
                kp_id,
                node_id,
                int(kp_index),
                title,
                bloom_level,
                micro_read,
                _to_json(worked_example, {}),
                _to_json(key_prerequisites, []),
                scaffolding_level,
            ),
        )

        saved_questions: list[dict[str, Any]] = []
        for q in q_list:
            q_id = q["question_id"]
            q_bloom = q.get("bloom_level", bloom_level)
            q_kind = q.get("question_kind", "apply")
            is_anti_echo = 1 if q.get("is_anti_echo") or q_kind == "perturbation" else 0
            r_status = q.get("rinse_status", "draft")
            self.conn.execute(
                """
                INSERT INTO questions(
                    question_id, kp_id, bloom_level, prompt, code_snippet, code_lang,
                    question_kind, expected_answer, rubric_json, verifier_spec_json,
                    is_anti_echo, rinse_status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(question_id) DO UPDATE SET
                    kp_id = excluded.kp_id,
                    bloom_level = excluded.bloom_level,
                    prompt = excluded.prompt,
                    code_snippet = excluded.code_snippet,
                    code_lang = excluded.code_lang,
                    question_kind = excluded.question_kind,
                    expected_answer = excluded.expected_answer,
                    rubric_json = excluded.rubric_json,
                    verifier_spec_json = excluded.verifier_spec_json,
                    is_anti_echo = excluded.is_anti_echo,
                    rinse_status = excluded.rinse_status
                """,
                (
                    q_id,
                    kp_id,
                    q_bloom,
                    q.get("prompt", ""),
                    q.get("code_snippet", ""),
                    q.get("code_lang", ""),
                    q_kind,
                    q.get("expected_answer", ""),
                    _to_json(q.get("rubric"), {}),
                    _to_json(q.get("verifier_spec"), {}),
                    is_anti_echo,
                    r_status,
                ),
            )
            saved_questions.append(self.get_question(q_id))  # type: ignore[arg-type]

        self.conn.commit()
        return {
            "knowledge_point": self.get_kp(kp_id),
            "questions": saved_questions,
        }

    def _row_to_kp(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "kp_id": row["kp_id"],
            "node_id": row["node_id"],
            "kp_index": row["kp_index"],
            "title": row["title"],
            "bloom_level": row["bloom_level"],
            "micro_read": row["micro_read"],
            "worked_example": _from_json(row["worked_example_json"], {}),
            "key_prerequisites": _from_json(row["key_prerequisites_json"], []),
            "scaffolding_level": row["scaffolding_level"],
        }

    def _row_to_question(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "question_id": row["question_id"],
            "kp_id": row["kp_id"],
            "bloom_level": row["bloom_level"],
            "prompt": row["prompt"],
            "code_snippet": row["code_snippet"],
            "code_lang": row["code_lang"],
            "question_kind": row["question_kind"],
            "expected_answer": row["expected_answer"],
            "rubric": _from_json(row["rubric_json"], {}),
            "verifier_spec": _from_json(row["verifier_spec_json"], {}),
            "is_anti_echo": bool(row["is_anti_echo"]),
            "rinse_status": row["rinse_status"],
        }

    def get_kp(self, kp_id: str) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM knowledge_points WHERE kp_id = ?", (kp_id,)).fetchone()
        return self._row_to_kp(row) if row else None

    def list_kps(self, node_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM knowledge_points WHERE node_id = ? ORDER BY kp_index, kp_id",
            (node_id,),
        ).fetchall()
        return [self._row_to_kp(r) for r in rows]

    def get_question(self, question_id: str) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT * FROM questions WHERE question_id = ?", (question_id,)
        ).fetchone()
        return self._row_to_question(row) if row else None

    def list_questions(
        self, kp_id: str | None = None, node_id: str | None = None
    ) -> list[dict[str, Any]]:
        if kp_id is not None:
            rows = self.conn.execute(
                """
                SELECT * FROM questions WHERE kp_id = ?
                ORDER BY CASE question_kind
                    WHEN 'intro_probe' THEN 1
                    WHEN 'trace' THEN 2
                    WHEN 'fill_in' THEN 3
                    WHEN 'apply' THEN 4
                    WHEN 'analyze' THEN 5
                    WHEN 'transfer' THEN 6
                    WHEN 'perturbation' THEN 7
                    ELSE 9
                END, question_id
                """,
                (kp_id,),
            ).fetchall()
        elif node_id is not None:
            rows = self.conn.execute(
                """
                SELECT q.* FROM questions q
                JOIN knowledge_points kp ON kp.kp_id = q.kp_id
                WHERE kp.node_id = ?
                ORDER BY kp.kp_index, CASE q.question_kind
                    WHEN 'intro_probe' THEN 1
                    WHEN 'trace' THEN 2
                    WHEN 'fill_in' THEN 3
                    WHEN 'apply' THEN 4
                    WHEN 'analyze' THEN 5
                    WHEN 'transfer' THEN 6
                    WHEN 'perturbation' THEN 7
                    ELSE 9
                END, q.question_id
                """,
                (node_id,),
            ).fetchall()
        else:
            rows = self.conn.execute("SELECT * FROM questions ORDER BY question_id").fetchall()
        return [self._row_to_question(r) for r in rows]

    def update_question_rinse_status(self, question_id: str, rinse_status: str) -> None:
        if rinse_status not in VALID_RINSE_STATUSES:
            raise ValueError(f"Invalid rinse_status '{rinse_status}'")
        self.conn.execute(
            "UPDATE questions SET rinse_status = ? WHERE question_id = ?",
            (rinse_status, question_id),
        )
        self.conn.commit()

    # ------------------------------------------------------------------
    # Knowledge Front, Prerequisites & Dynamic Floor-Breaking
    # ------------------------------------------------------------------
    def get_knowledge_front(self, scope_id: str) -> dict[str, Any]:
        scope = self.get_scope(scope_id)
        if scope is None:
            raise ValueError(f"Scope '{scope_id}' does not exist.")

        all_nodes = self.list_nodes(scope_id)
        node_map = {n["node_id"]: n for n in all_nodes}
        active_nodes = [n for n in all_nodes if n["node_role"] != "horizon"]
        horizon_nodes = [n for n in all_nodes if n["node_role"] == "horizon"]

        prereq_edges = self.list_edges(scope_id, "PREREQUISITE")
        encomp_edges = self.list_edges(scope_id, "ENCOMPASSING")
        contrast_edges = self.list_edges(scope_id, "CONTRASTS_WITH")

        # Topological layering via Kahn's algorithm over active nodes
        active_ids = {n["node_id"] for n in active_nodes}
        in_deg: dict[str, int] = {nid: 0 for nid in active_ids}
        children: dict[str, list[str]] = defaultdict(list)
        for e in prereq_edges:
            if e["src_node_id"] in active_ids and e["dst_node_id"] in active_ids:
                children[e["src_node_id"]].append(e["dst_node_id"])
                in_deg[e["dst_node_id"]] += 1

        layers: list[dict[str, Any]] = []
        remaining = set(active_ids)
        layer_idx = 0
        while remaining:
            ready = sorted([nid for nid in remaining if in_deg[nid] == 0])
            if not ready:
                # Should never happen thanks to cycle rejection
                break
            layer_nodes = []
            for nid in ready:
                node = node_map[nid]
                kps = self.list_kps(nid)
                qs = self.list_questions(node_id=nid)
                layer_nodes.append(
                    {
                        "node_id": nid,
                        "title": node["title"],
                        "node_role": node["node_role"],
                        "expansion_status": node["expansion_status"],
                        "bedrock_tier": node["bedrock_tier"],
                        "bloom_ceiling": node["bloom_ceiling"],
                        "difficulty": node["difficulty"],
                        "kp_count": len(kps),
                        "question_count": len(qs),
                        "anti_echo_count": sum(1 for q in qs if q["is_anti_echo"]),
                    }
                )
            layers.append({"layer": layer_idx, "nodes": layer_nodes})
            for nid in ready:
                remaining.remove(nid)
                for ch in children.get(nid, ()):
                    in_deg[ch] -= 1
            layer_idx += 1

        comparison_pairs = [
            {
                "src_node_id": e["src_node_id"],
                "src_title": node_map[e["src_node_id"]]["title"],
                "dst_node_id": e["dst_node_id"],
                "dst_title": node_map[e["dst_node_id"]]["title"],
                "axis_or_note": e["axis_or_note"],
            }
            for e in contrast_edges
            if e["src_node_id"] in node_map and e["dst_node_id"] in node_map
        ]

        # Coherence audit
        connected_ids: set[str] = set()
        for e in prereq_edges + encomp_edges + contrast_edges:
            connected_ids.add(e["src_node_id"])
            connected_ids.add(e["dst_node_id"])

        orphan_nodes = sorted([nid for nid in active_ids if nid not in connected_ids]) if len(active_ids) > 1 else []
        nodes_missing_kps = sorted([nid for nid in active_ids if len(self.list_kps(nid)) == 0])
        core_missing_anti_echo = sorted(
            [
                n["node_id"]
                for n in active_nodes
                if n["node_role"] == "core"
                and not any(q["is_anti_echo"] for q in self.list_questions(node_id=n["node_id"]))
            ]
        )
        unexpanded_floor_nodes = sorted(
            [
                n["node_id"]
                for n in active_nodes
                if n["expansion_status"] == "unexpanded" and n["bedrock_tier"] == 0
            ]
        )

        return {
            "scope": scope,
            "layers": layers,
            "horizon_nodes": [
                {
                    "node_id": n["node_id"],
                    "title": n["title"],
                    "summary": n["summary"],
                    "difficulty": n["difficulty"],
                }
                for n in horizon_nodes
            ],
            "abstraction_axioms": scope["abstraction_axioms"],
            "comparison_pairs": comparison_pairs,
            "edge_counts": {
                "PREREQUISITE": len(prereq_edges),
                "ENCOMPASSING": len(encomp_edges),
                "CONTRASTS_WITH": len(contrast_edges),
            },
            "coherence_audit": {
                "is_dag": len(remaining) == 0,
                "orphan_nodes": orphan_nodes,
                "nodes_missing_kps": nodes_missing_kps,
                "core_missing_anti_echo": core_missing_anti_echo,
                "unexpanded_floor_nodes": unexpanded_floor_nodes,
                "passed": (
                    len(remaining) == 0
                    and len(orphan_nodes) == 0
                    and len(nodes_missing_kps) == 0
                    and len(core_missing_anti_echo) == 0
                ),
            },
        }

    def get_prerequisites(self, node_id: str) -> dict[str, Any]:
        node = self.get_node(node_id)
        if node is None:
            raise ValueError(f"Node '{node_id}' does not exist.")
        scope = self.get_scope(node["scope_id"])
        assert scope is not None

        prereq_edges = self.list_edges(node["scope_id"], "PREREQUISITE")
        encomp_edges = self.list_edges(node["scope_id"], "ENCOMPASSING")

        direct_map: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for e in prereq_edges:
            direct_map[e["dst_node_id"]].append(e)

        direct_prereqs = [
            {
                "node_id": e["src_node_id"],
                "title": self.get_node(e["src_node_id"])["title"],  # type: ignore[index]
                "weight": e["weight"],
                "axis_or_note": e["axis_or_note"],
            }
            for e in direct_map.get(node_id, [])
        ]

        # Recursive BFS upstream
        recursive: list[dict[str, Any]] = []
        visited: set[str] = {node_id}
        queue: deque[tuple[str, int]] = deque([(e["src_node_id"], 1) for e in direct_map.get(node_id, [])])
        while queue:
            cur_id, dist = queue.popleft()
            if cur_id in visited:
                continue
            visited.add(cur_id)
            cur_node = self.get_node(cur_id)
            if cur_node is not None:
                recursive.append(
                    {
                        "node_id": cur_id,
                        "title": cur_node["title"],
                        "distance": dist,
                        "node_role": cur_node["node_role"],
                        "bedrock_tier": cur_node["bedrock_tier"],
                        "expansion_status": cur_node["expansion_status"],
                    }
                )
            for up_e in direct_map.get(cur_id, []):
                if up_e["src_node_id"] not in visited:
                    queue.append((up_e["src_node_id"], dist + 1))

        kps = self.list_kps(node_id)
        kp_key_prereqs = [
            {
                "kp_id": kp["kp_id"],
                "title": kp["title"],
                "key_prerequisites": kp["key_prerequisites"],
            }
            for kp in kps
        ]

        encompassed = [
            {"node_id": e["dst_node_id"], "weight": e["weight"], "axis_or_note": e["axis_or_note"]}
            for e in encomp_edges
            if e["src_node_id"] == node_id
        ]
        encompassed_by = [
            {"node_id": e["src_node_id"], "weight": e["weight"], "axis_or_note": e["axis_or_note"]}
            for e in encomp_edges
            if e["dst_node_id"] == node_id
        ]

        is_axiom_boundary = bool(node["bedrock_tier"] >= 1 or node["expansion_status"] == "bedrock")
        can_fracture_floor = (
            not is_axiom_boundary
            and node["expansion_status"] == "unexpanded"
            and node["node_role"] in ("floor_boundary", "load_bearing_basic", "dynamic_remedial")
        )

        return {
            "node": node,
            "direct_prerequisites": direct_prereqs,
            "recursive_prerequisites": recursive,
            "kp_key_prerequisites": kp_key_prereqs,
            "encompasses": encompassed,
            "encompassed_by": encompassed_by,
            "is_axiom_boundary": is_axiom_boundary,
            "can_fracture_floor": can_fracture_floor,
            "abstraction_axioms": scope["abstraction_axioms"],
        }

    def expand_floor_node(
        self,
        node_id: str,
        sub_nodes: list[dict[str, Any]],
        reason: str = "Dynamic floor-breaking triggered by learner gap",
    ) -> dict[str, Any]:
        """Split an unexpanded floor_boundary/load_bearing_basic/dynamic_remedial node into sub-prerequisites."""
        parent = self.get_node(node_id)
        if parent is None:
            raise ValueError(f"Node '{node_id}' does not exist.")
        if parent["bedrock_tier"] >= 1 or parent["expansion_status"] == "bedrock":
            raise ValueError(
                f"Cannot fracture bedrock / Abstraction Axiom node '{node_id}' (bedrock_tier={parent['bedrock_tier']}). "
                f"Anchor the learner with an Abstraction Axiom analogy instead."
            )
        if parent["node_role"] not in ("floor_boundary", "load_bearing_basic", "dynamic_remedial"):
            raise ValueError(
                f"Node '{node_id}' has role '{parent['node_role']}'; only floor_boundary, "
                f"load_bearing_basic, or dynamic_remedial nodes can be floor-fractured."
            )
        if not sub_nodes:
            raise ValueError("sub_nodes must contain at least one newly discovered sub-prerequisite.")

        created_nodes: list[dict[str, Any]] = []
        created_edges: list[dict[str, Any]] = []
        scope_id = parent["scope_id"]

        for spec in sub_nodes:
            sub_id = spec["node_id"]
            sub_bedrock = int(spec.get("bedrock_tier", 0))
            sub_exp = "bedrock" if sub_bedrock >= 1 else spec.get("expansion_status", "unexpanded")
            sub_role = spec.get("node_role", "dynamic_remedial")
            sub_bloom = spec.get("bloom_ceiling", "L3")
            sub_diff = float(spec.get("difficulty", max(0.25, parent["difficulty"] - 0.1)))
            created = self.upsert_node(
                node_id=sub_id,
                scope_id=scope_id,
                title=spec["title"],
                summary=spec.get("summary", ""),
                node_role=sub_role,
                expansion_status=sub_exp,
                bedrock_tier=sub_bedrock,
                bloom_ceiling=sub_bloom,
                difficulty=sub_diff,
                sources=spec.get("sources", parent["sources"]),
                mental_model_notes=spec.get("mental_model_notes", ""),
            )
            created_nodes.append(created)

            # Sub-node is a PREREQUISITE of parent; parent ENCOMPASSES sub-node.
            e_pre = self.upsert_edge(
                scope_id=scope_id,
                src_node_id=sub_id,
                dst_node_id=node_id,
                edge_type="PREREQUISITE",
                weight=float(spec.get("prereq_weight", 1.0)),
                axis_or_note=spec.get("edge_note", reason),
            )
            created_edges.append(e_pre)
            e_enc = self.upsert_edge(
                scope_id=scope_id,
                src_node_id=node_id,
                dst_node_id=sub_id,
                edge_type="ENCOMPASSING",
                weight=float(spec.get("encompassing_weight", 0.6)),
                axis_or_note=f"Parent '{node_id}' encompasses fractured sub-skill '{sub_id}'",
            )
            created_edges.append(e_enc)

            # Optional KPs/questions attached to the newly fractured sub-node
            # Accept either 'kps' or 'knowledge_points' defensively.
            for kp_spec in (spec.get("kps") or spec.get("knowledge_points") or []):
                self.upsert_kp_and_question(
                    kp_id=kp_spec["kp_id"],
                    node_id=sub_id,
                    kp_index=kp_spec.get("kp_index", 1),
                    title=kp_spec["title"],
                    bloom_level=kp_spec.get("bloom_level", "L2"),
                    micro_read=kp_spec.get("micro_read", ""),
                    worked_example=kp_spec.get("worked_example"),
                    key_prerequisites=kp_spec.get("key_prerequisites", []),
                    scaffolding_level=kp_spec.get("scaffolding_level", "high"),
                    questions=kp_spec.get("questions", []),
                )

        # Optional internal prerequisite chain between sub-nodes if specified
        for spec in sub_nodes:
            for dep in spec.get("depends_on", []):
                e_dep = self.upsert_edge(
                    scope_id=scope_id,
                    src_node_id=dep,
                    dst_node_id=spec["node_id"],
                    edge_type="PREREQUISITE",
                    weight=1.0,
                    axis_or_note="Internal ordering of fractured sub-prerequisites",
                )
                created_edges.append(e_dep)

        # Update parent node's expansion_status to 'expanded'
        self.conn.execute(
            "UPDATE nodes SET expansion_status = 'expanded' WHERE node_id = ?",
            (node_id,),
        )
        self.conn.commit()
        updated_parent = self.get_node(node_id)

        return {
            "parent_node": updated_parent,
            "created_sub_nodes": created_nodes,
            "created_edges": created_edges,
            "reason": reason,
        }

    # ------------------------------------------------------------------
    # Students, Mastery State, Attempts & Remediation Stack
    # ------------------------------------------------------------------
    def upsert_student(
        self,
        student_id: str,
        name: str,
        archetype: str = "human",
        ability: float = 1.0,
        working_memory_slots: int = 4,
        slip_rate: float = 0.05,
        bluff_tendency: float = 0.0,
        forgetting_rate: float = 1.0,
    ) -> dict[str, Any]:
        if archetype not in VALID_ARCHETYPES:
            raise ValueError(f"Invalid archetype '{archetype}'. Must be one of {VALID_ARCHETYPES}.")
        self.conn.execute(
            """
            INSERT INTO students(
                student_id, name, archetype, ability, working_memory_slots,
                slip_rate, bluff_tendency, forgetting_rate
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(student_id) DO UPDATE SET
                name = excluded.name,
                archetype = excluded.archetype,
                ability = excluded.ability,
                working_memory_slots = excluded.working_memory_slots,
                slip_rate = excluded.slip_rate,
                bluff_tendency = excluded.bluff_tendency,
                forgetting_rate = excluded.forgetting_rate
            """,
            (
                student_id,
                name,
                archetype,
                float(ability),
                int(working_memory_slots),
                float(slip_rate),
                float(bluff_tendency),
                float(forgetting_rate),
            ),
        )
        self.conn.commit()
        return self.get_student(student_id)  # type: ignore[return-value]

    def get_student(self, student_id: str) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM students WHERE student_id = ?", (student_id,)).fetchone()
        return dict(row) if row else None

    def get_or_create_mastery(self, student_id: str, node_id: str) -> dict[str, Any]:
        row = self.conn.execute(
            "SELECT * FROM mastery_state WHERE student_id = ? AND node_id = ?",
            (student_id, node_id),
        ).fetchone()
        if row is None:
            self.conn.execute(
                """
                INSERT INTO mastery_state(
                    student_id, node_id, status, reps, mastery_score,
                    due_day, last_seen_day, consecutive_unguided_passes, failure_notes_json
                )
                VALUES (?, ?, 'unseen', 0.0, 0.0, 0.0, NULL, 0, '[]')
                """,
                (student_id, node_id),
            )
            self.conn.commit()
            row = self.conn.execute(
                "SELECT * FROM mastery_state WHERE student_id = ? AND node_id = ?",
                (student_id, node_id),
            ).fetchone()
        return self._row_to_mastery(row)

    def _row_to_mastery(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "student_id": row["student_id"],
            "node_id": row["node_id"],
            "status": row["status"],
            "reps": float(row["reps"]),
            "mastery_score": float(row["mastery_score"]),
            "due_day": float(row["due_day"]),
            "last_seen_day": float(row["last_seen_day"]) if row["last_seen_day"] is not None else None,
            "consecutive_unguided_passes": int(row["consecutive_unguided_passes"]),
            "failure_notes": _from_json(row["failure_notes_json"], []),
        }

    def save_mastery(self, state: dict[str, Any]) -> dict[str, Any]:
        if state["status"] not in VALID_MASTERY_STATUSES:
            raise ValueError(f"Invalid mastery status '{state['status']}'")
        self.conn.execute(
            """
            INSERT INTO mastery_state(
                student_id, node_id, status, reps, mastery_score,
                due_day, last_seen_day, consecutive_unguided_passes, failure_notes_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(student_id, node_id) DO UPDATE SET
                status = excluded.status,
                reps = excluded.reps,
                mastery_score = excluded.mastery_score,
                due_day = excluded.due_day,
                last_seen_day = excluded.last_seen_day,
                consecutive_unguided_passes = excluded.consecutive_unguided_passes,
                failure_notes_json = excluded.failure_notes_json
            """,
            (
                state["student_id"],
                state["node_id"],
                state["status"],
                float(state["reps"]),
                float(state["mastery_score"]),
                float(state["due_day"]),
                state.get("last_seen_day"),
                int(state.get("consecutive_unguided_passes", 0)),
                _to_json(state.get("failure_notes"), []),
            ),
        )
        self.conn.commit()
        return self.get_or_create_mastery(state["student_id"], state["node_id"])

    def get_student_mastery_map(self, student_id: str, scope_id: str) -> dict[str, dict[str, Any]]:
        nodes = self.list_nodes(scope_id)
        rows = self.conn.execute(
            """
            SELECT ms.* FROM mastery_state ms
            JOIN nodes n ON n.node_id = ms.node_id
            WHERE ms.student_id = ? AND n.scope_id = ?
            """,
            (student_id, scope_id),
        ).fetchall()
        existing = {r["node_id"]: self._row_to_mastery(r) for r in rows}
        result: dict[str, dict[str, Any]] = {}
        for n in nodes:
            nid = n["node_id"]
            if nid in existing:
                result[nid] = existing[nid]
            else:
                result[nid] = {
                    "student_id": student_id,
                    "node_id": nid,
                    "status": "unseen",
                    "reps": 0.0,
                    "mastery_score": 0.0,
                    "due_day": 0.0,
                    "last_seen_day": None,
                    "consecutive_unguided_passes": 0,
                    "failure_notes": [],
                }
        return result

    def insert_attempt(
        self,
        student_id: str,
        node_id: str,
        kp_id: str | None,
        question_id: str | None,
        simulated_day: float,
        answer_text: str,
        diagnosis: str,
        assisted: bool,
        credit_awarded: float,
        notes: str = "",
    ) -> dict[str, Any]:
        if diagnosis not in VALID_DIAGNOSES:
            raise ValueError(f"Invalid diagnosis '{diagnosis}'")
        now = utc_now()
        cur = self.conn.execute(
            """
            INSERT INTO attempts(
                student_id, node_id, kp_id, question_id, simulated_day,
                answer_text, diagnosis, assisted, credit_awarded, notes, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                student_id,
                node_id,
                kp_id,
                question_id,
                float(simulated_day),
                answer_text,
                diagnosis,
                1 if assisted else 0,
                float(credit_awarded),
                notes,
                now,
            ),
        )
        self.conn.commit()
        row = self.conn.execute("SELECT * FROM attempts WHERE attempt_id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)

    def list_attempts(
        self, student_id: str, node_id: str | None = None
    ) -> list[dict[str, Any]]:
        if node_id is not None:
            rows = self.conn.execute(
                "SELECT * FROM attempts WHERE student_id = ? AND node_id = ? ORDER BY attempt_id",
                (student_id, node_id),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM attempts WHERE student_id = ? ORDER BY attempt_id",
                (student_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_active_remediation_stack(self, student_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT * FROM remediation_stack
            WHERE student_id = ? AND active = 1
            ORDER BY depth DESC, stack_id DESC
            """,
            (student_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def push_remediation(
        self,
        student_id: str,
        node_id: str,
        kp_id: str | None = None,
        reason: str = "",
    ) -> dict[str, Any]:
        active = self.get_active_remediation_stack(student_id)
        # Avoid duplicate consecutive push for the exact same node
        if active and active[0]["node_id"] == node_id:
            return active[0]
        next_depth = (active[0]["depth"] + 1) if active else 0
        now = utc_now()
        cur = self.conn.execute(
            """
            INSERT INTO remediation_stack(student_id, node_id, kp_id, reason, depth, active, created_at)
            VALUES (?, ?, ?, ?, ?, 1, ?)
            """,
            (student_id, node_id, kp_id, reason, next_depth, now),
        )
        self.conn.commit()
        row = self.conn.execute(
            "SELECT * FROM remediation_stack WHERE stack_id = ?", (cur.lastrowid,)
        ).fetchone()
        return dict(row)

    def pop_remediation(
        self,
        student_id: str,
        stack_id: int | None = None,
        node_id: str | None = None,
    ) -> dict[str, Any] | None:
        if stack_id is not None:
            row = self.conn.execute(
                "SELECT * FROM remediation_stack WHERE stack_id = ? AND student_id = ? AND active = 1",
                (stack_id, student_id),
            ).fetchone()
        elif node_id is not None:
            row = self.conn.execute(
                """
                SELECT * FROM remediation_stack
                WHERE student_id = ? AND node_id = ? AND active = 1
                ORDER BY depth DESC, stack_id DESC LIMIT 1
                """,
                (student_id, node_id),
            ).fetchone()
        else:
            row = self.conn.execute(
                """
                SELECT * FROM remediation_stack
                WHERE student_id = ? AND active = 1
                ORDER BY depth DESC, stack_id DESC LIMIT 1
                """,
                (student_id,),
            ).fetchone()
        if row is None:
            return None
        self.conn.execute(
            "UPDATE remediation_stack SET active = 0 WHERE stack_id = ?", (row["stack_id"],)
        )
        self.conn.commit()
        popped = dict(row)
        popped["active"] = 0
        return popped
