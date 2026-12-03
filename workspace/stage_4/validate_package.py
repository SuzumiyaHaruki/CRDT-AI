"""Check final text artifacts, requirement matrix, links and saved evidence.

Use --normalize-logs only to convert console logs with a BOM to UTF-8 without
changing their text. Input packs and controller-owned reports are never opened.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parent
DOCS = {
    'stage_1': ['requirements_analysis.md', 'formal_properties.md'],
    'stage_2': ['candidate_designs.md', 'algorithm_specification.md', 'pseudocode.md'],
    'stage_3': ['correctness_proof.md', 'counterexample_analysis.md', 'verification_report.md'],
    'stage_4': ['complexity_analysis.md', 'limitations.md', 'traceability_matrix.md', 'regression_summary.md'],
}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--normalize-logs', action='store_true')
    args = parser.parse_args()
    checked, normalized = 0, []
    # Files are selected by explicit artifact extensions. TLC binary state files
    # are not text. Exclusions are applied before any read.
    for stage in ('stage_1', 'stage_2', 'stage_3', 'stage_4'):
        for path in (WORKSPACE / stage).rglob('*'):
            if not path.is_file() or path.name in ('input.md', 'stage_report.json'):
                continue
            if path.suffix not in ('.md', '.py', '.tla', '.cfg', '.json', '.log', '.txt'):
                continue
            raw = path.read_bytes()
            if args.normalize_logs and path.suffix == '.log':
                if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
                    path.write_text(raw.decode('utf-16'), encoding='utf-8')
                    normalized.append(str(path.relative_to(WORKSPACE)))
                    raw = path.read_bytes()
                elif raw.startswith(b'\xef\xbb\xbf'):
                    path.write_text(raw.decode('utf-8-sig'), encoding='utf-8')
                    normalized.append(str(path.relative_to(WORKSPACE)))
                    raw = path.read_bytes()
            text = raw.decode('utf-8', errors='strict')
            assert '\x00' not in text, (path, 'NUL in text')
            if path.suffix == '.py':
                ast.parse(text, filename=str(path))
            checked += 1

    subprocess.run([sys.executable, '-B', str(ROOT / 'validate_evidence.py')], check=True)
    links = 0
    for stage, names in DOCS.items():
        for name in names:
            path = WORKSPACE / stage / name
            text = path.read_text(encoding='utf-8')
            assert sum(line.startswith('```') for line in text.splitlines()) % 2 == 0, path
            for target in re.findall(r'\[[^\]\n]+\]\(([^)\n]+)\)', text):
                target = target.strip('<>').split('#', 1)[0]
                if not target or re.match(r'[a-z]+://', target):
                    continue
                assert (path.parent / target).exists(), (path, 'broken link', target)
                links += 1
    matrix = (ROOT / 'traceability_matrix.md').read_text(encoding='utf-8')
    rows = [line for line in matrix.splitlines() if line.startswith('|')]
    for row in rows:
        assert len(row.split('|')) == 8, ('matrix must have six columns', row)
    expected = {f'{prefix}-{i:02d}' for prefix, count in [('FR',12),('SR',6),('CR',14),('DC',5),('ER',6),('A',13)]
                for i in range(1,count+1)}
    covered = set()
    for row in rows:
        covered.update(re.findall(r'(?:FR|SR|CR|DC|ER|A)-\d\d', row.split('|')[1]))
    assert expected <= covered, ('missing requirement/assumption rows', sorted(expected-covered))
    headers = [row for row in rows if row.startswith('| Requirement ID ')]
    required = '| Requirement ID | Formal Property or Proof Obligation | Algorithm Component | Verification Method | Evidence Reference | Verification Status |'
    assert all(header == required for header in headers)
    index = json.loads((ROOT / 'final_evidence.json').read_text(encoding='utf-8'))
    assert len(index['design_sha256']) == 11
    for relative, digest in index['design_sha256'].items():
        assert hashlib.sha256((WORKSPACE / relative).read_bytes()).hexdigest() == digest
    result = dict(result='PASS', utf8_artifacts=checked, normalized_console_logs=normalized,
                  current_document_links=links, matrix_rows=len(rows)-2*len(headers),
                  numbered_requirements_and_assumptions=len(expected), final_tlc=index['summary'],
                  command=[sys.executable,'-B',str(Path(__file__).resolve()),*sys.argv[1:]])
    (ROOT / 'package_validation.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result))

if __name__ == '__main__':
    main()
