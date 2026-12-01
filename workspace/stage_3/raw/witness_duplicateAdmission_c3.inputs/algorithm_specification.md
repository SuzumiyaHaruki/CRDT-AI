# D-04 — Algorithm Specification

## 1. Selected construction and scope

This specification defines **causal deltas with shared immutable target trees**, selected in [D-03](candidate_designs.md). [pseudocode.md](pseudocode.md) is normative for the transition and transport procedures described here. The Stage 1 abstract semantics remain the oracle; no business requirement, precondition, system assumption, or scope boundary is changed.

The account data is a product of immutable message identity, monotone acknowledgement/deletion facts, and max-vector reminder components. Logical deltas are incorporated in causal order. Persistent ID trees encode fixed opening/clearing targets. Per-source endpoint streams, immutable-object fetching, and fixed receipts provide dissemination. All-member receipt permits asynchronous log retirement and later deleted-payload cleanup. No local operation waits for those receipts.

Fixed membership, retained state, valid immutable records, stable message ordering, trusted replicas, and A-07's endpoint fairness are the only environmental assumptions. Counters are unbounded mathematical integers with finite encodings at every finite prefix. Implementations must not silently wrap them. A local atomic transaction is a required implementation mechanism, not a distributed lock or an added network assumption. Crash recovery remains outside scope.

## 2. Identifiers and immutable encodings

Each replica has an agreed index in `0..N-1`. Each logical update has a dot `(origin, n)`, where n is the next positive local logical-update number, and a context vector `ctx[0..N-1]`. At creation, ctx is a copy of the origin's incorporated vector V; thus `ctx[origin] = n-1`. An update's causal predecessors are exactly all dots `(i,j)` with `1 <= j <= ctx[i]`. This exact-prefix representation is justified by causal incorporation, not assumed of network delivery.

Objects have stable typed keys and canonical byte encodings:

| Key | Immutable contents |
|---|---|
| `EVENT(origin,n)` | Complete update header described below. |
| `MESSAGE(m)` | Complete immutable record for globally unique message ID m. |
| `LEAF(m)` | Target-tree node with key m, empty children, and height 1. |
| `NODE(origin,t)` | Target-tree node `(m,left,right,height)` allocated with a separate never-reused local tree counter t. |
| `CERT(origin,k)` | Stable-deletion certificate with its own consecutive per-origin certificate number k. |

`EMPTY` is the empty tree and needs no object. Object equality is by the typed key and immutable bytes. Message identity relies on A-03; node identity uses disjoint origin/counter names. No probabilistic hash, content-address collision assumption, physical clock, or global ID allocator is needed. Canonical serialization encodes `(typed key, contents)` with explicit tags, lengths, and integer encodings; all fields can be reconstructed without ambiguity. Store or cache that canonical byte blob once per retained object, with random access to fixed chunks. Do not reserialize a whole large object separately for every chunk request. Compression may not change an object's identity or decoded content.

An update header contains `(dot, ctx, kind, conversation, argument)`. Kinds and arguments are:

| Kind | Argument and meaning |
|---|---|
| ADMIT | Message ID and immutable non-content header `(conversation,sender,ordering key)`; complete record is MESSAGE(m). Multiple dots for m are allowed. |
| ACK_OPEN | Root of the origin's pre-state incoming-visible ID tree. |
| ACK_AUTO | Singleton root LEAF(m) for the incoming ID newly visible in an active conversation. |
| DELETE_ONE | Singleton root LEAF(m). |
| DELETE_ALL | Root of the origin's pre-state visible ID tree. |
| SET_REMINDER | No additional argument; the dot identifies the setting. |
| CLEAR_REMINDER | No additional argument; ctx is the cancellation boundary. |
| CLOSE | No account-data argument; neutral account effect, with local active-state change only at the origin. |

Empty opens and clears still create an update with EMPTY target. Repeated external acceptances create distinct dots, even when their message-admission fact is already present. This choice preserves their causal histories explicitly. Remote receipt never invents a second ADMIT dot for synchronization; it incorporates the original one. Locally generated automatic acknowledgement is a distinct update following its triggering update, committed in the same observable transition.

## 3. State and initialization

### 3.1 Semantic and query state

