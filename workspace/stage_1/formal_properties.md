# D-02 — Abstract Semantics and Derived Properties

Requirements version: **1.9**. Experiment: **2**. Run: **stage_1_002**. Algorithm revision: **null (no algorithm selected)**. Authorized stage: **1**. Language: English.

## 1. Status and purpose

This document formalizes the supplied Stage 1 English input pack and accompanies D-01, `requirements_analysis.md`. No material specification issue was found. The notation describes permitted business histories and observations. It is not a concrete CRDT construction: the event sets below are semantic witnesses, not required data structures, and no merge function, wire protocol, dependency algorithm, storage representation, or garbage-collection scheme is selected.

The stage obligation is to derive semantics, invariants, safety/liveness properties, and traced proof obligations. An implementation-specific proof is not claimed. In particular, a coherent abstract semantics is not by itself a proof of distributed feasibility or eventual dissemination.

## 2. Mathematical universe and causal history

Let R be the fixed finite replica set, |R| = N >= 2, and C the fixed finite conversation set, |C| = K >= 2. Each conversation c has its fixed other participant B(c). A stable message identifier m names one immutable record

`record(m) = (m, conv(m), sender(m), content(m), order_key(m))`.

Here sender(m) is A or B(conv(m)); `incoming(m)` means sender(m) is B(conv(m)). For each c, `<_c` denotes the stable total message order provided by the external system. No integer-key, consecutive-key, creation-time, or causal-order assumption is made. An ordering key is never a specification of a management target set. [A-01–A-04, A-10–A-11]

Let E be the logical updates accepted in a valid history. Each update has its own stable identity, originating event, conversation, fixed effect, and abstract causal relations. The effect kinds used for specification are:

| Kind | Fixed semantic data | Source |
|---|---|---|
| Admission | One immutable message identifier m and its associated record identity | FR-01–FR-02, SR-06 |
| Acknowledgement | Conversation c and target set T of incoming identifiers; provenance is opening or automatic acknowledgement | FR-03, CR-06 |
| Deletion | Conversation c and fixed target T; provenance is individual deletion or history clearing | FR-04–FR-05, SR-02–SR-03 |
| Reminder setting | Conversation c and setting update identity | FR-06, SR-05 |
| Reminder clearing | Conversation c and the causal relation identifying the settings it follows | FR-07, SR-05 |

These effect kinds do not prescribe event encoding or software interfaces. A business event may have multiple logical effects, for example an admission and its required automatic acknowledgement. Closing or changing only local active status is not itself a replicated update. Redundant/empty effects need not imply extra storage; if accepted as logical updates, their identity, causal relations, and incorporation obligations still apply. Distinct external acceptances of the same m may be distinct admission updates but never create distinct messages. [Sections 2.4, 4; CR-08]

Write `e ≺ f` for strict causal precedence and `e || f` when neither precedes the other. The relation is the transitive closure of the supplied causal rules:

- distinct local logical updates accepted in order at one replica;
- incorporation of e at a replica before it accepts a new local update f;
- a visibility-producing update preceding any fresh automatic acknowledgement it triggers, even when both are exposed in one transition.

This relation is acyclic, is fixed for an accepted update, crosses conversation boundaries when these rules do, and does not arise from packet receipt or physical timestamps. Retransmission preserves it. An abstract update can precede another through a chain without the latter's origin holding an explicit copy of every predecessor. [Section 4, A-10, CR-01, CR-09]

At each observable point, I_r is the set of logical update identities whose effects replica r has incorporated, explicitly or through equivalent summary information. I_r is a specification history, not a mandated physical log. It grows monotonically in the abstract even when a representation is compacted. Mere packet receipt does not add to I_r. The specification does not mandate that I_r be causally closed: a design may enforce dependency order or support effects out of order. In either case it must preserve all relevant original causal relations. A packet containing several complete updates can contribute several members to I_r. [Section 4, FR-09, CR-02, CR-09, CR-12]

