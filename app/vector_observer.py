from __future__ import annotations

from pathlib import Path
from typing import Any

from app.config import get_settings
from app.knowledge import SearchResult
from app.storage import VECTOR_OBSERVATION_LOG, append_jsonl


class VectorRetrievalObserver:
    """Feature-flagged sidecar retrieval observer.

    It never changes the answer path. When enabled, it records vector Top-K
    beside the keyword Top-K so we can evaluate Hybrid Retrieval readiness.
    """

    def __init__(self) -> None:
        self._index: dict[str, Any] | None = None
        self._load_error: str | None = None

    def observe(self, question: str, keyword_results: list[SearchResult]) -> None:
        settings = get_settings()
        if not settings.vector_search_enabled:
            return

        vector_results: list[dict[str, Any]] = []
        status = "ok"
        error = ""
        try:
            vector_results = self._search(question, settings.vector_observation_limit)
        except Exception as exc:  # Observation must never break /api/ask.
            status = "error"
            error = f"{type(exc).__name__}: {exc}"

        append_jsonl(
            VECTOR_OBSERVATION_LOG,
            {
                "status": status,
                "question": question,
                "vector_index_root": settings.vector_index_root,
                "vector_error": error,
                "keyword_top": [
                    {
                        "title": item.document.title,
                        "path": item.document.path,
                        "score": item.score,
                    }
                    for item in keyword_results[: settings.vector_observation_limit]
                ],
                "vector_top": [
                    {
                        "title": item.get("title", ""),
                        "path": item.get("path", ""),
                        "score": item.get("score", 0),
                    }
                    for item in vector_results
                ],
                "overlap_titles": sorted(
                    {item.document.title for item in keyword_results[: settings.vector_observation_limit]}
                    & {str(item.get("title", "")) for item in vector_results}
                ),
            },
        )

    def _search(self, question: str, limit: int) -> list[dict[str, Any]]:
        from scripts.vector_index_lib import load_index, search_index

        settings = get_settings()
        if self._load_error:
            raise RuntimeError(self._load_error)
        if self._index is None:
            try:
                self._index = load_index(Path(settings.vector_index_root))
            except Exception as exc:
                self._load_error = f"{type(exc).__name__}: {exc}"
                raise
        return search_index(self._index, question, limit=limit)


vector_observer = VectorRetrievalObserver()
