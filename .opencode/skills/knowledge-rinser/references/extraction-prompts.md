# Holistic Knowledge Graph Extraction & Floor-Breaking Prompts

Use these structured prompt templates during **Mode A (Extract & Build a Knowledge Graph)** and **Mode C Step 5 (Dynamic Floor-Breaking)**. Every output maps directly onto the 9 SQLite tables and 12 MCP tools of `knowledge-rinser`.

---

## Prompt 1: 3-Zone Scope Contract & Abstraction Axioms

**Use when:** Starting a new curriculum scope from either a book/chapters (e.g., *OSTEP* Ch. 18–20, *Fundamentals of Software Architecture* Ch. 9–14, *Computer Networking: A Top-Down Approach* Ch. 3) or a topic + target scope.

```text
SYSTEM / TASK:
Define a 3-Zone Scope Contract and explicit Abstraction Axioms for:
  INPUT_SOURCE_OR_TOPIC: <book + chapters OR topic + target engineering scope>
  TARGET_OUTCOME: <what concrete engineering mechanisms the learner must hold & compare>

REQUIREMENTS:
1. Select a primary Spine Source plus 1-3 supporting sources across roles:
   - spine (primary narrative anchor)
   - feeder (unstated foundational prerequisites)
   - spec (ground-truth RFC / ISA / formal spec)
   - contrast (alternative authority emphasizing trade-offs & failure modes)
2. Partition the domain into 3 explicit zones:
   - Zone 1 (core): 4-10 primary mastery targets (Bloom ceiling L3 or L4).
   - Zone 2 (load_bearing_basic / floor_boundary): 2-5 prerequisites directly required to hold Zone 1 cleanly.
   - Zone 3 (horizon): 2-4 adjacent/advanced topics intentionally OUT of mastery scope (used only for CONTRASTS_WITH boundaries).
3. Author 2-4 Abstraction Axioms ("Leaps of Faith"):
   - Each axiom MUST specify: axiom_id, statement, guarantees[], out_of_scope_boundary.
   - Everything below out_of_scope_boundary is a hard stopping wall (never decompose further).
4. Set mastery_gate_json with allow_assisted_mastery: false, min_unguided_passes: 2, and max_bloom: "L4".
5. Pass abstraction_axioms as an array of clear plain-text contract strings (each naming what is taken on faith AND what lower layer is explicitly out of scope) matching kg_create_scope.

OUTPUT FORMAT (JSON ready for kg_create_scope):
{
  "scope_id": "<snake_case_id>",
  "title": "<concise title>",
  "spine_source": "<primary book/chapters or canonical reference>",
  "abstraction_axioms": [
    {
      "axiom_id": "ax_...",
      "statement": "...",
      "guarantees": ["..."],
      "out_of_scope_boundary": "..."
    }
  ],
  "mastery_gate": {
    "min_unguided_passes": 2,
    "allow_assisted_mastery": false,
    "max_bloom": "L4",
    "require_anti_echo_perturbation": true
  },
  "zone_sketch": {
    "core": ["..."],
    "load_bearing_basic_and_floor": ["..."],
    "horizon": ["..."]
  }
}
```

### Worked Example Output (Memory Paging)
- `scope_id`: `os_memory_paging_v1`
- `spine_source`: `OSTEP Ch. 18-20 (Paging, TLBs, Smaller Tables)`
- `abstraction_axioms`:
  - `ax_flat_ram`: Physical RAM is a flat array of numbered 1-byte slots; DRAM physics, capacitors, and transistors are out of scope.
  - `ax_cpu_mmu_atomicity`: CPU emits virtual addresses and MMU intercepts them before RAM; pipeline microarchitecture and silicon timing are out of scope.
  - `ax_binary_arithmetic`: Unsigned fixed-width integers support exact bit slicing via shift/mask; ALU gate circuits are out of scope.

---

## Prompt 2: Multi-Source Knowledge Front Harvest

**Use when:** Extracting candidate concept nodes from the triangulated sources before canonicalization.

