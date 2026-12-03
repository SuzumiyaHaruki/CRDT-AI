# D-04 — Algorithm Specification

## 1. Construction and scope

The selected algorithm is a state CRDT with exact per-message acknowledgement/deletion flags, causal prefix coverage, per-origin reminder maxima, bounded recent contextual patches, and self-contained metadata checkpoints. [D-03](candidate_designs.md) compares alternatives and defines the equivalent-semantics baseline. [Pseudocode](pseudocode.md) is normative for the selected construction; names in both files refer to the same objects.

The Stage 1 semantics, including live keyset pages, remain unchanged. No quorum, distributed lock, centralized operation sequencer, synchronized clock, bounded absence or reliable one-shot delivery is assumed. Local serialization and durable storage are device-local mechanisms. Safety and progress are established in Stage 3; the final optimization, rechecks and measurements are in Stage 4. Section 14 and pseudocode Section 11 define the final refinements.

## 2. Values, encoding and durable state

All IDs are stable values with exact equality and canonical byte encodings. Their deterministic bytewise order is used for hints, scheduling and initial selection, never as causal order. Message order uses the complete stable comparison supplied by A-04, not causal order or assumed consecutive numeric keys. Integers are unbounded nonnegative integers, with absent vector entries meaning zero. Sets/maps are finite in every finite prefix. The fixed protocol codec in the pseudocode sorts map/set keys and includes type/length tags; equality and completeness checks use actual values/bytes, not an assumed collision-free hash. Its decoder is available before account initialization.

An immutable header `Hdr(m)` contains message ID, conversation, sender, complete external order token and encoded complete-record byte length. Record byte length uses the fixed protocol encoding of `(id,conversation,sender,orderToken,content)` and can be computed even during bootstrap. Bodies/complete records are immutable blobs. All trusted sources agree on a header/record for the same ID under A-03/A-04; a mismatch is outside valid executions and is rejected rather than merged into two messages.

### 2.1 Canonical replicated metadata X

| Field | Meaning and merge |
|---|---|
| `Config` | The fixed K conversation IDs, their participants and codec/order definitions. Equal across snapshots; not a mutable CRDT field. |
| `V[r]` | Covered local-effect prefix for origin r. Every accepted effect `(r,i)`, 1 <= i <= V[r], is incorporated explicitly or by equivalent facts. Merge by maximum. |
| `Msg[m] = (header, hint, ack, del)` | For live entries, header is immutable and hint is the minimum external admitting origin. If either operand is deleted, join yields the absorbing tombstone with OR acknowledgement and no header/hint; otherwise join equal headers, minimum hint and OR acknowledgement. Map membership never shrinks. A guarded patch can omit unchanged fields. |
| `SetMax[c][r]` | Greatest counter of an incorporated SetReminder(c) originating at r, or zero. Merge by maximum. |
| `CancelMax[c][r]` | Greatest setting counter from r covered by an incorporated ClearReminder(c), or zero. Merge by maximum. |

The final representation keeps every admitted ID but replaces an effectively deleted entry by `(header=ABSENT,hint=ABSENT,ack,del=true)`. This absorbing tombstone retains exact duplicate suppression and acknowledgement; live entries retain their full immutable headers and hints. A delayed acceptance of a deleted ID cannot restore a header or live history. `CancelMax <= SetMax` componentwise in valid self-contained states. Sparse zero entries need not be stored.

### 2.2 Local state

Each device retains its replica ID and the following:

- Canonical X; `active` in C or none; lifecycle flags `metadataReady`, `initialized` and a recovery certificate.
- Derived persistent ordered indices `Live[c]` and `Unread[c]`, plus a set of origins with `SetMax > CancelMax` per conversation. Counts are stored in tree nodes/sets. These indices are rebuilt or updated from X and are not separately merged.
- `Pins[m]`, complete records externally admitted on this device, retained until local `Msg[m].del` is true; an optional bounded LRU cache of downloaded copies; and transient complete fetch results awaiting consumption. Pins are outside the cache budget.
- A bounded journal of certified contextual patches. Its logical serialized-byte budget L is configurable; an entry larger than L is not cached unless adjacent-empty composition first produces a fitting certificate. L=0 gives the full-state path. Budget eviction needs no peer receipt. Only the newest stored certificate may be combined with an incoming certificate, both must have empty Fields, and their end/base vectors must be exactly equal. The replacement retains the earlier base and later end; canonical accepted effects are unchanged.
- A bootstrap core before the first source baseline: complete external records are accepted and pinned immediately with active=none, retaining their original counters. The complete fixed conversation mapping is initially unknown; supplied records are valid by A-04. No ordinary management/query operations or checkpoint serving run before the required lifecycle milestones.
- Known service device records; per-peer/channel outgoing request sequences, incoming highest-seen sequences and active/closed status; current transfers, chunks and work queues. Two fixed channels per ordered pair are used: `sync` and `content`. No new permanent channel is allocated for each page request.
- One latest completed synchronization report `(peer,requestID,capturedSourceV)`, replacing its predecessor. There is no append-only synchronization report history. Completed fetch-job bookkeeping is released after result ownership and queue/transfer references end.

