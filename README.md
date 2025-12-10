# Agent Workflow Engine

Minimal FastAPI project that implements the assignment brief: a lightweight workflow/graph engine with shared state, branching, looping, a tool registry, and an example agent workflow (Summarization + Refinement).

## Features
- Nodes as Python callables that read/write a shared dict state.
- Edges with simple conditions (`eq`, `ne`, `lt`, `lte`, `gt`, `gte`, `contains`, `missing`) for branching and looping.
- In-memory storage for graphs and runs, plus execution logs with state snapshots.
- Tool registry with default text-processing tools; more can be added in code.
- FastAPI endpoints: create graph, run graph, fetch run state, list tools, health/sample info.
- Optional extra: WebSocket log streaming per run (`/graph/logs/{run_id}`) and fully async execution.

## Setup
```bash
python -m venv .venv
.\.venv\Scripts\activate  # on Windows; use source .venv/bin/activate on *nix
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Sample workflow (Option B)
The Summarization + Refinement workflow is auto-registered on startup. Grab its `graph_id`:
```bash
curl http://localhost:8000/graph/sample
```
Run it with some text:
```bash
curl -X POST http://localhost:8000/graph/run ^
  -H "Content-Type: application/json" ^
  -d "{ \
    \"graph_id\": \"<graph_id_from_sample_endpoint>\", \
    \"initial_state\": { \
      \"text\": \"Your long article text here...\", \
      \"chunk_size\": 80, \
      \"summary_sentence_words\": 32, \
      \"summary_limit\": 120 \
    }, \
    \"max_steps\": 15 \
  }"
```
Response includes `run_id`, `final_state`, and `log` (per-node snapshots). Connect to `ws://localhost:8000/graph/logs/{run_id}` to stream logs as the run progresses.

## Creating your own graph
Nodes must reference registered tools (`/tools` shows what is available). Example payload:
```json
POST /graph/create
{
  "start": "split_text",
  "nodes": ["split_text", "summarize_chunks", "merge_summaries", "refine_summary"],
  "edges": [
    {"source": "split_text", "target": "summarize_chunks"},
    {"source": "summarize_chunks", "target": "merge_summaries"},
    {"source": "merge_summaries", "target": "refine_summary"},
    {"source": "refine_summary", "target": "refine_summary", "condition": {"key": "needs_more_refine", "op": "eq", "value": true}},
    {"source": "refine_summary", "target": null, "condition": {"key": "needs_more_refine", "op": "eq", "value": false}}
  ],
  "metadata": {"title": "custom summary"}
}
```
Then run it with `POST /graph/run` providing `graph_id`, `initial_state`, and optional `max_steps` (defaults to 100; protects against infinite loops).

## What I'd improve with more time
- Persist graphs/runs to SQLite/Postgres instead of memory.
- Add API to register tools dynamically (code-upload or registry of built-ins).
- Extend condition language (and/or) and richer loop controls.
- Add OpenAPI examples/tests plus tracing/metrics hooks.
