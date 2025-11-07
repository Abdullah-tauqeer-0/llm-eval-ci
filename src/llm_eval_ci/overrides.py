from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from .models import CaseResult


def load_overrides(path: str | Path | None) -> dict[str, dict[str, Any]]:
    if path is None:
        return {}

    file_path = Path(path)
    if not file_path.exists():
        return {}

    raw = file_path.read_text(encoding="utf-8-sig")
    suffix = file_path.suffix.lower()
    if suffix in {".yaml", ".yml"}:
        data = yaml.safe_load(raw)
    elif suffix == ".json":
        data = json.loads(raw)
    else:
        return {}

    if not isinstance(data, dict):
        return {}

    output: dict[str, dict[str, Any]] = {}
    for case_id, payload in data.items():
        if isinstance(payload, dict):
            output[str(case_id)] = payload
    return output


def apply_override(case_result: CaseResult, override: dict[str, Any]) -> None:
    verdict = override.get("verdict")
    score = override.get("score")
    reason = override.get("reason")
    category = override.get("category")

    if verdict is not None:
        normalized = str(verdict).strip().lower()
        case_result.final_passed = normalized in {"pass", "passed", "true", "1", "yes"}

    if score is not None:
        try:
            case_result.final_score = float(score)
        except (TypeError, ValueError):
            pass

    if reason is not None:
        case_result.final_reason = str(reason)

    if category is not None:
        case_result.final_category = str(category)

    case_result.override_applied = True
