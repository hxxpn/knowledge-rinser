# Holistic Knowledge Graph Extraction & Floor-Breaking Prompts

Use these templates for **Mode A** builds and **Mode C** horizon expansion and remedial bridges. They are planning artifacts. Check `describe_tool` before saving. Pass decoded objects such as `worked_example`, `rubric` and `verifier_spec` without database `_json` suffixes.

## Discovery-Driven Decomposition & Coverage

Define the outcome (Prompt 1). Discover mechanisms with `kg-researcher` (Pass A), canonicalize and connect them with `kg-connector` (Prompts 3–4), then decompose, author and challenge the bank (Passes B–D). Audit the persisted graph (Prompt 6). Revisit discovery whenever a case exposes an unexplained assumption. Use the same process for new branches and bridges.

**No quotas.** Source count, graph size, KP count, question count and word count cannot establish completeness. Keep a working coverage table: `engineering outcome → sourced claim → mechanism/invariant → plausible wrong model → discriminating observation → node/KP → practice and independent evidence → unresolved gap`. Carry rows across branches. Record justified exclusions at the scope boundary. Never use the planning table as an MCP payload.

---

## Prompt 1: 3-Zone Scope Contract & Abstraction Axioms

**Use when:** Starting a new curriculum scope from either a book/chapters (e.g., *OSTEP* Ch. 18–20, *Fundamentals of Software Architecture* Ch. 9–14, *Computer Networking: A Top-Down Approach* Ch. 3) or a topic + target scope.

```text
SYSTEM / TASK:
Define a 3-Zone Scope Contract and explicit Abstraction Axioms for:
  INPUT_SOURCE_OR_TOPIC: <book + chapters OR topic + target engineering scope>
  TARGET_OUTCOME: <what concrete engineering mechanisms the learner must hold & compare>

REQUIREMENTS:
1. Select a primary Spine Source and fill evidence gaps across roles:
   - spine (primary narrative anchor)
   - feeder (unstated foundational prerequisites)
   - spec (ground-truth RFC / ISA / formal spec)
   - contrast (alternative authority emphasizing trade-offs & failure modes)
2. Partition the domain into 3 explicit zones:
   - Zone 1 (core): all mechanisms and interactions needed to achieve the stated outcomes.
   - Zone 2 (load_bearing_basic / floor_boundary): the full prerequisite chains down to Layer-0 fundamentals.
   - Zone 3 (horizon): connected, ungraded stubs for adjacent or deeper outcomes the learner can later choose to explore.
3. State Abstraction Axioms as plain-text contracts naming the guarantee and the lower layer outside scope. Never decompose below them. Distinguish a skill the learner must demonstrate from a guarantee taken on faith.
4. Map canonical node IDs to independently learnable branches in mastery_gate.strands. Require independent evidence and cap Bloom at L4. Preserve existing scope settings on expansion.

OUTPUT FORMAT (keep zone_sketch for planning; omit it from kg_create_scope):
{
  "scope_id": "<snake_case_id>",
  "title": "<concise title>",
  "spine_source": "<primary book/chapters or canonical reference>",
  "abstraction_axioms": [
    "ax_...: <statement and guarantees>; outside scope: <lower layer>"
  ],
  "mastery_gate": {
    "min_unguided_passes": 2,
    "allow_assisted_mastery": false,
    "max_bloom": "L4",
    "require_transfer_or_trace": true,
    "strands": {"<canonical_node_id>": "<branch>"}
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

## Prompt 2: Pass A — Deep Domain & Source Discovery

**Use when:** Extracting candidate concept nodes from the triangulated sources before canonicalization.

```text
SYSTEM / TASK:
Harvest candidate concept nodes for scope <scope_id> using multi-source triangulation:
  SPINE: <spine_source>
  FEEDERS: <foundational feeders>
  SPECS: <RFCs / manuals / specs>
  CONTRASTING: <contrasting authorities>
  ABSTRACTION_AXIOMS: <paste axioms from Prompt 1>

Follow meaningful system paths end to end: initiation, normal operation, contention,
partial progress, failure, recovery and observable outcomes. Follow state, control,
ownership and timing across boundaries. Look for missing branches in the source spine.
Check normative guarantees against primary specs and versioned implementations,
including tests, code paths, design proposals and papers. Separate required behavior
from implementation choices. Record disagreement, version scope and missing evidence.

FOR EACH CANDIDATE, DISCOVER THE RELEVANT EVIDENCE:
- Facts: entities, units, state owners and contract vocabulary needed to reason.
- Causal Mechanisms: trigger -> state change -> downstream effect; explain why each link holds.
- Non-Negotiable Invariants & Violation Symptoms: what must remain true, who enforces it,
  the earliest observable violation and its downstream consequences.
