from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

RunStatus = Literal["running", "completed", "failed"]


class Condition(BaseModel):
    key: str
    op: Literal["eq", "ne", "lt", "lte", "gt", "gte", "contains", "missing"]
    value: Optional[Any] = None


class Edge(BaseModel):
    source: str
    target: Optional[str] = Field(
        default=None, description="Next node. None indicates the workflow should end."
    )
    condition: Optional[Condition] = None


class GraphCreateRequest(BaseModel):
    nodes: List[str]
    edges: List[Edge]
    start: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class GraphDefinition(GraphCreateRequest):
    id: str


class GraphCreateResponse(BaseModel):
    graph_id: str


class LogEntry(BaseModel):
    node: str
    message: str
    timestamp: datetime
    state_snapshot: Dict[str, Any] = Field(default_factory=dict)


class RunRecord(BaseModel):
    id: str
    graph_id: str
    state: Dict[str, Any] = Field(default_factory=dict)
    status: RunStatus = "running"
    current_node: Optional[str] = None
    log: List[LogEntry] = Field(default_factory=list)
    error: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class GraphRunRequest(BaseModel):
    graph_id: str
    initial_state: Dict[str, Any] = Field(default_factory=dict)
    max_steps: int = Field(default=100, gt=0, le=1000)


class GraphRunResponse(BaseModel):
    run_id: str
    status: RunStatus
    final_state: Dict[str, Any]
    log: List[LogEntry]
    current_node: Optional[str]
    error: Optional[str] = None


class GraphStateResponse(BaseModel):
    run_id: str
    status: RunStatus
    state: Dict[str, Any]
    current_node: Optional[str]
    log: List[LogEntry]
    error: Optional[str] = None
