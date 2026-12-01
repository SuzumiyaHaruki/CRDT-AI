"""Update analytical narratives for the final all-admitted payload optimization."""
from pathlib import Path
HERE=Path(__file__).resolve().parent
def rep(t,a,b):
    assert a in t,a[:120]
    return t.replace(a,b)
def main():
    p=HERE/'complexity_analysis.md';t=p.read_text(encoding='utf-8')
    t=t.replace('C1','C2').replace('costs_v1','costs_v2').replace('queries_v1','queries_v2')
    t=rep(t,'two retained optimization groups: an exact reminder-survival count cache, and reduced certificate/GC-cache overhead.',
              'three retained optimization groups: an exact reminder-survival count cache, reduced certificate/GC-cache overhead, and earlier locally deleted-payload release after all-member admission evidence.')
    t=rep(t,'B_dead until a deletion is applied everywhere and its certificate is processed;',
              'B_dead while local deletion lacks allAccepted or globally stable deletion evidence;')
    t=rep(t,'Accepted non-content headers and permanent acknowledgement/deletion/storage-safety flags cost O(M ell).',
              'Accepted non-content headers and permanent acknowledgement/deletion/storage-safety flags cost O(M ell). The local allAccepted proof adds one bit per ID; it reuses existing receipts and adds no packet.')
    t=rep(t,'| C2: final candidate | C0\'s business update/transport rules, exact reminder count cache, nonempty certificates only, no completed-GC cache root.',
              '| C1: intermediate candidate | Reminder cache, nonempty certificates and no completed-GC root. Preserved under intermediate_c1 with its earlier evidence; payloads still used the original deletion-certificate rule. |\n| C2: final candidate | C0\'s business update/transport rules, exact reminder count cache, nonempty certificates only, no completed-GC cache root, and safe earlier release of a locally deleted record after all-member admission is confirmed.')
    t=rep(t,'executes 11 finite workload instances','executes 12 finite workload instances')
    t=rep(t,'The run completed in 116.305 seconds.', 'The final cost run completed in 166.657 seconds. The original C0/intermediate C1 comparison is retained as historical costs_v1 data; final measurements are not relabeled from that run.')
    t=rep(t,'The query timings embedded in this first cost run', 'The query timings embedded in the cost runs')
    t=rep(t,'were collected while TLC was also running', 'were collected while TLC was also running')
    t=rep(t,'A stable deletion certificate permits an old concurrent duplicate admission to omit payload because every destination already has permanent deletion.',
              'A stable deletion certificate permits an old concurrent duplicate admission to omit payload because every destination already has permanent deletion. Earlier source-local release is also safe when existing receipts prove every destination already accepted the ID: each destination then has its full record or permanent deletion.')
    needle='In the mixed disconnection case, C2 retains 113,996 encoded source-header bytes'
    t=rep(t,needle,'''The added delete_offline workload first admits 2048 records with 16,384-byte content everywhere, disconnects one peer, clears locally, and accepts a duplicate of one deleted ID. Before reconnection, C0 and intermediate C1 retain **33,591,169 encoded deleted-record bytes** at the source; final C2 retains **zero**, with the same 122 pending header bytes and 70,368 pinned source target-node bytes. Wire traffic is identical between C1/C2: the optimization uses existing applied-prefix receipts and does not add a certificate or message. The offline replica's still-visible records remain complete; only the source's locally deleted copy is released. These are encoded ownership costs, not Python RSS: the simulator retains oracle data for validation.

'''+needle)
    needle='The established core, scenarios, sequential, liveness, retention, transfer, target graph, fault and witness suites are rerun.'
    t=rep(t,needle,'''| O3: allAccepted evidence and earlier local deleted-payload release | FR-08/09; SR-06; CR-02/04/05/08/12; ER-03/05 | Retain: one local Boolean per ID, no additional traffic or wait; remove 33,591,169 source deleted-record bytes in the executed partition case. A source without global admission evidence remains conservative. | D-05 §11; broadened core safe-reclaim abstraction; Retention.AcceptedEvidenceTruth/PayloadResponsibility plus positive progress, premature-release control and before-global-deletion witness. |

'''+needle)
    t=rep(t,"The main model's only semantic-representation change is the exact cache; canonical target sets and other operations remain the same abstraction.",
              "The main model queries the exact cache and allows safe reclamation after local deletion plus global prior acceptance; canonical targets and business effects remain unchanged. Retention checks the actual local receipts establishing allAccepted rather than granting the implementation remote-state access.")
    t=rep(t,'The original target', 'The original target') if 'The original target' in t else t
    old='''| W3: deleted payload retained while any member has not applied deletion | A atomically merges acceptance+deletion and can omit deleted payload immediately. A deletion-aware bundled-admission variant could do likewise, but must change readiness/atomic transfer to include the deletion before accepting an absent visible record. Simple local payload deletion fails the retention controls. | Keep all-member-safe deletion for single-update replay. The real costs are extra B_dead bytes and waiting for an arbitrarily late peer. The benefit is independently serviceable admitted records and fixed per-update commits; snapshots instead stage a potentially account-sized atomic merge. Prefer A if deleting very large histories during long partitions dominates. No proof-effort-only rejection is asserted. |'''
    new='''| W3: deleted payload while some member has never accepted it, or this replica lacks allAccepted evidence | Existing all-peer ADMIT receipts suffice for earlier release of a locally deleted source copy; O3 implements that improvement and removes 33,591,169 bytes in the measured case. For never-admitted destinations, A atomically merges acceptance+deletion and can omit bytes immediately. A deletion-aware bundle could also do so but changes readiness/atomic incorporation; plain premature removal fails PayloadResponsibility. | Keep payload only where no sufficient evidence exists. Local allAccepted knowledge is not broadcast, avoiding a new per-ID certificate protocol; other sources use their own admission receipts or eventual deletion certificates. For IDs never accepted at an offline peer, retain independently serviceable per-update replay rather than forcing an atomic acceptance/deletion bundle or full snapshot. The remaining cost is explicit B_dead; snapshots trade this against full-view staging/merge work. |'''
    t=rep(t,old,new)
    t=rep(t,'The initial `optimize_design.py` is a one-time exact-edit script',
              'The `optimize_design.py` and `optimize_payload.py` files are one-time exact-edit scripts')
    t=rep(t,'preserved for provenance; do not reapply it', 'preserved for provenance; do not reapply them')
    t=rep(t,'Section 16.3 is complete when the final evidence audit confirms', 'Section 16.3 completion is recorded by the final evidence audit confirming')
    p.write_text(t,encoding='utf-8')
    p=HERE/'limitations.md';t=p.read_text(encoding='utf-8')
    t=rep(t,'and removes completed-GC root cache ownership.',
              'removes completed-GC root cache ownership, and releases a locally deleted payload after existing receipts prove every fixed member accepted the ID.')
    t=rep(t,'Payload reclamation waits for all-member deletion evidence.',
              'A locally deleted source copy can be reclaimed after all-member admission evidence or a stable deletion certificate. If neither proof is available, payload retention continues; a never-admitted destination still needs a serviceable record for the single-update replay protocol.')
    t=rep(t,'These are measured/analyzed trade-offs, not hidden semantic exceptions.',
              'The allAccepted optimization adds one local proof bit per ID and reuses existing receipts; it never releases a visible local record or an initial record still needed by an unadmitted destination. These are measured/analyzed trade-offs, not hidden semantic exceptions.')
    p.write_text(t,encoding='utf-8')
    print('Updated D-08/D-09 for final C2 costs and earlier safe payload release.')
if __name__=='__main__':main()