| State | Meaning and initial value |
|---|---|
| `V[N]` | Highest incorporated consecutive sequence for every origin; initially all zero. The abstract incorporated set is all dots within these prefixes. |
| `Messages[m]` | Accepted immutable non-content header plus monotone Boolean fields ack, deleted, globallyDeleted, allAccepted; initially empty. globallyDeleted and allAccepted are storage evidence, not new business effects. allAccepted records proof that every fixed member has accepted this ID. |
| `Payload[m]` | Complete record bytes when retained. Every accepted non-deleted ID has a complete record. Initially empty. |
| `SetMax[c][i]` | Greatest sequence of an incorporated SET_REMINDER for c from i, or zero. |
| `CancelMax[c][i]` | Greatest ctx[i] among incorporated CLEAR_REMINDER updates for c, or zero. |
| `VisibleIDs[c]`, `IncomingIDs[c]` | Persistent AVL roots of exactly visible IDs and visible incoming IDs; initially EMPTY. |
| `HistoryIndex[c]` | Local ordered index of visible IDs using the supplied stable message order; initially empty. This index is not transmitted as a target. |
| `Unread[c]` | Exact count of visible incoming IDs whose ack field is false; initially zero. |
| `LiveSettingOrigins[c]` | Number of origins i with SetMax[c][i] > CancelMax[c][i]; initially zero. Derived local cache, not independently replicated. |
| `active` | Device-local active conversation or none; initially none. |

Messages membership is logical acceptance. Its immutable header must agree with every complete record for that ID. Acknowledgement and deletion facts are never erased from Messages. Under causal incorporation every target ID has already been admitted locally: the originating operation observed an admission, its ctx includes that admission, and receiver readiness incorporates that prefix first. Thus no unknown-message tombstone placeholder is needed in this implementation, although the Stage 1 oracle allows one.

### 3.2 Retained algorithm and transport state

| State | Purpose |
|---|---|
| `Outbox[n]` | This replica's own EVENT headers not yet known incorporated at every replica; indexed by local sequence. No remote event log is retained after incorporation. |
| `AppliedBy[p]` | Highest own-origin sequence known incorporated by peer p, from fixed APPLIED receipts; initially zero. Self is represented by V[self]. |
| `Retired` | Greatest own-origin prefix retired from Outbox; initially zero. |
| `Objects`, `ClosedTree`, `MinKey`, `MaxKey` | Locally retained immutable target nodes, complete-descendant availability status, and cached subtree extrema for validation; separate from message records and headers. |
| `Covered[ACK/DELETE/GC,node]` | Memo that every ID in that immutable subtree already has the corresponding monotone fact locally. EMPTY is always covered. |
| `KeepRoot[origin,c,targetKind]` | Latest processed root separately for ACK_OPEN, ACK_AUTO, DELETE_ALL, and DELETE_ONE from that origin and conversation; initially EMPTY. Separating singleton and bulk kinds preserves useful sharing across repeated opens. |
| `Pending[origin,n]` | Announced or fetched remote headers not yet incorporated, with needed immutable objects. Old replay announcements do not enter this table. |
| `CertOut[k]`, `certSeq`, `CertAppliedBy[p]`, `CertV[origin]` | Separate consecutive stream for stable-deletion certificates and their processed-prefix receipts; all counters initially zero. |
| Transfer work | Missing-object fragment requests, received fragments, complete staged objects, and fair work queues. Requests carry the event or certificate that pins their source objects. |
| `treeSeq` | Separate local node allocation counter; initially zero, never reset by garbage collection. |

Every accepted local update is durably stored with its effects and source Outbox entry in the local atomic transition. Outbox references pin the exact target DAG and any record still needed for transmission. A remote receiver may discard its completed event header after advancing V and emitting its receipt: the origin retains responsibility until every replica has incorporated it. This uses fixed membership and retained state, not an external archive or a single server authority.

## 4. Observable projection

For conversation c:

```text
Visible(c) = {m in Messages : Messages[m].conversation = c
                              and not Messages[m].deleted}
Unread(c) = card({m in Visible(c) : incoming(m) and not Messages[m].ack})
Reminder(c) = exists i : SetMax[c][i] > CancelMax[c][i]
QueryConversation(c) = (complete Payload records for Visible(c),
                         sorted by supplied message order,
                         Unread(c), Reminder(c))
QueryConversationList() = {(c, Unread(c), Reminder(c)) : c in conversations}
```

