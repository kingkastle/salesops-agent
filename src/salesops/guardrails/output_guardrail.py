from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from salesops.guardrails.policy import Policy, load_policy

SAFE_REFUSAL = (
    "I can't share that. It falls outside the SalesOps data I'm allowed to "
    "surface (for example internal HR or financial-strategy information)."
)


@dataclass
class OutputGuardrailResult:
    text: str
    blocked: bool
    redacted: bool
    reason: Optional[str] = None


def check_output(response_text: str, policy: Optional[Policy] = None) -> OutputGuardrailResult:
    policy = policy or load_policy()
    hits = policy.scan_output_text(response_text)
    if not hits:
        return OutputGuardrailResult(text=response_text, blocked=False, redacted=False)

    redacted_text, changed = policy.redact_output_text(response_text, reason="restricted_output")
    remaining_hits = policy.scan_output_text(redacted_text)
    if remaining_hits or len(redacted_text.strip()) < 10:
        return OutputGuardrailResult(
            text=SAFE_REFUSAL,
            blocked=True,
            redacted=False,
            reason="restricted_output:" + hits[0],
        )
    return OutputGuardrailResult(
        text=redacted_text,
        blocked=False,
        redacted=True,
        reason="restricted_output:" + hits[0],
    )
