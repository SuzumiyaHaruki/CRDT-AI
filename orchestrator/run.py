"""Four-stage Codex runner. Python 3.10+, standard library only."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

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
    return {"session_id": None, "current_stage": 1, "status": "pending",
            "attempts": {str(n): 0 for n in OUTPUTS}, "feedback": "",
            "pending_decisions": ["EX-02 未读语义待用户确认"]}


def save(root, state):
    write_json(root / "state/pipeline_state.json", state)


def stage_dir(root, stage):
    return root / "workspace" / f"stage_{stage}"


def prompt(root, state):
    stage = state["current_stage"]
    paths = [root / "requirements/requirements_EN.md", root / "state/notes.md",
             root / "prompts" / f"stage_{stage}.md", stage_dir(root, stage) / "input.md"]
    for previous in range(1, stage):
        paths += [stage_dir(root, previous) / name
                  for name in OUTPUTS[previous] + ["stage_report.json"]]
    parts = [
        f"Execute ONLY Stage {stage}. Write its deliverables under workspace/stage_{stage}/.",
        "Do not edit requirements, prompts, orchestrator, state, logs, or other stages.",
        "If an earlier algorithm needs changes, report a blocker so that stage can be reopened.",
        "Do not spawn agents or advance stages. Return only the final JSON report matching the schema.",
        "Document actual verification results in the deliverables; never invent tool outcomes.",
        "Required files: " + ", ".join(OUTPUTS[stage]),
        "Pending human decisions: " + json.dumps(state["pending_decisions"], ensure_ascii=False),
        "Revision feedback: " + (state["feedback"] or "None."),
    ]
    for path in paths:
        parts.append(f"\n--- {path.relative_to(root).as_posix()} ---\n"
                     + path.read_text(encoding="utf-8-sig"))
    return "\n".join(parts)


def command(codex, root, session_id, report):
    args = [codex, "exec", "--sandbox", "workspace-write", "--cd", str(root),
            "-c", 'approval_policy="never"']
    if session_id:
        args.append("resume")
    args += ["--skip-git-repo-check", "--json", "--output-schema",
             str(root / "orchestrator/stage_report.schema.json"),
             "--output-last-message", str(report)]
    return args + ([session_id] if session_id else []) + ["-"]


def log_prefix(root, state):
    stage = state["current_stage"]
    return root / "logs" / f"stage_{stage}_{state['attempts'][str(stage)]:03d}"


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
            if event.get("type") == "turn.completed":
                completed = True
            if event.get("type") == "turn.failed":
                completed = False
    if len(sessions) > 1 or (sessions and state["session_id"] and sessions != {state["session_id"]}):
        raise ValueError("Unexpected Codex session ID; inspect the JSONL log.")
    if sessions:
        state["session_id"] = sessions.pop()
    return completed


def validate_report(root, stage, report):
    if not isinstance(report, dict) or report.get("stage") != stage or not isinstance(report.get("summary"), str):
        raise ValueError("Invalid stage report.")
    for key in ("blockers", "unresolved_obligations"):
        if not isinstance(report.get(key), list) or any(not isinstance(x, str) for x in report[key]):
            raise ValueError(f"Invalid report field: {key}")
    if not report["blockers"]:
        for name in OUTPUTS[stage]:
            path = stage_dir(root, stage) / name
            if not path.is_file() or not path.read_text(encoding="utf-8-sig").strip():
                raise ValueError(f"Missing or empty deliverable: {path}")


def execute_stage(root, state, codex):
    stage = state["current_stage"]
    if stage > 1 and state["pending_decisions"]:
        raise ValueError("Resolve pending business decisions before Stage 2.")
    text = prompt(root, state)
    state["attempts"][str(stage)] += 1
    state["status"] = "running"
    save(root, state)
    prefix = log_prefix(root, state)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    report_path = prefix.with_suffix(".report.json")
    with prefix.with_suffix(".jsonl").open("wb") as stdout, prefix.with_suffix(".stderr.log").open("wb") as stderr:
        process = subprocess.Popen(command(codex, root, state["session_id"], report_path),
                                   cwd=root, stdin=subprocess.PIPE, stdout=stdout, stderr=stderr)
        print(f"Stage {stage}; log: {prefix.with_suffix('.jsonl')}", flush=True)
        try:
            process.communicate(text.encode("utf-8"))
        except KeyboardInterrupt:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            raise
        finally:
            stdout.flush()
            completed = recover_session(root, state)
            save(root, state)
    if process.returncode != 0 or not completed or not state["session_id"]:
        raise ValueError(f"Codex did not complete. Inspect {prefix}.jsonl and .stderr.log.")
    report = read_json(report_path)
    validate_report(root, stage, report)
    write_json(stage_dir(root, stage) / "stage_report.json", report)
    state["status"] = "awaiting_review"
    save(root, state)


def review(root, state, mode):
    stage = state["current_stage"]
    report = read_json(stage_dir(root, stage) / "stage_report.json")
    validate_report(root, stage, report)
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
            open_work = any(read_json(stage_dir(root, n) / "stage_report.json")["unresolved_obligations"]
                            for n in OUTPUTS)
            state["status"] = "provisional" if open_work else "completed"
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
    try:
        with path.open("x") as file:
            file.write(str(os.getpid()))
    except FileExistsError:
        raise ValueError("Another run holds state/pipeline.lock. Remove it only if that process has exited.") from None
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("guided", "auto"), default="guided")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--check-env", action="store_true")
    parser.add_argument("--reopen", type=int, choices=range(1, 5))
    parser.add_argument("--feedback", default="")
    parser.add_argument("--codex", default="codex")
    args = parser.parse_args(argv)
    if args.check_env:
        import check_env
        return check_env.main()
    root = ROOT
    state_path = root / "state/pipeline_state.json"
    state = read_json(state_path) if state_path.exists() else initial_state()
    if args.status:
        print(json.dumps(state, ensure_ascii=False, indent=2))
        return 0
    try:
        with lock(root):
            try:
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
                    path = root / "logs/preview.md"
                    path.write_text(prompt(root, state), encoding="utf-8")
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
            except (KeyboardInterrupt, EOFError):
                save(root, state)
                print("Paused. Run the same command to resume.")
                return 130
            except (OSError, ValueError, KeyError) as error:
                save(root, state)
                print(f"Error: {error}", file=sys.stderr)
                return 1
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
