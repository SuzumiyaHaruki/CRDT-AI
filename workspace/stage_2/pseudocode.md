# D-04 — Precise Pseudocode

## 1. Execution model and primitive contracts

This document implements [algorithm_specification.md](algorithm_specification.md). Replica IDs, conversation IDs, valid message records, and message-order comparison are supplied as in A-01–A-04. All counters are arbitrary-precision nonnegative integers. Every local atomic transaction executes against one immediate pre-state, finishes after finite local work, and publishes all its writes together. Its writes include durable semantic state and newly accepted source updates. There are no sends, receives, waits, or calls to another device inside a transaction. Sends are enqueued after commit.

`ATOMIC` is a local transaction or serialized finite state transition. It can be implemented with a write set or persistent roots; it does not mean copying the whole account. Guards are evaluated within it. Queries read one committed snapshot. Trusted replicas and valid inputs are assumed; assertions below document invariants and reject programming/encoding errors, not additional valid-operation preconditions.

`Map` and `Set` provide exact lookup, insertion, deletion, and ordered traversal with standard mathematical semantics, using balanced search trees for the stated worst-case costs. `maxVector` and `leVector` operate componentwise over exactly N entries. `copy` makes a fixed value, never a reference to a subsequently mutable vector. Equality and comparisons use complete keys, not hash equality. `encode/decode` is a deterministic length-delimited injective serialization of `(typed object key, contents)`. Each retained immutable object has one stored or cached canonical byte blob with fixed-chunk random access; a GET does not reserialize the entire object. No library CRDT or reliable-network primitive is assumed.

`SEND(p,packet)` submits one finite packet to the asynchronous network and returns without delivery assurance. Receivers enqueue arrived packets for local processing. For each immutable object, fixed chunk boundaries use the common positive algorithm constant L. Packet identity includes its complete encoded contents; retries preserve those contents. Chunk metadata may be larger than L, since L bounds the body rather than silently bounding integer/ID sizes.

All maps, roots, vectors, queues, and counters named in the specification start empty, EMPTY, or zero, except known membership and conversations. `active = none`. `incoming(m)` uses Messages[m]'s sender and fixed conversation participants. The following procedures operate on one replica r unless an endpoint is named.

## 2. Immutable persistent target trees

Trees are AVL binary search trees ordered by a fixed injective serialization of message IDs, independently of chat display order. Each nonempty node contributes its own ID and both child subtrees. Keys appear once in a tree. Nodes are never modified in place. A node key LEAF(m) is shared canonically; internal node IDs use `(r, ++treeSeq)`. Source-local creation marks the node closed because its children are already closed.

```text
Height(EMPTY): return 0
Height(t): return Objects[t].height
Node(t): assert t != EMPTY and ClosedTree[t]; return Objects[t]

Make(m, left, right):
    assert Closed(left) and Closed(right)
    if left == EMPTY and right == EMPTY:
        id = LEAF(m)
        PutImmutableNode(id, (m, EMPTY, EMPTY, 1))
    else:
        treeSeq += 1
        id = NODE(r, treeSeq)
        PutImmutableNode(id, (m, left, right, 1 + max(Height(left), Height(right))))
    RecordClosed(id)
    return id

PutImmutableNode(id, value):
    if id in Objects: assert Objects[id] == value
    else: Objects[id] = value

Closed(t): return t == EMPTY or ClosedTree.get(t, false)

RecordClosed(id):
    x = Objects[id]
    assert Closed(x.left) and Closed(x.right)
    assert x.height == 1 + max(Height(x.left),Height(x.right))
    assert abs(Height(x.left)-Height(x.right)) <= 1
    if x.left != EMPTY: assert MaxKey[x.left] < x.m
    if x.right != EMPTY: assert x.m < MinKey[x.right]
    MinKey[id] = x.m if x.left == EMPTY else MinKey[x.left]
    MaxKey[id] = x.m if x.right == EMPTY else MaxKey[x.right]
    ClosedTree[id] = true

Balance(m, left, right):
    if Height(left) > Height(right) + 1:
        x = Node(left)
        if Height(x.left) >= Height(x.right):
            return Make(x.m, x.left, Make(m, x.right, right))
        z = Node(x.right)
        return Make(z.m, Make(x.m, x.left, z.left), Make(m, z.right, right))
    if Height(right) > Height(left) + 1:
        x = Node(right)
        if Height(x.right) >= Height(x.left):
            return Make(x.m, Make(m, left, x.left), x.right)
        z = Node(x.left)
        return Make(z.m, Make(m, left, z.left), Make(x.m, z.right, x.right))
    return Make(m, left, right)

Insert(t, m):
    if t == EMPTY: return Make(m, EMPTY, EMPTY)
    x = Node(t)
    if m == x.m: return t
    if m < x.m:
        child = Insert(x.left, m)
        if child == x.left: return t
        return Balance(x.m, child, x.right)
    child = Insert(x.right, m)
    if child == x.right: return t
    return Balance(x.m, x.left, child)

Minimum(t):
    x = Node(t)
    while x.left != EMPTY:
        t = x.left
        x = Node(t)
    return x.m

Erase(t, m):
    if t == EMPTY: return EMPTY
    x = Node(t)
    if m < x.m:
        child = Erase(x.left, m)
        if child == x.left: return t
        return Balance(x.m, child, x.right)
    if m > x.m:
        child = Erase(x.right, m)
        if child == x.right: return t
        return Balance(x.m, x.left, child)
    if x.left == EMPTY: return x.right
    if x.right == EMPTY: return x.left
    successor = Minimum(x.right)
    return Balance(successor, x.left, Erase(x.right, successor))

Singleton(m): return Make(m, EMPTY, EMPTY)
```

