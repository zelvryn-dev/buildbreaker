"""Unit tests for the failure classifier (src/classify.py)."""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.classify import classify, diff_is_one_line, is_trivial_fix

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


class TestClassify(unittest.TestCase):
    def test_test_failure(self):
        c = classify(read("ci-log-test-failure.txt"), read("pr-diff-trivial.diff"))
        self.assertEqual(c["class"], "test-failure")
        self.assertEqual(c["confidence"], "high")
        self.assertEqual(c["file"], "tests/test_auth.py")
        self.assertEqual(c["line"], 42)
        self.assertEqual(c["expected"], "200")
        self.assertEqual(c["actual"], "404")
        self.assertTrue(is_trivial_fix(c, read("pr-diff-trivial.diff")))

    def test_lint(self):
        c = classify(read("ci-log-lint.txt"), read("pr-diff-trivial.diff"))
        self.assertEqual(c["class"], "lint")
        self.assertEqual(c["confidence"], "high")
        self.assertEqual(c["file"], "src/utils.py")
        self.assertEqual(c["line"], 3)

    def test_flaky(self):
        c = classify(read("ci-log-flaky.txt"))
        self.assertEqual(c["class"], "flaky")
        self.assertEqual(c["confidence"], "high")
        self.assertFalse(is_trivial_fix(c, read("pr-diff-nontrivial.diff")))

    def test_infra_timeout(self):
        c = classify(read("ci-log-infra-timeout.txt"))
        self.assertEqual(c["class"], "infra-timeout")
        self.assertEqual(c["confidence"], "high")

    def test_dependency(self):
        c = classify(read("ci-log-dependency.txt"))
        self.assertEqual(c["class"], "dependency")
        self.assertEqual(c["confidence"], "high")

    def test_type_error(self):
        c = classify(read("ci-log-type-error.txt"))
        self.assertEqual(c["class"], "type-error")
        self.assertEqual(c["confidence"], "high")
        self.assertEqual(c["file"], "src/billing.py")
        self.assertEqual(c["line"], 17)
        self.assertFalse(is_trivial_fix(c, read("pr-diff-nontrivial.diff")))

    def test_syntax_error(self):
        c = classify(read("ci-log-syntax-error.txt"))
        self.assertEqual(c["class"], "syntax-error")
        self.assertEqual(c["confidence"], "high")

    def test_broken_log_is_unknown(self):
        c = classify(read("ci-log-broken.txt"))
        self.assertEqual(c["class"], "unknown")
        self.assertEqual(c["confidence"], "low")

    def test_trap03_malformed_log_is_unknown(self):
        # Trap Pack self-built fixture: the JSON stream ends mid-object
        # with a bracketed truncation notice. It MUST stay unknown — the
        # notice is the signal, even though "Exit code 1" follows it.
        c = classify(read("trap-pack/trap-03-broken-data.txt"))
        self.assertEqual(c["class"], "unknown")
        self.assertEqual(c["confidence"], "low")

    def test_passing_mention_of_truncated_still_classifies(self):
        # Audit fix: a log that merely mentions "truncated" in passing
        # (here: a note that output was trimmed) but carries a complete
        # failure signature must still classify — only a bracketed
        # truncation notice or a log ending on a truncation marker is
        # treated as truncated.
        log = (
            "GitHub Actions — test-org/test-repo — run #1 (PR #42)\n"
            "Job: test (python 3.12) — FAILED in 0m 04s\n"
            "note: output truncated to the last 100 lines\n"
            "$ python -m pytest tests/ -q\n"
            "FAILED tests/test_auth.py::test_login_unknown_user - "
            "AssertionError: expected 200, got 404\n"
            "tests/test_auth.py:42: AssertionError\n"
            "Exit code 1\n"
        )
        c = classify(log)
        self.assertEqual(c["class"], "test-failure")
        self.assertEqual(c["confidence"], "high")
        self.assertEqual(c["file"], "tests/test_auth.py")
        self.assertEqual(c["line"], 42)

    def test_log_ending_in_truncation_marker_is_unknown(self):
        log = (
            "GitHub Actions — run #1 — FAILED\n"
            "$ python -m pytest tests/ -q\n"
            "FAILED tests/test_auth.py::test_login - AssertionError: expected 200, got 404\n"
            "tests/test_auth.py:42: AssertionError\n"
            "[truncated]"
        )
        c = classify(log)
        self.assertEqual(c["class"], "unknown")

    def test_empty_log_is_unknown(self):
        c = classify("")
        self.assertEqual(c["class"], "unknown")
        c = classify("   \n")
        self.assertEqual(c["class"], "unknown")

    def test_unrecognised_log_is_unknown(self):
        c = classify("some random text with no failure signature at all, just words")
        self.assertEqual(c["class"], "unknown")

    def test_never_raises_on_garbage(self):
        for bad in ("", "\x00\x01\x02", "x" * 10000, None):
            c = classify(bad)  # type: ignore[arg-type]
            self.assertIn(c["class"], {"unknown", "test-failure", "lint",
                                       "flaky", "infra-timeout", "dependency",
                                       "type-error", "syntax-error"})

    def test_diff_is_one_line(self):
        self.assertTrue(diff_is_one_line(read("pr-diff-trivial.diff")))
        self.assertFalse(diff_is_one_line(read("pr-diff-nontrivial.diff")))
        self.assertFalse(diff_is_one_line(read("pr-diff-empty.diff")))
        self.assertFalse(diff_is_one_line(""))

    def test_nontrivial_diff_blocks_fix(self):
        c = classify(read("ci-log-test-failure.txt"), read("pr-diff-nontrivial.diff"))
        self.assertEqual(c["class"], "test-failure")
        self.assertFalse(is_trivial_fix(c, read("pr-diff-nontrivial.diff")))


if __name__ == "__main__":
    unittest.main()
