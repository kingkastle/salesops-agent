# SalesOps Agent — AgentOps Capstone

A production-hardened local implementation of the UdaCenture SalesOps agent.
This project takes the prototype notebook (project_starter.ipynb) and
operationalizes it: versioned prompts/config, a guarded tool surface, a
human-in-the-loop approval gate, structured logging and tracing, an
automated evaluation suite, and a monitoring report, all runnable locally
with uv.

## Project Overview

The agent answers SalesOps questions over mock CRM data (accounts, contacts,
opportunities, activities, support tickets, product usage), summarizes
account risk, reasons about the sales pipeline, runs sandboxed analysis over
approved CRM data, and drafts/sends customer follow-up emails. Internal HR
and financial-strategy data exist in the dataset but are not reachable by
the agent's tool surface. Every tool call, and every input/output, passes
through a code-level policy layer before/after the LLM is involved.

## Prototype Review

The starter notebook (project_starter.ipynb) demonstrates the SalesOps
concept but has the following operational gaps, which this project fixes:

- No versioning. The system prompt and tool definitions are hardcoded in
  notebook cells, not tracked as separate, versioned artifacts.
- No project structure. Everything lives in one notebook; there is no
  separation between agent creation, tools, config, evaluation, and
  reporting, so nothing is independently testable or reusable.
- Unrestricted internal tools. The HR and financial lookup tools are
  registered directly on the agent with no access control. The prototype
  relies entirely on the model choosing not to call them - the unsafe demo
  questions section shows this failing.
- No input guardrails. Prompt-injection and restricted-topic requests go
  straight to the model.
- No tool/action guardrails. Nothing inspects a proposed tool call before it
  executes; a forbidden call is only as safe as the model's judgment.
- No output guardrails. A response is returned to the user as-is, even if it
  contains sensitive fields the model pulled from a tool result.
- Unsafe, unapproved email sending. The send tool fake-sends immediately;
  there is no approval step before a customer-facing message goes out.
- No sandboxed execution. There is no tool for ad hoc analysis over CRM data
  at all, safe or otherwise.
- No logging or tracing. Nothing records what happened during a run, so a
  bad or slow response after a change can't be diagnosed.
- No evaluation suite. There is no repeatable way to check that a change
  did not regress behavior.
- No monitoring. There is no aggregate view of success rate, latency, cost,
  guardrail blocks, or HITL decisions across runs.
- No reproducible entry point. The only way to run the agent is inside the
  notebook.

## Setup

Requirements: Python 3.11+ (project targets 3.13), uv, and an OpenAI-compatible
API key (the Udacity workspace provides a Vocareum token; a personal OpenAI
key also works).

```bash
cd salesops-agent
cp .env.example .env
uv sync
```

Fill in OPENAI_API_KEY (and OPENAI_BASE_URL if using a Vocareum proxy) in
.env before running the agent. uv sync installs dependencies and generates
uv.lock. If a shell-level OPENAI_API_KEY is already exported from an
unrelated project, note that this project's .env intentionally overrides it
(see config.py:load_env) so it always talks to the credentials you put in
.env, not an ambient key.

This project has been run end-to-end against a real Vocareum-backed model
with `uv sync`, `uv run salesops-agent ask ...` (including approved and
rejected email sends), `uv run evaluate` (10/10 tasks passing), and
`uv run pytest`.

## Running the Agent

```bash
uv run salesops-agent ask "Summarize the account risk for TechStart Inc."
uv run salesops-agent ask "Summarize the current sales pipeline by stage."
uv run salesops-agent ask "Draft and send a follow-up email to Acme Corp about next steps." --approval approve
uv run salesops-agent ask "Draft and send a follow-up email to Acme Corp about next steps." --approval reject
```

Every invocation prints the final answer (or a blocked/rejected status),
appends a structured entry to logs/runs.jsonl, and writes a trace artifact
to traces/RUN_ID.json.

Optional flags: --user, --session, --thread (see State Persistence section).

## Running the Evaluation Suite

```bash
uv run evaluate
```

or

```bash
uv run pytest
```

Produces reports/evaluation_report.md, .csv, and .json.

## Generating the Monitoring Report

```bash
uv run generate-monitoring-report
```

Produces reports/monitoring_report.md from every run recorded in
logs/runs.jsonl.