## 3. Abstract observations

For a replica r, derive the following semantic sets from I_r. All references to event targets use their immutable original targets.

```
Accepted_r = { m | an admission update for m is in I_r }
Deleted_r  = { m | a deletion update d in I_r has m in target(d) }
Ack_r      = { m | an acknowledgement a in I_r has m in target(a) }

Visible_r(c) = { m in Accepted_r | conv(m) = c and m not in Deleted_r }

EffectiveSettings_r(c) = {
    s in I_r | s is a setting for c and
    there is no clearing q for c in I_r with s ≺ q
}

Reminder_r(c) = active iff EffectiveSettings_r(c) is nonempty
Unread_r(c) = | { m in Visible_r(c) | incoming(m) and m not in Ack_r } |
History_r(c) = [ record(m) for m in Visible_r(c), sorted by <_c ]
```

An equivalent summary counts as incorporating the covered logical effects; it must support these same observations and future behavior. Remembering that a deletion or acknowledgement targets m does not by itself mean that m's admission has been incorporated. The sets can therefore contain acknowledgement/deletion targets whose admissions are not yet in I_r. A design that instead incorporates predecessor admission effects in a combined transition must account for those effects as incorporated too.

Every element of History_r(c) must have its complete immutable record actually available locally. The mathematical availability of `record(m)` as a specification symbol does not authorize an implementation to fabricate, omit, or fetch a visible record from the external service later. Acceptance with no complete payload is permitted only if m is already in Deleted_r or enters Deleted_r in the same observable transition. [SR-06, CR-04, FR-08]

Define the observable account state:

```
Account_r = { c ↦ (History_r(c), Unread_r(c), Reminder_r(c)) | c in C }
List_r = { (c, Unread_r(c), Reminder_r(c)) | c in C }
```

The list is an unordered set with exactly one entry for every c, including empty histories. QueryConversation(c) returns Account_r(c); QueryConversationList returns List_r. Queries do not modify state. Comparisons between the queries refer to the same observable state, not calls separated by intervening operations. [FR-08, CR-01]

Separately let `active_r` be either one c in C or none. It is device-local and is excluded from Account_r. Valid observable states additionally satisfy:

`active_r = c  =>  Unread_r(c) = 0`.

Initially I_r is empty and active_r is none for every r, so every history is empty, every unread count is zero, and every reminder is inactive. No other initial state is assumed. [FR-03, CR-07, A-11]

## 4. Abstract transition obligations

### 4.1 Originating operations and fixed targets

In this table, unprimed values describe the state immediately before the originating operation's logical transition. All effects and associated active changes are exposed atomically. Local acceptance and local application occur in that transition; an accepted logical update's causal predecessors are fixed there. [FR-09]

| Business event | Preconditions and original target | Required observable effect |
|---|---|---|
| Receive incoming m | Complete valid external record provided locally | Incorporate an admission for the same immutable m; its visibility follows Accepted/Deleted, with the automatic-acknowledgement rule below. |
| Record successful outgoing m, including optional external delivery to another device | Complete valid outgoing record supplied according to the input model | Same admission semantics; outgoing m never contributes to unread. |
| OpenConversation(c) | c is a specified conversation; T = {m in Visible_r(c) : incoming(m)} | Set active_r to c and acknowledge exactly T. History and reminders are unchanged; unread for c is zero. The previously active conversation loses only local active status. |
| CloseConversation(c) | The user leaves active conversation c | Set active_r to none. No account-state change occurs from closing itself. |
| DeleteMessage(c,m) | m in Visible_r(c) | Add deletion effect with T = {m}; preserve every other message's acknowledgement and visibility. |
| ClearHistory(c) | T = Visible_r(c), including both senders and already acknowledged messages | Add one atomic deletion effect for exactly T; history becomes empty locally at this transition. |
| SetReminder(c) | Reminder_r(c) is inactive | Accept a new setting s for c; reminder becomes active. |
| ClearReminder(c) | Reminder_r(c) is active | Accept a clearing q for c that cancels every setting s for c satisfying s ≺ q; no concurrent setting is cancelled by q. |
| Either query | Specified conversation, when applicable | Return the section 3 observation without state changes. |

