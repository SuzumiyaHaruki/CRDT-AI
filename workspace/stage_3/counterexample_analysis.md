# D-06 — Counterexample Search and Analysis

Requirements **1.9**; experiment **2**; run **stage_3_001**; algorithm revision **stage_2_001**. Stage **3** only.

## 1. Outcome and search scope

No counterexample to the approved algorithm was found in the completed positive TLC configurations. The broad two-replica check exhausted 24,505 distinct states with at most two local user/acceptance operations. Nine selected three-replica schedules exhausted 238 distinct states, with both conversations, all four message IDs, and longer causal/bulk/active histories represented across the schedules. These are bounded results, not an exhaustive search of arbitrary three-replica workloads or an implementation test.

Two deliberate negative controls produced real TLC counterexamples: equating delivered bytes with incorporation, and removing the progress fairness assumption. They validate distinctions used by the approved design and demonstrate that the checks can fail. They do not violate the approved requirements under their assumptions, and do not require reopening Stage 2. No approved algorithm file was changed.

## 2. Explored positive histories

The fixed records in ChatHistory.tla are: m1 incoming C1, m2 outgoing C1, m3 incoming C2, and m4 incoming C1. Their stable display order is ascending ID. The scenario configuration uses all four IDs; the broad configuration uses m1–m3. Event dots `(r,n)` are distinct from these IDs. These schedules are encoded in `Schedules`, not described as hypothetical test coverage. TLC checked the invariants and temporal properties over their entire reachable graphs, including the fair synchronization suffix.

| Case | Encoded history and checked consequence |
|---|---|
| 1 | R1 opens C1 while empty. R2 admits m1; separate delivery and application at R1 generate a fresh automatic acknowledgement atomically. R2 also admits outgoing m2, R3 admits incoming m3 in C2, and R1 switches to C2 before applying m3. Both synchronization-triggered acknowledgements are causal; C2 active unread is zero. |
| 2 | R1 opens C1, R2 admits m1, and bytes arrive at R1. R1 closes before applying them, so m1 becomes unread after close. Duplicate delivery does not acknowledge it. R3 independently admits the same m1 and R2 admits outgoing m2. R1 ultimately has unread one, not two and not zero. |
| 3 | R1 admits incoming m1 and outgoing m2, then clears exactly both. R2 incorporates the bulk deletion before either admission and later incorporates the admissions without resurrection. R3's C2 message is independent. |
| 4 | R1 sets s0; R2 observes it. R1 clears then sets s1, while R2 clears based only on s0. R3 receives the concurrent clear, s1, the earlier clear, and s0 out of causal order. s1 remains effective and the reminder is active. |
| 5 | C1 setting s precedes R2's C2 admission t. R3 has a separate effective C1 setting, incorporates t without s, and clears C1. R3's clear context cancels the still-unincorporated s when it arrives. The C2 update itself does not change C1 account data. |
| 6 | R1 remains active through a disconnect, accepts m1 locally, and auto-acknowledges it. R2 separately incorporates admission and acknowledgement; a duplicate acknowledgement delivery changes no account state. R2 deletes m1. R1 disconnects/reconnects again, applies deletion, and receives an old admission copy without resurrection. An outgoing message is also admitted at R3. |
| 7 | R1 admits two incoming messages {m1,m4}, opens C1 with a two-target acknowledgement, then clears both with one bulk event. R2 receives the bulk deletion before the acknowledgement; neither effect is split. C2 has an independent admitted message. |
| 8 | R1 sees only higher-key m4, opens, closes, and clears it. R3 independently admits lower-key unseen m1 and outgoing m2. m1 becomes visible at inactive R1 and remains unread; the old open/clear cannot expand to include it. Switching R1 to C2 leaves C1's unread count unchanged. |
| 9 | R1 sees {m1,m2}; R2 sees {m2,m4}; R3 sees m4 and opens C1 to acknowledge it. R1 clears {m1,m2}, R2 clears {m2,m4}, and R3 admits m3 in C2. This combines overlapping bulk targets, a third replica's acknowledgement, outgoing messages, and an independent conversation. After fair synchronization C1 is empty and every replica's C2 unread is one. The tail can generate another automatic acknowledgement before a delayed deletion; that fresh event is included in convergence and progress checks. |

The broad configuration additionally explores all enabled choices of local admission, opening, closing, switching via Open, deletion, clear, set, and reminder clear within its two-operation bound; packet delivery/application interleavings; duplicate deliveries; and arbitrary disconnection/reconnection before eventual stable reachability. It does not restrict application to a single predetermined trace. Some longer interactions cannot fit in two operations, which is why the separate scenarios are necessary.

## 3. Actual TLC trace: delivery is not incorporation

Configuration: `ChatHistory_negative_delivery.cfg`. Raw output: `tlc_negative_delivery.out`. TLC exit code **12**, with the explicit message `Invariant IncorrectDeliveryImpliesIncorporation is violated.` Four states were generated and four were distinct; the trace has depth four.

