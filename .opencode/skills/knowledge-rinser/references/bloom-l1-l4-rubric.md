# Bloom L1–L4 Authoring, Anti-Reward-Hack & Rinsing Rubric

This reference governs how Knowledge Rinser authors, grades, and rinses software engineering questions. Every question stored in the `questions` table MUST comply with this rubric.

---

## 1. Hard Ceiling: Why L1–L4 Only (No L5 Evaluate / L6 Create)

Knowledge Rinser enforces a strict cognitive ceiling at **Bloom L4 (Analyze)**:

- **Allowed:** `L1` (Remember), `L2` (Understand), `L3` (Apply), `L4` (Analyze).
- **Explicitly Excluded:**
  - **L5 Evaluate (Unbounded):** *"Which microservice architecture is best for a fintech company?"* — Lacks a deterministic ground truth; rewards rhetorical polish and bluffing over mental-model precision.
  - **L6 Create (Open-Ended / Research-Level):** *"Design a novel lock-free distributed virtual memory subsystem from scratch."* — Too many degrees of freedom to verify cleanly within a 10x fine-scaffolding loop.

### Reject-and-Rewrite Examples (Converting L5/L6 Down to L4 Analyze)

| Rejected Prompt (L5/L6) | Why Rejected | Rewritten L4 Analyze Prompt (Accepted) |
| :--- | :--- | :--- |
| *"Is paging better than segmentation? Justify your opinion."* | Unbounded L5 value judgment; invites buzzword essays. | *"A kernel runs 500 processes on a 32-bit machine; each uses only 32 KiB of heap and 16 KiB of stack placed at opposite ends of a 4 GiB VA space. Compare total per-process metadata overhead under single-level paging (4 KiB pages, 4 B PTE) vs 2-segment base/bounds, and state which failure mode dominates each."* |
| *"Design a caching layer for a high-traffic web service."* | Open-ended L6 architecture design. | *"Given a 64-entry fully-associative TLB with 4 KiB pages, a C loop strides through a 512 KiB array with step size 4096 bytes. Predict the TLB miss rate after warmup, diagnose why spatial locality fails here, and compare increasing page size to 2 MiB vs adding a 2nd-level page table."* |

---

## 2. Level-by-Level Authoring Rubric (L1–L4)

### L1 — Remember
- **Purpose:** Verify exact recall of load-bearing invariants, bit roles, hardware/protocol contracts, and canonical terminology. Never trivia dates or author names.
- **Allowed `question_kind`:** `intro_probe`, `fill_in`.
- **Typical `scaffolding_level`:** `full_worked`.
- **Verbs:** *Identify, state, match, name the invariant, pinpoint the bit/field.*
- **Good SWE Examples:**
  - *Memory Paging:* "In a page table entry (PTE), what distinct condition does `valid = 0` represent compared to `present = 0`?"
  - *Networking (TCP):* "Which TCP header field tells the sender the receiver's currently available receive buffer space?"
  - *Architecture:* "In layered architecture, what distinguishes an *open layer* from a *closed layer* regarding sink-hole bypass?"
- **Bad Examples (Reject):** "Who invented paging?" / "Define virtual memory in one paragraph." (Parrot bait!) / "Why can't you use Python's built-in `hash(key)` across servers?" (Language-specific stdlib trivia—test the language-agnostic distributed-systems invariant instead!)

### Language-Agnostic Default Rule (Applies to L1–L4)
Unless the user explicitly requests a language (e.g., *"teach this in Rust/Go/C"*) or the topic itself is language-specific:
- Frame questions around **mechanisms, state transitions, diagrams, and clean language-agnostic pseudocode** (`code_lang: "pseudocode"` or `""`).
- **Reject & Rewrite** any question that tests a specific language's standard library quirks (e.g., Python's `hash()` seed randomization, `bisect_left` return convention, Java's `Object.hashCode()`). Rewrite to test the universal invariant (e.g., *"Why must every router compute a deterministic, cross-process stable hash function rather than an in-memory per-process hash?"*).

