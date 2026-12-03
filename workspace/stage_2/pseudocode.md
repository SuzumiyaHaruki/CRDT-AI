# D-04 — Implementation and Verification Pseudocode

## 1. Conventions and primitive semantics

This is language-neutral pseudocode for [the specification](algorithm_specification.md). All functions that inspect/change account state run as finite jobs of one device-local actor. `atomic` below means local private construction followed by one durable root publication, never distributed atomicity. A network wait is represented by a pending object and returns control to the scheduler. Assertions describe valid-history conditions, not permission to reject a previously accepted remote user operation.

`PMap`/`PSet` are persistent balanced search trees with exact keys, path-copying updates, subtree element counts and encoded-byte sums. `get(k,default)`, `put`, `remove`, ordered iteration and membership have their usual exact finite-map/set semantics; `root()` retains an immutable root in O(1). `successors(b,p)` returns at most p entries strictly after b in order. `remove` is used for derived/local structures, never to unset a canonical true flag. Reclamation releases unreachable nodes after references from current roots, journal entries and transfers are removed. A plain copy implementation is semantically equivalent but has higher snapshot/update costs.

Vectors are PMaps with zero defaults. `covers(A,B)` means `for every (r,n) in B: A[r] >= n`; implement it by a simultaneous ordered traversal, so the work is linear in the two vector lengths. `vmax` takes pointwise maxima by the same ordered merge and bulk-builds a balanced tree in linear time. Values use unbounded counters. A vector root stores its exact serialized size, so journal budget accounting need not rescan every context. `incoming(h)` means `h.sender != accountA`, relying on valid supplied records and the fixed participant mapping once installed.

The fixed protocol codec uses one-byte tags: 0=false, 1=true, 2=nonnegative integer, 3=byte string, 4=UTF-8 text, 5=map, 6=array, 7=null. Integers use minimal unsigned base-128 little-endian groups with the high bit as continuation (unsigned LEB128). Tags 3/4 are followed by an untagged length integer and exactly that many bytes; text is not Unicode-normalized. Tags 5/6 have an untagged element/entry count, followed by their recursively encoded values. Map entries are sorted lexicographically by their complete encoded keys, which must be distinct; sets encode as sorted arrays of distinct encoded elements. Named structures encode as maps with their specified field names. Records encode as the array `(id,conversation,sender,orderToken,content)` using canonical supplied ID/token/content values. The decoder is built in before initialization and consumes exactly the declared length. A transfer manifest lists kind, request ID, total encoded bytes, chunk count and final-chunk length; fixed maximum-sized consecutive chunks cover those bytes. Duplicate indices must contain equal bytes. No hash, clock or probabilistic equality substitutes for these rules.

`persist(objects)` completes durable local writes. `publish(rootBundle)` installs all logical roots and local active/pin changes at one observable point, after their referenced objects are durable. During construction the old bundle remains the observable one. A local implementation can use copy-on-write roots plus a durable root-pointer record; crash recovery after lost local storage is outside scope. Successful completion follows publication. Local storage work is finite under A-12.

## 2. Types and low-level joins

```text
Core:
    Config                   # fixed mapping/codec, UNKNOWN only during bootstrap
    V: origin -> counter
    Msg: messageID -> (header, hint, ack: bool, del: bool)
    SetMax, CancelMax: conversation -> (origin -> counter)

Fields:
    Header: messageID -> immutable header       # only newly introduced headers
    Hint: messageID -> external-origin ID       # proposed lowering of hint
    Ack, Del: sets of message IDs
    SetMax, CancelMax: sparse proposed maxima

Patch: (baseVector, endVector, Fields)
Builder: (oldCore, proposedCore, changedMessageIDs, changedReminderPairs)

Device:
    id, accountA, Core, active
    Live, Unread: conversation -> ordered set of (orderToken, messageID)
    RemLive: conversation -> set of origins with SetMax > CancelMax
    Pins, Cache, OwnedResults: complete immutable local records
    metadataReady, initialized, InitCertificate, RecoveryCertificate
    Journal: FIFO of Patch, chargedBytes; journalLimit
    Peer: registered ID -> latest received service status/address
    Out[peer,channel]: (issuedSeq, lastCompletedSeq, activeRequest or NONE)
    In[peer,channel]:  (highestSeq, response or CLOSED)
    nextSyncMustBeFull: peer -> bool, default false
    LastSyncReport: (peer,requestID,capturedSourceV) or NONE
    FetchJobs, contentFIFO[peer], runnableTasks, garbageQueue

function JOIN_FIELDS(P,Q):
    result.Header = compatible union(P.Header,Q.Header)
    result.Hint = pointwise minimum(P.Hint,Q.Hint), absent = +infinity
    result.Ack = P.Ack union Q.Ack
    result.Del = P.Del union Q.Del
    result.SetMax = nested pointwise maximum(P.SetMax,Q.SetMax)
    result.CancelMax = nested pointwise maximum(P.CancelMax,Q.CancelMax)
    return result

function NEW_BUILDER(X):
    return Builder(X, immutable-root copy of X, empty set, empty set,
                   changedPairs=NONE, rebuildHistory=false, prebuiltHistory=NONE)

function WRITE_MESSAGE(b,m,header=ABSENT,hint=ABSENT,ack=false,del=false):
    old = b.proposedCore.Msg.get(m,ABSENT)
    if del or (old != ABSENT and old.del):
        new = (header=ABSENT,hint=ABSENT,
               ack=ack OR (old != ABSENT and old.ack),del=true)
        # Death absorbs headers/hints. A new checkpoint tombstone needs no header.
    else if old == ABSENT:
        assert header != ABSENT and hint != ABSENT
        new = (header,hint,false,false)
    else:
        assert header == ABSENT or header == old.header
        new = fresh copy of old immutable tuple
    if hint != ABSENT and not new.del: new.hint = min(new.hint,hint)
    new.ack = new.ack or ack
    new.del = new.del or del
    if new != old:
        b.proposedCore.Msg = put(b.proposedCore.Msg,m,new)
        b.changedMessageIDs.add(m)
    return CHANGED_FIELDS(old,new,m)
        # Header/hint only if inserted/lowered; Ack/Del only on false->true.

function WRITE_MAX(b,which,c,r,n):
    old = b.proposedCore[which][c].get(r,0)
    if n <= old: return empty Fields
    b.proposedCore[which][c] = put(...,r,n)
    b.changedReminderPairs.add((c,r))
    return Fields containing only which[c][r]=n

function APPLY_FIELDS(b,P):
    # Header insertion precedes flag application internally; no intermediate publish.
    for m in union(keys(P.Header),keys(P.Hint),P.Ack,P.Del):
        WRITE_MESSAGE(b,m,P.Header.get(m,ABSENT),P.Hint.get(m,ABSENT),
                      m in P.Ack,m in P.Del)
    for (c,r,n) in P.SetMax: WRITE_MAX(b,SetMax,c,r,n)
    for (c,r,n) in P.CancelMax: WRITE_MAX(b,CancelMax,c,r,n)

function APPLY_CHECKPOINT(b,S):
    assert S.Config != UNKNOWN
    if b.proposedCore.Config == UNKNOWN:
        b.proposedCore.Config = S.Config
        validate all retained bootstrap headers against S.Config
    else: assert b.proposedCore.Config == S.Config
    if USE_BULK(size(b.proposedCore.Msg),size(S.Msg)):
        b.proposedCore.Msg,b.changedPairs = MERGE_MESSAGE_MAPS(b.proposedCore.Msg,S.Msg)
        b.changedMessageIDs = IDs of b.changedPairs
        b.rebuildHistory = true
    else:
        for (m,e) in S.Msg:
            WRITE_MESSAGE(b,m,e.header,e.hint,e.ack,e.del)
    for (c,r,n) in S.SetMax: WRITE_MAX(b,SetMax,c,r,n)
    for (c,r,n) in S.CancelMax: WRITE_MAX(b,CancelMax,c,r,n)
    b.proposedCore.V = vmax(b.proposedCore.V,S.V)

function NEXT_EFFECT(b):
    context = b.proposedCore.V.root()
    i = context[id] + 1
    b.proposedCore.V = put(context,id,i)
    return ((id,i),context)
    # Kind and original target are determined by the constructor below.
    # Context is a logical cause, not a physical timestamp.

function IS_LIVE(X,m):
    return m in X.Msg and not X.Msg[m].del

function IS_UNREAD(X,m):
    return IS_LIVE(X,m) and incoming(X.Msg[m].header) and not X.Msg[m].ack

function REINDEX_CHANGED(b):
    newLive,newUnread,newRem = retained copies of current derived roots
    if b.prebuiltHistory != NONE:
        newLive,newUnread = b.prebuiltHistory
    else if b.rebuildHistory:
        newLive,newUnread = BUILD_HISTORY_INDICES(b.proposedCore)
    if Config has just changed from UNKNOWN to known:
        ensure empty indices for every conversation in known Config
    ensure default empty indices for every conversation in changed headers
    for m in b.changedMessageIDs:
        if b.prebuiltHistory != NONE or b.rebuildHistory: continue
        if IS_LIVE(b.oldCore,m):
            remove (old.header.order,m) from newLive[old.header.conv]
        if IS_UNREAD(b.oldCore,m):
            remove (old.header.order,m) from newUnread[old.header.conv]
        if IS_LIVE(b.proposedCore,m):
            insert (new.header.order,m) into newLive[new.header.conv]
        if IS_UNREAD(b.proposedCore,m):
            insert (new.header.order,m) into newUnread[new.header.conv]
    for (c,r) in b.changedReminderPairs:
        if b.proposedCore.SetMax[c][r] > b.proposedCore.CancelMax[c][r]:
            newRem[c].add(r)
        else: newRem[c].remove(r)
    return (newLive,newUnread,newRem)
```