- Operational Procedures: preconditions, decisions, ordering, observation and recovery steps.
- Boundary Conditions: empty/full, concurrent, delayed, interrupted or partially completed work.
- Plausible Engineer Misconceptions: a plausible shortcut, where it works and where it fails.
- False-Friend Distinctions: similar symptoms with different causes; the decisive observation.
- Cross-Mechanism Compositions: what emerges only when mechanisms interact across branches.
- Constraint Trade-Offs: which guarantee, cost or bottleneck changes under a fixed workload.
- Unfamiliar Transfer: a new setting that preserves the same governing relationship.

RETURN candidate_name, aliases, proposed zone, evidence above, implicit prerequisites
down to the axioms, and sources as {role, title, version, locator, claim} per finding.
Use exact sections or repository revision + path + symbol. Flag conjectures for research.
Keep independent mechanisms and their emergent interactions distinguishable.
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
   - Keep different causes, triggers or failure modes distinct. Link via CONTRASTS_WITH and name the decisive axis (e.g., TLB miss vs page fault: cached translation availability vs ability to complete the access).
3. SPLIT BY INDEPENDENT FAILURE, PRESERVE COMPOSITION:
   - Separate reusable mechanisms with different prerequisites or independently diagnosable failure paths. Keep closely related steps together where separating them would obscure why the mechanism works.
   - If composition creates a new failure or guarantee, preserve a synthesis KP, or a distinct interaction node when it has its own learning outcome. Link every required component. Reject wrappers that merely repeat their children.
4. ASSIGN BEDROCK & DIFFICULTY:
   - Mark axiom-adjacent floor nodes: node_role = "floor_boundary", expansion_status = "bedrock", bedrock_tier = 1. Mark expandable floor/load-bearing basics: expansion_status = "unexpanded", bedrock_tier = 0.
   - Assign positive difficulty based on prerequisite load and reasoning required. Recalibrate against rinse evidence. Never tune difficulty just to obtain implicit credit.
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
2. Trace every required branch of every node backward via PREREQUISITE to a justified Layer-0 fundamental. Include interactions, bridges and horizon stubs. An accidental zero-indegree node is an island. A known path down one branch cannot excuse a missing dependency on another.
3. Search across branches for reused operations, confusable symptoms and emergent behavior. Justify each contrast with a distinguishing condition, each encompassing weight with actual practice, and each prerequisite with what fails without it. Avoid filler links.
4. Investigate hidden difficulty jumps and missing intermediate reasoning before adding nodes. Horizon stubs may depend on learned concepts; no current core outcome may require an ungraded horizon.

