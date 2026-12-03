# D-08 — Efficiency analysis and final selection

The final candidate retains the causal-prefix state CRDT, exact observed targets, bounded patch journal, fixed-response synchronization and origin content pins. It adds compact wire layouts, request-relative patch vectors, adaptive bulk construction, absorbing compact tombstones and deletion notifications that use ordinary synchronization. Following AUD-001, it also combines adjacent empty journal certificates under exact causal endpoint equality. All changes are specified in [D-04](../stage_2/pseudocode.md), Section 11, and justified by [D-05](../stage_3/correctness_proof.md), P12–P13. There is no changed business requirement or additional environmental assumption. Section 8 records the audit correction, actual journal-selection workloads and final retention decision.

The final evidence inventory is [final_evidence.json](final_evidence.json), with a readable [regression summary](regression_summary.md). It validates 64 completed TLC runs: 29 positive exhaustive configurations, one seeded simulation, 21 detected deliberate faults and 13 reachability witnesses. All 52 previously submitted configurations were rerun; twelve audit/cache configurations were added. Current executable refinement checks also pass. Bounded checks support, rather than replace, the unbounded arguments in D-05. This revised candidate is submitted for re-audit, not declared accepted under Section 17.

## 1. Baselines, priorities and workloads

Correctness was established before optimization by the Stage 3 suite and P1–P11. The exact pre-optimization D-04 is archived as [baseline/algorithm_specification.md](baseline/algorithm_specification.md) and [baseline/pseudocode.md](baseline/pseudocode.md); its evidence index is [baseline/results_index.json](baseline/results_index.json). No optimization bypasses atomic publication, target preservation, prefix coverage or pin retention.

Four baselines separate algorithm effects from encoding effects:

| Name | Equivalent application semantics | Representation and transfer |
|---|---|---|
| A0, simple snapshots | All FR/SR semantics, including exact original targets and offline recovery | Prior full-header state, generic typed maps, point tree updates; every sync sends complete metadata. Bodies are still on demand. |
| B0, verified Stage 3 candidate | Same | Same state/codec/trees as A0, but bounded guarded patches with full metadata fallback. |
| A1, optimized snapshots | Same | Final tombstones, W1 checkpoint encoding and bulk construction, but every sync still sends complete metadata. |
| B1, final candidate | Same | Final representation, guarded patches with adaptive field encoding and request-relative vectors, checkpoint fallback, WAIT_SYNC content replies. |

A0 is a deliberately simple implementable reference, not an unnecessary full-body transfer strawman. A1 provides the fairer comparison after giving the snapshot alternative the same representation improvements. A centralized persistent message archive could simplify body placement and initialization sources, but A-13 supplies no such archive. Making ordinary local completion depend on its approval/order would violate DC-02/03 and offline completion. A stateless relay is compatible, changes transport placement, and does not remove the device preservation obligations or alter this comparison.

Priority order is safety/local availability first; routine sparse operation cost and traffic next; time and bytes to usable large-history initialization next; then bulk opening/clearing and long-term retained metadata. Guaranteed reclamation under absence remains mandatory at every priority. Representative workloads are:

* W1: growing histories, frequent opens with zero or few unread messages, large observed clears, repeated independent admission of the same ID, and both incoming/outgoing records in two or more conversations.
* W2: new-device histories of 10,000, 100,000 and 200,000 IDs, bounded recent bodies, then 50-record pages. A 64-conversation case tests count/byte-budget interaction. Random IDs test whether savings depend on repeated prefixes.
* W3: offline clears/acknowledgements/reminders, a missed journal interval, repeated returns, stale online reports, permanent absence, and a period with one available replica. Historical-origin counts 1, 4, 128 and 4,096 separate lifetime metadata from the current online cohort.
* W4: a history with 80% deleted IDs tests retained suppression versus reclaimable header/body information. Ongoing ordinary updates are part of the liveness models, not assumed to stop for a transfer.

These are workload dimensions, not newly imposed account limits. No pass/fail performance threshold or default cache/download setting is invented.

## 2. Parameters and accounting conventions

Let R be all replica identities known in the account's lifetime, A the currently available replicas, and A_report the currently reported-online identities. False reports can make A_report exceed A. K is the fixed conversation count. At a replica, N is retained admitted-ID count, H live history count, D=N-H deleted-ID count, H_c the live count in c, U_c its unread count, and r_c the number of setting origins represented for c. E is the number of accepted logical effects, including no-op and independent duplicate admissions. T is an operation's fixed target size, t the number of actually changed message entries, and g the changed reminder entries. Generally t is smaller than T for opening already-acknowledged history. Subscript s/r means source/receiver.

Let i be encoded message-ID/flag size, h a live header/hint/ID size, o an origin-ID size, and z=O(log(E+1)) counter bytes under bounded-size IDs; lengths of arbitrary IDs/order tokens/content remain explicit. M denotes actual encoded complete metadata bytes, d actual patch-field bytes, and v the bytes of a full sparse vector (O(R(o+z))). J and L are journal entry count and its charged logical-byte budget. Q counts active transfer/planner objects, W pending local/protocol work, and F pending page/initialization IDs. Let p be page slots, n_c configured initial candidate count, B_init configured initial distinct-record byte budget, C cache bytes, S_pin this device's retained origin-record bytes, S_result owned pending/completed result bytes, and S_live the account's distinct live complete-record bytes. w is maximum chunk payload; e is envelope/control size, including growing sequence/ID encodings.

Tree bounds count comparisons/node work; add the actual bytes inspected, encoded, decoded or durably written, and arbitrary-precision counter arithmetic. A map update also locates its conversation/origin: denote b=log(N+1)+log(K+1)+log(R+1). Logarithms below use a minimum of one where appropriate. Copying an immutable root is O(1); it is not a promise that retaining its reachable old nodes costs no space. Local garbage collection and FIFO journal eviction are amortized separately. The private builder can temporarily coexist with the old observable roots.

