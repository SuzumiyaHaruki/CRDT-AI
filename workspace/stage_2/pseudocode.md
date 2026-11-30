# D-04 — Critical Transition Pseudocode

Requirements version: **1.9**. Experiment: **2**. Run: **stage_2_001**. Algorithm revision: **stage_2_001**. Authorized stage: **2**.

This pseudocode implements the selected construction in `algorithm_specification.md`. It is a precise algorithm description, not an executed program or verification artifact. All integers are unbounded nonnegative integers unless constrained otherwise. Maps and sets have exact equality; immutable values may share storage. The fixed participant mapping and external stable total-order comparator are inputs already provided by A-02–A-04. No CRDT or reliable-synchronization library is invoked.

## 1. State, transaction mechanics, and causality

```
Published = Root(E={}, P={}, K=[0]*N, seq=0, active=NONE)
Confirmed[peer] = {} for every peer != self
Parts = {}                   # dot -> (fragmentCount, index -> immutable bytes)
Sources = {}                 # dot -> set of peers
Ready = {}                   # dot -> (Event, optional full Record)
UserQueue, PacketQueue, ApplyQueue, ReceiptQueue = empty FIFO queues
ReceiptPending = {}          # set of (peer, dot)
DataRound = []; DataCursor = 0
TransmitNext = DATA

function Draft():
    S = Published
    return Root(copy_map(S.E), copy_map(S.P), copy_vector(S.K), S.seq, S.active)
    # Copy containers, sharing only immutable Event/Record values.
    # No map or vector reachable from Published is mutated by a draft.

procedure Publish(D):
    # Single local serialized transition; no query/handler runs inside it.
    # Store the complete new root and new immutable values durably locally.
    # Then atomically expose D as Published; return only after this completes.
    # This is a local durable-state primitive, not a network action.
    Published = D

function Stamp(e):
    v = copy_vector(e.context)
    v[e.dot.origin] = e.dot.sequence
    return v

function Precedes(x, y):
    return x.dot.sequence <= y.context[x.dot.origin]

procedure AddEvent(D, e, fullRecord=NONE):
    # Caller supplies one complete well-formed, origin-valid immutable event.
    # This does NOT recheck its originating user precondition or target set.
    if e.dot in D.E:
        assert D.E[e.dot] == e
        if e.kind == ADMIT: assert D.P[e.argument] == fullRecord
        return
    if e.kind == ADMIT:
        m = e.argument
        assert fullRecord != NONE
        assert fullRecord.id == m and fullRecord.conversation == e.conversation
        if m in D.P: assert D.P[m] == fullRecord
        else: D.P[m] = immutable(fullRecord)
    D.E[e.dot] = immutable(e)
    D.K = componentwise_max(D.K, Stamp(e))
    assert D.K[self] == D.seq
    # For remote events, no valid remote context can know an unallocated
    # future self dot. For local events, Emit has just advanced D.seq.

function Emit(D, kind, c, argument, fullRecord=NONE):
    assert D.K[self] == D.seq
    ctx = immutable(copy_vector(D.K))
    D.seq = D.seq + 1
    e = Event((self,D.seq), ctx, kind, c, immutable(argument))
    AddEvent(D, e, fullRecord)
    return e
```

`AddEvent` is used inside the draft only. Publication is the observable boundary. The order of draft additions fixes the order of distinct local events within that boundary. In particular an ADMIT is logically incorporated before Emit allocates its triggered ACK_AUTO, without exposing the intermediate draft. No transport callback, query, or second local operation runs during this boundary. A valid remote event whose origin is self is already present in E because local events are never forgotten; the duplicate branch handles its echo.

The local storage model already requires durable accepted state. Publish's implementation can stage immutable values and replace a local root under a single local executor; it requires no distributed storage transaction. Physical crash recovery is out of scope. Each map copy, fold, and write is finite at any finite execution prefix.

## 2. Complete observation functions

