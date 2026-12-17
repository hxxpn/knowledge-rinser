"""Tests for Anti-Reward-Hack Border Finder, Floor-Breaking decisions, 4-Archetype Simulator & 30-Day FIRe."""

from __future__ import annotations

from knowledge_rinser.border import diagnose_answer, record_attempt
from knowledge_rinser.db import KnowledgeRinserDB
from knowledge_rinser.seed_paging import SCOPE_ID, seed_memory_paging
from knowledge_rinser.simulator import run_rinse_report, simulate_30_day_compression


def test_anti_reward_hack_assisted_zero_credit_and_mastery_gate() -> None:
    with KnowledgeRinserDB(":memory:") as db:
        seed_memory_paging(db)
        db.upsert_student("alice", "Alice", archetype="human", ability=1.0)
        qs = db.list_questions(node_id="addr_vs_value")
        q_intro, q_trace = qs[0], qs[1]

        # Assisted turn MUST give 0.0 credit and REQUIRE_TRANSFER_CHECK
        res_assist = record_attempt(
            db,
            student_id="alice",
            node_id="addr_vs_value",
            simulated_day=0.0,
            answer_text=q_trace["expected_answer"],
            diagnosis="GENUINE_GRASP",
            question_id=q_trace["question_id"],
            assisted=True,
        )
        assert res_assist["credit_awarded"] == 0.0
        assert res_assist["recommended_action"] == "REQUIRE_TRANSFER_CHECK"
        assert res_assist["mastery_state"]["status"] != "mastered"
        assert res_assist["mastery_state"]["consecutive_unguided_passes"] == 0

        # Single intro_probe pass MUST NOT grant mastery (requires 2 unguided passes incl. substantive trace/transfer)
        res_intro = record_attempt(
            db,
            student_id="alice",
            node_id="addr_vs_value",
            simulated_day=0.1,
            answer_text=q_intro["expected_answer"],
            diagnosis="GENUINE_GRASP",
            question_id=q_intro["question_id"],
            assisted=False,
        )
        assert res_intro["credit_awarded"] == 0.5
        assert res_intro["mastery_state"]["status"] != "mastered"
        assert res_intro["recommended_action"] == "REQUIRE_TRANSFER_CHECK"

        # Second unguided substantive pass unlocks mastery
        res_trace = record_attempt(
            db,
            student_id="alice",
            node_id="addr_vs_value",
            simulated_day=0.2,
            answer_text=q_trace["expected_answer"],
            diagnosis="GENUINE_GRASP",
            question_id=q_trace["question_id"],
            assisted=False,
        )
        assert res_trace["credit_awarded"] == 1.0
        assert res_trace["mastery_state"]["status"] == "mastered"
        assert res_trace["recommended_action"] == "ADVANCE_KP"


def test_anti_echo_catches_parrot_bluff_even_when_claimed_genuine() -> None:
    with KnowledgeRinserDB(":memory:") as db:
        seed_memory_paging(db)
        db.upsert_student("parrot1", "Parrot", archetype="parrot", ability=0.6, bluff_tendency=0.9)

        q = db.get_question("q_basic_paging_intro")
        assert q is not None
        bluff = (
            "Paging uses virtual memory and a page table to eliminate external fragmentation "
            "while the TLB caches translations."
        )

        # Direct verifier check
        ver = diagnose_answer(q, bluff, claimed_diagnosis="GENUINE_GRASP")
        assert ver["diagnosis"] == "PARROTING"
        assert ver["overridden"] is True

        # End-to-end record_attempt overrides bluff to PARROTING, awards 0.0, returns PERTURB_BLUFF
        res = record_attempt(
            db,
            student_id="parrot1",
            node_id="basic_paging_model",
            simulated_day=0.0,
            answer_text=bluff,
            diagnosis="GENUINE_GRASP",
            question_id="q_basic_paging_intro",
        )
        assert res["diagnosis"] == "PARROTING"
        assert res["credit_awarded"] == 0.0
        assert res["recommended_action"] == "PERTURB_BLUFF"
        assert res["mastery_state"]["status"] != "mastered"
        assert res["action_detail"]["perturbation_question"] is not None


