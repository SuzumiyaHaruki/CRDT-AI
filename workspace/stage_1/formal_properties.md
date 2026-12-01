# D-02 — Abstract Semantics and Derived Properties

Status: initial Stage 1 verification specification. Source: `input.md`; companion: `requirements_analysis.md` (D-01). This document defines an abstract oracle and proof obligations before selecting a concrete CRDT. Mathematical histories are specification variables; they do not mandate an append-only runtime log, a wire format, or a global coordinator.

## 1. Domains, events, and causal structure

Let `R` be the fixed replica set, `|R| = N >= 2`, and `C` the fixed conversation set, `|C| = K >= 2`. Account A and `peer(c)` are fixed (A-01–A-02). Message identifiers come from an unbounded, never-reused domain. For each admitted identifier `m`, a specification catalogue `record(m)` gives its unique immutable full record, conversation `conv(m)`, sender, content, and supplied ordering information. Let `incoming(m)` mean `sender(m) = peer(conv(m))`. Otherwise the message is outgoing from A. Let `<_c` be the supplied stable strict total order on distinct messages of c; no relation to receipt order, operation causality, physical time, or consecutive keys is assumed (A-03–A-04).

The catalogue is ghost information about records actually admitted in the execution. It is not a service available to replicas for refetch, and it does not discharge any payload-retention obligation. At a finite execution prefix, all accepted events and operation target sets in that prefix are finite (A-12). The definitions impose no global bound on later growth.

Let `U` be the set of accepted logical updates in the prefix. Each update has a stable identity, origin, kind, conversation, arguments/target, and immutable causal past. Abstract kinds are:

| Kind | Abstract information and effect |
|---|---|
| `Admit(c,m)` | Acceptance of identifier m with `conv(m)=c`; distinct admission events may name the same m. |
| `Ack(c,T,source)` | Acknowledgement of exactly the incoming identifiers in T, with source an opening or required automatic acknowledgement. |
| `Delete(c,T,source)` | Permanent deletion of exactly T, from a valid single-message delete or clear. |
| `Set(c)` | One independently identifiable reminder-setting effect. |
| `Reset(c)` | Cancellation of reminder settings for c in this update's causal past. |
| `Neutral(c)` | An event with no new account-state effect, such as closing; any local active-state action belongs only to the origin. |

These are semantic effect components. Section 2.4 permits equivalent splitting, bundling, or summarization, provided atomicity, original targets, causality, and dissemination are preserved. An opening with an empty or redundant target can be represented as an empty/redundant Ack, or equivalent evidence. Close has no replicated active-state assignment. A concrete design must explain how effects with no new account data preserve any necessary causal and incorporation information; the table does not require packets for no-op effects.

Define strict causal precedence `u ≺ v` as the transitive closure of:

1. Distinct local updates accepted in order at the same replica.
2. Incorporation of u at a replica before that replica accepts local v.
3. A visibility-producing update preceding any local automatic acknowledgement it triggers, even within one observable transition.

These are the relations specified in Section 4. Concurrent means neither direction holds. An event's causal past is fixed when accepted; later packet arrival cannot revise it. Incorporating two existing remote updates in an arbitrary order does not itself rewrite their original causal relation. Causal precedence can cross conversation boundaries even though data effects are isolated.

For a reminder reset d, define its semantic cancellation set:

```text
PastSets(d) = { s in U : kind(s)=Set and conversation(s)=conversation(d) and s ≺ d }.
```

This set includes transitive predecessors, not merely setting records currently stored at a receiver. It cannot include concurrent or later settings. A concrete representation may describe it compactly or enforce causal incorporation; knowledge of the mathematical relation is a proof target, not a free implementation oracle.

## 2. Replica state and observable projection

At replica r use these abstract state components:

- `I_r ⊆ U`: logical updates incorporated, explicitly or by equivalent summary evidence.
- `P_r`: partial mapping from message identifier to a locally available complete immutable record.
- `a_r ∈ C ∪ {none}`: device-local active conversation.