`JOIN_FIELDS(P,Q)` retains P's roots and inserts/updates each Q entry, using path-copying point operations; it does not rescan all accumulated P entries for each single-field write. `CHANGED_FIELDS` includes both Header and Hint on a live insertion and includes true flags if present. On a new/changed deleted entry it emits Del and any new Ack, but never a header/hint removal instruction; Del itself is absorbing. A new tombstone can therefore be inserted without a header when incorporating a complete checkpoint/certified patch. A changed hint without a header is legal only when the base already covers that header. Valid guarded patches always satisfy this; malformed/untrusted mismatches are not silently incorporated. `old`/`new` in index code denote the corresponding Msg entries if present. Bootstrap indices may contain only conversations seen so far; no account query is enabled then.

## 3. Publication, automatic closure and bounded journal

```text
function AUTO_ACK(b,activeValue):
    if activeValue == NONE: return NONE
    targetRows = empty ordered array
    for m in b.changedMessageIDs in encoded-ID order:
        new = b.proposedCore.Msg.get(m,ABSENT)
        oldWasIncomingLive = IS_LIVE(b.oldCore,m)
                            and incoming(b.oldCore.Msg[m].header)
        # With changedPairs from a bulk checkpoint, read the old/new entries
        # directly from that ordered list instead of doing these map lookups.
        if IS_UNREAD(b.proposedCore,m)
           and new.header.conv == activeValue and not oldWasIncomingLive:
            targetRows.append(m)
    T = bulk-build an immutable ordered set from targetRows
    if T is empty: return NONE
    (dot,B) = NEXT_EFFECT(b)                  # after every triggering addition
    if b.rebuildHistory and USE_BULK(size(b.proposedCore.Msg),size(T)):
        b.proposedCore.Msg = STREAM_SET_ACK(b.proposedCore.Msg, sorted T)
        return Patch(B,b.proposedCore.V.root(),Fields(Ack=T))
    P = empty Fields
    for m in T: P = JOIN_FIELDS(P,WRITE_MESSAGE(b,m,ack=true))
    # One accepted automatic acknowledgement with original target exactly T.
    return Patch(B,b.proposedCore.V.root(),P)

function JOURNAL_CHARGE(p):
    # Exact logical encoding ["J1", p.baseVector, p.endVector, p.Fields].
    # The typed codec's four-element array and text "J1" contribute 6 bytes.
    return 6 + ENCODED_SIZE(p.baseVector) + ENCODED_SIZE(p.endVector)
             + ENCODED_SIZE(p.Fields)

function CACHE_PATCH(p):
    if p == NONE: return
    # A patch and every referenced map/vector root are immutable.
    if Journal is nonempty and ALL_FIELDS_EMPTY(p.Fields):
        q = Journal.last
        if ALL_FIELDS_EMPTY(q.Fields) and VECTOR_EQUAL(q.endVector,p.baseVector):
            combined = Patch(q.baseVector,p.endVector,empty Fields)
            combinedSize = JOURNAL_CHARGE(combined)
            if combinedSize <= journalLimit:
                # Mutate only the current journal's deque, never q/p or a captured list.
                remove last Journal entry; Journal.chargedBytes -= JOURNAL_CHARGE(q)
                while Journal.chargedBytes + combinedSize > journalLimit:
                    evict oldest Journal entry; release its journal-owned references
                append combined; Journal.chargedBytes += combinedSize
                release the removed tail's journal-owned references
                return
            # Keep the old journal if combined does not fit; try normal p admission.
    size = JOURNAL_CHARGE(p)
    if size > journalLimit: return
    while Journal.chargedBytes + size > journalLimit:
        evict oldest Journal entry; release its references
    append p to Journal; Journal.chargedBytes += size
    # All these effects already reside durably in Core. No peer receipt tested.

function COMMIT(b,newActive,patches,pinWrites=empty):
    indices = REINDEX_CHANGED(b)
    for (m,record) in pinWrites: persist immutable record blob
    newPins = Pins updated with pinWrites
    persist b.proposedCore,indices,newPins,newActive and referenced new nodes
    publish(Core=b.proposedCore,indices,Pins=newPins,active=newActive)
    for p in patches: CACHE_PATCH(p)
    schedule fair cleanup and fetch-job rechecks
    return SUCCESS
```

ALL_FIELDS_EMPTY tests all six field collections (Header, Hint, Ack, Del, SetMax, CancelMax), using stored sizes. VECTOR_EQUAL means exact componentwise equality with zero defaults, not one-way coverage: identical immutable roots are a constant-time fast path; otherwise compare ordered nonzero entries. No hash or physical time establishes equality. An empty semantic effect is not required: an opening with an already-covered acknowledgement target may have empty changed Fields. Its original accepted update remains covered by the certificate.

