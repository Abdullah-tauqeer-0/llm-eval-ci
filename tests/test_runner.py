from pathlib import Path

from llm_eval_ci.runner import run_evaluation


def test_run_evaluation_generates_reports(tmp_path):
    output_dir = tmp_path / "reports"
    result = run_evaluation(
        suite_path="suites/support_assistant.yaml",
        output_dir=str(output_dir),
        baseline_path=None,
        overrides_path=None,
        target_config_path=None,
        enable_llm_judge=False,
        quality_drop_threshold=0.05,
        min_pass_rate=0.0,
        fail_on_regression=True,
    )

    assert Path(result["json_path"]).exists()
    assert Path(result["html_path"]).exists()
    assert Path(result["gate_path"]).exists()
    report = result["report"]
    assert report.summary.total_tests >= 6
    assert report.summary.passed_tests < report.summary.total_tests


def test_quality_gate_fails_on_high_min_pass_rate(tmp_path):
    output_dir = tmp_path / "reports"
    result = run_evaluation(
        suite_path="suites/support_assistant.yaml",
        output_dir=str(output_dir),
        baseline_path=None,
        overrides_path=None,
        target_config_path=None,
        enable_llm_judge=False,
        quality_drop_threshold=0.05,
        min_pass_rate=0.95,
        fail_on_regression=True,
    )

    assert result["gate"]["passed"] is False
    assert any("min_pass_rate" in reason for reason in result["gate"]["reasons"])