The single local actor serializes complete operations, publication of fully received transfers, queries and service-report handling. Each actor job does finite local work and never waits for a remote response while holding the actor. Incoming fragments are transport staging, not logical incorporation. Persistent roots allow a captured snapshot to stay immutable while ordinary later operations continue.

Configuration validation requires nonnegative integer recent counts, initial-byte/cache-byte/journal budgets, and positive finite page slots, chunk-byte limits and planner-work budgets. Defaults are outside scope. Counters and sequence numbers never wrap. A protocol/record codec identifier in Config must name the fixed supported codec; the external message-order comparator is supplied consistently with A-04.

## 3. Abstract meaning and CRDT laws

`Live(c) = {m : m in Msg, not del(m), header(m).conversation=c}`, evaluating the live test before reading the header. `Unread(c)` contains exactly its incoming IDs with `ack=false`. The reminder is active iff some r has `SetMax[c][r] > CancelMax[c][r]`. Queries order live IDs using their immutable message order. Body location affects neither membership nor unread count.

Canonical metadata forms a map/product join-semilattice. At one message ID, absent is bottom; compatible live entries join immutable headers, reverse-order minimum hints and OR acknowledgement; deletion dominates every compatible live entry and joins acknowledgement by OR. A deleted entry has no header/hint. Counter components still join by maximum. The join is associative, commutative and idempotent. Local deletion is inflationary in this absorbing-state order despite removing now-unobservable header fields. `V` is not permission to drop data: a state advertising a prefix must contain all its effects or sufficient equivalents.

The key invariant is **complete causal prefix coverage**: X represents a causally closed set of complete accepted effects, exactly the origin prefixes described by V. An origin creates `(self,V[self]+1)` with context equal to its pre-effect V. It increments its own counter transactionally, without gaps or reuse. A later automatic acknowledgement in the same publication has the preceding addition in its context. Full checkpoint joins preserve causal closure. A contextual patch can advance coverage only after its prerequisite prefixes are already covered.

The refinement to D-02 has a history witness of original IDs, targets and causal contexts. `Msg.ack` and `Msg.del` are unions of their valid original targets. Compaction does not rewrite those targets or move an old operation after a later snapshot. Individual old target lists/contexts need not remain queryable as an audit log: no such API is required. Their effects and the causal coverage needed for every future valid operation remain represented. In particular an offline clear becomes deletion flags for its original IDs, never a command to clear the receiver's current history.

### 3.1 Why two reminder maxima suffice

All setting events from one origin are totally ordered by that origin's counter. If a clear covers a later setting from that origin, all earlier settings from that origin causally precede it as well. Therefore a prefix of that origin's settings is cancelled; the greatest incorporated setting is uncancelled exactly when its counter exceeds the greatest cancelled setting. Keeping older setting tokens cannot change the flag or a future clear's effect.

At a clear's origin, causal closure ensures all causal predecessor settings are represented in `SetMax`; setting `CancelMax := max(CancelMax,SetMax)` cancels exactly the causally preceding settings. Concurrent settings from another origin, or later settings from the same origin, exceed the corresponding covered maximum or occupy another component and survive. No physical time or total order across origins participates. This is an observed-remove/add-surviving reminder specialization, justified by the per-origin causal chain, rather than a last-writer-wins register.

### 3.2 Established techniques and application-specific composition

Product join-semilattices, grow-only fact sets, max registers, version-vector causal prefixes, guarded delta transfer and persistent balanced maps are established techniques. The construction here makes explicit application choices: immutable global message IDs with acknowledgement/deletion flags; exact observed targets with unread-only opening changes; same-publication active acknowledgements; the proven two-maxima reminder specialization; origin body pinning; fixed finite response cuts; and the particular initialization/recovery and absent-peer cleanup rules. Correctness depends on this composition and its invariants, not merely on calling a generic CRDT library.

## 4. Local operations and publication

Every successful local state-changing event has a fixed original semantic target from its pre-state, a fresh logical identity (two identities when acceptance requires a separate automatic acknowledgement), and a durable atomic publication. A canonical transition is built privately, its new nodes/blobs are persisted, then the actor installs the new canonical/local roots together. Queries cannot observe the building phase. The journal is optional for correctness and may immediately discard the patch after canonical durability.

| Operation | Concrete rule |
|---|---|
| ReceiveMessage(m), successful SendMessage(m), or additional outgoing delivery | Validate the supplied complete immutable record, durably retain it as a local pin, and create one acceptance effect. Insert/merge its header, lower its hint with self, and retain any prior flags. If locally deleted, the body may be reclaimed after this durable transition. If a new live incoming ID is added to active c without accompanying/prior acknowledgement, create a new automatic acknowledgement effect before publication. Every independently processed external delivery gets an acceptance counter, even if fields do not change. Network retransmission of an existing effect never creates an acceptance counter. |
| OpenConversation(c) | Semantic target T is all live incoming IDs in c, including already acknowledged IDs. Read the pre-state unread index and set `ack=true` for each of its a IDs; all other members of T already have this fact. Create one opening effect and set active=c in the same publication. The patch can carry only the new a flags because its base certifies prior coverage. No history scan is required when a=0. |
| CloseConversation(c) | Require active=c; create a causal no-op effect and set active=none atomically. No replicated data field other than V changes. |
| DeleteMessage(c,m) | Require active=c, m live in c and a complete record locally available from pin/cache/result. Create a deletion effect targeting exactly m, set its del flag, and preserve ack/reminder. |
| ClearHistory(c) | Capture the exact pre-state Live[c] set T. Create one effect setting del on every member of T, including incoming/outgoing and missing-body IDs. Empty T is valid. Enumerate T locally; publish the complete bulk effect once. |
| SetReminder(c) | Require inactive reminder. Create a new effect at counter i and set `SetMax[c][self]=i`. |
| ClearReminder(c) | Require active reminder. Create a new effect and replace `CancelMax[c]` by its componentwise maximum with the pre-state `SetMax[c]`. |

