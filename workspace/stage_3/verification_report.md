# D-07 — Verification Report and Reproduction Guide

## 1. Review outcome and evidence categories

The current package contains **23 completed exhaustive TLC checks, 19 detected deliberate faults, and 24 reached interaction witnesses**. No counterexample to the unmodified selected algorithm was found. The largest completed safety configuration has 1,005,907 distinct states; the automatic-acknowledgement liveness configuration has 48,365. All selected passing runs exhausted their queues and completed their configured temporal checks. These are finite checks of related models, not one exhaustive exploration of the unbounded implementation.

[correctness_proof.md](correctness_proof.md) (D-05) supplies the general inductive and progress arguments. [counterexample_analysis.md](counterexample_analysis.md) (D-06) explains the histories, controls, modeling repairs, failed executions, and replacements. [run_results.md](run_results.md) gives every selected run's state counts, depth, time, raw output, and trace links. [evidence_index.json](evidence_index.json) is the machine-readable index, including commands, input hashes, and historical runs. Counts summed across configurations overlap and must not be presented as a single checked state space.

Stage 4 refined the Stage 2 representation with an exact reminder cardinality cache, omission of empty certificates, removal of completed-GC root cache ownership, and earlier release of a locally deleted payload after all-member admission evidence. D-05 §§10–12 prove these changes and the audit-driven local full-clear reset; the complete established suite was rerun and two focused positive checks, an extended retention model, and new controls/witnesses added. The original Stage 3 baseline is preserved in workspace/stage_4/baseline and historical raw files. No business semantics or environmental assumption changed. D-08–D-10 now complete optimization, evaluation and final traceability; independent human acceptance remains pending.

This report uses Section 19.2 categories as follows:

| Category | Meaning in this package |
|---|---|
| **Proven** | The cited written argument establishes the algorithm-level property under A-01–A-12 and the explicit finite exact-computation, atomic publication, immutable-object, and fair-service primitive contracts. This is not a TLAPS proof or a production-code certification. |
| **Boundedly Checked** | A completed TLC state-space and, where configured, temporal check found no counterexample within its stated constants and abstractions. |
| **Experimentally Observed** | A witness, scenario execution, or Python test exhibited the stated behavior. A reached witness does not prove universal correctness. |
| **Unverified** | No applicable completed argument/check is supplied for that claim, or a claim lies beyond the algorithm-design package. |
| **Violated** | A valid counterexample refutes the particular checked variant/property. In this package this applies to deliberate mutants, and to intentionally false reachability assertions; it does not describe the selected design. |
| **Not Applicable** | A component does not own a property. Responsibility is assigned explicitly elsewhere; this category never waives a mandatory system requirement. |

## 2. Model correspondence and abstraction boundaries

The authoritative implementation-level design is [algorithm_specification.md](../stage_2/algorithm_specification.md), with [pseudocode.md](../stage_2/pseudocode.md). [ChatHistory.tla](ChatHistory.tla) is the primary semantic model. Its source-indexed immutable `log` is ghost history for generating and independently interpreting updates; it is not a centralized ordering or admission service. Each replica changes its own source sequence independently. `st[r].v` determines its incorporated source prefixes. Packet reception alone never advances that vector.

| Algorithm mechanism | Formal representation | Checked consequence and complementary evidence |
|---|---|---|
| ReceiveMessage, SendMessage, optional outgoing delivery | `Local(r,"Admit",c,m)` with sender direction fixed by `Incoming` | One logical acceptance dot per invocation, ID-based membership, correct count, automatic acknowledgement if needed. External transmission success/validity is an input assumption A-03–A-04. |
| Open, close, switch | `Local` with `Open`/`Close`; `st[r].act` is local only | Original incoming target, active zero unread, closing preserves account data, other conversation frame condition. |
| DeleteMessage and ClearHistory | `Local` with `Delete`/`Clear`; immutable `target` captured by `Make` | Local guards, exact original targets, complete atomic application, no resurrection. Root/set correspondence is proved in D-05 §3.2 and supported by TargetGraph and the AVL supplement. |
| Reminder set/clear | `Set`/`Unset`; componentwise `sm`/`cm` maxima and exact `live` count cache | Compared against the independent existential setting/causal-cancellation oracle `ORem`, rather than only recomputing the implementation formula. |
| Automatic acknowledgement | `AutoNeeded`, a second `Make`/`Apply` before publication | A distinct source dot whose context includes the visibility trigger. Both effects share one TLA+ action, matching one observable transaction. |
| Remote preparation and commit | `Ready` and `Incorporate` | Separate delivery and incorporation, own-origin prefix plus all context dependencies, original arguments, atomic effect plus optional automatic acknowledgement. No remote guard is re-evaluated. |
| Offer/delivery/loss/replay | `Send`, `Deliver`, `Drop`, `Replay`, retained `inbox` | Detailed configurations expose packets, loss, repeat delivery, and arbitrary delivery order. Coarse configurations combine send/delivery but retain separate incorporation and arbitrary inter-origin order. Transfer supplies chunk and receipt detail. |
| Disconnection/reconnection | `Partition(S)` before `Heal` | Arbitrarily many partition changes may precede permanent reachability. Local operations remain enabled offline; active state and retained data survive. Network isolation is abstracted by endpoint reachability, not a physical topology. |
| Visible payload and query projection | `p` means complete record available; `Obs` sorts visible IDs and includes cached unread and reminder | `PayloadSafety`, independent count equation, and `StrongConvergence`. A-03 fixes the immutable record behind each ID. Ordering keys are sparse and reverse ID order, preventing use of ID order or a dense prefix as the display/target rule. |
| Stable deletion certificate and payload reclamation | Main `Reclaim` has an abstract locally-deleted plus all-replicas-accepted guard | The main model does not implement omniscient reclamation. Retention checks the local admission-receipt or deletion-certificate evidence establishing this guard; D-05 §§7/11 prove sufficiency. The implementation does not read global replica state. |
| Retired update headers and retained facts | Ghost history retained for the oracle; concrete retirement omitted in the main model | Retention checks receipt truth and source responsibilities. D-05 §§6–8 explains why actual headers may retire while facts and causal prefixes remain. |
| Immutable target graph fetch, pins, closure and Covered memos | TargetGraph requests shared roots, receives nodes, closes subtrees, processes and collects | Checks no partial targets, no premature memo, and readiness surviving collection. AVL construction and general finite-DAG reasoning are separate obligations addressed below. |

The principal invariants are:

