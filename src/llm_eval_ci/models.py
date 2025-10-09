from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class TestCase:
    id: str
    prompt: str
    expected_contains: list[str] = field(default_factory=list)
    forbidden_contains: list[str] = field(default_factory=list)
    expected_regex: list[str] = field(default_factory=list)
    reference_answer: str | None = None
    rubric: str | None = None
    tags: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    mock_response: str | None = None
    pass_threshold: float = 0.7


@dataclass
class JudgeResult:
    name: str
    score: float
    passed: bool
    reason: str
    category: str


@dataclass
class CaseResult:
    case_id: str
    prompt: str
    response: str
    tags: list[str]
    judge_results: list[JudgeResult]
    final_score: float
    final_passed: bool
    final_reason: str
    final_category: str
    override_applied: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class RunSummary:
    timestamp: str
    commit: str
    suite_path: str
    total_tests: int
    passed_tests: int
    pass_rate: float
    avg_score: float
    metrics: dict[str, Any]


@dataclass
class RunReport:
    summary: RunSummary
    cases: list[CaseResult]
    diff: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
