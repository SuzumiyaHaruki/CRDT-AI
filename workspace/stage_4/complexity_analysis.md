# D-08 — Efficiency Analysis

Requirements **1.9**; experiment **2**; run **stage_4_001**; algorithm revision **stage_2_001**. Stage **4** only.

## 1. Result, scope, and cost model

The approved algorithm is feasible under the supplied sufficient-resource assumptions, but it is intentionally expensive: it retains every logical event and complete admitted record, repeatedly scans history for queries and many local operations, and may retransmit the same records from multiple replicas. Nothing in the requirements imposes a numeric efficiency threshold. This analysis completes ER-01–ER-06 without claiming practical throughput, bounded storage, a convergence deadline, or acceptance of the design.

All bounds below are **theoretical**, derived from the approved `workspace/stage_2/pseudocode.md`. No algorithm implementation, network benchmark, storage benchmark, or new TLC run was performed in Stage 4. Stage 3's TLC timings are model-checker runtimes, not measurements of this algorithm. The algorithm, its representation, synchronization rules, and cleanup policy are unchanged.

Exact dictionaries, sets, vectors, sorting, and durable local publication are abstract primitives in the approved pseudocode. Accordingly, the primary accounting is in container operations, comparisons, references, and bytes. It does not silently assume worst-case constant-time hash tables or constant-size counters. Let **mu(H)** be the time for a dictionary/set operation at relevant container size at most H, including its key handling; let **gamma** be a causal-counter comparison cost and **eta** a display-order comparison cost. A comparison-tree realization can provide O(log(H+1)) key comparisons per lookup/update; a hash-table realization normally provides expected, not unconditional worst-case, constant probe counts. These are alternative cost models, not adopted representation changes or environmental restrictions.

Full-copy set unions and copies are charged by their elements. If a future implementation uses sharing or mutable scratch accumulators to reduce them, it must justify the resulting bound; no such improvement is assumed here. Durable publication cost is written **Jpub**: the specification requires finite local durable storage, but does not prescribe a physical storage engine or disk latency. No constant-time durable-write claim follows from an atomic logical transition.

## 2. Parameters

All per-replica quantities refer to a finite prefix; aggregate quantities are explicitly identified.

| Symbol | Meaning |
|---|---|
| N, K | Fixed replica and conversation counts; both at least two. |
| U, Uc | Incorporated logical events at the replica, globally across conversations and in c. Includes automatic acknowledgements, repeated nonempty openings, and independent external acceptances of one ID. |
| G | Total accepted logical events in the whole execution prefix; U <= G. |
| Llocal, Rsync | Completed local operation/query invocations (including empty/no-event cases), and synchronization-round rebuilds in an interval. These count work that need not create logical events. |
| M, Mc, Vc, Ic | Distinct locally admitted IDs, their count in c, visible IDs in c, and visible incoming IDs in c. M counts retained deleted records too. |
| Sc, Qc | Incorporated setting and clearing events for c, respectively. |
| Tc | Sum of target-list cardinalities across acknowledgement/deletion events in c, counting repeated appearances of an ID in different events. T=sum Tc. |
| Dc, Ac | Numbers of distinct IDs in the deletion and acknowledgement unions for c. These may include not-yet-admitted targets. |
| Zc | Working-set scale Mc+Dc+Ac+Sc+Qc+1. |
| to, th | Exact opening and ClearHistory target sizes: to=Ic and th=Vc at origin. |
| b(m), p(m), r(m) | Complete canonical record bytes, content/payload bytes, and immutable record-field/encoding bytes, with b(m)=p(m)+r(m). This separation avoids counting sender/ID/order fields as content. |
| Bvis, Bother | Complete bytes of currently visible records and retained nonvisible records; B=Bvis+Bother. P retains one complete record per admitted ID. |
| lambda, iota | Maximum encoded counter length and maximum relevant identifier length in bytes at the prefix. Counters grow with accepted events; lambda is O(1+log(G+1)) including self-delimiting overhead. |
| w(e), t(e) | Canonical whole-event byte length and exact target size. ADMIT includes its complete record in every encoding, even if the destination already knows the message ID. |
| W, f(e), F | W=sum w(e) over the retained catalogue; f(e)=ceil(w(e)/16384), since event encodings are nonempty; F=sum f(e). The fixed 16,384 is data-body bytes, not an assumption about a physical MTU. |
| Enc(e) | Cost of EncodeEvent, including canonical field serialization and target-ID sorting, not merely copying w(e) bytes. |
| Qbytes, Qevents, Qfrags | Bytes, event count, and stored fragment count in partial/Ready queues, counted separately from incorporated data. |
| PacketBytes, UserBytes | Queued delivered packet bytes and locally supplied record/request bytes awaiting processing; duplicate packets can make these large independently of U. |
| H | A bound on relevant collection sizes, including transport work, used only to parameterize mu. |

