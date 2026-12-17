"""Knowledge Rinser: SQLite Knowledge Graph, FIRe Compression, Border Finder & Student Simulator."""

__version__ = "0.1.0"

from .db import KnowledgeRinserDB
from .fire import compute_learning_speed, propagate_fire_credit, propagate_fire_penalty, select_next_task
from .border import diagnose_answer, record_attempt
from .seed_paging import seed_memory_paging
from .simulator import run_rinse_report

__all__ = [
    "__version__",
    "KnowledgeRinserDB",
    "compute_learning_speed",
    "propagate_fire_credit",
    "propagate_fire_penalty",
    "select_next_task",
    "diagnose_answer",
    "record_attempt",
    "seed_memory_paging",
    "run_rinse_report",
]
