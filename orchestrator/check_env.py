"""Check the local tools used by the CRDT pipeline; no model calls."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import runtime

ROOT = Path(__file__).resolve().parents[1]


def check(argv, tlc=False):
    try:
        result = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=30)
        output = (result.stdout + result.stderr).strip()
        ok = "TLC - provides model checking" in output if tlc else result.returncode == 0
        if tlc and ok:
            output = next((line.strip() for line in output.splitlines() if "Version" in line), output)
        return {"ok": ok, "output": output}
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"ok": False, "output": str(error)}


def main(codex_name="codex"):
    results = {"python": {"ok": sys.version_info >= (3, 10), "path": sys.executable,
                          "output": sys.version}}
    for name, flag in (("codex", "--version"), ("git", "--version"), ("java", "-version")):
        path = shutil.which(codex_name if name == "codex" else name)
        result = check([path, flag]) if path else {"ok": False, "output": "Not found on PATH"}
        results[name] = dict(result, path=path)
    if results["codex"]["ok"]:
        results["codex_login"] = check([results["codex"]["path"], "login", "status"])
    jar = ROOT / ".tools/tla2tools.jar"
    results["tlc"] = {"ok": False, "path": str(jar), "output": "Java or TLC JAR unavailable"}
    if jar.is_file() and results["java"]["ok"]:
        results["tlc"].update(check([results["java"]["path"], "-cp", str(jar), "tlc2.TLC", "-help"], tlc=True))
    if results["codex"]["ok"]:
        commands = {"sandbox_python": [sys.executable, "--version"]}
        if results["java"]["ok"]:
            commands["sandbox_java"] = [results["java"]["path"], "-version"]
            if jar.is_file():
                commands["sandbox_tlc"] = [results["java"]["path"], "-cp", str(jar), "tlc2.TLC", "-help"]
        for name, argv in commands.items():
            results[name] = check(runtime.sandbox_command(results["codex"]["path"], ROOT, 3, argv),
                                  tlc=name == "sandbox_tlc")
    for name, result in results.items():
        print(f"{'OK' if result['ok'] else 'FAILED'} {name}: {result['output']}")
    path = ROOT / "logs/checks/environment_check.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if all(item["ok"] for name, item in results.items() if name != "git") else 1


if __name__ == "__main__":
    raise SystemExit(main())
