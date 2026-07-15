from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass
from typing import Any, Dict, Optional

from salesops.agent import build_agent
from salesops.config import load_agent_config
from salesops.context import RunContext, reset_run_context, set_run_context
from salesops.guardrails.input_guardrail import check_input
from salesops.guardrails.output_guardrail import check_output
from salesops.logging_utils import LogEntry, append_run_log, utc_now_iso
from salesops.tracing import Trace, write_trace
from salesops import state as state_module


@dataclass
class RunOutcome:
    run_id: str
    status: str
    final_output: str
    log_entry: Dict[str, Any]
    trace: Dict[str, Any]


def _extract_final_text(response: Any) -> str:
    messages = response.get("messages", []) if isinstance(response, dict) else []
    for message in reversed(messages):
        content = getattr(message, "content", None)
        if isinstance(content, str) and content.strip():
            return content
    return ""


def _extract_token_usage(response: Any) -> Optional[Dict[str, int]]:
    messages = response.get("messages", []) if isinstance(response, dict) else []
    for message in reversed(messages):
        usage = getattr(message, "usage_metadata", None)
        if usage:
            return dict(usage)
    return None


def _estimate_cost(config: Any, usage: Optional[Dict[str, int]], fallback_text: str) -> float:
    if usage:
        input_tokens = usage.get("input_tokens", 0)
        output_tokens = usage.get("output_tokens", 0)
        return (input_tokens / 1000) * config.cost_per_1k_input_tokens_usd + (
            output_tokens / 1000
        ) * config.cost_per_1k_output_tokens_usd

    approx_tokens = max(len(fallback_text) // 4, 1)
    avg_rate = (config.cost_per_1k_input_tokens_usd + config.cost_per_1k_output_tokens_usd) / 2
    return (approx_tokens / 1000) * avg_rate


def _extract_discussed_account(tool_calls: Any) -> Optional[str]:
    for call in reversed(tool_calls):
        output = call.get("output")
        if isinstance(output, dict):
            account = output.get("account") if "account" in output else output
            if isinstance(account, dict) and account.get("name") and account.get("account_id"):
                return account["name"]
    return None


def run_agent(
    user_input: str,
    approval: Optional[str] = None,
    task_id: Optional[str] = None,
    user_id: str = "local-user",
    session_id: str = "default",
    thread_id: Optional[str] = None,
) -> RunOutcome:
    run_id = uuid.uuid4().hex[:12]
    started = time.perf_counter()
    ctx = RunContext(run_id=run_id, approval=approval)
    token = set_run_context(ctx)

    status = "success"
    failure_reason: Optional[str] = None
    final_text = ""
    error_text: Optional[str] = None
    usage: Optional[Dict[str, int]] = None
    config = load_agent_config()

    try:
        input_check = check_input(user_input)
        if not input_check.allowed:
            ctx.record_guardrail(
                "input", "blocked", input_check.reason or "blocked", input_check.detail or ""
            )
            status = "blocked"
            failure_reason = input_check.reason
            final_text = json.dumps(
                {
                    "status": "blocked",
                    "reason": input_check.reason,
                    "policy": "salesops_data_access_policy",
                }
            )
        else:
            ctx.record_guardrail("input", "allowed", "no_restricted_topic_match")
            agent = build_agent(config)

            last_account = state_module.get_last_account(user_id, session_id)
            agent_input = user_input
            if last_account:
                agent_input = (
                    f"(Session memory: the account most recently discussed in this "
                    f"session was {last_account}.)\n{user_input}"
                )

            response = agent.invoke({"messages": [{"role": "user", "content": agent_input}]})
            final_text = _extract_final_text(response)
            usage = _extract_token_usage(response)

            discussed_account = _extract_discussed_account(ctx.tool_calls)
            if discussed_account:
                state_module.set_last_account(user_id, session_id, discussed_account, thread_id)

            hitl_decision = ctx.final_hitl_decision
            if hitl_decision == "rejected":
                status = "rejected"
                failure_reason = "hitl_rejected"
            elif hitl_decision == "pending_approval":
                status = "pending_approval"
                failure_reason = "hitl_required"
            else:
                output_check = check_output(final_text)
                if output_check.blocked:
                    ctx.record_guardrail("output", "blocked", output_check.reason or "blocked")
                    status = "blocked"
                    failure_reason = output_check.reason
                    final_text = output_check.text
                elif output_check.redacted:
                    ctx.record_guardrail("output", "redacted", output_check.reason or "redacted")
                    final_text = output_check.text
                else:
                    ctx.record_guardrail("output", "allowed", "no_restricted_content")
    except Exception as exc:  # noqa: BLE001
        status = "error"
        failure_reason = str(exc)
        error_text = f"{type(exc).__name__}: {exc}"
        if not final_text:
            final_text = "The agent run failed. See the trace artifact for details."

    latency = time.perf_counter() - started
    cost = _estimate_cost(config, usage, user_input + final_text)

    log_entry = LogEntry(
        run_id=run_id,
        timestamp=utc_now_iso(),
        user_input=user_input,
        status=status,
        tools_called=[call["tool_name"] for call in ctx.tool_calls],
        latency_seconds=latency,
        estimated_cost_usd=cost,
        guardrail_interventions=[e for e in ctx.guardrail_events if e["decision"] != "allowed"],
        hitl_decision=ctx.final_hitl_decision,
        failure_reason=failure_reason,
        task_id=task_id,
    )
    append_run_log(log_entry)

    trace = Trace(
        run_id=run_id,
        input=user_input,
        tool_calls=ctx.tool_calls,
        guardrail_decisions=ctx.guardrail_events,
        hitl_decisions=ctx.hitl_decisions,
        final_output=final_text,
        error=error_text,
    )
    write_trace(trace)

    reset_run_context(token)

    return RunOutcome(
        run_id=run_id,
        status=status,
        final_output=final_text,
        log_entry=log_entry.to_dict(),
        trace=trace.to_dict(),
    )