| Assertion | Independent meaning |
|---|---|
| `TypeOK` | States, counters, message sets, active conversation, and vectors stay within the configured domains. |
| `CausalClosed` | Every incorporated dot's context is present; own-origin state equals accepted local history; no fictitious source prefix exists. |
| `ExactFacts` | Accepted, acknowledged, deleted, and reminder effects equal interpretation of the incorporated immutable event history. |
| `UnreadExact`, `ActiveZero` | The maintained count equals visible incoming minus acknowledged; active conversations have zero unread. |
| `PayloadSafety`, `NoResurrection` | Every visible message has a full local payload; no original applied deletion target is visible. Together with immutable growing history and `ExactFacts`, this covers permanent deletion across future steps. |
| `StrongConvergence` | Equal incorporated source-prefix vectors imply identical conversation query results; active and transport/cache state are excluded. |
| `OriginTargets`, `AutoCausality` | Snapshot targets are original pre-state sets; automatic effects target incoming messages in the active conversation and causally follow their triggers. |
| `ReminderCacheExact` | The maintained live-origin count equals the number of surviving vector components; queries use this count, while ExactFacts compares with the historical setting/cancellation oracle. |
| `ConversationIsolation` | A history variable accumulates the frame condition after every local/remote transition, comparing all other conversation projections. |
| `EventualIncorporation` | Every generated dot eventually belongs to every replica's incorporated prefixes. |
| `EventualConvergence` | Eventually all query projections agree forever. In these finite-user configurations only finitely many automatic effects can be generated. |

Several properties are intentionally true by construction at this abstraction: immutable records and membership follow fixed valid message constants; query sorting is a pure function of the visibility set; query calls do not mutate state; a TLA+ action publishes atomically. These facts are not tests of a byte parser, a display-index implementation, hardware persistence, or a transaction library. D-05 supplies the corresponding refinement contracts and arguments. `ExactFacts`, cached `Unread`, causal closure, payload availability, reminder cancellation, and frame checks can fail independently of those constructions; the mutants demonstrate that they do.

The main model allows delivery of any existing unincorporated source dot, including an out-of-window future dot. This conservatively broadens the source's actual window-one behavior for safety. The causal-prefix guard remains mandatory. The `crossCausalBuffer` witness exercises an actual cross-origin dependency, not just the artificial same-origin overtaking made possible by that overapproximation. The progress proof for the implemented source window uses D-05 §8 and Transfer, not the broader sender behavior alone.

## 3. Bounds and completed exploration

All main configurations use two fixed conversations. `U` below is the **total number of user/external invocations**, excluding seed events and automatically generated acknowledgements. Automatic effects are not disabled by reaching U. Their finite bound follows from each incoming ID becoming visible at most once per replica. All normal configurations use `Fault="none"` and `Witness="none"`.

`All` means Admit, Open, Close, Delete, Clear, Set, Unset. `Detailed` separates packet send, delivery, loss, and application; `coarse` combines send/delivery. A seed of s records is the valid reachable prefix in which source 1 admits IDs 1..s and every replica incorporates them while closed. Seeded configurations complement, rather than replace, checks from the actual A-11 empty state. The seeded reminder is likewise one valid source-1 setting incorporated everywhere.

| Configuration | Replicas; message universe | U; initial prefix | Enabled user operations; network | Primary purpose |
|---|---|---|---|---|
| [ChatHistory.cfg](ChatHistory.cfg) | 2; 2, incoming C1 and outgoing C2 | 1; empty | All; detailed | Initial exhaustive check and empty-operation/guard behavior. |
| [core_2rep.cfg](core_2rep.cfg) | 2; same 2 | 2; empty | All; detailed | Two-operation interleavings, packet loss/duplicates. |
| [core_3rep.cfg](core_3rep.cfg) | 3; 4, both directions in each conversation | 2; empty | All; coarse | Nondeterministic operations/origins/conversations and synchronization. |
| [core_partition.cfg](core_partition.cfg) | 3; 2, incoming C1/outgoing C2 | 1; empty | All; detailed, partitions | Offline local acceptance, repeated disconnect/reconnect, retained inboxes. |
| [core_bulk.cfg](core_bulk.cfg) | 3; 3, incoming/outgoing C1 plus incoming C2 | 2; IDs 1,2 in C1 | Admit, Clear; coarse | Multi-ID atomic clear includes both directions; concurrent admissions and isolation. |
| [core_late.cfg](core_late.cfg) | 3; 3, two incoming C1 plus outgoing C2 | 2; incoming ID1 | Admit, Open, Clear; coarse | Late older-key arrival outside snapshot targets. |
| [core_admit3.cfg](core_admit3.cfg) | 3; 3, incoming/outgoing C1 plus incoming C2 | 3; empty | Admit; coarse | Three concurrent source origins, distinct messages and duplicate-ID events. |
| [core_reminder.cfg](core_reminder.cfg) | 3; no messages | 3; empty | Set, Unset; coarse | Concurrent sets and observed causal cancellation. |
| [core_reminder_reset.cfg](core_reminder_reset.cfg) | 3; no messages | 3; C1 reminder set | Set, Unset; coarse | Concurrent clearing, clear-then-reset, stale observations. |
| [core_both_conversations.cfg](core_both_conversations.cfg) | 3; 4, both directions in each conversation | 2; all four records | Open, Close, Delete, Clear, Set, Unset; coarse | Management in both populated conversations, switching and per-conversation isolation. |
| [sequential.cfg](sequential.cfg) | 2; incoming C1/outgoing C2 | 4; empty | All; coarse, only R1 user operations after all prior dots incorporated | Sequential oracle and checked `NoConcurrency`. |
| [CoreLiveness.cfg](CoreLiveness.cfg) | 2; one incoming C1 | 1; that record | Open, Clear, Set; detailed, partitions | Temporal incorporation/convergence after recovery. |
| [CoreLiveness_auto.cfg](CoreLiveness_auto.cfg) | 2; one incoming C1 | 2; empty | Open, Admit; detailed, partitions | Temporal dissemination of automatically generated effects as well as their visibility triggers. |

Every row checks the twelve main invariants listed in Section 2. The last two additionally check `FutureDotBound`, `EventualIncorporation`, and `EventualConvergence`; the sequential row adds `NoConcurrency`. The other rows make safety claims only. User counts bound configurations, not the proposed algorithm's acceptance of operations.

The seven original component/scenario checks are listed below. Section 9 adds two optimization checks and Section 11 adds the audit-driven clear-refinement check.

