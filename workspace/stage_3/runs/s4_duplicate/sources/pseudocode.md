# D-04 — Precise Pseudocode

Revision: **S4-r1**, normative companion to `algorithm_specification.md`. Names correspond to that file's retained state and event schemas. Event-level and cache-refinement checks are recorded in Stages 3–4; this pseudocode is not a deployed implementation. Pseudocode integers do not overflow. Maps and sets compare exact keys; no CRDT library, probabilistic filter, clock-based ordering, or reliable-delivery primitive is hidden in a helper. S2-r1 is preserved in `../stage_4/baseline/`; only the local target-generation/coverage caches below change its processing.

## 1. Execution and data-structure primitives

All actions at one replica run on a local serialized actor. `ATOMIC ... COMMIT_DURABLE` means no query or other actor action can observe an intermediate account or active state, and all required retained changes are durable before commit completes. It can be implemented by a finite local transaction/lock; it never spans a remote wait. Crash recovery is outside scope. Required computations and object sizes are finite at every finite execution prefix.

`Map.get/put/contains`, `Set.add/remove/contains`, and `OrderedSet.insert/erase` have their ordinary exact meanings; repeated insert/remove is idempotent. Immutable-map installation accepts an absent key or an exactly equal existing value. A different value under an immutable key is an implementation defect outside the trusted-valid-input model. Balanced search trees may implement dictionaries with worst-case logarithmic comparisons. `tuple(S)` enumerates an ordered set in its comparator order. `COPY` makes a value snapshot, not a mutable alias. Vector comparisons and maxima visit all N components. Record ordering is the external comparator; target ordering is canonical ID-byte order.

`REQUIRE` checks a local invocation precondition in the transaction's pre-state. Failure returns a local invalid-invocation result without accepting an event. Valid histories contain no such failures. Assertions elsewhere are invariants/structural validity checks, not remote re-evaluation of user preconditions. Input records are assumed complete, valid and immutable as in A-03–A-04. Copying or retaining their immutable value must finish before successful external admission.

The `visibleOrder` wrapper resolves a mid to its immutable record once on insert/erase, then uses that record's supplied total-order comparison along the tree path. Nodes retain immutable record references, not copied payloads. `entries()` traverses these nodes in message order and yields `(mid,record)` directly. This avoids a separate dictionary lookup for every record returned by a query; it does not change ID-based membership or deletion semantics.

```text
Initialize(r, R, C, participants):
    vv = zero_vector(R)
    events = {}; records = {}; targets = {}
    accepted = {}; deleted = {}; acked = {}
    coveredTargets = {EMPTY}
    active = NONE
    for c in C:
        setMax[c] = zero_vector(R)
        clearMax[c] = zero_vector(R)
        visibleOrder[c] = OrderedSet(external_message_comparator)
        visibleIds[c] = OrderedSet(canonical_ID_comparator)
        incomingIds[c] = OrderedSet(canonical_ID_comparator)
        unread[c] = 0; reminder[c] = false
        lastTarget[c, OPEN] = EMPTY
        lastTarget[c, CLEAR_HISTORY] = EMPTY
        visibleVersion[c] = 0; incomingVersion[c] = 0
        lastTargetVersion[c, OPEN] = 0
        lastTargetVersion[c, CLEAR_HISTORY] = 0
    for q in R - {r}:
        outApplied[q] = 0
        Out[q] = NONE
        In[q] = NONE
    assemblies = {}; fetch = {}
    txQueue = FIFO(); txById = {}
    packetQueue = FIFO(); invocationQueue = FIFO()
    initialize independent cyclic cursors for peers, origins and action classes

Incoming(mid):
    m = records[mid]
    return m.sender == participants[m.conversation].other

Visible(mid):
    return mid in accepted and mid not in deleted

NextDot():
    return (r, vv[r] + 1)

ResolveTarget(ref):
    if ref == EMPTY: return ()
    if ref.tag == ONE: return (ref.mid,)
    assert ref.tag == REF and ref.key in targets
    return targets[ref.key]       # immutable canonical tuple

TargetReady(ref):
    return ref is EMPTY or ref.tag == ONE or ref.key in targets

PutImmutable(table, key, value):
    if key in table: assert table[key] == value
    else: table[key] = immutable COPY(value)

StoreRecord(m):
    assert m is complete and valid for its specified conversation
    PutImmutable(records, m.id, m)
    delete fetch[m.id] if present
    # Changes no accepted/deleted/acked set, visibility index, or count.

CaptureTarget(c, kind, ids, proposedDot):
    assert kind in {OPEN, CLEAR_HISTORY}
    generation = incomingVersion[c] if kind == OPEN else visibleVersion[c]
    if lastTargetVersion[c,kind] == generation:
        return lastTarget[c,kind]
    T = tuple(ids)               # ordered pre-state snapshot, exact and duplicate-free
    old = lastTarget[c,kind]
    if T == ResolveTarget(old): ref = old
    else if length(T) == 0: ref = EMPTY
    else if length(T) == 1: ref = ONE(T[0])
    else:
        key = TARGET(proposedDot)
        PutImmutable(targets, key, T)
        ref = REF(key)
    lastTarget[c,kind] = ref
    lastTargetVersion[c,kind] = generation
    return ref
```

