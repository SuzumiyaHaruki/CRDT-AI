# D-09 — Limitations and Final Review Boundaries

Requirements **1.9**; experiment **2**; run **stage_4_001**; algorithm revision **stage_2_001**. Stage **4** only.

## 1. Disposition

This package is submitted for independent human review. The author does not declare the design accepted. No approved-algorithm change, new material business ambiguity, or unresolved mandatory design-package obligation is identified after consolidating the Stage 1–3 evidence and completing ER-01–ER-06 in D-08. This conclusion concerns a precise algorithm design and its documented arguments, not a verified production implementation or a performance certification.

Stage 3 left the complete efficiency evaluation for this stage. D-08 now supplies computation/query/remote costs, traffic and retries/reconnection, storage classes, repeated-operation growth, cleanup limitations, a semantics-equivalent reference, and optimization trade-offs. D-10 records that discharge explicitly. Earlier stage authorization gates are not unresolved correctness obligations; final independent acceptance remains the reviewer's responsibility.

## 2. Assumptions and intentional scope boundaries

| Supplied premise/boundary | Consequence and responsibility |
|---|---|
| A-01/A-02/A-11: fixed initialized replicas and conversations, stable identities/participants, empty initial effects | No dynamic membership, first-login initialization, conversation creation, or participant changes are implemented. Existing replicas reconnect with retained state. Membership/version migration would require a different argument. |
| A-03/A-04: valid complete immutable records, globally unique message IDs, stable total display order | The algorithm does not repair conflicting records under one ID or invent an order from physical time. The external service owns initial acceptance/delivery and record validity. Once admitted, replicas own complete-record retention and propagation. |
| A-05/A-06: independent local work; delayed, duplicate, reordered communication and arbitrary finite outages | Safety must hold during partitions. Local active status persists through disconnection. There is no TTL, delay estimate, FIFO network, or exactly-once-delivery assumption. |
| A-07: eventual reachability and fair processing/fixed-packet delivery | Eventual incorporation is conditional on these premises. Without them, indefinitely disconnected or unscheduled replicas need not converge. The fixed-fragment/finite-round proof supplies the connection from packet fairness to event progress. |
| A-08/A-09: trusted execution and retained state | Authentication, Byzantine behavior, permanent state loss, and physical/cryptographic erasure are outside scope. Accepted effects are not forgotten. Crash recovery is excluded, while accepted records/effects still must be durable under the stated local storage primitive. |
| A-10: unsynchronized clocks | Causal contexts use logical counters. Clock-based last-writer-wins resolution or age-based cleanup is not part of the design. |
| A-12: sufficient resources for finite executions | Every finite local operation can complete, but indefinite use may consume unbounded storage and queued work. This premise is not a finite-memory or latency guarantee. |
| Account/application scope | One account, incoming and outgoing records, fixed independent two-participant conversations, no cross-conversation transaction, record editing, device-only deletion, or other-account state. UI design and inter-account transmission are not delivered here. |

No additional restrictive behavioral assumption is proposed. D-08's data-structure and successful-first-pass comparison assumptions are labelled **cost-model/workload conditions**, not prerequisites for correctness or added restrictions on valid executions. If an implementation relies on a bounded outage, synchronized clock, central management approval, permanent external history, or limited update rate, it would depart from the approved design and require review.

## 3. Design limitations with operational consequences

1. **Unbounded retained history.** E and P never shrink. Deleted payloads, cancelled reminder settings, old clears, acknowledgements, and repeated admission events remain. A conversation with empty visible history can still have large retained state. The design meets logical deletion, not erasure or storage minimization.
2. **Expensive local observations.** Fold scans all events. QueryConversationList repeats that scan for each conversation. Literal repeated set unions can recopy growing sets, and reminder evaluation can compare every setting with every clear. These costs affect precondition checks and admission acknowledgement decisions as well as queries.
3. **Nontrivial local-only operations.** Close emits no replicated update, but the reference pseudocode still clones the root's map containers and publishes the active change. An atomic logical step is not an O(1) implementation operation.
4. **Repeated serialization.** Without the permitted but uninstantiated encoding cache, each Fragment call serializes the entire event again, including complete records and target sorting. Large events can have high CPU cost even when network fragmentation is efficient.
5. **Redundant full-mesh dissemination.** All replicas forward retained events until they individually know each destination has incorporated them. Known message IDs do not suppress the complete record inside a different ADMIT event. Delayed receipts and arbitrary losses permit arbitrarily many attempts.
6. **Idle scanning remains.** Once all events are confirmed, DATA traffic can cease while empty-round scans/sorts continue. The pseudocode does not promise an event-driven idle fast path.
7. **No fixed completion time or queue bound.** Local operations need no remote acknowledgement, but can wait behind arbitrarily large finite local work. A-07 ensures progress without a deadline. Packet, user, Ready, and synchronization backlogs have no bounded-rate guarantee.
8. **Local active state changes the generated event set.** Equal packets need not yield equal fresh automatic acknowledgements at differently active devices. Strong convergence compares all incorporated logical updates, including those new acknowledgements. A snapshot batching optimization can change their generation boundaries and must preserve the approved semantics explicitly.

No numeric performance threshold was specified, so these trade-offs are not automatically correctness failures. They are material to the independent reviewer's efficiency and feasibility assessment. No production capacity recommendation is supported by this package.

## 4. Evidence supported and evidence not obtained

The inherited evidence has a distinct provenance: **requirements 1.9 / experiment 2 / run stage_3_001 / algorithm stage_2_001**, as reported in approved D-07. Stage 4 does not relabel those results as newly executed checks.

