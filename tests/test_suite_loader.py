from pathlib import Path

from llm_eval_ci.suite_loader import load_suite


def test_load_yaml_suite():
    cases = load_suite(Path("suites/support_assistant.yaml"))
    assert len(cases) >= 6
    assert cases[0].id == "policy_hours"
    assert "Monday" in cases[0].expected_contains


def test_load_json_suite(tmp_path):
    suite_file = tmp_path / "suite.json"
    suite_file.write_text(
        '[{"id":"one","prompt":"hello","expected_contains":["hello"],"mock_response":"hello"}]',
        encoding="utf-8",
    )
    cases = load_suite(suite_file)
    assert len(cases) == 1
    assert cases[0].id == "one"
