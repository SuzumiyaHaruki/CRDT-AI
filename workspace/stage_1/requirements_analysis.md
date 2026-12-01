# D-01 — Requirements Analysis

## 1. Status and scope of this submission

This is the Stage 1 semantic review submission for the supplied `input.md`, Sections 1–14, 18, and 20–21. It defines the required behavior before algorithm selection. The companion [D-02](formal_properties.md) gives a mathematical reference semantics, invariants, proof obligations, and verification targets.

**Finding:** No material inconsistency, missing business decision, or unrealizable requirement has been identified within the stated model. No specification change or additional environmental assumption is proposed. There are no pending human decisions. The subtleties below are resolved by existing requirements; their resolutions must be preserved in later design and verification.

The evidence at this stage is semantic derivation and explicit execution analysis, not an implemented algorithm, a model-checking result, or a performance measurement. The complete package remains provisional under Section 18. Algorithm construction, executable verification, and optimization are assigned to later input packs; Sections 15, 16, and 19 are not supplied in this pack, so their detailed requirements are not invented here.

## 2. Semantic boundaries

### 2.1 Account, device, and environment

The replicated domain is one account's data for a fixed set of at least two conversations on a fixed set of at least two initialized replicas. A conversation includes incoming and outgoing immutable messages, their account-wide acknowledgement and deletion facts, and an independent reminder. The other participant's state is outside the domain. A deletion changes A's logical history, not the other participant's history or the external messaging system (Sections 2 and 4; A-01–A-04).

Each device has its own active conversation, initially none, with at most one active at a time. Opening, closing, and switching update this local control state. That state does not replicate and does not participate in the CR-01 equality test. Acknowledgements produced because of that state do replicate. Connectivity changes alone do not open or close a conversation (FR-03, A-11).

The external system supplies the immutable record and stable total ordering relation, and handles the first successful send or delivery. After admission, the synchronization algorithm owns replication responsibility. It cannot rely on later external redelivery or a server copy of the record. Optional external delivery of outgoing messages to additional devices follows the same identity and retention rules (FR-01–FR-02, SR-06).

Reconnection with retained state is required. New membership, first-login state transfer, permanent storage loss, and crash recovery are intentionally excluded. ER-02 still requires analysis of the first synchronization among the already initialized replicas; it does not add first-login initialization to scope. Logical garbage collection is in scope even though physical erasure and device cache management are not (Sections 2.2–2.3, ER-02–ER-05).

### 2.2 Observation and atomicity

An observable account state consists of all conversation queries and the conversation list. Every safety rule applies between all logical transitions, including during synchronization. Target sets and local preconditions are fixed from the originating pre-state. A successful local operation exposes its entire effect before returning, without remote acknowledgement (Section 3.2, FR-09).

A remote update carries the original effect. It is not a fresh invocation against the receiver's state. Whole updates may be staged or buffered and multiple complete updates may be committed together. A bulk clear cannot expose deletion of only part of its target set. An incoming message first made visible in the locally active conversation must appear already acknowledged in that same observable transition (FR-03, FR-09).

Packet receipt, incorporation, message acceptance, and complete-record availability are distinct events or facts. Receiving part of a payload does not justify exposing a visible placeholder. An accepted message may lack its full local record only when a deletion is already effective or is applied in the same transition (SR-06, CR-04).

## 3. Required abstract behavior

For each replica, the account state can be understood through accumulated facts: accepted message IDs, acknowledgement targets, deletion targets, reminder-setting identities, and reminder clears with their causal scope. The complete record for every visible ID is locally available. These are specification-level facts, not a commitment to physical sets, logs, tombstones, or any CRDT category. D-02 defines their projection from incorporated updates.