Disconnecting/reconnecting changes none of these logical fields or active status. Remote operations never recheck these origin preconditions. Empty/redundant valid openings/clears still get distinct identities and advance V. A duplicate external admission may add no flag/header but still advances its origin's acceptance prefix; it never increments unread twice.

### 4.1 Automatic acknowledgement on remote incorporation

First build the complete proposed metadata join. Let New be live incoming IDs in the currently active conversation that were not live incoming before this publication. Remove IDs whose ack flag is already true in the proposed join. If any remain, create one local grouped automatic acknowledgement effect for precisely those IDs, with the proposed merged V as context, set their flags and advance self's V. Publish the remote effects and this local effect together. If none remain, create no automatic effect.

This applies to delta batches, full checkpoints and logical updates accompanying content results. A message suppressed by del never enters live history. A known-body download alone does not create an addition. The grouped effect is allowed by Section 2.4 and fixes its own exact target; it never expands the target of a remote opening. All additions represented by a single checkpoint are incorporated simultaneously, so the closure uses its newly live final history, with accompanying acknowledgements already applied.

## 5. Contextual patches and checkpoint incorporation

A journal entry is `Patch(B,E,P)`, with immutable base vector B, covered end vector E >= B, and changed fields P. It certifies: for any compatible causal-closed receiver X with `X.V >= B`, joining P and advancing its coverage to `max(X.V,E)` incorporates complete original effects for the additional prefixes and preserves their original meanings. Changes whose facts already hold at B may be omitted. A patch is not a self-contained state and cannot be merged outside this guard.

Local construction records the pre-effect vector B, post-effect vector E and actual changed map fields. A local acceptance plus its automatic acknowledgement is cached as one complete patch. The two identities and causal order are fixed even though both publish together. A remote patch can be cached unchanged after guarded incorporation; any newly generated local acknowledgement is a separate certified patch with the merged state as base. A checkpoint is a self-contained X and requires no missing-dependency fetch.

The final journal policy additionally replaces adjacent empty certificates `(B,E,empty)` and `(E,F,empty)` by a fresh immutable `(B,F,empty)` at the current journal tail. Exact endpoint equality and both empty field collections are required; no missing prefix or nonempty effect is inferred away. Every original effect remains represented by canonical state/V. Existing planner captures retain their old list and immutable entries. Charge each journal entry by the exact logical typed encoding `["J1",B,E,Fields]`, whose fixed framing is 6 bytes, and apply the same budget to both normal and combined entries. Pseudocode CACHE_PATCH/Section 11.5 specify fit failure, FIFO eviction and ownership; D-05 P13 establishes the composition. This resolves audit finding AUD-001 without changing local operation semantics.

To serve a synchronization request with requester vector B_req:

1. Freeze the current source X_s and current journal list. If B_req already covers X_s.V, an empty patch suffices.
2. Simulate coverage F=B_req. Repeatedly select an unused journal entry whose base is covered by F and whose end adds a prefix; join its changed fields into P and raise F by its end. All selected entries come from the captured source history.
3. If F covers X_s.V, return one aggregate patch `(B_req,F,P)`. Every complete entry in the chain has its full effect represented by P plus already-covered facts. Otherwise send the full captured checkpoint X_s. Both reply forms separately identify `capturedSourceV=X_s.V`; the aggregate end F can include requester prefixes unknown to the source and must not be mislabeled as the source's cut.
4. Planning uses a configurable positive finite comparison-work budget. Exhaustion chooses the full checkpoint; it never changes semantics or postpones the fixed transfer target. Without this cap, a simple repeated scan takes O(J^2 R) counter comparisons in the worst case.

The receiver stages the entire chosen reply. A patch is applicable if current V still covers its fixed B_req, which holds for a retained initialized receiver because V grows. If the guard fails, do not partially apply it: close that request and issue a new request explicitly requiring a full checkpoint. A checkpoint is joined with current X, never assigned over it. Later local operations since the original request therefore survive.

No dependency can force an infinite replay-log wait. A metadata-ready source always has its current complete state, and missing journal coverage falls back immediately. Fragments carry no incorporation meaning; the whole reply is decoded and applied in one actor transition. A reply may cover many complete updates, as FR-09 permits. Source snapshots omit bodies, local active status, caches and transfer state.

## 6. Fixed finite transfers and fair scheduling

### 6.1 Service use and work scheduler

