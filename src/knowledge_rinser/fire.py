"""FIRe (Fractional Implicit Repetition) + Spaced Repetition Compression engine."""

from __future__ import annotations

from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any

from .db import KnowledgeRinserDB

EPOCH_2026_UTC = datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp()


def resolve_day(day: float | None = None) -> float:
    """Return explicit simulated day if given, else real elapsed UTC days since 2026-01-01."""
    if day is not None:
        return float(day)
    return round((datetime.now(timezone.utc).timestamp() - EPOCH_2026_UTC) / 86400.0, 3)


def compute_timeliness_discount(
    current_day: float, last_seen_day: float | None, due_day: float
) -> float:
    """Math Academy FIRe early-repetition discount delta in [0.15, 1.0].

    Implicit repetitions arriving well before a topic's due date count for a smaller fraction
    so repeated drills in the same sitting do not inflate intervals artificially.
    """
    if last_seen_day is None or due_day <= last_seen_day or current_day >= due_day:
        return 1.0
    elapsed = max(0.0, float(current_day) - float(last_seen_day))
    scheduled_span = float(due_day) - float(last_seen_day)
    ratio = elapsed / max(scheduled_span, 1e-6)
    return round(max(0.15, min(1.0, ratio)), 4)

ROLE_PRIORITY = {
    "dynamic_remedial": 0,
    "load_bearing_basic": 1,
    "floor_boundary": 2,
    "core": 3,
    "horizon": 4,
}


def compute_learning_speed(ability: float, difficulty: float) -> float:
    """Compute learner speed on a node as ability / difficulty."""
    return round(float(ability) / max(float(difficulty), 0.1), 4)


def compute_interval_days(
    reps: float, learning_speed: float, forgetting_rate: float = 1.0
) -> float:
    """Exponential spaced-repetition interval scaled by learning speed and forgetting rate."""
    if reps <= 0.0:
        return 0.0
    base = 2.2 ** max(0.0, reps - 1.0)
    speed_factor = min(1.5, max(0.5, learning_speed))
    interval = (base * speed_factor) / max(forgetting_rate, 0.25)
    return round(max(0.5, interval), 3)


def compute_encompassing_reach(
    db: KnowledgeRinserDB,
    scope_id: str,
    start_node_id: str,
    min_weight: float = 0.05,
) -> dict[str, float]:
    """Return {descendant_node_id: max_multiplicative_weight} along ENCOMPASSING edges."""
    edges = db.list_edges(scope_id, "ENCOMPASSING")
    adj: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for e in edges:
        adj[e["src_node_id"]].append((e["dst_node_id"], float(e["weight"])))

    best: dict[str, float] = {}
    queue: deque[tuple[str, float]] = deque([(start_node_id, 1.0)])
    while queue:
        cur, w = queue.popleft()
        for nxt, ew in adj.get(cur, ()):
            nw = w * ew
            if nw < min_weight or nxt == start_node_id:
                continue
            if nw > best.get(nxt, 0.0):
                best[nxt] = round(min(1.0, nw), 4)
                queue.append((nxt, nw))
    return best


def compute_reverse_encompassing_reach(
    db: KnowledgeRinserDB,
    scope_id: str,
    start_node_id: str,
    min_weight: float = 0.05,
) -> dict[str, float]:
    """Return {ancestor_node_id: max_multiplicative_weight} upward along ENCOMPASSING edges."""
    edges = db.list_edges(scope_id, "ENCOMPASSING")
    rev_adj: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for e in edges:
        rev_adj[e["dst_node_id"]].append((e["src_node_id"], float(e["weight"])))

    best: dict[str, float] = {}
    queue: deque[tuple[str, float]] = deque([(start_node_id, 1.0)])
    while queue:
        cur, w = queue.popleft()
        for anc, ew in rev_adj.get(cur, ()):
            nw = w * ew
            if nw < min_weight or anc == start_node_id:
                continue
            if nw > best.get(anc, 0.0):
                best[anc] = round(min(1.0, nw), 4)
                queue.append((anc, nw))
    return best