If a membership generation is unchanged, the captured immutable target is still exact. On a changed generation, comparison may still reuse an older equal set, but the generation is refreshed. A non-inline target key is allocated only inside the transaction accepting proposedDot; serialized execution prevents that dot being reused by another event. No account observation depends on cache representation. Both generations must be updated on remote as well as local membership changes.

## 2. Core effect application and causal incorporation

`TargetKinds` below are OPEN, AUTO_ACK, DELETE_ONE and CLEAR_HISTORY. CLOSE/SET/RESET have no target argument. Only ADMIT can introduce visibility, so one event returns at most one newly visible incoming ID. Every original target retains its exact meaning; S4-r1 avoids iteration only when coveredTargets already certifies the entire acknowledgement target.

```text
ObjectsReady(u):
    if u.kind == ADMIT: return u.mid in records
    if u.kind in TargetKinds: return TargetReady(u.target)
    return true

CausalReady(u):
    o,n = u.dot
    return n == vv[o] + 1 and
           u.ctx[o] == n - 1 and
           for_all(i in R, vv[i] >= u.ctx[i])

RefreshReminder(c):
    reminder[c] = exists(i in R, setMax[c][i] > clearMax[c][i])

ApplyAck(c, ref):
    if ref in coveredTargets: return
    T = ResolveTarget(ref)
    for mid in T:
        assert mid in records and records[mid].conversation == c
        assert Incoming(mid)
        if mid not in acked:
            if Visible(mid): unread[c] -= 1
            acked.add(mid)
    coveredTargets.add(ref)      # certify only after the entire target is covered

ApplyDelete(c, T):
    for mid in T:
        assert mid in records and records[mid].conversation == c
        if Visible(mid):
            if Incoming(mid) and mid not in acked: unread[c] -= 1
            visibleOrder[c].erase(mid)
            visibleIds[c].erase(mid)
            visibleVersion[c] += 1
            if Incoming(mid):
                incomingIds[c].erase(mid)
                incomingVersion[c] += 1
        deleted.add(mid)
        # Never erase an acknowledgement, admission, or full record.

ApplyBase(u):                     # caller holds the local transaction
    assert CausalReady(u) and ObjectsReady(u)
    assert u.dot not in events
    c = u.conversation
    assert c in C
    newlyVisibleIncoming = NONE

    switch u.kind:
        ADMIT:
            mid = u.mid
            assert records[mid].conversation == c
            if mid not in accepted:
                accepted.add(mid)
                if mid not in deleted:
                    visibleOrder[c].insert(mid)
                    visibleIds[c].insert(mid)
                    visibleVersion[c] += 1
                    if Incoming(mid):
                        incomingIds[c].insert(mid)
                        incomingVersion[c] += 1
                        if mid not in acked: unread[c] += 1
                        newlyVisibleIncoming = mid
        OPEN, AUTO_ACK:
            ApplyAck(c, u.target)
        DELETE_ONE, CLEAR_HISTORY:
            ApplyDelete(c, ResolveTarget(u.target))
        CLOSE:
            pass                  # no remote active-state effect
        SET:
            o,n = u.dot
            setMax[c][o] = max(setMax[c][o], n)
            RefreshReminder(c)
        RESET:
            for i in R: clearMax[c][i] = max(clearMax[c][i], u.ctx[i])
            RefreshReminder(c)

    PutImmutable(events, u.dot, u)
    vv[u.dot.origin] = u.dot.sequence
    return newlyVisibleIncoming

CompleteAuto(c, mid):              # same local transaction as visibility
    if mid != NONE and active == c and mid not in acked:
        Emit(AUTO_ACK, c, target=ONE(mid))

Emit(kind, c, args):               # same transaction; no send/wait
    u = Event(dot=NextDot(), ctx=COPY(vv), conversation=c,
              kind=kind, args=immutable COPY(args))
    assert u.ctx[r] == u.dot.sequence - 1
    mid = ApplyBase(u)
    CompleteAuto(c, mid)
    return u.dot
```

