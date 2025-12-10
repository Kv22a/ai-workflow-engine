import asyncio
from typing import Dict

from .models import GraphDefinition, RunRecord


class InMemoryStore:
    """Thread-safe in-memory store for graphs and run records."""

    def __init__(self) -> None:
        self.graphs: Dict[str, GraphDefinition] = {}
        self.runs: Dict[str, RunRecord] = {}
        self._lock = asyncio.Lock()

    async def add_graph(self, graph: GraphDefinition) -> None:
        async with self._lock:
            self.graphs[graph.id] = graph

    def get_graph(self, graph_id: str) -> GraphDefinition:
        if graph_id not in self.graphs:
            raise KeyError(f"Graph {graph_id} not found")
        return self.graphs[graph_id]

    async def save_run(self, run: RunRecord) -> None:
        async with self._lock:
            self.runs[run.id] = run

    def get_run(self, run_id: str) -> RunRecord:
        if run_id not in self.runs:
            raise KeyError(f"Run {run_id} not found")
        return self.runs[run_id]
