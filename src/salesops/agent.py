from __future__ import annotations

from typing import Any, Optional

from salesops.config import AgentConfig, get_openai_settings, load_agent_config
from salesops.tools.registry import build_guarded_tools

_cached_agent: Optional[Any] = None
_cached_config: Optional[AgentConfig] = None


def _build_chat_model(config: AgentConfig):
    from langchain_openai import ChatOpenAI

    settings = get_openai_settings()
    model_name = config.model.split(":", 1)[-1] if ":" in config.model else config.model

    kwargs = {"model": model_name, "temperature": config.temperature}
    if settings.get("api_key"):
        kwargs["api_key"] = settings["api_key"]
    if settings.get("base_url"):
        kwargs["base_url"] = settings["base_url"]
    return ChatOpenAI(**kwargs)


def build_agent(config: Optional[AgentConfig] = None, force_rebuild: bool = False) -> Any:
    global _cached_agent, _cached_config

    config = config or load_agent_config()
    if _cached_agent is not None and not force_rebuild and _cached_config is config:
        return _cached_agent

    from langchain.agents import create_agent

    model = _build_chat_model(config)
    tools = build_guarded_tools()
    agent = create_agent(model=model, tools=tools, system_prompt=config.system_prompt)

    _cached_agent = agent
    _cached_config = config
    return agent