The abstract history `I_r` is monotone even if a concrete representation is compacted. A refinement mapping must explain which historical effects remain represented. A network receive buffer is not `I_r`. Arbitrary subsets need not be reachable: a design may enforce causal closure, payload readiness, or complete-update assembly before incorporation (CR-09).

Define projections from the incorporated effects:

```text
B_r       = { m : an Admit(_,m) update is in I_r }
D_r       = union { T : Delete(_,T,_) is in I_r }
H_r       = union { T : Ack(_,T,_) is in I_r }
S_r(c)    = { s in I_r : kind(s)=Set and conversation(s)=c }
Canceled_r(c)
          = union { PastSets(d) : d in I_r, kind(d)=Reset, conversation(d)=c }
Live_r(c) = S_r(c) \ Canceled_r(c)
V_r(c)    = { m in B_r : conv(m)=c and m not in D_r }
Unread_r(c)
          = |{ m in V_r(c) : incoming(m) and m not in H_r }|
Reminder_r(c) = (Live_r(c) is nonempty)
History_r(c)  = [ P_r(m) for m in V_r(c), sorted by <_c ]
```

`B_r` denotes accepted identifiers; it does not count admission events. `D_r` and `H_r` can contain identifiers not yet in `B_r` if the design permits such out-of-order incorporation. A delete or acknowledgement does not by itself add to `B_r`; a summary may also represent an admission, but must explicitly have that equivalent meaning. No false positive identifiers may be introduced by summaries.

In every observable state, `m in V_r(c)` implies `P_r(m)=record(m)`. Entries for invisible messages may be retained or safely omitted. The ghost catalogue is never substituted for a missing local `P_r(m)` in a query. Reminder cancellation can be known before the relevant setting is incorporated; the later setting is already cancelled if it belongs to `Canceled_r(c)`.

The account observation is

```text
Obs_r = { c -> (History_r(c), Unread_r(c), Reminder_r(c)) : c in C }.
```

The conversation-list query is the unordered set of `(c, Unread_r(c), Reminder_r(c))` for every c. It is not restricted to nonempty histories. `a_r` is excluded from `Obs_r` but constrains reachable states through `a_r=c => Unread_r(c)=0` (CR-01, CR-07).

Initially `U`, every `I_r`, `B_r`, `D_r`, `H_r`, and `P_r` are empty, all reminders are inactive, and `a_r=none`. All K known conversations still occur in queries (A-11).

## 3. Transition rules

### 3.1 Common transition discipline

Every local invocation checks its stated precondition and snapshots targets from the immediately preceding state. It accepts and applies its local effect atomically; its full observable effect and any required automatic acknowledgement precede successful completion. No network acknowledgement is a precondition for that completion. Local activity changes are in the same atomic transition (Section 3.2; FR-09).

Every remote incorporation uses the original kind, target, identity, and causal relations. It never re-evaluates the user precondition or recomputes a target from the receiving history. It can apply a batch of complete updates, but cannot expose a prefix of a single update's target set. Assembly/buffering steps that do not yet apply an update do not change the account observation. A required payload must be available at the boundary unless a covering deletion has already applied or applies in that transition (SR-06).

The following “base” and “completion” phases are conceptual parts of one logical transition. No query can run between them. They specify a refinement boundary, not an assumption of hardware multiword atomicity.

### 3.2 External message acceptance

For an incoming valid complete m supplied to r, ReceiveMessage accepts an `Admit(conv(m),m)` effect and durably establishes acceptance. SendMessage does the same for an outgoing m after the external service has accepted the send and supplied the complete record. Optional delivery of an outgoing record to another replica has the same identity-preserving admission effect. All are subject to automatic acknowledgement below (FR-01–FR-02; SR-06).

Unless m is already deleted locally, the complete record must be available in `P_r` at completion. If m is deleted, admission cannot make it visible, and retaining the supplied full record is not required beyond what other obligations need. A duplicate external delivery may have a different event identity and causal history, but contributes only the same identifier to `B_r`. Coalescing event evidence requires preserving its causal and replication obligations; it cannot erase the original identity-level deletion or acknowledgement.

