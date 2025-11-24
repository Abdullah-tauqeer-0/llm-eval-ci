from __future__ import annotations

import json
from html import escape
from pathlib import Path
from typing import Any

from .models import CaseResult, RunReport


def load_baseline(path: str | Path | None) -> tuple[dict[str, dict[str, Any]] | None, dict[str, Any] | None]:
    if path is None:
        return None, None

    baseline_path = Path(path)
    if not baseline_path.exists():
        return None, None

    payload = json.loads(baseline_path.read_text(encoding="utf-8-sig"))
    if not isinstance(payload, dict):
        return None, None

    case_map: dict[str, dict[str, Any]] = {}
    for item in payload.get("cases", []):
        if isinstance(item, dict) and "case_id" in item:
            case_map[str(item["case_id"])] = item
    summary = payload.get("summary")
    if not isinstance(summary, dict):
        summary = None

    return case_map or None, summary


def write_json_report(report: RunReport, output_dir: str | Path) -> Path:
    path = Path(output_dir)
    path.mkdir(parents=True, exist_ok=True)
    output = path / "run_report.json"
    output.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    return output


def write_html_report(report: RunReport, output_dir: str | Path) -> Path:
    path = Path(output_dir)
    path.mkdir(parents=True, exist_ok=True)
    output = path / "report.html"
    output.write_text(_build_html(report), encoding="utf-8")
    return output


def _build_html(report: RunReport) -> str:
    summary = report.summary
    metrics = summary.metrics
    diff = report.diff

    top_category_rows = "".join(
        f"<tr><td>{escape(row['category'])}</td><td>{row['count']}</td></tr>"
        for row in metrics.get("top_failure_categories", [])
    )
    cluster_rows = "".join(
        (
            "<tr>"
            f"<td>{escape(row['label'])}</td>"
            f"<td>{row['count']}</td>"
            f"<td>{escape(', '.join(row['cases']))}</td>"
            "</tr>"
        )
        for row in metrics.get("failure_clusters", [])
    )
    case_rows = "".join(_render_case_row(case) for case in report.cases)

    drift_line = "No baseline diff available"
    if diff.get("has_baseline"):
        drift_line = (
            f"pass_rate_delta={_fmt_delta(diff.get('pass_rate_delta'))} | "
            f"avg_score_delta={_fmt_delta(diff.get('avg_score_delta'))} | "
            f"regressions={int(diff.get('regressions', 0))}"
        )

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>LLM Eval Report</title>
  <style>
    :root {{
      --bg: #f7f9fc;
      --panel: #ffffff;
      --line: #d7dfeb;
      --txt: #1a2232;
      --muted: #5a6880;
      --ok: #1d7a41;
      --bad: #c1312a;
      --brand: #005fb8;
    }}
    body {{ margin: 0; background: var(--bg); color: var(--txt); font-family: "Segoe UI", Tahoma, sans-serif; }}
    .wrap {{ max-width: 1240px; margin: 24px auto; padding: 0 16px; }}
    .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin: 12px 0 20px; }}
    .card {{ background: var(--panel); border: 1px solid var(--line); border-radius: 12px; padding: 12px; }}
    .label {{ color: var(--muted); font-size: 12px; }}
    .val {{ font-size: 22px; font-weight: 700; }}
    .muted {{ color: var(--muted); font-size: 13px; }}
    table {{ width: 100%; border-collapse: collapse; border: 1px solid var(--line); background: var(--panel); margin: 8px 0 20px; }}
    th, td {{ border-bottom: 1px solid var(--line); padding: 10px; text-align: left; vertical-align: top; font-size: 13px; }}
    th {{ background: #edf2fa; }}
    .pass {{ color: var(--ok); font-weight: 700; }}
    .fail {{ color: var(--bad); font-weight: 700; }}
    .mono {{ font-family: Consolas, monospace; white-space: pre-wrap; font-size: 12px; }}
    details summary {{ cursor: pointer; color: var(--brand); }}
  </style>
</head>
<body>
  <div class="wrap">
    <h1>LLM Evaluation Report</h1>
    <div class="muted">suite={escape(summary.suite_path)} | commit={escape(summary.commit)} | timestamp={escape(summary.timestamp)}</div>
    <div class="cards">
      <div class="card"><div class="label">Pass Rate</div><div class="val">{summary.pass_rate:.2%}</div></div>
      <div class="card"><div class="label">Average Score</div><div class="val">{summary.avg_score:.3f}</div></div>
      <div class="card"><div class="label">Passed</div><div class="val">{summary.passed_tests}/{summary.total_tests}</div></div>
      <div class="card"><div class="label">Drift</div><div>{escape(drift_line)}</div></div>
    </div>

    <h2>Top Failure Categories</h2>
    <table>
      <thead><tr><th>Category</th><th>Count</th></tr></thead>
      <tbody>{top_category_rows or '<tr><td colspan="2">No failures</td></tr>'}</tbody>
    </table>

    <h2>Auto-Clustered Failure Themes</h2>
    <table>
      <thead><tr><th>Cluster</th><th>Count</th><th>Cases</th></tr></thead>
      <tbody>{cluster_rows or '<tr><td colspan="3">No clusters</td></tr>'}</tbody>
    </table>

    <h2>Case Results</h2>
    <table>
      <thead>
        <tr>
          <th>Case ID</th>
          <th>Status</th>
          <th>Score</th>
          <th>Category</th>
          <th>Reason</th>
          <th>Details</th>
        </tr>
      </thead>
      <tbody>{case_rows}</tbody>
    </table>
  </div>
</body>
</html>
"""


def _render_case_row(case: CaseResult) -> str:
    status = "PASS" if case.final_passed else "FAIL"
    status_class = "pass" if case.final_passed else "fail"
    judges_text = "\n".join(
        (
            f"{jr.name}: score={jr.score:.3f}, passed={jr.passed}, "
            f"category={jr.category}, reason={jr.reason}"
        )
        for jr in case.judge_results
    )

    return (
        "<tr>"
        f"<td>{escape(case.case_id)}</td>"
        f"<td class=\"{status_class}\">{status}</td>"
        f"<td>{case.final_score:.3f}</td>"
        f"<td>{escape(case.final_category)}</td>"
        f"<td>{escape(case.final_reason)}</td>"
        "<td>"
        "<details><summary>view</summary>"
        f"<div class=\"mono\">prompt:\n{escape(case.prompt)}\n\nresponse:\n{escape(case.response)}\n\njudges:\n{escape(judges_text)}</div>"
        "</details>"
        "</td>"
        "</tr>"
    )


def _fmt_delta(value: Any) -> str:
    if value is None:
        return "n/a"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "n/a"
    sign = "+" if number >= 0 else ""
    return f"{sign}{number:.4f}"
