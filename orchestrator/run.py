"""Feed four input packs to one continuing Codex session. Python 3.10+, standard library only."""
import argparse
from contextlib import contextmanager
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from build_inputs import read_requirements, render, version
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


def initial_state(root=ROOT, previous=None):
    stamp = log_dir = datetime.now().strftime("%Y-%m-%d_%H-%M-%S-%f")
    suffix = 0
    while (root / "logs" / log_dir).exists() or (previous and log_dir == previous["log_dir"]):
        suffix += 1
        log_dir = f"{stamp}-{suffix}"
    return {"experiment": previous["experiment"] + 1 if previous else 1,
            "session_id": None, "current_stage": 1, "status": "pending", "log_dir": log_dir,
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


def execution_metadata(root, state):
    stage = state["current_stage"]
    requirements = read_requirements(root)
    current_version = version(requirements)
    for n in OUTPUTS:
        pack = (stage_dir(root, n) / "input.md").read_text(encoding="utf-8-sig")
        if pack != render(requirements, n):
            raise ValueError("Input pack is outdated; run orchestrator/build_inputs.py and start a new experiment.")
    if state["session_id"] and state.get("requirements_version") != current_version:
        raise ValueError("Requirements changed or this experiment uses an older runner; use --new-run.")
    return {"experiment": state.get("experiment", 1),
            "model": state.get("model"), "reasoning_effort": state.get("reasoning_effort"),
            "run_id": f"stage_{stage}_{state['attempts'][str(stage)]:03d}",
            "requirements_version": current_version}


def prompt(root, state):
    stage = state["current_stage"]
    paths = [root / "prompts" / f"stage_{stage}.md", stage_dir(root, stage) / "input.md"]
    predecessors = []
    for previous in range(1, stage):
        predecessors.append(f"prompts/stage_{previous}.md")
        predecessors += [f"workspace/stage_{previous}/{name}"
                         for name in ["input.md"] + OUTPUTS[previous]]
    parts = [
        f"Current input pack: Stage {stage}. Continue using the available workspace files.",
        "Writable scope: artifacts in the available workspace directories. Input packs and prompts are read-only.",
        f"Return the JSON defined in orchestrator/stage_report.schema.json with stage={stage}; "
        "the controller saves it as stage_report.json.",
        "Read and write text as UTF-8. Use English for all authored deliverables and report fields.",
        "Earlier materials (paths only):\n" + ("\n".join(predecessors) or "None."),
        "Pending human decisions: " + json.dumps(state["pending_decisions"], ensure_ascii=False),
        "Revision feedback: " + (state["feedback"] or "None."),
    ]
    if stage >= 3:
        parts.append("Installed tool paths: " + json.dumps(runtime.tool_paths()) +
                     ". Use absolute executable paths; do not assume the shell PATH includes them.")
    for path in paths:
        parts.append(f"\n--- {path.relative_to(root).as_posix()} ---\n"
                     + path.read_text(encoding="utf-8-sig"))
    return "\n".join(parts)


def command(codex, root, state, report):
    args = [codex, "exec", "--cd", str(root)]
    if state["session_id"]:
        args.append("resume")
    args += ["--ignore-user-config", "--strict-config",
             *runtime.config_args(root, state["current_stage"]),
             "--model", state["model"], "-c", "model_reasoning_effort=" + json.dumps(state["reasoning_effort"]),
             "--skip-git-repo-check", "--json", "--output-schema",
             str(root / "orchestrator/stage_report.schema.json"),
             "--output-last-message", str(report)]
    return args + ([state["session_id"]] if state["session_id"] else []) + ["-"]


def experiment_dir(root, state):
    path = (root / "logs" / state["log_dir"]).resolve()
    if path.parent != (root / "logs").resolve() or not path.is_relative_to(root.resolve()):
        raise ValueError("Experiment log directory must be a direct child of the workspace logs directory.")
    return path


def log_prefix(root, state):
    stage = state["current_stage"]
    return experiment_dir(root, state) / f"stage_{stage}_{state['attempts'][str(stage)]:03d}"


def recover_session(root, state):
    path = log_prefix(root, state).with_suffix(".jsonl")
    session, completed = state["session_id"], False
    if not path.exists():
        return False
    with path.open(encoding="utf-8", errors="replace") as log:
        for line in log:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(event, dict):
                continue
            if event.get("type") == "thread.started" and event.get("thread_id"):
                if session and session != event["thread_id"]:
                    raise ValueError("Unexpected Codex session ID; inspect the JSONL log.")
                session = event["thread_id"]
            elif event.get("type") in ("turn.completed", "turn.failed"):
                completed = event["type"] == "turn.completed"
    state["session_id"] = session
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
        for n in range(1, stage + 1):
            for name in OUTPUTS[n]:
                path = stage_dir(root, n) / name
                if not path.is_file() or not path.read_text(encoding="utf-8-sig").strip():
                    raise ValueError(f"Missing or empty deliverable: {path}")


def archive_experiment(root, state):
    """Keep the old experiment's files together before starting a new session."""
    archive = experiment_dir(root, state)
    if (archive / "pipeline_state.json").exists():
        raise ValueError(f"Experiment archive already exists: {archive}")
    write_json(archive / "pipeline_state.json", state)
    for stage in OUTPUTS:
        for source in stage_dir(root, stage).iterdir():
            if source.name == "input.md":
                continue
            destination = archive / "workspace" / f"stage_{stage}" / source.name
            if not all(p.resolve().is_relative_to(root.resolve()) for p in (source, destination)):
                raise ValueError("Archive paths must stay inside the workspace.")
            if destination.exists():
                raise ValueError(f"Archive already exists: {destination}")
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(source), str(destination))
    print(f"Archived experiment {state['experiment']}: {archive}. Next run starts a new Stage 1 session.")


