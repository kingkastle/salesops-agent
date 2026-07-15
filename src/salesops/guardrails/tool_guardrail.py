from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

from salesops.guardrails.policy import Policy, load_policy


@dataclass
class ToolGuardrailResult:
    allowed: bool
    reason: Optional[str] = None
    response: Optional[Dict[str, Any]] = None


def _blocked(reason: str, detail: str) -> ToolGuardrailResult:
    return ToolGuardrailResult(
        allowed=False,
        reason=reason,
        response={
            "status": "blocked",
            "reason": reason,
            "policy": "salesops_data_access_policy",
            "detail": detail,
        },
    )


def check_tool_call(
    tool_name: str,
    arguments: Dict[str, Any],
    policy: Optional[Policy] = None,
) -> ToolGuardrailResult:
    policy = policy or load_policy()

    if policy.is_restricted_tool(tool_name):
        return _blocked(
            "restricted_internal_tool",
            f"{tool_name} is not permitted for SalesOps requests.",
        )

    for value in arguments.values():
        if not isinstance(value, str):
            continue
        match = policy.match_restricted_topic(value)
        if match is not None:
            return _blocked(
                f"restricted_tool_argument:{match.topic}",
                f"argument to {tool_name} matched pattern '{match.pattern}'",
            )

    return ToolGuardrailResult(allowed=True)