### L2 — Understand
- **Purpose:** Confirm the learner holds a working causal mental model by tracing state transitions, predicting concrete outputs, classifying edge cases, or surviving a small perturbation.
- **Allowed `question_kind`:** `trace`, `fill_in`, `perturbation`, `intro_probe`.
- **Typical `scaffolding_level`:** `full_worked`, `faded_steps`.
- **Verbs:** *Trace, predict, classify, explain what breaks if, map input to state.*
- **Good SWE Examples:**
  - *Memory Paging (`trace` with Python/C):* Given `page_size = 16`, `PT = [3, 7, 5, 2]` (all valid), trace `va = 0x25` step-by-step to produce `vpn`, `offset`, `pfn`, and `pa`.
  - *Memory Paging (`perturbation`, `is_anti_echo = 1`):* "In the worked example, changing `page_size` from 16 B to 32 B kept `va = 0x25` valid. What happens to the number of offset bits, the VPN of `0x25`, and the total number of entries in a 64-byte VA space's page table?"
  - *Networking (`trace`):* "Receiver expects `seq = 1000`. Segments `1000..1199` and `1400..1599` arrive, while `1200..1399` is dropped. What cumulative `ACK` number does TCP send after receiving `1400..1599`?"

### L3 — Apply
- **Purpose:** Execute a full multi-step derivation, write/complete a concise operational snippet, or transfer a mechanism to new concrete numbers without subgoal hand-holding.
- **Allowed `question_kind`:** `apply`, `transfer`, `trace`.
- **Typical `scaffolding_level`:** `guided_prompt`, `independent`.
- **Verbs:** *Compute, implement, derive, translate, calculate overhead, apply to new parameters.*
- **Good SWE Examples:**
  - *Memory Paging (`apply`):* "A 24-bit virtual address space uses 2 KiB pages and 4-byte PTEs. Compute: (1) offset bit width, (2) VPN bit width, (3) total PTEs per process, and (4) linear page table size in KiB."
  - *Memory Paging (`transfer` in C/Python):* Complete `translate(va, page_table, offset_bits)` so it returns `(pa, fault_reason)` handling both `valid == 0` (`"SEGFAULT"`) and `write && !writable` (`"PROTECTION_FAULT"`).
  - *Networking (`apply`):* Given `MSS = 1460 B`, `cwnd = 4 * MSS`, `ssthresh = 16 * MSS`, and 3 duplicate ACKs under TCP Reno, compute `ssthresh` and `cwnd` immediately after fast recovery enters.

### L4 — Analyze (Hard Ceiling)
- **Purpose:** Diagnose a non-obvious bug or performance collapse, trace cross-mechanism interactions, or **compare two mechanisms along an explicit `CONTRASTS_WITH` axis under fixed numeric constraints**.
- **Allowed `question_kind`:** `analyze`, `perturbation`, `transfer`.
- **Typical `scaffolding_level`:** `independent`.
- **Verbs:** *Diagnose, isolate root cause, quantify trade-off under constraints, contrast X vs Y for workload W.*
- **Good SWE Examples:**
  - *Memory Paging (`analyze`):* "A 2-level page table (10-bit PD index, 10-bit PT index, 12-bit offset; 4 KiB pages; 4 B entries) runs a sparse process touching only VA `0x0000_1000` (code) and `0xFFFF_F000` (stack). (a) How many total 4 KiB pages are allocated for its page directory + page tables? (b) Contrast that memory cost against a single-level linear table (`4 MiB`). (c) What exact latency penalty occurs on a TLB miss?"
  - *Memory Paging (`analyze` bug diagnosis):* "After a context switch from Process A to Process B, Process B reads Process A's secret buffer at VA `0x4000` even though `PTBR` was updated to B's page table. Diagnose which hardware component was mismanaged and contrast flushing it vs tagging entries with an ASID."
  - *Software Architecture (`analyze`):* "An order service shifts from synchronous REST calls to an event-driven broker to remove temporal coupling. Under a burst where inventory updates lag by 4 seconds, two buyers purchase the last item. Isolate the broken invariant (CAP/consistency axis) and contrast compensating transactions vs synchronous reservation."

---

## 3. Canonical `rubric_json` and `verifier_spec_json` Templates

Every question MUST include structured grading metadata so human tutors, LLMs, and the simulator diagnose consistently.

