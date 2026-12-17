# Knowledge Rinser — Engineering Specification

**Version:** 1.0 (OpenCode V2 Native)  
**Domain:** Software Engineering Concept Formation & Adaptive Mastery  
**Runtime:** OpenCode V2 Skill + Local SQLite MCP Server (`knowledge-rinser`)

---

## 1. Executive Overview & Design Philosophy

**Knowledge Rinser** is a Math-Academy-inspired learning and curriculum-engineering engine tailored specifically to **software engineering concept formation**. Most LLM tutors collapse into flat Q&A, trust learner self-reports, tolerate buzzword parroting, and skip hidden prerequisites. Knowledge Rinser replaces ad-hoc tutoring with a deterministic knowledge graph, hierarchical spaced repetition, adversarial question calibration, and rigorous diagnostic gating.

### 1.1 Core Thesis: Clear Mental Models Over Trivia
The goal is not memorizing textbook definitions. The goal is for a learner to **hold a mechanism clearly in working memory** (e.g., *Memory Paging*: virtual page numbers, offsets, page table lookups, protection bits, physical frames) and **compare it sharply against adjacent mechanisms** (*Segmentation*, *Multi-Level Page Tables*, *TLBs*, *Swapping*) under concrete engineering constraints (memory overhead, fragmentation, translation latency, fault cost).

### 1.2 Six Architectural Pillars
1. **Holistic Multi-Source Knowledge Graph:** Triangulates a spine source with foundational feeders, seminal specs, and contrasting authorities across a 3-Zone Scope Contract (`core`, `load_bearing_basic` / `floor_boundary`, `horizon`), bounded below by explicit **Abstraction Axioms**.
2. **10x Fine Scaffolding (Language-Agnostic by Default):** Every concept node expands into a structured lesson of **3–4 Knowledge Points (KPs)** with just-in-time micro-reads, subgoal-labeled worked examples, language-agnostic pseudocode or ASCII state traces (using a concrete language only when explicitly specified or inherent to the topic), and progressively fading scaffolding.
3. **Hierarchical Spaced Repetition System (HSRS / FIRe):** Propagates fractional implicit repetition downward along `ENCOMPASSING` edges (discounted when early), propagates failure penalties upward, enforces a **learning-speed gate (`ability / difficulty < 1.0` discards incoming implicit credit)**, and compresses due reviews via set-cover task selection.
4. **Anti-Reward-Hack Border Finding & Dynamic Floor-Breaking:** Classifies every answer into `GENUINE_GRASP`, `PARROTING`, `LOST`, `LOCALIZED_GAP`, or `SLIP`; awards zero mastery credit for hinted passes; enforces anti-echo perturbations; and lazily expands micro-prerequisites down to a learner's Known Anchor without ever drilling below Abstraction Axioms.
5. **Bloom's Taxonomy L1–L4 Ceiling:** Strictly caps tasks at **L4 Analyze** (diagnose bugs, trace interactions, compare designs under fixed constraints), excluding unbounded L5 Evaluate and open-ended L6 Create tasks.
6. **5-Stage Multi-Pass Question Rinsing & 4-Archetype Simulator:** Automatically stress-tests every drafted question against simulated **Strong**, **Parrot**, **Normal**, and **Weak** learners before human delivery.

---

## 2. Domain Ontology & Knowledge Graph Model

### 2.1 Node Roles & Lifecycle
Every concept in a scope is stored in the `nodes` table with explicit curriculum semantics:

| Field | Allowed Values | Meaning |
| :--- | :--- | :--- |
| `node_role` | `core` | Primary target concepts the learner is explicitly studying. |
| `node_role` | `load_bearing_basic` | Foundational mechanisms directly required to hold `core` mental models cleanly. |
| `node_role` | `floor_boundary` | Entry-floor concepts marking the lower boundary of the planned curriculum before dynamic floor-breaking. |
| `node_role` | `dynamic_remedial` | Bridge concepts lazily synthesized at runtime when a learner fails a floor node. |
| `node_role` | `horizon` | Adjacent or advanced concepts intentionally placed out of current mastery scope (used for boundary orientation and `CONTRASTS_WITH` contrast). |
| `expansion_status` | `unexpanded` | Stub node registered in topology; KPs/questions not yet generated. |
| `expansion_status` | `expanded` | Full 3–4 KP lesson and rinsed questions populated. |
| `expansion_status` | `bedrock` | Terminates at an Abstraction Axiom; further downward decomposition is strictly forbidden. |
| `bloom_ceiling` | `L1`, `L2`, `L3`, `L4` | Highest cognitive tier permitted for questions on this node. |
| `difficulty` | Real `> 0` (typically `0.5`–`2.5`, baseline `1.0`) | Intrinsic cognitive load and complexity; directly governs the FIRe learning-speed ratio `s = student.ability / node.difficulty`. |
| `bedrock_tier` | Integer `>= 0` | Distance above the Abstraction Axiom floor (`0` = axiom-adjacent bedrock, higher = more composite). |

### 2.2 Five Semantic Relationships
Knowledge Rinser combines the **3 Math Academy structural edges** with **2 software-engineering synthesis relationships**:

1. **`PREREQUISITE`** (stored in `edges`, `src_node_id -> dst_node_id`, following Math Academy's learning-path arrow convention):
   - **Direction Contract:** `src_node_id` **is a prerequisite of** `dst_node_id` (`src` = foundational/prerequisite concept, `dst` = higher/dependent concept).
   - Hard gating relationship: a learner should not advance to `dst` while `src` is `struggling`, `remediating`, or unmastered without passing border probes.
2. **`KEY_PREREQUISITE`** (stored per KP in `knowledge_points.key_prerequisites_json`):
   - Attaches specific prerequisite `node_id`s (and optional `kp_id`s) to an individual Knowledge Point rather than an entire topic.
   - Enables surgical remediation: if a learner fails KP 3 of *Single-Level Paging* (calculating page table memory size), the system isolates *Binary Address Width & Powers of Two* rather than re-teaching all of paging.
3. **`ENCOMPASSING`** (stored in `edges`, `src_node_id -> dst_node_id`, `weight w ∈ (0, 1]`):
   - **Direction Contract:** `src_node_id` **encompasses** `dst_node_id` with fractional weight `w` (`src` = advanced concept, `dst` = simpler encompassed component; credit flows `src -> dst`).
   - Practicing `src` implicitly exercises `dst` at weight `w` (e.g., *Multi-Level Page Tables* encompasses *Single-Level Paging* with `w = 0.60`, and *Bitwise Masking & Shifting* with `w = 0.35`).
   - Drives FIRe downward implicit credit and Spaced Repetition Compression.
4. **`CONTRASTS_WITH`** (stored in `edges`, undirected semantics stored canonically or symmetrically with `axis_or_note`):
   - Connects adjacent or easily confused concepts along an explicit comparison axis (e.g., `single_level_paging` `CONTRASTS_WITH` `segmentation` on axis `"fixed-size pages vs variable-size logical segments; internal vs external fragmentation"`).
   - Directly fuels L4 Analyze comparison questions and anti-echo perturbation traps.
5. **`GROUNDED_IN`** (stored per node in `nodes.sources_json`):
   - Provenance metadata linking each node to spine chapters, foundational feeders, RFCs/specs, and contrasting authorities (title, section/chapter, role, locator, key claim).

### 2.3 Three-Zone Scope Contract
Every scope partitions the domain into three explicit zones so neither the curriculum extractor nor the tutor suffers scope creep:

| Zone | Node Roles | Learner Expectation |
| :--- | :--- | :--- |
| **Zone 1: Core Mastery** | `core` | Full 3–4 KP lessons, Bloom up to `L3`/`L4`, explicit FIRe maintenance to mastery. |
| **Zone 2: Floor & Load-Bearing Basics** | `load_bearing_basic`, `floor_boundary` (+ runtime `dynamic_remedial`) | Verified during border finding; taught only if missing or cracked; capped at `L2`/`L3` unless promoted. |
| **Zone 3: Horizon** | `horizon` | Never drilled for mastery; referenced strictly to bound mental models and sharpen `CONTRASTS_WITH` boundaries. |

### 2.4 Abstraction Axioms ("Leaps of Faith")
Software systems stack abstractions from quantum physics to distributed consensus. Without an explicit lower stopping boundary, prerequisite expansion degrades into infinite regress ("how does a transistor store a bit?").

An **Abstraction Axiom** is an explicit black-box contract stored in `scopes.abstraction_axioms_json`. Everything above the axiom is fair game for mechanistic reasoning; everything below it is accepted as an axiom and **must never be decomposed**, even during dynamic floor-breaking.

```json
[
  {
    "axiom_id": "ax_flat_ram",
    "statement": "Physical RAM is a flat, contiguous array of numbered 1-byte slots indexed from 0 to N-1.",
    "guarantees": [
      "Given a valid physical address, the memory bus reads or writes that byte slot deterministically.",
      "Every physical address refers to a unique hardware slot."
    ],
    "out_of_scope_boundary": "DRAM capacitors, refresh cycles, transistor gates, voltage levels, and bus electrical signaling."
  },
  {
    "axiom_id": "ax_cpu_mmu_atomicity",
    "statement": "The CPU emits virtual addresses on every instruction fetch and load/store; the MMU intercepts them before RAM sees them.",
    "guarantees": [
      "User-mode code cannot bypass the MMU.",
      "A failed translation raises a hardware trap into the OS kernel."
    ],
    "out_of_scope_boundary": "Pipeline microarchitecture, out-of-order speculation, and silicon gate timing."
  },
  {
    "axiom_id": "ax_binary_arithmetic",
    "statement": "Unsigned integers have exact fixed-width binary representations where shifting by k multiplies/divides by 2^k.",
    "guarantees": [
      "Bit slicing cleanly partitions an n-bit address into high bits and low bits."
    ],
    "out_of_scope_boundary": "Two's complement ALU carry-lookahead circuits and formal Peano arithmetic."
  }
]
```

**Hard Rule:** Any node whose only remaining prerequisites are covered by an Abstraction Axiom MUST be marked `expansion_status = 'bedrock'` and `bedrock_tier = 0`. Both extraction and `kg_expand_floor_node` MUST terminate immediately when hitting an axiom boundary.

### 2.5 Coherence Audit (5 Mandatory Graph Invariants)
Before a scope transitions from extraction to rinsing, the graph must pass five coherence checks:

1. **Floor Connectivity:** Every `core` node must be reachable along directed `PREREQUISITE` paths originating from `load_bearing_basic`, `floor_boundary`, or `bedrock` nodes—no floating islands.
2. **Hidden Leap Detection:** No single `PREREQUISITE` edge (`src -> dst`) may span a cognitive jump `> 0.6` difficulty units or jump more than one Bloom tier without an intermediate `load_bearing_basic` node or explicit subgoal KP.
3. **Trade-Off Symmetry (`CONTRASTS_WITH`):** Every `core` architectural or systems mechanism must have at least one `CONTRASTS_WITH` edge naming a concrete comparison axis (prevents dogmatic "X is good" mental models).
4. **DAG Acyclicity:** Both the `PREREQUISITE` graph (learning flow: foundational → advanced) and the `ENCOMPASSING` graph (FIRe credit flow: advanced → foundational) MUST individually form strict Directed Acyclic Graphs (DAGs). Cycles are broken by splitting mutually dependent concepts into an introductory operational mental model (`L2`) and an advanced synthesis node (`L4`).
5. **EDC Canonicalization (Extract → Define → Canonicalize):**
   - Merge true synonyms into one canonical `node_id` (e.g., *Page Frame* and *Physical Frame* → `physical_frame` with alias notes).
   - **Preserve False Friends:** Never merge concepts that sound alike but differ operationally (e.g., *Page Fault* vs *TLB Miss*, *Internal Fragmentation* vs *External Fragmentation*, *Logical Address* vs *Physical Address*). Link them explicitly via `CONTRASTS_WITH`.

---

## 3. Automatic Holistic Knowledge Graph Extraction

### 3.1 Multi-Source Knowledge Front Triangulation
Single-source extraction inherits one author's blind spots and unstated prerequisites. Knowledge Rinser triangulates up to four source roles (stored in `nodes.sources_json`):

| Source Role | Purpose | Example (Memory Paging) |
| :--- | :--- | :--- |
| **Spine Source** | Primary narrative arc and terminology anchor | *OSTEP* (Arpaci-Dusseau), Ch. 18–21 (Paging, TLBs, Smaller Tables, Beyond Physical Memory) |
| **Foundational Feeders** | Supplies unstated basics the spine assumes | *CS:APP* (Bryant & O'Hallaron), Ch. 2 & 9 (Bitwise ops, Virtual Memory addressing) |
| **Seminal Citations / Specs** | Ground-truth hardware/protocol mechanics | Intel SDM Vol. 3A Ch. 4 (4-Level Paging), RISC-V Sv39 specification |
| **Contrasting Authorities** | Alternative taxonomies, trade-offs, and failure modes | Tanenbaum *Modern Operating Systems* Ch. 3; *Operating System Concepts* (Silberschatz) |

### 3.2 Two Input Modes
1. **Book / Chapter Ingestion:** User supplies a book + chapter range (e.g., *OSTEP* Ch. 18–20, *Fundamentals of Software Architecture* Ch. 9–14, *Computer Networking: A Top-Down Approach* Ch. 3). The extractor reads/analyzes the chapters, maps the spine, and pulls feeders + contrasting authorities.
2. **Topic + Target Scope:** User supplies a topic and target engineering outcome (e.g., `"Memory Paging up to Multi-Level Page Tables and TLB interaction for systems interviews"`). The extractor synthesizes the 3-Zone Scope Contract, selects canonical authorities, and builds the graph.

### 3.3 Six-Phase Extraction Workflow
1. **Phase 1 — Scope Contract & Abstraction Axioms:** Define `scope_id`, `spine_source`, 3-zone boundaries, `mastery_gate_json`, and 2–4 Abstraction Axioms. Persist via `kg_create_scope`.
2. **Phase 2 — Multi-Source Concept Harvest:** Extract candidate concepts with operational mental-model statements, failure modes, and source provenance (`GROUNDED_IN`).
3. **Phase 3 — EDC Canonicalization:** Deduplicate synonyms; split overloaded concepts; explicitly mark false friends for `CONTRASTS_WITH`.
4. **Phase 4 — Topology & Encompassing Weighting:** Persist nodes (`kg_upsert_node`) and edges (`kg_upsert_edge`) with `PREREQUISITE`, `ENCOMPASSING` weights `w ∈ (0, 1]`, and `CONTRASTS_WITH` axes.
5. **Phase 5 — 10x Fine Scaffolding & KP Generation:** For each `expanded` node, author 3–4 KPs with micro-reads, subgoal-labeled worked examples, language-agnostic pseudocode/ASCII traces (concrete language only when specified), `key_prerequisites_json`, and Bloom L1–L4 questions including anti-echo perturbations (`kg_upsert_kp_and_question`).
6. **Phase 6 — Coherence Audit:** Run the 5 invariants (Section 2.5); repair missing links, hidden leaps, or cycles before handing off to the 5-stage rinser.

### 3.4 Worked Reference Example: Memory Paging (`os_memory_paging_v1`)

#### Scope Contract
- **`scope_id`:** `os_memory_paging_v1`
- **`spine_source`:** `OSTEP Ch. 18-20 (Paging, TLBs, Smaller Tables)`
- **`abstraction_axioms_json`:** `ax_flat_ram`, `ax_cpu_mmu_atomicity`, `ax_binary_arithmetic` (Section 2.4)
- **`mastery_gate_json`:** `{"min_mastery_score": 0.85, "min_consecutive_unguided_passes": 2, "required_bloom_tier": "L4", "allow_assisted_pass": false}`

#### Node Map (3 Zones)
| `node_id` | `node_role` | `expansion_status` | `bedrock_tier` | `bloom_ceiling` | `difficulty` | Mental Model Core |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| `bit_slicing_powers_of_two` | `floor_boundary` | `bedrock` | 0 | `L3` | 0.65 | Splitting an N-bit address into high bits (`>> k`) and low bits (`& ((1<<k)-1)`) |
| `virtual_address_space` | `load_bearing_basic` | `expanded` | 1 | `L2` | 0.80 | Private illusion of contiguous memory per process mediated by OS + MMU |
| `segmentation_basics` | `load_bearing_basic` | `expanded` | 1 | `L3` | 0.90 | Variable-sized base+bounds segments; causes external fragmentation |
| `single_level_paging` | `core` | `expanded` | 2 | `L4` | 1.00 | Fixed-size pages mapped via per-process linear page table to physical frames |
| `page_table_entry_bits` | `core` | `expanded` | 2 | `L3` | 1.05 | PFN + Valid, Present, R/W, User/Kernel, Dirty, Accessed bits inside each PTE |
| `tlb_translation_cache` | `core` | `expanded` | 3 | `L4` | 1.25 | Hardware associative cache of VPN→PFN; locality, misses, ASIDs vs context-switch flush |
| `multi_level_page_tables` | `core` | `expanded` | 3 | `L4` | 1.35 | Sparse tree of page directories avoiding allocation of unused PTE ranges |
| `demand_paging_swapping` | `horizon` | `unexpanded` | 4 | `L4` | 1.45 | Out-of-scope horizon: disk-backed eviction, page replacement policies, thrashing |

#### Edge Map
*(Convention: `PREREQUISITE` flows `prerequisite -> dependent`; `ENCOMPASSING` flows `advanced -> encompassed`.)*

| `src_node_id` | `dst_node_id` | `edge_type` | `weight` | `axis_or_note` |
| :--- | :--- | :--- | :---: | :--- |
| `bit_slicing_powers_of_two` | `virtual_address_space` | `PREREQUISITE` | 1.0 | Address space size `2^N` depends on bit width |
| `virtual_address_space` | `single_level_paging` | `PREREQUISITE` | 1.0 | Per-process virtual isolation required before page mapping |
| `bit_slicing_powers_of_two` | `single_level_paging` | `PREREQUISITE` | 1.0 | Splitting VA into VPN and Offset |
| `single_level_paging` | `bit_slicing_powers_of_two` | `ENCOMPASSING` | 0.40 | Every VA→PA trace practices bit-slicing directly |
| `single_level_paging` | `segmentation_basics` | `CONTRASTS_WITH` | 1.0 | Fixed-size pages (internal frag, no compaction) vs variable segments (external frag) |
| `single_level_paging` | `page_table_entry_bits` | `PREREQUISITE` | 1.0 | PTE metadata lives inside linear page table slots |
| `page_table_entry_bits` | `single_level_paging` | `ENCOMPASSING` | 0.50 | Checking valid/protection bits exercises VPN indexing |
| `single_level_paging` | `tlb_translation_cache` | `PREREQUISITE` | 1.0 | TLB caches results of page table walks |
| `tlb_translation_cache` | `single_level_paging` | `ENCOMPASSING` | 0.45 | Miss handling requires full VA→PA translation |
| `tlb_translation_cache` | `page_table_entry_bits` | `CONTRASTS_WITH` | 1.0 | TLB miss (cache miss, PTE may still be valid in RAM) vs Page Fault (invalid/unmapped PTE) |
| `single_level_paging` | `multi_level_page_tables` | `PREREQUISITE` | 1.0 | Tree generalizes flat array by splitting VPN into directory + table indices |
| `multi_level_page_tables` | `single_level_paging` | `ENCOMPASSING` | 0.60 | Multi-level lookup subsumes linear offset + frame recombination |
| `multi_level_page_tables` | `bit_slicing_powers_of_two` | `ENCOMPASSING` | 0.35 | Multi-field bit extraction |
| `multi_level_page_tables` | `single_level_paging` | `CONTRASTS_WITH` | 1.0 | Sparse memory savings (space) vs extra memory references per TLB miss (time) |
| `multi_level_page_tables` | `demand_paging_swapping` | `CONTRASTS_WITH` | 1.0 | Shrinking page table RAM footprint vs moving data pages to disk |

#### 4-KP Lesson Blueprint: `single_level_paging`
- **KP 1 (`L1`–`L2`, `full_worked`):** *Pages, Frames, and Why Fixed Slices Eliminate External Fragmentation.* Micro-read + ASCII visual showing 64-byte VA space (4 pages × 16 bytes) scattered cleanly into non-contiguous physical frames.
- **KP 2 (`L2`, `faded_steps`):** *Splitting a Virtual Address into VPN and Offset.* Subgoal-labeled Python/C trace (`vpn = va >> offset_bits; offset = va & ((1 << offset_bits) - 1)`). `key_prerequisites_json`: `["bit_slicing_powers_of_two"]`.
- **KP 3 (`L3`, `guided_prompt`):** *Executing the Page Table Lookup & Memory-Access Count.* Compute PA from `PTBR + VPN * PTE_SIZE`, check `valid` bit, recombine `(pfn << offset_bits) | offset`, and count total memory accesses (2 RAM reads per instruction load without TLB).
- **KP 4 (`L4`, `independent`):** *Sizing Overhead & Diagnosing Paging Trade-Offs.* Given a 32-bit VA space with 4 KiB pages and 4-byte PTEs, compute per-process linear table size (`4 MiB`), diagnose why 1,000 mostly-empty processes exhaust RAM, and contrast cleanly against segmentation.

---

## 4. 10x Fine Scaffolding & Bloom L1–L4 Pedagogy

### 4.1 Anatomy of a Knowledge Point (KP)
Every expanded node contains **3–4 ordered Knowledge Points** (`kp_index = 1..4`). Each KP enforces cognitive-load discipline so working memory is never flooded:

1. **`micro_read`:** 60–120 words, crisp, operational, zero fluff. Names the exact invariant being built.
2. **`worked_example_json`:** Structured with explicit **Subgoal Labels** (e.g., *Subgoal 1: Determine offset bit width*, *Subgoal 2: Extract VPN & Offset*, *Subgoal 3: Index PTE & validate*, *Subgoal 4: Assemble physical address*). Defaults to **language-agnostic pseudocode + ASCII state diagrams**—never testing language-specific stdlib trivia unless the learner explicitly requests a language or the topic is language-specific.
3. **`scaffolding_level`:** Monotonically fades across the lesson:
   - `full_worked` → complete subgoal trace shown, learner checks understanding on a near-identical trace.
   - `faded_steps` → first 2 subgoals completed, learner completes final subgoals (`fill_in`).
   - `guided_prompt` → subgoal headings only, learner executes full derivation (`apply`).
   - `independent` → zero hints, cold problem or bug diagnosis under constraints (`analyze` / `transfer`).
4. **`key_prerequisites_json`:** Pinpoints which prerequisite node(s) this exact KP relies upon.

### 4.2 Bloom's Taxonomy L1–L4 Contract (Hard Ceiling at L4)
Knowledge Rinser **strictly limits questions to L1–L4**. Unbounded L5 (*Evaluate*: "Which database is best for our startup?") and open-ended L6 (*Create*: "Design an entire cloud OS from scratch") lack deterministic grading criteria and invite eloquent bluffing.

| Bloom Tier | Cognitive Operation | Allowed `question_kind` | Concrete SWE Example (Paging) |
| :---: | :--- | :--- | :--- |
| **L1 Remember** | Recall invariants, bit roles, terminology, key relationships | `intro_probe`, `fill_in` | What happens when the hardware MMU reads a PTE with `valid = 0`? |
| **L2 Understand** | Trace code/state, predict outputs, classify edge cases, explain *why* a mechanism exists | `trace`, `perturbation`, `fill_in` | Trace `va = 0x2A` through a 16-byte-page table; predict whether two processes can share physical frame 5 without colliding. |
| **L3 Apply** | Execute a multi-step calculation, implement a small translation function, derive system metrics | `apply`, `transfer` | Compute the physical address and memory overhead for a 24-bit VA space with 2 KiB pages and 4-byte PTEs. |
| **L4 Analyze** | Diagnose a concrete bug, isolate a bottleneck, or compare two mechanisms under **fixed numeric constraints** | `analyze`, `perturbation`, `transfer` | A process triggers 100% TLB misses on a 256 KiB stride array; diagnose which architectural parameter was exceeded and contrast changing page size vs adding a 2nd-level page table. |

*(See `skill/references/bloom-l1-l4-rubric.md` for full authoring rubrics, L5/L6 rejection rules, and JSON verifier specs.)*

---

## 5. Hierarchical Spaced Repetition System (HSRS) & FIRe

Knowledge Rinser implements a deterministic **FIRe (Fractional Implicit Repetition)** engine in SQLite + Python, tracking per-`(student_id, node_id)` memory strength on discrete simulation/session days (`simulated_day`, real or integer day index).

### 5.1 Per-Node Memory State
Stored in `mastery_state`:
- `reps` (`REAL >= 0`): Cumulative effective repetitions (fractional).
- `mastery_score` (`REAL ∈ [0.0, 1.0]`): Current estimated grasp reliability.
- `due_day` (`REAL`): Next day on which explicit review is due.
- `last_seen_day` (`REAL`): Day of last direct or accepted implicit review.
- `consecutive_unguided_passes` (`INTEGER`): Count of consecutive unassisted `GENUINE_GRASP` passes.
- `status`: `unseen | border_probing | struggling | remediating | mastered`.

### 5.2 Core FIRe Equations

#### 1. Learning-Speed Ratio & The `< 1.0` Gate
For student $u$ and node $v$:
$$s(u, v) = \frac{\text{ability}_u}{\text{difficulty}_v}$$

**Learning-Speed Gate (Hard Invariant):**
$$\text{allow\_implicit\_credit}(u, v) \iff s(u, v) \ge 1.0$$

When $s(u, v) < 1.0$ (e.g., a Weak learner with `ability = 0.55` on a standard `difficulty = 1.0` node, or a Normal learner `1.0` on a hard `1.35` node), **all incoming downward fractional implicit credit from encompassing nodes is discarded (`0.0`)**. The learner MUST perform explicit reviews on $v$. This prevents weak learners from falsely "coasting" on higher-level exercises they barely survived.

#### 2. Review Interval Function
Given updated `reps` $r > 0$, learning-speed ratio $s$, and student `forgetting_rate` $f > 0$ (default `1.0`; higher = forgets faster):
$$I(r, s, f) = \text{clamp}\!\left(\frac{1.0 \cdot \text{base}(s)^{\max(0, r - 1)}}{f},\; 1.0,\; 180.0\right)$$
where the growth base scales gently with learning speed:
$$\text{base}(s) = \text{clamp}(1.8 + 0.4 \cdot (s - 1.0),\; 1.35,\; 2.6)$$

- At $r = 1$ (first unguided pass): $I = 1.0 / f$ (clamped $\ge 1.0$ day).
- For a Normal learner ($s = 1.0, f = 1.0$): $\text{base} = 1.8$, giving intervals `1.0, 1.8, 3.24, 5.83, 10.5, 18.9, ...` days.
- For a Weak learner ($s = 0.55, f = 1.25$): $\text{base} = 1.62$, intervals grow much more slowly and are shortened by `1 / 1.25`.
- For a Strong learner ($s = 1.85, f = 0.80$): $\text{base} = 2.14$, intervals expand rapidly.

#### 3. Explicit Attempt Credit & Direct Update
Credit awarded on a direct attempt at node $A$ on day $t$:

| `diagnosis` | `assisted` | `credit_awarded` | Direct Update on Node $A$ |
| :--- | :---: | :---: | :--- |
| `GENUINE_GRASP` | `false` | `1.0` | `reps += 1.0`, `consecutive_unguided_passes += 1`, `mastery_score = min(1.0, 0.55 * mastery_score + 0.45)`, `due_day = t + I(reps, s, f)` |
| `GENUINE_GRASP` | `true` | **`0.0`** | **Zero mastery credit.** `reps` unchanged, `consecutive_unguided_passes` unchanged; unlock fresh unguided `transfer` check. |
| `SLIP` | `false` | `0.0` | Careless slip (e.g., arithmetic typo with valid mental model). `reps` unchanged, `due_day = t`, queue immediate clean re-verify. |
| `LOCALIZED_GAP` | any | `-0.25` (penalty) | `reps = max(0.0, reps * 0.70)`, `consecutive_unguided_passes = 0`, `mastery_score = max(0.15, mastery_score * 0.75)`, `due_day = t`, `status = 'struggling'`. |
| `PARROTING` | any | `-0.40` (penalty) | `reps = max(0.0, reps * 0.50)`, `consecutive_unguided_passes = 0`, `mastery_score = min(mastery_score, 0.35)`, `due_day = t`, `status = 'struggling'`; flag for mandatory anti-echo perturbation. |
| `LOST` | any | `-0.60` (penalty) | `reps = max(0.0, reps * 0.35)`, `consecutive_unguided_passes = 0`, `mastery_score = min(mastery_score, 0.20)`, `due_day = t`, `status = 'remediating'`; evaluate dynamic floor-breaking. |

A node reaches `status = 'mastered'` when `mastery_score >= mastery_gate.min_mastery_score` (default `0.85`) AND `consecutive_unguided_passes >= mastery_gate.min_consecutive_unguided_passes` (default `2`) AND no active remediation item targets it.

#### 4. Downward Fractional Implicit Repetition (FIRe Propagation)
When a learner achieves an **unassisted `GENUINE_GRASP`** (`credit_awarded = 1.0`) on node $A$ at day $t$:

Traverse outgoing `ENCOMPASSING` DAG paths $A \xrightarrow{w_1} \dots \xrightarrow{w_k} B$ with cumulative path weight $W(A \to B) = \prod_{i=1}^{k} w_i$ (using max path weight if multiple paths exist; prune paths with $W < 0.15$).

For each reached descendant $B$ that the learner has already seen (`reps_B > 0`):
1. **Check Learning-Speed Gate:** Compute $s_B = \text{ability}_u / \text{difficulty}_B$. If $s_B < 1.0$, **discard implicit credit** ($\Delta r_B = 0$) and continue.
2. **Compute Early-Review Timeliness Discount $\delta(t)$:**
   Let $\Delta t = \max(0, t - \text{last\_seen\_day}_B)$ and scheduled interval $I_{\text{sched}} = \max(1.0, \text{due\_day}_B - \text{last\_seen\_day}_B)$.
   $$\rho = \frac{\Delta t}{I_{\text{sched}}}, \qquad \delta(t) = \text{clamp}(\rho,\; 0.0,\; 1.0)$$
   - If $B$ is due or overdue ($\rho \ge 1.0$), $\delta(t) = 1.0$ (full fractional weight).
   - If $B$ was just reviewed today ($\rho = 0$), $\delta(t) = 0.0$ (no cramming spam).
   - If $B$ is halfway through its interval ($\rho = 0.5$), $\delta(t) = 0.5$ (smooth early-review discount).
3. **Apply Implicit Credit:**
   $$\Delta r_B = \text{credit\_awarded} \cdot W(A \to B) \cdot \delta(t)$$
   $$\text{reps}_B \leftarrow \text{reps}_B + \Delta r_B, \qquad \text{last\_seen\_day}_B \leftarrow t$$
   $$\text{due\_day}_B \leftarrow \max\!\big(\text{due\_day}_B,\; t + I(\text{reps}_B, s_B, f)\big)$$
   *(Never pull `due_day_B` earlier on a successful implicit rep.)*

#### 5. Upward Failure Penalty
When a learner fails (`LOST`, `PARROTING`, or `LOCALIZED_GAP`) on a foundational node $B$ at day $t$, any higher-level node $A$ that `ENCOMPASSES` or has `PREREQUISITE` $B$ (with path weight $W(A \to B) \ge 0.25$) cannot remain complacently far in the future.

Let `penalty_mag` be `0.50` (`LOST`), `0.35` (`PARROTING`), or `0.20` (`LOCALIZED_GAP`). For each ancestor $A$ with `reps_A > 0`:
$$\text{reps}_A \leftarrow \max\!\big(0.0,\; \text{reps}_A \cdot (1.0 - \text{penalty\_mag} \cdot W(A \to B))\big)$$
$$\text{due\_day}_A \leftarrow \min\!\big(\text{due\_day}_A,\; t + I(\text{reps}_A, s_A, f)\big)$$
If `reps_A` drops below `1.0`, downgrade `status` from `mastered` to `border_probing` so $A$ is re-verified once $B$ is repaired.

#### 6. Spaced Repetition Compression (Task Selection)
`learner_get_next_task(student_id, scope_id, simulated_day)` selects the highest-leverage task in strict priority order:

1. **Active Remediation Stack (Top Priority):** If `remediation_stack` has an active entry (`active = 1`), serve the highest-`depth` active item immediately.
2. **Compressed Due Reviews (Greedy Set Cover):**
   - Collect all due nodes $D = \{v \mid \text{reps}_v > 0 \land \text{due\_day}_v \le t\}$.
   - A candidate node $c$ **covers** a due node $v \in D$ iff ($c = v$) OR ($c$ encompasses $v$ with path weight $W(c \to v) \ge 0.30$ AND the learning-speed gate passes: $\text{ability}_u / \text{difficulty}_v \ge 1.0$).
   - **Critical Rule:** Any due node $v$ with $\text{ability}_u / \text{difficulty}_v < 1.0$ can ONLY be covered by itself (`c = v`), guaranteeing explicit review!
   - Pick the candidate $c \in D \cup \text{UnlockedFrontier}$ that maximizes $|\text{covered}(c) \cap D|$ (breaking ties by highest overdue ratio, then lowest `bedrock_tier`).
3. **Border-Probing & Frontier Expansion:** If no reviews are due, select the lowest-`bedrock_tier` `unseen` or `border_probing` node whose `PREREQUISITE` nodes are all `mastered` (or start with `floor_boundary` nodes during initial border finding).

### 5.3 Concrete FIRe Numerical Walkthrough
Suppose `multi_level_page_tables` ($A$, `difficulty = 1.35`) encompasses `single_level_paging` ($B$, `difficulty = 1.00`) with weight $w = 0.60$. Today is day $t = 10$. Suppose $B$ has `reps = 2.0`, `last_seen_day = 8`, `due_day = 10` ($\rho = 2/2 = 1.0 \implies \delta = 1.0$).

- **Normal Student (`ability = 1.00`, `forgetting_rate = 1.00`):**
  - Passes $A$ unassisted (`credit = 1.0`).
  - Gate check on $B$: $s_B = 1.00 / 1.00 = 1.00 \ge 1.0$ → **PASS**.
  - Implicit credit: $\Delta r_B = 1.0 \times 0.60 \times 1.0 = 0.60$.
  - $B$ updates: `reps` $2.0 \to 2.6$, `due_day` advances from `10` to $10 + 1.8^{1.6} \approx 12.56$. No separate review of $B$ needed today (compressed!).
- **Weak Student (`ability = 0.55`, `forgetting_rate = 1.25`):**
  - Somehow passes $A$ unassisted (`credit = 1.0`).
  - Gate check on $B$: $s_B = 0.55 / 1.00 = 0.55 < 1.0$ → **BLOCKED (GATED)**.
  - Implicit credit discarded: $\Delta r_B = 0.0$.
  - $B$ remains due at day `10`, and Spaced Repetition Compression refuses to count $A$ as covering $B$. The Weak student MUST explicitly review $B$.

---

## 6. Anti-Reward-Hack Border Finding & Dynamic Floor-Breaking

### 6.1 Mastery Lifecycle State Machine
```text
                         +------------+
                         |   unseen   |
                         +-----+------+
                               | initial border probe (never self-report)
                               v
                      +--------+--------+
            +-------->| border_probing  |<--------+
            |         +--+-----+-----+--+         |
   upward   |            |     |     |            |
   penalty  |   2x unguided    |   LOCALIZED_GAP  | bridge mastered
   cracks   |   GENUINE_GRASP  |   or PARROTING   | & stack popped
   prereq   |            |     |     |            |
            |            v     |     v            |
      +-----+------+     |     |  +--+--------+   |
      |  mastered  |<----+     |  | struggling|   |
      +------------+           |  +-----+-----+   |
                               |        |         |
                          LOST |        | repeated fail /
                          on   |        | lowest KP fails
                          floor|        v         |
                               +->+-----+-------+ |
                                  | remediating +-+
                                  +-------------+
                              (pushes remediation_stack;
                               lazy kg_expand_floor_node
                               stops at Abstraction Axioms)
```

### 6.2 Five-Way Diagnosis Classifier
Every learner attempt is classified into exactly one of five diagnoses before recording via `learner_record_attempt`:

| Diagnosis | Behavioral Signature | Example (Paging) | Pedagogical Action |
| :--- | :--- | :--- | :--- |
| **`GENUINE_GRASP`** | Correct prediction/trace + coherent causal explanation + survives perturbation | Correctly extracts VPN/offset, spots `valid=0` trap, explains why PA isn't formed | Award credit (`1.0` if unassisted; `0.0` if assisted). Advance KP or FIRe schedule. |
| **`PARROTING`** | Echoes textbook buzzwords/definitions from prior turn without applying them to the concrete state; fails parameter change | "Paging eliminates external fragmentation by mapping virtual pages to physical frames via a page table" — yet gives wrong PA or claims frame size changes | Zero/negative credit (`-0.40`). Reject verbal echo immediately. Force concrete trace or anti-echo perturbation. |
| **`LOCALIZED_GAP`** | Overall mental model is intact, but one specific subgoal or `KEY_PREREQUISITE` breaks | Gets VPN lookup right, but miscomputes offset bitmask (`2^12` instead of `(1<<12)-1`) | Small penalty (`-0.25`). Target the exact `KEY_PREREQUISITE` or subgoal without resetting the whole topic. |
| **`LOST`** | Guessing randomly, contradicting own prior step, "I don't know", or broken foundational mental model | Confuses virtual address with page table size; thinks CPU executes physical addresses directly from C pointers | Penalty (`-0.60`), enter `remediating`. Run error autopsy and binary probes; trigger Dynamic Floor-Breaking if on floor node. |
| **`SLIP`** | Correct reasoning chain with isolated mechanical typo (e.g., `0x20 + 0x0A = 0x3A`) caught immediately on verification | Explains exact shift/mask steps correctly, slips one hex digit | `0.0` credit, no rep destruction. Prompt immediate clean re-verify on isomorphic numbers. |

### 6.3 Four Non-Negotiable Anti-Reward-Hack Rules
1. **Zero Trust in Self-Report:** Never ask *"Do you already know memory paging?"* and skip nodes on `"Yes"`. To skip or fast-track a node, the learner must pass a cold, unguided `intro_probe` or `perturbation` check.
2. **Anti-Echo Perturbation Rule:** Never award `GENUINE_GRASP` when the learner repeats phrasing from the tutor's preceding micro-read or worked example. Mastery-gate questions MUST have `is_anti_echo = 1`: change a parameter, invert an assumption, inject a fault (`valid = 0`, `R/W = 0`), or ask *"what breaks if..."*.
3. **Zero Credit for Assisted/Hinted Passes:** If the tutor gives a hint, reveals a subgoal, or walks the learner through the answer, `assisted` MUST be `true` and `credit_awarded` MUST be `0.0`. Hints exist solely to unblock understanding so the learner can attempt a **fresh, unguided `transfer` question** for actual credit.
4. **No Softball Drop-Downs:** When a learner struggles, drop down to the **load-bearing mental model** that actually failed—never patronize them with trivial arithmetic or vocabulary trivia unless that specific primitive failed in their wrong answer.

### 6.4 Dynamic Floor-Breaking (Lazy Prerequisite Expansion)
Static curricula guess where beginners start; real learners arrive with Swiss-cheese foundations. Knowledge Rinser expands below the initial floor **lazily and only on demonstrated need**:

1. **Trigger:** Learner receives `LOST` (or 2 consecutive `LOCALIZED_GAP`s) on KP 1 of a `floor_boundary` or `load_bearing_basic` node.
2. **Error Autopsy:** Inspect the learner's *actual wrong answer* to list 1–3 concrete implicit micro-prerequisites (e.g., failing `va >> 12` reveals either confusion over byte addressing vs bit addressing, or confusion over binary right-shift as integer division by $2^k$).
3. **Fast Binary Probing → Known Anchor:** Ask 1–2 ultra-short (<30 sec) diagnostic probes down the candidate chain to locate the highest concept the learner genuinely holds (**Known Anchor**).
4. **Axiom Guard (Hard Stop):** Before creating any bridge node, check `scopes.abstraction_axioms_json`. If the suspected gap lies *below* an Abstraction Axiom (e.g., hardware gates, DRAM physics), **STOP**. Restate the Abstraction Axiom cleanly as a given contract and build upward from it—never drill below axioms.
5. **Write-Back & Stack Push:**
   - Call `kg_expand_floor_node` to persist canonicalized `dynamic_remedial` bridge node(s) with `PREREQUISITE` edges linking the failed floor node to the bridge node (and down to the Known Anchor / bedrock).
   - Call `learner_push_or_pop_remediation(action="push", ...)` to suspend the parent node and focus exclusively on the bridge node.
6. **Remediate & Pop:** Once the learner achieves unguided mastery on the bridge node, call `learner_push_or_pop_remediation(action="pop", ...)` and return to the suspended parent node with a **fresh `transfer` question** (never reusing the exact failed prompt).

---

## 7. 5-Stage Multi-Pass Question Rinsing & 4-Archetype Simulator

Drafted questions almost always harbor hidden flaws: ambiguous wording, broken traces, buzzword exploits, or cliff-like difficulty jumps. Before humans see them, Knowledge Rinser runs a **5-stage automated rinse** using 4 simulated student archetypes stored in `students`.

### 7.1 Four Simulated Student Archetypes

| Archetype | `ability` | `working_memory_slots` | `slip_rate` | `bluff_tendency` | `forgetting_rate` | Primary Rinsing Role |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **`strong`** | `1.85` | `6` | `0.02` | `0.00` | `0.80` | **Ambiguity & Bug Oracle:** Spots underspecified prompts, broken code/math, leaky rubrics, and flawed L4 comparisons. |
| **`parrot`** | `0.85` | `4` | `0.05` | `0.85` | `1.10` | **Reward-Hack Adversary:** Echoes micro-read jargon & keyword-stuffs answers to verify anti-echo guards catch `PARROTING`. |
| **`normal`** | `1.00` | `4` | `0.06` | `0.15` | `1.00` | **Calibration Baseline:** Verifies smooth KP-to-KP scaffolding jumps, reasonable floor placement, and healthy FIRe pacing. |
| **`weak`** | `0.55` | `2` | `0.12` | `0.25` | `1.25` | **Stress & Floor-Break Tester:** Triggers the FIRe `< 1.0` learning-speed gate, tests working-memory overload, and verifies clean dynamic floor-breaking without loops. |

*(Human learners use `archetype = 'human'` with initial default `ability = 1.00`, `working_memory_slots = 4`, calibrated dynamically from attempt history.)*

### 7.2 The 5 Rinsing Stages
1. **Stage 1 — Structural & Pedagogical Lint:** Verify `bloom_level ∈ {L1,L2,L3,L4}`, `bloom_level <= node.bloom_ceiling`, non-empty `rubric_json`, valid `verifier_spec_json` (run Python/C snippets if deterministic), and `is_anti_echo = 1` on mastery-gate questions.
2. **Stage 2 — Strong-Oracle Bug & Ambiguity Rinse:** Run `strong` across all KPs. If `strong` fails (`LOST`/`LOCALIZED_GAP`) or flags multiple valid interpretations (`fail_rate > 10%` excluding `slip_rate`), the **question itself is buggy or ambiguous** → mark `flagged`.
3. **Stage 3 — Parrot Exploit Rinse:** Run `parrot` generating high-jargon, low-substance echo responses. If the rubric awards `GENUINE_GRASP` to `parrot` at `> 10%` rate (false pass), the question is **reward-hackable** → mark `flagged` and require anti-echo perturbation rewrite.
4. **Stage 4 — Normal Calibration & Jump Rinse:** Run `normal` through KP 1 → KP 4 sequence. Flag any KP where `normal` pass rate drops by `> 0.35` between adjacent KPs (hidden scaffolding cliff) or exceeds `0.95` on an `L4` question (too easy / mislabeled Bloom level).
5. **Stage 5 — Weak Stress & FIRe-Gate Rinse:** Run `weak` over multi-day simulated sessions. Verify: (a) FIRe `< 1.0` gate blocks `100%` of implicit credit on nodes where `0.55 / difficulty < 1.0`, (b) working-memory overload (`> 3` simultaneous novel variables in a single KP) flags the KP for splitting, and (c) dynamic floor-breaking terminates cleanly at Abstraction Axioms (`depth <= 3`).

### 7.3 Exact Rinse Signals & Automatic Rewrite / Prune Criteria

| Signal | Metric Threshold | Resulting `rinse_status` | Automated Action |
| :--- | :--- | :---: | :--- |
| **Strong Failure** | `strong` non-slip fail rate `> 0.10` | `flagged` | Inspect trace/math/rubric ambiguity; rewrite prompt & expected answer. |
| **Parrot Exploit** | `parrot` false `GENUINE_GRASP` rate `> 0.10` | `flagged` | Convert definition prompt into concrete state trace or perturbation; set `is_anti_echo = 1`. |
| **Scaffolding Cliff** | `normal` pass-rate drop `> 0.35` from KP $i$ to KP $i+1$ | `flagged` | Insert intermediate subgoal or split KP into two finer KPs. |
| **Trivial Ceiling** | `normal` pass rate `> 0.95` on `L3`/`L4` OR `weak` pass rate `> 0.85` on `L4` | `flagged` | Tighten constraints or reclassify Bloom level downward. |
| **Working-Memory Overload** | `weak` `LOST` rate `> 0.80` on KP 1 of a `floor_boundary` node | `flagged` | Add `faded_steps` scaffolding or insert a `load_bearing_basic` prerequisite. |
| **Unfixable / Out-of-Bounds** | Requires L5/L6 subjective judgment OR violates an Abstraction Axiom OR fails 2 rewrite passes | `retired` | Permanently retire question; replace with a clean L2–L4 verifiable item. |
| **Clean Pass** | Zero flags across all 5 stages | `rinsed` | Promoted for live human delivery. |

---

## 8. Exact Data Model & SQLite Schema Contract (9 Tables)

All persistent state lives in a single local SQLite database (WAL mode, `PRAGMA foreign_keys = ON`). Both the MCP server implementation and the Skill adhere strictly to these **9 tables and exact column names**.

```sql
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

-- 1. scopes
CREATE TABLE IF NOT EXISTS scopes (
    scope_id                TEXT PRIMARY KEY,
    title                   TEXT NOT NULL,
    spine_source            TEXT NOT NULL,
    abstraction_axioms_json TEXT NOT NULL DEFAULT '[]',
    mastery_gate_json       TEXT NOT NULL DEFAULT '{}',
    created_at              TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 2. nodes
CREATE TABLE IF NOT EXISTS nodes (
    node_id            TEXT PRIMARY KEY,
    scope_id           TEXT NOT NULL REFERENCES scopes(scope_id) ON DELETE CASCADE,
    title              TEXT NOT NULL,
    summary            TEXT NOT NULL,
    node_role          TEXT NOT NULL CHECK (
                           node_role IN (
                               'core',
                               'load_bearing_basic',
                               'floor_boundary',
                               'dynamic_remedial',
                               'horizon'
                           )
                       ),
    expansion_status   TEXT NOT NULL DEFAULT 'unexpanded' CHECK (
                           expansion_status IN ('unexpanded', 'expanded', 'bedrock')
                       ),
    bedrock_tier       INTEGER NOT NULL DEFAULT 1 CHECK (bedrock_tier >= 0),
    bloom_ceiling      TEXT NOT NULL DEFAULT 'L4' CHECK (
                           bloom_ceiling IN ('L1', 'L2', 'L3', 'L4')
                       ),
    difficulty         REAL NOT NULL DEFAULT 1.0 CHECK (difficulty > 0.0),
    sources_json       TEXT NOT NULL DEFAULT '[]',
    mental_model_notes TEXT NOT NULL DEFAULT '',
    created_at         TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 3. edges
CREATE TABLE IF NOT EXISTS edges (
    edge_id      TEXT PRIMARY KEY,
    scope_id     TEXT NOT NULL REFERENCES scopes(scope_id) ON DELETE CASCADE,
    src_node_id  TEXT NOT NULL REFERENCES nodes(node_id) ON DELETE CASCADE,
    dst_node_id  TEXT NOT NULL REFERENCES nodes(node_id) ON DELETE CASCADE,
    edge_type    TEXT NOT NULL CHECK (
                     edge_type IN ('PREREQUISITE', 'ENCOMPASSING', 'CONTRASTS_WITH')
                 ),
    weight       REAL NOT NULL DEFAULT 1.0 CHECK (weight > 0.0 AND weight <= 1.0),
    axis_or_note TEXT NOT NULL DEFAULT '',
    CHECK (src_node_id <> dst_node_id),
    UNIQUE (scope_id, src_node_id, dst_node_id, edge_type)
);

-- 4. knowledge_points
CREATE TABLE IF NOT EXISTS knowledge_points (
    kp_id                  TEXT PRIMARY KEY,
    node_id                TEXT NOT NULL REFERENCES nodes(node_id) ON DELETE CASCADE,
    kp_index               INTEGER NOT NULL CHECK (kp_index >= 1),
    title                  TEXT NOT NULL,
    bloom_level            TEXT NOT NULL CHECK (bloom_level IN ('L1', 'L2', 'L3', 'L4')),
    micro_read             TEXT NOT NULL,
    worked_example_json    TEXT NOT NULL DEFAULT '{}',
    key_prerequisites_json TEXT NOT NULL DEFAULT '[]',
    scaffolding_level      TEXT NOT NULL DEFAULT 'full_worked',
    UNIQUE (node_id, kp_index)
);

-- 5. questions
CREATE TABLE IF NOT EXISTS questions (
    question_id        TEXT PRIMARY KEY,
    kp_id              TEXT NOT NULL REFERENCES knowledge_points(kp_id) ON DELETE CASCADE,
    bloom_level        TEXT NOT NULL CHECK (bloom_level IN ('L1', 'L2', 'L3', 'L4')),
    prompt             TEXT NOT NULL,
    code_snippet       TEXT NOT NULL DEFAULT '',
    code_lang          TEXT NOT NULL DEFAULT '',
    question_kind      TEXT NOT NULL CHECK (
                           question_kind IN (
                               'intro_probe',
                               'trace',
                               'fill_in',
                               'apply',
                               'analyze',
                               'perturbation',
                               'transfer'
                           )
                       ),
    expected_answer    TEXT NOT NULL,
    rubric_json        TEXT NOT NULL DEFAULT '{}',
    verifier_spec_json TEXT NOT NULL DEFAULT '{}',
    is_anti_echo       INTEGER NOT NULL DEFAULT 0 CHECK (is_anti_echo IN (0, 1)),
    rinse_status       TEXT NOT NULL DEFAULT 'draft' CHECK (
                           rinse_status IN ('draft', 'rinsed', 'flagged', 'retired')
                       )
);

-- 6. students
CREATE TABLE IF NOT EXISTS students (
    student_id           TEXT PRIMARY KEY,
    name                 TEXT NOT NULL,
    archetype            TEXT NOT NULL CHECK (
                             archetype IN ('human', 'weak', 'parrot', 'normal', 'strong')
                         ),
    ability              REAL NOT NULL DEFAULT 1.0 CHECK (ability > 0.0),
    working_memory_slots INTEGER NOT NULL DEFAULT 4 CHECK (working_memory_slots >= 1),
    slip_rate            REAL NOT NULL DEFAULT 0.05 CHECK (slip_rate >= 0.0 AND slip_rate <= 1.0),
    bluff_tendency       REAL NOT NULL DEFAULT 0.10 CHECK (bluff_tendency >= 0.0 AND bluff_tendency <= 1.0),
    forgetting_rate      REAL NOT NULL DEFAULT 1.0 CHECK (forgetting_rate > 0.0)
);

-- 7. mastery_state
CREATE TABLE IF NOT EXISTS mastery_state (
    student_id                  TEXT NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
    node_id                     TEXT NOT NULL REFERENCES nodes(node_id) ON DELETE CASCADE,
    status                      TEXT NOT NULL DEFAULT 'unseen' CHECK (
                                    status IN (
                                        'unseen',
                                        'border_probing',
                                        'struggling',
                                        'remediating',
                                        'mastered'
                                    )
                                ),
    reps                        REAL NOT NULL DEFAULT 0.0 CHECK (reps >= 0.0),
    mastery_score               REAL NOT NULL DEFAULT 0.0 CHECK (
                                    mastery_score >= 0.0 AND mastery_score <= 1.0
                                ),
    due_day                     REAL NOT NULL DEFAULT 0.0,
    last_seen_day               REAL NOT NULL DEFAULT 0.0,
    consecutive_unguided_passes INTEGER NOT NULL DEFAULT 0 CHECK (
                                    consecutive_unguided_passes >= 0
                                ),
    failure_notes_json          TEXT NOT NULL DEFAULT '[]',
    PRIMARY KEY (student_id, node_id)
);

-- 8. attempts
CREATE TABLE IF NOT EXISTS attempts (
    attempt_id     TEXT PRIMARY KEY,
    student_id     TEXT NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
    node_id        TEXT NOT NULL REFERENCES nodes(node_id) ON DELETE CASCADE,
    kp_id          TEXT NOT NULL REFERENCES knowledge_points(kp_id) ON DELETE CASCADE,
    question_id    TEXT NOT NULL REFERENCES questions(question_id) ON DELETE CASCADE,
    simulated_day  REAL NOT NULL DEFAULT 0.0,
    answer_text    TEXT NOT NULL,
    diagnosis      TEXT NOT NULL CHECK (
                       diagnosis IN (
                           'GENUINE_GRASP',
                           'PARROTING',
                           'LOST',
                           'LOCALIZED_GAP',
                           'SLIP'
                       )
                   ),
    assisted       INTEGER NOT NULL DEFAULT 0 CHECK (assisted IN (0, 1)),
    credit_awarded REAL NOT NULL DEFAULT 0.0,
    notes          TEXT NOT NULL DEFAULT '',
    created_at     TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 9. remediation_stack
CREATE TABLE IF NOT EXISTS remediation_stack (
    stack_id   TEXT PRIMARY KEY,
    student_id TEXT NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
    node_id    TEXT NOT NULL REFERENCES nodes(node_id) ON DELETE CASCADE,
    kp_id      TEXT REFERENCES knowledge_points(kp_id) ON DELETE SET NULL,
    reason     TEXT NOT NULL,
    depth      INTEGER NOT NULL DEFAULT 1 CHECK (depth >= 1),
    active     INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Recommended Indexes
CREATE INDEX IF NOT EXISTS idx_nodes_scope ON nodes(scope_id, node_role);
CREATE INDEX IF NOT EXISTS idx_edges_src ON edges(scope_id, src_node_id, edge_type);
CREATE INDEX IF NOT EXISTS idx_edges_dst ON edges(scope_id, dst_node_id, edge_type);
CREATE INDEX IF NOT EXISTS idx_kps_node ON knowledge_points(node_id, kp_index);
CREATE INDEX IF NOT EXISTS idx_questions_kp ON questions(kp_id, rinse_status);
CREATE INDEX IF NOT EXISTS idx_mastery_due ON mastery_state(student_id, due_day, status);
CREATE INDEX IF NOT EXISTS idx_attempts_student_node ON attempts(student_id, node_id, simulated_day);
CREATE INDEX IF NOT EXISTS idx_remediation_active ON remediation_stack(student_id, active, depth);
```

### 8.1 Canonical JSON Column Payloads
- **`scopes.abstraction_axioms_json`:** `Array<{axiom_id, statement, guarantees: string[], out_of_scope_boundary: string}>`
- **`scopes.mastery_gate_json`:** `{min_mastery_score: number, min_consecutive_unguided_passes: number, required_bloom_tier: "L1"|"L2"|"L3"|"L4", allow_assisted_pass: false}`
- **`nodes.sources_json`:** `Array<{role: "spine"|"feeder"|"spec"|"contrast", title: string, locator: string, claim: string}>`
- **`knowledge_points.worked_example_json`:** `{scenario: string, subgoals: Array<{label: string, explanation: string, trace?: string}>, code_snippet?: string, code_lang?: string, final_result: string}`
- **`knowledge_points.key_prerequisites_json`:** `Array<{node_id: string, kp_id?: string, reason: string}>` (or `string[]` of `node_id`s)
- **`questions.rubric_json`:** `{must_demonstrate: string[], parrot_traps: string[], localized_gap_signals: string[], slip_tolerance: string}`
- **`questions.verifier_spec_json`:** `{mode: "exact"|"numeric"|"code_trace"|"rubric_only", expected_values?: object, test_cases?: Array<{input: any, output: any}>}`
- **`mastery_state.failure_notes_json`:** `Array<{day: number, kp_id: string, diagnosis: string, summary: string}>`

---

## 9. MCP Server Tool Contract (`knowledge-rinser`, 12 Tools)

The local MCP server (`knowledge-rinser`) exposes exactly **12 tools** over stdio. Every tool returns structured JSON with clear error messages on schema or invariant violations (e.g., DAG cycle rejection, Bloom L5/L6 rejection, Axiom boundary violation).

### 9.1 Knowledge Graph Authoring & Inspection Tools (7 Tools)

| # | Tool Name | Purpose & Key Inputs | Returns / Enforced Invariants |
| :-: | :--- | :--- | :--- |
| 1 | **`kg_create_scope`** | Create or update a curriculum scope (`scope_id`, `title`, `spine_source`, `abstraction_axioms`, `mastery_gate`). | Persisted scope object. Validates at least 1 Abstraction Axiom and `allow_assisted_pass = false`. |
| 2 | **`kg_upsert_node`** | Create or update a concept node (`node_id`, `scope_id`, `title`, `summary`, `node_role`, `expansion_status`, `bedrock_tier`, `bloom_ceiling`, `difficulty`, `sources`, `mental_model_notes`). | Persisted node. Enforces `bloom_ceiling ∈ L1..L4`, `difficulty > 0`, and valid `node_role`. |
| 3 | **`kg_upsert_edge`** | Create or update a `PREREQUISITE`, `ENCOMPASSING`, or `CONTRASTS_WITH` edge (`scope_id`, `src_node_id`, `dst_node_id`, `edge_type`, `weight`, `axis_or_note`). | Persisted edge. **Rejects any `PREREQUISITE` or `ENCOMPASSING` edge that introduces a cycle**; enforces `0 < weight <= 1`. |
| 4 | **`kg_upsert_kp_and_question`** | Atomically upsert a Knowledge Point and one or more attached questions (`node_id`, `kp_id`, `kp_index`, `title`, `bloom_level`, `micro_read`, `worked_example`, `key_prerequisites`, `scaffolding_level`, `questions[]`). | Persisted KP + questions. Enforces `bloom_level <= node.bloom_ceiling` and valid `question_kind` / `rinse_status`. |
| 5 | **`kg_get_knowledge_front`** | Fetch the holistic view of a scope (`scope_id`, optional `student_id`, optional `include_horizon`). | Scope contract, Abstraction Axioms, all nodes grouped by zone, edges (including `CONTRASTS_WITH` pairs), KP counts, and optional student mastery overlay. |
| 6 | **`kg_get_prerequisites`** | Traverse the dependency & encompassing graph around a node (`node_id`, optional `direction="down"|"up"|"both"`, optional `max_depth`). | Ordered prerequisite chain, KP-level `key_prerequisites`, encompassing weights, `CONTRASTS_WITH` neighbors, and terminating bedrock/axiom markers. |
| 7 | **`kg_expand_floor_node`** | Perform **Dynamic Floor-Breaking**: attach canonicalized `dynamic_remedial` bridge node(s) below a failed floor/basic node (`scope_id`, `parent_node_id`, `bridge_nodes[]`, `edges[]`, `kps_and_questions[]`, `axiom_check_note`). | Newly persisted bridge nodes & edges. **Rejects expansion if `parent_node_id` is already `expansion_status='bedrock'`** (hard Axiom stop). |

### 9.2 Adaptive Learner, FIRe & Remediation Tools (4 Tools)

| # | Tool Name | Purpose & Key Inputs | Returns / Enforced Invariants |
| :-: | :--- | :--- | :--- |
| 8 | **`learner_get_next_task`** | Select the next optimal learning task (`student_id`, `scope_id`, `simulated_day`). | Priority-ordered task (`remediation` > `compressed_review` > `border_probe` > `frontier_lesson`) with target `node`, `kp`, `question` (prefers `rinse_status='rinsed'`, avoids recently failed exact prompt on retry), `covered_due_nodes[]`, and FIRe gate warnings. |
| 9 | **`learner_get_mastery`** | Retrieve complete mastery snapshot (`student_id`, `scope_id`, optional `node_id`). | Student profile, per-node `mastery_state` rows, active `remediation_stack`, recent `attempts`, due count, and nodes currently blocked by the FIRe `< 1.0` gate. |
| 10 | **`learner_record_attempt`** | Record a graded attempt and execute FIRe propagation (`student_id`, `node_id`, `kp_id`, `question_id`, `simulated_day`, `answer_text`, `diagnosis`, `assisted`, `notes`). | Recorded attempt, computed `credit_awarded` (**forced `0.0` whenever `assisted=true`**), updated `mastery_state`, list of downward FIRe implicit updates (showing gated/discarded nodes explicitly!), upward penalties if failed, and `needs_floor_break` hint. |
| 11 | **`learner_push_or_pop_remediation`** | Manage the learner's remediation stack (`student_id`, `action="push"|"pop"|"peek"`, optional `node_id`, `kp_id`, `reason`). | Updated active `remediation_stack` ordered by `depth DESC`. Marks suspended node `status='remediating'` on push; restores parent to `border_probing` on pop. |

### 9.3 Rinsing & Simulation Tool (1 Tool)

| # | Tool Name | Purpose & Key Inputs | Returns / Enforced Invariants |
| :-: | :--- | :--- | :--- |
| 12 | **`sim_run_rinse_report`** | Run the 5-stage multi-pass simulator across `strong`, `parrot`, `normal`, and `weak` archetypes (`scope_id`, optional `node_ids[]`, optional `days=14`, optional `auto_flag=true`, optional `seed`). | Structured rinse report: per-question pass/fail rates by archetype, detected signals (`strong_failure`, `parrot_exploit`, `scaffolding_cliff`, `trivial_ceiling`, `wm_overload`), FIRe `< 1.0` gate verification metrics, dynamic floor-breaking trace, and automatically updated `rinse_status` counts (`rinsed` / `flagged` / `retired`). |

---

## 10. OpenCode V2 Integration & Setup Guide

### 10.1 Local MCP Server Configuration (`opencode.jsonc`)
OpenCode V2 registers MCP servers under `mcp.servers` (never directly under `mcp`). Because our local Python/SQLite MCP server speaks standard MCP stdio `initialize`, set `"protocol": "legacy"` to skip the 2026-07-28 discovery probe and eliminate startup overhead.

```jsonc
// knowledge-rinser/opencode.jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "knowledge-rinser": {
        "type": "local",
        "protocol": "legacy",
        "command": [
          "uv",
          "run",
          "--project",
          ".",
          "python",
          "-m",
          "knowledge_rinser.mcp_server",
          "--seed-paging"
        ],
        "cwd": ".",
        "environment": {
          "KNOWLEDGE_RINSER_DB": "./data/knowledge_rinser.db",
          "PYTHONUNBUFFERED": "1"
        }
      }
    }
  }
}
```

### 10.2 Installing the OpenCode V2 Skill
In OpenCode V2, a skill's ID is derived from its directory name containing `SKILL.md`:

- **Recommended (Project-Local Discovery):** Copy or symlink `knowledge-rinser/skill/` to:
  ```text
  .opencode/skills/knowledge-rinser/
  ├── SKILL.md
  └── references/
      ├── bloom-l1-l4-rubric.md
      └── extraction-prompts.md
  ```
  OpenCode automatically discovers this skill with ID **`knowledge-rinser`** (invocable as `@knowledge-rinser` or via the `skill` tool).
- **Global Installation:** Place the same directory at `~/.config/opencode/skills/knowledge-rinser/`.
- **Important Path Note for `skills` Config Array:** If you register a custom parent directory in `opencode.jsonc` (`"skills": ["./custom-skills"]`), ensure the directory directly containing `SKILL.md` is named `knowledge-rinser/` so the derived skill ID is `knowledge-rinser` (not `skill`).

### 10.3 Tool Naming & Live Reload
- **Code Mode (OpenCode V2 default):** Tools are called inside `execute` under the server namespace:
  ```js
  await tools["knowledge-rinser"].learner_get_next_task({
    student_id: "human_1",
    scope_id: "os_memory_paging_v1",
    simulated_day: 1
  });
  ```
- **Direct Tool Mode (`"codemode": false`):** Tools appear directly as `knowledge-rinser_kg_create_scope`, `knowledge-rinser_learner_get_next_task`, etc.
- **No Restart Required:** OpenCode V2 watches `opencode.jsonc` and `.opencode/skills/` and reloads changes live on save. Run `opencode mcp list` (or `/mcps` in the TUI) to confirm `✓ knowledge-rinser connected`, or `/reload` to force a refresh.