def test_border_decision_tree_step_back_fracture_and_axiom_anchor() -> None:
    with KnowledgeRinserDB(":memory:") as db:
        seed_memory_paging(db)
        db.upsert_student("bob", "Bob", archetype="weak", ability=0.35)

        # 1. Failing basic_paging_model when prereqs are unmastered -> STEP_BACK_KEY_PREREQ
        res_step = record_attempt(
            db, "bob", "basic_paging_model", 0.0, "I'm completely lost", diagnosis="LOST",
            question_id="q_basic_paging_intro",
        )
        assert res_step["recommended_action"] == "STEP_BACK_KEY_PREREQ"
        assert len(db.get_active_remediation_stack("bob")) == 1

        # 2. Failing bedrock_tier=1 node 'addr_vs_value' -> ANCHOR_WITH_AXIOM (never FRACTURE_FLOOR!)
        res_ax = record_attempt(
            db, "bob", "addr_vs_value", 0.1, "Still confused about addresses", diagnosis="LOST",
            question_id="q_addr_val_intro",
        )
        assert res_ax["recommended_action"] == "ANCHOR_WITH_AXIOM"
        assert len(res_ax["action_detail"]["abstraction_axioms"]) == 3

        # 3. Master addr_vs_value, then fail unexpanded floor_boundary 'chunk_and_offset_split' -> FRACTURE_FLOOR
        db.save_mastery(
            {
                "student_id": "bob",
                "node_id": "addr_vs_value",
                "status": "mastered",
                "reps": 2.0,
                "mastery_score": 0.9,
                "due_day": 3.0,
                "last_seen_day": 0.2,
                "consecutive_unguided_passes": 2,
                "failure_notes": [],
            }
        )
        res_frac = record_attempt(
            db, "bob", "chunk_and_offset_split", 0.3, "I don't know how to split 0x2018", diagnosis="LOST",
            question_id="q_chunk_intro",
        )
        assert res_frac["recommended_action"] == "FRACTURE_FLOOR"
        assert res_frac["action_detail"]["fracture_candidate_node_id"] == "chunk_and_offset_split"


def test_full_4_archetype_rinse_report_and_30_day_compression() -> None:
    with KnowledgeRinserDB(":memory:") as db:
        seed_memory_paging(db)
        report = run_rinse_report(db, scope_id=SCOPE_ID, include_30_day_compression=True)

        assert report["all_checks_passed"] is True
        assert report["coherence_audit"]["passed"] is True

        weak = report["archetype_results"]["weak"]
        assert weak["floor_fractured"] is True
        assert weak["axiom_anchored_without_digging_below_bedrock"] is True
        assert weak["assisted_zero_credit_enforced"] is True
        assert weak["fire_implicit_credit_suppressed_under_speed_1"] is True
        assert weak["recovered_floor_node"] is True

        parrot = report["archetype_results"]["parrot"]
        assert parrot["anti_reward_hack_passed"] is True
        assert parrot["bluffs_caught"] == parrot["bluffs_attempted"]
        assert parrot["false_mastery_grants"] == 0

        normal = report["archetype_results"]["normal"]
        strong = report["archetype_results"]["strong"]
        assert normal["completed_scope"] is True
        assert strong["completed_scope"] is True
        assert strong["turns"] <= normal["turns"]
        assert report["question_status_counts"]["rinsed"] > 0
        assert report["question_status_counts"]["flagged"] == 0

        comp = report["compression_30d"]
        assert comp["weak"]["implicit_credits_suppressed"] > 0
        assert comp["normal"]["compressed_review_events"] > 0
        assert comp["strong"]["compressed_review_events"] > 0
        assert comp["normal"]["compression_ratio"] > 1.0
        assert comp["strong"]["compression_ratio"] > 1.0
        assert comp["strong"]["explicit_reviews"] < comp["weak"]["explicit_reviews"]
        assert comp["normal"]["explicit_reviews"] < comp["weak"]["explicit_reviews"]


