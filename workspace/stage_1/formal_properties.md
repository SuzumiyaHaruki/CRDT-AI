# D-02 — Abstract Semantics and Verification Targets

## 1. Purpose and status

This document is the abstract reference for Stage 1, derived from `input.md`. [D-01](requirements_analysis.md) records scope, material-issue review, interaction histories and cost objectives. The definitions below describe required business effects without choosing a concrete CRDT category, wire format, data structure or synchronization topology. They are not an implementation that stores the entire mathematical event history.

Safety means that every observable state/finite execution prefix satisfies the property. Liveness means eventual progress under stated premises; ordinary local completion uses local execution and A-12, while distributed progress additionally uses A-07, A-09 and A-13. Strong convergence is a relation between executions/states, not a claim that separated replicas immediately agree.

No inconsistency was found in this abstract account of the supplied requirements. No stronger environmental assumption is introduced. Live keyset pagination is a technical convention within FR-08's explicit design freedom. Finite synchronization cuts are a proposed way to discharge completion obligations; their construction is deferred. Proof sketches here establish abstract algebraic facts only. No concrete protocol, model checker result, implementation test or performance result is claimed.

## 2. Mathematical objects and abstract state

### 2.1 Identities, messages and causality

Let C be the fixed set of K >= 2 conversations. Replica identifiers range over an extensible set R and are never reused. Let M be the universe of admitted immutable messages in an execution. For a message ID m, the record has `conv(m)`, `sender(m)`, `body(m)` and its position in the externally supplied stable strict total order `<_c`. Define `incoming(m)` iff its sender is the other participant of `conv(m)`. All other valid records are outgoing. There is no order comparison between messages in different conversations unless a later technical policy explicitly supplies one; such a comparison has no causal meaning.

Let E be the accepted logical updates in the execution prefix and `u ≺ v` the specification's strict causal precedence. Every update has a unique enduring identity and immutable kind, conversation, arguments/targets and causal relationships. A finite prefix has finitely many events. Acceptance of an update at its origin applies it there atomically; packet reception alone does not imply incorporation elsewhere.

At the creation of an ordinary local update v, every already incorporated update at that replica, and every earlier distinct local update, causally precedes v; take transitive closure. An addition also precedes its triggered automatic acknowledgement inside their common observable transition. Causality is not reconstructed from physical timestamps, message ordering keys or subsequent delivery order. If u and v are incomparable they are concurrent.

Global E, immutable records and `≺` are mathematical witnesses for reasoning, not a runtime central registry. A runtime representation must retain or recover the information needed for the relevant comparisons and exact targets. It may enforce causal incorporation, or support noncausal incorporation while preserving the original causal evidence. Neither choice follows merely from the network model.

### 2.2 Semantic state at replica r

| Symbol | Meaning |
|---|---|
| J_r | The logical updates incorporated at r, including equivalents represented by summaries. This is a proof-level set; an implementation need not keep an event log. |
| active_r | One element of C or `none`, local to r. |
| Bodies_r | Complete immutable records locally available to r, distinguishing retained preservation copies from evictable cache where needed. |
| Pending_r | Local retrieval and transport state, including staged but unapplied updates, outstanding requests and dependency buffers. |
| initialized_r | Whether ordinary operations may use the replica's coherent state. Returning replicas with retained initialized state remain locally usable. |

Define the following projections from J = J_r:

```text
Accepted(J) = { m : an incorporated acceptance update accepts m }
Deleted(J)  = union { target(d) : d in J is DeleteMessage or ClearHistory }
Ack(J)      = union { target(a) : a in J is a valid opening/automatic acknowledgement }

History(J,c) = { m in Accepted(J) : conv(m) = c and m not in Deleted(J) }
IncomingHistory(J,c) = { m in History(J,c) : incoming(m) }
Unread(J,c) = cardinality(IncomingHistory(J,c) minus Ack(J))

Settings(J,c) = { s in J : s is SetReminder(c) }
Surviving(J,c) = { s in Settings(J,c) :
                  no d in J is ClearReminder(c) with s ≺ d }
Reminder(J,c) = (Surviving(J,c) is nonempty)
```

`Ack(J)` is logical acknowledgement evidence, including effects whose targets are currently deleted or whose acceptance has not yet been incorporated in a permitted noncausal execution. Deletion does not create acknowledgement evidence. `Deleted(J)` similarly suppresses later acceptance of a target. Exact physical retention of these witnesses is a construction choice subject to refinement and cleanup proofs.

