"""Validate final evidence, source correspondence, and produce the Stage 4 index.

Does not rerun TLC. run_verification.py remains the only TLC entry point.
All paths are explicit artifact paths; controller-owned reports are never read.
"""
import ast
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
PREV = ROOT.parent / 'stage_3'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def functions(path):
    return {n.name: ast.dump(n, include_attributes=False)
            for n in ast.parse(path.read_text(encoding='utf-8')).body
            if isinstance(n, (ast.FunctionDef, ast.ClassDef))}

def validate_run(root, case):
    label = case['label']
    record = read(root / 'results' / (label + '.json'))
    raw = (root / 'results' / (label + '.log')).read_text(encoding='utf-8')
    assert record['status'] == 'finished', (label, 'unfinished')
    assert record['returncode'] == case['expected_exit'], (label, 'unexpected exit')
    deps = [case['module'], case['config']]
    pending = [case['module']]
    while pending:
        module = pending.pop()
        source = (root / module).read_text(encoding='utf-8')
        for line in re.findall(r'^EXTENDS\s+([^\r\n]+)', source, re.MULTILINE):
            for name in re.findall(r'[A-Za-z_][A-Za-z_0-9]*', line):
                dep = name + '.tla'
                if (root / dep).exists() and dep not in deps:
                    deps.append(dep); pending.append(dep)
    for dep in deps:
        assert record['inputs_sha256'][dep] == sha(root / dep), (label, 'stale', dep)
    expected = case['expected_exit']
    if expected in (12, 13):
        trace = root / 'results' / (label + '_trace.json')
        assert read(trace)['counterexample']['state'], (label, 'missing trace')
        if expected == 12:
            assert 'Error: Invariant ' in raw and ' is violated' in raw, label
        else:
            assert re.search(r'Temporal propert(?:y .+ was|ies were) violated', raw), label
    elif record['mode'] == 'simulation':
        assert '1000 traces generated' in raw and 'Error:' not in raw, label
    else:
        assert 'Model checking completed. No error has been found.' in raw, label
    stats = re.findall(r'([\d,]+) states generated, ([\d,]+) distinct states found, ([\d,]+) states left on queue', raw)
    depth = re.findall(r'The depth of the complete state graph search is (\d+)', raw)
    row = dict(case, stage=root.name, result='PASS' if expected == 0 else 'EXPECTED_COUNTEREXAMPLE',
               mode=record['mode'], seconds=record['elapsed_seconds'], command=record['command'],
               relevant_sha256={dep: sha(root / dep) for dep in deps},
               log_sha256=sha(root / 'results' / (label + '.log')))
    if stats:
        row.update(zip(('generated', 'distinct', 'queue'), (int(v.replace(',', '')) for v in stats[-1])))
    if depth:
        row['depth'] = int(depth[-1])
    return row

def main():
    cases = read(ROOT / 'revision_suite.json')
    assert len(cases)==64 and len({(c['stage'],c['label']) for c in cases})==64
    rows = [validate_run(ROOT.parent / c['stage'], c) for c in cases]
    extra = [c for c in cases if c['stage']=='stage_4']

    # Historical measurements are valid for unchanged functions, not for the old
    # unconditional patch-field choice. Archive the precise sources rather than
    # relabeling earlier timings as executions of a modified implementation.
    archived = ROOT / 'baseline' / 'evaluation_v02'
    oldf, newf = functions(archived / 'optimization_kernels.py'), functions(ROOT / 'optimization_kernels.py')
    changed = sorted(k for k in oldf if oldf[k] != newf.get(k))
    assert changed == ['pack_fields', 'unpack_fields'], changed
    experiments = []
    for label, use_archive in [('evaluation_02', True), ('initialization_pipeline_01', True),
                               ('final_checks_03', False), ('final_field_metrics_02', False),
                               ('aud001_journal_01', False), ('aud001_tradeoffs_02', False)]:
        result = read(ROOT / 'results' / (label + '.json'))
        assert result['result'] == 'PASS', label
        matched = {}
        for dep, expected in result['inputs_sha256'].items():
            path = (archived if use_archive else ROOT) / dep
            assert sha(path) == expected, (label, 'source mismatch', dep)
            matched[dep] = str(path.relative_to(ROOT)).replace('\\', '/')
        experiments.append(dict(label=label, result='PASS', source_files=matched,
                                command=result.get('command'), manifest_sha256=sha(ROOT / 'results' / (label + '.json'))))
    design = {}
    docs = {'stage_1': ['requirements_analysis.md', 'formal_properties.md'],
            'stage_2': ['candidate_designs.md', 'algorithm_specification.md', 'pseudocode.md'],
            'stage_3': ['correctness_proof.md', 'counterexample_analysis.md', 'verification_report.md'],
            'stage_4': ['complexity_analysis.md', 'limitations.md', 'traceability_matrix.md']}
    for stage, names in docs.items():
        for name in names:
            path = ROOT.parent / stage / name
            if path.exists():
                design[stage + '/' + name] = sha(path)
    summary = dict(total_tlc=len(rows), positive_exhaustive=sum(r['expected_exit']==0 and r['mode']=='exhaustive' for r in rows),
                   simulation=sum(r['mode']=='simulation' for r in rows),
                   witnesses=sum('witness' in r['label'].lower() for r in rows),
                   detected_faults=sum(r['expected_exit'] != 0 and 'witness' not in r['label'].lower() for r in rows),
                   unfinished=0)
    index = dict(summary=summary, design_sha256=design, tlc=rows, experiments=experiments,
                 archived_to_current_changed_functions=changed,
                 correspondence='Old checkpoint/tree/initialization measurements use identical current functions. Old patch-field byte measurements are superseded by final_field_metrics_02; final_checks_03 checks the unchanged current codec/tree kernels. AUD-001 adds a separate journal reference, actual planner workloads and P13; all 52 prior TLC configurations and 12 additional audit/cache configurations have current reruns. Imported audit models are retained in stage_3 and transitive local imports are checked.')
    (ROOT / 'final_evidence.json').write_text(json.dumps(index, indent=2) + '\n', encoding='utf-8')
    (ROOT / 'optimization_suite.json').write_text(json.dumps(extra, indent=2) + '\n', encoding='utf-8')
    lines = ['# Final regression evidence', '',
             'Generated by `validate_evidence.py`. Exact commands, source hashes and measurement correspondence are in [final_evidence.json](final_evidence.json). Bounds and abstraction limits are in D-07 and D-08. Expected counterexamples are deliberate faults or reachability witnesses, not defects in the selected algorithm.', '',
             '| Run | Result | Search | Distinct states | Depth | Seconds |', '|---|---|---|---:|---:|---:|']
    for r in rows:
        prefix = '../stage_3/' if r['stage']=='stage_3' else ''
        lines.append(f"| [{r['label']}]({prefix}results/{r['label']}.log) | {r['result']} | {r['mode']} | {r.get('distinct','n/a')} | {r.get('depth','n/a')} | {r['seconds']:.2f} |")
    lines += ['', 'Final summary: ' + json.dumps(summary) + '.', '',
              'Earlier exploratory and syntax-error runs remain diagnostic only. Stage 3 classifications are in D-06/D-07; Stage 4 classifications are in D-09. Every run in this final inventory completed.']
    (ROOT / 'regression_summary.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(json.dumps(summary))

if __name__ == '__main__':
    main()