The intentionally false invariant is `ready[r] subseteq have[r]` for every replica. The actual trace is:

1. Initial: all active values zero; all E/have/Ready sets empty; all clocks zero.
2. R1 opens empty C1: active is `(1,0,0)`, with no logical event allocated.
3. R2 accepts incoming m1: event `(2,1)` exists, `have[2]={(2,1)}`, `payload[2]={1}`, and R2's clock is `(0,1,0)`. R1 still has no incorporated effect.
4. DATA is delivered to R1: `ready[1]={(2,1)}`, but `have[1]={}` and R1's clock remains `(0,0,0)`.

The approved algorithm deliberately permits state 4. It has not yet made m1 visible at R1 and need not acknowledge it until application. Treating this as incorporation would corrupt causal knowledge and could acknowledge a message on the basis of an active state that changes before visibility. This trace is an actual TLC result, not an invented failure of the approved algorithm.

## 4. Actual TLC trace: eventual incorporation requires fairness

Configuration: `ChatHistory_negative_fairness.cfg`. Raw output: `tlc_negative_fairness.out`. This configuration uses `UnfairSpec`, which omits fairness without changing account transitions. TLC exit code **13**, with `Temporal property EventuallyIncorporated was violated.` The finite graph contained 24 generated/20 distinct states, search depth 20. TLC printed a 17-state prefix followed by state 18 marked `Stuttering`.

The trace begins with case 2 above: empty opening, R2 acceptance of m1, delivery to R1, close, then incorporation while inactive. It includes a duplicate DATA delivery (the diagnostic duplicate bit flips), R3's independent admission `(3,1)` of the same message, and R2's outgoing admission `(2,2)`. Reachability heals; R1 incorporates the outgoing admission and the duplicate-message admission, and R2 incorporates `(3,1)`.

At the last ordinary state:

```
stable = TRUE; online = {1,2,3}
have[1] = {(2,1),(2,2),(3,1)}
have[2] = {(2,1),(2,2),(3,1)}
have[3] = {(3,1)}
ready[3] = {(2,1)}
```

The behavior then stutters forever instead of applying R3's ready event. This violates eventual incorporation despite restored connectivity. The positive configurations exclude it through the explicitly documented processing/retry fairness. TLC itself warned that the stuttering counterexample may be caused by the missing fairness constraint. This is a demonstrated failure of an unsupported no-fairness claim, not a counterexample under A-07.

## 5. Modeling defects found and corrected within Stage 3

Three early failures affected only the new verification artifact:

- The first SANY run rejected numeric record-field syntax in the schedule table (`Encountered "|->" ... token "1"`). The table was changed to a sequence indexed by case number.
- The next SANY run rejected an unbracketed temporal action predicate (`[] followed by action not of form [A]_v`). StepSafety was rewritten with the proper stuttering action syntax.
- The first executable run reported `Successor state is not completely specified ... variable ... test`. The case selector was made unchanged in Next and its fairness actions. The partial run generated eight states, seven distinct, and is not positive evidence.

These were modeling/encoding mistakes, not counterexamples to stage_2_001. Subsequent completed checks reported no errors. Raw diagnostic outputs are described in the verification report, including the fact that the first parser output was overwritten after a denied rename. No failed run is counted as a successful safety or liveness check.

## 6. Remaining risks and evidence limits

The event-level model does not parse fragmented byte encodings or implement the physical durable-write primitive. It abstracts the concrete FIFO application queue to arbitrary selection, which broadens safety interleavings; its liveness fairness represents the consequence of the separately proved finite FIFO service. Direct/relay topology is collapsed to endpoint reachability. The mathematical proof, rather than a model of the wire scheduler, supports fixed-fragment delivery under continuing arrivals.

The model has bounded local workload and no crashes or malicious input, consistent with the stated scope. It does not demonstrate a numeric latency bound, bounded storage, acceptable throughput, or production performance. The approved algorithm retains deleted payloads and all logical events indefinitely. There is no unsafe reclamation rule to test, and this result does not authorize adding one.

The three-replica scenario mode is deterministic apart from stuttering/fair scheduling, and its final synchronization order is chosen canonically. It is not evidence that every three-replica network permutation was explored. The independent broad run explores more scheduling choices but a much smaller operation bound. Fingerprint-based TLC exploration also retains its reported collision caveat. These limits must accompany any later acceptance summary.

No new material business ambiguity, approved-algorithm defect, or unfinished Stage 3 counterexample-analysis obligation was identified. No Stage 2 reopening is requested.

## 7. Verification evidence label

All commands, configurations, positive results, and negative traces here concern **requirements 1.9 / experiment 2 / run stage_3_001 / algorithm stage_2_001**. Full reproduction commands and requirement-level evidence categories are in `verification_report.md`. No Python reference execution or property-based test was run.