The replicated observable projection is the histories (ordered by `<_c`), logical acknowledgement states, unread counts and reminder flags. Delete evidence and causal evidence also constrain future behavior even when not directly displayed. Active conversation, body cache and pending status are not compared by CR-01, but their local safety rules still apply. A full record returned to a user must match the immutable record and be live at that query's observation point.

At account creation every J and body collection is empty, every reminder is inactive and every active conversation is none (A-11). A newly joining replica later installs a covered existing state; it is not allowed to treat missing metadata as proof of an empty account.

### 2.3 Event vocabulary and valid provenance

The following effects suffice as an abstract vocabulary; one business event may package multiple effects atomically. Internal granularity remains delegated by `input.md` Section 2.4.

| Abstract effect | Fixed information and origin condition |
|---|---|
| Accept(c,m) | Immutable m belongs to c. External acceptance has the complete valid record and durable admission; synchronized acceptance can use sufficient metadata backed by admitted content. A duplicate logical update keeps its identity; an independent acceptance of m may have another update ID. |
| Acknowledge(c,T,opening) | T is exactly the incoming portion of c's known history immediately before this opening. The origin also changes its local active conversation. |
| Acknowledge(c,T,automatic) | T consists of incoming messages newly added to active c that lack prior or accompanying applied coverage. Each triggering addition causally precedes its acknowledgement. Separate effects per message or an equivalent grouped effect are permitted. |
| Delete(c,T,single) | T = {m}; at origin, c is active, m is live in c and its complete record is local. |
| Delete(c,T,clear) | T is exactly the origin's pre-state History(c), including both senders and missing bodies. No active-conversation precondition. |
| Set(c) | Origin reminder for c is inactive. The new update identity is a distinct setting token. |
| ClearSetting(c,context) | Origin reminder for c is active. Cancels every setting s of c with s ≺ this update; the abstract context fixes this relation for later incorporation. |
| Local control event | Closing changes only active status; opening also has the acknowledgement effect above. Empty or already-covered effects may be observational no-ops. Local event positions still participate in causal ordering where relevant. |

Local control positions and no-op updates can be represented by causal context rather than separately transmitted marker packets. Their representation cannot reorder subsequent accepted effects. Remote delivery of an opening or a closing never opens/closes a conversation at the receiver.

For reminder cancellation, **causal past is the rule**, not just the currently displayed flag or the tokens carried in the same packet. If noncausal incorporation is allowed, some causal ancestors may not yet be in J_r. A clear must still carry or recover sufficient evidence to cancel such a setting when it is incorporated. Causally closed incorporation with sufficient summaries is an alternative requiring its own dependency-progress proof.

## 3. Abstract transition rules

### 3.1 Origin operations

Each row is a logical atomic transition. All its origin preconditions and ordinary target sets use the same pre-state. There is no intervening observable partial effect. A local serialization point chooses which of simultaneously pending local work/remote incorporation goes first.

| Operation | Transition |
|---|---|
| ReceiveMessage / successful SendMessage / additional outgoing delivery | Durably accept the complete immutable record under its message ID. Incorporate its acceptance fact; add a fresh acceptance identity if the algorithm treats it as a new logical event, or recognize an already represented duplicate. Apply the active-conversation closure in Section 3.2. A prior deletion continues to suppress the ID. |
| OpenConversation(c) | Let T = IncomingHistory(J_r,c). Incorporate an opening acknowledgement of T and set active_r := c. History and reminders are unchanged; Unread(c) becomes zero. This is valid even if c is already active or T is empty. |
| CloseConversation(c) | Require active_r = c. Set active_r := none, preserving all replicated projections. Retain the causal effect of its local position where needed for later updates. |
| DeleteMessage(c,m) | Require active_r = c, m in History(J_r,c), and the full record in Bodies_r. Incorporate Delete(c,{m},single). Preserve all acknowledgements and reminders. |
| ClearHistory(c) | Let T = History(J_r,c). Incorporate Delete(c,T,clear) in full. Preserve all acknowledgements and reminders. This is valid for empty T and inactive c. |
| SetReminder(c) | Require Reminder(J_r,c) = false. Incorporate a fresh Set(c). Nothing in history or Ack changes. |
| ClearReminder(c) | Require Reminder(J_r,c) = true. Incorporate a clear causally after the origin's incorporated state, with the original context fixed. All its currently surviving settings are therefore cancelled locally. |
| Query | Read the state as in Section 5 without changing J_r, active_r or any account projection. Scheduling a separate retrieval may change only local pending status until data/updates are actually applied. |