Balance is called only after one recursive insertion/removal from an AVL tree, so its height imbalance is at most two. Rotations preserve the key set and search order. Canonical leaf reuse and the unchanged-child checks preserve existing roots on no-op insertion/removal. No operation creates a target by iterating over a receiver's current history.

The local HistoryIndex is a balanced ordered set keyed by the supplied message-order comparator, with ID as the identity. A-04 supplies a total relation: this pseudocode does not invent a conflicting timestamp or tie-breaking order. Its `insert/remove/iterate` operations have ordinary exact ordered-set semantics. `EmptyOrderedIndex()` creates an empty root without deleting entries one at a time. Replacing a root releases the current owner's reference; an older query snapshot retains its own root/record pins until completion. Unpinned history nodes can be reclaimed in O(number of released nodes) local work, separately from target-store tracing. Tree identity counters are never reset.

Each AVL level performs a constant number of balanced-map lookups/registrations for Objects, ClosedTree, extrema and related metadata. Thus Insert/Erase costs O(lambda * log(V_c+2)), not an additive pair of logarithms; allocation remains O(log(V_c+2)) nodes. History traversal is O(V_c), but the query below resolves Messages and Payload by ID for every returned record, adding O(V_c * log(M+2)) comparisons (or the coarser O(V_c * lambda)). No unspecified constant-time record/node handle is assumed.

## 3. Per-ID monotone effects and target traversal

```text
Visible(m): return m in Messages and not Messages[m].deleted

MarkAck(m, c):
    assert m in Messages and Messages[m].conversation == c and incoming(m)
    if not Messages[m].ack:
        Messages[m].ack = true
        if Visible(m): Unread[c] -= 1

MarkDeleted(m, c, maintainIndexes=true):
    assert m in Messages and Messages[m].conversation == c
    if not Messages[m].deleted:
        if maintainIndexes:
            if incoming(m) and not Messages[m].ack: Unread[c] -= 1
            VisibleIDs[c] = Erase(VisibleIDs[c], m)
            if incoming(m): IncomingIDs[c] = Erase(IncomingIDs[c], m)
            HistoryIndex[c].remove(m)
        Messages[m].deleted = true
    ReleaseDeletedPayloadIfSafe(m)
    # Keep accepted header and ack/deleted/storage-evidence facts permanently.

MarkGloballyDeleted(m, c):
    assert m in Messages and Messages[m].conversation == c and Messages[m].deleted
    Messages[m].globallyDeleted = true
    Messages[m].allAccepted = true       # all applied deletions imply all accepted m
    ReleaseDeletedPayloadIfSafe(m)

CanOmitDeletedPayload(m):
    return m in Messages and Messages[m].deleted and (
        Messages[m].allAccepted or Messages[m].globallyDeleted)

ReleaseDeletedPayloadIfSafe(m):          # only inside ATOMIC
    if CanOmitDeletedPayload(m):
        Payload.removeIfPresent(m)
        StagedRecord.removeIfPresent(m)
        ReleaseEncodedMessageOwnership(m)
    # Query/packet pins may finish; cancel obsolete local fetches after commit.

MarkAllAccepted(m):                     # only after all-peer APPLIED for own ADMIT
    assert m in Messages
    Messages[m].allAccepted = true
    ReleaseDeletedPayloadIfSafe(m)

ApplyTarget(class, root, c, maintainIndexes=true):
    assert maintainIndexes or class == DELETE
    if root == EMPTY or Covered[class,root]: return
    assert Closed(root)
    x = Node(root)
    ApplyTarget(class, x.left, c, maintainIndexes)
    if class == ACK: MarkAck(x.m, c)
    if class == DELETE: MarkDeleted(x.m, c, maintainIndexes)
    if class == GC: MarkGloballyDeleted(x.m, c)
    ApplyTarget(class, x.right, c, maintainIndexes)
    Covered[class,root] = true

ApplyLocalFullClear(root, c):            # only for the originating ClearHistory
    assert root == VisibleIDs[c]         # identity of the entire immediate pre-state root
    # Outbox already pins root. Do not expose intermediate fact/index inconsistency.
    ApplyTarget(DELETE, root, c, maintainIndexes=false)
    VisibleIDs[c] = EMPTY
    IncomingIDs[c] = EMPTY
    HistoryIndex[c] = EmptyOrderedIndex()
    Unread[c] = 0
    # Preserve active, reminders, all ack flags, all counters, and original target pins.

Reminder(c): return LiveSettingOrigins[c] > 0

UpdateReminderComponent(c, i, newSet, newCancel):  # only inside ATOMIC
    assert newSet >= SetMax[c][i] and newCancel >= CancelMax[c][i]
    before = 1 if SetMax[c][i] > CancelMax[c][i] else 0
    after = 1 if newSet > newCancel else 0
    SetMax[c][i] = newSet
    CancelMax[c][i] = newCancel
    LiveSettingOrigins[c] += after - before
```