### 3.3 Local management operations

All expressions in the target/precondition column refer to the pre-transition state.

| Operation | Precondition and fixed target | Atomic effect |
|---|---|---|
| OpenConversation(c) | c is a specified conversation; `T={m in V_r(c): incoming(m)}`. No active-status precondition. | Set `a_r=c`; apply `Ack(c,T,open)`. The previous active conversation loses local active status. History and reminders stay unchanged. Already acknowledged members of T need no new information beyond an equivalent effect. |
| CloseConversation(c) | `a_r=c`. | Set `a_r=none`. Account projection unchanged. No inverse acknowledgement. |
| DeleteMessage(c,m) | `m in V_r(c)`. Target `{m}`. | Apply `Delete(c,{m},single)`. Leave every acknowledgement and every other message's visibility unchanged. |
| ClearHistory(c) | c specified. `T=V_r(c)`, possibly empty. | Apply `Delete(c,T,clear)` as one complete effect. Includes incoming, outgoing, and acknowledged visible messages. |
| SetReminder(c) | `Live_r(c)` empty. | Accept fresh setting effect s and incorporate it. It cannot be in the causal past of an earlier reset, so the local reminder becomes active. |
| ClearReminder(c) | `Live_r(c)` nonempty. | Accept and incorporate d of kind Reset(c). It cancels `PastSets(d)`. Every setting already incorporated at r precedes d, so local `Live_r(c)` becomes empty at completion. Concurrent settings elsewhere may reactivate it when later incorporated. |
| QueryConversation(c) | c specified. | Return `(History_r(c),Unread_r(c),Reminder_r(c))`; change neither account nor local active state. |
| QueryConversationList() | None beyond the initialized account. | Return exactly the K summaries defined above; no state change. |

These rules assume valid invocations. No rejection code or behavior for an invalid user invocation is specified or required. A local management operation changes only its targeted conversation's account data; switching has the allowed local-active-status consequence for the previous conversation (CR-13).

### 3.4 Automatic acknowledgement on visibility

Let `V_before(c)` be the visible identifiers before a transition. Apply its complete base effect(s) conceptually to obtain candidate sets `V_base(c)`, `H_base`, and candidate active state `a_base`. For the active conversation c, set

```text
NewIncoming = { m in V_base(c) \ V_before(c) : incoming(m) }
NeedAck     = NewIncoming \ H_base.
```

If `a_base=c` and `NeedAck` is nonempty, produce and apply new local acknowledgement effect(s) covering exactly those newly visible, uncovered incoming messages before exposing the boundary state. Each visibility-producing update causally precedes the acknowledgement it triggers. Previously incorporated local knowledge is also in the generated effect's causal past. The design must define any finer grouping and internal causal order consistently with Section 4; the effect cannot be attributed retrospectively to an earlier opening.

If `a_base=none`, there is no visibility-triggered acknowledgement. An applied acknowledgement in the same batch or an existing acknowledgement suffices; no extra effect is required. Repeated admission of an already visible identifier does not create new visibility. If the candidate state includes a covering deletion, m never becomes visible at the boundary and requires no automatic acknowledgement on that basis. These rules cover external and remote admission alike (FR-03, FR-09).

Open additionally acknowledges its pre-state target even though those messages are not newly visible. Close does not trigger acknowledgement of a message incorporated only after close. A remote opening's Ack effect never opens a conversation at the receiver. Synchronization and connectivity changes by themselves do not change `a_r`.

### 3.5 Reception, processing, and compaction

Network transmission, duplication, loss, buffering, and retry do not alone constitute incorporation. A complete remote admission, deletion, acknowledgement, or reminder effect is incorporated according to the preceding rules. If its prerequisites are not available, a design may buffer it but must eventually resolve the prerequisites under A-07. Local operations cannot be forced to wait for those remote prerequisites.

