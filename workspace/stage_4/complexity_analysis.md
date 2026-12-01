# D-08 — Final Complexity and Optimization Evaluation

Final proposed design: **S4-r1** in `../stage_2/algorithm_specification.md` and `pseudocode.md`. The verified S2-r1 baseline is preserved in `baseline/`. S4-r1 retains its causal operation deltas, exact immutable targets, message-ID deletion, record custody and synchronization protocol. It adds local membership generations and acknowledgement-target coverage markers. No event, business effect or environmental assumption changes.

## 1. Baseline, priorities, and finite evaluation budget

Before optimization, D-05 L-01–L-17 established the design-level safety, local completion and progress arguments; D-07 supplied completed bounded safety/liveness checks, four scenario regressions and negative controls. DC-01–DC-05 were checked individually. The documented omissions—concrete frame/queue/index implementation refinement and the larger incomplete state search—are not silently treated as completed checks. They remain disclosed in D-09. There was no known baseline algorithm violation to optimize around.

The comparison has two baselines: **S2-r1** for the local optimization, and **candidate A's full-state monotone snapshots** for communication/storage trade-offs. D-03 gives four feasible candidates. Correctness/local availability come first, then growing-history synchronization traffic, frequent opening/clearing, duplicate admission and retained-state reconnection. A speed improvement is an objective, not an acceptance threshold.

Declared budget: examine at most **three proposals**, implement one if justified, use **60 seconds and 1 GiB heap per new TLC check**, and fixed local tests of 12 seeds times 2,000 operations plus nine microbenchmark cases with five samples per variant, within a 60-second local evaluation ceiling. The local evaluation completed in 2.715 s. Rechecks and model-authoring repairs remained within those per-run limits. No large-bound search was silently extended.

## 2. Parameters and cost model

| Parameter | Meaning |
|---|---|
| N, K | Fixed replicas and specified conversations. |
| M, M_c, V_c, I_c | Distinct admitted message IDs, including deleted IDs; per-conversation admitted, visible and incoming-visible counts. |
| B, B_vis, b_m | Bytes of all retained distinct complete records; visible-record bytes; one record's bytes. |
| L, L_a | Accepted logical events including empty operations, closes and automatic acknowledgements; independent admission-event count separately. L_a may exceed M arbitrarily. |
| t_o, t_d | Exact originating open target I_c and clear target V_c; t denotes a generic target size. |
| w, mu, e | Counter encoding size, identifier size, and one event's encoded metadata size. `e=O(N*w+mu+header)`. Counters cannot wrap; w grows with represented values. |
| E, J, Q, Q_b | Retained event bytes; distinct immutable target blobs; total target-member occurrences in those blobs; their encoded bytes. |
| Z, W | Transient transport/assembly/queue bytes and pending delivery work. W must be expressed in events/objects/chunks for a concrete measurement. |
| DeltaL, DeltaQ_b, DeltaB | Missing event count, target bytes and full-record bytes at a reconnecting retained-state receiver. |
| X_b, f, F | Actual extra wire bytes from retransmission/duplicates/probes, fixed chunk limit, and useful frame count. |
| ell | `log(2+M+L+J+K)`, a conservative ordered-map/index comparison bound. |

Tables count exact-set/tree operations with unit key comparisons and explicit vector scans. Bit/byte comparison, integer arithmetic and serialization costs must be added for variable-size values. A public conversation-ID lookup can add O(log K); dense configured handles allow constant-time array access thereafter. The stated ell absorbs dictionary lookups. No worst-case constant-time hash lookup is assumed for the normative design. The Python experiment uses Python containers and sorting and is explicitly a component microbenchmark, not the normative balanced-index implementation.

## 3. Local operations, queries, and remote incorporation