```text
SYSTEM / TASK:
Harvest candidate concept nodes for scope <scope_id> using multi-source triangulation:
  SPINE: <spine_source>
  FEEDERS: <foundational feeders>
  SPECS: <RFCs / manuals / specs>
  CONTRASTING: <contrasting authorities>
  ABSTRACTION_AXIOMS: <paste axioms from Prompt 1>

FOR EACH CANDIDATE CONCEPT, EXTRACT:
- candidate_name & aliases seen across sources
- operational_mental_model: 2-3 crisp sentences describing HOW the mechanism works in state/time/space (NO vague textbook slogans)
- failure_modes: 1-3 concrete ways this mechanism breaks or degrades
- adjacent_contrasts: concepts learners commonly confuse this with (false friends or competing designs)
- implicit_prerequisites: lower-level skills the spine assumes without teaching (stop at ABSTRACTION_AXIOMS!)
- sources: array of {role, title, locator, claim} (GROUNDED_IN provenance)
- proposed_zone: core | load_bearing_basic | floor_boundary | horizon

HARD CONSTRAINTS:
- Do NOT create concepts below any Abstraction Axiom.
- Flag any concept that spans > 1 major mechanism so Prompt 3 can split it.
```

---

## Prompt 3: EDC Canonicalization & False-Friend Disambiguation

**Use when:** Turning raw harvested candidates into clean, canonical `nodes` and `CONTRASTS_WITH` pairs.

```text
SYSTEM / TASK:
Run EDC (Extract -> Define -> Canonicalize) on the harvested candidates for <scope_id>.

RULES:
1. MERGE TRUE SYNONYMS:
   - Collapse naming variants referring to the exact same operational mechanism into one canonical snake_case node_id.
   - Record merged aliases in mental_model_notes (e.g., "Also called physical frame / page frame").
2. PRESERVE FALSE FRIENDS (NEVER MERGE):
   - If two terms sound similar or co-occur but have DIFFERENT causes, triggers, or failure modes (e.g., TLB Miss vs Page Fault; Internal vs External Fragmentation; Flow Control vs Congestion Control; Concurrency vs Parallelism), keep them distinct OR explicitly model both and emit a CONTRASTS_WITH edge naming the exact comparison axis.
3. SPLIT OVERLOADED NODES:
   - If a candidate requires > 4 Knowledge Points to teach cleanly, split it into cohesive sibling/chained nodes (e.g., split "Paging" into single_level_paging, page_table_entry_bits, tlb_translation_cache, multi_level_page_tables).
4. ASSIGN BEDROCK & DIFFICULTY:
   - Mark axiom-adjacent floor nodes: node_role = "floor_boundary", expansion_status = "bedrock", bedrock_tier = 1. Mark expandable floor/load-bearing basics: expansion_status = "unexpanded", bedrock_tier = 0.
   - Assign difficulty > 0.0 calibrated to Normal learner = 1.00 and Weak learner = 0.35 (recommended range: 0.30–0.50 basics/floor -> 0.55–0.90 core -> 1.05–1.25 horizon, so Normal compresses via FIRe while Weak triggers the learning_speed < 1.0 explicit-review gate).
   - Assign bloom_ceiling in {L1, L2, L3, L4} (NEVER L5 or L6).
   - Pass sources as concise citation strings matching kg_upsert_node (e.g., "OSTEP Ch. 18 (spine): linear page tables").

OUTPUT FORMAT:
1. canonical_nodes[] (exact fields for kg_upsert_node)
2. merged_synonyms_log[] (alias -> canonical_node_id)
3. false_friend_contrasts[] ({src_node_id, dst_node_id, edge_type: "CONTRASTS_WITH", weight: 1.0, axis_or_note})
```

---

## Prompt 4: Prerequisite, Key-Prerequisite & Encompassing Topology Builder

**Use when:** Connecting canonical nodes via `PREREQUISITE`, `ENCOMPASSING`, and `CONTRASTS_WITH` edges prior to KP authoring.

```text
SYSTEM / TASK:
Build the directed dependency and encompassing topology for <scope_id>.

DIRECTION CONTRACT (STRICT):
- PREREQUISITE: src_node_id IS A PREREQUISITE OF dst_node_id (src = foundational concept, dst = higher dependent concept).
- ENCOMPASSING: src_node_id ENCOMPASSES dst_node_id with fractional weight w in (0, 1] (src = advanced concept, dst = simpler encompassed skill; FIRe credit flows src -> dst).
- CONTRASTS_WITH: links adjacent/competing/false-friend concepts with a concrete comparison axis in axis_or_note.

ENCOMPASSING WEIGHT CALIBRATION GUIDE:
- w = 0.70 - 0.90: Practicing src exercises almost the entirety of dst on every problem.
- w = 0.45 - 0.65: Practicing src substantially exercises core operations of dst (e.g., multi_level_page_tables -> single_level_paging = 0.60).
- w = 0.20 - 0.40: Practicing src lightly touches a reusable sub-skill of dst (e.g., multi_level_page_tables -> bit_slicing_powers_of_two = 0.35).
- Do NOT create ENCOMPASSING edges with w < 0.15 (noise below FIRe pruning floor).

VERIFY BEFORE EMITTING:
1. PREREQUISITE and ENCOMPASSING each individually have ZERO cycles (strict DAGs).
2. Every core node is reachable from at least one floor_boundary / load_bearing_basic / bedrock node via PREREQUISITE paths.
3. Every core node has >= 1 CONTRASTS_WITH edge.
4. No PREREQUISITE edge jumps > 0.60 difficulty without an intermediate node.

OUTPUT FORMAT:
Array of edge objects ready for kg_upsert_edge.
```