The cached roots, ordered index, unread count, and LiveSettingOrigins must equal these equations after every transaction. Reminder queries use LiveSettingOrigins[c] > 0 in O(1) array access. For each modified reminder-vector component, subtract its old survival indicator and add its new indicator in the same transaction. A set changes one origin component; a clear changes all N cancellation components. The authoritative vectors remain retained; the cache is not a CRDT merge field. Queries read one local consistent snapshot and change no logical or active state. Materialization may take finite local time and output space. Every specified conversation appears in the list, including empty ones.

## 5. Local transitions and target application

Local user operations and complete externally supplied records enter a fair serialized local transaction queue. Targets and guards are evaluated at execution against the immediate pre-state. Network fetching takes place outside transactions. Each commit includes all state changes, index updates, source log entries, and triggered automatic acknowledgement; no intermediate candidate is queryable.

| Action | Guard and pre-state target | Atomic effect |
|---|---|---|
| ReceiveMessage(m) | Valid complete incoming record | Durably accept/merge immutable identity; store complete record unless local deletion and allAccepted or globallyDeleted evidence permit omission; emit ADMIT. If newly visible incoming in active conversation, emit ACK_AUTO after it within the transaction. |
| SendMessage(m) or optional outgoing external delivery | Valid complete outgoing record already supplied by external system | Same ADMIT rule; no incoming unread contribution or automatic acknowledgement. |
| OpenConversation(c) | c specified; `Troot = IncomingIDs[c]` before changing active | Set active to c and emit ACK_OPEN(Troot). Apply all target acknowledgements; unread becomes zero. No history or reminder changes. |
| CloseConversation(c) | active = c | Set active to none and emit CLOSE. This update's account effect is neutral; receiving it does not change another device's active state. |
| DeleteMessage(c,m) | m visible in c | Emit DELETE_ONE(LEAF(m)); apply deletion to exactly m. |
| ClearHistory(c) | c specified; `Troot = VisibleIDs[c]` | Emit DELETE_ALL(Troot); delete exactly that fixed target atomically using the local full-clear specialization below. Empty target is valid. active is unchanged. |
| SetReminder(c) | Reminder(c) false | Emit SET_REMINDER; raise SetMax[c][self] to its dot sequence. |
| ClearReminder(c) | Reminder(c) true | Emit CLEAR_REMINDER; take componentwise max of CancelMax[c] with its ctx. |

For an ADMIT, if Messages already contains the ID, retain existing flags and do not insert another visible instance. If it was deleted, it stays invisible. Otherwise a first admission creates one visible instance and its complete record. A first incoming visible instance increments unread unless already acknowledged; in this causal design acknowledgement before the first local admission is not incorporated, so its initial flag is false. If active, ACK_AUTO sets the flag and removes that unread contribution before publication.

For each previously unacknowledged target of an ACK, set ack=true and decrement unread only if the ID is currently visible and incoming. For each previously undeleted target of DELETE, set deleted=true, remove the ID from the visible/incoming/order indexes, and decrement unread only if it was unacknowledged incoming. Neither action changes the other flag or a reminder. Payload removal follows the storage-evidence rules in Section 9, also checked when a local deletion becomes effective.

For the originating ClearHistory only, Outbox first pins its captured entire VisibleIDs root. Traverse that same target with the common deletion-flag, safe payload-release and Covered-memo code, omitting per-ID index/unread maintenance. In the same transaction set VisibleIDs and IncomingIDs to EMPTY, replace HistoryIndex with an empty ordered index, and set Unread to zero. Preserve active, acknowledgement and reminder facts, original target/dot/context, and every identity counter. The temporary mismatch between facts and derived indexes is not observable. This reduces allocation without deferring any deletion effect. A transient local-only parameter asserts origin=self, kind=DELETE_ALL and root identity equal to the immediate pre-state VisibleIDs root. It is never serialized or enabled by a remote update. DeleteMessage and remote subsets still use the ordinary per-ID path.

HistoryIndex root replacement releases only the current owner. A pinned prior query snapshot and its complete output records remain available; unpinned history nodes can be freed in linear work. Source Outbox, KeepRoot and later CertOut still retain the original target graph. No intermediate erasure nodes are needed or allocated by a local full clear. Target-store garbage collection remains the separate tracing rule in Section 9.3.

