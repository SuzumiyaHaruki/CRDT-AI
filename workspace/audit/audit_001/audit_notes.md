# Independent candidate audit

The recommendation is **revise** for the two performance findings below. No
functional counterexample was found in this review. Candidate files were read
only. All scripts, copied models and results from the audit are in this directory.

## Requirements and evidence examined

The review used all four stage input packs and prompts, D-01 through D-10, the
current Stage 4 report, the normative Stage 2 pseudocode, and the core, transfer,
retention, target-graph and certificate models. It examined causal-prefix
incorporation, same-transition automatic acknowledgement, exact observed targets,
reminder cancellation, replay, payload responsibility, source retirement, fixed
packet retries, target pins, and the cost comparisons and retention decisions.

The Section 20 amendment permits this independent audit session. The original
single-session requirement therefore does not constitute a finding. There are no
pending human decisions. Finite formal checks and written general proofs are
different evidence; the candidate explicitly makes that distinction.

`run_audit_checks.py` verified current hashes for 75 distinct files and the raw
outcomes of all 61 selected runs (22 positive checks, 16 fault controls and 23
coverage witnesses). It independently ran eight positive configurations on copied
models and three controls, using one TLC worker and a 1536 MB JVM heap. Every run
finished. The positive checks exhausted their queues:

| Configuration | Distinct states | Result |
|---|---:|---|
| Transfer | 858 | Passed safety and temporal checks |
| Retention | 7,337 | Passed safety and temporal checks |
| TargetGraph | 54 | Passed safety and temporal checks |
| target_ephemeral | 122 | Passed safety and temporal checks |
| EmptyCertificates | 1,496 | Passed safety and temporal checks |
| core_3rep | 57,697 | Passed safety checks |
| core_bulk | 99,436 | Passed safety checks |
| core_reminder_reset | 70,807 | Passed safety checks |

The early admission-based payload-release, missing cached-target pin, and missing
automatic-acknowledgement controls each produced an invariant counterexample.
`evidence_integrity.json`, `tlc_results.json`, and `raw/*.out` preserve identities,
commands and results. The audit did not rerun all 61 original configurations.

## AUD-001: The stated computational bounds omit nested balanced-map costs

The normative primitive contract in `workspace/stage_2/pseudocode.md:9` specifies
balanced search trees for Maps/Sets. Target-tree nodes are looked up by object key,
not direct local pointers: `Node`, `Make`, `PutImmutableNode`, and `RecordClosed`
access Objects, ClosedTree and extrema maps (`:22`, `:24`, `:36`, `:42`). Insert and
Erase perform these operations at each AVL level (`:68`, `:87`). Inserting the
path-copied nodes into Objects also incurs map updates; eliminating child lookups
alone would not remove those costs.

Consequently a visibility-index mutation uses O(lambda * log(V_c+2)) comparison
work, rather than the additive O(lambda + log(V_c+2)) in
`workspace/stage_4/complexity_analysis.md:36` and `:42`. The corresponding eager
clear bound at `:43` is O(N + d * lambda * log(V_c+2)), before byte costs, rather
than O(N + d * (lambda + log(V_c+2))). For a growing, short-record history and
fixed N, this can be quadratic instead of linear in log M per admission/deletion.
This concerns the specified worst-case comparison model; it does not assert a
production latency multiplier.

The conversation-query loop (`pseudocode.md:308`) also resolves Messages and
Payload by ID for every returned record. Its dictionary work is O(V_c log(M+2))
(or the coarser O(V_c * lambda)), in addition to output work. A pointer-based
ordered index with snapshot-pinned record handles could avoid those lookups, but
that representation is not specified. Large output bytes may dominate either
implementation, so no universal query speedup is asserted.

`map_cost_probe.py` substitutes a deterministic AVL dictionary for the copied
candidate tree supplement's Python dictionary. For 4,096 visible IDs, one further
insertion into one target index performs 118 dictionary operations and 1,930 key
comparisons. A query over 4,096 records performs 12,288 dictionary operations and
135,210 comparisons. At 16,384 records these become 136/2,514 for insertion and
49,152/639,024 for the query. The probe omits closure/extrema bookkeeping and one
of the candidate's target indexes; it is not a complete application benchmark.
The per-level multiplication follows directly from the pseudocode, independently
of these finite measurements.

