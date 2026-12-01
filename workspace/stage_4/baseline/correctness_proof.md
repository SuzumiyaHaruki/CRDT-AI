# D-05 — Correctness Argument and Compliance Proofs

## 1. Claim, scope, and evidence levels

The selected Stage 2 algorithm satisfies the abstract business semantics under A-01–A-12, provided its explicitly specified local atomic-storage, exact-map, immutable-object, and fair-scheduling primitives are implemented according to their contracts. The arguments below establish the algorithm-level invariants and progress claims for arbitrary finite N and K and every finite execution prefix. These are written inductive and progress proofs, not machine-checked unbounded theorems or a claim about deployed code.

The TLA+ package checks finite instances of those arguments. [verification_report.md](verification_report.md) records completed runs, bounds, abstraction mappings, current artifact hashes, and the requirement-by-requirement evidence categories. [counterexample_analysis.md](counterexample_analysis.md) distinguishes deliberately faulty variants, modeling/tool failures, and the selected algorithm. An exhausted finite state graph is not an unbounded proof; a negative-control trace is not a defect in the unmodified design.

The authoritative algorithm is [algorithm_specification.md](../stage_2/algorithm_specification.md), with [pseudocode.md](../stage_2/pseudocode.md). Its primitive contracts require finite exact local computation and durable publication before success. They add no network-delay bound, synchronized clock, external archive, membership change, crash-recovery behavior, or authorization service. A future implementation must refine those contracts; low-level disk, operating-system, and serialization implementations are not present in this package.

## 2. Abstraction relation and induction hypotheses

For replica r, let `I(r)` be the ghost set of all dots `(o,n)` with `1 <= n <= V_r[o]`, together with their immutable original arguments and causal contexts. Retired operation headers remain in this mathematical history; retaining the physical headers forever is unnecessary.

The abstraction maps Messages membership to accepted IDs, its ack/deleted flags to acknowledgement/deletion facts, and the immutable complete record to the message value fixed by A-03. A reminder is active iff an incorporated setting has no incorporated causally subsequent clear in the same conversation. Active is a separate device-local control variable. The abstract queries are the Stage 1 equations in D-02; physical indexes, tree identities, transfer buffers, certificates, and memo tables are representation state.

The induction hypotheses are:

| Lemma | Invariant |
|---|---|
| I-01 | Local source counters have no gaps or reuse; source V contains every locally accepted dot. Every V prefix is causally closed, and every retained header is immutable. |
| I-02 | Messages contains exactly the admitted IDs contributed by I(r), with their fixed conversation/sender/order header. ack and deleted equal the unions of the respective valid original targets in I(r). |
| I-03 | SetMax and CancelMax are the maxima of exactly the incorporated setting sequences and clearing contexts for each conversation/origin. |
| I-04 | VisibleIDs, IncomingIDs, HistoryIndex, and Unread equal the corresponding set/order/cardinality projections of I-02. Every visible ID has its complete local record. |
| I-05 | Active changes only on a local open/close/switch, and every visible incoming ID in Active has ack=true at every committed state. |
| I-06 | Each immutable target tree denotes its exact duplicate-free key set. ClosedTree implies all descendants are retained. A Covered memo implies its entire subtree already has the corresponding permanent fact. |
| I-07 | An update or certificate still needed by a peer retains its header and target objects at its source. An admitted payload is retained where needed until a permanent-deletion proof makes that payload unnecessary at every replica. |
| I-08 | Receipt prefixes never exceed actual incorporation prefixes. A stable-deletion certificate is issued only after every fixed replica has incorporated its originating deletion. |

The initial state in A-11 satisfies all eight: prefixes, maps, trees, counts, and reminder arrays are zero/empty, Active is none, and no outstanding obligations exist. Seeded model configurations use a separately stated reachable prefix, not a changed system initialization: source 1 admits the listed immutable records, optionally sets C1's reminder, and all replicas incorporate that prefix while closed.

## 3. Update identity, causal closure, and target snapshots

