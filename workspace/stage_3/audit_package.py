"""Audit deliverable presence, links, UTF-8, requirement rows and evidence identity."""
from pathlib import Path
import datetime
import hashlib
import json
import re

HERE = Path(__file__).resolve().parent
REQUIRED = [
    HERE.parent / "stage_1" / "requirements_analysis.md",
    HERE.parent / "stage_1" / "formal_properties.md",
    HERE.parent / "stage_2" / "candidate_designs.md",
    HERE.parent / "stage_2" / "algorithm_specification.md",
    HERE.parent / "stage_2" / "pseudocode.md",
    HERE / "correctness_proof.md",
    HERE / "counterexample_analysis.md",
    HERE / "ChatHistory.tla",
    HERE / "ChatHistory.cfg",
    HERE / "verification_report.md",
]

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    for path in REQUIRED:
        assert path.is_file() and path.stat().st_size, str(path)
        path.read_text(encoding="utf-8")
    docs = [HERE / name for name in (
        "correctness_proof.md", "counterexample_analysis.md",
        "verification_report.md", "run_results.md")]
    links = 0
    for doc in docs:
        content = doc.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)]+)\)", content):
            if target.startswith(("https:", "http:", "#")):
                continue
            target = target.split("#", 1)[0]
            assert (doc.parent / target).is_file(), (doc.name, target)
            links += 1
    report = (HERE / "verification_report.md").read_text(encoding="utf-8")
    requirements = [f"{prefix}-{n:02}" for prefix, count in
                    [("FR", 9), ("SR", 6), ("CR", 13), ("DC", 5), ("ER", 6)]
                    for n in range(1, count+1)]
    for requirement in requirements:
        assert re.search(r"^\| " + requirement + r"\b", report, re.M), requirement
    identified = REQUIRED[2:5] + [HERE / "ChatHistory.tla", HERE / "avl_checks.py",
                                  HERE.parents[1] / ".tools" / "tla2tools.jar"]
    for path in identified:
        assert digest(path) in report, ("published hash", str(path))
    index = json.loads((HERE / "evidence_index.json").read_text(encoding="utf-8"))
    assert index["counts"] == {"completed_formal_checks": 23,
                               "negative_controls": 19,
                               "reachability_witnesses": 24}
    assert index["current_model_config_and_design_hashes_verified"]
    avl = index["python_supplement"]
    assert avl["result"] == "pass" and avl["negative_control"]["detected"]
    for original, expected in avl["sha256"].items():
        assert digest(Path(original)) == expected, original
    assert not list((HERE / "raw").glob("*.running.json"))
    result = {
        "result": "pass",
        "checked_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "required_deliverables": len(REQUIRED),
        "relative_document_links": links,
        "numbered_requirement_rows": len(requirements),
        "evidence_counts": index["counts"],
        "sha256": {str(path): digest(path) for path in REQUIRED},
        "scope": "Static package audit; formal-run identity/outcomes audited by build_evidence.py."
    }
    (HERE / "package_audit.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "sha256"}))

if __name__ == "__main__":
    main()
