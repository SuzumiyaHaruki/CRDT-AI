# D-03 — Candidate Designs

Status: initial comparison for S2-r1, retained as the baseline analysis. The selected specification/pseudocode now define S4-r1 with generation and acknowledgement-target coverage caches. Stage 4 D-08 supersedes the baseline local-operation cost table and records measured component results, attempts and rechecks; the alternatives and baseline reasoning below remain applicable. Stage 1 semantics and assumptions are unchanged.

## 1. Selection

Select **B: causal operation deltas with exact reusable targets**. Its account data is a product of monotone message-identity sets and monotone reminder vectors. Immutable, uniquely identified operations carry causal contexts. Replicas incorporate complete operations in causal order, generate automatic acknowledgements atomically with visibility, and disseminate their own accepted updates through fair, retried per-destination streams. Full message records are transferred on demand and retained once per message ID at each replica.

The decision prioritizes incremental traffic for growing histories, duplicate-admission safety, straightforward independent verification, and offline completion. Exact target blobs are reused for consecutive equal open/clear targets, reducing repeated transmission when a conversation is opened frequently without history changes. This does not eliminate target enumeration or the cost of many distinct overlapping targets. All operation metadata and complete records, including deleted records, remain retained in this revision. These are explicit storage costs, not correctness assumptions about bounded history or disconnection.

There are three feasible alternatives below. No business change or restrictive environmental assumption is requested. All candidates must use message-ID permanent deletion, exact observed targets, causal reminder cancellation, atomic bulk effects, complete visible records, and newly generated acknowledgements on active-conversation visibility. A plain LWW Boolean, admission-tag-only remove set, unread reset counter, or message-order watermark is not an equivalent candidate (D-01 Sections 3.1–3.7).

## 2. Shared comparison parameters

| Symbol | Meaning |
|---|---|
| N, K | Fixed replicas and conversations. |
| M, V_c, I_c | Distinct admitted IDs including deleted ones; visible and visible incoming counts in conversation c at the replica being measured. |
| B, B_vis, b_m | Bytes of all distinct complete admitted records; visible-record bytes; bytes of one record. |
| L, L_a | Total accepted logical updates, including empty operations and automatic acknowledgements; admission-event count separately. L_a can greatly exceed M. |
| t, t_open, t_clear | Exact operation target size; I_c for open; V_c for clear. |
| w, mu, v | Encoded counter size, maximum encoded ID size in the measured prefix, and a vector size `v=O(N*w)`. Counters grow without wraparound; w is not a lifetime constant. |
| E | Sum of encoded event bytes, `O(L*(v+mu+header))` for B; target lists and full records are outside E. |
| J, Q, Q_b | Number, total member count, and total encoded bytes of retained distinct target blobs, keyed by immutable blob IDs. Equal content under different IDs may still occupy multiple blobs. |
| DeltaL, DeltaQ_b, DeltaB | Events, target bytes, and record bytes missing at a retained-state receiver. |
| f, F, X_b | Fixed positive data-chunk byte limit; number of useful data/control frames in a transfer; extra wire bytes from retries, duplicate/stale packets, and probes. |
| W, Z | Pending delivery work and temporary assembly/transfer storage; their units must be reported for each experiment. |

Local dictionary/index operations use balanced exact maps/sets with `O(log(2+M+L))` comparisons and linear traversal output. Key comparison and integer costs must be charged in a bit/byte model; the tables use unit comparison costs and charge explicit vector scans and serialized bytes separately. No expected constant-time hash-table assumption is needed. Receiving/decoding b bytes costs O(b); copying query results costs at least their output bytes.

Network fairness gives no uniform finite upper bound on X_b or elapsed time. All traffic expressions describe useful transfers plus stated protocol overhead and X_b. N, K, M, L, and the loss schedule are independent parameters. Reconnection means an already initialized replica with retained state, not a new-device bootstrap.

## 3. Feasible candidates

### A. Full-state monotone snapshots — equivalent reference baseline

Maintain accepted-ID, deletion-ID, and acknowledged-ID sets, complete records, a causal prefix vector, and two N-entry vectors per conversation: greatest setting sequence per origin and greatest reset-covered sequence per origin. A reminder is active when some setting maximum exceeds its reset coverage. Immutable snapshots include all these fields and their causal prefix. Merge whole snapshots by set/map union and componentwise maximum, then generate any required local automatic acknowledgements before exposing the result. Snapshots never copy another replica's active conversation. The snapshot prefix represents every incorporated update up to that origin's count, including equivalent no-op effects; all component contributions for those updates are present.

