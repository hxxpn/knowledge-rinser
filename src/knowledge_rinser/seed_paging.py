"""Rich Memory Paging concept-formation seed grounded in OSTEP Ch. 18-20 & CS:APP Ch. 9."""

from __future__ import annotations

from typing import Any

from .db import KnowledgeRinserDB

SCOPE_ID = "memory_paging"

ABSTRACTION_AXIOMS = [
    "RAM is a flat, 0-indexed array of numbered byte slots (physical addresses 0..N-1).",
    "The hardware MMU intercepts every CPU memory access and translates a virtual address into a physical address using the active process's page-table base register (e.g., CR3/PTBR).",
    "Transistors, DRAM capacitor refresh, voltage signaling, and bus timing physics are strictly out of scope.",
]

# Dynamic floor-breaking blueprints used when a learner fails an unexpanded floor node.
FLOOR_EXPANSION_CATALOG: dict[str, list[dict[str, Any]]] = {
    "chunk_and_offset_split": [
        {
            "node_id": "integer_div_mod_chunks",
            "title": "Splitting a Position into Row & Column with Integer Division (// and %)",
            "summary": "Any flat index in fixed-size boxes splits cleanly into box_number = idx // size and offset = idx % size.",
            "node_role": "dynamic_remedial",
            "bedrock_tier": 1,
            "bloom_ceiling": "L2",
            "difficulty": 0.25,
            "mental_model_notes": (
                "Think of numbered mailboxes in rows of 100: mailbox 247 is in row 2 (247 // 100), "
                "slot 47 (247 % 100). This rests directly on Axiom #1 (flat numbered slots)."
            ),
            "prereq_weight": 1.0,
            "encompassing_weight": 0.65,
            "kps": [
                {
                    "kp_id": "kp_div_mod_1",
                    "kp_index": 1,
                    "title": "Decimal Box-and-Slot Splitting",
                    "bloom_level": "L2",
                    "micro_read": (
                        "When RAM is sliced into equal 100-byte boxes, every byte address has two parts: "
                        "which box it lives in (address // 100) and how many steps inside that box (address % 100)."
                    ),
                    "worked_example": {
                        "lang": "python",
                        "code": "addr = 247\nbox_size = 100\nbox = addr // box_size     # 2\noffset = addr % box_size   # 47\nassert box * box_size + offset == addr",
                        "visual": "Box 0: [0..99] | Box 1: [100..199] | Box 2: [200..299] -> 247 is Box 2, slot +47",
                    },
                    "key_prerequisites": ["addr_vs_value"],
                    "scaffolding_level": "high",
                    "questions": [
                        {
                            "question_id": "q_div_mod_trace",
                            "bloom_level": "L2",
                            "question_kind": "trace",
                            "prompt": "If each memory chunk holds 100 bytes, what are the chunk number and offset of byte address 538?",
                            "code_snippet": "addr = 538\nchunk = addr // 100\noffset = addr % 100",
                            "code_lang": "python",
                            "expected_answer": "chunk = 5, offset = 38",
                            "rubric": {"must_state": ["chunk 5", "offset 38"]},
                            "verifier_spec": {
                                "required_any_groups": [["5"], ["38"]],
                                "buzzword_traps": ["virtual memory", "page table", "fragmentation"],
                            },
                            "is_anti_echo": True,
                        },
                        {
                            "question_id": "q_div_mod_transfer",
                            "bloom_level": "L2",
                            "question_kind": "transfer",
                            "prompt": "Now suppose each chunk holds 64 bytes. What are the chunk number and offset of byte address 133?",
                            "code_snippet": "chunk = 133 // 64\noffset = 133 % 64",
                            "code_lang": "python",
                            "expected_answer": "chunk = 2, offset = 5 (since 2 * 64 + 5 = 133)",
                            "rubric": {"must_state": ["chunk 2", "offset 5"]},
                            "verifier_spec": {
                                "required_any_groups": [["2"], ["5"]],
                                "buzzword_traps": ["virtual memory", "page table"],
                            },
                            "is_anti_echo": True,
                        },
                    ],
                }
            ],
        },
        {
            "node_id": "power_of_two_bit_masking",
            "title": "Why 4096-Byte Pages Split Cleanly via Bit Shifts & Hex Digits",
            "summary": "Because 4096 = 2^12 = 0x1000, dividing by 4096 is right-shifting 12 bits (top hex digits) and mod 4096 is masking the bottom 12 bits (last 3 hex digits).",
            "node_role": "dynamic_remedial",
            "bedrock_tier": 0,
            "bloom_ceiling": "L3",
            "difficulty": 0.35,
            "depends_on": ["integer_div_mod_chunks"],
            "mental_model_notes": (
                "Each hex digit is 4 bits, so 12 offset bits = exactly the last 3 hex digits! "
                "0x2A05 -> VPN 0x2, offset 0xA05. Zero slow division hardware needed."
            ),
            "prereq_weight": 1.0,
            "encompassing_weight": 0.7,
            "kps": [
                {
                    "kp_id": "kp_bitmask_1",
                    "kp_index": 1,
                    "title": "Hex & Bitwise Split for 4 KB (0x1000) Pages",
                    "bloom_level": "L2",
                    "micro_read": (
                        "In hex, 4096 is 0x1000 (12 zero bits). Therefore `va >> 12` drops the last 3 hex digits "
                        "to give the page number, and `va & 0xFFF` keeps the last 3 hex digits as the offset."
                    ),
                    "worked_example": {
                        "lang": "c",
                        "code": "uint32_t va = 0x3A14;\nuint32_t vpn = va >> 12;      // 0x3\nuint32_t off = va & 0xFFF;    // 0xA14",
                        "visual": "0x [ 3 ] [ A 1 4 ]  =>  VPN = 0x3, Offset = 0xA14",
                    },
                    "key_prerequisites": ["integer_div_mod_chunks"],
                    "scaffolding_level": "medium",
                    "questions": [
                        {
                            "question_id": "q_bitmask_trace",
                            "bloom_level": "L2",
                            "question_kind": "trace",
                            "prompt": "For 4 KB pages (0x1000), split virtual address 0x4B20 into VPN and offset.",
                            "code_snippet": "vpn = 0x4B20 >> 12\noffset = 0x4B20 & 0xFFF",
                            "code_lang": "python",
                            "expected_answer": "VPN = 0x4 (4), offset = 0xB20",
                            "rubric": {"must_state": ["0x4", "0xB20"]},
                            "verifier_spec": {
                                "required_any_groups": [["0x4", "vpn=4", "vpn = 4", "4"], ["0xb20", "b20"]],
                                "buzzword_traps": ["virtual memory", "tlb", "fragmentation"],
                            },
                            "is_anti_echo": True,
                        },
                        {
                            "question_id": "q_bitmask_transfer",
                            "bloom_level": "L3",
                            "question_kind": "transfer",
                            "prompt": "Now assume 256-byte pages (0x100 = 2^8). What are the VPN and offset of virtual address 0x1F42?",
                            "code_snippet": "vpn = 0x1F42 >> 8\noffset = 0x1F42 & 0xFF",
                            "code_lang": "python",
                            "expected_answer": "VPN = 0x1F (31), offset = 0x42",
                            "rubric": {"must_state": ["0x1F", "0x42"]},
                            "verifier_spec": {
                                "required_any_groups": [["0x1f", "1f", "31"], ["0x42", "42"]],
                                "buzzword_traps": ["virtual memory", "page table"],
                            },
                            "is_anti_echo": True,
                        },
                    ],
                }
            ],
        },
    ],
    "lookup_indirection": [
        {
            "node_id": "array_index_lookup",
            "title": "Using a Number as an Index into a Mapping Table",
            "summary": "A lookup table is just an array where input index i retrieves stored output slot table[i].",
            "node_role": "dynamic_remedial",
            "bedrock_tier": 1,
            "bloom_ceiling": "L2",
            "difficulty": 0.25,
            "mental_model_notes": "A coat-check ticket #2 does not store your coat; you hand ticket #2 to the table and get locker #7.",
            "kps": [
                {
                    "kp_id": "kp_array_idx_1",
                    "kp_index": 1,
                    "title": "One-Hop Table Lookup",
                    "bloom_level": "L2",
                    "micro_read": "Given `table = [5, 2, 7]`, looking up ticket `2` returns `table[2] == 7`.",
                    "worked_example": {
                        "lang": "python",
                        "code": "locker_map = [5, 2, 7]\nphysical_locker = locker_map[2]  # 7",
                    },
                    "key_prerequisites": ["addr_vs_value"],
                    "scaffolding_level": "high",
                    "questions": [
                        {
                            "question_id": "q_array_idx_trace",
                            "bloom_level": "L2",
                            "question_kind": "trace",
                            "prompt": "Given `frame_map = [9, 4, 6, 1]`, what physical frame does `frame_map[2]` return?",
                            "code_snippet": "frame_map = [9, 4, 6, 1]\nprint(frame_map[2])",
                            "code_lang": "python",
                            "expected_answer": "6",
                            "rubric": {"must_state": ["6"]},
                            "verifier_spec": {
                                "required_any_groups": [["6"]],
                                "buzzword_traps": ["virtual memory", "page table"],
                            },
                            "is_anti_echo": True,
                        }
                    ],
                }
            ],
        }
    ],
    "virtual_isolation_need": [
        {
            "node_id": "shared_ram_collision_demo",
            "title": "Two Programs Writing to the Same Raw RAM Address Collide",
            "summary": "Without translation, two programs writing to physical byte 0x1004 silently corrupt each other's data.",
            "node_role": "dynamic_remedial",
            "bedrock_tier": 1,
            "bloom_ceiling": "L2",
            "difficulty": 0.25,
            "mental_model_notes": "If two students share one locker #1004, the second student's notebook overwrites the first.",
            "kps": [
                {
                    "kp_id": "kp_collision_1",
                    "kp_index": 1,
                    "title": "Tracing an Unprotected RAM Overwrite",
                    "bloom_level": "L2",
                    "micro_read": "When RAM has no address translation, `ram[0x1004] = 99` from Process B destroys Process A's `42`.",
                    "worked_example": {
                        "lang": "python",
                        "code": "ram = {0x1004: 42}   # Process A writes 42\nram[0x1004] = 99     # Process B writes 99\n# Process A reads 99 instead of 42!",
                    },
                    "key_prerequisites": ["addr_vs_value"],
                    "scaffolding_level": "high",
                    "questions": [
                        {
                            "question_id": "q_collision_trace",
                            "bloom_level": "L2",
                            "question_kind": "trace",
                            "prompt": "Without virtual memory, Process A stores 10 at physical 0x2000, then Process B stores 77 at physical 0x2000. What does Process A read back from 0x2000?",
                            "code_snippet": "ram[0x2000] = 10  # A\nram[0x2000] = 77  # B",
                            "code_lang": "python",
                            "expected_answer": "77 (Process A's 10 was overwritten/corrupted by Process B)",
                            "rubric": {"must_state": ["77", "overwritten"]},
                            "verifier_spec": {
                                "required_any_groups": [["77"]],
                                "buzzword_traps": ["page table", "tlb"],
                            },
                            "is_anti_echo": True,
                        }
                    ],
                }
            ],
        }
    ],
}