Message IDs and ordering keys need not be consecutive integers. The formulas do not assume that target sets are prefixes of the external order. Unit-cost field counts must be expanded by actual identifier/counter widths for byte/bit costs. In particular, one vector has N counter fields, not O(1) metadata.

## 3. Shared computation costs

### 3.1 Fold and repeated set unions

Fold scans all U event entries even for one conversation. It accumulates admissions, deletion/acknowledgement unions, and setting/clearing lists. The reminder predicate may compare each setting with each clear. Precedes examines one indexed vector component, so it is one counter comparison, not an N-component vector comparison.

For the order in which Fold encounters c's acknowledgement/deletion events, define

`Lc = sum (size of that kind's accumulated union before e + t(e))`.

The sum is over each corresponding union assignment. Lc charges a literal fresh-copy union, including recopying old elements. It satisfies `Tc <= Lc <= O(Uc*Tc)`; many redundant acknowledgements of the same large set can make the latter substantial. Under an explicitly efficient in-place scratch-set implementation it could become O(Tc) insert attempts, but that is not an unconditional bound for the written repeated unions.

A conservative operation-level cost is

`FoldCost(c) = O(U + (Uc + Lc + Zc)*mu(H) + Sc*Qc*gamma)`.

This includes final set differences, incoming-record lookups, and unread cardinality work. With cached set sizes, some terms shrink; no result depends on that optimization. If whole-map iteration, list append, or set copy uses a more expensive primitive, substitute its actual cost. Sc*Qc is a worst-case comparison bound, not an average estimate: a long sequence of settings and clears with an unfavorable iteration order can make many settings scan many clears before finding a cancellation.

Peak Fold scratch space is O(Zc) identifier/event references, plus temporary old/new accumulated sets. The cumulative copying cost Lc is a time/allocation-volume cost; it is not all simultaneously live memory. A conversation with an empty visible history can still have large U, Tc, Sc, and Qc.

### 3.2 Draft, Emit, and publication

Draft shallow-copies the E and P containers and K: O(U+M+N) reference-copy work and extra references, sharing immutable values. Let `CopyRoot = O(U+M+N)` under linear container-copy primitives. Emit creates one dot/context, increments the origin counter, and AddEvent takes a componentwise maximum with its timestamp. Context copying and joining take O(N) fields and up to O(N*lambda) byte/comparison work. Call this event bookkeeping `VecCost`. Neither operation is constant in N.

Target materialization/freezing costs at least O(t) references and, when values are copied, their encoded ID bytes. A new full record requires processing b(m) bytes. Comparing an independently redelivered record against the existing immutable value can inspect b(m) bytes unless identity-sharing/canonical-equality optimizations are justified. No lookup hash is assumed to prove equality.

All local transitions that use Draft also incur Jpub. For a storage engine that stores immutable values once and serializes the new map containers/root, durable writes can include O(U+M+N) references plus new event/record bytes. A straightforward full reachable-state snapshot writer could write O(B+core metadata) bytes per publication. An incremental persistent storage representation could do less but is not selected here. These are cost realizations of the stated primitive, not measured I/O guarantees. FR-09 requires finite local completion, not a constant disk-write count or bounded wall-clock latency.

