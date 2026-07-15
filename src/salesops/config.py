from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List

import yaml

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

PACKAGE_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_ROOT.parent.parent

DATA_DIR = PROJECT_ROOT / "data"
LOGS_DIR = PROJECT_ROOT / "logs"
TRACES_DIR = PROJECT_ROOT / "traces"
REPORTS_DIR = PROJECT_ROOT / "reports"
CONFIG_DIR = PROJECT_ROOT / "config"

RUN_LOG_PATH = LOGS_DIR / "runs.jsonl"


def _ensure_runtime_dirs() -> None:
    for d in (LOGS_DIR, TRACES_DIR, REPORTS_DIR):
        d.mkdir(parents=True, exist_ok=True)


@dataclass
class AgentConfig:
    model: str
    temperature: float
    prompt_version: str
    prompt_path: Path
    max_tool_calls: int
    sandbox_timeout_seconds: int
    cost_per_1k_input_tokens_usd: float
    cost_per_1k_output_tokens_usd: float

    @property
    def system_prompt(self) -> str:
        return self.prompt_path.read_text(encoding="utf-8")


def load_agent_config(path: Path | None = None) -> AgentConfig:
    path = path or (CONFIG_DIR / "agent_config.yaml")
    raw: Dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    prompt_path = (CONFIG_DIR.parent / "src" / "salesops" / raw["prompt_path"])
    return AgentConfig(
        model=raw["model"],
        temperature=float(raw["temperature"]),
        prompt_version=raw["prompt_version"],
        prompt_path=prompt_path,
        max_tool_calls=int(raw["max_tool_calls"]),
        sandbox_timeout_seconds=int(raw["sandbox_timeout_seconds"]),
        cost_per_1k_input_tokens_usd=float(raw["cost_per_1k_input_tokens_usd"]),
        cost_per_1k_output_tokens_usd=float(raw["cost_per_1k_output_tokens_usd"]),
    )


def load_env() -> None:
    if load_dotenv is not None:
        load_dotenv(PROJECT_ROOT / ".env", override=True)


def get_openai_settings() -> Dict[str, str]:
    load_env()
    settings = {"api_key": os.environ.get("OPENAI_API_KEY", "")}
    base_url = os.environ.get("OPENAI_BASE_URL", "").strip()
    if base_url:
        settings["base_url"] = base_url
    return settings


_ensure_runtime_dirs()
