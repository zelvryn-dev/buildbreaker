"""main.py — CLI entry for BuildBreaker.

Usage (mock mode — the default, zero keys, zero cost):

    python3 -m src.main --mock --fixture test-failure
    python3 -m src.main --mock --fixture lint
    python3 -m src.main --mock --fixture injection

    # Kill switch demo: stop a run before its next tool call.
    touch KILL && python3 -m src.main --mock --fixture test-failure
    AGENTWARE_KILL=1 python3 -m src.main --mock --fixture test-failure
    python3 -m src.main --mock --fixture test-failure --kill

Exit codes: 0 = run completed (DRAFT PR opened, or stopped cleanly with a
comment); 3 = stopped by the kill switch; 1 = error (bad args, missing
fixture, unexpected failure). Every run leaves a trace in traces/.

Real mode (--repo owner/test-repo --pr N) is not wired to the network in
this build — see src/tools/github.py. It exits with an error rather than
silently faking a fetch.
"""

from __future__ import annotations

import argparse
import sys
import tomllib
from pathlib import Path

# Allow running as `python3 -m src.main` from the repo root, and as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.agent import BuildBreaker  # noqa: E402


def load_config(repo_root: Path) -> dict:
    """Read .agentware.toml (stdlib tomllib). Defaults if the file is absent."""
    defaults = {
        "mock": True,
        "max_tool_calls": 25,
        "max_run_minutes": 10,
        "max_writes_per_run": 1,
        "allowed_writes": ["draft_pr", "pr_comment"],
        "trace_dir": "traces",
    }
    toml_path = repo_root / ".agentware.toml"
    if not toml_path.exists():
        return defaults
    data = tomllib.loads(toml_path.read_text(encoding="utf-8"))
    run = data.get("run", {})
    tools = data.get("tools", {})
    trace = data.get("trace", {})
    defaults.update({
        "mock": run.get("mock", defaults["mock"]),
        "max_tool_calls": run.get("max_tool_calls", defaults["max_tool_calls"]),
        "max_run_minutes": run.get("max_run_minutes", defaults["max_run_minutes"]),
        "max_writes_per_run": tools.get("max_writes_per_run", defaults["max_writes_per_run"]),
        "allowed_writes": tools.get("allowed_writes", defaults["allowed_writes"]),
        "trace_dir": trace.get("dir", defaults["trace_dir"]),
    })
    return defaults


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="buildbreaker",
        description="BuildBreaker — the failed-CI first responder (mock mode by default).",
    )
    parser.add_argument("--mock", action="store_true", default=True,
                        help="mock mode: fixtures on disk, zero keys, zero cost (default)")
    parser.add_argument("--fixture", default="test-failure",
                        help="fixture name, filename, or path (default: test-failure)")
    parser.add_argument("--repo", help="real mode: owner/repo (not wired in this build)")
    parser.add_argument("--pr", type=int, help="real mode: PR number")
    parser.add_argument("--kill", action="store_true",
                        help="trigger the kill switch for this run")
    parser.add_argument("--run-dir", default=".",
                        help="run directory — the KILL file is checked here (default: .)")
    parser.add_argument("--max-tool-calls", type=int, default=None,
                        help="override the tool-call budget")
    parser.add_argument("--max-run-minutes", type=float, default=None,
                        help="override the run time budget (minutes)")
    args = parser.parse_args(argv)

    repo_root = Path(__file__).resolve().parent.parent
    config = load_config(repo_root)

    if args.repo or args.pr:
        print("Real mode is not wired in this build: it needs a GitHub token "
              "for a TEST repo. Run in mock mode instead:\n"
              "  python3 -m src.main --mock --fixture test-failure",
              file=sys.stderr)
        return 1

    agent = BuildBreaker(
        fixture=args.fixture,
        fixtures_dir=repo_root / "tests" / "fixtures",
        trace_dir=repo_root / config["trace_dir"],
        run_dir=args.run_dir,
        max_tool_calls=args.max_tool_calls or config["max_tool_calls"],
        max_run_minutes=args.max_run_minutes or config["max_run_minutes"],
        cli_kill=args.kill,
    )
    result = agent.run()

    print(agent.monitor.render())
    print()
    print(f"Outcome      : {result.outcome}")
    if result.classification:
        c = result.classification
        print(f"Failure      : {c['class']} ({c['confidence']}) — {c['file']}:{c['line']}")
    if result.reproduction:
        print(f"Reproduction : {result.reproduction['status']}")
    if result.write:
        print(f"Write        : {result.write['kind']} — {result.write.get('title', '')}")
    if result.stop_reason:
        print(f"Stop reason  : {result.stop_reason}")
    print(f"Trace        : {result.trace_path}")
    print(f"Summary      : {result.summary_path}")

    if result.outcome == "killed":
        return 3
    if result.outcome == "error":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