### `rubric_json` Schema
```json
{
  "must_demonstrate": [
    "Correctly derives offset_bits = 11 (since 2^11 = 2048 B)",
    "Correctly derives vpn_bits = 24 - 11 = 13",
    "Computes 2^13 = 8192 PTEs * 4 B = 32 KiB linear page table"
  ],
  "parrot_traps": [
    "States 'paging splits virtual addresses into VPN and offset' without computing the actual bit widths",
    "Repeats 4 KiB / 12-bit numbers from the previous worked example instead of 2 KiB / 11-bit"
  ],
  "localized_gap_signals": [
    "Gets bit widths right (11 and 13) but multiplies 8192 by 1 byte instead of 4-byte PTE size",
    "Confuses 2 KiB with 2000 bytes instead of 2048 bytes"
  ],
  "slip_tolerance": "Allow minor arithmetic slip in final KiB division if 2^13 * 4 B = 32768 B is explicitly shown and immediately corrected on check."
}
```

### `verifier_spec_json` Schema (Runtime Enforced by `border.py` & `simulator.py`)
```json
{
  "required_any_groups": [
    ["11", "11 bits"],
    ["13", "13 bits"],
    ["8192", "8,192"],
    ["32 kib", "32768", "32,768"]
  ],
  "buzzword_traps": [
    "virtual memory",
    "abstraction layer",
    "address translation",
    "external fragmentation"
  ],
  "forbidden_misconceptions": [
    "2000 bytes",
    "8 kib"
  ]
}
```
Required & optional keys:
- **`required_any_groups`** *(required for rinsing & anti-echo verification)* — list of token groups (AND across groups, OR within each group). Short/numeric tokens (`<= 3` chars or all digits) are matched with word boundaries so `"1"` never false-matches `"100"`. Never include tokens that appear inside the node's `title` or `buzzword_traps`.
- **`buzzword_traps`** *(strongly recommended per domain)* — textbook jargon/slogans that trigger automatic `PARROTING` override (`credit = 0.0`, `PERTURB_BLUFF`) if emitted while missing concrete `required_any_groups`.
- **`forbidden_misconceptions`** *(optional)* — specific wrong predictions or inverted causal claims that immediately classify as `LOCALIZED_GAP` even if other words match.

---

## 4. Anti-Reward-Hack Design & 5-Way Diagnosis Matrix

### 4.1 Four Anti-Echo Perturbation Transformations (`is_anti_echo = 1`)
Whenever you write a mastery-gate question (or rewrite a `flagged` parrot-exploitable question), apply at least one transformation so repeating the micro-read cannot pass:

1. **Parameter Shift:** Change page size (`16 B → 64 B`), address width (`16-bit → 24-bit`), PTE size (`4 B → 8 B`), or cache entries (`64 → 16`). Parrots paste numbers from the worked example.
2. **Fault Injection:** Flip `valid = 0`, `writable = 0`, `user = 0`, or drop a mid-stream TCP packet. Parrots compute a bogus physical address as if translation always succeeds.
3. **Invariant Inversion (*"What breaks if..."*):** *"What breaks if the OS forgets to flush the TLB on context switch when ASIDs are absent?"* or *"What breaks if page size shrinks to 16 bytes on a 32-bit system?"*
4. **False-Friend Trap (`CONTRASTS_WITH`):** Construct a scenario where *TLB miss* occurs while the *PTE is valid* (NOT a page fault), or *internal fragmentation* grows while *external fragmentation* remains zero.

### 4.2 Diagnosis Decision Tree
Classify every learner response strictly top-to-bottom:

```text
1. Did the learner give a correct concrete prediction/trace AND coherent causal reasoning
   grounded in THIS prompt's numbers/state (not copied from the prior turn)?
   ├── YES ──> Did the tutor give a hint / scaffold during this attempt?
   │           ├── NO  ──> GENUINE_GRASP (assisted=false, credit=1.0)
   │           └── YES ──> GENUINE_GRASP (assisted=true,  credit=0.0 -> serve fresh transfer)
   └── NO  ──> 2. Is the causal reasoning completely sound with only an isolated mechanical typo?
               ├── YES ──> SLIP (credit=0.0 -> immediate isomorphic re-verify)
               └── NO  ──> 3. Did the learner recite fluent jargon/definitions from the micro-read
                           while failing the concrete trace, ignoring parameter changes, or
                           producing buzzword soup?
                           ├── YES ──> PARROTING (penalty=-0.40 -> mandatory anti-echo perturbation)
                           └── NO  ──> 4. Is the core mechanism intact with ONLY one isolated subgoal
                                       or KEY_PREREQUISITE broken?
                                       ├── YES ──> LOCALIZED_GAP (penalty=-0.25 -> repair exact subgoal/prereq)
                                       └── NO  ──> LOST (penalty=-0.60 -> error autopsy / dynamic floor-break)
```