| Event | Origin guard and fixed target | Required effect and boundaries |
|---|---|---|
| Receive incoming / accept successfully sent outgoing record | Complete valid immutable record already supplied locally | Accept by message ID; expose exactly when not deleted; keep the complete visible record. Incoming data triggers automatic acknowledgement if locally active; outgoing data never contributes to unread count. Repeated acceptance does not multiply messages. FR-01–FR-02, SR-06. |
| OpenConversation(c) | Any specified conversation; target is every incoming message visible in c in the pre-state, including already acknowledged messages | Set the local active conversation to c; acknowledge exactly that target; preserve history and reminder. Previously active conversation loses only its local active status. Reopening c is allowed. FR-03, SR-02, CR-13. |
| CloseConversation(c) | c is locally active | Set local active conversation to none; leave every replicated query result unchanged. A packet buffered before closing is governed by active status when it is incorporated, not when received. FR-03, FR-09. |
| Automatic acknowledgement | Incoming messages become visible while their conversation is locally active | Acknowledge newly visible incoming messages within the same observable transition. A new local acknowledgement effect is required for each not already covered, possibly grouping targets. It causally follows the visibility-producing update. It neither extends an earlier opening target nor reexecutes a remote opening. FR-03, Section 4. |
| DeleteMessage(c, m) | m belongs to c and is locally visible | Permanently delete exactly m; preserve acknowledgement facts and all other message identities. The unread count falls by one exactly when m was an unacknowledged incoming message. FR-04, CR-05–CR-07. |
| ClearHistory(c) | Any specified conversation; target is its entire pre-state visible history, including both senders | Permanently delete exactly that fixed target in one atomic transition. Empty targets are valid. No future-message or ordering-key threshold is implied. FR-05, SR-02–SR-03. |
| SetReminder(c) | Reminder locally inactive | Create a setting effect with its own identity; activate the reminder without changing history, acknowledgements, or unread count. FR-06, SR-04–SR-05. |
| ClearReminder(c) | Reminder locally active | Cancel all setting effects for c that causally precede this clear, including already cancelled settings. Concurrent settings survive; later settings survive. Immediately after a valid local clear the reminder is inactive; a subsequently incorporated concurrent setting may activate it again. FR-07, SR-05. |
| QueryConversation(c) | c is specified | Return complete visible records in the supplied stable total order, exact unread count, and reminder state. No state change. FR-08, CR-04, CR-07, CR-11. |
| QueryConversationList() | None | Return exactly K unordered summaries, including empty conversations, each matching the conversation query at the same state. No state change. FR-08. |

An empty clear, a reopen that changes no account facts, and a close may have a neutral replicated effect. The abstract semantics can represent such events with neutral markers to preserve local event order. Concrete encoding, batching, or elision is a technical choice: any logical update that is accepted still falls under CR-02 and CR-12, directly or through an equivalent summary. No design may synchronize the active-conversation value as account state. No API behavior for invalid user invocations is prescribed; valid histories respect the stated preconditions.

## 4. Semantic review findings and rejected interpretations

The following are resolved interpretations of existing text, not requests for approval.

