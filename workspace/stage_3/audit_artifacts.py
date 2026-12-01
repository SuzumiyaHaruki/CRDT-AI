"""Read only named artifacts/run metadata, then write reproduction indexes."""
import hashlib, json, pathlib, re
ROOT=pathlib.Path(__file__).resolve().parent
summaries=[]
for folder in sorted((ROOT/'runs').iterdir()):
    path=folder/'run.json'
    if not path.is_file(): continue
    item=json.loads(path.read_text(encoding='utf-8'))
    log=(folder/'output.log').read_text(encoding='utf-8')
    summaries.append(dict(name=folder.name, mode=item['mode'], status=item['status'],
                          exit_code=item['exit_code'], seconds=item['elapsed_seconds'],
                          budget=item['time_budget_seconds'],
                          statistics=[s for s in log.splitlines() if re.search(
                              r'^Progress|^\d+ states generated|^The depth|^Error:|^Model checking completed|^The number of states',s)]))
(ROOT/'current_results_summary.json').write_text(json.dumps(summaries,indent=2),encoding='utf-8')
files=[ROOT/x for x in ('ChatHistory.tla','Regressions.tla','correctness_proof.md',
                       'counterexample_analysis.md','verification_report.md','run_tlc.py',
                       'run_regressions.py','make_configs.py','audit_artifacts.py','current_results_summary.json')]
files+=list(ROOT.glob('*.cfg'))
files += [ROOT/'../stage_1'/x for x in ('input.md','requirements_analysis.md','formal_properties.md')]
files += [ROOT/'../stage_2'/x for x in ('input.md','candidate_designs.md','algorithm_specification.md','pseudocode.md')]
files += [ROOT/'input.md']
manifest={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
jar=pathlib.Path(r'C:\Users\23359\Desktop\CRDT\.tools\tla2tools.jar')
manifest[str(jar)]=hashlib.sha256(jar.read_bytes()).hexdigest()
(ROOT/'current_artifact_hashes.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
for f in files:
    text=f.read_text(encoding='utf-8',errors='strict')
    if f.suffix=='.md' and f.parent==ROOT:
        assert text.count('```')%2==0, f
        assert not re.search(r'\b(?:TODO|TBD|FIXME)\b',text), f
for name in ('small_fixed','triple_small','simulation_short','final_auto','final_reminder','final_duplicate','final_clear',
             's4_core','s4_auto','s4_reminder','s4_duplicate','s4_clear'):
    run=json.loads((ROOT/'runs'/name/'run.json').read_text(encoding='utf-8'))
    assert run['exit_code']==0 and run['status']=='completed'
    assert run['hashes']['ChatHistory.tla']==manifest['ChatHistory.tla']
    if name.startswith('final_'):
        assert run['hashes']['Regressions.tla']==manifest['Regressions.tla']
    for source in ('algorithm_specification.md','pseudocode.md'):
        key=next(k for k in run['hashes'] if k.endswith(source))
        expected=ROOT/'../stage_2'/source if name.startswith('s4_') else ROOT/'../stage_4/baseline'/source
        assert run['hashes'][key]==hashlib.sha256(expected.read_bytes()).hexdigest()
for name in ('final_witness','final_noauto','final_resurrect','final_resetall'):
    run=json.loads((ROOT/'runs'/name/'run.json').read_text(encoding='utf-8'))
    assert run['exit_code']==12
report=(ROOT/'verification_report.md').read_text(encoding='utf-8')
for prefix,count in [('FR',9),('SR',6),('CR',13),('DC',5),('ER',6)]:
    for n in range(1,count+1): assert f'| {prefix}-{n:02} |' in report
print(json.dumps({'audited_files':len(files),'runs':len(summaries),
                  'baseline_and_current_hashes_match_corresponding_runs':True,
                  'mandatory_ID_rows':39,'utf8':'valid','draft_placeholders':'none'},indent=2))
