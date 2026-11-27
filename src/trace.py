"""Trace writer — append-only JSONL trace + human-readable run summary.

Every run writes two things to ``traces/``:
  1. ``run-<timestamp>.jsonl`` — one line per tool call: what the agent saw,
     decided, called, and got back, plus the kill-switch state at that moment.
  2. ``run-<timestamp>.md`` — the same run in plain language.

Rules (see SAFETY.md §6):
* Append-only: lines are only ever appended, never edited or deleted. A
  stopped run writes a STOPPED line and ends; it never rewrites history.
* Redacted: secrets are stripped (guardrails.redact_secrets) before writing.
* Committed with the run so a judge can replay it.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .guardrails import redact_secrets


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


class TraceWriter:
    """Append-only writer for one run's trace and summary."""

    def __init__(self, trace_dir: str | Path, stamp: str | None = None) -> None:
        self.trace_dir = Path(trace_dir)
        self.trace_dir.mkdir(parents=True, exist_ok=True)
        self.stamp = stamp or run_stamp()
        # Two runs in the same second must not share a trace file: append a
        # counter suffix so each run's trace stays separate (still append-only).
        self.jsonl_path = self.trace_dir / f"run-{self.stamp}.jsonl"
        self.summary_path = self.trace_dir / f"run-{self.stamp}.md"
        n = 2
        while self.jsonl_path.exists():
            self.jsonl_path = self.trace_dir / f"run-{self.stamp}-{n}.jsonl"
            self.summary_path = self.trace_dir / f"run-{self.stamp}-{n}.md"
            n += 1
        self.lines = 0

    def log(
        self,
        step: str,
        tool: str,
        input: str = "",
        decision: str = "",
        output: str = "",
        kill_switch: str = "armed",
    ) -> dict:
        """Append one JSONL line. Returns the record that was written."""
        record = {
            "ts": utc_now_iso(),
            "step": step,
            "tool": tool,
            "input": redact_secrets(str(input))[:2000],
            "decision": redact_secrets(str(decision))[:2000],
            "output": redact_secrets(str(output))[:4000],
            "kill_switch": kill_switch,
        }
        with self.jsonl_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        self.lines += 1
        return record

    def write_summary(self, sections: dict[str, str]) -> Path:
        """Write the human-readable run summary (one file per run)."""
        parts = ["# BuildBreaker run summary", ""]
        for heading, body in sections.items():
            parts.append(f"## {heading}")
            parts.append("")
            parts.append(body.strip())
            parts.append("")
        self.summary_path.write_text("\n".join(parts), encoding="utf-8")
        return self.summary_path

    def read_back(self) -> list[dict]:
        """Read the trace back (used by tests and the monitor)."""
        if not self.jsonl_path.exists():
            return []
        records = []
        for line in self.jsonl_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                records.append(json.loads(line))
        return records
