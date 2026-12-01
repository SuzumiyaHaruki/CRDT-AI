# D-09 — Final Limitations and Review Status

Final proposed design: **S4-r1**. All assigned D-01–D-10 artifacts are supplied. The selected cache optimization has a refinement argument, bounded formal checks, component comparisons, and refreshed established regressions. No known business-semantic violation, pending clarification, additional restrictive assumption, or unavailable-tool blocker remains. Final acceptance belongs to the independent reviewer under Section 18; this document does not award it.

## 1. Environmental assumptions and scope

The design uses A-01–A-12 unchanged. Replicas and conversations are fixed, finite and initialized; messages have unique nonreused identifiers, immutable complete records and a supplied stable total order. Participants are fixed and known. Replicas are trusted, retain state while offline, and have sufficient resources for each finite execution prefix. Physical clocks are irrelevant to correctness. Local operations complete offline; eventual account-wide incorporation requires A-07's restored endpoint reachability, fair processing and fair loss for repeatedly transmitted fixed packets.

The external service supplies successful outgoing records or complete valid incoming records to at least one appropriate device. It is not used for subsequent replication/refetch. Inter-account delivery, other accounts' deletion behavior, malicious replicas, security, permanent storage loss, crash recovery, dynamic membership, new-device initialization, conversation creation/removal, user-interface behavior and physical/cryptographic erasure remain outside scope. Reconnection with retained state is in scope and preserves active status. This specification does not define rolling upgrade/migration from an older implementation; cached generations must be initialized consistently with their indexes, never merely set to zero beside arbitrary preexisting nonempty data.

## 2. Evidence limits

| Area | Established evidence | Limit |
|---|---|---|
| Business semantics and SEC | D-05 L-01–L-20; event-level TLC checks and regressions; independent projection oracles | General arguments are mathematical text, not mechanically discharged unbounded theorems. |
| Larger state spaces | Completed 2-replica user-budget-2 and 3-replica user-budget-1 checks; deeper prescribed scenarios; 40 simulated traces | The 3-replica/3-message/user-budget-2 exhaustive run stopped at 90 seconds. Its unvisited states remain unchecked. Simulation is not exhaustive and proves no liveness property. |
| Network progress | Fixed-packet retry/custody/fair-service proof; abstract eventual-incorporation checks | Concrete chunks, queue positions, APPLIED cursors and transport scheduling are not present in the main model. Abstract fair arrival is justified by the proof, not independently verified against a packet implementation. |
| Atomicity and durability | Explicit local transaction boundary and durable acceptance before successful return | No storage engine, hardware transaction, crash-recovery code or transaction-refinement model is supplied. Those claims remain Unverified for an implementation. |
| Target optimization | L-18/L-19; 409-state cache check; 24,000 seeded component comparisons; two cache fault controls | Cache model identifies immutable references by decoded sets; Python checks distinct reference keys but is a component harness. A full production replica is not implemented. |
| Queries and ordering | Projection/index proof and exact pseudocode | TLC does not execute balanced ordering indexes, record serialization or list construction. Stable-order implementation correctness remains Unverified. |
| Cost evidence | Parameterized whole-design analysis; comparable snapshot alternative; raw component microbenchmarks and explicit byte-profile calculation | No end-to-end runtime, actual network bandwidth/latency, storage-engine footprint or production throughput measurement. Byte-profile figures are theoretical. First-use component timings can regress. |

These limits do not establish a violation of the specified algorithm. They constrain the claims a reviewer can make from this package. A future implementation should add refinement tests for the concrete transport/encoding/index/transaction mechanisms; the current task's design-level artifacts must not be presented as deployed-code certification.

## 3. Remaining engineering bottlenecks

- Every accepted event retains O(N) causal context and is sent to N-1 peers. Frequent redundant user invocations and independent duplicate admissions still grow the log; the optimization does not suppress them.
- Complete records, including deleted payloads, and event/target history are retained indefinitely. Finite-prefix resource sufficiency does not imply practical bounded lifetime storage. No forgetting timeout is safe under unbounded disconnection and later external duplicate delivery.
- Overlapping changing target arrays can still use quadratic total member storage and transfer. Generation caches avoid scans only when the relevant membership generation is unchanged; they do not share tree structure or compress arbitrary changing sets.
- ClearHistory still applies every target deletion, and large queries must emit their complete output. An optimization cannot omit outgoing or acknowledged messages from a clear, or hide output-size costs.
- Stop-and-wait synchronization can underuse high-latency links. Fairness guarantees eventual progress without a latency or retry bound. Queue storage and duplicate-processing overhead depend on offered load and loss.
- Coverage markers add local metadata and lookup/bookkeeping overhead. They are safe to discard, but the repeated-target amortized benefit assumes they are retained. Generation counters cannot wrap or be reset inconsistently.

Persistent exact-target trees, safe deleted-payload removal, historical log compaction and pipelined transfer are future proposals, not hidden features of S4-r1. O2/O3 were deferred within the declared three-proposal evaluation budget. Their potential benefit does not justify weakening exact targets, deletion permanence, offline completion or payload custody.

## 4. Consolidated remaining obligations

**Review obligation R-01:** Independent human assessment of the complete package and Section 18 acceptance remains pending. There is no pending semantic decision or proposed specification change.

**Evidence limit R-02:** The larger exhaustive state space and concrete packet/queue/index/encoding/transaction implementation refinement remain unchecked. D-10 links the affected requirements to their existing design proofs and bounded evidence rather than labeling them universally machine-proven. Additional implementation verification is needed before certifying actual code.

**Measurement limit R-03:** End-to-end network/runtime/storage measurements are not supplied. Section 10 and 16.3 are addressed by explicit general cost analysis, the stated equivalent baseline, bounded component measurements, a retained implementation in the specification/pseudocode, and rechecks. The package makes no unmeasured production-performance claim.

There is no outstanding required artifact or known mandatory design-constraint failure. Optional future optimization work is distinct from R-01–R-03. The finite optimization process stopped because the selected repeated-open objective was adequately addressed and further proposals require new mechanisms/proofs beyond the declared attempt budget. The final traceability matrix is the current requirement/evidence ledger; earlier stage reports remain historical checkpoints.
