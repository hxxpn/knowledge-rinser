"""Anti-Reward-Hack Border Finder + Dynamic Floor-Breaking Engine."""

from __future__ import annotations

import re
from typing import Any

from .db import VALID_DIAGNOSES, KnowledgeRinserDB
from .fire import (
    compute_interval_days,
    compute_learning_speed,
    propagate_fire_credit,
    propagate_fire_penalty,
)

SUBSTANTIVE_KINDS = ("trace", "fill_in", "apply", "analyze", "perturbation", "transfer")

DEFAULT_BUZZWORDS = (
    "abstraction layer",
    "high availability",
    "fault tolerance",
    "loose coupling",
    "scalability",
    "performance optimization",
    "seamlessly",
    "best practice",
)

LOST_MARKERS = (
    "i don't know",
    "i do not know",
    "no idea",
    "not sure",
    "confused",
    "lost",
    "stuck",
    "???",
)


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _token_in_text(tok: str, norm_text: str) -> bool:
    """Match a token safely: use word boundaries for short/numeric tokens to avoid false hits like '1' in '100'."""
    t = _normalize(tok)
    if not t:
        return False
    if len(t) <= 3 or t.isdigit():
        return re.search(rf"(?<!\w){re.escape(t)}(?!\w)", norm_text) is not None
    return t in norm_text


def diagnose_answer(
    question: dict[str, Any] | None,
    answer_text: str,
    claimed_diagnosis: str | None = None,
) -> dict[str, Any]:
    """Programmatically verify an answer against a question's verifier_spec.

    Defends against reward-hacking/parroting: if a learner uses buzzwords without
    producing the concrete values/causal steps in `verifier_spec.required_any_groups`,
    even a claimed 'GENUINE_GRASP' is overridden to 'PARROTING'.
    """
    if claimed_diagnosis is not None and claimed_diagnosis not in VALID_DIAGNOSES:
        raise ValueError(f"Invalid diagnosis '{claimed_diagnosis}'. Must be one of {VALID_DIAGNOSES}.")

    norm = _normalize(answer_text)
    spec = (question or {}).get("verifier_spec") or {}
    required_groups: list[list[str]] = spec.get("required_any_groups") or []
    buzzword_traps: list[str] = spec.get("buzzword_traps") or list(DEFAULT_BUZZWORDS)
    forbidden: list[str] = spec.get("forbidden_misconceptions") or []

    # If caller explicitly recorded a non-pass diagnosis, preserve it unless we have no diagnosis
    if claimed_diagnosis in ("PARROTING", "LOST", "LOCALIZED_GAP", "SLIP"):
        return {
            "diagnosis": claimed_diagnosis,
            "verified": False,
            "overridden": False,
            "matched_groups": 0,
            "total_groups": len(required_groups),
            "buzzword_hits": [],
            "forbidden_hits": [],
            "reason": f"Caller supplied diagnosis '{claimed_diagnosis}'.",
        }

    # If no verifier spec is attached to the question, respect claimed_diagnosis (or check blank/lost)
    if not required_groups:
        if claimed_diagnosis is not None:
            return {
                "diagnosis": claimed_diagnosis,
                "verified": claimed_diagnosis == "GENUINE_GRASP",
                "overridden": False,
                "matched_groups": 0,
                "total_groups": 0,
                "buzzword_hits": [],
                "forbidden_hits": [],
                "reason": "No verifier_spec on question; accepted caller diagnosis.",
            }
        if not norm or any(m in norm for m in LOST_MARKERS):
            return {
                "diagnosis": "LOST",
                "verified": False,
                "overridden": False,
                "matched_groups": 0,
                "total_groups": 0,
                "buzzword_hits": [],
                "forbidden_hits": [],
                "reason": "Empty or explicitly lost response.",
            }
        return {
            "diagnosis": "GENUINE_GRASP",
            "verified": True,
            "overridden": False,
            "matched_groups": 0,
            "total_groups": 0,
            "buzzword_hits": [],
            "forbidden_hits": [],
            "reason": "Non-empty response without strict verifier_spec.",
        }

    # Evaluate concrete requirement groups
    matched_groups = 0
    missing_groups: list[list[str]] = []
    for group in required_groups:
        if any(_token_in_text(tok, norm) for tok in group):
            matched_groups += 1
        else:
            missing_groups.append(group)

    forbidden_hits = [f for f in forbidden if _token_in_text(f, norm)]
    buzzword_hits = [b for b in buzzword_traps if _token_in_text(b, norm)]

    if matched_groups == len(required_groups) and not forbidden_hits:
        return {
            "diagnosis": "GENUINE_GRASP",
            "verified": True,
            "overridden": False,
            "matched_groups": matched_groups,
            "total_groups": len(required_groups),
            "buzzword_hits": buzzword_hits,
            "forbidden_hits": [],
            "reason": "All required concrete trace/concept slots verified.",
        }

    # Failed concrete verification! Distinguish PARROTING vs LOCALIZED_GAP vs LOST.
    if not norm or any(m in norm for m in LOST_MARKERS):
        inferred = "LOST"
        reason = "Learner explicitly indicated confusion or left response blank."
    elif len(buzzword_hits) >= 2 or (len(buzzword_hits) >= 1 and matched_groups == 0):
        inferred = "PARROTING"
        reason = (
            f"Anti-Echo catch: answer echoed buzzwords {buzzword_hits} while missing "
            f"{len(missing_groups)}/{len(required_groups)} required concrete values/steps."
        )
    elif forbidden_hits:
        inferred = "LOCALIZED_GAP"
        reason = f"Misconception detected: {forbidden_hits}."
    elif matched_groups > 0:
        inferred = "LOCALIZED_GAP"
        reason = (
            f"Partial trace ({matched_groups}/{len(required_groups)} slots matched); "
            f"missing concrete elements {missing_groups}."
        )
    else:
        inferred = "LOST"
        reason = f"Missed all {len(required_groups)} required concrete elements."

    return {
        "diagnosis": inferred,
        "verified": False,
        "overridden": claimed_diagnosis == "GENUINE_GRASP",
        "matched_groups": matched_groups,
        "total_groups": len(required_groups),
        "buzzword_hits": buzzword_hits,
        "forbidden_hits": forbidden_hits,
        "reason": reason,
    }


