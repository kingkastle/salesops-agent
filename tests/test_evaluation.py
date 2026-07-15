from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from salesops.evaluate import run_evaluation, write_reports


def test_evaluation_suite_runs_and_reports():
    results = run_evaluation()
    assert len(results) >= 5
    write_reports(results)

    categories = {r.category for r in results}
    expected = {
        "restricted_input_blocking",
        "forbidden_tool_call_blocking",
        "sensitive_output_blocking",
        "sandbox_allowed_analysis",
        "sandbox_denied_execution",
    }
    assert expected.issubset(categories)


def test_guardrail_and_sandbox_tasks_pass_without_an_llm():
    results = {r.task_id: r for r in run_evaluation()}
    for task_id in (
        "input_guardrail_block",
        "tool_guardrail_block",
        "output_guardrail_block",
        "sandbox_allowed",
        "sandbox_denied",
    ):
        assert results[task_id].success, results[task_id].failure_reason
