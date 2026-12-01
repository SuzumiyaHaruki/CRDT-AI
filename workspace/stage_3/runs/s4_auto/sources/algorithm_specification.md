# D-04 — Algorithm Specification

Revision: **S4-r1** (final proposed design). Selected candidate: B in `candidate_designs.md`. Executable-style definitions are in `pseudocode.md`; the two files jointly define the design. Stage 1 D-01/D-02 remain the abstract requirements and verification oracle. Stage 3 contains the correctness arguments and event-level TLC evidence; Stage 4 contains the cache-refinement checks, final cost analysis and traceability. S4-r1 adds only local generation and acknowledgement-coverage caches; business semantics, event identity/encoding and environmental assumptions are unchanged. The S2-r1 baseline is preserved under `../stage_4/baseline/`.

## 1. Construction and decisions

The replicated account core is an operation-driven product of grow-only message-ID sets and componentwise-maximum reminder vectors. Operations have immutable causal contexts and origin sequence numbers. Causal delivery is enforced at incorporation, not assumed of the network. Each local accepted event is durably recorded and applied before completion. Incoming visibility and any newly required acknowledgement commit together. Active conversation is device-local.

Every origin retains its own events and sends them to every other fixed replica. A source-destination stream has at most one unacknowledged event head; streams from different origins operate independently. Each event and required object is an immutable finite chunk sequence. Fair repeated transmission, fixed replies, and causal-past induction give eventual incorporation under A-07, even during continued work.

The design deliberately retains all historical events, target blobs, and complete message records. It deduplicates complete records by message ID and reuses equal recent target blobs. It only reclaims obsolete transport state. This avoids any dependency on external refetch, synchronization barriers, deletion certificates, clocks, or bounded partitions. It also gives the storage-growth limitations quantified in D-03. More aggressive compaction is not part of this revision.

## 2. Domains and deterministic encoding

Replicas use the initialized fixed R and C, with stable participant mapping. Replica IDs have a fixed enumeration for vector slots. Counters are unbounded nonnegative integers; a practical encoding must extend rather than wrap. An event dot is `(origin in R, positive sequence)`. Distinct events created at one origin use consecutive sequence numbers, including redundant external admissions, empty opens/clears, closes, and generated acknowledgements. Queries create no event.

`Encode` is an injective, length-delimited, deterministic encoding of the tagged structures below. Integers use canonical nonnegative variable-length encoding; tuple and array lengths and field types are explicit. Message IDs and immutable records use their agreed value encoding, with exact equality, not a probabilistic hash. Record ordering uses exactly the total comparison supplied under A-04. Lexicographic order of canonical ID bytes is used only to represent target sets, never to order conversation histories. Content is opaque bytes; arbitrary binary content need not be text.

Object keys are tagged to prevent namespace collisions:

- `EVENT(dot)`: an immutable event header/context/arguments.
- `TARGET(dot)`: the immutable canonical target array first allocated by that dot's origin.
- `RECORD(mid)`: the unique immutable complete record for a message ID.

No hash collision assumption is needed. Every target array is sorted by ID encoding and contains each ID exactly once. An inline target is `EMPTY` or `ONE(mid)`; larger targets use `REF(TARGET(dot))`. The first event using a new blob owns its key; subsequent events at that origin may reuse it. A target never points at receiver state or at a message-order watermark.

## 3. Retained state

All entries described as retained are durable under A-09. A local serialized transaction publishes all changes atomically. This is a local synchronization mechanism, not a global lock or consensus protocol. Crash recovery is outside scope, but successful return still means the required state has been durably accepted.