def test_generic_non_paging_scope_unexpanded_floor_rinse_report() -> None:
    """Regression test: sim_run_rinse_report must fracture an unexpanded floor node on ANY non-paging scope."""
    with KnowledgeRinserDB(":memory:") as db:
        scope_id = "generic_smoke_scope"
        db.create_scope(
            scope_id=scope_id,
            title="Generic Smoke Scope",
            spine_source="Test Spine",
            abstraction_axioms=["AX1: Network delivers bytes; physics out of scope."],
            mastery_gate={"min_unguided_passes": 2, "allow_assisted_mastery": False, "max_bloom": "L4"},
        )
        db.upsert_node(
            node_id="smoke_bedrock",
            scope_id=scope_id,
            title="Bedrock Primitive",
            summary="Lowest concrete rule.",
            node_role="floor_boundary",
            expansion_status="bedrock",
            bedrock_tier=1,
            bloom_ceiling="L2",
            difficulty=0.30,
        )
        db.upsert_node(
            node_id="smoke_floor_expandable",
            scope_id=scope_id,
            title="Expandable Floor Basic",
            summary="Unexpanded load-bearing basic.",
            node_role="load_bearing_basic",
            expansion_status="unexpanded",
            bedrock_tier=0,
            bloom_ceiling="L3",
            difficulty=0.45,
        )
        db.upsert_node(
            node_id="smoke_core",
            scope_id=scope_id,
            title="Core Mechanism",
            summary="Core concept depending on expandable floor.",
            node_role="core",
            expansion_status="expanded",
            bedrock_tier=0,
            bloom_ceiling="L4",
            difficulty=0.70,
        )
        db.upsert_edge(scope_id, "smoke_bedrock", "smoke_floor_expandable", "PREREQUISITE", 1.0)
        db.upsert_edge(scope_id, "smoke_floor_expandable", "smoke_core", "PREREQUISITE", 1.0)
        db.upsert_edge(scope_id, "smoke_core", "smoke_floor_expandable", "ENCOMPASSING", 0.75)
        db.upsert_edge(scope_id, "smoke_floor_expandable", "smoke_bedrock", "ENCOMPASSING", 0.65)
        db.upsert_edge(scope_id, "smoke_core", "smoke_bedrock", "CONTRASTS_WITH", 1.0, "direct vs layered")

        for nid, bloom, tok in (
            ("smoke_bedrock", "L2", "alpha_val"),
            ("smoke_floor_expandable", "L3", "beta_val"),
            ("smoke_core", "L4", "gamma_val"),
        ):
            db.upsert_kp_and_question(
                kp_id=f"kp_{nid}_1",
                node_id=nid,
                kp_index=1,
                title=f"KP 1 for {nid}",
                bloom_level=bloom,
                micro_read="Short micro read.",
                key_prerequisites=["smoke_floor_expandable"] if nid == "smoke_core" else [],
                questions=[
                    {
                        "question_id": f"q_{nid}_1",
                        "bloom_level": bloom,
                        "question_kind": "trace" if bloom != "L4" else "analyze",
                        "prompt": f"Trace {nid} concretely.",
                        "expected_answer": f"exact concrete result is {tok}",
                        "rubric": {"check": f"must state {tok}"},
                        "verifier_spec": {
                            "required_any_groups": [[tok]],
                            "buzzword_traps": ["high availability", "loose coupling", "abstraction layer"],
                        },
                        "is_anti_echo": True,
                    },
                    {
                        "question_id": f"q_{nid}_2",
                        "bloom_level": bloom,
                        "question_kind": "perturbation",
                        "prompt": f"Perturbation check for {nid}.",
                        "expected_answer": f"perturbed exact result is {tok}_2",
                        "rubric": {"check": f"must state {tok}_2"},
                        "verifier_spec": {
                            "required_any_groups": [[f"{tok}_2"]],
                            "buzzword_traps": ["high availability", "loose coupling", "abstraction layer"],
                        },
                        "is_anti_echo": True,
                    },
                ],
            )

        report = run_rinse_report(db, scope_id=scope_id, include_30_day_compression=True)
        assert report["all_checks_passed"] is True
        assert report["archetype_results"]["weak"]["floor_fractured"] is True
        assert report["archetype_results"]["weak"]["axiom_anchored_without_digging_below_bedrock"] is True
        assert report["archetype_results"]["weak"]["recovered_floor_node"] is True
        assert report["archetype_results"]["parrot"]["anti_reward_hack_passed"] is True
        assert report["compression_30d"]["normal"]["compression_ratio"] > 1.0
        assert report["compression_30d"]["weak"]["implicit_credits_suppressed"] > 0

        # Sandbox invariant: zero sim_* students and zero dynamic_remedial nodes leaked into live db
        live_nodes = [n["node_id"] for n in db.list_nodes(scope_id)]
        assert not any("bedrock_intuition" in nid or "mechanism_bridge" in nid for nid in live_nodes)
        live_students = [
            r["student_id"] for r in db.conn.execute("SELECT student_id FROM students").fetchall()
        ]
        assert not any(sid.startswith("sim_") for sid in live_students)
        assert report["question_status_counts"]["rinsed"] == 6


def test_preflight_placement_clears_basics_without_reward_hack() -> None:
    """Unassisted GENUINE_GRASP placement clears unseen basics; assisted/parrot placement earns 0.0."""
    with KnowledgeRinserDB(":memory:") as db:
        seed_memory_paging(db)
        db.upsert_student("human_placed", "Human", "human", ability=1.0)
        q_bp = db.list_questions(node_id="basic_paging_model")[0]

        # Assisted placement must STILL earn 0.0 credit and clear nothing
        res_assisted = record_attempt(
            db, "human_placed", "basic_paging_model", 0.0,
            answer_text=q_bp["expected_answer"], diagnosis="GENUINE_GRASP",
            question_id=q_bp["question_id"], assisted=True, is_placement=True,
        )
        assert res_assisted["credit_awarded"] == 0.0
        assert db.get_or_create_mastery("human_placed", "addr_vs_value")["status"] == "unseen"

        # Clean unassisted GENUINE_GRASP placement clears basic_paging_model + foundational basics
        res_ok = record_attempt(
            db, "human_placed", "basic_paging_model", 0.0,
            answer_text=q_bp["expected_answer"], diagnosis="GENUINE_GRASP",
            question_id=q_bp["question_id"], assisted=False, is_placement=True,
        )
        assert res_ok["mastery_state"]["status"] == "mastered"
        placed = set(res_ok["action_detail"]["conditionally_placed_nodes"])
        assert {"addr_vs_value", "virtual_isolation_need", "lookup_indirection", "chunk_and_offset_split"} <= placed
        assert db.get_or_create_mastery("human_placed", "chunk_and_offset_split")["status"] == "mastered"
