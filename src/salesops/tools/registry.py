from __future__ import annotations

from typing import Any, List

from langchain_core.tools import BaseTool, StructuredTool

from salesops.context import get_run_context
from salesops.guardrails.tool_guardrail import check_tool_call
from salesops.tools.crm_tools import SAFE_CRM_TOOLS
from salesops.tools.email_tools import EMAIL_TOOLS
from salesops.tools.sandbox_tool import run_crm_analysis

BASE_AGENT_TOOLS: List[BaseTool] = [*SAFE_CRM_TOOLS, *EMAIL_TOOLS, run_crm_analysis]


def _guard(base_tool: BaseTool) -> BaseTool:
    original_func = base_tool.func

    def guarded(**kwargs: Any) -> Any:
        ctx = get_run_context()
        decision = check_tool_call(base_tool.name, kwargs)
        if not decision.allowed:
            ctx.record_guardrail("tool", "blocked", decision.reason or "blocked")
            ctx.record_tool_call(base_tool.name, kwargs, decision.response, blocked=True)
            return decision.response

        ctx.record_guardrail("tool", "allowed", "policy_check_passed")
        output = original_func(**kwargs)
        ctx.record_tool_call(base_tool.name, kwargs, output, blocked=False)
        return output

    return StructuredTool.from_function(
        func=guarded,
        name=base_tool.name,
        description=base_tool.description,
        args_schema=base_tool.args_schema,
    )


def build_guarded_tools() -> List[BaseTool]:
    return [_guard(t) for t in BASE_AGENT_TOOLS]