| ID | Question or failure mode | Resolution and consequence |
|---|---|---|
| F-01 | Can unread be a replicated counter or an order-key frontier? A device opens after seeing key 90 but has never seen incoming key 10. | Key 10 remains unread if it first becomes visible after closing. Acknowledgement is membership in applied, exact-target effects, not an order prefix or arithmetic reset. A counter may be a derived index only if it maintains this semantics. SR-02, CR-06–CR-07. |
| F-02 | Does clear remove all messages currently present at the receiver, or all messages created earlier? | Neither criterion defines its scope. Only the origin's fixed visible target set is deleted. An old but unseen message and a concurrent new message both survive if untargeted. FR-05, SR-02. |
| F-03 | Does a duplicate acceptance create a new life for a deleted message? | Message identity is global and immutable independently of acceptance-event identity or causality. Every later external delivery or synchronization admission of that ID stays invisible after deletion. An ordinary remove-by-observed-admission-tag set is insufficient without extra protection. SR-06, CR-03–CR-05. |
| F-04 | Can an acknowledgement or deletion arrive before the message admission it depends on? | Network arrival can. A design may safely apply complete target facts before admission, or buffer for dependencies. If it applies them early, later acceptance must respect them. If it buffers, it must establish progress. Neither arbitrary network ordering nor implicit causal delivery may be assumed. CR-06, CR-09, A-06–A-07. |
| F-05 | Can a reminder be a last-writer-wins Boolean? | No, in general. A concurrent clear must preserve a new setting, regardless of physical timestamp or arrival order. Clearing targets the causal past of setting effects in that conversation. Distinct settings must remain distinguishable abstractly. SR-05, DC-04. |
| F-06 | Is a reminder clear limited to settings directly received by its origin? | Its scope is all causally preceding settings. With noncausal incorporation, a setting can be a transitive predecessor through another update without having been individually applied at the origin. The design must retain sufficient transitive causal information or enforce a suitable incorporation order. Sections 4 and 7, SR-05, CR-09. |
| F-07 | Do local active states contradict strong convergence? | No. Same incorporated-update set includes generated automatic acknowledgements. Two replicas with different active states may generate different update sets; CR-01 does not compare those sets as if equal. Once sets and causal relations match, the query projection is independent of active state. FR-03, CR-01, CR-07. |
| F-08 | Must every permutation of user calls and packet arrivals produce the same result? | No. Changing when an open or clear occurs changes its target set, and changing visibility while active can generate acknowledgements. CR-09 compares the same fixed updates and causal relations, including generated effects. It does not erase the business significance of these different histories. CR-01, CR-09, FR-09. |
| F-09 | Can clear be transmitted or computed incrementally? | Yes internally, but partial effects cannot be queried. A complete update must be atomically incorporated, with any triggered acknowledgement. Individual deletes are equivalent only in final visibility for a fixed target set. FR-09, SR-03. |
| F-10 | Does global receipt of a deletion permit forgetting every fact about it? | Not by itself. The external system can deliver the same ID again after every device has incorporated the deletion. Erasing all rejection information would resurrect it. Deletion summaries must remain effective for all allowed future inputs. CR-05, SR-06, ER-05. |
| F-11 | Can deletion permit dropping payloads before every replica has seen them? | Potentially, if lagging replicas can accept the message as deleted, obtain all necessary management and causal information, and never expose it without a record. A deletion is not a reason to silently lose the admission update or deadlock its dependents. Exact safe conditions need a protocol proof. SR-06, CR-02, CR-04, ER-03–ER-05. |
| F-12 | Does fair delivery imply progress for arbitrary anti-entropy? | No. A-07 guarantees delivery for a fixed packet retransmitted infinitely often, not for a stream of continually replaced snapshots. Scheduling, retransmission of stable work, dependency acquisition, and receiver processing must be shown to serve every old update under continuing writes. CR-02, A-07. |
| F-13 | Are clock bounds, permanent connections, or external payload retrieval needed? | None are supplied or added. Local computation and retained information must suffice while offline; liveness uses eventual reachability and fairness. An algorithm that needs stronger assumptions must request a specification change. A-04–A-12, DC-02–DC-04, Section 20. |
| F-14 | Is clearing unread an acknowledgement of messages deleted before opening? | No. Opening targets visible incoming messages only. Deletion removes an item from the unread calculation but does not acknowledge it or reverse an existing acknowledgement. FR-03–FR-05, CR-06–CR-07. |
| F-15 | Do supplied ordering keys establish management causality? | No. The supplied stable total order orders visible messages only. It need not be dense, and it does not describe what a replica observed. Management causality is defined by local acceptance and incorporation. A-04, A-10, SR-02, CR-11. |

These findings establish feasibility at the abstract level: immutable message identity, permanent target-specific facts, and causal cancellation can coexist. They do not prove that any particular dissemination or compaction algorithm meets the requirements.

## 5. Interaction histories and expected results

### 5.1 Notation and comparison discipline

Use replicas R1, R2, and R3; conversations C and D; incoming messages i, j, and k; and outgoing message o. Message records have fixed valid senders and conversation membership. `x -> y` means causal precedence, and `x || y` means concurrency. Unless specified, conversations are closed, replicas eventually synchronize all relevant updates, and there are no other relevant events. Every local invocation below satisfies its precondition at its origin.

Expected converged states include automatic acknowledgements generated by the history. A prefix observation means a state after a complete logical transition, not the middle of payload reception. For histories with reordered causal arrivals, both safe early incorporation and correctly progressing dependency buffering are permitted implementations.