This vocabulary does not require generating an infinite series of acceptance updates while synchronizing a single message: forwarding an existing update or summarizing it preserves its identity. If a genuinely separate external acceptance is recorded as a new event, it still accepts the same m and preserves its own original causal relationships. Neither choice permits a second message instance.

### 3.2 Incorporation and automatic acknowledgement

A remote complete update is applied using its original meaning. Preconditions are not checked against the receiver. Bulk target sets are immutable; all their effects are published together. If only a fragment or an unresolved dependency has arrived, it may remain in Pending_r but is not yet in J_r. Multiple complete updates may be published together.

For a publication step incorporating complete effects Δ, let J* = J_r union Δ, before any newly generated automatic acknowledgements. If active_r is a conversation c, define:

```text
NewIncoming = IncomingHistory(J*,c) minus IncomingHistory(J_r,c)
NeedAck = NewIncoming minus Ack(J*)
```

When active_r is none, NeedAck is empty. For every element of NeedAck the transition must create and incorporate a valid local acknowledgement, with the triggering addition as causal predecessor. Publish only the closed state J'. Thus `IncomingHistory(J',c) subset Ack(J')` for active c. Already applied or accompanying acknowledgement evidence avoids the need for a new effect. An ID suppressed by deletion never re-enters live history and does not create an acknowledgement obligation by duplicate body delivery.

This closure describes additions made by the publication step. An implementation that internally sequences several logical additions/deletions before a single publication must account for any acknowledgements those additions trigger, preserve their causal provenance and publish the whole required closure. Batching must never extend an earlier operation's target or expose a partial original bulk effect. The simple reference case is one remote update plus its generated acknowledgement(s) per transition; batching is optional, not an assumption required by the semantics.

Remote incorporation cannot modify active_r. Local Open/Close transitions modify it as specified above; synchronization, report changes, disconnects and recovery alone do not. A page carrying a previously unknown acceptance uses this same transition rule; downloading a body for an already-known ID does not.

### 3.3 Purely local storage and service events

Body download without new logical updates changes only Bodies_r/Pending_r. Cache eviction preserves the replicated projection and the global reconstructibility invariant. A completed fetch must recheck effective local deletion before making a record available as a live result. Service reports affect discovery/retry scheduling, not J_r or message preservation facts. Compaction changes representation but must have an equivalent logical interpretation as defined in Section 8.

## 4. Safety and relational property catalogue

The subjects, premises and guarantees are explicit below. These properties hold at every observable transition boundary, not only after convergence. References to histories H-xx are to D-01 Section 6. An abstract derivation is not a substitute for proving the concrete implementation refines it.

| ID / classification | Subjects, premises and required guarantee | Business meaning / sources | Verification method and representative histories |
|---|---|---|---|
| S-01 — Well-formed state and provenance; invariant | For every replica and incorporated update: identity, immutable record, conversation, original target and causal relationships remain consistent with its valid origin event. Causality is irreflexive/transitive; active is none or one c. Incoming acknowledgement targets have valid FR-03 provenance. | A-01–A-04, A-08, A-11; FR-09; SR-06; CR-03, CR-12. Prevents invented effects and identity reuse. | Induct on transitions; validate event constructors and summary decoding; H-01, H-06, H-16. |
| S-02 — Exact history and uniqueness; invariant | For every r,c,m, membership is exactly `m in Accepted(J_r)`, correct conversation and `m not in Deleted(J_r)`. One ID occurs at most once, regardless of acceptance multiplicity or local bodies. | SR-06; CR-03–CR-04. Both participants' admitted messages belong to their proper history. | Projection/refinement proof; set-versus-counter tests; H-01, H-04, H-06, H-15. |
| S-03 — Exact deletion and no resurrection; invariant/transition property | An applied deletion affects precisely its original T. Its target facts remain effective in all continuations; each targeted m stays absent at that replica despite reacceptance, delayed body arrival, merge or recovery. A clear and the union of single deletions for the same fixed T have equal final histories. | FR-04–FR-05, FR-09; SR-02–SR-03; CR-05, CR-12. Deleting known messages cannot delete a later unknown message or bring an old one back. | Set-union derivation; adversarial reordered additions/compaction; H-03–H-04, H-06–H-09, H-16, H-21, H-26. |
| S-04 — Exact monotone acknowledgement; invariant | For every incoming m, acknowledgement iff m belongs to the target of an applied valid FR-03 effect. Once applied it remains logically true. Opening targets pre-state incoming known IDs only; automatic effects have new identities/provenance as needed. Outgoing records, body downloads, closing, deletion and reminders create no acknowledgement by themselves. | FR-03; SR-02, SR-04; CR-06, CR-12. Reading is account-wide observation, not message age or content-cache access. | Induction on effect vocabulary; witness every acknowledged ID; H-02–H-03, H-05–H-07, H-15, H-21, H-23. |
| S-05 — Exact unread and active zero; invariant | For every r,c, unread is the cardinality of the set difference between distinct live incoming IDs and applied acknowledgement targets; it is nonnegative. If active_r = c it is zero in every observable state. | FR-03, FR-08; CR-07. Missing bodies still count, duplicate packets do not, and active receipt never flashes unread. | Algebra plus atomic-closure induction; independently recompute counters in later tests; H-01–H-02, H-05–H-07, H-15, H-23. |
| S-06 — Causal reminder semantics and independence; invariant | Reminder(c) iff at least one incorporated same-c setting has no incorporated causal-later clear. Each clear leaves concurrent settings untouched. Reminder operations leave histories/Ack/unread unchanged; all other operations leave reminders unchanged. A valid local set activates and a valid local clear deactivates at origin. | FR-06–FR-07; SR-04–SR-05. Reminder is a separate user intention, with concurrent setting preserved. | Token/causal relation oracle; permutations including clear-before-set; H-10–H-12, H-13, H-17. |
| S-07 — Atomicity and origin validity; safety/refinement | Every local successful event uses one origin pre-state and publishes its complete effect before completion, including active status and automatic acknowledgement. Every remote bulk update has either no published effect yet or its full original effect; receiver state never invalidates it. Queries read one observable state. | Section 3.2; FR-09; SR-02–SR-03. No partly cleared history or remotely rejected accepted deletion. | Linearization/refinement points and staged-transfer invariant; interleave queries with fragments; H-04, H-08–H-09, H-15, H-23. |
| S-08 — Query, ordering and body separation; safety | Each query returns only live immutable local records in stable order, with exact same-state full-history summary, bounded slots, precise coverage/missing/continuation fields. List contains exactly one summary per c. Pure queries and known-body downloads/evictions preserve logical state. | Section 4; FR-08–FR-09; CR-01, CR-04–CR-05, CR-11. A missing body is distinguishable from no message. | Check Section 5 contract against snapshots, missing slots, deletions and insertions; H-15, H-21–H-22, H-25. |
| S-09 — Duplicate safety; relational safety | For a fixed update u, incorporating u twice has the same semantic state and future valid continuation behavior as once. Distinct acceptance updates of the same m do not duplicate history or unread contributions. Distinct valid local invocations retain their proper identities. | SR-06; CR-08, CR-12. Retries are harmless beyond the moment of receipt. | Idempotence of fact inclusion plus preserved provenance; test duplicates before/after compacting and later clears; H-01, H-06, H-09–H-12, H-16. |
| S-10 — Strong convergence and delivery-order independence; relational safety | Given equal incorporated logical update identities, arguments and abstract causal relations (including auto-acks), two replicas have equal histories, acknowledgement states, unread counts and reminders, regardless of packet order or internal representation. Active/cache/pending may differ. | CR-01, CR-09; SR-01. Replicas agree on identical information. | Deterministic-projection argument; permutation/confluence tests; prove dependency policy if any; H-06–H-12, H-26. |
| S-11 — Sequential correctness; trace property | In every valid execution without concurrent logical updates, the visible effects of each operation equal the prescribed sequential effects. Local preconditions still apply and local active states remain distinct. | CR-10; FR-01–FR-09; SR-01–SR-06. The distributed design retains the intended ordinary behavior. | Induction over a causal chain, compared with this reference; single-device and ordered two-device histories H-01–H-03, H-15, H-25. |
| S-12 — Conversation isolation; noninterference | An update for c changes no replicated projection for d != c. Interleavings with other conversations do not change c's semantics for the same relevant events and local active-status inputs. Switching away changes only the old conversation's local active status. | A-02; FR-03; CR-13. Independent conversations do not contaminate counts, reminders or history. | Projection/frame proof; product-state checks with K >= 2, H-02, H-13. Preserve cross-conversation causal context where needed; isolation does not require deleting causality. |
| S-13 — Content and summary preservation; safety | For each admitted m not targeted by any accepted deletion, retained device data remains sufficient to reconstruct the full immutable record. Eviction cannot destroy the last needed representation. Deleted-payload cleanup and metadata compaction preserve no resurrection, all required state and every valid recoverable offline effect. | SR-06; CR-04–CR-06, CR-12, CR-14; ER-03–ER-05. Cache limits cannot become silent history loss. | Global retention invariant and continuation equivalence; analyze simultaneous eviction and handoff; H-12, H-16, H-18, H-20–H-21. |
| S-14 — Lifecycle/report safety and preservation; safety | Initialization installs sufficient coherent state before usability, with active none and no generated acknowledgement. A returning initialized replica keeps original offline identities/targets/causality and active status. Service reports, recovery and cleanup cannot revoke accepted effects. | FR-10–FR-12; A-09, A-13; CR-12. Device return merges accepted work rather than replaying user commands against changed history. | Initialization/recovery simulation and cut invariants; false-report fault injection; H-14, H-16–H-19. |

### 4.1 Abstract derivations

**Convergence and duplicate safety.** For a fixed valid event universe and causal relation, all projections are functions of a set J. Acceptance, acknowledgement and deletion use membership and union; reminder uses a fixed existential relation between setting and clearing IDs. Therefore including an already included update does nothing, and two orderings that yield the same J yield the same projection. A clear arriving before its setting still cancels that setting once both are present. Generated automatic acknowledgements must be included in J; changing their existence or causal predecessors changes the premise, so it is not a counterexample to this result. These arguments establish S-09/S-10 for the abstract effects, not packet-delivery progress.

**Permanent deletion.** If m is in Deleted(J), any extension J' containing J still has m in Deleted(J'). No later acceptance can change the exclusion in History. For a fixed T, one deletion with target T and one singleton deletion per element of T contribute the same deleted union, proving SR-03's final-history equality. They need not have the same identities, intermediate states or local preconditions; a real ClearHistory remains atomic.

