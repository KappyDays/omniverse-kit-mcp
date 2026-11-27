"""Read editable startup settings; never build a Stage during import."""
from pathlib import Path
from .config import read_config

TITLE = "Recipe Composer B28A61"
DEFAULT_CONFIG = read_config(Path(__file__).with_name("workflow.json"))
