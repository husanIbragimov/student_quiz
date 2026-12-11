import json
from pathlib import Path
from typing import Any

# The first texts; the migration puts them into the database and admins edit them there.
# [ega nomi] and [aloqa] must be filled in, and a lawyer should read them, before the launch.
DEFAULT_PAGES: list[dict[str, Any]] = json.loads(
    Path(__file__).with_name("defaults.json").read_text(encoding="utf-8")
)