**Acknowledgement and unread.** Ack grows only by unions of valid acknowledgement targets, giving monotonicity and the iff provenance condition. With c active before a step, all prior live incoming messages are already covered. Only newly live incoming messages can require further coverage, and Section 3.2 supplies it before publication. Opening covers all current incoming messages directly. Deletion only removes live IDs, closing removes the active-zero premise, and other effects do not remove acknowledgement. Induction gives S-05. Unread itself is not globally monotone: it can increase on an inactive conversation's new incoming acceptance and decrease on acknowledgement or deletion.

**Reminder.** A valid local clear causally follows every setting incorporated at its origin, so it cancels all currently surviving local settings and makes the flag false there. A setting concurrent with that clear does not satisfy `s ≺ d`, so this clear cannot cancel it elsewhere. A new local set when inactive introduces an uncancelled token; no earlier incorporated clear is causally after this fresh event. Histories and Ack use disjoint effect kinds, giving independence. The boolean flag is not monotone, while accumulated causal evidence may be represented monotonically.

**Isolation and sequential behavior.** Every target/formula is filtered by its immutable conversation. Operations on other conversations have no replicated data effect on c. Their local active-status changes must still be retained when projecting executions; otherwise an isolation test would remove the very condition that controls automatic acknowledgements. On a causal chain, each constructor reads exactly its pre-state, so these projections reduce to FR-01–FR-09's sequential operation rules.