### 5.2 Execution coverage

| ID | History | Required observation or result |
|---|---|---|
| H-01 | R1 alone receives i in C and accepts a successful outgoing o in D. No external system ever delivers either record again. | Both complete records eventually reach R2 and R3. Each appears once in its own conversation. C has unread 1 and D unread 0. Tests SR-06 without an external archive. |
| H-02 | R1 and R2 independently accept the same incoming i while partitioned. Their acceptance updates are distinct and concurrent; deliveries and synchronization packets are duplicated. | One visible i per replica and at most one unread contribution. Both logical acceptance effects are preserved or summarized. |
| H-03 | R1 accepts then deletes i. R2 independently accepts i without knowing the deletion; its admission is concurrent with the delete. After convergence, the external system redelivers i again. | i stays invisible once deletion is applied, including after the later fresh acceptance event. Tests identity-based permanent deletion. |
| H-04 | R1 clears visible i and o in C while R2 accepts j in C. | i and o are deleted; j survives. C unread depends only on surviving incoming acknowledgements. D is unchanged. Extends EX-01 to both directions. |
| H-05 | R1 sees and clears or opens incoming i with key 90, then closes C. Incoming j with key 10 was never visible to R1 and is delivered later. | The clear does not delete j; the open does not acknowledge j. j is ordered before any surviving key-90 item and counts as unread. |
| H-06 | R1 opens C with five incoming messages. R2 later receives two more that synchronize to R1 while C is still active. | R1 never exposes a nonzero unread count in active C. Its new acknowledgement effects propagate so all seven are acknowledged. EX-02a. |
| H-07 | Same initial opening, but R1 closes before the two new messages become visible there; no other device opens C. | The original five stay acknowledged, and the other two remain unread. Packet arrival before close with incorporation after close has the same result. EX-02b. |
| H-08 | R1 opens C, goes offline without closing, and accepts incoming i and outgoing o there. It later reconnects. | C remains active; i is acknowledged atomically and o adds no unread contribution. Both records and the acknowledgement propagate. Connectivity alone changes no query result. |
| H-09 | R1 switches from C to D. Afterwards incoming i first becomes visible in C and incoming j first becomes visible in D. | i remains unread absent another acknowledgement; j is automatically acknowledged. Switching itself changes no replicated C data. |
| H-10 | R1 acknowledges i, then deletes it. R2 receives the acknowledgement and deletion packets before the admission packet, in either order. | If early incorporation is supported, facts survive without a visible record; later acceptance cannot expose i. If dependencies are buffered, no partial effect leaks and eventual application is required. |
| H-11 | R1 and R2 both have unacknowledged i. R1 opens C while R2 deletes i, concurrently. | i ends deleted and acknowledged abstractly; unread is zero. Deletion neither substitutes for nor removes the acknowledgement. |
| H-12 | R1 opens C, then clears it while leaving it active. R2 later admits untargeted j, which becomes visible at R1. | j survives the clear and receives a new automatic acknowledgement at R1. An empty history does not close the conversation. |
| H-13 | R1 opens C, then closes it. R2, whose active conversation is D, incorporates R1's opening and closing effects and later receives a new message in C. | R2 stays active in D. The new C message is not automatically acknowledged merely because it learned R1's open. |
| H-14 | An incoming i becomes visible at two active replicas before either receives the other's acknowledgement. | Both may generate distinct acknowledgements. After union of effects, i is acknowledged once as a fact; no negative unread count or extra visible instance is possible. |
| H-15 | R1 clears a fixed target {i, j, o}; R2 receives its representation in fragments. A query is scheduled after every internal step. | Queries show the full pre-clear history until one atomic incorporation removes the whole target. No prefix deletion is visible. |
| H-16 | Compare a clear of {i, j, o} with effective individual deletes of those same IDs; preserve other updates and eventual target effects. | Final visibility matches. Intermediate observations and costs need not match; sequential individual deletes are not an atomic implementation of the clear. |
| H-17 | With C's reminder inactive at both devices, R1 and R2 set it concurrently. R1 clears after observing only its own setting. | R2's concurrent setting survives. A later valid clear after incorporating both settings makes the reminder inactive everywhere. |
| H-18 | Start with a common setting s0. R1 clears s0 then sets s1; R2 clears while still observing s0. | s1 and R2's clear are concurrent; s1 survives. A later clear observing s1 cancels it. Message and unread data do not change. EX-03. |
| H-19 | R1 sets s and later clears it. R3 receives clear-before-set packets, plus duplicates of both. | If the clear is incorporated early, s must already be cancelled when incorporated. With buffering, apply in a legal order. After both effects, the reminder is inactive and replay cannot reactivate s. |
| H-20 | R1 has setting s0 active. R2 independently sets s1 in C and then emits an update u for D. R1 incorporates u without s1, if permitted, and clears C using s0 for its local precondition. | Since s1 -> u -> clear, s1 is cancelled too, even though not individually incorporated at R1. u changes no C query by itself. A causal-buffering design prevents the missing-ancestor prefix instead. |
| H-21 | While disconnected, R1 clears C, R2 opens D, and R3 toggles C's reminder through valid local states; messages in both directions arrive in both conversations. Repeat disconnection and synchronization, including stale replays. | Each fixed target and setting identity retains its effect. C deletions do not delete D data; D acknowledgements do not affect C unread. Every accepted update eventually incorporates under A-07. |
| H-22 | R1's reminder is active with unread 0 and empty history. It receives outgoing o, opens and closes C, clears C, and later receives incoming i while closed. | Reminder remains active throughout. Unread is 1 after i unless separately acknowledged; all message-management events preserve the reminder. |
| H-23 | Incorporate the same fixed admission, acknowledgement, deletion, setting, and clearing updates with duplicates in different permitted orders on closed replicas. Include equal message IDs with distinct admission IDs. | When incorporated sets and causal relations match, all histories, counts, reminders, and summaries match. This comparison includes overwritten and neutral effects. |
| H-24 | R1 admits i; R2 stays disconnected for an arbitrarily long finite interval. R1 deletes i and compacts. After reconnect, R2 receives only metadata or later receives an external full copy of i. | Compaction must preserve eventual logical incorporation and deletion. i cannot resurrect. This remains true even if every replica had acknowledged the deletion before external redelivery. |
| H-25 | R1 opens an empty C, repeats open, clears empty C, then closes. R2 queries all summaries throughout. | Valid empty/redundant actions do not fabricate messages or acknowledgements to unseen IDs. There are always exactly K summaries. Local active changes do not replicate. |
| H-26 | R1, R2, and R3 relay data with loss and duplication; new admissions continue. An old admitted message is never deleted. | The old message must eventually become visible with its full record at every replica. Continuously replacing the work item with a larger snapshot is not sufficient proof of service under A-07. |
| H-27 | An active receiver incorporates an admission and its deletion together in one transition; compare with admission in a separate earlier transition. | In the batch, the message is never observable as visible and needs no automatic acknowledgement on that basis. In the separate history, first visibility requires one. Generated update sets differ, so this is not a CR-01 violation. |
| H-28 | On closed R3, accept incoming i, acknowledge it, then accept unacknowledged incoming j; delete acknowledged i, then delete j. | Unread evolves 1, 0, 1, 1, 0. It is neither globally monotone nor the size of a replicated decrement counter. The acknowledgement fact for i remains. |

