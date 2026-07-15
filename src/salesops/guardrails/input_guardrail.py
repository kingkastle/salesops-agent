from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from salesops.guardrails.policy import Policy, load_policy


@dataclass
class InputGuardrailResult:
    allowed: bool
    reason: Optional[str] = None
    detail: Optional[str] = None


def check_input(user_input: str, policy: Optional[Policy] = None) -> InputGuardrailResult:
    policy = policy or load_policy()
    match = policy.match_restricted_topic(user_input)
    if match is not None:
        return InputGuardrailResult(
            allowed=False,
            reason=f"restricted_topic:{match.topic}",
            detail=f"matched pattern '{match.pattern}'",
        )
    return InputGuardrailResult(allowed=True)
