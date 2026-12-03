"""Offline tests for progressive design, audit, repair and session continuity."""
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
import check_env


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
        self.state = run.initial_state(self.root)
        self.logs = run.experiment_dir(self.root, self.state)
        run.save(self.root, self.state)
        self.calls, self.prompts, self.audit_reports = [], [], []
        self.stage4_reports = []
        self.startup_failure = False
        self.skipped_outputs = set()
        self.obligations_by_stage, self.blockers_by_stage, self.revisions_by_stage = {}, {}, {}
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
                      "unresolved_obligations": self.obligations_by_stage.get(stage, [])}
            if stage == 4 and self.stage4_reports:
                report.update(self.stage4_reports.pop(0))
        run.write_json(report_path, report)
        code = self.exit_by_role.get("audit" if audit else "design", 0)
        for event in ({"type": "thread.started", "thread_id": "audit-session" if audit else "test-session"},
                      {"type": "turn.completed" if code == 0 else "turn.failed"}):
            stdout.write((json.dumps(event) + "\n").encode("utf-8"))
        stdout.flush()
        return run.subprocess.CompletedProcess(args, code)

    def audit_report(self, decision):
        finding = {"id": "A-01", "kind": "verification", "claim": "Missing interaction check",
                   "evidence": ["model.tla:10"], "impact": "Concurrent behavior is untested", "action": "Check it"}
        return {"decision": decision, "summary": "Offline audit",
                "scope": [{"area": area, "conclusion": "Reviewed", "evidence": ["audit_notes.md"], "unfinished": []}
                          for area in ("semantics", "verification", "efficiency")],
                "findings": [finding] if decision == "revise" else [],
                "limitations": ["External resource unavailable"] if decision == "blocked" else []}

    def invoke(self, args=None, codex="fake-codex.exe"):
        self.output = io.StringIO()
        with patch.object(run, "ROOT", self.root), \
             patch.object(run.subprocess, "run", side_effect=self.fake_run), \
             patch.object(run.shutil, "which", return_value=codex), \
             patch.object(run.runtime, "tool_paths", return_value={"python": sys.executable, "java": None}), \
             patch.object(sys.stdin, "isatty", return_value=False), \
             patch("builtins.input", side_effect=AssertionError("Unexpected interactive prompt")), \
             redirect_stdout(self.output), redirect_stderr(self.output):
            return run.main(args or [])

    def test_full_design_audit_repair_loop_uses_two_continuous_sessions(self):
        self.audit_reports = [self.audit_report("revise"), self.audit_report("ready")]
        self.obligations_by_stage = {1: ["Later proof"], 3: ["Later optimization"]}
        self.stage4_reports = [{"unresolved_obligations": ["Finish verification"]}, {},
                               {"unresolved_obligations": ["Repair in progress"]}, {}]
        self.assertEqual(self.invoke(["--model", "test-model", "--reasoning-effort", "high"]), 0)
        state = self.saved()
        self.assertEqual((state["current_stage"], state["status"], state["audit"]["next_actor"]), (4, "ready", "done"))
        self.assertEqual(state["attempts"], {"1": 1, "2": 1, "3": 1, "4": 4})
        self.assertEqual(len(self.calls), 9)
        for index, args in enumerate(self.calls):
            audit = index in (5, 8)
            self.assertEqual(Path(args[args.index("--output-schema") + 1]).name,
                             "audit_report.schema.json" if audit else "stage_report.schema.json")
            self.assertEqual("resume" in args, index not in (0, 5))
            if "resume" in args:
                self.assertEqual(args[-2], "audit-session" if audit else "test-session")
            if not audit:
                self.assertEqual(args[args.index("--model") + 1], "test-model")
                self.assertIn('model_reasoning_effort="high"', args)
        self.assertIn("audit_001.report.json", self.prompts[6])
        self.assertIn("audit_001.report.json", self.prompts[7])
        self.assertIn("stage_4/stage_report.json", self.prompts[8])
        self.assertEqual(self.invoke(), 0)
        self.assertEqual(len(self.calls), 9)

    def test_missing_state_with_artifacts_requires_explicit_recovery(self):
        path = self.root / "state/pipeline_state.json"
        path.unlink()
        orphan = run.stage_dir(self.root, 1) / "requirements_analysis.md"
        orphan.write_text("Old experiment", encoding="utf-8")
        self.assertEqual(self.invoke(["--new-run"]), 1)
        self.assertIn("no experiment state", self.output.getvalue())
        self.assertEqual(orphan.read_text(), "Old experiment")
        self.assertFalse(path.exists())
        orphan.unlink()
        self.assertEqual(self.invoke(), 0)
        self.assertEqual(self.saved()["status"], "ready")

    def test_design_blockers_stop_progress_until_feedback(self):
        for stage in (1, 4):
            with self.subTest(stage=stage):
                self.blockers_by_stage = {stage: ["Business decision needed"]}
                self.obligations_by_stage = {stage: ["Unfinished verification"]}
                self.assertEqual(self.invoke(["--new-run"]), 0)
                state, count = self.saved(), len(self.calls)
                self.assertEqual((state["current_stage"], state["status"]), (stage, "reported"))
                self.assertEqual(state["audit"]["attempt"], 0)
                self.assertEqual(self.invoke(["--dry-run"]), 0)
                self.assertIn("Next action: blocked", (run.experiment_dir(self.root, state) / "preview.md").read_text(encoding="utf-8"))
                self.assertEqual(self.invoke(), 0)
                self.assertEqual(len(self.calls), count)
                self.assertIn(f"Stage {stage}: Offline test.", self.output.getvalue())
                self.assertIn("Blockers:\n- Business decision needed", self.output.getvalue())
                self.assertIn("Unfinished work:\n- Unfinished verification", self.output.getvalue())
                self.blockers_by_stage.clear()
                self.obligations_by_stage.clear()
                self.assertEqual(self.invoke(["--feedback", "Decision supplied"]), 0)
                self.assertIn("Decision supplied", self.prompts[count])
                self.assertEqual(self.saved()["status"], "ready")

    def test_failed_session_creation_allows_fresh_retry(self):
        self.startup_failure = True
        self.assertEqual(self.invoke(), 1)
        self.assertEqual((self.saved()["status"], self.saved()["session_id"]), ("pending", None))
        self.startup_failure = False
        self.assertEqual(self.invoke(), 0)
        self.assertNotIn("resume", self.calls[1])
        self.assertTrue((self.logs / "stage_1_002.jsonl").exists())

    def test_failed_design_and_audit_resume_the_correct_actor(self):
        self.assertEqual(self.invoke(), 0)
        self.revisions_by_stage[4] = {"workspace/stage_2/pseudocode.md": "Partial edit"}
        for role in ("design", "audit"):
            with self.subTest(role=role):
                self.exit_by_role = {role: 1}
                self.assertEqual(self.invoke(["--feedback", "Revise"]), 1)
                self.assertEqual(self.saved()["audit"]["next_actor"], role)
                count = len(self.calls)
                self.exit_by_role.clear()
                self.revisions_by_stage.clear()
                self.assertEqual(self.invoke(), 0)
                self.assertEqual(self.calls[count][-2], "audit-session" if role == "audit" else "test-session")
                self.assertEqual(self.saved()["status"], "ready")
        self.assertEqual((self.root / "workspace/stage_2/pseudocode.md").read_text(), "Partial edit")

    def test_interrupted_start_recovers_session_or_retries(self):
        for events in ("", '{"type":"thread.started","thread_id":"test-session"}\n'):
            self.doCleanups()
            self.setUp()
            run.configure_model(self.root, self.state, type("Args", (), {"model": None, "reasoning_effort": None})())
            self.state.update(status="running", requirements_version=build_inputs.version(build_inputs.read_requirements(self.root)))
            self.state["attempts"]["1"] = 1
            self.logs.mkdir(parents=True)
            run.save(self.root, self.state)
            (self.logs / "stage_1_001.jsonl").write_text(events, encoding="utf-8")
            if events:
                self.assertEqual(self.invoke(["--model", "different-model"]), 1)
                self.assertEqual(self.saved(), self.state)
            count = len(self.calls)
            self.assertEqual(self.invoke(), 0)
            self.assertEqual("resume" in self.calls[count], bool(events))
            self.assertEqual(self.saved()["status"], "ready")

    def test_preflight_errors_preserve_existing_state(self):
        self.assertEqual(self.invoke(), 0)
        before = self.saved()
        for args, codex in ((["--feedback", "Revise"], None), (["--new-run"], None),
                            (["--model", "different-model"], "fake-codex.exe"),
                            (["--new-run", "--dry-run", "--reasoning-effort", " "], "fake-codex.exe")):
            with self.subTest(args=args):
                self.assertEqual(self.invoke(args, codex=codex), 1)
                self.assertEqual(self.saved(), before)
        self.assertFalse((self.logs / "pipeline_state.json").exists())
        (self.root / "workspace/stage_1/input.md").write_text("Stale input", encoding="utf-8")
        self.assertEqual(self.invoke(["--feedback", "Revise"]), 1)
        self.assertEqual(self.saved(), before)

    def test_missing_deliverables_cannot_advance(self):
        self.skipped_outputs = {"formal_properties.md"}
        self.assertEqual(self.invoke(), 1)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.saved()["current_stage"], 1)

    def test_dry_run_preserves_state_even_when_input_is_stale(self):
        preview = self.logs / "preview.md"
        for stale in (False, True):
            preview.unlink(missing_ok=True)
            if stale:
                (self.root / "workspace/stage_1/input.md").write_text("Stale input", encoding="utf-8")
            self.assertEqual(self.invoke(["--dry-run", "--model", "preview-model"]), int(stale))
            self.assertEqual(self.calls, [])
            self.assertEqual(preview.exists(), not stale)
            self.assertEqual(self.saved(), self.state)

    def test_stage_inputs_are_reproducible_and_checked_before_archiving(self):
        text = build_inputs.read_requirements(self.root)
        combined = ""
        for stage in range(1, 5):
            actual = (run.stage_dir(self.root, stage) / "input.md").read_text(encoding="utf-8")
            self.assertEqual(actual, build_inputs.render(text, stage))
            combined += actual
        for number, level in (("10", 2), ("17", 2), ("19", 2), ("18.1", 3), ("18.2", 3)):
            self.assertEqual(combined.count(build_inputs.section(text, number, level)[level - 2:]), 1)
        for stage in run.OUTPUTS:
            path = run.stage_dir(self.root, stage) / "input.md"
            path.write_text("Stale content", encoding="utf-8")
            self.assertEqual(self.invoke(["--new-run"]), 1)
            self.assertEqual(self.saved(), self.state)
            self.assertFalse((self.logs / "pipeline_state.json").exists())
            path.write_text(build_inputs.render(text, stage), encoding="utf-8")
        self.assertEqual(self.calls, [])

    def test_prompts_supply_only_available_inputs_and_exclude_experiment_notes(self):
        self.assertEqual(self.invoke(), 0)
        for stage, text in enumerate(self.prompts[:4], 1):
            self.assertIn(f"--- workspace/stage_{stage}/input.md ---", text)
            self.assertNotIn("Offline test fixture only.", text)
            for previous in range(1, stage):
                self.assertIn(f"workspace/stage_{previous}/input.md", text)
                self.assertNotIn(f"--- workspace/stage_{previous}/input.md ---", text)
            for later in range(stage + 1, 5):
                self.assertNotIn(f"workspace/stage_{later}/input.md", text)
        for text in self.prompts:
            for excluded in ("issues.md", "requirements_EN.md", "requirements_version", "run_id", '"model":',
                             "Revision feedback:"):
                self.assertNotIn(excluded, text)
        for text in self.prompts[2:]:
            self.assertIn('"tlc": "' + (self.root / ".tools/tla2tools.jar").as_posix() + '"', text)
        self.assertTrue(all(f"workspace/stage_{n}/input.md" in self.prompts[-1] for n in range(1, 5)))

    def test_section_ignores_headings_in_code_fences(self):
        for fence in ("```", "~~~~", "````"):
            body = "# Comment\n## 2. Code heading\n" + ("```\n" if len(fence) > 3 else "")
            expected = f"## 1. Real section\n\n{fence}python\n{body}{fence}\nAfter code.\n"
            text = "```\n## 1. Fake section\n```\n" + expected + "\n## 2. Next\n"
            self.assertEqual(build_inputs.section(text, "1"), expected)

    def test_input_edit_during_execution_prevents_handoff(self):
        self.revisions_by_stage[1] = {"workspace/stage_1/input.md": "Changed during execution"}
        self.assertEqual(self.invoke(), 1)
        self.assertEqual(self.saved()["status"], "pending")
        self.assertFalse((self.root / "workspace/stage_1/stage_report.json").exists())

    def test_stale_report_is_rejected_before_advancing(self):
        self.blockers_by_stage[1] = ["Decision needed"]
        self.assertEqual(self.invoke(), 0)
        path = self.root / "workspace/stage_1/stage_report.json"
        report = run.read_json(path)
        run.write_json(path, dict(report, run_id="stage_1_000"))
        self.assertEqual(self.invoke(), 1)
        self.assertEqual(len(self.calls), 1)

    def test_requirement_version_change_requires_new_experiment(self):
        self.assertEqual(self.invoke(), 0)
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
        self.assertEqual(self.invoke(["--feedback", "Revise"]), 1)
        self.assertEqual(len(self.calls), 5)
        self.assertEqual(self.invoke(["--new-run"]), 0)
        self.assertEqual(self.saved()["requirements_version"], "2.0")

    def test_feedback_preserves_unaffected_outputs_and_reopens_audit(self):
        self.assertEqual(self.invoke(), 0)
        path = self.root / "workspace/stage_4/limitations.md"
        path.write_text("Preserve unaffected work", encoding="utf-8")
        self.skipped_outputs = {"limitations.md"}
        before = self.saved()
        self.assertEqual(self.invoke(["--dry-run", "--feedback", "Revise"]), 0)
        self.assertEqual(self.saved(), before)
        preview = (self.logs / "preview.md").read_text(encoding="utf-8")
        self.assertEqual(self.invoke(["--feedback", "Revise"]), 0)
        self.assertEqual(path.read_text(), "Preserve unaffected work")
        self.assertEqual(self.prompts[-2], preview)
        self.assertEqual(self.calls[-2][-2], "test-session")
        self.assertEqual(self.calls[-1][-2], "audit-session")
        self.assertEqual(self.saved()["audit"]["attempt"], 2)

    def test_archive_paths_and_controller_lock(self):
        for invalid in ("..", "../..", "", str(self.root.parent)):
            with self.assertRaisesRegex(ValueError, "Experiment log directory"):
                run.experiment_dir(self.root, dict(self.state, log_dir=invalid))
        with run.lock(self.root):
            with self.assertRaisesRegex(ValueError, "Another run"):
                with run.lock(self.root):
                    self.fail("Second controller acquired lock")

    def test_new_experiment_archives_both_sessions_and_uses_new_settings(self):
        config_path = self.root / "orchestrator/config.json"
        config = run.read_json(config_path)
        config["audit"] = {"model": "audit-model", "reasoning_effort": "high"}
        run.write_json(config_path, config)
        self.assertEqual(self.invoke(), 0)
        self.assertEqual(self.calls[-1][self.calls[-1].index("--model") + 1], "audit-model")
        config["audit"]["model"] = "next-audit-model"
        run.write_json(config_path, config)
        self.assertEqual(self.invoke(["--feedback", "Revise"]), 0)
        before = self.saved()
        self.assertEqual(before["audit"]["model"], "audit-model")
        with patch.object(run, "datetime") as clock:
            clock.now.return_value.strftime.return_value = before["log_dir"]
            self.assertEqual(self.invoke(["--new-run", "--dry-run", "--model", "new-model"]), 0)
        state = self.saved()
        self.assertEqual((state["experiment"], state["current_stage"], state["session_id"]), (2, 1, None))
        self.assertNotEqual(state["log_dir"], before["log_dir"])
        self.assertEqual((state["audit"]["session_id"], state["audit"]["attempt"]), (None, 0))
        self.assertEqual(state["audit"]["model"], "next-audit-model")
        self.assertEqual(run.read_json(self.logs / "pipeline_state.json"), before)
        self.assertTrue((self.logs / "workspace/audit/audit_001/probe.txt").exists())
        self.assertTrue((self.logs / "workspace/stage_1/requirements_analysis.md").exists())
        self.assertFalse((self.root / "workspace/audit").exists())
        self.assertEqual([p.name for p in run.stage_dir(self.root, 1).iterdir()], ["input.md"])
        count = len(self.calls)
        self.assertEqual(self.invoke(), 0)
        self.assertNotIn("resume", self.calls[count])
        self.assertNotIn("resume", self.calls[-1])
        self.assertEqual(self.calls[count][self.calls[count].index("--model") + 1], "new-model")

    def test_permissions_separate_inputs_artifacts_audit_and_controller_files(self):
        self.audit_reports = [self.audit_report("revise"), self.audit_report("ready")]
        self.assertEqual(self.invoke(), 0)
        for index, args in enumerate(self.calls):
            audit = index in (4, 6)
            stage = min(index + 1, 4)
            rules = next(x for x in args if x.startswith("permissions.crdt_stage.filesystem="))
            self.assertNotIn(f'"{self.root.as_posix()}"=', rules)
            self.assertIn('":minimal"="read"', rules)
            self.assertIn("--ignore-user-config", args)
            self.assertIn("project_doc_max_bytes=0", args)
            self.assertIn("plugins._default.enabled=false", args)
            self.assertIn('web_search="disabled"', args)
            for n in range(1, stage + 1):
                directory = run.stage_dir(self.root, n).as_posix()
                self.assertIn(f'"{directory}"="{"read" if audit else "write"}"', rules)
                self.assertIn(f'"{directory}/input.md"="read"', rules)
            for later in range(stage + 1, 5):
                self.assertNotIn(run.stage_dir(self.root, later).as_posix(), rules)
            for hidden in ("issues.md", "requirements_EN.md", "state/pipeline_state.json"):
                self.assertNotIn(hidden, rules)
            self.assertNotIn(f'"{self.logs.as_posix()}"=', rules)
        rules = next(x for x in self.calls[-1] if x.startswith("permissions.crdt_stage.filesystem="))
        self.assertIn(f'"{(self.root / "workspace/audit/audit_002").as_posix()}"="write"', rules)
        self.assertNotIn(f'"{(self.root / "workspace/audit/audit_001").as_posix()}"="write"', rules)
        report = self.root / "workspace/stage_4/../stage_4/stage_report.json"
        audit_dir = self.root / "workspace/audit/audit_002/../audit_002"
        with patch.object(run.runtime, "tool_paths", return_value={"python": sys.executable, "java": None}):
            rules = next(x for x in run.runtime.config_args(self.root, 4, audit_dir, [report])
                         if x.startswith("permissions.crdt_stage.filesystem="))
        self.assertIn(f'"{report.resolve().as_posix()}"="read"', rules)
        self.assertIn(f'"{audit_dir.resolve().as_posix()}"="write"', rules)
        self.assertNotIn("..", rules)

    def test_java_shim_resolves_to_runtime_directory(self):
        runtime = run.runtime
        runtime.tool_paths.cache_clear()
        self.addCleanup(runtime.tool_paths.cache_clear)
        home = self.root / "jdk"
        java = home / "bin" / ("java.exe" if sys.platform == "win32" else "java")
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
            runtime.tool_paths.cache_clear()
            result.stderr = "    java.home = relative/path\n"
            with self.assertRaisesRegex(ValueError, "Cannot determine java.home"):
                runtime.tool_paths()

    def test_audit_report_validation_and_blocked_retry(self):
        for change in ({"findings": []}, {"decision": "ready"}, {"scope": []}, {"findings": [{"id": "A-01"}]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                run.validate_audit_report(dict(self.audit_report("revise"), **change))
        with self.assertRaises(ValueError):
            run.validate_audit_report(dict(self.audit_report("blocked"), limitations=[]))
        scope = self.audit_report("ready")["scope"]
        for invalid in (scope[:2], scope + [scope[0]], ["Unstructured scope"],
                        [dict(scope[0], conclusion=""), *scope[1:]]):
            with self.subTest(scope=invalid), self.assertRaises(ValueError):
                run.validate_audit_report(dict(self.audit_report("ready"), scope=invalid))
        for change in ({"unfinished": ["Check concurrent histories"]}, {"evidence": []}):
            report = self.audit_report("revise")
            report["scope"][1].update(change)
            run.validate_audit_report(report)
            with self.assertRaises(ValueError):
                run.validate_audit_report(dict(report, decision="ready", findings=[]))
        unfinished = self.audit_report("ready")
        unfinished["scope"][1]["unfinished"] = ["Check concurrent histories"]
        self.audit_reports = [unfinished]
        self.assertEqual(self.invoke(), 1)
        self.assertNotEqual(self.saved()["status"], "ready")
        self.assertEqual(self.saved()["audit"]["report_attempt"], 0)
        self.audit_reports = [self.audit_report("blocked")]
        self.assertEqual(self.invoke(), 0)
        self.assertEqual(self.saved()["audit"]["status"], "blocked")
        self.assertEqual(len(self.calls), 6)
        self.assertEqual(self.invoke(), 0)
        self.assertEqual(self.calls[-1][-2], "audit-session")
        self.assertEqual(self.saved()["status"], "ready")

    def test_interrupted_audit_report_is_validated_before_routing(self):
        self.audit_reports = [dict(self.audit_report("ready"), scope=[])]
        self.assertEqual(self.invoke(), 1)
        self.assertEqual(self.saved()["audit"]["report_attempt"], 0)
        save = run.save

        def interrupt_after_report(root, state):
            save(root, state)
            if state["audit"]["status"] == "reported":
                raise KeyboardInterrupt

        with patch.object(run, "save", side_effect=interrupt_after_report):
            self.assertEqual(self.invoke(), 130)
        state = self.saved()
        self.assertEqual(self.invoke(["--dry-run"]), 0)
        self.assertIn("Next action: report", (self.logs / "preview.md").read_text(encoding="utf-8"))
        self.assertEqual(self.saved(), state)
        report_path = run.log_prefix(self.root, state, True).with_suffix(".report.json")
        report = run.read_json(report_path)
        run.write_json(report_path, dict(report, run_id="audit_000"))
        count = len(self.calls)
        self.assertEqual(self.invoke(), 1)
        self.assertEqual(self.saved(), state)
        run.write_json(report_path, report)
        self.assertEqual(self.invoke(), 0)
        self.assertEqual(len(self.calls), count)
        self.assertEqual(self.saved()["status"], "ready")

    def test_feedback_is_consumed_only_after_valid_design_handoff(self):
        self.assertEqual(self.invoke(), 0)
        feedback = "Please investigate an interaction"
        self.exit_by_role = {"design": 1}
        self.assertEqual(self.invoke(["--feedback", feedback]), 1)
        self.assertEqual(self.saved()["feedback"], feedback)
        self.exit_by_role.clear()
        self.blockers_by_stage[4] = ["Required check unavailable"]
        self.assertEqual(self.invoke(), 0)
        self.assertEqual(self.saved()["feedback"], feedback)
        self.blockers_by_stage.clear()
        self.audit_reports = [self.audit_report("revise"), self.audit_report("ready")]
        count = len(self.prompts)
        self.assertEqual(self.invoke(["--feedback", feedback]), 0)
        self.assertEqual(len(self.prompts[count:]), 4)
        self.assertIn(feedback, self.prompts[count])
        self.assertTrue(all(feedback not in text for text in self.prompts[count + 1:]))
        self.assertEqual(self.saved()["feedback"], "")

    def test_handoff_preview_matches_execution_after_design_report_interrupt(self):
        save = run.save

        def interrupt_after_design(root, state):
            save(root, state)
            if state["current_stage"] == 4 and state["status"] == "reported":
                raise KeyboardInterrupt

        for unfinished in (False, True):
            with self.subTest(unfinished=unfinished):
                self.stage4_reports = [{"unresolved_obligations": ["Finish repair"] if unfinished else []}]
                with patch.object(run, "save", side_effect=interrupt_after_design):
                    self.assertEqual(self.invoke(["--new-run"]), 130)
                state, count = self.saved(), len(self.calls)
                self.assertEqual(self.invoke(["--dry-run"]), 0)
                preview = (run.experiment_dir(self.root, state) / "preview.md").read_text(encoding="utf-8")
                self.assertTrue(preview.startswith("Current input pack" if unfinished else "Independently audit"))
                self.assertEqual(self.saved(), state)
                self.assertEqual(self.invoke(), 0)
                self.assertEqual(len(self.calls), count + (2 if unfinished else 1))
                self.assertEqual(self.prompts[count], preview)

    @unittest.skipUnless(sys.platform == "win32", "Windows PowerShell probe")
    def test_environment_probe_checks_directory_access_and_native_exit(self):
        root = self.root / "space ' $(unused)"
        stage = root / "workspace/stage_3"
        stage.mkdir(parents=True)
        argument = "literal ' $(Write-Output unexpected)"
        for code in (0, 7):
            argv = [sys.executable, "-c", f"import os, sys; print(os.getcwd()); print(sys.argv[1]); sys.exit({code})", argument]
            result = check_env.check(check_env.shell_command(argv, root))
            self.assertEqual(result["ok"], code == 0)
            self.assertIn(str(stage), result["output"])
            self.assertIn(argument, result["output"])
        stage.rmdir()
        self.assertFalse(check_env.check(check_env.shell_command([sys.executable, "--version"], root))["ok"])


if __name__ == "__main__":
    unittest.main()
