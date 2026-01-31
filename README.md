# LLM Evaluation & Regression Testing Platform

Mini "CI for LLM apps": run prompts/RAG pipelines against a test suite, score quality, compare with baseline, and fail CI when quality drops.

## What You Get

- YAML/JSON test suite format
- Multiple judges:
  - heuristic judge
  - optional LLM judge (OpenAI-compatible endpoint)
  - human override file for manual adjudication
- Reports:
  - `run_report.json`
  - `report.html` dashboard
  - baseline diffs (`pass_rate_delta`, `avg_score_delta`, regressions)
- Metrics:
  - `% tests passing`
  - drift detection per commit
  - top failure categories + auto-clustered failure themes
- GitHub Actions workflow for PRs
- Merge-blocking quality gate when performance regresses

## Project Structure

- `src/llm_eval_ci/` core package
- `suites/` example eval suites
- `overrides/` human override examples
- `reports/baseline/` stored baseline run
- `.github/workflows/llm-eval-regression.yml` PR workflow
- `tests/` unit tests

## Install

```bash
python -m pip install -e .[dev]
```

## Run Evaluation

```bash
llm-eval run \
  --suite suites/support_assistant.yaml \
  --output-dir reports/latest \
  --min-pass-rate 0.50
```

Outputs:

- `reports/latest/run_report.json`
- `reports/latest/report.html`
- `reports/latest/gate_result.json`

## Run With Baseline Diff

```bash
llm-eval run \
  --suite suites/support_assistant.yaml \
  --output-dir reports/latest \
  --baseline reports/baseline/sample_baseline.json \
  --quality-drop-threshold 0.02 \
  --min-pass-rate 0.50
```

Gate fails if:

- pass rate drops below `--min-pass-rate`
- `pass_rate_delta < -quality_drop_threshold`
- `avg_score_delta < -quality_drop_threshold`
- regressions exist (unless `--allow-regressions`)

## Enable Optional LLM Judge

```bash
export OPENAI_API_KEY=...
llm-eval run --suite suites/support_assistant.yaml --enable-llm-judge
```

Supported env/flags:

- `OPENAI_API_KEY`
- `OPENAI_MODEL` (default `gpt-4o-mini`)
- `OPENAI_BASE_URL` (default `https://api.openai.com/v1`)

## Use HTTP Target Instead of Mock

Default mode is mock (uses each case's `mock_response`).

For live endpoints, create JSON config (example in `target_config.example.json`) and run:

```bash
llm-eval run \
  --suite suites/support_assistant.yaml \
  --target-config target_config.example.json
```

## Human Override

Overrides file format:

```json
{
  "refund_policy": {
    "verdict": "fail",
    "reason": "Human review confirmed failure",
    "category": "human_confirmed_policy_miss"
  }
}
```

Run with overrides:

```bash
llm-eval run --suite suites/support_assistant.yaml --overrides overrides/human_overrides.json
```

## GitHub PR Gate

Workflow file is included at:

- `.github/workflows/llm-eval-regression.yml`

To block merges:

1. Push this repo to GitHub.
2. Enable branch protection on your main branch.
3. Require `llm-eval-regression` status check to pass.

## Baseline Management

After validating an intentional improvement, update baseline:

```bash
cp reports/latest/run_report.json reports/baseline/sample_baseline.json
```

Commit this baseline update with the related app/prompt changes.
