from __future__ import annotations

import re
from typing import Any, Callable, Dict, List


class ToolRegistry:
    """Simple registry that maps tool names to callables."""

    def __init__(self) -> None:
        self._tools: Dict[str, Callable[..., Any]] = {}

    def register(self, name: str, func: Callable[..., Any]) -> None:
        self._tools[name] = func

    def get(self, name: str) -> Callable[..., Any]:
        if name not in self._tools:
            raise KeyError(f"Tool {name} is not registered")
        return self._tools[name]

    def list(self) -> List[str]:
        return sorted(self._tools.keys())


def split_text(state: Dict[str, Any]) -> Dict[str, Any]:
    """Break input text into word-based chunks."""
    text = str(state.get("text") or "")
    chunk_size = int(state.get("chunk_size", 120))
    chunk_size = chunk_size if chunk_size > 0 else 120
    words = text.split()
    chunks = [" ".join(words[i : i + chunk_size]) for i in range(0, len(words), chunk_size)]
    return {"chunks": chunks, "chunk_size": chunk_size}


def summarize_chunks(state: Dict[str, Any]) -> Dict[str, Any]:
    """Create terse per-chunk summaries by clipping to a small number of words."""
    chunks: List[str] = list(state.get("chunks") or [])
    max_words = int(state.get("summary_sentence_words", 40))
    max_words = max_words if max_words > 0 else 40
    summaries = []
    for chunk in chunks:
        words = chunk.split()
        snippet = " ".join(words[:max_words])
        summaries.append(snippet)
    return {"summaries": summaries}


def merge_summaries(state: Dict[str, Any]) -> Dict[str, Any]:
    """Merge summaries into a single draft summary."""
    summaries: List[str] = list(state.get("summaries") or [])
    merged = " ".join(part.strip() for part in summaries if part.strip())
    merged = merged.strip()
    return {"summary": merged, "summary_length": len(merged.split())}


_sentence_splitter = re.compile(r"[.!?]")


def _dedupe_sentences(text: str) -> List[str]:
    sentences = [sentence.strip() for sentence in _sentence_splitter.split(text) if sentence.strip()]
    seen = set()
    deduped = []
    for sentence in sentences:
        lowered = sentence.lower()
        if lowered not in seen:
            deduped.append(sentence)
            seen.add(lowered)
    return deduped


def refine_summary(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Refine the merged summary by deduping sentences and progressively shortening
    until it falls under the desired word limit.
    """
    summary = str(state.get("summary") or "")
    limit = int(state.get("summary_limit", 120))
    limit = limit if limit > 0 else 120

    deduped = _dedupe_sentences(summary)
    normalized = ". ".join(deduped).strip()
    words = normalized.split()
    if not words:
        return {"summary": "", "summary_length": 0, "needs_more_refine": False}

    # Trim the summary in 20% increments to demonstrate looping behavior.
    target_length = max(limit, int(len(words) * 0.8))
    trimmed_words = words[:target_length]
    refined = " ".join(trimmed_words).strip()
    needs_more = len(trimmed_words) > limit
    return {"summary": refined, "summary_length": len(trimmed_words), "needs_more_refine": needs_more}


def bootstrap_tools(registry: ToolRegistry) -> None:
    """Register default tools that ship with the sample workflow."""
    registry.register("split_text", split_text)
    registry.register("summarize_chunks", summarize_chunks)
    registry.register("merge_summaries", merge_summaries)
    registry.register("refine_summary", refine_summary)
