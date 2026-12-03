# D-03 — Candidate Designs and Selection

## 1. Basis and decision

This document completes Section 14.1 using the Stage 1 [analysis](../stage_1/requirements_analysis.md) and [properties](../stage_1/formal_properties.md). The selected construction is a **state CRDT with exact message flags, causal prefix coverage, compact reminder counters, bounded recent deltas and checkpoint fallback**. Its complete definition is in [algorithm_specification.md](algorithm_specification.md) and [pseudocode.md](pseudocode.md).

There is no pending business decision and no additional environmental assumption. Stage 4 retains and optimizes this selection after verification and measurement; D-08 gives the final comparison and decisions. The tables below are the original analytical comparison, not benchmark results. The final representation also absorbs deleted headers/hints and uses W1 encoding and bulk paths. A delta-cache hit is an optimization, never a correctness premise.

## 2. Workloads, priorities and parameters

The workload families are derived from Stage 1 Section 10; their relative frequencies are not supplied. The selection therefore favors predictable query costs and incremental routine traffic while documenting workloads where another design is faster.

| Workload | Representative variation | Priority and principal cost |
|---|---|---|
| W-1: routine activity | Growing histories, both message directions, duplicate external acceptance, many openings with few newly unread messages, reminders, two or more conversations | High: incremental bytes and local work proportional to actual changes. Reopening an already-read conversation should not rescan history. |
| W-2: broad management | Clear a large known conversation, clear with missing bodies, overlapping concurrent clears, sparse observed sets | High: exact targets and atomic publication; minimize repeated target transmission where feasible. |
| W-3: first use and pages | 10,000 and 100,000 historical IDs, small configured recent-body selection, older pages, oversized records | High: bounded initial bodies, measured metadata work and bytes, stable page-query cost. No claim that body bounds imply constant metadata. |
| W-4: disconnected work | Offline clears/settings/admissions, duplicate recovery, long absence, false availability reports | High: preserve original effects, bounded transfer-log retention and finite progress despite ongoing work. |
| W-5: device churn and lone survivor | Increasing historical identity count, permanently absent peers, one currently available device | High correctness priority; quantify historical causal state and pinning costs rather than assuming only current devices exist. |

Notation used throughout D-03/D-04:

- R is the number of replica identities represented in state/service bookkeeping; A is the number currently available. Neither bounds the other by a constant over account lifetime.
- K is the fixed conversation count. N is the number of message headers ever incorporated, including deleted IDs; H is the current live count and H_c its conversation component.
- U_c is the current unread set size; T is an operation's original target size; a is its number of newly acknowledged IDs (a = U_c for opening).
- E is the number of accepted logical effects, including automatic acknowledgements and valid no-ops. z is a counter's encoded byte length, O(log(E+1)) bits with unbounded integers.
- S is the number of transport requests issued over time; z_s is a request-sequence encoding length, O(log(S+1)) bits. Repeated synchronization can increase these protocol counters even when E is unchanged.
- M is canonical metadata bytes, including headers, hints, flags, causal prefixes and reminder maxima. h is a representative header/ID size when using simplified uniform-size formulas; actual keys/IDs are variable-length and their comparison/encoding costs must be included.
- J is the retained delta-entry count, L is its configurable logical serialized-byte budget, d is the bytes of an applicable aggregate patch, and Q is active transfer-session count.
- p is a query/fetch page's identity-slot bound; b_page is its selected record bytes. n_c and B_init bound initial recent-message counts and distinct selected complete-record bytes.
- B_pin(r) is this replica's externally admitted, undeleted complete-record bytes; B_cache is its optional downloaded cache; W is pending work and transfer bytes. Retries and service traffic are counted separately.

Priorities are correctness/local completion first, then first-use and routine incremental work, then recovery/storage growth and large bulk operations. These priorities introduce no performance acceptance threshold. Any candidate needs exact membership, not a presentation-order watermark; sufficiently rich metadata is unavoidable for arbitrary observed subsets.

## 3. Feasible alternatives

### A. Canonical full-state exchange — reference baseline