Journal FIFO/tail removals cost O(number removed); each stored entry is removed once by eviction or replacement. The combined certificate occupies the new tail position and is charged exactly once. Try combination before rejecting an oversized p, because using the earlier base can make the combined entry fit. A failed fit does not destructively pop q. Already captured planning lists and their entries retain their old references/values; replacement changes only the current journal, and no encoded active response is recaptured. Node deallocation can run in the fair garbage queue after references are released. The L bound is on reachable charged journal contents, not transient garbage or active captures. Optional journal maintenance does not hold a remote wait or determine whether an operation is accepted. The safety/cost argument for this restricted rule is in Section 11.5.

## 4. Local operation constructors

```text
function EXTERNAL_ACCEPT(record):
    assert complete valid immutable record supplied for this account
    # Even before metadataReady, validity is supplied by A-04;
    # check the full fixed participant mapping when available.
    assert existing live header for record.id, if any, matches
    # A deleted ID has no retained header. A-03/A-04 supply record consistency;
    # accepting it again leaves its absorbing tombstone intact.
    b = NEW_BUILDER(Core)
    B0 = Core.V.root()
    (acceptDot,acceptContext) = NEXT_EFFECT(b)
    P = WRITE_MESSAGE(b,record.id,HEADER(record),id)
    auto = AUTO_ACK(b,active)                 # active is NONE during bootstrap
    if auto != NONE: P = JOIN_FIELDS(P,auto.Fields)
    group = Patch(B0,b.proposedCore.V.root(),P)
    return COMMIT(b,active,[group],{record.id:record})
    # del already true is retained; cleanup can release the new pin afterwards.

function OPEN(c):
    require initialized and c in Config
    # Original semantic target: all incoming IDs in the pre-state Live[c].
    # An immutable filtered view defines it; no scan of already-acked IDs needed.
    b = NEW_BUILDER(Core)
    (dot,B) = NEXT_EFFECT(b)
    if USE_BULK(size(Core.Msg),count(Unread[c])):
        P = BULK_LOCAL_FLAGS(b,c,ACK_UNREAD)
        return COMMIT(b,c,[Patch(B,b.proposedCore.V.root(),P)])
    P = empty Fields
    for (_,m) in pre-state Unread[c]:
        P = JOIN_FIELDS(P,WRITE_MESSAGE(b,m,ack=true))
    return COMMIT(b,c,[Patch(B,b.proposedCore.V.root(),P)])

function CLOSE(c):
    require initialized and active == c
    b = NEW_BUILDER(Core); (dot,B) = NEXT_EFFECT(b)
    return COMMIT(b,NONE,[Patch(B,b.proposedCore.V.root(),empty Fields)])

function DELETE_MESSAGE(c,m):
    require initialized and active == c and IS_LIVE(Core,m)
            and Core.Msg[m].header.conv == c and LOCAL_BODY(m) != ABSENT
    b = NEW_BUILDER(Core); (dot,B) = NEXT_EFFECT(b)
    P = WRITE_MESSAGE(b,m,del=true)
    return COMMIT(b,active,[Patch(B,b.proposedCore.V.root(),P)])

function CLEAR_HISTORY(c):
    require initialized and c in Config
    targets = Live[c].root()                 # fixed pre-state, either direction
    b = NEW_BUILDER(Core); (dot,B) = NEXT_EFFECT(b)
    if USE_BULK(size(Core.Msg),count(Live[c])):
        P = BULK_LOCAL_FLAGS(b,c,DELETE_LIVE)
        return COMMIT(b,active,[Patch(B,b.proposedCore.V.root(),P)])
    P = empty Fields
    for (_,m) in targets: P = JOIN_FIELDS(P,WRITE_MESSAGE(b,m,del=true))
    return COMMIT(b,active,[Patch(B,b.proposedCore.V.root(),P)])

function SET_REMINDER(c):
    require initialized and c in Config and RemLive[c] is empty
    b = NEW_BUILDER(Core); ((self,i),B) = NEXT_EFFECT(b)
    P = WRITE_MAX(b,SetMax,c,self,i)
    return COMMIT(b,active,[Patch(B,b.proposedCore.V.root(),P)])

function CLEAR_REMINDER(c):
    require initialized and c in Config and RemLive[c] is nonempty
    seen = Core.SetMax[c].root()
    b = NEW_BUILDER(Core); (dot,B) = NEXT_EFFECT(b)
    P = empty Fields
    for (r,n) in seen: P = JOIN_FIELDS(P,WRITE_MAX(b,CancelMax,c,r,n))
    return COMMIT(b,active,[Patch(B,b.proposedCore.V.root(),P)])
```

Repeated complete external deliveries take `EXTERNAL_ACCEPT` again, preserving the message ID but assigning distinct acceptance identities. Repeated network delivery of the same Patch/checkpoint takes the following incorporation path and does not execute the user constructors. Patches containing empty Fields still carry causal coverage.

## 5. Incorporation and patch selection

```text
function INCORPORATE(reply):
    b = NEW_BUILDER(Core)
    cacheAdds = []
    if reply.kind == CHECKPOINT:
        APPLY_CHECKPOINT(b,reply.Core)
    else:
        p = reply.Patch
        if not covers(Core.V,p.baseVector): return NEED_FULL_CHECKPOINT
        APPLY_FIELDS(b,p.Fields)
        b.proposedCore.V = vmax(b.proposedCore.V,p.endVector)
        cacheAdds.append(p)
    auto = AUTO_ACK(b,active)
    if auto != NONE: cacheAdds.append(auto)
    COMMIT(b,active,cacheAdds)
    return SUCCESS
    # Never recheck a remote Delete/Open/ClearReminder user precondition.

function BUILD_SYNC_REPLY(frozenCore,frozenJournal,request):
    if request.forceFull:
        return CHECKPOINT(frozenCore,capturedSourceV=frozenCore.V)
    B = request.baseVector
    F = B.root(); P = empty Fields; unused = frozenJournal.copy()
    budget = configured positive finite comparison-work budget
    while not covers(F,frozenCore.V):
        chosen = NONE
        for entry in unused in captured FIFO order:
            consume work budget for vector comparisons
            if budget exhausted:
                return CHECKPOINT(frozenCore,capturedSourceV=frozenCore.V)
            if covers(F,entry.baseVector) and not covers(F,entry.endVector):
                chosen = entry; break
        if chosen == NONE:
            return CHECKPOINT(frozenCore,capturedSourceV=frozenCore.V)
        P = JOIN_FIELDS(P,chosen.Fields)
        F = vmax(F,chosen.endVector)
        remove chosen from unused
    return PATCH(Patch(B,F,P),capturedSourceV=frozenCore.V)
```

The planner's vector comparisons are counted even for rejected entries; it terminates on success, failure or budget exhaustion. Joining the selected fields includes all original entry effects, with redundant facts supplied by the certified bases. No partial plan is transmitted as if it covered the full source cut. A checkpoint is always the captured finite core, not a newly recaptured moving state.

## 6. Queries and content jobs

