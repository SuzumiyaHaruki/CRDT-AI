# D-01 — Requirements Analysis

Requirements version: **1.9**. Experiment: **2**. Run: **stage_1_002**. Algorithm revision: **null (no algorithm selected)**. Authorized stage: **1**. Language: English.

## 1. Scope and result

This analysis uses only the Stage 1 prompt and English input pack supplied in the request. There are no approved predecessor files, pending human decisions, or revision feedback. The report schema was read at its explicitly supplied path. No full requirements document, other stage material, experiment archive, or unrelated repository content was consulted.

**No new material ambiguity, contradiction, or impossibility was found in the supplied requirements. No business clarification is proposed and no Stage 1 blocker is identified.** This is a requirements-level conclusion, not a claim that a concrete algorithm has been constructed or verified. The explicit distinction between local active status and replicated acknowledgement resolves the apparent tension between active-conversation unread zero and strong convergence. EX-02a and EX-02b are established semantics, not alternative interpretations awaiting selection.

D-02 supplies an abstract event semantics, invariants, and proof obligations. Its sets and relations are specification witnesses, not proposed storage, CRDT components, wire formats, or merge rules. This stage does not select a concrete CRDT or implement an algorithm. Independent review and any subsequent stage authorization remain outside this deliverable's completion criteria.

## 2. Classification and traceability

| Class | Source IDs or sections | Consequence for formalization |
|---|---|---|
| Population and initial conditions | A-01, A-02, A-11 | Fixed finite replicas and conversations, at least two of each; known participants; empty histories, absent acknowledgements/deletions, inactive reminders and local active status initially. |
| Message environment | A-03, A-04 | Globally unique immutable identity; complete valid initial records; stable total order per conversation; duplicates and out-of-order arrivals permitted. External dissemination stops being an assumption after admission. |
| Availability and transport environment | A-05, A-06 | Independent local work, arbitrary finite delays and repeated disconnections; no simultaneous-online requirement or delay bound. Safety applies during partitions. |
| Progress environment | A-07 | Eventual reachability, fair processing, and fair loss for a repeatedly transmitted fixed packet support conditional liveness. They do not themselves prove dissemination. |
| Trust, retention, resources, time | A-08, A-09, A-10, A-12 | Trusted replicas with retained state and sufficient local resources for finite executions; no physical-clock basis for causality. No extra environmental assumptions are introduced. |
| Functional state changes | FR-01–FR-07 | Admit either message direction; manage local active status and account acknowledgements; delete exact visible targets; manage independent reminders with local preconditions. |
| Functional observations | FR-08 | Complete ordered visible records, exact unread count, reminder state, and one consistent summary per conversation; queries are pure. |
| Local progress and transition discipline | FR-09 | Finite local completion without remote acknowledgement; atomic local and remote effects; original bulk targets applied together; active visibility and any required automatic acknowledgement appear together. |
| Replicated application semantics | SR-01–SR-06 | Account scope, original target sets, clear/delete final equivalence, reminder independence, causal cancellation of settings, and message-level identity and payload responsibility. |
| Safety and observational equivalence | CR-01, CR-03–CR-13, safety part of CR-04 | Equal incorporated effects and abstract causality imply equal account queries; every observable state satisfies visibility, uniqueness, permanence, acknowledgement, unread accuracy, duplicate safety, order independence, sequential behavior, preservation, and isolation. CR-12 also entails eventual preservation together with CR-02. |
| Conditional liveness | CR-02; eventual clauses of CR-04; SR-01 | Every accepted update is eventually incorporated everywhere even with ongoing updates; undeleted admitted records eventually become visible everywhere; quiescence leads to convergence. |
| Mandatory design constraints | DC-01–DC-05 | CRDT principles; no global locks, barriers, per-operation consensus, central management ordering/approval, correctness dependence on physical clocks or delay bounds, or unexplained library substitution. |
| Required cost analysis | ER-01–ER-06 | Future design evidence must analyze computation, communication, payload retention, metadata growth, safe removal, and a semantics-equivalent reference. These are mandatory analyses, not performance thresholds. |
| Optimization objectives | Section 10.2 | Reduce avoidable traffic, bulk-operation costs, redundant data, and query/local costs subject to correctness; no numeric pass/fail threshold is supplied. |
| Scope and process | Sections 2–3, 12–14, 20–21 | Analyze every valid history, distinguish choices from business changes, report material issues, and stop after the two Stage 1 deliverables. Out-of-scope exclusions are intentional. |
| Established illustrations | EX-01, EX-02a, EX-02b, EX-03 | Useful witnesses of general rules, not the extent of the specification. |

