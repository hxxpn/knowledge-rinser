# Source to Lesson Preview — Default Sol + Neon Pipeline

Use the Knowledge Rinser repository as the working directory. Python commands prepare numbered source shards and compile/audit lesson drafts; OpenCode orchestrates the specialized subagents between them.

---

## Default Role Assignment & Capability-Tier Fallbacks

Always separate mechanical sentence indexing from high-reasoning graph synthesis, question authoring, and adversarial verification. **Never collapse these roles into a single monolithic pass.**

| Stage | Subagent / Tool | Capability Tier | Default Model | Fallback Order (When Default Is Unavailable) |
| :--- | :--- | :--- | :--- | :--- |
| **Stage 0: Shard Prep** | `knowledge_rinser.extract` | Deterministic Python | — | — |
| **Stage 1: Shard Lexer** | `kg-parser` *(3–6 parallel)* | **Faster Tier (`#medium` floor)** | `github-copilot/gpt-6.2-sol#medium` | `gpt-6.1-sol#medium` → `gpt-6-sol#medium` → `gemini-4-neon#medium` → `gpt-6.1-terra#medium` → `mai-code-2#medium` → `gpt-6-luna#medium` |
| **Stage 2: Rinsing & DAG** | `kg-connector` + `kg-researcher` | **Higher-Reasoning Tier (Neon)** | `github-copilot/gemini-4-neon#high` | `gemini-4-carbon#high` → `gpt-6.2-sol#high` → `gpt-6.1-sol#high` → `gpt-6-sol#high` |
| **Stage 3: Lesson & Q Author** | `kg-author` *(3–6 parallel)* | **Higher-Reasoning Tier (Sol)** | `github-copilot/gpt-6.2-sol#high` | `gpt-6.1-sol#high` → `gpt-6-sol#high` → `gemini-4-neon#high` → `gemini-4-carbon#high` → `gpt-5.6-sol#high` |
| **Stage 4: Psychometric Gate** | `preview.py` + `tools.classify` | **Deterministic + Classifier** | Python + `tools.classify` | Faster-Tier (`#medium`) batch screen if `tools.classify` is unavailable |
| **Stage 5: Surgical Auditor** | `kg-auditor` *(flagged items only)* | **Higher-Reasoning Tier** | `github-copilot/gemini-4-carbon#high` | `gpt-6.2-sol#high` → `gemini-4-neon#high` → `gpt-6.1-sol#high` *(`gpt-6.3-astra#high` only on disputed edge cases)* |

### Model Availability & Restriction Rules
1. Each agent in `.opencode/agents/*.md` preconfigures its default model. Omit `model` when calling `subagent(...)` unless remapping an unavailable model or fulfilling an explicit user model request.
2. If a configured model is unavailable, query `tools.opencode.models` (filtering to `github-copilot` first) and map **Faster-Tier roles** (`kg-parser` at `#medium`) and **Higher-Reasoning roles** (`kg-connector`, `kg-researcher`, `kg-author`, `kg-auditor` at `#high`) to the non-Anthropic fallback chains above—keeping the exact same 5-stage role configuration and file contracts.
3. **Hard Bans (`Anthropic/Claude`, `hydrogen`, `#low`):** Never use or recommend any **Anthropic / Claude** model (`anthropic/*`, `github-copilot/claude-*`, Opus, Sonnet, Haiku), never use `gemini-4-hydrogen`, and never use `#low` on any role (`#medium` is the minimum reasoning floor). Avoid internal priority-latency `-fast` SKUs (e.g., `gpt-5.6-sol-fast`) and `#max` variants unless explicitly requested.

---

## Step-by-Step Pipeline Execution

### Stage 0 — Prepare Source Shards & Scope Contract
1. Identify the source, version, chapter/file boundaries, and learner baseline (**default: `tabula rasa` ordinary English only**). Inspect the PDF outline and verify inclusive 1-based page bounds against page text.
2. Split into 3–6 numbered shards:
   - **PDF:** `uv run --locked --with pypdf python -m knowledge_rinser.extract SOURCE.pdf staging/RUN --start FIRST --end LAST --breaks ...`
   - **Source code / UTF-8 text:** omit `--with pypdf`; units map to 1-based line numbers.
   - Keep raw extracted source text private inside `staging/`.
3. Write `source.json` (`{"scope": "...", "title": "...", "source": "...", "roots": [...], "require_coverage": true}`) and a concise `contract.md` specifying shared primary IDs and domain scope.

### Stage 1 — Parallel Sentence Indexing (`kg-parser` · Faster Tier)
1. Launch one `kg-parser` subagent per shard (`1..K`) in parallel in **default `index-only` mode** (`<N>.index.json` only—zero lesson or question writing).
2. Each worker extracts context-scoped noun phrases (`java_nio_selector` vs. `css_selector`), `[subject_id, verb_with_condition, object_id, unit_id]` action triples, and justified `ignored` entries accounting for **100%** of integer units in its shard.