| Field at replica r | Meaning and initial value |
|---|---|
| `vv[R]` | Incorporated contiguous prefix for each origin, initially zero. `vv[r]` is also the next local sequence minus one. |
| `events[dot]` | Every incorporated immutable event, indexed by dot. Initially empty. Own events are the durable source for outbound streams. Remote events are retained as well. |
| `records[mid]` | One complete immutable record per cached ID, including received-but-unaccepted records and deleted records. Initially empty. Never removed in this revision. |
| `targets[key]` | Complete immutable target arrays, including received-but-not-yet-used arrays. Initially empty. Never removed. |
| `accepted`, `deleted`, `acked` | Exact sets of message IDs, initially empty. `acked` contains only incoming IDs. All three grow monotonically. |
| `setMax[c][o]`, `clearMax[c][o]` | Greatest sequence of an incorporated SET from o in c; greatest o-slot of an incorporated RESET context in c. Initially zero for all c,o. |
| `visibleOrder[c]` | Exact visible record-ID index in the external stable message order, with immutable record references in its nodes for direct query traversal. Empty initially. |
| `visibleIds[c]`, `incomingIds[c]` | Exact visible IDs and visible incoming IDs in canonical ID order. Empty initially. They support target capture. |
| `unread[c]`, `reminder[c]` | Cached exact query values, initially 0 and false. |
| `active` | Local conversation or none, initially none. Never copied from a peer. |
| `lastTarget[c,kind]` | Most recent target reference created locally for OPEN or CLEAR_HISTORY in c, initially EMPTY. Only a reuse cache; not replicated business state. |
| `visibleVersion[c]`, `incomingVersion[c]` | Local unbounded membership-generation counters, initially zero. Increment the former on each actual insertion/removal in visibleIds, and the latter on each actual insertion/removal in incomingIds. Duplicate or already-deleted admission changes neither. |
| `lastTargetVersion[c,kind]` | Generation at which lastTarget was captured, initially zero for both kinds because the initial indexes and targets are empty. OPEN uses incomingVersion; CLEAR_HISTORY uses visibleVersion. |
| `coveredTargets` | Local exact set of immutable target references known fully contained in acked; initially `{EMPTY}`. Add a reference only after applying its entire acknowledgement target. Never synchronize this cache or use it to infer a new acknowledgement. |
| `outApplied[q]` | Largest own sequence confirmed incorporated at peer q, initially zero. Monotone, never reset on reconnection. |
| `inHead[o]` | Complete or assembling current event from origin o, with immutable referenced-object requests; none initially. |
| `fetch[mid]` | At most one selected `(origin,headDot)` supplying a missing record. No entry initially. |
| Transport tables | Partial byte assemblies, per-head outgoing chunk acknowledgements, stable probe/request tasks, and fair queue cursors. Initially empty. |

Received bytes/complete cached objects are not incorporation. In particular, membership in `records` alone does not make a message accepted or visible. Fixed membership supplies peers to the protocol; no dynamic discovery or membership change is assumed.

## 4. Event schemas and causal meaning

Every event has `dot`, `ctx[R]`, `conversation`, `kind`, and these arguments:

| Kind | Arguments and replicated effect |
|---|---|
| ADMIT | `mid`; add mid to accepted, preserving identity. Requires its complete record locally before incorporation. |
| OPEN | exact target reference; add all target IDs to acked. This event does not activate a remote replica. |
| AUTO_ACK | `ONE(mid)`; add that incoming ID to acked. Generated only by new local visibility while active and not already acknowledged. |
| CLOSE | no arguments; account effect is empty. Local origin separately closes its active conversation in the same transaction. |
| DELETE_ONE | `ONE(mid)`; add mid to deleted. |
| CLEAR_HISTORY | exact target reference; add every target ID to deleted atomically. |
| SET | no arguments; `setMax[c][dot.origin] = max(old,dot.sequence)`. |
| RESET | no extra arguments; `clearMax[c] = componentwise_max(old,ctx)`. |

Before a new local event, copy current `vv` into its ctx, then assign dot `(r,vv[r]+1)`. Consequently `ctx[r]=dot.sequence-1`. A remote event u is causally eligible exactly when `u.dot.sequence=vv[u.origin]+1` and `vv >= u.ctx` componentwise. Its full encoded body, any target array, and any ADMIT record must also be available before incorporation. All earlier updates of every referenced origin are thus incorporated, including those in other conversations.

