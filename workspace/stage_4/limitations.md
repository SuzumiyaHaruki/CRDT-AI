# D-09 — Assumptions, Limitations, and Review Status

## 1. Final scope and decisions

The final candidate C3 is the causal-delta/shared-target-tree algorithm in the updated Stage 2 specification and pseudocode. Stage 4 adds an exact reminder-survival cardinality cache, omits empty deletion certificates, removes completed-GC root cache ownership, and releases a locally deleted payload after existing receipts prove every fixed member accepted the ID. Audit revision C3 adds an eager local full-clear index reset and corrects balanced-map/query cost bounds. Original logical updates, target sets, causal relations and atomic account effects are preserved. There is no pending material semantic question, requested restrictive assumption, or unresolved selected-design counterexample.

All assigned D-01–D-10 artifacts are provided. Required analysis, candidate comparison, general correctness arguments, bounded formal exploration, fault controls, reachability witnesses, cost experiments, optimization decisions and final traceability are recorded. Completion and current evidence identity are consolidated in [traceability_matrix.md](traceability_matrix.md). Final acceptance is reserved for an independent human reviewer under Section 18; this package does not certify itself approved.

## 2. Environment assumptions and intentional boundaries

The algorithm assumes exactly A-01–A-12: fixed initialized membership and conversations; valid immutable globally unique message IDs/records with stable external conversation order; trusted replicas retaining state; finite local resources for the finite prefix; and A-07's eventual permanent reachability, fair local processing and fair loss for infinitely retransmitted **fixed** packets. It does not assume synchronized clocks, a maximum partition length, reliable packets, an external message archive, or an authoritative ordering service for local management operations.

The replica must implement finite exact local computation, durable atomic publication, immutable object identity, consistent query snapshots, exact maps/arrays and fair queues as specified. These are algorithm implementation contracts, not permission to lose accepted events or strengthen the network assumptions. No disk engine, crash recovery, operating-system scheduler or concurrent production code is supplied. Their implementation conformance is unverified; crash/storage loss is explicitly outside the business scope.

Other accounts' state, successful inter-account transmission/initial external delivery, device-local deletion, physical/cryptographic erasure, cache-management product policy, dynamic membership/first login, permanent loss, malicious replicas/security and UI are intentional exclusions. Existing retained replicas reconnecting are included. Replication responsibility after admission is entirely in scope and does not return to the external messaging system.

## 3. Evidence strength and remaining unverified claims

| Claim boundary | Status and implication |
|---|---|
| General abstract semantics, CRDT convergence and fair-loss progress | **Proven** by written induction/composition under the stated contracts in D-05, including the final optimizations. This is not a TLAPS-checked theorem. |
| Executed formal exploration | **Boundedly Checked** only for the listed finite TLA+ instances and properties. Three origins, both directions, multiple conversations, active transitions, arbitrary modeled order/loss/recovery and cleanup are covered across models/configurations. State counts do not combine into an unbounded or single monolithic state space. |
| Model-to-pseudocode connection | Explicit compositional mapping and written arguments; no machine-checked end-to-end refinement theorem for arbitrary bytes/AVL trees/queues/updates. Main query sorting, atomic publication and valid immutable input are partly true by construction. Focused models address essential transfer, retention, pins, memos and empty-certificate mechanics. |
| Arbitrary-size target trees | Structural correctness argument plus finite TLA+ graph checks and executable exhaustive/seeded AVL tests. No claim of exhaustive checking of all tree sizes. |
| Continued-write progress | Fixed-ticket Transfer can interleave infinite unrelated work; general unbounded source/backlog progress uses finite causal-past and fair-queue arguments. Bounded scenario aggregate fairness is not substituted for that proof. |
| Optimization measurements | Executed serialized-cost/reference traces and Python query/mutation microbenchmarks with recorded environment. No production latency, throughput, energy, network RTT distribution or physical RSS claims. The cost simulator uses one originating source and closed peers; formal verification supplies concurrent semantic coverage. |
| Low-level implementation | **Unverified**, because none is part of this algorithm-design deliverable. Parsing/storage/thread/durability implementations must refine the explicit contracts before deployment. |
| Final human acceptance | Pending independent review; no mandatory assigned analysis or execution is deferred to that reviewer. |