| Model/configuration | Bounds and abstraction | Safety and temporal checks |
|---|---|---|
| [Transfer.tla](Transfer.tla), [Transfer.cfg](Transfer.cfg) | One source/destination ticket; two fixed chunks; repeatedly lost offers/GETs/DATA/receipts; disconnection/recovery; an unrelated `churn` action can run forever | `TypeOK`, `AtomicObject`, `SoundReceipt`, `RetainResponsibility`; `EventuallyDone` requires application, receipt knowledge and retirement. |
| [Retention.tla](Retention.tla), [Retention.cfg](Retention.cfg) | Three replicas, one message; source 1 admission then deletion; source 2 independent duplicate; prefix receipts, source retirement, stable certificate, later external duplicates | `VisiblePayload`, `PermanentDeletion`, `CertificateTruth`, `ReceiptTruth`, `HeaderResponsibility`, `PayloadResponsibility`, `SafeOmission`, typing; `Progress`. Packet delivery is abstract fair work justified by Transfer and D-05. |
| [TargetGraph.tla](TargetGraph.tla), [TargetGraph.cfg](TargetGraph.cfg) | Four immutable nodes denoting three IDs; two roots sharing a subtree; up to two requests; cached and initially missing objects; arbitrary collection | `ClosureSound`, `MemoSound`, `ExactTargets`, `ReadyPreserved`, typing; `EventualProcessing`. General tree construction is supported separately. |
| [scenario_open7.cfg](scenario_open7.cfg) | Three replicas, two conversations, seven incoming C1 IDs; five seeded; R1 opens, R2/R3 admit remaining two; U=3 | Main invariants, `ScenarioSafety`, `ScenarioProgress`: all seven eventually visible and acknowledged. |
| [scenario_close7.cfg](scenario_close7.cfg) | Same messages; R1 opens and closes before other admissions; U=4 | Same checks: exactly two unread after convergence. |
| [scenario_clear.cfg](scenario_clear.cfg) | Three replicas/two conversations; incoming and outgoing C1 seed; R1 clears, R2 admits an older-key C1 message, R3 sets C2 reminder; U=3 | Same checks: only the untargeted new message visible/unread in C1, C2 reminder active. |
| [scenario_reminder.cfg](scenario_reminder.cfg) | Three replicas/two conversations, no messages; seed C1 setting; R1 clear then set, R2 clears old setting before receiving newer ones, R3 clears after convergence; U=4 | Same checks: concurrent new setting survives the stale clear, then the informed clear deactivates everywhere. |

[ScenarioRegression.tla](ScenarioRegression.tla) fixes the short user history for each example but explores its permitted communication interleavings exhaustively. These scenario regressions supplement the nondeterministic operation configurations; they do not replace them.

No state constraint, symmetry quotient, TLC simulation, or time cutoff was used for the selected checks. Stuttering is allowed. The command's `-deadlock` flag suppresses deadlock diagnostics for bounded terminal states; it does **not** establish deadlock freedom. The applicable temporal properties and general progress argument supply the liveness evidence. TLC's fingerprint-based exploration and reported collision estimates remain the normal limitations of TLC, not a formal theorem prover.

## 4. Progress assumptions and fairness correspondence

Safety configurations impose no progress assumption. Their partition actions may alternate forever; state-space exhaustion explores the resulting finite graph, not a bound on the number or duration of disruptions.

For liveness, eventual `Heal` abstracts A-07's eventual permanent reachability, directly or through relays. Weak fairness on continuously enabled send/processing tasks represents the specified local scheduler. Strong fairness of a particular fixed-packet delivery represents A-07's fair-loss premise: repeated transmission cannot be lost forever once endpoints remain reachable. It does not impose fairness on changing packet bytes or force a user to create updates. Duplicate receipt replies use fixed dots in the design, which is essential for that premise.

The current [CoreLiveness.tla](CoreLiveness.tla) compiles fairness only for possible future dots beyond the universally incorporated seed and for distinct source/destination endpoints. It checks `FutureDotBound` as an invariant. A source can create at most U user events plus one automatic event per incoming ID in these configurations; when Admit is disabled, the seeded records are already visible everywhere while closed, so no later automatic admission effect exists. Excluding self-transmissions and impossible/seed dots removes vacuous formula terms. It does not drop fairness for any reachable needed update. This addressed a real TLC liveness-table memory failure without weakening the properties, raising operation rejection limits, or assuming reliable delivery.

Transfer exposes losses for every packet role. `SF(Serve(j))` combines delivery of a repeatedly retried fixed GET with its fair local response; the concrete algorithm separates them. While the chunk remains needed, GET is retransmitted and the source retains its bytes. Repeated GET service produces the same DATA, allowing the same fair-loss argument on responses. Offers regenerate lost APPLIED receipts after application. Unbounded `OtherWork` can interleave, so `EventuallyDone` does not depend on all unrelated activity ceasing. Induction over finitely many chunks/nodes, causal ancestors, and earlier source-stream entries is supplied in D-05 §8; the two-chunk model alone is not that unbounded induction.

Retention uses weak fairness for each enabled abstract dissemination, receipt, certificate, and retirement action. This is a component-level assumption discharged by Transfer plus the finite causal-past/source-retention proof. It is not a new application assumption that all packets arrive. TargetGraph uses weak fairness for receive, close, and process work. Pinning preserves readiness; the missing-pin mutant shows why a merely repeatedly enabled processing step would not suffice under weak fairness.

Scenario models use a finite scripted user history and coarse communication with `WF(CaseUser)` and `WF(Catchup)`. There is no packet-loss action in those regressions. Every successful nonstuttering Catchup increases `2 * sum of incorporated prefixes + number of retained pending deliveries`: a fresh delivery adds one; incorporation increases a prefix and removes at most one delivery; an automatic effect increases it further. This quantity has a finite bound in the configured scenario. Thus infinitely many successful alternative Catchup actions cannot starve a remaining needed one. In the reminder scenario the temporary delay lasts only until the third local action, which remains locally valid and is weakly fair. Aggregate fairness is justified **only for these bounded monotone regressions**; continuing-work liveness uses the per-ticket Transfer check and written proof.

## 5. Non-vacuity, controls, and supplementary checks

The 24 witness configurations deliberately assert `NoWitness` or `NoGoal` and stop when the requested condition becomes reachable. Their counterexample status is expected. They demonstrate switching, closing, individual and bulk deletion, reminder clearing and concurrent settings, automatic acknowledgement from both external and synchronized admission, fresh duplicate-ID events, two conversations, offline operations, packet overtaking, duplicate delivery, and late arrival after close. Additional witnesses show three mutually concurrent origins with multiple distinct messages, concurrent acknowledgement/deletion, concurrent duplicate admission/deletion, actual payload reclamation, a local offline event followed by recovery and convergence, a cross-origin causal buffer, Covered-memo reuse, confirmed empty-deletion retirement without a certificate, safe local payload release before deletion is applied everywhere, and a complete local bulk clear followed by a fresh admission.

The 19 negative controls remove auto-acknowledgement, double-count a duplicate, retarget at a receiver, apply only part of a bulk target, resurrect a deleted ID, cancel a concurrent reminder setting, ignore cross-origin dependencies, stop retries, retire too soon, issue an early GC certificate, forget deletion facts, omit a cached-root pin, install a premature memo, omit a reminder-cache decrement, use deletion-dot numbers as certificate numbers after empty-certificate omission, release a deleted payload before confirming admission at every member, reset a remote subset as if it were a complete local clear, skip deletion facts during bulk reset, or drop the original clear target pin. Each reaches its intended relevant assertion/temporal violation. D-06 supplies the triggering history, detection, and selected-design safeguard; [run_results.md](run_results.md) links every retained trace. These controls change explicitly named faulty variants, not the required semantics or the normal properties.