`Emit -> CompleteAuto -> Emit` recurses at most once: AUTO_ACK cannot introduce visibility. The ADMIT has already advanced vv before AUTO_ACK captures its context. The two events become externally observable only at the caller's commit. An index is never queried between the temporary unread increment and the acknowledgement decrement.

The assertions that target records exist follow from causal closure: at the origin every target was visible, so an admission for that ID precedes the operation; the receiver incorporates that admission first, requiring its record. Target visibility at this receiver is not asserted. This deliberately selects causal buffering for D-01 histories H-07, H-14 and H-19, rather than applying their effects without prerequisites.

## 3. Local API and queries

Every named conversation is required to be in C. `AcceptExternal` is shared by incoming ReceiveMessage, successful outgoing SendMessage, and optional external delivery of outgoing records to another replica. The caller supplies the appropriate external success/valid-record condition; the CRDT never performs the inter-account send itself.

```text
AcceptExternal(m):
    ATOMIC:
        REQUIRE complete valid immutable m already supplied locally
        StoreRecord(m)
        Emit(ADMIT, m.conversation, mid=m.id)
    COMMIT_DURABLE
    return success

ReceiveMessage(m):
    REQUIRE m.sender == participants[m.conversation].other
    return AcceptExternal(m)

SendMessage(m):
    REQUIRE external service accepted the send and supplied m; m.sender == A
    return AcceptExternal(m)

AcceptOptionalOutgoingDelivery(m):
    REQUIRE valid outgoing record m supplied externally; m.sender == A
    return AcceptExternal(m)

OpenConversation(c):
    ATOMIC:
        REQUIRE c in C
        ref = CaptureTarget(c, OPEN, incomingIds[c], NextDot())
        active = c
        Emit(OPEN, c, target=ref)
    COMMIT_DURABLE

CloseConversation(c):
    ATOMIC:
        REQUIRE active == c
        active = NONE
        Emit(CLOSE, c, no_args)
    COMMIT_DURABLE

DeleteMessage(c, mid):
    ATOMIC:
        REQUIRE c in C and mid in visibleIds[c]
        Emit(DELETE_ONE, c, target=ONE(mid))
    COMMIT_DURABLE

ClearHistory(c):
    ATOMIC:
        REQUIRE c in C
        ref = CaptureTarget(c, CLEAR_HISTORY, visibleIds[c], NextDot())
        Emit(CLEAR_HISTORY, c, target=ref)
    COMMIT_DURABLE

SetReminder(c):
    ATOMIC:
        REQUIRE c in C and reminder[c] == false
        Emit(SET, c, no_args)
    COMMIT_DURABLE

ClearReminder(c):
    ATOMIC:
        REQUIRE c in C and reminder[c] == true
        Emit(RESET, c, no_args)
    COMMIT_DURABLE

QueryConversation(c):
    ATOMIC_READ:
        REQUIRE c in C
        history = [COPY(entry.record) for entry in visibleOrder[c].entries()]
        result = (history, unread[c], reminder[c])
    return result

QueryConversationList():
    ATOMIC_READ:
        result = set((c, unread[c], reminder[c]) for c in C)
    return result

OnConnectivityChange():
    # No logical transition. Preserve active, all retained data, and queue progress.
    # SEND may fail/drop while unreachable; the task remains pending.
    pass
```

