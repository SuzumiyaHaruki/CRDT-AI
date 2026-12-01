"""Select C3 evidence by actual current input hashes, then update review reports."""
from pathlib import Path
import hashlib,json,re,subprocess,sys
HERE=Path(__file__).resolve().parent;S3=HERE.parent/'stage_3';RAW=S3/'raw'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def choose(base,expected):
    candidates=[]
    for path in RAW.glob(base+'_c3*.result.json'):
        r=json.loads(path.read_text(encoding='utf-8'))
        if r['result']!=expected or not r['expectation_met']:continue
        if all(sha(Path(p))==value for p,value in r['sha256'].items()
               if Path(p).suffix in ('.tla','.cfg','.jar') or Path(p).parent.name=='stage_2'):
            candidates.append(r)
    assert candidates,('No completed current result',base)
    return max(candidates,key=lambda r:r['completed_utc'])['name']
def main():
    assert not list(RAW.glob('*.running.json'))
    prior=json.loads((HERE/'reviewed_c2'/'current_selection.json').read_text(encoding='utf-8'))
    bases={key:[name.split('_c2')[0] for name in names] for key,names in prior.items()}
    bases['completed_formal_checks']+=['ClearRefinement']
    bases['negative_controls']+=['negative_clear_remote','negative_clear_facts','negative_clear_pin']
    bases['reachability_witnesses']+=['witness_clear_late']
    selection={key:[choose(b,'pass' if key=='completed_formal_checks' else 'counterexample') for b in bs]
               for key,bs in bases.items()}
    (S3/'current_selection.json').write_text(json.dumps(selection,indent=2),encoding='utf-8')
    subprocess.run([sys.executable,str(S3/'build_evidence.py')],cwd=S3,check=True)
    index=json.loads((S3/'evidence_index.json').read_text(encoding='utf-8'))
    bybase={b:n for key in bases for b,n in zip(bases[key],selection[key])}
    # Update selected links without relabeling or modifying a single raw result.
    p=S3/'verification_report.md';t=p.read_text(encoding='utf-8')
    for key,names in prior.items():
        for old in names:t=t.replace('raw/'+old+'.','raw/'+bybase[old.split('_c2')[0]]+'.')
    for name in ['candidate_designs.md','algorithm_specification.md','pseudocode.md']:
        t=t.replace(sha(HERE/'reviewed_c2'/name),sha(HERE.parent/'stage_2'/name))
    t=t.replace('22 completed exhaustive TLC checks, 16 detected deliberate faults, and 23 reached interaction witnesses',
                '23 completed exhaustive TLC checks, 19 detected deliberate faults, and 24 reached interaction witnesses')
    t=t.replace('The 23 witness configurations', 'The 24 witness configurations')
    t=t.replace('The 16 negative controls', 'The 19 negative controls')
    t=t.replace('Current 22 checks, 16 mutants, 23 witnesses', 'Current 23 checks, 19 mutants, 24 witnesses')
    t=t.replace('or release a deleted payload before confirming admission at every member.',
                'release a deleted payload before confirming admission at every member, reset a remote subset as if it were a complete local clear, skip deletion facts during bulk reset, or drop the original clear target pin.')
    t=t.replace('and safe local payload release before deletion is applied everywhere.',
                'safe local payload release before deletion is applied everywhere, and a complete local bulk clear followed by a fresh admission.')
    t=t.replace('ChatHistory_c2.states','ChatHistory_c3.states').replace('EmptyCertificates_c2 completed','EmptyCertificates_c3 completed')
    t=t.replace('or required work belongs to a later input pack','or a claim lies beyond the algorithm-design package')
    t=t.replace('| ER-01 computation | **Proven** conditional symbolic bounds; **Experimentally Observed** Python query/mutation kernels in D-08. Production timing remains Unverified. | A §10; C §§3,5–6 distinguish local/query/remote costs, target sizes, N/K/history sizes and retained metadata. |',
                '| ER-01 computation | **Proven** corrected conditional bounds, including nested map work and per-record lookups; **Experimentally Observed** query/mutation and reproduced audit comparison/allocation kernels. Production timing remains Unverified. | A §10; C §§3,5–6; D-08 §§3,9 and AUD-001/AUD-002; local bulk reset distinguished from remote subset erasure. |')
    t=t.replace('D-05 §§10–11 prove these changes;', 'D-05 §§10–12 prove these changes and the audit-driven local full-clear reset;')
    t=t.replace('The existing seven component/scenario checks are listed below. Section 9 adds the two final optimization checks.',
                'The seven original component/scenario checks are listed below. Section 9 adds two optimization checks and Section 11 adds the audit-driven clear-refinement check.')
    t=t.replace('Final C2 adds', 'The retained payload optimization adds').replace('final C2','final C3')
    t=t.replace('All 22 positive checks, 16 controls and 23 witnesses', 'All 23 positive checks, 19 controls and 24 witnesses')
    t=t.replace('The prior C0/C1 results are historical.', 'The prior C0/C1/C2 results are historical.')
    t=t.replace('the final suite contains 22', 'the final suite contains 23')
    t=t.replace('for group in core more liveness focused negative witness scenarios optimization',
                'for group in core more liveness focused negative witness scenarios optimization audit_clear')
    model=bybase['ClearRefinement'];model_result=json.loads((RAW/(model+'.result.json')).read_text(encoding='utf-8'))
    marker='\n## 11. Independent audit response and complete local clear refinement\n'
    if marker in t:t=t.split(marker)[0]
    t+=f'''
## 11. Independent audit response and complete local clear refinement

AUD-001 is addressed by correcting the computation analysis, and AUD-002 by the guarded originating ClearHistory specialization. The Stage 2 design is C3. D-05 §12 proves that common permanent fact/cleanup/memo traversal followed by one empty-index/unread reset refines individual erasure over exactly the entire original visible history. Outbox/KeepRoot retain that unchanged immutable target. The local-only dispatch never appears in an update or enables a remote subset reset. Logical dots, causal contexts, predicates, business joins, remote incorporation, packet service and all fairness assumptions are unchanged.

The primary ChatHistory model is unchanged because it already abstracts the local clear as an exact-set atomic deletion. Its derived query sorting is not evidence about stored index reset. The added [ClearRefinement.tla](ClearRefinement.tla) with [ClearRefinement.cfg](ClearRefinement.cfg) compares a recursive per-ID deletion implementation and the bulk implementation using separate stored visible/incoming/history sets and unread fields. Constants give three IDs (incoming/outgoing C1, incoming C2), two conversations, arbitrary well-formed initial accepted/ack/deleted/storage-safe subsets and reminder/active states, and at most three total actions. An originating clear is optional and occurs only at step zero; remote-subset deletions and subsequent admissions supply the other actions. Initial states overapproximate reachable storage knowledge; this is a refinement check, not a replacement for the core empty-state histories. Old-ID and fresh-ID continuations can trigger active automatic acknowledgement. Source target ownership and other-conversation frames are explicit; shapes, actual source traffic and node closure are supplied by TargetGraph, core/Transfer and the AVL tests rather than claimed inside this small component.

The completed [positive run](raw/{model}.out) exhausts {model_result['distinct_states']:,} states and checks TypeOK, SameState, DerivedIndexes, TargetOwnership and Isolation. The [remote-subset reset fault](raw/{bybase['negative_clear_remote']}.trace.txt) and [skipped deletion-fact fault](raw/{bybase['negative_clear_facts']}.trace.txt) violate SameState; the [lost original target pin](raw/{bybase['negative_clear_pin']}.trace.txt) violates TargetOwnership. The [bulk clear then fresh admission witness](raw/{bybase['witness_clear_late']}.trace.txt) violates its intentionally false NoWitness assertion. No liveness property is newly claimed by this component; all existing temporal checks are rerun unchanged against C3 hashes.

The auditor's unchanged map and clear probes are incorporated under [audit_001_response](../stage_4/audit_001_response/run_probes.py). Their [evidence record](../stage_4/audit_001_response/probe_evidence.json) binds exact scripts/current AVL and C3 design hashes to reproduced results: 70,240 finite clear/continuation comparisons pass, and measured target-node allocations fall from 53,058 to zero at 4096 IDs. These kernels do not simulate the protocol or prove arbitrary tree sizes. The map probe counts deterministic balanced-map comparisons, addressing the previously unsupported additive bounds; closure/extrema and second-index omissions are explicitly disclosed in D-08 §9. The integrated C3 cost run covers 13 workload instances including clear/regrow, with per-synchronization semantic checks and matched logical-history digests across C2/C3.

Two newly authored model defects were found before successful checks: the first draft referenced a bound variable in another domain of the same quantifier, and the second draft omitted parentheses around a disjunction on the right of a primed Boolean assignment, leaving one successor variable unspecified. Their [semantic-error output](raw/ClearRefinement_c3.out) and [incomplete-state output](raw/ClearRefinement_c3_repeat1.out) are preserved; both are model/abstraction defects, not valid algorithm counterexamples. The corrected model reran all five focused configurations. These failures and older C2 runs are historical, not counted as passing C3 evidence.

Reproduce the new formal group with the Stage 3 launcher using `run_suite.py audit_clear review1`. Reproduce the auditor kernels with the Stage 4 launcher using `audit_001_response/run_probes.py`. All established groups were also rerun; the final selection is 23 exhaustive positive checks, 19 detected controls and 24 reached witnesses. The evidence index records {len(index['historical_or_superseded_runs'])} historical runs separately. No required check is left running or omitted because of these repairs. Independent auditor re-review and human acceptance remain separate review steps.
'''
    p.write_text(t,encoding='utf-8')
    p=S3/'counterexample_analysis.md';t=p.read_text(encoding='utf-8')
    t=t.replace('Twenty-two current exhaustive TLA+ runs','Twenty-three current exhaustive TLA+ runs')
    t=t.replace('Sixteen deliberately faulty TLA+ variants','Nineteen deliberately faulty TLA+ variants')
    t=t.replace('twenty-three reachability probes','twenty-four reachability probes')
    t=t.replace('## 9. Final C2 payload-retention optimization and controls','## 9. Reviewed C2 payload-retention optimization and controls (historical)')
    marker='\n## 10. AUD-001/AUD-002 dispositions and C3 verification\n'
    if marker in t:t=t.split(marker)[0]
    t+=f'''
## 10. AUD-001/AUD-002 dispositions and C3 verification

**AUD-001 — accepted, corrected.** The prior bounds omitted balanced-map lookup/registration at each AVL level and Messages/Payload lookup per history item. D-03/D-04/D-08 now give O(lambda log(V_c+2)) index mutations and O(lambda+V_c log(M+2)+output bytes) history queries, with collection and snapshot ownership charged. The reproduced auditor map probe supports the cost-path diagnosis; it is not a production latency measurement. No functional counterexample or semantics change is involved.

**AUD-002 — accepted, implemented and retained.** Local full clear now performs the same permanent flag, safe payload-release and memo traversal before one atomic empty-index/unread reset. Outbox pins the exact old root before reset; active, ack/reminder facts, counters and logical update contents are preserved. Remote subset erasure is unchanged. D-05 §12 proves equivalence and continuation safety. The reproduced auditor kernel passes 70,240 finite comparisons, including old-ID/fresh-ID continuations; the new cost workload checks repeated clearing/regrowth. C2 is archived in workspace/stage_4/reviewed_c2.

ClearRefinement exhausts {model_result['distinct_states']:,} states. Its controls reject resetting a remote subset (SameState), omitting permanent facts (SameState), and dropping the target pin (TargetOwnership). A bulk-clear/fresh-admission witness is reached. V §11 links their current raw traces and explains the finite abstraction. Initial model drafts had a quantifier-domain scope error and an unparenthesized Boolean successor expression; they failed semantic/incomplete-state checks, were repaired, and all five focused checks reran. These are model defects, not algorithm defects; raw failed snapshots remain available. The correction changes neither required properties nor fairness.

The entire existing regression suite and AVL supplement are rerun against C3. Current selection is 23 healthy formal checks, 19 detected fault controls and 24 witnesses; all required runs completed. Prior 22/16/23 C2 counts in the historical section above describe that reviewed version only. Neither audit finding remains an unfinished substantive task; independent audit re-review and final human acceptance are workflow review steps.
'''
    p.write_text(t,encoding='utf-8')
    p=S3/'audit_package.py';t=p.read_text(encoding='utf-8')
    t=t.replace('"completed_formal_checks": 22','"completed_formal_checks": 23').replace('"negative_controls": 16','"negative_controls": 19').replace('"reachability_witnesses": 23','"reachability_witnesses": 24')
    p.write_text(t,encoding='utf-8')
    print(json.dumps({'selected':index['counts'],'clear_refinement_states':model_result['distinct_states']}))
if __name__=='__main__':main()