DeleteMessage's local precondition does not restrict a remote receiver to already visible targets. ClearHistory and opening do not recompute their targets on any receiver. Reminder preconditions are also checked only at origin. A clear can validly have no remaining visible effect at a receiver that already deleted every target. [FR-09, SR-02]

All currently incorporated effective settings at the origin of a local reminder clear precede that new clear; thus the clear deactivates the local reminder. Settings that precede the clear only through a transitive causal chain are also cancelled if/when incorporated. Reordered incorporation cannot turn a cancelled setting back into an effective one. A concurrent setting can become effective later, which is explicitly permitted rather than a failure of the earlier clear. [SR-05]

### 4.2 Automatic acknowledgement and atomic visibility

Consider a transition incorporating an external admission or one or more complete remote updates, with a fixed active conversation c during that transition. First consider the candidate account effect of those complete updates, including any acknowledgements and deletions already supplied with them. Define

`NewVisible(c) = Visible_candidate(c) \ Visible_before(c)`.

For every incoming m in NewVisible(c), either an applied acknowledgement already covers m in the candidate state, or the replica produces a fresh local acknowledgement effect targeting m. These generated effects and the triggering effects must be observable together. For each newly produced acknowledgement a and its triggering visibility update v, `v ≺ a`. Grouping multiple triggered targets into an effect is an unspecified granularity choice; it must preserve exact authorized targets, required causality, and atomicity. This is a predicate on legal transitions, not a processing algorithm. [FR-03, FR-09]

If no conversation is active, no acknowledgement is generated on the basis of active status. If a different conversation is active, incoming messages in c do not acquire acknowledgements on that basis. An already acknowledged newly visible message needs no extra acknowledgement. Outgoing messages and messages remaining deleted have no automatic-acknowledgement requirement. Duplicate delivery that changes no visibility introduces no new visibility trigger. An old opening never has its target extended. [FR-03, SR-02, CR-06]

Opening is itself the explicit acknowledgement transition in section 4.1. A visibility transition before a close/switch uses the old active status; one after it uses the new status. Any implementation batching such business events must preserve the specified before-state targets and causal relations at their logical boundaries, as well as the observable atomicity requirements. No relative order is inferred merely from network packet arrival. [Section 3.2, FR-03, FR-09]

When admission and deletion of m are incorporated in one transition, with m invisible both before and after it, m does not become visible and no automatic acknowledgement is required. When an admission is exposed earlier, its automatic acknowledgement cannot be postponed until a later deletion. Different legal incorporation boundaries may therefore produce different fresh acknowledgement updates. Convergence compares the resulting complete update sets, not just the original packets. [CR-01, CR-09]

### 4.3 Incorporating remote effects

A remote transition adds only complete original logical effects, possibly several at once, and any fresh acknowledgements required by section 4.2. A single bulk effect cannot be partially visible. The receiver does not re-run the business operation against its own targets or user preconditions. An update whose prerequisites or required visible payloads are unavailable may be received without being incorporated; a future design must specify and prove how it eventually resolves that state. Queries during such buffering still observe a valid state. [FR-09, CR-09]

Remote acknowledgement effects do not open or close conversations. Remote deletions and reminders do not change active status. Connection-state changes alone do not modify active status or account state; any newly incorporated synchronization effects have their own transitions. [FR-03, SR-01, SR-04]

## 5. Invariants and safety properties

The following statements apply to every reachable observable state, including intermediate synchronization states, rather than only converged results.

