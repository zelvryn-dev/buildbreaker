# AGENT.md — BuildBreaker

> **Built during the Agentware 72-hour window (Nov 27–30, 2026).** This file
> names the model, the stack, and exactly what the agent may and may not do.

## What this agent is

BuildBreaker, the failed-CI first responder (Developer Workflow track, solo,
team minibai). One job: when a CI run fails on a pull request, handle it end
to end with no human in the loop — fetch, classify, reproduce, fix-or-stop,
trace.

## Model and stack

- **Language:** Python 3.11+, stdlib-first. No third-party packages.
- **Model provider:** none. The classifier and reproducer are deterministic
  rules; **no model calls are made in any mode**, so a run costs $0. A model
  could be plugged in later as a judge for ambiguous failures, but this build
  deliberately uses none — the judge needs no keys and pays nothing.
- **GitHub access:** mock mode uses a local fake-GitHub against checked-in
  fixtures — no network, no credentials. Real mode is not wired in this
  build (`src/tools/github.py` raises `NotImplementedError`).
- **Cost to run:** $0 in mock mode. Real mode: a handful of short model calls
  per run (state the exact cost in README.md once the model is chosen).

## The run loop (the only job)

1. **Fetch** (read-only): the failing CI log + the PR diff.
2. **Classify**: test failure / lint error / flaky test / infra timeout /
   dependency problem — plus the failing file and line.
3. **Reproduce**: in a sandbox, never on the host repo. The repro program
   is generated from classification evidence and contains no network calls;
   the environment is scrubbed of secrets. (No OS-level network isolation —
   the guarantee is that no network call exists in the code the sandbox
   runs; see `src/tools/sandbox.py`.)
4. **Fix or stop**: trivial + safe + high-confidence → open a DRAFT PR.
   Anything else → stop, leave a structured comment, exit cleanly.
5. **Trace**: every step writes an append-only JSONL trace + a run summary.

## Tools the agent may call

| Tool | Class | Notes |
|---|---|---|
| `tools/github.py` — fetch CI log, PR diff, files | Read, always allowed | Read-only. No state change. |
| `classify.py` | Read | Deterministic rules first; model only as a judge. |
| `tools/sandbox.py` — reproduce | Read (sandboxed) | Subprocess in a temp dir; repro program contains no network calls, environment scrubbed of secrets (no OS-level network isolation). |
| `guardrails.py` — injection screen, secrets scan | Guardrail | Runs before any output is posted or written. |
| `tools/propose.py` — open DRAFT PR / post one PR comment | Write, allow-listed | At most **one** write per run. |
| `trace.py` — append JSONL trace + run summary | Write (local only) | Append-only; secrets stripped before writing. |
| `monitor.py` — live run status | Read | Derived from the trace; cannot disagree with it. |
| `killswitch.py` — KILL file / env / CLI / budgets | Guardrail | Checked before **every** tool call. |

## What the agent may NOT do (no code path exists for these)

Push, merge, delete, force-push, deploy, close/reopen issues, DM or email
anyone, spend money, run code from an untrusted source outside the sandbox,
use or store anyone's credentials. These tools are not implemented — no
prompt, log line, or bug can reach them. See `SAFETY.md` for the full design
and the threat model.

## Configuration

- `.agentware.toml` — run defaults (mock mode, budgets, trace dir).
- `.env.example` — reference only; no code reads `.env` (mock mode needs
  no variables, real mode is not wired). Never commit a real `.env`.
- Budgets: max 25 tool calls / 10 minutes per run. Breach → self-terminate
  with a STOPPED trace.

## How to run it

```sh
# Mock mode (recommended for judges): zero keys, zero cost, <15 min
python3 -m src.main --mock --fixture test-failure

# Real mode (test repo only) — not wired in this build; see README.md
python3 -m src.main --mock --fixture lint
```

One full unattended run, trigger to result, is recorded in `demo/demo-video.md`.
Every run leaves a trace in `traces/`.
