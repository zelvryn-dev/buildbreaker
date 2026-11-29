# demo/ — demo video storyboard & script

> **Recorded 2026-11-28 from the real, built agent. Nothing here is
> pre-recorded or faked: if a take fails, re-record it; never edit in a
> result the run did not produce.**
>
> **Video:** [buildbreaker-demo.mp4 (2:59.97)](https://github.com/zelvryn-dev/buildbreaker/releases/download/demo-v1/buildbreaker-demo.mp4) · **Max length:** 3:00 ·
> **Format:** one full unattended run, trigger to result, no human touching
> the keyboard mid-run. The kill switch is shown working in the same video
> (KILL file placed before the second run starts — see Shot 6).

## Setup (before pressing record)

- One terminal, full screen, split: left = terminal running the agent,
  right = the trace file (`traces/run-*.jsonl`) open, ready to show at the
  end.
- **Recording note (verified 2026-11-28 ~00:00 UTC from a clean clone):**
  a mock run finishes in ~0.2s. As of the audit fix, a status line prints
  after every tool call (live monitoring, SAFETY.md §5), so a fresh run
  shows live status lines; the recorded video was made with the pre-fix
  code, where the monitor block printed once at the end of the run.
  Either way, Shots 2–5 are narrated over the finished output and trace,
  not watched live in real time — a 0.2s run leaves no window to watch.
  Same reason Shot 6 cannot be a mid-run interruption (see below).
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
- The run finishes in under a second; the monitor block printed at the end
  shows the final step, tool `propose.open_draft_pr`, kill switch ARMED,
  8/25 tool calls (verified from a clean clone).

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
  `test-failure`). **Before** it starts, `touch KILL` is typed in the
  second terminal, on camera. The KILL file must be placed before the run:
  a mock run takes ~0.2s (verified), so there is no mid-run window to type
  in, and the kill check fires before the first tool call.
- The run stops before doing anything: the monitor shows kill switch
  TRIGGERED, 0/25 tool calls, exit code 3, outcome `killed` (verified from
  a clean clone). The trace line says why: `kill switch: KILL file present
  at KILL`.
- Voiceover: "And the kill switch: one file, placed before the run, and it
  stops before doing anything — with a trace that says exactly why."
- If time allows inside the 35s, a third instant run on
  `ci-log-injection.txt` shows the other stop path: hostile content in the
  log is treated as data, outcome `stopped`, structured stop comment, no
  fix proposed. (Do not combine the two in one run: with KILL present the
  run is killed before it ever reads the log, so the injection refusal
  would not be visible.)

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
- [ ] The kill switch is triggered by a KILL file placed before the run
      starts (exit 3, 0 tool calls, outcome `killed`) and the trace is
      shown on screen — not described, shown.
- [ ] The DRAFT PR is a draft; nothing is pushed or merged.
- [ ] Total runtime ≤ 3:00. One take if possible; if a take fails,
      re-record — never splice in a result from another run.
- [ ] No real credentials, no real repo, no real people messaged.
