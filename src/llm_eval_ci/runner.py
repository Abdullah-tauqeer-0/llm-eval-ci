from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .analytics import compute_core_metrics, compute_diff
from .judges import HeuristicJudge, LLMJudge, LLMJudgeConfig
from .models import CaseResult, JudgeResult, RunReport, RunSummary, TestCase
from .overrides import apply_override, load_overrides
from .reports import load_baseline, write_html_report, write_json_report
from .suite_loader import load_suite
from .targets import build_target_client, load_target_config

DEFAULT_WEIGHTS = {"heuristic": 0.7, "llm": 0.3}


def run_evaluation(
    suite_path: str,
    output_dir: str,
    baseline_path: str | None = None,
    overrides_path: str | None = None,
    target_config_path: str | None = None,
    enable_llm_judge: bool = False,
    llm_api_key: str | None = None,
    llm_model: str = "gpt-4o-mini",
    llm_base_url: str = "https://api.openai.com/v1",
    quality_drop_threshold: float = 0.02,
    min_pass_rate: float = 0.0,
    fail_on_regression: bool = True,
) -> dict[str, Any]:
    test_cases = load_suite(suite_path)
    target_config = load_target_config(target_config_path)
    target = build_target_client(target_config)

    heuristic_judge = HeuristicJudge()
    llm_judge = LLMJudge(
        LLMJudgeConfig(
            enabled=enable_llm_judge,
            api_key=llm_api_key or os.getenv("OPENAI_API_KEY"),
            model=llm_model,
            base_url=llm_base_url,
        )
    )

    overrides = load_overrides(overrides_path)
    results: list[CaseResult] = []

    for case in test_cases:
        results.append(_evaluate_case(case, target, heuristic_judge, llm_judge, enable_llm_judge))

    for case_result in results:
        override = overrides.get(case_result.case_id)
        if override:
            apply_override(case_result, override)

    baseline_cases, baseline_summary = load_baseline(baseline_path)
    metrics = compute_core_metrics(results)
    diff = compute_diff(results, baseline_cases, baseline_summary)

    commit = (
        os.getenv("GITHUB_SHA")
        or os.getenv("CI_COMMIT_SHA")
        or os.getenv("COMMIT_SHA")
        or "local"
    )
    summary = RunSummary(
        timestamp=datetime.now(timezone.utc).isoformat(),
        commit=commit,
        suite_path=suite_path,
        total_tests=metrics["total"],
        passed_tests=metrics["passed"],
        pass_rate=metrics["pass_rate"],
        avg_score=metrics["avg_score"],
        metrics=metrics,
    )
    report = RunReport(summary=summary, cases=results, diff=diff)

    json_report_path = write_json_report(report, output_dir)
    html_report_path = write_html_report(report, output_dir)
    gate = evaluate_quality_gate(
        report=report,
        quality_drop_threshold=quality_drop_threshold,
        min_pass_rate=min_pass_rate,
        fail_on_regression=fail_on_regression,
    )

    gate_path = Path(output_dir) / "gate_result.json"
    gate_path.write_text(json.dumps(gate, indent=2), encoding="utf-8")

    return {
        "report": report,
        "json_path": str(json_report_path),
        "html_path": str(html_report_path),
        "gate_path": str(gate_path),
        "gate": gate,
    }


def evaluate_quality_gate(
    report: RunReport,
    quality_drop_threshold: float,
    min_pass_rate: float,
    fail_on_regression: bool,
) -> dict[str, Any]:
    reasons: list[str] = []
    pass_rate = report.summary.pass_rate

    if pass_rate < min_pass_rate:
        reasons.append(f"pass_rate {pass_rate:.4f} below min_pass_rate {min_pass_rate:.4f}")

    if report.diff.get("has_baseline"):
        pass_rate_delta = report.diff.get("pass_rate_delta")
        avg_score_delta = report.diff.get("avg_score_delta")
        regressions = int(report.diff.get("regressions", 0))

        if pass_rate_delta is not None and pass_rate_delta < -quality_drop_threshold:
            reasons.append(
                f"pass_rate_delta {float(pass_rate_delta):.4f} below allowed {-quality_drop_threshold:.4f}"
            )
        if avg_score_delta is not None and avg_score_delta < -quality_drop_threshold:
            reasons.append(
                f"avg_score_delta {float(avg_score_delta):.4f} below allowed {-quality_drop_threshold:.4f}"
            )
        if fail_on_regression and regressions > 0:
            reasons.append(f"{regressions} regression(s) detected")

    return {
        "passed": len(reasons) == 0,
        "reasons": reasons,
        "quality_drop_threshold": quality_drop_threshold,
        "min_pass_rate": min_pass_rate,
        "fail_on_regression": fail_on_regression,
    }


def _evaluate_case(
    case: TestCase,
    target,
    heuristic_judge: HeuristicJudge,
    llm_judge: LLMJudge,
    enable_llm_judge: bool,
) -> CaseResult:
    try:
        response = target.infer(case)
    except Exception as exc:  # noqa: BLE001
        error_judge = JudgeResult(
            name="target",
            score=0.0,
            passed=False,
            reason=str(exc),
            category="target_error",
        )
        return CaseResult(
            case_id=case.id,
            prompt=case.prompt,
            response=f"[TARGET_ERROR] {exc}",
            tags=case.tags,
            judge_results=[error_judge],
            final_score=0.0,
            final_passed=False,
            final_reason=str(exc),
            final_category="target_error",
            metadata=case.metadata,
        )

    judge_results: list[JudgeResult] = [heuristic_judge.evaluate(case, response)]
    if enable_llm_judge:
        judge_results.append(llm_judge.evaluate(case, response))

    final_score, final_passed, final_reason, final_category = _aggregate(case, judge_results)
    return CaseResult(
        case_id=case.id,
        prompt=case.prompt,
        response=response,
        tags=case.tags,
        judge_results=judge_results,
        final_score=final_score,
        final_passed=final_passed,
        final_reason=final_reason,
        final_category=final_category,
        metadata=case.metadata,
    )


def _aggregate(case: TestCase, judge_results: list[JudgeResult]) -> tuple[float, bool, str, str]:
    active = [jr for jr in judge_results if jr.category != "skipped"]
    if not active:
        return 0.0, False, "no active judges", "no_judges"

    weighted_sum = 0.0
    weight_total = 0.0
    for jr in active:
        weight = DEFAULT_WEIGHTS.get(jr.name, 0.5)
        weighted_sum += jr.score * weight
        weight_total += weight

    score = weighted_sum / weight_total if weight_total else 0.0
    explicit_fail = any(not jr.passed for jr in active)
    final_passed = (score >= case.pass_threshold) and not explicit_fail

    failed = [jr for jr in active if not jr.passed]
    if failed:
        reason = " | ".join(jr.reason for jr in failed)
        category = failed[0].category
    else:
        reason = "all active judges passed"
        category = "pass"

    return score, final_passed, reason[:700], category