## 4. Immutable transport objects and tasks

Wire frames have a fixed header `(tag,source,destination,headDot,...)`. A DATA frame additionally identifies its object key, total byte length, count, index and chunk bytes. Its event dot belongs to its source, even when the object is a globally named record. CHUNK_ACK, NEED, PROBE and APPLIED use the exact tuple formats in the specification. No changing vector/timestamp is added to a retry frame.

`Encode`/`Decode` are exact inverses on canonical well-formed objects as defined in the specification. `Chunks(key)` uses the canonical encoding of the immutable source value, with slices `[j*f,min((j+1)*f,length))`, count `max(1,ceil(length/f))`, and canonical empty chunk if needed. The source may cache the encoding. It never changes while a transfer is pending. Full target lists and full records are separate objects from event bytes.

```text
SourceValue(key):
    if key.tag == EVENT: return events[key.dot]
    if key.tag == TARGET: return targets[key]
    if key.tag == RECORD: return records[key.mid]

Chunks(key):
    bytes = Encode(SourceValue(key))
    return deterministic_chunks(bytes, f)  # includes total length/count/index

HasObject(key):
    if key.tag == RECORD: return key.mid in records
    if key.tag == TARGET: return key in targets
    if key.tag == EVENT:
        return key.dot in events or
               (In[key.dot.origin] != NONE and
                In[key.dot.origin].dot == key.dot and
                In[key.dot.origin].event != NONE)

ReferencedKeys(u):
    if u.kind == ADMIT: return {RECORD(u.mid)}
    if u.kind in TargetKinds and u.target.tag == REF: return {u.target.key}
    return {}

EnsureTask(id, fixedPacket, mode):
    if id in txById: return       # do not restart or move an existing task
    task = (id, immutable fixedPacket, mode)
    txById[id] = task
    txQueue.push_back(task)

QueueReply(fixedPacket):
    # Deduplicate only replies that are currently queued.
    EnsureTask((REPLY, fixedPacket), fixedPacket, ONE_SHOT)

TaskAlive(task):
    if task.mode == ONE_SHOT: return true
    p = task.packet
    if p.tag == DATA:
        return Out[p.destination] != NONE and
               Out[p.destination].dot == p.headDot and
               (p.key,p.index) not in Out[p.destination].chunkAcked
    if p.tag == PROBE:
        return Out[p.destination] != NONE and Out[p.destination].dot == p.headDot
    if p.tag == NEED:
        o = p.destination
        if In[o] == NONE or In[o].dot != p.headDot or HasObject(p.key): return false
        if p.key.tag == RECORD: return fetch.get(p.key.mid) == (o,p.headDot)
        return true

TransmitOneTask():
    if txQueue.empty(): return
    task = txQueue.pop_front()
    if not TaskAlive(task):
        delete txById[task.id]
        return
    SEND(task.packet.destination, EncodeFrame(task.packet))
    if task.mode == ONE_SHOT:
        delete txById[task.id]
    else if TaskAlive(task):
        txQueue.push_back(task)   # same bytes; new tasks join behind existing ones
    else:
        delete txById[task.id]
```

`SEND` is a nonblocking unreliable submission, not a delivery or incorporation guarantee. Its failure/drop leaves the repeated task alive. EncodeFrame is deterministic. One-shot replies are safe because their prompting DATA/NEED/PROBE is retried whenever necessary; repeated prompts create repeated identical replies after prior replies have been sent. All task-table operations are local and finite.

## 5. Source streams and object requests

`Out[q]` contains `dot`, `offeredKeys`, and `chunkAcked`. Each origin sends only its own events. An immutable target reused by a later event still exists at its original creator. Because records and targets are never removed, every valid requested object is available at that event's source.