For body counts, N_cache, N_pin and N_result count keyed records in the cache, preservation pins and job-owned results; N_down counts distinct locally downloaded complete records, with S_down their distinct bytes. Sets can overlap physically, so count their union when reporting total resident bodies rather than summing shared blobs twice. Pointer/index overhead is O(N_cache+N_pin+N_result); record-byte storage is accounted separately above. Initial-download and page tables report both record counts and complete-record bytes. N_down need not equal H and never determines unread count.

Protocol, metadata and payload are separate. Full immutable message records are counted as payload, including their record headers; canonical headers, IDs, counters and status descriptions are metadata. Framing/control and device-service bytes are protocol. This convention avoids counting the same embedded record header twice. Retry bytes are reported separately from one successful unique transfer. Network wall-clock latency and total retry traffic have no finite worst-case bound under A-06/A-07.

## 3. Final computation costs

| Operation/path | Worst-case local work, excluding the explicitly added byte work | Important condition |
|---|---|---|
| Complete incoming/outgoing acceptance | O(b), plus record validation/persistence bytes | At most one newly live incoming ID needs automatic acknowledgement; duplicate independent admission advances V, not N. A deleted duplicate remains a tombstone. |
| Open c | O(log R + log K + min((U_c+1)b, N+U_c)) up to the constant-factor bulk threshold | Zero unread avoids scanning acknowledged history. The semantic target is still every known incoming ID. Bulk scans Msg once and replaces only c's unread root. |
| Close c | O(log R + log K) | No history scan, body fetch or remote receipt. |
| Delete one | O(b) plus local body availability lookup | Origin precondition includes complete local record and active conversation. |
| Clear c | O(log R + log K + min((H_c+1)b, N+H_c)) | Exact IDs retained in deletion facts. Bulk builds the flag target set in sorted order, without T separate log T insertions, and replaces c's live/unread roots. |
| Set reminder / clear reminder | O(log R+log K) / O((r_c+1)(log R+log K)) | r_c<=R; no message/body work. Two per-origin maxima replace repeated setting/clearing records. |
| Query c, p slots | O(log K+log(H_c+1)+p log(N+1)) plus returned record bytes | Ordered traversal is O(log H_c+p); current body/Msg lookups account for the extra logarithm. Query never waits for missing bodies. |
| Conversation list | O(K) ordered parallel traversal of summary roots | Includes all empty conversations, one atomic actor state. No history scan. |
| Apply small certified patch | O(R+(t+g+1)b) plus decoded bytes | Includes base guard/vector union, indices, and auto-ack on newly live active IDs. Patches do not re-evaluate origin preconditions. |
| Apply checkpoint, point path | O(R+(N_s+g+1)b) | Suitable for small incoming state. Received deletions are absorbing. |
| Apply checkpoint, bulk path | O(N_r+N_s+H' log(H'+1)+K+R+g(log R+log K)) | Ordered Msg merge/build is linear; derived history indices sort independent message-order keys. Large auto-ack uses another linear scan. H' is merged live count. |
| Patch planning | Captured J references, capped vector-comparison work, plus O(f log(f+1)) field aggregation for f selected field entries | Uncapped repeated scan would be O(J²R); budget exhaustion immediately selects the already frozen checkpoint. Encoding work remains finite and uncapped by this planner budget. |
| Encoding/decoding | O(actual input/output bytes), plus map ordering if inputs are not already ordered | Normative persistent maps provide sorted iteration. Python dictionaries in the prototype require sorting; measured times include it. PACK_FIELDS sizes both exact alternatives, at most a constant-factor extra traversal, then uses the smaller. |
| Cache lookup/eviction | O(log N) per lookup/update plus released bytes/local collection | Evictable cache excludes origin pins and job-owned results. Eviction changes no canonical state. |
| Cleanup | O(entries/references released + unreachable nodes/blobs collected) | Fair persistent cursors prevent starvation. No full log wait for offline receipts. An entry is journal-evicted at most once per insertion. |

The bulk decision is exactly `t>0 and t*max(1,ceil(log2(n+1))) >= n+t`. It compares message-map work, not measured machine seconds. It provides the indicated asymptotic choice within constants; it does not guarantee a faster wall time at every crossover. Creating K empty indices is restricted to first configuration installation. A normal update does not initialize all K roots again. For the O(K) list bound, iterate Config and the aligned per-conversation index maps together; K separate tree lookups are unnecessary.

Initialization processes a complete finite source metadata cut and joins any bootstrap state. It scans all N_s metadata entries, including tombstone IDs; W1 reduces bytes, not that fact. Building independently ordered live/unread indices takes O(H log H) comparisons in the worst case. Initial recent selection groups live entries in one pass or uses the built order indices, then visits at most sum_c min(n_c,H_c) candidate slots plus K. The fixed selection is at most B_init distinct complete-record bytes. Oversized candidates are skipped according to D-04; later deletion does not refill or reset the selection. Remote updates and new records can continue while this finite certificate completes.

A returning initialized device validates retained finite state and may rebuild indices: O(N+H log H+KR+K), plus validation of retained pin bytes if performed. It enables valid local operations without waiting for peers. The declared recovery milestone includes the first service response, not universal remote freshness. Subsequent reconciliation is a patch if coverage is available or a complete checkpoint otherwise. Offline original targets/causal prefixes are never replayed as commands. Page retrieval processes at most p fixed IDs, O(p b) local metadata/body work plus returned bytes per processing round; fair source probing can require multiple rounds.

## 4. Communication and retained-space costs

### 4.1 One logical synchronization and content request