def propagate_fire_credit(
    db: KnowledgeRinserDB,
    student_id: str,
    node_id: str,
    current_day: float,
    base_credit: float = 1.0,
) -> dict[str, Any]:
    """Propagate FIRe fractional implicit repetition credit downward along ENCOMPASSING edges.

    Enforces the learning_speed < 1.0 cutoff: when a learner's speed on the encompassing
    node is below 1.0, downward implicit credit is suppressed so foundational prerequisites
    still receive explicit review.
    """
    student = db.get_student(student_id)
    node = db.get_node(node_id)
    if student is None or node is None:
        raise ValueError("Student and node must exist for FIRe credit propagation.")

    learning_speed = compute_learning_speed(student["ability"], node["difficulty"])
    if learning_speed < 1.0:
        return {
            "source_node_id": node_id,
            "learning_speed": learning_speed,
            "suppressed": True,
            "reason": (
                f"learning_speed ({learning_speed:.2f}) < 1.0 on '{node_id}'; "
                "FIRe downward implicit credit suppressed so basics receive explicit review."
            ),
            "propagated": [],
        }

    descendants = compute_encompassing_reach(db, node["scope_id"], node_id)
    propagated: list[dict[str, Any]] = []
    for desc_id, path_weight in descendants.items():
        desc_node = db.get_node(desc_id)
        if desc_node is None:
            continue
        desc_state = db.get_or_create_mastery(student_id, desc_id)
        timeliness = compute_timeliness_discount(
            current_day=current_day,
            last_seen_day=desc_state.get("last_seen_day"),
            due_day=float(desc_state.get("due_day") or 0.0),
        )
        credit = round(min(1.0, float(base_credit) * path_weight * timeliness), 4)
        if credit <= 0.0:
            continue

        # Only propagate into nodes already seen/practiced, OR strong diagnostic jumps
        if desc_state["status"] == "unseen" and desc_state["reps"] <= 0.0 and credit < 0.5:
            continue

        desc_speed = compute_learning_speed(student["ability"], desc_node["difficulty"])
        old_reps = desc_state["reps"]
        old_due = desc_state["due_day"]

        new_reps = round(old_reps + credit, 4)
        new_score = round(min(1.0, desc_state["mastery_score"] + 0.35 * credit), 4)
        interval = compute_interval_days(new_reps, desc_speed, student["forgetting_rate"])
        new_due = round(max(old_due, current_day + interval), 3)

        new_status = desc_state["status"]
        if new_status == "unseen":
            new_status = "mastered" if (new_reps >= 1.5 and new_score >= 0.85) else "border_probing"
        elif new_status in ("struggling", "remediating") and new_score >= 0.8 and new_reps >= 1.5:
            new_status = "mastered"

        desc_state.update(
            {
                "status": new_status,
                "reps": new_reps,
                "mastery_score": new_score,
                "due_day": new_due,
                "last_seen_day": float(current_day),
            }
        )
        db.save_mastery(desc_state)
        propagated.append(
            {
                "node_id": desc_id,
                "path_weight": path_weight,
                "timeliness_discount": timeliness,
                "credit_added": credit,
                "old_reps": old_reps,
                "new_reps": new_reps,
                "old_due_day": old_due,
                "new_due_day": new_due,
                "status": new_status,
            }
        )

    return {
        "source_node_id": node_id,
        "learning_speed": learning_speed,
        "suppressed": False,
        "reason": "FIRe downward implicit credit applied.",
        "propagated": propagated,
    }


