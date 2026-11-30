# D-05 — Correctness Argument

Requirements **1.9**; experiment **2**; run **stage_3_001**; algorithm revision **stage_2_001**. Stage **3** only.

## 1. Claim, basis, and evidence boundary

This is a mathematical argument about the approved Stage 2 specification and pseudocode, under A-01–A-12. It is not a proof of a deployed implementation, a proof-assistant certificate, or a claim that finite model checking establishes an unbounded theorem. The approved Stage 1 semantics are unchanged. No valid counterexample requiring an algorithm change was found in construction review or the completed checks reported in `verification_report.md`.

The replicated state consists of immutable event map E and complete immutable record map P. Device-local state is active, the sequence allocator, and cached causal knowledge K; transport state includes fragments, queues, and receipts. For this proof, I(r)=domain(E at r). The abstract account state is exactly the Stage 1 accepted/deleted/acknowledged/reminder projection of I(r). An admission in I(r) witnesses acceptance; a complete record in P is retained for every such admission. A received packet or Ready entry is not in I(r) until publication. Definitions and event schemas are in Stage 2; the essential equations and arguments are repeated here so this proof is independently reviewable with the approved files.

Evidence category **Proven** below means the stated mathematical argument establishes the property of that pseudocode under its explicitly stated primitives and assumptions. **Boundedly Checked** refers only to the completed TLA+ checks and their documented bounds. The model abstracts packet fragmentation, receipt scheduling, and low-level storage; these are addressed by the proofs below, not silently treated as checked code.

## 2. Inductive representation and causal invariants

### P-01 — Identity, retained effects, and complete records

Initially E and P are empty. Emit allocates (self,seq+1), increments seq without wraparound, and never reuses a dot. AddEvent either finds the same immutable event already present or inserts the new complete event; an ADMIT additionally inserts its complete immutable record. A-03 makes all records under one message ID equal; A-08 and the unique origin allocator make all values under one event dot equal. Copies of a logical update therefore have exactly the same identity and effect. E and P only extend. Transport cleanup never removes either map. By induction, every admission in E has a complete record in P and every accepted logical effect remains represented forever.

The visible identifier set is `Accepted - Deleted`, filtered by its immutable conversation. A set cannot contain two instances of the same message ID even if several admission dots refer to it. A visible record's sender/conversation are fixed by A-02–A-04. This establishes CR-03, the safety and payload portions of CR-04, SR-06 identity/availability, and the preservation premise of CR-12. No record without a complete payload is admitted by this revision; the optional deleted-payload exception in SR-06 is simply unused.

### P-02 — Vector contexts represent exact causal history

Let Past(e) denote the transitive causal predecessor set of accepted event e, rather than the set of locally incorporated effects. Each origin's accepted events form an initial sequence of consecutive dots. An event n at origin r follows all dots (r,1)..(r,n-1). An incorporated remote event communicates its context, whose component s denotes the largest predecessor dot at origin s. Transitivity makes all smaller dots of that origin predecessors too, whether or not their effects have arrived.

Induct on originating acceptances and remote incorporations. Initially every vector is zero. At incorporation, joining K with stamp(e) adds precisely e and its causal predecessors to the knowledge represented by K, without adding missing effects to E. At local acceptance, the current K represents all incorporated events and their predecessors, including all prior local events. Capturing that vector as context and allocating the next origin sequence therefore gives exactly:

`x precedes y iff x.sequence <= y.context[x.origin]`.

There is no spurious order between concurrent events. A remote context cannot know an unallocated future event at this replica in a valid history; hence K[self]=seq remains invariant. K is a causal-knowledge maximum, not an incorporation frontier. Merely receiving bytes or a protocol receipt never changes K. The TLA+ model independently tracks transitive predecessor sets (`past`) and checks this equivalence as CausalExact; it also checks K's max-cache invariant.

For an automatic acknowledgement, the triggering admission is first added to the transaction draft and K is updated. Emit then captures K for the acknowledgement, so the trigger causally precedes it. These are two distinct accepted logical effects in one observable transition, as required by Section 4 and FR-03/FR-09. Causal chains may cross conversations; that changes the knowledge captured by a later clear, not the scope of earlier effects.

### P-03 — Legal publication and original targets

Each local operation runs on one published pre-state in a serialized local executor. Preconditions and target sets are computed there. A draft shares only immutable values with the old root; new maps/vectors and active changes remain private until Publish. A full remote event is reconstructed before it enters Ready, and is applied in one such draft. Thus queries cannot observe a partial bulk target, an uncommitted active switch, or an admission before its required acknowledgement. A received event's targets and context are never recomputed or revalidated as a user operation at the receiver.