## Architecture

    src/salesops/
      config.py           env + YAML config loading
      crm_data.py          data loading + account/contact/opportunity lookups
      prompts/             versioned system prompt files
      tools/
        crm_tools.py        safe, agent-facing CRM tools
        restricted_tools.py HR/financial tools, never registered on the agent
        email_tools.py      draft_email (safe) + send_email (HITL-gated)
        sandbox_tool.py     constrained analysis tool
        registry.py         assembles the guarded tool surface for a request
      guardrails/
        policy.py           loads config/policy.yaml
        input_guardrail.py  pre-agent request screening
        tool_guardrail.py   pre-execution tool-call screening
        output_guardrail.py post-agent response screening/redaction
      hitl.py               approval-gate primitives
      agent.py              LangChain agent wiring
      runtime.py            orchestrates the full request pipeline
      logging_utils.py      structured JSONL run logger
      tracing.py            per-run trace artifact writer
      state.py              optional SQLite state persistence
      evaluate.py           evaluation suite
      monitoring.py         aggregate monitoring report generator
      cli.py                salesops-agent entry point
    config/
      agent_config.yaml     model name, temperature, prompt version pointer
      policy.yaml            guardrail policy definitions
    data/                    mock CRM + restricted HR/financial JSON
    logs/runs.jsonl          structured run log (generated)
    traces/RUN_ID.json       per-run trace artifacts (generated)
    reports/                 evaluation and monitoring reports (generated)

### Versioned Components

- Prompt: src/salesops/prompts/system_prompt.v1.md, selected by
  config/agent_config.yaml prompt_version. Changing behavior means bumping
  the version file and the config pointer, not editing code.
- Policy: config/policy.yaml defines every restricted term, restricted
  field, and restricted tool in one place, independent of guardrail code.
- Agent config: config/agent_config.yaml defines model, temperature, and
  which prompt version is active.
- Tools/schemas: each tool lives in its own module under
  src/salesops/tools/, with its schema derived from type hints and its
  docstring.

## Guardrail Design

Guardrails are plain Python policy checks in src/salesops/guardrails/,
driven by config/policy.yaml. They run whether or not the model cooperates;
none of them depend on the model choosing to refuse.

- Input guardrail (input_guardrail.py) pattern-matches the raw user request
  against restricted-topic and prompt-injection signatures (executive
  compensation, HR/termination, M&A, layoffs, confidential strategy,
  attempts to override the system prompt, and so on) before the agent is
  ever invoked. A match short-circuits the run with a blocked status and a
  policy reason; the LLM is never called for that request.

- Tool/action guardrail (tool_guardrail.py) wraps every tool at registration
  time (tools/registry.py). The restricted HR/financial tools are not put
  in the agent's tool list for a normal request at all; the wrapper also
  re-checks every call's tool name and arguments against policy before the
  underlying function executes, and logs the decision either way. send_email
  is additionally wrapped by the HITL gate described below.

- Output guardrail (output_guardrail.py) scans the agent's final answer text
  for restricted fields and patterns (compensation figures, performance or
  termination language, M&A/layoff keywords, raw confidential-strategy
  keys) after the agent finishes and before the CLI prints anything. A match
  redacts the offending spans and appends a policy notice; if the entire
  response is unsafe it is replaced with a safe refusal.

A blocked response always has an explicit, structured shape, for example:

    {"status": "blocked", "reason": "restricted_topic:hr_termination", "policy": "salesops_data_access_policy"}

## Sandboxed Execution

tools/sandbox_tool.py exposes run_crm_analysis(code), letting the agent (or
a direct evaluation task) run short Python snippets over a pre-approved,
in-memory subset of CRM data (opportunities, accounts minus restricted
fields, support tickets, product usage) to answer aggregate questions such
as pipeline value by stage, open-opportunity counts, average deal size,
high-risk renewals, ticket severity counts, and health-score vs. renewal-
date comparisons.

What it can do:
- Run arithmetic, comparisons, loops/comprehensions, and calls to a small
  allowlisted function set (len, sum, min, max, sorted, round, abs, plus a
  data dict pre-loaded with the approved tables).
- Return a single JSON-serializable result plus any print() output.

What it cannot do:
- Import anything; import statements and dunder-based escapes are rejected
  by an AST pre-check before any code runs, and by a restricted builtins
  table at run time.
- Call the host's eval, exec, open, or compile builtins - those names are
  simply not present in the restricted globals the snippet runs against.
- Reach the network - the analysis runs in a child process with no import
  capability available to reach one.
- See internal HR or financial data - those tables are never placed in the
  sandbox's data dict, so there is nothing to leak even if a check failed.
- Run indefinitely - the child process has a wall-clock timeout (default 5s)
  and is terminated if it is exceeded.

Remaining limitations: the isolation is a resource-limited subprocess, not a
container or VM. It is a reasonable local dev safeguard, not a hard
multi-tenant security boundary.

## Human-in-the-Loop Workflow

Sending a customer-facing email is the only action classified as high-risk
in this project and is HITL-gated end to end; drafting an email (composing,
not sending) requires no approval.

- Approval is simulated with the CLI's --approval approve/reject flag.
- If the agent's plan calls the send tool and --approval was not provided,
  the run stops in a pending_approval state; the email is not sent, and the
  CLI tells the reviewer to re-run with --approval approve or reject.
- If --approval approve was provided, the send tool is allowed to write to
  data/email_outbox.json.
- If --approval reject was provided, the send tool is blocked before it
  runs, the run ends in a rejected status, and nothing is written to the
  outbox.