TLC uses finite configurations and fingerprint-based exploration; its completed checks and normal collision estimates are evidence, not mathematical completeness for every implementation. Deliberate false witness assertions and mutant counterexamples are labeled separately from normal passing configurations. Historical modeling/tool failures and baseline hashes remain archived, with successful replacements identified.

## 4. Practical cost and availability limitations

Temporary disconnection may be arbitrarily long. Source headers and deleted payloads can therefore remain large indefinitely before eventual recovery. There is no safe fixed TTL for per-ID deletion facts. A local full clear still traverses its permanent facts and storage obligations, but allocates no target nodes; remote subset deletion still performs per-ID index erasure. The retained latest business targets can occupy O(NM) nodes after synchronization; during disconnection pinned versions can approach O(NM log M) lifetime-created nodes. The final GC-cache optimization reduces one root family, not these entire bounds.

An incoming record visible anywhere must stay serviceable until every relevant acceptance/deletion obligation can be fulfilled. A locally deleted source copy can be reclaimed after all-member admission evidence or a stable deletion certificate. If neither proof is available, payload retention continues; a never-admitted destination still needs a serviceable record for the single-update replay protocol. Snapshot/deletion-aware transfer can reclaim sooner but changes transfer/commit behavior and may require large atomic staging; the alternative is evaluated in D-08. No physical erasure follows from logical deletion or releasing one storage owner.

Causal readiness and source window-one can delay unrelated remote conversations behind missing predecessors. They never block locally valid operations on remote acknowledgements. Local finite completion has no fixed response-time bound: large target effects, local node tracing, record validation and full query output can take substantial time. Queries use one consistent snapshot; materialization or pinned output consumes space.

The reminder cache improves read work but adds mutation arithmetic and K bounded counters. Omitting empty certificates saves protocol work without compacting the corresponding business events. Removing completed-GC root ownership can cause a later distinct certificate to refetch/revisit an old target. The allAccepted optimization adds one local proof bit per ID and reuses existing receipts; it never releases a visible local record or an initial record still needed by an unadmitted destination. These are measured/analyzed trade-offs, not hidden semantic exceptions.

Flat targets beat trees for some cold/small/disjoint targets. Full snapshots beat delta replay for the measured long offline catch-up phase, while deltas win the continuously synchronized/growing-history totals. Dense causal vectors are poor for large sparsely known memberships. The selected priorities and feasible alternatives are explicit in D-08; no universal fastest, minimum-storage or optimal-throughput claim is made.

## 5. Changes requiring renewed analysis

Membership changes, forgetting permanent ID facts, time-based expiry, causal-context compression, alternative snapshot/checkpoint incorporation, earlier deleted-payload removal, wider transport windows, new object grouping, target encoding changes, or a different query/index representation require their affected arguments and checks to be renewed. Business changes or restrictive environment assumptions also require explicit human approval under Section 20. Ordinary implementation refinements within existing contracts do not require inventing another approval step, but must supply appropriate conformance evidence.

The current package has no unavailable required tool or unfinished assigned verification run at submission. No external resource interruption is used as a stopping reason. Work concludes for the requested final human review, with the evidence limits above preserved rather than described as stronger results.

## 6. Independent audit response

AUD-001 and AUD-002 are accepted and addressed in C3. The reviewed C2 bounds understated balanced-map work and its local clear allocated unnecessary transient index paths. D-08 §9 records the corrected bounds, adopted reset, evaluated handle alternatives, reproduced auditor probes and current verification. Independent audit files remain unchanged; reviewed C2 is archived. The local reset is never applied to a remote subset, does not make target collection free, and does not remove per-record map lookup costs from history queries. Counter/target ownership and query snapshot pins remain explicit contracts. The additional focused model and finite kernel checks are not a production implementation or an unbounded machine refinement theorem. The authorized Section 20 amendment permits the separate auditor session; this response remains in the original design session. Auditor re-review and Section 18 human acceptance remain independent review steps.