A continuously enabled discovery task repeatedly queries A-13 and processes returned device records. Registered IDs are retained; online reports affect scheduling only. The algorithm does not require one atomic list of all current devices. Every eventually reported online initialized/metadata-ready peer receives recurring synchronization requests. Content probes also try each reported-online peer fairly, using a message hint first where available. Incorrect reports can cancel or delay transfers but cannot remove canonical effects or live origin pins.

The local scheduler uses rounds over the finite set of runnable tasks captured at the start of a round, giving each a finite quantum; new tasks join the next round. Within a per-peer channel, logical work is FIFO. A waiting network response is a task state, never an actor-blocking call. Thus a fixed enabled old task is not overtaken forever by new messages, page requests or device arrivals. The service, inbound processing, outbound retry, encoding/decoding, state application, body requests and cleanup all have tasks in these rounds. Ordinary actor operations are likewise scheduled fairly and contain only finite local work.

### 6.2 Request identities and source responses

For each peer and each of the two fixed channels, the requester uses a durable increasing sequence q. A request ID is `(requester,peer,channel,q)` and is never reused. At most one outgoing request per peer/channel is active. Its request payload, including base vector and content IDs if applicable, remains byte-for-byte fixed until resolved or closed.

The responder remembers the greatest q received for that requester/channel and whether its response is active or closed. On a new larger q it closes/releases an older response, captures a finite response to the new request and stores its immutable response object. Equal active requests reuse that exact response. Older requests or equal closed requests get the fixed `CLOSED(requestID)` reply; they cannot recreate an old snapshot. If the peer is reported offline, close/reject instead of allocating a response. A source without a coherent metadata baseline replies `NOT_READY(requestID)`; the client closes that finite attempt and later retries with a fresh sequence.

A response is encoded as a finite manifest and numbered chunks of configurable positive maximum chunk bytes. Canonical encoding plus a frozen response makes each chunk a fixed packet. The sender repeatedly cycles the manifest and every chunk until a matching DONE/CANCEL, a newer request, or an offline report closes the response. No global time or timeout asserts delivery. Local retry delays may pace traffic but never decide causal order or safety.

The receiver records chunks by (requestID,index), ignores exact duplicates and waits for the complete manifest-declared set/lengths. It applies a complete response at most once. After success it returns the fixed `DONE(requestID)`; duplicate packets for its most recently completed request elicit DONE again. A packet for any other inactive request elicits `CANCEL(requestID)`. A source closes the matching response on either DONE or CANCEL; only DONE denotes incorporation/consumption, and neither is used to discard canonical facts or live pins. A higher sequence also supersedes an older transfer safely. Closed-sequence watermarks and a most-recent-completion sequence, not one tombstone per request, suppress obsolete requests.

When a service report says a peer is offline, both sides independently close their transfers involving that peer and drop serialized snapshots, staged chunks, retry buffers and frozen-response references. Keep canonical state, local logical work, request/closed watermarks and required pins. A future online report starts fresh requests with larger sequences. Delayed CLOSED/DONE/chunks for old IDs cannot cancel/apply to a newer request.

### 6.3 Why this transport is sufficient under A-07

After both endpoints and service reports stabilize online, an outstanding fixed request is retransmitted until delivered. Its captured response is finite and is not replaced as ordinary updates continue. Each fixed response chunk is retried indefinitely if necessary and therefore is delivered under A-07. Finite decoding/application eventually runs; a fixed DONE likewise eventually reaches a still-waiting sender because duplicate response packets elicit it repeatedly. A lost one-shot message is never the only progress mechanism.

After a session completes, the next fair sync request captures a later finite source cut. For any fixed available update, some such cut includes it; a guarded patch or checkpoint then incorporates it at the peer. Every continuously available device eventually discovers and pulls from available holders under A-13/A-09. New joins and returning origins participate in the same sessions. No service report is interpreted as proof that an update was received.

## 7. Query, body placement and retrieval

### 7.1 Query contract

Use D-02's live ascending keyset contract. Query(c,b,p) captures one actor state, selects the first at most p Live[c] IDs strictly after b and returns slots in stable order. A slot contains a complete local record from Pins/cache/owned results or a missing-body descriptor. Include the covered interval, last-order-token continuation, end-at-this-state flag, whole-conversation unread count and reminder. End and missing are independent. Preserve the boundary token even if its message is later deleted. Insertions behind a cursor require refresh/earlier-range queries.

QueryList returns exactly K `(conversation,unread,reminder)` tuples as an unordered set from one state. Both queries leave account state and active status unchanged. Cache recency bookkeeping may change locally. Pure queries never wait for network. Ordered-tree slot traversal costs O(log(N+1)+p); with tree-based body lookup, total query CPU is O((p+1)log(N+1)) plus record/result bytes. List CPU/output is O(K).

### 7.2 Preservation policy

Every external accepting replica pins the complete record before successful acceptance; it never releases that pin while the message is locally undeleted. At least the original admitting device therefore preserves every globally undeleted record. Multiple independent external acceptances may pin multiple copies. This version performs no custody transfer and does not treat a downloaded cache as a replacement for an origin pin.

