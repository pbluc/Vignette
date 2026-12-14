# Agent corrections

A log of places where the coding agent's output needed correcting, how the problem
was caught, and what changed. It feeds the "How I built this" section of the README.

Each entry: what the agent did, why it was a problem, how it was caught, the fix,
and whether a rule was added to CLAUDE.md so it doesn't happen again.

---

## 2026-12-01: Setup command allowed silent lockfile changes

- **Issue:** #2, Set up the Python project and CI
- **PR:** #15
- **What the agent did:** Documented the backend setup command in CLAUDE.md as
  `uv sync`, without `--locked`.
- **Why it mattered:** Plain `uv sync` quietly rewrites `uv.lock` when it's out of
  date with `pyproject.toml`, so dependency versions could change without anyone
  deciding to change them. That defeats the point of a lockfile, and it's an easy
  loophole for an agent that edits `pyproject.toml` by hand.
- **How it was caught:** Manual review while testing the setup steps from a fresh
  clone in a new terminal.
- **Fix:** Changed the documented command to `uv sync --locked`, which fails loudly
  if the lockfile is stale. CI already used `--locked`.
- **Rule added to CLAUDE.md:** Manage dependencies only with `uv add` / `uv remove`,
  and commit `pyproject.toml` and `uv.lock` together.