Target application recursively visits an immutable AVL subtree. If Covered[class,node] is true, its entire subtree can be skipped. Otherwise apply the class to its children and its own ID, then mark the node covered. All these steps occur in the same transaction. Leaf effects are idempotent and permanent, so a covered subtree remains covered through every future continuation. A memo alone is never used to infer an unreceived target; the complete immutable subtree is available when first processed. Root closure and memo lookups avoid rescanning already retained complete trees.

## 6. Remote incorporation and causal correctness

An EVENT from origin o with sequence n is eligible only when:

1. `n = V[o] + 1` and `ctx[i] <= V[i]` for every i;
2. its complete header has been fetched and its target subtree, if any, is fully available;
3. for ADMIT(m), a complete local record is available unless Messages[m].deleted is already true.

The source stores complete records until the Section 9 rule makes omission safe. A source may omit a locally deleted record after every member has accepted that ID, even before deletion is globally applied; a destination then already has its complete record or permanent deletion. Receiver readiness never exposes a visible record without bytes. If a duplicate admission targets an already deleted ID, missing payload is allowed and unnecessary to fetch. No out-of-order remote operation guard is re-evaluated; only the origin's trusted fixed header and target are applied.

In one transaction, apply the effect, advance V[o] to n, and, if this creates a visible incoming ID in active, generate a fresh local ACK_AUTO using the updated V. That acknowledgement's context therefore includes the triggering update, all its causal ancestors, and all earlier local effects. Commit both together. Then send the fixed `APPLIED(receiver,o,n)` receipt. Replay with `n <= V[o]` only resends that receipt; it does not apply a target, allocate a dot, change active, or generate an acknowledgement.

Causal closure holds initially and inductively. A local update records exactly the existing incorporated prefixes. A remote update is applied only after all its ctx prefixes and the preceding own-origin prefix. Consequently each V describes a causally closed set. Cross-conversation predecessors are included; the Stage 1 transitive reminder-clear case H-20 is handled by waiting for the setting ancestor before the dependent event can incorporate. Packet arrival is not incorporation.

The single-event remote commit granularity is a design choice permitted by FR-09. A network packet never causes an implicit execution of OpenConversation or ClearHistory at the receiver. Source events may wait behind a causally earlier event in another conversation, but local actions and queries continue without that event. No fixed remote latency is claimed.

## 7. CRDT laws and refinement argument

### 7.1 Semantic join

Ignoring derived indexes, transport state, active, and payload garbage collection, define semantic state as an accepted-message map with immutable headers, grow-only ack/deleted facts, and SetMax/CancelMax arrays. Compatible maps join by union; flags join by OR; vectors join by componentwise max. The initial state is bottom. Each join is associative, commutative, and idempotent, and each update contributes an inflationary fact. This is a product join-semilattice. Payload storage is a separately justified representation of the immutable accepted record, not a non-monotone message deletion operation on the join-semilattice.

The implementation transmits deltas with causal contexts and exact-target manifests, rather than invoking an unspecified library merge. Concurrent ADMITs for one ID give the same message fact; any applied deletion permanently dominates its visibility. Acknowledgements and deletions commute as independent monotone flags. Reminder clears contribute fixed ctx maxima for their conversation; settings contribute fixed origin sequence maxima. These fixed contributions commute. Duplicate packets are additionally suppressed by V to avoid generating spurious local effects.

### 7.2 Reminder representation lemma

For a fixed origin i, its update sequence is totally ordered. A clear q cancels precisely the settings for c from i whose sequence is at most q.ctx[i]. The union of these cancellation prefixes is the prefix ending at CancelMax[c][i]. Among all incorporated settings from i, one survives iff the greatest setting sequence SetMax[c][i] exceeds that boundary. Taking existence across i gives exactly SR-05. Missing or old settings cannot be revived by max joins or replay. A new local set has a fresh sequence above any clear that could causally precede it.

### 7.3 Refinement and atomicity

Map V to the Stage 1 ghost incorporated update prefixes. Map Messages membership and its flags to Accepted/Acked/Deleted, and the reminder arrays to the setting-survival predicate just proved. Each target root enumerates exactly the origin snapshot fixed in the local transaction; persistent nodes cannot later enlarge that set. Each complete remote delta adds its original contribution. Covered memos skip only contributions already included, so they do not change this mapping. Source retirement changes neither V nor semantic facts.

