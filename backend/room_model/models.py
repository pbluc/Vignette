"""Room model schema for Vignette.

A room model is a compact, JSON-serializable description of a real room: its
bounds, labeled surfaces, existing furniture, and walkway zones. The Unity client
produces it from the headset's scene data, the agent reasons over it, and the
constraint checks validate placements against it. It never contains raw meshes.

Coordinate conventions (these match Unity, so the export needs no conversion):

- Units: meters for all distances and sizes; degrees for angles.
- Axes: Y is up, X is right, Z is forward. This is a left-handed frame, like Unity.
- Floor: the floor is the plane y = 0. Nothing in a valid room sits below it.
- Positions: every `center` is the center of the object, not a corner. A 0.75 m
  tall table standing on the floor has center y = 0.375.
- Rotation: only yaw, in degrees around the +Y axis. Positive yaw turns clockwise
  when viewed from above (Unity's convention). Yaw 0 means facing +Z. Yaw is
  normalized to [0, 360) on load, so -90 and 270 are stored the same way.
- Top-down view: 2D points are (x, z), drawn with X to the right and Z pointing up
  the page, like Unity's top view.

Shapes and sizes:

- Floor outline: a list of (x, z) points in counterclockwise order on the
  top-down view. The first point is not repeated at the end. At least 3 points.
- Surface size: width x height in the surface's own frame. For a vertical surface
  (wall, door, window), width is horizontal and height is vertical. For a
  horizontal surface (floor, tabletop), width runs along its local X and height
  along its local Z, before yaw is applied.
- Surface orientation: "horizontal_up" surfaces (floor, tabletops) can hold
  items, "horizontal_down" surfaces (ceilings) can have items hung from them, and
  "vertical" surfaces (walls, doors, windows) can have items hung on them.
- Surface facing: surfaces face into the room. A wall at the room's south edge
  faces +Z, so its yaw is 0; a wall at the north edge has yaw 180.
- Furniture size: width (X), height (Y), and depth (Z) of its bounding box,
  before yaw is applied.

Relationships and identity:

- IDs are readable strings (for example "table_01") and are unique across the
  whole room, not just within one list.
- `parent_id` links a surface to the object it belongs to: a door or window to its
  wall, a tabletop to its furniture item. Constraint checks treat the furniture box
  as solid; the agent treats the tabletop surface as a place to put things.

Versioning:

- `schema_version` follows "major.minor". Bump the minor version for additive,
  backward-compatible changes (a new optional field) and the major version for
  anything that changes or removes an existing field. Saved eval rooms and the
  Unity exporter both depend on this schema, so changes need Patricia's approval
  (see CLAUDE.md).
"""

from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = "1.0"

# Allowed slack, in meters, for things that sit slightly below the floor in scan data.
FLOOR_TOLERANCE = 0.02


def _normalize_yaw(value: float) -> float:
    return value % 360.0


# Angle in degrees around +Y, normalized to [0, 360).
Yaw = Annotated[float, AfterValidator(_normalize_yaw)]

# A strictly positive length in meters.
Length = Annotated[float, Field(gt=0)]

# A non-empty identifier, unique across the whole room.
Id = Annotated[str, Field(min_length=1)]

Orientation = Literal["horizontal_up", "horizontal_down", "vertical"]


class Label(StrEnum):
    """What a surface or furniture item is.

    Values are Meta's scene semantic label names in lowercase (DOOR_FRAME becomes
    "door_frame"), so the Unity export only needs to lowercase Meta's label. Values are
    plain strings, so they read naturally in JSON and Label.TABLE == "table" is True.
    """

    # Room structure
    FLOOR = "floor"
    CEILING = "ceiling"
    WALL_FACE = "wall_face"
    DOOR_FRAME = "door_frame"
    WINDOW_FRAME = "window_frame"

    # Furniture and objects
    TABLE = "table"
    COUCH = "couch"
    BED = "bed"
    STORAGE = "storage"
    SCREEN = "screen"
    LAMP = "lamp"
    PLANT = "plant"
    WALL_ART = "wall_art"

    # Anything the scan couldn't classify
    OTHER = "other"