Snapshots are frozen finite objects, retried in fixed chunks until complete incorporation is acknowledged. Each source-destination pair finishes its current snapshot and then captures another if local information advanced. It must not continually replace a pending snapshot with a newer one: the fixed-packet fairness argument would fail. Round-robin pair service and retained snapshots provide progress under continued operations. Snapshot reception can incorporate several complete updates atomically, which is permitted by FR-09. Automatic acknowledgements are local inflationary changes included in later snapshots.

The core join is a product semilattice. The finite-snapshot protocol preserves complete causal effects and payloads at the merge boundary. Observed target effects are computed exactly at their origin and summarized in monotone sets; resets summarize causal prefixes. The convergence proof must show that the summary is equivalent to the original effects and that an entire bulk effect is present in every snapshot that claims its incorporation.

Without retaining an operation log, converged resident state is approximately `O(B + M*mu + K*N*w + N*w)` plus indexes. A frozen pending snapshot can add this amount per outstanding destination if implemented by copying; persistent sharing can reduce copying but pins referenced data. Each full transfer costs `S=O(B + M*mu + K*N*w + N*w)` useful bytes. Repeating h synchronization cycles costs `O(h*(N-1)*S)` for one source sending to every peer; full mesh is another factor of N. Incremental or reconnection transfer still sends S regardless of DeltaB. An unchanged state needs no new snapshot, but a one-message change after a large history induces another full-state transfer.

Local work is comparable to B's message/index updates and exact target enumeration. Remote merge examines O(M+KN) state entries plus payload/serialization bytes, rather than just missing effects. This baseline has the same application semantics, including automatic acknowledgement and reminder rules; concrete schedules may generate different acknowledgements because snapshots batch visibility differently. Compare equal workloads and report that scheduling difference, rather than claiming equal intermediate histories.

Prefer A for small histories, infrequent synchronization, or when avoiding historical operation metadata matters more than repeated payload traffic. It is the reference baseline for ER-06. Its snapshot transport must receive the same fairness treatment as B; assuming reliable full-state delivery would be an unfair comparison.

### B. Causal operation deltas with exact reusable targets — selected

Represent each event by `(origin,sequence)`, a complete N-entry causal prefix, conversation, kind, and small arguments. Separate complete records by message ID from event metadata. Open and clear use an exact ID list, inline for zero/one member and otherwise in an immutable target blob. Compare a new target against the last target for that conversation and operation kind; reuse its reference if equal. Store every accepted event and every referenced blob permanently.

Each origin has a stop-and-wait stream of its own events to every other replica. Streams proceed independently; a destination acknowledges only complete causal incorporation. Referenced objects are fetched independently of causal readiness. Sources retain all objects, and all origins keep servicing their streams. This permits an induction over finite causal pasts even when one stream is waiting on another. No local user operation waits for a stream.

The account core uses set union and componentwise maximum; transport enforces causal prefixes and atomic effects. Record caches may contain received-but-unaccepted records, so they are not the visibility set. Duplicate events are suppressed by incorporated prefixes; independent duplicate admissions still create distinct causal events but project to one accepted message ID. Incoming new visibility produces a separate local acknowledgement event inside the same observable transition.

Incremental useful transfer to a receiver is `O(DeltaL*(v+mu+header) + DeltaQ_b + DeltaB)` plus framing/control and X_b. Records are fetched from one selected supplier per missing ID, so distinct simultaneous admission events do not force multiple useful record downloads at that receiver. Equal recent target blobs are sent once and then referenced. Resident converged storage is `O(B + E + Q_b + M*mu + K*N*w)` plus indexes and small peer state. In particular, E grows with duplicate admission events even if B does not.

The principal implementation costs are causal buffering, exact cache/index updates, immutable object assembly, and fair stream service. The principal weaknesses are O(N) event context, permanent event logs, retained deleted payloads, and potentially large Q_b when targets change repeatedly. They are measurable trade-offs for a small explicit verification surface. No membership barrier is needed to make progress or to reclaim transient transport buffers.

### C. Causal-cut target encoding with retained historical indexes

Use B's causal event stream, but encode open/clear targets by the event's pre-state causal vector, conversation, and predicate. Retain admission, acknowledgement, and deletion histories/indexes sufficient to reconstruct the exact origin state at that causal cut. A receiver reconstructs the accepted IDs and deletions in the cut, then derives the exact visible incoming or visible-all target. It never substitutes its current history or a maximum message-order key.