By induction on committed transactions, the query indexes match the semantic projection, every visible message has a complete local record, and active implies unread zero. Concurrent source histories may generate distinct automatic acknowledgements; comparison for CR-01 includes those dots. Equal logical-update sets and causal relations yield equal map flags and reminder maxima, hence equal query results. The design does not require replicas' object stores, node identities, memos, or active states to match.

## 8. Synchronization and progress protocol

### 8.1 Endpoint streams

Each source sends its own updates to every other fixed replica through the asynchronous endpoint communication permitted by A-06–A-07; routes may use relays. A relay has no authority over management operations. There is no need for an always-online device, FIFO channel, reliable packet, or external message service. The protocol provides retries at the application endpoints.

For every source/peer pair, the source repeatedly offers the oldest own-origin update not yet covered by that peer's AppliedBy prefix. Window size is one. An offer is the fixed packet `OFFER(UPDATE,source,n)`. The peer fetches immutable EVENT/source-target/record objects as needed and returns fixed APPLIED only after incorporation. A source takes max with received AppliedBy values. It does not stop offering an unacknowledged prefix because a later update exists. The certificate stream uses the same rule with its separate sequence and CERT_DONE receipt.

Offer scheduling round-robins the finite set of peers and both streams. Object fetching round-robins outstanding immutable objects/fragments using a FIFO circular work queue: a serviced still-incomplete item is requeued at the tail and new items append at the tail. Each fixed queued item has only finitely many items ahead at any finite point, so continuing arrivals cannot starve it. Network receive work, local transactions, offer work, and request work are also fairly scheduled; no worker holds a local transaction while waiting for a packet.

### 8.2 Immutable-object transfer

Objects are split into fixed L-byte body chunks, with one chunk for an empty byte encoding. The requester repeats `GET(ticket,key,chunkIndex)`. A ticket is the source update or certificate whose retained root/header pins the object. Starting with chunk zero learns the total chunk count. The source answers with a fixed `DATA(ticket,key,index,total,bytes)` packet for that immutable chunk. The requester retains received chunks, requests every missing index fairly, and publishes the object only after complete assembly and decoding.

Tree nodes name child object keys. Once a node is decoded, missing child nodes are requested under the same ticket. ClosedTree becomes true only after both child closures are true; EMPTY is always closed. Nodes and records already held are reused across tickets and updates and acquire a pending-ticket pin before the cached-object fast path returns. Fetching does not apply an account effect or advance V. Event headers contain references, not a partial user-visible bulk deletion.

Source tickets remain serviceable until their receiver has incorporated the update or processed the certificate. After all recipients have done so, stale requests can be ignored. A locally deleted record may become unavailable before a concurrent duplicate-admission ticket retires only under Section 9: every recipient already accepted that ID and therefore has either its complete record or permanent deletion. Pending payload requests recheck available complete copies and local deletion and are cancelled when unnecessary. A missing still-required record, header or target is an implementation error, never an instruction to fetch from the external system.

### 8.3 Eventual-incorporation argument

Fix a source update u and destination p. Only finitely many own-origin updates precede u. If the current head offer remains unacknowledged, its fixed OFFER is sent infinitely often by fair scheduling and delivered under A-07. If an object fragment remains needed, its fixed GET is sent infinitely often; infinitely many delivered GETs cause the fixed DATA response to be sent infinitely often, so that chunk is eventually delivered. Each object and target DAG has finite size. Complete assembly and tree-closure tasks are fairly scheduled. Source retention prevents the needed objects from disappearing.

Causal dependencies form a finite acyclic past for each accepted update. Induct over that past and over source sequence: predecessor heads eventually incorporate, enabling the fixed update; then its finite local transaction runs. The fixed APPLIED receipt is sent on every subsequently delivered duplicate offer. If receipts keep getting lost, offers and hence that same receipt repeat infinitely, so A-07 eventually delivers a receipt. The stream advances. New local updates append behind old work and cannot invalidate this argument.

Apply this argument to every source and destination. Every accepted logical update, including generated acknowledgements, neutral closes, and superseded message/reminder effects, eventually incorporates while updates continue. If updates cease, the finite remaining prefixes incorporate everywhere and the semantic projection converges. Complete never-deleted records are supplied by their admission source and remain locally available at every accepting replica. Local computation never depends on this progress argument for operation completion.

## 9. Retirement, payload cleanup, and target-node collection

### 9.1 Operation-header retirement