Compaction is an internal transition whose abstraction preserves historical effects and all future required behavior. It must maintain complete locally visible records and enough retained/disseminable evidence for pending obligations. Immediate equality of current queries is necessary but not sufficient: future delayed packets, fresh duplicate external admission, reminder settings, and reconnection must also behave correctly. No specific garbage-collection algorithm is supplied here.

## 4. Derived safety properties

The safety properties below hold at every reachable observable boundary without network-progress assumptions. Class S means safety. Class A denotes finite local availability/termination, a local liveness obligation independent of network progress; Class L in Section 6 denotes liveness conditional on network progress. Cost obligations are separate in Section 7. Properties are targets for the later algorithm, not reports of executed verification.

| ID / class | Formal requirement or invariant | Source | Verification method and relevant histories |
|---|---|---|---|
| P-01 / S | `V_r(c)` are pairwise disjoint across c; each identifier occurs once; its record, sender, and membership agree with the immutable catalogue. Multiple admissions have one projection. | A-02–A-04; FR-01–FR-02; SR-06; CR-03 | Type and induction proof on admission/projection; exhaustive distinct-event/same-ID cases. H-01, H-05–H-06, H-21. |
| P-02 / S | `m in V_r(c) <=> m in B_r and conv(m)=c and m not in D_r`; each visible m has complete local `P_r(m)=record(m)`. No ghost or recordless visible message. | FR-08; SR-06; CR-04 | Refinement invariant on every local, remote, batch, payload-removal step; inspect boundary states, not just convergence. H-07–H-08, H-21, H-23–H-24. |
| P-03 / S | If `m in D_r` at any boundary, it remains in the abstract deletion projection and is invisible at all later boundaries, even after new admission identities. | FR-04–FR-05; SR-06; CR-05 | Monotonic-effect proof; adversarial delayed/independent admissions and reclamation continuations. H-03–H-07, H-24. |
| P-04 / S | `m in H_r` iff a valid FR-03 acknowledgement targeting m has been incorporated. H is monotone; only incoming targets occur. Neither deletion nor close removes an acknowledgement. | FR-03; CR-06 | Provenance and monotonicity induction, including payloadless and absent-target incorporation. H-09, H-12–H-14, H-27. |
| P-05 / S | `Unread_r(c)` equals the specified set cardinality, is nonnegative, is at most the number of visible incoming messages, and equals 0 when `a_r=c`. | FR-03; CR-07 | Derived-count equality; induction through atomic completion; compare materialized indexes to set oracle if used. H-01, H-08–H-11, H-15, H-23, H-27. |
| P-06 / S | Open/Delete/Clear targets equal their origin's pre-state sets and never expand remotely. A logical update's whole effect and any required auto-ack are indivisible in observable traces. | Section 3.2; FR-03–FR-05, FR-09; SR-02 | Capture target snapshots in model; linearization/refinement proof from internal steps; assertions around fragmented bulk delivery. H-02–H-04, H-12, H-15, H-22–H-23. |
| P-07 / S | At most one active conversation per replica; only local open/close/switch changes it. Close preserves all account data; switching changes no replicated data of the previous conversation. | FR-03; CR-13 | Transition frame conditions and local-state model; reconnect and remote-open schedules. H-09–H-12, H-20. |
| P-08 / S | `Reminder_r(c) <=> exists s in I_r: Set(s,c) and not exists d in I_r: Reset(d,c) and s ≺ d`. No other update changes the reminder projection. | FR-06–FR-07; SR-04–SR-05 | Causal-cancellation oracle; transitive and concurrent-setting cases; delayed predecessor and reset-before-set checks. H-16–H-19. |
| P-09 / S | For any update targeted at c, every other conversation's history, unread, and reminder remain unchanged by that update. Reminder effects leave message/acknowledgement data unchanged; other effects leave reminders unchanged. | SR-04; CR-13 | Frame proof and product-state checks, including mixed-conversation batches and causal chains. H-04, H-11, H-19–H-21, H-25. |
| P-10 / S | Every history is exactly `V_r(c)` sorted by `<_c`, with full records. List domain is C; each summary equals the same-state conversation result. Queries are read-only. | FR-08; CR-11 | Query-oracle equality, gaps/reversed arrival order, empty histories, multiple conversations. H-01–H-04, H-20–H-21. |
| P-11 / S | Same incorporated logical updates and causal relations imply equal account observations. Replay is idempotent, including for future continuations; any allowed incorporation order of a fixed update set has the same projection. | CR-01, CR-08–CR-09 | Algebraic projection argument below; concrete join/effect-law proof and permutation/replay checks. Include generated local acknowledgements in the compared set. H-05–H-07, H-14, H-16–H-18, H-23, H-26. |
| P-12 / S | Valid sequential histories refine FR-01–FR-08. For fixed T, a clear and effective individual deletions of all members have the same final visibility. Supersession is only semantic, never silent overwrite loss. | SR-03; CR-10, CR-12 | Operation-by-operation simulation and set-union equality; sequential traces and old-snapshot continuation. H-01, H-04, H-13, H-26. |
| P-13 / A | Every valid local operation/query and acceptance of an already supplied complete valid record finishes after finite local work without waiting for remote acknowledgement. | FR-09; DC-02–DC-03; A-12 | Termination arguments for concrete finite loops/targets, dependency audit, and offline execution tests. Not derivable just from convergence algebra. H-01, H-10, H-21–H-22. |