The vector is a lossless target description because causal incorporation makes the origin's prior update set exactly the prefixes it describes. Distinct admissions of the same message are collapsed by ID during reconstruction, and deletions in the cut suppress the ID. Cancellation and record requirements remain as in B. This candidate is feasible with complete retained logs and full records; efficient cut indexing requires an additional proof.

Its event traffic is `O(DeltaL*(v+mu+header)+DeltaB)` without target-list transfers. A straightforward implementation scans up to L_c relevant historical events and their derived target work at each bulk operation. Naive recursive reconstruction may repeatedly evaluate older clears; caching each event's exact effect avoids exponential re-evaluation but can reintroduce Q-sized storage. More sophisticated persistent history indexes trade storage and proof complexity for lookup cost. Do not claim O(N) total processing merely because the wire target has O(N) bytes.

Prefer C when histories are opened/cleared frequently as their targets change and bandwidth is scarce, provided historical query/index complexity is acceptable. It materially changes target interpretation and incorporation work, rather than only compressing bytes. B is selected because its receiver consumes explicit fixed sets and does not replay historical account states to know an operation's effect.

### D. Persistent exact-target trees with shared immutable nodes

Maintain persistent balanced ID-set trees for current visible and incoming-visible targets. An open or clear references an immutable root; tree nodes carry unique IDs and exact child/key contents. The receiver fetches missing reachable nodes, decodes the whole exact set, and atomically applies the effect. Previously received nodes are reusable across different targets. Events, causality, message identity and reminder handling can otherwise follow B.

Persistence gives O(1) target-root capture after index maintenance and O(log M) new nodes per membership change for a suitable persistent balanced tree. A receiver still performs O(t) target enumeration and effect work. Incremental target traffic is proportional to missing nodes, potentially O(log M) per changed member instead of re-sending t IDs, but different origins can construct different trees for the same set. Retention grows with historical node creation and roots unless a safe reclamation protocol is added.

This is a feasible representation improvement with a larger proof surface: balancing/persistence correctness, stable node identity, complete DAG assembly, dependency scheduling, and continuation-safe node retention. Prefer it when changing overlapping targets dominate B's measured Q_b. It is a strong future optimization candidate. Stage 2 chooses flat immutable blobs so that exact target interpretation and transport can be verified without a tree-DAG protocol.

## 4. Selected local and remote costs

Let `ell=log(2+M+L+J)`. Serialization/deserialization and byte comparison costs are additional when not shown explicitly. Blob lookup/reuse uses only the immediately preceding same-kind target for that conversation; it does not search all historical targets.

| Operation in B | Local work / application work | New logical metadata and useful target/record traffic per receiver |
|---|---|---|
| New external admission | O(N + b_m + ell); one additional O(N+ell) auto-ack if required. | O(v+mu+header) per event, plus b_m if record absent remotely. |
| Independent duplicate external admission | O(N+b_m+ell) with the pseudocode's explicit immutable-value equality check. Relying on A-03 instead of repeating that byte comparison permits O(N+ell) after decoding; this is not a synchronization-payload saving claim. | A new event O(v+mu+header); no new record download if cached. |
| Open | O(N+(t_open+1)*ell) to apply exact acknowledgement targets and log the event, plus O(t_open) enumeration/comparison. It includes already acknowledged targets. | Event O(v+mu+header); zero new target bytes when equal recent blob is cached; otherwise O(t_open*mu). |
| Close | O(N+ell), including event bookkeeping. | One small causal event; no active-state replication. |
| Single delete | O(N+ell). | One inline ID event. |
| Clear history | O(N+(t_clear+1)*ell), with target captured before removals. | Event plus O(t_clear*mu) for a new blob; empty clear is small. |
| Set / clear reminder | O(N+ell), including context copy, event bookkeeping and reminder-vector work. | One small causal event. |
| Apply remote event | O(N+(t+1)*ell) for target operations; O(N+ell) for admission after its record is available; optional auto-ack adds O(N+ell). | No new event unless auto-ack is generated. Receiving bytes and assembling blobs/records adds their byte cost. |
| Duplicate already incorporated event | O(1) prefix test after reading fixed header, plus reply framing; received bytes still cost bytes processed. | Re-send fixed APPLIED response, no new logical update. |
| Query conversation | O(V_c+B_vis,c) to traverse and copy complete output; O(1) cached unread/reminder. | No replicated update. |
| Query list | O(K) entries/output. | No replicated update. |