## 5. Query and retrieval contract

### 5.1 Technical convention: live ordered pages

Choose a configured positive finite page slot limit p. A query takes c and an exclusive stable-order boundary b, initially the lower sentinel. At its single local observation state σ, select W as the first at most p IDs of History(σ,c) strictly after b in `<_c`. Ascending order is the reference traversal; recent initial content can be selected from the opposite end independently.

The result contains:

1. The conversation, boundary and covered interval `(b,last(W)]`, or an explicit empty interval when W is empty. Order boundary tokens retain enough information for comparison even if their message is later deleted.
2. The ordered slots W. For each slot, either its full local immutable record or an explicit missing-body descriptor with ID and order position. The returned records are the ordered subsequence of locally available complete records in W.
3. A continuation boundary `last(W)` when nonempty, and an end-at-σ indicator true exactly when no live known ID exists after that boundary (or after b for an empty W). Missing slots and end are independent fields: the last page may still have missing bodies.
4. `Unread(σ,c)` and `Reminder(σ,c)` for the entire known conversation, not merely W, and enough identifiers to request missing slots or a different/subsequent range.

The bound is p logical identity slots and hence at most p full records; it is not a fixed content-byte bound for arbitrarily large messages. The initial byte budget in FR-10 is a separate requirement. An implementation may add a page-byte limit if it defines oversized-record handling and keeps missing/deferred content distinct from end; that extra policy is not selected here.

