# D-03 — Candidate Designs and Selection

## 1. Scope and decision

Select **C: causally incorporated deltas with shared immutable target trees and asynchronous retirement after receipt by every replica**. [D-04](algorithm_specification.md) defines the design, and [pseudocode.md](pseudocode.md) defines its executable-level rules. This decision uses the Stage 1 [requirements analysis](../stage_1/requirements_analysis.md) and [formal properties](../stage_1/formal_properties.md), without changing their business semantics or adding environmental assumptions.

The selection prioritizes incremental traffic for large histories and repeated opening of mostly unchanged conversations. It shares target data across operations, deduplicates message payload by immutable message ID, and reclaims completed operation logs. It accepts an N-component causal context per update, causal head-of-line blocking of remote updates, and retention of outstanding headers while a replica is disconnected. These costs are explicit trade-offs, not semantic necessities. Workloads dominated by extremely many offline operations on small histories can favor candidate A.

The initial selection was analytical. Stage 3 supplied correctness evidence; Stage 4 now records measured cost experiments and final rechecks in D-08/D-10. The final C variant caches exact reminder survival counts, omits empty deletion certificates, does not keep completed GC roots solely for reuse, and releases locally deleted records after existing receipts prove every member has accepted them. Audit revision C3 also resets the complete local clear indexes eagerly after the common fact/cleanup traversal, and corrects nested balanced-map/query bounds. No material semantic question or human decision is pending.

## 2. Workloads and priorities

| Workload | Representative execution | Important costs and required behavior |
|---|---|---|
| W-01: growing histories | Many admitted messages, large records, small incremental batches across devices; both directions and multiple conversations | Avoid transmitting old payloads on each synchronization. Preserve the only initial complete copy until replication responsibility is satisfied. |
| W-02: frequent opening | Reopen a conversation many times with few intervening arrivals, or leave it active while incoming messages arrive | Opening targets every visible incoming ID, including acknowledged ones. Avoid serializing that unchanged target repeatedly; automatic acknowledgement remains atomic with visibility. |
| W-03: clearing and sparse histories | Clear a large mixed-direction history; receive older untargeted messages later; repeat clears on now-empty histories | Preserve exact targets and bulk atomicity. Separate unavoidable eager processing of newly deleted IDs from avoidable repeated target transmission. |
| W-04: duplicate admissions | External system repeatedly delivers one ID at one or several devices, including after deletion | Do not multiply payload storage, visible membership, or unread contribution. Analyze acceptance-event overhead separately from unique messages. |
| W-05: prolonged disconnection | One fixed replica is offline while others receive messages and open/clear/toggle reminders; reconnect with retained state | Preserve every accepted effect, bound service of each old item under continuing writes, disclose backlog growth, and reuse already held payload/target objects. |
| W-06: reminder and conversation scale | Many conversations, frequent valid reminder toggles, mostly small message deltas | Keep reminder state independent of history, avoid lifetime growth in setting/cancellation logs after synchronization, and provide K coherent summaries. |

Priority order for this initial design is: correct incremental payload transfer; reuse for unchanged opening/clearing targets; finite local work and accurate queries; then reducing retained backlog and causal metadata. W-04 and W-05 are evaluated independently rather than being hidden in average message size. There is no assumed distribution, numeric threshold, maximum offline duration, or synchronized clock.

## 3. Parameters and accounting

Use N replicas, K conversations, M distinct admitted IDs, V_c currently visible IDs in conversation c, B complete message-record bytes, B_vis visible record bytes, and B_dead retained deleted-record bytes. Let U count accepted logical updates, including duplicate admissions, neutral closes, and automatic acknowledgements; a and d are one opening and clearing target sizes. W_r counts source-r updates not yet known incorporated at every replica; W is their sum. W can grow independently of M.

