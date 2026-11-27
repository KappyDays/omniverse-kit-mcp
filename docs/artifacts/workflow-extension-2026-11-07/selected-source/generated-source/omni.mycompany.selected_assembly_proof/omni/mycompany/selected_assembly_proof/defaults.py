"""Read editable startup settings; never build a Stage during import."""
from pathlib import Path
from .config import read_assembly

TITLE = "Selected Assembly Proof"
DEFAULT_CONFIG = read_assembly(Path(__file__).with_name("workflow.json"))