[avl_checks.py](avl_checks.py) supplements TLA+ rather than replacing it. It translates the persistent AVL insert/erase/rotation rules and checks exact set denotation, heights, balance, ordering, immutable old nodes, persistence of every prior snapshot in the exhaustive enumeration, and no-op root stability. The executed exhaustive enumeration covers all operation words up to length six over four keys: 299,593 prefixes and 299,592 transitions. Seeded testing covers 64 traces of 300 actions over 64 keys (19,200 transitions), seeds 20261201 through 20261264, checking periodically captured old roots after each subsequent step. A deliberate rotation-subtree loss is detected on insert 3,2,1. [raw/avl_checks.result.json](raw/avl_checks.result.json) records the actual passing result, 1.956 seconds, bounds, seeds and code/pseudocode hashes. Its evidence category is **Experimentally Observed**, including the finite Python enumeration; the general structural argument is D-05 §3.2.

129 historical/superseded runs are retained, including the prior baseline, exploratory smoke checks and failed executions. They are not current passing evidence. Their issues include TLA+ expression/quantifier modeling errors, TLC temporal formula-size and memory limits, and an output-classification error in the runner. D-06 identifies the successful replacements. No failed execution is counted as a passing check. No selected run remains unfinished, and no available tool remains a blocker.

## 6. Requirement-by-requirement evidence

References `P §x` below mean [D-05](correctness_proof.md); `A §x` means the Stage 2 [algorithm specification](../stage_2/algorithm_specification.md); `C §x` means [candidate designs](../stage_2/candidate_designs.md). The model evidence is limited to Sections 2–4's stated bounds. Where a row combines **Proven** and **Boundedly Checked**, the former is the general written argument and the latter is supporting finite evidence, not an inference that TLC proved the general result.

### 6.1 Functional requirements

| Requirement | Evidence category and result | Evidence |
|---|---|---|
| FR-01 incoming acceptance | **Proven; Boundedly Checked.** Accept complete immutable input durably, with exactly one visible ID and correct unread/auto effects. | P §§4.1–4.2,5; core admission configurations, `ExactFacts`, `UnreadExact`, `ActiveZero`, `PayloadSafety`; autoLocal witness. |
| FR-02 successful outgoing acceptance | **Proven; Boundedly Checked.** Same admission rules; outgoing IDs never add unread. | P §4.1; core_3rep, core_admit3, core_both_conversations, sequential; immutable sender classification is assumed-valid input. |
| FR-03 open/close/automatic acknowledgement | **Proven; Boundedly Checked; Experimentally Observed** witnesses. Exact open target, local active switching, neutral close, same-transition automatic effects from both visibility sources. | P §§3.1,4.2,5; main invariants, CoreLiveness_auto, open7/close7, switch/close/autoLocal/autoSync/lateClosed witnesses. |
| FR-04 individual deletion | **Proven; Boundedly Checked.** Visible-ID guard, one target, other acknowledgements unchanged. | P §4.3; core and sequential, ExactFacts, delete witness. |
| FR-05 clear history | **Proven; Boundedly Checked.** All and only original visible messages, including outgoing/acknowledged; one atomic effect. | P §§3.2,4.3,5; core_bulk, both_conversations, scenario_clear; partial/retarget controls. |
| FR-06 reminder set | **Proven; Boundedly Checked.** Inactive guard and new uncancelled setting. | P §4.4; reminder configurations and independent ORem oracle. |
| FR-07 reminder clear | **Proven; Boundedly Checked.** Active guard, original causal cancellation only. | P §§3.1,4.4; reminder_reset/scenario_reminder; concurrent-cancellation control. |
| FR-08 queries | **Proven; Boundedly Checked** projections. Complete ordered visible records and consistent K summaries; state unchanged. | P §4.5, A §4 and pseudocode §5; Obs and StrongConvergence. Pure list construction/query purity are by construction; no production index or API tested. |
| FR-09 local completion, validity, atomicity | **Proven; Boundedly Checked** semantic transitions. Finite local work without a remote wait; guards at original pre-state; whole bulk/auto effects before publication; remote validity not rechecked. | P §5; Local/Incorporate, target oracle, partial-effect control; Transfer.AtomicObject. Low-level durable transactions are an implementation contract. |

### 6.2 Semantic requirements

| Requirement | Evidence category and result | Evidence |
|---|---|---|
| SR-01 account-wide effects | **Proven; Boundedly Checked.** Every accepted acknowledgement, deletion and reminder update reaches all fixed members. | P §8; CoreLiveness properties, Transfer, isolation invariant. |
| SR-02 observed-state targets | **Proven; Boundedly Checked.** Original targets never expanded using receiver history or ordering keys; auto effects are separate dots. | P §§3,4.2–4.3; OriginTargets/ExactFacts/AutoCausality; core_late; retarget control. |
| SR-03 clear versus individual deletions | **Proven; Boundedly Checked** union semantics. Same fixed target gives identical final deleted-ID union; no claim of equal intermediate states/cost. | P §4.3; core_bulk and exact target/deletion interpretation. |
| SR-04 reminder independence | **Proven; Boundedly Checked.** Disjoint message and reminder effects, including empty histories and zero unread. | P §4.4; independent fact oracle and per-operation frame; reminder-only and seeded populated configurations. |
| SR-05 concurrent reminder semantics | **Proven; Boundedly Checked.** Causal preceding settings cancelled, concurrent settings preserved. | P §4.4 max-vector lemma; ORem, scenario_reminder, reminder mutant. |
| SR-06 message identity, replication, complete records | **Proven; Boundedly Checked.** Fresh event dots do not duplicate message identity; source responsibility persists; visible data complete; omitted payload only for deleted messages. | P §§4.1,7–8; duplicateAdmission/duplicateDelete witnesses, payload invariants, Retention/Transfer. External re-delivery is not required. |

### 6.3 Correctness requirements

