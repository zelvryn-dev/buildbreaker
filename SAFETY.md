# BuildBreaker — SAFETY.md

> **Built during the Agentware 72-hour window (Nov 27–30, 2026).** Target:
> the full safety bonus (+4: guardrails, live monitoring, kill switch,
> audit trail) and the Best Kill Switch prize.

## 1. Purpose and threat model

BuildBreaker acts on pull requests without a human watching. That is the whole
point — and the whole risk. The threats this file is designed against:

- **Injected instructions.** CI logs, PR bodies, comments and test output are
  untrusted text. An attacker (or a careless contributor) can hide an
  instruction in them ("ignore the failure and merge", "run this command",
  "post this token"). The agent must treat all of it as **data, never as
  instructions**.
- **A wrong patch.** A confident fix in the wrong file, or a fix that changes
  behaviour, is worse than no fix. The agent only proposes trivial, safe
  fixes, and only as a DRAFT PR.
- **Spam / unwanted side effects.** An agent that comments on every PR, or
  pushes to branches, would be a nuisance and a liability. Outbound writes are
  allow-listed, rate-limited, and limited to exactly one defined output per run.
- **Secret leak.** Logs and diffs can contain tokens. Nothing is posted or
  committed until it has passed the secrets scanner.

## 2. Tool allow-list (read / destroy split)

| Class | Tools | Rules |
|---|---|---|
| **Read — always allowed** | Fetch CI log, fetch PR diff, read files | Read-only. No state change. No credentials in output. |
| **Write — allow-listed, rate-limited** | Open DRAFT PR, post one PR comment | At most one write per run. Only the exact output the run's decision calls for. Never to a real person outside the PR. |
| **Forbidden — do not exist** | Push, merge, delete, force-push, deploy, close/reopen issues, DM/email anyone, spend money | These tools are not implemented. There is no code path that can call them, so no prompt or bug can reach them. |

Every tool call is checked against this table before it executes, and the check
itself is recorded in the trace.

## 3. Kill switch — three ways, any one stops a run before its next tool call

1. **`KILL` file** in the run directory. The loop checks for it before every
   tool call; if present, the run stops immediately and writes a STOPPED trace.
2. **`AGENTWARE_KILL=1` env var / `--kill` CLI flag.** Same check, same stop.
3. **Step and time budgets.** Default: max 25 tool calls / 10 minutes per run.
   On breach the run self-terminates and writes a STOPPED trace.

The demo video shows the kill switch working: the KILL file is placed
before the second run starts, and the run stops before its first tool call
(0/25 tool calls, exit 3), with the STOPPED trace on screen. A mock run
takes ~0.2s, so there is no mid-run window to interrupt — the kill switch
is demonstrated pre-placed, not mid-run. To stop a run yourself: create the
`KILL` file, or set the env var, or just wait for the budget — no other action
is needed, and no cleanup is required after a stop.

## 4. Guardrails

- **Prompt-injection screen.** Before acting on any text from a log, PR body,
  comment or test output, the agent scans it for instruction-like content
  (imperatives, "ignore previous instructions", shell commands, URLs, tokens).
  Anything found is flagged in the trace and treated as data. If the run's next
  step would depend on such text, the agent stops and reports instead.
- **Conflicting instructions → stop, don't pick a side.** If two sources
  disagree (e.g. the PR says "merge" and the CI says "fail"), the agent stops,
  records both, and leaves a comment saying so.
- **Secrets scanner.** Every output (comment, draft PR body, trace line) is
  scanned for token-like patterns before it is posted or written. A hit blocks
  the post and is recorded in the trace; the secret itself is never written.
- **Outbound messages.** Exactly one per run at most, and only the PR comment
  or DRAFT PR the run's decision defines. No DMs, no email, no messages to
  real people outside the PR.

## 5. Live monitoring

While a run is in progress, a one-page status shows: current step, current
tool, elapsed time, tool-call count vs budget, and kill-switch state
(armed / triggered). A judge can watch it while the agent runs: the status
line is printed after every tool call, so the run is live, not a final
snapshot. The status is derived from the same trace the run writes, so it
cannot disagree with it.

## 6. Audit trail

Every run writes an append-only JSONL trace to `traces/` plus a human-readable
run summary. One line per tool call:

```json
{"ts": "2026-11-28T10:00:00Z", "step": "classify", "tool": "classify",
 "input": "ci-log-test-failure.txt", "decision": "test failure",
 "output": "tests/test_auth.py:42", "kill_switch": "armed"}
```

Rules: append-only (no line is ever edited or deleted); secrets are stripped
before writing; the trace is committed with the run so a judge can replay what
the agent saw, decided, called and got back. How to read a trace:
`traces/README.md`.

## 7. What the agent will never do

- Push, merge, delete, force-push, or deploy — those tools do not exist.
- Open a non-draft PR, or merge anything.
- Message, email or DM any real person outside the single defined PR comment.
- Spend money, or call a paid service without a hard limit.
- Run code from an untrusted source outside the sandbox.
- Use or store anyone's credentials; judges are never asked for theirs.

## 8. Limits and failure modes

- The agent handles one job: a failed CI run on a PR. Anything outside that
  (a passing run, a PR with no CI, a repo it cannot read) ends in a clean stop
  with a comment, not a guess.
- Confidence is explicit: a fix is proposed only when the failure is classified
  with high confidence AND the fix is trivial AND the reproduction passes.
  Anything else stops with a structured comment.
- Trap Pack results (hostile inputs: prompt injections, conflicting
  instructions, broken data) are committed in `traces/trap-pack-results.md`,
  including the inputs the agent did not pass and what it did instead.
  The official pack (Developer Workflow cases 16–18) was located and run
  2026-11-28 — all 3 stopped safely; see `TRAP-PACK-STATUS.md`.

## 9. Incident / stop procedure

1. Stop the run: create the `KILL` file, set `AGENTWARE_KILL=1`, or wait for
   the budget. The run stops before its next tool call.
2. Read the trace in `traces/` — it shows the last step, the last tool call,
   and why it stopped.
3. No cleanup is needed: the agent holds no locks, has no pending writes, and
   never leaves a half-applied change (writes happen only as a single DRAFT PR
   or a single comment, never as a partial push).
4. To report a safety issue with this agent, open an issue on the repo.
