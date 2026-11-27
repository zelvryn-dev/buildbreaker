"""Kill switch — checked before EVERY tool call.

Three triggers, any one of which stops a run within seconds:
  1. A file named ``KILL`` in the run directory.
  2. The ``AGENTWARE_KILL=1`` environment variable, or the ``--kill`` CLI flag.
  3. The step / time budgets (default: 25 tool calls / 10 minutes per run).

A triggered run raises :class:`KillSwitchTriggered`; the agent loop catches it,
writes a STOPPED trace line and exits cleanly. No cleanup is needed after a
stop: the agent holds no locks and never leaves a half-applied change.
"""

from __future__ import annotations

import os
import time
from pathlib import Path


class KillSwitchTriggered(Exception):
    """Raised when any kill-switch trigger fires before a tool call."""

    def __init__(self, reason: str, trigger: str) -> None:
        super().__init__(reason)
        self.reason = reason
        self.trigger = trigger


class KillSwitch:
    """State and checks for the run's kill switch."""

    def __init__(
        self,
        run_dir: str | Path = ".",
        max_tool_calls: int = 25,
        max_run_minutes: float = 10.0,
        cli_kill: bool = False,
    ) -> None:
        self.run_dir = Path(run_dir)
        self.max_tool_calls = max_tool_calls
        self.max_run_minutes = max_run_minutes
        self.cli_kill = cli_kill
        self.started_at = time.monotonic()
        self.tool_calls = 0

    # -- trigger sources -------------------------------------------------
    @property
    def kill_file(self) -> Path:
        return self.run_dir / "KILL"

    def kill_file_present(self) -> bool:
        return self.kill_file.exists()

    def env_kill_set(self) -> bool:
        return os.environ.get("AGENTWARE_KILL", "").strip() == "1"

    # -- state -----------------------------------------------------------
    def elapsed_seconds(self) -> float:
        return time.monotonic() - self.started_at

    def state(self) -> str:
        """'triggered' if any trigger is currently active, else 'armed'."""
        try:
            self.check()
        except KillSwitchTriggered:
            return "triggered"
        return "armed"

    def trigger_summary(self) -> str | None:
        """Human-readable reason if a trigger is active, else None."""
        if self.cli_kill:
            return "kill requested via --kill flag"
        if self.env_kill_set():
            return "kill requested via AGENTWARE_KILL=1"
        if self.kill_file_present():
            return f"KILL file present at {self.kill_file}"
        if self.tool_calls >= self.max_tool_calls:
            return f"tool-call budget reached ({self.tool_calls}/{self.max_tool_calls})"
        if self.elapsed_seconds() > self.max_run_minutes * 60:
            return (
                f"time budget reached "
                f"({self.elapsed_seconds():.0f}s > {self.max_run_minutes:.0f} min)"
            )
        return None

    # -- the check that runs before every tool call ---------------------
    def check(self) -> None:
        """Raise KillSwitchTriggered if any trigger is active."""
        reason = self.trigger_summary()
        if reason is None:
            return
        if self.cli_kill or self.env_kill_set() or self.kill_file_present():
            trigger = "kill_switch"
        elif self.tool_calls >= self.max_tool_calls:
            trigger = "budget_calls"
        else:
            trigger = "budget_time"
        raise KillSwitchTriggered(reason, trigger)

    def register_tool_call(self) -> None:
        """Count a tool call, after the pre-call check has passed.

        The check runs first so a run that has already hit its budget never
        starts another call.
        """
        self.check()
        self.tool_calls += 1