The maintainIndexes=false specialization is called only by ApplyLocalFullClear in one atomic originating ClearHistory. Ordinary deletes, all remote incorporation (including remote DELETE_ALL), and replay use the default path; the transient hint is not part of a logical update. The no-index traversal performs the same permanent flag, safe payload-release and Covered writes, then replaces the complete derived indexes once. No observer or automatic acknowledgement runs between traversal and reset. Nonempty Covered DELETE subtrees cannot contain currently visible IDs; the common memo rules are sound for both paths.

Covered defaults to false. Each memo records a permanent per-ID fact for the entire exact node set. It is set only after all descendants and the node ID have been handled in the same transaction. Keeping ack facts on deleted messages makes an ACK memo valid forever. A GC memo remains valid after a duplicate external acceptance because permanent local deletion plus storage-safety evidence suppresses retaining that duplicate's payload. Memo deletion during tracing changes performance only.

## 4. Update creation and application

`AvailableRecord(m)` returns complete bytes in Payload or StagedRecord, or none. StagedRecord contains fully assembled valid records not necessarily logically accepted. It is not queried as history. The source serves MESSAGE(m) only from a retained complete copy; on incorporation the receiver promotes a staged record to Payload when needed.

```text
Emit(kind, c, argument, localFullClear=false):                 # called only inside ATOMIC
    e.dot = (r, V[r] + 1)
    e.ctx = copy(V)
    e.kind = kind
    e.c = c
    e.argument = immutable(argument)
    Outbox[e.dot.n] = e                  # pins its target, if any
    IncorporateKnown(e, localFullClear)  # transient hint, never serialized
    return e.dot

IncorporateKnown(e, localFullClear=false): # called only inside ATOMIC
    o = e.dot.origin
    n = e.dot.n
    assert n == V[o] + 1 and e.ctx[o] == n - 1 and leVector(e.ctx,V)
    if localFullClear:
        assert o == r and e.kind == DELETE_ALL and e.argument.root == VisibleIDs[e.c]
    newVisible = none

    if e.kind == ADMIT:
        m = e.argument.id
        header = e.argument.header
        assert header.conversation == e.c
        if m not in Messages:
            assert AvailableRecord(m) != none
            assert immutableHeader(AvailableRecord(m)) == header
            Payload[m] = AvailableRecord(m)
            Messages[m] = (header, ack=false, deleted=false, globallyDeleted=false, allAccepted=false)
            VisibleIDs[e.c] = Insert(VisibleIDs[e.c],m)
            HistoryIndex[e.c].insert(m)
            if incoming(m):
                IncomingIDs[e.c] = Insert(IncomingIDs[e.c],m)
                Unread[e.c] += 1
            newVisible = m
        else:
            assert Messages[m].header == header
            if not Messages[m].deleted:
                assert AvailableRecord(m) != none
                Payload[m] = AvailableRecord(m)
            # Preserve all existing flags; no second visible instance.

    if e.kind in {ACK_OPEN, ACK_AUTO}:
        ApplyTarget(ACK,e.argument.root,e.c)
        KeepRoot[o,e.c,e.kind] = e.argument.root

    if e.kind in {DELETE_ONE, DELETE_ALL}:
        if localFullClear: ApplyLocalFullClear(e.argument.root,e.c)
        else: ApplyTarget(DELETE,e.argument.root,e.c)
        KeepRoot[o,e.c,e.kind] = e.argument.root

    if e.kind == SET_REMINDER:
        UpdateReminderComponent(e.c,o,max(SetMax[e.c][o],n),CancelMax[e.c][o])

    if e.kind == CLEAR_REMINDER:
        for i in replicas:
            UpdateReminderComponent(e.c,i,SetMax[e.c][i],max(CancelMax[e.c][i],e.ctx[i]))

    if e.kind == CLOSE: pass              # remote/local account effect is neutral

    V[o] = n
    if newVisible != none:
        m = newVisible
        if incoming(m) and active == e.c and not Messages[m].ack:
            Emit(ACK_AUTO,e.c,root=Singleton(m))
            # ACK_AUTO's context includes e, and both commit together.

ReceiveMessage(record):
    assert record is valid, complete, incoming, and already supplied locally
    AcceptExternal(record)

SendMessage(record):
    assert record is valid, complete, outgoing, and supplied after external success
    AcceptExternal(record)

AcceptOptionalOutgoingDelivery(record):
    assert record is valid, complete, outgoing, and externally delivered
    AcceptExternal(record)

AcceptExternal(record):
    ATOMIC:
        m = record.id
        if m in Messages: assert Messages[m].header == immutableHeader(record)
        if not CanOmitDeletedPayload(m):
            # Reuse immutable bytes if a complete copy already exists.
            if AvailableRecord(m) == none: StagedRecord[m] = immutable(record)
            Payload[m] = AvailableRecord(m)
        Emit(ADMIT,record.conversation,(m,immutableHeader(record)))
    # Entire accepted effect is durable/observable before success.

OpenConversation(c):
    ATOMIC:
        assert c in conversations
        root = IncomingIDs[c]            # immediate pre-state target
        active = c
        Emit(ACK_OPEN,c,root=root)

CloseConversation(c):
    ATOMIC:
        assert active == c
        active = none
        Emit(CLOSE,c,none)

DeleteMessage(c,m):
    ATOMIC:
        assert Visible(m) and Messages[m].conversation == c
        Emit(DELETE_ONE,c,root=Singleton(m))

ClearHistory(c):
    ATOMIC:
        assert c in conversations
        root = VisibleIDs[c]
        Emit(DELETE_ALL,c,root=root,localFullClear=true)

SetReminder(c):
    ATOMIC:
        assert c in conversations and not Reminder(c)
        Emit(SET_REMINDER,c,none)

ClearReminder(c):
    ATOMIC:
        assert c in conversations and Reminder(c)
        Emit(CLEAR_REMINDER,c,none)
```