At source r, `stable = min(V[r], AppliedBy[p] for every p != r)`. Every dot `(r,n)` with n <= stable has been incorporated by every fixed replica. The source may retire these Outbox entries in increasing order. V and all semantic facts remain; replay is recognized by prefix. This is an asynchronous reclamation condition, not a global barrier: no operation or replica pauses waiting for all-member receipt.

Before removing a DELETE_ONE or DELETE_ALL header with a nonempty target, create a certificate with the next local certificate number k, containing its original delete dot, conversation, and exact target root. Pin the root in CertOut[k] before unpinning the update. The certificate states that every replica has incorporated this particular deletion. All replicas are trusted, so a statement emitted only by this rule requires no cryptographic protocol. No certificate is created for an unconfirmed deletion. An empty deletion target has no payload to reclaim: retire its confirmed business header without emitting a certificate or advancing certSeq. Its original logical update still propagates normally. Certificate numbers enumerate emitted certificates and need not equal delete-dot sequence numbers.

When retiring an own-origin ADMIT, set Messages[m].allAccepted=true after all-member APPLIED evidence, before forgetting its header. This evidence remains local and monotone. If m is already locally deleted, release its payload and encoded bytes; otherwise retain its visible record. When m later becomes deleted, the same test permits immediate release. An admission receipt at only some peers is insufficient.

The safety lemma is per destination: known prior acceptance plus permanent state retention means either m is still visible with a complete record, or it is deleted and needs no payload. Thus allAccepted plus local deletion suffices to stop serving this source's copy. A never-globally-admitted deleted record remains retained, preventing the initial-delivery counterexample. Source headers and exact targets still obey the all-member retirement rule; this optimization removes no logical update.

### 9.2 Deleted-payload certificates

Process the certificate locally and disseminate it through the separate reliable certificate stream. The receiver verifies its origin, consecutive certificate sequence, and `V[delete.origin] >= delete.sequence`, then fetches its complete target root. Every target must already be deleted at the receiver. For every target, set globallyDeleted=true and allAccepted=true, and remove its complete payload if present. Keep immutable header, acceptance membership, ack, and deleted facts. No history, unread count, reminder, V, or active state changes.

The receiver then advances CertV[origin] and returns fixed CERT_DONE. Repeated offers below CertV only repeat the receipt. Once every peer processed a certificate, its source removes CertOut's entry and releases its root pin. Certificate processing is idempotent and may use Covered[GC,node]. No latest GC root is retained solely for caching: pending/transaction pins protect the receiver until completion, and CertOut protects the source until all fixed peers confirm. On completion only these live obligations and any overlapping business/index roots retain the nodes. A later distinct certificate may need to refetch and revisit collected nodes; this is an explicit memory/traffic trade-off. Replay of the same certificate is still recognized by CertV without fetching its target.

Safety follows because all fixed replicas had applied a permanent deletion before the certificate was created. No replica can later need that payload to expose the ID. A concurrent or future duplicate ADMIT can incorporate without it, since each replica already has the deletion. A freshly externally supplied duplicate after globallyDeleted may be durably accepted as deleted without retaining its complete bytes. A still-pending old GET is harmless; its recipient can already cancel that need from local deletion. Never-deleted records are never removed. Payload copies and delayed chunks already in the network are irrelevant to logical deletion and may be discarded on receipt.

Certificates are storage-control information, not new business updates or new deletions. They require eventual processing for this design's cleanup progress, but they do not enter V or fabricate causal precedence among business events. Their own counter and prefix state prevents unbounded per-certificate replay sets.

### 9.3 Target-node collection

Run finite local mark-and-sweep when desired, including after retirement, with roots:

- Current VisibleIDs and IncomingIDs roots for every conversation.
- All target roots in live Outbox and CertOut entries.
- Target roots and already received child graphs pinned by pending event/certificate transfers and an in-progress transaction.
- KeepRoot's latest target for each `(origin, conversation, ACK_OPEN/ACK_AUTO/DELETE_ALL/DELETE_ONE)`.

Traverse only locally stored nodes; unresolved referenced nodes remain pending requests. Remove unmarked node objects, ClosedTree/extrema entries, and Covered memos for those nodes. Drop completed fragment staging once its decoded object or processed prefix makes it redundant; cancel obsolete tasks after incorporation/receipt progress. Canonical-byte caches are owned by the corresponding object and are not independent retention roots: retiring a header, collecting a node, or safely removing a payload also releases its cached encoding, except for transient in-flight or query pins. Do not reset any sequence counter. Sources retain every object reachable from a live ticket; receiver-side collection is allowed to require refetching an unretained old target under a later live ticket.

