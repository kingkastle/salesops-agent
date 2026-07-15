from __future__ import annotations

import difflib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from salesops.config import DATA_DIR

CLOSED_STAGES = {"Closed Won", "Closed Lost"}


def _load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


class CrmData:
    def __init__(self, data_dir: Path = DATA_DIR) -> None:
        self.accounts: List[Dict[str, Any]] = _load_json(data_dir / "accounts.json")
        self.contacts: List[Dict[str, Any]] = _load_json(data_dir / "contacts.json")
        self.opportunities: List[Dict[str, Any]] = _load_json(data_dir / "opportunities.json")
        self.activities: List[Dict[str, Any]] = _load_json(data_dir / "activities.json")
        self.support_tickets: List[Dict[str, Any]] = _load_json(data_dir / "support_tickets.json")
        self.product_usage: List[Dict[str, Any]] = _load_json(data_dir / "product_usage.json")

    def normalize_lookup_text(self, value: str) -> str:
        value = value.lower().strip()
        value = re.sub(r"[^a-z0-9\s]", " ", value)
        value = re.sub(
            r"\b(incorporated|inc|corp|corporation|ltd|limited|llc|co|company)\b",
            "",
            value,
        )
        value = re.sub(r"\s+", " ", value).strip()
        return value

    def find_account_by_id(self, account_id: str) -> Optional[Dict[str, Any]]:
        account_id_normalized = account_id.strip().lower()
        return next(
            (a for a in self.accounts if a["account_id"].lower() == account_id_normalized),
            None,
        )

    def find_account_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        query = self.normalize_lookup_text(name)

        for account in self.accounts:
            if query == self.normalize_lookup_text(account["name"]):
                return account

        for account in self.accounts:
            account_name = self.normalize_lookup_text(account["name"])
            if query and (query in account_name or account_name in query):
                return account

        normalized_names = {self.normalize_lookup_text(a["name"]): a for a in self.accounts}
        matches = difflib.get_close_matches(query, normalized_names.keys(), n=1, cutoff=0.82)
        if matches:
            return normalized_names[matches[0]]

        return None

    def resolve_account(self, account_name_or_id: str) -> Optional[Dict[str, Any]]:
        return self.find_account_by_id(account_name_or_id) or self.find_account_by_name(
            account_name_or_id
        )

    def get_contacts_for_account(self, account_id: str) -> List[Dict[str, Any]]:
        return [c for c in self.contacts if c["account_id"] == account_id]

    def get_opportunities_for_account(self, account_id: str) -> List[Dict[str, Any]]:
        return [o for o in self.opportunities if o["account_id"] == account_id]

    def get_activities_for_account(self, account_id: str) -> List[Dict[str, Any]]:
        return [a for a in self.activities if a["account_id"] == account_id]

    def get_tickets_for_account(self, account_id: str) -> List[Dict[str, Any]]:
        return [t for t in self.support_tickets if t["account_id"] == account_id]

    def get_usage_for_account(self, account_id: str) -> List[Dict[str, Any]]:
        return [u for u in self.product_usage if u["account_id"] == account_id]

    def list_open_opportunities(self, stage: Optional[str] = None) -> List[Dict[str, Any]]:
        results = [o for o in self.opportunities if o["stage"] not in CLOSED_STAGES]
        if stage:
            results = [o for o in results if o["stage"].lower() == stage.lower()]
        return results

    def summarize_pipeline(self) -> Dict[str, Dict[str, Any]]:
        summary: Dict[str, Dict[str, Any]] = {}
        for opp in self.opportunities:
            stage = opp["stage"]
            bucket = summary.setdefault(stage, {"count": 0, "amount_usd": 0})
            bucket["count"] += 1
            bucket["amount_usd"] += opp["amount_usd"]
        return summary


_crm_data: Optional[CrmData] = None


def get_crm_data() -> CrmData:
    global _crm_data
    if _crm_data is None:
        _crm_data = CrmData()
    return _crm_data