Let w be the bytes needed for a replica ID/counter component, ell the message-ID/header/reference byte scale, Z the number of retained immutable target-tree nodes, z_new the nodes a destination lacks for a particular target, and t_new the nodes not already covered by the relevant target-processing memo. Counter/reference sizes are not constant over an unbounded execution. Bounds using O(N) words mean O(Nw) bytes. Let R_wire count actual requests, offers, chunks, and receipts transmitted, including repetitions; h is per-packet framing overhead and L the configured chunk-body size.

Data structures use deterministic balanced maps and persistent AVL trees: message-map operations cost O(log(M + 2)) comparisons; tree updates visit O(log(V_c + 2)) levels, each performing object/closure/extrema map work, hence O(lambda * log(V_c + 2)) comparisons. Let lambda cover dictionary lookup costs across message, object, memo, and pending-work tables, as specified in D-04. Ordered query traversal costs O(V_c), plus O(V_c log(M+2)) for record/header map lookups and output bytes, with O(1) reminder lookup using the final exact count cache (the Stage 3 baseline scanned O(N) components). These are worst-case comparison-model bounds; variable-length key comparisons add their byte cost. Hash-table expected-time assumptions are not needed for correctness or stated worst-case bounds.

No finite upper bound on retransmissions or wall-clock convergence follows from A-06–A-07. Communication estimates below distinguish unique useful bytes from actual wire bytes. A fair stable retry mechanism is mandatory for every candidate.

## 4. Feasible candidates

### A. Full-state product CRDT with frozen snapshot transfer — reference baseline

State is an immutable-record map keyed by message ID, monotone acknowledgement/deletion flags, causal-prefix vectors, and per-conversation reminder set/cancel vectors. Merge takes unions of maps/flags and componentwise maxima of counters. A complete captured snapshot is merged atomically; active-state acknowledgements are generated locally in the same transition. Deleted payload may be absent when the merged snapshot also contains its deletion. Complete snapshots preserve original operation effects without rerunning user operations.

For progress, each directed replica pair transfers a fixed finite frozen snapshot to completion and receipt before replacing it with a later snapshot. Fragments of that snapshot are retried with fixed identities. Capturing further snapshots fairly ensures every fixed old update eventually enters one, even while updates continue. Repeatedly replacing an unfinished snapshot is not this baseline.

This is the equivalent-semantic reference for ER-06. Its grow-only fact and max-vector components are a state CRDT; captured causal-prefix summaries represent incorporated operations. No external archive, TTL tombstones, unread reset counter, or timestamp reminder is used. Storage for current logical facts is O(M ell + KNw + B_vis), with additional frozen-transfer versions and staging. A deleted payload can be reclaimed locally because every snapshot transfers its deletion together with acceptance information; no operation-log replay depends on that payload.

The dominant costs are O(B_vis + M ell + KNw) useful bytes per full snapshot and O(M + KN) component inspection per receiving snapshot, plus any chosen map/index update costs, even for a single new message or a pure open. Persistent state versions can reduce snapshot copying but do not remove full-history wire traffic in this baseline. Local operations can use the same efficient indexes as candidate C; the comparison does not artificially require a slow query implementation. Implementation complexity centers on a complete-state join, atomic snapshot staging, and frozen-snapshot service.

Prefer A when histories are small, connectivity is infrequent, many operations collapse into few final facts, or payload transfer is inexpensive relative to metadata. Its state can summarize arbitrarily many repeated opens/reminder toggles/duplicate admissions without retaining one header per offline operation. This is a real advantage over C, not an infeasibility claim.

### B. Causal operation deltas with explicit target arrays

Each source creates `(source, sequence)` updates carrying an N-component causal prefix and an immutable explicit ID array for opening or clearing. Receivers buffer until causal predecessors and payload are available, then atomically apply whole updates. Accepted, acknowledged, and deleted identities accumulate; reminders use the same bounded max-vector representation described in C. Per-source ordered retransmission and applied-prefix receipts permit asynchronous retirement of globally incorporated headers.

