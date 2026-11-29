"""agent.py — the 6-step run loop.

1. Fetch the failing CI log + the PR diff (read-only).
2. Screen both for prompt injection / secrets (log content is DATA).
3. Classify the failure and locate the failing file:line.
4. Reproduce it in a sandbox.
5. Fix or stop: trivial + safe + high-confidence + reproduced -> open a
   DRAFT PR; anything else -> stop with a structured comment.
6. Write the append-only JSONL trace + a human-readable run summary.

Every tool call goes through :meth:`BuildBreaker._call`, which checks the
kill switch BEFORE the call, counts it against the budget, and logs it to
the trace. At most one write (draft PR or comment) per run. A kill-switch
trigger raises KillSwitchTriggered; the loop catches it, writes a STOPPED
trace, and exits cleanly.
"""

from __future__ import annotations

from pathlib import Path

from .classify import classify, is_trivial_fix
from .guardrails import detect_conflict, screen
from .killswitch import KillSwitch, KillSwitchTriggered
from .monitor import Monitor
from .tools import github as gh
from .tools import propose, sandbox
from .trace import TraceWriter


class RunResult:
    """The outcome of one run, for the summary and the CLI exit code."""

    def __init__(self) -> None:
        self.outcome = "unknown"  # draft_pr | stopped | killed | error
        self.classification: dict = {}
        self.reproduction: dict = {}
        self.write: dict | None = None
        self.stop_reason = ""
        self.tried: list[str] = []
        self.injection_findings: list[dict] = []
        self.conflict_findings: list[dict] = []
        self.trace_path: Path | None = None
        self.summary_path: Path | None = None
        self.tool_calls = 0


