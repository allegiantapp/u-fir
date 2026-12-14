"""Shared evaluation helpers. Only `ufir.evals` may read the answer key."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache

from ufir.config import get_settings


@lru_cache(maxsize=None)
def load_key(name: str):
    return json.loads((get_settings().answer_key_dir / name).read_text(encoding="utf-8"))


@dataclass
class PRF:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    def add_sets(self, got: set, truth: set) -> None:
        self.tp += len(got & truth)
        self.fp += len(got - truth)
        self.fn += len(truth - got)

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0

    def as_dict(self) -> dict:
        return {"precision": round(self.precision, 3), "recall": round(self.recall, 3),
                "f1": round(self.f1, 3), "support": self.tp + self.fn}
