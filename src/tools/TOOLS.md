# src/tools/ — tool inventory (built Nov 27, 2026)

> The three tool modules are the contract each one satisfies.

## tools/github.py — READ-ONLY fetch (always allowed)

- Fetch the failing CI log for a PR (actions run log).
- Fetch the PR diff and the files it touches.
- Transport: mock mode reads fixtures from disk. Real mode is not wired in
  this build (`fetch_ci_log_real` raises `NotImplementedError`).
- Read-only by construction: no method in this module writes anything,
  anywhere. No credentials are ever written to the trace or to output.
- In mock mode it reads from `tests/fixtures/` and a local fake-GitHub
  instead of the network — same function signatures, same return shapes.

## tools/sandbox.py — reproduce (sandboxed)

- Replays the failing step in a temp directory (subprocess), never on the
  host repo; the repro program contains no network calls and the
  environment is scrubbed of secrets (no OS-level network isolation —
  see `sandbox.py` docstring).
- Returns: reproduced / not-reproduced / could-not-reproduce, plus the
  evidence (exit code, failing output excerpt).
- A reproduction that cannot be contained is a clean stop, not a guess.

## tools/propose.py — allow-listed writes ONLY (at most one per run)

- Open a DRAFT PR with the trivial fix (never a direct push, never a merge,
  never a non-draft PR).
- Post one structured PR comment (failure, evidence, what it tried, why it
  stopped) when the run stops without a fix.
- Every output passes `guardrails.py` (injection screen + secrets scan)
  before it is posted. A scan hit blocks the post and is recorded in the
  trace; the secret itself is never written.
- In mock mode the "write" is recorded (the would-be PR / comment) and
  committed to the trace — nothing is posted to a real service.

## What is NOT here (deliberately)

There is no push, merge, delete, force-push, deploy, close/reopen, DM,
email, or spend-money tool in this codebase. If a run ever "needs" one of
those, that is a stop condition, not a missing feature — the agent stops,
writes the trace, and leaves a comment saying so.