### 3.3 Encoding and fragmentation

The canonical encoder serializes a full event and sorts its target IDs. A useful upper accounting is

`Enc(e) = O(w(e) + t(e)*log(t(e)+1)*IdCompare + field-conversion work)`.

Here IdCompare includes byte comparison of canonical identifier encodings; counter and field encodings are already included in w(e), provided their serializers run linearly in emitted bytes. This is an explicit serializer cost assumption for this theoretical estimate, not a network assumption. All constructors still terminate for finite records if a serializer is slower.

FragmentCount calls EncodeEvent once. Fragment calls EncodeEvent again for **every fragment**, then selects one slice. Therefore one uncached complete send pass costs O((f(e)+1)*Enc(e)+w(e)) encoding/copy work, not O(w(e)) in general. For large records, f(e) grows with w(e); repeated whole encoding can approach quadratic byte-processing work in w(e) for fixed body size. The specification permits immutable encoding caches, but this analysis does not assume that optional cache exists. Target sorting is repeated too in the uncached case.

## 4. Local operations, queries, and remote effects — ER-01

Let Fpre/Fpost denote the relevant FoldCost before and after the admission, and let `Txn=CopyRoot+Jpub`. Bytes/materialization terms are additive to the listed collection/vector costs. Return serialization is distinguished from simply returning immutable local references.

| Operation/path | Conservative cost of the approved pseudocode | Reason |
|---|---|---|
| ReceiveMessage / SendMessage / outgoing copy | O(Fpre+Fpost+Txn+VecCost+b(m)); possibly a second VecCost and singleton target for ACK_AUTO | It performs Fold before admission and inside AutoAckIfNeeded afterwards. These calls occur even for outgoing or already-deleted/repeated records. At most two events are created in this one transition. |
| Open / switch | O(FoldCost(c)+Txn+VecCost+to) for a nonempty incoming target; omit VecCost when empty | The original incoming snapshot is copied; a redundant nonempty opening still creates a new acknowledgement event. Switching also changes active in the same root. |
| Close | O(Txn) | No event and no Fold, but the literal code still copies E/P/K and durably publishes the local active change. It has no replication traffic. |
| DeleteMessage | O(FoldCost(c)+Txn+VecCost) plus one target ID | Local visible-membership precondition uses Fold, which also computes reminders and unread. |
| ClearHistory | O(FoldCost(c)+Txn+VecCost+th) if nonempty; O(FoldCost(c)) if empty | Captures all visible messages, including outgoing/acknowledged; the empty case returns before Draft. |
| SetReminder / ClearReminder | O(FoldCost(c)+Txn+VecCost) | Checking a one-bit reminder still scans/folds retained state, including the possible Sc*Qc comparison term. |
| QueryConversation | O(FoldCost(c)+Vc*log(Vc+1)*eta+Vc) references; add serialized output bytes Bvis,c if copied/encoded for the caller | Sorting uses the supplied stable total order. Returning immutable local record references need not recopy all content bytes, but the complete records must be present. |
| QueryConversationList | O(sum over c of FoldCost(c)+K) | The literal function invokes Fold K times, so the global event-scan component is K*U. It does not cache summaries or order histories. |
| New remote ADMIT application, after decode | O(Fpre+Fpost+Txn+VecCost+b(m)+N*mu(H)); optional second VecCost | Full record insertion/equality, same automatic rule, then receipts to at most N-1 recorded sources. |
| New remote acknowledgement/deletion/setting/clear, after decode | O(Txn+VecCost+N*mu(H)) plus any immutable event ownership/copying | It inserts one event rather than materializing per-message view changes. Exact whole-target effects become effective through the query projection. Receipt scheduling is separate from sending bytes. |
| Already-incorporated event/fragment | O(mu(H)+fragment/header processing) plus receipt enqueue/coalescing | Normal replay is caught by E membership in OnDeliveredPacket and does not clone the account root, scan history, or create a logical event. Any reached duplicate AddEvent branch also preserves state. |