After commit, promote/remove redundant StagedRecord references and refresh pending transfer needs. This housekeeping never removes a visible local record or a record still needed by a destination that has not accepted or deleted its ID. Disconnect/reconnect does not call any of these user procedures or change active.

## 5. Queries

```text
QueryConversation(c):
    SNAPSHOT of one committed state:
        assert c in conversations
        records = []
        for m in HistoryIndex[c].iterate():
            assert Visible(m) and Payload[m] is complete
            records.append(Payload[m])
        return (records,Unread[c],Reminder(c))

QueryConversationList():
    SNAPSHOT of one committed state:
        return {(c,Unread[c],Reminder(c)) for c in conversations}
```

The returned collection is materialized, or backed by a pinned immutable snapshot with equivalent output semantics. It must not read different account versions during one query. SNAPSHOT is local and changes no logical state; representation pins are not account effects. If a query pins record bytes while a later certificate removes Payload ownership, its bytes remain available to that query until its pin is released; this is transient output storage, not a resurrected message or a physical-erasure promise.

## 6. Receiver preparation and incorporation

The source of a remote update is the endpoint identified in its dot. Every unincorporated offer creates at most one pending descriptor for that dot. Source windowing normally leaves at most one current pending event per origin; receivers still tolerate delayed duplicate offers. No header is applied merely because it has arrived.

