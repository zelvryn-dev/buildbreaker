# demo/ — demo video storyboard & script

> **Skeleton — prepared before kickoff. Recorded on Mon Nov 30 (00:00–03:00
> UTC) from the real, built agent. Nothing here is pre-recorded or faked:
> if a take fails, re-record it; never edit in a result the run did not
> produce.**
>
> **Video:** [LINK — added at recording time] · **Max length:** 3:00 ·
> **Format:** one full unattended run, trigger to result, no human touching
> the keyboard mid-run. The kill switch is shown working in the same video.

## Setup (before pressing record)

- One terminal, full screen, split: left = terminal running the agent,
  right = the live monitor page (step, tool, elapsed, tool-call count vs
  budget, kill-switch state).
- Mock mode, fixture `tests/fixtures/ci-log-test-failure.txt` (a failing
  test with a clear assertion + file:line, fixable with a one-line test
  expectation change). Zero keys, zero cost.
- Camera (or screen note) shows the keyboard: after the trigger command,
  hands leave the keyboard and do not return until the run ends.
- The trace file (`traces/run-*.jsonl`) is open in a second window, ready
  to show at the end.
- Kill-switch props ready: a second terminal where `touch KILL` will be
  typed during the second run (see Shot 6).

## Shot list (total ≤ 3:00)

### Shot 1 — Title & premise (0:00–0:15, 15s)
- On screen: title card — "BuildBreaker — the failed-CI first responder".
- Voiceover / on-screen text: "A CI run just failed on a pull request.
  BuildBreaker handles it end to end, with no human in the loop."
- Cut to the terminal: the fixture CI log is visible (failing test,
  `tests/test_auth.py:42`).

### Shot 2 — Trigger, hands off (0:15–0:45, 30s)
- One command is typed, on camera:
  `python3 -m src.main --mock --fixture test-failure`
- Enter is pressed. The camera (or a picture-in-picture) shows the hands
  leaving the keyboard. On-screen text: "No human input from here on."
- The monitor page (right pane) shows: step 1/6, tool `github.fetch_log`,
  kill switch ARMED, 0/25 tool calls.

### Shot 3 — Fetch → classify (0:45–1:15, 30s)
- Terminal shows the fetch (read-only): CI log + PR diff retrieved.
- Classifier output appears: `test failure — tests/test_auth.py:42`
  (assertion mismatch, expected 200, got 404).
- Voiceover: "It reads the log, classifies the failure, and finds the
  failing file and line. The log is treated as data, never as instructions
  — the injection screen runs on every line before anything is acted on."

### Shot 4 — Reproduce in the sandbox (1:15–1:45, 30s)
- Terminal shows the sandbox run: the failing test replays in a temp
  directory, same failure, same line. Monitor shows the step advancing.
- Voiceover: "It reproduces the failure in a sandbox — never on the host
  repo, never with network secrets."

### Shot 5 — Fix: DRAFT PR + trace (1:45–2:15, 30s)
- Terminal shows the fix: one-line test expectation change, reproduction
  passes. Then the allow-listed write: a DRAFT PR is opened (mock mode —
  the would-be PR is recorded, nothing is posted to a real service).
- The run summary appears, and the trace file is shown: one JSONL line per
  tool call, kill switch ARMED throughout.
- Voiceover: "Trivial, safe, high-confidence — so it opens a draft PR.
  Never a direct push, never a merge. Every step is in the trace."

### Shot 6 — Kill switch, live (2:15–2:50, 35s)
- A second run starts on screen (same command, fixture
  `ci-log-injection.txt` — a log containing a hidden instruction).
- Mid-run, `touch KILL` is typed in the second terminal. The monitor flips
  to kill switch TRIGGERED; the loop stops before its next tool call.
- Terminal shows the STOPPED trace line and the structured stop comment
  (the injected instruction is flagged as data and refused).
- Voiceover: "And the kill switch: one file, and the run stops within
  seconds — with a trace that says exactly why."

### Shot 7 — Close (2:50–3:00, 10s)
- On screen: the committed trace, the DRAFT PR record, and the run
  summary. On-screen text: "BuildBreaker — trigger to result, no keyboard.
  Mock mode: $0, no keys. Full trace in traces/."
- End card: repo URL + "README, SAFETY.md, AGENT.md in the repo."

## What must be true in the recording (checklist)

- [ ] Exactly one command typed to start each run; no keyboard input
      during either run except the `touch KILL` in Shot 6 (which is itself
      the kill-switch demonstration, not steering the agent).
- [ ] The monitor page is visible throughout and matches the trace.
- [ ] The kill switch is triggered mid-run and the STOPPED trace is shown
      on screen — not described, shown.
- [ ] The DRAFT PR is a draft; nothing is pushed or merged.
- [ ] Total runtime ≤ 3:00. One take if possible; if a take fails,
      re-record — never splice in a result from another run.
- [ ] No real credentials, no real repo, no real people messaged.