class _Model(BaseModel):
    # frozen=True makes models immutable once loaded. extra="forbid" rejects unknown
    # keys, so a typo like "ceiling_hieght" fails validation instead of being ignored.
    model_config = ConfigDict(frozen=True, extra="forbid")


class Point2(_Model):
    """A point on the floor plane, in the top-down (x, z) view."""

    x: float
    z: float


class Vector3(_Model):
    """A point in 3D room space."""

    x: float
    y: float
    z: float


class Size2(_Model):
    """Extent of a flat surface in its own frame (see "Surface size" above)."""

    width: Length
    height: Length


class Size3(_Model):
    """Extent of a bounding box along X, Y, and Z, before yaw is applied."""

    width: Length
    height: Length
    depth: Length


def _signed_area(points: list[Point2]) -> float:
    """Shoelace formula on (x, z). Positive means counterclockwise in the top-down view."""
    total = 0.0
    for a, b in zip(points, points[1:] + points[:1], strict=True):
        total += a.x * b.z - b.x * a.z
    return total / 2.0


class Bounds(_Model):
    """The room's footprint and height."""

    floor_outline: list[Point2] = Field(min_length=3)
    ceiling_height: Length

    @model_validator(mode="after")
    def _check_outline(self) -> Self:
        area = _signed_area(self.floor_outline)
        if area == 0:
            raise ValueError("floor_outline has zero area")
        if area < 0:
            raise ValueError("floor_outline must be counterclockwise in the top-down view")
        return self


class Surface(_Model):
    """A flat, labeled surface: floor, wall, door, window, tabletop, and so on."""

    id: Id
    label: Label
    orientation: Orientation
    center: Vector3
    size: Size2
    yaw: Yaw = 0.0
    parent_id: Id | None = None


class Furniture(_Model):
    """An existing item in the room, as a solid bounding box."""

    id: Id
    label: Label
    center: Vector3
    size: Size3
    yaw: Yaw = 0.0

    @model_validator(mode="after")
    def _check_on_or_above_floor(self) -> Self:
        bottom = self.center.y - self.size.height / 2
        if bottom < -FLOOR_TOLERANCE:
            raise ValueError(f"furniture {self.id!r} extends below the floor (bottom y={bottom})")
        return self


class Walkway(_Model):
    """An area of the floor that must stay clear so people can move through the room."""

    id: Id
    outline: list[Point2] = Field(min_length=3)


class RoomModel(_Model):
    """A whole room, as exported by the Unity client or written by hand."""

    schema_version: Literal["1.0"]
    room_id: Id
    units: Literal["meters"]
    bounds: Bounds
    surfaces: list[Surface]
    furniture: list[Furniture] = Field(default_factory=list)
    walkways: list[Walkway] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_ids(self) -> Self:
        ids = (
            [surface.id for surface in self.surfaces]
            + [item.id for item in self.furniture]
            + [walkway.id for walkway in self.walkways]
        )
        duplicates = sorted({i for i in ids if ids.count(i) > 1})
        if duplicates:
            raise ValueError(f"duplicate ids: {', '.join(duplicates)}")

        known = set(ids)
        for surface in self.surfaces:
            if surface.parent_id is not None and surface.parent_id not in known:
                raise ValueError(
                    f"surface {surface.id!r} has unknown parent_id {surface.parent_id!r}"
                )
        return self

    @model_validator(mode="after")
    def _check_has_floor(self) -> Self:
        # A room with no floor has nowhere to place anything, so an empty or floorless
        # surfaces list is almost certainly a broken export or a hand-written mistake.
        has_floor = any(
            surface.label == Label.FLOOR and surface.orientation == "horizontal_up"
            for surface in self.surfaces
        )
        if not has_floor:
            raise ValueError("room needs at least one floor surface (horizontal_up)")
        return self
