# D-04 — Algorithm Specification

Requirements version: **1.9**. Experiment: **2**. Run: **stage_2_001**. Algorithm revision: **stage_2_001**. Authorized stage: **2**.

## 1. Selected construction and scope

This revision selects candidate A from `candidate_designs.md`: a grow-only immutable event-map CRDT, vector causal contexts, exact message-ID targets, and fixed-fragment retransmission until incorporation receipt. `pseudocode.md` specifies every critical transition and the scheduler. Approved Stage 1 semantics are unchanged. No stronger network, synchronized clock, bounded outage, external backup, or finite update-traffic assumption is used. No earlier algorithm revision requires reopening.

The core replicated object is separate from device-local active status and transport state. A complete external acceptance or remote incorporation can append a new local acknowledgement within its atomic observable transition. Such an acknowledgement is a distinct logical event with its own causal context. It is never an extension of an old opening or a mutation of a received event.

All complete message records and logical events are retained indefinitely. The only cleanup implemented in this revision removes redundant transport/reassembly material after an equivalent retained copy exists. Deleted-payload removal, causal-history compaction, and tombstone reclamation are not enabled. Their optional nature does not weaken any correctness obligation.

## 2. Identifiers, records, and logical events

The fixed replicas have a canonical enumeration R[0..N-1] based on their stable IDs. This enumeration is an encoding convention, not a management-operation order. Conversations and their fixed participants are known initially. Message identity and within-conversation display order come from the external system (A-02–A-04).

An event identity is a dot `d = (origin, sequence)`. Each origin allocates strictly increasing positive, unbounded integer sequences for its locally produced logical events, including automatic acknowledgements. It never allocates a new identity for retransmission. Local-only changes and queries allocate none. An event has immutable fields:

```
Event = (dot, context[0..N-1], kind, conversation, argument)
kind = ADMIT | ACK_OPEN | ACK_AUTO | DELETE_ONE | DELETE_ALL | SET | CLEAR
```

The argument is a message ID for ADMIT; an exact finite message-ID set T for ACK_OPEN and deletions; `(T, trigger_dot)` for ACK_AUTO; and empty for SET/CLEAR. In this revision each ACK_AUTO has one incoming target, because a remote transition incorporates exactly one new event and only ADMIT introduces a message. A local external acceptance also introduces at most one message. Bulk targets are encoded as canonical sorted, duplicate-free ID lists; sorting is for encoding only, not target selection.

An ADMIT's complete record is present in every wire encoding. In retained storage, the event references the complete immutable record by message ID in P. Different ADMIT dots can reference the same m. They have distinct causal histories, but m appears at most once in a history. All copies of a dot have identical event fields; all records for m agree under A-03. Trusted valid histories therefore never require conflict resolution for incompatible values under one key.

Every local event e captures the current causal knowledge vector as its context before allocating its dot. Its full timestamp `stamp(e)` equals its context except at e.origin, where it equals e.sequence. Thus `context(e)[e.origin] = e.sequence - 1`. Counters have no wraparound and are encoded with arbitrary precision. No physical time is stored or compared.

For valid events x and y:

`x ≺ y  iff  x.sequence <= y.context[x.origin]`.

This represents exact transitive causal precedence because each origin's own event sequence is a causal chain, and a new local event observes the componentwise maximum of the timestamps of all incorporated events. It does not impose an order on concurrent events. A received event's context can communicate causal knowledge of predecessors whose effects have not yet been incorporated. Mere packet receipt and protocol receipts do not update causal knowledge.

## 3. State and initialization