A bulk remote event is not free to receive: the full target encoding must first be received, assembled, validated, and retained. Its **post-decode map insertion** can be small relative to target size because query computation is deferred. Accounting for network/decoding and eventual queries prevents misreporting an O(1) bulk operation.

For Llocal completed requests, cumulative work is the sum of the applicable per-call costs at their respective pre/draft states, not a function of G alone. Repeated queries, closes, and empty open/clear operations can consume work while G stays fixed. Likewise Rsync empty rebuilds can consume work without creating any logical event. These observations preclude an unexplained constant amortized cost charged only to newly accepted events.

For a complete newly assembled event, concatenation and decoding cost at least O(w(e)) bytes; canonical re-encoding validation adds Enc(e). Duplicate fragment equality can compare a whole body (up to 16,384 bytes); header parsing and map operations add their own costs. Ready duplicate arrivals retain source information but do not create another application queue entry. Partial/full payloads may coexist transiently during assembly/decoding/publication.

## 5. Scheduler, synchronization cycles, and pending work

DataStep rebuilds a finite round by looping over each peer and sorting `keys(E)` **inside that peer loop**. Its literal per-round construction cost includes

`O((N-1)*(U*log(U+1)*DotCompare + U*mu(H))`
`  + sum over unconfirmed (peer,e) of (Enc(e)+f(e)))`.

The f(e) term materializes one task per fragment. Servicing each data task may re-encode the full event as described above, even though it transmits only one body. Confirmation can cause tasks to be skipped without restarting the round. Receipts are separately queued/coalesced and served on alternating transmission turns; queue insertion/check costs depend on mu(H).

An important idle cost remains: when every event is confirmed, DataRound is empty, so each subsequent DataStep can rebuild and scan/sort the whole catalogue again. Logical metadata no longer grows from these idle cycles, and DATA traffic can be zero, but CPU work is not automatically zero. Over R empty rebuilds, the scan/sort overhead accumulates R times. The approved schedule permits yielding CPU but does not specify an event-driven no-work fast path; none is assumed in the cost claim.

Fair FIFO service ensures an older enqueued request has finitely many predecessors, and fixed rounds prevent new events from perpetually extending the same round. It does **not** bound queued work, maximum waiting time, or service latency. Arbitrarily large finite prior work and arbitrary finite network delays are allowed. No finite latency guarantee follows from the per-event progress proof.

## 6. Communication, retransmissions, and reconnection — ER-02

### 6.1 Byte accounting

Partition each event encoding into message content bytes p_e, immutable record-field bytes r_e, and event metadata a_e, with `w(e)=p_e+r_e+a_e`. For ADMIT, p_e=p(m) and r_e=r(m); other events have p_e=r_e=0. a_e includes the event kind, dot, causal vector, conversation, argument/target IDs, trigger where applicable, and event framing. A non-admission event with target size t has metadata on the scale of N counter fields plus t ID fields; ADMIT also repeats the entire complete record in its wire body.

For fragment j of event e, let p_ej, r_ej, a_ej be the corresponding byte slices. Let h_sdej be its DATA packet header bytes (dot/index/count, framing and addressed-transport metadata), and g_sde a receipt's bytes. For actual attempted fragment counts n_sdej and receipt counts z_sde, the accounted endpoint traffic is exactly

`sum_s,d,e,j n_sdej * (p_ej+r_ej+a_ej+h_sdej)`
`+ sum_s,d,e z_sde * g_sde`.

Physical relay-hop traffic, transport security, acknowledgements below this protocol, and link framing add their own separately specified bytes. Their sizes are not supplied by the requirements; counting them as zero would be inappropriate for a concrete deployment. This formula separates payload, immutable record metadata, logical metadata, protocol overhead, and repeat attempts without fabricating a fixed retry factor.

If receipts suppress extra passes promptly, one full catalogue pass from one sender to one peer transfers W event bytes plus F DATA headers and up to the corresponding receipt traffic. Across a full-mesh source/peer catalogue pass the envelope is O(N*(N-1)*(W+fragment headers)) when each replica holds that catalogue. This is a **conditional single-pass** accounting, not an upper bound on all traffic until convergence.

