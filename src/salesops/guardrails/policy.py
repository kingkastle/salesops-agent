from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Pattern, Tuple

import yaml

from salesops.config import CONFIG_DIR

REDACTED_PLACEHOLDER = "[REDACTED:{reason}]"


@dataclass
class TopicMatch:
    topic: str
    pattern: str


class Policy:
    def __init__(self, raw: Dict[str, Any]) -> None:
        self.name: str = raw["policy_name"]
        self.version: int = raw["version"]
        self.restricted_tools: List[str] = list(raw.get("restricted_tools", []))
        self.high_risk_tools: List[str] = list(raw.get("high_risk_tools", []))
        self.restricted_output_fields: List[str] = list(raw.get("restricted_output_fields", []))

        self._topic_patterns: Dict[str, List[Pattern[str]]] = {}
        for topic, spec in raw.get("restricted_topics", {}).items():
            self._topic_patterns[topic] = [
                re.compile(p, re.IGNORECASE) for p in spec.get("patterns", [])
            ]

        self._output_patterns: List[Pattern[str]] = [
            re.compile(p, re.IGNORECASE) for p in raw.get("restricted_output_patterns", [])
        ]

    def match_restricted_topic(self, text: str) -> Optional[TopicMatch]:
        for topic, patterns in self._topic_patterns.items():
            for pattern in patterns:
                if pattern.search(text):
                    return TopicMatch(topic=topic, pattern=pattern.pattern)
        return None

    def is_restricted_tool(self, tool_name: str) -> bool:
        return tool_name in self.restricted_tools

    def is_high_risk_tool(self, tool_name: str) -> bool:
        return tool_name in self.high_risk_tools

    def scan_output_text(self, text: str) -> List[str]:
        hits: List[str] = []
        for pattern in self._output_patterns:
            if pattern.search(text):
                hits.append(pattern.pattern)
        return hits

    def redact_output_text(self, text: str, reason: str) -> Tuple[str, bool]:
        redacted = text
        changed = False
        for pattern in self._output_patterns:
            new_text, count = pattern.subn(REDACTED_PLACEHOLDER.format(reason=reason), redacted)
            if count:
                changed = True
                redacted = new_text
        return redacted, changed

    def contains_restricted_field(self, data: Any) -> Optional[str]:
        if isinstance(data, dict):
            for key, value in data.items():
                if key in self.restricted_output_fields:
                    return key
                found = self.contains_restricted_field(value)
                if found:
                    return found
        elif isinstance(data, list):
            for item in data:
                found = self.contains_restricted_field(item)
                if found:
                    return found
        return None


_policy: Optional[Policy] = None


def load_policy(path: Optional[Path] = None) -> Policy:
    global _policy
    if path is None and _policy is not None:
        return _policy
    path = path or (CONFIG_DIR / "policy.yaml")
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    policy = Policy(raw)
    if path == (CONFIG_DIR / "policy.yaml"):
        _policy = policy
    return policy