Each continuation is a new local query. IDs inserted behind b are found by refreshing an earlier range; no stable cross-call snapshot is promised. A deletion between queries removes that ID from the next result. After consuming missing slots, their IDs remain separately requestable; advancing the cursor is not a claim that their bodies were fetched. Empty key intervals cannot establish missing messages. A query result is correct at its observation/linearization point; a later deletion does not retroactively invalidate a previously completed query, but later queries and fetch publications must respect it.

QueryConversationList reads one state and returns `{(c,Unread(c),Reminder(c)) : c in C}`. Comparing it with a conversation query requires the same observation state, as FR-08 explicitly says. Neither query changes logical state or active status.

### 5.2 Retrieval outcomes

A pending page/ID request is a finite work item with a defined range or identity set. It exposes pending or temporarily unavailable status while source access is unavailable; a local query never waits for it. On receiving data, complete accompanying updates are incorporated atomically, including required automatic acknowledgements, before exposing corresponding live records.

Resolution must be justified: available live immutable records, effective deletion known through incorporated evidence, or an end result for a defined covered history/range are valid outcomes. A source's ignorance of an already-known missing ID, a timeout, an order-key gap, or an empty cache is not proof of deletion or end. A request must not be continuously retargeted to new arrivals so that its original finite obligation starves. Known-body download alone has no account effect.

## 6. Liveness properties and completion obligations

Use `eventually P` for some later finite step satisfying P and `always P` for all later steps. These are qualitative temporal guarantees, not deadlines. A replica covered by distributed liveness eventually remains available/reachable, continues computation/communication, and can eventually access the required retained information as specified by A-09. Fairness is precisely A-07, with A-13 eventual discovery reports; no reliable one-shot packet delivery is assumed.

| ID | Subjects and premises | Required eventual guarantee / meaning | Sources and verification obligation |
|---|---|---|---|
| L-01 — Local completion | Any initialized functioning replica, valid local FR-03–FR-07 operation or FR-08 query, or supplied complete valid FR-01/FR-02 record; finite local state/work and A-12. No peer-availability premise. | Complete after finite local processing, exposing the whole effect/result without remote acknowledgement. A query can return missing content immediately. | A-05; FR-09; DC-02–DC-03. Identify finite local work and linearization; test disconnected/one-device execution. |
| L-02 — Discovery-enabled dissemination | For each fixed accepted update u whose information is accessible under A-09 and each eligible r under A-07/A-13, including future/new/returning r. | Eventually r incorporates u or a sufficient equivalent summary, even with continuing ordinary updates. Applied effects persist semantically. Updates from a returning device become eligible once it makes retained information accessible. | FR-11; SR-01, SR-06; CR-02, CR-09, CR-12. Prove discovery, stable retry units, dependency repair and nonstarvation, not just merge convergence. |
| L-03 — Join completion | A continuously available new r has eventual access to needed state/content under A-09 and service/channels under A-07/A-13. | Eventually a finite initialization certificate is completed; all ordinary operations become valid against sufficient coherent state, without requiring every body or cessation of updates. Later missing updates satisfy L-02. | FR-10, FR-12; CR-02. Construct finite cut/transfer, bounded initial body selection and scheduling argument. |
| L-04 — Recovery completion | A returning initialized r retains accepted operations and causal context per A-09; it meets the distributed premises for state it needs. Ordinary local work may proceed earlier. | Eventually finish a defined finite recovery session, preserving offline effects and active status, with subsequent reconciliation under L-02. No wait for a permanently absent peer's receipt. | FR-12; CR-02, CR-12, CR-14. Give an explicit finite milestone and proof under continuous new work, including lone-survivor case. |
| L-05 — Requested-content progress | A fixed finite retrieval request remains pending on an eligible replica and needed reconstructible state/content sources become accessible under A-09/A-13. | Eventually resolve with justified available records, deletion or a defined end result, with partial/pending status until then. Required content may come from device holders, never assumed to be retained externally. | FR-08; SR-06; CR-04. Fair per-request service and durable source lookup; races with deletion and changing histories. |
| L-06 — Reclamation progress | r stays available; q stays unavailable; reports eventually stabilize under A-13; data are redundant except for waiting on q, with required state/content/recovery evidence preserved. | Eventually r stops waiting for q's receipts and releases those redundant retransmission data/old operation records, including when r is the only available replica. | CR-14; ER-05. Show both safe replacement by summaries and a cleanup task that eventually runs. All-device acknowledgement is insufficient. |
| L-07 — Quiescent convergence | Accepted logical updates (including automatic acknowledgements) eventually cease; the needed information is accessible and eligible replicas continue synchronization under the above premises. | Every such replica eventually has the same final replicated projection of the available accepted effects; for any fixed finite eligible cohort, there is a later point at which all agree. Downloaded content/active state may still differ. | CR-01–CR-02, CR-04. Derive from S-10 and L-02 for the finite accepted set. Do not confuse cessation of external messages with cessation of generated updates. |