An effective locally incorporated deletion allows removal of local pin/cache/result copies after the logical commit; no record of that ID can be returned live thereafter. Keep its ID, absorbing del flag, any ack flag, reminder/counter metadata and relevant coverage; discard its header and hint in canonical state. Frozen older responses can retain deleted bytes until their own cleanup, without a physical erasure promise. On a delayed HAVE result the receiver rechecks local del before exposing it; the complete record cannot resurrect an ID.

Cache eviction is purely local and cannot remove a pin. Cache byte capacity is configurable; defaults are unspecified. Fetch completion can return a transient owned record result even if the cache cannot accommodate it. That result counts as a complete local record for DeleteMessage while held, and is released when consumed/released by its caller. Cache and transient-result space are reported separately from origin pins. Accessibility of required holders is subject to A-09, not inferred from a hint or a receipt of metadata.

### 7.3 Finite page fetches

A fetch job fixes at most p missing IDs selected from a query/initialization cut. Unknown future arrivals do not extend that job. It exposes pending/temporarily-unavailable status until every ID resolves. Effective local deletion resolves that slot as Deleted. A complete local copy resolves it as Available, at an actor observation point before any later deletion. A page with no further known slots resolves as End for its defined local cut; a timeout or MISS never means End.

The job submits batches of its unresolved IDs to reported-online peers, starting with known hints when possible and eventually trying all peers, including peers discovered later. Per-peer content-channel queues are FIFO; after MISS, a fresh attempt is eligible in a later round. An active attempt is never replaced merely because new messages arrive. One source can answer some IDs and another can answer the rest.

At the source, freeze one actor state and mark each requested ID HAVE, WAIT_SYNC or MISS. HAVE includes the complete immutable record and holds that response copy until close. WAIT_SYNC reports that the source has an effective deletion; it is only a notification, not a logical update or sufficient evidence to finalize deletion. MISS means this source lacks a usable record. Neither notification nor MISS means end of history. Final content responses attach no metadata checkpoint.

The receiver classifies HAVE against its current complete logical state and filters effective deletion before publishing records. WAIT_SYNC leaves the ID pending and keeps ordinary synchronization with that peer scheduled. Complete certified deltas/checkpoints on the independent sync channel eventually incorporate the original deletion, including the entire target of a bulk clear atomically; COMMIT then schedules pending fetch rechecks. An active transfer is not restarted. If its cut predates deletion, a subsequent recurring synchronization includes it. This can add a successful sync cycle to page completion while avoiding repeated full checkpoints on content replies. No A-07/A-09/A-13 premise changes. Already-known body downloads change no canonical field.

## 8. Initialization and recovery completion

### 8.1 Initialization

A new replica registers/discovers through A-13, starts with active=none and no ordinary user operations enabled, and requests a full checkpoint from discovered peers. Fairly continue attempts to all reported-online peers; one unresponsive peer cannot block trying another. The first complete compatible checkpoint supplies the fixed configuration and coherent canonical metadata. Join it with the bootstrap core, keep active=none and build indices, without producing any acknowledgement merely for initialization. The replica is now `metadataReady` and can serve coherent synchronization state; ordinary user operations remain disabled until the finite initialization certificate below is complete.

Complete external records arriving even before that baseline use the ordinary acceptance constructor into the bootstrap core: preserve immutable header, record pin, original counter and causal context, with no active conversation. The account identity is already known from device registration; A-04 guarantees supplied records are valid, and the full participant mapping is checked when obtained. Bootstrap state is not served as a complete account checkpoint and does not authorize user queries/management. Its accepted effects are joined, never replayed, when the baseline arrives. Later arrivals likewise do not extend the finite initialization obligation. This handles initial external delivery to a joining device without losing or delaying durable admission behind unavailable peers.

Select initial content from the installed source cut **before** later merges or bootstrap additions change its recency. Build temporary order indices for that decoded cut by scanning its metadata; this is full-history metadata work. For each c, list its most recent at most n_c live IDs in descending supplied order. Visit these lists round-robin in stable conversation-ID order, newest first within each conversation. Select a candidate if its complete-record length fits the remaining total B_init budget; otherwise skip it and continue. Do not look beyond that conversation's n_c candidates to fill skipped slots. Zero limits are valid. This defines recency and oversized-record handling without requiring a global message order across conversations. Already-local selected records resolve immediately; no extra historical bodies outside this selection are downloaded for initialization.

Split the finite selected set into page fetch jobs. It contains at most n_c IDs per conversation and at most B_init distinct selected record bytes. Deleted selected IDs resolve as Deleted and are not replaced by newer candidates. Retransmitted network bytes are not bounded by B_init under A-06; the budget bounds selected content, and retries are accounted separately. External newly arriving records are admissions, not historical initial downloads charged to this selection budget.

Initialization completes when: the coherent baseline and K summaries are installed preserving all bootstrap effects, every selected content job has resolved as Available or Deleted, and recurring discovery/sync/cleanup tasks are registered. The certificate records the initial source request/cut, selected IDs/budget and current covered V. Bodies may be in transient results or cache; normal cache policy may release them afterwards. No entire-history body download, account-wide barrier or quiet period is needed. Newly arriving updates continue under CR-02 and never restart this finite certificate.

### 8.2 Return with retained state

