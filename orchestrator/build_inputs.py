"""Regenerate four stage input packs from the canonical English requirements."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
TITLES = ["Requirements Analysis and Formalization", "Algorithm Construction",
          "Correctness and Verification", "Efficiency and Final Evaluation"]
DELIVERABLES = [(1, 2), (3, 4), (5, 6, 7), (8, 9, 10)]


def version(text):
    match = re.search(r"(?m)^\*\*Version:\*\*\s+(\S+)", text)
    if not match:
        raise ValueError("Requirements version not found")
    return match[1]


def section(text, number, level=2):
    pattern = rf"(?m)^{'#' * level} {re.escape(number)}(?:\.| )"
    match = re.search(pattern, text)
    if not match:
        raise ValueError(f"Section {number} not found")
    end = re.search(rf"(?m)^#{{1,{level}}} ", text[match.end():])
    stop = match.end() + end.start() if end else len(text)
    return text[match.start():stop].rstrip().removesuffix("---").rstrip() + "\n"


def render(text, stage):
    header = (f"# Stage {stage} — {TITLES[stage - 1]}\n\n"
              f"Source: `requirements/requirements_EN.md`, version {version(text)}.\n"
              "This is a stage-specific input pack, NOT a completed deliverable.\n"
              "Quoted sections below preserve the canonical English text. Earlier inputs and "
              "approved artifacts remain in the same session and workspace; read them as needed.\n"
              "The source document's Parts I–IV are not the four execution stages.\n"
              "Business decisions and revision feedback, if any, are supplied by the controller.\n\n")
    selections = {
        1: [(str(n), 2) for n in range(1, 15)],
        2: [("15", 2)],
        3: [("16.1", 3), ("16.2", 3), ("19.1", 3), ("19.2", 3)],
        4: [("10", 2), ("16.3", 3), ("18", 2), ("19", 2)],
    }
    chunks = [section(text, n, level) for n, level in selections[stage]]
    rows = [line for line in section(text, "17").splitlines()
            if any(line.startswith(f"| D-{n:02d} ") for n in DELIVERABLES[stage - 1])]
    chunks += ["## Assigned deliverables (Section 17)\n\n"
               "| Deliverable | Required content |\n|---|---|\n" + "\n".join(rows) + "\n",
               section(text, "20")]
    stage_row = next(line for line in section(text, "21").splitlines() if line.startswith(f"| {stage} —"))
    chunks.append("## Authorized stage (Section 21)\n\n"
                  "| Stage | Inputs | Deliverables and task references | Restrictions and stopping condition |\n"
                  "|---|---|---|---|\n" + stage_row + "\n")
    return header + "\n---\n\n".join(chunks)


def main():
    text = (ROOT / "requirements" / "requirements_EN.md").read_text(encoding="utf-8-sig")
    for stage in range(1, 5):
        path = ROOT / "workspace" / f"stage_{stage}" / "input.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render(text, stage), encoding="utf-8", newline="\n")
        print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