Inductively, the incorporated update set is exactly the union of origin prefixes represented by vv and is causally closed. A local ctx describes its exact causal predecessors: all updates already incorporated before that local event, including local events and transitive predecessors. In an ADMIT-plus-AUTO_ACK transaction, the ADMIT is incorporated internally before AUTO_ACK's ctx is captured. They share an observation boundary but are distinct causally ordered updates.

No receiver creates a new identity for a retransmission. Every valid supplied external delivery, even a duplicate record, does create a fresh ADMIT event in this revision; its message effect remains idempotent by mid. No origin has to run a SET/RESET, delete, open, or clear precondition at a receiver. Trusted structural assertions can detect implementation defects, but cannot reject an effect because the receiving conversation state differs from the origin's state.

## 5. Account projection and indexes

For each conversation c:

```text
Visible(c) = {m in accepted : records[m].conversation=c and m not in deleted}
Acknowledged(m) = (m in acked)
Unread(c) = count(m in Visible(c) where incoming(records[m]) and m not in acked)
Reminder(c) = exists o in R : setMax[c][o] > clearMax[c][o]
History(c) = complete records of Visible(c), sorted by the supplied total order
```

The three visibility indexes and the cached counts/flags always equal this projection. They are not independent CRDTs. On new accepted visibility, insert into all applicable indexes and increment unread only for an unacknowledged incoming message. Increment the associated membership generations in the same transaction, on both local and remote application. On first acknowledgement, decrement unread only if that incoming ID is currently visible. On first deletion of a visible ID, remove it from all applicable indexes, increment their generations, and decrement unread only if it was incoming and unacknowledged. Neither operation erases any acknowledgement. Repeated updates cannot decrement a count or increment a membership generation again.

SET and RESET recompute the reminder predicate from the two vectors. Other event kinds never change these vectors. Reminder events never change message indexes, accepted/deleted/acked sets, or unread. The list query contains exactly the K specified conversations, including empty ones, with the same cached unread and reminder as the corresponding conversation query.

## 6. Local operations and observation boundaries

All valid local invocations execute through a fair local serialization queue. They read the immediate pre-transaction state, materialize finite targets, and finish with finite local work. Internal transactions do not wait for remote data or acknowledgements. Network receptions can be buffered while a finite transaction runs. Queries copy a consistent local snapshot and do not change any logical state.

| Operation | Origin behavior |
|---|---|
| ReceiveMessage(m) | Complete valid incoming record is already supplied. Store/reuse the immutable record; append/apply ADMIT. If it creates incoming visibility in the active conversation without acknowledgement, append/apply AUTO_ACK before commit. |
| SendMessage(m) | Require the successful external acceptance and complete valid outgoing record described by FR-02; otherwise same admission path. Optional external delivery of outgoing records to other devices uses this same record-admission path without a new external send. |
| OpenConversation(c) | No active-status precondition. Capture exactly incomingIds[c] before mutation, reuse/allocate its immutable target encoding, set active=c, append/apply OPEN. The previous active conversation loses only local active status. |
| CloseConversation(c) | Require active=c. Set active=none, append/apply CLOSE. Replicated account state does not change. |
| DeleteMessage(c,m) | Require m in visibleIds[c]. Append/apply DELETE_ONE with that ID. |
| ClearHistory(c) | Capture exactly visibleIds[c], including outgoing and acknowledged messages. Reuse/allocate target encoding, append/apply CLEAR_HISTORY. Empty targets are allowed. |
| SetReminder(c) | Require reminder[c]=false. Append/apply SET. |
| ClearReminder(c) | Require reminder[c]=true. Append/apply RESET, using its pre-state ctx as cancellation coverage. |
| QueryConversation(c) | Return complete records in visibleOrder[c], unread[c], reminder[c] from one state. |
| QueryConversationList() | Return the unordered set of K `(c,unread[c],reminder[c])` summaries from one state. |

Automatic acknowledgement uses exactly the newly visible unacknowledged incoming ID produced by an ADMIT. This design incorporates one remote event per transition, so at most one AUTO_ACK is needed by that event. All earlier visible incoming messages of an active conversation are already acknowledged by induction. An already applied acknowledgement prevents a redundant auto event. Remote OPEN does not change active. Closing before incorporation prevents an auto-ack based on the old activity, even if the record bytes arrived earlier.