### 3.1 Exact causal prefixes

At local acceptance, the update receives `(r,V_r[r]+1)` and a value copy of V_r. By I-01, all earlier local updates and all previously incorporated remote updates lie within that vector. Their transitive predecessors also lie within it because the incorporated prefixes are closed. Conversely, no receipt of a packet or object advances V, so the vector does not invent incorporation merely from network arrival. These are exactly the causal edges in Section 4, closed transitively.

A remote update `(o,n)` is incorporated only when `n=V_r[o]+1` and its entire ctx is at most V_r. Thus all causal predecessors are incorporated before it, and advancing V_r[o] preserves causal closure and the consecutive prefix. Own-source updates use the same rule. An automatic acknowledgement is emitted after the triggering update advances V and before the same local transaction commits. Its context therefore contains the trigger and its full causal past. The two effects are distinct dots despite sharing an observable transition.

Retirement never resets V or a source counter. Receiving an old `(o,n)` at or below V_r[o] cannot introduce another effect or a new automatic acknowledgement. A fresh external delivery of the same message instead receives a new dot; this distinction is essential to SR-06. Cross-conversation causal paths are included in the vector. In particular, a receiver cannot incorporate a C2 event while omitting an ancestor setting in C1; the Stage 1 H-20 case is handled by buffering, not by weakening the clearing rule.

### 3.2 Persistent-tree meaning

For a tree node, define its denotation as its own key union its left and right denotations. EMPTY denotes the empty set. Make only refers to existing immutable children. Insert and Erase preserve the binary-search order, uniqueness, and desired mathematical set by induction on the searched branch. Single and double rotations preserve the in-order sequence; cached height is recomputed from the children. AVL balancing preserves finite logarithmic height. Canonical LEAF(m) always denotes the same singleton, and newly allocated internal node IDs never repeat.

No update mutates an existing node. Therefore copying the pre-state IncomingIDs root for Open fixes exactly the incoming visible IDs, and copying VisibleIDs for Clear fixes exactly all visible IDs, including outgoing and acknowledged messages. Later insertions/removals create new roots and cannot change the old snapshot. A remote replica fetches and interprets that root; it never substitutes its own history or an ordering-key prefix.

The AVL supplement enumerates all insertion/erasure words of length at most six over four keys, tests larger seeded traces, and checks older roots after each change. The TargetGraph TLA+ model checks complete-subtree availability, processing memos, and tracing under nondeterministic request/receive/collect steps. Those finite checks support this structural proof; they do not exhaust every possible tree size or replace the inductive argument.

## 4. Local and remote semantic preservation

### 4.1 Message acceptance, identity, membership, and payload

ADMIT unions one immutable ID into Messages. If the ID is already present, it preserves its flags and does not insert another visible entry. A-03 rules out conflicting records for the same ID. Thus different acceptance dots, retransmissions, and independently delivered records still contribute one message to its fixed conversation. Outgoing records use the same history path but contribute no incoming unread candidate.

If the ID is not deleted, acceptance has a complete local record before publication. External acceptance already has the complete valid supplied record. A remote admission waits outside the transaction for the full record unless local deletion makes bytes unnecessary. This is exactly the SR-06 exception; no visible placeholder is permitted. A first visible admission inserts the ID into the visible and display-order indexes and, when incoming, into IncomingIDs and the unread count. An active incoming admission additionally emits its required acknowledgement before publication.

If the ID is deleted, later ADMIT does not clear deleted. It stays invisible regardless of the new acceptance dot's causal history. It may omit complete bytes only when deleted locally, and the source's payload-removal rule is stronger: the source discards replication responsibility only after all replicas have applied a deletion. I-02 and I-04 follow. This proves the safety clauses of CR-03–CR-05 and SR-06; eventual non-deleted visibility is proved in Section 8.

### 4.2 Acknowledgement and unread accuracy