This is an operation-based CRDT under enforced causal delivery: concurrent fixed-target operations commute, message membership is idempotent by message ID, and reminder cancellation is defined by causal context. Exact targets make atomicity and sequential refinement direct. Implementation complexity centers on causal buffering, per-origin delivery, receipts, and target-list staging.

The useful incremental payload cost is proportional to missing unique records, but every open transmits Theta(a ell) target bytes and every clear Theta(d ell). Frequent unchanged opens retain and transmit their target array repeatedly. Offline backlog metadata is O(Nw W + ell sum(target sizes in pending updates)); each receiver processes a targets per repeated opening unless an additional set-summary mechanism is introduced. It has lower tree-management overhead than C for small targets or highly disjoint operations.

Prefer B for small histories, tiny target sets, or platforms where flat arrays have a measured advantage and target sharing is rare. It is feasible and simpler in memory layout, but its repeated-target traffic directly conflicts with W-02 at growing history sizes.

### C. Causal deltas with shared exact target trees — selected

Use B's causal incorporation and receipt discipline, but encode a target by the root of an immutable persistent AVL tree of message IDs. The source's current visible-ID and incoming-visible-ID indexes are persistent trees, so an open or clear captures the exact pre-state root in O(1), without enumerating or copying its target for encoding. Tree nodes have collision-free structural object identities, not probabilistic hash identities. Receivers fetch only absent nodes and memoize subtrees already applied to an acknowledgement or deletion flag.

Each target is still the exact immutable set; the root is neither a timestamp nor a causal/message-order cutoff. The receiver applies the entire target in one logical transition. The originating full clear uses O((1+d)lambda) eager fact/cleanup traversal and one index reset; remote subset deletion can still cost O((1+d)lambda * log(V_c+2)) for target lookup and index erasure. Neither is constant time. A repeated unchanged opening costs an N-word header plus a root lookup after its subtree is already covered, with no repeated target-node transfer when the latest target is retained.

The CRDT projection is a monotone record/flag map plus componentwise-max reminder vectors. Logical deltas are applied causally, and replay is suppressed by incorporated-prefix vectors. Roots and operation headers preserve exact bulk effects until incorporated everywhere. Globally completed source headers are removed asynchronously; semantic facts and prefix summaries remain. A separate stable-deletion certificate permits payload removal once every replica has incorporated a deletion of the ID. This conservative payload rule avoids changing the causal replay protocol.

Implementation complexity adds persistent-tree identity/rotation rules, object fetching, memoization, and root tracing to B. These mechanisms are specified explicitly in D-04, including their cleanup rules. The selection is based on reduced repeated-target encoding, transmission, and storage, not on a claim that the proof is easier.

## 5. Comparison across workloads

All traffic entries describe useful bytes before retransmission/framing; destination fanout multiplies source-to-destination update traffic by at most N-1 for direct logical endpoint transfer. Payload objects already present at a destination are reused.