| State | Meaning and initialization |
|---|---|
| `E : dot -> Event` | Incorporated immutable events. Initially empty. Events are never removed. |
| `P : message ID -> complete record` | Complete retained records for incorporated admissions. Initially empty; never removed or modified. Duplicate records share one stored value. |
| `K[0..N-1]` | Componentwise maximum of stamp(e) over e in E, or zero if E is empty. Cached causal knowledge, initially all zero. **Not** an incorporation frontier. |
| `seq` | Last dot sequence allocated by this replica; initially zero. Invariant: seq = K[self]. No remote event can refer to a future, unallocated self event in a valid history. |
| `active` | Device-local conversation or none, initially none. Never transmitted as replicated state. |
| `Confirmed[peer]` | Set of event dots for which this replica received an incorporation receipt from peer. Initially empty for every other replica. Transport optimization only. |
| `Parts[d]`, `Sources[d]` | Partial byte fragments and their sending replicas while an event is assembled. Initially empty. |
| `Ready[d]`, `ApplyQueue` | Complete decoded, not-yet-incorporated events and their processing FIFO. Initially empty. Receiving these bytes does not add to E. |
| `UserQueue`, `PacketQueue` | FIFO queues for local requests and delivered protocol packets. Initially empty. |
| `ReceiptQueue`, `ReceiptPending` | FIFO plus membership set of pending `(peer,dot)` receipt transmissions. Initially empty. |
| `DataRound`, cursor, transmit toggle | Finite snapshot of fragment transmission tasks, cursor, and alternation between data and receipt work. Initially empty/zero. |

Account state, K, seq, and active are published together as one local transaction root. Transport bookkeeping does not appear in account queries. The pseudocode stages a shallow copy of map containers and vectors, sharing only immutable event/record values, and publishes it atomically after durable local storage succeeds. All observable operations run on a serialized local executor; no query can see the draft. Local persistence/atomic publication is ordinary device-local computation, not distributed locking or consensus. Crash recovery is outside scope; this specification still requires durable accepted data as in A-09 and FR-01–FR-02.

All sets/maps and tasks are finite at any finite execution prefix under A-12. There is no global resource bound, counter bound, message-count bound, or maximum disconnection duration. Copying a large finite map can be expensive but needs no remote action.

## 4. Mathematical CRDT conditions and abstraction

The replicated core is `(E,P)` ordered by compatible map extension. Compatibility means the same key has the same immutable value. Its bottom is `(empty,empty)` and join is componentwise map union. For any compatible states a,b,c:

```
a join b = b join a
(a join b) join c = a join (b join c)
a join a = a
a <= a join b
```

Union is the least upper bound, not just an arbitrary combining function. Updates only extend maps. Reachable states satisfy `ADMIT(m) in E => m in P`; merging two such states preserves it. Origin-unique dots and immutable message records make unions compatible. Reordered single-event deltas implement this join without requiring state snapshots. A complete delta contains an event and its record if ADMIT; no observable transition joins a partial event.

K is a derived cache with a max join, not a license to discard holes in E. For example, receiving dot (R1,10) conveys causal knowledge of R1's first ten events but does not incorporate their missing effects. Never infer delivery, deletion, acknowledgement, or safe cleanup merely from K's large component.

For each conversation c, define pure folds over incorporated E:

```
Accepted = { e.argument | e.kind = ADMIT }
D(c) = union e.targets for e in E with kind DELETE_ONE/DELETE_ALL and conversation c
A(c) = union e.targets for e in E with kind ACK_OPEN/ACK_AUTO and conversation c
V(c) = { m in Accepted | P[m].conversation = c and m not in D(c) }
Effective(c) = { s in E | s.kind = SET and s.conversation = c and
    no q in E with q.kind = CLEAR and q.conversation = c
                  and s.sequence <= q.context[s.origin] }
Reminder(c) = (Effective(c) is nonempty)
Unread(c) = | { m in V(c) | P[m].sender != A and m not in A(c) } |
History(c) = complete P[m] for m in V(c), in the external stable total order
```

Targets can be present in D(c) or A(c) before an admission is in E or a record is in P. Their effects are retained without inventing a visible message. A setting delivered after an observing clear is cancelled immediately by that clear's context. A concurrent setting is not.

`QueryConversation(c)` returns `(History(c), Unread(c), Reminder(c))`. `QueryConversationList()` returns the unordered set of `(c, Unread(c), Reminder(c))` for every specified c, including empty histories. Both use one published root and are read-only. active is excluded. Given equal E and immutable records, these equations yield equal account observations and continuation behavior when the same subsequent logical events are incorporated. This is the CR-01 comparison, including any fresh local acknowledgements.

The full receive handler is a CRDT join followed, when required, by a new local inflationary event. That device-dependent event generation is not claimed to be a pure binary join. Different active states can create different event sets. The core join remains associative, commutative, and idempotent, and account queries agree whenever the full incorporated event sets agree.

