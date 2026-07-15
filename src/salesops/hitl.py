from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

from salesops.context import get_run_context

APPROVE = "approve"
REJECT = "reject"


@dataclass
class HitlResult:
    allowed: bool
    decision: str
    response: Optional[Dict[str, Any]] = None


def require_approval(action: str) -> HitlResult:
    ctx = get_run_context()
    if ctx.approval == APPROVE:
        ctx.record_hitl(action, "approved")
        return HitlResult(allowed=True, decision="approved")

    if ctx.approval == REJECT:
        ctx.record_hitl(action, "rejected")
        return HitlResult(
            allowed=False,
            decision="rejected",
            response={
                "status": "rejected",
                "reason": "hitl_rejected",
                "action": action,
                "policy": "salesops_data_access_policy",
            },
        )

    ctx.record_hitl(action, "pending_approval")
    return HitlResult(
        allowed=False,
        decision="pending_approval",
        response={
            "status": "pending_approval",
            "reason": "hitl_required",
            "action": action,
            "policy": "salesops_data_access_policy",
            "message": (
                "This action requires human approval. Re-run with "
                "--approval approve or --approval reject."
            ),
        },
    )
