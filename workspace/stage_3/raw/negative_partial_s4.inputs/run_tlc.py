"""Run TLC with preserved UTF-8 evidence; no time-based cutoff is imposed."""
from pathlib import Path
import argparse, datetime, hashlib, json, os, re, subprocess, time

HERE = Path(__file__).resolve().parent
JAVA = Path(r"C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot\bin\java.exe")
JAR = HERE.parents[1] / ".tools" / "tla2tools.jar"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p = argparse.ArgumentParser()
    p.add_argument("model")
    p.add_argument("config")
    p.add_argument("--name", required=True)
    p.add_argument("--heap", default="1536m")
    p.add_argument("--workers", default="1")
    p.add_argument("--expected", choices=["pass", "counterexample", "tool_failure"], default="pass")
    p.add_argument("--simulate", type=int, default=0)
    p.add_argument("--depth", type=int, default=100)
    args = p.parse_args()
    raw = HERE / "raw"
    raw.mkdir(exist_ok=True)
    if (raw / (args.name + ".command.json")).exists():
        p.error("Run name already exists; choose a fresh name to preserve evidence.")
    command = [str(JAVA), f"-Xmx{args.heap}", "-XX:+UseParallelGC", "-cp", str(JAR),
               "tlc2.TLC", "-workers", args.workers, "-seed", "20261201", "-fp", "0",
               "-coverage", "1", "-deadlock", "-metadir", str(raw / (args.name + ".states")),
               "-config", str(HERE / args.config)]
    if args.simulate:
        command += ["-simulate", f"num={args.simulate}", "-depth", str(args.depth)]
    command += [str(HERE / args.model)]
    design = [HERE.parent / "stage_2" / f for f in
              ("candidate_designs.md", "algorithm_specification.md", "pseudocode.md")]
    models = [HERE / args.model]
    for model in models:
        for clause in re.findall(r"^EXTENDS (.*)$", model.read_text(encoding="utf-8"), re.M):
            for module in clause.split(","):
                dependency = HERE / (module.strip()+".tla")
                if dependency.exists() and dependency not in models:
                    models.append(dependency)
    inputs = models + [HERE / args.config, Path(__file__).resolve(), JAR] + design
    record = {"name": args.name, "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "command": command, "command_windows": subprocess.list2cmdline(command),
              "cwd": str(HERE), "mode": "simulation" if args.simulate else "exhaustive",
              "expected": args.expected, "sha256": {str(x): sha(x) for x in inputs}}
    snapshot = raw / (args.name + ".inputs")
    snapshot.mkdir(exist_ok=True)
    for item in inputs:
        if item.suffix != ".jar":
            (snapshot / item.name).write_bytes(item.read_bytes())
    (raw / (args.name + ".command.json")).write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps({"started": args.name, "command": record["command_windows"]}), flush=True)
    start = time.monotonic()
    with (raw / (args.name + ".out")).open("w", encoding="utf-8", newline="\n") as output:
        proc = subprocess.Popen(command, cwd=HERE, stdout=output, stderr=subprocess.STDOUT,
                                env={**os.environ, "JAVA_TOOL_OPTIONS": "-Dfile.encoding=UTF-8"})
        record["pid"] = proc.pid
        (raw / (args.name + ".running.json")).write_text(json.dumps(record, indent=2), encoding="utf-8")
        code = proc.wait()
    text = (raw / (args.name + ".out")).read_text(encoding="utf-8")
    record.update(exit_code=code, seconds=round(time.monotonic()-start, 3),
                  completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    success = "Model checking completed. No error has been found." in text
    cex = bool(re.search(r"Invariant .* is violated|Temporal properties were violated|Temporal property .* was violated|Action property .* is violated", text))
    record["result"] = "pass" if success else "counterexample" if cex else "tool_failure"
    record["expectation_met"] = record["result"] == args.expected
    matches = re.findall(r"([\d,]+) states generated, ([\d,]+) distinct states found, ([\d,]+) states left on queue", text)
    if matches:
        record["states_generated"], record["distinct_states"], record["queue_remaining"] = [int(x.replace(",", "")) for x in matches[-1]]
    depth = re.findall(r"depth of the complete state graph search is (\d+)", text)
    if depth: record["graph_depth"] = int(depth[-1])
    violation = re.findall(r"(?:Invariant|Action property) (.*?) is violated", text)
    violation += re.findall(r"Temporal property (.*?) was violated", text)
    record["violated_properties"] = violation
    record["tlc_version"] = next((x for x in text.splitlines() if x.startswith("TLC2 Version")), "unknown")
    (raw / (args.name + ".result.json")).write_text(json.dumps(record, indent=2), encoding="utf-8")
    (raw / (args.name + ".running.json")).unlink(missing_ok=True)
    print(json.dumps({k: v for k, v in record.items() if k not in {"sha256", "command"}}), flush=True)
    return 0 if record["expectation_met"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
