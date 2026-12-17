"""Format room model JSON files in Vignette's house style.

Keeps hand-written sample rooms and Unity exports consistent and easy to diff:

- 4-space indents
- small objects (points, centers, sizes) on one line: { "x": 2.5, "y": 1.3, "z": 4 }
- outline points on one line, wrapped after 4 points
- a fixed key order for surfaces and furniture
- no trailing spaces, and a newline at the end of the file

Formatting never changes data: each file is re-parsed after formatting and must load
to exactly the same values, or the script stops with an error. Existing line endings
(Windows or Unix) are kept.

Usage (from the repo root; only the standard library is needed):

    python scripts/format_rooms.py                     # format every room in eval/rooms/
    python scripts/format_rooms.py path/to/room.json   # format specific files
    python scripts/format_rooms.py --check             # report files that need formatting
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
ROOMS_DIR = REPO_ROOT / "eval" / "rooms"
INDENT = "    "
POINTS_PER_LINE = 4

SURFACE_KEY_ORDER = ["id", "label", "orientation", "parent_id", "center", "size", "yaw"]
FURNITURE_KEY_ORDER = ["id", "label", "center", "size", "yaw"]


def _is_leaf_object(value: Any) -> bool:
    """A dict with only plain values (no nested dicts or lists), like a point or size."""
    return isinstance(value, dict) and all(not isinstance(v, (dict, list)) for v in value.values())


def _is_point_list(value: Any) -> bool:
    """A non-empty list of 2D points, like a floor or walkway outline."""
    return (
        isinstance(value, list)
        and len(value) > 0
        and all(isinstance(p, dict) and set(p) <= {"x", "z"} for p in value)
    )


def _inline(obj: dict[str, Any]) -> str:
    pairs = ", ".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in obj.items())
    return "{ " + pairs + " }"


def _points(points: list[dict[str, Any]], level: int) -> str:
    items = [_inline(p) for p in points]
    rows = [
        ", ".join(items[i : i + POINTS_PER_LINE]) for i in range(0, len(items), POINTS_PER_LINE)
    ]
    inner = ",\n".join(INDENT * (level + 1) + row for row in rows)
    return "[\n" + inner + "\n" + INDENT * level + "]"


def _format(obj: dict[str, Any], level: int) -> str:
    pad = INDENT * (level + 1)
    lines = []
    for key, value in obj.items():
        if _is_leaf_object(value):
            text = _inline(value)
        elif _is_point_list(value):
            text = _points(value, level + 1)
        elif isinstance(value, list):
            if not value:
                text = "[]"
            else:
                items = ",\n".join(INDENT * (level + 2) + _format(v, level + 2) for v in value)
                text = "[\n" + items + "\n" + pad + "]"
        elif isinstance(value, dict):
            text = _format(value, level + 1)
        else:
            text = json.dumps(value)
        lines.append(f"{pad}{json.dumps(key)}: {text}")
    return "{\n" + ",\n".join(lines) + "\n" + INDENT * level + "}"


def _reorder(obj: dict[str, Any], order: list[str]) -> dict[str, Any]:
    ordered = {k: obj[k] for k in order if k in obj}
    rest = {k: v for k, v in obj.items() if k not in order}
    return ordered | rest


def format_room(data: dict[str, Any]) -> str:
    """Return the room as formatted JSON text with "\\n" line endings."""
    room = dict(data)
    if isinstance(room.get("surfaces"), list):
        room["surfaces"] = [_reorder(s, SURFACE_KEY_ORDER) for s in room["surfaces"]]
    if isinstance(room.get("furniture"), list):
        room["furniture"] = [_reorder(f, FURNITURE_KEY_ORDER) for f in room["furniture"]]
    text = _format(room, 0) + "\n"
    if json.loads(text) != data:
        raise ValueError("formatting changed the data; this is a bug in format_rooms.py")
    return text


def _room_files(paths: list[str]) -> list[Path]:
    if paths:
        return [Path(p) for p in paths]
    return sorted(p for p in ROOMS_DIR.glob("*.json") if not p.name.endswith(".schema.json"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Format room model JSON files.")
    parser.add_argument("files", nargs="*", help="files to format (default: eval/rooms/)")
    parser.add_argument(
        "--check",
        action="store_true",
        help="don't write; exit with an error if any file needs formatting",
    )
    args = parser.parse_args()

    needs_formatting = []
    for path in _room_files(args.files):
        raw = path.read_bytes().decode("utf-8")
        current = raw.replace("\r\n", "\n")
        expected = format_room(json.loads(current))
        if current == expected:
            continue
        needs_formatting.append(path)
        if not args.check:
            newline = "\r\n" if "\r\n" in raw else "\n"
            path.write_bytes(expected.replace("\n", newline).encode("utf-8"))
            print(f"formatted {path}")

    if args.check and needs_formatting:
        for path in needs_formatting:
            print(f"needs formatting: {path}", file=sys.stderr)
        print("Run: python scripts/format_rooms.py", file=sys.stderr)
        return 1
    if not needs_formatting:
        print("All room files are formatted.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
