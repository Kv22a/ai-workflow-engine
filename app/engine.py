from __future__ import annotations

import asyncio
import inspect
from collections import defaultdict
from copy import deepcopy
from datetime import datetime
from typing import Any, Dict, Optional
from uuid import uuid4

from .models import (
    Edge,
    GraphCreateRequest,
    GraphDefinition,
    GraphRunRequest,
    LogEntry,
    RunRecord,
)
from .storage import InMemoryStore
from .tools import ToolRegistry


class WorkflowEngine:
    """Minimal workflow engine that supports branching, looping, and shared state."""

    def __init__(self, store: InMemoryStore, registry: ToolRegistry) -> None:
        self.store = store
        self.registry = registry
        self._log_subscribers: dict[str, set[asyncio.Queue]] = defaultdict(set)

    async def create_graph(self, request: GraphCreateRequest) -> GraphDefinition:
        self._validate_graph(request)
        graph = GraphDefinition(id=str(uuid4()), **request.model_dump())
        await self.store.add_graph(graph)
        return graph

    async def run_graph(self, request: GraphRunRequest) -> RunRecord:
        graph = self.store.get_graph(request.graph_id)
        run_id = str(uuid4())
        state = deepcopy(request.initial_state)
        run = RunRecord(
            id=run_id,
            graph_id=graph.id,
            state=deepcopy(state),
            status="running",
            current_node=graph.start,
            log=[],
        )
        await self.store.save_run(run)

        current = graph.start
        steps = 0
        try:
            while current is not None:
                steps += 1
                if request.max_steps and steps > request.max_steps:
                    raise RuntimeError(
                        f"Aborted after exceeding max_steps={request.max_steps}"
                    )

                tool = self.registry.get(current)
                updates = await self._call_tool(tool, state)
                if updates:
                    if not isinstance(updates, dict):
                        raise TypeError(
                            f"Tool {current} returned {type(updates).__name__}; expected dict or None"
                        )
                    state.update(updates)

                log_entry = LogEntry(
                    node=current,
                    message=f"Executed {current}",
                    timestamp=datetime.utcnow(),
                    state_snapshot=deepcopy(state),
                )
                run.log.append(log_entry)
                run.state = deepcopy(state)
                run.current_node = current
                run.updated_at = datetime.utcnow()
                await self.store.save_run(run)
                await self._publish_log(run.id, log_entry)

                current = self._choose_next(graph, state, current)

            run.status = "completed"
        except Exception as exc:  # noqa: BLE001 - propagate user-visible failures
            run.status = "failed"
            run.error = str(exc)
            run.updated_at = datetime.utcnow()
            error_entry = LogEntry(
                node=current or "unknown",
                message=f"Failed: {exc}",
                timestamp=datetime.utcnow(),
                state_snapshot=deepcopy(state),
            )
            run.log.append(error_entry)
            await self._publish_log(run.id, error_entry)
        finally:
            await self.store.save_run(run)

        return run

    def get_run(self, run_id: str) -> RunRecord:
        return self.store.get_run(run_id)

    async def subscribe(self, run_id: str) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue()
        self._log_subscribers[run_id].add(queue)
        return queue

    def unsubscribe(self, run_id: str, queue: asyncio.Queue) -> None:
        if run_id in self._log_subscribers:
            self._log_subscribers[run_id].discard(queue)
            if not self._log_subscribers[run_id]:
                self._log_subscribers.pop(run_id, None)

    async def _publish_log(self, run_id: str, entry: LogEntry) -> None:
        for queue in self._log_subscribers.get(run_id, set()):
            queue.put_nowait(entry)

    def _validate_graph(self, request: GraphCreateRequest) -> None:
        if not request.nodes:
            raise ValueError("Graph must include at least one node.")
        if request.start not in request.nodes:
            raise ValueError("Start node must be one of the declared nodes.")

        registered_tools = set(self.registry.list())
        missing_tools = [node for node in request.nodes if node not in registered_tools]
        if missing_tools:
            missing = ", ".join(missing_tools)
            raise ValueError(f"Missing tool implementations for: {missing}")

        for edge in request.edges:
            if edge.source not in request.nodes:
                raise ValueError(f"Edge source {edge.source} is not a known node")
            if edge.target is not None and edge.target not in request.nodes:
                raise ValueError(f"Edge target {edge.target} is not a known node")

    async def _call_tool(self, func, state: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        maybe_coroutine = func(state)
        if inspect.isawaitable(maybe_coroutine):
            return await maybe_coroutine
        return maybe_coroutine

    def _choose_next(self, graph: GraphDefinition, state: Dict[str, Any], current: str) -> Optional[str]:
        edges = [edge for edge in graph.edges if edge.source == current]
        for edge in edges:
            if edge.condition is None or self._condition_matches(state, edge):
                return edge.target
        return None

    def _condition_matches(self, state: Dict[str, Any], edge: Edge) -> bool:
        condition = edge.condition
        if condition is None:
            return True

        key = condition.key
        op = condition.op
        value = state.get(key)
        target_value = condition.value

        if op == "missing":
            return key not in state

        try:
            if op == "eq":
                return value == target_value
            if op == "ne":
                return value != target_value
            if op == "lt":
                return value < target_value
            if op == "lte":
                return value <= target_value
            if op == "gt":
                return value > target_value
            if op == "gte":
                return value >= target_value
            if op == "contains":
                return target_value in value if value is not None else False
        except Exception:
            return False

        return False