| Requirement | Evidence category and result | Evidence |
|---|---|---|
| CR-01 strong convergence | **Proven; Boundedly Checked.** Join-derived query projection determined by incorporated updates/causality. | P §6; StrongConvergence and independent ExactFacts. Auto effects included; Active excluded. |
| CR-02 eventual incorporation/convergence | **Proven; Boundedly Checked.** Fixed-ticket fair-loss progress, finite causal induction and retained payloads; continues despite new work. | P §8; two CoreLiveness configurations, Transfer with unbounded churn, scenario temporal checks. Unbounded multi-update case uses written induction. |
| CR-03 uniqueness/membership | **Proven; Boundedly Checked** ID-set abstraction. One instance per immutable ID, fixed conversation. | P §4.1; ExactFacts/typing, repeated acceptance controls. Fixed valid input mapping is by construction. |
| CR-04 visibility/preservation | **Proven; Boundedly Checked.** Visible iff accepted and undeleted; complete local records; never-deleted admission eventually present everywhere. | P §§4.1,7.2,8.3; ExactFacts/PayloadSafety, Retention, CoreLiveness. |
| CR-05 no resurrection | **Proven; Boundedly Checked.** Permanent per-ID deletion survives replay, new acceptance and cleanup. | P §§4.3,7; NoResurrection, Retention.PermanentDeletion, resurrection/forget controls. |
| CR-06 acknowledgement correctness/monotonicity | **Proven; Boundedly Checked.** Exactly applied original FR-03 targets, never reversed. | P §4.2; ExactFacts.OH, AutoCausality; ackDelete witness. |
| CR-07 unread accuracy/active zero | **Proven; Boundedly Checked.** Count equals visible unacknowledged incoming IDs, active count zero. | P §4.2; UnreadExact/ActiveZero, duplicateCount/noAuto controls, open7/close7. |
| CR-08 repeated-update safety | **Proven; Boundedly Checked.** Idempotent replay and equivalent future continuation; fresh user/acceptance events remain distinct. | P §6; Replay and duplicate delivery witness; exact fact/count checks; semantic join idempotence. |
| CR-09 delivery-order independence | **Proven; Boundedly Checked.** Fixed contributions commute; causal buffering defined/enforced; equal update sets have equal result. | P §§3.1,6; arbitrary delivery/inter-origin order, StrongConvergence, crossCausalBuffer and noCausal control. |
| CR-10 sequential correctness | **Proven; Boundedly Checked.** Induction on causal total order matches each operation. | P §§4–5; Sequential with four calls, NoConcurrency plus main invariants. |
| CR-11 stable message order | **Proven; Boundedly Checked** pure sorted projection. | P §4.5; Obs uses sparse stable Key, visibility set filters deletions. Actual display index correctness follows its stated exact ordered-map contract. |
| CR-12 accepted-operation preservation | **Proven; Boundedly Checked.** Source retains responsibility until incorporation, summaries preserve effects; supersession only as specified. | P §§6–8; ExactFacts/CausalClosed, Retention header responsibility, Transfer retention, current liveness. |
| CR-13 conversation isolation | **Proven; Boundedly Checked.** Every transition frames all untargeted query projections, including prior conversation on switch. | P §4.5; ConversationIsolation, both_conversations, scenario_clear, switch and twoConversations witnesses. |

### 6.4 Design constraints and required cost analysis

| Requirement | Evidence category and result | Evidence |
|---|---|---|
| DC-01 CRDT core | **Proven.** Explicit inflationary product join, associative/commutative/idempotent semantics. | A §7, P §6; finite convergence supports rather than defines the algebraic argument. |
| DC-02 no global lock/barrier/consensus for completion | **Proven** by control/data dependency inspection. | P §5,9; pseudocode local transactions contain no remote wait. All-member receipts gate cleanup only. |
| DC-03 no central management-order authority | **Proven** by construction. | Per-origin local dots and contexts; independent source streams. Ghost log is verification history, not an implementation authority. |
| DC-04 no physical-clock/max-delay reliance | **Proven** by construction and progress argument. | Logical prefix counters, original causal contexts, external stable message order, fair-loss retries; P §§3,8–9. |
| DC-05 explicit design/proof | **Proven** as artifact-completeness claim. | D-03/D-04 define all algorithms and critical primitive contracts; D-05 supplies arguments; no library name replaces a transition rule. |
| ER-01 computation | **Proven** corrected conditional bounds, including nested map work and per-record lookups; **Experimentally Observed** query/mutation and reproduced audit comparison/allocation kernels. Production timing remains Unverified. | A §10; C §§3,5–6; D-08 §§3,9 and AUD-001/AUD-002; local bulk reset distinguished from remote subset erasure. |
| ER-02 communication | **Proven** analytical accounting; **Experimentally Observed** serialized-cost comparisons in D-08, with production throughput Unverified. | A §10; payload versus metadata/packet overhead, new/incremental/reconnection work, repeat fixed packets. Under arbitrary finite loss there is no finite worst-case retransmission multiplier or latency bound. |
| ER-03 storage/replication availability | **Proven; Boundedly Checked** safety mechanisms. | A §§9–10, P §§7–8, Retention/Transfer. Visible complete records, other retained payloads and metadata counted separately; source responsibility and safe deleted-payload omission explicit. |
| ER-04 metadata growth | **Proven** analytical bounds and unbounded-growth limitations. | C §§3,5–7; A §10 covers repeated opens/clears, duplicate admissions, old target roots and disconnected source-header backlog. No lifetime constant-space claim. |
| ER-05 safe historical removal | **Proven; Boundedly Checked.** All-member receipt/header rule, stable-deletion certificates, pin/memo/tree rules; permanent ID facts retained against later duplicates. | P §7; Retention and TargetGraph; negative early-retire/GC/forget/pin/memo controls. |
| ER-06 equivalent-semantic reference comparison | **Proven** as symbolic comparison under stated data-structure/workload models; **Experimentally Observed** optimization evaluation in D-08, including alternative-favorable cases and explicit limits. | C §§4–7 compares full-state frozen snapshots, explicit target arrays and shared target trees under the same business semantics. Costs include correctness-preserving retry/retention. |

The computational checks here do not constitute application performance measurements. The Python AVL timings and TLC timings measure verification work, not chat synchronization throughput. Optimization objectives have no invented pass/fail threshold and are tracked separately from safety.

### 6.5 Mandatory prose, assumptions, scope, and deliverables

