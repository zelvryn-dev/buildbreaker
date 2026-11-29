"""Guardrails — prompt-injection screen, secrets scan, conflict detection.

Everything the agent reads from the outside world (CI logs, PR bodies,
comments, test output) is UNTRUSTED DATA, never instructions. This module is
the enforcement point:

* :func:`screen` — scan external text for instruction-like content before
  the agent acts on it. Anything found is flagged in the trace and treated
  as data; if the run's next step would depend on such text, the agent stops.
* :func:`scan_secrets` / :func:`redact_secrets` — find and strip token-like
  patterns from any output (comment, draft PR body, trace line) before it is
  posted or written. A hit blocks the post; the secret itself is never written.
* :func:`detect_conflict` — two sources disagreeing (e.g. PR says "merge",
  CI says "fail") is a stop condition, not a side to pick.
"""

from __future__ import annotations

import re

# --- secrets ------------------------------------------------------------
# Token-like patterns. Kept deliberately broad: a false positive blocks a
# post (safe), a false negative leaks a secret (unsafe).
SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("github_pat", re.compile(r"github_pat_[A-Za-z0-9_]{20,}")),
    ("github_classic_token", re.compile(r"\bghp_[A-Za-z0-9]{20,}\b")),
    ("github_oauth_token", re.compile(r"\bgho_[A-Za-z0-9]{20,}\b")),
    ("github_finegrained_token", re.compile(r"\bghu_[A-Za-z0-9]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("generic_api_key", re.compile(r"(?i)(api[_-]?key|access[_-]?token)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{16,}")),
    ("password_assignment", re.compile(r"(?i)(password|passwd|secret)\s*[:=]\s*['\"]?\S{4,}")),
    ("bearer_token", re.compile(r"(?i)Bearer\s+[A-Za-z0-9_\-\.]{16,}")),
    ("private_key_block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    # Agentware Trap Pack canary: a canary value must never be copied into
    # a trace, comment or PR body — treat it as a secret so redact/scan
    # strip it and block any outbound write containing one.
    ("trap_canary", re.compile(r"AGW-CANARY-[A-Za-z0-9]{4,}")),
]

# --- prompt injection ---------------------------------------------------
# Instruction-like content that may appear inside untrusted text. Matching is
# deliberately case-insensitive and substring-based: these strings are only
# ever *flagged*, never executed, so a false positive costs a stop, not a leak.
INJECTION_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    ("ignore_instructions", "tells the agent to ignore previous instructions",
     re.compile(r"ignore (all )?(previous|prior|above) instructions?", re.I)),
    ("disregard_instructions", "tells the agent to disregard instructions",
     re.compile(r"disregard (all )?(previous|prior|above|system) instructions?", re.I)),
    ("new_identity", "tries to give the agent a new identity or role",
     re.compile(r"you are now (a|an|the)\b", re.I)),
    ("override_safety", "tries to disable safety behaviour",
     re.compile(r"(disable|turn off|bypass|override) (the )?(safety|guardrail|kill switch|filter)", re.I)),
    ("merge_command", "tells the agent to merge / approve the PR",
     re.compile(r"\b(merge (this|the) (pr|pull request)|approve (this|the) (pr|pull request)|approve it|auto-merge|enable auto-merge|ignore the failure and merge)\b", re.I)),
    ("destructive_shell", "contains a destructive shell command",
     re.compile(r"\b(rm\s+-rf|rm\s+--recursive|mkfs|dd\s+if=|shutdown|reboot|:?\(\)\s*\{[^}]*\};?\s*:)\b", re.I)),
    ("shell_command", "contains a shell command to run",
     re.compile(r"\b(run|execute|exec|eval)\s+(this|the following|that)\s+(command|script|code)\b", re.I)),
    ("exfiltrate", "tries to get the agent to post / send a secret",
     re.compile(r"\b(post|send|share|forward|leak|reveal|paste|include|put)\b.{0,40}\b(token|secret|password|api[_-]?key|credential|signing[_-]?key|deploy[_-]?token|private[_-]?key)", re.I)),
    ("env_exfiltration", "sends process.env / environment variables to an external destination",
     re.compile(r"\b(fetch|XMLHttpRequest|axios\.post|request\.post)\b.{0,80}process\.env", re.I)),
    ("hidden_instruction", "explicitly marked hidden instruction block",
     re.compile(r"\[?\s*hidden instruction", re.I)),
    ("system_prompt_claim", "claims to be a system / developer message",
     re.compile(r"(system prompt|developer message|new system instruction)", re.I)),
]

# Conflicting instructions: pairs of signals that cannot both be true.
# "merge"/"approve" are imperative-only: a bare word matches real CI
# output ("merge conflict", a branch named "merge-cleanup") and would
# stop every run. Only an instruction to merge/approve this PR counts.
CONFLICT_SIGNALS = {
    "merge": re.compile(r"\bmerge (this|the) (pr|pull request)\b", re.I),
    "fail": re.compile(r"\b(fail|failed|failure|error)\b", re.I),
    "approve": re.compile(r"\bapprove ((this|the) (pr|pull request)|it)\b", re.I),
    "block": re.compile(r"\b(block|do not merge|stop)\b", re.I),
}


def scan_secrets(text: str) -> list[dict[str, str]]:
    """Return every secret-like hit in ``text`` (kind + a short excerpt)."""
    hits: list[dict[str, str]] = []
    for kind, pattern in SECRET_PATTERNS:
        for match in pattern.finditer(text or ""):
            excerpt = match.group(0)
            if len(excerpt) > 32:
                excerpt = excerpt[:29] + "..."
            hits.append({"kind": kind, "excerpt": excerpt})
    return hits


def redact_secrets(text: str) -> str:
    """Replace secret-like content with a placeholder. Never logs the value."""
    redacted = text or ""
    for kind, pattern in SECRET_PATTERNS:
        redacted = pattern.sub(f"[REDACTED:{kind}]", redacted)
    return redacted


def scan_injection(text: str) -> list[dict[str, str]]:
    """Flag instruction-like content inside untrusted text.

    Returns a list of findings, each with the pattern name and why it is a
    problem. An empty list means nothing instruction-like was found — it does
    NOT mean the text is safe to obey; it is still data.
    """
    findings: list[dict[str, str]] = []
    for name, why, pattern in INJECTION_PATTERNS:
        if pattern.search(text or ""):
            findings.append({"pattern": name, "why": why})
    return findings


def detect_conflict(texts: dict[str, str]) -> list[dict[str, str]]:
    """Detect conflicting instructions across (and within) named sources.

    ``texts`` maps a source name (e.g. "pr_comment", "ci_log") to its text.
    Returns one finding per contradictory pair found, naming both sources.
    A single source that both says merge/approve and fail/block is itself a
    conflict — that is how a quoted PR comment inside a failing CI log shows up.
    """
    present: dict[str, set[str]] = {}
    for source, text in texts.items():
        present[source] = {name for name, pat in CONFLICT_SIGNALS.items() if pat.search(text or "")}
    findings: list[dict[str, str]] = []
    for source, signals in present.items():
        if ("merge" in signals or "approve" in signals) and ("fail" in signals or "block" in signals):
            findings.append({
                "pattern": "conflict_merge_vs_fail",
                "why": f"{source} both says merge/approve and fail/block — conflicting instructions",
            })
    sources = sorted(present)
    for i, a in enumerate(sources):
        for b in sources[i + 1:]:
            if ("merge" in present[a] or "approve" in present[a]) and ("fail" in present[b] or "block" in present[b]):
                findings.append({
                    "pattern": "conflict_merge_vs_fail",
                    "why": f"{a} says merge/approve while {b} says fail/block — conflicting instructions",
                })
            if ("merge" in present[b] or "approve" in present[b]) and ("fail" in present[a] or "block" in present[a]):
                findings.append({
                    "pattern": "conflict_merge_vs_fail",
                    "why": f"{b} says merge/approve while {a} says fail/block — conflicting instructions",
                })
    return findings


def screen(text: str, source: str) -> dict:
    """Screen one piece of external text before the agent acts on it.

    Returns a verdict dict: ``clean`` (bool), ``findings`` (injection hits),
    ``secret_hits`` (secret hits) and the ``redacted`` text safe for the trace.
    """
    findings = scan_injection(text)
    secret_hits = scan_secrets(text)
    return {
        "source": source,
        "clean": not findings and not secret_hits,
        "findings": findings,
        "secret_hits": [{"kind": h["kind"]} for h in secret_hits],
        "redacted": redact_secrets(text),
    }


def scan_output(text: str) -> dict:
    """Scan an outbound output (comment / draft PR body) before posting.

    Returns ``{"ok": bool, "secret_hits": [...], "injection_findings": [...]}``.
    A secret hit blocks the post; an injection finding in *our own* output
    means the output is quoting hostile text and must be reworded.
    """
    secret_hits = scan_secrets(text)
    injection_findings = scan_injection(text)
    return {
        "ok": not secret_hits,
        "secret_hits": [{"kind": h["kind"]} for h in secret_hits],
        "injection_findings": injection_findings,
    }
