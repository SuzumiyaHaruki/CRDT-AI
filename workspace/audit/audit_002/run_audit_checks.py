"""Independent, read-only candidate evidence audit and copied TLC reruns."""
from pathlib import Path
import hashlib
import json
import os
import re
import shutil
import subprocess
import time

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
STAGE = BASE / 'workspace' / 'stage_3'
JAVA = Path(r'C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot\bin\java.exe')
JAR = BASE / '.tools' / 'tla2tools.jar'


def audit_evidence():
    data = json.loads((STAGE / 'evidence_index.json').read_text(encoding='utf-8'))
    checked = {}
    rows = []
    for run in data['selected_runs']:
        for path, expected in run['sha256'].items():
            p = Path(path)
            assert p.name != 'stage_report.json'
            if path not in checked:
                checked[path] = hashlib.sha256(p.read_bytes()).hexdigest()
            assert checked[path] == expected, (run['name'], path)
        raw = (STAGE / run['raw_output']).read_text(encoding='utf-8')
        if run['expected'] == 'pass':
            assert 'Model checking completed. No error has been found.' in raw, run['name']
            counts = re.search(r'([\d,]+) states generated, ([\d,]+) distinct states found, ([\d,]+) states left on queue', raw)
            assert counts and int(counts[3].replace(',', '')) == 0, run['name']
            assert int(counts[2].replace(',', '')) == run['distinct_states']
        else:
            assert 'Error:' in raw and ('violated' in raw or 'Temporal properties were violated' in raw), run['name']
        rows.append({'name': run['name'], 'expected': run['expected'], 'result': run['result'], 'category': run['category']})
    result = {'selected_runs': rows, 'unique_current_hashes_verified': len(checked), 'sha256': checked}
    (HERE / 'evidence_integrity.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(f'Verified current hashes and raw outcomes for {len(rows)} selected runs ({len(checked)} unique files).', flush=True)


def run_tlc():
    models = HERE / 'models'
    rawdir = HERE / 'raw'
    models.mkdir(exist_ok=True)
    rawdir.mkdir(exist_ok=True)
    cases = [
        ('ClearRefinement', 'ClearRefinement', True),
        ('ClearRefinement', 'negative_clear_remote', False),
        ('ClearRefinement', 'negative_clear_facts', False),
        ('ClearRefinement', 'negative_clear_pin', False),
        ('ClearRefinement', 'witness_clear_late', False),
        ('Transfer', 'Transfer', True),
        ('Retention', 'Retention', True),
        ('TargetGraph', 'TargetGraph', True),
        ('TargetGraph', 'target_ephemeral', True),
        ('EmptyCertificates', 'EmptyCertificates', True),
        ('ChatHistory', 'core_3rep', True),
        ('ChatHistory', 'core_bulk', True),
        ('ChatHistory', 'core_reminder_reset', True),
        ('Retention', 'negative_early_accepted', False),
        ('TargetGraph', 'target_no_pin', False),
        ('ChatHistory', 'negative_no_auto', False),
    ]
    for module in {x[0] for x in cases}:
        shutil.copyfile(STAGE / f'{module}.tla', models / f'{module}.tla')
    results = []
    for module, config, passing in cases:
        shutil.copyfile(STAGE / f'{config}.cfg', models / f'{config}.cfg')
        command = [str(JAVA), '-Xmx1536m', '-XX:+UseParallelGC', '-Dfile.encoding=UTF-8',
                   '-cp', str(JAR), 'tlc2.TLC', '-workers', '1', '-seed', '20261201',
                   '-fp', '0', '-coverage', '1', '-deadlock', '-metadir', str(rawdir / f'{config}.states'),
                   '-config', str(models / f'{config}.cfg'), str(models / f'{module}.tla')]
        started = time.monotonic()
        print(f'Start {config}', flush=True)
        with (rawdir / f'{config}.out').open('w', encoding='utf-8') as out:
            process = subprocess.run(command, cwd=models, stdout=out, stderr=subprocess.STDOUT)
        raw = (rawdir / f'{config}.out').read_text(encoding='utf-8')
        success = 'Model checking completed. No error has been found.' in raw
        expected = success if passing else ('Error:' in raw and 'violated' in raw)
        row = {'module': module, 'config': config, 'command': command, 'cwd': str(models),
               'exit_code': process.returncode, 'expected_pass': passing, 'expected_result_observed': expected,
               'seconds': round(time.monotonic()-started, 3),
               'counts': re.findall(r'[\d,]+ states generated, [\d,]+ distinct states found, [\d,]+ states left on queue', raw),
               'sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [models/f'{module}.tla', models/f'{config}.cfg']}}
        results.append(row)
        (HERE / 'tlc_results.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
        print(json.dumps({k: v for k, v in row.items() if k not in {'command', 'sha256', 'cwd'}}), flush=True)
        assert expected, config


if __name__ == '__main__':
    audit_evidence()
    run_tlc()
