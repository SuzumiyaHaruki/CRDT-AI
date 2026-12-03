"""Read-only candidate inspection; writes evidence only in audit_002."""
from pathlib import Path
import ast
import difflib
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent.parent


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dependencies(directory, module):
    seen = set()
    pending = [module]
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        source = (directory / name).read_text(encoding='utf-8')
        for line in re.findall(r'^EXTENDS\s+([^\r\n]+)', source, re.M):
            for imported in re.findall(r'[A-Za-z_][A-Za-z_0-9]*', line):
                if (directory / (imported + '.tla')).exists():
                    pending.append(imported + '.tla')
    return sorted(seen)


old_index = read(WORK / 'stage_4' / 'baseline' / 'pre_aud001' / 'final_evidence.json')
current_index = read(WORK / 'stage_4' / 'final_evidence.json')
docs = []
for path, digest in current_index['design_sha256'].items():
    actual = sha(WORK / path)
    assert actual == digest, ('current design hash', path)
    docs.append({'path': path, 'sha256': actual,
                 'unchanged_since_audit_001': old_index['design_sha256'].get(path) == actual})
diffs = []
for stage, name in [('stage_2', 'pseudocode.md'), ('stage_2', 'algorithm_specification.md'),
                    ('stage_4', 'complexity_analysis.md')]:
    before = WORK / 'stage_4' / 'baseline' / 'pre_aud001' / name
    after = WORK / stage / name
    diffs.extend(difflib.unified_diff(before.read_text(encoding='utf-8').splitlines(True),
                                     after.read_text(encoding='utf-8').splitlines(True),
                                     fromfile='pre_aud001/' + name,
                                     tofile=stage + '/' + name))
(ROOT / 'reviewed_changes.diff').write_text(''.join(diffs), encoding='utf-8')

suite = read(WORK / 'stage_4' / 'revision_suite.json')
assert len(suite) == 64
records = []
for case in suite:
    directory = WORK / case['stage']
    label = case['label']
    manifest_path = directory / 'results' / (label + '.json')
    record = read(manifest_path)
    raw = manifest_path.with_suffix('.log').read_text(encoding='utf-8')
    assert record['status'] == 'finished'
    assert record['returncode'] == case['expected_exit'], label
    command = record['command']
    assert command[-1] == case['module']
    assert command[command.index('-config')+1] == case['config']
    deps = dependencies(directory, case['module']) + [case['config']]
    for dep in deps:
        assert sha(directory / dep) == record['inputs_sha256'][dep], (label, dep)
    if case['expected_exit'] == 0:
        assert 'Error:' not in raw, label
        if record['mode'] == 'simulation':
            assert '1000 traces generated' in raw
        else:
            assert 'Model checking completed. No error has been found.' in raw
    else:
        assert case['expected_exit'] in (12, 13)
        assert ('Error: Invariant ' in raw if case['expected_exit'] == 12
                else re.search(r'Temporal propert(?:y .+ was|ies were) violated', raw))
        assert read(manifest_path.with_name(label + '_trace.json'))['counterexample']['state']
    records.append({'label': label, 'stage': case['stage'], 'exit': record['returncode'],
                    'mode': record['mode'], 'dependencies': deps,
                    'log_sha256': sha(manifest_path.with_suffix('.log'))})

experiments = []
for item in current_index['experiments']:
    record = read(WORK / 'stage_4' / 'results' / (item['label'] + '.json'))
    assert record['result'] == 'PASS'
    for dep, mapped in item['source_files'].items():
        assert sha(WORK / 'stage_4' / mapped) == record['inputs_sha256'][dep]
    experiments.append(item['label'])

prior_model_changes = []
for case in old_index['tlc']:
    for name, digest in case['relevant_sha256'].items():
        file = WORK / case['stage'] / name
        if sha(file) != digest:
            prior_model_changes.append(str(file))
assert not prior_model_changes

# The earlier executable codec/tree checks still describe these exact files.
kernel_unchanged = {}
for name in ['optimization_kernels.py', 'optimization_checks.py']:
    kernel_unchanged[name] = sha(WORK / 'stage_4' / name) == sha(ROOT.parent / 'audit_001' / 'prototype' / name)
assert all(kernel_unchanged.values())
result = {'result': 'PASS', 'documents': docs, 'validated_tlc_runs': len(records),
          'tlc': records, 'validated_experiments': experiments,
          'prior_model_changes': prior_model_changes,
          'codec_and_tree_sources_unchanged': kernel_unchanged}
(ROOT / 'revision_integrity.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
print(json.dumps({'result': 'PASS', 'validated_tlc_runs': len(records),
                  'validated_experiments': experiments, 'documents': docs,
                  'prior_model_changes': prior_model_changes,
                  'codec_and_tree_sources_unchanged': kernel_unchanged}, indent=2))