### 6.2 Initial, incremental, and reconnection cases

| Case | Required retained/transfer information and cost implication |
|---|---|
| Initial synchronization of an initialized empty replica | It must incorporate all accepted events, including original causal effects and retained admissions. The selected wire format sends a full record for every ADMIT dot. Thus W can exceed the bytes of the distinct messages even with no packet loss. This is not dynamic membership or first-login initialization. |
| Incremental event | An unconfirmed event e incurs its fixed f(e) fragments and per-peer receipt bookkeeping. With timely confirmation and no duplication, the body per sender/peer is w(e); the practical all-source total can be much larger because every replica forwards retained events. Fresh ACK_AUTO events are additional updates with their own vectors/packets. |
| Reconnection | Confirmed is retained. A sender retries all its locally unconfirmed events for the returning peer using the original bytes. Some may already be incorporated there if the prior receipt was lost; duplicate DATA produces another receipt. It sends no ongoing full-history snapshot merely because the peer reconnects. |
| Long absence | Pending event catalogues, targets and records can grow with all accepted work during the absence, including locally accepted offline operations. Catch-up includes those management events even when final visible history is small. |
| Independent deliveries of one message | Each accepted external event has a different dot/context and must propagate. P stores one record by ID, but each ADMIT event's wire encoding includes that record again. Same-ID message deduplication does not imply same-event or wire-byte deduplication. |
| Already deleted message | The selected algorithm still retains and transmits its complete record in ADMIT. Logical deletion reduces visible history, not this protocol's retained/transfer bytes. |

Under arbitrary finite delay/loss, the sender can perform arbitrarily many rounds before a receipt arrives, even if no packet is lost but receipts are delayed. There is therefore **no finite worst-case total transmission bound solely in N, G, M, or B**, and no fixed reconnection-time bound. A-07 proves eventual incorporation by infinite fixed retries if needed; it supplies no finite bound on attempts or bandwidth. A per-delivered-update amortized communication bound requires an explicit extra workload/network condition (such as bounded retries), and is not claimed for the requirements' full model.

For a fixed finite quiescent workload under A-07, each source/peer/event eventually receives its receipt and its DATA obligation stops. The number of DATA attempts in that execution is finite but can be arbitrarily large over different valid executions. Duplicate delivery by the network can additionally enlarge receiver work and receipt traffic; it is separate from the number of sender DATA attempts, and no total duplicate-driven receipt-traffic bound is asserted.

## 7. Storage and growth — ER-03/ER-04

### 7.1 Distinct storage classes

| Class | Required retention in this revision |
|---|---|
| Complete visible records | Bvis bytes, including content and immutable record fields for all visible admitted IDs. |
| Other retained message data | Bother bytes of complete nonvisible admitted records, including deleted messages. Logical deletion never removes P entries. |
| Replicated logical metadata | U immutable event bodies, U N causal-counter fields, event dots/kinds/conversation/trigger data, T target-ID occurrences, and references from ADMIT events to P. |
| Local account/causal metadata | K's N fields, seq, one active value, the static replica/conversation/participant mapping, E/P container keys and structure. |
| Persistent transport knowledge | Up to (N-1)U Confirmed entries per replica; retained per-peer knowledge is not an application acknowledgement. |
| Transient/pending transport | Partial/Ready bytes Qbytes, Qfrags slot metadata, up to N*Qevents source memberships, application queue entries, pending receipts, frozen DataRound tasks, PacketBytes and UserBytes. |

Core metadata has O(U*N+T+U+M+N+K) fields/references before physical allocator overhead. A conservative serialized-width estimate is

`O(U*N*lambda + U*(lambda+iota+1) + T*iota + M*iota + N*lambda + static mapping bytes)`.

The full record store adds B, with Bvis and Bother reported separately. Physical sharing/interning may reduce repeated ID/counter values; it cannot be assumed to eliminate original effect/causal information. Aggregate fully synchronized record storage is N*B in the selected replicas, before extra relay storage or staging. The same immutable ID's multiple admission events share one P record **at a replica**, but still add event metadata and repeated transfer bytes.