### Stage 2 — Recursive Tabula-Rasa Rinsing & DAG Grouping (`kg-connector` + `kg-researcher` · Neon `#high`)
1. Run `kg-connector` (paired with `kg-researcher` whenever source claims are version-specific, underspecified, or potentially outdated) over all `<N>.index.json` files:
   - Separate descriptive **actions** (*"consumer fetches messages"*) from pedagogical **prerequisites** (*"understand a network request before a fetch"*).
   - Recursively inspect every definition for unfamiliar nouns/verbs; explain inline or synthesize plain-English foundation concepts in `0.index.json` until only the agreed baseline (`tabula rasa` English) remains.
   - Verify primary-source accuracy (e.g., per-partition vs. global order, leader failover vs. replica placement reassignment, directional schema compatibility, ungrounded tool names).
   - Group closely coupled sub-terms into coherent lesson anchors (`id` + `covers`) so Stage 3 produces focused lessons rather than dozens of repetitive micro-lessons. Confirm zero cycles in both term and lesson DAGs.

### Stage 3 — Lesson & Causal Question Authoring (`kg-author` · Sol `#high`)
1. Launch `kg-author` subagents in parallel (one per shard `0..K`) reading the Neon-rinsed `<N>.index.json` (plus earlier indices) and writing `<N>.lessons.json`.
2. Enforce **bare-bones, strict technical authoring** with anti-guessing discipline:
   - **Zero Story-Problem Fiction:** Never invent real-world story wrappers (no museums, bakeries, cafés, ferries, orchards, clinics, or theater lamps). Use direct technical notation (`Nodes = {A, B, C}`, `Group G = {A, B}`, `P1, P2`, `Broker 1`, `t1, t2, t3`)—even on `tabula rasa` foundations, define technical terms in plain English and use bare symbols (`List L`, `Sender S -> Receiver R`).
   - **Include Non-Concrete Concept/Definition Questions + Crisp Traces:** Cover `L1`–`L2` non-concrete definition & concept identification, `L2`–`L3` bare-bones timeline/state traces, and `L3`–`L4` fault/rule perturbations (`tests` covering every owned term and incoming prerequisite link). Assessments and regular practice share the exact same questions.
   - **No Forced Essays on MCQs & Atomic Options:** Choice questions are answered strictly by selecting options—never append `"explain why"` / `"explain the causal mechanism"` to an MCQ, never stack 3 open-ended elaboration essays in a row, and keep each option atomic and non-overlapping (never bundle a wrong outcome with a partially true `"because ..."` clause).
   - **Anti-Guessing Discipline:** Match option lengths (`len(true) <= 1.12 * median(false)`), vary multi-select cardinality (`1..N-1` true options—never lock every 4-option item to `2` true), balance conditional hedges (`can/may/if`) and avoid absolutist strawmen (`always/never/automatically`), keep stems 100% standalone (never cite `"the chapter"` or `"the stated rule"` without stating it), and introduce zero unexplained jargon.

### Stage 4 — Deterministic Psychometric Gate & Fast Jargon Screen
1. Run `uv run --locked python -m knowledge_rinser.preview FOLDER staging/RUN/manifest.json staging/NEW-PREVIEW` (pass `--strict-psychometrics` when gating a new run).
2. Inspect `book["psychometrics"]` and `coverage.md` for flagged question refs (`STORY_WRAPPER`, `FORCED_ESSAY_ON_MCQ`, `LONGEST_TRUE_OPTION`, `CARDINALITY_LOCK`, `ABSOLUTIST_DISTRACTOR`, `HEDGE_GIVEAWAY`, `NON_STANDALONE_STEM`).
3. Run `tools.classify` in parallel across lesson stems/intros to flag any remaining unexplained technical jargon relative to the audience baseline.

### Stage 5 — Surgical Adversarial Audit & Distractor Repair (`kg-auditor` · Carbon `#high`)
1. Send **only the flagged items** from Stage 4 to `kg-auditor` (rather than regenerating clean items).
2. `kg-auditor` blind-solves each flagged stem against the source units before reading the key, repairs any broken/underspecified keys or material errors, equalizes distractor lengths/qualifiers into genuine misconception peers, and prunes redundant intra-lesson duplicates while preserving `tests` link coverage.
3. Re-compile into a fresh preview directory (`staging/NEW-PREVIEW-V2`) and serve `web/` locally on loopback (`127.0.0.1`) for review. Keep draft previews isolated from the live learner SQLite database until explicitly authorized.
4. **Silent Quality Gates:** Run Stages 1–5 silently behind the scenes—do not print internal gate logs, test counts, or subagent markers unless the user explicitly asked for a QA audit. Once ready, proceed directly to tutoring (or share the preview link cleanly).