def _find_perturbation_question(
    db: KnowledgeRinserDB, node_id: str, exclude_qid: str | None = None
) -> dict[str, Any] | None:
    qs = db.list_questions(node_id=node_id)
    for q in qs:
        if q["question_kind"] == "perturbation" and q["question_id"] != exclude_qid:
            return q
    for q in qs:
        if q["is_anti_echo"] and q["question_id"] != exclude_qid:
            return q
    for q in qs:
        if q["question_kind"] in ("trace", "transfer", "apply") and q["question_id"] != exclude_qid:
            return q
    return qs[0] if qs else None


def _has_substantive_unassisted_pass(db: KnowledgeRinserDB, student_id: str, node_id: str) -> bool:
    attempts = db.list_attempts(student_id, node_id)
    for a in attempts:
        if a["diagnosis"] == "GENUINE_GRASP" and not a["assisted"]:
            if not a["question_id"]:
                return True
            q = db.get_question(a["question_id"])
            if q is None or q["question_kind"] in SUBSTANTIVE_KINDS:
                return True
    return False


def record_attempt(
    db: KnowledgeRinserDB,
    student_id: str,
    node_id: str,
    simulated_day: float,
    answer_text: str,
    diagnosis: str | None = None,
    kp_id: str | None = None,
    question_id: str | None = None,
    assisted: bool = False,
    notes: str = "",
    verify_answer: bool = True,
    is_placement: bool = False,
) -> dict[str, Any]:
    """Record a learner attempt, enforce Anti-Reward-Hack rules, update FIRe, and select next pedagogical action.

    Returns a dictionary including `recommended_action`, which is always one of:
      - ADVANCE_KP
      - REQUIRE_TRANSFER_CHECK
      - PERTURB_BLUFF
      - STEP_BACK_KEY_PREREQ
      - FRACTURE_FLOOR
      - ANCHOR_WITH_AXIOM
    """
    student = db.get_student(student_id)
    if student is None:
        raise ValueError(f"Student '{student_id}' does not exist.")
    node = db.get_node(node_id)
    if node is None:
        raise ValueError(f"Node '{node_id}' does not exist.")
    scope = db.get_scope(node["scope_id"])
    assert scope is not None

    question = db.get_question(question_id) if question_id else None
    if kp_id is None and question is not None:
        kp_id = question["kp_id"]
    kp = db.get_kp(kp_id) if kp_id else None

    # Programmatic anti-echo verification (only overrides downward if bluff/gap caught)
    verification = (
        diagnose_answer(question, answer_text, claimed_diagnosis=diagnosis)
        if verify_answer or diagnosis is None
        else {
            "diagnosis": diagnosis,
            "verified": diagnosis == "GENUINE_GRASP",
            "overridden": False,
            "reason": "Verification skipped by caller.",
        }
    )
    final_diagnosis = verification["diagnosis"]
    if verification.get("overridden"):
        notes = f"{notes} | AUTO-OVERRIDE: {verification['reason']}".strip(" |")

    state = db.get_or_create_mastery(student_id, node_id)
    gate = scope.get("mastery_gate") or {}
    min_unguided = int(gate.get("min_unguided_passes", 2))
    require_substantive = bool(gate.get("require_transfer_or_trace", True))
    learning_speed = compute_learning_speed(student["ability"], node["difficulty"])

    credit_awarded = 0.0
    fire_credit_report: dict[str, Any] | None = None
    fire_penalty_report: dict[str, Any] | None = None
    recommended_action = "ADVANCE_KP"
    action_detail: dict[str, Any] = {}
    remediation_event: dict[str, Any] | None = None

    # ------------------------------------------------------------------
    # Rule 1: Assisted answers NEVER award credit or advance mastery
    # ------------------------------------------------------------------
    if assisted:
        credit_awarded = 0.0
        if state["status"] == "unseen":
            state["status"] = "border_probing"
        state["last_seen_day"] = float(simulated_day)
        db.save_mastery(state)
        attempt = db.insert_attempt(
            student_id=student_id,
            node_id=node_id,
            kp_id=kp_id,
            question_id=question_id,
            simulated_day=simulated_day,
            answer_text=answer_text,
            diagnosis=final_diagnosis,
            assisted=True,
            credit_awarded=0.0,
            notes=notes or "Assisted/scaffolded turn: 0.0 credit awarded by anti-reward-hack rule.",
        )
        recommended_action = "REQUIRE_TRANSFER_CHECK"
        action_detail = {
            "reason": "Assisted attempt earned 0.0 credit; learner must pass a fresh unguided transfer check.",
            "suggested_question": _find_perturbation_question(db, node_id, exclude_qid=question_id),
        }
        return {
            "attempt": attempt,
            "diagnosis": final_diagnosis,
            "verification": verification,
            "credit_awarded": 0.0,
            "learning_speed": learning_speed,
            "mastery_state": state,
            "recommended_action": recommended_action,
            "action_detail": action_detail,
            "fire_credit": None,
            "fire_penalty": None,
            "remediation_event": None,
        }

    # ------------------------------------------------------------------
    # Rule 2: PARROTING => 0.0 credit, PERTURB_BLUFF
    # ------------------------------------------------------------------
    if final_diagnosis == "PARROTING":
        credit_awarded = 0.0
        state["consecutive_unguided_passes"] = 0
        if state["status"] in ("unseen", "mastered"):
            state["status"] = "border_probing"
        state["last_seen_day"] = float(simulated_day)
        state["due_day"] = float(simulated_day)
        failure_notes = list(state.get("failure_notes") or [])
        failure_notes.append(
            {
                "day": float(simulated_day),
                "diagnosis": "PARROTING",
                "question_id": question_id,
                "reason": verification.get("reason", "Buzzword echo detected"),
            }
        )
        state["failure_notes"] = failure_notes[-10:]
        db.save_mastery(state)
        attempt = db.insert_attempt(
            student_id=student_id,
            node_id=node_id,
            kp_id=kp_id,
            question_id=question_id,
            simulated_day=simulated_day,
            answer_text=answer_text,
            diagnosis="PARROTING",
            assisted=False,
            credit_awarded=0.0,
            notes=notes or verification.get("reason", ""),
        )
        recommended_action = "PERTURB_BLUFF"
        action_detail = {
            "reason": "Parroting/buzzword bluff detected! Awarded 0.0 credit. Issue a concrete perturbation trace.",
            "perturbation_question": _find_perturbation_question(db, node_id, exclude_qid=question_id),
        }
        return {
            "attempt": attempt,
            "diagnosis": "PARROTING",
            "verification": verification,
            "credit_awarded": 0.0,
            "learning_speed": learning_speed,
            "mastery_state": state,
            "recommended_action": recommended_action,
            "action_detail": action_detail,
            "fire_credit": None,
            "fire_penalty": None,
            "remediation_event": None,
        }

    # ------------------------------------------------------------------
    # Rule 3: SLIP => 0.0 credit, no harsh penalty, fresh confirmation check
    # ------------------------------------------------------------------
    if final_diagnosis == "SLIP":
        state["last_seen_day"] = float(simulated_day)
        db.save_mastery(state)
        attempt = db.insert_attempt(
            student_id=student_id,
            node_id=node_id,
            kp_id=kp_id,
            question_id=question_id,
            simulated_day=simulated_day,
            answer_text=answer_text,
            diagnosis="SLIP",
            assisted=False,
            credit_awarded=0.0,
            notes=notes or "Careless slip; no upward FIRe penalty applied.",
        )
        recommended_action = "REQUIRE_TRANSFER_CHECK"
        action_detail = {
            "reason": "Careless slip recorded (0.0 credit, mastery preserved). Verify with a fresh unguided check.",
            "suggested_question": _find_perturbation_question(db, node_id, exclude_qid=question_id),
        }
        return {
            "attempt": attempt,
            "diagnosis": "SLIP",
            "verification": verification,
            "credit_awarded": 0.0,
            "learning_speed": learning_speed,
            "mastery_state": state,
            "recommended_action": recommended_action,
            "action_detail": action_detail,
            "fire_credit": None,
            "fire_penalty": None,
            "remediation_event": None,
        }

    # ------------------------------------------------------------------
    # Rule 4: GENUINE_GRASP (unassisted) => credit + FIRe downward + mastery gate
    # ------------------------------------------------------------------
    if final_diagnosis == "GENUINE_GRASP":
        q_kind = question["question_kind"] if question else "apply"
        credit_awarded = 0.5 if q_kind == "intro_probe" else 1.0

        # Insert attempt first so substantive-pass check sees this attempt
        attempt = db.insert_attempt(
            student_id=student_id,
            node_id=node_id,
            kp_id=kp_id,
            question_id=question_id,
            simulated_day=simulated_day,
            answer_text=answer_text,
            diagnosis="GENUINE_GRASP",
            assisted=False,
            credit_awarded=credit_awarded,
            notes=notes,
        )

        state["reps"] = round(state["reps"] + credit_awarded, 4)
        score_gain = 0.30 if q_kind == "intro_probe" else 0.45
        state["mastery_score"] = round(min(1.0, state["mastery_score"] + score_gain), 4)
        state["consecutive_unguided_passes"] = int(state["consecutive_unguided_passes"]) + 1
        state["last_seen_day"] = float(simulated_day)

        interval = compute_interval_days(state["reps"], learning_speed, student["forgetting_rate"])
        state["due_day"] = round(float(simulated_day) + interval, 3)

        substantive_ok = (not require_substantive) or _has_substantive_unassisted_pass(
            db, student_id, node_id
        )
        mastery_achieved = (
            (is_placement and not assisted)
            or (
                state["consecutive_unguided_passes"] >= min_unguided
                and state["mastery_score"] >= 0.75
                and substantive_ok
            )
        )

        conditionally_placed_nodes: list[str] = []
        if is_placement and not assisted:
            state["mastery_score"] = round(max(state["mastery_score"], 0.78), 4)
            state["reps"] = round(max(state["reps"], 1.0), 4)
            state["consecutive_unguided_passes"] = max(int(state["consecutive_unguided_passes"]), min_unguided)
            # Conditionally clear unseen/probing foundational prerequisites proven via top-down placement
            prereq_info = db.get_prerequisites(node_id)
            for anc in prereq_info.get("recursive_prerequisites", []):
                anc_id = anc["node_id"]
                anc_node = db.get_node(anc_id)
                if anc_node and anc_node["node_role"] in ("load_bearing_basic", "floor_boundary", "dynamic_remedial"):
                    anc_state = db.get_or_create_mastery(student_id, anc_id)
                    if anc_state["status"] in ("unseen", "border_probing"):
                        anc_state["status"] = "mastered"
                        anc_state["reps"] = round(max(anc_state["reps"], 1.0), 4)
                        anc_state["mastery_score"] = round(max(anc_state["mastery_score"], 0.75), 4)
                        anc_state["last_seen_day"] = float(simulated_day)
                        anc_state["due_day"] = round(float(simulated_day) + 2.0, 3)
                        db.save_mastery(anc_state)
                        conditionally_placed_nodes.append(anc_id)

        if mastery_achieved:
            state["status"] = "mastered"
            # Automatically pop remediation stack if this node is at the top
            stack = db.get_active_remediation_stack(student_id)
            if stack and stack[0]["node_id"] == node_id:
                popped = db.pop_remediation(student_id, stack_id=stack[0]["stack_id"])
                remediation_event = {"action": "auto_popped", "entry": popped}
            recommended_action = "ADVANCE_KP"
            action_detail = {
                "reason": (
                    f"Placement passed on '{node_id}': conditionally placed {len(conditionally_placed_nodes)} "
                    f"foundational prerequisite(s). Start directly on the frontier."
                    if is_placement
                    else (
                        f"Node '{node_id}' mastered ({state['consecutive_unguided_passes']} unguided passes, "
                        f"score={state['mastery_score']:.2f}). Advance to next frontier topic."
                    )
                ),
                "node_mastered": True,
                "conditionally_placed_nodes": conditionally_placed_nodes,
            }
        else:
            if state["status"] in ("unseen", "struggling"):
                state["status"] = "border_probing"
            kps = db.list_kps(node_id)
            is_last_kp = kp is not None and kps and kp["kp_id"] == kps[-1]["kp_id"]
            if q_kind == "intro_probe" or is_last_kp or state["consecutive_unguided_passes"] == min_unguided - 1:
                recommended_action = "REQUIRE_TRANSFER_CHECK"
                action_detail = {
                    "reason": (
                        f"Unguided pass {state['consecutive_unguided_passes']}/{min_unguided} recorded. "
                        "Require a fresh unguided transfer/trace check before granting mastery."
                    ),
                    "node_mastered": False,
                    "suggested_question": _find_perturbation_question(db, node_id, exclude_qid=question_id),
                }
            else:
                recommended_action = "ADVANCE_KP"
                action_detail = {
                    "reason": "Solid grasp on current KP; advance to next KP within this node.",
                    "node_mastered": False,
                }

        db.save_mastery(state)
        fire_credit_report = propagate_fire_credit(
            db=db,
            student_id=student_id,
            node_id=node_id,
            current_day=simulated_day,
            base_credit=credit_awarded,
        )

        return {
            "attempt": attempt,
            "diagnosis": "GENUINE_GRASP",
            "verification": verification,
            "credit_awarded": credit_awarded,
            "learning_speed": learning_speed,
            "mastery_state": state,
            "recommended_action": recommended_action,
            "action_detail": action_detail,
            "fire_credit": fire_credit_report,
            "fire_penalty": None,
            "remediation_event": remediation_event,
        }

    # ------------------------------------------------------------------
    # Rule 5: LOST or LOCALIZED_GAP => 0.0 credit, upward FIRe penalty, Border Finder
    # ------------------------------------------------------------------
    state["consecutive_unguided_passes"] = 0
    state["mastery_score"] = round(max(0.0, state["mastery_score"] - 0.25), 4)
    state["reps"] = round(max(0.0, state["reps"] - 0.3), 4)
    state["status"] = "struggling"
    state["due_day"] = float(simulated_day)
    state["last_seen_day"] = float(simulated_day)
    failure_notes = list(state.get("failure_notes") or [])
    failure_notes.append(
        {
            "day": float(simulated_day),
            "diagnosis": final_diagnosis,
            "question_id": question_id,
            "reason": verification.get("reason", notes),
        }
    )
    state["failure_notes"] = failure_notes[-10:]
    db.save_mastery(state)

    attempt = db.insert_attempt(
        student_id=student_id,
        node_id=node_id,
        kp_id=kp_id,
        question_id=question_id,
        simulated_day=simulated_day,
        answer_text=answer_text,
        diagnosis=final_diagnosis,
        assisted=False,
        credit_awarded=0.0,
        notes=notes or verification.get("reason", ""),
    )

    fire_penalty_report = propagate_fire_penalty(
        db=db,
        student_id=student_id,
        node_id=node_id,
        current_day=simulated_day,
    )

    # Border Decision Tree:
    # 1. Check KP-level key_prerequisites, then node-level PREREQUISITE edges for unmastered prereqs
    prereq_info = db.get_prerequisites(node_id)
    mastery_map = db.get_student_mastery_map(student_id, node["scope_id"])

    candidate_prereqs: list[str] = []
    if kp and kp.get("key_prerequisites"):
        for pid in kp["key_prerequisites"]:
            if pid in mastery_map and pid not in candidate_prereqs:
                candidate_prereqs.append(pid)
    for dp in prereq_info["direct_prerequisites"]:
        pid = dp["node_id"]
        if pid in mastery_map and pid not in candidate_prereqs:
            candidate_prereqs.append(pid)

    unmastered_prereqs = [
        pid
        for pid in candidate_prereqs
        if mastery_map[pid]["status"] != "mastered" or mastery_map[pid]["mastery_score"] < 0.70
    ]

    if unmastered_prereqs:
        # Pick weakest unmastered prerequisite
        target_prereq = min(
            unmastered_prereqs,
            key=lambda pid: (
                0 if mastery_map[pid]["status"] in ("unseen", "struggling") else 1,
                mastery_map[pid]["mastery_score"],
            ),
        )
        state["status"] = "remediating"
        db.save_mastery(state)
        pushed = db.push_remediation(
            student_id=student_id,
            node_id=target_prereq,
            kp_id=None,
            reason=f"Step-back from '{node_id}' ({final_diagnosis}) to weak prerequisite '{target_prereq}'",
        )
        remediation_event = {"action": "pushed", "entry": pushed}
        recommended_action = "STEP_BACK_KEY_PREREQ"
        action_detail = {
            "reason": (
                f"Detected {final_diagnosis} on '{node_id}'. Stepping back to unmastered "
                f"prerequisite '{target_prereq}'."
            ),
            "target_prereq_node_id": target_prereq,
            "unmastered_prereqs": unmastered_prereqs,
        }
    elif prereq_info["is_axiom_boundary"]:
        # Hit Abstraction Axiom / bedrock_tier == 1: NEVER dig deeper!
        recommended_action = "ANCHOR_WITH_AXIOM"
        action_detail = {
            "reason": (
                f"Node '{node_id}' is at bedrock_tier={node['bedrock_tier']} (Abstraction Axiom boundary). "
                "Do NOT fracture into hardware/transistor physics; anchor with an Abstraction Axiom analogy."
            ),
            "abstraction_axioms": scope["abstraction_axioms"],
            "mental_model_notes": node["mental_model_notes"],
        }
    elif prereq_info["can_fracture_floor"]:
        # Dynamic Floor-Breaking: split this unexpanded floor node!
        recommended_action = "FRACTURE_FLOOR"
        action_detail = {
            "reason": (
                f"Learner failed unexpanded floor node '{node_id}' despite clearing known prerequisites. "
                "Call kg_expand_floor_node to fracture this floor node into finer sub-prerequisites."
            ),
            "fracture_candidate_node_id": node_id,
            "node_role": node["node_role"],
            "expansion_status": node["expansion_status"],
        }
    elif candidate_prereqs:
        # All prerequisites were nominally mastered, yet learner still failed -> revisit weakest prereq
        target_prereq = min(candidate_prereqs, key=lambda pid: mastery_map[pid]["mastery_score"])
        state["status"] = "remediating"
        db.save_mastery(state)
        pushed = db.push_remediation(
            student_id=student_id,
            node_id=target_prereq,
            kp_id=None,
            reason=f"Re-checking prerequisite '{target_prereq}' after failure on '{node_id}'",
        )
        remediation_event = {"action": "pushed", "entry": pushed}
        recommended_action = "STEP_BACK_KEY_PREREQ"
        action_detail = {
            "reason": (
                f"Learner failed '{node_id}' after prior passes on prerequisites; "
                f"stepping back to verify '{target_prereq}'."
            ),
            "target_prereq_node_id": target_prereq,
        }
    else:
        recommended_action = "ANCHOR_WITH_AXIOM"
        action_detail = {
            "reason": (
                f"No further prerequisites below '{node_id}'. Anchor understanding directly "
                "using the scope's Abstraction Axioms and concrete worked examples."
            ),
            "abstraction_axioms": scope["abstraction_axioms"],
            "mental_model_notes": node["mental_model_notes"],
        }

    return {
        "attempt": attempt,
        "diagnosis": final_diagnosis,
        "verification": verification,
        "credit_awarded": 0.0,
        "learning_speed": learning_speed,
        "mastery_state": state,
        "recommended_action": recommended_action,
        "action_detail": action_detail,
        "fire_credit": None,
        "fire_penalty": fire_penalty_report,
        "remediation_event": remediation_event,
    }