```text
function LOCAL_BODY(m):
    if not IS_LIVE(Core,m): return ABSENT
    if m in Pins: return Pins[m]
    if m in Cache: return Cache[m]
    if any live OwnedResults object has m: return its complete immutable record
    return ABSENT
    # All three stores use exact per-ID indices; tree lookup is O(log(N+1)).

function QUERY(c,b=LOWER_SENTINEL,p=configuredPageSlots):
    require initialized and c in Config and p > 0
    W = Live[c].successors(b,p)
    slots = []
    for (key,m) in W:
        record = LOCAL_BODY(m)
        slots.append(HAVE(record) if record != ABSENT
                     else MISSING(m,key))
    last = W.last.order if W nonempty else b
    end = (Live[c] has no key strictly greater than last)
    return (c,slots, interval=(b,last] or EMPTY, continuation=last,
            endAtThisState=end, unread=count(Unread[c]),
            reminder=(RemLive[c] nonempty))

function QUERY_LIST():
    require initialized
    # Iterate Config, Unread and RemLive maps together in their common
    # conversation-key order; all K initialized roots exist, including empty ones.
    # Construct the set in O(K) entry work, not K independent tree lookups.
    return unordered set {(c,count(Unread[c]),RemLive[c] nonempty):c in Config}

function NEW_FETCH_JOB(ids,owner):
    assert finite distinct ids, count <= configuredPageSlots
    assert every id already in Core.Msg
    job = (fresh local job ID, fixedIds=ids, unresolved=ids,
           results=empty, owner, probeRound=empty, queuedOrActivePeers=empty)
    persist/register job; schedule CHECK_FETCH(job)
    return pending handle

function CHECK_FETCH(job):
    if job is closed: return
    for m in copy(job.unresolved):
        if Core.Msg[m].del:
            job.results[m] = DELETED; job.unresolved.remove(m)
        else if LOCAL_BODY(m) != ABSENT:
            hold immutable record in job-owned results
            job.results[m] = AVAILABLE(record); job.unresolved.remove(m)
    if job.unresolved is empty:
        for m in job.fixedIds:
            if Core.Msg[m].del: job.results[m] = DELETED
        publish completed page result at this actor state
        cancel queued/active content attempts belonging to job on every peer
        # Completed owned results remain until caller release; filtered by del.
        job.closed = true
        maybe COMPLETE_INITIALIZATION()
        return
    if job.probeRound is empty:
        job.probeRound = finite list of currently reported-online peer IDs,
                         hints for unresolved IDs first, others afterwards,
                         each peer once in stable ID order within its group
    if job.probeRound nonempty:
        q = pop first peer
        if q not in job.queuedOrActivePeers:
            contentFIFO[q].append(job.id)
            job.queuedOrActivePeers.add(q)
    expose pending (or temporarily unavailable if no source currently eligible)
    # Keep CHECK_FETCH as a persistent fair task; a new probe round includes new peers.

function CONTENT_CLIENT_TICK(q):
    if not Peer[q].reportedOnline or Out[q,content].active != NONE: return
    while FIFO has a closed/ineligible job at front:
        pop it; remove q from that job.queuedOrActivePeers
    if FIFO empty: return
    job = pop front; ids = sorted current unresolved IDs of job
    if ids empty: remove q from job.queuedOrActivePeers; return
    START_REQUEST(q,content,CONTENT(ids,job.id))

function BUILD_CONTENT_REPLY(frozenCore,heldBodies,ids):
    statuses = empty map
    for m in ids:
        if m in frozenCore.Msg and frozenCore.Msg[m].del:
            statuses[m] = WAIT_SYNC
        else if m in heldBodies:
            statuses[m] = HAVE(heldBodies[m])
        else: statuses[m] = MISS
    return CONTENT_RESULT(statuses,checkpoint=NONE)
    # frozenCore and available body references are captured together in one actor job.

function APPLY_CONTENT_RESULT(reply,job):
    if reply.checkpoint != NONE:
        INCORPORATE(CHECKPOINT(reply.checkpoint))
    # The checkpoint publication includes all generated acknowledgements.
    # Now, still in the actor job, publish only records live in that current state.
    for (m,status) in reply.statuses:
        if m not in job.fixedIds: reject invalid response
        if Core.Msg[m].del:
            job.results[m] = DELETED; job.unresolved.remove(m)
        else if status is HAVE(record):
            assert HEADER(record) == Core.Msg[m].header
            hold record in job-owned results; optionally insert in bounded Cache
            job.results[m] = AVAILABLE(record); job.unresolved.remove(m)
        else if status == WAIT_SYNC:
            ensure recurring synchronization with the replying peer is registered
            # This notification is not a logical update or deletion evidence.
            # Leave the ID unresolved until complete normal sync or local evidence.
        # MISS does not resolve the ID; no absence/end is inferred.
    CHECK_FETCH(job)

function EVICT_CACHE_TO_BUDGET():
    while Cache.bytes > configuredCacheByteCapacity:
        remove least recently used cache reference
    # Never remove a Pins entry or an owned result still held by its caller.
```

Record results are linearized at their publication; a later deletion does not retroactively invalidate a completed result. Subsequent queries, current local availability and pending final page results filter del. Empty/end range requests use the query's explicit covered range; `NEW_FETCH_JOB(empty)` completes immediately with no network request. A bare MISS is never deletion or end.

## 7. Request/response transport state machine

Transport sequencing and source state capture are actor/local jobs. Encoding a response may be a multi-quantum task over retained immutable roots. Processing duplicate requests during encoding reuses the same captured object; it never recaptures a newer source state.