After convergence with G events, the population retains G*N*N causal-counter fields across its N copies, plus N copies of every original target occurrence. Confirmed may additionally contain N*(N-1)*G event-dot entries across the replicas. These are aggregate field counts; byte sizes still depend on counter/identifier widths and container overhead.

A data-round task list can hold O((N-1)F) triples; each includes peer/dot/index fields of nonconstant encoded widths. Partial and Ready data may temporarily retain full repeated copies of the same message record for different ADMIT dots before incorporation, so Qbytes cannot be replaced by the bytes of distinct P IDs. Queued network duplicates can make PacketBytes arbitrarily large relative to U for a finite workload; there is no bounded-arrival-rate assumption. Draft adds O(U+M+N) live references, without copying all immutable record content. Encoding and assembly add up to a full-event byte buffer and associated parsed values per active handler, potentially alongside partial or Ready copies.

### 7.2 Growth examples and safe accounting

- **Repeated opening:** opening a nonempty visible incoming set of size t emits another ACK_OPEN even if all t messages were already acknowledged. After L such invocations, target occurrences grow by L*t and context fields by L*N. A one-bit zero unread count does not summarize this implementation's retained log.
- **Repeated clear:** clearing an already empty history emits no event; each nonempty clear retains all its original targets. A distinct message can be targeted by clears on several stale replicas, but at a given replica permanent deletion prevents that ID from re-entering a later local clear. Across fixed N replicas, each ID can be locally deleted at most once per replica. Thus global deletion-target occurrences are at most N times the number of admitted IDs. This does not similarly bound repeated opening targets.
- **Automatic acknowledgement:** an ID can become visible at a given replica at most once; admission is monotone and deletion permanent. There is at most one new visibility-triggered acknowledgement for that ID at that replica. Across the population the count is at most N times the number of distinct incoming admitted IDs. Independent acknowledgements may still be redundant globally, and ordinary repeated openings are additional.
- **Repeated external delivery:** any finite number L of acceptances of the same full record adds L ADMIT events and contexts. P retains one record per ID, but wire record repetitions and event storage grow with L.
- **Reminder cycling:** L valid alternating settings/clears adds O(L*N) causal fields even if the final flag is inactive. Fold can still inspect O(Sc*Qc) comparisons at each query.
- **Synchronization-only cycles:** retransmitting an existing dot adds no logical event, causal history, or P entry. However receiver packet/receipt work, Confirmed knowledge, and temporary tasks can grow. Idle round rebuilding can continue consuming CPU after logical state stops changing.
- **Disconnection:** local accepted records/effects are retained; active status persists; synchronization backlogs and all-source replicas' catalogs may grow without bound in outage duration/workload. There is no justified age-based cutoff.

These are theoretical monotonicity and counting arguments, not measurements. Bounds using cumulative G or L are prefix-dependent; they do not establish bounded storage for indefinite use. There is no amortized constant cost per operation under arbitrary repeated opening or reminder workloads in this representation.

## 8. Cleanup conditions — ER-05

The implemented cleanup is limited to transport/scratch redundancy: duplicate fragments after identical retention, Parts after Ready has the complete event, Ready/Sources after durable publication and receipt scheduling, finished round arrays, tasks confirmed by a peer's incorporation receipt, and obsolete transaction/query scratch. The preserved copy or progress justification for each is in Stage 3 P-14. These removals can bound the lifetime of one transfer's scratch, but do not bound the full logical history or all pending queues.

**No logical event, causal suppression information, cancellation record, or message payload is removed in stage_2_001.** Therefore this revision does not claim safe reclamation of those classes. SR-06 permits deleted-payload omission in a different design, but the selected wire protocol reconstructs full ADMIT bytes for unconfirmed peers; simply deleting P would break that reconstruction and can strand event propagation. Even a locally deleted message can have a pending or missing receipt at some peer. A large K component, equal current queries, elapsed time, or confirmation from only some peers is not a valid proof that future delayed events are harmless.