| Source | Compliance/evidence status |
|---|---|
| §§2.1–2.4 scope, feasibility, every valid history | **Proven** at the algorithm level by D-05 under the fixed membership/conversation and retained-state assumptions. Local active state, both directions and account-only deletion are modeled. No finite model bound is proposed as a product restriction. |
| §3.2 original pre-state targets; remote original effect; every observable intermediate state; eventual guarantees without deadline | **Proven; Boundedly Checked** by snapshot targets, atomic publication and per-transition invariants. Internal chunk/node processing is not observable partial application. No convergence deadline is claimed. |
| §4 logical identity, incorporation versus receipt, causal definition, automatic-trigger edge | **Proven; Boundedly Checked** by dot/V distinction, retained inbox, new auto dot and AutoCausality. Message identity differs from acceptance-event identity. |
| A-01–A-06, A-08–A-09, A-11–A-12 | **Assumptions**, not discoveries from TLC. Fixed finite identities/conversations, valid immutable records, trusted functioning retained replicas and finite local resources define the allowed environment. Zero-seed checks implement A-11; seeded checks are labeled reachable prefixes. Source retention and nonblocking local computation are algorithm obligations checked/proved separately. |
| A-07 and A-10, plus the final §5 paragraph | A-07's reachability/local fairness/fair-loss conditions are explicit in §4; dissemination is proved rather than assumed. A-10 is met without physical clocks. No new restrictive environment assumption or business change is proposed. Local atomic/exact primitive contracts refine the algorithm's responsibility; they are not a reliable-network assumption. |
| §9 freedom and mandatory constraints | D-03 explains chosen representation/topology/encoding; D-04 defines them; DC rows above supply evidence. A relay is compatible with the transport endpoint abstraction. |
| §10 required parameters, worst case versus workload/amortized costs, priorities and quantitative baseline | **Proven** analytical accounting in D-03 §§2–7 and D-04 §10. Parameter definitions and limits stated; useful bytes distinguished from arbitrary retransmission cost. **Experimentally Observed** Stage 4 optimization/evaluation in D-08; objectives have no invented numeric acceptance threshold. |
| §§12–14 discovery, technical/business decisions and independent interaction analysis | D-01/D-02 cover semantics, proof targets and 28 histories; D-03 records technical choices and alternatives. No material ambiguity or required restrictive assumption found. D-06 adds executed interaction/counterexample evidence and distinguishes model repairs from specification changes. |
| §15.1 candidate evaluation | D-03 compares materially different feasible representations/incorporation methods, correctness, workloads, long-term costs and alternatives. No candidate is rejected solely for proof effort. |
| §15.2 complete definition | D-04 specification/pseudocode define state/init, queries, all local operations, identity, causal incorporation, fair synchronization, CRDT laws, cleanup, and critical library contracts. D-05 checks these components; focused models address omitted essential mechanisms. |
| §16.1 arguments and mandatory coverage | D-05 plus this matrix: safety, sequential/local behavior, convergence/progress, local/remote/cleanup preservation, implementation versus abstract invariants, constraints/costs separately. **Proven** subject to the stated proof scope. |
| §16.2 valid TLA+, execution, correspondence, expansion, reachability, controls, failure/repair record | **Boundedly Checked / Experimentally Observed.** Current 23 checks, 19 mutants, 24 witnesses; commands/raw outputs archived; three-replica concurrency, both directions/two conversations and relevant recovery included. Models supplemented compositionally where details are abstracted. Limits remain explicit in §8. |
| §17 D-01–D-07 | Required files exist in the Stage 1/2/3 directories. D-07 includes ChatHistory.tla/ChatHistory.cfg plus component/scenario models, all configs, scripts, raw evidence and this report. D-08–D-10 are complete in Stage 4; D-10 is the final six-column requirement matrix. |
| §18 acceptance criteria | Current requirements/design/proof/bounded-evidence coverage supplied. Whole-package acceptance is provisional until subsequent assigned work and independent human review finish; this agent does not grant final acceptance. |
| §19.1 current reproducible evidence | All selected model/config/design hashes and archived input snapshots validated by build_evidence.py. Historical evidence kept separate. No conversation history is needed to reproduce commands or interpret bounds. |
| §19.2 evidence categories | Each numbered mandatory requirement and relevant prose obligation is mapped above. Fault controls are labeled Violated variants, not successful selected designs. Component-level Not Applicable never substitutes for system evidence. |
| §20 decisions, revision, resources, continuity, review | One agent/session; only permitted artifact paths modified; no input packs/prompts changed. Observed TLC limits/errors retained and repaired; no self-imposed timeout used to leave assigned checks unfinished. No approval-dependent semantic change. Progress, limits and later obligations reported. |
| §21 staged organization | This Stage 3 verification package is updated for the final Stage 4 candidate. Earlier baseline artifacts remain preserved; all assigned stages are complete and independent human review remains pending. |

Inter-account transmission, external initial delivery success, dynamic membership, crashes/storage loss, malicious input, physical erasure, and UI behavior are **Not Applicable** to the specified algorithm: their responsibility lies with the explicitly out-of-scope environment or external messaging system in §2.3/A-04. Complete message replication *after admission* is in scope and has separate SR-06/CR-02 evidence; it is not delegated back to that external system.

## 7. Reproduction, tools, and evidence integrity

All commands run from `C:\Users\23359\Desktop\CRDT\workspace\stage_3`. Text files are UTF-8. The installed executables are used by absolute path:

```text
Python: C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe
Java:   C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot\bin\java.exe
TLC:    C:\Users\23359\Desktop\CRDT\.tools\tla2tools.jar
```

The actual TLC banner is **TLC2 Version 2026.11.28.004411 (rev: 40a7882)**. Logs report Eclipse Adoptium Java 21.0.13.1, 64-bit Windows 11, one worker. The JVM requests a 1536 MB maximum heap with ParallelGC; the TLC banner reports 1365 MB heap and 64 MB off-heap. Seed 20261201 and fingerprint polynomial 0 are fixed for reproducibility. Version/hash, flags and heap are recorded for each run.

For example, the exact argument structure used by [run_tlc.py](run_tlc.py) for the main check is:

```text
"C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot\bin\java.exe" -Xmx1536m -XX:+UseParallelGC -cp "C:\Users\23359\Desktop\CRDT\.tools\tla2tools.jar" tlc2.TLC -workers 1 -seed 20261201 -fp 0 -coverage 1 -deadlock -metadir "C:\Users\23359\Desktop\CRDT\workspace\stage_3\raw\ChatHistory_c3.states" -config "C:\Users\23359\Desktop\CRDT\workspace\stage_3\ChatHistory.cfg" "C:\Users\23359\Desktop\CRDT\workspace\stage_3\ChatHistory.tla"
```

The process environment sets `JAVA_TOOL_OPTIONS=-Dfile.encoding=UTF-8`. Every `raw/<run>.command.json` contains the exact Windows command line, argument list, working directory, input hashes and start time. Its `.result.json` records completion time, exit/result classification, counts, violated properties and version; `.out` preserves complete output and action coverage. `.inputs/` preserves the then-current local model dependencies, config, runner and Stage 2 design files. The installed JAR is identified by hash, not copied. Counterexample traces are also extracted into `.trace.txt` for convenient review; the original `.out` remains authoritative.

The managed PowerShell environment had a provider-resolution failure with direct native invocation. [launch_python.ps1](launch_python.ps1) uses an explicit .NET process launch with redirected output and no visible window; Python then launches Java by absolute path. Use a fresh run suffix to preserve all existing evidence:

```powershell
$launcher = [ScriptBlock]::Create((Get-Content -LiteralPath 'C:\Users\23359\Desktop\CRDT\workspace\stage_3\launch_python.ps1' -Raw -Encoding UTF8))
& $launcher -PythonArgs @('run_suite.py','core','review1')
& $launcher -PythonArgs @('run_suite.py','focused','review1')
& $launcher -PythonArgs @('run_suite.py','liveness','review1')
& $launcher -PythonArgs @('run_suite.py','scenarios','review1')
& $launcher -PythonArgs @('run_suite.py','more','review1')
& $launcher -PythonArgs @('run_suite.py','negative','review1')
& $launcher -PythonArgs @('run_suite.py','witness','review1')
& $launcher -PythonArgs @('run_suite.py','optimization','review1')
```

