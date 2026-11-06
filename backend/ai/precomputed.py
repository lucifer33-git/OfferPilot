"""L1 预生成结果仓库：离线演示与比赛模式直接读取，零成本零延迟。

目录结构（随仓库分发）：
```
ai/precomputed/
├── index.json
├── reports/<case_id>.json
└── learning/<case_id>.json
```
索引条目可按 `case_id` 或输入哈希命中；内容会再次通过 Pydantic 校验，
损坏或不合规的文件会被忽略并自动降级，不影响接口可用性。
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Literal

from pydantic import Field

from .schemas import LearningPlanDraft, ReportDraft, StrictModel


class PrecomputedEntry(StrictModel):
    chain: Literal["report", "learning"]
    case_id: str | None = Field(default=None, max_length=64)
    input_hash: str | None = Field(default=None, max_length=64)
    file: str = Field(min_length=1, max_length=255)
    model: str = Field(default="precomputed:v0.1", max_length=64)
    generated_at: str | None = None
    note: str | None = Field(default=None, max_length=200)


class PrecomputedIndex(StrictModel):
    version: str = "v0.1"
    entries: list[PrecomputedEntry] = Field(default_factory=list)


class PrecomputedHit(StrictModel):
    entry: PrecomputedEntry
    report: ReportDraft | None = None
    learning: LearningPlanDraft | None = None


class PrecomputedStore:
    def __init__(self, root: str | Path | None) -> None:
        self._root = Path(root) if root else None
        self._index: PrecomputedIndex | None = None
        self._loading = False
        self._lock = threading.Lock()

    @property
    def enabled(self) -> bool:
        return self._root is not None and (self._root / "index.json").exists()

    def _load(self) -> PrecomputedIndex:
        if self._index is not None:
            return self._index
        with self._lock:
            if self._index is not None:
                return self._index
            self._loading = True
            try:
                raw = json.loads((self._root / "index.json").read_text(encoding="utf-8"))
                self._index = PrecomputedIndex.model_validate(raw)
            except (OSError, ValueError, TypeError):
                self._index = PrecomputedIndex()
            finally:
                self._loading = False
            return self._index

    def _match(
        self, chain: str, case_id: str | None, hash_value: str | None
    ) -> PrecomputedEntry | None:
        if not self.enabled:
            return None
        entries = [item for item in self._load().entries if item.chain == chain]
        if case_id:
            for item in entries:
                if item.case_id == case_id:
                    return item
        if hash_value:
            for item in entries:
                if item.input_hash and item.input_hash == hash_value:
                    return item
        return None

    def _read(self, entry: PrecomputedEntry) -> PrecomputedHit | None:
        if self._root is None:
            return None
        target = (self._root / entry.file).resolve()
        if not target.is_relative_to(self._root.resolve()) or not target.exists():
            return None
        try:
            payload = json.loads(target.read_text(encoding="utf-8"))
            if entry.chain == "report":
                return PrecomputedHit(entry=entry, report=ReportDraft.model_validate(payload))
            return PrecomputedHit(entry=entry, learning=LearningPlanDraft.model_validate(payload))
        except (OSError, ValueError, TypeError):
            return None

    def get_report(self, case_id: str | None, hash_value: str | None) -> PrecomputedHit | None:
        entry = self._match("report", case_id, hash_value)
        return self._read(entry) if entry else None

    def get_learning(
        self, case_id: str | None, hash_value: str | None
    ) -> PrecomputedHit | None:
        entry = self._match("learning", case_id, hash_value)
        return self._read(entry) if entry else None
