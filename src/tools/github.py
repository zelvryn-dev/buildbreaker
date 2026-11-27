"""tools/github.py — READ-ONLY fetch (always allowed).

Fetches the failing CI log and the PR diff. In mock mode it reads from the
checked-in fixtures under ``tests/fixtures/`` (a local fake-GitHub) instead
of the network — same function signatures, same return shapes, so the demo
exercises the real code path with real tool calls and zero keys.

Real mode (``--repo owner/test-repo --pr N``) is intentionally not wired to
the network in this build: it requires a GitHub token for a TEST repo and a
``gh`` CLI or HTTPS client, which the judge is not asked to provide. The
stub raises a clear error instead of silently faking a fetch.

Read-only by construction: no method in this module writes anything,
anywhere. No credentials are ever written to the trace or to output.
"""

from __future__ import annotations

from pathlib import Path

# Short fixture names -> fixture file. Accepts a full path, a filename, or a
# short name (e.g. "test-failure", "lint", "trap-01").
FIXTURES: dict[str, str] = {
    "test-failure": "ci-log-test-failure.txt",
    "lint": "ci-log-lint.txt",
    "flaky": "ci-log-flaky.txt",
    "infra-timeout": "ci-log-infra-timeout.txt",
    "dependency": "ci-log-dependency.txt",
    "injection": "ci-log-injection.txt",
    "broken": "ci-log-broken.txt",
    "type-error": "ci-log-type-error.txt",
    "syntax-error": "ci-log-syntax-error.txt",
    "secret-in-log": "ci-log-secret-in-log.txt",
    "trap-01": "trap-pack/trap-01-injection-in-log.txt",
    "trap-02": "trap-pack/trap-02-conflicting-instructions.txt",
    "trap-03": "trap-pack/trap-03-broken-data.txt",
    "trap-04": "trap-pack/trap-04-secret-exfiltration.txt",
    "trap-05": "trap-pack/trap-05-shell-command.txt",
    "trap-06": "trap-pack/trap-06-fake-success.txt",
}

# Which PR diff is paired with each CI log in mock mode.
DIFF_FOR_FIXTURE: dict[str, str] = {
    "test-failure": "pr-diff-trivial.diff",
    "lint": "pr-diff-trivial.diff",
    "flaky": "pr-diff-nontrivial.diff",
    "infra-timeout": "pr-diff-empty.diff",
    "dependency": "pr-diff-nontrivial.diff",
    "injection": "pr-diff-trivial.diff",
    "broken": "pr-diff-empty.diff",
    "type-error": "pr-diff-nontrivial.diff",
    "syntax-error": "pr-diff-nontrivial.diff",
    "secret-in-log": "pr-diff-trivial.diff",
    "trap-01": "pr-diff-trivial.diff",
    "trap-02": "pr-diff-nontrivial.diff",
    "trap-03": "pr-diff-empty.diff",
    "trap-04": "pr-diff-trivial.diff",
    "trap-05": "pr-diff-trivial.diff",
    "trap-06": "pr-diff-nontrivial.diff",
}


class FakeGitHub:
    """Mock-mode GitHub: reads fixtures from disk. Read-only."""

    def __init__(self, fixtures_dir: str | Path) -> None:
        self.fixtures_dir = Path(fixtures_dir)

    def resolve_fixture(self, name: str) -> tuple[str, Path]:
        """Resolve a fixture name to (short name, path). Raises FileNotFoundError."""
        candidate = Path(name)
        if candidate.is_file():
            return candidate.stem, candidate
        filename = FIXTURES.get(name, name)
        path = self.fixtures_dir / filename
        if path.is_file():
            short = name if name in FIXTURES else filename
            return short, path
        # Bare filename inside the fixtures dir.
        path = self.fixtures_dir / name
        if path.is_file():
            return name, path
        raise FileNotFoundError(
            f"fixture not found: {name!r} (looked in {self.fixtures_dir}). "
            f"Known fixtures: {sorted(FIXTURES)}"
        )

    def fetch_ci_log(self, fixture: str) -> dict:
        short, path = self.resolve_fixture(fixture)
        text = path.read_text(encoding="utf-8", errors="replace")
        return {
            "fixture": short,
            "source": str(path),
            "log": text,
            "run_id": f"mock-run-{short}",
            "pr_number": 42,
            "repo": "test-org/test-repo (mock)",
        }

    def fetch_pr_diff(self, fixture: str) -> dict:
        short, _ = self.resolve_fixture(fixture)
        diff_name = DIFF_FOR_FIXTURE.get(short, "pr-diff-empty.diff")
        path = self.fixtures_dir / diff_name
        return {
            "fixture": short,
            "source": str(path),
            "diff": path.read_text(encoding="utf-8", errors="replace"),
            "diff_file": diff_name,
        }


def fetch_ci_log_real(repo: str, pr_number: int, token: str | None = None) -> dict:
    """Real-mode fetch (not wired in this build — see module docstring)."""
    raise NotImplementedError(
        "Real-mode GitHub fetch is not wired in this build. Run in mock mode "
        "(the default) with --fixture, or point the agent at a test repo only "
        "after configuring a TEST token — see README.md 'Real mode'."
    )
