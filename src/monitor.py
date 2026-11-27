"""Live monitoring — one-page run status, derived from the trace.

While a run is in progress, a judge can watch: current step, current tool,
elapsed time, tool-call count vs budget, and kill-switch state (armed /
triggered). The status is derived from the same trace the run writes, so it
cannot disagree with it.
"""

from __future__ import annotations

from .killswitch import KillSwitch


class Monitor:
    """Tracks a run's live state and renders it as one page of text."""

    def __init__(self, kill_switch: KillSwitch) -> None:
        self.kill_switch = kill_switch
        self.step = "start"
        self.tool = "-"
        self.last_decision = "-"

    def update(self, step: str, tool: str, decision: str = "") -> None:
        self.step = step
        self.tool = tool
        if decision:
            self.last_decision = decision

    def status_line(self) -> str:
        ks = self.kill_switch.state()
        elapsed = self.kill_switch.elapsed_seconds()
        return (
            f"[{elapsed:6.1f}s] step={self.step} tool={self.tool} "
            f"calls={self.kill_switch.tool_calls}/{self.kill_switch.max_tool_calls} "
            f"kill={ks} last={self.last_decision}"
        )

    def render(self) -> str:
        ks = self.kill_switch.state()
        elapsed = self.kill_switch.elapsed_seconds()
        lines = [
            "BuildBreaker — live run status",
            f"  step          : {self.step}",
            f"  tool          : {self.tool}",
            f"  elapsed       : {elapsed:.1f}s / {self.kill_switch.max_run_minutes:.0f} min budget",
            f"  tool calls    : {self.kill_switch.tool_calls}/{self.kill_switch.max_tool_calls}",
            f"  kill switch   : {ks}",
            f"  last decision : {self.last_decision}",
        ]
        return "\n".join(lines)