An initialized returning replica immediately resumes ordinary operations from its retained X, indices (rebuilding them if necessary), pins, active state and counters. It never replaces X with a remote snapshot or reissues old user commands. It closes interrupted transport sessions while retaining sequence watermarks and original canonical effects, registers discovery/sync/content/cleanup tasks, and captures its finite retained coverage V0.

**Recovery completion is a local retained-state milestone, not a claim of remote freshness.** It occurs when retained state has been validated/reindexed, all original effects are durably represented, outstanding fixed retrieval jobs are registered, and the first post-return service response has been processed with sync work registered for its reported peers. The certificate contains V0 and the then-current covered V, plus the latest completed synchronization report during this return if one exists. Further sessions reconcile all available remote/offline effects under CR-02. This self-contained retained-state completion is necessary to cover the allowed case of a lone survivor or perpetually flapping other devices; it does not wait for any absent peer's receipt.

This explicitly defines the completion freedom in FR-12 and the retained-state case anticipated by D-02 Section 6.1. It does not promise that all changes elsewhere are already visible. Each completed sync reports its precise source cut, providing a nonambiguous later reconciliation milestone; only the latest report is retained. A stronger user-visible global-freshness promise is neither claimed nor needed. A partially initialized device resumes its retained finite initialization certificate instead of manufacturing an initialized empty account.

## 9. Cleanup and historical information

| Object | Release rule | Remaining justification |
|---|---|---|
| Recent patch/journal entry | Immediately after its effects are durable in X; the configured recent-byte budget may retain it only for speed | X includes every flag/max/coverage effect; a future requester can use a full checkpoint. No offline receipt is needed. |
| Frozen metadata/body response, retransmission bytes | DONE/CANCEL, higher request sequence, or peer-offline report | Current X dominates old logical facts; live bodies remain in origin pins. Fixed current transfers are kept while needed for progress. |
| Client partial chunks | Completion or closing/replacing the request, including offline report | Partial bytes were never incorporated. Reissue the still-pending logical job later. |
| Completed fetch-job bookkeeping / old sync report | Fetch owner releases results and all queue/request references end / next report replaces the old one | Live canonical effects and request sequence watermarks suffice; no permanent per-session audit history is required. |
| Downloaded cache/result | Evict/release if not an origin pin; filter effective local deletion immediately | At least the original pin remains for a globally undeleted message, with access subject to A-09. |
| Pin/deleted payload | Only after local del=true (this version has no custody handoff) | A valid accepted deletion removes the global live-content obligation; suppression metadata remains. |
| Obsolete persistent tree nodes | When no current state, bounded journal context, active snapshot or local operation references them | Reachable canonical facts/indices and pinned responses are retained; reference tracing/counting is purely local. |
| Live headers/hints; every ID, ack/del flags, V entries, reminder maxima, request watermarks | Retained; deleted headers/hints are absorbed | Exact duplicate suppression, historical effect/causal coverage, cancellation and request-ID reuse protection are required by these concrete rules. More compression requires a new equivalence proof. |

On a permanently unavailable peer, A-13 eventually consistently reports offline. The fair cleanup job then releases every transfer object retained solely waiting for that peer and never allocates another while it is reported offline. The current canonical state may still contain historical facts; these are needed for state/recovery, not retained raw records solely awaiting receipts. This works with one available device. No rule depends on estimating how long the peer has been absent.

## 10. Correctness and progress arguments to verify

1. **Exact histories and duplicate safety:** immutable keyed map join gives one message instance; acceptance does not unset flags. OR deletion is permanent. A repeated patch/checkpoint is idempotent, and an already-covered patch can have no new semantic effect.
2. **Observed targets:** origin indices fix T. Opening's omitted already-acknowledged entries hold in its causal base and cannot be reversed; clears enumerate only live IDs. No order-key threshold or remote target recomputation occurs. Empty effects are covered by V without inventing targets.
3. **Atomicity:** transport fragments remain outside X. Local effects and remote complete batches are built and committed with automatic closure once. Delete/precondition checks and original target capture use the actor's immediately preceding state; receiver conditions are only patch dependencies, not user preconditions.
4. **Acknowledgement/unread:** flags originate only in Open/automatic effects. The active closure covers every newly live uncovered incoming ID before publication. Outgoing IDs never enter Unread. Deletion removes membership without manufacturing an ack.
5. **Reminder:** the per-origin prefix argument in Section 3.1 is equivalent to SR-05. Join maxima preserve concurrent settings and cancellation of delayed old settings.
6. **Convergence:** compatible canonical join is a semilattice; same complete effect prefixes yield identical facts and maxima. Automatic acknowledgements are additional identified effects included in that comparison. Derived indices are deterministic functions of canonical fields.
7. **Accepted-work preservation:** full joins are inflationary, contextual patches require covered bases, and returns keep retained X. No service or compaction rule can revoke accepted facts or reinterpret old targets. Original IDs remain covered by stable origin counters.
8. **Content:** every first external admission makes a durable pin. A pin cannot disappear without an accepted deletion. Therefore an undeleted admitted record remains reconstructible on devices. Availability and permanent sole-copy inaccessibility retain exactly A-09's scope.
9. **Local completion:** all operations inspect finite retained structures, write finite local data and publish without communication. No waiting transfer holds the actor. Local scans can be large but are finite.
10. **Distributed progress:** stabilized reports enable persistent tasks; fixed finite requests/responses/chunks satisfy A-07 retry fairness. Repeated finite captured cuts include every fixed available update despite ongoing work. Body probes fairly reach an accessible holder; MISS does not falsely resolve a request. Initialization has a fixed finite baseline/selection obligation; recovery has a finite local/service milestone. Cleanup follows eventual offline reports independently of receipts.