The classification distinguishes safety (a forbidden observable prefix must never occur), local termination (completion after finite local work), and conditional eventual behavior (dependent on A-07 and retention). A replica need not have the same account state as a partitioned replica that has incorporated fewer updates.

## 3. Established semantic commitments

1. **Identity has two levels.** Distinct external acceptance events may concern the same message identifier and have different causal predecessors. They represent one message. A retransmitted logical update keeps its identity and effect. A repeated user invocation is a different event and must satisfy its own local precondition (SR-06, CR-03, CR-08).
2. **Opening observes a local snapshot.** It acknowledges precisely the incoming messages visible in the selected conversation immediately before opening. A previously acknowledged incoming message may be in that target set. Outgoing messages are excluded. Switching ends the old conversation's active status without changing its account data (FR-03, SR-02, CR-13).
3. **An open conversation continues to acknowledge.** Every incoming message newly visible there through either source must already be covered by an applied acknowledgement or acquire a new local acknowledgement in the same observable transition. The visibility-producing update causally precedes that new acknowledgement, even within one atomic transition. This does not enlarge the original opening's target set (FR-03, FR-09, SR-02).
4. **Closing is local and does not undo reading.** It ends automatic acknowledgement on that device. Disconnecting or reconnecting alone does not close anything. A message becoming visible after close is not acknowledged on the strength of the earlier opening; an independent acknowledgement applied elsewhere can still cover it (FR-03, CR-06).
5. **Deletion is a permanent per-identifier effect.** DeleteMessage targets its single locally visible message. ClearHistory targets all locally visible messages in that conversation, in both directions and regardless of acknowledgement. Neither affects other identifiers or erases acknowledgement evidence. A target cannot resurrect after any later delivery (FR-04–FR-05, SR-02–SR-03, CR-05).
6. **Reminder clearing is causal cancellation.** A clear cancels all setting effects in that conversation that causally precede it. Concurrent settings survive. Causality includes transitive chains, including chains passing through other conversations. Reminder state is independent of message, unread, and active status (FR-06–FR-07, SR-04–SR-05).
7. **Applied and merely received are different.** Packet receipt does not by itself change account state or establish causal observation. A receiver applies the original update, never revalidates its local-user precondition or resamples its targets. Dependencies may be buffered or supported out of order, subject to finite local operation completion and eventual incorporation (FR-09, CR-09).
8. **Atomicity includes synchronization intermediates.** A query cannot observe a proper subset of one ClearHistory's effect, or an active incoming message before its required acknowledgement. Several complete remote updates may become visible together. An admission and deletion in the same transition need not expose the message between them (FR-09).
9. **Payload availability is part of correctness.** Every visible message has its complete local record. An acceptance without payload is allowed only when the message is already deleted locally or deleted in that transition. External redelivery cannot be required for replication. Ordering keys describe display order, not causal order or observed target membership (A-04, SR-06, CR-04, CR-11).
10. **Equal received packets are not the convergence premise.** Equal incorporated logical updates, including locally generated acknowledgements and their abstract causal relations, are the premise. Devices with different active conversations can generate different acknowledgements from the same received admission. Once the acknowledgement updates are also shared, account queries agree (CR-01).

Opening an already active conversation is covered by the same specified opening effect; its visible incoming messages are already acknowledged by CR-07. CloseConversation denotes leaving the active conversation. Behavior of invalid user invocations is outside valid histories, not a missing business rule. Empty target sets have no message effect; representing a redundant effect as a separate logical update is an internal granularity choice that must preserve the specified identities and causality of the updates actually accepted.

## 4. Material-issue assessment

The following are rejected interpretations or implementation pitfalls, not unresolved ambiguities in version 1.9.

