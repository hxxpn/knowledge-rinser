"""Spec-compliant pure-stdlib JSON-RPC 2.0 MCP stdio server for Knowledge Rinser."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

from . import __version__
from .border import record_attempt
from .db import KnowledgeRinserDB
from .fire import (
    generate_interleaved_quiz,
    get_due_reviews,
    get_learner_mastery,
    resolve_day,
    select_next_task,
)
from .seed_paging import SCOPE_ID, seed_memory_paging
from .simulator import run_rinse_report

SERVER_NAME = "knowledge-rinser"
SUPPORTED_PROTOCOLS = {"2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"}
DEFAULT_PROTOCOL = "2024-11-05"

SERVER_INSTRUCTIONS = (
    "Knowledge Rinser is a SQLite-backed pedagogical Knowledge Graph, FIRe Spaced Repetition Compression, "
    "and Anti-Reward-Hack Border Finder server. Enforce Bloom ceiling L1..L4, reject cycles on PREREQUISITE "
    "and ENCOMPASSING edges, never grant credit for assisted or parroted answers, fracture unexpanded floor "
    "nodes when learners hit hidden gaps, and anchor with Abstraction Axioms at bedrock_tier=1."
)

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "kg_create_scope",
        "description": "Create or update a Knowledge Graph scope with spine source, Abstraction Axioms, and mastery gate rules.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "scope_id": {"type": "string", "description": "Unique scope identifier (e.g. 'memory_paging')."},
                "title": {"type": "string"},
                "spine_source": {"type": "string", "default": ""},
                "abstraction_axioms": {"type": "array", "items": {"type": "string"}},
                "mastery_gate": {"type": "object"},
            },
            "required": ["scope_id", "title"],
        },
    },
    {
        "name": "kg_upsert_node",
        "description": "Create or update a Knowledge Graph node (core, load_bearing_basic, floor_boundary, dynamic_remedial, or horizon). Bloom ceiling capped at L4.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {"type": "string"},
                "scope_id": {"type": "string"},
                "title": {"type": "string"},
                "summary": {"type": "string", "default": ""},
                "node_role": {
                    "type": "string",
                    "enum": ["core", "load_bearing_basic", "floor_boundary", "dynamic_remedial", "horizon"],
                    "default": "core",
                },
                "expansion_status": {
                    "type": "string",
                    "enum": ["unexpanded", "expanded", "bedrock"],
                    "default": "expanded",
                },
                "bedrock_tier": {"type": "integer", "default": 0},
                "bloom_ceiling": {"type": "string", "enum": ["L1", "L2", "L3", "L4"], "default": "L4"},
                "difficulty": {"type": "number", "default": 0.5},
                "sources": {"type": "array", "items": {"type": "string"}},
                "mental_model_notes": {"type": "string", "default": ""},
            },
            "required": ["node_id", "scope_id", "title"],
        },
    },
    {
        "name": "kg_upsert_edge",
        "description": "Create or update a typed edge (PREREQUISITE, ENCOMPASSING, CONTRASTS_WITH). Strictly rejects cycles on PREREQUISITE and ENCOMPASSING edges.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "scope_id": {"type": "string"},
                "src_node_id": {"type": "string"},
                "dst_node_id": {"type": "string"},
                "edge_type": {"type": "string", "enum": ["PREREQUISITE", "ENCOMPASSING", "CONTRASTS_WITH"]},
                "weight": {"type": "number", "default": 1.0},
                "axis_or_note": {"type": "string", "default": ""},
            },
            "required": ["scope_id", "src_node_id", "dst_node_id", "edge_type"],
        },
    },
    {
        "name": "kg_upsert_kp_and_question",
        "description": "Upsert a Knowledge Point and one or more questions on a node. Strictly rejects Bloom levels above L4.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "kp_id": {"type": "string"},
                "node_id": {"type": "string"},
                "kp_index": {"type": "integer", "default": 1},
                "title": {"type": "string"},
                "bloom_level": {"type": "string", "enum": ["L1", "L2", "L3", "L4"]},
                "micro_read": {"type": "string", "default": ""},
                "worked_example": {"type": "object"},
                "key_prerequisites": {"type": "array", "items": {"type": "string"}},
                "scaffolding_level": {"type": "string", "default": "medium"},
                "question": {"type": "object"},
                "questions": {"type": "array", "items": {"type": "object"}},
            },
            "required": ["kp_id", "node_id", "title", "bloom_level"],
        },
    },
    {
        "name": "kg_get_knowledge_front",
        "description": "Return topologically layered Knowledge Front, Abstraction Axioms, comparison pairs, horizon nodes, and DAG/coherence audit.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "scope_id": {"type": "string", "default": SCOPE_ID},
            },
            "required": ["scope_id"],
        },
    },
    {
        "name": "kg_get_prerequisites",
        "description": "Return 1-hop and recursive prerequisites, KP-level key_prerequisites, encompassing relations, and whether the node sits at an Abstraction Axiom boundary.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {"type": "string"},
            },
            "required": ["node_id"],
        },
    },
    {
        "name": "kg_expand_floor_node",
        "description": "Dynamic floor-breaking: split an unexpanded floor_boundary/load_bearing_basic node into newly discovered sub-prerequisites. Rejects bedrock_tier == 1 nodes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {"type": "string"},
                "sub_nodes": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "List of newly discovered sub-prerequisite node definitions (with optional kps/questions).",
                },
                "reason": {"type": "string", "default": "Dynamic floor-breaking triggered by learner gap"},
            },
            "required": ["node_id", "sub_nodes"],
        },
    },
    {
        "name": "learner_get_next_task",
        "description": "Select the next optimal learning or review task: respects active remediation_stack first, then Spaced Repetition Compression, then frontier selection.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string"},
                "scope_id": {"type": "string", "default": SCOPE_ID},
                "current_day": {"type": "number", "default": 0.0},
            },
            "required": ["student_id", "scope_id"],
        },
    },
    {
        "name": "learner_get_mastery",
        "description": "Return learner mastery map, learning_speed (ability / difficulty), due topics, and active remediation stack.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string"},
                "scope_id": {"type": "string", "default": SCOPE_ID},
                "current_day": {"type": "number", "default": 0.0},
            },
            "required": ["student_id", "scope_id"],
        },
    },
    {
        "name": "learner_record_attempt",
        "description": (
            "Record a learner attempt with strict Anti-Reward-Hack enforcement (assisted=>0.0 credit, "
            "PARROTING=>PERTURB_BLUFF & 0.0 credit), FIRe downward credit (cutoff at learning_speed < 1.0) "
            "and upward failure penalty, returning recommended_action."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string"},
                "node_id": {"type": "string"},
                "kp_id": {"type": "string"},
                "question_id": {"type": "string"},
                "simulated_day": {"type": "number", "default": 0.0},
                "answer_text": {"type": "string"},
                "diagnosis": {
                    "type": "string",
                    "enum": ["GENUINE_GRASP", "PARROTING", "LOST", "LOCALIZED_GAP", "SLIP"],
                },
                "assisted": {"type": "boolean", "default": False},
                "is_placement": {
                    "type": "boolean",
                    "default": False,
                    "description": "True during Pre-Flight Frontier Placement: unassisted GENUINE_GRASP conditionally clears encompassed foundational basics.",
                },
                "notes": {"type": "string", "default": ""},
                "verify_answer": {"type": "boolean", "default": True},
            },
            "required": ["student_id", "node_id", "answer_text"],
        },
    },
    {
        "name": "learner_push_or_pop_remediation",
        "description": "Push a prerequisite node onto the learner's active remediation stack or pop the top/matching item.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["push", "pop"]},
                "student_id": {"type": "string"},
                "node_id": {"type": "string"},
                "kp_id": {"type": "string"},
                "reason": {"type": "string", "default": ""},
                "stack_id": {"type": "integer"},
            },
            "required": ["action", "student_id"],
        },
    },
    {
        "name": "kg_list_scopes",
        "description": "List all scopes stored in SQLite with node/question counts, known human students, and optional cross-scope learner progress.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string", "description": "Optional student_id to include per-scope mastered/due progress."},
                "current_day": {"type": "number", "default": 0.0},
            },
        },
    },
    {
        "name": "learner_export_session",
        "description": "Export grounded session mastery, fragile/FIRe-gated nodes, caught parrot/misconception notes, and touched CONTRASTS_WITH axes for Mode E flashcards & recap sheets.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string"},
                "scope_id": {"type": "string"},
                "current_day": {"type": "number", "default": 0.0},
            },
            "required": ["student_id", "scope_id"],
        },
    },
    {
        "name": "kg_get_node_detail",
        "description": "Fetch full details for a single node: summary, sources, mental model notes, prerequisites, encompassing/contrast edges, all KPs, and all questions.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {"type": "string"},
            },
            "required": ["node_id"],
        },
    },
    {
        "name": "kg_search",
        "description": "Search across scopes, nodes, KPs, questions, and source citations by keyword (e.g. 'KIP-848', 'ISR', 'sendfile').",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "scope_id": {"type": "string", "description": "Optional scope filter."},
                "limit": {"type": "integer", "default": 20},
            },
            "required": ["query"],
        },
    },
    {
        "name": "learner_upsert_student",
        "description": "Create or tune a learner profile (ability, forgetting_rate, working_memory_slots, archetype).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string"},
                "name": {"type": "string"},
                "archetype": {"type": "string", "enum": ["human", "weak", "parrot", "normal", "strong"], "default": "human"},
                "ability": {"type": "number", "default": 1.0},
                "working_memory_slots": {"type": "integer", "default": 4},
                "slip_rate": {"type": "number", "default": 0.05},
                "bluff_tendency": {"type": "number", "default": 0.0},
                "forgetting_rate": {"type": "number", "default": 1.0},
            },
            "required": ["student_id"],
        },
    },
    {
        "name": "learner_get_due_reviews",
        "description": "Cross-scope (or single-scope) daily spaced-repetition inbox with FIRe Spaced Repetition Compression. Omit current_day to use real UTC calendar days.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string"},
                "scope_id": {"type": "string", "description": "Optional; omit to check due reviews across ALL scopes."},
                "current_day": {"type": "number", "description": "Optional; omit for real elapsed calendar days."},
            },
            "required": ["student_id"],
        },
    },
    {
        "name": "learner_generate_quiz",
        "description": "Generate a Math-Academy-style unguided interleaved retention quiz across due, fragile/FIRe-gated, and mastered nodes (single scope or cross-scope).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string"},
                "scope_id": {"type": "string", "description": "Optional; omit for a cross-scope retention quiz."},
                "count": {"type": "integer", "default": 5},
                "current_day": {"type": "number", "description": "Optional; omit for real elapsed calendar days."},
            },
            "required": ["student_id"],
        },
    },
    {
        "name": "learner_get_attempt_history",
        "description": "Inspect recent learner attempts and diagnosis breakdown (GENUINE_GRASP, PARROTING, LOCALIZED_GAP, LOST, SLIP).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string"},
                "scope_id": {"type": "string"},
                "node_id": {"type": "string"},
                "limit": {"type": "integer", "default": 25},
            },
            "required": ["student_id"],
        },
    },
    {
        "name": "sim_run_rinse_report",
        "description": "Run the 4-archetype Weak / Parrot / Normal / Strong student simulator, question rinsing audit, and 30-day FIRe compression benchmark.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "scope_id": {"type": "string", "default": SCOPE_ID},
                "include_30_day_compression": {"type": "boolean", "default": True},
            },
        },
    },
]


class KnowledgeRinserMCPServer:
    """Pure-Python JSON-RPC 2.0 MCP server backed by KnowledgeRinserDB."""

    def __init__(self, db: KnowledgeRinserDB) -> None:
        self.db = db

    def _ensure_student(self, student_id: str) -> None:
        if self.db.get_student(student_id) is None:
            self.db.upsert_student(
                student_id=student_id,
                name=student_id,
                archetype="human",
                ability=1.0,
                working_memory_slots=4,
                slip_rate=0.05,
                bluff_tendency=0.0,
                forgetting_rate=1.0,
            )

    def call_tool(self, name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        arguments = args or {}

        if name == "kg_create_scope":
            return self.db.create_scope(
                scope_id=arguments["scope_id"],
                title=arguments["title"],
                spine_source=arguments.get("spine_source", ""),
                abstraction_axioms=arguments.get("abstraction_axioms"),
                mastery_gate=arguments.get("mastery_gate"),
            )

        if name == "kg_upsert_node":
            return self.db.upsert_node(
                node_id=arguments["node_id"],
                scope_id=arguments["scope_id"],
                title=arguments["title"],
                summary=arguments.get("summary", ""),
                node_role=arguments.get("node_role", "core"),
                expansion_status=arguments.get("expansion_status", "expanded"),
                bedrock_tier=arguments.get("bedrock_tier", 0),
                bloom_ceiling=arguments.get("bloom_ceiling", "L4"),
                difficulty=arguments.get("difficulty", 0.5),
                sources=arguments.get("sources"),
                mental_model_notes=arguments.get("mental_model_notes", ""),
            )

        if name == "kg_upsert_edge":
            return self.db.upsert_edge(
                scope_id=arguments["scope_id"],
                src_node_id=arguments["src_node_id"],
                dst_node_id=arguments["dst_node_id"],
                edge_type=arguments["edge_type"],
                weight=arguments.get("weight", 1.0),
                axis_or_note=arguments.get("axis_or_note", ""),
            )

        if name == "kg_upsert_kp_and_question":
            return self.db.upsert_kp_and_question(
                kp_id=arguments["kp_id"],
                node_id=arguments["node_id"],
                kp_index=arguments.get("kp_index", 1),
                title=arguments["title"],
                bloom_level=arguments["bloom_level"],
                micro_read=arguments.get("micro_read", ""),
                worked_example=arguments.get("worked_example"),
                key_prerequisites=arguments.get("key_prerequisites"),
                scaffolding_level=arguments.get("scaffolding_level", "medium"),
                question=arguments.get("question"),
                questions=arguments.get("questions"),
            )

        if name == "kg_get_knowledge_front":
            return self.db.get_knowledge_front(arguments.get("scope_id", SCOPE_ID))

        if name == "kg_get_prerequisites":
            return self.db.get_prerequisites(arguments["node_id"])

        if name == "kg_expand_floor_node":
            return self.db.expand_floor_node(
                node_id=arguments["node_id"],
                sub_nodes=arguments["sub_nodes"],
                reason=arguments.get("reason", "Dynamic floor-breaking triggered by learner gap"),
            )

        if name == "kg_get_node_detail":
            return self.db.get_node_detail(arguments["node_id"])

        if name == "kg_search":
            return self.db.search_kg(
                query=arguments["query"],
                scope_id=arguments.get("scope_id"),
                limit=int(arguments.get("limit", 20)),
            )

        if name == "learner_upsert_student":
            sid = arguments["student_id"]
            return self.db.upsert_student(
                student_id=sid,
                name=arguments.get("name", sid),
                archetype=arguments.get("archetype", "human"),
                ability=float(arguments.get("ability", 1.0)),
                working_memory_slots=int(arguments.get("working_memory_slots", 4)),
                slip_rate=float(arguments.get("slip_rate", 0.05)),
                bluff_tendency=float(arguments.get("bluff_tendency", 0.0)),
                forgetting_rate=float(arguments.get("forgetting_rate", 1.0)),
            )

        if name == "learner_get_due_reviews":
            sid = arguments["student_id"]
            self._ensure_student(sid)
            return get_due_reviews(
                self.db,
                student_id=sid,
                scope_id=arguments.get("scope_id"),
                current_day=arguments.get("current_day"),
            )

        if name == "learner_generate_quiz":
            sid = arguments["student_id"]
            self._ensure_student(sid)
            return generate_interleaved_quiz(
                self.db,
                student_id=sid,
                scope_id=arguments.get("scope_id"),
                count=int(arguments.get("count", 5)),
                current_day=arguments.get("current_day"),
            )

        if name == "learner_get_attempt_history":
            sid = arguments["student_id"]
            self._ensure_student(sid)
            return self.db.get_attempt_history(
                student_id=sid,
                scope_id=arguments.get("scope_id"),
                node_id=arguments.get("node_id"),
                limit=int(arguments.get("limit", 25)),
            )

        if name == "learner_get_next_task":
            sid = arguments["student_id"]
            self._ensure_student(sid)
            return select_next_task(
                self.db,
                student_id=sid,
                scope_id=arguments.get("scope_id", SCOPE_ID),
                current_day=resolve_day(arguments.get("current_day")),
            )

        if name == "learner_get_mastery":
            sid = arguments["student_id"]
            self._ensure_student(sid)
            return get_learner_mastery(
                self.db,
                student_id=sid,
                scope_id=arguments.get("scope_id", SCOPE_ID),
                current_day=resolve_day(arguments.get("current_day")),
            )

        if name == "learner_record_attempt":
            sid = arguments["student_id"]
            self._ensure_student(sid)
            return record_attempt(
                self.db,
                student_id=sid,
                node_id=arguments["node_id"],
                simulated_day=resolve_day(arguments.get("simulated_day")),
                answer_text=arguments.get("answer_text", ""),
                diagnosis=arguments.get("diagnosis"),
                kp_id=arguments.get("kp_id"),
                question_id=arguments.get("question_id"),
                assisted=bool(arguments.get("assisted", False)),
                notes=arguments.get("notes", ""),
                verify_answer=bool(arguments.get("verify_answer", True)),
                is_placement=bool(arguments.get("is_placement", False)),
            )

        if name == "learner_push_or_pop_remediation":
            action = arguments["action"]
            sid = arguments["student_id"]
            self._ensure_student(sid)
            if action == "push":
                if "node_id" not in arguments or not arguments["node_id"]:
                    raise ValueError("node_id is required when action == 'push'")
                entry = self.db.push_remediation(
                    student_id=sid,
                    node_id=arguments["node_id"],
                    kp_id=arguments.get("kp_id"),
                    reason=arguments.get("reason", ""),
                )
                return {
                    "action": "push",
                    "entry": entry,
                    "active_stack": self.db.get_active_remediation_stack(sid),
                }
            if action == "pop":
                popped = self.db.pop_remediation(
                    student_id=sid,
                    stack_id=arguments.get("stack_id"),
                    node_id=arguments.get("node_id"),
                )
                return {
                    "action": "pop",
                    "popped": popped,
                    "active_stack": self.db.get_active_remediation_stack(sid),
                }
            raise ValueError(f"Invalid action '{action}'. Must be 'push' or 'pop'.")

        if name == "kg_list_scopes":
            return self.db.list_scopes(
                student_id=arguments.get("student_id"),
                current_day=resolve_day(arguments.get("current_day")),
            )

        if name == "learner_export_session":
            sid = arguments["student_id"]
            self._ensure_student(sid)
            return self.db.export_session_summary(
                student_id=sid,
                scope_id=arguments["scope_id"],
                current_day=resolve_day(arguments.get("current_day")),
            )

        if name == "sim_run_rinse_report":
            return run_rinse_report(
                self.db,
                scope_id=arguments.get("scope_id", SCOPE_ID),
                include_30_day_compression=bool(arguments.get("include_30_day_compression", True)),
            )

        raise KeyError(f"Unknown MCP tool '{name}'")

    def handle_message(self, message: dict[str, Any]) -> dict[str, Any] | None:
        """Process a single JSON-RPC 2.0 request or notification."""
        msg_id = message.get("id")
        method = message.get("method")
        params = message.get("params") or {}

        # Notifications have no `id` and must not produce a JSON-RPC response
        if msg_id is None:
            return None

        if method == "initialize":
            req_ver = params.get("protocolVersion", DEFAULT_PROTOCOL)
            chosen_ver = req_ver if req_ver in SUPPORTED_PROTOCOLS else DEFAULT_PROTOCOL
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": chosen_ver,
                    "capabilities": {
                        "tools": {"listChanged": False},
                    },
                    "serverInfo": {
                        "name": SERVER_NAME,
                        "version": __version__,
                    },
                    "instructions": SERVER_INSTRUCTIONS,
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {}}

        if method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {"tools": TOOL_DEFINITIONS},
            }

        if method == "tools/call":
            tool_name = params.get("name")
            tool_args = params.get("arguments") or {}
            known_tools = {t["name"] for t in TOOL_DEFINITIONS}
            if tool_name not in known_tools:
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {"code": -32601, "message": f"Unknown tool: '{tool_name}'"},
                }
            try:
                result = self.call_tool(tool_name, tool_args)
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(result, indent=2, ensure_ascii=False),
                            }
                        ],
                        "isError": False,
                    },
                }
            except (ValueError, KeyError, TypeError) as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps({"error": str(exc)}, indent=2),
                            }
                        ],
                        "isError": True,
                    },
                }
            except Exception as exc:  # pragma: no cover
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {"code": -32603, "message": f"Internal error: {exc}"},
                }

        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    def serve_stdio(self) -> None:
        """Run the newline-delimited JSON-RPC 2.0 MCP stdio loop."""
        try:
            sys.stdin.reconfigure(encoding="utf-8")
            sys.stdout.reconfigure(encoding="utf-8", newline="\n")
        except Exception:
            pass

        for raw_line in sys.stdin:
            line = raw_line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError as exc:
                err_resp = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {exc}"},
                }
                sys.stdout.write(json.dumps(err_resp, ensure_ascii=False) + "\n")
                sys.stdout.flush()
                continue

            response = self.handle_message(msg)
            if response is not None:
                sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
                sys.stdout.flush()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Knowledge Rinser local MCP stdio server")
    parser.add_argument(
        "--db",
        default=os.environ.get("KNOWLEDGE_RINSER_DB", "./data/knowledge_rinser.db"),
        help="Path to SQLite database file (or ':memory:')",
    )
    parser.add_argument(
        "--seed-paging",
        action="store_true",
        help="Auto-seed the Memory Paging concept-formation scope if absent.",
    )
    args = parser.parse_args(argv)

    with KnowledgeRinserDB(args.db) as db:
        if args.seed_paging and db.get_scope(SCOPE_ID) is None:
            seed_memory_paging(db)
        server = KnowledgeRinserMCPServer(db)
        server.serve_stdio()


if __name__ == "__main__":
    main()
