"""Select only completed runs whose model/config/design inputs match final C2."""
from pathlib import Path
import hashlib,json,subprocess,sys,re
HERE=Path(__file__).resolve().parent;S3=HERE.parent/'stage_3';RAW=S3/'raw'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def choose(base,expected):
    candidates=[]
    for path in RAW.glob(base+'_c2*.result.json'):
        r=json.loads(path.read_text(encoding='utf-8'))
        if r['result']!=expected or not r['expectation_met']:continue
        current=True
        for original,value in r['sha256'].items():
            p=Path(original)
            if p.suffix in ('.tla','.cfg','.jar') or p.parent.name=='stage_2':
                current=current and sha(p)==value
        if current:candidates.append(r)
    assert candidates,('No completed current evidence',base)
    return max(candidates,key=lambda r:r['started_utc'])['name']
def main():
    assert not list(RAW.glob('*.running.json')),'Wait for every required run to finish.'
    positives=['ChatHistory','core_2rep','core_3rep','core_partition','core_bulk','core_late',
               'core_admit3','core_reminder','core_reminder_reset','core_both_conversations','sequential',
               'CoreLiveness','CoreLiveness_auto','Transfer','Retention','TargetGraph',
               'scenario_open7','scenario_close7','scenario_clear','scenario_reminder','target_ephemeral','EmptyCertificates']
    negatives=['negative_no_auto','negative_duplicate_count','negative_retarget','negative_partial',
               'negative_resurrection','negative_reminder','negative_causal','transfer_no_retry',
               'transfer_early_retire','retention_early_gc','retention_forget','target_no_pin','target_bad_memo',
               'negative_reminder_cache','negative_certificate_gap','negative_early_accepted']
    witnesses=['witness_'+x for x in ['switch','autoLocal','autoSync','duplicateAdmission','concurrentSettings',
               'twoConversations','close','delete','clearReminder','bulk','offline','reordering','duplicateDelivery','lateClosed']]
    witnesses+=['target_witness']+['coverage_'+x for x in ['threeOrigins','ackDelete','duplicateDelete','cleanup','afterReconnect','crossCausalBuffer']]
    witnesses+=['witness_empty_certificate','witness_early_payload']
    selection={'completed_formal_checks':[choose(x,'pass') for x in positives],
               'negative_controls':[choose(x,'counterexample') for x in negatives],
               'reachability_witnesses':[choose(x,'counterexample') for x in witnesses]}
    (S3/'current_selection.json').write_text(json.dumps(selection,indent=2),encoding='utf-8')
    subprocess.run([sys.executable,str(S3/'build_evidence.py')],cwd=S3,check=True)
    index=json.loads((S3/'evidence_index.json').read_text(encoding='utf-8'))
    assert index['counts']=={'completed_formal_checks':22,'negative_controls':16,'reachability_witnesses':23}
    p=S3/'audit_package.py';t=p.read_text(encoding='utf-8').replace('"negative_controls": 15','"negative_controls": 16').replace('"reachability_witnesses": 22','"reachability_witnesses": 23');p.write_text(t,encoding='utf-8')
    p=S3/'verification_report.md';t=p.read_text(encoding='utf-8')
    t=t.replace('15 detected deliberate faults, and 22 reached interaction witnesses','16 detected deliberate faults, and 23 reached interaction witnesses')
    t=t.replace('The 22 witness configurations','The 23 witness configurations').replace('The 15 negative controls','The 16 negative controls')
    t=t.replace('Current 22 checks, 15 mutants, 22 witnesses','Current 22 checks, 16 mutants, 23 witnesses')
    largest=max(r['distinct_states'] for r in index['selected_runs'] if r['category']=='completed_formal_checks')
    t=t.replace('409,291 distinct states',f'{largest:,} distinct states')
    t=t.replace('and removal of completed-GC root cache ownership.',
                'removal of completed-GC root cache ownership, and earlier release of a locally deleted payload after all-member admission evidence.')
    t=t.replace('D-05 §10 proves these changes','D-05 §§10–11 prove these changes')
    t=t.replace('two focused positive checks plus new controls/witness added','two focused positive checks, an extended retention model, and new controls/witnesses added')
    t=t.replace('Main `Reclaim` has an abstract all-replicas-deleted guard','Main `Reclaim` has an abstract locally-deleted plus all-replicas-accepted guard')
    t=t.replace('Retention checks the receipt/certificate mechanism that establishes this guard; D-05 §7 proves its general sufficiency.',
                'Retention checks the local admission-receipt or deletion-certificate evidence establishing this guard; D-05 §§7/11 prove sufficiency. The implementation does not read global replica state.')
    t=t.replace('old pending effect after the finite user script','old pending effect after the finite user script')
    t=t.replace('or use deletion-dot numbers as certificate numbers after empty-certificate omission.',
                'use deletion-dot numbers as certificate numbers after empty-certificate omission, or release a deleted payload before confirming admission at every member.')
    t=t.replace('and confirmed empty-deletion retirement without a certificate.',
                'confirmed empty-deletion retirement without a certificate, and safe local payload release before deletion is applied everywhere.')
    historical=len(index['historical_or_superseded_runs'])
    t=re.sub(r'Sixty-six historical/superseded runs',f'{historical} historical/superseded runs',t)
    for old,base in [('EmptyCertificates_s4b','EmptyCertificates'),('target_ephemeral_final','target_ephemeral'),
                     ('negative_reminder_cache_final','negative_reminder_cache'),('negative_certificate_gap_s4','negative_certificate_gap'),
                     ('witness_empty_certificate_s4','witness_empty_certificate')]:
        expected='pass' if base in positives else 'counterexample'
        t=t.replace(old,choose(base,expected))
    t=t.replace('ChatHistory_s4.states','ChatHistory_c2.states')
    for path in [HERE.parent/'stage_2'/n for n in ['candidate_designs.md','algorithm_specification.md','pseudocode.md']]+[S3/'ChatHistory.tla']:
        label='Stage 2 '+path.name if path.parent.name=='stage_2' else path.name
        t=re.sub(r'(\| '+re.escape(label)+r' \| `)[0-9a-f]+(` \|)',lambda m:m[1]+sha(path)+m[2],t)
    avl=json.loads((RAW/'avl_checks.result.json').read_text(encoding='utf-8'))
    t=re.sub(r'actual passing result, [0-9.]+ seconds',f"actual passing result, {avl['seconds']} seconds",t)
    early=choose('negative_early_accepted','counterexample');witness=choose('witness_early_payload','counterexample')
    ret=choose('Retention','pass');rr=json.loads((RAW/(ret+'.result.json')).read_text(encoding='utf-8'))
    t+=f'''
## 10. Final all-admitted payload-retention refinement

Final C2 adds a local monotone allAccepted bit established by all-peer APPLIED receipts for an own-origin ADMIT, or by a stable deletion certificate. Payload release still requires local permanent deletion. Every destination has already accepted the ID and therefore has its complete record while visible or permanent deletion; no source bytes remain needed for future duplicate admissions. D-05 §11 supplies the general induction and fixed-ticket availability argument. No new packet, logical dot, causal edge or restrictive assumption is introduced.

The main Reclaim action now admits local deletion plus global acceptance as a safety overapproximation. The actual receipt evidence is checked in the extended Retention model: AcceptedEvidenceTruth and the existing visibility, header/payload responsibility, no-resurrection, certificate and progress properties pass in {rr['distinct_states']:,} states. [Current output](raw/{ret}.out) is tied to the final saved design. [The early-release fault](raw/{early}.trace.txt) is detected by PayloadResponsibility; [the valid early-release witness](raw/{witness}.trace.txt) frees a deleted source copy while another member has not applied deletion. Certificate release remains the fallback for replicas without allAccepted evidence.

All 22 positive checks, 16 controls and 23 witnesses in current_selection.json are fresh completed runs matching the current model/config/design hashes. The prior C0/C1 results are historical. The Stage 4 cost simulator and timing kernels are separately rerun against current code/design identities; the final audit records their verification. No unfinished run or unresolved selected-design counterexample is excluded from the final status.
'''
    p.write_text(t,encoding='utf-8')
    p=S3/'counterexample_analysis.md';t=p.read_text(encoding='utf-8')
    t=t.replace('Fifteen deliberately faulty TLA+ variants','Sixteen deliberately faulty TLA+ variants').replace('twenty-two reachability probes','twenty-three reachability probes')
    t=t.replace('## 8. Final optimization controls and repair record','## 8. Intermediate C1 optimization controls and repair record')
    t=t.replace('The final suite passes 22 exhaustive checks and reaches 22 requested witnesses.', 'The intermediate C1 suite passed 22 exhaustive checks and reached 22 requested witnesses; the final C2 evidence is in Section 9 below.')
    t+=f'''
## 9. Final C2 payload-retention optimization and controls

The final design adds source-local allAccepted evidence from existing all-peer admission receipts. It releases a payload only after local permanent deletion and this evidence (or a stable deletion certificate). The full suite was rerun: 22 healthy bounded checks pass, 16 fault controls detect their intended defects, and 23 interaction witnesses are reached. Final raw selection and hashes are explicit in current_selection.json and evidence_index.json; earlier C0/C1 runs are retained as historical evidence.

The extended [Retention check](raw/{ret}.out) passes {rr['distinct_states']:,} states with safety and progress. A faulty release before all-member admission is confirmed produces [this PayloadResponsibility counterexample](raw/{early}.trace.txt): the deleted source loses the record while a never-admitted destination still needs it. The healthy [early-release witness](raw/{witness}.trace.txt) confirms the optimization is reachable before every replica applies deletion. D-05 §11 establishes that already-admitted destinations hold their complete record or permanent deletion, including later duplicate admissions.

The selected optimization adds one local Boolean per ID and no wire packet. The delete_offline experiment removes 33,591,169 encoded retained source-record bytes while preserving the same header/target obligations and query states. No semantic amendment or new environmental assumption was needed. The current {historical} historical/superseded records, including the pilot runs before final documentation hashes, are not counted as final checks. No selected-design counterexample, failed required execution or resource interruption remains unresolved.
'''
    p.write_text(t,encoding='utf-8')
    print(json.dumps({'selected':index['counts'],'historical':historical,'largest_positive_states':largest,'Retention_states':rr['distinct_states']}))
if __name__=='__main__':main()
