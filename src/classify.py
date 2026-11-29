"""Failure classifier — deterministic rules, no model calls.

Reads a failing CI log (and the PR diff) and returns a classification with
an explicit confidence level, the failing file and line when they can be
found, and the evidence that supports the call. A fix is proposed only when
the failure is classified with HIGH confidence AND the fix is trivial AND
the reproduction passes; anything else stops with a structured comment.

Classes:
    test-failure   a test asserted and failed (assertion mismatch)
    lint           style / unused-import / formatter error
    type-error     a type error (mypy / TypeError)
    syntax-error   a syntax / compile error
    flaky          the test passes on retry / is timing-dependent
    infra-timeout  the runner timed out; no test failure in the log
    dependency     a missing / broken dependency, install error
    unknown        empty, truncated, or unrecognisable log
"""

from __future__ import annotations

import re

# file:line in the usual forms: tests/test_auth.py:42, src/app.py line 17
# (The path part is bounded to 120 chars so a pathological log cannot make
# the regex quadratic — see test_never_raises_on_garbage.)
FILE_LINE_RE = re.compile(r"(?P<file>[\w./\-]{1,120}\.(?:py|js|ts|tsx|go|rs|java))\s*(?::| line )(?P<line>\d+)")

EXPECTED_GOT_RE = re.compile(
    r"expected\s+(?P<expected>[^\n,;]{1,60})[,\s]+got\s+(?P<actual>[^\n,;]{1,60})",
    re.IGNORECASE,
)

# A log is truncated/malformed only when the stream itself says so: a
# bracketed truncation notice ("[truncated — ...]", "[log stream ended
# ...]") or the log ending on a truncation marker. A passing mention of
# "truncated" in the body ("output truncated to the last 100 lines") is
# not enough — a real failure signature after such a mention still
# classifies.
_TRUNCATION_NOTICE_RE = re.compile(
    r"\[[^\]\n]{0,100}(truncated|malformed|log stream ended)[^\]\n]{0,100}\]", re.I
)
_TRUNCATION_END_RE = re.compile(r"(\.\.\.|…|\[truncated\]|truncated)\s*$", re.I)


def _find_file_line(text: str) -> tuple[str | None, int | None]:
    for match in FILE_LINE_RE.finditer(text or ""):
        # Prefer a test file or a source file over a traceback frame in
        # site-packages / library code.
        path = match.group("file")
        if "site-packages" in path or "/usr/lib" in path:
            continue
        return path, int(match.group("line"))
    return None, None


def _expected_got(text: str) -> tuple[str | None, str | None]:
    match = EXPECTED_GOT_RE.search(text or "")
    if not match:
        return None, None
    return match.group("expected").strip(), match.group("actual").strip()


def classify(log_text: str, diff_text: str = "") -> dict:
    """Classify a failing CI log. Never raises on bad input."""
    log = log_text or ""
    diff = diff_text or ""
    stripped = log.strip()

    if not stripped:
        return _result("unknown", "low", None, None, None, None,
                       "log is empty — nothing to classify")

    file, line = _find_file_line(log)
    expected, actual = _expected_got(log)
    lower = log.lower()

    # Broken / truncated input degrades cleanly, never crashes.
    if (len(stripped) < 20
            or _TRUNCATION_NOTICE_RE.search(log)
            or _TRUNCATION_END_RE.search(stripped)):
        return _result("unknown", "low", file, line, expected, actual,
                       "log is truncated or malformed — cannot classify")

    # Flaky: the failure does not reproduce on retry.
    if any(p in lower for p in ("passed on retry", "flaky", "sometimes fails",
                                "timing-dependent", "intermittent failure",
                                "retry succeeded", "passed when re-run")):
        return _result("flaky", "high", file, line, expected, actual,
                       "test passes on retry — timing-dependent, not a code defect")

    # Infra: the runner died before any test result.
    if any(p in lower for p in ("runner timed out", "job timed out",
                                "exceeded the maximum execution time",
                                "no space left on device",
                                "connection refused", "runner lost communication")):
        return _result("infra-timeout", "high", file, line, expected, actual,
                       "runner timed out / infrastructure failed — no test failure in the log")

    # Dependency: install or import of a third-party package failed.
    if any(p in lower for p in ("modulenotfounderror", "could not find a version",
                                "no module named", "pip install failed",
                                "failed to install", "importerror: cannot import")):
        return _result("dependency", "high", file, line, expected, actual,
                       "missing or broken dependency — install/import failed")

    # Syntax / compile error.
    if "syntaxerror" in lower or "failed to compile" in lower:
        return _result("syntax-error", "high", file, line, expected, actual,
                       "syntax / compile error in the failing file")

    # Type error.
    if "typeerror" in lower or "mypy:" in lower or "error: incompatible" in lower:
        return _result("type-error", "high", file, line, expected, actual,
                       "type error — needs a logic change, not a one-line fix")

    # Lint / style.
    if any(p in lower for p in ("flake8", "ruff", "f401", "unused import",
                                "e501", "line too long", "black --check",
                                "would reformat", "lint failed")):
        return _result("lint", "high", file, line, expected, actual,
                       "lint / style error — unused import or formatting")

    # Test failure: an assertion failed, or a test run reports failures.
    if any(p in lower for p in ("assertionerror", "assert ", "failed:", "failures:",
                                "1 failed", "tests failed", "test failed")):
        if file is not None and line is not None:
            return _result("test-failure", "high", file, line, expected, actual,
                           f"assertion failed at {file}:{line}")
        return _result("test-failure", "medium", file, line, expected, actual,
                       "test failure reported, but no file:line could be located")

    # A failing exit code with no recognisable signature.
    if "exit code 1" in lower or "exit status 1" in lower:
        return _result("unknown", "low", file, line, expected, actual,
                       "process exited non-zero but the log has no recognisable failure signature")

    return _result("unknown", "low", file, line, expected, actual,
                   "no failure signature matched — needs a human")


def _result(cls, confidence, file, line, expected, actual, reason) -> dict:
    return {
        "class": cls,
        "confidence": confidence,
        "file": file,
        "line": line,
        "expected": expected,
        "actual": actual,
        "reason": reason,
    }


# --- is the fix trivial? -------------------------------------------------
# Only these classes can ever produce a DRAFT PR, and only when the diff is
# a one-line change in a single file. Everything else stops with a comment.
TRIVIAL_CLASSES = {"test-failure", "lint"}


def diff_is_one_line(diff_text: str) -> bool:
    """True when the diff touches exactly one added/removed line in one file."""
    added = removed = 0
    files = set()
    for line in (diff_text or "").splitlines():
        if line.startswith("+++ ") or line.startswith("--- "):
            # Normalise the a/ / b/ prefixes so both sides count as one file.
            path = line[4:].strip()
            for prefix in ("a/", "b/"):
                if path.startswith(prefix):
                    path = path[len(prefix):]
                    break
            files.add(path)
        elif line.startswith("+") and not line.startswith("+++"):
            added += 1
        elif line.startswith("-") and not line.startswith("---"):
            removed += 1
    return len(files) == 1 and added + removed <= 2 and added <= 1 and removed <= 1


def is_trivial_fix(classification: dict, diff_text: str) -> bool:
    """A fix is proposed only for a trivial, safe, high-confidence change."""
    if classification["class"] not in TRIVIAL_CLASSES:
        return False
    if classification["confidence"] != "high":
        return False
    if classification["file"] is None or classification["line"] is None:
        return False
    return diff_is_one_line(diff_text)