The quantifiers in L-02 are per fixed update and eligible replica. New replicas or operations arriving forever do not require one uniform completion deadline over all future work. The finite-prefix condition enables finite transfers but does not itself supply a scheduler. A protocol that always restarts its snapshot, always serves the newest update first, or changes every retried packet can satisfy algebraic convergence and still violate these liveness properties.

### 6.1 Required shape of completion certificates

For initialization, a later protocol must identify a finite covered set/cut B of actual accepted effects from a source or equivalent summary, document its causal coverage, and show that all state needed to apply FR-03–FR-09 on that coverage is installed coherently. It must include the fixed conversation/participant mapping and all K consistent summaries, sufficient membership/ordering/sender and acknowledgement/deletion/reminder evidence, and sufficient causal and recovery context. The new device starts with active none. A summary containing only counts and a few bodies is insufficient.

Initial downloaded content must obey configurable per-conversation recent-message counts and a total byte limit. The algorithm must define recency against a covered history, allocation across conversations and handling of a record larger than the remaining budget, while leaving excluded bodies available on demand. It may need O(history) metadata or scans; FR-10 does not forbid that, and ER-02 requires disclosure. No cross-conversation physical-clock order or default limits are assumed.

For recovery, preserve a finite captured set of retained local effects and reconcile it with a specified finite available source cut or self-contained retained-state case. The completion predicate must say what was incorporated locally, what preservation/dissemination obligations remain, and how their information is durably retained. It must not assert global freshness from service reports or require all historical devices to return. Capturing a finite milestone cannot stop later local operations or discard their effects.

These are obligations for an explicit completion protocol, not a supplied implementation of one. Any optional stronger completion promise must be labeled and its feasibility proved without delaying L-01 or waiting for global quiescence.

## 7. Content preservation and permissible absence

For a finite execution state, let `Admitted` be IDs fully accepted and stored durably at some device. Let `GloballyTargeted` be the union of accepted deletion targets, whether or not disseminated yet. The preservation predicate is:

```text
for every m in Admitted minus GloballyTargeted:
    retained device information is sufficient to reconstruct record(m)
```

Reconstruction can use a full copy or a specified distributed representation. A source can be temporarily unavailable without violating data preservation; actual retrieval progress depends on A-09. Losing access permanently to the only retained information is outside recovery guarantees, but deliberately evicting that information without a preserving replacement violates the requirement. A-09 is not a cache-eviction policy.

This global predicate is a safety condition, not an oracle that allows a device to guess remote deletions. Any actual release needs locally justified evidence sufficient to maintain it. Simultaneous independent evictions need analysis; each device assuming another retains a copy is not a proof. Payloads of effectively deleted messages may be reclaimed when the construction proves that suppression, accepted-operation recovery and other required information remain preserved. No physical/cryptographic erasure promise is made.

## 8. Refinement, summaries and cleanup

The implementation must relate every reachable concrete state to the abstract history/effects it represents. Network receipt, fragment staging, retries and representation changes may be abstract stuttering steps. Every visible logical transition must correspond to a valid complete reference transition or justified batch with the required automatic closure. Local completion needs a concrete finite path to publication, not only a correspondence after arbitrary remote progress.

Define a **sufficient summary** by preservation of all required abstract effects and continuation behavior: replacing representation X with Q must leave current required observations valid and, for every valid future extension compatible with the original accepted identities and causality (including delayed duplicates, new local operations, old-device return, queries and downloads), must permit the same specified effects. Required identities/targets may be represented implicitly; no raw-log requirement is imposed. Current equality of displayed history/count/flag alone is too weak.

This equivalence concerns replicated semantics under equivalent local active/content inputs. Permitted cache and retrieval-status changes are checked separately under Sections 5 and 7; equivalence does not demand identical physical layouts or identical cached-body query results.

Cleanup proof obligations are:

1. Explain what each removed byte/record represented and what remaining state preserves its required effect, causal comparison, duplicate suppression or recovery meaning.
2. Preserve exact historical deletion evidence against arbitrary future deliveries of immutable IDs; do not assume message keys are dense or old devices expire.
3. Preserve acknowledgement provenance and reminder causal cancellation, including clear-before-setting delivery and compressed causal ancestors.
4. Preserve offline operations' original meaning across snapshot replacement. A returned `clear {a,b}` cannot become `clear current history`.
5. Preserve undeleted complete records with a justified retention/handoff rule, and validate delayed content against effective deletion.
6. Separate expendable packet/session data from indispensable state; show that the former is eventually released without q's receipt when q stays unavailable, and that later sessions can recover from the latter.

