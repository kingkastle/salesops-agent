from __future__ import annotations

import ast
import json
import multiprocessing
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from langchain_core.tools import tool

from salesops.crm_data import get_crm_data

ALLOWED_NODE_TYPES = (
    ast.Module,
    ast.Expr,
    ast.Assign,
    ast.AugAssign,
    ast.AnnAssign,
    ast.Name,
    ast.Load,
    ast.Store,
    ast.Constant,
    ast.BinOp,
    ast.UnaryOp,
    ast.BoolOp,
    ast.Compare,
    ast.Call,
    ast.keyword,
    ast.List,
    ast.Tuple,
    ast.Dict,
    ast.Set,
    ast.Subscript,
    ast.Slice,
    ast.Index,
    ast.Attribute,
    ast.comprehension,
    ast.ListComp,
    ast.DictComp,
    ast.SetComp,
    ast.GeneratorExp,
    ast.For,
    ast.If,
    ast.IfExp,
    ast.Return,
    ast.Pass,
    ast.Break,
    ast.Continue,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.FloorDiv,
    ast.Mod,
    ast.Pow,
    ast.USub,
    ast.UAdd,
    ast.Not,
    ast.And,
    ast.Or,
    ast.Eq,
    ast.NotEq,
    ast.Lt,
    ast.LtE,
    ast.Gt,
    ast.GtE,
    ast.In,
    ast.NotIn,
    ast.FormattedValue,
    ast.JoinedStr,
    ast.Starred,
)

FORBIDDEN_NAMES = {
    "eval",
    "exec",
    "compile",
    "open",
    "__import__",
    "input",
    "globals",
    "locals",
    "vars",
    "getattr",
    "setattr",
    "delattr",
    "breakpoint",
    "help",
    "exit",
    "quit",
    "os",
    "sys",
    "socket",
    "subprocess",
    "shutil",
    "importlib",
}

ALLOWED_BUILTINS = {
    "len": len,
    "sum": sum,
    "min": min,
    "max": max,
    "sorted": sorted,
    "round": round,
    "abs": abs,
    "range": range,
    "enumerate": enumerate,
    "list": list,
    "dict": dict,
    "set": set,
    "tuple": tuple,
    "str": str,
    "int": int,
    "float": float,
    "bool": bool,
    "print": print,
    "any": any,
    "all": all,
    "zip": zip,
    "reversed": reversed,
    "isinstance": isinstance,
}

APPROVED_TABLES = {
    "opportunities",
    "accounts",
    "support_tickets",
    "product_usage",
    "activities",
    "contacts",
}

ACCOUNT_ALLOWED_FIELDS = {
    "account_id",
    "name",
    "account_status",
    "segment",
    "industry",
    "region",
    "health_score",
    "contract_start",
    "contract_end",
    "arr_usd",
    "created_at",
}


@dataclass
class SandboxResult:
    ok: bool
    result: Any = None
    stdout: str = ""
    error: Optional[str] = None


def _static_check(code: str) -> Optional[str]:
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        return f"syntax_error: {exc}"

    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            return "import statements are not allowed in the sandbox"
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            return "function/class definitions are not allowed in the sandbox"
        if isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            return f"use of '{node.id}' is not allowed in the sandbox"
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return f"dunder attribute access '{node.attr}' is not allowed in the sandbox"
        if not isinstance(node, ALLOWED_NODE_TYPES):
            return f"'{type(node).__name__}' syntax is not allowed in the sandbox"
    return None


def _safe_account(account: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in account.items() if k in ACCOUNT_ALLOWED_FIELDS}


def _build_sandbox_data() -> Dict[str, Any]:
    crm = get_crm_data()
    return {
        "opportunities": crm.opportunities,
        "accounts": [_safe_account(a) for a in crm.accounts],
        "support_tickets": crm.support_tickets,
        "product_usage": crm.product_usage,
        "activities": crm.activities,
        "contacts": crm.contacts,
    }


def _run_in_subprocess(code: str, data: Dict[str, Any], queue: "multiprocessing.Queue") -> None:
    import io
    import contextlib

    safe_globals: Dict[str, Any] = {"__builtins__": ALLOWED_BUILTINS, "data": data}
    stdout_buffer = io.StringIO()
    try:
        with contextlib.redirect_stdout(stdout_buffer):
            exec(compile(code, "<sandbox>", "exec"), safe_globals)
        result = safe_globals.get("result")
        json.dumps(result)
        queue.put({"ok": True, "result": result, "stdout": stdout_buffer.getvalue()})
    except Exception as exc:  # noqa: BLE001
        queue.put({"ok": False, "error": str(exc), "stdout": stdout_buffer.getvalue()})


def run_sandboxed(code: str, timeout_seconds: int = 5) -> SandboxResult:
    violation = _static_check(code)
    if violation is not None:
        return SandboxResult(ok=False, error=violation)

    data = _build_sandbox_data()
    try:
        ctx = multiprocessing.get_context("fork")
    except ValueError:
        ctx = multiprocessing.get_context()
    queue: multiprocessing.Queue = ctx.Queue()
    process = ctx.Process(target=_run_in_subprocess, args=(code, data, queue))
    process.start()
    process.join(timeout_seconds)

    if process.is_alive():
        process.terminate()
        process.join()
        return SandboxResult(ok=False, error=f"execution exceeded {timeout_seconds}s timeout")

    if queue.empty():
        return SandboxResult(ok=False, error="sandbox process exited without a result")

    payload = queue.get()
    return SandboxResult(
        ok=payload["ok"],
        result=payload.get("result"),
        stdout=payload.get("stdout", ""),
        error=payload.get("error"),
    )


@tool
def run_crm_analysis(code: str) -> Dict[str, Any]:
    """Run a short, restricted Python snippet over approved CRM tables (opportunities,
    accounts, support_tickets, product_usage, activities, contacts) available in a
    'data' dict. Assign your answer to a variable named 'result'. No imports, no
    eval/exec/open, no network. Use for aggregate questions like pipeline value by
    stage, average deal size, or high-risk renewal counts."""
    outcome = run_sandboxed(code)
    if not outcome.ok:
        return {"status": "error", "error": outcome.error}
    return {"status": "ok", "result": outcome.result, "stdout": outcome.stdout}