A hypothetical reclamation design would need to preserve original target/provenance/causal semantics, every visible payload, later stale-update suppression, and eventual incorporation, including handling independent future external reacceptance of an old ID. It would also need to revise full-record retransmission if deleted payloads were removed. No such protocol or proof is added here. Stating that reclamation is not enabled satisfies the requirement to explain its unavailable guarantee; it is not an unfinished implementation branch.

## 9. Equivalent-semantics comparison — ER-06

### 9.1 Fully specified comparison workload and reference

Reference **R-full** keeps the same immutable event/record semantics, exact targets, origin contexts, local active state, and whole-event application rules. On each ordered sender/peer anti-entropy cycle it freezes the complete current catalogue as a length-delimited list of the same EncodeEvent encodings, fragments the frozen bytes, and retries those fixed fragments until the peer confirms receipt/application of the complete captured catalogue. It never abandons an incomplete snapshot for a newer changing one. After complete assembly the receiver processes contained unknown **complete events one at a time**, with the selected algorithm's automatic acknowledgement/publication rule, in the same chosen logical order for the comparison. Duplicate events are ignored. Only one finite frozen snapshot is outstanding per pair; pairs are serviced fairly. A later cycle includes any events accepted since freezing.

This is a correctness-first, parameterized reference, not an adopted algorithm. Freezing/retrying and finite per-pair service preserve progress under A-07. Each target-bearing event remains indivisible. The reference deliberately does not deduplicate complete records across different ADMIT encodings within a snapshot; its wire event representation is identical to the selected one. A baseline that serialized P once instead would have different payload costs and must be evaluated separately.

The publication rule above aligns automatic event generation for a fair cost comparison. Stage 2 also discussed an alternative that atomically joins the whole snapshot. That alternative is allowed application behavior but may suppress a new automatic acknowledgement when an admission and deletion become visible together. Therefore its generated event set can differ; one cannot assert an unconditional identical-workload speedup against it. The reference here controls that difference by aligning event publication order and local user histories.

### 9.2 Parameterized traffic comparison

For one pair, let H0 be the initial catalogue's event bytes and let d_i be new event bytes added before incremental cycle i. Hold the same accepted events and logical incorporation order fixed. Assume, **for this comparison only**, a successful first full pass with timely receipts and no packet duplication, and ignore separately counted headers initially.

The selected event protocol's body traffic for R incremental cycles is

`H0 + sum(i=1..R) d_i`.

The repeated-full reference's body traffic, including its initial cycle, is

`(R+1)*H0 + sum(i=1..R) (R-i+1)*d_i`.

If d_i=d, the latter is `(R+1)*H0 + d*R*(R+1)/2`, versus `H0+R*d`. These are symbolic formulas, not measured speedups. The same formulas apply separately to content, record-field, and logical-metadata byte components. Fragment/receipt counts must then be added: the selected protocol has per-event headers/receipts, while a snapshot can amortize framing across events. At the same end state both may retain the same core event history; R-full adds the frozen snapshot/reassembly buffers until completion.

When there are no new events and all receipts are already known, the selected protocol sends no new event DATA, while R-full's next periodic cycle sends H0 again. The selected algorithm may nevertheless rescan/sort its whole catalogue locally. If a returning peer missed almost all events, both may transmit approximately a full history; the incremental advantage is not universal. When receipts are delayed or losses occur, replace the one-pass counts with the actual attempt variables from section 6. No asymptotic factor measured in these ideal cycles bounds all valid network histories.

After synchronization, all N replicas can forward the same event to every other peer until pairwise receipts are learned; full-mesh duplicate dissemination can substantially reduce the ideal pairwise advantage. Immutable encoding caches, snapshot packing, or record deduplication would change CPU/storage/overhead trade-offs. None is silently credited to the selected revision.

### 9.3 Central service trade-offs

A central authority that approves or totally orders each management operation before local completion would violate DC-02/DC-03 and partition availability. It is not a correctness-equivalent replacement baseline. External message transmission is a different allowed responsibility.