The identity and contents of a bulk event are immutable. Fragment arrival is not publication, so having only some of its target bytes cannot affect account queries. Several internal processing steps do not imply several visible effects. Empty open/clear targets have the specified empty account effect; an empty opening changes only active and allocates no replicated event. This establishes the atomicity, original-target, and origin-only precondition portions of FR-09 and SR-02.

## 3. Application invariants and operation refinement

### P-04 — Deletion, acknowledgement, and unread

Define D(c) as the union of target sets of incorporated DELETE_ONE/DELETE_ALL events for c, and A(c) as the union of targets of incorporated ACK_OPEN/ACK_AUTO events. Both unions only grow by P-01. Once m enters D(c), every later query excludes it even after duplicate admissions or independent external acceptance of the same message. D(c) can be recorded before m's admission and remains effective afterwards. Hence CR-05 holds without a dependency-delivery assumption.

An identifier enters A(c) exactly through a valid originating FR-03 acknowledgement event. Opening targets exactly the pre-state visible incoming set. Automatic acknowledgement targets the newly visible incoming message while its conversation is active, only if not already covered. Neither deletion, display order, packet receipt, reminder state, nor outgoing admission creates acknowledgement. The event persists, even when its message is deleted. This proves CR-06 provenance, iff correctness, and permanence.

The query's unread value is the cardinality of `(Visible(c) intersect Incoming) minus A(c)`. It is an exact nonnegative integer and counts neither outgoing nor deleted nor acknowledged IDs. Different admissions of one ID contribute at most one element. DeleteMessage preserves other messages' visibility and acknowledgement state; deletion reduces unread only by removing targets from visible incoming IDs. This proves CR-07 accuracy and FR-04's exclusion of collateral effects.

### P-05 — Active-conversation invariant

Initially no conversation is active. Opening c acknowledges all visible incoming IDs in c and publishes active=c together with that event; if the incoming set is empty the invariant already holds. Switching uses the same rule, changing the old conversation's active status without altering its account data. Closing makes active=none and leaves all account effects intact.

Assume active c has zero unread before a transition. An existing visible incoming message remains acknowledged because A(c) never shrinks. The only operation that can introduce new visibility is an admission of one ID. If it remains deleted, there is no new visibility. Otherwise, if incoming and in active c, AutoAckIfNeeded either finds an existing acknowledgement or adds a fresh one before publication. If already visible, it is already covered by the induction hypothesis. Outgoing messages do not count. Reminder and deletion operations cannot create unacknowledged visibility. Therefore active-conversation unread zero holds at every observable state, for both external and synchronization admissions.

A queued admission processed after closing sees active=none and does not auto-acknowledge on the basis of the old opening. Packet receipt before close does not alter this order. Disconnection/reconnection does not mutate active. This establishes FR-03, CR-07's active clause, and both established examples EX-02a/EX-02b without changing an earlier opening's targets.

### P-06 — Reminder semantics

A setting s is effective exactly if it is incorporated and there is no incorporated clear q for the same conversation with `s.sequence <= q.context[s.origin]`. By P-02 this is precisely SR-05's causal cancellation criterion. A clear arriving before a setting retains the context that cancels that setting when it arrives. A concurrent setting fails the comparison and survives. A locally valid clear follows all effective settings already incorporated at that origin, so it deactivates the local flag; a new concurrent setting arriving later may reactivate it as required. A local set follows earlier incorporated clears and has a fresh dot beyond them, so it becomes effective.

Transitive observation is included: if s in C1 precedes t in C2 and t is incorporated before a local C1 clear q, then q cancels s even if s's effect is not yet incorporated at q's origin. The predicate filters both s and q to C1. Neither operation alters accepted messages, deletion, acknowledgement, or active status. Conversely those operations do not change the reminder predicate. This proves FR-06–FR-07 and SR-04–SR-05.

### P-07 — Ordering, queries, and isolation

History is the set of accepted nondeleted IDs in the conversation, mapped to their complete immutable records and sorted by the external stable total order. That order need not agree with creation, delivery, or causal order. No target computation uses an order-key prefix. QueryConversationList computes the same unread/reminder functions for all K known conversations at one published root; it includes empty histories. Queries neither publish state nor change active. Thus FR-08 and CR-11 hold.

Every event's targets belong to its one conversation at origin. A receiver retains those exact targets. Reminder cancellation filters by conversation; an admission's record determines its fixed conversation. The only fresh event a remote admission can trigger is an acknowledgement in that admission's conversation. Global contexts are knowledge, not an instruction to incorporate every predecessor. Thus a single event cannot change another conversation's account state. Opening C2 while C1 is active changes C1's local active status only. These observations prove CR-13 for arbitrary interleavings and multi-conversation communications, not only pairwise cases.

### P-08 — Sequential correctness and bulk equivalence

