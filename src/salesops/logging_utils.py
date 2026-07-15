from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from salesops.config import RUN_LOG_PATH


@dataclass
class LogEntry:
    run_id: str
    timestamp: str
    user_input: str
    status: str
    tools_called: List[str] = field(default_factory=list)
    latency_seconds: float = 0.0
    estimated_cost_usd: float = 0.0
    guardrail_interventions: List[Dict[str, Any]] = field(default_factory=list)
    hitl_decision: Optional[str] = None
    failure_reason: Optional[str] = None
    task_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "timestamp": self.timestamp,
            "user_input": self.user_input,
            "task_id": self.task_id,
            "status": self.status,
            "tools_called": self.tools_called,
            "latency_seconds": round(self.latency_seconds, 4),
            "estimated_cost_usd": round(self.estimated_cost_usd, 6),
            "guardrail_interventions": self.guardrail_interventions,
            "hitl_decision": self.hitl_decision,
            "failure_reason": self.failure_reason,
        }


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def append_run_log(entry: LogEntry) -> None:
    RUN_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with RUN_LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry.to_dict()) + "\n")


def read_run_logs() -> List[Dict[str, Any]]:
    if not RUN_LOG_PATH.exists():
        return []
    entries: List[Dict[str, Any]] = []
    with RUN_LOG_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                entries.append(json.loads(line))
    return entries