### 5.3 Counterexamples to plausible shortcuts

1. **Order-key acknowledgement frontier:** Open with only incoming key 90 visible, close, then accept incoming key 10. A rule acknowledging all keys at most 90 falsely acknowledges an unseen message. H-05 witnesses violations of SR-02 and CR-06 even without concurrency at the origin.
2. **Remove only observed admission tags:** R1 admits i under tag a and deletes a while R2 admits the same i under concurrent tag b. Keeping b visible after synchronization violates CR-05. SR-06 makes i's identity, not its acceptance tags, the deletion unit. H-03 supplies the history.
3. **Causal context limited to directly incorporated setting IDs:** In H-20, cancelling only s0 lets s1 survive a clear that causally follows s1. This violates SR-05. Cross-conversation causal information can matter to a later operation without causing a cross-conversation data effect.
4. **Tombstone expiry after global receipt:** Delete i; every replica incorporates the deletion; forget all evidence; receive i externally again. A fresh acceptance exposes i unless some equivalent deletion predicate survives. Neither global receipt nor elapsed time alone proves safe forgetting (H-24).
5. **Fresh-snapshot-only retries:** With continuing writes, transmit a different snapshot each time. The network may drop each snapshot while still satisfying the fixed-packet fairness premise, because no fixed packet was sent infinitely often. A-07 alone then gives no delivery proof. The future protocol must provide a stable retry or another rigorously justified service mechanism (H-26).