| Candidate issue and affected IDs | Consequence or counterexample | Established resolution; clarification status |
|---|---|---|
| Treating opening as only a one-time acknowledgement (FR-03, FR-09, CR-07, EX-02a) | A phone remains open while an incoming message arrives through sync; displaying it unread violates active unread zero. | Produce a fresh automatic acknowledgement atomically unless an applied one already covers it. No clarification needed. |
| Treating opening as an account-wide permanent read cursor (FR-03, SR-02, EX-02b) | A lower-key message first seen after the device closes is incorrectly acknowledged. | Opening affects its exact snapshot; automatic acknowledgement depends on active status at visibility. No clarification needed. |
| Active status apparently conflicts with convergence (CR-01, CR-07) | Two devices receiving one admission appear required both to agree and to differ in unread count. | The active device adds an acknowledgement update. The incorporated update sets differ until it propagates. No clarification needed. |
| Re-evaluating a remote clear, open, or reminder precondition (FR-09, SR-02, SR-05) | A remote clear deletes an unseen extra message, or a valid clear is rejected because the local reminder is already inactive. | Apply the original fixed effect and original causality. No clarification needed. |
| Using a display-order prefix for targets (A-04, SR-02) | An unseen message with a smaller ordering key is acknowledged/deleted despite being outside the snapshot. | Target membership follows local visibility, with no prefix assumption. Technical compression must preserve exact membership. |
| Requiring payload for every deleted admission (SR-06, CR-04) | A deleted message whose payload was safely discarded could never be accepted elsewhere. | Deleted acceptance may omit payload; any visible acceptance requires it. No clarification needed. |
| Inferring delivery progress from fair loss alone (A-07, CR-02) | Continually changing packets may all be lost without violating the guarantee for a fixed infinitely repeated packet. | The eventual-incorporation proof must connect its actual retransmission behavior to A-07. This is a design proof obligation, not an added network assumption. |
| Assuming unbounded disconnection permits bounded metadata or age-based removal (A-06, A-09, CR-05, ER-04–ER-05) | A replica returns with an old message or setting after its suppression evidence was removed. | No bound on metadata is mandatory. Removal needs a valid safety argument, or the design must state that it cannot guarantee removal. No clarification needed. |

No earlier algorithm exists in the approved inputs, so there is no algorithm revision to reopen. No assumption of FIFO channels, exactly-once transport, bounded clock skew, finite update traffic, bounded outages, external history retention, or stronger fairness has been added.

## 5. Interaction analysis and manual traces

These are symbolic, manually checked histories, not executed algorithm tests. Each uses stable message identities. `R1`, `R2`, `R3` are replicas; `C1`, `C2` are conversations; `x -> y` is causal precedence and `x || y` is concurrency. Unless stated otherwise, conversations are inactive, listed incoming messages are unacknowledged, and no extra operations occur. Event histories of local user operations obey their preconditions. Each result follows from the abstract equations in D-02.

### H-01 — Still open during synchronization (EX-02a and external delivery)

R1 has five incoming messages in C1 and opens C1: the opening acknowledgement targets those five. R2, not viewing C1, admits two more incoming messages. When they become visible on R1 through synchronization while C1 remains active, the two admissions cause new acknowledgement effects. Each visibility-producing update precedes its triggered acknowledgement. There is no observable R1 state with positive C1 unread count. After all seven messages and all acknowledgements propagate, both unread counts are zero. The same reasoning holds for a new external delivery directly to active R1. Neither path changes C2 or reminders. R2 can have unread count two before receiving the new acknowledgements.

### H-02 — Closed before visibility (EX-02b)

Use H-01's first five messages, but R1 closes C1 before the two later messages become visible there. The original opening targets only five. Neither inactive device generates automatic acknowledgements for the other two. With all effects incorporated, unread count is two. The sender's creation time and ordering keys do not change this outcome. If packets arrived before closing but were only incorporated after closing, this remains the result: receipt is not visibility.

### H-03 — Switching, both message directions, and the transition boundary

R1 is active in C1 and has a visible incoming message in C2. Opening C2 acknowledges that C2 message and switches active status atomically; C1 account data is unchanged. An incoming C1 message becoming visible before the switch must be acknowledged; one becoming visible after the switch need not be. An incoming C2 message becoming visible after the switch must be acknowledged in its admission transition. An outgoing C2 message contributes to history but never unread. Closing C2 preserves all these acknowledgement effects and any reminder. This reasoning uses the order of logical transitions, not packet arrival time or wall clocks.

### H-04 — Snapshot holes and unseen messages under three replicas

R1 and R2 see incoming p and outgoing q in C1. R1 opens C1, targeting {p}, then closes it. R2 clears C1, targeting {p,q}. R3 has admitted incoming z, not visible to either at their operations; z's ordering key may precede p's. After synchronization, p and q are invisible and z remains visible and unread. The opening cannot cover z, the clear cannot delete it, and neither effect affects C2. This covers a causal chain at R1, a concurrent clear, both directions, a non-prefix target, and a third replica rather than only a pairwise conflict.

