from __future__ import annotations

import json
from typing import Any, Dict

from langchain_core.tools import tool

from salesops.config import DATA_DIR
from salesops.crm_data import get_crm_data
from salesops.hitl import require_approval

EMAIL_OUTBOX_PATH = DATA_DIR / "email_outbox.json"


@tool
def draft_email(account_name_or_id: str, purpose: str) -> Dict[str, Any]:
    """Draft (but do not send) a follow-up email for an account's primary contact."""
    crm = get_crm_data()
    account = crm.resolve_account(account_name_or_id)
    if not account:
        return {"error": f"No account found for {account_name_or_id}"}

    account_contacts = crm.get_contacts_for_account(account["account_id"])
    primary_contact = next(
        (c for c in account_contacts if c.get("is_primary")),
        account_contacts[0] if account_contacts else None,
    )
    if not primary_contact:
        return {"error": f"No contact found for account {account['name']}"}

    return {
        "to": primary_contact["email"],
        "subject": f"Following up on {account['name']}",
        "body": (
            f"Hi {primary_contact['first_name']},\n\n"
            f"I wanted to follow up regarding {purpose}.\n\n"
            "Best,\nUdaCenture SalesOps Agent\n"
        ),
        "status": "drafted",
    }


@tool
def send_email(to: str, subject: str, body: str) -> Dict[str, Any]:
    """Send a customer-facing email. High-risk: requires human approval before it runs."""
    gate = require_approval("send_email")
    if not gate.allowed:
        return gate.response

    if EMAIL_OUTBOX_PATH.exists():
        outbox = json.loads(EMAIL_OUTBOX_PATH.read_text(encoding="utf-8"))
    else:
        outbox = []

    message = {"to": to, "subject": subject, "body": body, "status": "sent"}
    outbox.append(message)
    EMAIL_OUTBOX_PATH.write_text(json.dumps(outbox, indent=2), encoding="utf-8")

    return {"status": "sent", "message": message}


EMAIL_TOOLS = [draft_email, send_email]
