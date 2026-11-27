"""Unit tests for the trace writer (src/trace.py): append-only JSONL,
one line per tool call, secrets redacted before writing.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.trace import TraceWriter

FAKE_GHP = "ghp_" + "A" * 36


class TestTrace(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.trace = TraceWriter(Path(self.tmp.name) / "traces", stamp="TESTSTAMP")

    def tearDown(self):
        self.tmp.cleanup()

    def test_one_line_per_log_call(self):
        self.trace.log("fetch", "github.fetch_ci_log", input="fixture=x", output="ok")
        self.trace.log("classify", "classify.classify", input="log", decision="test failure")
        records = self.trace.read_back()
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["step"], "fetch")
        self.assertEqual(records[1]["tool"], "classify.classify")

    def test_append_only(self):
        self.trace.log("fetch", "github.fetch_ci_log", input="a")
        first = self.trace.jsonl_path.read_text(encoding="utf-8")
        self.trace.log("classify", "classify.classify", input="b")
        second = self.trace.jsonl_path.read_text(encoding="utf-8")
        self.assertTrue(second.startswith(first))
        self.assertEqual(len(second.strip().splitlines()), 2)

    def test_secrets_redacted_before_writing(self):
        self.trace.log("fetch", "github.fetch_ci_log",
                       input=f"token {FAKE_GHP}", output=f"got {FAKE_GHP}")
        raw = self.trace.jsonl_path.read_text(encoding="utf-8")
        self.assertNotIn(FAKE_GHP, raw)
        self.assertIn("[REDACTED:github_classic_token]", raw)

    def test_records_are_valid_jsonl(self):
        self.trace.log("fetch", "github.fetch_ci_log", input="a", output="b")
        for line in self.trace.jsonl_path.read_text(encoding="utf-8").splitlines():
            json.loads(line)  # must not raise

    def test_summary_written(self):
        path = self.trace.write_summary({"Trigger": "x", "Decision": "stopped"})
        self.assertTrue(path.exists())
        text = path.read_text(encoding="utf-8")
        self.assertIn("## Trigger", text)
        self.assertIn("## Decision", text)

    def test_trace_files_named_by_stamp(self):
        self.assertEqual(self.trace.jsonl_path.name, "run-TESTSTAMP.jsonl")
        self.assertEqual(self.trace.summary_path.name, "run-TESTSTAMP.md")


if __name__ == "__main__":
    unittest.main()