| Evidence | Actual support and limitation |
|---|---|
| D-05 P-01–P-14 | Mathematical arguments for pseudocode-level identity/causality/refinement, application invariants, convergence, finite local processing, fair dissemination under ongoing traffic, and retained-data cleanup. They are not proof-assistant certificates or proofs of a particular storage/serializer implementation. |
| Final broad TLC check | Completed: 142,983 generated / 24,505 distinct states, queue zero, depth 10; 2 replicas, 2 conversations, 3-message universe, at most 2 local user/acceptance operations. Final-source repeat reported 02min 56s. A three-message universe does not mean all three were admitted in one two-operation history. |
| Final scenario TLC check | Completed: 283 generated / 238 distinct states, queue zero, depth 41; 9 selected schedules, 3 replicas, 2 conversations, 4-message universe. Includes four admitted IDs and seven user operations in case 9. MaxUser=12 is a configuration cap, not exhaustive coverage of all 12-operation histories. |
| Negative controls | TLC produced actual traces against the false delivery-equals-incorporation claim and against eventual incorporation with fairness removed. These are expected failures of unsupported claims, not counterexamples to the approved algorithm under its assumptions. |
| Performance evidence | D-08 is theoretical analysis only. No implementation benchmark, reference execution, throughput/latency/storage experiment, or measured traffic improvement was run. TLC runtime/heap settings are checker settings, not algorithm performance. |

TLA+ abstractions and omissions must remain visible in later summaries:

- Whole-event delivery abstracts fragment bytes, canonical parsing, and reassembly. The progress proof explains fixed-fragment retries; the model does not check every wire/codec instruction.
- Arbitrary Ready selection broadens the concrete FIFO's safety interleavings; weak fairness represents the finite-service progress consequence. The actual round/receipt scheduler is justified analytically rather than modeled instruction by instruction.
- Endpoint reachability abstracts physical relay routes. External valid records are represented by fixed immutable identifiers and known sender/conversation/order values.
- Queries are pure projections; list/API execution, physical record bytes, filesystem transactions, memory reclamation bugs, and machine-integer overflow are not executed. The approved algorithm requires unbounded logical counters and retained effects.
- Scenario tails drain in a fixed chosen order; they do not explore all three-replica schedules. The broad nondeterministic check has a much smaller operation bound. Continuing unbounded traffic is addressed by the proof, not by an infinite empirical run.
- TLC fingerprint exploration is probabilistic in its state-hashing mechanism. D-07 records the reported collision estimates. No formal guarantee of collision absence is claimed.
- Initial Stage 3 modeling syntax/completeness failures were corrected. The first parser output was overwritten after a denied rename; its diagnostic excerpt survives in D-07. Completed final checks, not those failed runs, supply bounded evidence. No algorithm defect was inferred from those modeling errors.

Implementation-specific checks and larger or lower-level formal models remain **Unverified claims/evidence extensions**, not secretly completed work. They are not mandatory omissions from a task whose objective is a design suitable for independent implementation and whose verification instructions explicitly allow identified abstractions and finite bounds. A future implementation must validate its own primitives and conformance before it can inherit the design-level claims.

## 5. Cleanup and optimization decisions

The only enabled cleanup removes redundant transport or scratch material after an equivalent retained copy exists or a peer has durably incorporated the effect. No logical-history or deleted-payload reclamation is enabled. In particular, a large causal vector does not certify incorporation of all preceding effects, and a current equal reminder flag does not certify future equivalence after delayed settings.

D-08 investigates immutable encoding caches, per-conversation/indexed views, reminder summaries, reduced idle-round work, payload reference transfer, exact target compression, and logical-history reclamation. None is adopted in this stage. An actual algorithm or representation/synchronization change must reopen Stage 2 and rerun affected verification. Optional optimizations are not required to claim the specified mandatory semantics, and are not listed as unfinished correctness obligations.

The equivalent-semantics reference in D-08 is a theoretical comparison artifact, not a second approved implementation. Its single-event publication order is aligned to the selected algorithm so automatic-acknowledgement work is comparable. Comparisons with a whole-snapshot atomic join or a centralized authority require the semantic/progress differences noted there; no universal measured speedup follows.

## 6. Consolidation of decisions and obligations

- **Business decisions:** none pending in the supplied controller input; Stage 1 found no material issue. No new interpretation or restrictive assumption is introduced in Stage 4.
- **Earlier proof obligations:** D-02 PO-01–PO-13 have the D-05 arguments and D-07 bounded evidence identified in D-10. Their evidence limits remain explicit. PO-14 and the deferred complete ER analyses are addressed by D-08.
- **Mandatory package obligations still open:** none identified within the specified design-level scope. This is an evidence-accounting conclusion, not self-acceptance.
- **External/future responsibilities:** the independent reviewer determines acceptance; any actual implementation must establish conformance and deployment assumptions; performance targets, if later chosen, require appropriate measurement. These are not earlier stage gates or unfinished authorized deliverables.

## 7. Verification notes

Evidence label: **requirements 1.9 / experiment 2 / run stage_4_001 / algorithm stage_2_001**. Actual Stage 4 source-read commands used PowerShell `Get-Content -LiteralPath ... -Encoding UTF8` for approved Stage 2 pseudocode, Stage 3 verification/report, and the schema, returning exit code 0. Earlier supplied input/artifact text was used for traceability. No raw Stage 3 output outside the approved read list was reread, no new test/tool result was invented, and no earlier artifact was edited. The repeated limitations and result counts above are attributed to the approved Stage 3 report.

The final PowerShell read-back decoded only the three required Stage 4 files using `[System.Text.UTF8Encoding]::new($false, $true)` with `GetString([System.IO.File]::ReadAllBytes($stage4Path))`. Actual result: exit code 0; all three decoded successfully and returned their expected titles and revision labels. This is file-persistence evidence only.