| Operation | Worst-case local/application work in S4-r1 | Useful special case / S2-r1 comparison |
|---|---|---|
| New Receive/Send/optional outgoing admission | O(N+b_m+ell), plus O(N+ell) for a required generated AUTO_ACK | Full record materialization is charged. Membership changes add only constant-many generation increments. |
| Independent duplicate external admission | O(N+b_m+ell) with explicit immutable-value equality check | A fresh causal event remains required by this design, but no duplicate message instance or stored payload copy. Under A-03, an implementation may avoid repeating a full equality scan after decoding; this is not assumed in the table. |
| Open | O(N+(t_o+1)*ell) on a new or uncertified target, plus target enumeration/byte comparison | With unchanged incoming-visible generation and retained coverage marker: **O(N+ell)** instead of S2-r1's target enumeration and O(t_o*ell) acknowledgement loop. The event/context is still created. |
| Close | O(N+ell) | Account projection unchanged; local activity and fresh neutral event still recorded. |
| Delete one | O(N+ell) | Incoming deletion updates two generations; outgoing deletion only visibleVersion. |
| Clear history | O(N+(t_d+1)*ell) | Original exact target capture and all member removals remain necessary in this representation. Repeated empty clears are small. No asymptotic large-clear improvement is claimed. |
| Set/Clear reminder | O(N+ell) | Context creation, vector maxima/predicate and log insertion; no message traversal. |
| Remote first ADMIT | O(N+ell) after its record is available, plus optional O(N+ell) auto-ack | Receiving/decoding/storing the complete record adds O(b_m). |
| Remote OPEN/AUTO_ACK | O(N+(t+1)*ell) on first target use; O(N+ell) with a coverage marker | Marker belongs to an immutable exact reference; different references with equal contents can still miss. |
| Remote delete/clear | O(N+(t+1)*ell) | Target assembly/decoding adds its byte cost; no partial observable deletion. |
| Already incorporated replay | Prefix check plus packet decoding/reply bookkeeping | No new event, target scan or auto-ack. Queue/map costs depend on Z, and bytes received still cost processing. |
| Query conversation | O(V_c+B_vis,c), plus fixed conversation lookup | Ordered index nodes hold record references; counts/reminder are cached exact values. Output lower bound is unavoidable. |
| Query list | O(K) output entries | Includes all specified conversations, including empty ones. |

A readiness check is O(N) vector comparisons; checking all remote heads once is O(N^2). The number of failed readiness polls during arbitrary delay is not bounded by L alone. Chunk assembly stores each new slice once and uses receivedCount, giving linear byte/chunk work plus dictionary access; it does not rescan a bitmap on every arrival. Duplicate data and control traffic add their own processing and queue costs.

For q opens over an unchanged t-member incoming-visible set, the baseline performs q*t capture-member visits and q*t acknowledgement-member visits. S4-r1 performs t of each on the first use and skips those visits on later uses, while retaining q distinct event contexts. Its total normative work is O(t*ell + q*(N+ell)), versus O(q*(N+t*ell)) for S2-r1. This bound assumes cache markers are retained, as in the selected implementation; discarding hints is safe but can restore misses.

Amortized acknowledgement scans at one replica are at most Q plus the number of distinct singleton incoming targets, when markers are retained. Each immutable acknowledgement reference is scanned at most once. Target capture can still rescan after generation changes even if the set later equals an older target. Membership changes are at most two per message per replica—one visibility insertion and one permanent removal. They do not grow with duplicate admission or repeated opening. Growing overlapping targets can still have Theta(M^2) total encoded member occurrences at one origin. A general upper bound is O(L*M), with the tighter O(N*M^2) membership-history bound for this target policy. No O(1) large-target mutation claim is made.

## 4. Communication and reconnection

S4-r1 emits exactly the same event/target/record objects as S2-r1 for the same logical history. The new caches **do not reduce wire bytes**. Prior baseline features already avoid unnecessary full-history retransmission: causal metadata deltas, immutable target-reference reuse, demand-fetched complete records and one selected supplier per absent record at a receiver.

Useful data for a receiver is `O(DeltaL*e + DeltaQ_b + DeltaB)`. Across the account each accepted event and each target blob is usefully sent at most N-1 times; complete record m is usefully fetched by each replica that lacks it. If initially supplied to a_m replicas, its useful payload dissemination is at most `(N-a_m)*b_m`, excluding redundant racing bytes and external service traffic. Full all-peer context traffic alone can be O(N^2*L*w). No reliable-source server is assumed; origins retain their own admitted records/events.