Simple counterexamples require these obligations: forgetting a tombstone lets a stale acceptance restore a deleted ID; forgetting cancellation evidence lets a replayed setting reactivate a reminder; replacing retained state with a source snapshot drops offline work; deleting two mutually presumed backup copies loses a live body. These are prohibited implementations, not unavoidable contradictions in CR-14. Unbounded retained facts may remain necessary; their growth must be analyzed under ER-04/ER-05.

## 9. Verification and construction handoff

### 9.1 Concrete obligations

| Obligation | Required work in subsequent stages | Traceability |
|---|---|---|
| V-01 — Representation and CRDT algebra | Define concrete durable/local/transfer state, update constructors, causal context, merge/incorporation, deduplication and summary decoding. Show the relevant associative/commutative/idempotent or operation-commutation laws and refinement to Sections 2–3. A library name is not a proof. | DC-01, DC-05; S-01–S-06, S-09–S-12 |
| V-02 — Atomic implementation and locality | Specify staging and publication, exact bulk targets, origin preconditions, active closure, query snapshot points and finite local paths. No global lock, barrier, per-operation consensus or centralized operation ordering/approval. | FR-09; DC-02–DC-03; S-07–S-08; L-01 |
| V-03 — Causality without clocks | Explain stable identities through return, original causal relationships, dependency buffering/repair or safe noncausal application. No synchronized clock or delay bound can establish correctness. | A-01, A-06, A-10; DC-04; CR-09, CR-12; S-01, S-06, S-10 |
| V-04 — Progress and lifecycle | Define stable retransmission units, discovery adaptation, fair scheduling, joins/recovery completion and retrieval statuses/outcomes. Prove progress with ongoing updates and no online peers reported temporarily. | FR-08, FR-10–FR-12; CR-02; L-02–L-05, L-07 |
| V-05 — Retention and compaction | Give placement, handoff/eviction, deleted-payload cleanup and summary rules. Prove continuation preservation and eventual release of absent-peer wait data, including with one available device. | CR-04–CR-06, CR-12, CR-14; S-13–S-14; L-06 |
| V-06 — Executable verification | Build a model/reference checker and implementation tests appropriate to the selected representation. Cover D-01 H-01–H-26, compare abstract projections, retain counterexamples and rerun affected checks after repairs. | Section 13; Section 17; all safety and liveness targets |
| V-07 — Costs and evaluation | Supply per-operation/remote/query complexity and bytes for initialization, updates, recovery, pages, retries and service access; separate bodies/metadata/protocol and available/historical identities. Compare equivalent semantics and body policies; evaluate specified workloads with evidence. | ER-01–ER-06; D-01 Section 7 |

### 9.2 Planned verification coverage and limits

Use the finite event-set oracle above independently of any optimized representation. Enumerate reachable valid origin histories rather than arbitrary reminder toggles or deletes with invalid preconditions. Start with one replica and two conversations, then two and three replicas to exercise concurrent settings/clears, overlapping exact targets and independent duplicate admissions. Include both senders, sparse/out-of-order message keys and fully/partly/undownloaded histories. Vary active status, local versus remote acceptance and update versus content delivery.

Check safety after every published transition, including between transport fragments. Vary duplication and delivery order while keeping accepted identities and original causal relationships fixed for convergence tests. When changing a schedule also changes generated acknowledgements or the context of new local operations, compare each history to its own oracle instead of falsely demanding equal states. Compare summaries against uncompressed representations under continuations, not just immediately after compaction.

Model reports as independently stale before eventual stabilization. For liveness use explicit fairness obligations matching A-07: fixed retriable packets, reachable endpoints and continuously enabled tasks. Test perpetual incoming work against old fixed obligations; finite traces cannot prove eventual progress for all executions. Bounded state-space checks likewise do not prove arbitrary replica/history bounds. Combine them with inductive invariants, refinement and temporal/ranking arguments, reporting actual explored bounds and all exclusions when those checks are run.

The Stage 1 evidence is the explicit state semantics, property derivations, material-issue review, requirement mapping and interaction oracles. Full implementation compliance remains unverified until V-01–V-07 are discharged in the subsequent construction, verification and evaluation stages. There is no pending business decision and no unfinished assigned Stage 1 analysis.