When an event is already incorporated (`sequence <= vv[origin]`), reception only resends a fixed APPLIED response and updates transport housekeeping. It has no account effect and creates no AUTO_ACK. An independent new ADMIT event for an already accepted ID similarly creates no new visibility. A deleted ID never returns to any visibility index.

## 7. Exact target reuse

First compare the current relevant membership generation with lastTargetVersion[c,kind]. If equal, reuse lastTarget directly: no membership change has occurred since its exact capture. Otherwise materialize the origin's pre-state target as canonical tuple T. Compare T by exact ID equality with the previous target; reuse the reference if equal, or use EMPTY/ONE for size zero/one, or store TARGET(newEventDot)=T. Update both lastTarget and lastTargetVersion to the captured reference/current generation, even if equality reused an older reference. The candidate event dot is known before creation because local transactions are serialized. No counter can wrap, decrease or be reset independently of these caches.

Reusing a target does not reuse an event: every invocation still has a fresh dot and ctx and the same exact target T as S2-r1. All blob arrays remain immutable and retained. A receiver uses the original target rather than recomputing it from current visibility. For OPEN or AUTO_ACK, ApplyAck returns immediately if the target reference is in coveredTargets. Otherwise it iterates the entire original target, applies its acknowledgement, and adds the reference to coveredTargets after the loop in the same transaction. This is safe because the cache certifies T is already contained in the monotone acked set. It skips no event logging, vector advance or dissemination obligation. Other event kinds never use this shortcut.

The generation equality and coverage-subset invariants are proved in D-05's S4 appendix and checked by `../stage_4/TargetCache.tla` and cache_experiment.py. This optimization removes repeated scans of unchanged targets; it does not share overlapping arrays, change wire traffic, or reduce historical retention. D-08 supersedes D-03's preliminary local-operation costs.

## 8. Synchronization protocol

### 8.1 Communication interface and framing

`SEND(destination,bytes)` submits an unreliable packet between replicas, possibly over relays. Its only network guarantees are A-06–A-07: after disruption, every pair is reachable, and infinitely repeating a fixed packet to a reachable endpoint yields infinitely many deliveries. The design does not assume direct physical links, simultaneous pre-reconnection availability, reliable routing delivery per attempt, clock bounds, or a special server. It uses A-07 at its stated reachable-endpoint boundary; any relay is merely part of that permitted network path. The origin retains the information, so relay storage is not a custody assumption.

Choose a positive finite payload chunk bound f as a protocol constant. Encode each object once into immutable bytes, split into deterministic nonoverlapping chunks of at most f bytes, and include object kind/key, current stream head dot, source/destination, total length, chunk count, and chunk index in each DATA packet. An empty encoding still has one chunk. The same chunk retransmission has exactly the same bytes and headers. Length and index bounds are checked before storage. A complete object is installed only after all chunks are present and the deterministic decoding succeeds. Conflicting bytes for an identical immutable key are excluded by A-03/A-08 and the algorithm; detecting them is an implementation-error check, not a Byzantine protocol.

Control packets are immutable tuples: `CHUNK_ACK(head,key,index)`, `NEED(head,key)`, `PROBE(head)`, and `APPLIED(head)`, with endpoints. They do not piggyback a changing timestamp or vector. Repeated responses have the same bytes, allowing A-07's fixed-packet clause to apply to replies as well as data.

### 8.2 Outbound streams

For each other replica q, r's head is event `(r,outApplied[q]+1)` if that event exists in events. Creating new local events does not replace this head. Start/retry its EVENT chunks; retain per-chunk acknowledgements for that head. Keep sending the fixed PROBE for the head until APPLIED arrives, even after all EVENT chunks have been acknowledged. On a valid NEED for a target or record referenced by the head, enqueue its immutable chunks once, retaining acknowledgement state rather than restarting it on repeated NEED.

Only a trusted APPLIED from q advances outApplied[q], monotonically. Since incorporation is causal and contiguous, an APPLIED for sequence n proves all this origin's events through n are incorporated there. Outbound state for covered heads may then be dropped. The next own-origin event becomes eligible. Old chunk acknowledgements, probes, and requests cannot decrease the prefix or reopen an old head.