Separate payload bytes, metadata bytes, data framing, chunk acknowledgements, object requests, APPLIED replies and probe/retry bytes. Logical useful-transfer cost is not a total wire bound. A-06–A-07 imply **no finite uniform bound** on X_b, latency or time spent disconnected. Total measured wire traffic would be useful bytes plus actual protocol overhead plus X_b. Under offered load greater than local service, pending queue storage Z can also grow without a finite workload-independent cap; A-12 only supplies resources for finite prefixes.

Initial synchronization here means disseminating accepted data among already initialized fixed replicas. A retained-state reconnection sends missing own-origin prefixes and uncached objects, without a compulsory full-state resend. An already applied head whose reply was lost can be retransmitted; cached payloads/targets and prefixes make it harmless. Empty synchronized streams send no new data. Stop-and-wait is simple and fair but limits throughput on high-latency paths; no measured WAN throughput is claimed.

## 5. Storage and cleanup

Converged per-replica retained storage is

```text
B_vis + (B - B_vis) + E + Q_b
  + O(M*mu + K*N*w + N*w + J*reference_bytes + K*version_bytes) + indexes.
```

Transient Z must be added during transport. `B-B_vis` includes complete deleted/nonvisible records; ahead-of-incorporation record caches are included separately in Z or the cached-record total for a nonconverged measurement. Event metadata E includes every duplicate external admission and redundant open/close invocation, even when no new account information appears. Target arrays are immutable and retained. Accepted/deleted/acknowledged sets and visible indexes cost O(M) identifiers. Two reminder vectors per conversation cost O(KN) counter entries. Local generation/cache bookkeeping adds four counter entries per conversation and at most J+M+1 coverage references per replica, rather than copying target contents into the marker set. Generation magnitudes are bounded by membership changes O(M), though event counters depend on L.

Repeated equal-target opens increase E but not Q_b or payload storage. Changing targets can increase Q_b quadratically with distinct history growth. Repeated empty clears/opens add small event contexts, not future-message cutoffs. Duplicate admissions increase L_a/E without multiplying record bytes. No-op synchronization adds no logical events; actual repeated user invocations do. Prolonged disconnection retains pending records/events/targets without expiration.

Only completed/redundant transport assemblies/tasks and replaced hint pointers are reclaimed. Coverage markers may be discarded safely because acked retains their evidence. Counters/cache generations cannot be reset inconsistently. Complete records, event logs, exact targets and identity-level deletion evidence are never removed in this design. Removing deleted payloads would require either a proved all-replica deletion-incorporation condition or a new deletion-before-payloadless-admission protocol. Even such a proof does not permit erasing deletion identity: a fresh external redelivery remains valid forever. Timeouts provide no certificate under A-06. These limitations satisfy ER-03–ER-05 through explicit retention rules and cost accounting, not an unsupported reclamation claim.

## 6. Equivalent alternatives and illustrative byte accounting

Candidate A joins complete monotone snapshots with the same exact target, reminder, automatic-acknowledgement and atomicity semantics. It freezes each pending snapshot until incorporated, preserving fixed-packet progress; replacing a perpetually pending snapshot would be incorrect. Its converged state can avoid the historical operation log, giving roughly O(B+M*mu+KN*w). Each transferred snapshot costs O(B+M*mu+KN*w) regardless of how little changed. For h synchronized changes that each trigger a snapshot, traffic includes h copies of surviving historical payloads. If there are no changes, no snapshot is required. Batching differs from delta application and can change which local auto-acks are generated; cost comparisons must state their workload/schedule.

A centralized relay that stores/forwards CRDT information is permitted and may reduce connection fan-out and redundant paths. It does not remove the obligation to preserve records or allow offline completion. A centralized authority that approves every management operation or assigns their definitive order before local completion violates FR-09/DC-02/DC-03 and is not an equivalent feasible performance baseline. Snapshot overwrite without monotone merge can lose accepted operations and is also not an equivalent baseline.

