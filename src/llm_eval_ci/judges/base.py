from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import JudgeResult, TestCase


class Judge(ABC):
    name: str

    @abstractmethod
    def evaluate(self, case: TestCase, response: str) -> JudgeResult:
        raise NotImplementedError


def clamp_score(value: float) -> float:
    if value < 0:
        return 0.0
    if value > 1:
        return 1.0
    return value