### 4.1 Projection and convergence argument

For a fixed set of valid immutable updates and causal relations, B, D, and H are set unions of fixed contributions. Setting identities form a set, and each reset contributes the fixed cancellation set `PastSets(d)`. Set union is associative, commutative, and idempotent. Therefore all these projections, and hence visible identifiers, reminders, and unread counts, are functions of `I_r` alone. A-03 and local completeness give identical record values, and A-04 gives identical sorted histories. The list is then identical as well. This proves uniqueness of the abstract observation for a fixed incorporated set, independently of internal representation.

If an update is replayed, union adds nothing. Keeping its suppression/cancellation effect also gives the same projection after any common subsequent valid updates. This is stronger than merely checking that an immediate duplicate packet changes no current query. A concrete compacted representation still owes the same continuation property.

This algebra does not mean arbitrary raw packets can be applied in any order safely. A payloadless admission without deletion is invalid; incomplete bulk effects are invalid; missing causal evidence may require buffering. CR-09 permits a design to enforce such prerequisites but requires their mechanics and progress. It also does not mean two schedules generating different new acknowledgement events must give equal results: P-11 fixes the complete update set.

### 4.2 Active-conversation invariant argument

Initially no conversation is active. Opening c acknowledges all its currently visible incoming messages, so unread becomes zero. If c stays active, each remaining old visible incoming message was already acknowledged by induction; each newly visible incoming message is either already covered or included in `NeedAck` within the same transition. Deletion only removes visible identifiers. Other acknowledgement effects only add coverage; outgoing admission contributes no unread. Reminder operations preserve the count. Closing removes the active constraint without reversing acknowledgements, and switching applies the opening argument to the new conversation. Thus the abstract rules preserve `a_r=c => Unread_r(c)=0` at all boundaries.

### 4.3 Reminder local effects and concurrency argument

When a local set s is accepted, it cannot causally precede any reset already in that replica's incorporated past: doing so would create a causal cycle. The precondition says there is no live old setting; adding s makes the reminder active. When a local clear d is accepted, every incorporated setting at its origin causally precedes d, so d cancels every currently live setting and the local reminder becomes inactive. A concurrent setting absent there is not cancelled and may later make the reminder active. A causally preceding setting delayed at a receiver remains cancelled even when it arrives after d. This is precisely SR-05, without a physical clock or an arbitrary total-order winner.

### 4.4 Deletion, clear equivalence, and local effect preservation

Deletion projection only grows. Every later admission consults that projection, so deletion prevents resurrection even across different admission-event identities. For fixed T, `D union T = D union (union { {m} : m in T })`; thus clear has the same final visibility as effective individual deletions. This does not license intermediate states during a clear or guarantee identical costs or generated acknowledgements across arbitrary different schedules.

