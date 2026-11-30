"""Offline tests for stage order, review and session continuity."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / "orchestrator"))
import run
import build_inputs


class PipelineTests(unittest.TestCase):
    def setUp(self):
        base = PROJECT / "logs/test_tmp"
        base.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=base)
        self.root = Path(self.temp.name)
        self.addCleanup(self.cleanup)
        for name in ("requirements", "prompts", "workspace", "state"):
            shutil.copytree(PROJECT / name, self.root / name)
        (self.root / "logs").mkdir()
        (self.root / "orchestrator").mkdir()
        shutil.copyfile(PROJECT / "orchestrator/stage_report.schema.json",
                        self.root / "orchestrator/stage_report.schema.json")
        self.state = run.initial_state()
        self.state["pending_decisions"] = []
        run.save(self.root, self.state)
        self.calls, self.exit_code = [], 0
        self.obligations = []

    def cleanup(self):
        assert self.root.resolve().is_relative_to((PROJECT / "logs/test_tmp").resolve())
        self.temp.cleanup()

    def fake_process(self, args, *, cwd, stdin, stdout, stderr):
        self.calls.append(args)
        owner = self

        class Process:
            returncode = owner.exit_code

            def communicate(self, data):
                stage = int(re.search(r"Stage (\d)", data.decode("utf-8"))[1])
                for name in run.OUTPUTS[stage]:
                    (run.stage_dir(owner.root, stage) / name).write_text("Offline test fixture only.", encoding="utf-8")
                report = {"stage": stage, "summary": "Offline test.", "blockers": [],
                          "unresolved_obligations": owner.obligations}
                run.write_json(Path(args[args.index("--output-last-message") + 1]), report)
                events = [{"type": "thread.started", "thread_id": "test-session"},
                          {"type": "turn.completed" if self.returncode == 0 else "turn.failed"}]
                for event in events:
                    stdout.write((json.dumps(event) + "\n").encode("utf-8"))
                stdout.flush()
        return Process()

    def invoke(self, args=None, answers=None):
        with patch.object(run, "ROOT", self.root), \
             patch.object(run.subprocess, "Popen", side_effect=self.fake_process), \
             patch.object(run.shutil, "which", return_value="fake-codex.exe"), \
             patch.object(sys.stdin, "isatty", return_value=True), \
             patch("builtins.input", side_effect=answers or ["Y"] * 4), \
             redirect_stdout(io.StringIO()):
            return run.main(args or [])

    def test_full_pipeline_and_reopen_keep_same_session(self):
        self.assertEqual(self.invoke(), 0)
        state = run.read_json(self.root / "state/pipeline_state.json")
        self.assertEqual((state["current_stage"], state["status"]), (5, "completed"))
        self.assertEqual(state["session_id"], "test-session")
        self.assertNotIn("resume", self.calls[0])
        self.assertTrue(all("resume" in args and args[-2] == "test-session" for args in self.calls[1:]))
        self.assertEqual(self.invoke(["--reopen", "2", "--feedback", "Revise"], ["Y"] * 3), 0)
        self.assertTrue((self.root / "logs/stage_2_002.jsonl").exists())

    def test_pending_unread_decision_stops_stage_two(self):
        self.state["pending_decisions"] = ["EX-02 pending"]
        run.save(self.root, self.state)
        self.assertEqual(self.invoke(answers=["Y"]), 0)
        self.assertEqual(len(self.calls), 1)
        state = run.read_json(self.root / "state/pipeline_state.json")
        self.assertEqual((state["current_stage"], state["status"]), (1, "awaiting_review"))
        self.assertEqual(self.invoke(answers=["Q"]), 0)
        self.assertEqual(len(self.calls), 1)

    def test_revision_and_pause_resume(self):
        self.assertEqual(self.invoke(answers=["N", "Please revise", "Q"]), 0)
        self.assertEqual(len(self.calls), 2)
        self.assertIn("resume", self.calls[1])
        state = run.read_json(self.root / "state/pipeline_state.json")
        self.assertEqual(state["status"], "awaiting_review")
        self.assertEqual(self.invoke(), 0)
        self.assertEqual(len(self.calls), 5)

    def test_failed_cli_retains_session_for_retry(self):
        self.exit_code = 1
        self.assertEqual(self.invoke(), 1)
        self.assertEqual(run.read_json(self.root / "state/pipeline_state.json")["session_id"], "test-session")
        self.exit_code = 0
        self.assertEqual(self.invoke(), 0)
        self.assertIn("resume", self.calls[1])

    def test_auto_pauses_on_outstanding_obligations(self):
        self.obligations = ["Proof still open"]
        self.assertEqual(self.invoke(["--mode", "auto"], ["Y"]), 0)
        state = run.read_json(self.root / "state/pipeline_state.json")
        self.assertEqual((state["current_stage"], state["status"]), (2, "awaiting_review"))

    def test_auto_still_requires_final_review(self):
        self.assertEqual(self.invoke(["--mode", "auto"], ["Y", "Q"]), 0)
        state = run.read_json(self.root / "state/pipeline_state.json")
        self.assertEqual((state["current_stage"], state["status"]), (4, "awaiting_review"))

    def test_missing_deliverables_cannot_pass(self):
        report = {"stage": 1, "summary": "Done", "blockers": [], "unresolved_obligations": []}
        with self.assertRaisesRegex(ValueError, "Missing or empty"):
            run.validate_report(self.root, 1, report)

    def test_reopen_cannot_skip_stages(self):
        with self.assertRaisesRegex(ValueError, "Cannot skip"):
            run.reopen(self.state, 3, "")

    def test_dry_run_does_not_call_codex(self):
        self.assertEqual(self.invoke(["--dry-run"]), 0)
        self.assertEqual(self.calls, [])
        self.assertTrue((self.root / "logs/preview.md").exists())

    def test_stage_inputs_are_reproducible(self):
        text = (self.root / "requirements/requirements_EN.md").read_text(encoding="utf-8-sig")
        for stage in range(1, 5):
            actual = (run.stage_dir(self.root, stage) / "input.md").read_text(encoding="utf-8")
            self.assertEqual(actual, build_inputs.render(text, stage))

    def test_concurrent_controller_is_rejected(self):
        with run.lock(self.root):
            with self.assertRaisesRegex(ValueError, "Another run"):
                with run.lock(self.root):
                    self.fail("Second controller acquired lock")


if __name__ == "__main__":
    unittest.main()
