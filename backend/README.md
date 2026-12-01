# backend/

Python agent service. Takes the room model, the user's request and the current design state, runs the LLM tool-calling loop, and returns validated actions plus a short explanation.

- `agent/`: agent loop, prompts, tool definitions
- `tools/`: tool implementations (search, place, swap, remove, state)
- `constraints/`: spatial validation (collision, walkways, surface rules)
- `catalog/`: item metadata, embeddings, vector index
- `observability/`: structured logging and traces