Monotone historical effects explain legitimate supersession: an acknowledged message remains acknowledged even when hidden; an admitted message may be removed from visibility by deletion; a setting may cease to be live after a causally later reset. None requires erasing the accepted update's abstract effect. An implementation that overwrites local state with a stale remote snapshot lacks this preservation argument.

## 5. Concrete design proof obligations

Stage 2 must give implementable rules and a refinement mapping into this model; later verification must establish the following obligations. This list separates a semantic oracle from a feasible algorithm.

| ID | Obligation and required argument | Main requirements |
|---|---|---|
| O-01 | Initialization and representation: explain each stored field, exact identifier/record mapping, and how concrete state represents incorporated effects and local active status. Prove initial invariants. | A-11; CR-03–CR-04; DC-05 |
| O-02 | Local transition refinement: show valid preconditions, pre-state target capture, complete atomic effects, finite local completion, and no dependence on remote approval. Include empty/redundant operations and outgoing optional delivery. | FR-01–FR-09; DC-02–DC-03 |
| O-03 | Remote refinement: specify complete update encoding/assembly, deduplication, immutable original targets, payload prerequisites, and any causal dependency checks. Replays and stale summaries must preserve future behavior. | FR-09; SR-02, SR-06; CR-08–CR-09, CR-12 |
| O-04 | CRDT argument: prove the selected join laws and state order, or the corresponding commutativity/idempotence under enforced operation prerequisites. Prove refinement under every merge/incorporation step, not just a library's internal convergence. | CR-01, CR-08–CR-09; DC-01, DC-05 |
| O-05 | Automatic acknowledgement: construct required local effects on every new incoming visibility, with exact provenance and causality, and apply them before observation. Account for effects generated by synchronization in dissemination and model state. | FR-03, FR-09; CR-06–CR-07 |
| O-06 | Causality: show how the full required reminder cancellation relation is obtained, including transitive and cross-conversation paths. If buffered, identify/request predecessors and prove absence of permanent dependency blockage. No synchronized physical clock premise. | SR-05; CR-09; A-10; DC-04 |
| O-07 | Payload custody: explain where each undeleted admitted full record remains available until all replicas that need it have it; specify transfer and deleted-record omission without visible incomplete records. No external refetch premise. | SR-06; CR-02, CR-04; ER-03 |
| O-08 | Dissemination: prove per-update progress across reachable replicas or relay paths, with fair retries/service and fair processing despite continued new operations. Include dependencies, summaries, bulk pieces, payloads, and locally generated acknowledgements. | A-07; SR-01; CR-02, CR-12 |
| O-09 | Reclamation: show representation-preserving compaction and safe future behavior under old packets, future duplicate external records, and retained offline state. Distinguish deleted payload removal from deletion-evidence removal. | A-09; CR-05–CR-06, CR-08, CR-12; ER-03–ER-05 |
| O-10 | Queries and isolation: prove all indexes/cached counts equal the abstract projection, the list includes K matching summaries, stable record order holds, and operations have the stated frame conditions. | FR-08; SR-04; CR-07, CR-11, CR-13 |
| O-11 | Scope and assumptions: enumerate any added environmental premises, establish all DC-01–DC-05 constraints, and seek Section 20 approval before relying on a restrictive premise or changed business rule. | Section 5 final paragraph; Sections 9, 12, 20 |
| O-12 | Cost and evidence: supply ER-01–ER-06 analyses and the required comparable baseline; bind proofs, checked models, counterexamples, and measurements to the saved design revision when later instructions arrive. | Sections 10, 18; later Sections 16, 19 |

No obligation above is discharged merely by writing the abstract definitions. Sections 4.1–4.4 establish useful abstract algebra and inductive reasoning, not a proof that an unspecified transport, causal encoding, or compacted representation implements them.

## 6. Liveness and convergence obligations

Use `always` and `eventually` over the execution's transitions. Liveness claims below are conditional on the supplied A-07 progress/fair-loss assumptions, trusted retained state (A-08–A-09), and the functioning-local-computation assumptions. They impose no deadline.