OUTPUT FORMAT:
Array of edge objects ready for kg_upsert_edge, plus separate path proofs and unresolved islands for review.
```

---

## Prompt 5: Author and challenge the lesson bank

Use the Pass A evidence, canonical IDs, adjacent branches, root paths, node ceiling and axioms. Apply `references/bloom-l1-l4-rubric.md`. Repeat for every teachable node, including foundations and interaction nodes.

### Pass B — Natural KP Decomposition

- Identify what the learner must be able to explain, do, diagnose and transfer. Split KPs where mechanisms can fail independently, a prerequisite can be isolated, or simultaneous state changes overload working memory. Merge differences that are merely terminological. Test the split: could a learner understand one part while holding a plausible wrong model of the other?
- Sequence by dependency. Preserve a culminating synthesis KP when combining mechanisms yields emergent behavior. Make the integrative case independently accessible for `FAST_TRACK`. Choose `full_worked`, `faded_steps`, `guided_prompt` or `independent` according to needed support. Never force a lesson through every support label or Bloom level.
- Write a `micro_read` sized to genuine clarity. Explain the problem, mechanism, invariant, limits and observable consequences. Pair it with a `worked_example` containing a scenario, labeled subgoals with causal explanations, and a final result. Show the state diagram, timeline, pseudocode or source code path that makes the difficult transition visible. Cite specific implementations while teaching general mechanisms in language-neutral terms unless the language is requested or inherent.
- Assign `kp_id`, `node_id`, teaching-order `kp_index`, `title`, `bloom_level`, `scaffolding_level` and only the `key_prerequisites` that this step actually needs. Keep worked solutions out of learner-facing assessment prompts.

### Pass C — Question Families by Diagnostic Value (Bare-Bones & Strict)

Write **strict, bare-bones technical questions**—never fictional real-world stories (no museums, bakeries, ferries, orchards, clinics, or retail parables). State actors, sets, and timelines directly (`Nodes = {A, B, C}`, `P1, P2`, `Group G = {A, B}`, `t1, t2, t3`). Use the same question standard across regular lessons and assessments.

| Family | Evidence to demand |
| :--- | :--- |
| **Definition & Concept Identification (Non-Concrete `L1`–`L2`)** | Match a precise definition, invariant, or guarantee to its concept, or discriminate close false-friend definitions. |
| **Mechanism / Fault Classification (`L2`)** | Given a minimal formal behavior or violation, identify which concept, property, or anomaly applies. |
| **Bare-Bones Timeline / State Trace (`L2`–`L3`)** | Given explicit initial state + numbered events `t1..tk`, determine the exact resulting state, delivered set, or failing step. |
| **Counterexample / Invariant Breakdown (`L3`)** | Identify the sequence or step that violates a stated guarantee. |
| **Failure / Symptom Isolation (`L3`–`L4`)** | Determine which upstream state(s) remain consistent with an observed symptom (e.g., timeout vs. crash vs. partition) and what observation separates them. |
| **Assumption Perturbation & Trade-Offs (`L3`–`L4`)** | Change one explicit rule, ordering, or capacity bound and identify what guarantee changes or breaks. |

**Strict Formatting Rules:**
- **No forced essays on MCQs:** Multiple-choice questions (`Choose one` / `Select all that apply`) are answered by selecting the option(s). Never append `"State which option(s) hold and explain the causal mechanism"` to an MCQ, and never stack 3 open-ended elaboration essays back-to-back.
- **Atomic, non-overlapping MCQ options:** Each option must state one crisp, falsifiable claim. Never mix a wrong outcome with a half-true `"because ..."` clause where all options apply in some way.
- **Unified bank:** Placement, quizzes, milestone exams, and regular practice share the exact same `L1`–`L4` question pool.

For `kg_upsert_kp_and_question`, give each question a unique `question_id`, self-contained `prompt`, supported `question_kind`, `bloom_level` within the node ceiling and L1–L4, complete `expected_answer`, `rubric`, `verifier_spec` and `rinse_status: "draft"`. Mark genuine changed cases `is_anti_echo: true`. Include `must_demonstrate`, `parrot_traps` and `localized_gap_signals` in the rubric.

### Pass D — Adversarial Misconception & Coverage Audit

**Construct plausible incorrect mental models; if a learner holding an incorrect mental model can pass the questions by pattern-matching or arithmetic, the bank is incomplete—add a discriminating question.**

1. For each coverage row, answer as a capable engineer with the wrong assumption. Try copying the example, guessing a label, giving the right number with an inverted cause, and stringing together verifier keywords. Also try a sound explanation in unfamiliar words.
2. Find the smallest changed condition where the correct model and the mistaken one predict different behavior. Demand the discriminating observation and why it follows. Repair the prompt, rubric and verifier together; retest both models.
3. Walk the entire system across branch boundaries. Check normal operation, failure and recovery, false friends, trade-offs and unfamiliar transfer against the original outcomes. Trace each claim to a source and each tested prerequisite to instruction. Return uncovered rows to the relevant pass. Report unresolved gaps explicitly; never declare completeness from a count or simulator score.

**Worked synthesis example — buffered writes and backpressure.** A learner believes “writable means the entire queue drains.” A small successful write fits both models. Give a large queued frame, a transport accepting only a prefix, and a producer that keeps enqueueing while the peer stalls. Ask which bytes remain owned by the application, why the queue grows despite successful writes, and how pausing the producer at a high-water mark changes the failure. A sound answer preserves the unsent suffix, distinguishes readiness from completion, and traces arrival rate versus drain rate. A separate transfer case can change the sink to a bounded worker queue and ask which ownership guarantee still applies.

---

## Prompt 6: Coherence Audit & DAG Repair

**Use when:** Auditing the complete graph returned by `kg_get_knowledge_front(scope_id)` before running `sim_run_rinse_report`.

```text
SYSTEM / TASK:
Audit the persisted knowledge graph for <scope_id> against the scope outcomes and Pass D.

INPUT: <kg_get_knowledge_front, kg_get_node_detail, kg_get_prerequisites, coverage table>

CHECKLIST:
1. FLOOR CONNECTIVITY:
   - For every node show how each required chain reaches a justified Layer-0 root via PREREQUISITE. Check horizon_nodes as well as layers. Report ungrounded roots, missing dependencies and islands even when a summary audit passes.
   - Distinguish graph connectivity from learner solidity. A learner must demonstrate each required foundation and reconnect any formerly disconnected upper pass through fresh synthesis.
