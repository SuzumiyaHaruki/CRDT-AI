"""Read-only revision/evidence checks and copied performance regressions."""
from pathlib import Path
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
WS = BASE / 'workspace'


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify():
    current = json.loads((WS/'stage_4'/'final_audit.json').read_text(encoding='utf-8'))
    previous = json.loads((WS/'stage_4'/'reviewed_c2'/'final_audit.json').read_text(encoding='utf-8'))
    identities = {}
    for path, value in current['sha256'].items():
        p = Path(path)
        assert p.name != 'stage_report.json'
        identities[path] = digest(p)
        assert identities[path] == value, path
    unchanged_requirements = []
    for k in range(1, 5):
        path = str(WS/f'stage_{k}'/'input.md')
        assert previous['sha256'][path] == current['sha256'][path], path
        unchanged_requirements.append(path)
    for name, item in current['experiments'].items():
        p = WS/'stage_4'/'raw'/f'{name}.json'
        assert digest(p) == item['sha256'], name
        data = json.loads(p.read_text(encoding='utf-8'))
        for path, value in data['sha256'].items():
            assert Path(path).name != 'stage_report.json'
            assert digest(Path(path)) == value, path
    evidence_path = WS/'stage_3'/'evidence_index.json'
    assert digest(evidence_path) == current['evidence_index_sha256']
    selected = json.loads(evidence_path.read_text(encoding='utf-8'))['selected_runs']
    snapshot_count = 0
    for run in selected:
        for path, value in run['sha256'].items():
            if Path(path).suffix != '.jar':
                snapshot = WS/'stage_3'/'raw'/(run['name']+'.inputs')/Path(path).name
                assert snapshot.name != 'stage_report.json'
                assert digest(snapshot) == value, str(snapshot)
                snapshot_count += 1
        raw = (WS/'stage_3'/run['raw_output']).read_text(encoding='utf-8')
        for prop in run['violated_properties']:
            assert prop in raw, (run['name'], prop)
    old_evidence = json.loads((WS/'audit'/'audit_001'/'evidence_integrity.json').read_text(encoding='utf-8'))
    for name in ['candidate_designs.md', 'algorithm_specification.md', 'pseudocode.md']:
        key = str(WS/'stage_2'/name)
        assert digest(WS/'stage_4'/'reviewed_c2'/name) == old_evidence['sha256'][key], name
    for name in ['avl_reference.py', 'clear_cost_probe.py', 'map_cost_probe.py']:
        src = WS/'audit'/'audit_001'/name
        assert digest(src) == digest(WS/'stage_4'/'audit_001_response'/name), name
        shutil.copyfile(src, HERE/name)
    result = {'current_document_hashes': identities,
              'unchanged_requirement_packs': unchanged_requirements,
              'current_experiment_hashes_verified': list(current['experiments']),
              'selected_run_archived_input_files_verified': snapshot_count,
              'reviewed_C2_matches_prior_audit': True,
              'designer_preserved_original_audit_probes': True}
    (HERE/'revision_integrity.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print('Current document/experiment hashes verified; requirement packs unchanged; C2 archive and adopted probes match prior audit.', flush=True)


def regressions():
    for name in ['map_cost_probe', 'clear_cost_probe']:
        with (HERE/f'{name}.out').open('w', encoding='utf-8') as out:
            subprocess.run([sys.executable, str(HERE/f'{name}.py')], cwd=HERE,
                           stdout=out, stderr=subprocess.STDOUT, check=True)
        print(f'Passed copied {name}', flush=True)


def workloads():
    package = HERE/'cost_package'
    for stage, name in [('stage_3', 'avl_checks.py'), ('stage_4', 'cost_experiments.py')]:
        dest = package/stage/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(WS/stage/name, dest)
    path = package/'stage_4'/'cost_experiments.py'
    spec = importlib.util.spec_from_file_location('copied_costs', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    saved = json.loads((WS/'stage_4'/'raw'/'costs_v3.json').read_text(encoding='utf-8'))
    rows = []
    for name, m, q, size in [('clear', 2048, 500, 256), ('clear_regrow', 256, 32, 64)]:
        baseline = module.experiment(name, m, q, size)
        revised = module.experiment(name, m, q, size, bulk_reset=True)
        assert baseline['semantic_history_sha256'] == revised['semantic_history_sha256']
        original = next(x for x in saved['workloads'] if x['workload'] == name)
        assert baseline['final']['C2'] == original['final']['C2'], name
        assert revised['final']['C3'] == original['final']['C3'], name
        rows.append({'workload': name, 'messages': m, 'calls': q,
                     'same_semantic_history': True,
                     'semantic_history_sha256': baseline['semantic_history_sha256'],
                     'C2': baseline['final']['C2'], 'C3': revised['final']['C3']})
        print(json.dumps({'workload': name, 'same_semantic_history': True,
                          'C2_clear_nodes': rows[-1]['C2']['source_clear_target_nodes_allocated'],
                          'C3_clear_nodes': rows[-1]['C3']['source_clear_target_nodes_allocated'],
                          'C2_wire': rows[-1]['C2']['wire_bytes'],
                          'C3_wire': rows[-1]['C3']['wire_bytes']}), flush=True)
    result = {'method': 'Copied designer simulator; independently reproduced deterministic counters and per-sync semantic assertions, not production timing.',
              'copied_cost_code_sha256': digest(path), 'workloads': rows}
    (HERE/'workload_results.json').write_text(json.dumps(result, indent=2), encoding='utf-8')


if __name__ == '__main__':
    verify()
    regressions()
    workloads()