### P-14 — Per-update eventual incorporation and message preservation (L)

For every fixed accepted update u and every replica r:

```text
accepted(u) => eventually (u in I_r).
```

Equivalent summary incorporation is allowed only if it preserves the required abstract effect and causal meaning. This quantification includes acceptance updates, exact bulk effects, reminders, and generated acknowledgements. It remains required when other valid updates continue forever (CR-02, CR-12; SR-01, SR-06).

For each admitted message m that is never targeted by any accepted deletion throughout the execution:

```text
admitted(m) => for every r, eventually (m in V_r(conv(m)) and P_r(m)=record(m)).
```

Since no deletion ever targets it, it stays visible after incorporation. A message with an eventual deletion need not ever be visible at every replica; acceptance plus covering deletion can incorporate without payload under SR-06. That permission does not waive incorporation of the relevant acceptance and deletion information.

To prove P-14 the algorithm must establish, rather than assume, at least:

1. Accepted effects and required full records remain represented at a source or an adequate retained chain of custodians until needed dissemination obligations are fulfilled.
2. Every fixed pending obligation receives continuing service, even as the queue grows. Its packet/chunk identity and retry behavior actually invoke the fixed-packet fairness clause of A-07, or another proved consequence of that clause.
3. Delivery across a finite reachable route creates durable forwarding/processing obligations; loss or duplication cannot extinguish the only needed evidence.
4. Prerequisites are discoverable and finitely satisfiable for each finite-past update. Dependency cycles are excluded; causal dependencies cannot extend to future events. Reordering is handled by the specified protocol.
5. Complete update/payload assembly and enabled incorporation eventually run under the assumed local fairness. New arrivals cannot force an old partially assembled obligation to restart indefinitely.

A-07 alone supplies none of these protocol mechanisms. Bounded tests can find starvation examples but do not prove this unbounded property.

### P-15 — Quiescent convergence (L)

If after some finite prefix no further logical updates are accepted and synchronization continues under A-07, there exists a later point after which all replicas expose equal `Obs` (CR-02). The condition includes cessation of generated automatic acknowledgements; it is not merely cessation of user invocations. For finitely many accepted updates and finitely many replicas, P-14 gives eventual common incorporation, and P-11 gives equal observations. Local active conversations may still differ.

At that converged point, for each c:

```text
visible identifiers = { m admitted in c : no accepted deletion targets m }
unread = number of those identifiers that are incoming and targeted by no accepted Ack
reminder active <=> an accepted Set(c) has no causally later accepted Reset(c).
```

The complete immutable records occur in stable order. A finite workload with completed dissemination may need finitely many additional automatic acknowledgements before quiescence; those effects must themselves be disseminated. A concrete implementation must not manufacture an endless stream of redundant logical updates merely because it receives duplicate packets.

Finite local completion P-13 is a different property: local operations do not wait for P-14 or P-15, and a partition does not excuse their noncompletion. A local timeout cannot be used as evidence that synchronization or a deletion has become globally stable.

## 7. Cost classification and lower-bound cautions

ER-01–ER-06 require analysis and comparison; optimization objectives are not safety or liveness predicates. Use the parameters and priorities in D-01 Section 6, then refine them for the concrete design. Measure at least local work, remote incorporation work, query output, visible and other payload storage, metadata, initial/incremental/reconnection communication, and retransmissions. Distinguish worst-case bounds from workload-dependent and amortized claims.

Independent of data structure, a complete conversation query must emit the bytes of all visible returned records, and QueryConversationList must emit K summaries. These are output-size lower bounds, not assertions that scanning all admitted or deleted messages is necessary. Exact observed targets require exact meaning, but may admit compressed encodings under a proved representation invariant.

No bounded disconnect period, fixed delivery latency, or bounded retransmission count follows from A-06–A-07. A finite uniform wire-cost bound based only on N, K, M, and L is therefore unavailable for arbitrary permitted loss schedules; use a retry/loss parameter and separately report useful logical transfer cost. Local-operation cost cannot hide waiting for a replica or a distributed barrier.