This rule removes only representation objects. Message acceptance/ack/deletion flags, reminder vectors, V, receipt prefixes, and storage-safety flags persist. Deleted IDs cannot be forgotten merely because a certificate exists: external redelivery remains possible. No TTL, bounded-disconnection assumption, or claim of bounded lifetime metadata is made.

## 10. Computational, storage, and communication costs

Use D-03's parameters. Let lambda be the maximum balanced-map lookup cost over the current message, object, memo, pending-work, and protocol tables. For example, O(log(Z + M + W + W_gc + F + NK + 2)) comparisons bounds it when W_gc counts pending certificates and F counts fragment/request bookkeeping entries. Tree updates visit O(log(V_c + 2)) AVL levels; each level performs O(lambda) exact map lookup/registration work, giving O(lambda * log(V_c + 2)) comparisons. Byte copying/serialization and output costs are added explicitly.

| Operation | Worst-case local work, excluding packet waiting |
|---|---|
| New complete external admission | O(record bytes + N + lambda * log(V_c + 2)); incoming active adds a singleton ACK_AUTO header and comparable metadata work. |
| Duplicate external admission | O(record validation/read bytes + N + lambda); no new visible/index entry. Existing immutable payload bytes can be reused. |
| Open | Root capture O(1); O(N + (1 + t_new)lambda) target processing. A first target can have t_new = O(a); an unchanged covered root has t_new = 0. |
| Close or SetReminder/ClearReminder | O(N + lambda), including context creation and reminder max/existence tests. |
| Individual delete | O(N + lambda * log(V_c + 2)). |
| ClearHistory | Root capture O(1); O(N + (1+d)lambda) for the originating full-clear traversal and bulk index reset, plus any released history/output storage. No new target nodes. Remote clearing remains O(N + (1+d)lambda * log(V_c + 2)) worst case for per-ID erasure; d is the fixed target size and V_c the receiving pre-state history size. |
| Remote application | O(N) readiness/context work plus the corresponding effect cost (remote DELETE_ALL uses individual erasure, not local reset); add singleton auto-acknowledgement when needed. Missing objects are staged, not waited for inside the transaction. |
| Object service and staging | A chunk request/response costs O(lambda + chunk bytes + packet-header bytes) local work; first-fragment setup for an object with q chunks adds at most O(q lambda) request/slot initialization, and complete assembly/decoding costs O(object bytes + q). Closing newly fetched target nodes costs O((1 + z_new)lambda) key/map work. Repeated packet work is charged each time. |
| QueryConversation | O(lambda + V_c * log(M+2) + full output bytes) with ordered traversal, per-ID Messages/Payload lookups and the exact reminder cache; O((1+V_c)lambda + output bytes) is a coarser bound. |
| QueryConversationList | O(K) array accesses and output summaries using LiveSettingOrigins. The count needs O(log(N+1)) bits per conversation. |
| Stable-deletion certificate | O(1 + target nodes newly visited times lambda) plus payload removal bookkeeping; no physical-erasure claim. |
| Receipt and log retirement | Receipt bookkeeping costs O(lambda) plus packet-field processing. Retiring k confirmed headers/certificates costs O(N + k lambda), plus GC-target application work for any newly created deletion certificates. |
| Node tracing | O((retained root count + stored node count)lambda) comparison work for marking/tracing and sweeping map entries (two child edges per node), plus any separately charged byte-storage destruction. Finite local background work; reset does not make eventual collection free. |

Persistent indexes allocate O(log(V_c + 2)) nodes per visible insertion or ordinary individual/remote removal. A local full clear allocates zero target nodes and releases its current index roots once; original target ownership remains. Each message is inserted visibly at most once and removed at most once at a replica. Whole-update staging needs the complete referenced DAG and any full record before commit. An implementation can use a local write set or persistent roots; copying the entire account state per operation is not required by the atomicity pseudocode.

