"""Load, validate and save room model JSON files.

The Pydantic models in room_model.models are the schema. This module adds file
handling, readable error messages, and the rule for which files count as rooms.
"""

import json
import math
from pathlib import Path
from typing import Any, NoReturn

from pydantic import ValidationError
from pydantic_core import ErrorDetails

from room_model.models import RoomModel

ROOM_SUFFIX = ".json"
# JSON Schema files live next to the rooms they describe, but they aren't rooms.
SCHEMA_SUFFIX = ".schema.json"


class RoomLoadError(ValueError):
    """A room file could not be read, parsed or validated."""

    def __init__(self, path: Path, problems: list[str]) -> None:
        self.path = path
        self.problems = problems
        details = "\n".join(f"  - {problem}" for problem in problems)
        super().__init__(f"invalid room {path}:\n{details}")


def is_room_file(path: Path) -> bool:
    """Every *.json file is a room, except *.schema.json."""
    # Lowercased so Windows and Linux (CI) agree on which files are rooms.
    name = path.name.lower()
    return name.endswith(ROOM_SUFFIX) and not name.endswith(SCHEMA_SUFFIX)


def find_room_files(directory: Path) -> list[Path]:
    """Return the room files directly inside a directory, sorted by path."""
    return sorted(path for path in directory.iterdir() if path.is_file() and is_room_file(path))


def load_room(path: Path) -> RoomModel:
    """Read one room file and validate it, raising RoomLoadError if anything is wrong."""
    try:
        # utf-8-sig also accepts the byte-order mark some Windows tools write.
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise RoomLoadError(path, [f"not valid UTF-8 (byte {error.start})"]) from error
    except OSError as error:
        raise RoomLoadError(path, [f"cannot read file: {error.strerror}"]) from error
    return _parse_room(text, path)


def load_rooms(directory: Path) -> list[RoomModel]:
    """Load every room file in a directory, in filename order."""
    if not directory.is_dir():
        raise RoomLoadError(directory, ["not a directory"])
    paths = find_room_files(directory)
    # An empty result almost always means a wrong path, which shouldn't pass silently.
    if not paths:
        raise RoomLoadError(directory, ["no room files found"])
    return [load_room(path) for path in paths]


def save_room(room: RoomModel, path: Path) -> None:
    """Write a room as JSON that load_room can read back."""
    if not is_room_file(path):
        raise ValueError(f"{path.name} is not a room filename (*.json, but not *.schema.json)")
    text = room.model_dump_json(indent=2) + "\n"
    # A room built in code can hold values that don't survive JSON (infinity is
    # written as null), so check the output before putting it on disk.
    _parse_room(text, path)
    path.write_text(text, encoding="utf-8", newline="\n")


def _parse_room(text: str, path: Path) -> RoomModel:
    # Parse with the standard library first: it gives line and column numbers, and lets
    # us reject NaN and infinity, which aren't JSON but which Pydantic would accept.
    try:
        data = json.loads(text, parse_constant=_reject_number, parse_float=_finite_float)
    except json.JSONDecodeError as error:
        problem = f"not valid JSON: {error.msg} (line {error.lineno}, column {error.colno})"
        raise RoomLoadError(path, [problem]) from error
    except (ValueError, RecursionError) as error:
        raise RoomLoadError(path, [f"not valid JSON: {error}"]) from error

    try:
        return RoomModel.model_validate_json(text)
    except ValidationError as error:
        problems = [_describe(details, data) for details in error.errors()]
        raise RoomLoadError(path, problems) from error


def _reject_number(literal: str) -> NoReturn:
    raise ValueError(f"{literal} is not an allowed number")


def _finite_float(literal: str) -> float:
    value = float(literal)
    if not math.isfinite(value):
        _reject_number(literal)  # for example 1e999, which overflows to infinity
    return value


def _describe(details: ErrorDetails, data: Any) -> str:
    """Turn one Pydantic error into "where: what", naming objects by their id."""
    where = ""
    node = data
    for part in details["loc"]:
        if isinstance(part, int):
            node = node[part] if isinstance(node, list) and part < len(node) else None
            where += f"[{part}]"
            if isinstance(node, dict) and isinstance(node.get("id"), str):
                where += f" ({node['id']})"
        else:
            node = node.get(part) if isinstance(node, dict) else None
            where += f".{part}" if where else part
    message = details["msg"].removeprefix("Value error, ")
    return f"{where or 'room'}: {message}"