```text
OnOfferUpdate(source,n):
    assert source != r
    if n <= V[source]:
        SEND(source, APPLIED(r,source,n))
        return
    ticket = (UPDATE,source,n)
    Pending.ensure(ticket)
    NeedObject(ticket, EVENT(source,n))

PrepareUpdate(ticket):                  # fair background task, never ATOMIC wait
    if ticket.n <= V[ticket.source]:
        CancelTicket(ticket)
        return
    if not HaveObject(EVENT(ticket.source,ticket.n)): return
    e = DecodeEvent(EVENT(ticket.source,ticket.n))
    assert e.dot == (ticket.source,ticket.n) and e.ctx[e.dot.origin] == e.dot.n-1
    assert e.c in conversations and e.kind is specified
    Pending[ticket].header = e
    if e has a target root: NeedTree(ticket,e.argument.root)
    if e.kind == ADMIT:
        m = e.argument.id
        if not (m in Messages and Messages[m].deleted):
            NeedObject(ticket,MESSAGE(m))    # also pin an already available record
        else:
            CancelRecordNeed(ticket,m)

ReadyUpdate(e):
    if e.dot.n != V[e.dot.origin]+1 or not leVector(e.ctx,V): return false
    if e has a target root and not Closed(e.argument.root): return false
    if e.kind == ADMIT:
        m = e.argument.id
        if not (m in Messages and Messages[m].deleted) and AvailableRecord(m)==none:
            return false
    return true

TryIncorporate(ticket):
    if not Pending[ticket].hasHeader: return
    e = Pending[ticket].header
    ATOMIC:
        if e.dot.n <= V[e.dot.origin]: result = REPLAY
        else if not ReadyUpdate(e): result = NOT_READY
        else:
            IncorporateKnown(e)
            result = APPLIED_NOW
    if result in {REPLAY, APPLIED_NOW}:
        SEND(e.dot.origin, APPLIED(r,e.dot.origin,e.dot.n))
        CancelTicket(ticket)
        # Keep facts, prefixes, record ownership, and KeepRoot; release staging pins.
```

When MESSAGE(m) decoding completes, verify its immutable header agrees with the pending ADMIT, then store the full bytes in StagedRecord unless CanOmitDeletedPayload(m) already makes them unnecessary. A stale data packet for a canceled ticket is ignored; any already-decoded immutable node can be retained only according to the root-tracing rule. No local precondition such as message visibility or reminder-active is checked again for a remote event.

## 7. Source offers, applied receipts, and stable deletion certificates

Offer work rotates over all `(peer,stream)` pairs, where stream is UPDATE or GC. It never waits for a peer. A fair invocation performs one offer opportunity, then returns.