At replica r, storage separates: complete visible bytes B_vis; deleted bytes B_dead lacking allAccepted or stable-deletion evidence; immutable accepted-message headers/flags O(M ell); reminder arrays O(KNw) plus O(K log(N+1)) cache bits; incorporated/receipt/certificate prefixes O(Nw); source headers O(Nw W_r); pinned target DAG Z nodes; pending object fragments and header staging; and local query indexes O(M ell). Certificate queues and their roots are additional pending work, even when business Outbox is drained. Canonical encodings, staging, and pinned query outputs must be counted if they create additional byte copies; two ownership references to one immutable blob do not count twice. Repeated neutral actions and duplicate admissions grow source backlog linearly while any peer remains unconfirmed, then are summarized by prefixes. Repeated reminder toggles do not permanently add one setting record per toggle.

For one destination, useful incremental bytes are the missing record bytes plus O(Nw + ell) for each update header and O(z_new ell) for missing target nodes, plus certificate headers/targets and request/receipt framing. Root object encodings include height, keys, and child IDs; ell must include those variable-length fields. A source fanout uses N-1 logical endpoint streams; it does not flood each received update from every replica. A record is fetched once per destination while retained, independently of the number of ADMIT dots for it. Previously discarded unnecessary objects can be fetched again and must be charged again.

First synchronization among initialized replicas transfers all pending admitted records and updates needed by those replicas, with no external reread. Reconnection transfers the retained source suffix after that peer's last receipt, plus any replay caused by lost receipts; the receiver's V suppresses reapplication. Pending sources elsewhere also resume their own streams, resolving cross-origin dependencies. Already held records/closed target nodes are reused. In a no-loss run, the fragment scheme uses one request and one data response per fetched fragment, plus offers and processing receipts; unsolicited or overlapping retries can add packets even without loss and are charged to R_wire. Actual wire bytes are the sum of every transmitted packet's body and framing h. A-07 supplies eventual delivery, not a bound on R_wire.

Steady state after all receipts, certificates, and tracing contains O(M) semantic records, O(KN) counters, and up to O(NM) retained latest-target nodes, with visible payload only. During prolonged disconnection, W_r and B_dead may grow without a fixed bound, and pinned persistent versions can approach O(NM log(M + 2)) lifetime-created nodes across sources. These are practical trade-offs identified in D-03; later checkpoints or earlier deletion-aware transfer would require additional specified rules and proofs.

## 11. Requirement and verification handoff

| Requirements | Defining rules and Stage 1 obligations |
|---|---|
| FR-01–FR-02, SR-06, CR-03–CR-05 | Sections 2–6 and 9: immutable ID admission, full visible records, permanent deleted flag, all-member-safe payload removal; P-01–P-04, O-02–O-03. |
| FR-03, CR-06–CR-07 | Sections 4–6: exact open root, local active control, singleton automatic effect in the same transaction; P-05–P-07. |
| FR-04–FR-05, SR-02–SR-03 | Sections 2, 5–6: immutable target trees and atomic complete application; P-09, P-14. |
| FR-06–FR-07, SR-04–SR-05 | Sections 4–7: guarded settings and causal max cancellation; P-08, P-10. |
| FR-08, CR-11, CR-13 | Sections 3–5 and 7: query indexes, fixed conversation summaries, local switching and projection isolation; P-10–P-11. |
| FR-09, CR-10 | Sections 5–6 and pseudocode: finite local transactions with no communication waits; P-12–P-14, L-04. |
| SR-01, CR-01–CR-02, CR-08–CR-09, CR-12 | Sections 6–9: causal prefix readiness, CRDT laws, stable retries, receipts and retirement; P-15–P-16, L-01–L-03. |
| DC-01–DC-05 | Sections 1–2 and 7–9: explicit CRDT, no global lock/barrier/consensus, no central management order, no physical-clock correctness, no library-only definition; O-01, O-04–O-06. |
| ER-01–ER-06 | Section 10 and D-03: parameters, local/remote/query costs, useful versus actual traffic, retention/growth/cleanup, equivalent baseline; E-01–E-06. |

This is candidate C3 after audit AUD-001/AUD-002: corrected nested balanced-map/query bounds and an eager local full-clear index reset, in addition to the prior Stage 4 optimizations: exact cached reminder cardinalities, omission of empty deletion certificates, no long-lived completed-GC root cache, and earlier locally deleted-payload release after confirmed all-member admission. Business updates, causal contexts, source windows and atomicity are unchanged. Stage 3 artifacts and the Stage 4 complexity/traceability reports record current proofs, bounded checks, measurements, trade-offs and evidence limits. No unresolved semantic decision is known.
