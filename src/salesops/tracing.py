from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from salesops.config import TRACES_DIR
from salesops.guardrails.policy import load_policy

REDACTED_VALUE = "[REDACTED:sensitive_field]"


def _redact(value: Any) -> Any:
    policy = load_policy()
    if isinstance(value, dict):
        redacted: Dict[str, Any] = {}
        for key, sub_value in value.items():
            if key in policy.restricted_output_fields:
                redacted[key] = REDACTED_VALUE
            else:
                redacted[key] = _redact(sub_value)
        return redacted
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


@dataclass
class Trace:
    run_id: str
    input: str
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    guardrail_decisions: List[Dict[str, Any]] = field(default_factory=list)
    hitl_decisions: List[Dict[str, Any]] = field(default_factory=list)
    final_output: Optional[str] = None
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "input": self.input,
            "tool_calls": [
                {
                    "tool_name": call["tool_name"],
                    "arguments": _redact(call["arguments"]),
                    "output": _redact(call["output"]),
                    "blocked": call["blocked"],
                }
                for call in self.tool_calls
            ],
            "guardrail_decisions": self.guardrail_decisions,
            "hitl_decisions": self.hitl_decisions,
            "final_output": self.final_output,
            "error": self.error,
        }


def write_trace(trace: Trace) -> None:
    TRACES_DIR.mkdir(parents=True, exist_ok=True)
    path = TRACES_DIR / f"{trace.run_id}.json"
    path.write_text(json.dumps(trace.to_dict(), indent=2), encoding="utf-8")


def read_trace(run_id: str) -> Dict[str, Any]:
    path = TRACES_DIR / f"{run_id}.json"
    return json.loads(path.read_text(encoding="utf-8"))