Exact arbitrary deletion sets require enough retained information to distinguish future redeliveries of deleted identifiers from valid fresh admissions. A metadata-reclamation claim must explain how that distinction survives; all-replica incorporation alone does not remove the possibility of a fresh duplicate external delivery. This is an information-retention obligation, not a claim that every tombstone must remain in its original representation forever.

## 8. Verification plan and present evidence

The planned executable model should include at least two and three replicas, at least two conversations, both message directions, more than one message per relevant conversation, nonconsecutive/reversed ordering keys, and separate update IDs for duplicate admission of one message ID. Bounds are future test configurations, not new system assumptions. No claim of compliance with the unsupplied detailed Section 16.2 criteria is made here.

Model actions should include valid origin operations, external admissions, packet enqueue/drop/duplicate/reorder, delayed complete incorporation, permitted buffering, batches, local automatic acknowledgements, connectivity changes preserving local activity, and any proposed compaction. Keep the observer able to query every boundary. The oracle must retain immutable original targets and causal ancestry independently of the implementation representation to avoid testing an implementation against itself.

Check P-01–P-12 after each boundary; check operation preconditions at origin; check origin and remote frame conditions; compare both queries at the same state. Use D-01 H-01–H-27 as regression scenarios in addition to exhaustive bounded exploration. Permute delivery separately from incorporation. A causal implementation must demonstrate correct buffering and eventual drainage for reordered delivery; an out-of-order implementation must demonstrate correct effect preservation directly.

For liveness, use explicit fairness hypotheses matching A-07 and inspect starvation cycles for pending old updates, dependencies, and payloads. Separately provide an unbounded progress proof for P-14–P-15 and local termination proof for P-13. Finite replica/message bounds and a favorable test scheduler cannot establish the general guarantees. Unbounded invariants and CRDT algebra require mathematical proofs or a sound general verification method alongside bounded evidence.

Current evidence consists of the definitions, projection/convergence argument, inductive arguments, source-to-property traceability, and manually derived histories in D-01. No executable algorithm, model-checker run, measured benchmark, or concrete compaction proof exists in this Stage 1 package. No valid counterexample to the stated business semantics was identified; the counterexamples in D-01 reject implementation shortcuts. Later files must record exact model/design revisions, bounds, fairness conditions, results, and counterexample repairs under the instructions supplied in subsequent packs.

## 9. Review and remaining obligations

D-01 and D-02 are submitted for the semantic review required before Stage 2. There are no pending semantic change requests or material blockers. Remaining work is to construct and compare candidates, discharge O-01–O-12 for the saved design, run the required verification and repair cycle, analyze and evaluate costs, and obtain independent human acceptance. Detailed Sections 15–16 and 19 will be followed when supplied; their absence does not license claims that those stages have already passed.

## 10. Stage 2 refinement handoff

Stage 2 revision S2-r1 now defines the selected concrete representation and pseudocode in `../stage_2/algorithm_specification.md` and `../stage_2/pseudocode.md`, with comparison/cost analysis in `../stage_2/candidate_designs.md`. It chooses causally closed incorporation, one remote event per observable transition, complete records even for deleted admissions, and exact target-array references. These are permitted technical choices within the abstract model, not new business rules. Its set/vector projection and fair stream protocol address O-01–O-12 at design level; executable and independent verification remain pending. The properties and histories in this document and D-01 remain the oracle, including testing delayed delivery by buffering rather than forcing unsupported noncausal incorporation or optional batching.

Final continuation: D-05 now includes L-01–L-20, D-07 records actual bounded checks, and Stage 4 supplies current costs, cache-refinement evidence and D-10 traceability for S4-r1. The abstract state/properties above are unchanged. Final-source evidence transfers through L-20's exact refinement; larger state spaces and concrete implementation mechanisms retain the explicit limits in Stage 4 D-09. Earlier pending statements are historical checkpoint status.
