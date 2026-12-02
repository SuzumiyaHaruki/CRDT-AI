"""The same command permissions are used for agent runs and tool checks."""
import json
import os
from functools import cache
from pathlib import Path
import re
import shutil
import subprocess
import sys


@cache
def tool_paths():
    java = shutil.which("java")
    if java:
        try:
            result = subprocess.run([java, "-XshowSettings:properties", "-version"],
                                    capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ValueError(f"Cannot locate the Java runtime: {error}") from error
        match = re.search(r"(?m)^\s*java\.home\s*=\s*(.+?)\s*$", result.stdout + result.stderr)
        if result.returncode or not match or not Path(match[1]).is_absolute():
            raise ValueError("Cannot determine java.home from the Java launcher.")
        executable = Path(match[1]).resolve() / "bin" / ("java.exe" if os.name == "nt" else "java")
        if not executable.is_file():
            raise ValueError(f"Java runtime executable not found: {executable}")
        java = str(executable)
    return {"python": str(Path(sys.executable).absolute()), "java": java}


def config_args(root, stage, audit_dir=None, reports=()):
    root = root.resolve()
    paths = {":minimal": "read", ":tmpdir": "write", ":slash_tmp": "write",
             root.as_posix(): "deny"}
    for n in range(1, stage + 1):
        directory = root / "workspace" / f"stage_{n}"
        paths[directory.as_posix()] = "read" if audit_dir else "write"
        paths[(directory / "input.md").as_posix()] = "read"
        paths[(directory / "stage_report.json").as_posix()] = "deny"
        paths[(root / "prompts" / f"stage_{n}.md").as_posix()] = "read"
    if stage == 4 and (root / "workspace/audit").exists():
        paths[(root / "workspace/audit").as_posix()] = "read"
    if audit_dir:
        paths[audit_dir.resolve().as_posix()] = "write"
        paths[(root / "prompts/audit.md").as_posix()] = "read"
    for path in reports:
        paths[path.resolve().as_posix()] = "read"
    schema = "audit" if audit_dir else "stage"
    paths[(root / f"orchestrator/{schema}_report.schema.json").as_posix()] = "read"
    tools = tool_paths()
    for directory in (Path(tools["python"]).parent, Path(sys.prefix), Path(sys.base_prefix)):
        paths[directory.resolve().as_posix()] = "read"
    if tools["java"]:
        paths[Path(tools["java"]).parents[1].as_posix()] = "read"  # Confirmed java.home/bin/java.
    if (root / ".tools").is_dir():
        paths[(root / ".tools").as_posix()] = "read"
    filesystem = "{" + ", ".join(json.dumps(k) + "=" + json.dumps(v) for k, v in paths.items()) + "}"
    settings = [
        'approval_policy="never"', 'default_permissions="crdt_stage"',
        "project_doc_max_bytes=0",  # Stage inputs replace automatic AGENTS.md discovery.
        "permissions.crdt_stage.filesystem=" + filesystem,
        "permissions.crdt_stage.network.enabled=false",
        "plugins._default.enabled=false", 'web_search="disabled"',
        "features.apps=false", "features.plugins=false",
        "features.multi_agent=false", "features.multi_agent_v2=false",
    ]
    if os.name == "nt":
        settings.append('windows.sandbox="mxc"')
    return [item for setting in settings for item in ("-c", setting)]


def sandbox_command(codex, root, stage, argv):
    return [codex, *config_args(root, stage), "sandbox", "--include-managed-config",
            "--permission-profile", "crdt_stage", "--cd", str(root), "--", *argv]
