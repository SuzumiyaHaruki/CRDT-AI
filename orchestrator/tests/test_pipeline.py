"""Offline tests for stage order, review and session continuity."""
from contextlib import redirect_stderr, redirect_stdout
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
        base = PROJECT / "logs/checks/test_tmp"
        base.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=base)
        self.root = Path(self.temp.name)
        self.addCleanup(self.cleanup)
        for name in ("requirements", "prompts"):
            shutil.copytree(PROJECT / name, self.root / name)
        for stage in run.OUTPUTS:
            run.stage_dir(self.root, stage).mkdir(parents=True)
            shutil.copyfile(run.stage_dir(PROJECT, stage) / "input.md", run.stage_dir(self.root, stage) / "input.md")
        (self.root / "logs").mkdir()
        (self.root / "orchestrator").mkdir()
        for name in ("stage_report.schema.json", "config.json"):
            shutil.copyfile(PROJECT / "orchestrator" / name, self.root / "orchestrator" / name)
        self.state = run.initial_state()
        self.logs = run.experiment_dir(self.root, self.state)
        run.save(self.root, self.state)
        self.calls, self.exit_code = [], 0
        self.startup_failure = False
        self.obligations = []
        self.skipped_outputs = set()
        self.prompts = []
        self.obligations_by_stage = {}
        self.extra_files_by_stage = {}

    def cleanup(self):
        assert self.root.resolve().is_relative_to((PROJECT / "logs/checks/test_tmp").resolve())
        self.temp.cleanup()

    def fake_run(self, args, *, cwd, input, stdout, stderr):
        self.calls.append(args)
        if self.startup_failure:
            stderr.write(b"Error: thread/start failed\n")
            return run.subprocess.CompletedProcess(args, 1)
        text = input.decode("utf-8")
        self.prompts.append(text)
        stage = int(re.search(r"Stage (\d)", text)[1])
        for name in run.OUTPUTS[stage]:
            if name not in self.skipped_outputs:
                (run.stage_dir(self.root, stage) / name).write_text("Offline test fixture only.", encoding="utf-8")
        for name in self.extra_files_by_stage.get(stage, []):
            (run.stage_dir(self.root, stage) / name).write_text("Unrequested fixture.", encoding="utf-8")
        report = {"stage": stage, "summary": "Offline test.", "blockers": [],
                  "unresolved_obligations": self.obligations_by_stage.get(stage, self.obligations)}
        run.write_json(Path(args[args.index("--output-last-message") + 1]), report)
        events = [{"type": "thread.started", "thread_id": "test-session"},
                  {"type": "turn.completed" if self.exit_code == 0 else "turn.failed"}]
        for event in events:
            stdout.write((json.dumps(event) + "\n").encode("utf-8"))
        stdout.flush()
        return run.subprocess.CompletedProcess(args, self.exit_code)

    def invoke(self, args=None, answers=None):
        with patch.object(run, "ROOT", self.root), \
             patch.object(run.subprocess, "run", side_effect=self.fake_run), \
             patch.object(run.shutil, "which", return_value="fake-codex.exe"), \
             patch.object(sys.stdin, "isatty", return_value=True), \
             patch("builtins.input", side_effect=answers or ["Y"] * 4), \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return run.main(args or [])

    def test_full_pipeline_and_reopen_keep_same_session(self):
        self.assertEqual(self.invoke(), 0)
        state = run.read_json(self.root / "state/pipeline_state.json")
        self.assertEqual((state["current_stage"], state["status"]), (5, "completed"))
        self.assertEqual(state["session_id"], "test-session")
        self.assertEqual(list((self.root / "logs").iterdir()), [self.logs])
        self.assertNotIn("resume", self.calls[0])
        self.assertTrue(all("resume" in args and args[-2] == "test-session" for args in self.calls[1:]))
        self.assertEqual(self.invoke(["--reopen", "2", "--feedback", "Revise"], ["Y"] * 3), 0)
        self.assertTrue((self.logs / "stage_2_002.jsonl").exists())

    def test_pending_business_decision_stops_stage_two(self):
        self.assertEqual(run.initial_state()["pending_decisions"], [])
        self.state["pending_decisions"] = ["New business decision requires clarification"]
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

    def test_failed_session_creation_allows_fresh_retry(self):
        self.startup_failure = True
        self.assertEqual(self.invoke(), 1)
        state = run.read_json(self.root / "state/pipeline_state.json")
        self.assertEqual((state["status"], state["session_id"]), ("pending", None))
        self.startup_failure = False
        self.assertEqual(self.invoke(answers=["Q"]), 0)
        self.assertNotIn("resume", self.calls[-1])
        self.assertTrue((self.logs / "stage_1_002.jsonl").exists())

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
        self.assertEqual(self.invoke(["--dry-run", "--model", "preview-model"]), 0)
        self.assertEqual(self.calls, [])
        self.assertTrue((self.logs / "preview.md").exists())
        self.assertEqual(run.read_json(self.root / "state/pipeline_state.json"), self.state)

    def test_first_run_initializes_state_directory(self):
        path = self.root / "state/pipeline_state.json"
        path.unlink()
        path.parent.rmdir()
        self.assertEqual(self.invoke(answers=["Q"]), 0)
        self.assertEqual(run.read_json(path)["status"], "awaiting_review")
        self.assertNotIn("resume", self.calls[0])

    def test_interrupted_review_saves_state_and_releases_lock(self):
        self.assertEqual(self.invoke(answers=[EOFError()]), 130)
        state = run.read_json(self.root / "state/pipeline_state.json")
        self.assertEqual(state["status"], "awaiting_review")
        self.assertFalse((self.root / "state/pipeline.lock").exists())
        self.assertEqual(self.invoke(), 0)
        self.assertEqual(len(self.calls), 4)

    def test_stage_inputs_are_reproducible(self):
        text = (self.root / "requirements/requirements_EN.md").read_text(encoding="utf-8-sig")
        for stage in range(1, 5):
            actual = (run.stage_dir(self.root, stage) / "input.md").read_text(encoding="utf-8")
            self.assertEqual(actual, build_inputs.render(text, stage))

    def test_prompts_supply_current_pack_and_only_predecessor_paths(self):
        self.assertEqual(self.invoke(), 0)
        for stage, text in enumerate(self.prompts, start=1):
            self.assertIn(f"--- workspace/stage_{stage}/input.md ---", text)
            self.assertNotIn("--- requirements/requirements_EN.md ---", text)
            self.assertNotIn("Offline test fixture only.", text)
            for previous in range(1, stage):
                self.assertIn(f"workspace/stage_{previous}/input.md", text)
                self.assertNotIn(f"--- workspace/stage_{previous}/input.md ---", text)
            for later in range(stage + 1, 5):
                self.assertNotIn(f"workspace/stage_{later}/input.md", text)
        self.assertNotIn("### 15.1 Candidate Design Evaluation", self.prompts[0])
        self.assertIn("### 19.2 Verification Evidence Report", self.prompts[2])

    def test_old_deliverables_cannot_satisfy_a_new_attempt(self):
        self.assertEqual(self.invoke(answers=["Q"]), 0)
        self.skipped_outputs = {"formal_properties.md"}
        self.assertEqual(self.invoke(answers=["N", "Revise analysis"]), 1)
        self.assertFalse((self.root / "workspace/stage_1/formal_properties.md").exists())
        archived = self.logs / "stage_1_002/previous_outputs/stage_1/formal_properties.md"
        self.assertTrue(archived.exists())
        self.assertFalse((self.root / "workspace/stage_1/stage_report.json").exists())

    def test_reopen_retires_downstream_evidence_and_preserves_traces(self):
        self.assertEqual(self.invoke(), 0)
        evidence = self.root / "workspace/stage_3/extra_checks"
        evidence.mkdir()
        (evidence / "counterexample.txt").write_text("Old trace", encoding="utf-8")
        self.assertEqual(self.invoke(["--reopen", "2", "--feedback", "Fix counterexample"], ["Q"]), 0)
        archive = self.logs / "stage_2_002/previous_outputs"
        self.assertEqual((archive / "stage_3/extra_checks/counterexample.txt").read_text(), "Old trace")
        for stage in (3, 4):
            self.assertEqual([p.name for p in run.stage_dir(self.root, stage).iterdir()], ["input.md"])
        self.assertTrue((self.root / "workspace/stage_1/stage_report.json").exists())
        self.assertIn(archive.relative_to(self.root).as_posix() + "/", self.prompts[-1])
        self.assertEqual(self.invoke(answers=["Y"] * 3), 0)
        for stage in (2, 3, 4):
            report = run.read_json(run.stage_dir(self.root, stage) / "stage_report.json")
            self.assertEqual(report["algorithm_revision"], "stage_2_002")
            self.assertEqual(report["requirements_version"], "1.9")
            self.assertEqual(report["run_id"], f"stage_{stage}_002")

    def test_review_rejects_report_from_an_older_attempt(self):
        self.assertEqual(self.invoke(answers=["Q"]), 0)
        path = self.root / "workspace/stage_1/stage_report.json"
        report = run.read_json(path)
        report["run_id"] = "stage_1_000"
        run.write_json(path, report)
        self.assertEqual(self.invoke(answers=["Y"]), 1)
        self.assertEqual(len(self.calls), 1)

    def test_requirement_version_change_requires_rebuild_and_reopen(self):
        self.assertEqual(self.invoke(answers=["Y", "Q"]), 0)
        source = self.root / "requirements/requirements_EN.md"
        text = source.read_text(encoding="utf-8-sig").replace("**Version:** 1.9", "**Version:** 2.0")
        source.write_text(text, encoding="utf-8")
        self.assertEqual(self.invoke(), 1)
        for stage in range(1, 5):
            (run.stage_dir(self.root, stage) / "input.md").write_text(build_inputs.render(text, stage), encoding="utf-8")
        self.assertEqual(self.invoke(["--reopen", "2"]), 1)
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.invoke(["--reopen", "1"], ["Q"]), 0)
        report = run.read_json(self.root / "workspace/stage_1/stage_report.json")
        self.assertEqual(report["requirements_version"], "2.0")

    def test_dry_run_does_not_retire_outputs_or_increment_attempts(self):
        self.assertEqual(self.invoke(answers=["Q"]), 0)
        before = run.read_json(self.root / "state/pipeline_state.json")
        self.assertEqual(self.invoke(["--dry-run"]), 0)
        self.assertEqual(run.read_json(self.root / "state/pipeline_state.json"), before)
        self.assertTrue((self.root / "workspace/stage_1/formal_properties.md").exists())
        self.assertFalse((self.logs / "stage_1_002").exists())

    def test_concurrent_controller_is_rejected(self):
        with run.lock(self.root):
            with self.assertRaisesRegex(ValueError, "Another run"):
                with run.lock(self.root):
                    self.fail("Second controller acquired lock")

    def test_new_experiment_archives_results_and_starts_without_resume(self):
        self.assertEqual(self.invoke(answers=["Q"]), 0)
        old_state = run.read_json(self.root / "state/pipeline_state.json")
        self.assertEqual(self.invoke(["--new-run", "--dry-run", "--model", "new-model",
                                      "--reasoning-effort", "high"]), 0)
        current = run.read_json(self.root / "state/pipeline_state.json")
        self.assertEqual((current["experiment"], current["current_stage"], current["session_id"]), (2, 1, None))
        self.assertEqual((current["model"], current["reasoning_effort"]), ("new-model", "high"))
        archive = self.logs
        self.assertNotEqual(current["log_dir"], old_state["log_dir"])
        self.assertEqual(run.read_json(archive / "pipeline_state.json"), old_state)
        self.assertTrue((archive / "workspace/stage_1/requirements_analysis.md").exists())
        self.assertTrue((archive / "stage_1_001.prompt.md").exists())
        self.assertEqual([p.name for p in run.stage_dir(self.root, 1).iterdir()], ["input.md"])
        preview = (run.experiment_dir(self.root, current) / "preview.md").read_text(encoding="utf-8")
        self.assertNotIn("Offline test fixture", preview)
        self.assertNotIn("test-session", preview)
        self.assertEqual(self.invoke(answers=["Q"]), 0)
        self.assertNotIn("resume", self.calls[-1])
        self.assertEqual(self.calls[-1][self.calls[-1].index("--model") + 1], "new-model")

    def test_invalid_new_experiment_settings_preserve_existing_results(self):
        self.assertEqual(self.invoke(answers=["Q"]), 0)
        old_state = run.read_json(self.root / "state/pipeline_state.json")
        self.assertEqual(self.invoke(["--new-run", "--dry-run", "--model", "new-model",
                                      "--reasoning-effort", " "]), 1)
        self.assertEqual(run.read_json(self.root / "state/pipeline_state.json"), old_state)
        self.assertFalse((self.logs / "pipeline_state.json").exists())
        self.assertTrue((self.root / "workspace/stage_1/requirements_analysis.md").exists())
        self.assertEqual(len(self.calls), 1)

    def test_model_settings_are_explicit_persisted_and_fixed_for_an_experiment(self):
        self.assertEqual(self.invoke(["--model", "test-model", "--reasoning-effort", "high"], ["Q"]), 0)
        self.assertIn('model_reasoning_effort="high"', self.calls[0])
        self.assertEqual(self.calls[0][self.calls[0].index("--model") + 1], "test-model")
        self.assertEqual(self.invoke(["--model", "different-model"]), 1)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.invoke(answers=["Y", "Q"]), 0)
        self.assertEqual(self.calls[-1][self.calls[-1].index("--model") + 1], "test-model")
        report = run.read_json(self.root / "workspace/stage_2/stage_report.json")
        self.assertEqual((report["model"], report["reasoning_effort"]), ("test-model", "high"))

    def test_final_status_uses_consolidated_obligations(self):
        self.obligations_by_stage = {1: ["Future proof"], 3: ["To be completed in final package"]}
        self.assertEqual(self.invoke(), 0)
        self.assertEqual(run.read_json(self.root / "state/pipeline_state.json")["status"], "completed")
        self.obligations_by_stage[4] = ["Actual remaining obligation"]
        self.assertEqual(self.invoke(["--reopen", "4"], ["Y"]), 0)
        self.assertEqual(run.read_json(self.root / "state/pipeline_state.json")["status"], "provisional")

    def test_agent_command_uses_scoped_permissions_and_no_user_plugins(self):
        self.assertEqual(self.invoke(answers=["Q"]), 0)
        args = self.calls[0]
        self.assertNotIn("--sandbox", args)
        self.assertIn("--ignore-user-config", args)
        self.assertIn("project_doc_max_bytes=0", args)
        self.assertIn('default_permissions="crdt_stage"', args)
        self.assertIn("plugins._default.enabled=false", args)
        self.assertIn('web_search="disabled"', args)
        rules = next(x for x in args if x.startswith("permissions.crdt_stage.filesystem="))
        self.assertIn('"' + self.root.as_posix() + '"="deny"', rules)
        self.assertIn('"' + (run.stage_dir(self.root, 1) / "input.md").as_posix() + '"="read"', rules)
        text = self.prompts[0]
        self.assertNotIn("notes.md", text)
        self.assertIsNone(re.search(r"[\u4e00-\u9fff]", text))

    def test_stage_one_rejects_unrequested_extra_artifacts(self):
        self.extra_files_by_stage[1] = ["extra_manifest.json"]
        self.assertEqual(self.invoke(), 1)
        self.assertFalse((self.root / "workspace/stage_1/stage_report.json").exists())
        self.assertEqual(len(self.calls), 1)


if __name__ == "__main__":
    unittest.main()
