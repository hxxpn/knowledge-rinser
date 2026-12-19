# Knowledge Rinser

A **Math-Academy-inspired software engineering learning engine**, packaged as an **OpenCode V2 Skill** (`@knowledge-rinser`) + a zero-dependency **local SQLite MCP stdio server** (`knowledge-rinser`).

Built for deep **mental-model formation**: extract holistic, code-grounded Knowledge Graphs with explicit **Abstraction Axioms**, rinse Bloom **L1–L4** questions using **4 simulated student archetypes** (`Weak`, `Parrot`, `Normal`, `Strong`), run **Pre-Flight Frontier Placement**, enforce **Anti-Reward-Hack** mastery gates, schedule reviews with **FIRe + Spaced Repetition Compression**, and export session **flashcards (Markdown / Anki TSV)** and **recap exercise sheets**.

---

## Key Capabilities

- **Holistic Knowledge Graph in SQLite (9 tables, WAL mode):**
  - 3-Zone Scope Contract (`core`, `load_bearing_basic` / `floor_boundary`, `horizon`)
  - Explicit **Abstraction Axioms** (`bedrock_tier = 1` hard floor — never drills into transistor physics)
  - Typed DAG edges: `PREREQUISITE` (learning flow), KP-level `KEY_PREREQUISITE`, fractional `ENCOMPASSING` (FIRe credit flow), and `CONTRASTS_WITH` (comparison axes for Bloom L4 Analyze)
- **Anti-Reward-Hack Border Finder & Dynamic Floor-Breaking:**
  - 5-way diagnosis (`GENUINE_GRASP`, `PARROTING`, `LOST`, `LOCALIZED_GAP`, `SLIP`)
  - Programmatic anti-echo verifier (`required_any_groups`, `buzzword_traps`, `forbidden_misconceptions`)
  - Zero mastery credit (`0.0`) on assisted/hinted turns and caught bluffs
  - On-demand **Dynamic Floor-Breaking** (`kg_expand_floor_node`) that stops cleanly at `bedrock_tier = 1`
  - **Pre-Flight Frontier Placement** (`is_placement: true`) to clear proven basics in 1–3 turns
- **FIRe + Spaced Repetition Compression:**
  - Downward fractional implicit credit with strict **`learning_speed = ability / difficulty < 1.0` cutoff**
  - Upward failure penalty propagation & greedy encompassing review compression
- **Sandboxed 4-Archetype Simulator & Multi-Stage Rinsing:**
  - Runs `Weak`, `Parrot`, `Normal`, `Strong` + 30-day compression on an isolated in-memory SQLite clone (`sqlite3.Connection.backup`), writing back **only** `questions.rinse_status` so live graphs stay clean
- **Language-Agnostic by Default:**
  - Concepts, traces, and questions default to plain mechanisms, ASCII diagrams, and pseudocode unless a language is explicitly requested or is itself the subject
- **Mode E Wrap-Up Artifacts:**
  - Grounded session flashcards (Markdown + Anki `.tsv`) and fresh-parameter recap exercise sheets via `learner_export_session`

---

## Repository Layout

```text
knowledge-rinser/
├── SPEC.md                               # Full engineering specification
├── opencode.jsonc                        # Project-local OpenCode V2 MCP config
├── install.ps1 / install.sh              # One-command global skill installer
├── skill/                                # Canonical OpenCode V2 skill source
│   ├── SKILL.md
│   └── references/
│       ├── bloom-l1-l4-rubric.md
│       └── extraction-prompts.md
├── .opencode/skills/knowledge-rinser/    # Auto-discovered project skill mirror
├── src/knowledge_rinser/
│   ├── db.py                             # 9-table SQLite WAL KG & queries
│   ├── fire.py                           # FIRe & Spaced Repetition Compression
│   ├── border.py                         # Anti-Reward-Hack Border & Placement engine
│   ├── simulator.py                      # Sandboxed 4-archetype & 30-day simulator
│   ├── mcp_server.py                     # Pure-stdlib JSON-RPC 2.0 MCP stdio server (14 tools)
│   ├── seed_paging.py                    # Built-in Memory Paging concept-formation seed
│   └── cli.py                            # CLI: seed, front, simulate, serve
├── evals/                                # 4 multi-domain E2E MCP eval harnesses
└── tests/                                # Pytest suite (unit + real MCP stdio subprocess)
```