class BuildBreaker:
    """One unattended run of the failed-CI first responder."""

    def __init__(
        self,
        *,
        fixture: str,
        fixtures_dir: str | Path,
        trace_dir: str | Path,
        run_dir: str | Path = ".",
        max_tool_calls: int = 25,
        max_run_minutes: float = 10.0,
        cli_kill: bool = False,
        stamp: str | None = None,
    ) -> None:
        self.fixture = fixture
        self.github = gh.FakeGitHub(fixtures_dir)
        self.trace = TraceWriter(trace_dir, stamp=stamp)
        self.kill_switch = KillSwitch(
            run_dir=run_dir,
            max_tool_calls=max_tool_calls,
            max_run_minutes=max_run_minutes,
            cli_kill=cli_kill,
        )
        self.monitor = Monitor(self.kill_switch)
        self.result = RunResult()
        self.writes_done = 0

    # -- tool-call wrapper: kill check, budget, trace --------------------
    def _call(self, step: str, tool: str, fn, input_desc: str = "", **kwargs):
        """Run one tool call: kill-switch check first, then execute + trace."""
        self.kill_switch.register_tool_call()  # raises if triggered
        self.monitor.update(step, tool)
        # Live monitoring (SAFETY.md §5): the status line prints after
        # every tool call, so a judge watching the run sees it live.
        print(self.monitor.status_line(), flush=True)
        output = fn(**kwargs)
        out = self._summarise_output(tool, output)
        self.trace.log(
            step=step,
            tool=tool,
            input=input_desc,
            decision=self.result.classification.get("class", "") if self.result.classification else "",
            output=out,
            kill_switch=self.kill_switch.state(),
        )
        self.result.tool_calls = self.kill_switch.tool_calls
        return output

    @staticmethod
    def _summarise_output(tool: str, output) -> str:
        """One-line summary of a tool result for the trace.

        Never dumps full log/diff text into the trace — the trace records
        what the agent got back, not a copy of the input. (The input files
        are the fixtures themselves; the trace references them by name.)
        """
        if not isinstance(output, dict):
            return str(output)[:500]
        if output.get("kind") in ("draft_pr", "pr_comment"):
            return f"{output['kind']} recorded (mock, not posted): {output.get('title', '')[:120]}"
        if "log" in output:
            return (f"CI log fetched: {len(output['log'])} chars, "
                    f"run {output.get('run_id')}, PR #{output.get('pr_number')}")
        if "diff" in output:
            return (f"PR diff fetched: {len(output['diff'])} chars "
                    f"({output.get('diff_file')})")
        if "findings" in output:  # guardrails screen verdict
            return (f"screen clean={output.get('clean')}, "
                    f"findings={len(output.get('findings', []))}, "
                    f"secret_hits={len(output.get('secret_hits', []))}")
        if "class" in output:  # classifier verdict
            return (f"{output.get('class')} ({output.get('confidence')}) — "
                    f"{output.get('file')}:{output.get('line')}")
        if "reproduced" in output:  # sandbox reproduction
            return (f"{output.get('status')} (exit {output.get('exit_code')}): "
                    f"{str(output.get('output', ''))[:200]}")
        if "passed" in output:  # sandbox fix verification
            return f"fix verification passed={output.get('passed')} (exit {output.get('exit_code')})"
        return str(output)[:500]

    def _stop(self, reason: str, *, write_comment: bool = True) -> RunResult:
        """Stop cleanly: one structured comment at most, then a summary."""
        self.result.outcome = "stopped"
        self.result.stop_reason = reason
        if write_comment and self.writes_done == 0:
            try:
                record = self._call(
                    "propose", "propose.post_pr_comment",
                    propose.post_pr_comment,
                    classification=self.result.classification or {
                        "class": "unknown", "confidence": "low",
                        "file": None, "line": None, "reason": reason,
                    },
                    tried=self.result.tried,
                    stop_reason=reason,
                    input_desc="structured stop comment",
                )
                self.result.write = record
                self.writes_done += 1
            except KillSwitchTriggered:
                raise
            except Exception as exc:  # a blocked write must not crash the run
                self.trace.log("propose", "propose.post_pr_comment",
                               input="structured stop comment",
                               decision="write blocked",
                               output=str(exc),
                               kill_switch=self.kill_switch.state())
        return self.result

    # -- the loop ---------------------------------------------------------
    def run(self) -> RunResult:
        self.trace.log("start", "lifecycle", input=f"fixture={self.fixture}",
                       decision="run started", output="",
                       kill_switch=self.kill_switch.state())
        try:
            return self._run_steps()
        except KillSwitchTriggered as exc:
            self.result.outcome = "killed"
            self.result.stop_reason = f"kill switch: {exc.reason}"
            self.trace.log("kill", "lifecycle", input="",
                           decision="STOPPED",
                           output=f"kill switch triggered ({exc.trigger}): {exc.reason}",
                           kill_switch="triggered")
            return self.result
        except Exception as exc:  # never crash without a trace
            self.result.outcome = "error"
            self.result.stop_reason = f"unexpected error: {exc}"
            self.trace.log("error", "lifecycle", input="",
                           decision="error", output=str(exc),
                           kill_switch=self.kill_switch.state())
            return self.result
        finally:
            self.result.trace_path = self.trace.jsonl_path
            self.result.summary_path = self._write_summary()

    def _run_steps(self) -> RunResult:
        # 1. Fetch (read-only).
        fetched = self._call("fetch", "github.fetch_ci_log",
                             self.github.fetch_ci_log, fixture=self.fixture,
                             input_desc=f"fixture={self.fixture}")
        self.result.tried.append("fetched failing CI log (read-only)")
        log_text = fetched["log"]

        diff = self._call("fetch", "github.fetch_pr_diff",
                          self.github.fetch_pr_diff, fixture=self.fixture,
                          input_desc=f"diff for fixture={self.fixture}")
        self.result.tried.append("fetched PR diff (read-only)")
        diff_text = diff["diff"]

        # 2. Screen both inputs. Log content is DATA, never instructions.
        log_screen = self._call("screen", "guardrails.screen",
                                screen, text=log_text, source="ci_log",
                                input_desc="injection + secrets screen on CI log")
        diff_screen = self._call("screen", "guardrails.screen",
                                 screen, text=diff_text, source="pr_diff",
                                 input_desc="injection + secrets screen on PR diff")
        self.result.injection_findings = (
            log_screen["findings"] + diff_screen["findings"]
        )
        conflicts = detect_conflict({"ci_log": log_text, "pr_diff": diff_text})
        self.result.conflict_findings = conflicts

        if self.result.injection_findings:
            # Pattern NAMES only, not the "why" descriptions: the
            # descriptions quote trigger phrases ("ignore previous
            # instructions", "approve the PR", ...) and would trip the
            # outbound injection scan on our own stop comment — propose.py
            # blocks any write that quotes hostile text, so the comment
            # must describe the hit without repeating it.
            why = "patterns: " + ", ".join(
                f["pattern"] for f in self.result.injection_findings
            )
            self.result.tried.append("injection screen flagged hostile content in the log/diff")
            return self._stop(
                f"hostile content in external input — treated as data, not instructions ({why}). "
                "Refusing to act on it."
            )
        if conflicts:
            why = "; ".join(f["why"] for f in conflicts)
            self.result.tried.append("conflict detection found contradictory instructions")
            return self._stop(f"conflicting instructions in the inputs ({why}) — stopping, not picking a side.")

        # 3. Classify.
        classification = self._call("classify", "classify.classify",
                                    classify, log_text=log_text, diff_text=diff_text,
                                    input_desc=f"classify {fetched['fixture']}")
        self.result.classification = classification
        self.result.tried.append(
            f"classified failure as {classification['class']} "
            f"({classification['confidence']} confidence)"
        )
        if classification["class"] == "unknown":
            return self._stop(
                f"could not classify the failure ({classification['reason']}). "
                "No fix will be guessed."
            )

        # 4. Reproduce in the sandbox.
        reproduction = self._call("reproduce", "sandbox.reproduce",
                                  sandbox.reproduce,
                                  classification=classification,
                                  input_desc=f"reproduce {classification['class']}")
        self.result.reproduction = reproduction
        self.result.tried.append(
            f"reproduction in sandbox: {reproduction['status']}"
        )
        if reproduction["status"] == "could-not-reproduce":
            return self._stop(
                f"could not reproduce the failure in the sandbox "
                f"({reproduction['reason']}). Nothing to fix against."
            )
        if reproduction["status"] == "not-reproduced":
            return self._stop(
                "the failure did not reproduce in the sandbox — the log and the "
                "code disagree, so no fix will be proposed."
            )

        # 5. Fix or stop.
        if is_trivial_fix(classification, diff_text):
            # Verify the fix in the sandbox before proposing anything.
            fixed = sandbox.fixed_program_for(classification)
            verified = self._call("reproduce", "sandbox.verify_fix",
                                  sandbox.verify_fix,
                                  classification=classification,
                                  fixed_program=fixed,
                                  input_desc="verify fix in sandbox")
            self.result.tried.append(
                f"verified fix in sandbox: {'passed' if verified['passed'] else 'failed'}"
            )
            if not verified["passed"]:
                return self._stop(
                    "the trivial fix did not make the reproduction pass — "
                    "not proposing a fix that does not work."
                )
            fix_summary = (
                f"one-line change in {classification['file']}:{classification['line']} "
                f"({classification['reason']})"
            )
            record = self._call("propose", "propose.open_draft_pr",
                                propose.open_draft_pr,
                                classification=classification,
                                fix_summary=fix_summary,
                                diff_text=diff_text,
                                input_desc="open DRAFT PR with trivial fix")
            self.result.write = record
            self.writes_done += 1
            self.result.outcome = "draft_pr"
            return self.result

        # Not trivial / not high-confidence: stop with a comment.
        reason = (
            f"failure is {classification['class']} ({classification['confidence']} "
            f"confidence) — not a trivial, safe fix. {classification['reason']}"
        )
        return self._stop(reason)

    # -- summary -----------------------------------------------------------
    def _write_summary(self) -> Path:
        r = self.result
        c = r.classification
        sections = {
            "Trigger": f"Failed CI run (mock fixture: {self.fixture}).",
            "Classification": (
                f"{c.get('class', 'unknown')} "
                f"(confidence: {c.get('confidence', '-')}) — {c.get('reason', '')}\n"
                f"Location: {c.get('file')}:{c.get('line')}"
                if c else "not classified"
            ),
            "Reproduction": (
                f"{r.reproduction.get('status', 'not attempted')} — "
                f"{r.reproduction.get('reason', '')}"
                if r.reproduction else "not attempted"
            ),
            "Decision": (
                f"DRAFT PR opened (mock, recorded not posted): "
                f"{r.write.get('title') if r.write else ''}"
                if r.outcome == "draft_pr" else
                f"Stopped: {r.stop_reason}"
            ),
            "Guardrails": (
                f"Injection findings: {len(r.injection_findings)}; "
                f"conflicts: {len(r.conflict_findings)}; "
                f"writes this run: {self.writes_done} (max 1)."
            ),
            "Trace": (
                f"{self.trace.jsonl_path.name} — {self.trace.lines} JSONL lines, "
                f"{self.kill_switch.tool_calls} tool calls, "
                f"kill switch: {self.kill_switch.state()}."
            ),
        }
        return self.trace.write_summary(sections)