These arguments target all D-02 S-01–S-14 and L-01–L-07. Subsequent verification must establish invariants for reachable states, contextual patch composition, reminder compression, lifecycle/transport interleavings and retention, not merely test isolated map joins.

## 11. Computational, storage and communication costs

Use D-03's parameters. With persistent balanced maps, a root snapshot is O(1); an entry update costs O(log(size+1)) node work. Derived trees store subtree cardinalities and successor links/iterators; iteration over t entries costs O(log(N+1)+t). Updating t flags/indices by simple point updates is O((t+1)log(N+1)). V root capture is O(1) and increment is O(log(R+1)); serialization of a full context still costs O(Rz). Tables assume a resolved conversation handle; resolving a supplied ID or a newly inserted header's conversation adds O(log(K+1)) with the configuration tree. Variable-length comparisons, integer arithmetic and actual serialized bytes must be added.

| Work | CPU/local work and data |
|---|---|
| Acceptance | O(log(N+1)+log(R+1)) metadata work plus O(record bytes) validation/durable storage; at most one auto-ack for a single newly live incoming ID. Duplicate independent admissions advance V but do not grow N. |
| Open / close | Open O((a+1)log(N+1)+log(R+1)), where a=U_c, not all H_c; close O(log(R+1)). No body download. |
| Delete / clear | Delete O(log(N+1)+log(R+1)); clear O((H_c+1)log(N+1)+log(R+1)), temporary/patch changes O(H_c) identities. A root emptying optimization alone cannot omit durable per-ID suppression in this representation. |
| Reminder | Set O(log(R+1)); clear visits r_c represented setting origins and updates maxima, O((r_c+1)log(R+1)); r_c<=R. |
| Query / list | O((p+1)log(N+1)) plus returned record bytes with the selected tree-based body stores / O(K). Slot traversal alone is O(log(N+1)+p); aligned local body handles could remove the extra p log N lookups as an optimization. |
| Apply patch | Vector guards/coverage O(R) comparisons; t changed message entries cost O((t+1)log(N+1)); changed reminder entries similarly. Compute active new IDs from changed message membership and perform any auto-ack; do not scan all history for a small patch. |
| Apply checkpoint / initialize indices | Visit all received entries and merge maxima, O((N_s+1)log(N_r+N_s+1)+(KR_s+1)log(R_r+R_s+1)) by simple insertion; linear sorted merge/bulk index build is an equivalent possible implementation. Metadata is O(M_s), no bodies implicit. |
| Sync planning/transfer | O(J) captured entry references and up to the configured vector-comparison budget (naive uncapped worst O(J^2 R)), plus field aggregation O(sum of selected patch entry counts times log of accumulated entries). The baseline success sent O(Rz+d); final W1 reuses the request base and sends only end increments/source deficits plus packed fields. The request still costs O(Rz). Failure sends a compact full checkpoint. Encoding/decoding is linear in actual reply bytes. Full staging/immutable response memory is proportional to reply bytes. |
| Init content selection/fetch | Build temporary source-cut order indices from N_s metadata entries, O((N_s+1)log(N_s+1)+K) with simple tree insertion; then O(K + sum min(n_c,H_c)) queue visits using recent-order iterators, skipping exhausted conversations. Distinct selected records <=B_init bytes. Source probing and replies add protocol bytes and WAIT_SYNC notifications followed by ordinary synchronization. |
| Recovery | Local validation/reindex may scan retained N and KR entries; first service response plus registered work completes the declared milestone. Reconciliation costs depend on patch coverage, with O(M_s) fallback and no requirement to download all bodies. |
| Page retrieval | At most p requested IDs; HAVE bytes <= sum their complete lengths. Batch probes may visit all reported-online peers per round; final WAIT_SYNC replies add no checkpoint; a pending deleted slot may wait for a normal synchronization cut. Multiple holders and retries can duplicate payload transmission. |

The table gives core/index work; optional journal admission also costs O(entries evicted), amortized over entries inserted/removed, plus O(R) worst-case exact endpoint equality on two empty certificates (O(1) for identical roots), and local node collection is separately scheduled. After the final tombstone refinement, canonical metadata is O(Hh + (N-H)i + KRz + R + K), where i is the deleted ID/flag size; the historical full-header baseline was O(Nh + KRz + R + K) in uniform-size notation, with h including actual header, hint and ID encoding. It does not grow linearly with repeated openings, clears or admissions of the same ID; E affects counter bit lengths. Deleted IDs and historical replica identities remain. Live/unread indices use O(H+K) entries and the reminder-origin index uses up to O(KR). Body storage is B_pin(self) plus configured cache and outstanding owned results; system-wide pin duplication can reach the number of distinct external admitting devices per message. A metadata hint is one origin ID per live message, not a complete holder list.

