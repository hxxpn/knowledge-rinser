# Math Academy principles for software engineering and systems architecture

**Teaching objective:** Given an unfamiliar trace, the learner can identify the governing contract, reconstruct the state each component can observe, predict the outcome, and explain which change would alter it. Test this again after a delay, with the topic hidden.

**Source:** Justin Skycak, advised by Jason Roberts, [*The Math Academy Way*](https://www.justinmath.com/files/the-math-academy-way.pdf), first edition, working draft updated 13 August 2026, 510 pages. Citations use the printed page numbers, which match the one-based PDF pages. The book describes a mathematics platform. The systems examples, tutoring rules and implementation notes below are Knowledge Rinser adaptations. Use the current tool schemas and scope mastery gate for runtime decisions.

## 1. Build a graph that explains readiness

*Ch. 4, pp. 69–79; Ch. 13, pp. 209–214; Ch. 29, pp. 366–369; diagnostics FAQ, pp. 446–448.*

A topic is a teachable mechanism. A **knowledge point (KP)** is one independently checkable step or case in learning it. A course is a selection of topics. Prerequisites can cross chapter, subsystem and course boundaries. Start with a representative failure the learner should be able to diagnose, work its solution, and identify the decisions that require prior knowledge.

| Relationship | Question for the author | Knowledge Rinser representation |
| --- | --- | --- |
| Prerequisite | What must the learner already be able to do to learn B? | `PREREQUISITE` A → B. All required incoming branches must be ready. Keep this graph acyclic. |
| Key prerequisite | Which prior skill does **this step** require? Where would an error here send the tutor? | Record it in the KP's `key_prerequisites`, even when it lies several edges below B. |
| Encompassing | In solving B, how much practice does the learner actually get on A? | `ENCOMPASSING` B → A, weight in `(0, 1]`. Keep this graph separately acyclic. Omit zero-weight links. |
| Contrast | Which observation separates two plausible explanations? | `CONTRASTS_WITH` and a specific axis, e.g. visibility to another reader vs survival after a crash. This link supplies no mastery credit. |

Estimate a weight from the **range of cases exercised** in the two question banks. Full coverage requires comparable work on the simpler skill. A narrower case or an occasional subtask merits partial credit. If a prompt supplies the answer to the subtask, it offers no practice on that decision. A learner may need to understand what a durable offset means yet never calculate the resume position in a particular lesson. Start with direct and key prerequisites; add non-ancestor encompassings only where equivalent work really occurs, such as a more advanced treatment in another course. Avoid redundant shortcuts already represented by weighted paths.

### Trace every dependency to a defensible root

The **knowledge frontier** is the set of unmastered topics whose prerequisites the learner can use. To audit it, trace each required branch recursively back to a declared root. One valid path through a join leaves every other incoming dependency to verify. Distinguish two defects:

- **Curriculum defect:** a core topic has no path to the relevant foundations, or a step silently assumes a mechanism missing from the graph. Add the missing dependency or bridge. An isolated advanced node with no incoming arrows can look ready by accident.
- **Learner gap:** the graph is sound, but an advanced success sits above a weak or unknown prerequisite. Preserve the success as evidence. Verify the lowest uncertain step on the affected path and repair the first demonstrated gap. Keep independent branches open. Recheck the advanced skill in a changed case once its support is restored.

This is how a “Swiss-cheese” profile fails: familiar examples let a learner bypass a missing operation. A later problem removes the shortcut and requires several operations together. Guessing at the missing step then corrupts every downstream prediction. A high average score can hide that failure.

**Two meanings of floor.** Skycak's *course mastery floor* comprises prior topics sufficiently remote or below the diagnostic's reach that the course assumes them mastered (p. 369). Knowledge Rinser's *abstraction axioms* specify which contracts the scope takes as given. At `bedrock_tier=1`, state the contract and work upward. A boundary limits decomposition; it grants no automatic pass on applying the contract. For example, assume an atomic durable database commit without teaching storage firmware. Still test which writes survive a process crash.

## 2. Place by sampling, then refine with evidence

*Ch. 4, p. 79; Ch. 21, pp. 303–304; Ch. 30, pp. 375–381; diagnostics FAQ, pp. 443–448.*

Placement asks **where instruction should begin on each branch**. It can sample material the learner has never studied here. A retention quiz draws on material already practiced. A diagnostic miss helps locate the boundary; teaching the solution mid-test would contaminate later evidence.

### How the book reduces the question count

1. **Compress the assessment graph.** Select representatives spanning the course and its foundations. The draft describes bracketing topics with nearby ancestors and successors, each within three prerequisite edges. This is a coverage heuristic. It avoids asking every KP from the roots upward.
2. **Choose an informative case.** Use the simplest problem whose independent solution demonstrates the advanced case and exercises the prerequisites being inferred. A routine first example can miss the decisive exception; gratuitous complexity adds slips. If a combined case fails, use an isolated probe to discriminate among its parts.
3. **Propagate evidence asymmetrically.** A correct response adds evidence at the tested topic and down its prerequisite chains. A miss subtracts evidence there and up toward topics that depend on it. A miss on a composite task alone cannot identify which component failed. The book also describes weaker correlations among related leaf topics. Treat those inferences cautiously.
4. **Track confidence separately from direction.** In the book's signed balance, a positive total predicts knowledge; magnitude reflects confidence. An unusually slow correct solution carries less positive weight. An advanced pass and a basic miss can nearly cancel. Recheck conflicting evidence using a fresh variant; allow for slips and response delays unrelated to reasoning.
5. **Make borderline placement reversible.** A small positive balance can yield *conditional completion*: try work that assumes the skill, watch the first dependent attempts, and promptly retreat along that path if performance contradicts the estimate. A stronger result on another branch stands. The book reserves supplemental diagnostics for coverage gaps after graph changes.

**Knowledge Rinser practice.** Use `learner_placement` for the resumable 30-minute assessment. Rotate across strands before spending the budget on depth. Follow the returned prompts, one at a time, with titles, hints, answers and feedback withheld. Submit each response once through placement. Never duplicate it with `learner_record_attempt`. Use a stronger transfer after success and a simpler discriminating case after a miss when choosing follow-up work.

Separate **observed** results from **inferred** readiness. Use the server's verdicts and `ready` list. Leave untested KPs unknown; never manufacture prerequisite passes from a high-level answer. Where direct evidence is required for each KP, collect it during subsequent learning. Conditional placement guides which assumption to check next. A confident self-report supplies no evidence. Report specific strengths, gaps, mixed results and untested areas by branch.

### Example: a correct prediction with a missing foundation

Assume a single consumer, ordered records, no concurrent writers, a durable broker cursor storing the **next** offset, and an independent database. A restart resumes from the stored cursor. Each delivery increments a durable counter in its own committed transaction. Initially the cursor is 41 and the counter is 0.

```text
broker cursor semantics ──→ restart position ──┐
                                              ├─→ diagnose replay after a crash
database commit contract ─→ surviving effects ─┘
```

**Cold case:** The consumer reads record 41, commits the increment and crashes before storing cursor 42. It restarts, handles the next available record once and stops. Which record did it handle after restart? What is the counter now, and why?

**Tutor key:** Cursor 41 survived. The first increment also survived. Record 41 ran again, so the counter is 2. The two durable updates have separate commit points. “At-least-once” alone earns no credit. If the learner says “2, because the database rolled back and the broker sent two copies,” the number conceals a broken model.

**Isolation:** Supply the restart position and ask for the database state immediately after the crash. Separately, give a stored next offset of 73 and ask which record is delivered first. A learner who passes the second and fails the first needs practice tracing durable effects. Preserve their cursor knowledge. After repair, reverse the order: persist 42, then crash before the increment commits. Record 41 is skipped on restart and its effect is missing. This tests transfer across a changed failure boundary.

## 3. Advance immediately when ready; scaffold the step that breaks

*Ch. 9, pp. 160, 163–164; Ch. 12, pp. 191–192; Chs. 13–16, pp. 207–214, 217–223, 225–226, 241–244; Ch. 21, pp. 299–304; Ch. 30, pp. 379–380; FAQs, pp. 397, 404–405, 437, 439, 458.*

**Baseline mastery** means the learner can perform the required cases independently and reliably enough to build on them. **Automaticity** develops through subsequent use and spaced retrieval. A placement decision to skip instruction needs stronger evidence than a decision to build on a just-completed lesson. Waiting for effortless recall on every component before advancing forfeits opportunities to strengthen it in use.

- **No speed caps.** Once the configured mastery gate is met, unlock the next eligible work immediately. Impose no daily lesson ceiling, waiting period, fixed number of redundant drills or cohort pace. Preserve required KPs, transfer checks, remediation and due reviews. A learner can move rapidly on one strand while rebuilding another.
- **Layer deliberately.** Prior knowledge makes a new task easier (*proactive facilitation*). Reusing the prior operation in the new task strengthens and reorganizes it (*retroactive facilitation*). After replay diagnosis, introduce a durable processed-ID table. Ask what happens if the marker commits separately from the increment. Then analyze an atomic transaction that inserts a unique marker and increments only on a successful insert. Replay still occurs; the second increment is suppressed. The learner must reuse the earlier crash model to explain why.
- **Prepare fine scaffolding; vary how much is delivered.** For unfamiliar material, offer a short explanation, a worked state trace with labeled subgoals, then focused practice. Build successive KPs by changing one demand at a time. Fade the labels and supplied intermediate states. A learner who already demonstrates a step independently can move straight to the next unmet requirement. Extra prompts can deprive an experienced learner of the decision being tested.
- **Respond to evidence.** For a slip, recheck with a parallel case. For a slogan, perturb one assumption. For a localized gap, inspect the failed KP's key prerequisites and isolate the first incorrect state transition. If repeated attempts stall at that same step, teach the missing component, then return to the original demand with a new case. If many learners stall there, inspect the lesson, graph and rubric for hidden assumptions.

During tutoring, help is appropriate when needed. Mark any assisted attempt `assisted: true` for zero mastery credit. Require a fresh, unguided transfer before treating the repair as successful. Avoid detours into arithmetic, vocabulary or internals unless the learner's trace actually implicates them.

## 4. Choose the activity by the evidence needed

*Ch. 14, pp. 218–223; Ch. 19, pp. 271–273, 278–279; Ch. 20, pp. 285–288, 293; Ch. 21, p. 300; Ch. 22, p. 309; Ch. 23, pp. 322, 324; FAQs, pp. 397, 403–405, 413–415, 427, 448, 464, 467.*

| Activity | Selection and delivery | What the result tells you |
| --- | --- | --- |
| Placement | Sample uncertain branches and their foundations, cold and adaptive. Withhold teaching until completion. | Where to start, what remains uncertain, which foundations need verification. |
| Lesson | Teach one new mechanism in short, increasingly demanding blocks. Give feedback and fade the worked example. | Whether the learner can execute each new step independently. |
| Review | Retrieve a previously learned skill when due, fragile or missed. Vary the original KPs. Attempt cold first; if stuck, revisit the lesson and mark assistance. | What survives a delay and which step needs repair. Multiple cases help distinguish consistency from luck. |
| Multistep | Use a single unfamiliar incident with separately gradable parts drawing on previously learned skills. Expose one part at a time. | Whether the learner can combine mechanisms and where the chain first breaks. Preserve evidence per part even if the overall result is correct. |
| Retention quiz | Periodic, low-stakes, timed, closed-reference, unguided, cumulative and fully mixed. Use skills already performed successfully untimed. | Can the learner recognize and execute the right mechanism without priming, after some forgetting? Which skills need more frequent retrieval? |

### When and how to quiz

1. **Wait for enough learning.** After substantial new work since the previous quiz, check that there is a varied pool of practiced skills, including older ones. Use accumulated work or XP as a cadence signal when available. A substantive quiz samples several independent decisions and fits a short, stated time budget. If only the just-taught pattern is available, continue learning or do a focused review. Avoid turning every lesson into a timed test.
2. **Keep the sample cumulative.** The trigger concerns how much work has accumulated; the pool extends back across the course. Include older, due and fragile skills. Announcing the topics or limiting the set to the latest lesson supplies the very cue the learner must retrieve. Use `learner_generate_quiz` for mixed items. Check eligibility, present only the case, and withhold corrections until the set ends.
3. **Close every miss.** Record each answer once. Immediately after the set, give an explicit remedial review for each missed topic, even when the overall score was strong. Identify the first faulty inference, repair it and recheck with a fresh unguided case. After a weak overall performance, offer a timed mixed retake with equivalent, different questions. Keep the original errors as evidence. A quiz retake never resets initial placement.
4. **Calibrate from later performance.** Consistent lesson passes followed by cold failures suggest priming, poor discrimination, excess scaffolding or an overgenerous encompassing. Examine which decision disappeared when support was removed. Adjust practice and scheduling before adding more explanation.

**Cadence is a tutoring decision unless the scheduler specifies it.** The book describes quick, frequent quizzes and defines XP as calibrated productive work. Its approximately 30 XP figure on p. 467 is a window to *start an available quiz*. It gives no universal interval between quizzes. Distinguish a brief mixed review from a scheduled timed assessment. Verify timing and retake support in the live tool contract before promising automatic enforcement.

## 5. Separate similar new ideas; mix familiar ones

*Ch. 17, pp. 247–249; Ch. 19, pp. 271–273, 278–279; practice FAQ, pp. 413–415.*

**Acquisition:** Use a small block of deliberate practice on the same decision, with immediate corrective feedback. Keep the rest of the state stable. When two new rules have similar cues, teach them at different times and use a dissimilar ready topic in between. This reduces associative interference. Vary whole lessons across strands (*macro-interleaving*) without interrupting an unfinished example.

**Retrieval:** Once each rule has baseline mastery, interleave individual cases (*micro-interleaving*). Remove topic headers, method names, leading subquestions and predictable order. Keep all facts necessary to decide. Ask for the decisive observation and why the closest competing explanation fails. Spacing determines **when** to retrieve; interleaving makes the learner decide **what** to retrieve. An effective encompassing task can supply some of this practice before a quiz.

For example, mix these cases under the same neutral prompt: **“The client is still waiting. What must happen next, and which observation supports that?”** Assume a length-prefixed protocol, nonblocking sockets and a bounded worker queue. Keep the right column private during retrieval.

| Evidence shown | Tutor's discriminating observation |
| --- | --- |
| Header declares 8 payload bytes; 5 are buffered; connection remains open. | Preserve the partial frame and await 3 more bytes. Dispatch would violate the framing contract. |
| A complete frame is buffered; submission was rejected because the queue was full. | Retain the undispatched work and retry when capacity returns under the stated retry policy. Receiving more bytes cannot free a worker slot. |
| Work completed; the socket accepted only a prefix of the response. | Keep the unwritten suffix and resume when writable. Re-running the handler risks duplicating its effects. |

## 6. Use FIRe to maintain skills and compression to select work

*Ch. 18, pp. 251–253, 258–264; Ch. 29, pp. 363–373; practice FAQ, pp. 405, 413.*

Spaced retrieval strengthens memory enough to allow longer intervals after successful recalls. Immediate repetition often succeeds while the example is still in working memory. Very late practice may require relearning. The useful interval depends on the learner, topic and history.

**Fractional Implicit Repetition (FIRe)** updates practice evidence after work. **Spaced Repetition Compression** uses expected overlap to choose work. Keep the two decisions separate:

1. **Downward success:** A successful advanced task can maintain previously learned component skills along `ENCOMPASSING` paths. Partial coverage attenuates the credit at each step. A prerequisite mentioned in the explanation earns nothing merely by being related.
2. **Timeliness:** Evaluate each component against its own interval. An early repetition contributes less than a due one. Several closely spaced uses cannot stand in for several well-spaced retrievals.
3. **Upward failure:** Failure on a component weakens confidence in advanced skills that exercise it. Follow reverse encompassing paths to bring affected work back sooner. A failed advanced problem leaves the identity of the broken component open; diagnose it directly. Keep independent branches intact.
4. **Learning-speed gate:** The book disables incoming implicit credit for a topic whose learner-specific speed is `< 1.0` (pp. 263–264). Difficult components need explicit retrieval because learners may fail to recognize them inside larger tasks. Exactly `1.0` clears this gate. It says nothing about how fast the learner may advance through the course.
5. **Compression:** Among eligible tasks, prefer work that exercises several due skills. Protect explicit reviews for uncovered or gated skills. The book also looks ahead to prevent future reviews and preserves breadth for later choices. Ask the scheduler again after recording the answer; predicted coverage can differ from earned credit.

### Knowledge Rinser implementation example

The following details come from `src/knowledge_rinser/fire.py` and `border.py`. Let the server apply them. The book gives the pedagogical model; these numerical choices are local.

- Learning speed is based on `student.ability / node.difficulty`. The local engine checks both the encompassing source and the receiving component. A source below `1.0` sends no downward credit. A recipient must already be mastered and at or above `1.0`. Explicit success is still possible. A separately classified slow correct response receives reduced direct credit and suppresses downward compression.
- For an eligible component, take the strongest product of edge weights across the paths to it. Avoid double-counting a shared descendant. For a valid scheduled interval, the timeliness factor is elapsed time divided by scheduled span, clamped to `[0.15, 1]`. A due repetition gets factor `1`. Implicit credit is `min(1, base_credit × path_weight × timeliness)`.
- Example: a successful replay case earns `1` direct repetition. Suppose the path through restart position to cursor interpretation has weights `0.8` and `0.5`. Halfway to the cursor review, the component receives `1 × 0.8 × 0.5 × 0.5 = 0.20` repetitions. At its due date the same work would contribute `0.40`. At component speed `0.9` it contributes zero: ask a direct cursor question. These weights illustrate a calculation; calibrate real edges from actual exercises.
- Use the returned credit and penalty reports. Never hand-award inferred mastery, count an assisted solution as a pass, or clear a due review solely because its topic appears in an advanced prompt. Repeated cold misses after compressed practice warrant an audit of the edge and question bank.

## 7. Audit for engineering depth

**Reject shallow mechanical number-plugging as evidence of systems mastery.** Arithmetic can verify an intermediate state. A correct number can coexist with a false explanation. For each core mechanism, author at least one case where changing a causal assumption changes the answer while the numbers stay fixed.

- **L1:** State the precise contract, including what it leaves unspecified.
- **L2:** Trace a state transition and distinguish what each actor knows from what actually happened.
- **L3:** Apply the rule to a fresh execution order or failure point. Require the resulting state and the causal steps.
- **L4:** Diagnose the first violated invariant across components. Give evidence that rules out a plausible alternative, then predict the effect of changing one constraint. Bound the scenario so the answer can be verified.

**Final check:** Could someone pass by pasting the last explanation, following the heading, substituting numbers, or naming a pattern? Remove that shortcut. If the evidence permits multiple outcomes, ask which outcomes remain possible and what observation would distinguish them. For example, a client timeout alone cannot establish whether a server committed. A good answer preserves that uncertainty.

For question construction and grading, use the [Bloom L1–L4 rubric](bloom-l1-l4-rubric.md). For graph extraction, floor boundaries and repair, use the [extraction prompts](extraction-prompts.md).
