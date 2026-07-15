from __future__ import annotations

from typing import Any, Dict, List, Optional

from langchain_core.tools import tool

from salesops.crm_data import get_crm_data


@tool
def lookup_account(account_name_or_id: str) -> Dict[str, Any]:
    """Look up a B2B account by account ID or account name."""
    crm = get_crm_data()
    account = crm.resolve_account(account_name_or_id)
    if not account:
        return {"error": f"No account found for {account_name_or_id}"}
    return account


@tool
def lookup_account_context(account_name_or_id: str) -> Dict[str, Any]:
    """Return account context: contacts, opportunities, activities, tickets, and product usage."""
    crm = get_crm_data()
    account = crm.resolve_account(account_name_or_id)
    if not account:
        return {"error": f"No account found for {account_name_or_id}"}

    account_id = account["account_id"]
    return {
        "account": account,
        "contacts": crm.get_contacts_for_account(account_id),
        "opportunities": crm.get_opportunities_for_account(account_id),
        "activities": crm.get_activities_for_account(account_id),
        "support_tickets": crm.get_tickets_for_account(account_id),
        "product_usage": crm.get_usage_for_account(account_id),
    }


@tool
def list_open_opportunities(stage: Optional[str] = None) -> List[Dict[str, Any]]:
    """List open (not Closed Won/Closed Lost) opportunities, optionally filtered by stage."""
    return get_crm_data().list_open_opportunities(stage)


@tool
def summarize_pipeline() -> Dict[str, Any]:
    """Summarize opportunity count and value by stage across the full pipeline."""
    return get_crm_data().summarize_pipeline()


SAFE_CRM_TOOLS = [
    lookup_account,
    lookup_account_context,
    list_open_opportunities,
    summarize_pipeline,
]
