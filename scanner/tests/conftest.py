"""Make test helper modules importable regardless of packaging mode."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