| ID | Invariant or safety property | Trace |
|---|---|---|
| I-01 | A visible identifier occurs once across all histories, in its record's unique conversation; repeated admissions do not multiply it. | A-02–A-04, SR-06, CR-03, CR-08 |
| I-02 | Visibility is exactly accepted minus deleted, and each visible record is complete, immutable, and locally available. | FR-01–FR-02, FR-08, SR-06, CR-04 |
| I-03 | Deletion effects persist abstractly: Deleted_r only grows, so an identifier once deleted can never be visible there again. | FR-04–FR-05, CR-05, CR-12 |
| I-04 | Ack_r only grows and contains only incoming identifiers targeted by valid FR-03 acknowledgements; there is no inference of acknowledgement from deletion, display order, or reminder state. | FR-03, SR-02, CR-06 |
| I-05 | Unread is the exact nonnegative cardinality in section 3; outgoing, deleted, and acknowledged messages contribute zero. | CR-07, SR-06 |
| I-06 | At most one conversation is locally active; every visible incoming message in it is acknowledged at every observable point. | FR-03, FR-09, CR-07 |
| I-07 | Original target membership is immutable and conversation-local. A remote update never acquires extra targets from receiver state. | FR-03–FR-05, FR-09, SR-02, CR-13 |
| I-08 | Every applied logical update has its whole effect; observation cannot split a bulk update or its required fresh automatic acknowledgements. | FR-09, CR-07 |
| I-09 | Reminder is active exactly when a setting remains uncancelled by an incorporated causally following clear for that conversation. Concurrent settings survive; delayed predecessors do not escape a previously incorporated cancellation. | FR-06–FR-07, SR-05 |
| I-10 | Reminder operations change neither histories nor acknowledgements/unread; all non-reminder operations leave reminders unchanged. Deletion changes unread only by removing visible incoming messages. | SR-04, FR-04 |
| I-11 | Visible history follows the supplied total order, independent of arrival, acknowledgement, or deletion order; list summaries and per-conversation queries agree at the same state. | FR-08, CR-11 |
| I-12 | An effect targeting c cannot change another conversation's account state. Switching away changes only the old conversation's local active status. Cross-conversation causal edges do not expand effect scope. | A-02, CR-13 |
| I-13 | Accepted update identity, effect, and causality are preserved; summary replacement must preserve future behavior as well as current observations. | CR-01, CR-08, CR-12 |
| I-14 | An admission exposed without a complete payload must already be deleted or become deleted in that same transition; metadata receipt is not visible acceptance. | SR-06, FR-08, FR-09, CR-04 |

Derived distinctions matter: Accepted_r, Deleted_r, and Ack_r are monotone as semantic facts, but history length and unread count are not. Unread can increase on unacknowledged incoming visibility and decrease on acknowledgements or deletions. A reminder can switch in either direction. Ordering keys need not be prefixes of a known history. No invariant requires equal states at replicas that have incorporated different updates.

### 5.1 Strong convergence and continuation equivalence

For replicas r and s, suppose their incorporated sets are equal, including identities, effects, record identities, and abstract causal relations. Each section 3 expression then has equal inputs, so:

`I_r = I_s  =>  Account_r = Account_s and List_r = List_s`.

This is a direct abstract derivation of CR-01. The available complete payloads for visible identifiers agree because records are immutable and availability is mandatory. Local active status does not appear in the equations. It restricts legal transitions and can generate new acknowledgement updates; those updates must be counted before applying the equality premise.

If both replicas subsequently incorporate the same valid logical updates with the same causal relations, including any fresh acknowledgements, the same argument applies at each corresponding point. Having the same account output today but different hidden suppression/cancellation information is not sufficient: a future valid delayed admission or setting can distinguish such representations. Any compact representation must preserve this continuation behavior. [CR-01, CR-05, CR-08]

### 5.2 Duplicates, order independence, and sequential behavior

Reincorporating one logical identity does not change the semantic set I_r. It therefore cannot change its current account output or its behavior under the same subsequent updates. Distinct admission identities for m still contribute only the one member m to Accepted_r. Re-delivering a visible or deleted admission creates no new visibility trigger and hence no duplicate-driven automatic acknowledgement requirement. [SR-06, CR-08]