```text
OfferStep(peer, UPDATE):
    n = AppliedBy[peer] + 1
    if n <= V[r]:
        assert n in Outbox
        SEND(peer, OFFER(UPDATE,r,n))

OfferStep(peer, GC):
    k = CertAppliedBy[peer] + 1
    if k <= certSeq:
        assert k in CertOut
        SEND(peer, OFFER(GC,r,k))

OnApplied(peer, origin, n):
    assert origin == r and peer != r and 0 < n <= V[r]
    AppliedBy[peer] = max(AppliedBy[peer],n)
    ScheduleStableAdvance()

AdvanceStable():                        # finite background work; may use bounded batches
    limit = min(V[r], all AppliedBy[peer] for peer != r)
    while Retired < limit:
        n = Retired + 1
        ATOMIC:
            e = Outbox[n]
            if e.kind == ADMIT:
                MarkAllAccepted(e.argument.id)
            if e.kind in {DELETE_ONE, DELETE_ALL} and e.argument.root != EMPTY:
                certSeq += 1
                q = (origin=r, number=certSeq, deleteDot=e.dot,
                     conversation=e.c, root=e.argument.root)
                CertOut[certSeq] = immutable(q)  # pin before deleting Outbox reference
                ApplyCertificate(q)              # local storage-only effect
            Outbox.remove(n)
            Retired = n
    ScheduleCertificateRetirement()

ApplyCertificate(q):                    # called only inside ATOMIC
    o = q.origin
    assert q.number == CertV[o]+1
    assert q.deleteDot.origin == o and V[o] >= q.deleteDot.n
    assert Closed(q.root)
    # q is emitted only by AdvanceStable after every member incorporated its delete.
    ApplyTarget(GC,q.root,q.conversation)
    # No long-lived GC KeepRoot: CertOut/transaction/pending pins suffice.
    CertV[o] = q.number

OnOfferCertificate(source,k):
    if k <= CertV[source]:
        SEND(source,CERT_DONE(r,source,k))
        return
    ticket = (GC,source,k)
    PendingCertificates.ensure(ticket)
    NeedObject(ticket,CERT(source,k))

PrepareCertificate(ticket):
    if ticket.k <= CertV[ticket.source]: CancelTicket(ticket); return
    if not HaveObject(CERT(ticket.source,ticket.k)): return
    q = DecodeCertificate(CERT(ticket.source,ticket.k))
    assert (q.origin,q.number) == (ticket.source,ticket.k)
    assert q.conversation in conversations and q.deleteDot.origin == q.origin
    PendingCertificates[ticket].certificate = q
    NeedTree(ticket,q.root)

TryCertificate(ticket):
    if not PendingCertificates[ticket].hasCertificate: return
    q = PendingCertificates[ticket].certificate
    ATOMIC:
        if q.number <= CertV[q.origin]: result = REPLAY
        else if q.number != CertV[q.origin]+1 or not Closed(q.root): result = NOT_READY
        else if V[q.origin] < q.deleteDot.n: result = NOT_READY
        else:
            ApplyCertificate(q)
            result = APPLIED_NOW
    if result in {REPLAY, APPLIED_NOW}:
        SEND(q.origin,CERT_DONE(r,q.origin,q.number))
        CancelTicket(ticket)

OnCertificateDone(peer,origin,k):
    assert origin == r and peer != r and 0 < k <= certSeq
    CertAppliedBy[peer] = max(CertAppliedBy[peer],k)
    ScheduleCertificateRetirement()

RetireCertificates():
    limit = min(CertV[r], all CertAppliedBy[peer] for peer != r)
    remove all CertOut entries with key <= limit
    # Keep CertV, CertAppliedBy, certSeq, and all semantic/storage facts.
```

AdvanceStable's limit is captured for this invocation; continuing new operations cannot make its loop infinite. If bounded batches are used, persist the next Retired position and requeue the continuously enabled task. A certificate cannot overtake its originating deletion semantically: all replicas already incorporated that deletion before its creation, even if packets have arbitrary delivery order. The receiver's V check documents this invariant rather than adding an assumption.

Certificate cleanup changes storage, not account query results or business causality. A message may have several independent effective deletions and certificates; applying any one global certificate is sufficient, and all later ones are idempotent. An empty clear still has its ordinary logical update, causal context, replication and receipt. Its retirement creates no certificate and does not increment certSeq. Certificate numbers count only emitted nonempty certificates, not deletion dots. Completed GC targets have no KeepRoot entry; pending/transaction pins remain until processing finishes, and a source CertOut pin remains until every peer confirms. Covered memos are retained only while another live root reaches their node. A later distinct certificate may refetch/reprocess a collected target, safely and with the extra cost charged.

## 8. Object-fetch protocol

The tables below define concrete work-item behavior, rather than invoking a reliable-transport library. `NeedObject` deduplicates by immutable object key; a shared fetch keeps one fixed still-needed ticket as its source-retention witness until it completes. The source endpoint is that ticket's origin. Any ticket still needing a tree has a serviceable retained copy at its origin. Records can be obtained from the admission origin; no external retrieval is used.