```text
OfferObject(q, head, key):
    out = Out[q]
    assert out != NONE and out.dot == head
    if key in out.offeredKeys: return
    chunks = Chunks(key)
    out.offeredKeys[key] = chunks.count
    for chunk in chunks:
        p = DATA(source=r, destination=q, headDot=head, key=key,
                 totalLength=chunk.totalLength, count=chunk.count,
                 index=chunk.index, bytes=chunk.bytes)
        EnsureTask((DATA,q,head,key,chunk.index), p, REPEAT_WHILE_ALIVE)

MaintainStream(q):
    if Out[q] != NONE and Out[q].dot.sequence <= outApplied[q]:
        Out[q] = NONE            # its stale task predicates become false
    if Out[q] == NONE:
        d = (r, outApplied[q]+1)
        if d not in events: return
        Out[q] = (dot=d, offeredKeys={}, chunkAcked={})
        OfferObject(q, d, EVENT(d))
    d = Out[q].dot
    EnsureTask((PROBE,q,d), PROBE(r,q,d), REPEAT_WHILE_ALIVE)

OnNeed(q, head, key):
    if Out[q] == NONE or Out[q].dot != head: return   # stale request
    u = events[head]
    assert key in ReferencedKeys(u)
    assert SourceValue(key) exists
    OfferObject(q, head, key)     # repeated NEED preserves transfer progress

OnChunkAck(q, head, key, index):
    if Out[q] == NONE or Out[q].dot != head: return
    if key not in Out[q].offeredKeys: return
    assert 0 <= index < Out[q].offeredKeys[key]
    Out[q].chunkAcked.add((key,index))
    # Does not advance outApplied. Byte receipt is not incorporation.

OnApplied(q, head):
    assert head.origin == r and 1 <= head.sequence <= vv[r]
    outApplied[q] = max(outApplied[q], head.sequence)
    if Out[q] != NONE and Out[q].dot.sequence <= outApplied[q]:
        Out[q] = NONE
    # Durable events/records/targets are untouched; maintenance opens the next head.
```

An APPLIED may cover a head after some CHUNK_ACK replies were lost; it safely closes all its transmission tasks. Receiving old APPLIED cannot reset progress. Fixed membership and retained state mean receiver prefixes do not go backwards, so a source never needs to restart earlier accepted own-origin events on reconnection.

## 6. Destination assembly, fetch selection, and ready processing

`In[o]` contains a dot and a complete event or NONE. `assemblies[(head,key)]` has immutable expected length/count plus an indexed chunk array, an initially false received bitmap, and an initially zero `receivedCount`. Record and target caches retain complete objects; duplicate assembly bytes may be dropped after cache installation. The actor processes whole received frames serially. Calls to QueueReply enqueue future sends; no network processing is performed inside an account transaction.

