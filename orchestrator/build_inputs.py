"""Regenerate four stage input packs from the canonical English requirements."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
TITLES = ["Abstract Semantics and Verification Targets", "Algorithm Construction",
          "Requirements Compliance, Verification and Repair", "Optimization and Final Evaluation"]
DELIVERABLES = [(1, 2), (3, 4), (5, 6, 7), (8, 9, 10)]


def version(text):
    match = re.search(r"(?m)^\*\*(?:Version:|版本：)\*\*\s+(\S+)", text)
    if not match:
        raise ValueError("Requirements version not found")
    return match[1]


def read_requirements(root):
    text = (root / "requirements/requirements_EN.md").read_text(encoding="utf-8-sig")
    chinese = (root / "requirements/requirements_ZH.md").read_text(encoding="utf-8-sig")
    if version(text) != version(chinese):
        raise ValueError("English and Chinese requirements versions differ.")
    return text


def section(text, number, level=2):
    pattern = rf"^{'#' * level} {re.escape(number)}(?:\.| )"
    lines, fence = [], ""
    for line in text.splitlines():
        marker = re.match(r" {0,3}(`{3,}|~{3,})(.*)$", line)
        if fence:
            if re.fullmatch(rf" {{0,3}}{re.escape(fence[0])}{{{len(fence)},}}[ \t]*", line):
                fence = ""
        elif marker and (marker[1][0] == "~" or "`" not in marker[2]):
            fence = marker[1]
        elif re.match(rf"^#{{1,{level}}} ", line):
            if lines:
                break
            if re.match(pattern, line):
                lines.append(line)
            continue
        if lines:
            lines.append(line)
    if not lines:
        raise ValueError(f"Section {number} not found")
    return "\n".join(lines).rstrip().removesuffix("---").rstrip() + "\n"


def render(text, stage):
    header = f"# Stage {stage} — {TITLES[stage - 1]}\n\n"
    selections = {
        1: [(str(n), 2) for n in [*range(1, 14), 17, 19, 20]],
        2: [("14", 2)],
        3: [("15.1", 3), ("15.2", 3), ("18.1", 3), ("18.2", 3)],
        4: [("15.3", 3), ("18.3", 3)],
    }
    chunks = [section(text, n, level)[level - 2:] for n, level in selections[stage]]
    rows = [line for line in section(text, "16").splitlines()
            if any(line.startswith(f"| D-{n:02d} ") for n in DELIVERABLES[stage - 1])]
    chunks += ["## Assigned deliverables (Section 16)\n\n"
               "| Deliverable | Required content |\n|---|---|\n" + "\n".join(rows) + "\n"]
    return header + "\n---\n\n".join(chunks)


def main():
    text = read_requirements(ROOT)
    for stage in range(1, 5):
        path = ROOT / "workspace" / f"stage_{stage}" / "input.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render(text, stage), encoding="utf-8", newline="\n")
        print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