Without concurrent events, each local precondition and effect is exactly the transition just analyzed: admission extends accepted IDs; opening covers its incoming snapshot; close changes active alone; singleton deletion removes its one visible ID; clear removes its whole visible snapshot; set activates; clear cancels causal prior settings. Remote application retains the origin effect, so sequential histories remain correct even with delayed network delivery. This establishes CR-10.

For a fixed target T, one clear contributes T to D(c). Effective singleton deletions of each m in T contribute the same union. Holding other effects fixed, the final visible set is identical. This proves SR-03 only for final visibility, not equal intermediate states or costs: the bulk event is indivisible while separate user deletions may expose intermediate histories.

## 4. CRDT convergence and duplicate/order safety

### P-09 — Join algebra and strong convergence

Compatible immutable maps are partially ordered by extension. Their union is the least upper bound: it extends both inputs and is contained in any common extension. Map union is associative, commutative, and idempotent; all state changes are inflationary. P-01 ensures compatibility and payload completeness. The account query projection depends only on incorporated events, immutable message records, and original causal relations. Equal incorporated event sets therefore produce equal full histories, unread counts, reminders, and conversation-list summaries. The same argument applies after any equal subsequent set of valid logical updates. This proves CR-01 and the mathematical CRDT basis of DC-01.

The complete handler can generate a new local acknowledgement after joining a remote event. Device-local active status may cause different new event sets. It is incorrect to demand equality based only on equal delivered packets or to call this device-dependent generation a pure binary join. CR-01 compares the complete update sets including those fresh acknowledgements; the account projection excludes active itself.

### P-10 — Duplicate and delivery-order safety

AddEvent's same-dot case changes no account data, K, or active and emits no new event. Subsequent processing from the same incorporated set is therefore equivalent, satisfying CR-08's continuation condition. Independent external acceptance emits a new dot but references the same m, so set-based visibility/unread remain idempotent by message ID (SR-06). Once a message is deleted it cannot become newly visible again and cannot retrigger automatic acknowledgement through a replay.

Union and the projection do not depend on packet ordering. A complete clear/acknowledgement may precede a target's admission, and a causal clear may precede its setting, without loss of effect. Fragment reordering is hidden until complete decode; duplicate fragments do not duplicate events. There is no missing-causal-dependency wait in this algorithm. These facts establish CR-09. If different incorporation boundaries produce different fresh acknowledgements, they are different logical update sets and are compared as such, not omitted from the convergence premise.

## 5. Local completion and dissemination progress

### P-11 — Local finite completion

For any finite state, maps, targets, records, and integer encodings are finite under A-12. Copies, folds, sorting, counter arithmetic, local durable publication, and response processing terminate after finite local work. No local handler contains a network wait. The dispatcher processes one finite item per class in a repeated cycle; a local FIFO request has finitely many predecessors at enqueue time. New arrivals cannot pass it, and each cycle finishes after finite processing. Thus every locally valid queued operation or query eventually receives and finishes its local turn, even during disconnection. Preconditions are checked at that turn, as FR-09 requires, not promised at enqueue time.

Only local serialization is used. There is no global lock/barrier, distributed consensus, central management authority, correctness dependence on physical clocks, or maximum-delay parameter. This proves FR-09's completion portion and DC-02–DC-04; DC-05 is satisfied by the explicit state, algebra, and transitions rather than an unexplained library invocation.

### P-12 — Per-event eventual incorporation, including ongoing traffic

Fix one accepted event e and a destination v. Its origin retains e and the complete record needed to encode it forever. Its encoded bytes and finite fragment count are fixed. If Confirmed[v] contains e, a receipt was received from v only after durable full incorporation; thus the desired progress already occurred. Otherwise each data round begun after acceptance includes each fragment for v. Each round is a fixed finite snapshot, so ongoing new events cannot extend it. Finite round construction and dispatcher fairness make each round finish; alternating receipt/data service prevents receipt backlog from starving data.

If v never incorporates e, the origin sends every fixed fragment to v infinitely often. A-07 eventually supplies reachability directly or through relays. Its fair-loss promise for a fixed packet then delivers each fixed fragment infinitely often, hence at least once after finite time. FIFO packet service eventually processes each one. Since there are finitely many fragments, Ready eventually holds the complete event. The application FIFO has finitely many predecessors and no causal-dependency gate, so it publishes e after finite further processing, a contradiction. This proves CR-02 for each event under continued updates, including locally generated automatic acknowledgements. It does not assume that network packets just arrive or that the external messaging system retains history.

The model's weak fairness on whole-event Deliver and Apply is justified by this fragment/retry/queue argument; it is not claimed as a direct encoding of raw packet fairness. Direct/relay reachability is precisely A-07's endpoint premise. Repeated disruptions before eventual healing preserve local state; safety is independent of when healing occurs. If A-07 does not hold, this eventual claim does not apply, as the negative fairness control demonstrates.

