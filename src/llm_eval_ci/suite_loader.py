from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from .models import TestCase


class SuiteLoadError(ValueError):
    pass


def load_suite(path: str | Path) -> list[TestCase]:
    suite_path = Path(path)
    if not suite_path.exists():
        raise SuiteLoadError(f"Suite file not found: {suite_path}")

    payload = _read_structured_file(suite_path)
    if isinstance(payload, dict):
        tests = payload.get("tests")
        if tests is None:
            raise SuiteLoadError("Suite object must contain a 'tests' key")
    elif isinstance(payload, list):
        tests = payload
    else:
        raise SuiteLoadError("Suite must be a list or object with 'tests'")

    if not isinstance(tests, list):
        raise SuiteLoadError("'tests' must be a list")

    cases: list[TestCase] = []
    for idx, raw in enumerate(tests):
        if not isinstance(raw, dict):
            raise SuiteLoadError(f"Test case at index {idx} must be an object")
        cases.append(_parse_case(raw, idx))

    if not cases:
        raise SuiteLoadError("Suite is empty")

    return cases


def _read_structured_file(path: Path) -> Any:
    suffix = path.suffix.lower()
    raw = path.read_text(encoding="utf-8-sig")
    if suffix in {".yaml", ".yml"}:
        return yaml.safe_load(raw)
    if suffix == ".json":
        return json.loads(raw)
    raise SuiteLoadError("Unsupported suite format, use .yaml/.yml/.json")


def _parse_case(raw: dict[str, Any], idx: int) -> TestCase:
    case_id = str(raw.get("id") or f"case_{idx + 1}")
    prompt = raw.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip():
        raise SuiteLoadError(f"Test '{case_id}' is missing non-empty 'prompt'")

    pass_threshold = raw.get("pass_threshold", 0.7)
    try:
        threshold = float(pass_threshold)
    except (TypeError, ValueError) as exc:
        raise SuiteLoadError(f"Test '{case_id}' has invalid pass_threshold") from exc

    return TestCase(
        id=case_id,
        prompt=prompt.strip(),
        expected_contains=_as_list(raw.get("expected_contains"), case_id, "expected_contains"),
        forbidden_contains=_as_list(raw.get("forbidden_contains"), case_id, "forbidden_contains"),
        expected_regex=_as_list(raw.get("expected_regex"), case_id, "expected_regex"),
        reference_answer=_as_optional_str(raw.get("reference_answer")),
        rubric=_as_optional_str(raw.get("rubric")),
        tags=_as_list(raw.get("tags"), case_id, "tags"),
        metadata=_as_object(raw.get("metadata"), case_id, "metadata"),
        mock_response=_as_optional_str(raw.get("mock_response")),
        pass_threshold=threshold,
    )


def _as_optional_str(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        stripped = value.strip()
        return stripped if stripped else None
    return str(value)


def _as_object(value: Any, case_id: str, field_name: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise SuiteLoadError(f"Test '{case_id}' field '{field_name}' must be an object")
    return value


def _as_list(value: Any, case_id: str, field_name: str) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if not isinstance(value, list):
        raise SuiteLoadError(f"Test '{case_id}' field '{field_name}' must be list|string")
    return [str(item) for item in value]
