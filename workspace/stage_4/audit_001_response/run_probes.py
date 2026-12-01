"""Reproduce the auditor's unchanged finite probes against the current AVL code.

Run this file from Stage 4 using launch_python.ps1. Outputs stay in this directory;
the independent audit directory is never modified.
"""
from pathlib import Path
import datetime, hashlib, json, platform, subprocess, sys, time

HERE = Path(__file__).resolve().parent
STAGE4 = HERE.parent
AUDIT = STAGE4.parent / 'audit' / 'audit_001'
S2 = STAGE4.parent / 'stage_2'
S3 = STAGE4.parent / 'stage_3'

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    # The audit's Python kernels are retained verbatim; imports resolve locally.
    for name in ['map_cost_probe.py', 'clear_cost_probe.py']:
        dest = HERE / name
        if not dest.exists(): dest.write_bytes((AUDIT / name).read_bytes())
        assert sha(dest) == sha(AUDIT / name)
    ref = HERE / 'avl_reference.py'
    if not ref.exists(): ref.write_bytes((S3 / 'avl_checks.py').read_bytes())
    assert sha(ref) == sha(S3 / 'avl_checks.py')
    inputs = [Path(__file__), ref] + [HERE / f for f in ['map_cost_probe.py','clear_cost_probe.py']]
    inputs += [S2 / f for f in ['candidate_designs.md','algorithm_specification.md','pseudocode.md']]
    started = time.monotonic()
    runs = []
    for name in ['map_cost_probe', 'clear_cost_probe']:
        command = [sys.executable, str(HERE / (name + '.py'))]
        with (HERE / (name + '.out')).open('w', encoding='utf-8') as out:
            r = subprocess.run(command, cwd=HERE, stdout=out, stderr=subprocess.STDOUT)
        assert r.returncode == 0, name
        runs.append({'command': command, 'returncode': r.returncode, 'output': name+'.out'})
    result = {'result':'pass','candidate':'C3',
              'checked_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'seconds':time.monotonic()-started,
              'environment':{'python':sys.version,'executable':sys.executable,'platform':platform.platform()},
              'runs':runs,'sha256':{str(p):sha(p) for p in inputs},
              'limitations':['Finite kernel equivalence/allocation and map-comparison counts, not full protocol or latency/RSS.',
                             'Map probe excludes closure/extrema registration and the second index; analytical bounds account for them.',
                             'Tree shape/IDs may differ after reset; fixed target values and observable continuations agree.']}
    (HERE/'probe_evidence.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({'result':'pass','seconds':result['seconds'],
       'clear_equivalence_cases':json.loads((HERE/'clear_cost_results.json').read_text(encoding='utf-8'))['equivalence_cases_with_continuations']}))

if __name__=='__main__':main()