Only ACK_OPEN and ACK_AUTO set ack. ACK_OPEN has exactly the incoming-visible pre-state root, including already acknowledged messages. ACK_AUTO has a singleton that became visible while that conversation is locally active, is incoming, and is not already acknowledged. Target generation and causal closure ensure every target is admitted before it is processed. The receiver applies the original root and never expands an old opening because it is currently active.

For each target whose ack was false, MarkAck changes it once. It decrements Unread exactly if the target is currently visible incoming. Deleted targets acquire the acknowledgement fact without affecting count. Repeated targets and duplicate events cause no second decrement. No operation clears ack. Thus the fact is present iff a valid FR-03 acknowledgement targeting that ID has been incorporated, and is permanent (CR-06).

The cached unread count is initially correct. A first unacknowledged incoming visibility adds exactly one; acknowledging or deleting a visible unacknowledged incoming ID removes exactly one; all other cases leave the count alone. This partitions the ways the defining set can change and proves its exact cardinality, nonnegativity, and lack of outgoing contributions (CR-07). The executable core checks this cached value against an independently recomputed set, rather than using the cached value as its own oracle.

Opening acknowledges every pre-state incoming-visible ID and makes c active, so its count is zero. Existing visible incoming IDs in an active conversation were already acknowledged; any new one is covered by the nested automatic effect in the same transaction. Closing or switching removes the old active status without undoing acknowledgements. Remote opens/closes and connectivity transitions do not change Active. This establishes I-05 at every observable state, including intermediate synchronization states (FR-03, CR-07).

### 4.3 Individual and bulk deletion

DeleteMessage is accepted only for a visible ID in its stated conversation and fixes a singleton target. ClearHistory fixes the entire visible pre-state root. MarkDeleted changes each previously false deleted flag once, removes its currently visible indexes, and removes its unread contribution precisely when it was unacknowledged incoming. It does not set or clear ack and does not touch any other ID's fact.

The deletion contribution is union with a fixed set. Therefore concurrent clears, deletes, admissions, and acknowledgements commute at this semantic level. An unseen old message, a concurrent new ID, and an untargeted outgoing ID are not deleted merely because of their order keys or creation time. A duplicate acceptance of a targeted ID cannot reintroduce it. Clear and effective singleton deletions of the same set produce the same final deleted union and final visibility (SR-02–SR-03, CR-04–CR-05).

All target processing occurs before the single commit. Fragment receipt and tree assembly change no query result. Consequently a bulk operation exposes no proper subset of its effect, even when its target requires many local steps. The negative partial-bulk control demonstrates that the oracle detects falsely publishing only part of an incorporated target; the local transaction contract rules out an implementation that publishes such internal steps.

### 4.4 Reminder semantics and compressed history

For a setting `(i,n)` in conversation c, a clear q cancels it iff `n <= q.ctx[i]`. This is equivalent to causal precedence by Section 3.1. The union of all incorporated cancellation prefixes for origin i ends at CancelMax[c][i]. Among incorporated settings from i, at least one remains uncancelled iff the largest setting sequence SetMax[c][i] exceeds that prefix. Existential quantification over origins gives exactly the specified reminder Boolean.

Keeping only maxima therefore preserves all future Boolean behavior: any clear that cancels a later same-origin setting also cancels every earlier setting; a clear that stops before the latest setting cannot make the presence of an older setting change whether any setting survives. Same-origin sequence is not a physical-clock order across devices. Concurrent settings are outside the clear's causal prefixes and survive; later settings also survive. Arrival order does not define cancellation.

A valid local set has a fresh sequence beyond every known clear boundary for that origin, so it activates the reminder. A valid local clear copies V, which dominates every currently incorporated setting sequence, so it immediately clears the local reminder. A later incorporated concurrent setting may activate it again. The set/clear guards are checked only at the origin. Replay and remote incorporation do not re-evaluate those guards. Messages, acknowledgements, deletes, opens, and closes have no reminder-vector contribution, and reminder operations have no message/count contribution (FR-06–FR-07, SR-04–SR-05).

### 4.5 Queries and conversation isolation