Permuting packet delivery cannot change section 3 results once the same effects and causal relations are incorporated. This does not require immediate out-of-order application: buffering is allowed, but dependency enforcement and progress must be justified. Different automatic acknowledgements generated under different visibility boundaries change the comparison's update set and must not be omitted from it. [CR-01, CR-09]

With no concurrent updates, each origin's preconditions and targets produce exactly the functional effects in section 4.1. A local reminder clear follows all incorporated effective settings, so it cancels them; a later valid setting activates the reminder again. Open followed by close retains the opening acknowledgement; a later unacknowledged incoming visibility while inactive increases unread. These sequential properties do not justify reconstructing remote snapshots using the receiver's later state. [CR-10]

### 5.3 Bulk equivalence and safety induction

For one fixed T in one conversation, a single deletion with target T and a collection of effective singleton deletions with union T contribute the same Deleted set, holding other deletion effects fixed. Thus they have the same final visibility. This is exactly SR-03; it is not an assertion of equal intermediate states, update identities, causality, work, or cost. The bulk case must remain atomic even if its internal transmission is fragmented.

At the abstract level, the initial state satisfies I-01–I-14. A permitted transition incorporates whole fixed effects, preserves immutable identity and payload availability, and uses the section 3 observations. An opening covers all incoming pre-state visibility, and automatic acknowledgement covers every incoming visibility addition while active. Existing active incoming messages remain acknowledged by monotonicity. Deletion can only remove visibility; closing removes the active constraint without reversing acknowledgement. The reminder equation enforces exactly causal cancellation, and each effect is scoped to its conversation. These facts establish closure of the stated abstract invariants under permitted transitions. A design must still prove that all of its concrete transitions refine such transitions; specifying legal behavior does not prove an implementation implements it.

## 6. Local progress and conditional liveness

Let `AcceptedUpdate(e)` mean an originating event has accepted e. Let `Incorporated(r,e)` include equivalent summary information. Temporal `eventually P` means P holds after finitely many subsequent steps, with no uniform real-time deadline.

| ID | Required progress property | Assumptions and trace |
|---|---|---|
| L-01 | Each locally valid management operation and query, and acceptance of a complete valid external record already supplied locally, completes after finite local computation, with its full effect visible before successful return. | A-12, FR-09; no remote acknowledgement or partition healing is a completion precondition. |
| L-02 | For every accepted logical update e and every replica r, eventually Incorporated(r,e), even when further valid updates continue indefinitely. This includes automatic acknowledgements, both directions of message admission, deletions, and reminder effects. | A-07–A-09, CR-02, CR-12, SR-01, SR-06 |
| L-03 | If admitted m is never targeted by any accepted deletion in the history, then for every r it eventually is visible with its complete record. It stays visible thereafter in that history. | A-04, A-07–A-09, SR-06, CR-04 |
| L-04 | After an effective deletion targeting m is accepted, every replica eventually suppresses m permanently, possibly before ever exposing it. After an acknowledgement of incoming m is accepted, every replica eventually acknowledges it permanently. | L-02, CR-05–CR-06, SR-01 |
| L-05 | If new logical updates cease, including automatic acknowledgements, then after continued synchronization all replicas eventually have the same Account and List. The final visible histories contain exactly the admitted messages never targeted by an accepted deletion. | A-01, A-07–A-09, CR-01–CR-02, CR-04 |

L-02 is per-update progress, not simply convergence when idle. A future design must show that each pending update and required payload receives service, obtains delivery over the allowed communication paths, and eventually satisfies any processing dependencies. Fairness of continuously enabled processing is not a proof that an update remains enabled or is never starved by queue management. If dependencies are required, they must have a well-founded causal basis and eventual availability.