Chunk assembly using indexed arrays costs O(bytes) total plus O(number of chunks) bookkeeping per immutable object, excluding duplicates. Ordered-map access to objects adds logarithmic factors. A receiver can avoid scanning the whole historical log: it checks at most one head per remote origin. One fair readiness pass costs O(N^2) vector comparisons in the worst case; individual scheduled readiness checks cost O(N). Repeated unsuccessful checks under delay are workload/scheduler-dependent, not bounded solely by L.

For q repeated opens of a fixed t-member incoming-visible target, B uses one target blob of O(t*mu) and q event headers/contexts of O(q*(v+header)), rather than O(q*t*mu) target bytes. Local acknowledgement loops still visit t members each time. For growing targets of sizes 1,2,...,M with a new open each time, Q can be Theta(M^2); the recent-target cache does not provide structural sharing. C or D may be preferable in that workload. Explicitly measuring both patterns is required later.

## 5. Traffic, storage growth, and retained-state reconnection

Across all destinations, each event is generated once and usefully delivered N-1 times. Its vector cost alone is O(N^2*L*w). Each target blob is also usefully delivered at most N-1 times, since its creator's stream references it and destinations retain it. Each complete record is usefully fetched at most once per replica that lacks it. If m was initially supplied externally to a_m distinct replicas, useful record transfer is at most `(N-a_m)*b_m`. External deliveries are not synchronization traffic. Add framing, immutable object requests, acknowledgements, probes, and X_b explicitly.

Idle synchronized streams send nothing. A retained-state reconnection transfers missing own-origin event prefixes, previously uncached target blobs, and missing records. Lost application acknowledgements can cause stale-head retransmission, which is counted as retry overhead. No full-history rescan or resend is required by the protocol, although all history remains retained locally. Progress has no latency bound, and stop-and-wait can underuse high-latency links; pipelining is a future optimization requiring its own fairness and buffer proof.

Storage separates:

- complete visible records, B_vis;
- other complete records, including deleted, previously visible, and fetched-but-not-yet-accepted records;
- accepted/deleted/acknowledged ID sets and visible/query indexes, O(M*mu) after convergence;
- all event headers and causal vectors, E, including repeated admission/open/close events;
- immutable target arrays, Q_b, two N-entry reminder vectors per conversation, and peer/causal prefixes;
- partial object assemblies, fixed outgoing frames, queue cursors and bitmaps, Z.

Long partitions retain all unsynchronized events and records; no expiration or maximum-disconnection premise is used. No-op synchronization adds no logical metadata. Repeated local no-op management invocations do add events with causal identity. Duplicate transport packets add no permanent events or duplicate records.

Completed transport assemblies and outbound retry state are reclaimed under the precise conditions in D-04. Historical event logs, target blobs, message records and identity-level deletion evidence are not reclaimed in S2-r1. Safe deleted-payload removal could be added after proving that all replicas already incorporate an appropriate deletion, or after implementing a deletion-before-payloadless-admission protocol. Neither mechanism is silently assumed here. Even all-replica deletion knowledge does not permit forgetting which ID was deleted: future external redelivery is still allowed. A timeout cannot replace these conditions.

## 6. Selection boundaries and next evidence

B reduces repeated full-state payload transmission compared with A and has an explicit, finite local processing path for every operation. Exact target reuse addresses the unchanged-history opening workload, and one-fetch record caching addresses independent duplicate admission. Its greatest risks are storage growth under changing large targets, O(N) causal metadata per event, deleted-payload retention, and head-of-line latency. A has lower historical metadata; C reduces bulk-operation target bytes; D shares overlapping targets with less reconstruction. These alternatives are not rejected as infeasible.

The selected mathematical core and progress argument are stated in D-04. Stage 3 must check their implementation/refinement and all Stage 1 properties, including automatic acknowledgements, causal dependencies through other conversations, all-or-nothing target application, and per-update progress under continuous arrivals. Stage 4 should compare A and B under equivalent semantics and evaluate C/D-inspired improvements only with updated correctness evidence. No numerical performance improvement, full formal verification, or final acceptance is claimed in this initial selection.

## 7. Final continuation

Stage 3 supplied proofs and bounded checks with explicit omissions. Stage 4 retained B's event representation, causal transport and storage policy, and added two local exact caches to avoid repeated target capture/acknowledgement scans. See D-08 for before/after costs, measured workload limits, alternatives not pursued and the finite stopping budget. D-09 and D-10 are the current package-level limitations and requirement ledger. The preceding future-tense passages describe the initial selection, not outstanding Stage 4 deliverables.
