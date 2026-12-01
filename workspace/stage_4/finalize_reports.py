"""Update Stage 3 narrative to the final selected evidence without relabeling raw runs."""
from pathlib import Path
import hashlib,json,re
HERE=Path(__file__).resolve().parent
S3=HERE.parent/'stage_3'
def replace(text,old,new):
    assert old in text,old[:120]
    return text.replace(old,new)
def main():
    p=S3/'verification_report.md';t=p.read_text(encoding='utf-8')
    t=replace(t,'20 completed exhaustive TLC checks, 13 detected deliberate faults, and 21 reached interaction witnesses',
                '22 completed exhaustive TLC checks, 15 detected deliberate faults, and 22 reached interaction witnesses')
    t=replace(t,"The Stage 2 algorithm and pseudocode were unchanged during this stage: the failures found were verification-model or tooling issues, and expected counterexamples in deliberately faulty variants. All were classified and the affected checks rerun successfully. No material business-semantic question or pending human decision was introduced. Final acceptance remains with the independent human reviewer; Stage 4 optimization and final evaluation have not yet been assigned.",
                'Stage 4 refined the Stage 2 representation with an exact reminder cardinality cache, omission of empty certificates, and removal of completed-GC root cache ownership. D-05 §10 proves these changes; the complete established suite was rerun and two focused positive checks plus new controls/witness added. The original Stage 3 baseline is preserved in workspace/stage_4/baseline and historical raw files. No business semantics or environmental assumption changed. D-08–D-10 now complete optimization, evaluation and final traceability; independent human acceptance remains pending.')
    t=replace(t,'componentwise `sm`/`cm` maxima','componentwise `sm`/`cm` maxima and exact `live` count cache')
    t=replace(t,'| `ConversationIsolation` |', '| `ReminderCacheExact` | The maintained live-origin count equals the number of surviving vector components; queries use this count, while ExactFacts compares with the historical setting/cancellation oracle. |\n| `ConversationIsolation` |')
    t=replace(t,'eleven main invariants','twelve main invariants')
    t=replace(t,'The remaining seven passing checks are:', 'The existing seven component/scenario checks are listed below. Section 9 adds the two final optimization checks.')
    t=replace(t,'The 21 witness configurations','The 22 witness configurations')
    t=replace(t,'and Covered-memo reuse.', 'Covered-memo reuse, and confirmed empty-deletion retirement without a certificate.')
    t=replace(t,'The 13 negative controls','The 15 negative controls')
    t=replace(t,'or install a premature memo.', 'install a premature memo, omit a reminder-cache decrement, or use deletion-dot numbers as certificate numbers after empty-certificate omission.')
    t=replace(t,'2.056 seconds','2.140 seconds')
    t=replace(t,'Ten historical/superseded runs are retained.', 'Sixty-six historical/superseded runs are retained, including the prior baseline, exploratory smoke checks and failed executions. They are not current passing evidence.')
    t=replace(t,'**Proven** conditional symbolic bounds; implementation timings **Unverified**.', '**Proven** conditional symbolic bounds; **Experimentally Observed** Python query/mutation kernels in D-08. Production timing remains Unverified.')
    t=replace(t,'measured performance comparison **Unverified** pending Stage 4.', '**Experimentally Observed** serialized-cost comparisons in D-08, with production throughput Unverified.')
    t=replace(t,'empirical optimization evaluation **Unverified** pending Stage 4.', '**Experimentally Observed** optimization evaluation in D-08, including alternative-favorable cases and explicit limits.')
    t=replace(t,'**Unverified** remaining Stage 4 optimization/evaluation, not waived because objectives have no numeric threshold.', '**Experimentally Observed** Stage 4 optimization/evaluation in D-08; objectives have no invented numeric acceptance threshold.')
    t=replace(t,'Current 20 checks, 13 mutants, 21 witnesses', 'Current 22 checks, 15 mutants, 22 witnesses')
    t=replace(t,'D-08–D-10: **Unverified**, awaiting Stage 4 assignment and completion.', 'D-08–D-10 are complete in Stage 4; D-10 is the final six-column requirement matrix.')
    t=replace(t,'This is the Stage 3 review package. Earlier artifacts remain available and no algorithm repair was necessary. Stage 4 requirements/evaluation and final review remain pending.', 'This Stage 3 verification package is updated for the final Stage 4 candidate. Earlier baseline artifacts remain preserved; all assigned stages are complete and independent human review remains pending.')
    t=replace(t,'ChatHistory_v2.states','ChatHistory_s4.states')
    t=replace(t,"& $launcher -PythonArgs @('run_suite.py','witness','review1')", "& $launcher -PythonArgs @('run_suite.py','witness','review1')\n& $launcher -PythonArgs @('run_suite.py','optimization','review1')")
    t=replace(t,'for the specifically selected existing run names;', 'for the existing run names explicitly selected in current_selection.json;')
    for path in [HERE.parent/'stage_2'/n for n in ['candidate_designs.md','algorithm_specification.md','pseudocode.md']]+[S3/'ChatHistory.tla']:
        label='Stage 2 '+path.name if path.parent.name=='stage_2' else path.name
        pattern=r'(\| '+re.escape(label)+r' \| `)[0-9a-f]+(` \|)'
        t,count=re.subn(pattern,lambda m:m[1]+hashlib.sha256(path.read_bytes()).hexdigest()+m[2],t)
        assert count==1,label
    t=replace(t,"- Stage 4's optimization experiments, quantitative evaluation, final design/evidence consistency review and D-08–D-10 remain **Unverified/pending the next input pack**. The package remains provisional for independent human acceptance.",
                '- Stage 4 optimization, quantitative evaluation and D-08–D-10 are complete. Production implementation conformance and unbounded machine-checked refinement are not claimed. Independent human acceptance remains pending.')
    t += '''
## 9. Final optimization checks and evidence selection

The final selected run names are in [current_selection.json](current_selection.json); [run_results.md](run_results.md) gives their actual counts/times and full raw links. Every original core, sequential, scenario, liveness, transfer, retention, target, fault and witness configuration was rerun with the saved final design. The twelve main invariants include ReminderCacheExact. ExactFacts independently checks the cached reminder result against original setting/clearing events.

| Added check | Model/bound and result | Evidence |
|---|---|---|
| Empty-certificate stream | Three replicas, two admitted messages in C1; five valid source deletion events: empty C2 clear, delete first C1 message, empty C2 clear, delete second C1 message, empty C1 clear. Causal prefix receipts, retirement, certificates, payload cleanup and abstract fair service explored. Type/ExactDeletion/VisiblePayload/ReceiptTruth/CertificateTruth/Consecutive/NoEmptyCertificate/ExactCertificates/RetainedObligations and Progress passed in 1,496 states. | [EmptyCertificates.tla](EmptyCertificates.tla), [EmptyCertificates.cfg](EmptyCertificates.cfg), [output](raw/EmptyCertificates_s4b.out) |
| Ephemeral completed target | TargetGraph's same four-node/two-request graph, KeepLatest=FALSE; pending pins remain. All safety assertions and EventualProcessing passed in 122 states. | [target_ephemeral.cfg](target_ephemeral.cfg), [output](raw/target_ephemeral_final.out) |
| Missing reminder cache decrement | Valid clear after the seeded setting; ExactFacts violated in 2 states, as intended. | [trace](raw/negative_reminder_cache_final.trace.txt) |
| Certificate numbering gap | Using delete-dot numbers after an omitted empty certificate violates Consecutive in 229 explored states. | [trace](raw/negative_certificate_gap_s4.trace.txt) |
| Empty omission reachability | First empty deletion retires after all-member receipts while certificate sequence remains zero; expected NoWitness violation reached in 57 states. | [trace](raw/witness_empty_certificate_s4.trace.txt) |

EmptyCertificates starts from a valid reachable source prefix, not A-11; the normal unseeded core checks retain A-11 coverage. Its abstract delivery/receipts are discharged by the unchanged fixed-packet Transfer argument. It changes no logical deletion targets. TargetGraph keeps the original KeepLatest=TRUE configuration for business target caching and adds FALSE for completed GC caching. The new representation choices are proved in D-05 §10. No new reliability/fairness assumption was added.

The first EmptyCertificates_s4 attempt failed semantic parsing because an unspaced `=<<>>` assignment was tokenized as an operator expression. Its raw input/output are preserved. Spacing was repaired; EmptyCertificates_s4b completed. This was a model-authoring defect, not an algorithm counterexample. The final full suite and the AVL supplement have completed; no counterexample remains against the selected candidate.

Stage 4 [D-08](../stage_4/complexity_analysis.md), [D-09](../stage_4/limitations.md) and [D-10](../stage_4/traceability_matrix.md) complete cost/optimization evidence, limitations and final traceability. The final package audit checks all ten deliverables, document links, requirement rows and exact evidence/experiment identities. The historical Stage 3 baseline results are preserved, not relabeled as final-model results.
'''
    p.write_text(t,encoding='utf-8')

    p=S3/'counterexample_analysis.md';t=p.read_text(encoding='utf-8')
    t=replace(t,'Twenty current exhaustive TLA+ runs', 'Twenty-two current exhaustive TLA+ runs')
    t=replace(t,'Thirteen deliberately faulty TLA+ variants', 'Fifteen deliberately faulty TLA+ variants')
    t=replace(t,'twenty-one reachability probes', 'twenty-two reachability probes')
    t=replace(t,'There was no semantic change, new environmental assumption, or algorithm repair requiring modification of Stage 1 or Stage 2. Repairs during this stage affected the verification models, fairness encoding, launch mechanism, and output classifier.',
                'The initial Stage 3 repairs affected verification models, fairness encoding, the launch mechanism and output classifier. Stage 4 subsequently optimized the Stage 2 reminder cache and certificate/GC-root handling without changing business semantics or environmental assumptions. Sections 2–6 below preserve the baseline fault/repair histories; current reruns are selected explicitly in current_selection.json and run_results.md.')
    t=replace(t,'Stage 4 still owes its supplied optimization/evaluation work and final evidence review.', 'Stage 4 has completed optimization/evaluation and final evidence review; independent human acceptance remains pending.')
    t += '''
## 8. Final optimization controls and repair record

The final suite passes 22 exhaustive checks and reaches 22 requested witnesses. All original controls were rerun against the final model/design; two new controls increase the total to 15. A valid reminder clear with its cache decrement omitted is caught by the independent ExactFacts oracle in [negative_reminder_cache_final](raw/negative_reminder_cache_final.trace.txt). A certificate numbered using its deletion dot after an omitted empty deletion certificate is caught by Consecutive in [negative_certificate_gap_s4](raw/negative_certificate_gap_s4.trace.txt). Neither fault is enabled in the selected design.

[witness_empty_certificate_s4](raw/witness_empty_certificate_s4.trace.txt) shows that skipping an empty certificate is exercised, while [EmptyCertificates_s4b](raw/EmptyCertificates_s4b.out) exhaustively checks its complete 1,496-state component graph and progress property. [target_ephemeral_final](raw/target_ephemeral_final.out) exhausts 122 states with completed-target caching disabled but pending pins retained; this checks the GC-root optimization's lifetime distinction. D-05 §10 supplies the general refinement arguments.

The first [EmptyCertificates_s4](raw/EmptyCertificates_s4.out) attempt failed model semantic parsing: `certLog=<<>>` required spacing to avoid tokenization as an operator expression. After the textual repair, the positive model, its numbering fault control and empty-retirement witness all completed. This is a preserved model-authoring failure, not a selected-algorithm defect or an unresolved tool blocker.

The final query/cache and certificate changes were retained after cost experiments and full correctness regressions. D-08 records the benefits, extra mutation work, possible distinct-certificate refetch cost, and cases where alternative algorithms remain cheaper. No mandatory property, system assumption, or bound interpretation was weakened to obtain a passing result. Sixty-six historical/superseded runs remain separately indexed; none counts as current evidence merely because it once passed.
'''
    p.write_text(t,encoding='utf-8')
    print('Updated D-06/D-07 narratives to current final evidence and hashes.')
if __name__=='__main__':main()