| Dimension | A: full snapshots | B: explicit-target deltas | C: shared-target deltas |
|---|---|---|---|
| One newly admitted record of b bytes in a large history | Whole current snapshot, potentially B_vis bytes | O(b + Nw + ell) | O(b + Nw + ell); target objects only if an acknowledgement is generated |
| Reopen unchanged a-message incoming history q times while connected | q full-state transfers if synchronization follows each action; batching can collapse actions | O(q(Nw + a ell)) | O(q(Nw + ell)) after initial target transfer; root and memo retained per source/conversation/class |
| q opens while one peer is disconnected | Current state plus frozen-transfer versions; final snapshot summarizes repetitions | O(q(Nw + a ell)) retained work | O(qNw + a ell) for the unchanged shared target, before receipts; q headers still remain |
| First large clear | O(M + KN) component inspection plus map/index updates and full-state snapshot | O(d ell + Nw) target bytes; bulk local reset is also feasible for B; remote index work depends on its representation | O(z_new ell + Nw), z_new at most O(d); local O(N+(1+d)lambda), remote O(N+(1+d)lambda log(V_c+2)); later certificate adds target/control work |
| Repeated empty clears | Small local fact change; snapshot transfer may still be large | O(Nw) each | O(Nw) each, empty root |
| Duplicate admissions of one already known ID | Can collapse in current state before snapshot | One O(Nw + ell) header each; record fetched only when absent | Same header cost; no additional message instance, payload copy, or visibility-tree mutation |
| Reminder toggles | O(KNw) current summary, independent of lifetime toggle count | O(Nw) per update; retire completed headers | Same; O(KNw) semantic reminder state after completion |
| Reconnection | Whole current snapshot, regardless of what peer already holds | Pending headers, explicit targets, missing payload | Pending headers, absent shared target nodes, missing payload; may exceed A when W is very large relative to state |
| Deleted payload while a peer is offline | Can omit in a snapshot containing deletion | Conservative receipt-based rule can retain it | Retain until all-member admission evidence plus local deletion, or a stable deletion certificate; B_dead can dominate if an offline member never admitted the ID |
| Remote observation latency | Complete snapshot must be staged | Per-update causal predecessors may block unrelated conversations | Same causal head-of-line blocking; local actions never wait for it |
| Long-term metadata after synchronization | O(M ell + KNw), plus transfer state | O(M ell + KNw), with completed arrays discarded | Facts O(M ell + KNw), plus retained latest target DAGs, bounded by O(NM) nodes when queues are drained and tracing runs |

A has an atomic state-merge granularity rather than per-operation replay. All three satisfy permitted observability: A may apply many complete abstract effects together; B and C apply one remote update and its required automatic acknowledgement together. Delivery schedules can generate different automatic acknowledgements, so convergence comparisons must include the generated updates as established in D-02.

## 6. Selected design costs and dominant limits

For C, each header carries O(Nw + ell) bytes plus a constant number of root or record references. Source outstanding-header storage is O(Nw W_r). Current visible/incoming target roots change only when an ID first becomes visible or is deleted; permanent deletion prevents reinsertion. Across N replicas and M distinct admitted IDs, at most O(NM log(M + 2)) internal tree nodes are created by these two indexes over the execution, plus O(M) canonical singleton nodes. Frequent opens, clears of empty histories, duplicate admissions, and reminder toggles create no new visibility-tree nodes by themselves. This is a lifetime creation bound, not a claim that all created nodes must be retained.

Root tracing retains current index roots, outstanding source updates and cleanup certificates, pending receptions, and one latest processed target per origin/conversation/target kind (ACK_OPEN, ACK_AUTO, DELETE_ALL, or DELETE_ONE). Separate singleton and bulk roots prevent an automatic acknowledgement from evicting the previous opening snapshot. Unreachable nodes and their processing memos can be removed. With queues drained, the latest-root families contain O(NM) tree nodes in the worst case, potentially much more than the minimal O(M) facts. During disconnection, pinned versions can approach the larger lifetime bound. These bounds include local creation of indexes at every replica; they do not incorrectly assume all devices generate identical internal node IDs.

The main acknowledgement-target bound is O(N + (1 + t_new)lambda) including context work, and O(N + lambda) for a repeated target with a retained completed memo. Final materialized conversation queries cost O(lambda + V_c log(M+2) + output bytes); cached reminder survival counts make the list O(K), with O(K) output summaries. The verified pre-optimization baseline cost O(KN). Reminder-vector mutation and N-component context costs remain O(N). A local full clear visits d message facts and resets its complete derived indexes, giving O(N+(1+d)lambda) work and zero target-node allocations. A remote fixed-target clear still individually erases only its targets, costing O(N+(1+d)lambda log(V_c+2)) worst case. The first open on a target can visit a messages even when they were individually acknowledged earlier, since subtree-level memoization may not yet exist. Automatic acknowledgement has singleton target cost O(N + lambda). Precise bounds and transport costs are in D-04.

Neither all-member receipt nor local processing prevents new local operations. Receipt is only a condition for reclaiming historical data. A disconnected member can therefore force unbounded finite-prefix backlog and deleted-payload retention; a fixed retention window would be incorrect. GC certificates and repeated ACK/OFFER/GET/DATA packets add real traffic and must be counted in evaluation.