A sync request sends the full requester vector: O(v) metadata. A B1 patch response contains sparse positive end increments E-B and sparse deficits E-S, plus the smaller field encoding and constant layout tags. Its metadata is O(d+v_inc+v_def); in the worst case this is still O(d+v). E includes requester-only prefixes; omitting deficits and equating E with the source cut is incorrect. A no-op response is small, but its request still scales with R. A fallback/A1 response sends M bytes of complete metadata, no implicit bodies.

For encoded response size x, successful response framing is O(ceil(x/w)*e+e); include the request and DONE/CANCEL/CLOSED/NOT_READY as actually sent. If packet j is sent a_j times, total bytes are sum_j a_j*len(packet_j). No finite bound on a_j follows from fairness. A-13 service requests/responses add their actual sizes S_req and S_resp per poll. Their wire codec is external and unspecified, so no fabricated numerical service-byte total is reported. A full device-list response can contain O(R) records; discovery queries continue even during quiescence.

Pages request p exact IDs and carry available complete records plus status descriptors. Preferred hints speed common placement but are not an exhaustive directory. A round can probe all A_report peers; with a correct stable cohort this is O(A*p*i) request/status metadata, plus possibly duplicate payloads from multiple holders. Retries and failed rounds remain unbounded. A deleted source sends WAIT_SYNC rather than another full checkpoint. That notification is not deletion evidence: the complete original bulk operation still arrives through normal synchronization. If the current sync cut predates deletion, another successful cut may be needed. The saving is an avoided duplicate metadata attachment, not free dissemination of deletion or a bounded response deadline.

For A stable available metadata-ready devices, one directed full sweep has A(A-1) sessions. A1 spends O(A²M) metadata, B1 commonly O(A²v) plus changed fields; both can retransmit the same effect on several links. Snapshot fallback can make B1 equal A1's metadata cost, plus its bounded planning overhead. Each fixed accepted effect still progresses under continuing updates. These are per-sweep comparisons, not assumptions of a globally synchronized round.

### 4.2 Persistent and transient storage

Canonical final metadata is O(Hh+D i+KR(o+z)+R(o+z)+K), with sparse maxima normally below the KR bound. Every admitted ID, ack/del fact and required origin prefix remains. Repeated opens/clears/duplicate admissions increase counter bit lengths, not an unbounded per-operation log. Live/unread indices add O(H+K) entries and reminder-origin membership adds O(KR). Persistent protocol watermarks cost O(R*(o+log(sequence+1))) for two fixed channels per ordered peer; per-request channel allocation is forbidden.

Local bodies comprise S_pin + C + S_result, not merely the configured cache. An externally accepting origin retains the complete live record until effective local deletion. Across devices, pin bytes are between S_live and sum_m externalAdmittingOrigins(m)*recordBytes(m), potentially O(R*S_live). Repeated deliveries to the same origin do not create more durable keyed instances. Pins may be inaccessible temporarily; A-09 controls retrieval availability. Deleted pins become reclaimable, with frozen transfers/results possibly retaining older bytes until their references close. There is no cryptographic or physical erasure claim.

The journal charges at most L serialized bytes plus entry overhead. A captured planner can retain another L; Q captures can retain O(QL). Frozen responses and staging add the sum of their finite encoded sizes, up to O(QM) for full checkpoints, plus body responses. Private bulk construction adds O(N+T) temporary entries; point construction creates O(t log N) changed paths while old roots may still be referenced. Pending work contributes W and owned records S_result; neither is bounded independently of user workload. Q depends on A_report and historical channels, not A alone.

Once reports for a persistently absent peer stabilize offline, its receipt-only response/chunk/root references are released by fair cleanup. The journal can be dropped independently of receipts, including with A=1. Canonical tombstones/prefixes, live pins and request watermarks remain for correctness, not solely to wait for that peer. Device churn therefore leaves O(R) identity/counter costs even after redundant retransmission data is reclaimed. CR-14 is a reclamation-progress condition, not an account-lifetime constant-space promise.

## 5. Implemented improvements and retention decisions

| Change | Dominant cost addressed and implementation | Correctness/evidence | Decision and trade-off |
|---|---|---|---|
| OPT-01: W1 checkpoint rows and adaptive field layout | Repeated field names, participants and ID prefixes; table-index Config/origins, front-code exact ID bytes, flag bits. Choose smaller tagged generic/front-coded Fields. | D-05 P12 inverse; OptimizationRows; 2,000 current core/patch round trips and malformed-input checks. | Retain. Random IDs save less; arbitrary tokens still use exact encoding. Exact size selection adds local work. |
| OPT-02: request-relative vectors | Avoid retransmitting the full request base twice in a common small patch. Store E-B and E-S, decode against the immutable matching request B. | OptimizationVectors; DropBase control; current checks include requester-only prefixes and a receiver advanced since its request. | Retain. Request and worst-case source deficits remain O(R); the request must stay retained until closure. |
| OPT-03: adaptive bulk construction and index handling | Repeated tree paths during large clear/open/initial merge; sorted merge/build, one-conversation root replacement, changed-pair auto closure, no repeated K-root initialization. | OptimizationBulk; DropUntouched control; 6,000 tree equivalences; Stage 3 semantic regressions unchanged. | Retain. O(N) temporary nodes/scan for bulk; sparse path remains. Arbitrary message-order sorting still costs O(H log H). |
| OPT-04: WAIT_SYNC | Full metadata copied into deletion-related content replies even though ordinary sync already transfers it. | NotificationProgress, TrustNotice and NoSync controls; P12 plus existing transport/init progress proofs. | Retain. Slot remains pending until ordinary complete incorporation; can add one or more synchronization attempts. |
| OPT-05: absorbing ID/ack tombstones | Deleted headers/hints consume long-term space but cannot affect any future valid live target/query. | P12 quotient homomorphism; OptimizationTombstones; ReviveDead control; 729 executable algebra cases. | Retain. Exact ID, ack/del and causal information remain. Frozen older roots may delay physical savings. |