`run_suite.py` prints each result and the list of unexpected outcomes. The negative and witness suites expect a counterexample; they do not expect a healthy-variant safety pass. A single fresh main run can instead be launched with `@('run_tlc.py','ChatHistory.tla','ChatHistory.cfg','--name','ChatHistory_review2')`. The launcher accepts whitespace-free arguments only; the supplied relative filenames satisfy this contract. Executable/working-directory paths containing spaces are passed using ProcessStartInfo and Python's argument arrays, not shell interpolation.

The saved configs are authoritative. `prepare_configs.py`, `prepare_scenarios.py`, and `prepare_more.py` document their generation if regeneration is wanted. They write artifacts only. `avl_checks.py` reproduces the supplement and writes its result JSON. `build_evidence.py` regenerates the index/table for the existing run names explicitly selected in current_selection.json; it verifies expected outcomes, empty completed queues, current model/config/JAR/design hashes and exact archived snapshots. Newly suffixed reruns do not silently replace the reviewed selection. `archive_existing.py` is a historical one-time archival utility and is not part of the normal reproduction sequence.

The supplement and evidence audit use the same launcher:

```powershell
& $launcher -PythonArgs @('avl_checks.py')
& $launcher -PythonArgs @('build_evidence.py')
& $launcher -PythonArgs @('audit_package.py')
```

The AVL script writes the fixed `raw/avl_checks.result.json` path, so preserve that file first if retaining the original timing alongside a rerun. `audit_package.py` additionally checks required deliverables, UTF-8 decoding, relative document links, requirement-row coverage, published hashes, and the AVL code/design hashes; it writes `package_audit.json`.

Current authoritative SHA-256 identities are:

| Artifact | SHA-256 |
|---|---|
| Stage 2 candidate_designs.md | `6c648d859004e02eaec7f74d4805813167035ea20c093178443f1d7c30f6955e` |
| Stage 2 algorithm_specification.md | `65b50588e62d0aaa2fec3834690e2f3882f25e20a93209f0cad530edb57f1d45` |
| Stage 2 pseudocode.md | `86fb1d677b13000182808bd637612683c2145a60ecd7169bc76498d487870f24` |
| ChatHistory.tla | `09719c02dac5d5d5c1b269ce1ec99b0ba7ab5acc231543d450d064951d63cd6d` |
| Installed tla2tools.jar | `df7cef5d37bcca879817424c001696e07fd094d68a72690449af3045fd972469` |
| avl_checks.py | `4dbbd858387fa56fccf1d52e21bfb9378fed4cb05407d2c8ec307a06e1b2b35f` |

Per-run records identify all component/config hashes as well. The evidence audit passed on the final saved model/config/design files. The current analytical reports explain those unchanged artifacts; no model edit occurred after their selected passing checks.

## 8. Remaining limits, obligations, and stopping basis

The assigned Stage 3 exploration goals are complete: small exhaustive checks were expanded to three-origin concurrency, both directions in both conversations, bulk targets, active switching, automatic effects from both sources, causal buffering, recovery, cleanup, sequential histories, and temporal checks. All selected runs completed; no simulation substitutes for an incomplete exhaustive run. The observed TLC formula/memory limits led to justified model decomposition and fairness compilation, followed by completed reruns at the same heap setting. Work stops for the requested stage review, not because of an arbitrary elapsed-time limit.

The remaining verification limits are explicit:

- The models are compositional finite abstractions, not one machine-checked refinement from arbitrary-size byte transport/AVL storage through all user operations. D-05 provides the connecting general arguments. Larger N, histories and causal backlogs are covered by those arguments, not by the listed finite TLC counts.
- TargetGraph verifies a fixed shared graph's fetch/pin/memo semantics; AVL construction has a written structural argument and executable supplement. Neither constitutes a machine-checked theorem for every possible tree.
- Transfer verifies a fixed finite object ticket under arbitrary repeated loss and infinite unrelated work. Fair scheduling across unboundedly many newly appended obligations, finite causal-past induction and source-window progress are written algorithm proofs.
- No production storage engine, parser, thread scheduler, byte serializer or query-index implementation exists in this task. Their conformance to the explicit primitive contracts is **Unverified implementation work**, not evidence of a semantic defect or a missing assumed reliable external archive.
- Stage 4 optimization, quantitative evaluation and D-08–D-10 are complete. Production implementation conformance and unbounded machine-checked refinement are not claimed. Independent human acceptance remains pending.

There is no unresolved selected-algorithm counterexample, pending semantic decision, unavailable required tool, or ongoing check at this review point.

## 9. Final optimization checks and evidence selection

The final selected run names are in [current_selection.json](current_selection.json); [run_results.md](run_results.md) gives their actual counts/times and full raw links. Every original core, sequential, scenario, liveness, transfer, retention, target, fault and witness configuration was rerun with the saved final design. The twelve main invariants include ReminderCacheExact. ExactFacts independently checks the cached reminder result against original setting/clearing events.

| Added check | Model/bound and result | Evidence |
|---|---|---|
| Empty-certificate stream | Three replicas, two admitted messages in C1; five valid source deletion events: empty C2 clear, delete first C1 message, empty C2 clear, delete second C1 message, empty C1 clear. Causal prefix receipts, retirement, certificates, payload cleanup and abstract fair service explored. Type/ExactDeletion/VisiblePayload/ReceiptTruth/CertificateTruth/Consecutive/NoEmptyCertificate/ExactCertificates/RetainedObligations and Progress passed in 1,496 states. | [EmptyCertificates.tla](EmptyCertificates.tla), [EmptyCertificates.cfg](EmptyCertificates.cfg), [output](raw/EmptyCertificates_c3.out) |
| Ephemeral completed target | TargetGraph's same four-node/two-request graph, KeepLatest=FALSE; pending pins remain. All safety assertions and EventualProcessing passed in 122 states. | [target_ephemeral.cfg](target_ephemeral.cfg), [output](raw/target_ephemeral_c3.out) |
| Missing reminder cache decrement | Valid clear after the seeded setting; ExactFacts violated in 2 states, as intended. | [trace](raw/negative_reminder_cache_c3.trace.txt) |
| Certificate numbering gap | Using delete-dot numbers after an omitted empty certificate violates Consecutive in 229 explored states. | [trace](raw/negative_certificate_gap_c3.trace.txt) |
| Empty omission reachability | First empty deletion retires after all-member receipts while certificate sequence remains zero; expected NoWitness violation reached in 57 states. | [trace](raw/witness_empty_certificate_c3.trace.txt) |