```text
function CHUNK_EXACTLY(bytes,reqID):
    b = configured positive maximum chunk bytes
    k = ceiling(length(bytes)/b)             # typed reply encoding is nonempty
    manifest = (MANIFEST,reqID,totalBytes=length(bytes),chunkBytes=b,
                chunkCount=k,lastChunkBytes=length(bytes)-(k-1)*b)
    chunks = [(CHUNK,reqID,i,bytes[i*b:min((i+1)*b,length(bytes))]):0<=i<k]
    return immutable manifest,chunks

function DECODE_EXACT_COMPLETE_RESPONSE(staging,originalRequest):
    f = staging.manifest
    assert f.chunkBytes > 0 and f.chunkCount > 0
    assert 0 < f.lastChunkBytes <= f.chunkBytes
    assert f.totalBytes == (f.chunkCount-1)*f.chunkBytes + f.lastChunkBytes
    assert staging has each index 0..f.chunkCount-1 and no out-of-range index
    assert every chunk has matching request ID and the corresponding exact length
    bytes = concatenate chunk data in increasing index order
    wire = decode one typed value using the fixed codec
    assert no trailing bytes
    reply = UNPACK_WIRE_REPLY(wire,originalRequest.payload)
    assert reply has the expected channel-specific fields
    return reply

function START_REQUEST(q,channel,payload):
    assert Peer[q].reportedOnline and Out[q,channel].active == NONE
    n = Out[q,channel].issuedSeq + 1
    reqID = (id,q,channel,n)
    request = immutable (reqID,payload)
    persist issuedSeq=n and active request with empty chunk staging
    Out[q,channel].active = request
    register retry task: send exactly request each retry quantum while active

function SYNC_CLIENT_TICK(q):
    if not Peer[q].reportedOnline or Out[q,sync].active != NONE: return
    force = not metadataReady or nextSyncMustBeFull[q]
    START_REQUEST(q,sync,SYNC(Core.V.root(),force))

function ON_REQUEST(request):
    (client,self,channel,n) = request.id
    rec = In[client,channel]
    if n < rec.highestSeq:
        send CLOSED(request.id); return
    if n == rec.highestSeq:
        if rec.response is active/preparing:
            ensure its retry/encoding task remains registered
        else: send CLOSED(request.id)
        return
    close/release prior rec.response if any
    persist rec.highestSeq=n, rec.response=CLOSED
    if not Peer[client].reportedOnline:
        send CLOSED(request.id); return
    if not metadataReady:
        send NOT_READY(request.id); return
    S = Core.root()                           # immutable, finite source cut
    if channel == sync:
        capturedInput = (S,Journal.copyRoots(),request.payload)
        responseBuilder = BUILD_SYNC_REPLY(capturedInput)
    else:
        ids = request.payload.ids
        held = complete locally available record references for ids live in S
        capturedInput = (S,held,ids)
        responseBuilder = BUILD_CONTENT_REPLY(capturedInput)
    rec.response = PREPARING(request.id,capturedInput,responseBuilder)
    register finite build/encode job for this rec.response:
        logicalReply = responseBuilder result
        bytes = encode(PACK_WIRE_REPLY(logicalReply,request.payload))
        call ENCODING_FINISHED with this same response handle and bytes
    # Any newer request/offline report can close it; late completion then discards output.

function ENCODING_FINISHED(responseHandle,encodedBytes):
    if responseHandle is no longer active: discard bytes; return
    responseHandle.manifest,responseHandle.chunks = CHUNK_EXACTLY(encodedBytes,responseHandle.reqID)
    release captured planner/journal/source roots not needed by the encoded response
    responseHandle.state = READY
    register response retry task, cycling manifest and every numbered chunk

function ON_RESPONSE_PACKET(peer,channel,reqID,packet):
    out = Out[peer,channel]
    if out.active == NONE or out.active.id != reqID:
        if reqID.seq == out.lastCompletedSeq: send DONE(reqID)
        else: send CANCEL(reqID)
        return
    if packet is CLOSED or NOT_READY:
        CLOSE_CLIENT_ATTEMPT(peer,channel,retryLogicalWork=true)
        return
    if out.active.state == APPLYING: return   # no second application job
    verify packet is a valid manifest or chunk for reqID
    stage by index; ignore equal duplicate bytes; reject unequal duplicate bytes
    if manifest/declared chunks are not all present: return
    decoded = DECODE_EXACT_COMPLETE_RESPONSE(staging,out.active)
    # Prevent another packet callback from applying this request twice.
    mark this active request APPLYING and enqueue/perform one actor application job
    APPLY_COMPLETE_RESPONSE(peer,channel,reqID,decoded)

function APPLY_COMPLETE_RESPONSE(peer,channel,reqID,decoded):
    if reqID is no longer the current APPLYING request: return
    if channel == sync:
        firstBaseline = not metadataReady
        if firstBaseline: assert decoded.kind == CHECKPOINT
        outcome = INCORPORATE(decoded)
        if outcome == NEED_FULL_CHECKPOINT:
            nextSyncMustBeFull[peer] = true
            send CANCEL(reqID)
            CLOSE_CLIENT_ATTEMPT(peer,channel,true)
            return
        nextSyncMustBeFull[peer] = false
        if firstBaseline: INSTALL_FIRST_BASELINE_CERTIFICATE(reqID,decoded.Core)
        assert decoded data covers decoded.capturedSourceV
        LastSyncReport = (peer,reqID,decoded.capturedSourceV.root())
        persist/report LastSyncReport, replacing the previous report
    else:
        job = FetchJobs[current request's job ID]
        if not job.closed: APPLY_CONTENT_RESULT(decoded,job)
    # CHECK_FETCH may have cancelled content attempts after resolving its job.
    # This response has nevertheless been consumed once; completing it is harmless.
    persist Out[peer,channel].lastCompletedSeq = reqID.seq
    send DONE(reqID)
    CLOSE_CLIENT_ATTEMPT(peer,channel,retryLogicalWork=false)

function CLOSE_CLIENT_ATTEMPT(peer,channel,retryLogicalWork):
    old = Out[peer,channel].active
    if old == NONE: return
    if channel == content:
        job = FetchJobs[old.payload.jobID]
        job.queuedOrActivePeers.remove(peer)
        keep unresolved job registered; do not mark MISS as final
    release old chunks,request-vector references,retry task
    Out[peer,channel].active = NONE
    # Existing recurring sync/content jobs start fresh requests later as needed.

function CANCEL_CLIENT_ATTEMPT(peer,channel):
    if Out[peer,channel].active != NONE:
        send CANCEL(Out[peer,channel].active.id)
        CLOSE_CLIENT_ATTEMPT(peer,channel,false)
    # If CANCEL is lost, future obsolete response packets elicit it again.

function ON_DONE_OR_CANCEL(client,channel,reqID):
    if In[client,channel].response belongs to reqID:
        release captured roots,body references,encoded bytes and retry/build task
        In[client,channel].response = CLOSED
        persist highestSeq and CLOSED status
    # Delayed control for another sequence has no effect on the current transfer.
```

While an active request is APPLYING, its duplicate packets are ignored/staged without enqueuing another application job. All packet and application jobs are serialized; no callback may close a newly created later request by using an old handle. `APPLY_COMPLETE_RESPONSE` and its final close refer to the original handle: if it was already closed during content completion, final close is a no-op. These handle checks are part of the implementation, not optional race detection.

Source DONE/CANCEL handling never advances a remote logical V or authorizes deleting an undeleted pin. It releases only transport objects. Losing these controls cannot cause an infinite buffer wait at reachable endpoints: a still-active source retries packets, eliciting the same fixed control. After a permanently absent peer is reported offline, release is unconditional and needs no control delivery.

## 8. Discovery, fair jobs and cleanup

```text
function ON_SERVICE_RESPONSE(records):
    for rec in records:
        if rec.id == id: continue
        persist/update Peer[rec.id] with received status/address
        if rec.online:
            ensure SYNC_CLIENT_TICK(rec.id), CONTENT_CLIENT_TICK(rec.id) tasks exist
        else:
            for channel in [sync,content]:
                CANCEL_CLIENT_ATTEMPT(rec.id,channel)
                close/release In[rec.id,channel].response; persist CLOSED status
            remove obsolete per-peer queued probe items
            remove this peer from affected jobs' queuedOrActivePeers
    if returning initialized replica and retained validation is complete:
        COMPLETE_RECOVERY_AFTER_FIRST_RESPONSE()
    # Registration is not removed by an offline report. No Core/active/pin mutation.

function FAIR_SCHEDULER():
    forever while device functions:
        round = finite snapshot of runnable persistent/one-shot tasks
        for task in round in stable queue order:
            if still enabled: perform one finite quantum
        append newly registered tasks for a following round
    # A network wait suspends that task's work, never the actor/scheduler.

function DISCOVERY_TICK():
    issue/maintain an A-13 query; process every returned finite response fairly
    remain continuously enabled for future queries

function CLEANUP_TICK():
    for one fair batch of locally del=true message IDs:
        release any Pins,Cache,unconsumed owned-record references for those IDs
        # Completed result descriptors can retain IDs/status; no live record exposed.
    EVICT_CACHE_TO_BUDGET()
    release a finite batch of unreachable persistent nodes/closed transfer bytes
    release closed fetch jobs whose owner/results and queue/request references ended
    for one fair batch of currently offline reported peers:
        close any remaining transfer references for those peers
    # Journal entries may be dropped at any time after canonical durability.
    # Never delete Msg flags, V entries or reminder maxima in this version.
```