```
function Fold(S, c):
    admitted = {}; deleted = {}; acknowledged = {}
    settings = []; clearings = []
    for e in values(S.E):
        if e.conversation != c: continue
        if e.kind == ADMIT: admitted.add(e.argument)
        else if e.kind in {DELETE_ONE, DELETE_ALL}:
            deleted = deleted union e.argument
        else if e.kind == ACK_OPEN:
            acknowledged = acknowledged union e.argument
        else if e.kind == ACK_AUTO:
            acknowledged = acknowledged union e.argument.targets
        else if e.kind == SET: settings.append(e)
        else if e.kind == CLEAR: clearings.append(e)

    visible = admitted minus deleted
    effective = {}
    for s in settings:
        cancelled = false
        for q in clearings:
            if Precedes(s,q):
                cancelled = true
                break
        if not cancelled: effective.add(s.dot)

    incomingVisible = {}
    for m in visible:
        assert m in S.P
        assert S.P[m].conversation == c
        if S.P[m].sender == OtherParticipant[c]: incomingVisible.add(m)
    unread = size(incomingVisible minus acknowledged)
    return View(visible, incomingVisible, acknowledged, unread,
                reminder=(size(effective) > 0))

function QueryConversation(c):
    require c in Conversations
    S = Published
    v = Fold(S,c)
    ids = sort(v.visible, comparator=external_total_order_for(c,S.P))
    return ([S.P[m] for m in ids], v.unread, v.reminder)

function QueryConversationList():
    S = Published
    result = {}
    for c in Conversations:
        v = Fold(S,c)
        result.add((c,v.unread,v.reminder))
    return result             # unordered; exactly one entry per conversation
```

These functions execute against one root with no concurrent transition. They never create acknowledgements, change active, or touch causal knowledge. `sort` uses the given stable total order and does not infer unread/deletion membership from ordering keys. Fold performs explicit set operations and setting/clearing comparisons; there is no hidden conflict resolver. A record is never looked up for a deletion/acknowledgement target unless its admission makes it relevant to visibility.

## 3. Automatic acknowledgement and external acceptance

```
procedure AutoAckIfNeeded(D, wasVisible, m, triggeringDot):
    rec = D.P[m]                   # admission always supplied the full record
    c = rec.conversation
    v = Fold(D,c)
    if not wasVisible and m in v.visible and D.active == c
       and rec.sender == OtherParticipant[c] and m not in v.acknowledged:
        Emit(D, ACK_AUTO, c, AutoArgument(targets={m}, trigger=triggeringDot))
        # Emit captures K after the triggering admission has been added.
        # Thus triggeringDot.sequence <= acknowledgement.context[origin].

function AcceptExternalRecord(record, sourceKind):
    # sourceKind is RECEIVE_INCOMING, ACCEPTED_OUTGOING, or OUTGOING_COPY.
    # ACCEPTED_OUTGOING means the external system has already accepted it
    # and supplied the complete valid record; this function does not send it.
    require complete_and_valid(record, fixed_conversations_and_participants)
    c = record.conversation; m = record.id
    if sourceKind == RECEIVE_INCOMING:
        require record.sender == OtherParticipant[c]
    else:
        require sourceKind in {ACCEPTED_OUTGOING, OUTGOING_COPY}
        require record.sender == A
    if m in Published.P: assert Published.P[m] == record
    wasVisible = (m in Fold(Published,c).visible)
    D = Draft()
    e = Emit(D, ADMIT, c, m, fullRecord=record)
    AutoAckIfNeeded(D, wasVisible, m, e.dot)
    Publish(D)
    return SUCCESS

function ReceiveMessage(record):
    return AcceptExternalRecord(record, RECEIVE_INCOMING)

function SendMessage(record):
    return AcceptExternalRecord(record, ACCEPTED_OUTGOING)

function ReceiveOutgoingCopy(record):
    return AcceptExternalRecord(record, OUTGOING_COPY)
```

