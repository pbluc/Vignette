"""Export the room model's JSON Schema to eval/rooms/room_model.schema.json.

The Pydantic models in room_model.models are the source of truth. This script writes
the matching JSON Schema so tools outside Python (the Unity exporter, editors, other
validators) can check room files too. Never edit the generated file by hand.

Run from backend/:

    uv run python -m room_model.export_schema           # write the schema file
    uv run python -m room_model.export_schema --check   # fail if the file is out of date
"""

import argparse
import json
import sys
from pathlib import Path

from room_model.models import RoomModel

# backend/room_model/export_schema.py -> repo root is two levels above backend/room_model
REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = REPO_ROOT / "eval" / "rooms" / "room_model.schema.json"


def render_schema() -> str:
    """Return the JSON Schema for RoomModel as stable, readable JSON text."""
    schema = RoomModel.model_json_schema()
    return json.dumps(schema, indent=2, sort_keys=True) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Export the room model JSON Schema.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="don't write; exit with an error if the schema file is missing or out of date",
    )
    args = parser.parse_args()

    expected = render_schema()

    if args.check:
        current = SCHEMA_PATH.read_text(encoding="utf-8") if SCHEMA_PATH.exists() else None
        if current != expected:
            print(
                f"{SCHEMA_PATH.relative_to(REPO_ROOT)} is out of date. "
                "Run: uv run python -m room_model.export_schema",
                file=sys.stderr,
            )
            return 1
        print(f"{SCHEMA_PATH.relative_to(REPO_ROOT)} is up to date.")
        return 0

    SCHEMA_PATH.parent.mkdir(parents=True, exist_ok=True)
    SCHEMA_PATH.write_text(expected, encoding="utf-8", newline="\n")
    print(f"Wrote {SCHEMA_PATH.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
