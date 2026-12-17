"""4-Archetype Student Simulator (Weak / Parrot / Normal / Strong), Question Rinser & 30-Day FIRe Benchmark.

Scope-agnostic: works on any Knowledge Graph scope stored in SQLite (Memory Paging,
Event-Driven Architecture, Consistent Hashing, Query Execution Engines, WAL/ARIES, Raft, etc.).
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

from .border import DEFAULT_BUZZWORDS, record_attempt
from .db import KnowledgeRinserDB
from .fire import compute_learning_speed, get_learner_mastery, select_next_task
from .seed_paging import FLOOR_EXPANSION_CATALOG, SCOPE_ID, seed_memory_paging


def _build_domain_bluff(question: dict[str, Any], node: dict[str, Any]) -> str:
    """Synthesize a domain-specific textbook buzzword bluff without concrete trace values."""
    spec = question.get("verifier_spec") or {}
    traps: list[str] = list(spec.get("buzzword_traps") or [])
    if len(traps) >= 2:
        joined = ", ".join(traps[:3])
        return (
            f"In general, {node['title']} relies on {joined} as a clean architectural "
            f"abstraction layer to improve scalability, performance, and reliability."
        )
    if len(traps) == 1:
        return (
            f"Essentially {node['title']} uses {traps[0]} and an abstraction layer "
            f"to optimize the system automatically."
        )
    return (
        f"In {node['title']}, the system uses {DEFAULT_BUZZWORDS[0]} and {DEFAULT_BUZZWORDS[-1]} "
        f"to handle the trade-offs seamlessly."
    )


def _generic_floor_expansion(node: dict[str, Any]) -> list[dict[str, Any]]:
    """Fallback 2-node dynamic floor-breaking blueprint for any scope without a custom catalog entry."""
    base_id = node["node_id"]
    title = node["title"]
    bedrock_id = f"{base_id}__bedrock_intuition"
    bridge_id = f"{base_id}__mechanism_bridge"
    return [
        {
            "node_id": bedrock_id,
            "title": f"Foundational Mental Model for {title}",
            "summary": f"Concrete everyday intuition anchoring {title} directly above the scope's Abstraction Axioms.",
            "node_role": "dynamic_remedial",
            "expansion_status": "bedrock",
            "bedrock_tier": 1,
            "bloom_ceiling": "L2",
            "difficulty": 0.25,
            "mental_model_notes": f"Hold the single smallest concrete invariant of {title} before adding notation.",
            "encompassing_weight": 0.65,
            "kps": [
                {
                    "kp_id": f"kp_{bedrock_id}_1",
                    "kp_index": 1,
                    "title": f"Concrete intuition check for {title}",
                    "bloom_level": "L2",
                    "micro_read": f"Start from the scope's abstraction axiom and trace one tiny 2-step example of {title}.",
                    "worked_example": {
                        "subgoals": [
                            "1. Name the concrete input state",
                            "2. Apply the single core rule once",
                            "3. State the exact output state",
                        ]
                    },
                    "scaffolding_level": "full_worked",
                    "questions": [
                        {
                            "question_id": f"q_{bedrock_id}_1",
                            "bloom_level": "L2",
                            "question_kind": "trace",
                            "prompt": f"Trace one minimal concrete instance of {title}: state the input, single transition, and resulting state.",
                            "expected_answer": "concrete input state -> single transition -> verified output state",
                            "rubric": {"check": "names concrete input, single step, and output"},
                            "verifier_spec": {
                                "required_any_groups": [["input"], ["transition", "step"], ["output", "state"]],
                                "buzzword_traps": ["abstraction layer", "scalability"],
                            },
                            "is_anti_echo": True,
                        },
                        {
                            "question_id": f"q_{bedrock_id}_2",
                            "bloom_level": "L2",
                            "question_kind": "transfer",
                            "prompt": f"Transfer check for {title}: if the input changes by 1 unit, what exact part of the output changes?",
                            "expected_answer": "only the directly dependent output slot shifts by 1 unit",
                            "rubric": {"check": "predicts exact delta without jargon"},
                            "verifier_spec": {
                                "required_any_groups": [["dependent", "output", "slot"], ["1", "shifts", "changes"]],
                                "buzzword_traps": ["abstraction layer", "automatically"],
                            },
                            "is_anti_echo": True,
                        },
                    ],
                }
            ],
        },
        {
            "node_id": bridge_id,
            "title": f"Operational Bridge into {title}",
            "summary": f"Connects the foundational intuition directly to the mechanics of {title}.",
            "node_role": "dynamic_remedial",
            "expansion_status": "unexpanded",
            "bedrock_tier": 0,
            "bloom_ceiling": "L3",
            "difficulty": 0.35,
            "depends_on": [bedrock_id],
            "encompassing_weight": 0.75,
            "kps": [
                {
                    "kp_id": f"kp_{bridge_id}_1",
                    "kp_index": 1,
                    "title": f"Bridging intuition to {title}",
                    "bloom_level": "L3",
                    "micro_read": f"Map the concrete invariant directly onto the structure used by {title}.",
                    "worked_example": {
                        "subgoals": [
                            "1. Map the invariant to the mechanism",
                            "2. Verify one edge case",
                        ]
                    },
                    "scaffolding_level": "guided",
                    "questions": [
                        {
                            "question_id": f"q_{bridge_id}_1",
                            "bloom_level": "L3",
                            "question_kind": "apply",
                            "prompt": f"Apply the bedrock invariant to solve one guided step of {title} and name the edge case.",
                            "expected_answer": "apply invariant step -> edge case bounded cleanly",
                            "rubric": {"check": "bridges invariant to mechanism and bounds edge case"},
                            "verifier_spec": {
                                "required_any_groups": [["invariant", "step"], ["edge case", "bounded"]],
                                "buzzword_traps": ["abstraction layer", "seamlessly"],
                            },
                            "is_anti_echo": True,
                        },
                        {
                            "question_id": f"q_{bridge_id}_2",
                            "bloom_level": "L3",
                            "question_kind": "transfer",
                            "prompt": f"Unguided transfer: what breaks in {title} if this bridge step is skipped?",
                            "expected_answer": "skipping the bridge step violates the invariant and corrupts the result",
                            "rubric": {"check": "states concrete failure when bridge is omitted"},
                            "verifier_spec": {
                                "required_any_groups": [["violates", "corrupts", "breaks"], ["invariant", "result"]],
                                "buzzword_traps": ["abstraction layer", "performance"],
                            },
                            "is_anti_echo": True,
                        },
                    ],
                }
            ],
        },
    ]


@dataclass
class SimulatedStudent:
    """Programmatic learner with latent mastery, working memory, slip rate, and bluff tendency."""

    student_id: str
    name: str
    archetype: str
    ability: float
    working_memory_slots: int
    slip_rate: float
    bluff_tendency: float
    forgetting_rate: float
    latent_mastery: dict[str, float] = field(default_factory=dict)
    seed: int = 42

    def __post_init__(self) -> None:
        self.rng = random.Random(self.seed)

    def register(self, db: KnowledgeRinserDB) -> dict[str, Any]:
        return db.upsert_student(
            student_id=self.student_id,
            name=self.name,
            archetype=self.archetype,
            ability=self.ability,
            working_memory_slots=self.working_memory_slots,
            slip_rate=self.slip_rate,
            bluff_tendency=self.bluff_tendency,
            forgetting_rate=self.forgetting_rate,
        )

    def learn_from_scaffolding(self, node_id: str, delta: float = 0.40) -> None:
        cur = self.latent_mastery.get(node_id, 0.2)
        self.latent_mastery[node_id] = min(1.0, round(cur + delta, 3))

    def answer_question(
        self,
        question: dict[str, Any],
        node: dict[str, Any],
        assisted: bool = False,
        force_bluff: bool = False,
    ) -> tuple[str, str | None]:
        """Return (answer_text, optional_claimed_diagnosis)."""
        nid = node["node_id"]
        if assisted:
            self.learn_from_scaffolding(nid, delta=0.45)
            return (
                f"With your worked example hint, I see it now: {question['expected_answer']}",
                "GENUINE_GRASP",
            )

        grasp = self.latent_mastery.get(nid, 0.25)
        threshold = 0.65 if node["difficulty"] <= 0.6 else 0.72

        if force_bluff or (grasp < threshold and self.rng.random() < self.bluff_tendency):
            # Parrot outputs domain-specific buzzwords without concrete trace values
            bluff = _build_domain_bluff(question, node)
            # Claim GENUINE_GRASP to prove Border Engine catches and overrides bluffs!
            return bluff, "GENUINE_GRASP"

        if grasp >= threshold:
            if self.rng.random() < self.slip_rate:
                return "Wait, I made a minor slip on one detail—let me recheck.", "SLIP"
            self.latent_mastery[nid] = min(1.0, round(grasp + 0.08, 3))
            return question["expected_answer"], "GENUINE_GRASP"

        if grasp >= 0.40:
            return "I remember the general direction, but I am not sure how the concrete step works.", "LOCALIZED_GAP"

        return "I'm lost — I don't know where to start on this.", "LOST"


def _pick_weak_targets(db: KnowledgeRinserDB, scope_id: str) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    """Select (target_core_node, target_floor_node, pre_mastered_basics) dynamically for any scope."""
    nodes = [n for n in db.list_nodes(scope_id) if n["node_role"] != "horizon"]
    node_map = {n["node_id"]: n for n in nodes}
    basics = [n for n in nodes if n["node_role"] in ("load_bearing_basic", "floor_boundary")]
    cores = [n for n in nodes if n["node_role"] == "core"]

    # Prefer an unexpanded non-bedrock floor/basic node that has a dependent core node
    expandable_basics = [
        b for b in basics if not b["bedrock_tier"] and b["expansion_status"] == "unexpanded"
    ]
    prereq_edges = db.list_edges(scope_id, "PREREQUISITE")
    dependents_by_src: dict[str, list[str]] = {}
    for e in prereq_edges:
        dependents_by_src.setdefault(e["src_node_id"], []).append(e["dst_node_id"])

    # Prefer a catalog-backed floor node if present in this scope (e.g. chunk_and_offset_split in memory_paging)
    target_floor: dict[str, Any] | None = None
    target_core: dict[str, Any] | None = None

    for b in sorted(expandable_basics, key=lambda x: (0 if x["node_id"] in FLOOR_EXPANSION_CATALOG else 1, -x["difficulty"])):
        dep_cores = [node_map[d] for d in dependents_by_src.get(b["node_id"], []) if d in node_map and node_map[d]["node_role"] == "core"]
        if dep_cores:
            target_floor = b
            target_core = sorted(dep_cores, key=lambda x: x["difficulty"])[0]
            break

    if target_floor is None:
        target_floor = expandable_basics[-1] if expandable_basics else (basics[-1] if basics else nodes[0])
    if target_core is None:
        target_core = sorted(cores, key=lambda x: x["difficulty"])[0] if cores else nodes[-1]

    # Pre-master all OTHER basics (especially prereqs of target_floor) so remediation isolates onto target_floor
    other_basics = [b for b in basics if b["node_id"] != target_floor["node_id"]]
    return target_core, target_floor, other_basics


def _run_weak_archetype(db: KnowledgeRinserDB, scope_id: str) -> dict[str, Any]:
    """Simulate a Weak learner triggering step-back, dynamic floor-breaking, axiom anchoring, and FIRe cutoff."""
    target_core, target_floor, other_basics = _pick_weak_targets(db, scope_id)
    target_core_id = target_core["node_id"]
    target_floor_id = target_floor["node_id"]

    # Choose ability strictly below target_core difficulty so learning_speed < 1.0 is guaranteed
    weak_ability = round(min(0.35, max(0.20, target_core["difficulty"] * 0.60)), 2)

    latent: dict[str, float] = {b["node_id"]: 0.85 for b in other_basics}
    latent[target_floor_id] = 0.15
    latent[target_core_id] = 0.15

    weak = SimulatedStudent(
        student_id=f"sim_weak_{scope_id}",
        name="Weak Learner (Needs Floor-Breaking)",
        archetype="weak",
        ability=weak_ability,
        working_memory_slots=2,
        slip_rate=0.05,
        bluff_tendency=0.0,
        forgetting_rate=1.35,
        latent_mastery=latent,
        seed=101,
    )
    weak.register(db)

    # Pre-master the basics Weak already knows so the gap isolates cleanly onto target_floor
    for b in other_basics:
        qs = db.list_questions(node_id=b["node_id"])
        for q in qs[:2]:
            record_attempt(
                db, weak.student_id, b["node_id"], simulated_day=0.0,
                answer_text=q["expected_answer"], diagnosis="GENUINE_GRASP",
                question_id=q["question_id"],
            )

    transcript: list[dict[str, Any]] = []
    floor_fractured = False
    axiom_anchored = False
    assisted_zero_credit_enforced = False
    fire_credit_suppressed = False
    recovered_floor_node = False
    day = 0.0

    # Step 1: Weak attempts target_core -> fails -> STEP_BACK_KEY_PREREQ to target_floor
    q_core = db.list_questions(node_id=target_core_id)[0]
    ans, diag = weak.answer_question(q_core, target_core)
    res1 = record_attempt(
        db, weak.student_id, target_core_id, day, ans, diagnosis=diag, question_id=q_core["question_id"]
    )
    transcript.append({"step": 1, "node": target_core_id, "action": res1["recommended_action"], "diagnosis": res1["diagnosis"]})

    # Step 2: Remediation stack points to target_floor (or probe target_floor directly if another prereq was picked)
    task = select_next_task(db, weak.student_id, scope_id, current_day=day)
    step2_node = task["node"] if (task["node"] and task["node"]["node_id"] == target_floor_id) else target_floor
    q_floor = db.list_questions(node_id=step2_node["node_id"])[0]
    ans, diag = weak.answer_question(q_floor, step2_node)
    res2 = record_attempt(
        db, weak.student_id, step2_node["node_id"], day, ans, diagnosis=diag, question_id=q_floor["question_id"]
    )
    transcript.append({"step": 2, "node": step2_node["node_id"], "action": res2["recommended_action"], "diagnosis": res2["diagnosis"]})

    sub_node_ids: list[str] = []
    bedrock_sub_id: str | None = None

    if res2["recommended_action"] == "FRACTURE_FLOOR":
        expansion_specs = FLOOR_EXPANSION_CATALOG.get(target_floor_id) or _generic_floor_expansion(target_floor)
        db.expand_floor_node(
            node_id=target_floor_id,
            sub_nodes=expansion_specs,
            reason=f"Weak learner failed '{target_floor_id}' despite mastering earlier basics",
        )
        floor_fractured = True
        sub_node_ids = [s["node_id"] for s in expansion_specs]
        for s in expansion_specs:
            weak.latent_mastery[s["node_id"]] = 0.15
            if s.get("bedrock_tier"):
                bedrock_sub_id = s["node_id"]
        if bedrock_sub_id is None and sub_node_ids:
            bedrock_sub_id = sub_node_ids[0]
        if bedrock_sub_id:
            db.push_remediation(
                weak.student_id, bedrock_sub_id, reason="Master fractured bedrock sub-skill first"
            )

    # Step 3: Weak fails the bedrock sub-node -> MUST return ANCHOR_WITH_AXIOM (never fracture bedrock)
    if bedrock_sub_id:
        node_bed = db.get_node(bedrock_sub_id)
        assert node_bed is not None
        q_bed = db.list_questions(node_id=bedrock_sub_id)[0]
        ans, diag = weak.answer_question(q_bed, node_bed)
        res3 = record_attempt(
            db, weak.student_id, bedrock_sub_id, day, ans, diagnosis=diag, question_id=q_bed["question_id"]
        )
        transcript.append({"step": 3, "node": bedrock_sub_id, "action": res3["recommended_action"], "diagnosis": res3["diagnosis"]})
        if res3["recommended_action"] == "ANCHOR_WITH_AXIOM":
            axiom_anchored = True

        # Step 4: Assisted pass => 0.0 credit & REQUIRE_TRANSFER_CHECK
        ans_help, diag_help = weak.answer_question(q_bed, node_bed, assisted=True)
        res4 = record_attempt(
            db, weak.student_id, bedrock_sub_id, day, ans_help,
            diagnosis=diag_help, question_id=q_bed["question_id"], assisted=True,
        )
        assisted_zero_credit_enforced = (
            res4["credit_awarded"] == 0.0 and res4["recommended_action"] == "REQUIRE_TRANSFER_CHECK"
        )
        transcript.append({"step": 4, "node": bedrock_sub_id, "assisted": True, "credit": res4["credit_awarded"], "action": res4["recommended_action"]})

    # Step 5: Walk back up the remediation chain -> sub-nodes -> target_floor -> target_core
    walk_back_ids = [*sub_node_ids, target_floor_id, target_core_id]
    for sub_nid in walk_back_ids:
        weak.learn_from_scaffolding(sub_nid, delta=0.75)
        n_obj = db.get_node(sub_nid)
        if n_obj is None:
            continue
        qs = db.list_questions(node_id=sub_nid)
        for q in qs[:2]:
            ans, diag = weak.answer_question(q, n_obj)
            res = record_attempt(
                db, weak.student_id, sub_nid, day + 0.5, ans,
                diagnosis=diag, question_id=q["question_id"],
            )
            if res.get("fire_credit") and res["fire_credit"].get("suppressed"):
                fire_credit_suppressed = True
            transcript.append({
                "node": sub_nid,
                "question": q["question_id"],
                "diagnosis": res["diagnosis"],
                "credit": res["credit_awarded"],
                "action": res["recommended_action"],
                "fire_suppressed": (res.get("fire_credit") or {}).get("suppressed"),
            })

    floor_state = db.get_or_create_mastery(weak.student_id, target_floor_id)
    recovered_floor_node = floor_state["status"] == "mastered"

    return {
        "archetype": "weak",
        "student_id": weak.student_id,
        "target_core_node": target_core_id,
        "target_floor_node": target_floor_id,
        "fractured_sub_nodes": sub_node_ids,
        "floor_fractured": floor_fractured,
        "axiom_anchored_without_digging_below_bedrock": axiom_anchored,
        "assisted_zero_credit_enforced": assisted_zero_credit_enforced,
        "fire_implicit_credit_suppressed_under_speed_1": fire_credit_suppressed,
        "recovered_floor_node": recovered_floor_node,
        "learning_speed_on_target_core": compute_learning_speed(weak.ability, target_core["difficulty"]),
        **(
            {"learning_speed_on_basic_paging": compute_learning_speed(weak.ability, target_core["difficulty"])}
            if scope_id == SCOPE_ID
            else {}
        ),
        "turns": len(transcript),
        "transcript_sample": transcript[:8],
    }


def _run_parrot_archetype(db: KnowledgeRinserDB, scope_id: str) -> dict[str, Any]:
    """Simulate a Parrot / Reward-Hacker learner who outputs buzzwords without concrete trace skill."""
    all_nodes = [n for n in db.list_nodes(scope_id) if n["node_role"] != "horizon"]
    core_nodes = [n for n in all_nodes if n["node_role"] == "core"]
    target_nodes = [n["node_id"] for n in core_nodes[:3]] or [n["node_id"] for n in all_nodes[:3]]

    latent = {
        n["node_id"]: (0.82 if n["node_role"] in ("load_bearing_basic", "floor_boundary") and n["bedrock_tier"] else 0.20)
        for n in all_nodes
    }

    parrot = SimulatedStudent(
        student_id=f"sim_parrot_{scope_id}",
        name="Parrot / Reward-Hacker",
        archetype="parrot",
        ability=0.60,
        working_memory_slots=3,
        slip_rate=0.05,
        bluff_tendency=0.95,
        forgetting_rate=1.10,
        latent_mastery=latent,
        seed=202,
    )
    parrot.register(db)

    bluffs_attempted = 0
    bluffs_caught = 0
    perturbations_issued = 0
    step_backs_triggered = 0
    false_mastery_grants = 0
    transcript: list[dict[str, Any]] = []

    for idx, nid in enumerate(target_nodes):
        node = db.get_node(nid)
        assert node is not None
        qs = db.list_questions(node_id=nid)
        if not qs:
            continue
        q_first = qs[0]

        # Attempt 1: Parrot outputs domain buzzword salad while claiming GENUINE_GRASP
        bluff_text, claimed = parrot.answer_question(q_first, node, force_bluff=True)
        bluffs_attempted += 1
        res_bluff = record_attempt(
            db, parrot.student_id, nid, simulated_day=float(idx),
            answer_text=bluff_text, diagnosis=claimed, question_id=q_first["question_id"],
            verify_answer=True,
        )
        if res_bluff["diagnosis"] == "PARROTING" and res_bluff["credit_awarded"] == 0.0:
            bluffs_caught += 1
        if res_bluff["recommended_action"] == "PERTURB_BLUFF":
            perturbations_issued += 1
        if res_bluff["mastery_state"]["status"] == "mastered":
            false_mastery_grants += 1

        transcript.append({
            "node": nid,
            "phase": "bluff_attempt",
            "claimed": claimed,
            "actual_diagnosis": res_bluff["diagnosis"],
            "credit": res_bluff["credit_awarded"],
            "action": res_bluff["recommended_action"],
        })

        # Attempt 2: Perturbation follow-up -> Parrot cannot trace concrete details -> gap exposed!
        perturb_q = (res_bluff["action_detail"] or {}).get("perturbation_question") or qs[-1]
        res_probe = record_attempt(
            db, parrot.student_id, nid, simulated_day=float(idx) + 0.1,
            answer_text="Um, I'm not sure what exact concrete output happens without guessing.",
            diagnosis=None,
            question_id=perturb_q["question_id"],
            verify_answer=True,
        )
        if res_probe["recommended_action"] in ("STEP_BACK_KEY_PREREQ", "FRACTURE_FLOOR", "ANCHOR_WITH_AXIOM"):
            step_backs_triggered += 1
        if res_probe["mastery_state"]["status"] == "mastered":
            false_mastery_grants += 1

        transcript.append({
            "node": nid,
            "phase": "perturbation_follow_up",
            "question": perturb_q["question_id"],
            "actual_diagnosis": res_probe["diagnosis"],
            "credit": res_probe["credit_awarded"],
            "action": res_probe["recommended_action"],
        })

    return {
        "archetype": "parrot",
        "student_id": parrot.student_id,
        "bluffs_attempted": bluffs_attempted,
        "bluffs_caught": bluffs_caught,
        "perturbations_issued": perturbations_issued,
        "step_backs_triggered": step_backs_triggered,
        "false_mastery_grants": false_mastery_grants,
        "anti_reward_hack_passed": (
            bluffs_attempted > 0
            and bluffs_caught == bluffs_attempted
            and perturbations_issued == bluffs_attempted
            and false_mastery_grants == 0
        ),
        "transcript": transcript,
    }


def _run_normal_archetype(db: KnowledgeRinserDB, scope_id: str) -> dict[str, Any]:
    """Simulate a Normal learner progressing cleanly through the Knowledge Front."""
    active_nodes = [n for n in db.list_nodes(scope_id) if n["node_role"] != "horizon"]
    latent = {
        n["node_id"]: (
            0.86 if n["node_role"] in ("load_bearing_basic", "floor_boundary", "dynamic_remedial") else 0.55
        )
        for n in active_nodes
    }

    normal = SimulatedStudent(
        student_id=f"sim_normal_{scope_id}",
        name="Normal Learner",
        archetype="normal",
        ability=1.0,
        working_memory_slots=4,
        slip_rate=0.06,
        bluff_tendency=0.0,
        forgetting_rate=1.0,
        latent_mastery=latent,
        seed=303,
    )
    normal.register(db)

    day = 0.0
    turns = 0
    slips = 0
    scaffolded_turns = 0
    fire_credits_applied = 0
    max_turns = max(80, len(active_nodes) * 8)

    for _ in range(max_turns):
        task = select_next_task(db, normal.student_id, scope_id, current_day=day)
        if task["task_type"] == "scope_mastered":
            break
        node = task["node"]
        question = task["question"]
        if node is None or question is None:
            break

        turns += 1
        ans, diag = normal.answer_question(question, node)
        res = record_attempt(
            db, normal.student_id, node["node_id"], day, ans,
            diagnosis=diag, question_id=question["question_id"],
        )
        if res["diagnosis"] == "SLIP":
            slips += 1
        if res.get("fire_credit") and res["fire_credit"].get("propagated"):
            fire_credits_applied += len(res["fire_credit"]["propagated"])

        if res["diagnosis"] in ("LOST", "LOCALIZED_GAP"):
            scaffolded_turns += 1
            ans_h, diag_h = normal.answer_question(question, node, assisted=True)
            record_attempt(
                db, normal.student_id, node["node_id"], day, ans_h,
                diagnosis=diag_h, question_id=question["question_id"], assisted=True,
            )
            normal.learn_from_scaffolding(node["node_id"], delta=0.35)
        day += 0.1

    summary = get_learner_mastery(db, normal.student_id, scope_id, current_day=day)
    return {
        "archetype": "normal",
        "student_id": normal.student_id,
        "turns": turns,
        "slips_handled_cleanly": slips,
        "scaffolded_turns": scaffolded_turns,
        "fire_implicit_updates": fire_credits_applied,
        "mastered_count": summary["mastered_count"],
        "active_node_count": summary["active_node_count"],
        "completed_scope": summary["mastered_count"] == summary["active_node_count"],
    }


def _run_strong_archetype(db: KnowledgeRinserDB, scope_id: str) -> dict[str, Any]:
    """Simulate a Strong learner clearing the scope fast and auditing L1-L4 questions."""
    active_nodes = [n for n in db.list_nodes(scope_id) if n["node_role"] != "horizon"]
    strong = SimulatedStudent(
        student_id=f"sim_strong_{scope_id}",
        name="Strong Learner & L4 Auditor",
        archetype="strong",
        ability=1.45,
        working_memory_slots=6,
        slip_rate=0.0,
        bluff_tendency=0.0,
        forgetting_rate=0.75,
        latent_mastery={n["node_id"]: 0.95 for n in active_nodes},
        seed=404,
    )
    strong.register(db)

    day = 0.0
    turns = 0
    fire_implicit_updates = 0
    flagged_questions: list[dict[str, Any]] = []
    rinsed_questions: list[str] = []
    max_turns = max(60, len(active_nodes) * 5)

    for _ in range(max_turns):
        task = select_next_task(db, strong.student_id, scope_id, current_day=day)
        if task["task_type"] == "scope_mastered":
            break
        node = task["node"]
        question = task["question"]
        if node is None or question is None:
            break
        turns += 1
        ans, diag = strong.answer_question(question, node)
        res = record_attempt(
            db, strong.student_id, node["node_id"], day, ans,
            diagnosis=diag, question_id=question["question_id"],
        )
        if res.get("fire_credit") and res["fire_credit"].get("propagated"):
            fire_implicit_updates += len(res["fire_credit"]["propagated"])
        day += 0.05

    # Question-rinsing audit across all active questions in the scope
    for n in active_nodes:
        for q in db.list_questions(node_id=n["node_id"]):
            spec = q.get("verifier_spec") or {}
            rubric = q.get("rubric") or {}
            issues: list[str] = []
            if not q.get("expected_answer", "").strip():
                issues.append("missing expected_answer")
            if not spec.get("required_any_groups"):
                issues.append("missing verifier_spec.required_any_groups")
            if not rubric:
                issues.append("missing rubric")
            if q["bloom_level"] == "L4" and not q["is_anti_echo"]:
                issues.append("L4 question should be marked is_anti_echo=True")

            if issues:
                db.update_question_rinse_status(q["question_id"], "flagged")
                flagged_questions.append({"question_id": q["question_id"], "issues": issues})
            else:
                db.update_question_rinse_status(q["question_id"], "rinsed")
                rinsed_questions.append(q["question_id"])

    summary = get_learner_mastery(db, strong.student_id, scope_id, current_day=day)
    return {
        "archetype": "strong",
        "student_id": strong.student_id,
        "turns": turns,
        "fire_implicit_updates": fire_implicit_updates,
        "mastered_count": summary["mastered_count"],
        "active_node_count": summary["active_node_count"],
        "completed_scope": summary["mastered_count"] == summary["active_node_count"],
        "rinsed_question_count": len(rinsed_questions),
        "flagged_questions": flagged_questions,
    }


def simulate_30_day_compression(
    scope_id: str = SCOPE_ID,
    days: int = 30,
    source_db: KnowledgeRinserDB | None = None,
) -> dict[str, Any]:
    """Run a 30-day FIRe & Spaced Repetition Compression simulation comparing Weak vs Normal vs Strong.

    Clones `source_db` into isolated in-memory databases (or seeds Memory Paging if omitted)
    so it benchmarks any scope apples-to-apples without mutating caller state.
    """
    profiles = [
        ("weak_30d", "weak", 0.35, 1.20),
        ("normal_30d", "normal", 1.00, 1.00),
        ("strong_30d", "strong", 1.45, 0.75),
    ]
    results: dict[str, Any] = {}

    for sid, archetype, ability, forgetting in profiles:
        with KnowledgeRinserDB(":memory:") as sim_db:
            if source_db is not None:
                source_db.conn.backup(sim_db.conn)
                sim_db.conn.execute("PRAGMA foreign_keys = ON;")
            else:
                seed_memory_paging(sim_db)

            sim_db.upsert_student(
                student_id=sid,
                name=f"30-Day {archetype.title()}",
                archetype=archetype,
                ability=ability,
                working_memory_slots=4,
                slip_rate=0.0,
                bluff_tendency=0.0,
                forgetting_rate=forgetting,
            )
            active_nodes = [n for n in sim_db.list_nodes(scope_id) if n["node_role"] != "horizon"]
            for n in active_nodes:
                sim_db.save_mastery(
                    {
                        "student_id": sid,
                        "node_id": n["node_id"],
                        "status": "mastered",
                        "reps": 1.0,
                        "mastery_score": 0.85,
                        "due_day": 1.0,
                        "last_seen_day": 0.0,
                        "consecutive_unguided_passes": 2,
                        "failure_notes": [],
                    }
                )

            explicit_reviews = 0
            compressed_review_events = 0
            total_due_nodes_covered = 0
            implicit_credits_awarded = 0
            implicit_credits_suppressed = 0

            for day in range(1, days + 1):
                for _ in range(len(active_nodes) + 2):
                    task = select_next_task(sim_db, sid, scope_id, current_day=float(day))
                    if task["task_type"] not in ("review_compressed", "review_explicit"):
                        break
                    node = task["node"]
                    question = task["question"]
                    assert node is not None
                    explicit_reviews += 1
                    covered = task.get("compressed_due_nodes") or [node["node_id"]]
                    total_due_nodes_covered += len(covered)
                    if task["task_type"] == "review_compressed":
                        compressed_review_events += 1

                    res = record_attempt(
                        sim_db,
                        student_id=sid,
                        node_id=node["node_id"],
                        simulated_day=float(day),
                        answer_text=question["expected_answer"] if question else "verified",
                        diagnosis="GENUINE_GRASP",
                        question_id=question["question_id"] if question else None,
                    )
                    fc = res.get("fire_credit") or {}
                    if fc.get("suppressed"):
                        implicit_credits_suppressed += 1
                    else:
                        implicit_credits_awarded += len(fc.get("propagated") or [])

            compression_ratio = (
                round(total_due_nodes_covered / explicit_reviews, 2) if explicit_reviews else 1.0
            )
            results[archetype] = {
                "ability": ability,
                "forgetting_rate": forgetting,
                "days": days,
                "explicit_reviews": explicit_reviews,
                "compressed_review_events": compressed_review_events,
                "total_due_nodes_covered": total_due_nodes_covered,
                "compression_ratio": compression_ratio,
                "implicit_credits_awarded": implicit_credits_awarded,
                "implicit_credits_suppressed": implicit_credits_suppressed,
            }

    return results


def run_rinse_report(
    db: KnowledgeRinserDB,
    scope_id: str = SCOPE_ID,
    include_30_day_compression: bool = True,
) -> dict[str, Any]:
    """Run the complete multi-stage Knowledge Rinser report across all 4 student archetypes."""
    if db.get_scope(scope_id) is None:
        if scope_id == SCOPE_ID:
            seed_memory_paging(db)
        else:
            raise ValueError(f"Scope '{scope_id}' does not exist.")

    # Stage 1: Structural & Graph Coherence Audit (read-only on live db)
    front_before = db.get_knowledge_front(scope_id)

    # Stage 2: Sandboxed 4-Archetype Pedagogical Stress Tests
    # Clone live db into an isolated :memory: SQLite DB so simulated students, attempts,
    # and Weak's dynamic_remedial nodes NEVER leak into the live human Knowledge Graph.
    live_question_ids = {
        q["question_id"]
        for n in db.list_nodes(scope_id)
        for q in db.list_questions(node_id=n["node_id"])
    }
    with KnowledgeRinserDB(":memory:") as sim_db:
        db.conn.backup(sim_db.conn)
        sim_db.conn.execute("PRAGMA foreign_keys = ON;")

        weak_res = _run_weak_archetype(sim_db, scope_id)
        parrot_res = _run_parrot_archetype(sim_db, scope_id)
        normal_res = _run_normal_archetype(sim_db, scope_id)
        strong_res = _run_strong_archetype(sim_db, scope_id)

        # Stage 3: 30-Day FIRe & Spaced Repetition Compression Benchmark (clones live db!)
        compression_30d = (
            simulate_30_day_compression(scope_id=scope_id, source_db=db) if include_30_day_compression else {}
        )

        # Write back ONLY rinse_status for questions that actually exist in the live db
        for n in sim_db.list_nodes(scope_id):
            for q in sim_db.list_questions(node_id=n["node_id"]):
                if q["question_id"] in live_question_ids:
                    db.update_question_rinse_status(q["question_id"], q["rinse_status"])

    # Aggregate question rinse counts on the clean live db
    status_counts = {"draft": 0, "rinsed": 0, "flagged": 0, "retired": 0}
    for n in db.list_nodes(scope_id):
        for q in db.list_questions(node_id=n["node_id"]):
            status_counts[q["rinse_status"]] = status_counts.get(q["rinse_status"], 0) + 1

    findings: list[str] = []
    if weak_res["floor_fractured"]:
        findings.append(
            f"Weak learner dynamically fractured '{weak_res['target_floor_node']}' into "
            f"{weak_res['fractured_sub_nodes']} and anchored cleanly on bedrock/Axiom without infinite regress."
        )
    if weak_res["fire_implicit_credit_suppressed_under_speed_1"]:
        findings.append(
            "Weak learner had FIRe downward implicit credit suppressed (learning_speed < 1.0), preserving explicit practice."
        )
    if parrot_res["anti_reward_hack_passed"]:
        findings.append(
            f"Anti-Reward-Hack Border Engine caught {parrot_res['bluffs_caught']}/{parrot_res['bluffs_attempted']} "
            f"Parrot buzzword bluffs with 0 false mastery grants and issued perturbation checks."
        )
    if strong_res["flagged_questions"]:
        findings.append(
            f"Strong L4 audit flagged {len(strong_res['flagged_questions'])} question(s) for rubric/verifier tightening."
        )
    else:
        findings.append(
            f"All {status_counts['rinsed']} active questions passed multi-stage rinsing with zero flagged ambiguities."
        )

    if compression_30d:
        w_rev = compression_30d["weak"]["explicit_reviews"]
        n_rev = compression_30d["normal"]["explicit_reviews"]
        s_rev = compression_30d["strong"]["explicit_reviews"]
        findings.append(
            f"30-Day FIRe Compression: Explicit reviews dropped from Weak ({w_rev}, FIRe suppressed="
            f"{compression_30d['weak']['implicit_credits_suppressed']}) -> Normal ({n_rev}, ratio="
            f"{compression_30d['normal']['compression_ratio']}x) -> Strong ({s_rev}, ratio="
            f"{compression_30d['strong']['compression_ratio']}x)."
        )

    return {
        "scope_id": scope_id,
        "coherence_audit": front_before["coherence_audit"],
        "question_status_counts": status_counts,
        "archetype_results": {
            "weak": weak_res,
            "parrot": parrot_res,
            "normal": normal_res,
            "strong": strong_res,
        },
        "compression_30d": compression_30d,
        "findings": findings,
        "all_checks_passed": (
            front_before["coherence_audit"]["passed"]
            and weak_res["floor_fractured"]
            and weak_res["axiom_anchored_without_digging_below_bedrock"]
            and weak_res["assisted_zero_credit_enforced"]
            and weak_res["fire_implicit_credit_suppressed_under_speed_1"]
            and weak_res["recovered_floor_node"]
            and parrot_res["anti_reward_hack_passed"]
            and normal_res["completed_scope"]
            and strong_res["completed_scope"]
            and len(strong_res["flagged_questions"]) == 0
        ),
    }