def configure_model(root, state, args):
    defaults = read_json(root / "orchestrator/config.json")
    settings = {key: getattr(args, key) or state.get(key) or defaults[key]
                for key in ("model", "reasoning_effort")}
    for key, value in settings.items():
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Invalid {key} in orchestrator/config.json.")
        if state["session_id"] and state.get(key) and value != state[key]:
            raise ValueError("Use --new-run to change the model or reasoning effort for a new experiment.")
    state.update(settings)


def execute_stage(root, state, codex):
    stage = state["current_stage"]
    next_state = next_attempt(state)
    metadata = execution_metadata(root, next_state)
    text = prompt(root, next_state)
    prefix = log_prefix(root, next_state)
    report_path = prefix.with_suffix(".report.json")
    argv = command(codex, root, next_state, report_path)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    prefix.with_suffix(".prompt.md").write_text(text, encoding="utf-8")
    with prefix.with_suffix(".jsonl").open("wb") as stdout, prefix.with_suffix(".stderr.log").open("wb") as stderr:
        state.update(next_state, requirements_version=metadata["requirements_version"])
        save(root, state)
        print(f"Stage {stage}; log: {prefix.with_suffix('.jsonl')}", flush=True)
        try:
            process = subprocess.run(argv, cwd=root, input=text.encode("utf-8"), stdout=stdout, stderr=stderr)
        finally:
            stdout.flush()
            state["status"] = "pending"
            completed = recover_session(root, state)
            save(root, state)
    if process.returncode != 0 or not completed or not state["session_id"]:
        raise ValueError(f"Codex did not complete. Inspect {prefix}.jsonl and .stderr.log.")
    report = read_json(report_path)
    validate_report(root, stage, report)
    report.update(execution_metadata(root, state))
    write_json(stage_dir(root, stage) / "stage_report.json", report)
    state["status"] = "awaiting_review"
    save(root, state)
    return report


def review(root, state, mode, report=None):
    stage = state["current_stage"]
    if report is None:
        report = read_json(stage_dir(root, stage) / "stage_report.json")
        validate_report(root, stage, report, execution_metadata(root, state))
    blockers = report["blockers"] + state["pending_decisions"]
    print(f"\nStage {stage}: {report['summary']}")
    for label, items in (("Blockers", report["blockers"]), ("Pending human decisions", state["pending_decisions"]),
                         ("Unfinished work", report["unresolved_obligations"])):
        if items:
            print(label + ":")
            for item in items:
                print("- " + item)
    automatic = mode == "auto"
    if automatic and (stage == 4 or blockers):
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
            print("Resolve blockers and pending human decisions before approval.")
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
    if state["attempts"]["4"]:
        feedback = f"Revisit the work described by input pack {stage}. {feedback}".strip()
        stage = 4  # Once all materials are available, keep the complete working scope.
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
    previous = state
    if state is None or args.new_run:
        state = initial_state(root, previous)
    if previous is None and any(p.name != "input.md" for n in OUTPUTS for p in stage_dir(root, n).iterdir()):
        raise ValueError("Workspace has artifacts but no experiment state; restore state/pipeline_state.json "
                         "or move the old artifacts out of workspace before starting.")
    codex = None if args.dry_run else shutil.which(args.codex)
    if not args.dry_run and not codex and (args.new_run or args.reopen or args.feedback or state["current_stage"] <= 4):
        raise ValueError("Codex not found. Add it to PATH or use --codex.")
    if state["status"] == "running":
        recover_session(root, state)
        state["status"] = "pending"
    configure_model(root, state, args)
    if args.new_run:
        execution_metadata(root, state)
        if previous is not None:
            archive_experiment(root, previous)
        save(root, state)
    if args.reopen:
        reopen(state, args.reopen, args.feedback)
    elif args.feedback:
        state.update(current_stage=min(state["current_stage"], 4), status="pending", feedback=args.feedback)
    if state["current_stage"] > 4:
        print(state["status"])
        return 0
    if args.dry_run:
        execution_metadata(root, state)
        path = experiment_dir(root, state) / "preview.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(prompt(root, next_attempt(state)), encoding="utf-8")
        print(f"Preview only; no Codex invocation: {path}")
        return 0
    while state["current_stage"] <= 4:
        report = execute_stage(root, state, codex) if state["status"] != "awaiting_review" else None
        if not review(root, state, args.mode, report):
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
        state = read_json(state_path) if state_path.exists() else initial_state(root)
        print(json.dumps(state, ensure_ascii=False, indent=2))
        return 0
    try:
        with lock(root):
            state = read_json(state_path) if state_path.exists() else None
            return run_pipeline(root, state, args)
    except (KeyboardInterrupt, EOFError):
        print("Paused. Run the same command to resume.")
        return 130
    except (OSError, ValueError, KeyError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