Keep explicit immutable headers and per-ID acknowledged/deleted flags, per-origin causal-prefix counters, and the compact reminder maxima described below. Every synchronization pull captures and transfers a complete finite metadata checkpoint. Message bodies are transferred only for the same bounded initial selection or requested pages as in the selected design. Externally admitting devices retain their records until effective deletion. There is no permanent per-peer retransmission log; frozen transfers are released on completion or an offline report, with sufficient canonical state retained for later retries.

Merge is map union, boolean OR and componentwise maximum. Incoming checkpoints are fully staged and published atomically with any required local automatic acknowledgement. Thus this baseline has the same targets, active behavior, body policy, query results, reminder concurrency rules, initialization/recovery definitions and cleanup obligations as the selected design. It is not an append-only event log exempt from CR-14, and it does not initialize by downloading all bodies.

Advantages are low protocol complexity and predictable recovery from any old state. Its dominant defect is repeated O(M) traffic and join work for even one changed message or an unchanged synchronization round. It remains useful with very small histories, rare synchronization, or delta hit rates near zero. The selected protocol deliberately falls back to this complete, independently specified path.

### B. Exact-fact state with contextual deltas — selected

Use the same canonical semantic state as A, with balanced persistent indices for live and unread IDs. Record bounded recent patches with their prerequisite vector and covered resulting vector. A sender can aggregate applicable patches starting from a requester's advertised vector. If the retained patches cannot prove complete coverage of the captured source state, send a full checkpoint. An equal/already-covered frontier can use an empty patch. Causal dependencies are checked before applying a patch; full checkpoints are self-contained and causally closed.

Opening logically targets all known live incoming messages but changes only the unread flags. Its patch contains those new flags; prior coverage is certified by its base context. Reopening with no unread IDs costs a causal increment, not a full history scan. A clear materializes every newly deleted ID because every live target lacks a deletion flag. The canonical state absorbs the effects, so patches can be evicted without a peer receipt. Stale devices recover by joining state, preserving offline accepted effects without command replay.

Reminder state uses two maxima per (conversation, origin): latest incorporated setting counter and greatest setting counter covered by a clear. A setting survives exactly when the first exceeds the second for some origin. Settings from one origin form a causal chain, so cancelling a later setting cancels earlier settings of that origin. This compresses historical reminder tokens without imposing an order between concurrent origins.

Advantages are small normal patches, cheap repeated openings, fixed per-message query metadata and independence from log availability. Costs include O(R) frontier bytes per synchronization request/response, O(N) historical headers/flags, and O(T) identity information for a large clear in the worst case. The bounded patch planner can fail expensively; its explicit finite work cap falls back to a checkpoint. No per-operation remote agreement is required.

### C. Persistent target snapshots and lazy set expressions

A materially different feasible representation keeps immutable persistent trees/DAGs for accepted/live/incoming membership. Opening or clearing captures an exact membership root and records an acknowledgement/deletion expression referring to that root. Root identifiers name immutable metadata objects, not hashes assumed collision-free. Transfers fetch the finite reachable metadata DAG before atomic application; receivers already holding its nodes can reuse them. Expressions are interpreted as unions of exact target sets, with the same causal-prefix and reminder semantics. Complete checkpoints include every referenced object needed to interpret their covered effects.

At the origin, a clear can capture its current live root and install an empty live view in constant root operations. An opening can capture its incoming root and install a zero unread count. This can substantially outperform B for huge, mostly shared, synchronized histories. No message bodies are needed. A fully concrete variant can evaluate membership by traversing every retained expression; that is correct but slow. Periodic normalization into explicit flags, with a coverage checkpoint and old-object release, bounds expression depth and provides CR-14 cleanup without all-device receipts. Returning replicas bring self-contained roots or join a checkpoint; missing target objects cannot be treated as empty targets.

The cost is paid elsewhere: nontrivial concurrent overlaps require exact intersections/unions to maintain immediate whole-history counts, a page lookup may consult many masks, and old roots retain changed tree paths until normalization. A full first-use checkpoint needs either the reachable DAG or normalized flags. Normalization can require visiting the target IDs, and eager normalization returns to B's work on the difficult cases. Root reuse can reduce bytes and origin latency even when remote normalization remains linear; this is a real benefit, not dismissed as proof complexity.

