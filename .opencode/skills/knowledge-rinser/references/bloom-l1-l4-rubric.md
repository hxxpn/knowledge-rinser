# Bloom L1–L4 Authoring, Diagnosis and Rinsing Rubric

Use this reference for every question, worked example, grading decision and review artifact. The central test is whether a learner can **explain an observable consequence of a mechanism under the stated conditions**. A concise answer can demonstrate deep understanding.

## 1. Bare-bones strictness, question spectrum, and unified assessments

Stay within the node's `bloom_ceiling` and **Bloom L1–L4** (Remember, Understand, Apply, Analyze). Never write unbounded L5 (*Evaluate*) or open-ended L6 (*Create*) tasks.

1. **Bare-bones and strict (ban story-problem fiction).** Never disguise technical concepts inside cute real-world stories, venues, or metaphors (no museums, Atrium/Balcony/Store displays, bakeries, ferries, orchards, garden centers, theater lamps, or retail parables). State actors, sets, state variables, rules, and steps directly (`Nodes = {A, B, C}`, `Group G = {A, B}`, `P1, P2`, `x = 10`, numbered events `t1, t2, t3`). Every element and interaction must be immediately legible without decoding narrative prose.
2. **Include both non-concrete conceptual checks and bare-bones traces.** A complete bank includes:
   - **Non-concrete definition & concept identification (`L1`–`L2`):** Given a precise operational definition, invariant, or guarantee, identify the matching concept—or given a concept (`multicast` vs. `broadcast`, `clock skew` vs. `clock drift`), select the exact rule that defines it.
   - **Concept / fault classification (`L2`):** Given a stripped-down state transition or violation, identify which concept or pathology occurred (e.g., lost update, network partition, stale read).
   - **Bare-bones event/state traces (`L2`–`L3`):** Given explicit initial state and numbered events `t1..tk`, determine the exact delivered set, state value, or failing step.
   - **Rule perturbations & bounded comparisons (`L3`–`L4`):** Change one explicit rule or ordering and determine what guarantee changes or breaks.
3. **Never tack essay demands onto multiple-choice questions; keep options atomic.**
   - Multiple-choice questions (`Choose one` or `Select all that apply`) are answered by **selecting the option(s)**—never append `"State which option(s) hold and explain the causal mechanism"` to an MCQ, and never stack repeated open-ended prose elaborations back-to-back.
   - Each MCQ option must state **one crisp, atomic, non-overlapping claim** (e.g., `B receives m2 only`). Never bundle an outcome with a partially true `"because ..."` clause that makes multiple options half-applicable.
4. **Assessments and regular practice share the exact same questions.** Placement, quizzes, milestone exams, and regular lesson practice draw from the exact same `L1`–`L4` question pool and formats. Assessments differ only in withholding teaching, hints, and feedback until submission.

| Reject | Rewrite (Bare-Bones & Strict) | Why the rewrite works |
| :--- | :--- | :--- |
| Story wrapper + mushy options + forced MCQ essay: *“A museum sends notices to Atrium, Balcony, and Store… Which statements explain the deliveries? (Select all that apply and explain the causal mechanism.) 1. Store gets just the test because… 2. Balcony gets both notices because reception returns…”* | `Nodes = {A, B, C}`, `Group G = {A, B}`. Delivery reaches only target nodes reachable at send time (no buffering/forwarding). `t1`: `broadcast(m1)` while `reachable = {A, C}`. `t2`: `B` joins (`reachable = {A, B, C}`). `t3`: `multicast(G, m2)`. Which messages has `B` received after `t3`? `1. None` `2. m1 only` `3. m2 only` `4. m1 and m2` | Zero story noise; actors, group membership, and timeline are scannable in 3 seconds; options are mutually exclusive and unambiguous (`3`). |
| Unbounded L5/L6 essay: *“Which architecture is best?”* / *“Invent a queueing system.”* | Queue capacity `K` is full, consumer `C` is stalled, producer `P` cannot block. Which guarantee is preserved under `drop-newest` vs. `drop-oldest`? (4 crisp options or 1–2 sentence contrast) | Bounded, strict comparison of two defined policies against an explicit constraint. |

**Language-agnostic default:** Use direct state notation, timelines, and pseudocode (`code_lang: "pseudocode"` or `""`) unless a specific language is requested or inherent to the subject.

## 2. Level-by-level authoring rubric

### L1 — Definition & concept identification (non-concrete)

- **Kinds:** `intro_probe`, `fill_in`. Match an exact operational definition, invariant, or property to its concept, or select the exact definition of a named concept against close false friends.
- **Example:** “Which property defines *clock skew* between two machines `A` and `B`?\n1. `|C_A(t) - C_B(t)|` at a single instant `t`.\n2. Rate `dC_A / dt` relative to reference time.\n3. Round-trip message delay between `A` and `B`.”

### L2 — Concept classification & single-transition trace

