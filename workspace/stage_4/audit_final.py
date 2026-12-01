"""Final package identity and evidence audit. Does not access controller stage_report files."""
import hashlib, json, pathlib, re
ROOT=pathlib.Path(__file__).resolve().parent
STAGES=ROOT.parent
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
specs={name:sha(STAGES/'stage_2'/name) for name in ('algorithm_specification.md','pseudocode.md')}
evidence=[]; files=[]
checks=[('stage_3','s4_core',0),('stage_3','s4_auto',0),('stage_3','s4_reminder',0),
        ('stage_3','s4_duplicate',0),('stage_3','s4_clear',0),('stage_3','s4_witness',12),
        ('stage_3','s4_noauto',12),('stage_3','s4_resurrect',12),('stage_3','s4_resetall',12),
        ('stage_4','cache_checked',0),('stage_4','stale_control',12),('stage_4','coverage_control',12)]
for stage,name,expected in checks:
    folder=STAGES/stage/'runs'/name
    result=json.loads((folder/'run.json').read_text(encoding='utf-8'))
    assert result['exit_code']==expected and result['status']=='completed', name
    for source,digest in specs.items():
        key=next(k for k in result['hashes'] if k.endswith(source))
        assert result['hashes'][key]==digest, (name,source)
    if stage=='stage_4':
        assert result['hashes']['TargetCache.tla']==sha(ROOT/'TargetCache.tla')
    else:
        assert result['hashes']['ChatHistory.tla']==sha(STAGES/'stage_3/ChatHistory.tla')
        if 'Regressions.tla' in result['hashes']:
            assert result['hashes']['Regressions.tla']==sha(STAGES/'stage_3/Regressions.tla')
    text=(folder/'output.log').read_text(encoding='utf-8')
    evidence.append(dict(path=str(folder.relative_to(STAGES)),exit_code=expected,
                         seconds=result['elapsed_seconds'],budget=result['time_budget_seconds'],
                         statistics=[s for s in text.splitlines() if re.search(
                             r'^\d+ states generated|^Progress|^Error:|^Model checking completed|^The depth',s)]))
    files += [folder/'run.json',folder/'output.log']
exp=json.loads((ROOT/'experiment_results.json').read_text(encoding='utf-8'))
assert exp['source_sha256']==sha(ROOT/'cache_experiment.py')
assert exp['tests']['compared_transitions']==24000 and exp['tests']['stale_generation_control_detected']
matrix=(ROOT/'traceability_matrix.md').read_text(encoding='utf-8')
for line in matrix.splitlines():
    if line.startswith('|'): assert len(line.split('|')[1:-1])==6, line
for prefix,count in [('A',12),('FR',9),('SR',6),('CR',13),('DC',5),('ER',6)]:
    for n in range(1,count+1): assert f'| {prefix}-{n:02} |' in matrix
for section in ('Section 3.2','Section 5 final paragraph','Section 10.1 prose','Section 12.2',
                'Section 16.3.1','Section 16.3.2','Section 16.3.3','Section 19.3'):
    assert f'| {section} |' in matrix
selected={
 'stage_1':['input.md','requirements_analysis.md','formal_properties.md'],
 'stage_2':['input.md','candidate_designs.md','algorithm_specification.md','pseudocode.md'],
 'stage_3':['input.md','correctness_proof.md','counterexample_analysis.md','verification_report.md',
            'ChatHistory.tla','Regressions.tla','run_tlc.py','run_regressions.py','audit_artifacts.py'],
 'stage_4':['input.md','complexity_analysis.md','limitations.md','traceability_matrix.md','TargetCache.tla',
            'cache_experiment.py','run_cache_tlc.py','audit_final.py','experiment_results.json']}
for stage,names in selected.items(): files += [STAGES/stage/n for n in names]
files += list((STAGES/'stage_3').glob('*.cfg'))+list(ROOT.glob('*.cfg'))
files += [ROOT/'baseline'/n for n in ('algorithm_specification.md','pseudocode.md','candidate_designs.md')]
for p in files:
    text=p.read_text(encoding='utf-8',errors='strict')
    if p.suffix=='.md':
        assert text.count('```')%2==0, p
        assert not re.search(r'\b(TODO|TBD|FIXME)\b',text), p
result=dict(design='S4-r1',checks=evidence,experiment=exp['tests'],
            model_unchanged=sha(STAGES/'stage_3/ChatHistory.tla'),
            limitations=['Larger Stage 3 exhaustive search incomplete',
                         'Concrete transport/index/encoding/transaction implementation refinement not mechanized',
                         'No end-to-end production performance measurement', 'Independent acceptance pending'])
(ROOT/'final_evidence.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
files.append(ROOT/'final_evidence.json')
manifest={str(p.relative_to(STAGES)):sha(p) for p in files}
manifest['tool:tla2tools.jar']=sha(pathlib.Path(r'C:\Users\23359\Desktop\CRDT\.tools\tla2tools.jar'))
(ROOT/'final_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print(json.dumps(dict(design='S4-r1',files_hashed=len(manifest),current_source_checks=len(evidence),
                     matrix_columns=6,numbered_requirement_rows=51,utf8='valid',
                     model_and_design_source_identity='matched',placeholders='none'),indent=2))