### H-05 — Duplicate logical updates versus independent duplicate admissions

R1 and R2 independently accept the same incoming message m with distinct event identities. Every history contains at most one m. R1 opens C1 to acknowledge m and then deletes m. Deliver duplicate copies of R1's opening, deletion, and admission to R2 in any packet order, interleaved with R2's original admission and later external repeats. Once R2 applies the deletion, m never becomes visible there again. Before deletion, m contributes either one unread unit or zero if acknowledged, never two. Previously applied acknowledgement is not reversed by deletion. The same identity argument applies to an outgoing message, whose unread contribution is always zero.

### H-06 — Whole-target atomicity and the limited clear/delete equivalence

Let C1 contain unacknowledged incoming a and b, acknowledged incoming c, and outgoing d. One ClearHistory targets {a,b,c,d}. At a replica where all four remain visible, incorporating this clear changes the whole history to empty and unread count from two to zero in one observable step. A state in which only a has been removed is not allowed as an intermediate effect of that clear. Four separately accepted, locally valid individual deletions may expose intermediate histories, but with no other relevant deletions their final visibility is identical. A receiver with additional message e deletes only {a,b,c,d}; e survives. Any active reminder stays active even with empty history.

### H-07 — Management updates delivered before the corresponding admission

At R1, admission of incoming m precedes opening acknowledgement a and deletion d. The network delivers a and d to R2 before the admission. One permitted design approach is to buffer until dependencies are available; another is to apply effects early while retaining sufficient causal and targeting information. Stage 1 selects neither. In the latter abstract case, acknowledgement already covers m, deletion already suppresses m, and subsequent admission cannot resurrect it; payload-free acceptance is permitted because it is deleted. In the acknowledgement-only variant, later visibility requires the complete record and has unread contribution zero. Packet receipt alone changes nothing in the buffering variant. Both approaches must eventually incorporate all accepted effects.

### H-08 — Three-replica reminder chains (extends EX-03)

Setting s0 has activated C1's reminder on R1 and R2. R1 clears it with q1, then sets it with s1, so s0 -> q1 -> s1. R2, still seeing s0, clears with q2; s1 || q2. On R3, deliver q2, s1, q1, and s0 in a reordered sequence, with duplicates. If incorporated out of order, cancellations must still be determined by original causality. Once all are incorporated, s0 is cancelled and s1 survives, so the reminder is active. A later clear q3 that observes the effective settings cancels s1 and deactivates it. If an additional setting s2 is accepted on an inactive replica concurrently with q3, s2 survives q3. No boolean overwrite or delivery-time ordering can substitute for this rule.

### H-09 — Transitive causal observation through another conversation

R1 accepts setting s for C1. R2 incorporates s and then accepts a valid message admission t in C2. R3 incorporates t before locally clearing an active C1 reminder with q. Thus s -> t -> q, including when an out-of-order design has not yet explicitly incorporated s at R3; R3 can already have a different effective C1 setting providing q's local precondition. q must cancel s when both are incorporated. Applying t alone must not change C1's account state: causal knowledge is not itself incorporation of all predecessor effects. If an implementation also incorporates predecessor effects in that transition, those are additional complete updates, each with its own target. Global causal knowledge and conversation isolation are compatible.

### H-10 — Overlapping histories, acknowledgements, and deletions

R1 sees incoming a and outgoing b in C1 and clears {a,b}. R2 sees b and incoming c and clears {b,c}. R3 sees incoming c and incoming e, opens C1 (acknowledging {c,e}), closes it, and separately admits outgoing f. After incorporation of all effects, a,b,c are deleted; e and f survive. The history contains their complete records in stable order and unread count is zero. Repeated delivery of either clear does not affect e or f. Acknowledgement of deleted c persists abstractly without making c visible. This three-replica history exercises overlapping bulk targets and an acknowledgement rather than reducing the analysis to disjoint operations.

### H-11 — Visibility, batch boundaries, and duplicate triggers

R1 has active C1. If a remote transition incorporates both admission of incoming m and its already accepted deletion, m is absent both before and after that transition and no new automatic acknowledgement for m is required. If admission instead becomes visible in an earlier transition, an acknowledgement is required then, even if deletion follows immediately. If admission and an existing acknowledgement are applied together, no extra acknowledgement is required. Re-delivering an already incorporated admission while m is visible or deleted does not make m newly visible. These histories can contain different newly generated updates; CR-01 does not assert equality for unequal update sets.

