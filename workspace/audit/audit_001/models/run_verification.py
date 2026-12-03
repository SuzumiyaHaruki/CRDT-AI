"""Single reproducible TLC entry point. All paths and raw outputs are retained."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parent
JAVA = r"C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot\bin\java.exe"
TLC = r"C:\Users\23359\Desktop\CRDT\.tools\tla2tools.jar"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("module")
    p.add_argument("config")
    p.add_argument("label")
    p.add_argument("--workers", default="1")
    p.add_argument("--simulate", type=int, default=0)
    p.add_argument("--depth", type=int, default=100)
    p.add_argument("--seed", type=int, default=20261203)
    p.add_argument("--workspace", default=str(ROOT), help="Stage directory containing the model/configuration")
    args = p.parse_args()
    root = Path(args.workspace).resolve()
    out = root / "results"
    out.mkdir(exist_ok=True)
    raw = out / (args.label + ".log")
    meta = out / (args.label + ".json")
    if raw.exists() or meta.exists():
        raise SystemExit("Use a new label; existing evidence must not be overwritten.")
    command = [JAVA, "-Xmx1536m", "-XX:+UseParallelGC", "-cp", TLC,
               "tlc2.TLC", "-workers", args.workers, "-fp", "0", "-fpmem", "0.2",
               "-coverage", "1", "-noGenerateSpecTE", "-config", args.config,
               "-metadir", str(out / (args.label + "_states")),
               "-dumpTrace", "json", str(out / (args.label + "_trace.json"))]
    if args.simulate:
        command += ["-simulate", f"num={args.simulate}", "-depth", str(args.depth),
                    "-seed", str(args.seed)]
    command.append(args.module)
    inputs = {}
    for file in list(root.glob("*.tla")) + [root / args.config]:
        inputs[file.name] = hashlib.sha256(file.read_bytes()).hexdigest()
    record = {"command": command, "cwd": str(root), "inputs_sha256": inputs,
              "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "mode": "simulation" if args.simulate else "exhaustive",
              "status": "running"}
    meta.write_text(json.dumps(record, indent=2), encoding="utf-8")
    start = time.monotonic()
    with raw.open("w", encoding="utf-8", newline="\n") as stream:
        result = subprocess.run(command, cwd=root, stdout=stream,
                                stderr=subprocess.STDOUT, encoding="utf-8")
    record.update(status="finished", returncode=result.returncode,
                  elapsed_seconds=round(time.monotonic() - start, 3))
    meta.write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps({"label": args.label, "returncode": result.returncode,
                      "seconds": record["elapsed_seconds"], "raw": str(raw)}))
    print("\n".join(raw.read_text(encoding="utf-8").splitlines()[-12:]))


if __name__ == "__main__":
    main()