def propagate_fire_penalty(
    db: KnowledgeRinserDB,
    student_id: str,
    node_id: str,
    current_day: float,
    base_penalty: float = 0.6,
) -> dict[str, Any]:
    """Propagate failure penalty upward along reverse ENCOMPASSING edges."""
    node = db.get_node(node_id)
    if node is None:
        raise ValueError(f"Node '{node_id}' does not exist.")

    ancestors = compute_reverse_encompassing_reach(db, node["scope_id"], node_id)
    penalized: list[dict[str, Any]] = []
    for anc_id, path_weight in ancestors.items():
        anc_state = db.get_or_create_mastery(student_id, anc_id)
        if anc_state["reps"] <= 0.0 and anc_state["mastery_score"] <= 0.0:
            continue

        rep_loss = round(base_penalty * path_weight, 4)
        score_loss = round(0.25 * base_penalty * path_weight, 4)
        old_reps = anc_state["reps"]
        old_score = anc_state["mastery_score"]

        new_reps = round(max(0.0, old_reps - rep_loss), 4)
        new_score = round(max(0.0, old_score - score_loss), 4)
        new_due = round(min(anc_state["due_day"], current_day + 0.5), 3)
        new_status = anc_state["status"]
        if new_status == "mastered" and (new_score < 0.65 or new_reps < 1.0):
            new_status = "remediating"

        anc_state.update(
            {
                "status": new_status,
                "reps": new_reps,
                "mastery_score": new_score,
                "due_day": new_due,
            }
        )
        db.save_mastery(anc_state)
        penalized.append(
            {
                "node_id": anc_id,
                "path_weight": path_weight,
                "rep_loss": rep_loss,
                "old_reps": old_reps,
                "new_reps": new_reps,
                "old_score": old_score,
                "new_score": new_score,
                "new_due_day": new_due,
                "status": new_status,
            }
        )

    return {
        "source_node_id": node_id,
        "penalized": penalized,
    }


def _compute_layer_index(db: KnowledgeRinserDB, scope_id: str) -> dict[str, int]:
    front = db.get_knowledge_front(scope_id)
    layer_idx: dict[str, int] = {}
    for layer in front["layers"]:
        for n in layer["nodes"]:
            layer_idx[n["node_id"]] = layer["layer"]
    return layer_idx


