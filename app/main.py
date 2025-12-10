from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect

from .engine import WorkflowEngine
from .models import (
    GraphCreateRequest,
    GraphCreateResponse,
    GraphRunRequest,
    GraphRunResponse,
    GraphStateResponse,
)
from .storage import InMemoryStore
from .tools import ToolRegistry, bootstrap_tools
from .workflows import register_summarization_workflow

store = InMemoryStore()
registry = ToolRegistry()
engine = WorkflowEngine(store, registry)

app = FastAPI(
    title="Agent Workflow Engine",
    version="0.1.0",
    description="Minimal FastAPI + Python workflow engine with branching, looping, and shared state.",
)


@app.on_event("startup")
async def _startup() -> None:
    bootstrap_tools(registry)
    sample_id = await register_summarization_workflow(engine)
    app.state.sample_graph_id = sample_id


@app.get("/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "sample_graph_id": getattr(app.state, "sample_graph_id", None),
        "available_tools": registry.list(),
    }


@app.get("/tools")
async def list_tools() -> dict[str, Any]:
    return {"tools": registry.list()}


@app.get("/graph/sample")
async def sample_graph() -> dict[str, Any]:
    return {"graph_id": getattr(app.state, "sample_graph_id", None)}


@app.post("/graph/create", response_model=GraphCreateResponse)
async def create_graph(payload: GraphCreateRequest) -> GraphCreateResponse:
    try:
        graph = await engine.create_graph(payload)
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return GraphCreateResponse(graph_id=graph.id)


@app.post("/graph/run", response_model=GraphRunResponse)
async def run_graph(payload: GraphRunRequest) -> GraphRunResponse:
    try:
        run = await engine.run_graph(payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return GraphRunResponse(
        run_id=run.id,
        status=run.status,
        final_state=run.state,
        log=run.log,
        current_node=run.current_node,
        error=run.error,
    )


@app.get("/graph/state/{run_id}", response_model=GraphStateResponse)
async def get_state(run_id: str) -> GraphStateResponse:
    try:
        run = engine.get_run(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return GraphStateResponse(
        run_id=run.id,
        status=run.status,
        state=run.state,
        log=run.log,
        current_node=run.current_node,
        error=run.error,
    )


@app.websocket("/graph/logs/{run_id}")
async def stream_logs(websocket: WebSocket, run_id: str) -> None:
    await websocket.accept()
    try:
        run = engine.get_run(run_id)
    except KeyError:
        await websocket.send_json({"error": f"Run {run_id} not found"})
        await websocket.close(code=1008)
        return

    # Send existing logs first.
    for entry in run.log:
        await websocket.send_json(entry.model_dump())

    queue = await engine.subscribe(run_id)
    try:
        while True:
            entry = await queue.get()
            await websocket.send_json(entry.model_dump())
    except WebSocketDisconnect:
        pass
    finally:
        engine.unsubscribe(run_id, queue)