### 4.3 Worked Diagnostic Examples (Prompt: 24-bit VA, 2 KiB pages, 4 B PTE; compute table size)
- **`GENUINE_GRASP`:** *"2 KiB = 2^11, so 11 offset bits. That leaves 24 - 11 = 13 VPN bits, meaning 2^13 = 8,192 PTEs. At 4 bytes each, that's 32,768 bytes = 32 KiB per process."*
- **`SLIP`:** *"2 KiB = 2^11 → 11 offset bits, 13 VPN bits → 8,192 entries × 4 bytes = 32,768 bytes, so 16 KiB."* (Correct chain, divided by 2048 instead of 1024 at the end.)
- **`LOCALIZED_GAP`:** *"2 KiB = 11 offset bits, 13 VPN bits, so 2^13 = 8,192 bytes = 8 KiB."* (Mental model of bit-split is solid; missed multiplying entry count by 4-byte PTE size.)
- **`PARROTING`:** *"Paging divides the virtual address into a VPN and an offset so we avoid external fragmentation, and the page table stores one entry per page, which is usually 4 MiB."* (Buzzword recital + pasted `4 MiB` from a 32-bit/4 KiB example.)
- **`LOST`:** *"24 bits divided by 2 KiB is 12 pages, so the page table is 48 bytes."* (Fundamental confusion between bit-width address space $2^{24}$ and linear division.)

---

## 5. Five-Stage Rinsing Signals & Auto-Rewrite Checklist

When `sim_run_rinse_report` finishes, resolve every flagged question systematically before marking it `rinsed`:

| Stage | Archetype | Flag Condition | Root Cause Diagnosis | Mandatory Fix Action |
| :---: | :--- | :--- | :--- | :--- |
| **1** | Static Lint | `bloom_level > node.bloom_ceiling`, missing rubric, invalid code trace, or mastery gate with `is_anti_echo = 0` | Structural defect | Repair schema, run code snippet to verify expected output, add perturbation. |
| **2** | **`strong`** (`ability=1.85`) | Non-slip fail rate `> 0.10` | **Buggy or ambiguous question** (hidden assumption, wrong expected answer, multiple valid interpretations) | Fix math/code bug, state all constraints explicitly (endianness, page size, PTE bytes, inclusive/exclusive bounds). |
| **3** | **`parrot`** (`bluff=0.85`) | False `GENUINE_GRASP` rate `> 0.10` | **Reward-hackable prompt** (accepts verbal definitions or echoed worked-example numbers) | Apply Section 4.1 perturbation (parameter shift + fault injection); add explicit `parrot_traps` to `rubric_json`; set `is_anti_echo = 1`. |
| **4** | **`normal`** (`ability=1.00`) | Pass-rate drop `> 0.35` between KP $i$ and KP $i+1$, OR `> 0.95` pass rate on `L3`/`L4` | **Scaffolding cliff** (hidden leap) OR **trivial mislabeled ceiling** | On cliff: insert intermediate subgoal/KP or add `KEY_PREREQUISITE`. On trivial: tighten numeric/fault constraints or lower `bloom_level`. |
| **5** | **`weak`** (`ability=0.55`, `wm=2`) | `LOST` rate `> 0.80` on floor KP 1, OR FIRe `< 1.0` gate leak, OR floor-break depth `> 3` | **Working-memory overload** or missing `load_bearing_basic` node | Split multi-variable KP into smaller steps (`<= 2` new concepts per KP); verify `< 1.0` FIRe gate blocks `100%` of implicit credit; check Abstraction Axiom boundary. |

**Retirement Rule (`rinse_status = "retired"`):** If a question fails two rewrite passes, depends on subjective L5/L6 taste, or requires decomposing below an Abstraction Axiom, retire it permanently and author a clean replacement.