PERF-01 was a rejected intermediate implementation, not a semantic change. Always front-coding flag-only Fields enlarged the 100,000 random-ID clear from 1,700,401 to 2,038,160 bytes, and the acknowledgement template from 3,799 to 4,340. The final tagged exact-size choice selects generic Fields for these cases: 1,700,095 and 3,493 bytes respectively, including the request-relative vector saving. The former measurements are retained as evidence of the rejection. [final_field_metrics_02.json](results/final_field_metrics_02.json) supersedes all earlier patch-field size claims. The final decoder round-trip tests were rerun after this repair.

## 6. Measurements and reproduction

Measurements use the Python standard library prototype, Python 3.13.17, Windows 11 build 26300, an Intel64 Family 6 Model 204 processor and 8 logical CPUs. [evaluation_02.json](results/evaluation_02.json) records environment, commands, source hashes, all repetitions and exact byte counts. In-memory tree/codec measurements exclude disk durability, real service/network delays, and production concurrency. OS/background work was not controlled; CPU and wall times are both recorded, with visible variation. Warmup is excluded; each main kernel has three measured repetitions. CPU zeros on submillisecond operations are timer-resolution limits, not zero computation. No statistical confidence interval or universal speedup is claimed.

Fixtures have K=2, R=4 unless stated, 1,024-byte message content, stable nonconsecutive order tokens, and both directions. IDs normally share a text prefix; a separate deterministic workload uses 96 random bits plus a unique suffix. These are representation/tree workload templates, not a generator of complete causal event histories. In particular counter/flag templates used to size patches are not evidence that arbitrary flag combinations are valid business operations. Semantic execution evidence comes from the TLA models and D-05. Python maps also use a narrower practical ID domain than the normative canonical-byte keyed maps; the reference is not a complete production implementation for every possible typed ID.

### 6.1 Exact bytes and large clear computation

| N | A0/B0 checkpoint metadata bytes | A1/B1 checkpoint metadata bytes | B0 clear patch bytes | Final B1 clear patch bytes | Point / adaptive clear CPU median, seconds |
|---:|---:|---:|---:|---:|---:|
| 10,000 | 1,922,808 | 220,479 | 155,388 | 66,180 | 0.140625 / 0.031250 |
| 100,000 | 19,232,817 | 2,210,483 | 1,550,401 | 661,180 | 1.843750 / 0.312500 |
| 200,000 | 38,542,791 | 4,498,232 | 3,100,401 | 1,322,291 | 3.203125 / 0.718750 |

Clear targets are N/2 in one conversation. Tree times measure the metadata-map update kernel, not the entire actor operation or durability. At 100,000 IDs the checkpoint byte reduction is about 88.5%; the measured clear CPU ratio is about 5.9, limited to this kernel/workload. The sparse one-entry path stays point-based. Its wall medians at N=100,000 were about 0.120 ms point and 0.091 ms adaptive; both CPU medians rounded to zero, so these noisy values establish no meaningful speed difference.

At N=100,000, a 100-acknowledgement-flag template is 3,499 bytes in B0 and 1,403 in final B1; a causal no-new-field template is 399 versus 42. A1 would send its 2,210,483-byte checkpoint for either synchronization. Both alternatives still send the same full requester vector, 99 bytes in this fixture, and framing. B1 is therefore favored for ordinary covered updates even after A1 receives all checkpoint optimizations. If journal coverage is missing, B1 sends that same complete checkpoint.

With random IDs, checkpoint metadata is 19,832,817 versus 4,950,155 bytes: about 75% reduction, less than the shared-prefix case. Final random-ID clear/ack template sizes above show why the adaptive choice is needed. With N=10,000 and K=64, checkpoint bytes are 1,926,776 versus 224,447. A 65,536-byte initial budget admits 59 records totaling 64,850 bytes, so the total budget can bind before per-conversation count limits.

For N=100,000 with 80% deleted, generic serialized canonical state decreases from 19,232,684 to 8,726,992 bytes after absorbing header/hint removal (about 54.6%). W1 checkpoint size is 1,171,455 bytes. This measures serialized metadata, not allocator RSS; all 100,000 IDs remain. Only live records require origin preservation. Clearing the remaining 10,000 messages in one conversation gives CPU medians 0.343750/0.328125 seconds, close enough that a universal large speedup would be misleading.

### 6.2 Usable initialization and pages

[initialization_pipeline_01.json](results/initialization_pipeline_01.json) measures a receiver pipeline: decode/unpack the already received complete metadata, build Msg and independently ordered live/unread indices, choose recent records, materialize/decode the selected complete records from an accessible fixture source, and mark the no-active-conversation instance usable. It asserts equal resulting state/selection/records for before/after paths. It uses one warmup and two timed repetitions, not a network experiment.

| N | Receiver wall median before / after, seconds | Receiver CPU median before / after, seconds | Selected initial bodies | Selected complete-record bytes |
|---:|---:|---:|---:|---:|
| 10,000 | 0.677 / 0.143 | 0.570 / 0.141 | 40 | 43,968 |
| 100,000 | 15.727 / 5.126 | 14.070 / 4.344 | 40 | 43,968 |
| 200,000 | 30.222 / 10.218 | 25.734 / 8.727 | 40 | 44,016 |

The example uses n_c=20 and B_init=65,536, not product defaults. Source checkpoint encoding, device discovery, transfer scheduling/retries, storage persistence and user-device performance are excluded from these receiver times. Metadata bytes are the complete checkpoint column above; body selection is bounded even though metadata processing scales with history. The earlier `local_first_use_kernels` sums in evaluation_02 omit some index work and are diagnostic only; this full receiver pipeline is the first-use computation evidence. Its selection groups by conversation in one pass; the separate small microbenchmark's K repeated scans are not the normative large-K algorithm.