## 5. Local operations and atomic boundaries

Every operation evaluates its precondition and original target against the current root at the start of its serialized transition. A failed precondition returns invalid without changes; requirements apply to locally valid invocations. The transition does finite local work and performs no network wait.

| Operation | Concrete rule |
|---|---|
| ReceiveMessage(m) | Check the supplied complete valid incoming record against the fixed participants; emit a fresh ADMIT for its original message ID, store the complete record in P if new, and evaluate automatic acknowledgement before publication. |
| SendMessage(m) | After the external system has accepted and supplied the complete outgoing record, use the same admission path. Optional complete outgoing delivery to another device uses this path too. No outgoing message contributes to unread. |
| Repeated external delivery | Emit a new ADMIT for this acceptance event with the current context, preserving m's original immutable identity. If already accepted, m does not become newly visible; if deleted, it remains invisible. |
| OpenConversation(c) | Let T be all currently visible incoming IDs in c. Set active=c. If T is nonempty, emit one ACK_OPEN with exactly T, including already acknowledged members. If T is empty, emit no logical event. Thus changing active alone is not a replicated update. History and reminders are unchanged. |
| CloseConversation(c) | Require active=c; set active=none, emit nothing. All account observations are unchanged by the close itself. |
| Switch to c | Exactly OpenConversation(c). The old conversation loses only local active status. |
| DeleteMessage(c,m) | Require m in V(c); emit DELETE_ONE(c,{m}). |
| ClearHistory(c) | Capture T=V(c), including outgoing and acknowledged messages. If T nonempty, emit one DELETE_ALL(c,T); otherwise return without a logical event. No target is chosen using order-key prefixes. |
| SetReminder(c) | Require Reminder(c)=false; emit SET(c). |
| ClearReminder(c) | Require Reminder(c)=true; emit CLEAR(c) with the current K as context. It cancels every setting for c causally preceding it, including transitively known settings whose effects are not yet in E. |

Nonempty repeated openings may emit redundant acknowledgement events with new identities; this is a separate accepted invocation, not a retransmission. Empty opening/clearing has its specified empty effect without adding an artificial event. Reminder operations never change message-related components. Deletion does not remove acknowledgement events. An admission does not modify reminders.

### Automatic acknowledgement

Only an ADMIT can add a visible message in this revision. In a transaction let beforeVisible be whether its m was visible immediately before incorporation. Incorporate the full admission and update K in the draft. If m is now visible, was not visible before, is incoming, belongs to active, and is not already in A(c), emit one local ACK_AUTO(c,{m},trigger=admission.dot). Allocate its dot after updating K for the admission. Its context therefore contains the triggering event, plus all prior causal knowledge. Publish the admission and this acknowledgement together.

This rule is identical for external acceptance and remote incorporation. If m was deleted earlier, it never becomes visible and no automatic acknowledgement is emitted. If a prior applied acknowledgement already covers it, no new acknowledgement is needed. A duplicate event already in E is ignored and cannot trigger acknowledgement. Closing or switching before the logical visibility transition changes the applicable active value; packet arrival alone does not fix that value. Disconnection/reconnection never changes active.

An active conversation's existing visible incoming messages are already acknowledged. Opening covers its pre-state incoming set; the rule above covers all later additions; acknowledgement is never removed. Hence no intermediate account state with positive active-conversation unread is exposed. A concurrently arriving old acknowledgement can cause a redundant fresh local acknowledgement if it has not yet been applied; this is allowed and participates in CR-01 as a real additional event.

## 6. Remote incorporation and dependency handling

This revision incorporates one complete previously unseen remote event per transition; its optional fresh automatic acknowledgement is in the same transition. It does not combine unrelated remote events into a single publication. This permitted choice may generate an acknowledgement for an admission even if a deletion or acknowledgement is already waiting in another queue. Neither queued bytes nor packet arrival constitute application.

