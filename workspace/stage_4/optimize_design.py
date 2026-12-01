"""Apply the reviewed Stage 4 representation optimizations once, with exact edits."""
from pathlib import Path
HERE=Path(__file__).resolve().parent
S2=HERE.parent/'stage_2'
S3=HERE.parent/'stage_3'

def replace(text, old, new):
    assert old in text, old[:160]
    return text.replace(old,new)

def main():
    p=S2/'pseudocode.md'; t=p.read_text(encoding='utf-8')
    t=replace(t, 'Reminder(c):\n    for i in replicas:\n        if SetMax[c][i] > CancelMax[c][i]: return true\n    return false', '''Reminder(c): return LiveSettingOrigins[c] > 0

UpdateReminderComponent(c, i, newSet, newCancel):  # only inside ATOMIC
    assert newSet >= SetMax[c][i] and newCancel >= CancelMax[c][i]
    before = 1 if SetMax[c][i] > CancelMax[c][i] else 0
    after = 1 if newSet > newCancel else 0
    SetMax[c][i] = newSet
    CancelMax[c][i] = newCancel
    LiveSettingOrigins[c] += after - before''')
    t=replace(t,'SetMax[e.c][o] = max(SetMax[e.c][o],n)',
              'UpdateReminderComponent(e.c,o,max(SetMax[e.c][o],n),CancelMax[e.c][o])')
    t=replace(t,'CancelMax[e.c] = maxVector(CancelMax[e.c],e.ctx)',
              'for i in replicas:\n            UpdateReminderComponent(e.c,i,SetMax[e.c][i],max(CancelMax[e.c][i],e.ctx[i]))')
    t=replace(t,'if e.kind in {DELETE_ONE, DELETE_ALL}:\n                certSeq += 1',
              'if e.kind in {DELETE_ONE, DELETE_ALL} and e.argument.root != EMPTY:\n                certSeq += 1')
    t=replace(t,'    KeepRoot[o,q.conversation,GC] = q.root\n',
              '    # No long-lived GC KeepRoot: CertOut/transaction/pending pins suffice.\n')
    t=replace(t,"An empty clear generates an empty certificate, which advances only certificate protocol state.",
              "An empty clear still has its ordinary logical update, causal context, replication and receipt. Its retirement creates no certificate and does not increment certSeq. Certificate numbers count only emitted nonempty certificates, not deletion dots. Completed GC targets have no KeepRoot entry; pending/transaction pins remain until processing finishes, and a source CertOut pin remains until every peer confirms. Covered memos are retained only while another live root reaches their node. A later distinct certificate may refetch/reprocess a collected target, safely and with the extra cost charged.")
    t=replace(t,'- Cached visibility/order/count queries match the Stage 1 oracle',
              '- LiveSettingOrigins[c] equals the number of origins i with SetMax[c][i] > CancelMax[c][i]; it starts at zero and changes with its vectors in the same transaction.\n- Empty deletion targets create no certificate; emitted certificate numbers remain consecutive; completed GC targets require no permanent pin.\n- Cached visibility/order/count queries match the Stage 1 oracle')
    t=replace(t,'These checks are proof/model targets, not a claim that a model checker has run. The three Stage 2 artifacts specify the same selected design. Subsequent executable verification and optimization must revise these files if any rule changes, and must keep evidence tied to the saved revision.',
              'Stage 3 supplies executed verification; Stage 4 adds and reruns checks for the final reminder cache and certificate-retention optimizations. See the final traceability matrix and evidence index for current results. The specification and this pseudocode define the same final candidate; future edits require affected evidence to be renewed.')
    p.write_text(t,encoding='utf-8')

    p=S2/'algorithm_specification.md';t=p.read_text(encoding='utf-8')
    t=replace(t,'| `active` | Device-local', '| `LiveSettingOrigins[c]` | Number of origins i with SetMax[c][i] > CancelMax[c][i]; initially zero. Derived local cache, not independently replicated. |\n| `active` | Device-local')
    t=replace(t,'ACK_OPEN, ACK_AUTO, DELETE_ALL, DELETE_ONE, and GC from that origin', 'ACK_OPEN, ACK_AUTO, DELETE_ALL, and DELETE_ONE from that origin')
    t=replace(t,'The cached roots, ordered index, and count must equal these equations after every transaction.',
              'The cached roots, ordered index, unread count, and LiveSettingOrigins must equal these equations after every transaction. Reminder queries use LiveSettingOrigins[c] > 0 in O(1) array access. For each modified reminder-vector component, subtract its old survival indicator and add its new indicator in the same transaction. A set changes one origin component; a clear changes all N cancellation components. The authoritative vectors remain retained; the cache is not a CRDT merge field.')
    t=replace(t,'Before removing a DELETE_ONE or DELETE_ALL header, create a certificate',
              'Before removing a DELETE_ONE or DELETE_ALL header with a nonempty target, create a certificate')
    t=replace(t,'No certificate is created for an unconfirmed deletion.',
              'No certificate is created for an unconfirmed deletion. An empty deletion target has no payload to reclaim: retire its confirmed business header without emitting a certificate or advancing certSeq. Its original logical update still propagates normally. Certificate numbers enumerate emitted certificates and need not equal delete-dot sequence numbers.')
    t=replace(t,'Certificate processing is idempotent and may use Covered[GC,node]; latest GC roots are retained like the other target classes.',
              'Certificate processing is idempotent and may use Covered[GC,node]. No latest GC root is retained solely for caching: pending/transaction pins protect the receiver until completion, and CertOut protects the source until all fixed peers confirm. On completion only these live obligations and any overlapping business/index roots retain the nodes. A later distinct certificate may need to refetch and revisit collected nodes; this is an explicit memory/traffic trade-off. Replay of the same certificate is still recognized by CertV without fetching its target.')
    t=replace(t,'ACK_OPEN/ACK_AUTO/DELETE_ALL/DELETE_ONE/GC)', 'ACK_OPEN/ACK_AUTO/DELETE_ALL/DELETE_ONE)')
    t=replace(t,'| QueryConversation | O(V_c + full output bytes + N + lambda) with ordered traversal and a reminder-vector scan. |',
              '| QueryConversation | O(V_c + full output bytes + lambda) with ordered traversal and the exact reminder cache. |')
    t=replace(t,'| QueryConversationList | O(KN) with these arrays, plus O(K) output. A cached reminder Boolean could reduce this later; it is not assumed in this bound. |',
              '| QueryConversationList | O(K) array accesses and output summaries using LiveSettingOrigins. The count needs O(log(N+1)) bits per conversation. |')
    t=replace(t,'reminder arrays O(KNw);', 'reminder arrays O(KNw) plus O(K log(N+1)) cache bits;')
    t=replace(t,'These are design arguments and preliminary complexity bounds. Stage 3 still owes executable verification and independent refinement/protocol checks, especially tree/memo correctness, certificate races, causal buffering with active acknowledgement, and fixed-packet progress. Stage 4 owes measured optimization evaluation and current-final-design evidence. There is no known unresolved semantic conflict or missing algorithm rule in this Stage 2 submission.',
              'This is the final candidate after Stage 4 optimizations: exact cached reminder cardinalities, omission of empty deletion certificates, and no long-lived completed-GC root cache. Business updates, causal contexts, source windows and atomicity are unchanged. Stage 3 artifacts and the Stage 4 complexity/traceability reports record current proofs, bounded checks, measurements, trade-offs and evidence limits. No unresolved semantic decision is known.')
    p.write_text(t,encoding='utf-8')

    p=S2/'candidate_designs.md';t=p.read_text(encoding='utf-8')
    t=replace(t,'This is an analytical selection, not a measured performance result. Stage 3 must verify the specified construction, and Stage 4 must evaluate the comparisons quantitatively. No material semantic question or human decision is pending.',
              'The initial selection was analytical. Stage 3 supplied correctness evidence; Stage 4 now records measured cost experiments and final rechecks in D-08/D-10. The final C variant caches exact reminder survival counts, omits empty deletion certificates and does not keep completed GC roots solely for reuse. No material semantic question or human decision is pending.')
    t=replace(t,'with an additional O(N) reminder scan.', 'with O(1) reminder lookup using the final exact count cache (the Stage 3 baseline scanned O(N) components).')
    t=replace(t,'ACK_OPEN, ACK_AUTO, DELETE_ALL, DELETE_ONE, or GC)', 'ACK_OPEN, ACK_AUTO, DELETE_ALL, or DELETE_ONE)')
    t=replace(t,'Materialized conversation queries cost O(V_c + N + lambda + output bytes); the uncached reminder scans make the list cost O(KN), with O(K) output summaries.',
              'Final materialized conversation queries cost O(V_c + lambda + output bytes); cached reminder survival counts make the list O(K), with O(K) output summaries. The verified pre-optimization baseline cost O(KN). Reminder-vector mutation and N-component context costs remain O(N).')
    t += '\n## 9. Final optimization decision\n\nThe Stage 4 [complexity analysis](../stage_4/complexity_analysis.md) evaluates the retained and rejected changes against all six workloads, including cases where A or B wins. The two selected optimization groups are derived reminder-query caching and certificate/GC-cache overhead reduction. A semantic checkpoint, earlier deletion-aware payload transfer, sparse contexts, different target encodings and wider windows remain evaluated alternatives rather than silently enabled features. The final evidence and limitations are in D-09/D-10.\n'
    p.write_text(t,encoding='utf-8')

    p=S3/'ChatHistory.tla';t=p.read_text(encoding='utf-8')
    t=replace(t,'Rem(s,c) == \\E i \\in R : s.sm[c][i] > s.cm[c][i]', 'Rem(s,c) == s.live[c] > 0')
    t=replace(t,'   cm |-> ZeroCC,', '   cm |-> ZeroCC, live |-> [c \\in C |-> IF SeedReminder /\\ c=1 THEN 1 ELSE 0],')
    old='''  IN [s EXCEPT !.v[e.o]=e.n, !.a=a2, !.d=d2, !.h=h2, !.p=p2,
       !.sm = IF e.kind="Set" THEN
         [s.sm EXCEPT ![e.c][e.o]=IF @>e.n THEN @ ELSE e.n] ELSE s.sm,
       !.cm = IF e.kind="Unset" THEN [s.cm EXCEPT ![e.c]=VMax(@,cancel)] ELSE s.cm,
       !.unread[e.c]=@+deltaAdd-deltaSub]'''
    new='''      sm2 == IF e.kind="Set" THEN
         [s.sm EXCEPT ![e.c][e.o]=IF @>e.n THEN @ ELSE e.n] ELSE s.sm
      cm2 == IF e.kind="Unset" THEN [s.cm EXCEPT ![e.c]=VMax(@,cancel)] ELSE s.cm
      before == Cardinality({i \\in R : s.sm[e.c][i]>s.cm[e.c][i]})
      after == Cardinality({i \\in R : sm2[e.c][i]>cm2[e.c][i]})
      deltaLive == IF Fault="badReminderCache" /\\ e.kind="Unset" THEN 0 ELSE after-before
  IN [s EXCEPT !.v[e.o]=e.n, !.a=a2, !.d=d2, !.h=h2, !.p=p2,
       !.sm=sm2, !.cm=cm2, !.live[e.c]=@+deltaLive,
       !.unread[e.c]=@+deltaAdd-deltaSub]'''
    t=replace(t,old,new)
    t=replace(t,'       /\\ st[r].unread \\in [C -> 0..Cardinality(M)]',
              '       /\\ st[r].live \\in [C -> 0..Cardinality(R)]\n       /\\ st[r].unread \\in [C -> 0..Cardinality(M)]')
    t=replace(t,'ConversationIsolation == frameOK',
              'ConversationIsolation == frameOK\nReminderCacheExact == \\A r \\in R,c \\in C : st[r].live[c]=Cardinality({i \\in R : st[r].sm[c][i]>st[r].cm[c][i]})')
    p.write_text(t,encoding='utf-8')
    for p in S3.glob('*.cfg'):
        t=p.read_text(encoding='utf-8')
        if 'ConversationIsolation' in t:
            p.write_text(t.replace('ConversationIsolation','ConversationIsolation ReminderCacheExact'),encoding='utf-8')
    for name in ['prepare_configs.py','prepare_more.py']:
        p=S3/name;t=p.read_text(encoding='utf-8')
        if 'ConversationIsolation' in t:
            p.write_text(t.replace('ConversationIsolation','ConversationIsolation ReminderCacheExact'),encoding='utf-8')

    p=S3/'TargetGraph.tla';t=p.read_text(encoding='utf-8')
    t=replace(t,'CONSTANTS Fault, Witness', 'CONSTANTS Fault, Witness, KeepLatest')
    t=replace(t,'/\\ latest\'=pending /\\ pins\'=pins \\ {pending} /\\ pending\'=0',
              '/\\ latest\'=(IF KeepLatest THEN pending ELSE 0) /\\ pins\'=pins \\ {pending} /\\ pending\'=0')
    p.write_text(t,encoding='utf-8')
    for name in ['TargetGraph','target_no_pin','target_bad_memo','target_witness']:
        p=S3/(name+'.cfg');t=p.read_text(encoding='utf-8')
        t=t.replace('CONSTANTS ', 'CONSTANTS KeepLatest = TRUE\n ')
        p.write_text(t,encoding='utf-8')
    t=(S3/'TargetGraph.cfg').read_text(encoding='utf-8').replace('KeepLatest = TRUE','KeepLatest = FALSE')
    (S3/'target_ephemeral.cfg').write_text(t,encoding='utf-8')
    t=(S3/'core_reminder_reset.cfg').read_text(encoding='utf-8').replace('MaxUser = 3','MaxUser = 1').replace('Fault = "none"','Fault = "badReminderCache"')
    (S3/'negative_reminder_cache.cfg').write_text(t,encoding='utf-8')
    print('Applied final reminder cache and certificate/GC retention rules; prepared model refinements.')

if __name__=='__main__':main()
