from __future__ import annotations

from .engine import WorkflowEngine
from .models import Condition, Edge, GraphCreateRequest


async def register_summarization_workflow(engine: WorkflowEngine) -> str:
    """
    Register the sample "Summarization + Refinement" workflow (Option B from the
    assignment) and return its graph_id.
    """
    request = GraphCreateRequest(
        nodes=["split_text", "summarize_chunks", "merge_summaries", "refine_summary"],
        start="split_text",
        edges=[
            Edge(source="split_text", target="summarize_chunks"),
            Edge(source="summarize_chunks", target="merge_summaries"),
            Edge(source="merge_summaries", target="refine_summary"),
            Edge(
                source="refine_summary",
                target="refine_summary",
                condition=Condition(key="needs_more_refine", op="eq", value=True),
            ),
            Edge(
                source="refine_summary",
                target=None,
                condition=Condition(key="needs_more_refine", op="eq", value=False),
            ),
        ],
        metadata={
            "title": "Summarization + Refinement",
            "description": "Splits text, summarizes chunks, merges, and refines until under a target length.",
        },
    )
    graph = await engine.create_graph(request)
    return graph.id