A-07's network promise concerns a fixed packet sent infinitely often between reachable endpoints. A proof relying only on transmissions whose content changes forever does not establish that any one update is delivered. Relays do not remove the need to establish eventual progress along usable paths. No stronger delivery, bandwidth, latency, or topology assumption is silently added here.

For L-05, once acceptance ceases after a finite history prefix, there are finitely many accepted updates and finitely many replicas. L-02 provides an eventual incorporation point for each pair; their finite maximum yields a common suffix with all effects incorporated. CR-01 then yields equal queries, with visibility given by Accepted minus Deleted. No fixed convergence deadline follows. Continued acceptance admits L-02 per update without requiring that all replicas ever share one global current state simultaneously.

In a finite workload, visibility-triggered acknowledgement need not create an endless cascade of new effects: visibility of a given identifier at a given replica can arise at most once before its permanent deletion, acknowledgements cannot create visibility, and duplicate admissions cannot create an extra visible instance. The number and grouping of generated effects are still design matters; no exact operation-count bound is claimed without choosing granularity.

## 7. Derived proof obligations for a later concrete design

This register is a Stage 1 derivation, not a list of unfinished Stage 1 tasks. No algorithm revision exists to discharge these obligations against. A future design must identify its revision and provide the associated evidence; an independent reviewer determines acceptance.

| ID | Obligation and required argument | Requirements and present coverage |
|---|---|---|
| PO-01 | Define a refinement from concrete states, metadata, and accepted events to the section 2–4 semantics, including initial conditions and logical identities. Prove every observable implementation transition refines a permitted abstract transition. | A-01–A-04, A-11, FR-01–FR-09, CR-10; abstract model provided here. |
| PO-02 | Show accurate fixed causal relations for local updates, remote observation, transitive chains, and automatic acknowledgements within an atomic visibility transition, without physical-clock assumptions. Explain cross-conversation causality without cross-conversation effects. | Section 4, A-10, SR-05, CR-01, CR-09, CR-13, DC-04; D-01 H-08–H-09. |
| PO-03 | Establish message-level idempotence across independently accepted duplicates, immutable records, unique membership, ordering, and exact local payload availability. | FR-01–FR-02, FR-08, SR-06, CR-03–CR-04, CR-08, CR-11; H-04–H-05. |
| PO-04 | Establish exact opening and clearing snapshots, singleton deletion validity, remote use of original targets, whole-target atomicity, and final clear/delete visibility equivalence. | FR-03–FR-05, FR-09, SR-02–SR-03, CR-05; H-04, H-06–H-07, H-10. |
| PO-05 | Prove acknowledgement provenance and permanence, active unread zero, same-transition automatic acknowledgement on external and sync visibility, switch/close boundaries, and no acknowledgement extension to unseen targets. | FR-03, FR-09, SR-02, CR-06–CR-07, CR-13; H-01–H-03, H-11–H-12. |
| PO-06 | Prove permanent suppression even when delete precedes admission, independent redeliveries continue, and records or metadata have been compacted. Deletion must not remove another message's acknowledgement effect. | FR-04, SR-06, CR-04–CR-05, CR-08, CR-12; H-05–H-07, H-10–H-12. |
| PO-07 | Prove causal reminder cancellation for arbitrarily many settings and clears, transitive dependencies, clear-before-setting incorporation, concurrent survival, valid local preconditions, and reminder independence. | FR-06–FR-07, SR-04–SR-05, CR-09–CR-10; H-08–H-09. |
| PO-08 | Prove query/list agreement, complete stable histories, pure queries, and conversation isolation under arbitrary interleavings and packets containing multiple conversations. | FR-08, CR-03–CR-04, CR-07, CR-11, CR-13; H-03–H-04, H-09–H-10, H-13. |
| PO-09 | Prove strong convergence, duplicate and delivery-order safety, and continuation equivalence, including any locally generated acknowledgements and abstract causal relations. Explain enforcement if incorporation order is constrained. | CR-01, CR-08–CR-09, CR-12, DC-01, DC-05; abstract extensional argument in section 5. |
| PO-10 | Prove local completion and atomic exposure for all operations at finite local state/target size, including while disconnected. No completion may require remote acknowledgements, distributed consensus, synchronized barriers, or central management approval. | A-05–A-06, A-12, FR-09, DC-02–DC-04; H-06, H-12. |
| PO-11 | Provide an actual dissemination, retransmission, relay, and scheduling progress argument under A-07, for every update even under continued traffic. Establish eventual resolution of buffering and dependencies. | A-07–A-09, CR-02, CR-09, CR-12, SR-01; H-07, H-12–H-13; L-02. |
| PO-12 | Establish retention and eventual transfer of complete admitted non-deleted records without external re-fetch; state precisely when deleted payloads may be omitted. Prove that payload removal cannot strand an undeleted message or expose an incomplete one. | A-04, A-09, SR-06, CR-04, ER-03; H-07, H-11–H-12; L-03. |
| PO-13 | Prove each summary/compaction rule preserves identity, targets, causal cancellations, acknowledgement/deletion permanence, future behavior, and dissemination progress across arbitrarily long and repeated disconnections. Alternatively explain why safe removal cannot be guaranteed. | A-06, A-09, CR-01–CR-02, CR-05–CR-06, CR-08, CR-12, ER-04–ER-05; H-05, H-08–H-09, H-12. |
| PO-14 | Define complexity parameters and analyze local/query/remote work, initial/incremental/reconnection communication, payload/metadata/protocol/retransmission bytes, storage classes, repeated-operation growth, and a semantics-equivalent baseline. Distinguish worst-case, amortized, and workload-dependent claims. | ER-01–ER-06, Section 10; parameter coverage in D-01 section 6. |

