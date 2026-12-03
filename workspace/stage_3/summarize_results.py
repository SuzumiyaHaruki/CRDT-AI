"""Validate the retained final evidence and build its reproducible suite/index.

This script does not run TLC. run_verification.py is the only TLC entry point.
Use --allow-running only while the expanded check is still in progress.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
FINAL = [
    ("core_small_05", "ChatHistory.tla", "ChatHistory.cfg", 0),
    ("core_three_02", "ChatHistory.tla", "ChatHistoryThree.cfg", 0),
    ("single_replica_01", "ChatHistory.tla", "SingleReplica.cfg", 0),
    ("reminder_compression_01", "ReminderCompression.tla", "ReminderCompression.cfg", 0),
    ("patches_02", "PatchTransfer.tla", "PatchTransfer.cfg", 0),
    ("sessions_03", "SessionSafety.tla", "SessionSafety.cfg", 0),
    ("initialization_02", "Initialization.tla", "Initialization.cfg", 0),
    ("initialization_zero_01", "Initialization.tla", "InitializationZero.cfg", 0),
    ("transfer_live_02", "FixedTransfer.tla", "FixedTransfer.cfg", 0),
    ("transfer_absent_01", "FixedTransfer.tla", "AbsentTransfer.cfg", 0),
    ("transfer_four_01", "FixedTransfer.tla", "FourChunks.cfg", 0),
    ("core_simulation_02", "ChatHistory.tla", "ChatHistorySimulation.cfg", 0),
]
FINAL += [(f"scenario_{n}_02", "Scenarios.tla", f"Scenario{n}.cfg", 0) for n in range(1, 9)]
FINAL += [(f"witness_scenario_{n}_02", "Scenarios.tla", f"WitnessScenario{n}.cfg", 12) for n in range(1, 9)]
FINAL += [(f"witness_{n}_02", "Witnesses.tla", f"Witness{n}.cfg", 12)
          for n in ("Three", "ExternalAuto", "SyncAuto")]
FINAL += [(f"control_{n}_final", "ChatHistory.tla", f"Fault{n}.cfg", 12)
          for n in ("NoAuto", "Retarget", "ForgetDeletion", "EvictPin", "ClearWins")]
FINAL += [
    ("fault_NoGuard_01", "PatchTransfer.tla", "FaultNoGuard.cfg", 12),
    ("fault_Partial_01", "PatchTransfer.tla", "FaultPartial.cfg", 12),
    ("fault_moving_01", "FixedTransfer.tla", "FaultMoving.cfg", 12),
    ("fault_stale_02", "SessionSafety.tla", "FaultStale.cfg", 12),
    ("fault_latebody_02", "Initialization.tla", "FaultLateBody.cfg", 12),
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-running", action="store_true")
    args = parser.parse_args()
    suite, rows = [], []
    for label, module, config, expected in FINAL:
        record = json.loads((ROOT / "results" / f"{label}.json").read_text(encoding="utf-8"))
        raw = (ROOT / "results" / f"{label}.log").read_text(encoding="utf-8")
        deps = [module, config]
        if module in ("Scenarios.tla", "Witnesses.tla"):
            deps.append("ChatHistory.tla")
        for dep in deps:
            assert record["inputs_sha256"][dep] == sha(ROOT / dep), (label, "stale input", dep)
        running = record["status"] != "finished"
        if running:
            assert args.allow_running, (label, "unfinished")
        else:
            assert record["returncode"] == expected, (label, record["returncode"], expected)
            if expected == 12:
                assert "Error: Invariant " in raw and " is violated." in raw, label
                trace = ROOT / "results" / f"{label}_trace.json"
                assert trace.exists() and json.loads(trace.read_text(encoding="utf-8"))["counterexample"]["state"], label
            elif record["mode"] == "exhaustive":
                assert "Model checking completed. No error has been found." in raw, label
            else:
                assert "1000 traces generated" in raw and "Error:" not in raw, label
        match = re.findall(r"([\d,]+) states generated, ([\d,]+) distinct states found, ([\d,]+) states left on queue", raw)
        depth = re.findall(r"The depth of the complete state graph search is (\d+)", raw)
        stats = {}
        if match:
            stats = dict(zip(("generated", "distinct", "queue"), (int(x.replace(",", "")) for x in match[-1])))
        if depth:
            stats["depth"] = int(depth[-1])
        command = record["command"]
        options = ["--workers", command[command.index("-workers") + 1]]
        if record["mode"] == "simulation":
            options += ["--simulate", "1000", "--depth", "160", "--seed", "20261203"]
        suite.append(dict(label=label, module=module, config=config, expected_exit=expected, options=options))
        rows.append(dict(label=label, status="RUNNING" if running else "PASS" if expected == 0 else "EXPECTED_COUNTEREXAMPLE",
                         mode=record["mode"], seconds=record.get("elapsed_seconds"),
                         relevant_sha256={dep: sha(ROOT / dep) for dep in deps}, **stats))
    archive = []
    final_labels = {r[0] for r in FINAL}
    for path in sorted((ROOT / "results").glob("*.json")):
        if path.stem.endswith("_trace") or path.stem in final_labels:
            continue
        record = json.loads(path.read_text(encoding="utf-8"))
        if "command" in record:
            archive.append(dict(label=path.stem, status=record["status"], returncode=record.get("returncode"),
                                disposition="Diagnostic/superseded; see counterexample_analysis.md and verification_report.md"))
    design = {}
    for stage, names in (("stage_1", ("requirements_analysis.md", "formal_properties.md")),
                         ("stage_2", ("candidate_designs.md", "algorithm_specification.md", "pseudocode.md"))):
        for name in names:
            design[f"../{stage}/{name}"] = sha(ROOT.parent / stage / name)
    (ROOT / "verification_suite.json").write_text(json.dumps(suite, indent=2), encoding="utf-8")
    (ROOT / "results_index.json").write_text(json.dumps(dict(design_sha256=design, final=rows, archive=archive), indent=2), encoding="utf-8")
    lines = ["# Generated TLC evidence index", "", "Regenerate with `summarize_results.py`; classifications and limits are in D-07.", "",
             "| Run | Result | Mode | Distinct states | Depth | Seconds |", "|---|---|---|---:|---:|---:|"]
    for row in rows:
        label = row["label"]
        lines.append(f"| [{label}](results/{label}.log) | {row['status']} | {row['mode']} | {row.get('distinct', '—')} | {row.get('depth', '—')} | {row.get('seconds', '—')} |")
    (ROOT / "results_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(dict(final_runs=len(rows), unfinished=sum(r["status"] == "RUNNING" for r in rows), archived_runs=len(archive))))


if __name__ == "__main__":
    main()
