"""Four-stage Codex runner. Python 3.10+, standard library only."""
import argparse
from contextlib import contextmanager
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from build_inputs import version
import runtime

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = {
    1: ["requirements_analysis.md", "formal_properties.md"],
    2: ["candidate_designs.md", "algorithm_specification.md", "pseudocode.md"],
    3: ["correctness_proof.md", "counterexample_analysis.md", "ChatHistory.tla",
        "ChatHistory.cfg", "verification_report.md"],
    4: ["complexity_analysis.md", "limitations.md", "traceability_matrix.md"],
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for retry in range(6):  # Allow brief Windows file-sharing conflicts.
        try:
            os.replace(temp, path)
            return
        except PermissionError:
            if retry == 5:
                raise
            time.sleep(0.05 * 2 ** retry)


def initial_state():
    return {"experiment": 1, "session_id": None, "current_stage": 1, "status": "pending",
            "log_dir": datetime.now().strftime("%Y-%m-%d_%H-%M-%S-%f"),
            "attempts": {str(n): 0 for n in OUTPUTS}, "feedback": "",
            "pending_decisions": []}


def save(root, state):
    write_json(root / "state/pipeline_state.json", state)


def stage_dir(root, stage):
    return root / "workspace" / f"stage_{stage}"


def next_attempt(state):
    attempts = dict(state["attempts"])
    attempts[str(state["current_stage"])] += 1
    return dict(state, attempts=attempts, status="running")


def execution_metadata(root, state, stage=None):
    stage = stage or state["current_stage"]
    pack = (stage_dir(root, stage) / "input.md").read_text(encoding="utf-8-sig")
    match = re.search(r"(?m)^Source: .*?, version (\S+)\.$", pack)
    if not match:
        raise ValueError("Input pack has no version; run orchestrator/build_inputs.py.")
    if match[1] != version((root / "requirements/requirements_EN.md").read_text(encoding="utf-8-sig")):
        raise ValueError("Input pack version is outdated; run orchestrator/build_inputs.py and reopen Stage 1.")
    return {"experiment": state.get("experiment", 1),
            "model": state.get("model"), "reasoning_effort": state.get("reasoning_effort"),
            "run_id": f"stage_{stage}_{state['attempts'][str(stage)]:03d}",
            "requirements_version": match[1],
            "algorithm_revision": (f"stage_2_{state['attempts']['2']:03d}" if stage >= 2 else None)}


def prompt(root, state):
    stage = state["current_stage"]
    paths = [root / "prompts" / f"stage_{stage}.md", stage_dir(root, stage) / "input.md"]
    predecessors = []
    for previous in range(1, stage):
        report = read_json(stage_dir(root, previous) / "stage_report.json")
        validate_report(root, previous, report, execution_metadata(root, state, previous))
        predecessors += [f"workspace/stage_{previous}/{name}"
                         for name in ["input.md"] + OUTPUTS[previous] + ["stage_report.json"]]
    parts = [
        f"Execute ONLY Stage {stage}. Write its deliverables under workspace/stage_{stage}/.",
        "Do not edit requirements, prompts, orchestrator, state, logs, or other stages.",
        "If an earlier algorithm needs changes, report a blocker so that stage can be reopened.",
        "Do not spawn agents or advance stages. Return only the final JSON report matching the schema.",
        "Document actual verification results in the deliverables; never invent tool outcomes.",
        "Use the current input pack and the approved predecessor files listed below.",
        "Do not read full requirements, later-stage materials, experiment archives, or unrelated files.",
        "Do not scan the repository, create hashes/manifests, or build artifact-checking frameworks.",
        "Return the final JSON through your response only. The controller owns stage_report.json.",
        "unresolved_obligations lists unfinished obligations of THIS stage, not scheduled later-stage work "
        "or requests to authorize the next stage. Stage 4 must consolidate all remaining obligations.",
        "Read and write text as UTF-8. Use English for all authored deliverables and report fields.",
        "Execution: " + json.dumps(execution_metadata(root, state)),
        "Label deliverables and verification evidence with these requirements, run and algorithm revisions.",
        "Required files: " + ", ".join(OUTPUTS[stage]),
        "Approved predecessor files (paths only):\n" + ("\n".join(predecessors) or "None."),
        "Pending human decisions: " + json.dumps(state["pending_decisions"], ensure_ascii=False),
        "Revision feedback: " + (state["feedback"] or "None."),
    ]
    if stage == 1:
        parts.append("Create only the two required Markdown deliverables. Put brief verification notes "
                     "inside them; do not create auxiliary scripts, reports or inventories.")
    if stage == 3:
        parts.append("Installed tool paths: " + json.dumps(runtime.tool_paths()) +
                     ". Use absolute executable paths; do not assume the shell PATH includes them.")
    for path in paths:
        parts.append(f"\n--- {path.relative_to(root).as_posix()} ---\n"
                     + path.read_text(encoding="utf-8-sig"))
    return "\n".join(parts)


def command(codex, root, state, report, previous_outputs=None):
    args = [codex, "exec", "--cd", str(root)]
    if state["session_id"]:
        args.append("resume")
    args += ["--ignore-user-config", "--strict-config",
             *runtime.config_args(root, state["current_stage"], previous_outputs),
             "--model", state["model"], "-c", "model_reasoning_effort=" + json.dumps(state["reasoning_effort"]),
             "--skip-git-repo-check", "--json", "--output-schema",
             str(root / "orchestrator/stage_report.schema.json"),
             "--output-last-message", str(report)]
    return args + ([state["session_id"]] if state["session_id"] else []) + ["-"]


def experiment_dir(root, state):
    return root / "logs" / state["log_dir"]


def log_prefix(root, state):
    stage = state["current_stage"]
    return experiment_dir(root, state) / f"stage_{stage}_{state['attempts'][str(stage)]:03d}"


def recover_session(root, state):
    path = log_prefix(root, state).with_suffix(".jsonl")
    sessions, completed = set(), False
    if path.exists():
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(event, dict):
                continue
            if event.get("type") == "thread.started" and event.get("thread_id"):
                sessions.add(event["thread_id"])
            elif event.get("type") == "turn.completed":
                completed = True
            elif event.get("type") == "turn.failed":
                completed = False
    if len(sessions) > 1 or (sessions and state["session_id"] and sessions != {state["session_id"]}):
        raise ValueError("Unexpected Codex session ID; inspect the JSONL log.")
    if sessions:
        state["session_id"] = sessions.pop()
    return completed


def validate_report(root, stage, report, metadata=None):
    if not isinstance(report, dict) or report.get("stage") != stage or not isinstance(report.get("summary"), str):
        raise ValueError("Invalid stage report.")
    for key in ("blockers", "unresolved_obligations"):
        if not isinstance(report.get(key), list) or any(not isinstance(x, str) for x in report[key]):
            raise ValueError(f"Invalid report field: {key}")
    if metadata and any(report.get(key) != value for key, value in metadata.items()):
        raise ValueError(f"Stage {stage} report belongs to a different run or version; reopen Stage {stage}.")
    if not report["blockers"]:
        for name in OUTPUTS[stage]:
            path = stage_dir(root, stage) / name
            if not path.is_file() or not path.read_text(encoding="utf-8-sig").strip():
                raise ValueError(f"Missing or empty deliverable: {path}")


def archive_outputs(root, first_stage, archive):
    """Move superseded artifacts out of the active workspace; never delete them."""
    moved = False
    for stage in range(first_stage, 5):
        for path in stage_dir(root, stage).iterdir():
            if path.name != "input.md":
                move_inside(root, path, archive / f"stage_{stage}" / path.name)
                moved = True
    return archive if moved else None


def move_inside(root, source, destination):
    if not all(p.resolve().is_relative_to(root.resolve()) for p in (source, destination)):
        raise ValueError("Archive paths must stay inside the workspace.")
    if destination.exists():
        raise ValueError(f"Archive already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(source), str(destination))


def new_experiment(root, state, args):
    number = state.get("experiment", 1)
    new_state = dict(initial_state(), experiment=number + 1)
    configure_model(root, new_state, args)  # Validate settings before moving existing results.
    archive = experiment_dir(root, state)
    if (archive / "pipeline_state.json").exists():
        raise ValueError(f"Experiment archive already exists: {archive}")
    write_json(archive / "pipeline_state.json", state)
    archive_outputs(root, 1, archive / "workspace")
    state.clear()
    state.update(new_state)
    save(root, state)
    print(f"Archived experiment {number}: {archive}. Next run starts a new Stage 1 session.")


def configure_model(root, state, args):
    defaults = read_json(root / "orchestrator/config.json")
    settings = {}
    for key in ("model", "reasoning_effort"):
        requested = getattr(args, key)
        value = requested or state.get(key) or defaults[key]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Invalid {key} in orchestrator/config.json.")
        if state["session_id"] and state.get(key) and value != state[key]:
            raise ValueError("Use --new-run to change the model or reasoning effort for a new experiment.")
        settings[key] = value
    state.update(settings)


def execute_stage(root, state, codex):
    stage = state["current_stage"]
    if stage > 1 and state["pending_decisions"]:
        raise ValueError("Resolve pending business decisions before Stage 2.")
    next_state = next_attempt(state)
    text = prompt(root, next_state)  # Check prerequisites before invalidating any artifacts.
    state.update(next_state)
    save(root, state)
    prefix = log_prefix(root, state)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    previous_outputs = archive_outputs(root, stage, prefix / "previous_outputs")
    if previous_outputs:
        text += (f"\nSuperseded outputs for reference: {previous_outputs.relative_to(root).as_posix()}/. "
                 "Read them if needed for revision or counterexample history; regenerate all required files.")
    prefix.with_suffix(".prompt.md").write_text(text, encoding="utf-8")
    report_path = prefix.with_suffix(".report.json")
    with prefix.with_suffix(".jsonl").open("wb") as stdout, prefix.with_suffix(".stderr.log").open("wb") as stderr:
        print(f"Stage {stage}; log: {prefix.with_suffix('.jsonl')}", flush=True)
        try:
            process = subprocess.run(command(codex, root, state, report_path, previous_outputs),
                                     cwd=root, input=text.encode("utf-8"), stdout=stdout, stderr=stderr)
        except OSError:
            state["status"] = "pending"
            raise
        finally:
            stdout.flush()
            completed = recover_session(root, state)
            save(root, state)
    if process.returncode != 0 or not completed or not state["session_id"]:
        if not state["session_id"] and prefix.with_suffix(".jsonl").stat().st_size == 0:
            state["status"] = "pending"  # Session creation failed; a fresh retry is safe.
        raise ValueError(f"Codex did not complete. Inspect {prefix}.jsonl and .stderr.log.")
    report = read_json(report_path)
    validate_report(root, stage, report)
    if stage == 1:
        extras = [p.name for p in stage_dir(root, stage).iterdir()
                  if p.name not in OUTPUTS[stage] + ["input.md"]]
        if extras:
            raise ValueError("Unexpected Stage 1 files: " + ", ".join(extras))
    report.update(execution_metadata(root, state))
    write_json(stage_dir(root, stage) / "stage_report.json", report)
    state["status"] = "awaiting_review"
    save(root, state)


def review(root, state, mode):
    stage = state["current_stage"]
    report = read_json(stage_dir(root, stage) / "stage_report.json")
    validate_report(root, stage, report, execution_metadata(root, state))
    blockers = report["blockers"] + state["pending_decisions"]
    print(f"\nStage {stage}: {report['summary']}")
    for item in blockers + report["unresolved_obligations"]:
        print("- " + item)
    automatic = mode == "auto" and stage in (2, 3)
    if automatic and (blockers or report["unresolved_obligations"]):
        return False
    if automatic:
        choice = "Y"
    elif not sys.stdin.isatty():
        print("Review requires an interactive terminal. Run the same command to resume.")
        return False
    else:
        print("Y/YES: approve and continue; N/NO: revise; Q/QUIT: pause.")
        print("Stage 1 approval confirms business semantics; Stage 4 approval is final human review.")
        choice = input("[Y/N/Q]: ").strip().upper()
    if choice in ("N", "NO"):
        feedback = input("Revision feedback: ").strip()
        if not feedback:
            return False
        state.update(status="pending", feedback=feedback)
    elif choice in ("Y", "YES"):
        if blockers:
            print("Resolve the listed blockers before approval.")
            return False
        state.update(current_stage=stage + 1, status="pending", feedback="")
        if stage == 4:
            state["status"] = "provisional" if report["unresolved_obligations"] else "completed"
    else:
        return False
    save(root, state)
    return True


def reopen(state, stage, feedback):
    if stage > min(state["current_stage"], 4):
        raise ValueError("Cannot skip unapproved stages.")
    state.update(current_stage=stage, status="pending", feedback=feedback)


@contextmanager
def lock(root):
    path = root / "state/pipeline.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x") as file:
            file.write(str(os.getpid()))
    except FileExistsError:
        raise ValueError("Another run holds state/pipeline.lock. Remove it only if that process has exited.") from None
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


def run_pipeline(root, state, args):
    if args.new_run:
        new_experiment(root, state, args)
    else:
        configure_model(root, state, args)
    if state["status"] == "running":
        recover_session(root, state)
        if not state["session_id"]:
            raise ValueError("Interrupted run has no session ID. Inspect its log before retrying.")
        state["status"] = "pending"
        save(root, state)
    if args.reopen:
        reopen(state, args.reopen, args.feedback)
        save(root, state)
    if state["current_stage"] > 4:
        print(state["status"])
        return 0
    if args.dry_run:
        path = experiment_dir(root, state) / "preview.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(prompt(root, next_attempt(state)), encoding="utf-8")
        print(f"Preview only; no Codex invocation: {path}")
        return 0
    codex = shutil.which(args.codex)
    if not codex:
        raise ValueError("Codex not found. Add it to PATH or use --codex.")
    while state["current_stage"] <= 4:
        if state["status"] != "awaiting_review":
            execute_stage(root, state, codex)
        if not review(root, state, args.mode):
            return 0
    print("Final package: " + state["status"])
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("guided", "auto"), default="guided")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--check-env", action="store_true")
    restart = parser.add_mutually_exclusive_group()
    restart.add_argument("--reopen", type=int, choices=range(1, 5))
    restart.add_argument("--new-run", action="store_true", help="Archive this experiment and start a fresh Stage 1 session")
    parser.add_argument("--model", help="Override orchestrator/config.json for a new experiment")
    parser.add_argument("--reasoning-effort", help="Reasoning level supported by the selected model, e.g. high or xhigh")
    parser.add_argument("--feedback", default="")
    parser.add_argument("--codex", default="codex")
    args = parser.parse_args(argv)
    if args.check_env:
        import check_env
        return check_env.main(args.codex)
    root = ROOT
    state_path = root / "state/pipeline_state.json"
    if args.status:
        state = read_json(state_path) if state_path.exists() else initial_state()
        print(json.dumps(state, ensure_ascii=False, indent=2))
        return 0
    try:
        with lock(root):
            state = read_json(state_path) if state_path.exists() else initial_state()
            try:
                return run_pipeline(root, state, args)
            except (KeyboardInterrupt, EOFError, OSError, ValueError, KeyError):
                save(root, state)
                raise
    except (KeyboardInterrupt, EOFError):
        print("Paused. Run the same command to resume.")
        return 130
    except (OSError, ValueError, KeyError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