The recent journal occupies at most its L logical-byte budget plus bookkeeping, with shared roots charged conservatively by their referenced serialized vector sizes. Captured planner inputs can transiently retain another O(Q*L) logical bytes until planning/encoding releases them. Active transfers/staging add O(sum of their captured metadata/body bytes), worst O(Q*M) for Q full snapshots of comparable size. There are at most two outgoing and two incoming active channel transfers per known peer, but false online reports mean Q depends on reported-online identities, not only actually available A. Pending user fetch jobs and local work add W. Persistent request watermarks cost O(R*z_s) plus identity bytes, where z_s grows logarithmically with request count even under repeated unchanged-state synchronization. The latest report/certificates add O(Rz) vectors and finite initialization-selection metadata; old reports/jobs are released, not accumulated. Persistent sharing often reduces physical memory; no constant-memory claim relies on it.

Over a measured interval, count requests, manifests, chunk envelopes, DONE/CANCEL/CLOSED/NOT_READY, repeated bytes and A-13 queries/responses. A request/response retried until delivered can consume arbitrarily many attempts under A-06/A-07; worst-case wall-clock completion and retransmission bytes are unbounded. Give successful unique-transfer bytes separately from observed retries. Service polling may continue forever even after data quiesces. CR-14 bounds neither polling traffic nor indispensable historical metadata.

For a fixed available metadata-ready cohort of A replicas, one completed directed all-pairs sweep has A(A-1) sessions. In a quiescent, already-synchronized state, the selected protocol spends O(A^2*Rz) frontier metadata plus request/packet framing (including sequence lengths); the full-state baseline spends O(A^2*M) metadata. A change may travel redundantly across many such links. This topology favors direct eventual access to any returning holder and simple repair, at a quadratic sweep cost; adaptive sparse peer schedules are a later optimization. A service-poll sweep has A queries and the actually returned device-record bytes, up to O(A*R) records if each response contains all identities. These are per-sweep structural costs, not time/retry bounds.

## 12. Status and decisions recorded

Section 14.2 is specified by Sections 2–9 and the companion pseudocode. The main design decisions are causal-closed state with guarded patch fallback, compact reminder maxima, unread-index opening, eager exact deletion flags, origin body pins, live pages, finite fixed transfer sessions, bounded journals, bounded initial body selection and the explicit retained-state recovery completion milestone. None changes the Stage 1 business rules or adds a restrictive system assumption.

The historical point-update costs and candidate list are in D-03 and Section 11; Section 14 and D-08 give the final selected paths and costs. D-05 through D-10 now supply the completed verification and evaluation package. No construction question requires an additional business decision.

## 13. Targeted construction evidence

The supplementary [construction_checks.py](construction_checks.py) compares compact reminder maxima with an independent explicit setting/clear event oracle. Running `python -B construction_checks.py --depth 5` passed all 217,522 enumerated execution prefixes for three replicas and two conversations, through five steps. The enumeration includes 65,658 setting transitions, 33,708 clearing transitions, 49,683 unrelated local no-op transitions (counter gaps/cross-conversation causal effects), and 68,472 useful checkpoint-merge transitions. It checks causal-prefix coverage, exact maxima, flag equivalence, idempotent/commutative joins and agreement for equal incorporated event sets.

These are bounded reminder-construction checks. D-07 and the final Stage 4 evidence separately cover message operations, contextual patch planning, transport/lifecycle interleavings, retention, liveness and performance. The script contains the enumeration and assertion definitions and requires only the Python standard library.


## 14. Final optimized candidate

Pseudocode Section 11 specifies W1 lossless tables/front-coded IDs, request-relative patch vectors, adaptive bulk-map construction, compact absorbing tombstones and WAIT_SYNC content notifications. These refinements preserve Stage 1's observed targets and logical effects. The old full-header point-update algorithm is retained under stage_4/baseline for reproducible before/after comparisons.

The Section 11 point-update bounds remain valid upper bounds on the small-change path; bulk local open/clear can use O(N+T) entry work plus a causal increment and one conversation-root replacement. Bulk checkpoint Msg merge is O(N_receiver+N_source); rebuilding live/unread ordering still requires sorting arbitrary supplied order tokens, O(H log(H+1)) comparisons in the worst case. It is not constant-time or universally linear initialization. Sparse changes avoid whole-history scans. Serialized metadata after compaction is proportional to live headers plus all IDs/tombstones and historical-origin counters. Header pruning never removes a deletion or acknowledgement flag, V entry, reminder maximum or request watermark.

D-08 supplies precise costs, representative measurements, baseline variants, trade-offs and final retention decisions. D-09 states scope/limitations; D-10 is the final six-column requirement matrix. After AUD-001, restricted adjacent-empty journal composition is also selected as specified in Section 5 and pseudocode Section 11.5. Its exact equality comparison costs O(R) in the worst case and O(1) for identical roots; other journal ownership/space bounds remain. The current verification inventory reruns all 52 previously submitted configurations and adds twelve audit/cache checks, with the P13 composition/budget argument and generated journal/planner tests. No centralized ordering, extra availability assumption, body-history download or remote wait for a local management operation is introduced.