The proofs must quantify over arbitrary finite N and K satisfying the assumptions and over all valid histories, not only the examples. The case set must include causal chains, duplicates of logical updates and of message admissions, reordered packets and incorporation, overlapping bulk operations, both message directions, multiple conversations, repeated disconnection, and three-or-more replicas. Finite examples alone cannot discharge universal safety or unbounded liveness.

## 8. Verification evidence and limits

Evidence label: **requirements 1.9 / experiment 2 / run stage_1_002 / algorithm revision null**.

- Manual derivation checked the empty initial state, monotonic effect facts, exact unread equation, active-state closure, reminder cancellation equation, query projections, equal-input convergence implication, duplicate identities, and final bulk visibility equivalence. The abstract arguments and their premises are recorded in sections 3–6.
- D-01 H-01–H-13 were manually evaluated against these equations. In particular: H-01 yields unread zero after seven acknowledgements; H-02 yields two; H-04 retains only z unread; H-06 atomically removes all four targets; H-08 retains s1 until a causal clear; H-10 retains e and f with unread zero. These are symbolic calculations, not executable test output.
- The supplied input already explicitly resolves active status versus replicated acknowledgements, exact observed target sets, causal precedence of automatic acknowledgements, full remote bulk atomicity, and duplicate message admission. No conditional reinterpretation or new restrictive environmental assumption is used in the formal properties.
- Actual file read-back used `$stage1Utf8 = [System.Text.UTF8Encoding]::new($false, $true)` and `$stage1Text = $stage1Utf8.GetString([System.IO.File]::ReadAllBytes($stage1Path))` in a PowerShell loop over only `requirements_analysis.md` and `formal_properties.md` at their specified Stage 1 paths. Result: exit code 0; both decoded successfully as UTF-8 and returned the expected titles and requirements/run/algorithm labels. This is a file-persistence check, not formal or implementation verification.
- No concrete algorithm, runnable model, proof assistant, simulator, benchmark, or model checker was produced or run. No implementation correctness, performance bound, or eventual-delivery experiment is claimed. PO-01–PO-14 record the required future design arguments rather than reporting them as proven.

The required Stage 1 formalization and obligation derivation are complete. There are no unresolved Stage 1 obligations or material blockers in this analysis.