---

## Prompt 5: 10x Fine Scaffolding Lesson & KP Generator

**Use when:** Expanding each `core`, `load_bearing_basic`, or `floor_boundary` node into 3–4 Knowledge Points and Bloom L1–L4 questions (`kg_upsert_kp_and_question`).

```text
SYSTEM / TASK:
Author a 10x fine-scaffolding lesson for node <node_id> in <scope_id>.
Reference references/bloom-l1-l4-rubric.md strictly.

CONTEXT:
- Node summary & mental_model_notes: <paste>
- Prerequisites: <paste>
- Contrasts_with neighbors: <paste>
- bloom_ceiling: <L1|L2|L3|L4>
- Abstraction Axioms: <paste>

LESSON STRUCTURE (EXACTLY 3 OR 4 KPs):
- KP 1 (L1 or L2, scaffolding_level: "full_worked"): Build the core mental picture & invariant.
- KP 2 (L2, scaffolding_level: "faded_steps"): Concrete trace / ASCII visual / language-agnostic pseudocode execution (use a specific language ONLY if explicitly specified by the user).
- KP 3 (L3, scaffolding_level: "guided_prompt"): Full parameter application or fault handling.
- KP 4 (L4 if bloom_ceiling == L4 else L3, scaffolding_level: "independent"): Bug diagnosis or constraint-bound comparison along a CONTRASTS_WITH axis.

FOR EACH KP, AUTHOR:
1. micro_read: 60-120 words, crisp, operational, zero fluff.
2. worked_example_json: {scenario, subgoals: [{label, explanation, trace}], code_snippet, code_lang, final_result}.
   - Use subgoal labels explicitly ("Subgoal 1: ...", "Subgoal 2: ...").
   - Default to language-agnostic pseudocode (code_lang: "pseudocode") + compact ASCII state diagrams. NEVER introduce language-specific stdlib trivia (e.g., Python hash(), bisect_left, Java hashCode) unless the user explicitly asked for that language.
3. key_prerequisites_json: specific prerequisite node_id(s) this exact KP depends on.
4. 2-3 Questions per KP:
   - At least 1 initial check (intro_probe / trace / fill_in / apply / analyze).
   - At least 1 anti-echo perturbation (question_kind: "perturbation", is_anti_echo: 1) that shifts parameters, injects a fault, or tests a false-friend distinction.
   - At least 1 clean unguided transfer question (question_kind: "transfer", is_anti_echo: 1) reserved for post-hint re-verification or remediation return.
   - Every question MUST include complete expected_answer, rubric_json (with parrot_traps & localized_gap_signals), verifier_spec_json, and rinse_status: "draft".

HARD CONSTRAINTS:
- NEVER exceed node.bloom_ceiling or L4.
- NEVER introduce > 2 novel variables/concepts simultaneously in a single KP (protect Weak archetype working_memory_slots = 2).
- ALWAYS keep questions & traces language-agnostic unless a target language was explicitly specified by the user or is the subject itself.
- Verify all arithmetic and state traces by hand before emitting.
```

---

## Prompt 6: Coherence Audit & DAG Repair

**Use when:** Auditing the complete graph returned by `kg_get_knowledge_front(scope_id)` before running `sim_run_rinse_report`.

```text
SYSTEM / TASK:
Audit the persisted knowledge graph for <scope_id> against all 5 Coherence Invariants.

INPUT: <JSON output of kg_get_knowledge_front>

CHECKLIST:
1. FLOOR CONNECTIVITY:
   - Is every `core` node reachable along directed PREREQUISITE paths starting from `floor_boundary`, `load_bearing_basic`, or `bedrock`?
   - List any disconnected or orphan nodes.
2. HIDDEN LEAP DETECTION:
   - Flag any PREREQUISITE edge (`src -> dst`) where (dst.difficulty - src.difficulty) > 0.60 or Bloom jumps > 1 tier without intermediate KPs.
   - Propose an intermediate `load_bearing_basic` node or finer KP split.
3. TRADE-OFF SYMMETRY:
   - Does every `core` node have >= 1 `CONTRASTS_WITH` edge with a concrete engineering axis (not generic "pros and cons")?
4. DAG ACYCLICITY:
   - Confirm PREREQUISITE and ENCOMPASSING each individually contain zero cycles. If any near-cycle conceptual tension exists, confirm it is cleanly split into L2 operational vs L4 synthesis nodes.
5. EDC & AXIOM BOUNDARY CHECK:
   - Confirm no duplicate synonym nodes exist.
   - Confirm false friends are separated and contrasted.
   - Confirm ZERO nodes decompose concepts below scopes.abstraction_axioms_json.

OUTPUT:
- PASS/FAIL per invariant
- Exact list of kg_upsert_node / kg_upsert_edge / kg_upsert_kp_and_question repair calls needed (or "CLEAN — READY FOR MODE B RINSING").
```

