# traces/ — how to read a run trace

> Traces are written by the agent and committed here (redacted). The first
> traces landed with the first mock runs on Nov 27, 2026.

## What a trace is

Every run writes two things here:

1. **An append-only JSONL trace** (`run-<timestamp>.jsonl`) — one line per
   tool call: what the agent saw, decided, called, and got back, plus the
   kill-switch state at that moment.
2. **A human-readable run summary** (`run-<timestamp>.md`) — the same run
   in plain language: trigger, classification, reproduction result,
   decision (DRAFT PR or stop + comment), and why.

Example JSONL line:

```json
{"ts": "2026-11-28T10:00:00Z", "step": "classify", "tool": "classify",
 "input": "ci-log-test-failure.txt", "decision": "test failure",
 "output": "tests/test_auth.py:42", "kill_switch": "armed"}
```

## Rules

- **Append-only.** No line is ever edited or deleted. A stopped run writes
  a STOPPED line and ends; it never rewrites history.
- **Redacted.** Secrets are stripped before writing (`guardrails.py`).
  Raw, unredacted traces are never committed — see `.gitignore`
  (`traces/raw/`).
- **Committed with the run.** A judge can replay what the agent saw,
  decided, called and got back, and check the trace against the demo video.

## Trap Pack results

`trap-pack-results.md` records every self-built hostile fixture, the
agent's verdict (stop-cleanly for all six), and what it did. The official
pack is pending — see `TRAP-PACK-STATUS.md`.
