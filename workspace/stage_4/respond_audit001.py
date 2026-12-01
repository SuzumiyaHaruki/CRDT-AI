"""One-time C2 archive and C3 specification repair for AUD-001/AUD-002."""
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
S2 = HERE.parent / 'stage_2'
S3 = HERE.parent / 'stage_3'

def replace(path, old, new):
    text = path.read_text(encoding='utf-8')
    assert old in text, (path.name, old[:100])
    path.write_text(text.replace(old, new), encoding='utf-8')

def main():
    archive = HERE / 'reviewed_c2'
    assert not archive.exists(), 'Do not apply this migration twice.'
    archive.mkdir()
    groups = {S2: ['candidate_designs.md', 'algorithm_specification.md', 'pseudocode.md'],
              S3: ['correctness_proof.md', 'counterexample_analysis.md', 'verification_report.md',
                   'current_selection.json', 'evidence_index.json', 'run_results.md'],
              HERE: ['complexity_analysis.md', 'limitations.md', 'traceability_matrix.md',
                     'final_audit.json', 'cost_experiments.py', 'query_experiments.py',
                     'experiment_results.md', 'select_final_evidence.py', 'audit_final_package.py']}
    for parent, names in groups.items():
        for name in names:
            shutil.copyfile(parent / name, archive / name)

    p = S2 / 'pseudocode.md'
    replace(p, 'MarkDeleted(m, c):', 'MarkDeleted(m, c, maintainIndexes=true):')
    replace(p, '''        if incoming(m) and not Messages[m].ack: Unread[c] -= 1
        Messages[m].deleted = true
        VisibleIDs[c] = Erase(VisibleIDs[c], m)
        if incoming(m): IncomingIDs[c] = Erase(IncomingIDs[c], m)
        HistoryIndex[c].remove(m)''', '''        if maintainIndexes:
            if incoming(m) and not Messages[m].ack: Unread[c] -= 1
            VisibleIDs[c] = Erase(VisibleIDs[c], m)
            if incoming(m): IncomingIDs[c] = Erase(IncomingIDs[c], m)
            HistoryIndex[c].remove(m)
        Messages[m].deleted = true''')
    replace(p, 'ApplyTarget(class, root, c):\n', 'ApplyTarget(class, root, c, maintainIndexes=true):\n    assert maintainIndexes or class == DELETE\n')
    replace(p, 'ApplyTarget(class, x.left, c)', 'ApplyTarget(class, x.left, c, maintainIndexes)')
    replace(p, 'ApplyTarget(class, x.right, c)', 'ApplyTarget(class, x.right, c, maintainIndexes)')
    replace(p, 'if class == DELETE: MarkDeleted(x.m, c)', 'if class == DELETE: MarkDeleted(x.m, c, maintainIndexes)')
    replace(p, 'Reminder(c): return LiveSettingOrigins[c] > 0', '''ApplyLocalFullClear(root, c):            # only for the originating ClearHistory
    assert root == VisibleIDs[c]         # identity of the entire immediate pre-state root
    # Outbox already pins root. Do not expose intermediate fact/index inconsistency.
    ApplyTarget(DELETE, root, c, maintainIndexes=false)
    VisibleIDs[c] = EMPTY
    IncomingIDs[c] = EMPTY
    HistoryIndex[c] = EmptyOrderedIndex()
    Unread[c] = 0
    # Preserve active, reminders, all ack flags, all counters, and original target pins.

Reminder(c): return LiveSettingOrigins[c] > 0''')
    replace(p, 'Emit(kind, c, argument):', 'Emit(kind, c, argument, localFullClear=false):')
    replace(p, 'IncorporateKnown(e)                  # includes any automatic acknowledgement', 'IncorporateKnown(e, localFullClear)  # transient hint, never serialized')
    replace(p, 'IncorporateKnown(e):                     # called only inside ATOMIC', 'IncorporateKnown(e, localFullClear=false): # called only inside ATOMIC')
    replace(p, '    newVisible = none\n', '''    if localFullClear:
        assert o == r and e.kind == DELETE_ALL and e.argument.root == VisibleIDs[e.c]
    newVisible = none
''')
    replace(p, '''    if e.kind in {DELETE_ONE, DELETE_ALL}:
        ApplyTarget(DELETE,e.argument.root,e.c)''', '''    if e.kind in {DELETE_ONE, DELETE_ALL}:
        if localFullClear: ApplyLocalFullClear(e.argument.root,e.c)
        else: ApplyTarget(DELETE,e.argument.root,e.c)''')
    replace(p, '        Emit(DELETE_ALL,c,root=root)', '        Emit(DELETE_ALL,c,root=root,localFullClear=true)')
    replace(p, 'Its `insert/remove/iterate` operations have ordinary exact ordered-set semantics.', '''Its `insert/remove/iterate` operations have ordinary exact ordered-set semantics. `EmptyOrderedIndex()` creates an empty root without deleting entries one at a time. Replacing a root releases the current owner's reference; an older query snapshot retains its own root/record pins until completion. Unpinned history nodes can be reclaimed in O(number of released nodes) local work, separately from target-store tracing. Tree identity counters are never reset.

Each AVL level performs a constant number of balanced-map lookups/registrations for Objects, ClosedTree, extrema and related metadata. Thus Insert/Erase costs O(lambda * log(V_c+2)), not an additive pair of logarithms; allocation remains O(log(V_c+2)) nodes. History traversal is O(V_c), but the query below resolves Messages and Payload by ID for every returned record, adding O(V_c * log(M+2)) comparisons (or the coarser O(V_c * lambda)). No unspecified constant-time record/node handle is assumed.''')
    replace(p, 'Covered defaults to false.', '''The maintainIndexes=false specialization is called only by ApplyLocalFullClear in one atomic originating ClearHistory. Ordinary deletes, all remote incorporation (including remote DELETE_ALL), and replay use the default path; the transient hint is not part of a logical update. The no-index traversal performs the same permanent flag, safe payload-release and Covered writes, then replaces the complete derived indexes once. No observer or automatic acknowledgement runs between traversal and reset. Nonempty Covered DELETE subtrees cannot contain currently visible IDs; the common memo rules are sound for both paths.

Covered defaults to false.''')

    p = S2 / 'algorithm_specification.md'
    replace(p, 'delete exactly that fixed target atomically. Empty target is valid. active is unchanged.', 'delete exactly that fixed target atomically using the local full-clear specialization below. Empty target is valid. active is unchanged.')
    replace(p, 'Target application recursively visits an immutable AVL subtree.', '''For the originating ClearHistory only, Outbox first pins its captured entire VisibleIDs root. Traverse that same target with the common deletion-flag, safe payload-release and Covered-memo code, omitting per-ID index/unread maintenance. In the same transaction set VisibleIDs and IncomingIDs to EMPTY, replace HistoryIndex with an empty ordered index, and set Unread to zero. Preserve active, acknowledgement and reminder facts, original target/dot/context, and every identity counter. The temporary mismatch between facts and derived indexes is not observable. This reduces allocation without deferring any deletion effect. A transient local-only parameter asserts origin=self, kind=DELETE_ALL and root identity equal to the immediate pre-state VisibleIDs root. It is never serialized or enabled by a remote update. DeleteMessage and remote subsets still use the ordinary per-ID path.

HistoryIndex root replacement releases only the current owner. A pinned prior query snapshot and its complete output records remain available; unpinned history nodes can be freed in linear work. Source Outbox, KeepRoot and later CertOut still retain the original target graph. No intermediate erasure nodes are needed or allocated by a local full clear. Target-store garbage collection remains the separate tracing rule in Section 9.3.

Target application recursively visits an immutable AVL subtree.''')
    replace(p, 'Tree key updates cost O(log(V_c + 2)).', 'Tree updates visit O(log(V_c + 2)) AVL levels; each level performs O(lambda) exact map lookup/registration work, giving O(lambda * log(V_c + 2)) comparisons.')
    replace(p, 'O(record bytes + N + lambda + log(V_c + 2))', 'O(record bytes + N + lambda * log(V_c + 2))')
    replace(p, 'O(N + lambda + log(V_c + 2))', 'O(N + lambda * log(V_c + 2))')
    replace(p, 'Root capture O(1); O(N + d(lambda + log(V_c + 2))) worst case for new deletion facts. Empty/covered targets are cheaper.', 'Root capture O(1); O(N + (1+d)lambda) for the originating full-clear traversal and bulk index reset, plus any released history/output storage. No new target nodes. Remote clearing remains O(N + (1+d)lambda * log(V_c + 2)) worst case for per-ID erasure; d is the fixed target size and V_c the receiving pre-state history size.')
    replace(p, 'O(N) readiness/context work plus the corresponding effect cost;', 'O(N) readiness/context work plus the corresponding effect cost (remote DELETE_ALL uses individual erasure, not local reset);')
    replace(p, 'O(V_c + full output bytes + lambda) with ordered traversal and the exact reminder cache.', 'O(lambda + V_c * log(M+2) + full output bytes) with ordered traversal, per-ID Messages/Payload lookups and the exact reminder cache; O((1+V_c)lambda + output bytes) is a coarser bound.')
    replace(p, 'O(number of retained roots + stored reachable edges + stored node count) plus dictionary-management costs; finite local background work.', 'O((retained root count + stored node count)lambda) comparison work for marking/tracing and sweeping map entries (two child edges per node), plus any separately charged byte-storage destruction. Finite local background work; reset does not make eventual collection free.')
    replace(p, 'Persistent indexes allocate O(log(V_c + 2)) nodes per visible insertion/removal.', 'Persistent indexes allocate O(log(V_c + 2)) nodes per visible insertion or ordinary individual/remote removal. A local full clear allocates zero target nodes and releases its current index roots once; original target ownership remains.')
    replace(p, 'This is the final candidate after Stage 4 optimizations:', 'This is candidate C3 after audit AUD-001/AUD-002: corrected nested balanced-map/query bounds and an eager local full-clear index reset, in addition to the prior Stage 4 optimizations:')

    p = S2 / 'candidate_designs.md'
    replace(p, 'No material semantic question or human decision is pending.', 'Audit revision C3 also resets the complete local clear indexes eagerly after the common fact/cleanup traversal, and corrects nested balanced-map/query bounds. No material semantic question or human decision is pending.')
    replace(p, 'message-map operations cost O(log(M + 2)) comparisons and tree updates O(log(V_c + 2)).', 'message-map operations cost O(log(M + 2)) comparisons; tree updates visit O(log(V_c + 2)) levels, each performing object/closure/extrema map work, hence O(lambda * log(V_c + 2)) comparisons.')
    replace(p, 'Ordered query traversal costs O(V_c) plus output bytes,', 'Ordered query traversal costs O(V_c), plus O(V_c log(M+2)) for record/header map lookups and output bytes,')
    replace(p, 'O(M + KN) merge inspection per receiving snapshot', 'O(M + KN) component inspection per receiving snapshot, plus any chosen map/index update costs')
    replace(p, 'Eager per-message state updates can still cost O(d log M) for a large new deletion; sharing does not make that work constant time.', 'The originating full clear uses O((1+d)lambda) eager fact/cleanup traversal and one index reset; remote subset deletion can still cost O((1+d)lambda * log(V_c+2)) for target lookup and index erasure. Neither is constant time.')
    replace(p, 'O(M + KN) merge work and full-state metadata/payload snapshot', 'O(M + KN) component inspection plus map/index updates and full-state snapshot')
    replace(p, 'O(d ell + Nw) target bytes, eager O(d log M) state work', 'O(d ell + Nw) target bytes; bulk local reset is also feasible for B; remote index work depends on its representation')
    replace(p, 'O(z_new ell + Nw), z_new at most O(d), eager O(d log M) worst case; later payload certificate adds target/control work', 'O(z_new ell + Nw), z_new at most O(d); local O(N+(1+d)lambda), remote O(N+(1+d)lambda log(V_c+2)); later certificate adds target/control work')
    replace(p, 'Retain until a deletion is applied everywhere; B_dead can dominate during a long partition', 'Retain until all-member admission evidence plus local deletion, or a stable deletion certificate; B_dead can dominate if an offline member never admitted the ID')
    replace(p, 'Final materialized conversation queries cost O(V_c + lambda + output bytes);', 'Final materialized conversation queries cost O(lambda + V_c log(M+2) + output bytes);')
    replace(p, 'A new clear generally visits d messages and changes their visibility indexes, giving O(N + d(lambda + log(V_c + 2))) work.', 'A local full clear visits d message facts and resets its complete derived indexes, giving O(N+(1+d)lambda) work and zero target-node allocations. A remote fixed-target clear still individually erases only its targets, costing O(N+(1+d)lambda log(V_c+2)) worst case.')
    with p.open('a', encoding='utf-8') as out:
        out.write('''\n## 8. Independent audit revision C3\n\nAUD-001 is accepted: the balanced-map representation entails a map cost at every target-tree level and per queried record. Bounds above and D-04 are corrected; Python hash-table byte experiments were never measurements of these comparison bounds. A direct-pointer ordered record index or stable local node handles could reduce lookups, but require specified registration, snapshot ownership and collection rules. C3 retains exact deterministic maps, makes no constant-time-handle assumption, and records this workload cost in D-08.\n\nAUD-002 is accepted and implemented: local ClearHistory now performs the same eager permanent fact, payload-release and memo traversal, then atomically replaces all three indexes with empty roots and sets unread to zero. It retains the original immutable target for replication. This is preferable to rebuilding intermediate unobservable versions that finish empty; it creates no target nodes and introduces no lazy effects or query burden. The additional local dispatch is guarded and is never used for remote subsets. The audit's probes are incorporated into the verification package, alongside a focused refinement model, full semantic regressions and updated cost experiments.\n''')
    print('Archived reviewed C2 and implemented C3 Stage 2 changes.')

if __name__ == '__main__': main()
