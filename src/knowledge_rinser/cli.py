"""Command-line interface for Knowledge Rinser."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

from .db import KnowledgeRinserDB
from .mcp_server import KnowledgeRinserMCPServer
from .seed_paging import SCOPE_ID, seed_memory_paging
from .simulator import run_rinse_report


def _default_db() -> str:
    return os.environ.get("KNOWLEDGE_RINSER_DB", "./data/knowledge_rinser.db")


def _print_front(front: dict[str, Any]) -> None:
    scope = front["scope"]
    print(f"Scope: {scope['scope_id']} -- {scope['title']}")
    print(f"Spine: {scope['spine_source']}")
    print("\nAbstraction Axioms (Bedrock Ceiling):")
    for idx, ax in enumerate(front["abstraction_axioms"], 1):
        print(f"  {idx}. {ax}")

    print("\nTopological Knowledge Front:")
    for layer in front["layers"]:
        print(f"  Layer {layer['layer']}:")
        for n in layer["nodes"]:
            flags = f"role={n['node_role']}, status={n['expansion_status']}, diff={n['difficulty']}"
            if n["bedrock_tier"] >= 1:
                flags += f", bedrock_tier={n['bedrock_tier']}"
            print(
                f"    - {n['node_id']} [{n['bloom_ceiling']}] ({flags}) "
                f"| KPs={n['kp_count']}, Qs={n['question_count']}, AntiEcho={n['anti_echo_count']}"
            )

    print("\nComparison Pairs (CONTRASTS_WITH):")
    for pair in front["comparison_pairs"]:
        print(f"  - {pair['src_node_id']} <-> {pair['dst_node_id']}: {pair['axis_or_note']}")

    print("\nHorizon Topics (Out of Core Mastery Gate):")
    for h in front["horizon_nodes"]:
        print(f"  - {h['node_id']}: {h['title']}")

    audit = front["coherence_audit"]
    print(
        f"\nCoherence Audit: passed={audit['passed']} | is_dag={audit['is_dag']} | "
        f"orphans={len(audit['orphan_nodes'])} | unexpanded_floor={audit['unexpanded_floor_nodes']}"
    )


def _print_report(report: dict[str, Any]) -> None:
    print(f"=== Knowledge Rinser 4-Archetype Simulation Report ({report['scope_id']}) ===")
    print(f"All Checks Passed: {report['all_checks_passed']}")
    print(f"Question Rinse Counts: {report['question_status_counts']}")

    arch = report["archetype_results"]
    w = arch["weak"]
    print("\n[1] WEAK LEARNER (Floor-Breaking + Axiom Boundary + FIRe Cutoff)")
    print(f"    Floor fractured ('chunk_and_offset_split'): {w['floor_fractured']}")
    print(f"    Axiom anchored at bedrock_tier=1:           {w['axiom_anchored_without_digging_below_bedrock']}")
    print(f"    Assisted attempt 0.0 credit enforced:       {w['assisted_zero_credit_enforced']}")
    print(f"    FIRe implicit credit suppressed (ls < 1.0): {w['fire_implicit_credit_suppressed_under_speed_1']} (ls={w['learning_speed_on_basic_paging']})")
    print(f"    Recovered floor node after remediation:     {w['recovered_floor_node']}")

    p = arch["parrot"]
    print("\n[2] PARROT / REWARD-HACKER (Anti-Echo + Perturbation Trap)")
    print(f"    Bluffs caught:        {p['bluffs_caught']}/{p['bluffs_attempted']}")
    print(f"    Perturbations issued: {p['perturbations_issued']}")
    print(f"    Step-backs triggered: {p['step_backs_triggered']}")
    print(f"    False mastery grants: {p['false_mastery_grants']}")

    n = arch["normal"]
    print("\n[3] NORMAL LEARNER (Scaffolding + Progression)")
    print(f"    Mastered: {n['mastered_count']}/{n['active_node_count']} in {n['turns']} turns (slips={n['slips_handled_cleanly']}, FIRe updates={n['fire_implicit_updates']})")

    s = arch["strong"]
    print("\n[4] STRONG LEARNER (Fast Diagnostic + L4 Audit)")
    print(f"    Mastered: {s['mastered_count']}/{s['active_node_count']} in {s['turns']} turns (FIRe updates={s['fire_implicit_updates']}, rinsed Qs={s['rinsed_question_count']}, flagged={len(s['flagged_questions'])})")

    comp = report.get("compression_30d") or {}
    if comp:
        print("\n[5] 30-DAY FIRe & SPACED REPETITION COMPRESSION BENCHMARK")
        print(f"    {'Archetype':<10} {'Ability':<8} {'Explicit':<10} {'Covered':<10} {'Ratio':<8} {'Compressed':<12} {'FIRe Suppressed'}")
        for name in ("weak", "normal", "strong"):
            row = comp[name]
            print(
                f"    {name:<10} {row['ability']:<8.2f} {row['explicit_reviews']:<10} "
                f"{row['total_due_nodes_covered']:<10} {row['compression_ratio']:<8.2f} "
                f"{row['compressed_review_events']:<12} {row['implicit_credits_suppressed']}"
            )

    print("\nKey Rinse Findings:")
    for idx, finding in enumerate(report["rinse_findings"], 1):
        print(f"  {idx}. {finding}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="knowledge-rinser", description="Knowledge Rinser CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_seed = sub.add_parser("seed", help="Seed the Memory Paging Knowledge Graph into SQLite.")
    p_seed.add_argument("--db", default=_default_db(), help="SQLite DB path (or ':memory:').")

    p_front = sub.add_parser("front", help="Display the topological Knowledge Front & coherence audit.")
    p_front.add_argument("--db", default=_default_db())
    p_front.add_argument("--scope", default=SCOPE_ID)
    p_front.add_argument("--json", action="store_true", dest="as_json")

    p_sim = sub.add_parser("simulate", help="Run the 4-archetype Weak/Parrot/Normal/Strong simulation + 30-day FIRe benchmark.")
    p_sim.add_argument("--db", default=":memory:", help="SQLite DB path (default ':memory:' for clean simulation).")
    p_sim.add_argument("--scope", default=SCOPE_ID)
    p_sim.add_argument("--json", action="store_true", dest="as_json")

    p_serve = sub.add_parser("serve", help="Start the local JSON-RPC 2.0 MCP stdio server.")
    p_serve.add_argument("--db", default=_default_db())
    p_serve.add_argument("--seed-paging", action="store_true")

    args = parser.parse_args(argv)

    if args.command == "seed":
        with KnowledgeRinserDB(args.db) as db:
            res = seed_memory_paging(db)
            print(
                f"Seeded scope '{res['scope']['scope_id']}' into {args.db} "
                f"({res['node_count']} nodes, edges={res['edge_counts']}, audit_passed={res['coherence_audit']['passed']})."
            )
        return 0

    if args.command == "front":
        with KnowledgeRinserDB(args.db) as db:
            if db.get_scope(args.scope) is None and args.scope == SCOPE_ID:
                seed_memory_paging(db)
            front = db.get_knowledge_front(args.scope)
            if args.as_json:
                print(json.dumps(front, indent=2))
            else:
                _print_front(front)
        return 0

    if args.command == "simulate":
        with KnowledgeRinserDB(args.db) as db:
            if db.get_scope(args.scope) is None and args.scope == SCOPE_ID:
                seed_memory_paging(db)
            report = run_rinse_report(db, scope_id=args.scope, include_30_day_compression=True)
            if args.as_json:
                print(json.dumps(report, indent=2))
            else:
                _print_report(report)
            return 0 if report["all_checks_passed"] else 1

    if args.command == "serve":
        with KnowledgeRinserDB(args.db) as db:
            if args.seed_paging and db.get_scope(SCOPE_ID) is None:
                seed_memory_paging(db)
            server = KnowledgeRinserMCPServer(db)
            server.serve_stdio()
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
