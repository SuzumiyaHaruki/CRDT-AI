"""Final UTF-8, traceability, evidence identity, and experiment audit."""
from pathlib import Path
import ast,datetime,hashlib,json,re,subprocess,sys
HERE=Path(__file__).resolve().parent;S3=HERE.parent/'stage_3'
OUT=HERE/'final_audit.json'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    assert not list((S3/'raw').glob('*.running.json')),'A required formal run is still active.'
    # These audits validate actual outputs, archived inputs, and current identities.
    subprocess.run([sys.executable,str(S3/'build_evidence.py')],cwd=S3,check=True)
    subprocess.run([sys.executable,str(S3/'audit_package.py')],cwd=S3,check=True)
    names={
       'stage_1':['requirements_analysis.md','formal_properties.md'],
       'stage_2':['candidate_designs.md','algorithm_specification.md','pseudocode.md'],
       'stage_3':['correctness_proof.md','counterexample_analysis.md','ChatHistory.tla','ChatHistory.cfg','verification_report.md'],
       'stage_4':['complexity_analysis.md','limitations.md','traceability_matrix.md']}
    required=[HERE.parent/stage/name for stage,files in names.items() for name in files]
    for p in required:
        assert p.is_file() and p.stat().st_size,str(p)
        p.read_text(encoding='utf-8')
    documents=[p for p in required if p.suffix=='.md']+[HERE/'experiment_results.md',S3/'run_results.md']
    links=0
    for p in documents:
        text=p.read_text(encoding='utf-8')
        for target in re.findall(r'\]\(([^)]+)\)',text):
            if target.startswith(('http:','https:','#')):continue
            target=target.split('#',1)[0]
            resolved=(p.parent/target).resolve()
            assert resolved==OUT or resolved.is_file(),(p.name,target)
            links+=1
    matrix=(HERE/'traceability_matrix.md').read_text(encoding='utf-8')
    header=['Requirement ID','Formal Property or Proof Obligation','Algorithm Component',
            'Verification Method','Evidence Reference','Verification Status']
    rows=[];headers=0
    for line in matrix.splitlines():
        if not line.startswith('|'):continue
        fields=[x.strip() for x in line.strip().strip('|').split('|')]
        assert len(fields)==6,('Matrix must have exactly six columns',line)
        if fields==header:headers+=1
        elif all(re.fullmatch(r':?-+:?',x) for x in fields):continue
        else:rows.append(fields)
    assert headers==3
    mandatory=[f'{prefix}-{n:02}' for prefix,count in [('FR',9),('SR',6),('CR',13),('DC',5),('ER',6)] for n in range(1,count+1)]
    for requirement in mandatory:
        assert sum(r[0]==requirement for r in rows)==1,requirement
    for n in range(1,13):assert any(r[0]==f'A-{n:02}' for r in rows)
    index=json.loads((S3/'evidence_index.json').read_text(encoding='utf-8'))
    assert index['counts']=={'completed_formal_checks':23,'negative_controls':19,'reachability_witnesses':24}
    assert all(r['expectation_met'] for r in index['selected_runs'])
    experiments={}
    for name in ['costs_v3','queries_v3']:
        p=HERE/'raw'/(name+'.json');r=json.loads(p.read_text(encoding='utf-8'))
        for original,value in r['sha256'].items():assert sha(Path(original))==value,(name,original)
        assert Path(r['environment']['executable']).is_absolute()
        experiments[name]={'sha256':sha(p),'command':r['command'],'seconds':r['seconds']}
    costs=json.loads((HERE/'raw'/'costs_v3.json').read_text(encoding='utf-8'))
    assert len(costs['workloads'])==13
    for row in costs['workloads']:
        for candidate in ['A','B','C0','C1','C2','C3']:
            r=row['final'][candidate]
            assert r['oracle_comparisons']>0
            assert r['wire_bytes']==r['record_bytes']+r['metadata_and_protocol_bytes']
        assert row['final']['C1']['wire_bytes']==row['final']['C2']['wire_bytes']
        assert row['C2_C3_same_semantic_history']
        assert row['final']['C3']['source_clear_target_nodes_allocated']==0
    deletion=next(r for r in costs['workloads'] if r['workload']=='delete_offline')
    assert deletion['before_reconnect']['C1']['retained_deleted_record_bytes']==33591169
    assert deletion['before_reconnect']['C2']['retained_deleted_record_bytes']==0
    clearing=next(r for r in costs['workloads'] if r['workload']=='clear')
    assert clearing['final']['C0']['certificates_emitted']==500
    assert clearing['final']['C2']['certificates_emitted']==1
    query=json.loads((HERE/'raw'/'queries_v3.json').read_text(encoding='utf-8'))
    assert len(query['queries'])==15 and len(query['mutations'])==4
    assert all(len(r[k]['samples_ns'])==5 for r in query['queries']+query['mutations'] for k in ['baseline','optimized'])
    probe=json.loads((HERE/'audit_001_response'/'probe_evidence.json').read_text(encoding='utf-8'))
    assert probe['result']=='pass'
    for original,value in probe['sha256'].items():assert sha(Path(original))==value,original
    clear=json.loads((HERE/'audit_001_response'/'clear_cost_results.json').read_text(encoding='utf-8'))
    assert clear['equivalence_cases_with_continuations']==70240
    assert all(r['same_semantic_projection'] and r['reset']['new_target_nodes']==0 for r in clear['rows'])
    for finding in ['AUD-001','AUD-002']:assert finding in matrix
    for p in HERE.glob('*.py'):ast.parse(p.read_text(encoding='utf-8'),filename=str(p))
    input_files=[HERE.parent/stage/'input.md' for stage in names]
    result={
      'result':'pass','checked_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
      'candidate':'C3','formal_evidence_counts':index['counts'],
      'historical_runs':len(index['historical_or_superseded_runs']),
      'matrix_rows':len(rows),'matrix_columns':header,'numbered_Part_I_requirements':len(mandatory),
      'relative_document_links':links,'required_files':len(required),'deliverables':'D-01 through D-10',
      'workloads':13,'query_cases':15,'mutation_cases':4,'audit_clear_comparisons':70240,
      'audit_dispositions':{'AUD-001':'Addressed: corrected nested balanced-map and per-record query bounds, with reproduced map counts.',
                            'AUD-002':'Addressed: implemented local full-clear reset, proved refinement, reran focused/full checks and compared allocations.'},
      'unfinished_mandatory_work':[],'blockers':[],
      'remaining_review_obligations':['Independent auditor re-review of C3 and the finding responses.','Independent human acceptance under Section 18.'],
      'evidence_limits':['Finite compositional TLC models, with written general proofs; no unbounded machine-checked refinement theorem.',
                         'Serialized-cost and Python kernel measurements; no production implementation/performance claim.'],
      'experiments':experiments,'sha256':{str(p):sha(p) for p in required+input_files},
      'evidence_index_sha256':sha(S3/'evidence_index.json')}
    OUT.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in ['sha256','experiments','matrix_columns']}))
if __name__=='__main__':main()