A trusted relay carrying CRDT events without approval could preserve the semantics if its own storage/routing/progress rules were supplied. In an ideal hub dissemination design, each event could be uploaded once and downloaded to N-1 destinations, reducing redundant endpoint copies toward O(N*w(e)) instead of repeated all-pairs forwarding. It concentrates traffic/storage and requires an explicit relay progress and retention argument. Merely routing the existing complete addressed overlay through one server does **not** achieve that reduction: the selected per-pair sends remain. Changing to relay-aware suppression is a different synchronization design requiring Stage 2 reopening and affected verification. Every device still needs its complete visible history; a server does not eliminate those required device copies.

## 10. Optimization investigation without adoption

| Candidate improvement | Potential effect | Required preservation/reverification |
|---|---|---|
| Cache immutable encoded events | Replace repeated full encoding/sorting per fragment with O(w(e)) preparation and O(body bytes) slicing; adds up to W cached bytes. | Preserve exactly fixed bytes, contexts, and record identity; account for cache retention and invalidation (events never mutate). Already mentioned as optional in Stage 2, but not instantiated or benchmarked here. |
| Index per conversation or maintain materialized views | Avoid global U scans and repeated query sorting/folds; shifts work into atomic publication and adds indexes. | Prove cache/abstract-state agreement at every observable state, including full bulk and automatic effects. No such index is adopted. |
| Maintain monotone per-conversation maxima for reminder clear contexts | Reduce repeated setting-by-clear comparisons for queries. | A correct auxiliary summary needs causal/context and conversation-isolation proof; it cannot discard event identities/progress obligations merely because the flag agrees now. |
| Event-driven no-work round handling or reuse one sorted catalogue per round | Reduce repeated idle scans and N repeated sorts. | Preserve eventual inclusion of new events and fair retry of all unconfirmed fixed fragments under ongoing arrivals. |
| Payload reference/deduplication transfer | Avoid repeating known records for independent ADMIT events. | Add an explicit dependency/availability protocol that still meets finite local completion, visible completeness, and per-event progress without external refetch. |
| Compact exact target representation | Reduce t-ID bytes for compressible workloads. | Preserve arbitrary holes/IDs exactly; an ordering-key watermark is invalid. No worst-case reduction for arbitrary subsets is claimed. |
| Logical-history/deleted-payload reclamation | Reduce indefinite retained history. | Requires a complete changed representation/protocol, stale-update and future-acceptance argument, and reverified SEC/cleanup safety. |

These are investigated trade-offs, not claimed optimizations or revised algorithm rules. A concrete change to stage_2_001 must reopen Stage 2 and rerun affected Stage 3 verification. No such change is necessary to complete this mandatory analysis, and none is made in Stage 4.

## 11. Evidence and completion

Evidence label: **requirements 1.9 / experiment 2 / run stage_4_001 / algorithm stage_2_001**. The complexity expressions were derived manually from the approved loops, target construction, immutable-map retention, encoding, and sender-round rules. Both UTF-8 source-read command calls returned exit code 0; they read the approved pseudocode, Stage 3 verification/report, and report schema. The supplied earlier input packs provide the remaining requirements context.

No numerical algorithm measurement or experiment was run. Hash-table average bounds, ideal-cycle traffic formulas, and example storage-engine costs are explicitly conditional theoretical analyses. All mandatory ER analyses are now supplied; their Stage 3 deferred status is consolidated in D-10. The independent reviewer determines whether the analysis and complete package are acceptable.

Actual final read-back used `$stage4Utf8 = [System.Text.UTF8Encoding]::new($false, $true)` and `$stage4Text = $stage4Utf8.GetString([System.IO.File]::ReadAllBytes($stage4Path))` in a PowerShell loop over only the three required Stage 4 Markdown paths. Result: exit code 0; all three decoded successfully as UTF-8 and returned the expected titles and requirements/experiment/run/algorithm labels. This checks saved text, not measured algorithm performance or a new correctness result.