```text
NeedObject(ticket,key):
    AddNeedReference(ticket,key)
    if HaveObject(key): return
    if no fetch job for key:
        Fetch[key] = (ownerTicket=ticket, chunks=none, total=unknown, receivedCount=0)
        AppendRequestWork(key,0)

Received(job,index):
    return job.total is known and job.chunks[index] != none

RequestStep(key,index):
    if no live need for key: remove job/work; return
    job = Fetch[key]
    if Received(job,index): remove this work item; return
    SEND(job.ownerTicket.source, GET(job.ownerTicket,key,index))
    RequeueThisRequestAtTail()

OnGet(peer,ticket,key,index):
    if ticket.source != r: return
    if ticket is UPDATE and ticket.n not in Outbox: return
    if ticket is GC and ticket.k not in CertOut: return
    bytes = LookupCompleteObjectBytes(key)
    if bytes == none:
        # Only obsolete requests or safely omitted locally deleted records can lack bytes.
        # A live target/header, or a still-needed record without safe omission evidence, missing bytes is a bug.
        return
    chunks = max(1,ceil(length(bytes)/L))
    if index < 0 or index >= chunks: return
    body = bytes[index*L : min((index+1)*L,length(bytes))]
    SEND(peer,DATA(ticket,key,index,chunks,body))

OnData(source,ticket,key,index,total,body):
    if no live Fetch[key] or Fetch[key].ownerTicket != ticket: return
    assert source == ticket.source and total >= 1 and 0 <= index < total
    job = Fetch[key]
    if job.total known: assert job.total == total
    else:
        job.total = total
        job.chunks = array(total, initialized to none)
        for j in 0..total-1:
            AppendRequestWorkUnlessPresent(key,j)
    if Received(job,index): assert job.chunks[index] == body
    else:
        job.chunks[index] = body
        job.receivedCount += 1
    if job.receivedCount == job.total:
        bytes = concatenate(job.chunks[0],...,job.chunks[total-1])
        decoded = decode(bytes)
        assert decoded typed identity == key
        PublishCompleteObject(key,decoded)
        remove Fetch[key] and all its request items
        WakeNeeders(key)

NeedTree(ticket,root):
    if root == EMPTY: return
    PinTreeNeed(ticket,root)
    if Closed(root): return
    NeedObject(ticket,root)
    if HaveObject(root):
        x = DecodedNode(root)
        NeedTree(ticket,x.left)
        NeedTree(ticket,x.right)
        if Closed(x.left) and Closed(x.right):
            RecordClosed(root)
```

For received trees, validate search ordering using each closed child's cached minimum/maximum key (computed from the node and its children); check the left maximum is below the node key and the right minimum above it. This validation has O(1) key comparisons per closed node. Canonical LEAF content has empty children and height 1. NODE objects are immutable under their declared origin/counter identity. Invalid encoded inputs are outside A-08's trusted execution but must not be published as account effects.

NeedTree's recursive expansion is implemented as deduplicated work on `(ticket,node)` dependencies. Already closed roots are pinned and then return without traversing descendants. NeedObject likewise registers a need even for an already available immutable object; repeated registrations are idempotent. This keeps cached target nodes and staged records alive until the new pending operation no longer needs them. Node arrival/closure wakes its registered parent dependencies; every ready parent is queued fairly. A recursion stack may instead be an explicit finite stack. Missing children cause no transaction to wait. A node can become closed only after its entire finite subtree has arrived.

`PublishCompleteObject` stores EVENT/CERT in that pending ticket's decoded staging, tree nodes in Objects, and MESSAGE in StagedRecord unless already retained or CanOmitDeletedPayload(m). MESSAGE identity and full-record consistency follow A-03 and its immutable header is checked before logical admission. A complete node, record, or header is never a partial incorporation. Pending record needs are removed as soon as the local deleted fact makes their bytes unnecessary.

`CancelTicket` removes that pending descriptor, its need references and staging pins, and its event/certificate decoded header if no longer needed. It does not remove Payload ownership, semantic facts, KeepRoot, or source Outbox/CertOut entries. A shared unfinished fetch whose owner is canceled is handled as follows: if the object is now complete, complete all references; if no remaining reference needs it, cancel it; otherwise choose a remaining live ticket, reset the request ownership to that ticket, retain consistent chunks already received for the same immutable object, and fairly request missing chunks from its source. For a fixed required target, an owner cannot become incorporated before that target becomes complete; for a record, owner cancellation before completion implies local deletion or another complete local copy. Therefore this rule cannot endlessly replace the witness for a fixed still-required object. Old-ticket DATA can be ignored safely.

`LookupCompleteObjectBytes` reads live source EVENT/CERT entries, retained target nodes, or Payload records. It need not traverse the whole ticket DAG per GET: trusted needers request only referenced keys. Stable source pinning supplies the lifetime guarantee. Cached encoded blobs are owned by their corresponding object: releasing its last storage owner also releases the cache, while transient query/packet pins may finish. In particular, MarkGloballyDeleted releases encoded MESSAGE bytes as well as Payload and StagedRecord ownership, and header/node retirement releases their encoded caches. All replies use the same encoding and fixed chunks; no current V, timestamp, retry number, or growing snapshot is appended to those packets.

## 9. Scheduling and node collection

Use fair cyclic service among local invocation/transaction work, received-packet work, offer work, object-request/closure work, ready-update/certificate work, and retirement/collection work. Within growing work categories use FIFO queues with serviced unfinished items appended to the tail; new work also appends at the tail. Deduplicate persistent need/offer items. Each fixed item has finitely many predecessors at each finite time. Each individual service step is finite. Infinite incoming traffic must not cause a receive loop that bypasses the other categories.

