"""Tests for SQLite Knowledge Graph schema, DAG cycle rejection, Bloom cap, Floor-Breaking & FIRe."""

from __future__ import annotations

from pathlib import Path

import pytest

from knowledge_rinser.border import record_attempt
from knowledge_rinser.db import KnowledgeRinserDB
from knowledge_rinser.fire import (
    compute_learning_speed,
    get_learner_mastery,
    propagate_fire_credit,
    propagate_fire_penalty,
    select_next_task,
)
from knowledge_rinser.seed_paging import FLOOR_EXPANSION_CATALOG, SCOPE_ID, seed_memory_paging


def test_sqlite_schema_9_tables_and_wal_mode(tmp_path: Path) -> None:
    db_file = tmp_path / "kr_test.db"
    with KnowledgeRinserDB(db_file) as db:
        mode = db.conn.execute("PRAGMA journal_mode;").fetchone()[0]
        fk = db.conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        assert str(mode).lower() == "wal"
        assert fk == 1

        tables = {
            r[0]
            for r in db.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        expected_tables = {
            "scopes",
            "nodes",
            "edges",
            "knowledge_points",
            "questions",
            "students",
            "mastery_state",
            "attempts",
            "remediation_stack",
        }
        assert tables == expected_tables


def test_edge_cycle_rejection_on_prereq_and_encompassing() -> None:
    with KnowledgeRinserDB(":memory:") as db:
        db.create_scope("s1", "Cycle Test")
        for nid in ("a", "b", "c"):
            db.upsert_node(nid, "s1", f"Node {nid.upper()}")

        # PREREQUISITE chain a -> b -> c is valid
        db.upsert_edge("s1", "a", "b", "PREREQUISITE", weight=1.0)
        db.upsert_edge("s1", "b", "c", "PREREQUISITE", weight=1.0)

        # Direct & transitive PREREQUISITE cycles must be rejected
        with pytest.raises(ValueError, match="Cycle detected"):
            db.upsert_edge("s1", "c", "a", "PREREQUISITE", weight=1.0)
        with pytest.raises(ValueError, match="Self-loop"):
            db.upsert_edge("s1", "a", "a", "PREREQUISITE", weight=1.0)

        # ENCOMPASSING chain c -> b -> a is valid (opposite direction of PREREQUISITE)
        db.upsert_edge("s1", "c", "b", "ENCOMPASSING", weight=0.7)
        db.upsert_edge("s1", "b", "a", "ENCOMPASSING", weight=0.6)
        with pytest.raises(ValueError, match="Cycle detected"):
            db.upsert_edge("s1", "a", "c", "ENCOMPASSING", weight=0.5)

        # CONTRASTS_WITH allows bidirectional comparison without cycle errors
        db.upsert_edge("s1", "a", "b", "CONTRASTS_WITH", axis_or_note="Contrast A vs B")
        db.upsert_edge("s1", "b", "a", "CONTRASTS_WITH", axis_or_note="Reverse contrast")


def test_bloom_ceiling_rejects_above_l4() -> None:
    with KnowledgeRinserDB(":memory:") as db:
        db.create_scope("s1", "Bloom Test")
        with pytest.raises(ValueError, match="L1..L4"):
            db.upsert_node("n_bad", "s1", "Too High", bloom_ceiling="L5")

        db.upsert_node("n_ok", "s1", "Valid Node", bloom_ceiling="L3")
        with pytest.raises(ValueError, match="L1..L4"):
            db.upsert_kp_and_question(
                kp_id="kp_bad",
                node_id="n_ok",
                kp_index=1,
                title="Bad KP",
                bloom_level="L6",
            )
        # Question Bloom exceeding node's ceiling (L3) is also rejected
        with pytest.raises(ValueError, match="exceeds node ceiling"):
            db.upsert_kp_and_question(
                kp_id="kp_ok",
                node_id="n_ok",
                kp_index=1,
                title="OK KP",
                bloom_level="L3",
                question={
                    "question_id": "q_too_high",
                    "bloom_level": "L4",
                    "prompt": "Exceeds L3 node ceiling",
                    "question_kind": "analyze",
                },
            )


def test_seed_memory_paging_knowledge_front_and_prerequisites() -> None:
    with KnowledgeRinserDB(":memory:") as db:
        summary = seed_memory_paging(db)
        assert summary["coherence_audit"]["passed"] is True
        assert summary["node_count"] == 11

        front = db.get_knowledge_front(SCOPE_ID)
        assert front["coherence_audit"]["is_dag"] is True
        assert len(front["abstraction_axioms"]) == 3
        assert len(front["comparison_pairs"]) >= 4
        assert len(front["horizon_nodes"]) == 2
        assert front["layers"][0]["nodes"][0]["node_id"] == "addr_vs_value"

        prereqs = db.get_prerequisites("basic_paging_model")
        direct_ids = {p["node_id"] for p in prereqs["direct_prerequisites"]}
        assert direct_ids == {"virtual_isolation_need", "lookup_indirection", "chunk_and_offset_split"}
        recursive_ids = {p["node_id"] for p in prereqs["recursive_prerequisites"]}
        assert "addr_vs_value" in recursive_ids
        assert prereqs["is_axiom_boundary"] is False

        bedrock_info = db.get_prerequisites("addr_vs_value")
        assert bedrock_info["is_axiom_boundary"] is True
        assert bedrock_info["can_fracture_floor"] is False


def test_dynamic_floor_breaking_and_bedrock_protection() -> None:
    with KnowledgeRinserDB(":memory:") as db:
        seed_memory_paging(db)

        # Reject fracturing bedrock_tier == 1 node
        with pytest.raises(ValueError, match="Cannot fracture bedrock"):
            db.expand_floor_node(
                "addr_vs_value",
                [{"node_id": "transistor_physics", "title": "MOSFET gates"}],
            )

        # Fracture unexpanded floor_boundary node 'chunk_and_offset_split'
        res = db.expand_floor_node(
            "chunk_and_offset_split",
            FLOOR_EXPANSION_CATALOG["chunk_and_offset_split"],
            reason="Learner struggled with hex/bit split",
        )
        assert res["parent_node"]["expansion_status"] == "expanded"
        created_ids = {n["node_id"] for n in res["created_sub_nodes"]}
        assert created_ids == {"integer_div_mod_chunks", "power_of_two_bit_masking"}

        # Verify newly persisted prerequisites & encompassing edges
        prereq_info = db.get_prerequisites("chunk_and_offset_split")
        direct_ids = {p["node_id"] for p in prereq_info["direct_prerequisites"]}
        assert "integer_div_mod_chunks" in direct_ids
        assert "power_of_two_bit_masking" in direct_ids

        # Fractured bedrock sub-node itself cannot be fractured further
        with pytest.raises(ValueError, match="Cannot fracture bedrock"):
            db.expand_floor_node(
                "integer_div_mod_chunks",
                [{"node_id": "peano_axioms", "title": "Peano Arithmetic"}],
            )


def test_fire_downward_credit_cutoff_and_upward_penalty() -> None:
    with KnowledgeRinserDB(":memory:") as db:
        seed_memory_paging(db)
        db.upsert_student("weak_s", "Weak", archetype="weak", ability=0.35)
        db.upsert_student("normal_s", "Normal", archetype="normal", ability=1.0)

        # Initialize practiced basics for both students
        for sid in ("weak_s", "normal_s"):
            for nid in ("chunk_and_offset_split", "lookup_indirection", "basic_paging_model"):
                db.save_mastery(
                    {
                        "student_id": sid,
                        "node_id": nid,
                        "status": "mastered",
                        "reps": 1.0,
                        "mastery_score": 0.85,
                        "due_day": 1.0,
                        "last_seen_day": 0.0,
                        "consecutive_unguided_passes": 2,
                        "failure_notes": [],
                    }
                )

        # Weak student: learning_speed on address_translation_vpn_offset (diff=0.65) = 0.35/0.65 = 0.538 < 1.0
        assert compute_learning_speed(0.35, 0.65) < 1.0
        weak_fire = propagate_fire_credit(db, "weak_s", "address_translation_vpn_offset", current_day=2.0)
        assert weak_fire["suppressed"] is True
        assert weak_fire["propagated"] == []
        assert db.get_or_create_mastery("weak_s", "basic_paging_model")["reps"] == 1.0

        # Normal student: learning_speed = 1.0/0.65 = 1.538 >= 1.0 -> downward credit applied!
        normal_fire = propagate_fire_credit(db, "normal_s", "address_translation_vpn_offset", current_day=2.0)
        assert normal_fire["suppressed"] is False
        prop_ids = {p["node_id"] for p in normal_fire["propagated"]}
        assert "basic_paging_model" in prop_ids
        assert "chunk_and_offset_split" in prop_ids
        assert db.get_or_create_mastery("normal_s", "basic_paging_model")["reps"] > 1.0
        assert db.get_or_create_mastery("normal_s", "basic_paging_model")["due_day"] > 2.0

        # Upward failure penalty: failing chunk_and_offset_split penalizes encompassing basic_paging_model
        before_score = db.get_or_create_mastery("normal_s", "basic_paging_model")["mastery_score"]
        pen = propagate_fire_penalty(db, "normal_s", "chunk_and_offset_split", current_day=2.5)
        pen_ids = {p["node_id"] for p in pen["penalized"]}
        assert "basic_paging_model" in pen_ids
        after_score = db.get_or_create_mastery("normal_s", "basic_paging_model")["mastery_score"]
        assert after_score < before_score


def test_spaced_repetition_compression_and_remediation_priority() -> None:
    with KnowledgeRinserDB(":memory:") as db:
        seed_memory_paging(db)
        db.upsert_student("fast_s", "Fast", archetype="strong", ability=1.4)

        # Make basics + basic_paging_model + address_translation_vpn_offset all due on day 5.0
        for nid in (
            "addr_vs_value",
            "virtual_isolation_need",
            "lookup_indirection",
            "chunk_and_offset_split",
            "basic_paging_model",
            "address_translation_vpn_offset",
        ):
            db.save_mastery(
                {
                    "student_id": "fast_s",
                    "node_id": nid,
                    "status": "mastered",
                    "reps": 1.0,
                    "mastery_score": 0.85,
                    "due_day": 1.0,
                    "last_seen_day": 0.0,
                    "consecutive_unguided_passes": 2,
                    "failure_notes": [],
                }
            )

        # Compression should select address_translation_vpn_offset (covers multiple due descendants)
        task = select_next_task(db, "fast_s", SCOPE_ID, current_day=5.0)
        assert task["task_type"] == "review_compressed"
        assert task["node"]["node_id"] == "address_translation_vpn_offset"
        assert len(task["compressed_due_nodes"]) >= 3

        # Active remediation_stack MUST preempt compressed reviews!
        db.push_remediation("fast_s", "lookup_indirection", reason="Explicit remediation test")
        rem_task = select_next_task(db, "fast_s", SCOPE_ID, current_day=5.0)
        assert rem_task["task_type"] == "remediation"
        assert rem_task["node"]["node_id"] == "lookup_indirection"

        # Learner mastery report exposes learning_speed, due_topics, and remediation_stack
        m = get_learner_mastery(db, "fast_s", SCOPE_ID, current_day=5.0)
        assert len(m["remediation_stack"]) == 1
        assert len(m["due_topics"]) == 6


def test_fire_early_review_timeliness_discount() -> None:
    """Math Academy FIRe Rule #2: early implicit reps are discounted; due implicit reps get full credit."""
    with KnowledgeRinserDB(":memory:") as db:
        seed_memory_paging(db)
        db.upsert_student("n1", "Normal", archetype="normal", ability=1.0)
        # Child lookup_indirection was just practiced on day 0.0 and is not due until day 10.0
        db.save_mastery(
            {
                "student_id": "n1",
                "node_id": "lookup_indirection",
                "status": "mastered",
                "reps": 2.0,
                "mastery_score": 0.90,
                "due_day": 10.0,
                "last_seen_day": 0.0,
                "consecutive_unguided_passes": 2,
                "failure_notes": [],
            }
        )
        # Early implicit rep on day 1.0 (only 10% of scheduled interval elapsed -> discounted!)
        early = propagate_fire_credit(db, "n1", "basic_paging_model", current_day=1.0, base_credit=1.0)
        early_entry = next(p for p in early["propagated"] if p["node_id"] == "lookup_indirection")
        assert early_entry["timeliness_discount"] < 0.5
        assert early_entry["credit_added"] < early_entry["path_weight"]

        # Due implicit rep on day 12.0 (past due_day -> full timeliness_discount == 1.0)
        due = propagate_fire_credit(db, "n1", "basic_paging_model", current_day=12.0, base_credit=1.0)
        due_entry = next(p for p in due["propagated"] if p["node_id"] == "lookup_indirection")
        assert due_entry["timeliness_discount"] == 1.0
        assert due_entry["credit_added"] == due_entry["path_weight"]