`complete_and_valid` checks the supplied record's required immutable fields, stable conversation and sender mapping, and external acceptance condition already present in the business input. It is not an external RPC. Repeated external deliveries execute a new Emit(ADMIT) with a new event dot; they still refer to the one message ID. Network retransmissions never execute AcceptExternalRecord. Even if already deleted, an external record is accepted and retained without making it visible or producing an automatic acknowledgement.

## 4. Local management operations

```
function OpenConversation(c):
    require c in Conversations
    T = immutable(copy_set(Fold(Published,c).incomingVisible))
    D = Draft()
    D.active = c
    if T != {}: Emit(D, ACK_OPEN, c, T)
    Publish(D)
    return SUCCESS

function CloseConversation(c):
    require c in Conversations and Published.active == c
    D = Draft()
    D.active = NONE
    Publish(D)
    return SUCCESS

function DeleteMessage(c,m):
    require c in Conversations and m in Fold(Published,c).visible
    D = Draft()
    Emit(D, DELETE_ONE, c, {m})
    Publish(D)
    return SUCCESS

function ClearHistory(c):
    require c in Conversations
    T = immutable(copy_set(Fold(Published,c).visible))
    if T == {}: return SUCCESS
    D = Draft()
    Emit(D, DELETE_ALL, c, T)
    Publish(D)
    return SUCCESS

function SetReminder(c):
    require c in Conversations and not Fold(Published,c).reminder
    D = Draft()
    Emit(D, SET, c, NONE)
    Publish(D)
    return SUCCESS

function ClearReminder(c):
    require c in Conversations and Fold(Published,c).reminder
    D = Draft()
    Emit(D, CLEAR, c, NONE)
    Publish(D)
    return SUCCESS
```

`require` is evaluated when the request reaches its serialized logical transition; failure returns INVALID with no changes. Local-user preconditions are not promised at request enqueue time. Switching uses OpenConversation, including acknowledgement of the new conversation's full incoming snapshot. A close, disconnection, or reconnection does not undo any prior acknowledgement. Connection changes have no account-state handler. Empty operations do not allocate artificial logical events. Nonempty opening includes already acknowledged incoming targets in T, preserving the specified original snapshot exactly.

## 5. Remote incorporation and incorporation receipts

```
procedure RequestReceipt(peer,d):
    assert d in Published.E        # never receipt merely received bytes
    if (peer,d) not in ReceiptPending:
        ReceiptPending.add((peer,d))
        ReceiptQueue.push_back((peer,d))

procedure ApplyOneReady():
    if ApplyQueue.empty(): return
    d = ApplyQueue.pop_front()
    (e,record) = Ready[d]
    if d not in Published.E:
        if e.kind == ADMIT:
            wasVisible = (e.argument in Fold(Published,e.conversation).visible)
        D = Draft()
        AddEvent(D,e,record)
        if e.kind == ADMIT:
            AutoAckIfNeeded(D,wasVisible,e.argument,e.dot)
        Publish(D)
    else:
        assert Published.E[d] == e
        if e.kind == ADMIT: assert Published.P[e.argument] == record
    for peer in Sources.get(d,{}): RequestReceipt(peer,d)
    delete Ready[d]
    delete Sources[d] if present
    delete Parts[d] if present
```

Remote Open/Close are not replicated commands: ACK_OPEN applies its fixed acknowledgement set without changing active. A DELETE_ALL is stored as one full event; Fold then includes every original target simultaneously. No validity test against local visibility/reminder state is performed in ApplyOneReady. There is no causal-dependency readiness predicate: complete event data suffices. An ACK_AUTO sent elsewhere is just an immutable acknowledgement event at this receiver; its trigger need not already be incorporated. K advances only inside AddEvent.

## 6. Encoding and fixed fragments

