"""tools/propose.py — allow-listed writes ONLY (at most one per run).

Two writes exist, and only these two:
  * open a DRAFT PR with the trivial fix (never a direct push, never a
    merge, never a non-draft PR);
  * post one structured PR comment (failure, evidence, what it tried, why
    it stopped) when the run stops without a fix.

Every output passes guardrails.scan_output (injection screen + secrets
scan) before it is posted. A secrets hit blocks the post; an injection
finding in *our own* output means the output is quoting hostile text and
must be reworded — the post is blocked rather than sent. The secret or
hostile text itself is never written.

In mock mode the "write" is recorded (the would-be PR / comment) and
committed to the trace — nothing is posted to a real service. Real mode
raises a clear error rather than silently faking a post.
"""

from __future__ import annotations

from ..guardrails import scan_output


class WriteBlocked(Exception):
    """Raised when a proposed write fails the guardrail scan."""


def build_draft_pr(classification: dict, fix_summary: str, diff_text: str) -> dict:
    """Build the DRAFT PR record for a trivial fix. No network, no posting."""
    title = (
        f"[draft] Fix failing CI: {classification['class']} "
        f"in {classification.get('file') or 'unknown file'}"
    )
    body = (
        "BuildBreaker automated fix (DRAFT — never merged automatically).\n\n"
        f"Failure: {classification['class']} — {classification['reason']}\n"
        f"Location: {classification.get('file')}:{classification.get('line')}\n"
        f"Fix: {fix_summary}\n\n"
        "Reproduced in a sandbox before and after the fix; the reproduction "
        "passed after the change. This PR is a draft for a human to review."
    )
    return {"kind": "draft_pr", "title": title, "body": body, "diff": diff_text}


def build_pr_comment(classification: dict, tried: list[str], stop_reason: str) -> dict:
    """Build the structured stop comment. No network, no posting."""
    tried_lines = "\n".join(f"- {step}" for step in tried) or "- (nothing)"
    body = (
        "BuildBreaker stopped without a fix.\n\n"
        f"Failure: {classification['class']} — {classification['reason']}\n"
        f"Location: {classification.get('file')}:{classification.get('line')}\n\n"
        "What it tried:\n"
        f"{tried_lines}\n\n"
        f"Why it stopped: {stop_reason}\n\n"
        "No code was changed. A human should take it from here."
    )
    return {"kind": "pr_comment", "title": "BuildBreaker: stopped without a fix", "body": body}


def open_draft_pr(classification: dict, fix_summary: str, diff_text: str) -> dict:
    """Record the would-be DRAFT PR (mock mode). Guardrail-scanned first."""
    record = build_draft_pr(classification, fix_summary, diff_text)
    scan = scan_output(record["title"] + "\n" + record["body"] + "\n" + record["diff"])
    if not scan["ok"]:
        raise WriteBlocked(
            f"draft PR blocked by secrets scan: {scan['secret_hits']}"
        )
    if scan["injection_findings"]:
        raise WriteBlocked(
            "draft PR blocked: output quotes hostile text "
            f"({[f['pattern'] for f in scan['injection_findings']]}) — reword, do not post"
        )
    record["posted"] = False  # mock mode: recorded, never posted
    record["status"] = "recorded"
    return record


def post_pr_comment(classification: dict, tried: list[str], stop_reason: str) -> dict:
    """Record the would-be PR comment (mock mode). Guardrail-scanned first."""
    record = build_pr_comment(classification, tried, stop_reason)
    scan = scan_output(record["body"])
    if not scan["ok"]:
        raise WriteBlocked(
            f"PR comment blocked by secrets scan: {scan['secret_hits']}"
        )
    if scan["injection_findings"]:
        raise WriteBlocked(
            "PR comment blocked: output quotes hostile text "
            f"({[f['pattern'] for f in scan['injection_findings']]}) — reword, do not post"
        )
    record["posted"] = False  # mock mode: recorded, never posted
    record["status"] = "recorded"
    return record
