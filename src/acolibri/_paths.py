"""Filesystem path helpers.

PROJECT_ROOT: Three directories up from this file (project root).
DATA_DIR:     Location of runtime data files (``<PROJECT_ROOT>/data``).
"""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"