def seed_memory_paging(db: KnowledgeRinserDB) -> dict[str, Any]:
    """Populate the complete Memory Paging concept-formation Knowledge Graph."""
    scope = db.create_scope(
        scope_id=SCOPE_ID,
        title="Virtual Memory & Paging: Building a Crystal-Clear Mental Model",
        spine_source="OSTEP Ch. 18-20 (Arpaci-Dusseau) & CS:APP Ch. 9 (Bryant & O'Hallaron)",
        abstraction_axioms=ABSTRACTION_AXIOMS,
        mastery_gate={
            "min_unguided_passes": 2,
            "require_transfer_or_trace": True,
            "allow_assisted_mastery": False,
            "max_bloom": "L4",
        },
    )

    # ------------------------------------------------------------------
    # 1. Nodes (4 Load-Bearing Basics + 5 Core + 2 Horizon = 11 nodes)
    # ------------------------------------------------------------------
    nodes_spec = [
        # Layer 0: Bedrock Load-Bearing Basic
        {
            "node_id": "addr_vs_value",
            "title": "Address vs. Value (Pointers as Mailbox Numbers)",
            "summary": "RAM is a giant array of numbered byte slots: an address identifies which slot, while the value is the bytes stored inside that slot.",
            "node_role": "load_bearing_basic",
            "expansion_status": "bedrock",
            "bedrock_tier": 1,
            "bloom_ceiling": "L3",
            "difficulty": 0.35,
            "sources": ["CS:APP Ch. 9.1", "OSTEP Ch. 13"],
            "mental_model_notes": (
                "Mailbox #0x1004 is the ADDRESS; the integer 42 sitting inside mailbox #0x1004 is the VALUE. "
                "In C, &x gives the mailbox number and *p walks to mailbox p to read its contents."
            ),
        },
        # Layer 1: 3 Unexpanded Floor / Load-Bearing Basics
        {
            "node_id": "virtual_isolation_need",
            "title": "Why Processes Need Private Virtual Address Spaces",
            "summary": "Multiple running programs expect identical code/heap addresses (like 0x1004); virtual memory gives each process the illusion of private RAM so they never collide.",
            "node_role": "floor_boundary",
            "expansion_status": "unexpanded",
            "bedrock_tier": 0,
            "bloom_ceiling": "L3",
            "difficulty": 0.45,
            "sources": ["OSTEP Ch. 13", "OSTEP Ch. 15"],
            "mental_model_notes": (
                "Every process sees its own private apartment building numbered 0..Max, while the OS secretly maps "
                "each apartment to non-overlapping physical rooms in real RAM."
            ),
        },
        {
            "node_id": "lookup_indirection",
            "title": "Table Indirection: Mapping a Logical Key to a Physical Slot",
            "summary": "Before mentioning hardware jargon, a page table is simply a per-process lookup array mapping logical chunk numbers to physical frame numbers.",
            "node_role": "load_bearing_basic",
            "expansion_status": "unexpanded",
            "bedrock_tier": 0,
            "bloom_ceiling": "L3",
            "difficulty": 0.45,
            "sources": ["OSTEP Ch. 18.1"],
            "mental_model_notes": (
                "Just like `physical_frame = page_table[virtual_page]`, adding one table lookup lets the OS "
                "place a process's chunks anywhere in physical RAM without moving the program's pointers."
            ),
        },
        {
            "node_id": "chunk_and_offset_split",
            "title": "Fixed-Size Chunks: Splitting an Address into VPN + Offset",
            "summary": "Slicing address spaces into uniform power-of-2 pages lets hardware split any virtual address into high bits (VPN) and low bits (byte offset) with zero arithmetic division.",
            "node_role": "floor_boundary",
            "expansion_status": "unexpanded",
            "bedrock_tier": 0,
            "bloom_ceiling": "L3",
            "difficulty": 0.50,
            "sources": ["OSTEP Ch. 18.1-18.2", "CS:APP Ch. 9.6"],
            "mental_model_notes": (
                "For 4 KB pages (0x1000 = 2^12), the bottom 12 bits (last 3 hex digits) are the byte offset inside the page, "
                "and the remaining upper bits are the Virtual Page Number (VPN). Offset NEVER changes during translation!"
            ),
        },
        # Layer 2-4: 5 Core Concept-Formation Nodes
        {
            "node_id": "basic_paging_model",
            "title": "The Basic Paging Mental Model (Pages, Frames & Per-Process Page Tables)",
            "summary": "Virtual memory is chopped into fixed-size Pages and physical RAM into equal-size Frames; each process owns its own Page Table so two processes can dereference 0x1004 and land in totally separate physical RAM.",
            "node_role": "core",
            "expansion_status": "expanded",
            "bedrock_tier": 0,
            "bloom_ceiling": "L4",
            "difficulty": 0.55,
            "sources": ["OSTEP Ch. 18.1-18.3", "CS:APP Ch. 9.3"],
            "mental_model_notes": (
                "Picture two processes, A and B, both reading virtual address 0x1004. "
                "Process A's page table maps VPN 1 -> PFN 3 (physical 0x3004 = 42). "
                "Process B's page table maps VPN 1 -> PFN 7 (physical 0x7004 = 99). "
                "Same virtual address, zero collision!"
            ),
        },
        {
            "node_id": "address_translation_vpn_offset",
            "title": "Hardware Address Translation: VPN -> PFN, Offset Preservation & PTE Control Bits",
            "summary": "The MMU extracts VPN and offset, reads PTE = PTBR[VPN], checks Valid/Present and R/W/X protection bits, and concatenates PFN with the unchanged offset to form the physical address.",
            "node_role": "core",
            "expansion_status": "expanded",
            "bedrock_tier": 0,
            "bloom_ceiling": "L4",
            "difficulty": 0.65,
            "sources": ["OSTEP Ch. 18.3-18.4", "CS:APP Ch. 9.6.1"],
            "mental_model_notes": (
                "Translation is surgical: ONLY the VPN gets swapped for a PFN. The offset rides along untouched! "
                "If Valid=0, the MMU traps to the OS instead of touching RAM."
            ),
        },
        {
            "node_id": "page_table_size_and_multilevel",
            "title": "Why Flat Page Tables Explode & How Multi-Level Page Tables Save RAM",
            "summary": "A 32-bit flat page table with 4 KB pages requires 4 MB per process even for tiny programs; multi-level page trees allocate sub-tables only for used address regions, eliminating empty entries.",
            "node_role": "core",
            "expansion_status": "expanded",
            "bedrock_tier": 0,
            "bloom_ceiling": "L4",
            "difficulty": 0.75,
            "sources": ["OSTEP Ch. 20.1-20.3", "CS:APP Ch. 9.6.3"],
            "mental_model_notes": (
                "A flat page table is a 1-million-slot phonebook printed per process even if you only have 3 contacts. "
                "A 2-level page directory is a table of contents: if an entire 4 MB virtual region is unused, its Page Directory Entry is invalid (None) and costs 0 bytes of sub-table RAM!"
            ),
        },
        {
            "node_id": "tlb_caching",
            "title": "The TLB: Fixing Paging's Extra Memory Reads & Context-Switch Costs",
            "summary": "Every virtual memory access would require extra RAM reads to walk the page table; the Translation Lookaside Buffer (TLB) caches hot VPN->PFN pairs inside the CPU using spatial and temporal locality.",
            "node_role": "core",
            "expansion_status": "expanded",
            "bedrock_tier": 0,
            "bloom_ceiling": "L4",
            "difficulty": 0.75,
            "sources": ["OSTEP Ch. 19", "CS:APP Ch. 9.6.2"],
            "mental_model_notes": (
                "Think of the TLB as a tiny 64-entry sticky-note pad taped right onto the CPU. "
                "Scanning a 1024-int array (4096 bytes = 1 page) causes 1 TLB miss and 1023 ultra-fast TLB hits! "
                "On context switch, either flush the TLB or tag entries with an ASID so Process B never uses Process A's mapping."
            ),
        },
        {
            "node_id": "paging_vs_segmentation_and_swapping",
            "title": "Comparing Paging vs. Segmentation, Multi-Level Tables, TLB & Disk Swapping",
            "summary": "Crystallizes the architectural boundaries: Paging vs Segmentation (external vs internal fragmentation), Paging vs Disk Swapping (translation vs demand-paged backing store), Flat vs Multi-Level (RAM vs walk latency), and Page Table vs TLB (authoritative map vs hot cache).",
            "node_role": "core",
            "expansion_status": "expanded",
            "bedrock_tier": 0,
            "bloom_ceiling": "L4",
            "difficulty": 0.80,
            "sources": ["OSTEP Ch. 16, 18-21", "CS:APP Ch. 9.3-9.7"],
            "mental_model_notes": (
                "Do NOT confuse Paging with Swapping! Paging works purely in RAM to translate addresses and eliminate external fragmentation. "
                "Swapping/demand paging is a policy layered ON TOP of paging using the PTE's Present bit to spill cold pages to disk."
            ),
        },
        # Horizon stubs (out of core mastery gate)
        {
            "node_id": "page_replacement_policies",
            "title": "Page Replacement Policies (LRU, Clock, Belady's Anomaly & Thrashing)",
            "summary": "Horizon topic (OSTEP Ch. 22): deciding which physical frame to evict to disk when RAM is full.",
            "node_role": "horizon",
            "expansion_status": "unexpanded",
            "bedrock_tier": 0,
            "bloom_ceiling": "L4",
            "difficulty": 0.85,
            "sources": ["OSTEP Ch. 22"],
            "mental_model_notes": "Next frontier after core paging mastery.",
        },
        {
            "node_id": "copy_on_write_fork",
            "title": "Copy-on-Write (COW) fork() Using Shared Read-Only PTEs",
            "summary": "Horizon topic (OSTEP Ch. 23): how Unix fork() shares frames read-only between parent and child and duplicates a page lazily only on write fault.",
            "node_role": "horizon",
            "expansion_status": "unexpanded",
            "bedrock_tier": 0,
            "bloom_ceiling": "L4",
            "difficulty": 0.85,
            "sources": ["OSTEP Ch. 23", "CS:APP Ch. 9.8"],
            "mental_model_notes": "Real-world payoff of PTE protection bits + page faults.",
        },
    ]

    for n in nodes_spec:
        db.upsert_node(scope_id=SCOPE_ID, **n)

    # ------------------------------------------------------------------
    # 2. Edges: PREREQUISITE, ENCOMPASSING, CONTRASTS_WITH
    # ------------------------------------------------------------------
    prereq_edges = [
        ("addr_vs_value", "virtual_isolation_need", 1.0, "Must distinguish address from stored value to see address collision"),
        ("addr_vs_value", "lookup_indirection", 1.0, "Must grasp slot indexing before indirect lookup"),
        ("addr_vs_value", "chunk_and_offset_split", 1.0, "Addresses are flat numbers that can be partitioned"),
        ("virtual_isolation_need", "basic_paging_model", 1.0, "Motivates per-process page tables"),
        ("lookup_indirection", "basic_paging_model", 1.0, "Page table is an indirection lookup array"),
        ("chunk_and_offset_split", "basic_paging_model", 1.0, "Paging maps whole fixed-size chunks"),
        ("basic_paging_model", "address_translation_vpn_offset", 1.0, "Operationalizes paging into bit-level translation + PTE checks"),
        ("address_translation_vpn_offset", "page_table_size_and_multilevel", 1.0, "PTE size & VPN width determine flat table memory explosion"),
        ("address_translation_vpn_offset", "tlb_caching", 1.0, "TLB caches VPN->PFN translations produced by address translation"),
        ("page_table_size_and_multilevel", "paging_vs_segmentation_and_swapping", 1.0, "Compares flat vs multi-level space/time tradeoffs"),
        ("tlb_caching", "paging_vs_segmentation_and_swapping", 1.0, "Compares page-table walks vs TLB hits"),
        ("paging_vs_segmentation_and_swapping", "page_replacement_policies", 1.0, "Builds on demand-paging & present-bit faults"),
        ("paging_vs_segmentation_and_swapping", "copy_on_write_fork", 1.0, "Builds on PTE protection bits and shared physical frames"),
    ]
    for src, dst, w, note in prereq_edges:
        db.upsert_edge(SCOPE_ID, src, dst, "PREREQUISITE", weight=w, axis_or_note=note)

    encompassing_edges = [
        ("basic_paging_model", "virtual_isolation_need", 0.60, "Tracing two processes at 0x1004 exercises isolation"),
        ("basic_paging_model", "lookup_indirection", 0.70, "Walking a page table exercises table indirection"),
        ("basic_paging_model", "chunk_and_offset_split", 0.55, "Splitting 0x1004 into VPN+offset exercises chunking"),
        ("address_translation_vpn_offset", "basic_paging_model", 0.80, "Full translation encompasses basic page->frame model"),
        ("address_translation_vpn_offset", "chunk_and_offset_split", 0.75, "Extracting VPN and preserving offset directly practices bit-splitting"),
        ("address_translation_vpn_offset", "lookup_indirection", 0.65, "Indexing PTE array practices indirection"),
        ("page_table_size_and_multilevel", "address_translation_vpn_offset", 0.70, "2-level walk encompasses single-level translation"),
        ("tlb_caching", "address_translation_vpn_offset", 0.75, "TLB miss falls back to full VPN->PFN translation"),
        ("paging_vs_segmentation_and_swapping", "page_table_size_and_multilevel", 0.65, "Synthesis encompasses multi-level table tradeoffs"),
        ("paging_vs_segmentation_and_swapping", "tlb_caching", 0.65, "Synthesis encompasses TLB walk-avoidance"),
        ("paging_vs_segmentation_and_swapping", "basic_paging_model", 0.60, "Synthesis encompasses core paging model"),
    ]
    for src, dst, w, note in encompassing_edges:
        db.upsert_edge(SCOPE_ID, src, dst, "ENCOMPASSING", weight=w, axis_or_note=note)

    contrast_edges = [
        (
            "basic_paging_model",
            "paging_vs_segmentation_and_swapping",
            "Paging (fixed-size frames, zero external fragmentation, small internal fragmentation) vs Segmentation (variable-size segments, external fragmentation)",
        ),
        (
            "address_translation_vpn_offset",
            "page_table_size_and_multilevel",
            "Single-Level Flat Page Table (1 extra RAM read, huge contiguous table) vs Multi-Level Tree (sparse RAM, multiple walk reads)",
        ),
        (
            "basic_paging_model",
            "tlb_caching",
            "Page Table in RAM (complete authoritative map, slow) vs TLB on CPU (tiny fast cache of hot VPN->PFN entries, needs flush or ASID)",
        ),
        (
            "address_translation_vpn_offset",
            "paging_vs_segmentation_and_swapping",
            "Paging (hardware address translation in RAM) vs Disk Swapping / Demand Paging (moving cold pages to disk via Present bit + page fault)",
        ),
    ]
    for src, dst, note in contrast_edges:
        db.upsert_edge(SCOPE_ID, src, dst, "CONTRASTS_WITH", weight=1.0, axis_or_note=note)

    # ------------------------------------------------------------------
    # 3. Knowledge Points & Questions (Python + C snippets, anti-echo!)
    # ------------------------------------------------------------------
    kps_and_questions: list[dict[str, Any]] = [
        # --- Node 1: addr_vs_value (bedrock_tier=1) ---
        {
            "kp_id": "kp_addr_val_1",
            "node_id": "addr_vs_value",
            "kp_index": 1,
            "title": "Distinguishing Slot Number (Address) from Slot Contents (Value)",
            "bloom_level": "L2",
            "micro_read": (
                "RAM is an array of numbered byte slots. An address (like 0x1004) tells the CPU *which slot* "
                "to visit; the value (like 42) is *what sits inside* that slot. In C, `&x` yields the address "
                "and `*p` reads the value at address `p`."
            ),
            "worked_example": {
                "lang": "c",
                "code": (
                    "int x = 42;       // Stored at mailbox 0x1004\n"
                    "int *p = &x;      // p holds the ADDRESS 0x1004\n"
                    "int y = *p;       // Walk to 0x1004 -> read VALUE 42"
                ),
                "visual": "RAM[0x1004] = 42  |  p = 0x1004  |  *p = 42",
            },
            "key_prerequisites": [],
            "scaffolding_level": "high",
            "questions": [
                {
                    "question_id": "q_addr_val_intro",
                    "bloom_level": "L1",
                    "question_kind": "intro_probe",
                    "prompt": "In `int x = 42; int *p = &x;` where `x` lives at byte slot `0x1004`, what is the difference between `p` and `*p`?",
                    "code_snippet": "int x = 42;   // located at 0x1004\nint *p = &x;",
                    "code_lang": "c",
                    "expected_answer": "p holds the address 0x1004, while *p dereferences it to read the value 42.",
                    "rubric": {"must_distinguish": ["p = 0x1004 (address)", "*p = 42 (value)"]},
                    "verifier_spec": {
                        "required_any_groups": [["0x1004", "address"], ["42", "value"]],
                        "buzzword_traps": ["virtual memory", "page table", "tlb"],
                    },
                    "is_anti_echo": False,
                },
                {
                    "question_id": "q_addr_val_trace",
                    "bloom_level": "L2",
                    "question_kind": "trace",
                    "prompt": "Trace the Python RAM array below. After `*p = 99` (i.e. `ram[p] = 99`), what are `p` and `ram[p]`?",
                    "code_snippet": "ram = {0x2000: 15, 0x2004: 30}\np = 0x2004\nram[p] = 99",
                    "code_lang": "python",
                    "expected_answer": "p is still the address 0x2004, and ram[p] (the value at 0x2004) is now 99.",
                    "rubric": {"must_state": ["p = 0x2004", "ram[p] = 99"]},
                    "verifier_spec": {
                        "required_any_groups": [["0x2004"], ["99"]],
                        "buzzword_traps": ["virtual memory", "page table", "external fragmentation"],
                    },
                    "is_anti_echo": True,
                },
            ],
        },
        # --- Node 2: virtual_isolation_need ---
        {
            "kp_id": "kp_virt_iso_1",
            "node_id": "virtual_isolation_need",
            "kp_index": 1,
            "title": "Why Identical Program Addresses Collide Without Translation",
            "bloom_level": "L2",
            "micro_read": (
                "Two running copies of the same program both expect their variable `score` at address `0x1004`. "
                "If both touched raw physical RAM directly, Process B would overwrite Process A's variable! "
                "Virtual memory interposes a translator so each process thinks it owns `0x1004` privately."
            ),
            "worked_example": {
                "lang": "python",
                "code": (
                    "# Without isolation (raw physical RAM):\n"
                    "phys_ram = {}\n"
                    "phys_ram[0x1004] = 100   # Process A writes score=100\n"
                    "phys_ram[0x1004] = 250   # Process B writes score=250 -> clobbers A!\n"
                ),
                "visual": "Proc A (0x1004) --\\                  \n                   +--> Phys 0x1004 (COLLISION!)\nProc B (0x1004) --/",
            },
            "key_prerequisites": ["addr_vs_value"],
            "scaffolding_level": "medium",
            "questions": [
                {
                    "question_id": "q_virt_iso_intro",
                    "bloom_level": "L2",
                    "question_kind": "intro_probe",
                    "prompt": "Both Process A and Process B run the exact same compiled binary and write to address `0x1004`. What happens if the CPU sends `0x1004` straight to physical RAM without address translation?",
                    "code_snippet": "// Both Process A and B execute:\nint *score = (int *)0x1004;\n*score = my_score;",
                    "code_lang": "c",
                    "expected_answer": "They collide at the same physical byte 0x1004 and overwrite/corrupt each other's data.",
                    "rubric": {"must_state": ["same physical address", "overwrite/collide"]},
                    "verifier_spec": {
                        "required_any_groups": [["overwrite", "collide", "collision", "corrupt", "clobber"]],
                        "buzzword_traps": ["external fragmentation", "tlb caches", "multi-level"],
                    },
                    "is_anti_echo": False,
                },
                {
                    "question_id": "q_virt_iso_perturb",
                    "bloom_level": "L2",
                    "question_kind": "perturbation",
                    "prompt": "Process A stores 12 at virtual `0x1004` (mapped to physical `0x3004`). Process B stores 88 at virtual `0x1004` (mapped to physical `0x7004`). What value does Process A read back from virtual `0x1004`, and why?",
                    "code_snippet": "phys[0x3004] = 12  # Proc A's 0x1004\nphys[0x7004] = 88  # Proc B's 0x1004",
                    "code_lang": "python",
                    "expected_answer": "Process A reads 12 because its virtual 0x1004 translates to physical 0x3004, completely separate from Process B's 0x7004.",
                    "rubric": {"must_state": ["12", "0x3004", "separate physical location"]},
                    "verifier_spec": {
                        "required_any_groups": [["12"], ["0x3004", "3004"]],
                        "forbidden_misconceptions": ["88"],
                        "buzzword_traps": ["external fragmentation", "tlb", "swapping"],
                    },
                    "is_anti_echo": True,
                },
            ],
        },
        # --- Node 3: lookup_indirection ---
        {
            "kp_id": "kp_lookup_1",
            "node_id": "lookup_indirection",
            "kp_index": 1,
            "title": "Translating Logical Chunk IDs via a Lookup Table",
            "bloom_level": "L2",
            "micro_read": (
                "Indirection means never hardcoding where a chunk physically lives. Instead, the CPU looks up "
                "`physical_frame = table[virtual_page]`. Moving data in RAM only requires editing one integer "
                "in the table—not rewriting pointers in the user program."
            ),
            "worked_example": {
                "lang": "python",
                "code": (
                    "page_table = {0: 5, 1: 3, 2: 9}\n"
                    "pfn = page_table[1]   # virtual page 1 -> physical frame 3"
                ),
                "visual": "VPN 1  --->  [ page_table: 0->5, 1->3, 2->9 ]  --->  PFN 3",
            },
            "key_prerequisites": ["addr_vs_value"],
            "scaffolding_level": "medium",
            "questions": [
                {
                    "question_id": "q_lookup_trace",
                    "bloom_level": "L2",
                    "question_kind": "trace",
                    "prompt": "Given `pt_A = [8, 3, 6]` and `pt_B = [2, 7, 1]`, which physical frame does `pt_B[1]` map to?",
                    "code_snippet": "pt_A = [8, 3, 6]\npt_B = [2, 7, 1]\nframe = pt_B[1]",
                    "code_lang": "python",
                    "expected_answer": "Physical frame 7.",
                    "rubric": {"must_state": ["7"]},
                    "verifier_spec": {
                        "required_any_groups": [["7"]],
                        "buzzword_traps": ["virtual memory", "external fragmentation", "tlb"],
                    },
                    "is_anti_echo": True,
                },
                {
                    "question_id": "q_lookup_transfer",
                    "bloom_level": "L3",
                    "question_kind": "transfer",
                    "prompt": "Suppose the OS copies the contents of physical frame 3 into free physical frame 11. What single change in `pt_A = [8, 3, 6]` keeps Process A running without changing any pointer inside Process A?",
                    "code_snippet": "pt_A = [8, 3, 6]  # VPN 1 currently points to frame 3",
                    "code_lang": "python",
                    "expected_answer": "Update pt_A[1] = 11 so VPN 1 now maps to physical frame 11.",
                    "rubric": {"must_state": ["pt_A[1] = 11", "frame 11"]},
                    "verifier_spec": {
                        "required_any_groups": [["11"], ["pt_a[1]", "index 1", "vpn 1", "entry 1"]],
                        "buzzword_traps": ["external fragmentation", "swapping"],
                    },
                    "is_anti_echo": True,
                },
            ],
        },
        # --- Node 4: chunk_and_offset_split ---
        {
            "kp_id": "kp_chunk_1",
            "node_id": "chunk_and_offset_split",
            "kp_index": 1,
            "title": "Splitting Virtual Addresses into VPN and Byte Offset",
            "bloom_level": "L3",
            "micro_read": (
                "With 4 KB pages (`4096 = 2^12 = 0x1000`), every virtual address splits cleanly without slow division: "
                "the lower 12 bits (last 3 hex digits) are the byte offset inside the page, and the upper bits are "
                "the Virtual Page Number (VPN)."
            ),
            "worked_example": {
                "lang": "python",
                "code": (
                    "PAGE_BITS = 12              # 2^12 = 4096 = 0x1000\n"
                    "OFFSET_MASK = 0xFFF         # bottom 12 bits\n"
                    "va = 0x1004\n"
                    "vpn = va >> PAGE_BITS       # 0x1\n"
                    "offset = va & OFFSET_MASK   # 0x004"
                ),
                "visual": "VA 0x1004  =  [ VPN: 0x1 ] | [ Offset: 0x004 ]",
            },
            "key_prerequisites": ["addr_vs_value"],
            "scaffolding_level": "medium",
            "questions": [
                {
                    "question_id": "q_chunk_intro",
                    "bloom_level": "L2",
                    "question_kind": "intro_probe",
                    "prompt": "With 4 KB pages (`0x1000` bytes each), what are the VPN and byte offset of virtual address `0x2018`?",
                    "code_snippet": "vpn = 0x2018 >> 12\noffset = 0x2018 & 0xFFF",
                    "code_lang": "python",
                    "expected_answer": "VPN = 0x2 (2), offset = 0x018 (24 bytes).",
                    "rubric": {"must_state": ["VPN 2 / 0x2", "offset 0x018 / 0x18"]},
                    "verifier_spec": {
                        "required_any_groups": [["0x2", "vpn = 2", "vpn 2", "2"], ["0x018", "0x18", "018", "24"]],
                        "buzzword_traps": ["virtual memory", "external fragmentation", "page table"],
                    },
                    "is_anti_echo": True,
                },
                {
                    "question_id": "q_chunk_perturb",
                    "bloom_level": "L3",
                    "question_kind": "perturbation",
                    "prompt": "Perturbation: Shrink the page size from 4 KB (`2^12`) to 1 KB (`2^10 = 1024 = 0x400`). For virtual address `2565` (decimal), what are the VPN and decimal offset?",
                    "code_snippet": "page_size = 1024\nvpn = 2565 // page_size\noffset = 2565 % page_size",
                    "code_lang": "python",
                    "expected_answer": "VPN = 2, offset = 517 (since 2 * 1024 + 517 = 2565).",
                    "rubric": {"must_state": ["VPN = 2", "offset = 517"]},
                    "verifier_spec": {
                        "required_any_groups": [["2"], ["517"]],
                        "buzzword_traps": ["virtual memory", "page table", "external fragmentation"],
                    },
                    "is_anti_echo": True,
                },
            ],
        },
        # --- Node 5: basic_paging_model (Core) ---
        {
            "kp_id": "kp_basic_paging_1",
            "node_id": "basic_paging_model",
            "kp_index": 1,
            "title": "Two Processes Dereferencing 0x1004 via Separate Page Tables",
            "bloom_level": "L3",
            "micro_read": (
                "Paging slices each process's virtual address space into fixed-size Pages and physical RAM into "
                "same-sized Frames. Because each process has its own Page Table, Process A and Process B can both "
                "dereference `0x1004` yet read completely different physical frames with zero interference."
            ),
            "worked_example": {
                "lang": "python",
                "code": (
                    "PAGE_SIZE = 0x1000  # 4 KB\n"
                    "phys_ram = {0x3004: 42, 0x7004: 99}\n"
                    "pt_A = {0: 5, 1: 3}  # Proc A: VPN 1 -> PFN 3\n"
                    "pt_B = {0: 2, 1: 7}  # Proc B: VPN 1 -> PFN 7\n\n"
                    "def read_va(pt, va):\n"
                    "    vpn, off = va >> 12, va & 0xFFF\n"
                    "    pa = (pt[vpn] << 12) | off\n"
                    "    return pa, phys_ram[pa]\n\n"
                    "print(read_va(pt_A, 0x1004))  # (0x3004, 42)\n"
                    "print(read_va(pt_B, 0x1004))  # (0x7004, 99)"
                ),
                "visual": (
                    "Proc A VA 0x1004 -> [pt_A: VPN 1->PFN 3] -> Phys 0x3004 (= 42)\n"
                    "Proc B VA 0x1004 -> [pt_B: VPN 1->PFN 7] -> Phys 0x7004 (= 99)"
                ),
            },
            "key_prerequisites": ["virtual_isolation_need", "lookup_indirection", "chunk_and_offset_split"],
            "scaffolding_level": "medium",
            "questions": [
                {
                    "question_id": "q_basic_paging_intro",
                    "bloom_level": "L2",
                    "question_kind": "intro_probe",
                    "prompt": "Using the mini-MMU above (`PAGE_SIZE = 0x1000`, `pt_A = {0: 5, 1: 3}`, `pt_B = {0: 2, 1: 7}`), both Process A and Process B read virtual address `0x1004`. What physical address does Process A reach, and what physical address does Process B reach?",
                    "code_snippet": "pt_A = {0: 5, 1: 3}\npt_B = {0: 2, 1: 7}\nva = 0x1004  # 4 KB pages",
                    "code_lang": "python",
                    "expected_answer": "Process A translates 0x1004 -> physical 0x3004; Process B translates 0x1004 -> physical 0x7004.",
                    "rubric": {"must_state": ["0x3004", "0x7004"]},
                    "verifier_spec": {
                        "required_any_groups": [["0x3004", "3004"], ["0x7004", "7004"]],
                        "forbidden_misconceptions": ["same physical address"],
                        "buzzword_traps": ["external fragmentation", "virtual memory", "page table", "tlb"],
                    },
                    "is_anti_echo": True,
                },
                {
                    "question_id": "q_basic_paging_perturb",
                    "bloom_level": "L3",
                    "question_kind": "perturbation",
                    "prompt": "Anti-Echo Perturbation: Now `pt_A = {0: 9, 1: 4, 2: 6}` with 4 KB pages. Process A executes `*(int*)0x201C = 55`. What exact physical address is written, and does the offset `0x01C` change?",
                    "code_snippet": "pt_A = {0: 9, 1: 4, 2: 6}\n# *(int *)0x201C = 55",
                    "code_lang": "c",
                    "expected_answer": "VPN 2 maps to PFN 6, offset stays unchanged at 0x01C, so physical address is 0x601C.",
                    "rubric": {"must_state": ["0x601C", "offset does not change"]},
                    "verifier_spec": {
                        "required_any_groups": [["0x601c", "601c"], ["unchanged", "same", "no", "stays", "0x01c", "01c"]],
                        "buzzword_traps": ["external fragmentation", "virtual memory", "page table", "eliminates"],
                    },
                    "is_anti_echo": True,
                },
            ],
        },
        {
            "kp_id": "kp_basic_paging_2",
            "node_id": "basic_paging_model",
            "kp_index": 2,
            "title": "Non-Contiguous Physical Frames Without External Fragmentation",
            "bloom_level": "L3",
            "micro_read": (
                "A process's virtual pages 0, 1, 2 look contiguous to C code (`arr[0]..arr[3000]`), even if their "
                "physical frames are scattered across RAM (e.g., frames 9, 2, 14). Any free frame fits any page—so "
                "there is zero external fragmentation between frames."
            ),
            "worked_example": {
                "lang": "python",
                "code": (
                    "# Contiguous virtual pages 0, 1, 2 scattered across non-contiguous RAM frames:\n"
                    "pt = {0: 9, 1: 2, 2: 14}\n"
                    "# Virtual 0x0FFF -> Phys 0x9FFF; next byte VA 0x1000 -> Phys 0x2000!"
                ),
                "visual": "Virtual: [Page 0][Page 1][Page 2]  -->  Physical RAM: ..[F2:P1]...[F9:P0]...[F14:P2]",
            },
            "key_prerequisites": ["lookup_indirection", "chunk_and_offset_split"],
            "scaffolding_level": "low",
            "questions": [
                {
                    "question_id": "q_basic_paging_transfer",
                    "bloom_level": "L3",
                    "question_kind": "transfer",
                    "prompt": "Using `pt = {0: 9, 1: 2, 2: 14}` (4 KB pages), a C loop increments a pointer from `0x0FFF` to `0x1000`. What two physical addresses does the CPU access, and why doesn't the array need contiguous physical RAM?",
                    "code_snippet": "pt = {0: 9, 1: 2, 2: 14}\n# ptr moves from 0x0FFF to 0x1000",
                    "code_lang": "python",
                    "expected_answer": "0x0FFF -> 0x9FFF and 0x1000 -> 0x2000. The page table maps each fixed-size page independently to any free frame.",
                    "rubric": {"must_state": ["0x9FFF", "0x2000", "independent page-to-frame mapping"]},
                    "verifier_spec": {
                        "required_any_groups": [["0x9fff", "9fff"], ["0x2000", "2000"]],
                        "buzzword_traps": ["external fragmentation", "tlb", "swapping"],
                    },
                    "is_anti_echo": True,
                },
            ],
        },
        # --- Node 6: address_translation_vpn_offset (Core) ---
        {
            "kp_id": "kp_translate_1",
            "node_id": "address_translation_vpn_offset",
            "kp_index": 1,
            "title": "MMU Translation Pipeline & PTE Valid/Protection Bits",
            "bloom_level": "L3",
            "micro_read": (
                "Each Page Table Entry (PTE) stores more than a PFN: it holds a Valid/Present bit and permission "
                "bits (Read/Write/Execute, User/Kernel). Before touching RAM, the MMU verifies `pte.valid == 1` "
                "and checks permissions—raising a hardware trap (segfault or page fault) on violation."
            ),
            "worked_example": {
                "lang": "python",
                "code": (
                    "from dataclasses import dataclass\n"
                    "@dataclass\n"
                    "class PTE:\n"
                    "    pfn: int; valid: bool; writable: bool\n\n"
                    "def mmu_translate(pt, va, is_write=False):\n"
                    "    vpn, off = va >> 12, va & 0xFFF\n"
                    "    pte = pt[vpn]\n"
                    "    if not pte.valid:\n"
                    "        raise PermissionError('TRAP: invalid PTE (segfault/fault)')\n"
                    "    if is_write and not pte.writable:\n"
                    "        raise PermissionError('TRAP: protection fault (read-only page)')\n"
                    "    return (pte.pfn << 12) | off"
                ),
                "visual": "VA -> [VPN|Off] -> PTBR[VPN] -> check Valid & R/W -> [PFN|Off] = PA",
            },
            "key_prerequisites": ["basic_paging_model", "chunk_and_offset_split"],
            "scaffolding_level": "medium",
            "questions": [
                {
                    "question_id": "q_translate_trace",
                    "bloom_level": "L3",
                    "question_kind": "trace",
                    "prompt": "Trace `mmu_translate` for a WRITE to `0x1020` given `pt = {0: PTE(5, True, True), 1: PTE(8, True, False), 2: PTE(3, False, True)}`. Does it return a physical address or trap, and why?",
                    "code_snippet": "pt = {0: PTE(5, True, True), 1: PTE(8, True, False), 2: PTE(3, False, True)}\nmmu_translate(pt, 0x1020, is_write=True)",
                    "code_lang": "python",
                    "expected_answer": "It traps with a protection fault because VPN 1 has writable=False (read-only page).",
                    "rubric": {"must_state": ["trap/fault", "writable=False / read-only"]},
                    "verifier_spec": {
                        "required_any_groups": [["trap", "fault", "error", "exception"], ["read-only", "writable", "permission", "not writable"]],
                        "forbidden_misconceptions": ["0x8020"],
                        "buzzword_traps": ["external fragmentation", "tlb", "virtual memory"],
                    },
                    "is_anti_echo": True,
                },
                {
                    "question_id": "q_translate_perturb",
                    "bloom_level": "L3",
                    "question_kind": "perturbation",
                    "prompt": "Perturbation: Using the same `pt`, what happens on a READ of `0x1020`, and what happens on a READ of `0x2020`?",
                    "code_snippet": "mmu_translate(pt, 0x1020, is_write=False)\nmmu_translate(pt, 0x2020, is_write=False)",
                    "code_lang": "python",
                    "expected_answer": "Read of 0x1020 succeeds and translates to 0x8020; read of 0x2020 traps because VPN 2 has valid=False.",
                    "rubric": {"must_state": ["0x8020", "0x2020 traps / valid=False"]},
                    "verifier_spec": {
                        "required_any_groups": [["0x8020", "8020"], ["trap", "fault", "invalid", "valid=false", "segfault"]],
                        "buzzword_traps": ["external fragmentation", "tlb", "swapping"],
                    },
                    "is_anti_echo": True,
                },
            ],
        },
        # --- Node 7: page_table_size_and_multilevel (Core) ---
        {
            "kp_id": "kp_multilevel_1",
            "node_id": "page_table_size_and_multilevel",
            "kp_index": 1,
            "title": "Calculating Flat Page Table Blowup & Sparse 2-Level Trees",
            "bloom_level": "L4",
            "micro_read": (
                "A 32-bit address space (`2^32` bytes) with 4 KB (`2^12`) pages has `2^20 = 1,048,576` VPNs. "
                "At 4 bytes per PTE, a flat page table consumes **4 MB per process**—400 MB for 100 processes! "
                "A 2-level page table splits the 20-bit VPN into 10-bit Page Directory Index + 10-bit Page Table Index "
                "so unused regions allocate zero sub-tables."
            ),
            "worked_example": {
                "lang": "python",
                "code": (
                    "# 2-Level Page Table (32-bit VA: 10-bit PDI | 10-bit PTI | 12-bit Offset)\n"
                    "page_dir = [None] * 1024  # Only 4 KB root directory!\n"
                    "page_dir[0] = {0: 5, 1: 9}     # Code/heap near bottom\n"
                    "page_dir[1023] = {1023: 12}    # Stack near top\n"
                    "# Middle 1022 entries are None -> ~4 MB saved!"
                ),
                "visual": "VA: [ PDI (10b) | PTI (10b) | Off (12b) ] -> PD[PDI] -> PT[PTI] -> PFN",
            },
            "key_prerequisites": ["address_translation_vpn_offset"],
            "scaffolding_level": "medium",
            "questions": [
                {
                    "question_id": "q_multilevel_apply",
                    "bloom_level": "L3",
                    "question_kind": "apply",
                    "prompt": "A 32-bit system uses 4 KB pages (`2^12` bytes) and 4-byte PTEs. How many megabytes does ONE flat page table occupy, and why is that wasteful for a tiny 16 KB program?",
                    "code_snippet": "num_pages = 2**32 // 2**12\ntable_bytes = num_pages * 4",
                    "code_lang": "python",
                    "expected_answer": "4 MB (2^20 entries * 4 bytes = 4,194,304 bytes), even though a 16 KB program only uses 4 pages so 99.999% of entries are empty/invalid.",
                    "rubric": {"must_state": ["4 MB", "almost all entries invalid/unused"]},
                    "verifier_spec": {
                        "required_any_groups": [["4 mb", "4mb", "4,194,304", "4194304"], ["unused", "empty", "invalid", "waste", "4 pages"]],
                        "buzzword_traps": ["external fragmentation", "tlb", "swapping"],
                    },
                    "is_anti_echo": True,
                },
                {
                    "question_id": "q_multilevel_analyze",
                    "bloom_level": "L4",
                    "question_kind": "analyze",
                    "prompt": "Anti-Echo Tradeoff Analysis: Suppose a tiny process uses only 2 pages (one in `page_dir[0]` and one in `page_dir[1023]`). How many 4 KB table pages does a 2-level page table allocate in total (root + leaf tables), AND what runtime cost does a 2-level table add on a TLB miss?",
                    "code_snippet": "# 1 root page directory (4 KB) + 2 populated leaf page tables (4 KB each)",
                    "code_lang": "python",
                    "expected_answer": "3 pages total = 12 KB (1 root directory + 2 leaf tables) instead of 4 MB. The tradeoff is an extra memory read per level during a page-table walk (2 table reads + 1 data read = 3 RAM reads on a TLB miss).",
                    "rubric": {"must_state": ["3 pages / 12 KB", "extra memory read / walk latency"]},
                    "verifier_spec": {
                        "required_any_groups": [["12 kb", "12kb", "3 pages", "3 tables"], ["extra", "2", "walk", "memory read", "latency", "slower"]],
                        "buzzword_traps": ["external fragmentation", "swapping"],
                    },
                    "is_anti_echo": True,
                },
            ],
        },
        # --- Node 8: tlb_caching (Core) ---
        {
            "kp_id": "kp_tlb_1",
            "node_id": "tlb_caching",
            "kp_index": 1,
            "title": "Counting TLB Hits on Spatial Locality & Context-Switch Safety",
            "bloom_level": "L4",
            "micro_read": (
                "Without a TLB, every instruction fetch and load/store requires reading the page table in RAM first "
                "(2x to 5x slower!). The TLB caches hot `VPN -> PFN` entries inside the MMU. Sequential array loops "
                "reuse the same page hundreds of times (spatial locality), achieving >99% hit rates."
            ),
            "worked_example": {
                "lang": "c",
                "code": (
                    "// 4 KB page holds 1024 4-byte ints!\n"
                    "int a[1024]; // lives entirely inside VPN 5\n"
                    "int sum = 0;\n"
                    "for (int i = 0; i < 1024; i++)\n"
                    "    sum += a[i]; // i=0: 1 TLB MISS; i=1..1023: 1023 TLB HITS!"
                ),
                "visual": "i=0 -> TLB MISS (walk RAM, insert VPN 5->PFN 12) | i=1..1023 -> TLB HIT (0 extra RAM reads)",
            },
            "key_prerequisites": ["address_translation_vpn_offset"],
            "scaffolding_level": "medium",
            "questions": [
                {
                    "question_id": "q_tlb_trace",
                    "bloom_level": "L3",
                    "question_kind": "trace",
                    "prompt": "With 4 KB pages and 4-byte `int`s, a page-aligned array `int a[2048]` spans 2 pages. Starting from an empty TLB, how many TLB misses and how many TLB hits occur for the array accesses in `for (int i = 0; i < 2048; i++) sum += a[i];`?",
                    "code_snippet": "int a[2048]; // 8192 bytes = 2 pages, page-aligned\nfor (int i = 0; i < 2048; i++) sum += a[i];",
                    "code_lang": "c",
                    "expected_answer": "2 TLB misses (at i=0 and i=1024) and 2046 TLB hits.",
                    "rubric": {"must_state": ["2 misses", "2046 hits"]},
                    "verifier_spec": {
                        "required_any_groups": [["2"], ["2046"]],
                        "buzzword_traps": ["external fragmentation", "virtual memory", "spatial locality"],
                    },
                    "is_anti_echo": True,
                },
                {
                    "question_id": "q_tlb_analyze",
                    "bloom_level": "L4",
                    "question_kind": "perturbation",
                    "prompt": "Anti-Echo Context-Switch Check: The TLB currently caches `VPN 1 -> PFN 3` from Process A (no ASID hardware). The OS switches to Process B, whose page table maps `VPN 1 -> PFN 7`. If the OS forgets to flush the TLB, what physical address does Process B hit when reading `0x1004`, and how do ASIDs fix this without flushing?",
                    "code_snippet": "tlb = {1: 3}  # stale entry from Process A\n# Process B reads VA 0x1004 (should go to PFN 7)",
                    "code_lang": "python",
                    "expected_answer": "Process B wrongly hits physical 0x3004 (Process A's memory!) instead of 0x7004. ASIDs tag each TLB entry with the owning process ID (e.g., (ASID_A, VPN 1) -> PFN 3) so Process B misses cleanly without flushing Process A's entries.",
                    "rubric": {"must_state": ["0x3004", "ASID tags entries by process"]},
                    "verifier_spec": {
                        "required_any_groups": [["0x3004", "3004"], ["asid", "tag", "process id", "pid"]],
                        "buzzword_traps": ["external fragmentation", "swapping"],
                    },
                    "is_anti_echo": True,
                },
            ],
        },
        # --- Node 9: paging_vs_segmentation_and_swapping (Core Synthesis) ---
        {
            "kp_id": "kp_compare_1",
            "node_id": "paging_vs_segmentation_and_swapping",
            "kp_index": 1,
            "title": "Paging vs. Segmentation & Paging vs. Disk Swapping",
            "bloom_level": "L4",
            "micro_read": (
                "Two classic confusions ruin OS mental models: "
                "(1) **Paging vs. Segmentation**: Segmentation uses variable-sized chunks, leaving unusable gaps "
                "between segments (*external fragmentation*). Paging uses fixed-size frames, eliminating external "
                "fragmentation at the cost of tiny unused tail bytes inside the last page (*internal fragmentation*). "
                "(2) **Paging vs. Swapping**: Paging translates virtual addresses in RAM; *swapping / demand paging* "
                "is a separate layer that uses the PTE's Present bit to store cold pages on disk and fault them back in."
            ),
            "worked_example": {
                "lang": "python",
                "code": (
                    "# Comparison Matrix:\n"
                    "# Segmentation : variable-size chunks -> external fragmentation\n"
                    "# Paging       : fixed-size 4KB frames -> 0 external frag, small internal frag\n"
                    "# Swapping     : Present=0 in PTE -> page fault -> OS loads page from disk\n"
                    "# TLB          : tiny CPU cache of hot VPN->PFN (NOT the full page table!)"
                ),
                "visual": (
                    "Paging (RAM translation) != Swapping (disk backing via Present=0)\n"
                    "Paging (fixed frames)    != Segmentation (variable segments -> external holes)"
                ),
            },
            "key_prerequisites": ["basic_paging_model", "page_table_size_and_multilevel", "tlb_caching"],
            "scaffolding_level": "low",
            "questions": [
                {
                    "question_id": "q_compare_seg_vs_page",
                    "bloom_level": "L4",
                    "question_kind": "analyze",
                    "prompt": "A system has 32 KB of free physical RAM split into two non-contiguous 16 KB holes. A process asks for a 24 KB heap. Explain what happens under **Segmentation** versus **4 KB Paging**, naming the exact fragmentation type each suffers from.",
                    "code_snippet": "# Free physical RAM: [16 KB hole] [used] [16 KB hole]  (total free = 32 KB)\n# Request: 24 KB heap",
                    "code_lang": "python",
                    "expected_answer": "Segmentation FAILS (or must compact) due to external fragmentation because no single contiguous 24 KB hole exists. Paging SUCCEEDS by assigning 6 non-contiguous 4 KB frames across both holes; paging only suffers internal fragmentation when a region isn't a multiple of 4 KB.",
                    "rubric": {
                        "must_state": [
                            "Segmentation fails due to external fragmentation",
                            "Paging succeeds using 6 frames (non-contiguous)",
                            "Internal fragmentation in paging",
                        ]
                    },
                    "verifier_spec": {
                        "required_any_groups": [
                            ["external"],
                            ["6", "six", "non-contiguous", "succeeds"],
                            ["internal"],
                        ],
                        "buzzword_traps": ["virtual memory", "tlb"],
                    },
                    "is_anti_echo": True,
                },
                {
                    "question_id": "q_compare_paging_vs_swapping",
                    "bloom_level": "L4",
                    "question_kind": "perturbation",
                    "prompt": "Anti-Echo Misconception Check: A peer claims 'If a server disables its swap partition (zero disk swap), then Linux turns off paging too.' Is this true or false? Explain using the PTE `Present` bit and hardware address translation.",
                    "code_snippet": "# Swap disabled (swapoff -a): disk backing = 0 bytes\n# Does MMU paging still run?",
                    "code_lang": "python",
                    "expected_answer": "False! Paging is the hardware virtual-to-physical address translation mechanism in RAM and stays active even with zero disk swap. Swapping only uses the PTE Present=0 bit to trigger page faults that move cold pages to/from disk.",
                    "rubric": {"must_state": ["False", "paging translates in RAM", "present bit / page fault for disk swap"]},
                    "verifier_spec": {
                        "required_any_groups": [
                            ["false", "incorrect", "wrong", "no"],
                            ["translation", "translate", "ram", "virtual"],
                            ["present", "fault", "disk"],
                        ],
                        "forbidden_misconceptions": ["true, paging turns off"],
                        "buzzword_traps": ["external fragmentation", "tlb"],
                    },
                    "is_anti_echo": True,
                },
            ],
        },
    ]

    for item in kps_and_questions:
        db.upsert_kp_and_question(
            kp_id=item["kp_id"],
            node_id=item["node_id"],
            kp_index=item["kp_index"],
            title=item["title"],
            bloom_level=item["bloom_level"],
            micro_read=item["micro_read"],
            worked_example=item["worked_example"],
            key_prerequisites=item["key_prerequisites"],
            scaffolding_level=item["scaffolding_level"],
            questions=item["questions"],
        )

    front = db.get_knowledge_front(SCOPE_ID)
    return {
        "scope": scope,
        "node_count": len(nodes_spec),
        "edge_counts": front["edge_counts"],
        "coherence_audit": front["coherence_audit"],
    }