Required disposition: correct D-03/D-04/D-08 and ER-01 traceability, or define and
justify a different representation that actually supports the claimed bounds.
Reassess growing-history and clear CPU/allocation costs. If dictionary hashing
or local handles are chosen, distinguish expected/amortized from worst-case
guarantees and account for registration, collection and snapshot ownership.
The existing Python byte-cost and reminder benchmarks do not validate these
balanced-map bounds.

## AUD-002: A local full clear needlessly rebuilds indexes that finish empty

`ClearHistory` captures the entire local visible root (`pseudocode.md:286`) and
routes it through `ApplyTarget(DELETE)` (`:154`). `MarkDeleted` (`:121`) individually
erases every ID from VisibleIDs, IncomingIDs and HistoryIndex. Persistent Erase
allocates new immutable path nodes for intermediate versions. Those versions are
never queryable inside the atomic transition, never become operation targets, and
finish at EMPTY. They add allocation and later collection work without preserving
any required additional behavior.

The relevant workload is a large mixed-direction conversation cleared locally,
possibly while another device is disconnected. The retained-cost justification
in `workspace/stage_4/complexity_analysis.md:137` compares eager indexing against
lazy deletion overlays. It does not address an eager local bulk reset, which has
no extra query work and leaves remote incorporation unchanged. Sections 15.1 and
16.3 require evaluating feasible reductions of major clear costs; the current
argument does not justify this avoidable work.

A concrete alternative is:

1. Capture and pin the original target root exactly as today, retaining the same
   event dot, context, target, Outbox ownership and KeepRoot behavior.
2. Traverse that immutable root once. Set the same deleted flags, run the same
   payload-release rule and install the same DELETE Covered memos. Keep ack and
   reminder facts unchanged. Omit per-ID mutations of this conversation's indexes.
3. In the same atomic commit, assign EMPTY to both local target-index roots,
   replace HistoryIndex[c] with an empty index, and set Unread[c] to zero. Keep
   active unchanged. Retain the existing per-ID path for remote subsets and
   DeleteMessage. Do not reset treeSeq or any other identity counter.

This is a representation refinement: with T equal to the complete pre-state
Visible(c), deleting T makes both visibility indexes and the display index empty
and unread zero. The permanent per-ID and storage facts are identical. No other
conversation changes. The old target remains pinned and can still be transferred
and processed by peers. Intermediate erasure nodes were never reachable from an
accepted event, so their nonallocation changes no source responsibility, causal
edge or observable transition. A future duplicate stays deleted; an untargeted
late admission starts from the same empty derived indexes. Remote subset resets
are deliberately excluded because they could delete unrelated visible IDs.

`clear_cost_probe.py` implements both local kernels using the copied candidate
AVL code. It compares 70,240 cases, including both conversations and directions,
ack/deletion/storage-evidence combinations, every valid active state, and a common
continuation with an old-ID duplicate and a fresh incoming message. All complete
projections, immutable targets and target memos agree. In a 4,096-message mixed
clear, the original path allocates 53,058 new target nodes; reset allocates zero.
At 16,384 messages the counts are 253,246 versus zero. These are node-allocation
counts, not bytes, RSS, timings, or a full network test. Both variants still do
the required O(d) fact/cleanup traversal. With the current balanced maps, the
alternative reduces the dominant local bound to O(N + d * lambda), rather than
the O(N + d * lambda * log(V_c+2)) of the written code.

The refinement argument and measured allocation reduction support adopting this
local specialization. Its trade-off is a separate local bulk path that must keep
the flag, storage and memo logic aligned with individual/remote deletion. The
designer should implement it and rerun affected regressions, or supply a concrete
cost/correctness reason to retain per-ID rebuilding. No new network protocol,
assumption, weakening of eager effects, or approval-dependent semantic change is
needed.

## Reproduction

Run in `C:\Users\23359\Desktop\CRDT\workspace\audit\audit_001`:

```powershell
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' '.\run_audit_checks.py'
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' '.\map_cost_probe.py'
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' '.\clear_cost_probe.py'
```

The runner uses the supplied absolute Java path and installed TLC JAR. It records
every exact command and directs copied-model state and trace output here.
The probes write UTF-8 JSON results in this directory. `avl_reference.py` is an
unaltered copy of `workspace/stage_3/avl_checks.py`; the probes import its Tree
class without invoking its original output-writing main block.

This audit establishes neither an unbounded machine-checked proof nor production
implementation conformance. The cost probes are restricted kernels; the general
refinement and complexity arguments above state how their evidence applies.
