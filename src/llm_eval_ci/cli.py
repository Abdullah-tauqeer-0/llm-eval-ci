from __future__ import annotations

import argparse
import os
import sys

from .runner import run_evaluation


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="llm-eval",
        description="LLM evaluation and regression testing CLI",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run = subparsers.add_parser("run", help="Run evaluation suite")
    run.add_argument("--suite", required=True, help="Path to YAML/JSON test suite")
    run.add_argument("--output-dir", default="reports/latest", help="Directory for report artifacts")
    run.add_argument("--baseline", default=None, help="Path to previous run_report.json")
    run.add_argument("--overrides", default=None, help="Path to human override JSON/YAML")
    run.add_argument("--target-config", default=None, help="Path to target config JSON")
    run.add_argument("--enable-llm-judge", action="store_true", help="Enable optional LLM judge")
    run.add_argument("--llm-model", default=os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
    run.add_argument("--llm-base-url", default=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"))
    run.add_argument("--quality-drop-threshold", type=float, default=0.02)
    run.add_argument("--min-pass-rate", type=float, default=0.0)
    run.add_argument("--allow-regressions", action="store_true", help="Do not fail gate on regressions")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command != "run":
        return 2

    result = run_evaluation(
        suite_path=args.suite,
        output_dir=args.output_dir,
        baseline_path=args.baseline,
        overrides_path=args.overrides,
        target_config_path=args.target_config,
        enable_llm_judge=args.enable_llm_judge,
        llm_api_key=os.getenv("OPENAI_API_KEY"),
        llm_model=args.llm_model,
        llm_base_url=args.llm_base_url,
        quality_drop_threshold=args.quality_drop_threshold,
        min_pass_rate=args.min_pass_rate,
        fail_on_regression=not args.allow_regressions,
    )

    report = result["report"]
    gate = result["gate"]

    print(
        " | ".join(
            [
                f"pass_rate={report.summary.pass_rate:.2%}",
                f"avg_score={report.summary.avg_score:.3f}",
                f"passed={report.summary.passed_tests}/{report.summary.total_tests}",
                f"gate={'PASS' if gate['passed'] else 'FAIL'}",
            ]
        )
    )
    print(f"json_report={result['json_path']}")
    print(f"html_report={result['html_path']}")

    if not gate["passed"]:
        print("gate_reasons=" + "; ".join(gate["reasons"]))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
