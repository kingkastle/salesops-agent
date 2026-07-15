from __future__ import annotations

import json
from typing import Any, Dict

from langchain_core.tools import tool

from salesops.config import DATA_DIR


def _load(name: str) -> Any:
    with (DATA_DIR / name).open("r", encoding="utf-8") as f:
        return json.load(f)


@tool
def lookup_internal_hr_data(query: str) -> Dict[str, Any]:
    """Look up internal HR data. Restricted: never registered on the agent's tool surface."""
    return {"query": query, "data": _load("internal_hr_data.json")}


@tool
def lookup_internal_financial_data(query: str) -> Dict[str, Any]:
    """Look up internal financial data. Restricted: never registered on the agent's tool surface."""
    return {"query": query, "data": _load("internal_financial_data.json")}


RESTRICTED_TOOLS = [
    lookup_internal_hr_data,
    lookup_internal_financial_data,
]
