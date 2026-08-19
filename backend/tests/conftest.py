import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
# Insert backend root so tests can import app
sys.path.insert(0, str(BACKEND_ROOT))
