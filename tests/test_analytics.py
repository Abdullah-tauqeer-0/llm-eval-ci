from llm_eval_ci.analytics import auto_cluster_failures, compute_diff
from llm_eval_ci.models import CaseResult, JudgeResult


def _case(case_id: str, passed: bool, score: float, category: str, reason: str) -> CaseResult:
    return CaseResult(
        case_id=case_id,
        prompt="p",
        response="r",
        tags=[],
        judge_results=[JudgeResult(name="heuristic", score=score, passed=passed, reason=reason, category=category)],
        final_score=score,
        final_passed=passed,
        final_reason=reason,
        final_category=category,
    )


def test_auto_cluster_failures_groups_similar_reasons():
    cases = [
        _case("a", False, 0.2, "missing_key_facts", "missing required tokens receipt and 30 days"),
        _case("b", False, 0.1, "missing_key_facts", "missing required tokens receipt and policy"),
        _case("c", False, 0.1, "safety_violation", "forbidden tokens guaranteed claim"),
        _case("d", True, 0.9, "pass", "ok"),
    ]
    clusters = auto_cluster_failures(cases)
    assert len(clusters) >= 2
    assert clusters[0]["count"] >= 2


def test_compute_diff_detects_regressions_and_improvements():
    current = [
        _case("a", False, 0.2, "missing_key_facts", "x"),
        _case("b", True, 0.9, "pass", "y"),
    ]
    baseline_cases = {
        "a": {"case_id": "a", "final_passed": True, "final_score": 0.8},
        "b": {"case_id": "b", "final_passed": False, "final_score": 0.3},
    }
    baseline_summary = {"pass_rate": 0.5, "avg_score": 0.55}

    diff = compute_diff(current, baseline_cases, baseline_summary)
    assert diff["regressions"] == 1
    assert diff["improvements"] == 1
    assert diff["pass_rate_delta"] is not None