The following codec definitions specify finite deterministic transfer units. Canonical external-field serialization is a fixed lossless encoding of the supplied immutable values, not a hash. All initialized replicas use it consistently. It preserves equality and provides the given total-order comparator separately. It never turns message creation/display order into causality.

```
ENC_NAT(n):
    # n >= 0. Let raw be n in minimal big-endian bytes; zero has raw=[0].
    # Encode len(raw) as a self-delimiting natural followed by raw.
    # The self-delimiting length is unsigned base-128 varint:
    # emit successive low 7-bit groups, high bit 1 if more groups remain,
    # stopping with high bit 0. Use no redundant leading zero groups.
    return VARINT(length(raw)) || raw

ENC_BYTES(b): return ENC_NAT(length(b)) || b
ENC_LIST(items): return ENC_NAT(length(items)) || concatenation(items)

function EncodeEvent(e, P):
    header = kind_tag(e.kind) || encode_dot(e.dot)
             || concat(ENC_NAT(e.context[i]) for i=0..N-1)
             || ENC_BYTES(canonical_id(e.conversation))
    if e.kind == ADMIT:
        body = ENC_BYTES(canonical_id(e.argument))
               || encode_complete_record(P[e.argument])
    else if e.kind in {ACK_OPEN, DELETE_ONE, DELETE_ALL}:
        body = encode_exact_id_set(e.argument)
    else if e.kind == ACK_AUTO:
        body = encode_exact_id_set(e.argument.targets)
               || encode_dot(e.argument.trigger)
    else: body = empty_bytes       # SET / CLEAR
    return header || body

encode_dot((origin,n)):
    return ENC_NAT(fixed_index(origin)) || ENC_NAT(n)

encode_exact_id_set(T):
    ids = lexicographically_sort([canonical_id(m) for m in T])
    return ENC_LIST([ENC_BYTES(b) for b in ids])

encode_complete_record(rec):
    return ENC_BYTES(canonical_id(rec.id))
        || ENC_BYTES(canonical_id(rec.conversation))
        || ENC_BYTES(canonical_id(rec.sender))
        || ENC_BYTES(canonical_content(rec.content))
        || ENC_BYTES(canonical_order_value(rec.order_key))

function DecodeEvent(blob):
    # Invert the encodings above, using fixed kind tags and field schema.
    # Check every length, arity, origin index, positive sequence, N counters,
    # self context = sequence-1, known conversation, exact unique sorted IDs,
    # and complete record identity/conversation/sender on ADMIT.
    # ACK_AUTO has one target and a trigger covered by its context.
    # DELETE_ONE has one target; emitted bulk/open sets are nonempty.
    # Require complete input consumption and canonical re-encoding equality.
    # Return the Event and ADMIT's complete Record (otherwise NONE).
    # Do not require records or user preconditions for other targets locally.
    return (parsed_event, optional_record)

B0 = 16384

function FragmentCount(S,d):
    L = length(EncodeEvent(S.E[d],S.P))
    return max(1, (L+B0-1) integer_divide B0)

function Fragment(S,d,i):
    blob = EncodeEvent(S.E[d],S.P)
    n = max(1,(length(blob)+B0-1) integer_divide B0)
    assert 0 <= i < n
    body = blob[i*B0 : min((i+1)*B0,length(blob))]
    return DATA(d,i,n,body)
```

Kind tags are distinct fixed small integers in the enumeration order given in the specification; DATA and RECEIPT are distinct packet tags. Packet fields use the same dot/natural/bytes encoding. `canonical_id`, `canonical_content`, and `canonical_order_value` are pure, lossless field serializers for the external record types, with fixed type tags where types vary (text is UTF-8, raw bytes are length-preserved). They do not perform network work or conflict resolution. Canonical re-encoding uses the supplied decoded record for an admission and needs no previously stored P. No hashes, transport nonce, timestamp, or retry-dependent field is used. Fragment generation may be cached as immutable bytes; this pseudocode permits recomputing the whole encoding per fragment, an expensive but explicit cost, not constant work.