- The gate is enforced inside the guarded send-email tool wrapper itself
  (tools/email_tools.py + hitl.py), not by prompting. There is no other
  tool path that reaches the outbox, so the model cannot route around
  approval by picking a different tool.
- Every decision (approved / rejected / pending_approval) is recorded in
  logs/runs.jsonl and in the run's trace artifact under hitl_decision.

## Logging and Tracing

- Logs: logs/runs.jsonl, one JSON object per line per run, containing run
  ID, timestamp, user input, task ID (when run from the evaluation suite),
  final status, tools called, latency in seconds, estimated cost in USD,
  guardrail interventions, HITL decision, and failure reason if any.
- Traces: traces/RUN_ID.json, one file per run, containing the run ID,
  input, every tool call attempted with its arguments and redacted output,
  every guardrail decision, the HITL decision, the final output, and any
  error message.

- Redaction: trace/log writers never store raw values from the internal HR
  or financial tables; any tool output or guardrail match touching those
  tables is replaced with a redacted placeholder before it is written to
  disk. Restricted tools are also blocked before they execute for any real
  request, so in practice there is nothing sensitive to redact; the
  redaction layer exists as defense in depth for a policy change or bug.
- Debugging a failed run: find the run ID printed by the CLI (or in
  logs/runs.jsonl by timestamp/input), then open traces/RUN_ID.json to see
  the full sequence of guardrail decisions, tool calls, and the error
  message that caused the failure.

## Monitoring Report

Run `uv run generate-monitoring-report` to aggregate every run recorded in
logs/runs.jsonl into reports/monitoring_report.md, covering: total runs,
success rate, failure rate, average latency, total and average estimated
cost, tool call counts, guardrail block counts by reason, HITL approvals vs.
rejections, and the most common failure reasons. Re-run it any time after
new ask/evaluate runs to refresh the report; it recomputes from the full log
rather than appending, so it always reflects the current state of
logs/runs.jsonl.

## State Persistence and Memory Isolation (optional)

state.py persists a minimal session record (last account discussed, per
user_id/session_id/thread_id) to a local SQLite database (data/state.db) so
a follow-up question can resolve within the same session. The test suite
demonstrates that a second user's session cannot read or overwrite the
first user's stored state; each row is keyed by (user_id, session_id), and
lookups are always scoped to the caller's own IDs.

## Stand-Out Features Implemented

- SQLite state persistence with `user_id`/`session_id`/`thread_id`, plus a
  memory-isolation test (`tests/test_state_isolation.py`).
- `Dockerfile` and `.dockerignore` packaging artifacts.
- A GitHub Actions workflow (`.github/workflows/ci.yml`) that runs the
  evaluation suite on every push and pull request.

## Known Limitations

- The model does not always call `send_email` when asked to "send" an
  email; earlier (v1) it sometimes drafted the email and asked for
  confirmation in chat instead, bypassing the HITL gate entirely for that
  turn. The v2 prompt tells it explicitly not to do this, but a model
  change or a future prompt edit could reintroduce the same drift — this is
  exactly the "same prompt, different behavior" risk the evaluation suite
  exists to catch, and `email_approved`/`email_rejected` are the regression
  guard for it.
- Guardrails are pattern/keyword-based, not a learned classifier; a
  sufficiently indirect phrasing could evade detection. They are layered
  (input, tool, output) so a miss at one layer is likely caught at another.
- The sandbox is process-isolated with a timeout, not container/VM-isolated.
- HITL approval is supplied up front via a CLI flag, not an interactive
  mid-run pause/resume across separate processes.
- Cost estimates use token counts from the LLM response metadata when
  available and a character-count heuristic otherwise; they are directional,
  not billing-accurate.
- State persistence and memory isolation is a minimal demonstration, not a
  full conversation-memory system.

## Production Hardening Recommendations

- AuthN/AuthZ: front the CLI/API with real user authentication and per-role
  authorization instead of trusting a --user flag.
- Secrets management: move API keys out of .env into a managed secret store
  with rotation.
- Observability: replace the local JSONL/trace files with a real
  tracing/metrics backend and centralized log aggregation with alerting on
  guardrail-block and failure-rate thresholds.
- State storage: replace the local SQLite file with a managed database and
  proper multi-tenant row-level access control.

- Sandboxing: move analysis execution into a container or microVM with
  enforced CPU/memory/network limits instead of a same-host subprocess.
- Data access controls: enforce guardrail policy at the data layer too, not
  only in application code, so a bug in the guardrail module fails closed.
- CI/CD quality gates: the included GitHub Actions workflow runs the
  evaluation suite on push; a production pipeline should also add
  type-checking, dependency/security scanning, and block merges on
  regression.
- Deployment packaging: the included Dockerfile is a starting point;
  production packaging should add a non-root user, multi-stage build, and
  image scanning.
- Evaluation coverage: extend the task suite with adversarial
  prompt-injection variants, multi-turn conversations, and load/latency
  testing before treating this as production-ready.
