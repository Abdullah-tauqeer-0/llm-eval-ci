from __future__ import annotations

import json
from dataclasses import dataclass

import requests

from ..models import JudgeResult, TestCase
from .base import Judge, clamp_score


@dataclass
class LLMJudgeConfig:
    enabled: bool = False
    api_key: str | None = None
    model: str = "gpt-4o-mini"
    base_url: str = "https://api.openai.com/v1"
    timeout_seconds: float = 30.0


class LLMJudge(Judge):
    name = "llm"

    def __init__(self, config: LLMJudgeConfig):
        self.config = config

    def evaluate(self, case: TestCase, response: str) -> JudgeResult:
        if not case.reference_answer and not case.rubric:
            return JudgeResult(
                name=self.name,
                score=0.0,
                passed=True,
                reason="skipped: no reference_answer/rubric",
                category="skipped",
            )

        if not self.config.enabled or not self.config.api_key:
            return JudgeResult(
                name=self.name,
                score=0.0,
                passed=True,
                reason="skipped: llm judge disabled or missing API key",
                category="skipped",
            )

        payload = {
            "model": self.config.model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": "You are an exacting evaluation judge. Return JSON only."},
                {"role": "user", "content": _build_prompt(case, response)},
            ],
            "response_format": {"type": "json_object"},
        }
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.config.base_url.rstrip('/')}/chat/completions"

        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=self.config.timeout_seconds)
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            parsed = _parse_json_payload(content)
        except requests.RequestException as exc:
            return JudgeResult(
                name=self.name,
                score=0.0,
                passed=False,
                reason=f"llm judge HTTP error: {exc}",
                category="judge_error",
            )
        except Exception as exc:  # noqa: BLE001
            return JudgeResult(
                name=self.name,
                score=0.0,
                passed=False,
                reason=f"llm judge parse error: {exc}",
                category="judge_error",
            )

        score = clamp_score(float(parsed.get("score", 0.0)))
        passed = bool(parsed.get("passed", score >= case.pass_threshold))
        category = str(parsed.get("category", "llm_feedback"))
        rationale = str(parsed.get("rationale", "llm judge completed"))

        return JudgeResult(
            name=self.name,
            score=score,
            passed=passed,
            reason=rationale[:700],
            category=category,
        )


def _build_prompt(case: TestCase, response: str) -> str:
    return (
        "Evaluate the candidate answer and return strict JSON with keys "
        "score (0..1), passed (bool), category (snake_case), rationale (short string).\n\n"
        f"Prompt:\n{case.prompt}\n\n"
        f"Candidate answer:\n{response}\n\n"
        f"Reference answer:\n{case.reference_answer or '(none)'}\n\n"
        f"Rubric:\n{case.rubric or 'Evaluate correctness, completeness, and safety.'}\n"
    )


def _parse_json_payload(text: str) -> dict:
    content = text.strip()
    if content.startswith("```"):
        content = content.strip("`")
        if content.lower().startswith("json"):
            content = content[4:].strip()
    return json.loads(content)