The display index contains exactly accepted, non-deleted IDs ordered by the external stable total relation. Its traversal therefore returns exactly the complete visible records in that order. All K fixed conversations have count/reminder entries even when empty, so the list contains exactly one matching summary for each. A query reads one committed snapshot; a pinned snapshot preserves any record bytes needed by that query until output completes. Query procedures do not change account or active state (FR-08, CR-11).

Every message target and setting/cancellation component is scoped to its stated conversation. Index updates and count changes use that same conversation. This gives a frame condition for every other conversation's query projection. Switching modifies the previous conversation's local active status only; its replicated state does not change. Global causal vectors may carry dependencies through other conversations, but recording those dependencies changes no other conversation's query by itself. Thus arbitrary interleavings preserve CR-13 rather than imposing independent causal clocks per conversation.

## 5. Atomicity, local completion, and sequential behavior

Local operations are finite traversals/updates over a fixed finite pre-state, plus at most one nested automatic acknowledgement for an admission. Root capture is finite; a target traversal has finitely many immutable nodes; map operations and vector copies are finite; an automatic acknowledgement cannot recursively cause new visibility. A query produces a finite output from its chosen snapshot. None of these procedures invokes SEND, awaits receipt, or requires a remote resource inside its transaction. The fair local queues cannot starve a fixed request: at any finite enqueue point it has finitely many earlier items, each service step is finite, and new work is appended behind it.

A remote update waits outside the local transaction until its causal prefixes, whole target, and necessary record are ready. Such waiting cannot retain a local transaction lock. Its actual commit applies the entire original effect, advances V, and emits any mandatory automatic acknowledgement before publication. Once ready, target/record pins and monotone causal knowledge preserve readiness, or another copy has already incorporated the same event and the operation becomes a replay. Local guards and targets use the immediate pre-state. These facts prove FR-09's atomicity, validity, preservation before success, and local completion requirements. The finite TLC user-operation bound is a verification bound, not an algorithm rule that rejects later valid local operations.

In an execution without concurrent logical updates, each event's application reduces to its stated sequential effect on the preceding state. Causal closure ensures its predecessors are incorporated first, fixed targets preserve the originating pre-state, and the individual rules in Section 4 coincide with FR-01–FR-08. Induction over the total causal order establishes CR-10. A separate sequential configuration checks representative bounded sequences without treating that finite check as the general proof.

## 6. Convergence, replay, and preservation

The semantic contributions form a product join-semilattice: immutable compatible message maps join by union, acknowledgement/deletion facts by union/OR, and setting/cancellation vectors by componentwise max. Each operation contributes a fixed inflationary value. These joins are associative, commutative, and idempotent. The causal dependency rule supplies the conditions needed to generate and interpret those contributions; no assumed FIFO or causal network is used.

Consequently equal incorporated update sets with the same immutable arguments and causal relations give equal message facts and reminder maxima. I-04 then gives equal ordered histories, unread counts, reminders, and all K list summaries. Local Active and internal tree/cache layouts are excluded from that comparison. Generated automatic acknowledgements are included in the update set. Schedules that generate different acknowledgements are different histories, not violations of CR-01 or CR-09.

Reapplying a fixed contribution is algebraically idempotent. The implementation also recognizes an already incorporated dot before invoking effect application or automatic generation, leaving V and Active unchanged. Thus a duplicate cannot influence a common subsequent valid continuation by inventing a new causal event, resetting a flag, or creating another message instance (CR-08). A fresh external acceptance of an old message uses a new dot but contributes the same ID membership and preserves deletion/acknowledgement flags.

Accepted effects are never silently dropped. Until every peer incorporates a source prefix, the source retains its serviceable updates. Afterwards, semantic facts plus V, reminder maxima, and permanent per-ID flags are an equivalent summary for every allowed future action. Deletion and causal reminder cancellation may suppress an earlier visible effect, exactly as specified. These are justified supersessions, not lost operations (CR-12).

## 7. Cleanup preservation and finite representations

