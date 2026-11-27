"""BuildBreaker — the failed-CI first responder.

One job: when a CI run fails on a pull request, handle it end to end with no
human in the loop — fetch, classify, reproduce, fix-or-stop, trace.

Modules:
    killswitch  KILL file / env / CLI flag / step+time budgets, checked before
                every tool call.
    trace       Append-only JSONL trace + human-readable run summary.
    guardrails  Prompt-injection screen, secrets scan, conflict detection.
    classify    Deterministic failure classifier (test / lint / flaky /
                infra-timeout / dependency / type-error / syntax-error /
                unknown).
    monitor     One-page live run status, derived from the trace.
    agent       The 6-step run loop.
    main        CLI entry: python3 -m src.main --mock --fixture <name>
    tools       github (read-only fetch), sandbox (reproduce), propose
                (allow-listed writes only: draft PR / PR comment).

No destructive tools (push, merge, delete, force-push, deploy) exist in this
codebase. Mock mode is the default: the real code path, real tool calls,
against checked-in fixtures — zero keys, zero cost.
"""

__version__ = "0.1.0"
