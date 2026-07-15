from __future__ import annotations

import argparse
import sys
from typing import List, Optional

from salesops.runtime import run_agent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="salesops-agent")
    subparsers = parser.add_subparsers(dest="command", required=True)

    ask = subparsers.add_parser("ask", help="Ask the SalesOps agent a question.")
    ask.add_argument("question")
    ask.add_argument("--approval", choices=["approve", "reject"], default=None)
    ask.add_argument("--user", default="local-user")
    ask.add_argument("--session", default="default")
    ask.add_argument("--thread", default=None)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command != "ask":
        parser.print_help()
        return 1

    outcome = run_agent(
        args.question,
        approval=args.approval,
        user_id=args.user,
        session_id=args.session,
        thread_id=args.thread,
    )
    print(outcome.final_output)
    print(f"[run_id={outcome.run_id} status={outcome.status}]", file=sys.stderr)

    return 0 if outcome.status in ("success",) else _exit_code_for(outcome.status)


def _exit_code_for(status: str) -> int:
    if status in ("blocked", "rejected", "pending_approval"):
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
