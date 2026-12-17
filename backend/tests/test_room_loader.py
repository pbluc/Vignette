"""Tests for loading, validating and saving room models."""

import copy
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from room_model.loader import (
    RoomLoadError,
    find_room_files,
    load_room,
    load_rooms,
    save_room,
)

ROOMS_DIR = Path(__file__).resolve().parents[2] / "eval" / "rooms"

# The smallest valid room with something of each kind to break.
VALID_ROOM: dict[str, Any] = {
    "schema_version": "1.0",
    "room_id": "test_room",
    "units": "meters",
    "bounds": {
        "floor_outline": [{"x": 0, "z": 0}, {"x": 4, "z": 0}, {"x": 4, "z": 3}],
        "ceiling_height": 2.5,
    },
    "surfaces": [
        {
            "id": "floor",
            "label": "floor",
            "orientation": "horizontal_up",
            "center": {"x": 2, "y": 0, "z": 1.5},
            "size": {"width": 4, "height": 3},
        }
    ],
    "furniture": [
        {
            "id": "table_01",
            "label": "table",
            "center": {"x": 2, "y": 0.4, "z": 1},
            "size": {"width": 1, "height": 0.8, "depth": 0.6},
        }
    ],
}

Mutation = Callable[[dict[str, Any]], object]


def write(path: Path, data: object) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@pytest.mark.parametrize("path", find_room_files(ROOMS_DIR), ids=lambda path: path.stem)
def test_eval_room_round_trips(path: Path, tmp_path: Path) -> None:
    room = load_room(path)
    saved = tmp_path / path.name
    save_room(room, saved)
    assert load_room(saved) == room


def test_eval_rooms_are_found() -> None:
    # Guards the round-trip test above, which would be skipped if nothing matched.
    assert load_rooms(ROOMS_DIR)


def test_schema_and_non_json_files_are_not_rooms(tmp_path: Path) -> None:
    for name in ["b.json", "a.json", "room_model.schema.json", "Other.SCHEMA.JSON", "notes.md"]:
        write(tmp_path / name, {})
    (tmp_path / "folder.json").mkdir()
    assert [path.name for path in find_room_files(tmp_path)] == ["a.json", "b.json"]


def test_load_rooms_skips_schema_files(tmp_path: Path) -> None:
    write(tmp_path / "room.json", VALID_ROOM)
    write(tmp_path / "room_model.schema.json", {"type": "object"})
    assert [room.room_id for room in load_rooms(tmp_path)] == ["test_room"]


def test_load_rooms_rejects_missing_or_empty_directory(tmp_path: Path) -> None:
    with pytest.raises(RoomLoadError, match="no room files found"):
        load_rooms(tmp_path)
    with pytest.raises(RoomLoadError, match="not a directory"):
        load_rooms(tmp_path / "nowhere")


@pytest.mark.parametrize(
    ("mutate", "expected"),
    [
        (lambda r: r.pop("units"), "units: Field required"),
        (lambda r: r.update(ceiling_hieght=2), "ceiling_hieght: Extra inputs are not permitted"),
        (
            lambda r: r["furniture"][0]["size"].update(width=0),
            "furniture[0] (table_01).size.width: Input should be greater than 0",
        ),
        (
            lambda r: r["bounds"]["floor_outline"].reverse(),
            "bounds: floor_outline must be counterclockwise",
        ),
        (lambda r: r["furniture"][0].update(id="floor"), "room: duplicate ids: floor"),
        (
            lambda r: r["surfaces"][0].update(parent_id="nope"),
            "surface 'floor' has unknown parent_id 'nope'",
        ),
        (lambda r: r.update(surfaces=[]), "room needs at least one floor surface"),
        (
            lambda r: r["furniture"][0]["center"].update(y=0),
            "furniture[0] (table_01): furniture 'table_01' extends below the floor",
        ),
    ],
)
def test_invalid_room_has_clear_message(mutate: Mutation, expected: str, tmp_path: Path) -> None:
    data = copy.deepcopy(VALID_ROOM)
    mutate(data)
    path = write(tmp_path / "bad.json", data)

    with pytest.raises(RoomLoadError) as caught:
        load_room(path)

    assert expected in str(caught.value)
    assert "bad.json" in str(caught.value)


def test_every_problem_is_reported(tmp_path: Path) -> None:
    data = copy.deepcopy(VALID_ROOM)
    del data["units"]
    del data["room_id"]
    with pytest.raises(RoomLoadError) as caught:
        load_room(write(tmp_path / "bad.json", data))
    assert len(caught.value.problems) == 2


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        (b'{"room_id": }', "not valid JSON: Expecting value (line 1, column 13)"),
        (b"\xff\xfe", "not valid UTF-8"),
        (b"[]", "room: Input should be an object"),
        (b'{"x": NaN}', "NaN is not an allowed number"),
        (b'{"x": -Infinity}', "-Infinity is not an allowed number"),
        (b'{"x": 1e999}', "1e999 is not an allowed number"),
    ],
)
def test_unparseable_file(content: bytes, expected: str, tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_bytes(content)
    with pytest.raises(RoomLoadError) as caught:
        load_room(path)
    assert expected in str(caught.value)


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(RoomLoadError, match="cannot read file"):
        load_room(tmp_path / "missing.json")


def test_byte_order_mark_is_accepted(tmp_path: Path) -> None:
    path = tmp_path / "bom.json"
    path.write_text(json.dumps(VALID_ROOM), encoding="utf-8-sig")
    assert load_room(path).room_id == "test_room"


def test_save_refuses_names_the_loader_would_skip(tmp_path: Path) -> None:
    room = load_room(write(tmp_path / "room.json", VALID_ROOM))
    for name in ["room.schema.json", "room.txt"]:
        with pytest.raises(ValueError, match="not a room filename"):
            save_room(room, tmp_path / name)


def test_save_refuses_values_that_json_cannot_hold(tmp_path: Path) -> None:
    room = load_room(write(tmp_path / "room.json", VALID_ROOM))
    bounds = room.bounds.model_copy(update={"ceiling_height": float("inf")})
    target = tmp_path / "out.json"
    with pytest.raises(RoomLoadError, match="ceiling_height"):
        save_room(room.model_copy(update={"bounds": bounds}), target)
    assert not target.exists()
