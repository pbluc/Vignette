# backend/constraints/

Spatial validation: collisions, walkway clearance and surface rules. Failures return a specific violation (for example `collision_with: sofa_01`) so the agent can retry. Small pure functions only.
