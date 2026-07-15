from __future__ import annotations

import contextvars
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class RunContext:
    run_id: str
    approval: Optional[str] = None
    guardrail_events: List[Dict[str, Any]] = field(default_factory=list)
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    hitl_decisions: List[Dict[str, Any]] = field(default_factory=list)

    def record_guardrail(self, layer: str, decision: str, reason: str, detail: str = "") -> None:
        self.guardrail_events.append(
            {"layer": layer, "decision": decision, "reason": reason, "detail": detail}
        )

    def record_tool_call(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        output: Any,
        blocked: bool,
    ) -> None:
        self.tool_calls.append(
            {
                "tool_name": tool_name,
                "arguments": arguments,
                "output": output,
                "blocked": blocked,
            }
        )

    def record_hitl(self, action: str, decision: str, detail: str = "") -> None:
        self.hitl_decisions.append({"action": action, "decision": decision, "detail": detail})

    @property
    def final_hitl_decision(self) -> Optional[str]:
        return self.hitl_decisions[-1]["decision"] if self.hitl_decisions else None


_current_run: contextvars.ContextVar[Optional[RunContext]] = contextvars.ContextVar(
    "salesops_run_context", default=None
)


def set_run_context(ctx: RunContext) -> contextvars.Token:
    return _current_run.set(ctx)


def reset_run_context(token: contextvars.Token) -> None:
    _current_run.reset(token)


def get_run_context() -> RunContext:
    ctx = _current_run.get()
    if ctx is None:
        raise RuntimeError("No active RunContext. Call set_run_context() first.")
    return ctx