A theoretical lossless 20 Mbit/s link needs about 7.71 seconds to serialize 19,232,817+43,968 bytes versus 0.902 seconds for 2,210,483+43,968 bytes, before framing, RTTs, source encoding and receiver work. The 50 ms RTT field in the raw evaluator is an illustrative parameter, not measured latency. Real A-06 executions admit arbitrary delays; none of these numbers is an end-to-end SLA.

A subsequent 50-record fixture page contains 54,910 complete-record bytes (54,912 for the simple encoded record array), independent of total history N. Requests/statuses/transport framing are additional. For a 50-ID deleted-page notification, the old reply with a 100,000-ID metadata attachment is 19,234,832 bytes; final WAIT_SYNC reply is 2,212. Normal synchronization still owes deletion evidence. The initial count/byte bounds apply to selected distinct records, not retransmitted wire bytes.

### 6.3 Retries, recovery and historical replicas

At N=100,000 and w=16,384, the synthetic framing function records B0/A0 checkpoint metadata 19,232,817 plus 49,266 protocol bytes in 1,174 chunks. W1 uses 2,210,483 plus 5,628 protocol bytes in 135 chunks: 2,216,111 response/control bytes for one complete transmission. The requester vector (99 bytes), its surrounding request envelope, and external service traffic are separate. Sending each counted response/control packet three times yields 6,648,333 bytes, of which 4,432,222 are repetitions. This is exact accounting for the retained synthetic envelope fixture, not a simulated packet-loss distribution or an upper bound. Other actual ID/control lengths change framing.

| Historical R, available A=1 | Full request-vector bytes in fixture | B0 no-op response | Final B1 no-op response | Request + response before / after, excluding framing |
|---:|---:|---:|---:|---:|
| 1 | 32 | 198 | 42 | 230 / 74 |
| 4 | 95 | 387 | 42 | 482 / 137 |
| 128 | 2,700 | 8,202 | 42 | 10,902 / 2,742 |
| 4,096 | 86,028 | 258,186 | 42 | 344,214 / 86,070 |

The request sizes and B0 values are measured in evaluation_02. Final 42-byte no-op responses follow the same current encoded empty-field/vector layout checked in final_field_metrics_02 (the old 40-byte layout lacked the final field tag). These are potential sessions to a returning peer, not actual self-synchronization when A=1. With no peer there is local work/service polling but no device-to-device data session.

For ten returns with missing journal coverage at a fixed 100,000-ID cut, the theoretical sum is ten complete metadata responses: 22,104,830 W1 metadata bytes, plus request/framing/retries, and zero compulsory old body bytes. Covered unchanged-state returns can use the small response plus their full vector. If history grows, sum the actual captured M_j rather than multiplying a fixed size. Offline clears survive old-journal reclamation because canonical per-ID facts and V remain; a peer's M6 outside an old clear target is unaffected. Stale online reports can retain Q buffers temporarily, then A-13 and fair cleanup release the absent peer's redundant state. The temporal transfer/absence checks exercise these cases; no benchmark assumes a timeout proves death.

### 6.4 Reproduction and source correspondence

From the repository root, with fresh labels:

```powershell
$py = 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe'
& $py -B workspace/stage_4/evaluate.py --label reproduce_evaluation --checks --measure --cases 2000 --repetitions 3
& $py -B workspace/stage_4/initialization_benchmark.py --label reproduce_initialization --repetitions 2
& $py -B workspace/stage_4/validate_evidence.py
& $py -B workspace/stage_4/validate_package.py
```

The current evaluator produces final adaptive field sizes. Exact earlier v02 sources are in [baseline/evaluation_v02](baseline/evaluation_v02/evaluate.py); executing that evaluator there with a fresh label reproduces the earlier unconditional field-encoding experiment. Executing its adjacent initialization_benchmark.py reproduces the archived pipeline. The validator compares ASTs and establishes that only `pack_fields` and `unpack_fields` changed between archived and current kernels: all measured checkpoint/tree/initialization functions are identical. Earlier patch-field measurements are superseded; final_field_metrics records the exact current command/source hashes. Repeat the byte-only entry point with `final_field_metrics.py --label reproduce_fields`; it refuses to overwrite an existing label. The first byte-only script/result used a different 100-ID acknowledgement template and is superseded by the same-template `_02` result; its source is archived as baseline/final_field_metrics_v01.py. Never delete saved evidence merely to reuse a label.

Every TLC manifest supplies its absolute Java command, configuration, working directory, input hashes and raw output/trace. The Stage 3 suite reproduction loop is in D-07; use a fresh prefix. For Stage 4 configurations:

```powershell
$py = 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe'
$suite = Get-Content workspace/stage_4/optimization_suite.json -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($case in $suite) {
    $label = 'reproduce_' + $case.label
    & $py -B workspace/stage_3/run_verification.py $case.module $case.config $label --workspace workspace/stage_4
    $r = Get-Content "workspace/stage_4/results/$label.json" -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($r.returncode -ne $case.expected_exit) { throw "Unexpected TLC result: $label" }
}
```

## 7. Reverification and remaining bottleneck decisions

OptimizationRefinement checks four exhaustive finite value spaces: vectors (2 origins, counters 0..2, 196 states); exact-prefix rows (4 possible IDs, all subsets and 4 flag values, 4,096 states); two-way merge (3 keys, four flags plus absence in both maps, 15,625 states); tombstone quotient laws (9 possible entries for each of three operands, 729 states). These are depth-one exhaustive algebra checks, not temporal communication models. Each deliberate corresponding mutation produces an invariant counterexample. The general inverses/induction/homomorphism are proved in P12; executable checks exercise the concrete byte/tree code beyond those tiny universes.

