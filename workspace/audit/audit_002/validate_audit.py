"""Check the follow-up report and reproduced evidence without candidate writes."""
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
    types = {'object': dict, 'array': list, 'string': str}
    if kind in types:
        assert isinstance(value, types[kind])
    if 'enum' in schema:
        assert value in schema['enum']
    if kind == 'object':
        assert set(schema.get('required', [])) <= set(value)
        if schema.get('additionalProperties') is False:
            assert set(value) <= set(schema.get('properties', {}))
        for key, item in value.items():
            validate(item, schema.get('properties', {}).get(key, {}))
    elif kind == 'array':
        for item in value:
            validate(item, schema['items'])


report = read(ROOT / 'audit_report.json')
validate(report, read(PROJECT / 'orchestrator' / 'audit_report.schema.json'))
assert report['decision'] == 'ready' and not report['findings']
assert sorted(s['area'] for s in report['scope']) == ['efficiency', 'semantics', 'verification']
assert all(not s['unfinished'] for s in report['scope'])
runs = []
for manifest in sorted((ROOT / 'models' / 'results').glob('audit002_*.json')):
    if manifest.stem.endswith('_trace'):
        continue
    record = read(manifest)
    expected = 12 if manifest.stem.endswith(('_fault', '_witness')) else 0
    assert record['status'] == 'finished' and record['returncode'] == expected
    raw = manifest.with_suffix('.log').read_text(encoding='utf-8')
    if expected == 0:
        assert 'Model checking completed. No error has been found.' in raw
    else:
        assert 'Error: Invariant ' in raw and ' is violated' in raw
        assert read(manifest.with_name(manifest.stem + '_trace.json'))['counterexample']['state']
    # All copied source files present when the run started remain unchanged.
    for name, digest in record['inputs_sha256'].items():
        assert hashlib.sha256((ROOT / 'models' / name).read_bytes()).hexdigest() == digest
    stats = re.findall(r'([\d,]+) states generated, ([\d,]+) distinct states found, ([\d,]+) states left on queue', raw)
    runs.append({'label': manifest.stem, 'exit': expected,
                 'distinct_states': int(stats[-1][1].replace(',', '')),
                 'command': record['command']})
assert len(runs) == 8
new = read(ROOT / 'prototype' / 'results' / 'audit002_journal.json')
old = read(PROJECT / 'workspace' / 'stage_4' / 'results' / 'aud001_journal_01.json')
assert new['result'] == old['result'] == 'PASS'
for key in ('generated', 'boundaries', 'workloads'):
    assert new[key] == old[key], key
new_trade = read(ROOT / 'prototype' / 'results' / 'audit002_tradeoffs.json')
old_trade = read(PROJECT / 'workspace' / 'stage_4' / 'results' / 'aud001_tradeoffs_02.json')
for key in old_trade:
    if key not in ('command', 'inputs_sha256'):
        assert new_trade[key] == old_trade[key], key
result = {'result': 'PASS', 'schema_valid': True, 'tlc_runs': runs,
          'journal_workloads_match': True, 'generated_checks_match': True,
          'tradeoff_results_match': True,
          'report_sha256': hashlib.sha256((ROOT / 'audit_report.json').read_bytes()).hexdigest()}
(ROOT / 'audit_validation.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
print(json.dumps({'result': 'PASS', 'schema_valid': True, 'completed_tlc_runs': len(runs),
                  'all_workload_and_tradeoff_results_match': True}))