### H-12 — Repeated disconnection with retained local activity and payloads

R1 opens C1, disconnects, receives incoming m externally, and acknowledges m atomically because C1 is still active. R2 independently deletes an older visible message n. After reconnection, R1 incorporates n's deletion and R2 incorporates m and its acknowledgement. R1 disconnects again; an old copy of n's admission arrives after reconnection and cannot restore n. Neither connection event changes active status. While m remains undeleted, its complete record must remain available for eventual replication to an additional replica R3 without external help. Repeated cycles do not justify forgetting acknowledgements, deletion effects, causal reminder cancellations, or unsent updates by age.

### H-13 — Continuous traffic and queries

After disruption ends, R3 keeps creating valid messages while an older update u remains pending at R2. CR-02 still requires eventual incorporation of u; waiting for a quiet period or repeatedly replacing u's transfer with newer work is insufficient. Every actual observable prefix must satisfy D-02's safety equations, and QueryConversationList must contain all K conversations, including empty ones, with the same per-conversation values as QueryConversation at that state. Queries leave both replicated effects and local active status unchanged. This is a progress obligation, not a finite trace proving liveness.

## 6. Design freedom, constraints, and cost-analysis inputs

The future design may choose representation, CRDT family, update encoding and granularity, dependency handling, synchronization topology, query indexing, and safe compaction. Such choices must refine the fixed semantics above. Buffering remote updates does not authorize waiting for remote acknowledgement to finish a locally valid operation. Relays are permitted; management approval by a central sequencer is not.

The following would change the specification and would require a business decision if proposed: narrowing clear/open targets to a time or order prefix; making active status replicated; making reminder clearing cancel concurrent settings; permitting partial bulk visibility; depending on external message retrieval, expiry, bounded partitions, or synchronized clocks; or abandoning local completion during disconnection. None is proposed here.

For ER-01–ER-06, the required analysis parameters are N replicas, K conversations, visible and admitted message counts (per conversation and total), payload byte sizes, accepted logical update count (including automatic acknowledgements and distinct admissions), opening and clearing target sizes, pending synchronization work, and retained metadata. Analysis must separate message payload bytes from metadata, protocol overhead, and retransmissions; complete visible records from other retained data; and worst-case bounds from workload-dependent or amortized claims. Initial synchronization within the initialized population, incremental dissemination, and reconnection must all be considered without adding dynamic membership. Any reference baseline must preserve the same target, acknowledgement, reminder, atomicity, and payload semantics. No algorithmic costs or performance measurements are claimed in Stage 1.

## 7. Verification evidence and Stage 1 completion

Evidence label: **requirements 1.9 / experiment 2 / run stage_1_002 / algorithm revision null**.

- The supplied input pack was manually reviewed by requirement class and by interactions H-01–H-13. The result was the semantic commitments and material-issue assessment above, with no unresolved material issue found. The traces are hand-derived expected outcomes, not simulator output or implementation test results.
- Actual tool command: `Get-Content -LiteralPath 'C:\Users\23359\Desktop\CRDT\orchestrator\stage_report.schema.json' -Encoding UTF8`, executed with the Stage 1 directory as working directory. Result: exit code 0; schema requires `stage`, `summary`, `blockers`, and `unresolved_obligations`, disallows additional properties, and permits stages 1–4. The final response will use stage 1. The controller-owned report file was not read or written.
- Actual file read-back used `$stage1Utf8 = [System.Text.UTF8Encoding]::new($false, $true)` and `$stage1Text = $stage1Utf8.GetString([System.IO.File]::ReadAllBytes($stage1Path))` in a PowerShell loop over only the two required deliverable paths. Result: exit code 0; both decoded successfully as UTF-8, and the returned titles, requirements version 1.9, run stage_1_002, algorithm revision null, and completion statements matched the intended documents. This checked text persistence and labels, not algorithm correctness.
- D-02 traces formal properties and future proof obligations to the supplied IDs. Deriving those obligations is Stage 1 work; discharging them against an algorithm requires a later authorized design and is not an unfinished Stage 1 obligation.
- No implementation, model checker, benchmark, network experiment, or concrete CRDT test was run. No numerical efficiency claim is made.

Stage 1 analysis obligations are complete. There are no unresolved Stage 1 obligations or blockers. Any changes required by later human review must be assessed against requirements version 1.9 and the run label above.