NotificationProgress has 12 states and checks a pending ID while a complete two-ID deletion is synchronized atomically, with continuing noise. Weak fairness of Sync/Resolve represents existing ordinary dissemination and local work; it is not an extra service promise. Treating notice as partial deletion fails safety, and removing synchronization fails liveness with a retained cycle. Main/Initialization/FixedTransfer models supply the omitted content, actor and network behaviors. All 41 established Stage 3 configurations were rerun as `final4_*`; their unchanged business projection still matches W1/bulk/tombstone refinements through P12. Retained coverage includes three replicas, two conversations, both directions, auto-acks, undownloaded targets, joins/returns, stale reports, deletion/download races, cleanup and negative controls. No property was weakened or fairness strengthened to obtain a pass.

The current Python checks use seed 20261204, 2,000 cases: 2,000 core and 2,000 patch round trips, 4,000 content round trips (including baseline compatibility), 6,000 tree equivalences, five rejected malformed encodings, 2,001 continuation checks, and 729 tombstone algebra cases. They pass in [final_checks_03.json](results/final_checks_03.json). These are deterministic generated tests, not exhaustive unbounded proofs or a Hypothesis run. Complete source/dependency/hash matching is enforced by validate_evidence.py.

Major retained costs have substantive alternatives:

* **Exact target/deletion metadata:** interval/high-watermark clearing would wrongly delete an unseen older-order message. Dropping ID tombstones would allow delayed acceptance/return to resurrect it. Content-addressed immutable target-set DAGs can make origin clear cheap and share whole sets; however exact unread counts and live membership across overlapping/concurrent arbitrary sets require normalization/intersection work or growing expression graphs. With this workload's frequent queries/opens and arbitrary external IDs, B1 chooses bounded-depth indexed membership and eager normalization. A DAG design is preferable for huge rarely queried clears with high structural sharing; it does not justify claiming an information-theoretic linear-time lower bound for every correct design. Lossless ID compression and bulk traversal address the current bottleneck without postponing exactness.
* **Full metadata initialization/fallback:** lazy body history is already achieved. A lazy metadata tree with exact aggregate counts and set-operation support could improve first use if it supplies sufficient local summaries for every later offline management operation. Fetching a missing target subtree at clear/open would violate FR-09; retaining opaque expressions locally shifts cost to later exact queries/merges and causal proof data. B1 pays the explicit metadata scan for independent predictable operations. Merkle range reconciliation could reduce fallback when histories mostly overlap, at the cost of more rounds/control and exact equality certificates; hashes cannot be assumed collision-free. It is preferable for very large stable metadata with frequent journal misses. Here a bounded journal, compact checkpoints and linear Msg merge already optimize the dominant covered routine path and measured joins; no claim that fallback is universally optimal is made.
* **Lifetime R and topology:** expiring absent origin prefixes, cancellation maxima or request identities is unsafe under unlimited return/delayed replay. Hierarchical causal summaries/peer trees can reduce common messages, but without stable membership require repair/discovery and still retain recoverable historical distinctions. A sparse rotating peer schedule can reduce each round's links while increasing propagation latency; correct fair mixing is feasible and preferable for very large A. B1 keeps direct per-peer fairness for the targeted small-device account, with quadratic per-sweep cost explicitly exposed. Request-relative encoding mitigates common replies, not the remaining O(R) request. This selection rests on cohort/workload and traffic/latency trade-offs, not proof difficulty alone.
* **Pinned bodies and retrieval placement:** durable custody transfer can remove redundant origin pins after a recipient has durably accepted custody and retains it across absence; a full holder directory costs O(NR) in the worst case and creates churn traffic. A smaller holder scheme can worsen source availability when custodians are absent. B1 retains simple origin obligations plus a single preferred hint and fair fallback probes. This is attractive when each message is externally admitted on few devices; custody transfer is preferable when many devices receive every large body. Cache limits cannot safely cap S_pin under the present preservation requirement.
* **Publication memory/latency:** full bulk construction reduces CPU paths but duplicates O(N) nodes and can hold a local actor for finite substantial work. Incremental private preparation with version checks can reduce pauses, yet repeated interference can cause rework; persistent immutable preparation plus one commit already preserves observable atomicity. No latency threshold is promised. Journal/captured-root budgets and fair release prevent receipt-only retention, but do not bound arbitrary user backlog or history size.

These decisions retain the verified design with quantified costs and explicit workload limits, subject to the AUD-001 correction below. D-09 separates these accepted trade-offs from mandatory unfinished work; D-10 maps every requirement to the current evidence.

## 8. AUD-001 — adjacent-empty journal composition and actual fallback evaluation

### 8.1 Finding, adopted rule and cost correction

The independent audit found a material performance/evaluation omission, not a semantic counterexample. The earlier 42-byte no-field comparison assumed a retained applicable certificate. Repeated already-read opens/closes still create distinct accepted dots and, with one full-base/full-end journal entry per event, can evict the first required certificate. Send-time aggregation cannot recover an evicted prerequisite; the correct planner then sends full-history metadata solely because redundant empty-field events filled the cache. The finding is accepted. Increasing L alone merely moves that boundary.

The adopted OPT-06 rule replaces only a current tail `(B,E,empty)` and incoming `(E,F,empty)` with a fresh immutable `(B,F,empty)`. Both six-collection Fields values must be empty and endpoint vectors exactly equal. No logical invocation, dot, target, causal relation or current account field is removed. Composition happens after canonical publication; existing captured plans/encoded responses retain their original immutable objects. P13 proves the original universal guarded-certificate contract and the budget/capture invariants. The proof also explains why nonempty effects and an unmatched vector gap cannot simply be discarded.