If a receipt is lost, the still-unconfirmed sender continues transmitting DATA. Once the receiver has incorporated e, subsequent DATA arrivals schedule the same receipt bytes. FIFO receipt service either delivers one or makes infinitely many attempts, so A-07 eventually delivers one. Coalescing duplicate pending receipts does not prevent eventual repeated attempts: each queued attempt is removed after service and a later DATA can enqueue it again. Receipt termination is an efficiency property, not a prerequisite for incorporation.

### P-13 — Payload liveness, quiescence, and accepted-operation preservation

For an admitted message never targeted by an accepted deletion, at least one full ADMIT remains at its origin. P-12 disseminates it everywhere and P-01 supplies its complete record locally. Its ID never enters D anywhere, so it eventually is visible everywhere and stays visible. Every accepted deletion/acknowledgement/setting/clear is also eventually incorporated. Deletions and acknowledgements are permanent; reminder cancellation is exactly the approved causal supersession. No accepted event is silently discarded. This proves CR-04's liveness, SR-01, SR-06 dissemination responsibility, and CR-12.

If new logical events cease after a finite prefix, there are finitely many event/replica pairs. P-12 gives an eventual incorporation point for each; the maximum of finitely many such points yields a common suffix containing all accepted effects everywhere. P-09 then yields equal observable account states. Final histories contain exactly admitted IDs never targeted by any accepted deletion. This is quiescent convergence, without a time bound. It does not assert identical current states under indefinitely continuing updates.

## 6. Cleanup and retained-data safety

### P-14 — Transport cleanup preserves future behavior

P and E are never removed or mutated, including deleted payloads and cancelled settings. No proof of logical tombstone reclamation is needed because the algorithm performs none. Its unbounded retention is an explicit cost, not an incorrect expiry rule.

A fragment body can be removed only when an identical slot exists, when Ready retains the complete decoded event/record, or when E/P retain the incorporated data. Removing Ready follows Publish; Sources is removed only after its receipts are queued. A delayed duplicate then finds E and can enqueue another receipt. Finished round arrays or tasks confirmed by a durable peer receipt can be removed because the retained event remains reconstructible for all other peers and the confirmed peer never forgets it. Dropping a pending receipt after one send is safe for incorporation because DATA retry recreates it if necessary. Draft/query scratch removal does not remove values retained by the published maps.

Thus each cleanup preserves the abstract account state, future delayed-update behavior, and the progress argument. No claim relies on a TTL, maximal context component, external refetch, or partial peer confirmation. This establishes cleanup safety under A-09, SR-06, CR-01/02/05/06/08/12 and the safety basis relevant to ER-03–ER-05.

## 7. Relation to the model and remaining limits

ChatHistory.tla encodes origin sequence allocation, vector contexts, exact target snapshots, a separate accepted-event map and per-replica incorporated sets, per-replica payload presence, active status, whole-event delivery versus incorporation, duplicates, reorderings, and disconnection/healing. A ghost transitive predecessor set supplies an independent oracle for context and reminder correctness. Every model Publish corresponds to one approved observable transition including its fresh automatic acknowledgement.

The arbitrary Apply choice over Ready overapproximates the concrete FIFO order for safety; weak fairness supplies the concrete finite-service progress consequence. Loss/delay are represented by postponing deliveries and stuttering, with eventual delivery under the proven fairness abstraction. Partial fragments, codec parsing, actual receipt queues, integer overflow at a fixed machine word size, storage failures, and concrete relay route selection are not directly checked. Counters are unbounded in the approved algorithm; the finite model bounds workload and reserves space for mandatory automatic effects. The scripted configurations are selected histories, not exhaustive exploration of all three-replica operation sequences.

No proof assistant or executable implementation was run. An actual implementation's memory, serializer, scheduler, and local storage correctness remain outside these pseudocode-level claims. The complete efficiency evaluation is a later-stage responsibility; its absence is not hidden by labelling a complexity claim Proven here. There is no unresolved mandatory **Stage 3** proof obligation identified for the specified algorithm at its stated abstraction level. Model scope limits and implementation responsibilities are explicit in the evidence report for later consolidation.

## 8. Verification notes

Evidence label: **requirements 1.9 / experiment 2 / run stage_3_001 / algorithm stage_2_001**. The proof arguments above were reviewed against the approved Stage 2 pseudocode and Stage 1 obligations. Actual TLC commands, tool versions, completed bounds, initial modeling errors, and negative-control traces are recorded in `verification_report.md` and the retained raw output files. Those outputs, rather than a shell exit code alone, determine the reported bounded results.