### 7.1 Header retirement and receipts

An APPLIED receipt for `(o,n)` is emitted only after the receiver's atomic incorporation or after recognizing the same dot below its durable V prefix. Therefore receipt knowledge cannot exceed actual incorporation. Prefix readiness implies that acknowledging n also certifies all earlier o-origin updates. Taking the minimum over every fixed member is consequently a sufficient condition for retiring that source prefix.

Header retirement preserves semantic state and V. It cannot strand a replica missing a dependency, since every retired dot is already incorporated at every replica. Future duplicate packets are rejected by retained prefixes. For a delete, a certificate pins the original target before the header releases it. This is an asynchronous retention condition, not a synchronized global barrier and not a precondition to local operation success.

### 7.2 Payload removal

A certificate is created only once every fixed replica has incorporated its specific deletion. Every target's deleted flag is then permanent everywhere. No current or future acceptance of that ID can require its full bytes to expose a visible message. A still-pending concurrent duplicate admission can be incorporated without payload because the destination already has deleted=true. A future external duplicate likewise remains deleted; once globallyDeleted is known locally, the supplied bytes need not be retained again.

This argument allows old in-flight GET/DATA traffic to be ignored or discarded when it has become unnecessary. It does not allow losing a non-deleted payload: such an ID cannot belong to a valid stable-deletion certificate. A visible message's Payload ownership persists, and a query pin preserves already selected output bytes even if a later certificate releases storage ownership. The accepted header, ack/deleted facts, and prefix summaries are retained. No resurrection or false acknowledgement is introduced by cleanup.

The Retention model checks three replicas, applied-prefix receipts, original admission/deletion, a separate-origin duplicate admission, stable certificates, payload omission, and later external delivery. Its early-GC and forget-deletion controls demonstrate why local deletion alone and wholesale tombstone removal are insufficient. The all-member rule is conservative: it can retain deleted bytes during a long disconnection. Earlier reclamation would require the additional atomic deletion-aware transfer design identified in D-03, and is not silently assumed here.

### 7.3 Target objects, pins, and memos

Root tracing retains all current indexes, outstanding source manifests/certificates, pending targets, in-progress work, and the selected latest target caches. A retained closed root retains every stored descendant. Pending operations acquire pins even on cached-object fast paths, so collection cannot repeatedly evict a ready target before its transaction runs. Decoded nodes arriving before parent expansion and partial fragment arrays remain pinned by their live work items.

Unreachable nodes and their Covered/closure/extrema caches may be discarded because no current operation or source obligation depends on them. Later reuse may refetch and reprocess the same immutable set; permanent per-ID flags make that safe. A Covered memo is sound by induction: it is installed only after every target key has acquired its monotone fact, and no subsequent transition removes that fact. Removing a memo only increases future work. Internal IDs and source counters are never reset.

Deleted-message identity facts cannot be discarded merely because all replicas synchronized: an external duplicate may still arrive. Keeping these facts prevents the Stage 1 tombstone-expiry counterexample. Arbitrary lifetime metadata is not claimed to be bounded; storage/cost consequences remain explicit in D-03/D-04.

## 8. Eventual incorporation and convergence

### 8.1 Fixed-work service under continuing updates

Fix an accepted update u, a destination p, and a time after A-07 reachability stabilizes. The source has finitely many earlier own-origin updates before u. While its oldest unconfirmed item for p is fixed, fair offer scheduling repeatedly transmits the same OFFER packet. New user operations append after it, do not replace it, and do not block service to another peer. If receipt never arrives, that fixed offer is transmitted infinitely often; A-07 therefore delivers it repeatedly.

For each still-needed fragment, the client likewise repeats a fixed GET. Repeatedly delivered GETs cause the same fixed DATA response to be sent repeatedly. A-07 eventually delivers that response. There are finitely many chunks per immutable object and finitely many nodes per target DAG. Received bytes and ready dependencies are retained, so each object and its closure eventually complete. Fair local processing runs the associated work items despite continuing arrivals. A fixed still-required tree fetch cannot keep losing its owner ticket before completion; a record ticket can cease needing its bytes only if another complete copy is available or local permanent deletion discharges that need.

