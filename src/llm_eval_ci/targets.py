from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import requests

from .models import TestCase


class TargetError(RuntimeError):
    pass


@dataclass
class TargetConfig:
    mode: str = "mock"
    url: str | None = None
    method: str = "POST"
    prompt_field: str = "prompt"
    response_field: str = "response"
    timeout_seconds: float = 20.0
    headers: dict[str, str] = field(default_factory=dict)
    extra_payload: dict[str, Any] = field(default_factory=dict)


class TargetClient:
    def infer(self, case: TestCase) -> str:
        raise NotImplementedError


class MockTargetClient(TargetClient):
    def infer(self, case: TestCase) -> str:
        if case.mock_response is not None:
            return case.mock_response
        return case.prompt


class HttpTargetClient(TargetClient):
    def __init__(self, config: TargetConfig):
        if not config.url:
            raise TargetError("HTTP target requires 'url'")
        self.config = config

    def infer(self, case: TestCase) -> str:
        payload: dict[str, Any] = dict(self.config.extra_payload)
        payload[self.config.prompt_field] = case.prompt
        payload["case_id"] = case.id
        if case.metadata:
            payload["metadata"] = case.metadata

        try:
            response = requests.request(
                method=self.config.method.upper(),
                url=self.config.url,
                json=payload,
                headers=self.config.headers,
                timeout=self.config.timeout_seconds,
            )
        except requests.RequestException as exc:
            raise TargetError(f"HTTP request failed for case '{case.id}': {exc}") from exc

        if response.status_code >= 400:
            raise TargetError(
                f"HTTP request returned {response.status_code} for case '{case.id}': {response.text[:300]}"
            )

        content_type = response.headers.get("content-type", "")
        if "application/json" in content_type.lower():
            body = response.json()
            value = _extract_nested(body, self.config.response_field)
            if value is None:
                raise TargetError(
                    f"response_field '{self.config.response_field}' not found for case '{case.id}'"
                )
            return str(value)
        return response.text


def load_target_config(path: str | Path | None) -> TargetConfig:
    if path is None:
        return TargetConfig()

    config_path = Path(path)
    if not config_path.exists():
        raise TargetError(f"Target config not found: {config_path}")

    if config_path.suffix.lower() != ".json":
        raise TargetError("Target config currently supports only .json")

    data = json.loads(config_path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise TargetError("Target config must be an object")

    return TargetConfig(
        mode=str(data.get("mode", "mock")),
        url=data.get("url"),
        method=str(data.get("method", "POST")),
        prompt_field=str(data.get("prompt_field", "prompt")),
        response_field=str(data.get("response_field", "response")),
        timeout_seconds=float(data.get("timeout_seconds", 20.0)),
        headers={str(k): str(v) for k, v in dict(data.get("headers", {})).items()},
        extra_payload=dict(data.get("extra_payload", {})),
    )


def build_target_client(config: TargetConfig) -> TargetClient:
    mode = config.mode.lower().strip()
    if mode == "mock":
        return MockTargetClient()
    if mode == "http":
        return HttpTargetClient(config)
    raise TargetError(f"Unsupported target mode: {config.mode}")


def _extract_nested(payload: Any, dotted_path: str) -> Any:
    current = payload
    for part in dotted_path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
            continue
        return None
    return current
