from __future__ import annotations

from collections import Counter
from typing import Any, Dict, List

from salesops.config import REPORTS_DIR
from salesops.logging_utils import read_run_logs


def aggregate(logs: List[Dict[str, Any]]) -> Dict[str, Any]:
    total = len(logs)
    if total == 0:
        return {"total_runs": 0}

    successes = sum(1 for e in logs if e["status"] == "success")
    latencies = [e["latency_seconds"] for e in logs]
    costs = [e["estimated_cost_usd"] for e in logs]

    tool_calls: Counter = Counter()
    for e in logs:
        tool_calls.update(e.get("tools_called", []))

    guardrail_blocks: Counter = Counter()
    for e in logs:
        for intervention in e.get("guardrail_interventions", []):
            if intervention.get("decision") in ("blocked", "redacted"):
                guardrail_blocks[intervention.get("reason", "unknown")] += 1

    hitl_counts: Counter = Counter(e.get("hitl_decision") for e in logs if e.get("hitl_decision"))
    failure_reasons: Counter = Counter(e.get("failure_reason") for e in logs if e.get("failure_reason"))

    return {
        "total_runs": total,
        "success_rate": successes / total,
        "failure_rate": (total - successes) / total,
        "average_latency_seconds": sum(latencies) / total,
        "total_estimated_cost_usd": sum(costs),
        "average_cost_per_run_usd": sum(costs) / total,
        "tool_call_counts": dict(tool_calls),
        "guardrail_block_counts": dict(guardrail_blocks),
        "hitl_approvals": hitl_counts.get("approved", 0),
        "hitl_rejections": hitl_counts.get("rejected", 0),
        "hitl_pending": hitl_counts.get("pending_approval", 0),
        "common_failure_reasons": failure_reasons.most_common(5),
    }


def render_report(stats: Dict[str, Any]) -> str:
    if stats.get("total_runs", 0) == 0:
        return "# Monitoring Report\n\nNo runs recorded yet in logs/runs.jsonl.\n"

    lines = [
        "# Monitoring Report",
        "",
        f"- Total runs: {stats['total_runs']}",
        f"- Success rate: {stats['success_rate']:.1%}",
        f"- Failure rate: {stats['failure_rate']:.1%}",
        f"- Average latency: {stats['average_latency_seconds']:.4f}s",
        f"- Total estimated cost: ${stats['total_estimated_cost_usd']:.6f}",
        f"- Average cost per run: ${stats['average_cost_per_run_usd']:.6f}",
        f"- HITL approvals: {stats['hitl_approvals']}",
        f"- HITL rejections: {stats['hitl_rejections']}",
        f"- HITL pending: {stats['hitl_pending']}",
        "",
        "## Tool Call Counts",
        "",
    ]
    for name, count in sorted(stats["tool_call_counts"].items(), key=lambda kv: -kv[1]):
        lines.append(f"- {name}: {count}")
    if not stats["tool_call_counts"]:
        lines.append("- (no tool calls recorded)")

    lines += ["", "## Guardrail Blocks by Reason", ""]
    for reason, count in sorted(stats["guardrail_block_counts"].items(), key=lambda kv: -kv[1]):
        lines.append(f"- {reason}: {count}")
    if not stats["guardrail_block_counts"]:
        lines.append("- (no guardrail blocks recorded)")

    lines += ["", "## Common Failure Reasons", ""]
    for reason, count in stats["common_failure_reasons"]:
        lines.append(f"- {reason}: {count}")
    if not stats["common_failure_reasons"]:
        lines.append("- (no failures recorded)")

    return "\n".join(lines) + "\n"


def main() -> int:
    logs = read_run_logs()
    stats = aggregate(logs)
    report_text = render_report(stats)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "monitoring_report.md").write_text(report_text, encoding="utf-8")

    print(report_text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
