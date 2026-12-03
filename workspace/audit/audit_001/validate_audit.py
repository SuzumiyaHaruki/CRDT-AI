"""Validate this audit's report schema and executed-evidence inventory."""
from pathlib import Path
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[2]


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def validate(value, schema):
    kind = schema.get('type')
    expected = {'object': dict, 'array': list, 'string': str}
    if kind in expected:
        assert isinstance(value, expected[kind]), (kind, value)
    if 'enum' in schema:
        assert value in schema['enum'], value
    if kind == 'object':
        assert set(schema.get('required', [])) <= set(value)
        if schema.get('additionalProperties') is False:
            assert set(value) <= set(schema.get('properties', {}))
        for key, item in value.items():
            validate(item, schema.get('properties', {}).get(key, {}))
    if kind == 'array':
        for item in value:
            validate(item, schema['items'])


report = read(ROOT / 'audit_report.json')
validate(report, read(PROJECT / 'orchestrator' / 'audit_report.schema.json'))
assert sorted(s['area'] for s in report['scope']) == ['efficiency', 'semantics', 'verification']
assert len({f['id'] for f in report['findings']}) == len(report['findings'])
runs = []
for manifest in sorted((ROOT / 'models' / 'results').glob('audit_*.json')):
    if manifest.stem.endswith('_trace'):
        continue
    record = read(manifest)
    label = manifest.stem
    expected = 12 if label.endswith(('_fault', '_witness')) else 0
    assert record['status'] == 'finished' and record['returncode'] == expected, label
    raw = manifest.with_suffix('.log').read_text(encoding='utf-8')
    if expected == 0:
        assert 'Model checking completed. No error has been found.' in raw, label
    else:
        assert 'Error: Invariant ' in raw and ' is violated' in raw, label
        trace = read(manifest.with_name(label + '_trace.json'))
        assert trace['counterexample']['state'], label
    module = record['command'][-1]
    config = record['command'][record['command'].index('-config')+1]
    dependencies = [module, config]
    if module == 'AuditLifecycle.tla':
        dependencies += ['Scenarios.tla', 'ChatHistory.tla']
    if module == 'AuditCoalesceSeeded.tla':
        dependencies += ['AuditCoalesce.tla']
    for dep in dependencies:
        actual = hashlib.sha256((ROOT / 'models' / dep).read_bytes()).hexdigest()
        assert actual == record['inputs_sha256'][dep], (label, dep)
    stats = re.findall(r'([\d,]+) states generated, ([\d,]+) distinct states found, ([\d,]+) states left on queue', raw)
    row = {'label': label, 'expected_exit': expected, 'actual_exit': record['returncode'],
           'validated_dependencies': dependencies, 'command': record['command']}
    if stats:
        row.update(zip(('generated', 'distinct', 'remaining'),
                       map(lambda s: int(s.replace(',', '')), stats[-1])))
    runs.append(row)
assert len(runs) == 11
current = read(PROJECT / 'workspace' / 'stage_4' / 'results' / 'final_field_metrics_02.json')
reproduced = read(ROOT / 'prototype' / 'results' / 'audit_fields.json')
assert current['profiles'] == reproduced['profiles']
assert read(ROOT / 'prototype' / 'results' / 'audit_checks.json')['result'] == 'PASS'
output = {'result': 'PASS', 'schema_valid': True, 'tlc_runs': runs,
          'field_profiles_match_submitted': True,
          'report_sha256': hashlib.sha256((ROOT / 'audit_report.json').read_bytes()).hexdigest()}
(ROOT / 'audit_validation.json').write_text(json.dumps(output, indent=2), encoding='utf-8')
print(json.dumps({'result': 'PASS', 'schema_valid': True, 'completed_tlc_runs': len(runs),
                  'positive': sum(r['actual_exit'] == 0 for r in runs),
                  'expected_failures': sum(r['actual_exit'] == 12 for r in runs),
                  'field_profiles_match_submitted': True}))
