# Independent re-audit of candidate C3

Decision: **ready**. AUD-001 and AUD-002 are resolved. No material new finding
remains open. This completes automated review and submits C3 for the independent
human acceptance required by Section 18.

## Scope and evidence identity

The review applies the four input packs and original independent audit to the
current D-01 through D-10 artifacts and Stage 4 report. The four requirement packs
are byte-identical to the reviewed C2 versions. The archived Stage 2 C2 files match
the identities recorded in audit_001. The authorized Section 20 amendment permits
the separate audit session; no new business decision or assumption is required.

The complete Stage 2 specification/pseudocode diff is limited to corrected cost
accounting and the guarded local-clear specialization, including its ownership
contract. The core semantic, causal, transport, retirement and certificate rules
are unchanged. `candidate_diff.txt` preserves the reviewed differences, including
candidate selection, proofs and costs. Current assumptions, traceability and
completion claims were reconciled with the requirement packs and evidence.

Independent integrity checks verified 81 unique current files used by the 66
selected formal runs, their raw outcomes, and 409 archived input files. The
selected runs consist of 23 positive checks, 19 fault controls and 24 witnesses.
Current document and cost/query experiment hashes also match their recorded
identities. See `evidence_integrity.json` and `revision_integrity.json`.

## AUD-001 — resolved

The corrected accounting appears in D-03, D-04 and D-08 and their traceability.
`workspace/stage_2/algorithm_specification.md:217` explains that each of the
O(log(V_c+2)) AVL levels performs O(lambda) balanced-map work. Admission and
individual/remote deletion costs now reflect the product. Conversation-query
costs include O(V_c log(M+2)) Messages/Payload lookup work. Collection, registration,
extrema/closure bookkeeping and query ownership are accounted for rather than
silently assuming constant-time handles.

`workspace/stage_4/complexity_analysis.md`, Sections 7 and 9, evaluates direct
handles and expected-time hashing and states the reasons and workload trade-offs
for retaining deterministic maps. It no longer claims the rejected additive
bounds or a CPU advantage over a handle layout.

The original audit map probe was preserved unchanged and independently rerun from
this directory. Its 4,096-ID result remains 118 dictionary operations/1,930
comparisons for one further insertion into one target index and 12,288
operations/135,210 comparisons for the query. These restricted counts corroborate
the corrected analysis; they are not production timings. The probe's historical
`claimed_*` fields describe the rejected C2 claims, not the corrected C3 tables.

## AUD-002 — resolved

`workspace/stage_2/pseudocode.md:169` defines ApplyLocalFullClear, and `:209`
guards its transient dispatch by origin=self, DELETE_ALL and exact pre-state
visible-root identity. Only originating ClearHistory (`:305`) enables it. Remote
incorporation and individual deletes retain per-ID index updates. The dispatch
hint is not serialized.

The common traversal retains deletion flags, safe payload release and Covered
memos, then resets both target indexes, the display index and unread atomically.
Outbox pins the original target before traversal; KeepRoot and later certificate
ownership remain unchanged. Active, acknowledgement/reminder facts and identity
counters are preserved. Query snapshot ownership is explicit. Nonempty memoized
DELETE subtrees cannot contain visible pre-state IDs, so memo skipping cannot
omit a required deletion. No intermediate inconsistent indexes are observable.

D-05 Section 12 provides a valid general refinement/continuation argument.
Removing all of the origin's visible IDs yields empty derived indexes and zero
unread in both implementations, while all permanent and payload-ownership facts
agree. Newly allocated intermediate erasure nodes were never exposed or captured
by an intervening event; not allocating them changes neither a logical target nor
source responsibility. Later node numbers may differ while remaining unique.
The argument does not extend full reset to remote subsets.

The new ClearRefinement model compares separately represented indexes and unread
counts, recursive erasure and bulk reset from arbitrary well-formed finite states.
It checks remote subsets and old/new admission continuations, including active
automatic acknowledgement. Its abstractions and bounds are accurately disclosed;
the unchanged core, target/transport/retention models and AVL supplement cover the
remaining components.

## Independent executed checks

All copied-model runs completed. Passing configurations exhausted their queues.
Exact Java commands, copied model/config hashes and raw output are in
`tlc_results.json`, `models/` and `raw/`.

| Positive configuration | Distinct states |
|---|---:|
| ClearRefinement | 46,500 |
| Transfer | 858 |
| Retention | 7,337 |
| TargetGraph | 54 |
| target_ephemeral | 122 |
| EmptyCertificates | 1,496 |
| core_3rep | 57,697 |
| core_bulk | 99,436 |
| core_reminder_reset | 70,807 |

All six controls were detected: remote-subset reset, skipped deletion facts, lost
original target pin, premature admission-based payload release, missing cached
target pin, and omitted automatic acknowledgement. The clear-then-fresh-admission
witness was reached. Controls/witnesses intentionally stop at counterexamples and
are not counted as positive exhausted checks.

The unchanged clear probe passed all 70,240 state/continuation comparisons. At
4,096 mixed-direction messages it reproduced 53,058 newly allocated target nodes
for individual erasure versus zero for reset; at 16,384, 253,246 versus zero.

Two affected workloads were independently executed from unmodified copies of the
designer's current cost simulator and AVL implementation. All counters match the
saved C3 results, and C2/C3 semantic-history digests agree:

| Workload | C2 local-clear nodes | C3 local-clear nodes | Wire bytes, each |
|---|---:|---:|---:|
| 2,048 records, 500 clears | 23,965 | 0 | 3,595,558 |
| 256 initial records, 32 clear/regrow cycles | 3,392 | 0 | 1,226,258 |

The source simulator executes separate C2/C3 persistent indexes and charges their
actual node identities/encodings. Equal wire totals in these workloads are an
observation, not an assumption for every future workload. The original audit
probe uses a different direction/acknowledgement pattern; its allocation counts
are not directly interchangeable with these integrated workload counts.

## Reproduction and limits

Run from `C:\Users\23359\Desktop\CRDT\workspace\audit\audit_002`:

```powershell
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' '.\run_audit_checks.py'
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' '.\check_revision.py'
```

The first script uses the supplied absolute Java path, one TLC worker and a
1536 MB maximum heap. The second verifies evidence identities and runs copied
probes and affected workloads. All new model, trace, script and result output is
confined to this audit directory; candidate and earlier audit artifacts were
read-only. Text artifacts are UTF-8.

The audit independently reran nine positive configurations, six controls and one
witness, rather than all 66 selected original runs. Finite compositional checks
and written general proofs are not an unbounded machine-checked refinement or a
production implementation certification. The cost checks measure serialized
traffic and operation/allocation counts, not deployed latency, throughput or RSS.
These disclosed limits do not leave an assigned algorithm-design obligation open.
