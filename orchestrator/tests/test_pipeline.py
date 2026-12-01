"""Offline tests for progressive inputs, review and session continuity."""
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
        for pattern in ("requirements/*.md", "prompts/*.md", "workspace/stage_*/input.md", "orchestrator/*.json"):
            for source in PROJECT.glob(pattern):
                target = self.root / source.relative_to(PROJECT)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
        self.state = run.initial_state()
        self.logs = run.experiment_dir(self.root, self.state)
        run.save(self.root, self.state)
        self.calls, self.exit_code = [], 0
        self.startup_failure = False
        self.obligations = []
        self.skipped_outputs = set()
        self.prompts = []
        self.obligations_by_stage = {}
        self.blockers_by_stage = {}
        self.revisions_by_stage = {}
        self.audit_reports = []
        self.exit_by_role = {}

    def cleanup(self):
        assert self.root.resolve().is_relative_to((PROJECT / "logs/checks/test_tmp").resolve())
        self.temp.cleanup()

    def saved(self):
        return run.read_json(self.root / "state/pipeline_state.json")

    def fake_run(self, args, *, cwd, input, stdout, stderr):
        self.calls.append(args)
        if self.startup_failure:
            stderr.write(b"Error: thread/start failed\n")
            return run.subprocess.CompletedProcess(args, 1)
        text = input.decode("utf-8")
        self.prompts.append(text)
        audit = Path(args[args.index("--output-schema") + 1]).name == "audit_report.schema.json"
        report_path = Path(args[args.index("--output-last-message") + 1])
        if audit:
            report = self.audit_reports.pop(0) if self.audit_reports else self.audit_report("ready")
            scratch = self.root / "workspace/audit" / report_path.name.split(".")[0]
            (scratch / "probe.txt").write_text("Audit evidence", encoding="utf-8")
        else:
            stage = int(re.search(r"Stage (\d)", text)[1])
            for name in run.OUTPUTS[stage]:
                if name not in self.skipped_outputs:
                    (run.stage_dir(self.root, stage) / name).write_text("Offline test fixture only.", encoding="utf-8")
            for relative, content in self.revisions_by_stage.get(stage, {}).items():
                (self.root / relative).write_text(content, encoding="utf-8")
            report = {"stage": stage, "summary": "Offline test.", "blockers": self.blockers_by_stage.get(stage, []),
                      "unresolved_obligations": self.obligations_by_stage.get(stage, self.obligations)}
        run.write_json(report_path, report)
        code = self.exit_by_role.get("audit" if audit else "design", self.exit_code)
        events = [{"type": "thread.started", "thread_id": "audit-session" if audit else "test-session"},
                  {"type": "turn.completed" if code == 0 else "turn.failed"}]
        for event in events:
            stdout.write((json.dumps(event) + "\n").encode("utf-8"))
        stdout.flush()
        return run.subprocess.CompletedProcess(args, code)

    def audit_report(self, decision):
        finding = {"id": "A-01", "kind": "verification", "claim": "Missing interaction check",
                   "evidence": ["model.tla:10"], "impact": "Concurrent behavior is untested", "action": "Check it"}
        return {"decision": decision, "summary": "Offline audit", "scope": ["Requirements and artifacts"],
                "findings": [finding] if decision == "revise" else [],
                "limitations": ["External resource unavailable"] if decision == "blocked" else []}

    def invoke(self, args=None, answers=None, codex="fake-codex.exe"):
        self.output = io.StringIO()
        with patch.object(run, "ROOT", self.root), \
             patch.object(run.subprocess, "run", side_effect=self.fake_run), \
             patch.object(run.shutil, "which", return_value=codex), \
             patch.object(run.runtime, "tool_paths", return_value={"python": sys.executable, "java": None}), \
             patch.object(sys.stdin, "isatty", return_value=True), \
             patch("builtins.input", side_effect=answers or ["Y"] * 4), \
             redirect_stdout(self.output), redirect_stderr(self.output):
            return run.main(args or [])

    def test_full_pipeline_and_reopen_keep_same_session(self):
        path = self.root / "state/pipeline_state.json"
        path.unlink()
        path.parent.rmdir()
        orphan = run.stage_dir(self.root, 1) / "requirements_analysis.md"
        orphan.write_text("Old experiment", encoding="utf-8")
        self.assertEqual(self.invoke(["--new-run"]), 1)
        self.assertIn("no experiment state", self.output.getvalue())
        self.assertEqual(orphan.read_text(), "Old experiment")
        self.assertFalse(path.exists())
        orphan.unlink()
        self.assertEqual(self.invoke(["--model", "test-model", "--reasoning-effort", "high"]), 0)
        state = self.saved()
        self.logs = run.experiment_dir(self.root, state)
        self.assertEqual((state["current_stage"], state["status"], state["session_id"]), (5, "completed", "test-session"))
        self.assertEqual(list((self.root / "logs").iterdir()), [self.logs])
        self.assertNotIn("resume", self.calls[0])
        self.revisions_by_stage[4] = {"workspace/stage_1/formal_properties.md": "Corrected formalization",
                                     "workspace/stage_2/pseudocode.md": "Revised algorithm"}
        self.assertEqual(self.invoke(["--reopen", "2", "--feedback", "Revise"]), 0)
        self.assertTrue((self.logs / "stage_4_002.jsonl").exists())
        self.assertIn("Revisit the work described by input pack 2", self.prompts[-1])
        self.assertIn("All four input packs are now available", self.prompts[-1])
        self.assertEqual((self.root / "workspace/stage_2/pseudocode.md").read_text(), "Revised algorithm")
        self.assertFalse(list(self.logs.glob("*/previous_outputs")))
        self.assertTrue(all("resume" in args and args[-2] == "test-session" for args in self.calls[1:]))
        for args in self.calls:
            self.assertEqual(args[args.index("--model") + 1], "test-model")
            self.assertIn('model_reasoning_effort="high"', args)
        report = run.read_json(self.root / "workspace/stage_4/stage_report.json")
        self.assertEqual((report["model"], report["reasoning_effort"]), ("test-model", "high"))

    def test_pending_business_decision_stops_stage_two(self):
        self.assertEqual(run.initial_state()["pending_decisions"], [])
        self.state["pending_decisions"] = ["New business decision requires clarification"]
        self.obligations = ["Proof still open"]
        run.save(self.root, self.state)
        self.assertEqual(self.invoke(answers=["Y"]), 0)
        self.assertIn("Pending human decisions:\n- New business decision", self.output.getvalue())
        self.assertIn("Unfinished work:\n- Proof still open", self.output.getvalue())
        self.assertEqual(len(self.calls), 1)
        state = self.saved()
        self.assertEqual((state["current_stage"], state["status"]), (1, "awaiting_review"))
        self.assertEqual(self.invoke(["--mode", "auto"], [AssertionError("Unexpected prompt")]), 0)
        self.assertEqual(len(self.calls), 1)

    def test_revision_and_interrupted_review_resume(self):
        self.assertEqual(self.invoke(answers=["N", "Please revise", EOFError()]), 130)
        self.assertEqual(len(self.calls), 2)
        self.assertIn("resume", self.calls[1])
        self.assertEqual(self.saved()["status"], "awaiting_review")
        self.assertFalse((self.root / "state/pipeline.lock").exists())
        self.assertEqual(self.invoke(), 0)
        self.assertEqual(len(self.calls), 5)

    def test_failed_cli_retains_session_for_retry(self):
        self.assertEqual(self.invoke(answers=["Y", "Y", "Q"]), 0)
        self.revisions_by_stage[4] = {"workspace/stage_2/pseudocode.md": "Partial edit"}
        self.exit_code = 1
        self.assertEqual(self.invoke(answers=["Y"]), 1)
        self.assertEqual(self.saved()["session_id"], "test-session")
        self.assertFalse((self.root / "workspace/stage_4/stage_report.json").exists())
        self.exit_code = 0
        self.revisions_by_stage.clear()
        self.assertEqual(self.invoke(), 0)
        self.assertEqual((self.root / "workspace/stage_2/pseudocode.md").read_text(), "Partial edit")
        self.assertIn("resume", self.calls[-1])

    def test_failed_session_creation_allows_fresh_retry(self):
        self.startup_failure = True
        self.assertEqual(self.invoke(), 1)
        state = self.saved()
        self.assertEqual((state["status"], state["session_id"]), ("pending", None))
        self.startup_failure = False
        self.assertEqual(self.invoke(answers=["Q"]), 0)
        self.assertNotIn("resume", self.calls[-1])
        self.assertTrue((self.logs / "stage_1_002.jsonl").exists())

    def test_interrupted_start_recovers_session_or_retries(self):
        config = run.read_json(self.root / "orchestrator/config.json")
        self.state.update({key: config[key] for key in ("model", "reasoning_effort")})
        self.state.update(status="running", requirements_version=build_inputs.version(build_inputs.read_requirements(self.root)))
        self.state["attempts"]["1"] = 1
        self.logs.mkdir(parents=True)
        for events in ("", '{"type":"thread.started","thread_id":"test-session"}\n'):
            run.save(self.root, self.state)
            (self.logs / "stage_1_001.jsonl").write_text(events, encoding="utf-8")
            if events:
                self.assertEqual(self.invoke(["--model", "different-model"]), 1)
                self.assertEqual(self.saved(), self.state)
            self.assertEqual(self.invoke(answers=["Q"]), 0)
            self.assertEqual("resume" in self.calls[-1], bool(events))
            self.assertEqual(self.saved()["status"], "awaiting_review")

    def test_preflight_errors_preserve_existing_state(self):
        self.assertEqual(self.invoke(["--reopen", "2", "--model", "unused-model"]), 1)
        self.assertIn("Cannot skip", self.output.getvalue())
        self.assertEqual(self.saved(), self.state)
        self.assertEqual(self.invoke(answers=["Q"]), 0)
        before = self.saved()
        cases = [(["--feedback", "Revise"], None), (["--reopen", "1"], None), (["--new-run"], None),
                 (["--model", "different-model"], "fake-codex.exe"),
                 (["--new-run", "--dry-run", "--model", "new-model", "--reasoning-effort", " "], "fake-codex.exe")]
        for args, codex in cases:
            with self.subTest(args=args):
                self.assertEqual(self.invoke(args, codex=codex), 1)
                self.assertEqual(self.saved(), before)
        self.assertFalse((self.logs / "pipeline_state.json").exists())
        self.assertTrue((self.root / "workspace/stage_1/requirements_analysis.md").exists())
        (self.root / "workspace/stage_1/input.md").write_text("Stale input", encoding="utf-8")
        self.assertEqual(self.invoke(["--feedback", "Revise"]), 1)
        self.assertEqual(self.saved(), before)
        self.assertEqual(len(self.calls), 1)

    def test_auto_preserves_unfinished_work_and_stops_at_final_review(self):
        self.obligations = ["Independent review pending", "Proof still open"]
        self.assertEqual(self.invoke(["--mode", "auto"], [AssertionError("Unexpected prompt")]), 0)
        state = self.saved()
        self.assertEqual((state["current_stage"], state["status"]), (4, "awaiting_review"))
        report = run.read_json(self.root / "workspace/stage_4/stage_report.json")
        self.assertEqual(report["unresolved_obligations"], self.obligations)
        self.assertEqual(self.invoke(["--mode", "auto"], [AssertionError("Unexpected prompt")]), 0)
        self.assertEqual(len(self.calls), 4)

    def test_missing_deliverables_cannot_pass(self):
        report = {"stage": 1, "summary": "Done", "blockers": [], "unresolved_obligations": []}
        with self.assertRaisesRegex(ValueError, "Missing or empty"):
            run.validate_report(self.root, 1, report)

    def test_dry_run_does_not_call_codex(self):
        for stale in (False, True):
            if stale:
                (self.root / "workspace/stage_1/input.md").write_text("Stale input", encoding="utf-8")
            self.assertEqual(self.invoke(["--dry-run", "--model", "preview-model"]), int(stale))
            self.assertEqual(self.calls, [])
            self.assertTrue((self.logs / "preview.md").exists())
            self.assertEqual(self.saved(), self.state)

    def test_stage_inputs_are_reproducible(self):
        text = build_inputs.read_requirements(self.root)
        combined = ""
        for stage in range(1, 5):
            actual = (run.stage_dir(self.root, stage) / "input.md").read_text(encoding="utf-8")
            self.assertEqual(actual, build_inputs.render(text, stage))
            combined += actual
        for number, level in (("10", 2), ("18", 2), ("20", 2), ("19.1", 3), ("19.2", 3)):
            self.assertEqual(combined.count(build_inputs.section(text, number, level)[level - 2:]), 1)
        for stage in run.OUTPUTS:
            path = run.stage_dir(self.root, stage) / "input.md"
            path.write_text("Stale content", encoding="utf-8")
            self.assertEqual(self.invoke(["--new-run"]), 1)
            self.assertEqual(self.saved(), self.state)
            self.assertFalse((self.logs / "pipeline_state.json").exists())
            path.write_text(build_inputs.render(text, stage), encoding="utf-8")
        self.assertEqual(self.calls, [])

    def test_prompts_supply_current_pack_and_only_predecessor_paths(self):
        self.assertEqual(self.invoke(), 0)
        for stage, text in enumerate(self.prompts, start=1):
            for metadata in ("Source:", "requirements_version", "algorithm_revision", "run_id", '"model":'):
                self.assertNotIn(metadata, text)
            self.assertIn(f"--- workspace/stage_{stage}/input.md ---", text)
            self.assertNotIn("--- requirements/requirements_EN.md ---", text)
            self.assertNotIn("Offline test fixture only.", text)
            for previous in range(1, stage):
                self.assertIn(f"workspace/stage_{previous}/input.md", text)
                self.assertNotIn(f"--- workspace/stage_{previous}/input.md ---", text)
            for later in range(stage + 1, 5):
                self.assertNotIn(f"workspace/stage_{later}/input.md", text)
        self.assertNotIn("### 15.1 Candidate Design Evaluation", self.prompts[0])
        self.assertIn("\n## 19.2 Verification Evidence Report", self.prompts[2])

    def test_section_ignores_headings_in_code_fences(self):
        for fence in ("```", "~~~~", "````"):
            body = "# Comment\n## 2. Code heading\n" + ("```\n" if len(fence) > 3 else "")
            expected = f"## 1. Real section\n\n{fence}python\n{body}{fence}\nAfter code.\n"
            text = "```\n## 1. Fake section\n```\n" + expected + "\n## 2. Next\n"
            self.assertEqual(build_inputs.section(text, "1"), expected)

    def test_input_edit_during_execution_prevents_review(self):
        self.revisions_by_stage[1] = {"workspace/stage_1/input.md": "Changed during execution"}
        self.assertEqual(self.invoke(), 1)
        self.assertEqual(self.saved()["status"], "pending")
        self.assertFalse((self.root / "workspace/stage_1/stage_report.json").exists())

    def test_feedback_updates_existing_files_without_regenerating_everything(self):
        self.assertEqual(self.invoke(answers=["Q"]), 0)
        path = self.root / "workspace/stage_1/formal_properties.md"
        path.write_text("Preserve unaffected work", encoding="utf-8")
        self.skipped_outputs = {"formal_properties.md"}
        self.assertEqual(self.invoke(["--feedback", "Revise analysis"], ["Q"]), 0)
        self.assertEqual(path.read_text(), "Preserve unaffected work")
        self.assertIn("Revise analysis", self.prompts[-1])

    def test_review_rejects_report_from_an_older_attempt(self):
        self.assertEqual(self.invoke(answers=["Q"]), 0)
        path = self.root / "workspace/stage_1/stage_report.json"
        report = run.read_json(path)
        report["run_id"] = "stage_1_000"
        run.write_json(path, report)
        self.assertEqual(self.invoke(answers=["Y"]), 1)
        self.assertEqual(len(self.calls), 1)

    def test_requirement_version_change_requires_new_experiment(self):
        self.assertEqual(self.invoke(answers=["Y", "Q"]), 0)
        source = self.root / "requirements/requirements_EN.md"
        text = source.read_text(encoding="utf-8-sig")
        old_version = build_inputs.version(text)
        text = text.replace(f"**Version:** {old_version}", "**Version:** 2.0")
        source.write_text(text, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "versions differ"):
            build_inputs.read_requirements(self.root)
        chinese = source.with_name("requirements_ZH.md")
        chinese.write_text(chinese.read_text(encoding="utf-8-sig").replace(
            f"**版本：** {old_version}", "**版本：** 2.0"), encoding="utf-8")
        self.assertEqual(self.invoke(), 1)
        for stage in range(1, 5):
            (run.stage_dir(self.root, stage) / "input.md").write_text(build_inputs.render(text, stage), encoding="utf-8")
        self.assertEqual(self.invoke(["--reopen", "2"]), 1)
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.invoke(["--reopen", "1"], ["Q"]), 1)
        self.assertEqual(self.invoke(["--new-run"], ["Q"]), 0)
        report = run.read_json(self.root / "workspace/stage_1/stage_report.json")
        self.assertEqual(report["requirements_version"], "2.0")

    def test_dry_run_does_not_retire_outputs_or_increment_attempts(self):
        self.assertEqual(self.invoke(answers=["Q"]), 0)
        before = self.saved()
        for extra in ([], ["--reopen", "1"], ["--feedback", "Preview feedback"]):
            self.assertEqual(self.invoke(["--dry-run", *extra]), 0)
            self.assertEqual(self.saved(), before)
        self.assertTrue((self.root / "workspace/stage_1/formal_properties.md").exists())
        self.assertEqual(list(self.logs.glob("stage_1_002*")), [])

    def test_experiment_directory_stays_inside_logs(self):
        for invalid in ("..", "../..", "", str(self.root.parent)):
            with self.assertRaisesRegex(ValueError, "Experiment log directory"):
                run.experiment_dir(self.root, dict(self.state, log_dir=invalid))
        self.assertEqual(run.experiment_dir(self.root, self.state).parent, (self.root / "logs").resolve())

    def test_concurrent_controller_is_rejected(self):
        with run.lock(self.root):
            with self.assertRaisesRegex(ValueError, "Another run"):
                with run.lock(self.root):
                    self.fail("Second controller acquired lock")

    def test_new_experiment_archives_results_and_starts_without_resume(self):
        (self.root / "state/pipeline_state.json").unlink()
        clock_patch = patch.object(run, "datetime")
        clock = clock_patch.start()
        self.addCleanup(clock_patch.stop)
        clock.now.return_value.strftime.return_value = self.state["log_dir"]
        self.assertEqual(self.invoke(["--new-run", "--dry-run"]), 0)
        self.assertEqual(self.saved()["experiment"], 1)
        self.assertEqual(list((self.root / "logs").iterdir()), [self.logs])
        self.assertFalse((self.logs / "pipeline_state.json").exists())
        self.assertEqual(self.invoke(answers=["Q"]), 0)
        old_state = self.saved()
        self.assertEqual(self.invoke(["--new-run", "--dry-run", "--model", "new-model",
                                      "--reasoning-effort", "high"]), 0)
        current = self.saved()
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
        self.assertEqual(self.invoke(["--new-run", "--dry-run"]), 0)
        self.assertEqual(self.saved()["experiment"], 3)
        self.assertNotIn(self.saved()["log_dir"], (old_state["log_dir"], current["log_dir"]))

    def test_final_status_uses_consolidated_obligations(self):
        self.obligations_by_stage = {1: ["Future proof"], 3: ["To be completed in final package"]}
        self.assertEqual(self.invoke(["--mode", "auto"]), 0)
        self.assertEqual(self.saved()["status"], "awaiting_review")
        self.assertEqual(run.read_json(run.stage_dir(self.root, 4) / "stage_report.json")["unresolved_obligations"], [])
        self.assertEqual(self.invoke(answers=["Y"]), 0)
        self.assertEqual(self.saved()["status"], "completed")
        self.obligations_by_stage[4] = ["Actual remaining obligation"]
        self.assertEqual(self.invoke(["--feedback", "Recheck final obligations"], ["Y"]), 0)
        self.assertEqual(self.saved()["status"], "provisional")
        self.assertIn("Recheck final obligations", self.prompts[-1])
        self.assertIn("resume", self.calls[-1])

    def test_agent_command_uses_scoped_permissions_and_no_user_plugins(self):
        self.assertEqual(self.invoke(), 0)
        args = self.calls[0]
        self.assertNotIn("--sandbox", args)
        self.assertIn("--ignore-user-config", args)
        self.assertIn("project_doc_max_bytes=0", args)
        self.assertIn('default_permissions="crdt_stage"', args)
        self.assertIn("plugins._default.enabled=false", args)
        self.assertIn('web_search="disabled"', args)
        for stage, args in enumerate(self.calls, 1):
            rules = next(x for x in args if x.startswith("permissions.crdt_stage.filesystem="))
            self.assertIn(f'"{self.root.as_posix()}"="deny"', rules)
            for n in range(1, stage + 1):
                directory = run.stage_dir(self.root, n).as_posix()
                self.assertIn(f'"{directory}"="write"', rules)
                self.assertIn(f'"{directory}/input.md"="read"', rules)
                self.assertIn(f'"{directory}/stage_report.json"="deny"', rules)
                self.assertIn(f'"{(self.root / "prompts" / f"stage_{n}.md").as_posix()}"="read"', rules)
        text = self.prompts[0]
        self.assertIsNone(re.search(r"[\u4e00-\u9fff]", text))

    def test_java_shim_resolves_to_runtime_directory(self):
        runtime = run.runtime
        runtime.tool_paths.cache_clear()
        self.addCleanup(runtime.tool_paths.cache_clear)
        home = self.root / "Actual JDK"
        java = home / "bin" / ("java.exe" if run.os.name == "nt" else "java")
        java.parent.mkdir(parents=True)
        java.touch()
        launcher = self.root / "shims/java.exe"
        result = run.subprocess.CompletedProcess([], 0, "", f"    java.home = {home}\n")
        with patch.object(runtime.shutil, "which", return_value=str(launcher)), \
             patch.object(runtime.subprocess, "run", return_value=result):
            self.assertEqual(runtime.tool_paths()["java"], str(java))
            rules = next(x for x in runtime.config_args(self.root, 3) if x.startswith("permissions.crdt_stage.filesystem="))
            self.assertIn(f'"{home.as_posix()}"="read"', rules)
            self.assertNotIn(f'"{launcher.parent.as_posix()}"="read"', rules)
            self.assertNotIn(f'"{self.root.as_posix()}"="read"', rules)
            runtime.tool_paths.cache_clear()
            result.stderr = "    java.home = relative/path\n"
            with self.assertRaisesRegex(ValueError, "Cannot determine java.home"):
                runtime.tool_paths()

    def test_audit_continues_existing_design_with_separate_session_and_permissions(self):
        self.assertEqual(self.invoke(["--mode", "auto"]), 0)
        before = self.saved()
        self.assertEqual(self.invoke(["--audit", "--dry-run"]), 0)
        self.assertEqual(self.saved(), before)
        preview = (self.logs / "preview.md").read_text(encoding="utf-8")
        self.assertNotIn("requirements_EN.md", preview)
        self.assertTrue(all(f"workspace/stage_{n}/input.md" in preview for n in range(1, 5)))
        self.audit_reports = [self.audit_report("revise"), self.audit_report("ready")]
        self.assertEqual(self.invoke(["--audit", "--mode", "auto"], [AssertionError("Unexpected prompt")]), 0)
        first, design, second = self.calls[4:]
        self.assertNotIn("resume", first)
        self.assertEqual(design[-2], before["session_id"])
        self.assertEqual(second[-2], "audit-session")
        current = self.saved()
        self.assertEqual(current["session_id"], before["session_id"])
        self.assertEqual(current["attempts"], {"1": 1, "2": 1, "3": 1, "4": 2})
        self.assertEqual((current["audit"]["next_actor"], current["status"]), ("done", "awaiting_review"))
        self.assertIn("audit_001.report.json", self.prompts[-2])
        self.assertIn("stage_4/stage_report.json", self.prompts[-1])
        for args, permission in ((first, "read"), (design, "write"), (second, "read")):
            rules = next(x for x in args if x.startswith("permissions.crdt_stage.filesystem="))
            self.assertIn(f'"{self.root.as_posix()}"="deny"', rules)
            for n in range(1, 5):
                self.assertIn(f'"{run.stage_dir(self.root, n).as_posix()}"="{permission}"', rules)
            self.assertIn(f'"{(self.root / "workspace/audit").as_posix()}"="read"', rules)
            self.assertNotIn(f'"{self.logs.as_posix()}"=', rules)
            self.assertNotIn("requirements_EN.md", rules)
        rules = next(x for x in second if x.startswith("permissions.crdt_stage.filesystem="))
        self.assertIn(f'"{(self.root / "workspace/audit/audit_002").as_posix()}"="write"', rules)
        self.assertNotIn(f'"{(self.root / "workspace/audit/audit_001").as_posix()}"="write"', rules)
        self.assertEqual(self.invoke(["--mode", "auto"]), 0)
        self.assertEqual(len(self.calls), 7)

    def test_audit_and_design_failures_resume_the_correct_actor(self):
        for role in ("audit", "design"):
            with self.subTest(role=role):
                self.assertEqual(self.invoke(["--new-run", "--mode", "auto"]), 0)
                self.audit_reports = [self.audit_report("revise")]
                self.exit_by_role = {role: 1}
                self.assertEqual(self.invoke(["--audit", "--mode", "auto"]), 1)
                state = self.saved()
                self.assertEqual(state["session_id"], "test-session")
                self.assertEqual(state["audit"]["session_id"], "audit-session")
                self.assertEqual(state["audit"]["next_actor"], role)
                count = len(self.calls)
                self.exit_by_role.clear()
                self.assertEqual(self.invoke(["--mode", "auto"]), 0)
                self.assertEqual(self.calls[count][-2], "audit-session" if role == "audit" else "test-session")
                self.assertEqual(self.saved()["audit"]["next_actor"], "done")

    def test_audit_report_validation_and_blocked_resume(self):
        for change in ({"findings": []}, {"decision": "ready"}, {"scope": []},
                       {"findings": [{"id": "A-01"}]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                run.validate_audit_report(dict(self.audit_report("revise"), **change))
        with self.assertRaises(ValueError):
            run.validate_audit_report(dict(self.audit_report("blocked"), limitations=[]))
        self.audit_reports = [self.audit_report("blocked")]
        self.assertEqual(self.invoke(["--audit", "--mode", "auto"]), 0)
        self.assertEqual(self.saved()["audit"]["status"], "blocked")
        self.assertEqual(len(self.calls), 5)
        self.assertEqual(self.invoke(["--mode", "auto"]), 0)
        self.assertEqual(self.calls[-1][-2], "audit-session")
        self.assertEqual(self.saved()["audit"]["next_actor"], "done")

    def test_interrupted_audit_report_is_validated_before_routing(self):
        self.assertEqual(self.invoke(["--mode", "auto"]), 0)
        self.audit_reports = [dict(self.audit_report("ready"), scope=[])]
        self.assertEqual(self.invoke(["--audit", "--mode", "auto"]), 1)
        self.assertEqual(self.saved()["audit"]["report_attempt"], 0)
        save = run.save

        def interrupt_after_report(root, state):
            save(root, state)
            if state.get("audit", {}).get("status") == "awaiting_review":
                raise KeyboardInterrupt

        with patch.object(run, "save", side_effect=interrupt_after_report):
            self.assertEqual(self.invoke(["--mode", "auto"]), 130)
        state = self.saved()
        self.assertEqual(state["audit"]["next_actor"], "audit")
        self.assertEqual(self.invoke(["--dry-run"]), 0)
        self.assertIn("Next action: report", (self.logs / "preview.md").read_text(encoding="utf-8"))
        self.assertEqual(self.saved(), state)
        report_path = run.log_prefix(self.root, state, True).with_suffix(".report.json")
        report = run.read_json(report_path)
        run.write_json(report_path, dict(report, run_id="audit_000"))
        count = len(self.calls)
        self.assertEqual(self.invoke(["--mode", "auto"]), 1)
        self.assertEqual(self.saved(), state)
        run.write_json(report_path, report)
        self.assertEqual(self.invoke(["--mode", "auto"]), 0)
        self.assertEqual(len(self.calls), count)
        self.assertEqual(self.saved()["audit"]["next_actor"], "done")

    def test_human_feedback_after_audit_rechecks_the_revision(self):
        self.assertEqual(self.invoke(["--mode", "auto"]), 0)
        self.assertEqual(self.invoke(["--audit"], ["N", "Revise final candidate", "Y"]), 0)
        self.assertEqual(self.saved()["status"], "completed")
        self.assertEqual(self.saved()["audit"]["attempt"], 2)
        self.assertEqual(self.calls[-2][-2], "test-session")
        self.assertIn("Revise final candidate", self.prompts[-2])
        self.assertNotIn("Revise final candidate", self.prompts[-1])

    def test_feedback_is_consumed_only_when_design_hands_off_to_audit(self):
        self.assertEqual(self.invoke(["--mode", "auto"]), 0)
        feedback = "Please investigate a specific interaction"
        self.exit_by_role = {"design": 1}
        self.assertEqual(self.invoke(["--audit", "--feedback", feedback, "--mode", "auto"]), 1)
        self.assertEqual(self.saved()["feedback"], feedback)
        self.exit_by_role.clear()
        self.blockers_by_stage[4] = ["Required check unavailable"]
        self.assertEqual(self.invoke(["--mode", "auto"]), 0)
        self.assertEqual(self.saved()["feedback"], feedback)
        self.assertEqual(self.invoke(["--dry-run"]), 0)
        self.assertIn("Next action: blocked", (self.logs / "preview.md").read_text(encoding="utf-8"))
        self.blockers_by_stage.clear()
        self.audit_reports = [self.audit_report("revise"), self.audit_report("ready")]
        count = len(self.prompts)
        self.assertEqual(self.invoke(["--feedback", feedback, "--mode", "auto"]), 0)
        self.assertIn(feedback, self.prompts[count])
        self.assertEqual(len(self.prompts[count:]), 4)
        for text in self.prompts[count + 1:]:
            self.assertNotIn(feedback, text)
        self.assertEqual(self.saved()["feedback"], "")

    def test_handoff_preview_matches_execution_after_design_report_interrupt(self):
        self.assertEqual(self.invoke(["--mode", "auto"]), 0)
        save = run.save

        def interrupt_after_design(root, state):
            save(root, state)
            if state["status"] == "awaiting_review" and state.get("audit", {}).get("next_actor") == "design":
                raise KeyboardInterrupt

        with patch.object(run, "save", side_effect=interrupt_after_design):
            self.assertEqual(self.invoke(["--audit", "--feedback", "Revise", "--mode", "auto"]), 130)
        state, count = self.saved(), len(self.calls)
        pending = dict(state, pending_decisions=["Business decision needed"])
        run.save(self.root, pending)
        self.assertEqual(self.invoke(["--dry-run"]), 0)
        self.assertIn("Next action: blocked", (self.logs / "preview.md").read_text(encoding="utf-8"))
        self.assertEqual(self.invoke(["--mode", "auto"]), 0)
        self.assertEqual(len(self.calls), count)
        run.save(self.root, state)
        self.assertEqual(self.invoke(["--dry-run"]), 0)
        preview = (self.logs / "preview.md").read_text(encoding="utf-8")
        self.assertTrue(preview.startswith("Independently audit"))
        self.assertEqual(self.saved(), state)
        self.assertEqual(self.invoke(["--mode", "auto"]), 0)
        self.assertEqual(len(self.calls), count + 1)
        self.assertEqual(self.prompts[-1], preview)

    def test_audit_settings_persist_and_new_run_archives_audit(self):
        config_path = self.root / "orchestrator/config.json"
        config = run.read_json(config_path)
        config["audit"] = {"model": "audit-model", "reasoning_effort": "high"}
        run.write_json(config_path, config)
        self.assertEqual(self.invoke(["--audit", "--mode", "auto"]), 0)
        before = self.saved()
        self.assertEqual(self.calls[-1][self.calls[-1].index("--model") + 1], "audit-model")
        config["audit"]["model"] = "next-audit-model"
        run.write_json(config_path, config)
        self.assertEqual(self.invoke(["--feedback", "Check another case", "--mode", "auto"]), 0)
        self.assertEqual(self.saved()["audit"]["model"], "audit-model")
        self.assertEqual(self.invoke(["--new-run", "--dry-run"]), 0)
        self.assertNotIn("audit", self.saved())
        self.assertFalse((self.root / "workspace/audit").exists())
        archive = run.experiment_dir(self.root, before)
        self.assertTrue((archive / "workspace/audit/audit_001/probe.txt").exists())


if __name__ == "__main__":
    unittest.main()