- **Kinds:** `intro_probe`, `trace`, `fill_in`, `perturbation`. Identify which concept or failure mode a minimal specification exhibits, or trace one state transition under an explicit rule.
- **Example:** “`P1` and `P2` both read `x = 10`, compute `x - 1`, and write `SET 9` to shared store `S` (`S` overwrites `x` with each message's value). Final `x = 9` instead of `8`. Which anomaly occurred?\n1. Lost update\n2. Network partition\n3. Clock drift\n4. Deadlock”

### L3 — Multi-step timeline trace & rule application

- **Kinds:** `trace`, `apply`, `transfer`, `perturbation`. Trace an explicit sequence of events `t1..tk` across components or apply an invariant when a boundary condition triggers.
- **Example:** “Byte stream `S` accepts prefixes without buffering unsent bytes. `P` calls `write(ABCDE)` -> returns `2` (`AB` accepted). Next `write` blocks (`0` accepted). When `S` becomes writable again, what slice must `P` pass, and what happens to the stream if `P` passes `ABCDE` again?”

### L4 — Fault isolation, assumption perturbation & bounded trade-offs

- **Kinds:** `analyze`, `perturbation`, `transfer`. Change one ordering/fault assumption (`commit offset before side effect` vs. `after side effect`), isolate the earliest broken invariant from observations, or contrast two defined mechanisms under stated constraints. Keep prompts bare-bones and answers concise.

## 3. Grading metadata and verifier limits

Author `expected_answer`, `rubric` and `verifier_spec` together. These are decoded MCP fields; the corresponding stored structures may be named `rubric_json` and `verifier_spec_json`. Keep all three hidden during assessment. Check `describe_tool` for the current schema.

### Worked example: distinguishing a cache miss from a page fault

**Prompt:** “A read misses in the TLB. The hardware walker finds a valid, resident, read-only mapping. No other faults occur. Explain how the read completes. Immediately afterward the same process attempts a write to that page with unchanged permissions. What happens and why?”

```json
{
  "expected_answer": "The walker gets the translation from the page table; the frame is already resident. The read succeeds because the mapping allows reads. The write faults because the mapping denies writes even when the translation is cached.",
  "rubric": {
    "must_demonstrate": [
      "An absent cached translation can be recovered from the page table; the frame already exists in memory.",
      "The read is permitted, so this miss alone causes no access fault.",
      "The write violates the mapping's permission even if translation lookup now hits."
    ],
    "parrot_traps": [
      "Lists miss, hit and fault without relating them to this access.",
      "Predicts the correct outcomes but claims the first miss necessarily fetched data from disk."
    ],
    "localized_gap_signals": [
      "Explains the walk correctly but assumes a cached translation bypasses write permission.",
      "Correctly identifies the denied store but confuses translation eviction with loss of residency."
    ]
  },
  "verifier_spec": {
    "required_any_groups": [
      ["page table", "page-table", "pte", "walker"],
      ["read succeeds", "read completes", "read is permitted", "load succeeds"],
      ["write faults", "write fails", "store traps", "protection fault", "write is denied"],
      ["denies writes", "read-only", "not writable", "permission"]
    ],
    "buzzword_traps": ["virtual memory", "locality of reference"],
    "forbidden_misconceptions": ["every tlb miss requires disk io", "a hit bypasses permissions"]
  }
}
```

- `must_demonstrate` lists essential causal links and acceptable evidence. Include relevant boundary conditions, the decisive contrast and where an explanation can fail independently. Do not require the reference answer's phrasing.
- For **multiple-choice** questions, set `required_any_groups` to match the selected correct option identifier(s) or exact option text, put wrong option identifiers in `forbidden_misconceptions`, and leave `min_words: 0` so valid option selections are never rejected for brevity.
- For **short written** questions, `required_any_groups` checks key technical terms/outcomes with realistic paraphrases. Never require the reference answer's exact phrasing.
- `buzzword_traps` flag slogans when concrete evidence is missing. `forbidden_misconceptions` can veto a pass; use distinctive wrong claims sparingly and test negation, quotation and near-matches. Keep nuanced judgments in the rubric.
- **A verifier match cannot prove causation.** Read the whole answer for omissions, contradictions and inverted causes before proposing a grade. A keyword list containing every required phrase still fails. If a valid paraphrase is rejected, preserve the response, investigate and repair the verifier, then rinse and recheck. Never rewrite a learner's answer, disable verification or manually award credit to bypass a mismatch.

## 4. Anti-echo design and five-way diagnosis

### 4.1 Construct a discriminating case

Start with a plausible wrong model. Find a case where both models agree, then alter the decisive assumption so their predictions diverge. Require the learner to explain the difference. Mark changed independent cases `is_anti_echo: true`.

| Transformation | Example |
| :--- | :--- |
| Change a boundary or ordering | A retry arrives after the original effect commits but before its acknowledgment arrives. Which evidence changes the retry decision? |
| Inject a failure | A buffered TCP suffix is discarded before the gap closes. Why can the cumulative ACK no longer jump across that suffix? |
| Break an invariant | A writer advances its cursor by bytes offered instead of bytes accepted. How can the receiver see a truncated frame despite successful calls? |
| Separate false friends | Give the same resident mapping a translation miss on a read and a permission failure on a write. Which state accounts for each result? |
| Compose across branches | Keep the event loop healthy while the downstream consumer stalls. Which queues can grow, and what evidence separates slow draining from blocked execution? |
| Transfer under changed constraints | Replace an unbounded buffer with one that rejects work when full. Which symptom moves upstream and which guarantee must callers now handle? |

### 4.2 Internal diagnosis codes vs. learner-facing feedback

`GENUINE_GRASP`, `SLIP`, `LOCALIZED_GAP`, `PARROTING`, and `LOST` are **strictly internal MCP enum codes** passed to `learner_record_attempt`. **Never print these codes, `Verified (...)` prefixes, pass counters (`pass 1/2`), or credit/FIRe telemetry to the learner.** Give the learner plain feedback only (**Correct** / **Incorrect** + concise *why/how*). On multiple-choice, concept-identification, and exact state-trace items, a correct selection or trace earns `GENUINE_GRASP` directly without demanding extra prose.

| Diagnosis | Evidence | Next teaching action |
| :--- | :--- | :--- |
| `GENUINE_GRASP` | Correct prediction or contract, with all essential reasoning grounded in this case. | Advance according to mastery and fluency. If assisted, record zero credit and require fresh unguided transfer. |
| `SLIP` | The causal chain is intact; an isolated transcription or arithmetic error is demonstrable from the work. | Point out the slip and recheck on a fresh equivalent case. Never infer a slip solely from a near miss. |
| `LOCALIZED_GAP` | The main mechanism holds, but a specific prerequisite, transition or boundary is wrong, even if the final output happens to match. | Repair the broken step and reconnect it to the original mechanism. |
| `PARROTING` | Repeats a slogan, worked answer or verifier phrases with no usable model; fails to account for the changed case. | Pose a discriminating perturbation. Familiar vocabulary alone is insufficient evidence of parroting. |
| `LOST` | Guessing, no usable account, or a fundamentally broken model. | Find a reliable anchor; respect the axiom boundary. |

After hints or a walkthrough mark `assisted: true` regardless of diagnosis. During formal assessment, keep feedback and remediation until completion and use the assessment's recording protocol. Distinguish the question diagnosis from node solidity: a genuine upper response can still be `disconnected` until its foundations and a new synthesis pass are established.

### 4.3 Worked diagnoses for the L3 byte-stream case

- **`GENUINE_GRASP`:** “Retry `CDE`. Only `AB` was accepted, and the blocked call consumed nothing. Retrying the entire frame would send the prefix twice.”
- **`SLIP`:** “Retry `CDE`: the first two bytes were accepted, the blocked call advanced nothing, and restarting duplicates `AB`. That leaves four bytes.” The explicit suffix and cursor reasoning isolate a counting slip.
- **`LOCALIZED_GAP`:** “Retry `CDE` because the peer has acknowledged `AB` to the application.” The suffix is correct; the inference from local acceptance to peer acknowledgment is unsupported.
- **`PARROTING`:** “Use nonblocking I/O and handle backpressure. Always retry on writable.” The response never determines which bytes remain or why.
- **`LOST`:** “Maybe send `E`? I don't know what the return from a write means.” Establish the write contract before practicing cursor updates.

## 5. Five-stage rinsing and adversarial coverage audit

Run `sim_run_rinse_report` with the four archetypes. Use returned flags and the following signals to investigate quality. These thresholds guide diagnosis; they set no lesson sizes.

| Stage | Signal | Repair |
| :--- | :--- | :--- |
| 1. Static lint | Missing metadata, invalid trace, exceeded ceiling, below-axiom assumption or echoable mastery item | Verify contracts, source claims, expected outcomes and perturbation. Repair schema and remove answer leakage. |
| 2. `strong` | Non-slip failure rate `> 0.10` | Check ambiguous ordering, omitted assumptions, valid alternate explanations and verifier false negatives. |
| 3. `parrot` | False pass rate `> 0.10` | Make the wrong model predict a different observation. Demand the cause; test a keyword-only response and a right result with wrong reasoning. |
| 4. `normal` | Adjacent KP drop `> 0.35` or L3/L4 pass rate `> 0.95` | Inspect hidden dependencies or mislabeled recall. Add a missing subgoal, change the reasoning demanded or relabel honestly. |
| 5. `weak` | `LOST` rate `> 0.80` at the floor, repeated deep fractures or a FIRe gate leak | Reduce simultaneous unfamiliar state, locate the missing anchor, verify bedrock and ensure `ability / difficulty < 1.0` blocks implicit review credit. |

**Manual release check:** Repeat extraction Pass D. Test plausible incorrect mental models even when the simulator passes. If pattern matching or arithmetic can hide a wrong model, add a discriminating case. Verify that valid paraphrases survive, all material mechanisms and interactions have independent evidence, and expired or retired items leave no coverage gaps.

Update through `kg_upsert_kp_and_question` and re-rinse. Retire irreparable, below-axiom or unbounded tasks and items still failing after two rewrite passes. Replace the missing diagnostic evidence before releasing the bank.
