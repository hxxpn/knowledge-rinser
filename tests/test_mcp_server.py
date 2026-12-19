"""Tests for the Knowledge Rinser MCP stdio server (in-process + real subprocess handshake)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from knowledge_rinser.db import KnowledgeRinserDB
from knowledge_rinser.mcp_server import KnowledgeRinserMCPServer, SERVER_NAME, TOOL_DEFINITIONS
from knowledge_rinser.seed_paging import SCOPE_ID, seed_memory_paging

EXPECTED_20_TOOLS = {
    "kg_list_scopes",
    "kg_create_scope",
    "kg_upsert_node",
    "kg_upsert_edge",
    "kg_upsert_kp_and_question",
    "kg_get_knowledge_front",
    "kg_get_prerequisites",
    "kg_get_node_detail",
    "kg_search",
    "kg_expand_floor_node",
    "learner_upsert_student",
    "learner_get_next_task",
    "learner_get_mastery",
    "learner_get_due_reviews",
    "learner_generate_quiz",
    "learner_get_attempt_history",
    "learner_record_attempt",
    "learner_push_or_pop_remediation",
    "learner_export_session",
    "sim_run_rinse_report",
}


def test_mcp_server_exposes_exact_20_tools() -> None:
    tool_names = {t["name"] for t in TOOL_DEFINITIONS}
    assert len(TOOL_DEFINITIONS) == 20
    assert tool_names == EXPECTED_20_TOOLS


def test_new_query_review_quiz_and_timeliness_tools() -> None:
    with KnowledgeRinserDB(":memory:") as db:
        seed_memory_paging(db)
        srv = KnowledgeRinserMCPServer(db)

        # kg_search & kg_get_node_detail
        found = srv.call_tool("kg_search", {"query": "TLB"})
        assert found["total_matches"] >= 1
        detail = srv.call_tool("kg_get_node_detail", {"node_id": "tlb_caching"})
        assert detail["node"]["node_id"] == "tlb_caching"
        assert detail["question_count"] >= 1

        # learner_upsert_student
        st = srv.call_tool("learner_upsert_student", {"student_id": "alice", "ability": 1.25, "forgetting_rate": 0.9})
        assert st["ability"] == 1.25

        # Place on basic_paging_model on day 1.0 -> clears foundational basics (due on day 3.0)
        q_bp = db.list_questions(node_id="basic_paging_model")[0]
        srv.call_tool(
            "learner_record_attempt",
            {
                "student_id": "alice",
                "node_id": "basic_paging_model",
                "question_id": q_bp["question_id"],
                "simulated_day": 1.0,
                "answer_text": q_bp["expected_answer"],
                "diagnosis": "GENUINE_GRASP",
                "is_placement": True,
            },
        )

        # Check due reviews on day 10.0 -> FIRe compresses multiple due basics into fewer review tasks
        due = srv.call_tool("learner_get_due_reviews", {"student_id": "alice", "current_day": 10.0})
        assert due["total_due_nodes"] >= 4
        assert due["compressed_review_count"] < due["total_due_nodes"]
        assert due["compression_ratio"] > 1.0

        # Generate Math-Academy-style unguided interleaved quiz
        quiz = srv.call_tool("learner_generate_quiz", {"student_id": "alice", "count": 4, "current_day": 10.0})
        assert quiz["item_count"] >= 3
        assert quiz["quiz_mode"] == "unguided_interleaved_no_hints"

        # Attempt history reflects recorded attempt
        hist = srv.call_tool("learner_get_attempt_history", {"student_id": "alice"})
        assert hist["count"] == 1
        assert hist["diagnosis_counts"]["GENUINE_GRASP"] == 1

        # Omitting current_day uses real calendar day (> 0, not 0.0)
        real_day_due = srv.call_tool("learner_get_due_reviews", {"student_id": "alice"})
        assert real_day_due["current_day"] > 100.0


def test_kg_list_scopes_and_export_session() -> None:
    with KnowledgeRinserDB(":memory:") as db:
        seed_memory_paging(db)
        srv = KnowledgeRinserMCPServer(db)
        listed = srv.call_tool("kg_list_scopes", {"student_id": "learner_1", "current_day": 0.0})
        assert listed["scope_count"] == 1
        assert listed["scopes"][0]["scope_id"] == SCOPE_ID
        assert listed["scopes"][0]["learner_progress"]["mastered_count"] == 0

        q_addr = db.list_questions(node_id="addr_vs_value")[0]
        srv.call_tool(
            "learner_record_attempt",
            {
                "student_id": "learner_1",
                "node_id": "addr_vs_value",
                "question_id": q_addr["question_id"],
                "answer_text": q_addr["expected_answer"],
                "diagnosis": "GENUINE_GRASP",
                "is_placement": True,
            },
        )
        exported = srv.call_tool(
            "learner_export_session",
            {"student_id": "learner_1", "scope_id": SCOPE_ID, "current_day": 0.0},
        )
        assert exported["touched_node_count"] == 1
        assert exported["mastered_nodes"][0]["node_id"] == "addr_vs_value"
        assert len(exported["abstraction_axioms"]) >= 1


def test_mcp_stdio_subprocess_end_to_end(tmp_path: Path) -> None:
    db_file = tmp_path / "mcp_e2e.db"
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "knowledge_rinser.mcp_server",
            "--db",
            str(db_file),
            "--seed-paging",
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    assert proc.stdin is not None and proc.stdout is not None

    def send_and_recv(payload: dict[str, Any]) -> dict[str, Any]:
        proc.stdin.write(json.dumps(payload) + "\n")
        proc.stdin.flush()
        line = proc.stdout.readline()
        assert line, f"Expected JSON-RPC response for {payload.get('method')}, got EOF"
        return json.loads(line)

    try:
        # 1. initialize handshake
        init_resp = send_and_recv(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "pytest-client", "version": "1.0"},
                },
            }
        )
        assert init_resp["result"]["serverInfo"]["name"] == SERVER_NAME
        assert init_resp["result"]["protocolVersion"] == "2024-11-05"

        # 2. notifications/initialized (notification: no response)
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        proc.stdin.flush()

        # 3. ping
        ping_resp = send_and_recv({"jsonrpc": "2.0", "id": 2, "method": "ping"})
        assert ping_resp["result"] == {}

        # 4. tools/list
        list_resp = send_and_recv({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
        listed_names = {t["name"] for t in list_resp["result"]["tools"]}
        assert listed_names == EXPECTED_20_TOOLS

        # 5. tools/call: kg_get_knowledge_front
        front_resp = send_and_recv(
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "kg_get_knowledge_front", "arguments": {"scope_id": SCOPE_ID}},
            }
        )
        assert front_resp["result"]["isError"] is False
        front_data = json.loads(front_resp["result"]["content"][0]["text"])
        assert front_data["coherence_audit"]["passed"] is True
        assert len(front_data["layers"]) >= 4

        # 6. tools/call: kg_upsert_edge cycle rejection must return isError=True
        cycle_resp = send_and_recv(
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {
                    "name": "kg_upsert_edge",
                    "arguments": {
                        "scope_id": SCOPE_ID,
                        "src_node_id": "basic_paging_model",
                        "dst_node_id": "addr_vs_value",
                        "edge_type": "PREREQUISITE",
                    },
                },
            }
        )
        assert cycle_resp["result"]["isError"] is True
        assert "Cycle detected" in cycle_resp["result"]["content"][0]["text"]

        # 7. tools/call: kg_upsert_kp_and_question rejects Bloom L5
        bloom_resp = send_and_recv(
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {
                    "name": "kg_upsert_kp_and_question",
                    "arguments": {
                        "kp_id": "kp_illegal",
                        "node_id": "basic_paging_model",
                        "title": "L5 illegal",
                        "bloom_level": "L5",
                    },
                },
            }
        )
        assert bloom_resp["result"]["isError"] is True
        assert "L1..L4" in bloom_resp["result"]["content"][0]["text"]

        # 8. tools/call: learner_get_next_task + learner_record_attempt (bluff catch)
        task_resp = send_and_recv(
            {
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {
                    "name": "learner_get_next_task",
                    "arguments": {"student_id": "human_1", "scope_id": SCOPE_ID, "current_day": 0.0},
                },
            }
        )
        assert task_resp["result"]["isError"] is False
        task_data = json.loads(task_resp["result"]["content"][0]["text"])
        assert task_data["task_type"] == "new_frontier"
        assert task_data["node"]["node_id"] == "addr_vs_value"

        bluff_resp = send_and_recv(
            {
                "jsonrpc": "2.0",
                "id": 8,
                "method": "tools/call",
                "params": {
                    "name": "learner_record_attempt",
                    "arguments": {
                        "student_id": "human_1",
                        "node_id": "basic_paging_model",
                        "question_id": "q_basic_paging_intro",
                        "simulated_day": 0.0,
                        "answer_text": "Virtual memory page table eliminates external fragmentation using TLB.",
                        "diagnosis": "GENUINE_GRASP",
                    },
                },
            }
        )
        assert bluff_resp["result"]["isError"] is False
        bluff_data = json.loads(bluff_resp["result"]["content"][0]["text"])
        assert bluff_data["diagnosis"] == "PARROTING"
        assert bluff_data["credit_awarded"] == 0.0
        assert bluff_data["recommended_action"] == "PERTURB_BLUFF"

        # 9. tools/call: kg_expand_floor_node rejects bedrock_tier=1
        bedrock_resp = send_and_recv(
            {
                "jsonrpc": "2.0",
                "id": 9,
                "method": "tools/call",
                "params": {
                    "name": "kg_expand_floor_node",
                    "arguments": {
                        "node_id": "addr_vs_value",
                        "sub_nodes": [{"node_id": "transistors", "title": "Transistors"}],
                    },
                },
            }
        )
        assert bedrock_resp["result"]["isError"] is True
        assert "Cannot fracture bedrock" in bedrock_resp["result"]["content"][0]["text"]

        # 10. tools/call: learner_push_or_pop_remediation + learner_get_mastery
        push_resp = send_and_recv(
            {
                "jsonrpc": "2.0",
                "id": 10,
                "method": "tools/call",
                "params": {
                    "name": "learner_push_or_pop_remediation",
                    "arguments": {
                        "action": "push",
                        "student_id": "human_1",
                        "node_id": "chunk_and_offset_split",
                        "reason": "Need bit-splitting refresher",
                    },
                },
            }
        )
        assert push_resp["result"]["isError"] is False
        push_data = json.loads(push_resp["result"]["content"][0]["text"])
        assert len(push_data["active_stack"]) == 1

        pop_resp = send_and_recv(
            {
                "jsonrpc": "2.0",
                "id": 11,
                "method": "tools/call",
                "params": {
                    "name": "learner_push_or_pop_remediation",
                    "arguments": {"action": "pop", "student_id": "human_1"},
                },
            }
        )
        assert pop_resp["result"]["isError"] is False
        pop_data = json.loads(pop_resp["result"]["content"][0]["text"])
        assert len(pop_data["active_stack"]) == 0

        # 11. tools/call: sim_run_rinse_report
        sim_resp = send_and_recv(
            {
                "jsonrpc": "2.0",
                "id": 12,
                "method": "tools/call",
                "params": {
                    "name": "sim_run_rinse_report",
                    "arguments": {"scope_id": SCOPE_ID, "include_30_day_compression": True},
                },
            }
        )
        assert sim_resp["result"]["isError"] is False
        sim_data = json.loads(sim_resp["result"]["content"][0]["text"])
        assert sim_data["all_checks_passed"] is True
    finally:
        proc.stdin.close()
        stderr_out = proc.stderr.read() if proc.stderr else ""
        rc = proc.wait(timeout=10)
        assert rc == 0, f"MCP server exited with {rc}; stderr={stderr_out}"
