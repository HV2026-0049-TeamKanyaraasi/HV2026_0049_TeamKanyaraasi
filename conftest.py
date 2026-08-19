# Root-level pytest conftest to ensure tests run from the repository root
# Adds the project root to sys.path so imports like `from backend.app...` and `from simulator...` work
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
# Make project root importable for tests
if REPO_ROOT.exists():
    sys.path.insert(0, str(REPO_ROOT))
