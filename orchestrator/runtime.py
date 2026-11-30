"""The same command permissions are used for agent runs and tool checks."""
import json
import os
from pathlib import Path
import shutil
import sys


def tool_paths():
    return {"python": str(Path(sys.executable).resolve()), "java": shutil.which("java")}


def config_args(root, stage, previous_outputs=None):
    root = root.resolve()
    paths = {":minimal": "read", ":tmpdir": "write", ":slash_tmp": "write",
             root.as_posix(): "deny"}
    for n in range(1, stage + 1):
        directory = root / "workspace" / f"stage_{n}"
        paths[directory.as_posix()] = "write" if n == stage else "read"
    current = root / "workspace" / f"stage_{stage}"
    paths[(current / "input.md").as_posix()] = "read"
    paths[(current / "stage_report.json").as_posix()] = "deny"
    paths[(root / "prompts" / f"stage_{stage}.md").as_posix()] = "read"
    paths[(root / "orchestrator/stage_report.schema.json").as_posix()] = "read"
    if previous_outputs:
        paths[previous_outputs.resolve().as_posix()] = "read"
    tools = tool_paths()
    paths[Path(tools["python"]).parent.as_posix()] = "read"
    if tools["java"]:
        paths[Path(tools["java"]).resolve().parents[1].as_posix()] = "read"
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
