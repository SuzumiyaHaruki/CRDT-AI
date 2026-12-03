"""Check the local tools used by the CRDT pipeline; no model calls."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import runtime

ROOT = Path(__file__).resolve().parents[1]


def shell_command(argv, root):
    if sys.platform != "win32":
        return argv
    def quote(value):
        return "'" + str(value).replace("'", "''") + "'"
    script = ("$ErrorActionPreference = 'Stop'\n"
              "[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()\n"
              f"Set-Location -LiteralPath {quote(root)}\n"
              f"Set-Location -LiteralPath {quote(root / 'workspace/stage_3')}\n"
              "& " + " ".join(map(quote, argv)) + "\nexit $LASTEXITCODE")
    return [shutil.which("powershell.exe") or "powershell.exe", "-NoLogo", "-NoProfile",
            "-NonInteractive", "-Command", script]


def check(argv, tlc=False):
    if not argv[0]:
        return {"ok": False, "output": "Not found on PATH"}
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
    try:
        installed = runtime.tool_paths()
    except ValueError as error:
        print(f"FAILED java: {error}")
        return 1
    jar = ROOT / ".tools/tla2tools.jar"
    commands = {"python": [installed["python"], "-c", "import json, sys; print(sys.version)"],
                "codex": [shutil.which(codex_name), "--version"], "git": [shutil.which("git"), "--version"],
                "java": [installed["java"], "-version"],
                "tlc": [installed["java"], "-cp", str(jar), "tlc2.TLC", "-help"]}
    results = {name: dict(check(argv, tlc=name == "tlc"), path=str(jar) if name == "tlc" else argv[0])
               for name, argv in commands.items()}
    results["python"]["ok"] &= sys.version_info >= (3, 10)
    if results["codex"]["ok"]:
        results["codex_login"] = check([results["codex"]["path"], "login", "status"])
        for name in ("python", "java", "tlc"):
            if results[name]["ok"]:
                argv = shell_command(commands[name], ROOT)
                results["sandbox_" + name] = check(runtime.sandbox_command(results["codex"]["path"], ROOT, 3, argv),
                                                   tlc=name == "tlc")
    for name, result in results.items():
        status = "OK" if result["ok"] else "OPTIONAL" if name == "git" else "FAILED"
        print(f"{status} {name}: {result['output']}")
    path = ROOT / "logs/checks/environment_check.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if all(item["ok"] for name, item in results.items() if name != "git") else 1


if __name__ == "__main__":
    raise SystemExit(main())