Journal charges are now fully specified as the exact generic typed encoding `["J1",B,E,Fields]`, including a 6-byte fixed envelope. The same charge is used for the before/after policies. This removes the audit's favorable-to-baseline zero-envelope lower bound and the former unspecified constant. Try composition before rejecting a standalone oversized p; its earlier combined base can make it fit. Do not remove the old tail if the candidate fails to fit. Release only journal-owned references, accounting for independent captured-root ownership as before.

The Section 3 operation bounds describe core/index work. Add at most O(R) exact endpoint-comparison work when both candidate field collections are empty and their roots differ; identical immutable roots give O(1). In uninterrupted consecutive local empty operations, the prior end is exactly the published V used by the next operation's base, so this fast path applies. Constructing a combined immutable entry and charging cached encoded sizes take O(1) reference work, plus FIFO evictions if needed. The Python reference explicitly encodes vectors for sizing instead of using tree aggregates; its byte results are not CPU measurements. Nonempty fields stop the attempt with constant-time size checks. The logical L budget and O(QL) captured-root bound remain; physical reclamation can await an old capture's closure.

If k consecutive compatible empty certificates formerly cost about k*(2v+field-envelope), the current journal needs one earlier base/later end certificate of O(v) bytes, with growing counter lengths still counted. J and planner scan work can therefore fall substantially. Neither worst-case O(R) vectors nor checkpoint fallback for arbitrary misses disappear. The ordinary checkpoint, page, initialization and byte-codec results in Sections 3–7 remain applicable because their code/functions are unchanged. Their conditional successful-patch templates are now supplemented, not retroactively reinterpreted, by actual journal/cache/planner executions.

### 8.2 Reachable histories and exact results

[verify_journal.py](verify_journal.py) builds a reachable common cut: each historical origin externally admits its assigned immutable messages; all admission cuts are joined; origin zero opens/closes both conversations so every incoming ID is acknowledged; the requester incorporates this complete metadata cut. Pins remain at their admitting origins. The optional journal begins empty after this shared cut. Subsequent source/remote operations use their actual original vectors, and the requester misses their updates until the measured return. Both policies get identical effects, fixed request, byte budget, planner budget and W1 codec.

The reference [journal_coalescing.py](journal_coalescing.py) implements immutable certificates, exact FIFO/tail budget accounting, guarded original-FIFO-order planning, sparse field aggregation and frozen checkpoint fallback. Therefore these results measure selected replies after a workload; they do not simply serialize a manually supplied successful patch. Configured limits are experimental, not proposed defaults. One source is available for the return; historical origins may have participated earlier. Payload, framing, retries, service traffic and latency are unchanged/excluded from these metadata-response comparisons; request-vector bytes are reported separately.

| History N / historical R | Missed workload | L bytes | Entries before / after | Response metadata before / after | Final journal bytes |
|---|---|---:|---:|---:|---:|
| 10,000 / 4 | 256 read OPEN/CLOSE cycles; 512 empty effects | 65,536 | 278 / 1 | 220,479 checkpoint / 43 patch | 235 |
| 100,000 / 4 | Same 512 effects | 65,536 | 269 / 1 | 2,210,483 checkpoint / 43 patch | 243 |
| 100,000 / 128 | Same 512 effects | 1,048,576 | 192 / 1 | 2,213,581 checkpoint / 43 patch | 5,445 |
| 100,000 / 4 | 512 independent repeated admissions of already-known records | 65,536 | 269 / 1 | 2,210,483 checkpoint / 43 patch | 243 |
| 100,000 / 4 | 512 empty open/close effects plus 16 nonempty reminder set/clear effects | 65,536 | 267 / 24 | 2,210,503 checkpoint / 129 patch | 6,520 |
| 10,000 / 4 | 512 local empty effects plus 8 concurrent remote empty effects | 65,536 | 278 / 16 | 220,479 checkpoint / 63 patch | 3,760 |
| 10,000 / 4 | 512 local empty, 16 nonempty reminder and 8 remote empty effects | 65,536 | 277 / 32 | 220,497 checkpoint / 147 patch | 8,192 |
| 10,000 / 4 | 256 valid reminder set/clear pairs; all 512 effects nonempty | 65,536 | 236 / 236 | 220,497 checkpoint / 220,497 checkpoint | 65,372 |

The first three request-vector metadata sizes remain 95, 99 and 2,700 bytes. The first two patch results are 43 rather than the earlier 42-byte single-effect template because the accumulated counter increment has a larger encoding. In the mixed-reminder case the planner selects 24 entries and performs 48 guard comparisons instead of finding a missing prerequisite after 267 rejected guards. In the combined remote/reminder case, exact nonadjacency blocks seven combinations and nonempty fields block 24; no unmatched gap is inferred. All needed retained certificates still form a guarded plan. The last row is an important limit: the narrow policy preserves the original fallback behavior for nonempty-only workloads instead of claiming an unconditional small reply.

Full counters, selected-entry/guard work, eviction/combination counts and byte results are in [aud001_journal_01.json](results/aud001_journal_01.json). There are 512 distinct accepted source effects in a read-cycle row even though only one cache certificate remains. Independent duplicate admissions also preserve separate identities; the selected records already have the source's minimum hint and durable pin, so repeating them adds no new message field. Reminder pairs are on the other conversation and respect inactive/active preconditions. Remote opens/closes use their own retained cut, producing genuine unmatched/concurrent vector endpoints. These histories therefore cover the audit's routine/disconnection case and mixed-field/remote interactions under equivalent semantics.

### 8.3 Why composition stays restricted

