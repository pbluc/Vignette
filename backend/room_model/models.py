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
  when viewed from above (Unity's convention). Yaw 0 means facing +Z.
- Top-down view: 2D points are (x, z), drawn with X to the right and Z pointing up
  the page, like Unity's top view.

Shapes and sizes:

- Floor outline: a list of (x, z) points in counterclockwise order on the
  top-down view. The first point is not repeated at the end. At least 3 points.
- Surface size: width x height in the surface's own frame. For a vertical surface
  (wall, door, window), width is horizontal and height is vertical. For a
  horizontal surface (floor, tabletop), width runs along its local X and height
  along its local Z, before yaw is applied.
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

# extra="forbid" rejects unknown keys; typos like "ceiling_hieght" fails validation
# instead of being silently ignored
# model_config = ConfigDict(frozen=True, extra="forbid") 