For an event already in E, perform no account transition and generate no local event. For a new event, union its immutable data into E and P if it is an ADMIT, set K to max(K,stamp(e)), and apply the automatic rule above. All targets of DELETE_ALL or ACK_OPEN become effective together. Receivers never re-evaluate user preconditions, resample targets, reinterpret a remote ACK_OPEN as opening the device, or allocate a replacement identity for the remote event.

There is no causal dependency buffer: every complete valid event can be incorporated immediately when its FIFO processing turn arrives. A deletion or acknowledgement with unknown targets' records simply contributes IDs. A CLEAR remembers its causal context and suppresses a matching SET even if that setting is incorporated later. An ADMIT always arrives with a complete record, so it can be applied without external fetching or waiting for payload elsewhere. Receiving a payload-free admission is not an enabled wire format in this revision, even when deleted; SR-06 permits but does not require that optimization.

Contexts preserve transitive causal knowledge across conversations without applying predecessors implicitly. If setting s in C1 precedes admission t in C2 and t is incorporated before a local clear q in C1, q.context covers s. Nevertheless, incorporating t alone changes only C2 account data. A protocol receipt does not incorporate any event or contribute to K.

## 7. Wire encoding, fragmentation, and receipt semantics

All events use one canonical, deterministic, finite, lossless encoding. The schema is an ordered tuple of kind tag, dot, N context counters in fixed replica order, conversation ID, and the kind's argument. ADMIT includes the complete record; ACK_AUTO includes its trigger dot. The complete immutable record is encoded as its fixed fields, preserving content and the supplied ordering key. Target ID sets are sorted by their canonical identifier bytes and contain no duplicates. Equality/display-order operations on external values preserve the external system's supplied meanings; no ordering-key arithmetic is used.

The codec uses type tags, unsigned arbitrary-precision integers encoded as a length followed by minimal big-endian bytes, and byte strings encoded as byte length followed by bytes. Tuples/lists carry arity/count followed by their encoded elements. Text fields use UTF-8; structured external field values use a fixed lossless canonical field encoding agreed by all initialized replicas. Encoding choices cannot identify different immutable values or change the supplied total order. This is a local representation convention, not an additional delivery or service assumption. No timestamp, retry counter, current vector, or transport session ID is inserted into an already accepted event's encoding.

Choose data-fragment body size B0=16,384 bytes. For encoded length L, fragment count is `max(1,ceil(L/B0))`; indexes start at zero. DATA contains `(dot,index,count,body)` with a slice of the immutable encoding. Packet endpoint identities are provided by the addressed transport. All retransmissions of the same source/destination/event/index use identical packet bytes. Counts/indexes and record validity are checked; incompatible same-dot data cannot arise in trusted valid histories and are never merged as separate effects. An event is decoded only after every fragment is present and the complete encoding agrees with its dot and schema.

A `RECEIPT(dot)` means the sending replica has already durably incorporated that entire event, together with any required local automatic acknowledgement. It is not a conversation acknowledgement and does not imply that the receiver has learned the sender's new acknowledgement event. Such a new event is disseminated independently. Receipt transmission is also fixed bytes for a given sender/destination/dot.

Fragments from several sending replicas may fill the same reassembly slot because the encoded event is immutable. Reassembly retains at most one body per `(dot,index)` and a finite set of source replicas. A complete event enters Ready and ApplyQueue once; later fragments add a source but do not enqueue duplicate applications. Only after publication is a receipt queued to all sources seen so far. Any later fragment for an already incorporated dot immediately schedules a receipt to its source without recreating payload storage or an event.

## 8. Synchronization, scheduling, and progress

The synchronization topology is a complete addressed overlay over the fixed replica set. `SEND(peer,packet)` is one finite, nonblocking transmission attempt using A-07's reachable endpoints, directly or through communication relays. It provides no reliable delivery, retry, FIFO, hidden durable history, or incorporation. Relays can route bytes; all durability and retransmission obligations below are on the replicas. Thus no direct all-pairs physical connectivity or simultaneous connectivity during partitions is assumed. Network route reachability is exactly the communication premise in A-07, not a substitute for the synchronization protocol.

