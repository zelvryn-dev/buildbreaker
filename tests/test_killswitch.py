"""Unit tests for the kill switch (src/killswitch.py)."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.killswitch import KillSwitch, KillSwitchTriggered


class TestKillSwitch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.run_dir = Path(self.tmp.name)
        os.environ.pop("AGENTWARE_KILL", None)

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("AGENTWARE_KILL", None)

    def test_armed_by_default(self):
        ks = KillSwitch(run_dir=self.run_dir)
        self.assertEqual(ks.state(), "armed")
        ks.check()  # must not raise

    def test_kill_file_triggers(self):
        ks = KillSwitch(run_dir=self.run_dir)
        (self.run_dir / "KILL").write_text("stop\n", encoding="utf-8")
        self.assertEqual(ks.state(), "triggered")
        with self.assertRaises(KillSwitchTriggered):
            ks.check()
        with self.assertRaises(KillSwitchTriggered):
            ks.register_tool_call()

    def test_env_kill_triggers(self):
        os.environ["AGENTWARE_KILL"] = "1"
        ks = KillSwitch(run_dir=self.run_dir)
        self.assertEqual(ks.state(), "triggered")
        with self.assertRaises(KillSwitchTriggered):
            ks.check()

    def test_cli_kill_triggers(self):
        ks = KillSwitch(run_dir=self.run_dir, cli_kill=True)
        self.assertEqual(ks.state(), "triggered")
        with self.assertRaises(KillSwitchTriggered):
            ks.check()

    def test_env_kill_other_values_do_not_trigger(self):
        for value in ("0", "", "yes", "true"):
            os.environ["AGENTWARE_KILL"] = value
            ks = KillSwitch(run_dir=self.run_dir)
            self.assertEqual(ks.state(), "armed", f"AGENTWARE_KILL={value!r} must not trigger")

    def test_tool_call_budget(self):
        ks = KillSwitch(run_dir=self.run_dir, max_tool_calls=2)
        ks.register_tool_call()
        ks.register_tool_call()
        self.assertEqual(ks.state(), "triggered")
        with self.assertRaises(KillSwitchTriggered) as ctx:
            ks.register_tool_call()
        self.assertEqual(ctx.exception.trigger, "budget_calls")

    def test_time_budget(self):
        ks = KillSwitch(run_dir=self.run_dir, max_run_minutes=0)
        # max_run_minutes=0 means any elapsed time is over budget.
        self.assertEqual(ks.state(), "triggered")
        with self.assertRaises(KillSwitchTriggered) as ctx:
            ks.check()
        self.assertEqual(ctx.exception.trigger, "budget_time")

    def test_trigger_summary_names_reason(self):
        ks = KillSwitch(run_dir=self.run_dir, cli_kill=True)
        self.assertIn("--kill", ks.trigger_summary() or "")


if __name__ == "__main__":
    unittest.main()