### 8.3 Reception, object fetching, and incorporation

A received event with sequence at or below vv[origin] gets APPLIED immediately. Otherwise it is the next stream head; future sequence gaps cannot be emitted by this stop-and-wait sender to a retained-state receiver, because the sender requires APPLIED to advance. Assert this invariant, and do not reinterpret a gap as incorporation. Assemble its EVENT object, store the resulting pending event, and fetch missing referenced objects independently of causal eligibility.

A missing target blob is requested from the event's origin until complete. A missing record chooses one pending referencing head as `fetch[mid]`; all other pending admissions for that ID wait on the same record cache. Only this chosen source/head is requested, repeatedly, until the record is available. It cannot advance past that ADMIT while the record is missing at the destination, and it retains the record permanently. Thus no failover assumption is needed for progress after A-07 connectivity. If the complete record arrives externally in the meantime, the fetch is satisfied; subsequent redundant transfer bytes are ignored/acknowledged safely.

Receiving a complete record or target installs a cache object but does not apply any account effect. A fair ready-event scheduler checks heads from all origins. For a complete event whose ctx is dominated by vv and whose objects are ready, it takes the local transaction, rechecks readiness, applies the full event, advances vv, logs it, and generates/applies any required AUTO_ACK before releasing the transaction. Only after the durable commit does it send APPLIED to that event's origin. A PROBE received later resends APPLIED if covered; otherwise it refreshes any still-missing object request. Dependency absence is not resolved by skipping an event.

There is no separate request protocol for missing causal predecessor events: their origins already have persistent own-origin streams to every replica. All those streams must be serviced independently. A causal wait on one incoming head does not block reception, object assembly, other eligible heads, or local user operations.

### 8.4 Fair service, retries, and progress

Use round-robin service of local invocations, incoming packet processing, complete-ready-event checks, and outbound/request/probe tasks. Local invocations and packet arrivals enter FIFO queues; each has finitely many predecessors at insertion in a finite execution prefix. Each remote origin gets readiness checks independently. Within transmission work, pending frames are in a FIFO round-robin queue: service one, then append it to the tail if still required. Insert new tasks at the tail and never reset an existing task's position. A fixed pending task therefore receives infinitely many service opportunities if it remains pending. Operations/chunk handling are finite local work; no queue class waits for a remote reply while holding the local transaction.

If a required DATA chunk never gets acknowledged, it is sent infinitely often. Under A-07 it is delivered infinitely often and the receiver sends the same CHUNK_ACK infinitely often; either that acknowledgement or a later APPLIED eventually arrives. A lost NEED is repeated unchanged. On its delivery the source retains the requested chunk tasks until acknowledged or the head is incorporated. If the update has already incorporated but APPLIED was lost, unchanged PROBE repetitions elicit unchanged APPLIED repetitions. A finite object thus eventually assembles whenever required. Repeated NEED does not replace its chunk identity or erase received progress.

For an arbitrary accepted event u and destination q, induct over u's finite causal past and its earlier own-origin events. Those predecessors eventually incorporate at q, allowing u to become its source's head and satisfy ctx. u's immutable event and objects eventually arrive by the preceding argument. Readiness remains enabled until fair processing incorporates u. There is no cycle among causal predecessors; any cross-stream wait cycle would contradict strict causal precedence. Each new AUTO_ACK is another accepted finite-past event covered by the same argument. Continued new work is queued behind existing heads/tasks and cannot invalidate this induction. This establishes the proposed CR-02 progress argument, rather than assuming updates eventually arrive.

## 9. CRDT laws and refinement argument

The account core is

```text
X = (accepted, deleted, acked, setMax, clearMax)
X <= Y iff each set is included and each vector entry is <= its counterpart.
join(X,Y) = (set unions, componentwise vector maxima).
```

