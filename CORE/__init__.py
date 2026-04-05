from pathlib import Path

CORE_ROOT = Path(__file__).resolve().parent
DATA_DIR = CORE_ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)