This alternative is preferable when very large clears/openings dominate, replicas usually share the same membership roots, and extra version storage or deferred normalization can be afforded. It is less attractive for predictable page and remote-application latency under many divergent overlapping operations and long histories of sparse changes. It is the main optimization direction if Stage 4 measurements show bulk target processing dominates.

### Other approaches rejected as stated

Presentation-key acknowledgement/deletion horizons fail on an unobserved older message (SR-02). Last-writer-wins reminder booleans fail concurrent setting versus clear (SR-05), even with perfectly synchronized clocks. Per-packet unread increments fail duplicate admission (SR-06). Permanently retaining every operation until every historical device acknowledges fails CR-14. Discarding offline identities after a timeout fails CR-12 and DC-04. These are semantic failures, not merely less efficient candidates. An operation-based log with causal delivery and safe checkpoints can be correct, but its checkpoint and missing-log recovery path recreates the state information needed by A/B; it offers no general saving for this specification without a more specific workload or target encoding.

## 4. Preliminary comparison

Balanced-map costs below use unit key comparison; multiply by actual comparison/encoding costs where necessary. B uses O(1) root snapshots and O(log N) point/index updates. All transfers have finite captured targets; no candidate assumes bounded network delay.

| Operation/workload | A: full-state reference | B: selected | C: target snapshots |
|---|---|---|---|
| External acceptance | O(log N + log R), plus durable record bytes; next exchange O(M) | Same local work; typical exchange O(Rz + h) for a new record, potentially small/no field changes for a duplicate | Persistent point insertion plus expression membership checks; changed DAG paths can be shared |
| Open c | Same optimized unread index can be used: O((a+1) log(N+1) + log(R+1)); next exchange O(M) | Same local work; new acknowledgement fields O(a) IDs plus O(Rz) session context; a=0 avoids scanning H_c | O(1) root capture/summary at origin; remote overlap/count normalization may cost O(T) or more; shared roots can make transfer small |
| Clear c | O((H_c+1) log(N+1) + log(R+1)); next exchange O(M) | Same eager target work; patch O(H_c) IDs plus contexts; no body download | O(1) root capture possible; new-node transfer ranges from a root reference to O(T) or more retained DAG metadata; exact remote counting/compaction may visit T |
| Reminder set/clear | State maxima O(log R) set; clear O(R_c log(R_c+1)) worst; exchange O(M) | Same local work; changed maxima O(R_c z) at most, with session vector overhead | Same reminder construction can be composed |
| Local query/list | O((p+1)log(N+1)) with tree body lookups, plus returned bytes; O(K) summaries | Same; independent of operation-log age | Similar after normalization; otherwise up to mask-count-dependent membership/count work |
| Initialize | O(M) metadata bytes and O(N + KR) entries examined, plus bounded initial bodies | Same worst case; cannot reconstruct arbitrary old state from a bounded recent journal alone | O(reachable DAG) metadata or normalization plus O(M); may exceed M with many shared historical roots |
| Incremental sync | O(M) even for small changes | O(Rz+d) on a patch hit, O(M) fallback; captured planning overhead explicitly bounded | Missing DAG objects plus descriptors; unusually good with shared roots, worse with many unknown versions |
| Long offline return | Full current metadata; retained offline state joined | Full metadata if journal gap; offline state joined, no wait for old logs | Old target closures plus a sufficient current checkpoint; retain original snapshots until normalized |
| Long-term metadata | O(Nh + KRz + R) plus indices; no unbounded raw log | Same canonical term plus L recent patches and live transfer buffers | Canonical facts plus retained expression roots/changed paths until normalization; bounded policies return toward explicit-state costs |
| Body storage | Origin pins + optional caches + active transfers | Identical to A | Same policy possible; DAG targets contain metadata only |

The comparison deliberately gives A the same good indices and reminder compression: B's gain is reduced ordinary metadata traffic, not artificially inferior query code. B has no universal advantage over C. For q later queries/applications over d unnormalized masks, a lazy variant can add roughly q*d membership tests per inspected ID, while B pays its target enumeration during the original effect's application. C's normalization trades that deferred work and retained roots against B's eager cost. This qualitative crossover, expected overlap/root reuse and first-use DAG size must be measured; no invented workload frequency is used to claim an overall speedup.

## 5. Selection rationale and explicit costs accepted