## 7. Packet processing and reassembly

```
procedure OnDeliveredPacket(peer,packet):
    require peer in Replicas and peer != self
    # Called by the serialized dispatcher for one completely received packet.
    if packet.kind == RECEIPT:
        d = packet.dot
        if d in Published.E: Confirmed[peer].add(d)
        return                   # no E, K, seq, P, or active change

    require packet.kind == DATA
    (d,i,n,body) = packet.fields
    require n >= 1 and 0 <= i < n
    require (i < n-1 and length(body) == B0)
         or (i == n-1 and 1 <= length(body) <= B0)

    if d in Published.E:
        RequestReceipt(peer,d)
        return
    if d not in Sources: Sources[d] = {}
    Sources[d].add(peer)
    if d in Ready: return        # source remembered; no early receipt

    if d not in Parts: Parts[d] = (n,{})
    assert Parts[d].fragmentCount == n
    if i in Parts[d].slots: assert Parts[d].slots[i] == body
    else: Parts[d].slots[i] = immutable(body)

    if size(Parts[d].slots) == n:
        blob = concatenate(Parts[d].slots[j] for j=0..n-1)
        (e,record) = DecodeEvent(blob)
        assert e.dot == d
        Ready[d] = (e,record)
        ApplyQueue.push_back(d)
        delete Parts[d]          # Ready now owns all required event/record data
```

The receiver never adds a dot to E on the strength of a fragment, reassembly, receipt, large context component, or promise from a sender. Invalid encodings are outside valid trusted histories; they are rejected without publishing effects or sending incorporation receipts. No claim about malicious inputs or resource-exhaustion resistance is made. Complete packets may be lost, duplicated, reordered, or delayed by the network; fragments make a large logical event independent of packet-size choices while preserving atomic application.

## 8. Fair retransmission and local execution

```
procedure SendAttempt(peer,packet):
    # One addressed, nonblocking, finite transmission attempt through the
    # communication model's direct/relay route. It may be lost or delayed.
    # No delivery, retry, causal incorporation, or remote ack is hidden here.
    SEND(peer, immutable(packet))

procedure DataStep():
    if DataCursor == length(DataRound):
        DataRound = []
        DataCursor = 0
        S = Published
        for peer in fixed_replica_order_excluding_self:
            for d in sorted_dots(keys(S.E)):
                if d not in Confirmed[peer]:
                    for i=0..FragmentCount(S,d)-1:
                        DataRound.append((peer,d,i))
        # Snapshot is finite. Do not append new events to this running round.
    if DataRound == []: return
    (peer,d,i) = DataRound[DataCursor]
    DataCursor = DataCursor + 1
    if d not in Confirmed[peer]:
        SendAttempt(peer,Fragment(Published,d,i))
    # E/P never remove/change d, so its fragment count and bytes are unchanged.
    # Skip confirmed entries without restarting or starving the rest.

procedure ReceiptStep():
    if ReceiptQueue.empty(): return
    (peer,d) = ReceiptQueue.pop_front()
    ReceiptPending.remove((peer,d))
    SendAttempt(peer,RECEIPT(d))
    # A lost receipt is retriggered by later duplicate DATA; see progress text.

procedure TransmitStep():
    if TransmitNext == DATA:
        DataStep()
        TransmitNext = RECEIPT
    else:
        ReceiptStep()
        TransmitNext = DATA

procedure RunWhileFunctioning():
    forever, taking scheduled local steps:
        if not UserQueue.empty():
            request = UserQueue.pop_front()
            execute its specified local operation or query to completion
            return its result to its local caller
        if not PacketQueue.empty():
            (peer,packet) = PacketQueue.pop_front()
            OnDeliveredPacket(peer,packet)
        ApplyOneReady()
        TransmitStep()
```