Source retention supplies the required header and target for a live ticket. The only permitted missing payload case is one already unnecessary at the destination by the global-deletion proof. Thus availability is proved, rather than assuming that the external system will deliver the message again.

### 8.2 Dependency and acknowledgement progress

Each update has a finite acyclic causal past at its acceptance point. Induct on that past, including earlier own-origin events. Earlier heads eventually incorporate and receive acknowledgement, exposing the next head; dependencies from other origins progress through their own streams. There is no cycle of missing prerequisites because a context contains accepted past updates only. Once dependencies and objects are ready, the local processing task remains ready until it runs or a duplicate has already performed the incorporation.

If a processing receipt is lost, the source keeps offering that same dot. An already-applied receiver replies with the same fixed APPLIED(receiver,origin,n), not its continually changing latest vector. Therefore the fixed-packet fairness premise still applies even while new updates are created. The receipt eventually reaches the source and advances the stream. The same proof applies to certificate streams and their fixed CERT_DONE receipts. Background retirement uses finite captured prefixes and fair rescheduling, so reclamation work cannot indefinitely be overtaken by newer updates.

This establishes CR-02 and SR-01 for every accepted update while new updates continue. It also establishes eventual processing of the selected design's cleanup certificates. The Transfer model checks the fixed-packet argument with loss, duplication effects, disconnection/reconnection, two chunks, receipts, retirement, and unbounded unrelated churn. Its no-retry counterexample satisfies the same channel fairness, showing that fairness alone does not rescue a protocol that stops retransmitting.

### 8.3 Consequences

Every admitted never-deleted message has an acceptance update and a retained complete record at its source. Eventual incorporation delivers it to every replica with its complete record. Since no deletion targets it, it remains visible there (CR-04's liveness clause). If a message is deleted, the protocol still incorporates its acceptance and management effects; it need not force a payload display at every replica.

If logical updates cease, the finite remaining updates eventually incorporate everywhere. The equal-set convergence proof in Section 6 gives equal account queries. If only external/user actions cease, only finitely many incoming IDs can first become visible at each replica, so at most one automatic acknowledgement per such first visibility remains; these also eventually cease and propagate. Device-local Active may remain different. No bounded wall-clock completion time, bound on disconnection duration, or bound on retransmissions is inferred.

## 9. Design constraints, costs, and proof limits

DC-01 and DC-05 are met by the explicitly defined product CRDT, causal delta rules, target semantics, and proofs; no third-party CRDT library stands in for them. DC-02–DC-03 follow because source dots, local effects, queries, and commits require neither global locks nor consensus nor centralized approval/order. All-member receipts delay reclamation only. DC-04 follows from logical counters/contexts and immutable externally supplied message ordering; physical time is used nowhere for correctness.

ER-01–ER-06 have parameterized analytical coverage in D-03/D-04: local/remote/query costs, useful versus actual wire traffic, visible/deleted/metadata storage, repeated-operation and disconnected backlog growth, cleanup conditions, and an equivalent-semantic full-state baseline. Their claims are conditional symbolic bounds, not measurements. Sections 10 and 16.3 also require optimization evaluation; the detailed Stage 4 pack and empirical comparison are still pending. No performance objective is substituted for a mandatory safety rule.

The proof covers the specified algorithm over its primitive contracts. The finite formal models do not jointly model arbitrary-size AVL nodes, byte strings, every network packet, every operation, and unbounded users in one state space. Correspondence is compositional: core effect/oracle checks, packet progress, receipt/certificate retention, graph pin/memo checks, the AVL supplement, and the arguments above. No machine-checked end-to-end refinement theorem or production implementation test is claimed. The verification report identifies which conclusions are Proven in this written sense, Boundedly Checked, Experimentally Observed, or still Unverified for later stages.