```text
OnData(o, head, key, totalLength, count, index, bytes):
    assert head.origin == o and o != r
    assert well_formed_chunk_header(totalLength,count,index,length(bytes),f)
    if head.sequence <= vv[o]:
        QueueReply(APPLIED(r,o,head))
        return
    assert head.sequence == vv[o]+1   # proved by stop-and-wait + retained prefixes
    if In[o] == NONE: In[o] = (dot=head, event=NONE)
    assert In[o].dot == head

    if key.tag == EVENT: assert key == EVENT(head)
    else:
        assert In[o].event != NONE
        assert key in ReferencedKeys(In[o].event)

    if HasObject(key):
        QueueReply(CHUNK_ACK(r,o,head,key,index))
        return                  # exact immutable cached object suffices

    a = assemblies.get_or_create((head,key), expected=(totalLength,count))
    assert a.expected == (totalLength,count)
    if a.received[index]: assert a.chunks[index] == bytes
    else:
        a.chunks[index] = immutable COPY(bytes)
        a.received[index] = true
        a.receivedCount += 1
    persist a                   # no account acceptance yet

    if a.receivedCount == count:
        value = Decode(concatenate a.chunks in index order)
        assert Encode(value) has the declared exact length and canonical format
        if key.tag == EVENT:
            assert value.dot == head and value.ctx[o] == head.sequence-1
            assert value.conversation in C and value has the schema for its kind
            In[o].event = immutable value
        else if key.tag == TARGET:
            assert value is a sorted duplicate-free ID tuple with size > 1
            PutImmutable(targets, key, value)
        else if key.tag == RECORD:
            assert value.id == key.mid
            StoreRecord(value)
        delete assemblies[(head,key)]
    QueueReply(CHUNK_ACK(r,o,head,key,index))

RefreshNeeds(o):
    if In[o] == NONE or In[o].event == NONE: return
    u = In[o].event
    if u.dot.sequence <= vv[o]: return
    for key in ReferencedKeys(u):
        if HasObject(key): continue
        if key.tag == RECORD:
            if key.mid not in fetch: fetch[key.mid] = (o,u.dot)
            if fetch[key.mid] != (o,u.dot): continue
        # Target requests are to the same event origin. Record requests use one supplier.
        EnsureTask((NEED,o,u.dot,key), NEED(r,o,u.dot,key), REPEAT_WHILE_ALIVE)

OnProbe(o, head):
    assert head.origin == o
    if head.sequence <= vv[o]: QueueReply(APPLIED(r,o,head))
    else:
        assert head.sequence == vv[o]+1
        RefreshNeeds(o)          # metadata chunks may still be incomplete

TryIncorporate(o):
    if In[o] == NONE or In[o].event == NONE: return
    u = In[o].event
    if not CausalReady(u) or not ObjectsReady(u): return
    ATOMIC:
        assert CausalReady(u) and ObjectsReady(u)  # serialized recheck
        mid = ApplyBase(u)       # uses original effect; no user-precondition checks
        CompleteAuto(u.conversation, mid)
    COMMIT_DURABLE
    d = u.dot
    In[o] = NONE
    delete all assemblies whose head == d
    delete any fetch entry whose selected head == d
    # For ADMIT, ObjectsReady means its record is already cached, so no live fetch is lost.
    QueueReply(APPLIED(r,o,d))

ProcessOnePacket():
    if packetQueue.empty(): return
    p = packetQueue.pop_front()
    assert p.destination == r and p.source in R - {r}
    dispatch by p.tag:
        DATA      -> OnData(p.source, p.headDot, p.key, p.totalLength,
                            p.count, p.index, p.bytes)
        NEED      -> OnNeed(p.source, p.headDot, p.key)
        CHUNK_ACK -> OnChunkAck(p.source, p.headDot, p.key, p.index)
        APPLIED   -> OnApplied(p.source, p.headDot)
        PROBE     -> OnProbe(p.source, p.headDot)
```

`well_formed_chunk_header` checks nonnegative total length, count `max(1,ceil(length/f))`, index in range, and the exact expected length of that slice. Assembly bytes from multiple objects/heads never mix. A target's canonical ID tuple is authoritative for that event even when some IDs are no longer visible at the receiver. Messages whose IDs are already deleted still have retained full records, and an incoming ADMIT uses that same record without resurrection.

Record fetch selection cannot strand the last source: the selected origin retains its complete record and keeps the same head until the destination incorporates it. Object transfer is not gated on that event's causal readiness. If another local delivery satisfies the record first, remaining transfer bytes are redundant and can be acknowledged without replacing the immutable value. The specification counts those bytes as overhead rather than claiming they never occur.

## 7. Fair local scheduler and durable progress

The algorithm needs no timer threshold. Processing and retry opportunities are local steps. Physical clocks may be used to rate-limit a real transport only if every indefinitely pending task still receives infinitely many opportunities; no timeout establishes causality, deletion stability, or successful incorporation.

```text
ActorStep():
    cls = next cyclic class in
          [LOCAL, PACKET, STREAM, NEEDS, READY, TRANSMIT]
    switch cls:
        LOCAL:
            if not invocationQueue.empty():
                execute invocationQueue.pop_front() to its finite completion
        PACKET:
            ProcessOnePacket()
        STREAM:
            MaintainStream(next cyclic peer q in R-{r})
        NEEDS:
            RefreshNeeds(next cyclic origin o in R-{r})
        READY:
            TryIncorporate(next cyclic origin o in R-{r})
        TRANSMIT:
            TransmitOneTask()

OnExternalInvocation(call): invocationQueue.push_back(call)
OnPacketDelivered(frame):  packetQueue.push_back(DecodeFrame(frame))
```