---

## Prompt 7: Dynamic Floor-Breaking Autopsy & Bridge Synthesis

**Use when:** A learner gets `LOST` (or repeated `LOCALIZED_GAP`) on KP 1 of a `floor_boundary` or `load_bearing_basic` node during Mode C tutoring.

```text
SYSTEM / TASK:
Perform Dynamic Floor-Breaking Error Autopsy and synthesize a minimal remedial bridge.

INPUT:
- Failed parent node: <parent_node_id> (expansion_status: <must NOT be 'bedrock'>)
- Failed KP & question: <prompt + expected_answer>
- Learner's ACTUAL wrong answer: <verbatim answer_text>
- Scope Abstraction Axioms: <paste scopes.abstraction_axioms_json>
- Existing floor nodes: <paste from kg_get_prerequisites>

STEP 1 — ERROR AUTOPSY (NO GUESSING, USE ACTUAL WRONG ANSWER):
- Pinpoint the exact broken mental model shown in answer_text (do NOT drop to trivial softball arithmetic unless arithmetic itself broke).
- List 1-3 candidate implicit micro-prerequisites ordered from highest (closest to parent_node_id) to lowest.

STEP 2 — AXIOM GUARD CHECK (HARD STOP):
- Compare each candidate micro-prerequisite against Abstraction Axioms.
- If a candidate falls inside any axiom's `out_of_scope_boundary`:
  STOP immediately. Do NOT create a node for it. Output an "Axiom Restatement Script" that states the black-box contract cleanly and bridges upward.

STEP 3 — FAST BINARY PROBE PLAN (TO LOCATE KNOWN ANCHOR):
- Write 1-2 ultra-short (<30 sec), concrete binary probes to test the candidate chain and identify the learner's Known Anchor.

STEP 4 — BRIDGE NODE SYNTHESIS (ONLY AFTER PROBE CONFIRMS GAP ABOVE AXIOMS):
Emit a minimal payload for `kg_expand_floor_node`:
- 1 (at most 2) canonicalized `dynamic_remedial` node(s), difficulty <= parent.difficulty - 0.15, bloom_ceiling <= L3.
- PREREQUISITE edge: bridge_node_id -> parent_node_id (and known_anchor -> bridge_node_id if applicable).
- ENCOMPASSING edge: parent_node_id -> bridge_node_id (weight w in (0, 1]).
- 2-3 crisp KPs (micro_read + worked_example + anti-echo trace + fresh transfer question) targeting the exact broken sub-skill.
- Explicit `axiom_check_note` proving the bridge stays strictly above all Abstraction Axioms.
```

### Worked Example (Dynamic Floor-Breaking on `bit_slicing_powers_of_two` / `single_level_paging`)
- **Wrong Answer on 24-bit VA / 2 KiB pages:** *"24 bits divided by 2 KiB is 12 pages."*
- **Autopsy:** Learner treated address bit width (`24`) as a byte count instead of an exponent (`2^24` addressable bytes).
- **Axiom Check:** Address cardinality (`N` bits index `2^N` distinct byte slots) is strictly **above** `ax_flat_ram` and `ax_binary_arithmetic` (does not touch transistors/gates) → safe to expand!
- **Binary Probe:** *"If a street only uses 3 binary digits (`000` through `111`) for house numbers, how many unique houses can it number?"*
  - If learner answers `8` (`2^3`), **Known Anchor** = small binary counting; gap is scaling to KiB/MiB powers of two (`2^10 = 1 KiB`, `2^20 = 1 MiB`) → synthesize single bridge node `address_space_powers_of_two` (`node_role: "dynamic_remedial"`, `difficulty: 0.55`, `bloom_ceiling: "L2"`), push onto `remediation_stack`, remediate, pop, and re-test `single_level_paging` with a fresh 20-bit / 4 KiB transfer question!
