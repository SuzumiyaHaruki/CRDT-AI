"""Check the local tools used by the CRDT pipeline; no model calls."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def check(argv):
    try:
        result = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=30)
        return result.returncode, (result.stdout + result.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as error:
        return None, str(error)


def main():
    results = {"python": {"ok": sys.version_info >= (3, 10), "path": sys.executable,
                          "output": sys.version}}
    for name, flag in (("codex", "--version"), ("git", "--version"), ("java", "-version")):
        path = shutil.which(name)
        code, output = check([path, flag]) if path else (None, "Not found on PATH")
        results[name] = {"ok": code == 0, "path": path, "output": output}
    if results["codex"]["ok"]:
        code, output = check([results["codex"]["path"], "login", "status"])
        results["codex_login"] = {"ok": code == 0, "output": output}
    jar = ROOT / ".tools/tla2tools.jar"
    results["tlc"] = {"ok": False, "path": str(jar), "output": "Java or TLC JAR unavailable"}
    if jar.is_file() and results["java"]["ok"]:
        _, output = check([results["java"]["path"], "-cp", str(jar), "tlc2.TLC", "-help"])
        results["tlc"].update(ok="TLC - provides model checking" in output,
                              output=next((line.strip() for line in output.splitlines() if "Version" in line), output))
    for name, result in results.items():
        print(f"{'OK' if result['ok'] else 'FAILED'} {name}: {result['output']}")
    path = ROOT / "logs/environment_check.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if all(item["ok"] for name, item in results.items() if name != "git") else 1


if __name__ == "__main__":
    raise SystemExit(main())