Arbitrary adjacent nonempty certificates can also be composed with a proper union of fields, but doing so unconditionally trades away efficient later incremental requests. A requester that already covers most of a large composed interval would still receive all its joined fields under the current planner. Smaller journal/scan work can then mean much larger ordinary update traffic. The restriction to empty fields obtains the cache-coverage benefit without sending additional old field data.

[journal_tradeoffs.py](journal_tradeoffs.py) compares this alternative on another reachable history: 100 new incoming records accepted after a common 100-ID cut, with the returning requester already covering the first 99. Both policies fit the same 65,536-byte budget. The retained narrow policy stores 100 entries (37,603 charged bytes), selects the final one after 200 guard comparisons, and sends 133 bytes. Broad nonempty composition stores one 15,128-byte certificate and needs two guard comparisons but sends 7,765 bytes containing all 100 headers. Both replies are applied to the same requester state and checked against the same final canonical source state. [aud001_tradeoffs_02.json](results/aud001_tradeoffs_02.json) retains exact commands/source hashes and results.

Selective nonempty composition, per-interval indexes or a second hierarchical journal could help frequent nonempty reminder churn or long missed histories, but require a selection policy balancing fine-grained incremental traffic, lookup work and coarse eviction. The explicit trade-off above favors the narrow transformation for the selected routine sparse-update priority; this is a measured byte/work rationale, not a rejection for proof difficulty. The nonempty-only fallback remains disclosed. Increasing L, Merkle reconciliation and the earlier alternatives remain workload-dependent options, not prerequisites to closing the avoidable empty-effect issue.

### 8.4 Reverification, correspondence and reproduction

All 52 prior final TLC configurations were rerun with an `aud001_` label prefix, including their negative controls, witnesses and the seeded simulation. Business-state transitions, pin placement, codec/tree kernels, fixed-response transport and page semantics are unchanged; P13 supplies the new journal-to-P5 refinement. Twelve added configurations provide these checks:

| Model/configuration family | Bounds and checked obligations | Completed result |
|---|---|---|
| Imported AuditCoalesce | 2 origins, 2 monotone facts, 2 accepted effects; arbitrary target subsets, remote entries/checkpoints, journal discard, composition and frozen plans; Safety/Terminates | 229,954 distinct states, positive exhaustive |
| Imported AuditCoalesceSeeded | Shared reachable nonempty baseline plus 2 further effects; redundant targets and remote interleavings; same safety/temporal obligations | 302,842 states, positive exhaustive |
| Audit coalescing fault/witness | Wrongly drop nonempty fields / reach a genuinely combined certificate from the seeded cut | Expected invariant traces, 1,386 / 151 states |
| JournalCacheSmall / JournalCache | Exact ordered tail/fit/evict/capture rule; 2 vector origins with components 0..1; empty/nonempty fields; budgets {0,14,16,30} in abstract size units; 2 then 3 insertions | 312 / 1,062 states, positive exhaustive |
| JournalCache three faults/witness | Ignore budget, mutate frozen capture, omit exact adjacency; witness fitting combination with an oversized standalone p | Expected invariant traces, 5 / 117 / 31 / 44 states |
| Imported AuditLifecycle and fault | Scripted 3-replica partial retrieval, offline clear, cleanup, return, switch/auto-ack; wrong final body filter | Positive 24 states; expected fault at 22 states |

The algebra model composes any stored matching pair and so overapproximates the implementation's tail-only choice; the ordered cache model checks that choice and its resource rules. Its small vector/field size function abstracts byte counts; it is not asserted to be the actual UTF-8 codec. Exact byte accounting is checked by the executable reference. Captures have independent immutable snapshots in all three mechanisms. The imported lifecycle test adds useful audit coverage while remaining explicitly scripted. All models/configs/results are retained in the stage directories; reproduction does not require running or modifying the read-only audit files.

The current generated journal test uses seed 20261205, 2,000 cases and 120,000 actions: 51,650 local effects, 7,735 remote certificate incorporations, 16,993 checkpoints, 17,144 captures and 12,816 delayed frozen-plan completions. It checks an independent original-event fact/prefix oracle after every action. It exercises 18,424 combinations, 12,922 evictions, 9,576 oversize rejections, 13,248 nonempty barriers and 9,658 nonadjacent barriers. Fourteen focused checks cover all six nonempty field families, zero/exact-fit budgets, counter-size growth, FIFO eviction, duplicate empty certificates and combining before standalone oversize rejection. These are generated tests of the generic monotone-fact patch refinement, not a replacement for chat semantics in the TLA core/lifecycle models.

From the repository root:

```powershell
$py = 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe'
& $py -B workspace/stage_4/verify_journal.py --label reproduce_journal --cases 2000 --seed 20261205
& $py -B workspace/stage_4/journal_tradeoffs.py --label reproduce_tradeoffs
$suite = Get-Content workspace/stage_4/revision_suite.json -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($case in $suite) {
    $label = 'reproduce_' + $case.label
    $extra = @($case.options)
    & $py -B workspace/stage_3/run_verification.py $case.module $case.config $label --workspace ('workspace/' + $case.stage) @extra
    $r = Get-Content ('workspace/' + $case.stage + '/results/' + $label + '.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($r.returncode -ne $case.expected_exit) { throw ('Unexpected TLC result: ' + $label) }
}
& $py -B workspace/stage_4/validate_package.py
```

The final validator checks transitive local TLA imports, exact commands/results/traces and current source hashes. Pre-audit D-04/D-08 and its 52-run index are preserved under [baseline/pre_aud001](baseline/pre_aud001/final_evidence.json). The audit report's raw findings remain read-only. The old successful measurements retain their stated scope; new journal/cost results close AUD-001 and correct the previously missing fallback evaluation. No mandatory property was weakened or fairness assumption strengthened. OPT-06 is retained, and the revised complete package is ready for re-audit.