External complete records and user operations enter UserQueue in local request order. Delivered packets enter PacketQueue in their actual arbitrary arrival order. Appending queues does not change account state or causal knowledge. Each iteration services at most one item of each class, each in finite time; a frame completing a large event or a large data-round construction is finite local work. New arrivals cannot insert ahead of an already queued item. An empty class does not wait for work. During disconnection SEND still returns after an attempt and local requests continue. An implementation may yield idle CPU time between steps, but must continue this fair processing/retry schedule as required by A-07; it cannot sleep indefinitely while work or retries are enabled.

A fixed event/peer/fragment task is included in every round begun after incorporation until that peer's receipt is known. Each round has a fixed finite length; growing E cannot indefinitely extend the current round. Therefore each still-unconfirmed fragment is sent infinitely often in the absence of success. Fixed bytes make A-07 applicable. A received complete event enters the application FIFO once and waits behind finitely many entries, with no causal-dependency test to block it. Receipt retransmissions are not required to be proactive: if the sender lacks a receipt it keeps sending fixed DATA, and each later arrival after incorporation can schedule the fixed receipt again. Alternating receipt and data service prevents either traffic class from starving the other.

## 9. Cleanup and invariant review

The only deletion of data in the pseudocode concerns obsolete drafts, redundant fragment arrays, complete-event staging after publication, and finished finite-round arrays. E and P are never deleted. Source entries are removed only after receipt requests have been queued. ReceiptPending entries are removed when an attempt is made; further duplicates can enqueue them again. Confirmed entries remain valid because receivers never forget incorporated effects. Reconnection does not reset any of these retained protocol or logical states.

The following are construction invariants to be independently verified against this revision:

1. Every E dot has one immutable event; every ADMIT reference in E has one complete immutable P record. Multiple admission dots for one message yield one visible ID.
2. K is max(stamp(e)) over incorporated E, and seq=K[self]. Context information about a missing event never inserts that event into E.
3. ACK_OPEN and deletion targets are immutable origin snapshots. Remote application does not recompute them, and packet fragments cannot expose partial targets.
4. Automatic acknowledgement allocation occurs after the triggering AddEvent and before Publish. The active-conversation unread count is zero at every published root.
5. Received bytes and protocol receipts do not acknowledge conversations or create causal observation. An incorporation receipt is emitted only after the corresponding full event is in Published.E.
6. The reminder fold compares original setting dots with original clearing contexts, including when a clear is applied before the setting or causality crosses conversations.
7. Every accepted event remains reconstructible for every peer. Fixed-fragment rounds and FIFO service continue to serve old work under new traffic without external record retrieval.

## 10. Verification notes and stage outcome

Evidence label: **requirements 1.9 / experiment 2 / run stage_2_001 / algorithm revision stage_2_001**.

Manual pseudocode review followed the external/remote admission paths through AddEvent, AutoAckIfNeeded, and Publish; checked the use of the pre-state for opening/clearing targets; and checked that packet assembly and RECEIPT handling do not alter K or account state. The causal reminder and duplicate-admission desk examples are recorded in `algorithm_specification.md`. This is construction review, not a test execution or formal proof.

The only executed commands for source review were UTF-8 reads of approved Stage 1 artifacts and the supplied report schema, returning exit code 0. No executable implementation, simulator, model checker, proof assistant, test suite, benchmark, or later-stage artifact was created or run. There is no undisclosed synchronization, dependency-resolution, or garbage-collection call in this pseudocode. No unfinished Stage 2 obligation or blocker is identified.

Actual deliverable read-back used `$stage2Utf8 = [System.Text.UTF8Encoding]::new($false, $true)` and `$stage2Text = $stage2Utf8.GetString([System.IO.File]::ReadAllBytes($stage2Path))` in a PowerShell loop over only the three required Stage 2 Markdown paths. Result: exit code 0; all three decoded successfully as UTF-8 and returned the expected titles and requirements/experiment/run/algorithm labels. The pseudocode was not executed; this was a file-persistence check.