## 7. Selection rationale and feasible later reductions

C improves B in W-02 without changing target semantics and improves A's incremental wire traffic in W-01. It also avoids repeated payloads and visibility-tree mutations in W-04, and reuses retained remote objects in W-05. It keeps reminder state bounded by membership and conversation count after pending updates retire. These benefits justify the per-update causal vector and persistent-tree metadata for the prioritized large-history use case.

The disadvantages are not fundamental lower bounds: A can collapse offline duplicate admissions and repeated neutral actions, and can reclaim deleted payload earlier. C instead retains a serviceable ordered delta for every pending event, avoiding repeated full-state examination/transmission and providing predictable per-update remote commit boundaries. Where `Nw W + missing target bytes` exceeds a current semantic snapshot and payload transfer is small, A is preferable. Where a and d are tiny and targets rarely repeat, B may use less CPU and metadata than C. Without workload measurements, no universal speedup is asserted.

Concrete optimization candidates for Stage 4 are: an atomic semantic checkpoint to replace a long pending prefix; sparse or compressed causal contexts with a reconstruction proof; range/bitmap target nodes instead of AVL nodes; bounded latest-root retention with measured redownload trade-offs; payload-free admission bundled with a deletion to permit earlier payload reclamation; windowed per-peer delivery; and batching receipts without losing fixed-packet retry progress. Each changes identifiable costs. None is silently enabled in the current complete specification.

Rejected shortcuts include unread reset counters, key-prefix opens/clears, remove-by-admission-tag message sets, timestamp reminders, expiring deletion tombstones, and changing-snapshot-only retry. Their Stage 1 counterexamples still apply. They are not equivalent-semantic baselines.

## 8. Review status

Section 15.1 is addressed by three feasible representations, their incorporation and correctness mechanisms, an equivalent-semantic reference, workload-specific costs, and explicit trade-offs. The selected rules are fully specified in D-04. At the initial Stage 2 handoff, quantitative measurements and executable checks were later-stage obligations. They are now supplied in D-05–D-10; the original paper comparisons alone are not benchmark or model-checking evidence.

## 9. Final optimization decision

The Stage 4 [complexity analysis](../stage_4/complexity_analysis.md) evaluates the retained and rejected changes against all six workloads, including cases where A or B wins. The selected optimizations are derived reminder-query caching, certificate/GC-cache overhead reduction, and earlier locally deleted-payload release using confirmed admission receipts. A semantic checkpoint, earlier deletion-aware payload transfer, sparse contexts, different target encodings and wider windows remain evaluated alternatives rather than silently enabled features. The final evidence and limitations are in D-09/D-10.

The tables above describe the original candidate-selection baseline. The final local allAccepted storage bit improves its deleted-payload row when this source already confirmed an admission everywhere; it remains conservative while some replica has never accepted the message. D-08 separates the original C0, intermediate C1 and final C2 measurements.

## 8. Independent audit revision C3

AUD-001 is accepted: the balanced-map representation entails a map cost at every target-tree level and per queried record. Bounds above and D-04 are corrected; Python hash-table byte experiments were never measurements of these comparison bounds. A direct-pointer ordered record index or stable local node handles could reduce lookups, but require specified registration, snapshot ownership and collection rules. C3 retains exact deterministic maps, makes no constant-time-handle assumption, and records this workload cost in D-08.

AUD-002 is accepted and implemented: local ClearHistory now performs the same eager permanent fact, payload-release and memo traversal, then atomically replaces all three indexes with empty roots and sets unread to zero. It retains the original immutable target for replication. This is preferable to rebuilding intermediate unobservable versions that finish empty; it creates no target nodes and introduces no lazy effects or query burden. The additional local dispatch is guarded and is never used for remote subsets. The audit's probes are incorporated into the verification package, alongside a focused refinement model, full semantic regressions and updated cost experiments.