B reduces the baseline's repeated full-state transmission for routine growth and repeated openings, keeps page costs independent of the number of past operations, and recovers from arbitrary journal eviction with the same state-join rule. It avoids waiting for absent devices for either local operations or journal cleanup. These are performance and correctness reasons for selection; reduced proof effort is not the deciding reason.

The main accepted costs are:

1. **Full metadata at first use and after journal gaps.** All message bodies are not needed, but exact arbitrary membership and old deletion suppression are. B retains even deleted headers to keep self-contained recovery simple. Some deleted headers, encoding overhead and indices can be reduced without changing semantics; this is not a lower bound that every header must remain forever.
2. **Eager large clears.** A clear adds a new deletion fact for every locally live target. This gives predictable subsequent queries and merges. C can reduce origin latency and bytes when exact roots are reusable, and should replace this encoding if measurements justify its extra retained versions/normalization costs. The semantic requirement is an exact set; it does not mandate O(T) wire bytes on every implementation.
3. **Historical replica vectors and maxima.** Traffic can depend on R, not only A. Removing a permanently absent origin from causal/reminder evidence without a correct replacement could lose its offline operations or revive a setting. Sparse vectors and per-conversation entries limit zeros, but do not promise bounded lifetime identity metadata.
4. **Origin content pins.** Every external admitting device keeps its copy until it learns deletion. This uses no handoff traffic or coordination on admission and preserves content with a single device. Multiple external deliveries on different devices can create redundant pins. A later explicitly acknowledged custody-transfer protocol can reduce them; the current algorithm does not infer custody from online reports or cached copies.

Body hints use one preferred origin per message plus exhaustive fair device probing on misses. They do not retain O(NR) historical holder lists. This saves metadata at the cost of potentially probing many currently reported-online devices. Cached downloads remain evictable because durable origin pins remain responsible for live content, subject to A-09 source accessibility.

## 6. Baseline and later evaluation contract

To run baseline A, use D-04 unchanged except disable delta construction/selection and always answer synchronization with the captured full metadata state (including unchanged states). Keep the same actor, atomic closure, body budgets, source pinning, discovery, session cleanup, request scheduling and page policies. This is an implementable equivalent-semantics baseline, not a different user experience.

Report CPU, temporary and retained bytes, unique metadata/payload bytes, protocol bytes, retransmitted bytes and service queries separately. For N=10,000 and N=100,000, the leading metadata term is N times the measured encoded header/flag size plus causal/reminder state; initial content remains at most B_init distinct selected record bytes. No numeric byte estimate is asserted without a codec and record distribution. Network retries and time to first use have no finite worst-case bound under A-06/A-07.

Stage 3 must verify the selected rules; Stage 4 must evaluate these workloads and revisit the choices if large clears, checkpoint fallback, causal vectors, pin duplication or source probing dominate. Feasible optimization experiments include target-root/bitmap reuse, compressed changed-ID sets, smaller deleted-message entries, sparse/difference-encoded contexts, page-batched holder probes and safe custody handoff. They are optional design iterations, not missing parts of the selected executable specification.

## 7. Final audit-driven journal choice

The earlier handoff is completed by D-05 through D-10. AUD-001 subsequently identified avoidable full checkpoints after frequent empty-field operations exhausted per-effect cache entries. The final selected design now coalesces only a tail empty certificate and an incoming empty certificate whose end/base vectors exactly match. This preserves the same state CRDT and P5 certificate interface; it does not remove an accepted operation. P13 and the audit/cache checks justify the rule, frozen captures and exact budget accounting.

D-08 Section 8 evaluates actual journals/plans, not only successful patch encodings. The 100,000-message, four-origin, 64 KiB read-cycle case falls from a 2,210,483-byte checkpoint to a 43-byte patch, with one 243-byte charged journal entry. Mixed nonempty and remote histories preserve all fields and can retain useful coverage. The narrow choice deliberately avoids unconditional general field composition: for a requester missing only the last of 100 additions, the evaluated broad alternative sends 7,765 bytes versus 133, although it reduces journal size and planner comparisons. This traffic/lookup trade-off supports the restricted policy for routine sparse updates; nonempty-only fallback remains an explicit limit. The final candidate is submitted for re-audit under unchanged business assumptions.