---

## 20 MCP Tools (`knowledge-rinser`)

*(Omit `current_day` / `simulated_day` in live human sessions to automatically track real elapsed UTC calendar days.)*

| Tool | Purpose |
| :--- | :--- |
| `kg_list_scopes` | List all scopes, counts, known human students, and cross-scope learner progress |
| `kg_search` | Keyword search across scopes, nodes, KPs, questions, and source citations |
| `kg_get_node_detail` | Fetch a single node's full details, citations, edges, KPs, and all questions |
| `kg_create_scope` | Create/update a scope with Abstraction Axioms and mastery gate |
| `kg_upsert_node` | Create/update a concept node (Bloom capped at L4) |
| `kg_upsert_edge` | Add `PREREQUISITE`, `ENCOMPASSING`, or `CONTRASTS_WITH` edge (enforces DAG acyclicity) |
| `kg_upsert_kp_and_question` | Add Knowledge Points and Bloom L1–L4 questions with `verifier_spec` |
| `kg_get_knowledge_front` | Topologically layered Knowledge Front + coherence audit |
| `kg_get_prerequisites` | Direct/recursive prerequisites, KP key prereqs, encompassing edges, axiom boundary |
| `kg_expand_floor_node` | Dynamic floor-breaking write-back (blocks expansion below `bedrock_tier = 1`) |
| `learner_upsert_student` | Create or tune a learner profile (`ability`, `forgetting_rate`, `working_memory_slots`) |
| `learner_get_due_reviews` | Cross-scope (or single-scope) daily spaced-repetition inbox with FIRe compression |
| `learner_generate_quiz` | Math-Academy-style unguided interleaved retention quiz across due/fragile/mastered nodes |
| `learner_get_attempt_history` | Inspect recent learner attempts and diagnosis breakdown |
| `learner_get_next_task` | Remediation-first → Spaced Repetition Compression → Frontier selector |
| `learner_get_mastery` | Per-node mastery, learning speed, due reviews, active remediation stack |
| `learner_record_attempt` | Anti-reward-hack grading, FIRe updates (with early-review discount), optional `is_placement` |
| `learner_push_or_pop_remediation` | Manage recursive step-back remediation stack |
| `learner_export_session` | Grounded Mode E export (mastered, FIRe-gated, misconceptions, contrast axes) |
| `sim_run_rinse_report` | Sandboxed 4-archetype rinsing + 30-day FIRe compression benchmark |

---

## Quick Start

### Run Locally (CLI & Tests)
```powershell
uv run --project . pytest -v
uv run --project . knowledge-rinser seed
uv run --project . knowledge-rinser front
uv run --project . knowledge-rinser simulate
```

### Pre-Built Curriculum Pack: Apache Kafka Internals (`curricula/kafka-internals/`)
Includes a clean, pre-rinsed SQLite curriculum DB (`kafka_internals.db`, 3.7 MB) with **12 Kafka Internals scopes** (`kafka_00`–`kafka_11`: **117 active nodes, 402 KPs, 988 rinsed questions**, plus `memory_paging`), along with the full codebase-first subsystem inventories (`inventory/`), curriculum plan, and code-vs-book discrepancy findings (`KAFKA_CURRICULUM_MAP.md`).

To reuse it immediately as your live DB:
```powershell
Copy-Item .\curricula\kafka-internals\kafka_internals.db .\data\knowledge_rinser.db
# or point KNOWLEDGE_RINSER_DB directly at ./curricula/kafka-internals/kafka_internals.db
```

### Use in OpenCode V2
- **Project-local:** Open this repository in OpenCode; `.opencode/skills/knowledge-rinser/SKILL.md` (`@knowledge-rinser`) and `opencode.jsonc` (`knowledge-rinser` MCP) load automatically.
- **Global install (available in every directory):**
  ```powershell
  pwsh -File .\install.ps1
  # macOS / Linux: ./install.sh
  ```
  Verify with `opencode mcp list` → `✓ knowledge-rinser connected`.
