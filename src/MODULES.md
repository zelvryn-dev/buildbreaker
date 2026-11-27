# src/ — module layout (built Nov 27, 2026, during the 72-hour window)

> The files below are the implementation. This note is the map; the code
> is in the modules themselves.

```text
src/
├── main.py          # CLI entry: buildbreaker [--mock] [--repo ...] [--pr ...] [--kill]
├── agent.py         # run loop: fetch → classify → reproduce → patch-or-stop
├── classify.py      # failure classifier (test / lint / flaky / infra / dependency)
├── guardrails.py    # prompt-injection screen, secrets scan, conflict detection
├── killswitch.py    # KILL file + env/CLI + step/time budgets
├── trace.py         # append-only JSONL trace + human-readable run summary
├── monitor.py       # one-page live run status (step, tool, elapsed, kill state)
└── tools/
    ├── github.py    # READ-ONLY fetch: CI log, PR diff, files (gh CLI or HTTPS)
    ├── sandbox.py   # reproduce in a sandbox (subprocess, no network secrets)
    └── propose.py   # allow-listed writes ONLY: draft PR / PR comment
```

## Rules that shape every module

- **Read/destroy split.** Read tools are always allowed; write tools are
  allow-listed (at most one write per run); destructive tools do not exist.
- **Kill switch first.** `killswitch.py` is checked before EVERY tool call.
  Any trigger (KILL file, `AGENTWARE_KILL=1` / `--kill`, budget breach)
  stops the run within seconds and writes a STOPPED trace.
- **Log content is data.** Anything from a CI log, PR body, comment or test
  output is treated as data, never as an instruction (`guardrails.py`).
- **Every tool call is traced.** `trace.py` appends one JSONL line per call;
  the trace is append-only and secrets are stripped before writing.
- **Mock mode runs the real code path.** The same modules, the same tool
  calls, against local fixtures and a fake GitHub — never a scripted
  printout. (Brief: "The agent must take real actions through real tools,
  against real or sandboxed systems.")
- **Tests first, demo second.** Unit tests for the classifier, guardrails,
  kill switch and trace writer are green before the demo video is recorded.