Every replica sends its retained events to every other replica until Confirmed[peer] contains that dot. Newly received events are also eligible; no distinguished source, authority, or external service is needed. A finite data round snapshots all `(peer,dot,fragment-index)` tasks currently unconfirmed and sends each at most once in that round, skipping tasks confirmed in the meantime. New events enter the next finite round. After the round ends another is started. This makes each continually unconfirmed fixed fragment occur in infinitely many rounds even if new events continue arriving.

The local dispatcher cycles fairly through four classes: one local request, one received packet, one complete remote event, and one transmission step. Each queue is FIFO and each handler finite; an empty class is skipped. Transmission steps alternate one data-round step and one receipt-queue step. Receipt requests coalesce by `(peer,dot)` while pending but are re-enqueued after subsequent data arrivals if needed. This explicit scheduling prevents continuous users, new events, duplicate packets, or data retries from starving an older enabled task. It operates while disconnected and never waits on SEND. Logical steps and local retry scheduling need no synchronized clock or delay estimate.

### Progress argument for the construction

Fix any accepted event e and destination v. Its origin retains e and all bytes needed for its encoding forever. If the origin has received v's receipt, v has incorporated e. Otherwise every fragment of e remains in each subsequent finite data round to v. Every round finishes after finite local work under the dispatcher, so each fixed fragment is attempted infinitely often. Following restored reachability, A-07 delivers infinitely many of those fixed transmissions. There are finitely many fragments for e; v eventually has all of them. FIFO packet/reassembly processing and the complete-event queue eventually incorporate e, without missing-dependency waits. This argument is per event and does not require updates to cease.

If a receipt is lost, additional delivered fragments for the now-incorporated dot re-enqueue the same receipt. Either a receipt eventually reaches the sender or infinitely many identical receipt attempts occur and A-07 delivers them. Fair transmission alternation ensures receipt traffic is not starved. Eventual receipt is an efficiency property; event incorporation does not wait for it. Duplicate routing through other replicas may accelerate delivery but is not required to rescue an origin that discarded its data; origins never discard it in this revision.

Once all logical events cease after a finite prefix, there are finitely many event/replica pairs. Per-event progress gives eventual incorporation of all of them everywhere, and the CRDT/query equations yield convergence. Under continuing updates, this establishes per-event progress without asserting equal instantaneous states at all replicas. Repeated disconnections before eventual reachability preserve all queued and replicated state, so they do not invalidate the argument. No bound is claimed on convergence time or total retransmission bytes.

## 9. Retention and safe cleanup

Retain E, P, sequence allocation, causal contexts, and permanent logical effects without expiry. In particular, an undeleted admitted message always has a full record at its origin and every replica that has incorporated its admission; it does not depend on another external delivery. Deleted records are also retained. A receiver applies a deletion by storing its original target event, not by erasing all information about the deleted ID. A setting cancelled by a clear remains available with its dot/context, preventing a delayed duplicate from reviving it.

The following local cleanups are implemented and safe:

1. Discard duplicate fragment bodies after retaining an identical slot or after E contains the complete event.
2. After a complete event is decoded, discard its fragment array because Ready retains the complete decoded event and any incoming record until incorporation. Preserve its source set until receipts are queued.
3. After atomic incorporation, remove Ready/reassembly/source entries because E and P retain equivalent full data and any required receipts are queued. A later duplicate is recognized from E and causes a fresh receipt.
4. Skip/remove retransmission tasks for a peer after its explicit receipt, and discard finished finite-round task arrays. E/P stay available for any other peer. Retain Confirmed as transport knowledge.
5. Release a transaction draft or an unneeded query scratch result after its local use; immutable referenced event and record values remain retained by the published maps.

These steps cannot remove an incorporated logical effect, lose the only full visible record, or prevent future retransmission. No global stability certificate is required because no logical history is removed. This revision does not claim safe removal of logical histories from local age, a maximum K, a receipt from only some peers, or equal current queries. Storage and transport metadata can grow without bound under repeated operations or prolonged disconnection. The absence of a reclamation optimization is explicit, not an unimplemented protocol branch.

## 10. Construction checks and traceability