2. HIDDEN LEAP DETECTION:
   - Flag any PREREQUISITE edge (`src -> dst`) where (dst.difficulty - src.difficulty) > 0.60 or Bloom jumps > 1 tier without intermediate KPs.
   - Inspect the missing reasoning. Add an intermediate load_bearing_basic node or split a KP if a genuine gap exists.
3. CROSS-BRANCH COVERAGE:
   - Are false friends and alternatives linked along decisive engineering axes? Are emergent interactions taught, and ENCOMPASSING weights grounded in actual exercised skills?
4. DAG ACYCLICITY:
   - Confirm PREREQUISITE and ENCOMPASSING each individually contain zero cycles. If any near-cycle conceptual tension exists, confirm it is cleanly split into L2 operational vs L4 synthesis nodes.
5. EDC & AXIOM BOUNDARY CHECK:
   - Confirm no duplicate synonym nodes exist.
   - Confirm false friends are separated and contrasted.
   - Confirm no nodes decompose concepts below abstraction_axioms.
6. DIAGNOSTIC COVERAGE:
   - Match persisted lessons and fresh questions against the coverage table. Flag a gap if a wrong model survives, a question leaks its method, or an outcome lacks independent evidence.

OUTPUT:
- PASS/FAIL per invariant
- Exact list of kg_upsert_node / kg_upsert_edge / kg_upsert_kp_and_question repair calls needed (or "CLEAN — READY FOR MODE B RINSING").
```

---

## Prompt 7: Dynamic Floor-Breaking Autopsy & Bridge Synthesis

**Use when:** `LOST` or repeated `LOCALIZED_GAP` reveals an implicit prerequisite at the lowest unresolved step during Mode C.

```text
SYSTEM / TASK:
Perform Dynamic Floor-Breaking Error Autopsy and synthesize a minimal remedial bridge.

INPUT:
- Failed parent node: <parent_node_id> (expansion_status: <must NOT be 'bedrock'>)
- Failed KP & question: <prompt + expected_answer>
- Learner's ACTUAL wrong answer: <verbatim answer_text>
- Scope Abstraction Axioms: <paste abstraction_axioms>
- Existing floor nodes: <paste from kg_get_prerequisites>

STEP 1 — ERROR AUTOPSY (NO GUESSING, USE ACTUAL WRONG ANSWER):
- Pinpoint the exact broken mental model shown in answer_text (do NOT drop to trivial softball arithmetic unless arithmetic itself broke).
- Trace plausible missing prerequisites from the failed parent down toward a known anchor.

STEP 2 — AXIOM GUARD CHECK (HARD STOP):
- Compare each candidate micro-prerequisite against Abstraction Axioms.
- If bedrock_tier=1, expansion_status="bedrock", or a candidate crosses an axiom boundary:
  STOP immediately. Do NOT create a node for it. Output an "Axiom Restatement Script" that states the black-box contract cleanly and bridges upward.

STEP 3 — LOCATE A KNOWN ANCHOR:
- Ask a focused prediction and why it follows. Stop once the learner's explanation separates a known mechanism from the missing one.

STEP 4 — BRIDGE NODE SYNTHESIS (ONLY AFTER PROBE CONFIRMS GAP ABOVE AXIOMS):
Reuse an existing canonical node if possible. Otherwise emit a payload for `kg_expand_floor_node` with `node_id` (parent), `reason` (gap and axiom check), and `sub_nodes[]` containing `node_id`, `title`, `kps[].questions[]` and `depends_on` for known anchors. Check the result:
- Canonical `dynamic_remedial` nodes limited to the demonstrated gap, easier than the parent, bloom_ceiling <= L3.
- PREREQUISITE edge: bridge_node_id -> parent_node_id (and known_anchor -> bridge_node_id if applicable).
- ENCOMPASSING edge: parent_node_id -> bridge_node_id (weight w in (0, 1]).
- KPs sized by Pass B, with worked causal explanations, diagnostic perturbations and fresh transfer. Verify root paths, apply Pass D and rinse before use.
```

### Worked example: a TLB miss on a resident mapping
- **Wrong answer:** “The lookup missed, so the OS has to read the page from disk.”
- **Autopsy:** The learner may conflate a cached translation with the mapped data, or assume that every exception implies disk I/O. Test which inference failed.
- **Axiom check:** Assume a hardware page-table walker and a working memory interface. Their physical implementation stays outside scope.
- **Probe:** “A valid, readable mapping still points to a resident frame. Only the cached translation was evicted. What must be recovered for a read, and where can the walker find it?”
- **Bridge:** If the learner knows what a page table stores but confuses translation eviction with data eviction, connect that anchor to a bridge on independent lifetimes. After unguided mastery, revisit the parent with a resident, read-only mapping and an attempted write. Require the reason access can fail even though no disk fetch is needed.