Cleanup batches use persistent cursors/finite rounds, not a newest-first scan that can starve an old deleted payload. `DISCOVERY_TICK` and all retry tasks continue without an absolute real-time deadline. A fixed packet that remains needed is sent infinitely often in an infinite reachable execution; A-07 supplies delivery. New jobs and peers cannot reset an already captured response or permanently displace older enabled tasks.

## 9. Initialization, initial selection and return

```text
function CREATE_INITIAL_ACCOUNT_REPLICA(config):
    Core = empty canonical state with Config=config
    active=NONE; Pins=Cache=OwnedResults=empty
    build K empty indices; metadataReady=initialized=true
    initialize local journal,service/session maps,task queues and certificates empty
    persist roots/counters; REGISTER_BACKGROUND_TASKS()

function CREATE_NEW_DEVICE(accountIdentity):
    assign externally registered never-reused replica ID
    Core = empty bootstrap state with Config=UNKNOWN
    active=NONE; metadataReady=initialized=false
    Pins=Cache=OwnedResults=empty; initialize all local maps/queues/certificates empty
    persist state and zero request sequences; REGISTER_BACKGROUND_TASKS()
    # EXTERNAL_ACCEPT is enabled now; ordinary user commands/queries are not.
    # Sync requests force a full checkpoint until the first baseline.

function SELECT_INITIAL_IDS(sourceCut,n,B):
    build temporary per-conversation live order indices by scanning sourceCut.Msg
    candidates[c] = iterator over last at most n[c] live IDs of sourceCut in c,
                    in descending stable message order
    selected=[]; remaining=B
    queue = conversation IDs with nonempty candidates, in stable ID order
    while queue is nonempty:
        c = pop front; m = next(candidates[c])
        size = sourceCut.Msg[m].header.completeRecordBytes
        if size <= remaining:
            selected.append(m); remaining -= size
        if candidates[c] has next: append c to queue
    return selected

function INSTALL_FIRST_BASELINE_CERTIFICATE(reqID,sourceCut):
    # INCORPORATE has already joined sourceCut with every bootstrap effect.
    assert active == NONE and Core.Config != UNKNOWN
    metadataReady=true
    selected = SELECT_INITIAL_IDS(sourceCut,configuredRecentCounts,configuredInitBytes)
    InitCertificate = (sourceReqID=reqID, sourceV=sourceCut.V.root(),
                       selected=selected, coveredAtInstall=Core.V.root(), jobs=[])
    for group of at most pageSlots IDs in selected:
        InitCertificate.jobs.append(NEW_FETCH_JOB(group,owner=initialization))
    persist certificate and metadataReady
    COMPLETE_INITIALIZATION()

function COMPLETE_INITIALIZATION():
    if initialized or InitCertificate absent: return
    if every certificate fetch job resolved as Available or Deleted:
        assert Config contains the supplied K conversations and indices are coherent
        assert background discovery,sync,content,cleanup tasks registered
        initialized=true
        InitCertificate.completionV=Core.V.root()
        persist/publish initialized flag and certificate
        release initial-result ownership according to normal cache/user policy
    # New external messages, new sync cuts and new devices never restart this check.

function RETURN_WITH_RETAINED_STATE():
    retain Core,active,Pins,initialized,metadataReady,request sequences/watermarks,
           outstanding user fetch jobs and any incomplete initialization certificate
    validate retained immutable headers/counters and locally retained pin blobs
    rebuild derived indices from Core if necessary; perform finite local work only
    close interrupted outgoing requests with CLOSE_CLIENT_ATTEMPT
    close/release incoming responses while preserving their highest sequence
    clear obsolete probe FIFO entries and queuedOrActivePeers memberships
    retain unresolved fetch jobs for fresh fair probe rounds
    REGISTER_BACKGROUND_TASKS()
    if initialized:
        enable ordinary local operations immediately after finite local reindex
        LastSyncReport = NONE                 # subsequent report belongs to this return
        RecoveryCertificate = (retainedV0=Core.V.root(), waitingFirstService=true)
    else: resume existing bootstrap/initialization certificate and fetch jobs
    # No accepted event is replayed with a new identity/context/target.

function COMPLETE_RECOVERY_AFTER_FIRST_RESPONSE():
    if RecoveryCertificate.waitingFirstService:
        assert retained effects are in Core and pending jobs/sync tasks are registered
        RecoveryCertificate.completionV=Core.V.root()
        RecoveryCertificate.latestSync=LastSyncReport
        RecoveryCertificate.waitingFirstService=false
        persist/publish recovery completion certificate

function REGISTER_BACKGROUND_TASKS():
    register persistent discovery,cleanup,garbage and incoming transport tasks
    for each known reported-online peer:
        register recurring sync/content client tasks
    for each unresolved fetch job: register CHECK_FETCH(job)
```

For a first device at account creation, the environment supplies the fixed mapping and empty initialized state per A-02/A-11. For joining devices, UNKNOWN is only a bootstrap-local configuration marker; a supplied full baseline must agree with every trusted record already accepted. Such a device never serves an incomplete account checkpoint. Initialization preserves, rather than replays, its own bootstrap prefix.

`REGISTER_BACKGROUND_TASKS` does not wait for an absent peer. Recovery's completion certificate intentionally covers retained state and actually received cuts, as defined in the specification; recurring anti-entropy is responsible for later remote freshness. Once the required sources are available, initialization's fixed finite selected jobs and each later finite page request resolve despite new ordinary updates.

## 10. Verification hooks and limits

An implementation/model should expose immutable snapshots of Core, derived projections, logical event constructors (including their original semantic targets), transfer handles, and the set of durable live origin pins. An optional verification-only event log records original dots/contexts/targets before compaction; it is not part of required runtime storage. Compare each published state with the D-02 oracle, check `Unread` from flags independently, and compare reminder maxima with explicit setting/clear events.

Important transition checks are complete-prefix coverage, contextual patch composition, one-apply-per-request, immutable response bytes, no target expansion, atomic active closure, complete local record retention, and preserving bootstrap/offline events during every checkpoint join. Exercise the Stage 1 H-01–H-26 histories, plus pre-initialization external admission, oversized initial bodies, patch-cache misses, cancellation racing content completion, and dropped DONE/CANCEL packets. The narrow reminder-construction check is reported in specification Section 13; the other listed checks are covered separately by D-07 and the final Stage 4 evidence.

## 11. Final optimized representation and bulk primitives

This section and the edited call sites above are normative for the final candidate. The pre-optimization version is retained in [the Stage 4 baseline](../stage_4/baseline/pseudocode.md). The target semantics, durability, pins, lifecycle certificates and fixed-response transport identities are unchanged. Canonical message entries now use the absorbing deleted form described below. Stage 3 supplies semantic verification; Stage 4 supplies refinement checks and reruns in [D-08](../stage_4/complexity_analysis.md).

### 11.1 Bulk maps and history indices