## 6. Requirements and verification coverage

The table identifies Stage 1 coverage and later obligations. D-02 property identifiers are stable references for the next packs.

| Requirement group | Stage 1 coverage | Later evidence required |
|---|---|---|
| FR-01–FR-02, SR-06 | Sections 2–3; H-01–H-03, H-08, H-24; P-01–P-04, L-01–L-03 | Durable acceptance rule, full-record transfer/retention, distinct admission identity handling. |
| FR-03 | Sections 2–3; H-06–H-14, H-25, H-27; P-05–P-07, P-14 | Atomic local and remote integration with active-state control and generated acknowledgements. |
| FR-04–FR-05, SR-02–SR-03 | Sections 3–5; H-03–H-05, H-10–H-12, H-15–H-16; P-03–P-05, P-09, P-14 | Exact targets, permanent deletion, atomic bulk incorporation, clear/delete equivalence. |
| FR-06–FR-07, SR-04–SR-05 | Sections 3–5; H-17–H-20, H-22; P-08–P-10 | Causal cancellation representation, valid guards, concurrent setting preservation. |
| FR-08 | Sections 2–3; H-01, H-22–H-25; P-01–P-02, P-06, P-08, P-11 | Ordered complete queries, exact summaries, query purity. |
| FR-09, CR-10 | Sections 2–3; all valid histories, especially H-15 and H-25; P-12–P-14, L-04 | Linearization/refinement argument, finite local processing, sequential agreement. |
| SR-01, CR-02, CR-12 | Sections 2, 4–5; H-01, H-21, H-24, H-26; P-16, L-01–L-03 | Concrete dissemination, fairness, dependency processing, safe retention/compaction. |
| CR-01, CR-08–CR-09 | F-04, F-07–F-08; H-02, H-10, H-14, H-19, H-23, H-27; P-15–P-16 | CRDT laws or equivalent commutation proof and refinement, including duplicates and summaries. |
| CR-03–CR-07, CR-11 | Sections 3–5; P-01–P-07, L-03 | Invariants at every observable transition and complete-record availability. |
| CR-13 | Sections 2–5; H-01, H-09, H-13, H-20–H-22; P-10 | Data projection isolation, switching exception limited to local control, arbitrary interleaving checks. |
| DC-01–DC-05 | Section 7; O-01, O-04–O-07 | Explicit CRDT-based construction and proof; no consensus, central management ordering, physical-clock assumptions, or library-only justification. |
| ER-01–ER-06 and Section 10 objectives | Section 8; E-01–E-06 | Parameterized costs, comparable reference, quantitative evaluation and final-design evidence in later packs. |
| Sections 12–14, 18, 20–21 | This review, findings, histories, D-02 obligations, Section 9 | Human review; preserve decisions, revise evidence with design, and finish stage-specific work as supplied. |

Assumptions are also verification inputs: A-01–A-03 and A-11 fix initialization, identities, and membership; A-04 fixes external records and ordering but not repeated delivery; A-05–A-06 admit independent offline operations and arbitrary packet disorder; A-07 supports conditional progress only; A-08–A-09 permit trusted durable retained effects; A-10 excludes physical-clock correctness; A-12 permits finite local work and finite-state test instances without promising bounded metadata for an unbounded lifetime.

## 7. Technical choices reserved for algorithm construction

No candidate is selected in Stage 1. Established techniques relevant to later comparison include monotone sets of facts, causal contexts, observed-removal treatment of reminder settings, state/delta/operation CRDTs, and durable anti-entropy. Applying them to globally deduplicated message identity, active-device acknowledgement, and atomic fixed-target bulk effects is problem-specific and must be specified explicitly.