EmptyCertificates starts from a valid reachable source prefix, not A-11; the normal unseeded core checks retain A-11 coverage. Its abstract delivery/receipts are discharged by the unchanged fixed-packet Transfer argument. It changes no logical deletion targets. TargetGraph keeps the original KeepLatest=TRUE configuration for business target caching and adds FALSE for completed GC caching. The new representation choices are proved in D-05 §10. No new reliability/fairness assumption was added.

The first EmptyCertificates_s4 attempt failed semantic parsing because an unspaced `=<<>>` assignment was tokenized as an operator expression. Its raw input/output are preserved. Spacing was repaired; EmptyCertificates_c3 completed. This was a model-authoring defect, not an algorithm counterexample. The final full suite and the AVL supplement have completed; no counterexample remains against the selected candidate.

Stage 4 [D-08](../stage_4/complexity_analysis.md), [D-09](../stage_4/limitations.md) and [D-10](../stage_4/traceability_matrix.md) complete cost/optimization evidence, limitations and final traceability. The final package audit checks all ten deliverables, document links, requirement rows and exact evidence/experiment identities. The historical Stage 3 baseline results are preserved, not relabeled as final-model results.

## 10. Final all-admitted payload-retention refinement

The retained payload optimization adds a local monotone allAccepted bit established by all-peer APPLIED receipts for an own-origin ADMIT, or by a stable deletion certificate. Payload release still requires local permanent deletion. Every destination has already accepted the ID and therefore has its complete record while visible or permanent deletion; no source bytes remain needed for future duplicate admissions. D-05 §11 supplies the general induction and fixed-ticket availability argument. No new packet, logical dot, causal edge or restrictive assumption is introduced.

The main Reclaim action now admits local deletion plus global acceptance as a safety overapproximation. The actual receipt evidence is checked in the extended Retention model: AcceptedEvidenceTruth and the existing visibility, header/payload responsibility, no-resurrection, certificate and progress properties pass in 7,337 states. [Current output](raw/Retention_c3.out) is tied to the final saved design. [The early-release fault](raw/negative_early_accepted_c3.trace.txt) is detected by PayloadResponsibility; [the valid early-release witness](raw/witness_early_payload_c3.trace.txt) frees a deleted source copy while another member has not applied deletion. Certificate release remains the fallback for replicas without allAccepted evidence.

All 23 positive checks, 19 controls and 24 witnesses in current_selection.json are fresh completed runs matching the current model/config/design hashes. The prior C0/C1/C2 results are historical. The Stage 4 cost simulator and timing kernels are separately rerun against current code/design identities; the final audit records their verification. No unfinished run or unresolved selected-design counterexample is excluded from the final status.

## 11. Independent audit response and complete local clear refinement

AUD-001 is addressed by correcting the computation analysis, and AUD-002 by the guarded originating ClearHistory specialization. The Stage 2 design is C3. D-05 §12 proves that common permanent fact/cleanup/memo traversal followed by one empty-index/unread reset refines individual erasure over exactly the entire original visible history. Outbox/KeepRoot retain that unchanged immutable target. The local-only dispatch never appears in an update or enables a remote subset reset. Logical dots, causal contexts, predicates, business joins, remote incorporation, packet service and all fairness assumptions are unchanged.

The primary ChatHistory model is unchanged because it already abstracts the local clear as an exact-set atomic deletion. Its derived query sorting is not evidence about stored index reset. The added [ClearRefinement.tla](ClearRefinement.tla) with [ClearRefinement.cfg](ClearRefinement.cfg) compares a recursive per-ID deletion implementation and the bulk implementation using separate stored visible/incoming/history sets and unread fields. Constants give three IDs (incoming/outgoing C1, incoming C2), two conversations, arbitrary well-formed initial accepted/ack/deleted/storage-safe subsets and reminder/active states, and at most three total actions. An originating clear is optional and occurs only at step zero; remote-subset deletions and subsequent admissions supply the other actions. Initial states overapproximate reachable storage knowledge; this is a refinement check, not a replacement for the core empty-state histories. Old-ID and fresh-ID continuations can trigger active automatic acknowledgement. Source target ownership and other-conversation frames are explicit; shapes, actual source traffic and node closure are supplied by TargetGraph, core/Transfer and the AVL tests rather than claimed inside this small component.

The completed [positive run](raw/ClearRefinement_c3_repeat2.out) exhausts 46,500 states and checks TypeOK, SameState, DerivedIndexes, TargetOwnership and Isolation. The [remote-subset reset fault](raw/negative_clear_remote_c3_repeat1.trace.txt) and [skipped deletion-fact fault](raw/negative_clear_facts_c3_repeat1.trace.txt) violate SameState; the [lost original target pin](raw/negative_clear_pin_c3_repeat1.trace.txt) violates TargetOwnership. The [bulk clear then fresh admission witness](raw/witness_clear_late_c3_repeat1.trace.txt) violates its intentionally false NoWitness assertion. No liveness property is newly claimed by this component; all existing temporal checks are rerun unchanged against C3 hashes.

The auditor's unchanged map and clear probes are incorporated under [audit_001_response](../stage_4/audit_001_response/run_probes.py). Their [evidence record](../stage_4/audit_001_response/probe_evidence.json) binds exact scripts/current AVL and C3 design hashes to reproduced results: 70,240 finite clear/continuation comparisons pass, and measured target-node allocations fall from 53,058 to zero at 4096 IDs. These kernels do not simulate the protocol or prove arbitrary tree sizes. The map probe counts deterministic balanced-map comparisons, addressing the previously unsupported additive bounds; closure/extrema and second-index omissions are explicitly disclosed in D-08 §9. The integrated C3 cost run covers 13 workload instances including clear/regrow, with per-synchronization semantic checks and matched logical-history digests across C2/C3.

Two newly authored model defects were found before successful checks: the first draft referenced a bound variable in another domain of the same quantifier, and the second draft omitted parentheses around a disjunction on the right of a primed Boolean assignment, leaving one successor variable unspecified. Their [semantic-error output](raw/ClearRefinement_c3.out) and [incomplete-state output](raw/ClearRefinement_c3_repeat1.out) are preserved; both are model/abstraction defects, not valid algorithm counterexamples. The corrected model reran all five focused configurations. These failures and older C2 runs are historical, not counted as passing C3 evidence.

Reproduce the new formal group with the Stage 3 launcher using `run_suite.py audit_clear review1`. Reproduce the auditor kernels with the Stage 4 launcher using `audit_001_response/run_probes.py`. All established groups were also rerun; the final selection is 23 exhaustive positive checks, 19 detected controls and 24 reached witnesses. The evidence index records 196 historical runs separately. No required check is left running or omitted because of these repairs. Independent auditor re-review and human acceptance remain separate review steps.