def _pick_question_for_node(
    db: KnowledgeRinserDB,
    student_id: str,
    node_id: str,
    prefer_anti_echo: bool = False,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    kps = db.list_kps(node_id)
    if not kps:
        return None, None

    state = db.get_or_create_mastery(student_id, node_id)
    attempts = db.list_attempts(student_id, node_id)
    passed_qids = {
        a["question_id"]
        for a in attempts
        if a["diagnosis"] == "GENUINE_GRASP" and not a["assisted"] and a["question_id"]
    }

    if prefer_anti_echo:
        for kp in kps:
            for q in db.list_questions(kp_id=kp["kp_id"]):
                if q["is_anti_echo"] and q["question_id"] not in passed_qids:
                    return kp, q
        for kp in kps:
            for q in db.list_questions(kp_id=kp["kp_id"]):
                if q["is_anti_echo"]:
                    return kp, q

    # If unseen, prefer intro_probe first
    if state["status"] == "unseen":
        for kp in kps:
            for q in db.list_questions(kp_id=kp["kp_id"]):
                if q["question_kind"] == "intro_probe":
                    return kp, q

    # Otherwise pick the first KP with an unpassed non-retired question
    for kp in kps:
        qs = [q for q in db.list_questions(kp_id=kp["kp_id"]) if q["rinse_status"] != "retired"]
        for q in qs:
            if q["question_id"] not in passed_qids:
                return kp, q

    # If all passed (e.g., review), prefer transfer or perturbation or highest Bloom question
    all_qs = [q for q in db.list_questions(node_id=node_id) if q["rinse_status"] != "retired"]
    for preferred_kind in ("transfer", "perturbation", "analyze", "apply", "trace"):
        for q in all_qs:
            if q["question_kind"] == preferred_kind:
                return db.get_kp(q["kp_id"]), q
    if all_qs:
        return db.get_kp(all_qs[0]["kp_id"]), all_qs[0]
    return kps[0], None


def get_learner_mastery(
    db: KnowledgeRinserDB,
    student_id: str,
    scope_id: str,
    current_day: float = 0.0,
) -> dict[str, Any]:
    """Return full learner mastery map, learning speeds, due topics, and remediation stack."""
    student = db.get_student(student_id)
    if student is None:
        raise ValueError(f"Student '{student_id}' does not exist.")
    scope = db.get_scope(scope_id)
    if scope is None:
        raise ValueError(f"Scope '{scope_id}' does not exist.")

    nodes = db.list_nodes(scope_id)
    mastery_map = db.get_student_mastery_map(student_id, scope_id)
    remediation = db.get_active_remediation_stack(student_id)

    entries: list[dict[str, Any]] = []
    due_topics: list[dict[str, Any]] = []
    mastered_count = 0
    active_count = 0

    for n in nodes:
        nid = n["node_id"]
        st = mastery_map[nid]
        ls = compute_learning_speed(student["ability"], n["difficulty"])
        is_horizon = n["node_role"] == "horizon"
        if not is_horizon:
            active_count += 1
            if st["status"] == "mastered":
                mastered_count += 1

        is_due = (
            not is_horizon
            and (
                (st["reps"] > 0.0 and current_day >= st["due_day"])
                or st["status"] in ("struggling", "remediating")
            )
        )
        entry = {
            **st,
            "title": n["title"],
            "node_role": n["node_role"],
            "difficulty": n["difficulty"],
            "learning_speed": ls,
            "fire_credit_enabled": ls >= 1.0,
            "is_due": is_due,
            "overdue_days": round(max(0.0, current_day - st["due_day"]), 3) if is_due else 0.0,
        }
        entries.append(entry)
        if is_due:
            due_topics.append(
                {
                    "node_id": nid,
                    "title": n["title"],
                    "status": st["status"],
                    "reps": st["reps"],
                    "due_day": st["due_day"],
                    "overdue_days": entry["overdue_days"],
                    "learning_speed": ls,
                }
            )

    return {
        "student": student,
        "scope_id": scope_id,
        "current_day": float(current_day),
        "mastered_count": mastered_count,
        "active_node_count": active_count,
        "due_topics": due_topics,
        "remediation_stack": remediation,
        "mastery": entries,
    }


def select_next_task(
    db: KnowledgeRinserDB,
    student_id: str,
    scope_id: str,
    current_day: float = 0.0,
) -> dict[str, Any]:
    """Select the next optimal learning or review task.

    Priority order:
      1. Active remediation_stack top item.
      2. Due reviews with FIRe Spaced Repetition Compression (greedy encompassing cover
         when learning_speed >= 1.0; explicit foundational review when learning_speed < 1.0).
      3. Lowest-layer frontier node whose prerequisites are all mastered.
      4. Scope complete (recommend horizon nodes).
    """
    student = db.get_student(student_id)
    if student is None:
        raise ValueError(f"Student '{student_id}' does not exist.")
    scope = db.get_scope(scope_id)
    if scope is None:
        raise ValueError(f"Scope '{scope_id}' does not exist.")

    # 1. Active remediation stack has strict priority
    stack = db.get_active_remediation_stack(student_id)
    if stack:
        top = stack[0]
        node = db.get_node(top["node_id"])
        assert node is not None
        kp, question = _pick_question_for_node(db, student_id, node["node_id"])
        return {
            "task_type": "remediation",
            "student_id": student_id,
            "scope_id": scope_id,
            "current_day": float(current_day),
            "node": node,
            "knowledge_point": kp,
            "question": question,
            "remediation_entry": top,
            "compressed_due_nodes": [node["node_id"]],
            "learning_speed": compute_learning_speed(student["ability"], node["difficulty"]),
            "reason": f"Active remediation stack item (depth={top['depth']}): {top['reason']}",
        }

    nodes = db.list_nodes(scope_id)
    active_nodes = [n for n in nodes if n["node_role"] != "horizon"]
    node_map = {n["node_id"]: n for n in active_nodes}
    mastery_map = db.get_student_mastery_map(student_id, scope_id)
    layer_idx = _compute_layer_index(db, scope_id)

    prereq_edges = db.list_edges(scope_id, "PREREQUISITE")
    prereqs_of: dict[str, list[str]] = defaultdict(list)
    for e in prereq_edges:
        if e["src_node_id"] in node_map and e["dst_node_id"] in node_map:
            prereqs_of[e["dst_node_id"]].append(e["src_node_id"])

    # 2. Identify due review topics
    due_ids: set[str] = set()
    for n in active_nodes:
        nid = n["node_id"]
        st = mastery_map[nid]
        if (st["reps"] > 0.0 and current_day >= st["due_day"]) or st["status"] in (
            "struggling",
            "remediating",
        ):
            due_ids.add(nid)

    if due_ids:
        # Spaced Repetition Compression: find candidate encompassing node covering max due nodes
        best_candidate: str | None = None
        best_covered: list[str] = []
        best_score: tuple[int, int, float] = (-1, -1, -1.0)

        for nid, node in node_map.items():
            st = mastery_map[nid]
            # Candidate must either be due itself, already mastered/practiced, or have all prereqs practiced
            prereqs_ready = all(
                mastery_map[p]["status"] != "unseen" or mastery_map[p]["reps"] > 0.0
                for p in prereqs_of.get(nid, ())
            )
            if nid not in due_ids and st["status"] == "unseen" and not prereqs_ready:
                continue

            ls = compute_learning_speed(student["ability"], node["difficulty"])
            covered: set[str] = set()
            if nid in due_ids:
                covered.add(nid)
            if ls >= 1.0:
                reach = compute_encompassing_reach(db, scope_id, nid, min_weight=0.25)
                for desc_id in reach:
                    if desc_id in due_ids:
                        covered.add(desc_id)

            if not covered:
                continue

            # Only allow an encompassing non-due node if it covers >= 2 due nodes and is already practiced
            if nid not in due_ids and (len(covered) < 2 or st["reps"] <= 0.0):
                continue

            overdue_sum = sum(
                max(0.0, current_day - mastery_map[cid]["due_day"]) for cid in covered
            )
            score = (len(covered), layer_idx.get(nid, 0), overdue_sum)
            if score > best_score:
                best_score = score
                best_candidate = nid
                best_covered = sorted(covered)

        if best_candidate is None:
            # Fallback: pick lowest-layer most overdue due node explicitly
            best_candidate = min(
                due_ids,
                key=lambda nid: (
                    layer_idx.get(nid, 99),
                    ROLE_PRIORITY.get(node_map[nid]["node_role"], 9),
                    mastery_map[nid]["due_day"],
                ),
            )
            best_covered = [best_candidate]

        chosen_node = node_map[best_candidate]
        ls = compute_learning_speed(student["ability"], chosen_node["difficulty"])
        kp, question = _pick_question_for_node(db, student_id, best_candidate)
        compressed = len(best_covered) > 1 and ls >= 1.0
        return {
            "task_type": "review_compressed" if compressed else "review_explicit",
            "student_id": student_id,
            "scope_id": scope_id,
            "current_day": float(current_day),
            "node": chosen_node,
            "knowledge_point": kp,
            "question": question,
            "remediation_entry": None,
            "compressed_due_nodes": best_covered,
            "all_due_nodes": sorted(due_ids),
            "learning_speed": ls,
            "reason": (
                f"Spaced Repetition Compression: reviewing '{best_candidate}' covers "
                f"{len(best_covered)} due topics {best_covered}."
                if compressed
                else f"Explicit review of due topic '{best_candidate}' "
                f"(learning_speed={ls:.2f}, due={len(due_ids)})."
            ),
        }

    # 3. Frontier selection: unmastered nodes whose direct prerequisites are all mastered
    frontier: list[dict[str, Any]] = []
    for n in active_nodes:
        nid = n["node_id"]
        if mastery_map[nid]["status"] == "mastered":
            continue
        if all(mastery_map[p]["status"] == "mastered" for p in prereqs_of.get(nid, ())):
            frontier.append(n)

    if frontier:
        frontier.sort(
            key=lambda n: (
                layer_idx.get(n["node_id"], 99),
                ROLE_PRIORITY.get(n["node_role"], 9),
                n["difficulty"],
                n["node_id"],
            )
        )
        chosen = frontier[0]
        ls = compute_learning_speed(student["ability"], chosen["difficulty"])
        kp, question = _pick_question_for_node(db, student_id, chosen["node_id"])
        return {
            "task_type": "new_frontier",
            "student_id": student_id,
            "scope_id": scope_id,
            "current_day": float(current_day),
            "node": chosen,
            "knowledge_point": kp,
            "question": question,
            "remediation_entry": None,
            "compressed_due_nodes": [],
            "learning_speed": ls,
            "reason": f"Next unlocked frontier topic '{chosen['node_id']}' at layer {layer_idx.get(chosen['node_id'], 0)}.",
        }

    # If any active nodes are still unmastered (e.g., partial state), pick lowest layer unmastered
    remaining = [n for n in active_nodes if mastery_map[n["node_id"]]["status"] != "mastered"]
    if remaining:
        remaining.sort(key=lambda n: (layer_idx.get(n["node_id"], 99), n["difficulty"], n["node_id"]))
        chosen = remaining[0]
        kp, question = _pick_question_for_node(db, student_id, chosen["node_id"])
        return {
            "task_type": "new_frontier",
            "student_id": student_id,
            "scope_id": scope_id,
            "current_day": float(current_day),
            "node": chosen,
            "knowledge_point": kp,
            "question": question,
            "remediation_entry": None,
            "compressed_due_nodes": [],
            "learning_speed": compute_learning_speed(student["ability"], chosen["difficulty"]),
            "reason": f"Continuing unmastered topic '{chosen['node_id']}'.",
        }

    # 4. All core & basic nodes mastered
    horizon_nodes = [n for n in nodes if n["node_role"] == "horizon"]
    return {
        "task_type": "scope_mastered",
        "student_id": student_id,
        "scope_id": scope_id,
        "current_day": float(current_day),
        "node": None,
        "knowledge_point": None,
        "question": None,
        "remediation_entry": None,
        "compressed_due_nodes": [],
        "horizon_nodes": horizon_nodes,
        "reason": f"All active nodes in scope '{scope_id}' are mastered! Explore horizon topics next.",
    }


def get_due_reviews(
    db: KnowledgeRinserDB,
    student_id: str,
    scope_id: str | None = None,
    current_day: float | None = None,
) -> dict[str, Any]:
    """Cross-scope (or single-scope) daily spaced-repetition inbox with FIRe compression."""
    day = resolve_day(current_day)
    student = db.get_student(student_id)
    if student is None:
        raise ValueError(f"Student '{student_id}' does not exist.")

    scope_ids = (
        [scope_id]
        if scope_id
        else [r["scope_id"] for r in db.conn.execute("SELECT scope_id FROM scopes ORDER BY created_at, scope_id").fetchall()]
    )

    all_due: list[dict[str, Any]] = []
    compressed_plan: list[dict[str, Any]] = []

    for sc in scope_ids:
        mastery = get_learner_mastery(db, student_id, sc, current_day=day)
        due_list = mastery["due_topics"]
        if not due_list:
            continue
        for item in due_list:
            all_due.append({"scope_id": sc, **item})

        # Compute greedy FIRe compressed set-cover over due nodes in this scope
        uncovered = {d["node_id"] for d in due_list}
        active_nodes = [n for n in db.list_nodes(sc) if n["node_role"] != "horizon"]
        node_map = {n["node_id"]: n for n in active_nodes}
        mastery_map = db.get_student_mastery_map(student_id, sc)

        while uncovered:
            best_nid: str | None = None
            best_cov: set[str] = set()
            for nid, node in node_map.items():
                st = mastery_map[nid]
                if nid not in uncovered and st["reps"] <= 0.0:
                    continue
                ls = compute_learning_speed(student["ability"], node["difficulty"])
                cov = {nid} if nid in uncovered else set()
                if ls >= 1.0:
                    for desc_id in compute_encompassing_reach(db, sc, nid, min_weight=0.25):
                        if desc_id in uncovered:
                            cov.add(desc_id)
                if nid not in uncovered and len(cov) < 2:
                    continue
                if len(cov) > len(best_cov):
                    best_nid = nid
                    best_cov = cov

            if best_nid is None:
                best_nid = sorted(uncovered)[0]
                best_cov = {best_nid}

            chosen = node_map[best_nid]
            ls = compute_learning_speed(student["ability"], chosen["difficulty"])
            compressed_plan.append(
                {
                    "scope_id": sc,
                    "review_node_id": best_nid,
                    "title": chosen["title"],
                    "learning_speed": ls,
                    "fire_compressed": len(best_cov) > 1 and ls >= 1.0,
                    "covers_due_nodes": sorted(best_cov),
                }
            )
            uncovered -= best_cov

    compression_ratio = round(len(all_due) / len(compressed_plan), 2) if compressed_plan else 1.0
    return {
        "student_id": student_id,
        "scope_id": scope_id,
        "current_day": day,
        "total_due_nodes": len(all_due),
        "compressed_review_count": len(compressed_plan),
        "compression_ratio": compression_ratio,
        "recommended_compressed_tasks": compressed_plan,
        "all_due_topics": all_due,
    }


def generate_interleaved_quiz(
    db: KnowledgeRinserDB,
    student_id: str,
    scope_id: str | None = None,
    count: int = 5,
    current_day: float | None = None,
) -> dict[str, Any]:
    """Math Academy-style unguided interleaved retention quiz across due, fragile, and mastered nodes."""
    day = resolve_day(current_day)
    student = db.get_student(student_id)
    if student is None:
        raise ValueError(f"Student '{student_id}' does not exist.")
    target_count = max(1, min(int(count), 20))

    scope_ids = (
        [scope_id]
        if scope_id
        else [r["scope_id"] for r in db.conn.execute("SELECT scope_id FROM scopes ORDER BY created_at, scope_id").fetchall()]
    )

    candidates: list[tuple[tuple[int, float, float], str, dict[str, Any], dict[str, Any]]] = []
    for sc in scope_ids:
        mastery_map = db.get_student_mastery_map(student_id, sc)
        for n in db.list_nodes(sc):
            if n["node_role"] == "horizon":
                continue
            st = mastery_map[n["node_id"]]
            if st["status"] == "unseen" and st["reps"] <= 0.0:
                continue
            ls = compute_learning_speed(student["ability"], n["difficulty"])
            is_due = (st["reps"] > 0.0 and day >= st["due_day"]) or st["status"] in ("struggling", "remediating")
            has_failures = bool(st.get("failure_notes"))
            # Priority bucket: 0 = overdue/struggling, 1 = fragile/FIRe-gated, 2 = mastered retention check
            if is_due:
                bucket = 0
                urgency = -(day - float(st["due_day"]))
            elif has_failures or ls < 1.0:
                bucket = 1
                urgency = float(st["mastery_score"])
            else:
                bucket = 2
                urgency = float(st.get("last_seen_day") or 0.0)
            candidates.append(((bucket, urgency, -float(n["difficulty"])), sc, n, st))

    candidates.sort(key=lambda item: item[0])
    quiz_items: list[dict[str, Any]] = []
    for (bucket, _, _), sc, node, st in candidates:
        if len(quiz_items) >= target_count:
            break
        kp, q = _pick_question_for_node(db, student_id, node["node_id"], prefer_anti_echo=True)
        if q is None:
            continue
        reason_label = (
            "due_spaced_review"
            if bucket == 0
            else ("fragile_or_fire_gated" if bucket == 1 else "retention_verification")
        )
        quiz_items.append(
            {
                "item_index": len(quiz_items) + 1,
                "scope_id": sc,
                "node_id": node["node_id"],
                "node_title": node["title"],
                "kp_id": kp["kp_id"] if kp else None,
                "question_id": q["question_id"],
                "bloom_level": q["bloom_level"],
                "question_kind": q["question_kind"],
                "is_anti_echo": q["is_anti_echo"],
                "selection_reason": reason_label,
                "prompt": q["prompt"],
                "code_snippet": q["code_snippet"],
                "code_lang": q["code_lang"],
                "current_reps": st["reps"],
            }
        )

    return {
        "student_id": student_id,
        "scope_id": scope_id,
        "current_day": day,
        "quiz_mode": "unguided_interleaved_no_hints",
        "item_count": len(quiz_items),
        "instructions": (
            "Deliver one item at a time with ZERO hints or worked examples. "
            "Record each answer with learner_record_attempt(assisted=false). "
            "Any miss triggers FIRe upward penalty and targeted remediation after the quiz."
        ),
        "items": quiz_items,
    }