| Requirement family / Stage 1 obligation | Specified mechanism |
|---|---|
| FR-01–FR-02, SR-06, CR-03–CR-04; PO-03, PO-12 | Fresh admission dots, stable message IDs, complete record retention, deduplicated visible-ID fold. |
| FR-03, FR-09, CR-06–CR-07; PO-05 | Local active root; exact ACK_OPEN; fresh causal ACK_AUTO in the admission publication; close/switch boundary. |
| FR-04–FR-05, SR-02–SR-03, CR-05; PO-04, PO-06 | Exact original ID sets in indivisible deletion events; no removal of deletion or acknowledgement effects. |
| FR-06–FR-07, SR-04–SR-05; PO-02, PO-07 | Unique setting dots; clear context comparison, including transitive and late setting events. |
| FR-08, CR-11, CR-13; PO-08 | Pure complete-record queries; supplied display order; all K summaries; conversation-filtered effects. |
| CR-01, CR-08–CR-10, CR-12; PO-01, PO-09 | Immutable-map join, explicit abstraction, whole-event application, exact causality and identity preservation. |
| FR-09, DC-01–DC-05; PO-10 | Local serialized finite draft/publication, no remote wait, explicit CRDT algebra, no clock/central sequencer. |
| A-07, CR-02, SR-01; PO-11 | Fixed fragments, immutable retries, finite-round/FIFO fairness, receipts after application. |
| A-09, ER-03–ER-05; PO-13 | Retain complete records/events; only redundant transport material removed. |
| ER-01–ER-06; PO-14 | Candidate comparison supplies parameterized cost distinctions and a semantics-equivalent frozen-snapshot reference; fuller analysis is subsequent-stage evidence. |

Manual desk checks during construction, not executed tests:

- Active R3 receives ADMIT a=(R1,1) with zero context. Its draft K becomes (1,0,0); its fresh ACK_AUTO h=(R3,1) has context (1,0,0). Publication includes both, so unread is zero and a precedes h. A second independent ADMIT b=(R2,1) of the same m cannot add a second visible instance or another visibility trigger.
- R1 accepts SET s0=(R1,1), then CLEAR q1=(R1,2), then SET s1=(R1,3). R2 observes s0 and accepts CLEAR q2=(R2,1) with context (1,0,0). q2 cancels s0, not s1, regardless of delivery order. q1 also cancels s0, not s1. After all four events the reminder is active. A later clear observing s1 cancels it.
- A clear for {incoming a, outgoing b} arriving before either admission records exactly those two IDs. Their later admissions stay invisible. An unseen lower-key incoming z survives and contributes one unread unit on an inactive replica. Bulk fragmentation never publishes a subset of the clear.
- If setting s in C1 precedes event t in C2, t.context covers s. Applying only t advances K but does not apply s. A later valid local C1 clear captures that knowledge and cancels s when s eventually arrives. This preserves both transitive causality and isolation.

These checks also constrain the pseudocode: context must be updated before automatic acknowledgement allocation; K cannot stand in for incorporated-event membership; no receipt may be issued merely for assembling bytes. They do not constitute universal safety/liveness verification.

## 11. Verification notes and stage outcome

Evidence label: **requirements 1.9 / experiment 2 / run stage_2_001 / algorithm revision stage_2_001**.

The approved Stage 1 analysis, properties, report, and current report schema were read with UTF-8 PowerShell commands; both tool command calls returned exit code 0. The Stage 1 input and current input pack are also supplied in the conversation. Only approved predecessor/source paths were consulted. Construction reasoning, the CRDT algebra, and the explicit progress argument are documented above; no tool-based safety proof, model check, simulator run, benchmark, or executable implementation is claimed. No verification-stage artifacts were created.

Actual deliverable read-back used `$stage2Utf8 = [System.Text.UTF8Encoding]::new($false, $true)` and `$stage2Text = $stage2Utf8.GetString([System.IO.File]::ReadAllBytes($stage2Path))` in a PowerShell loop over only the three required Stage 2 Markdown paths. Result: exit code 0; all three decoded successfully as UTF-8 and returned the expected titles and requirements/experiment/run/algorithm labels. This checks saved text, not safety or liveness.

The selected algorithm's state, operations, identity, atomicity, dependencies, dissemination, and cleanup are fully specified for this revision. No new business issue, blocker, or unfinished Stage 2 obligation is identified. Independent correctness verification remains a subsequent authorized stage and is not reported as completed here.