All metadata maps use the exact canonical encoded ID bytes as their key order. History indices retain the independent supplied message order. BUILD_SORTED takes a strictly increasing array of key/value pairs, recursively selects its midpoint as the root and builds the two subarrays. Each immutable node stores height, subtree count and encoded-size aggregates. It produces a balanced tree in linear node work; it does not sort its input. Empty input yields an empty root. Point updates retain the earlier balanced-tree semantics.

```text
function USE_BULK(n,t):
    return t > 0 and t * max(1,ceil(log2(n+1))) >= n+t
    # A deterministic work estimate, not a business precondition or timing promise.

function MERGE_MESSAGE_MAPS(old,other):
    left,right = ordered iterators over old,other
    rows=[]; changed=[]
    while either iterator has an entry:
        if only left remains or left.key < right.key:
            append left to rows; advance left
        else if only right remains or right.key < left.key:
            append right to rows; changed.append((right.key,ABSENT,right.value)); advance right
        else:
            if left.del or right.del:
                e = (ABSENT,ABSENT,left.ack OR right.ack,true)
            else:
                require identical immutable headers
                e = (left.header,min(left.hint,right.hint),left.ack OR right.ack,false)
            rows.append((left.key,e))
            if e != left.value: changed.append((left.key,left.value,e))
            advance both
    return BUILD_SORTED(rows),changed

function BULK_LOCAL_FLAGS(b,c,kind):
    # Called only for a new local opening or clear, before any Msg change.
    rows=[]; targetRows=[]; P=empty Fields
    for (m,e) in ordered b.oldCore.Msg:
        match = not e.del and e.header.conv==c  # short-circuit before absent header
        if kind==ACK_UNREAD:
            match = match and incoming(e.header) and not e.ack
        if match:
            new = e with ack=true if kind==ACK_UNREAD
                  else (ABSENT,ABSENT,e.ack,true)
            rows.append((m,new)); targetRows.append(m)
            append m to P.Ack if kind==ACK_UNREAD else P.Del
        else: rows.append((m,e))
    b.proposedCore.Msg = BUILD_SORTED(rows)
    b.changedMessageIDs = bulk-build the ordered set targetRows
    # P.Ack/P.Del is likewise bulk-built from its sorted distinct appended IDs.
    live,unread = retained roots of current Live,Unread
    unread = unread with c's root replaced by empty
    if kind==DELETE_LIVE: live = live with c's root replaced by empty
    b.prebuiltHistory = (live,unread)
    return P

function STREAM_SET_ACK(messageMap,sortedIds):
    # sortedIds is exactly AUTO_ACK's new target, ordered by encoded ID.
    # Both iterators advance monotonically; every supplied ID must be present.
    traverse messageMap and sortedIds together
    emit each message entry once, setting ack=true only on an equal target ID
    assert every target consumed
    return BUILD_SORTED(emitted rows)

function BUILD_HISTORY_INDICES(X):
    allocate K empty per-conversation live/unread arrays
    for (m,e) in X.Msg:
        if not e.del:
            append (e.header.order,m) to liveArray[e.header.conv]
            if incoming(e.header) and not e.ack:
                append (e.header.order,m) to unreadArray[e.header.conv]
    sort each array by the supplied complete message order
    build each index with BUILD_SORTED
    return the K live and unread roots
```

The changedPairs list lets AUTO_ACK inspect old/new entries without repeated Msg lookups on the bulk path. The pairs refer to the original pre-publication state and the joined candidate. If automatic acknowledgements are small, ordinary point WRITE_MESSAGE remains valid; if large, STREAM_SET_ACK builds the same OR result. REINDEX_CHANGED uses the final candidate after either path. Reminder-origin index changes are still applied by its existing changedReminderPairs loop. Only local opening/clearing uses prebuiltHistory, because its precise effect permits replacing one unread/live root; a generic remote checkpoint rebuilds history indices when the bulk path is chosen. Sorting these history arrays can cost O(H log(H+1)); bulk Msg construction does not claim linear end-to-end initialization for arbitrary independent ID and message orders.

Per-conversation empty roots already exist on initialized devices; allocating all K is only necessary at account creation/first configuration installation. A routine operation does not loop over K merely to re-create empty defaults. Temporary arrays and new tree roots remain private, and COMMIT publishes all fields/indices/active together. Full-scan bulk construction trades O(N) temporary nodes for fewer point-update traversals; small changes retain structural sharing and do not scan N.

### 11.2 Lossless wire layout W1

W1 is an array layout inside the unchanged typed codec from Section 1, not a new semantic CRDT. The whole logical response is packed and encoded once from the frozen response object before chunking. Every chunk retains exactly the earlier request ID/manifest rules. The receiver reconstructs a complete ordinary CHECKPOINT/PATCH/CONTENT_RESULT before invoking INCORPORATE or publishing a body. Zero vector/maxima entries are omitted as their equivalent sparse representation. Wire packing alone changes no canonical fact. The separate tombstone refinement removes only deleted headers/hints, retaining every ID and ack/del fact.

`IDBYTES(id)=encode(id)` uses the exact canonical typed bytes, with no hashes or Unicode normalization. For a strictly IDBYTES-ordered row sequence, previous initially equals the empty byte string; encode an ID as `(p,suffix)` where p is the longest common byte-prefix length with previous and `suffix=IDBYTES(id)[p:]`. Then previous becomes the complete ID bytes. Decode as `previous[:p]+suffix`, require `0<=p<=len(previous)`, strictly increasing reconstructed IDs, exact typed decoding and no duplicate IDs. The first prefix is zero. Prefixes may end within a UTF-8 character because reconstruction happens in bytes before text decoding. This never encodes message-order intervals or assumes dense IDs.

**PACK_CORE(X)** returns `[Config, Origins, MessageRows, VectorRows, SettingRows, CancellationRows]`:

- Conversation indices are zero-based in the Config conversation keys sorted by IDBYTES. Origins is the sorted unique list of IDs appearing in V, either reminder map, or any live message hint. Table entries retain the exact original ID value.
- Each message row is `[p,suffix,conversationIndex,senderBit,orderToken,completeRecordBytes,hintOriginIndex,flags]`. senderBit is 0 for account A and 1 for the fixed other participant supplied by that conversation's Config. `flags = (ack ? 1 : 0) + (del ? 2 : 0)`. Message ID is reconstructed from the row prefix; the full original header is reconstructed from the row and fixed participants. A deleted entry instead has the shorter row `[p,suffix,flags]` with flags 2 or 3; decoding reconstructs `(ABSENT,ABSENT,ack,true)`. Its message ID and acknowledgement are retained. Row arity distinguishes the two forms.
- VectorRows is the list `[originIndex,counter]` for positive V entries, in origin order. SettingRows/CancellationRows contain `[conversationIndex,originIndex,counter]` for positive entries, in conversation/origin order. They preserve sparse maxima exactly. Tables/indices must be valid and unique, masks in 0..3 and sender bits in 0..1.

**PACK_FIELDS(P)** chooses the smaller exact typed encoding of `[0,P]` and `[1,MessageChangeRows,SetMax,CancelMax]`, choosing the latter on a tie. Cached encoded-size aggregates or a finite sizing traversal may be used; no heuristic size estimate affects the choice. The generic form decodes directly to P. The front-coded form is defined below. MessageChangeRows covers the ordered union of IDs in Header, Hint, Ack and Del, once each. Each row is `[p,suffix,headerOption,hintOption,flags]`; the flag bits indicate membership in Ack/Del. `headerOption=[]` if absent, otherwise `[[conversation,sender,orderToken,completeRecordBytes]]`; its ID is the row's decoded ID. `hintOption=[]` if absent, otherwise `[originID]`. The option-array representation avoids reserving any legal ID as an absence sentinel. Reminder maps remain their sparse generic maps. Decoding the selected tagged form restores the exact field sets/maps; omitted headers/hints remain omissions, not empty values. This avoids the measured expansion of front-coded flag-only patches with random IDs, while retaining savings on shared-prefix IDs.