`cache_experiment.py` includes an **illustrative analytical byte profile**, not measured network traffic. It assumes N=3, K=2, 128 repeated opens, complete records of 1,024 bytes, 16-byte IDs, 8-byte counters for this finite workload, 88-byte event metadata, a 4,096-byte chunk limit and 48-byte modeled frame/control overhead. One initial dissemination follows all admissions; each subsequent open triggers synchronization. Delta payloads/targets are cached. Full snapshots send accepted IDs initially and accepted plus acknowledged IDs after opening; deletion sets are empty. It charges separate delta data/chunk-ACK/NEED/APPLIED overhead; probes, retries and extra stale/racing traffic remain X_b. Snapshot figures below exclude their framing, so they are logical-byte figures, not directly equal total-wire measurements.

| Messages | Delta record bytes | Delta metadata bytes | Modeled delta framing/control | Delta profile total | Snapshot logical bytes |
|---:|---:|---:|---:|---:|---:|
| 128 | 262,144 | 49,152 | 110,880 | 422,176 | 34,900,208 |
| 1,024 | 2,097,152 | 235,520 | 627,552 | 2,960,224 | 278,984,944 |
| 4,096 | 8,388,608 | 874,496 | 2,399,328 | 11,662,432 | 1,115,846,896 |

Both S2-r1 and S4-r1 have these same delta counts. Fixed-width profile choices are not lifetime limits on the normative unbounded counter encoding. These calculations illustrate avoiding repeated full-history payload transmission; they establish neither a universal traffic ratio nor measured production performance. A snapshot implementation that batches more changes can send fewer snapshots; a delta design can retain much more historical metadata.

## 7. Optimization attempts and decision

| Proposal | Expected benefit and affected requirements | Comparison and trade-off | Decision |
|---|---|---|---|
| O1: membership-generation capture plus acknowledgement-target certificates | Remove repeated open capture/application scans. Affects FR-03/FR-05/FR-09, SR-02, CR-06–CR-09/CR-13 and ER-01/ER-04/ER-05. | Same exact target/effect/events; unchanged wire cost. Repeated target processing falls from t visits per invocation to one initial scan. Adds O(K) local counters and O(J+M) reference markers, plus constant bookkeeping per membership change. First use still scans and can be slightly slower. | **Implemented and retained** in S4-r1. Proof L-18–L-20, independent cache invariants, 24,000 differential component transitions and established regressions support it. |
| O2: persistent exact-target trees | Reduce changing-overlapping-target bytes/storage from whole arrays toward O(log M) new nodes per membership change; improve root capture. Affects target assembly, atomicity, retention and progress. | D-03 candidate D can avoid the unchanged Q=Theta(M^2) workload. It needs immutable node identity, balancing, DAG fetch scheduling and safe retention proofs; remote application still visits t members. No implementation or measured gain is claimed here. | **Deferred**, not declared infeasible. O1 adequately addresses the selected repeated-open processing objective with a smaller verification surface. |
| O3: deleted-payload/log reclamation | Reduce B-B_vis and E after prolonged use. Affects SR-06, CR-02/CR-05/CR-12 and ER-03–ER-05. | Requires new causal delivery/stability evidence and careful handling of offline replicas, delayed requests and future duplicate admissions. Deletion identity cannot simply disappear. No bounded retention timeout is sound. | **Deferred**; no justified low-complexity reclamation change within this three-proposal budget. Baseline permanent retention remains explicit and correct under A-12. |

The evaluation stops after three proposals and one supported implementation. The chosen repeated-open objective is addressed; remaining proposals require additional mechanisms and evidence. No benefit threshold was invented, and no claim of global optimality is made.

## 8. Local experiment and rechecks

Environment: Windows 11 build 10.0.26300, x64, Intel64 Family 6 Model 204 Stepping 3; Python 3.13.17 (MSC v.1944 AMD64). Exact version strings, all five timing samples per variant/case, operation counts, seeds and script hash are in `experiment_results.json`. Tests use seeds 4100–4111 and 2,000 operations per seed over 96 IDs and two conversations. They compare target tuples and observable component state against independent enumeration after admissions, duplicate admissions, opens/closes, deletes/clears and remote acknowledgements. A deliberately stale generation is detected. This is an exact-cache component harness, not a production transport or full causal replica implementation.

