from __future__ import annotations

import re
from collections import Counter
from typing import Any

from .models import CaseResult

STOPWORDS = {
    "the",
    "and",
    "for",
    "that",
    "with",
    "this",
    "from",
    "have",
    "your",
    "into",
    "about",
    "test",
    "case",
    "failed",
    "judge",
    "response",
    "token",
    "tokens",
}


def compute_core_metrics(cases: list[CaseResult]) -> dict[str, Any]:
    total = len(cases)
    passed = sum(1 for case in cases if case.final_passed)
    pass_rate = _ratio(passed, total)
    avg_score = _avg([case.final_score for case in cases])

    failure_counter: Counter[str] = Counter()
    for case in cases:
        if not case.final_passed:
            failure_counter[case.final_category or "uncategorized"] += 1

    return {
        "total": total,
        "passed": passed,
        "pass_rate": pass_rate,
        "avg_score": avg_score,
        "failure_category_counts": dict(failure_counter),
        "top_failure_categories": [
            {"category": category, "count": count} for category, count in failure_counter.most_common(5)
        ],
        "failure_clusters": auto_cluster_failures(cases),
    }


def auto_cluster_failures(cases: list[CaseResult], top_n: int = 5) -> list[dict[str, Any]]:
    failed = [case for case in cases if not case.final_passed]
    clusters: list[dict[str, Any]] = []

    for case in failed:
        tokens = _tokenize(case.final_category + " " + case.final_reason)
        if not tokens:
            tokens = {case.final_category or "uncategorized"}

        best_cluster = None
        best_similarity = 0.0
        for cluster in clusters:
            similarity = _jaccard(tokens, set(cluster["tokens"]))
            if similarity > best_similarity:
                best_similarity = similarity
                best_cluster = cluster

        if best_cluster is None or best_similarity < 0.25:
            clusters.append({"tokens": Counter(tokens), "cases": [case.case_id]})
        else:
            best_cluster["tokens"].update(tokens)
            best_cluster["cases"].append(case.case_id)

    output: list[dict[str, Any]] = []
    for cluster in clusters:
        top_tokens = [token for token, _ in cluster["tokens"].most_common(2)]
        output.append(
            {
                "label": " / ".join(top_tokens) if top_tokens else "uncategorized",
                "count": len(cluster["cases"]),
                "cases": cluster["cases"][:10],
            }
        )
    output.sort(key=lambda item: item["count"], reverse=True)
    return output[:top_n]


def compute_diff(
    current_cases: list[CaseResult],
    baseline_cases: dict[str, dict[str, Any]] | None,
    baseline_summary: dict[str, Any] | None,
) -> dict[str, Any]:
    if not baseline_cases:
        return {
            "has_baseline": False,
            "changes": [],
            "regressions": 0,
            "improvements": 0,
            "new_cases": 0,
            "resolved_failures": 0,
            "pass_rate_delta": None,
            "avg_score_delta": None,
        }

    regressions = 0
    improvements = 0
    new_cases = 0
    resolved_failures = 0
    changes: list[dict[str, Any]] = []

    for case in current_cases:
        previous = baseline_cases.get(case.case_id)
        if previous is None:
            new_cases += 1
            continue

        old_passed = bool(previous.get("final_passed", False))
        old_score = float(previous.get("final_score", 0.0))
        score_delta = case.final_score - old_score

        if old_passed != case.final_passed or abs(score_delta) >= 0.001:
            changes.append(
                {
                    "case_id": case.case_id,
                    "old_passed": old_passed,
                    "new_passed": case.final_passed,
                    "old_score": old_score,
                    "new_score": case.final_score,
                    "score_delta": score_delta,
                }
            )

        if old_passed and not case.final_passed:
            regressions += 1
        elif not old_passed and case.final_passed:
            improvements += 1
            resolved_failures += 1

    baseline_pass_rate = baseline_summary.get("pass_rate") if baseline_summary else None
    baseline_avg_score = baseline_summary.get("avg_score") if baseline_summary else None
    current_pass_rate = _ratio(sum(1 for c in current_cases if c.final_passed), len(current_cases))
    current_avg_score = _avg([c.final_score for c in current_cases])

    pass_rate_delta = None if baseline_pass_rate is None else current_pass_rate - float(baseline_pass_rate)
    avg_score_delta = None if baseline_avg_score is None else current_avg_score - float(baseline_avg_score)

    return {
        "has_baseline": True,
        "changes": changes,
        "regressions": regressions,
        "improvements": improvements,
        "new_cases": new_cases,
        "resolved_failures": resolved_failures,
        "pass_rate_delta": pass_rate_delta,
        "avg_score_delta": avg_score_delta,
    }


def _tokenize(text: str) -> set[str]:
    tokens = re.findall(r"[a-z]{3,}", text.lower())
    return {token for token in tokens if token not in STOPWORDS}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    union = a | b
    if not union:
        return 0.0
    return len(a & b) / len(union)


def _ratio(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return numerator / denominator


def _avg(values: list[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)
