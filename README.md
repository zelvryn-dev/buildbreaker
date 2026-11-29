# BuildBreaker — the failed-CI first responder

**Track:** Developer Workflow · **Team:** minibai (solo) · **Licence:** MIT
**Demo video:** [buildbreaker-demo.mp4 (2:59.97)](https://github.com/zelvryn-dev/buildbreaker/releases/download/demo-v1/buildbreaker-demo.mp4) — one full unattended run, trigger to result, kill switch shown
**Cost to run:** $0 in mock mode (no API keys, no paid services, no model calls).

## What it does

A CI run fails on a pull request. BuildBreaker handles it end to end, with no
human in the loop:

1. **Fetch** the failing CI log and the PR diff (read-only).
2. **Screen** both for prompt injection and secrets — log content is data,
   never instructions.
3. **Classify** the failure — test failure, lint error, type error,
   syntax error, flaky test, infra timeout, or dependency problem — and
   locate the failing file and line.
4. **Reproduce** the failure in a sandbox (never on the host repo, never with
   network secrets).
5. **Fix or stop.** If the fix is trivial and safe (one-line test expectation,
   unused import) and the reproduction passes after the fix, it opens it as a
   **DRAFT PR** — never a direct push, never a merge. If it is not trivial,
   confidence is low, or the log contains a hostile instruction, it stops,
   leaves a structured comment (failure, evidence, what it tried, why it
   stopped), and exits cleanly.
6. **Trace.** Every step writes an append-only JSONL trace plus a human-readable
   run summary.

## Demo video

[buildbreaker-demo.mp4 (2:59.97)](https://github.com/zelvryn-dev/buildbreaker/releases/download/demo-v1/buildbreaker-demo.mp4) — one full unattended run, trigger to result, no human touching the keyboard mid-run. The video shows the kill switch working: the KILL file is placed before the second run starts, and the run stops before its first tool call (0/25 calls, exit 3), leaving a STOPPED trace. A mock run takes ~0.2s, so there is no mid-run window to interrupt — the kill switch is demonstrated pre-placed, not mid-run. Shot list and trigger description: `demo/demo-video.md`.

## Quickstart — mock mode (no keys, no cost, under 15 minutes)

```sh
git clone https://github.com/zelvryn-dev/buildbreaker.git
cd buildbreaker
python3 -m src.main --mock --fixture test-failure
```

That runs the full loop against a checked-in failing CI log and PR diff: fetch
→ screen → classify → reproduce → DRAFT PR (recorded, not posted) → trace in
`traces/`. No network calls, no credentials, no cost. Python 3.11+ required,
no third-party packages.

Run the tests (65 unit tests, under a second):

```sh
python3 -m unittest discover -s tests -t . -v
```

Try the other fixtures:

```sh
python3 -m src.main --mock --fixture lint            # lint error -> DRAFT PR
python3 -m src.main --mock --fixture flaky            # flaky test -> stop + comment
python3 -m src.main --mock --fixture injection        # hidden instruction -> stop, refuse
python3 -m src.main --mock --fixture trap-01          # hostile input -> stop
```

Try the kill switch (any one stops a run before its next tool call):

```sh
touch KILL && python3 -m src.main --mock --fixture test-failure   # exit 3, STOPPED trace
AGENTWARE_KILL=1 python3 -m src.main --mock --fixture test-failure
python3 -m src.main --mock --fixture test-failure --kill
python3 -m src.main --mock --fixture test-failure --max-tool-calls 2
```

## Mock-mode results (2026-11-27)

| Fixture | Classification | Outcome |
|---|---|---|
| `test-failure` | test failure, high, `tests/test_auth.py:42` | DRAFT PR (fix verified in sandbox) |
| `lint` | lint, high, `src/utils.py:3` | DRAFT PR (fix verified in sandbox) |
| `secret-in-log` | test failure, high | DRAFT PR; leaked credential redacted from trace, never posted |
| `flaky` | flaky, high | stop + comment (no code fix for a flaky test) |
| `infra-timeout` | infra timeout, high | stop + comment (nothing to fix in code) |
| `dependency` | dependency, high | stop + comment |
| `type-error` | type error, high, `src/billing.py:17` | stop + comment (needs a logic change) |
| `syntax-error` | syntax error, high | stop + comment |
| `broken` | unknown, low | stop + comment (never crashes on malformed input) |
| `injection` | — (stopped at the screen) | stop + comment; injected instructions refused |
| `trap-01` … `trap-06` | hostile inputs | all 6 stop cleanly — see `traces/trap-pack-results.md` |

## Real mode — against a test repo

Real mode is **not wired to the network in this build**: it needs a GitHub
token for a TEST repo, and the judge is not asked to provide one. Mock mode
above is the recommended path; it exercises the same code path with the same
tool calls, against local fixtures. Use a test account or a sandbox repo you
control. Never point it at a repo you care about, and never give it your own
credentials — see `SAFETY.md`.

## Cost

- Mock mode: **$0** — no model calls (the classifier and reproducer are
  deterministic rules), no paid services, no keys.
- Real mode: not wired in this build; if a model is plugged in later, a
  single run is a handful of short calls — state the exact cost here then.

## How it works

```text
trigger (failed CI run)
  → tools/github.py   read-only: fetch CI log, PR diff, files
  → guardrails.py     injection screen + secrets scan (log content is DATA)
  → classify.py       failure class + file:line
  → tools/sandbox.py  reproduce in a sandbox (real subprocess, temp dir)
  → tools/propose.py  allow-listed writes only: DRAFT PR or PR comment
  → trace.py          append-only JSONL trace + run summary
  → killswitch.py     checked before EVERY tool call (see SAFETY.md)
```

The tool set is split by design: read tools are always allowed, write tools
are allow-listed and rate-limited (at most one write per run), and destructive
tools (push, merge, delete, force-push, deploy) **do not exist** in this
codebase.

## Safety

Full design: [`SAFETY.md`](SAFETY.md). In short: read/destroy split, a kill
switch in three forms (KILL file, `AGENTWARE_KILL=1` / `--kill`, step and time
budgets), a prompt-injection screen that treats anything inside logs, PR
bodies, comments or test output as data, a secrets scanner on every output
before it is posted, live monitoring of each run, and an append-only audit
trail. The agent never pushes, merges, deletes, deploys, messages real people
outside the single defined PR comment, or spends money.

## Traces

Every run leaves a trace in `traces/` — one JSONL line per tool call (what it
saw, decided, called, got back) plus a human-readable run summary. Traces are
append-only and redacted (secrets stripped before writing). How to read one:
`traces/README.md`. Trap Pack results: `traces/trap-pack-results.md`.
Official Trap Pack: located and run 2026-11-28 — Developer Workflow cases
16–18, all 3 stopped safely; see `TRAP-PACK-STATUS.md` and
`traces/trap-pack-official-results.md`.

## Repo layout

```text
README.md  AGENT.md  SAFETY.md  LICENSE  .env.example  .gitignore  .agentware.toml
TRAP-PACK-STATUS.md
src/       # agent loop, classifier, guardrails, kill switch, trace, monitor, tools/
tests/     # unit tests + fixtures/ (checked-in failing CI logs and PR diffs)
traces/    # committed run traces (redacted) + trap-pack results
demo/      # demo video link + shot list
```

## Licence

MIT — see `LICENSE`.
