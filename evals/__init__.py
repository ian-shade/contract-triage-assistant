"""Evaluation package.

Bootstraps ``src/`` onto sys.path so ``python -m evals.run_eval`` works from a
fresh clone without an editable install (which remains the documented path via
``make install``).
"""
import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
