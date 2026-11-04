"""可选 RAG 检索接口。

默认 `NullRetriever` 不检索；接入向量库时只需实现 `Retriever`，
检索结果仅作为提示词上下文与引用白名单，不参与数值计算。
"""

from __future__ import annotations

from typing import Protocol

from pydantic import Field

from .schemas import StrictModel


class RetrievedDoc(StrictModel):
    ref: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=120)
    snippet: str = Field(min_length=1, max_length=600)
    score: float = Field(default=0.0, ge=0.0, le=1.0)


class Retriever(Protocol):
    async def search(self, query: str, *, limit: int = 3) -> list[RetrievedDoc]: ...


class NullRetriever:
    async def search(self, query: str, *, limit: int = 3) -> list[RetrievedDoc]:
        return []


class InMemoryRetriever:
    """按顺序返回前 N 条；用于演示 RAG 链路占位，生产请替换为向量检索。"""

    def __init__(self, docs: list[RetrievedDoc] | None = None) -> None:
        self._docs = docs or []

    async def search(self, query: str, *, limit: int = 3) -> list[RetrievedDoc]:
        return self._docs[: max(0, limit)]


__all__ = ["InMemoryRetriever", "NullRetriever", "RetrievedDoc", "Retriever"]