Timing measures only capture and acknowledgement helpers after setup, with correctness traversal outside the timed block. It excludes event-vector creation, log persistence, transport, query output, and framework scheduling. Both variants use the same Python representation; tuple materialization uses sorting rather than the normative already-ordered index. Timings are noisy small samples and must not be extrapolated into whole-application speedups.

| Target size | Opens | Baseline median ms | Optimized median ms | Capture visits, before -> after | Ack visits, before -> after |
|---:|---:|---:|---:|---:|---:|
| 128 | 1 | 0.0071 | 0.0081 | 128 -> 128 | 128 -> 128 |
| 128 | 128 | 0.8159 | 0.0322 | 16,384 -> 128 | 16,384 -> 128 |
| 1,024 | 1 | 0.0458 | 0.0494 | 1,024 -> 1,024 | 1,024 -> 1,024 |
| 1,024 | 128 | 5.3795 | 0.0652 | 131,072 -> 1,024 | 131,072 -> 1,024 |
| 4,096 | 1 | 0.2495 | 0.3573 | 4,096 -> 4,096 | 4,096 -> 4,096 |
| 4,096 | 128 | 21.7086 | 0.2345 | 524,288 -> 4,096 | 524,288 -> 4,096 |

First-use costs demonstrate the trade-off rather than a universal improvement. For the largest repeated case, each visit count is reduced exactly 128-fold; time ratios are specific to this isolated run. Both variants store one target blob in that workload; the optimized coverage set gains one reference marker.

Formal and regression evidence for the final sources:

- `runs/cache_checked/`: TargetCache, two conversations, three IDs, four component steps; **409 distinct states**, 1,616 generated, queue 0, 1.305 s, invariant Refinement passed. This model checks generation equality, certified coverage and the captured/effected target; it does not model networking.
- `runs/stale_control/` and `runs/coverage_control/`: expected invariant violations for omitted incoming-generation increments and skipped uncertified acknowledgement respectively (2 and 13 distinct states encountered). Controls retain the healthy assertions.
- `../stage_3/runs/s4_core/`: unchanged ChatHistory abstract semantics with final S4 source hashes; **11,545 distinct states**, safety and both temporal properties passed in 33.846 s, 2 replicas/1 message/user budget 2.
- `../stage_3/runs/s4_auto/`, `s4_reminder/`, `s4_duplicate/`, `s4_clear/`: all four established scenarios passed Safety/Expected/Finished, with 18/11/8/13 states respectively. `s4_witness`, `s4_noauto`, `s4_resurrect`, `s4_resetall` produced their expected diagnostic failures.
- Prior Stage 3 three-replica completed checks and simulation remain applicable through L-20's unchanged event projection; their design bytes are the archived S2 baseline, not falsely relabeled S4 executions. The larger incomplete search remains incomplete.

Two local verification-authoring issues were repaired: the first cache launch used a path-qualified module name that this TLC rejected (`../stage_3/runs/s4_cache/`, exit 150); the dedicated runner now uses the module directory. The first cache model also needed parentheses so its recorded `ok` value included all comparisons rather than constraining the action. That run (`runs/cache_final/`) is superseded; the repaired model and both controls were rerun as above. No algorithm requirement was relaxed, and no production defect is inferred from these model/tool issues. The first exploratory timing run was superseded when the illustrative snapshot accounting was corrected; only the saved current experiment_results.json supports the table above.

Reproduce from Windows cmd.exe in stage_4 with the supplied absolute Python path: run `cache_experiment.py` (save the current JSON first if retaining repeat measurements), or `run_cache_tlc.py fresh_name --config TargetCache.cfg --seconds 60`. Use the StaleVersion/SkipUncovered configs for controls. From stage_3, run `run_tlc.py fresh_core --seconds 60` and `run_regressions.py fresh_prefix_`. The runners use the supplied absolute Java/JAR paths, unique run directories, 1 GiB heaps and exact command/source snapshots in run.json. Tool versions remain TLC 2026.11.28.004411 revision 40a7882 and Java 21.0.13.1. Final manifest/evidence indexes bind the package without relying on this conversation.