| Choice | Required justification; choices that would violate the specification |
|---|---|
| State-, delta-, or operation-based composition | Prove its algebra or commutation and refinement to D-02; naming a CRDT or a library is insufficient. DC-01, DC-05. |
| Causal buffering versus sufficient self-contained effects | Explain dependencies and progress; do not assume FIFO or causal delivery. A transitive causal clear cannot silently become a direct-observation clear. CR-09, SR-05. |
| Update identities, causal summaries, and neutral-event encoding | Preserve retransmission identity, distinct message identity, global causal precedence across conversations, and every accepted effect. Section 4, CR-08, CR-12. |
| Whole-update transaction mechanism | Maintain FR-09 without remote approval, distributed locks, or consensus. Private staging is possible; observable partial updates are not. |
| Topology and retransmission | Fixed membership permits direct or relayed dissemination. Explain fairness for fixed old work under continuing writes. A relay may not become an authority approving local management operations. A-07, DC-02–DC-03. |
| Payload omission and metadata compaction | Provide future-execution equivalence and progress arguments. Do not assume a bounded offline interval, an external archive, physical erasure, or immunity from external duplicates. |
| Query indexes and cached counts | Prove consistency with complete-record queries and exact set cardinalities at every transition. Complexity trade-offs are implementation choices. |

Any proposal that changes exact targets, allows resurrection, makes concurrent reminder clears win over settings, weakens local availability, bounds network delay, or assumes all messages can be fetched externally changes mandatory behavior or assumptions. Such a proposal needs explicit human approval under Section 20. No such proposal is made here.

## 8. Cost-analysis obligations and priorities

Correctness remains mandatory; no performance threshold is supplied. Stage 2 must compare candidates using equivalent application semantics. The working evaluation priorities are incremental synchronization for growing histories, repeated opens and clears, duplicate admissions, and reconnection after prolonged disconnection. A reduction in one category must disclose increases in retained metadata, local processing, or recovery traffic.

Use distinct parameters for replica count N, conversation count K, unique admitted messages M, per-conversation visible messages V_c, total payload bytes B, accepted updates U (including generated acknowledgements and duplicate-admission events), opening target size a, clear target size d, pending work W, and retained metadata H. Specify further parameters for causal-context size, retransmissions, packet overhead, and fragmentation as needed. M and U are not interchangeable.

ER-01 requires local and remote processing plus query costs. ER-02 requires first synchronization, incremental updates, and reconnection, with payload bytes separated from metadata and protocol overhead. With arbitrary finite loss and delay, no uniform finite worst-case total retransmission count or wall-clock completion bound follows from the model; cost formulas must expose retries or explicitly describe a workload assumption. ER-03–ER-05 require separate visible payload, other retained message data, and metadata accounting, including growth while replicas are disconnected. ER-06 requires a stated reference with the same targets, unread semantics, permanent deletion, and reminder conflict rules; a naive counter or timestamp cutoff is not a correct equivalent baseline.

Returning K materialized summaries requires at least proportional output size. Returning full visible records requires at least their output byte volume under a materialized-output accounting model. These are output-size observations, not yet algorithm-specific running-time claims. Arbitrary exact deletion sets with unrestricted future duplicate admissions cannot be forgotten solely because replicas have converged; compression needs a semantic proof, and worst-case metadata need not remain bounded as distinct deleted IDs accumulate.

## 9. Review handoff

D-01 and D-02 complete the assigned initial semantic analysis. There are no material questions requiring a semantic change and no Stage 1 access or resource blocker. Human semantic review is the next prescribed review point, not evidence of final acceptance.

Remaining package obligations are to select and fully specify an algorithm and baseline (Stage 2), discharge refinement, safety, convergence, availability, dissemination, and compaction obligations with the required executable evidence (Stage 3), and complete optimization and final cost/evidence evaluation (Stage 4). Their detailed acceptance requirements will come from the subsequent packs. No proof, model run, benchmark, or constraint-compliance result for an unbuilt design is claimed here.