All enqueue/decoding work itself is finite. The functioning replica continues ActorStep under the supplied progress model. Empty classes simply return. Existing transmission tasks retain their FIFO position across duplicate NEED/maintenance calls, and each task sends at most one fixed packet per turn. Infinite new traffic cannot insert ahead of an already enqueued task or invocation. Cyclic READY/NEEDS visits let other origins progress while one head waits for causal dependencies. No causal wait retains the transaction lock.

Progress proof obligations are concretely attached to these mechanisms:

- A permanently pending chunk, probe, or selected request is serviced infinitely often. Its bytes are fixed, so A-07 applies.
- Duplicate chunk/probe delivery repeatedly produces the same reply; queued replies are also fairly sent. Thus dropped acknowledgements do not permanently block a stream.
- A required immutable object has finitely many chunks. Partial receipt is retained, and repeated requests do not reset it.
- Every finite-past event has finitely many own-origin predecessors. Their APPLIED responses eventually let it become the stream head; its causal prerequisites are covered by induction over accepted events.
- Once event data, objects, and prerequisites are ready, readiness remains true until incorporation. A READY turn eventually applies it.
- After incorporation, a lost final reply is recovered by PROBE or stale DATA. The source therefore eventually advances, even if the destination generates another local acknowledgement in the same commit.

This is a constructive fairness argument for the defined protocol, not an assumption that every sent packet or every update is delivered. It depends only on A-07's eventual endpoint reachability/fair loss and the retained state required by A-09. It does not cover permanent device loss or changes of membership, which remain out of scope.

## 8. Reclamation and implementation checks

The only reclamation implemented above is removal of completed/stale assembly and per-head retry state, satisfied fetch entries, and replaced lastTarget pointers. Stale queued tasks are lazily removed when reached; their predicates prevent transmission after their head is covered. A retained complete object can make a partial duplicate assembly unnecessary; it may be freed immediately because the same complete object remains cached. No event, full record, target array, accepted/acknowledged/deleted ID, or reminder vector component is deleted or decreased.

For verification, assert after every observable transaction:

```text
events' incorporated dots == {(o,n) : o in R and 1 <= n <= vv[o]}
for each incorporated u: all dots covered by u.ctx are incorporated
visibleIds[c] == Visible(c) as defined in the specification
incomingIds[c] == {m in Visible(c) : Incoming(m)}
visibleOrder[c] contains exactly Visible(c) in the supplied order
unread[c] == count(m in incomingIds[c] where m not in acked)
reminder[c] == exists(o in R, setMax[c][o] > clearMax[c][o])
active == c implies unread[c] == 0
every accepted ID has its complete record in records
every ref in coveredTargets decodes to a subset of acked
if lastTargetVersion[c,kind] equals its current membership generation:
    ResolveTarget(lastTarget[c,kind]) equals the current exact target for c,kind
outApplied[q] never exceeds q's actual incorporated prefix for origin r
```

The final assertion uses observer/ghost state only in verification, not runtime access to another device. Check the Stage 1 P-01–P-15 properties and H-01–H-27 histories against the same boundaries. Bulk operations must be checked before and after their entire transaction, while frame assembly and other synchronization steps remain observable without partial effects. In this revision admission-before-deletion at an active receiver can generate an acknowledgement that a batching alternative would avoid; the comparison must include the actual generated update sets.

The saved pseudocode defines selected S4-r1. Stages 3–4 record current proofs, bounded checks, microbenchmarks and their limitations. Any future pipelining, causal-context compression, historical-log pruning, target-DAG encoding or deleted-payload removal must revise these definitions and refresh the accompanying evidence. The existing event-level model is unchanged because the two cache shortcuts preserve every original target and account effect.
