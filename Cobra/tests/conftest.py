"""Make `facade_copilot` importable for every test, however pytest is invoked.

The package lives in src/ and is not installed into the environment, so it is
only importable when src/ is on sys.path. Older test modules each do their own
sys.path.insert; the ones added later relied on PYTHONPATH=src being set by
whoever ran them, which made them pass by hand and fail under the canonical
command in AGENTS.md (and so in the automatic review hook).

pytest imports conftest.py before collecting any test module, so doing it once
here covers every test regardless of how the suite is started. The per-file
inserts that already exist stay harmless -- inserting a path twice is a no-op.
"""
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