Offer work has a fixed cycle of two streams for each peer. Ready work revisits pending origins/certificates when V or required objects change and also retains a fairly scheduled retry item until applied or canceled. A disabled causal update is not dropped; dependencies progress through their own origins' streams. Source counters and queue positions survive disconnection.

```text
CollectTargetNodes():
    ATOMIC representation-only step:
        roots = all VisibleIDs and IncomingIDs
              + target roots in Outbox and CertOut
              + KeepRoot values
              + received target roots/child objects pinned by pending tickets
              + target roots held by a current local snapshot/transaction, if any
        marked = empty set
        stack = roots
        while stack nonempty:
            key = stack.pop()
            if key == EMPTY or key in marked or key not in Objects: continue
            marked.add(key)
            x = Objects[key]
            stack.push(x.left)
            stack.push(x.right)
        for key in Objects.keysSnapshot():
            if key not in marked:
                Objects.remove(key)
                ClosedTree.removeIfPresent(key)
                MinKey.removeIfPresent(key)
                MaxKey.removeIfPresent(key)
                for class in {ACK,DELETE,GC}: Covered.removeIfPresent((class,key))
```

Pending transfer pins include complete node objects received before their parent or header dependencies are fully expanded, as well as existing closed subtrees still needed by any pending ticket. Fragment arrays remain owned by live fetch jobs until publication/cancellation; they are collected separately. This prevents a collector from racing a partially assembled graph or invalidating ClosedTree for a retained parent. Once a root is retained, all its present descendants are retained; a closed root therefore stays closed across collection. Collection can be infrequent; correctness does not depend on running it on a deadline. A finite scan may delay a local operation finitely but never waits for a remote endpoint.

## 10. Implementation checks and later verification

The following are required invariants for the later executable implementation/model:

- V prefixes are causally closed; source dots have no gaps and are never reused; replay creates no new update.
- Every live source ticket retains its exact header and reachable target nodes; record omission requires local deletion plus all-admitted evidence or a globally stable deletion certificate.
- ClosedTree implies full descendant availability; Covered implies the matching monotone fact for every ID in that node.
- All persistent roots are exact duplicate-free AVL sets and snapshots do not change when newer index roots are created.
- LiveSettingOrigins[c] equals the number of origins i with SetMax[c][i] > CancelMax[c][i]; it starts at zero and changes with its vectors in the same transaction.
- Empty deletion targets create no certificate; emitted certificate numbers remain consecutive; completed GC targets require no permanent pin.
- Cached visibility/order/count queries match the Stage 1 oracle after every transaction, including nested ACK_AUTO emission.
- All-member receipts precede certificate creation; certificate cleanup preserves semantic flags and never frees a visible payload.
- Every fixed unsatisfied offer, fragment, incorporation, and receipt obligation receives the service needed by A-07's fixed-packet argument.

Stage 3 supplies executed verification; Stage 4 adds and reruns checks for the final reminder cache and certificate-retention optimizations. See the final traceability matrix and evidence index for current results. The specification and this pseudocode define the same final candidate; future edits require affected evidence to be renewed.

## 11. Earlier release after globally confirmed admission

allAccepted is local monotone storage evidence, not a replicated business update or an assumption about external retention. MarkAllAccepted is executed only when AdvanceStable retires this source's own ADMIT after all fixed peers sent APPLIED for that dot. The source already accepted it locally, so every member has accepted the ID. The bit is retained after header retirement. A stable deletion certificate is another sufficient proof and sets it as well. It is not inferred merely from one peer, local visibility, a sent packet, or receipt of someone else's ADMIT.

Release still requires local deleted=true. Every other replica known to have accepted m either retains its complete record while visible, or has permanent deletion and can incorporate a duplicate without bytes. Consequently a deleted source can stop serving m even before other replicas incorporate its deletion; any now-unanswerable old GET is already unnecessary at its destination. This does not release a still-visible local record or a deleted record whose initial admission remains unknown at some member. Keep message identity/flags, allAccepted, V and source update/target responsibilities. No additional network packet or counter is introduced.

ReleaseEncodedMessageOwnership drops the canonical MESSAGE blob's storage owner along with Payload/StagedRecord ownership, while preserving existing transient pins. This is the same ownership contract used by certificate cleanup. New external duplicates of a safely omitted deleted ID retain the immutable header and fresh logical dot but need not store content again. Other sources that lack allAccepted evidence continue retaining deleted bytes until their own admission becomes globally confirmed or a deletion certificate arrives.