```text
function PACK_WIRE_REPLY(reply,originalRequestPayload):
    if reply.kind==CHECKPOINT:
        assert equalVectors(reply.capturedSourceV,reply.Core.V)
        return ["W1",0,PACK_CORE(reply.Core)]
    if reply.kind==PATCH:
        B = originalRequestPayload.baseVector
        assert equalVectors(B,reply.Patch.baseVector)
        E = reply.Patch.endVector; S = reply.capturedSourceV
        assert covers(E,B) and covers(E,S)
        increments = {r:E[r]-B[r] : E[r]>B[r]}
        deficits = {r:E[r]-S[r] : E[r]>S[r]}
        return ["W1",1,increments,PACK_FIELDS(reply.Patch.Fields),deficits]
    return ["W1",2,reply.statuses,[]]
        # Final content replies have no checkpoint; see Section 11.3.

function UNPACK_WIRE_REPLY(wire,originalRequestPayload):
    assert wire has tag "W1" and correct arity/types
    if wire.kind==0:
        X = inverse PACK_CORE, validating exact IDs/headers/tables/flags
        return CHECKPOINT(X,capturedSourceV=X.V)
    if wire.kind==1:
        B = originalRequestPayload.baseVector   # retained immutable request B
        E = B + wire.increments                 # componentwise, omitted=zero
        require every increment > 0
        S = E - wire.deficits
        require every deficit > 0 and <= E[r]; omit resulting zero entries
        return PATCH(Patch(B,E,inverse PACK_FIELDS(wire.fields)),capturedSourceV=S)
    assert wire.kind==2 and wire.checkpointOption==[]
    return CONTENT_RESULT(wire.statuses,checkpoint=NONE)
```

Do not decode a patch against the receiver's *current* V: it may have advanced while the response was in flight. The exact original request payload remains owned by Out[peer,channel] until the matching response is completely applied/closed. The source uses that same request B. E can include requester-only prefixes, so S is reconstructed with deficits rather than incorrectly equated with E. Full checkpoints remain self-contained and need no request base. Content records retain their immutable complete-record codec. D-04's existing header compatibility, patch-base guard and atomic closure checks still run after unpacking. The executable reference kernels in `stage_4/optimization_kernels.py` also decode old checkpoint-bearing content responses for baseline comparisons; final algorithm senders use only the empty option and final receivers may reject the old variant.

### 11.3 Deletion notifications on content requests

A source finding local del=true sends WAIT_SYNC for that ID, not a standalone deletion effect or a full checkpoint. The fixed notification makes no claim about causal coverage. The receiver leaves that ID pending unless its own complete state already proves deletion or a live local record resolves the request. It keeps ordinary synchronization with the replying peer scheduled; an active sync is never restarted just to obtain a newer cut. If its cut predates the deletion, the next recurring sync eventually includes it. Once a complete certified delta/checkpoint is incorporated, COMMIT schedules CHECK_FETCH and the deletion resolves the slot. A full original clear is still incorporated atomically on the sync channel, never piecemeal through notifications.

This removes repeated full metadata attachments from page replies at the price of potentially waiting for another successful synchronization cut. The algorithm already maintains fair recurring synchronization under A-07/A-09/A-13, including during initialization. Thus finite page/initialization progress retains the same premises. MISS and WAIT_SYNC alone are neither end of history nor a final Deleted result. Live HAVE still undergoes the current-state deletion check, including at final page completion. No state-changing event, target, acknowledgement or reminder is inferred from a notification.


### 11.4 Absorbing tombstones

A canonical deleted entry is `(ABSENT,ABSENT,ack,true)`. Its immutable ID remains the map key. An absent entry joined with a tombstone becomes that tombstone. Any live/deleted pair joins to a tombstone with acknowledgement OR; two live compatible entries use the previous header/min-hint/OR rule. ACK targeting a tombstone may raise ack; an acceptance or hint replay cannot recreate a header or live record. Zero additional operation is generated by this representation change.

All header/hint dereferences require a live entry first. In particular, IS_LIVE precedes incoming/order/participant checks; source content handling checks del before looking for bodies; delayed HAVE handling checks current del before validating the header. Existing live-header compatibility checks remain; consistency of a newly supplied record for an already deleted ID follows A-03/A-04. This is not a malicious-record validation service. Accepted message-ID membership, every acknowledgement/deletion fact and complete causal prefix remain retained, so no future command can target a deleted message as known live history. Body pins can be physically released after local effective deletion as before; frozen old responses/roots may retain bytes temporarily.

The per-ID algebra is the quotient of the old full-header representation by identifying all deleted entries with equal ID/ack. Normalization commutes with join: `compact(join_old(x,y)) = join_final(compact(x),compact(y))`. The same equivalence holds after any compatible future acceptance/acknowledgement/deletion, not merely at cleanup. Explicit proof and focused finite algebra checks are in Stage 4 and the updated D-05.

### 11.5 Restricted adjacent-empty journal composition (AUD-001)

CACHE_PATCH above is the final policy. Combine only the current tail q with the incoming p, only if all six field collections in both entries are empty and q.endVector equals p.baseVector exactly. The new entry is `(q.baseVector,p.endVector,empty Fields)` and shares immutable roots. Do not extend an entry in place, drop a nonempty field, use one-way coverage in place of equality, fill an evicted prefix from counters alone, or suppress any original invocation/dot. A semantic target may be nonempty even when its new field changes are empty: the certified base supplies the already-acknowledged/known facts.

For any receiver covering q.base, q's certificate extends coverage to q.end without field changes. The endpoint equality then enables p and extends to p.end without field changes. This proves the replacement certificate under the original P5 contract, including concurrent receiver effects and duplicate retransmission. Iteration proves finite runs; replacement itself is not a logical update and changes no active status, metadata projection, content or causal relation.

Journal charging uses uncompressed logical values in `["J1",B,E,Fields]`, independently of W1 wire packing; exact encoded sizes are cached in persistent roots. Both the comparison baseline and final policy use this same 6-byte envelope in D-08's new measurements. Check the candidate's fit before removing q; if it does not fit, ordinary admission of p runs with q still present. A combined entry can fit even if standalone p would not, so the combination attempt precedes the oversized-p test. Reclaim only removed journal-owned references; frozen planner lists, snapshots and already encoded responses keep their independent immutable ownership.

Tail replacement is constant reference/deque work, plus any FIFO evictions. Exact vector equality costs O(R) in the worst case; identical roots give O(1), including ordinary consecutive local empty operations because each cached end is the published V used by the next operation's base. A remote interleaving may require a full comparison or block combination. Nonempty or nonadjacent certificates retain their original behavior; bounded journals may still fall back to checkpoints. This is a supported reduction of redundant empty-effect records, not a promise to retain arbitrary operation histories within a constant budget.