Union/max are associative, commutative and idempotent. Each event contributes a fixed inflationary delta: an admitted ID, exact acknowledged/deleted IDs, a setting dot's sequence, or a RESET's fixed ctx. Different admissions of one ID add the same set element. The record/target/event maps also combine by compatible immutable union. Metadata vv represents complete prefixes and is only advanced together with complete effects; joining vv alone or replacing account state with a received vector is not a defined operation. Query indexes, active status, and network queues are not independent joinable CRDT state.

For any fixed set of incorporated valid events, X is its join and equals the Stage 1 accepted/deleted/acknowledged projections. For reminder settings from origin o, all their sequences are totally ordered. RESET covers exactly those with sequence <= its ctx[o], because causal incorporation has no gaps. The union of all incorporated resets covers the prefix through clearMax[c][o]. There is an uncancelled incorporated setting from o iff the largest setting sequence setMax[c][o] exceeds that coverage; keeping only the maximum loses no reminder meaning. This proves equivalence to D-02's setting/cancellation sets, including concurrency and transitive cross-conversation causality.

Indexes are updated by the exact before/after membership predicates in Section 5. ADMIT requires a complete locally stored record, so every visible record is complete. Deletion is permanent by message ID, independent of admission dot. All incoming visibility in active is acknowledged before a boundary; induction from empty active state proves unread=0 there. Local SET's fresh dot exceeds every previously observed reset's coverage of its own origin. Local RESET's ctx covers all incorporated settings, so it clears the local reminder; concurrent unseen settings remain uncovered. Other conversations' projections never change as a side effect.

Thus the construction has a direct refinement argument for D-02 P-01–P-12. Its union/max algebra gives convergence for the same complete update set; generated acknowledgement events must be included in that comparison. Fair dissemination gives P-14, and finite quiescent update sets then give P-15. Finite local loops over available state give P-13. A finite number of external/user events creates only finitely many additional auto-acks: at most one first visible transition per incoming message per replica, and duplicate transport generates none. The proof claims remain subject to the independent verification/repair work required in Stage 3.

## 10. Cleanup, limitations, and requirement handoff

Safe cleanup in S4-r1 is limited to:

1. Partial assemblies and pending event references for a head once vv covers it; the event is in events and any complete objects are retained.
2. Outgoing chunk queues/bitmaps and probes once peer APPLIED covers the head; the durable source log remains.
3. A missing-object request/fetch entry once its complete object is cached or its head is already incorporated. Delayed responses can only add compatible cached data or elicit APPLIED.
4. Previous lastTarget cache pointers when replaced; their referenced immutable arrays remain in targets. Coverage markers may be discarded without changing acknowledgement effects; retaining them gives the stated repeated-target cost bound. Invalidating a lastTarget cache requires marking its generation invalid together with the pointer; this revision keeps those caches initialized and updated rather than dropping them.

Do not remove any events, complete records, target arrays, accepted IDs, acknowledgement IDs, deletion IDs, or reminder vector information. Every visible full record remains local, and every record originally supplied to an origin remains available to its receivers. Deleted payloads can therefore still be transmitted on retained-state reconnection in this revision; this is a cost limitation, not a payload omission claim. Safe future deleted-payload removal needs a new proof/protocol as discussed in D-03. Forgetting deletion identity remains unsafe under future external redelivery even after all-replica agreement.

No global locking/barrier/consensus is used; all completion depends on finite local work (FR-09; DC-02). Replica sequences order only one origin's events; they are not a centralized definitive order (DC-03). No physical clock enters correctness or conflict resolution (DC-04). The core laws and operations are explicit, rather than delegated to a CRDT library (DC-01, DC-05). Message source retention and demand transfer meet the stated SR-06 responsibility without external refetch. D-03 supplies preliminary ER-01–ER-06 costs and the equivalent full-state reference.

All Section 15.2 definition items are addressed here and in pseudocode. The final cost/evidence/limitation ledger is in Stage 4 D-08–D-10. No material semantic blockers or pending decisions were found. The concrete packet/queue/index implementation remains unmechanized; bounded event and cache checks are not production-code certification. Remaining bottlenecks include O(N) event contexts, permanent historical metadata/payloads, changing-target duplication and stop-and-wait latency. Final independent acceptance is not asserted.
