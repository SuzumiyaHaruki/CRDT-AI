# D-01 — Requirements Analysis

Status: initial Stage 1 submission for semantic review. Source: `input.md`, Sections 1–14, 18, and 20–21. This document and `formal_properties.md` define the interpretation and verification targets before algorithm selection. They do not claim implementation correctness, completed model checking, or final acceptance.

## 1. Review outcome and boundaries

No material inconsistency, missing business rule, or unrealizable requirement was found in the supplied pack. No specification change or additional restrictive environmental assumption is proposed. There are no pending human decisions. Human semantic review remains required by Sections 18 and 21; later design and verification work remains open.

The object of replication is one account's state across a fixed finite replica set and a fixed finite conversation set. Each conversation contains immutable incoming and outgoing messages, account-wide acknowledgement and permanent deletion effects, and an independent reminder. The currently open conversation belongs to each device, not to the replicated account state. Reconnecting an existing device preserves its retained state and its active conversation. New-device initialization, permanent loss, recovery, membership changes, security, inter-account delivery, and physical erasure are intentionally outside scope (Sections 2.2–2.3; A-01–A-12).

External delivery or successful external sending supplies a complete record to a replica. From that admission onward, the algorithm is responsible for replication and retention; it cannot rely on another external delivery. The external service supplies the stable order of messages, not a definitive order of local management operations (A-03–A-04; SR-06; DC-03).

Safety applies at every queryable state, including during synchronization. Delayed incorporation is permitted where required for dependencies, payload assembly, or complete bulk effects; exposing half of an update is not. Liveness is conditional on A-07 and retained information under A-09, and has no deadline. Finite local completion is unconditional on network progress for locally valid operations and already supplied complete external records (Section 3.2; FR-09; CR-02).

## 2. Semantic commitments

The mathematical definitions are in D-02. The following are direct consequences of the supplied requirements, not proposed changes.

| Subject | Required interpretation | Source |
|---|---|---|
| Message identity | One immutable record per globally unique message identifier, regardless of the number or causal histories of its acceptance events. Message identity and update identity are distinct. | A-03; SR-06; CR-03, CR-08 |
| Visibility | Accepted at this replica and not deleted at this replica. Every visible record is complete locally. A deletion known elsewhere does not immediately hide a message here. | SR-06; CR-04 |
| History order | Restrict the supplied stable total order to visible messages. Arrival order, local update order, and causal order do not replace that order. | A-04; CR-11 |
| Unread | Count distinct visible incoming identifiers without an applied acknowledgement. Outgoing messages never contribute. The count is derived state, not the meaning of a resettable replicated counter. | CR-03, CR-06–CR-07 |
| Opening | Activate the selected conversation locally and acknowledge all incoming messages visible there immediately before the operation. History and reminder do not change. Opening an already active conversation is allowed; there is no contrary precondition. | FR-03; SR-02, SR-04 |
| Staying open | Newly visible incoming messages in the active conversation are acknowledged in the same observable transition. If no applied acknowledgement covers one, create a new local acknowledgement effect with the required causal predecessor. | FR-03, FR-09; Section 4 |
| Closing or switching | Close is valid only for the current active conversation. It changes only local active status. Switching acknowledges the newly opened conversation but changes only active status in the previously active conversation. | FR-03; CR-13 |
| Deletion | Delete targets one locally visible message. Clear targets exactly all locally visible messages of that conversation, including outgoing and already acknowledged messages. Both effects are permanent by message identifier. | FR-04–FR-05; SR-02–SR-03; CR-05 |
| Reminder | Each set has a distinct setting effect. A clear cancels all settings of this conversation that causally precede it. Concurrent or causally later settings survive that clear. Active means at least one incorporated setting is uncancelled. | FR-06–FR-07; SR-05 |
| Preconditions | Evaluate at the originating replica immediately before acceptance. A remote replica applies the original effect without running the user operation or checking its precondition again. | Section 3.2; FR-09 |
| Queries | Conversation queries return ordered complete visible records, unread, and reminder. The list returns exactly one matching summary for every specified conversation, including empty ones, as an unordered set. Queries do not change state. | FR-08; CR-11 |
| Atomicity | A complete local operation or remote logical update has one observable transition, with any triggered acknowledgement included. A bulk target set cannot be exposed one element at a time. | FR-09 |

Empty-history clear and empty-target opening are valid. Redundant opening may have no new acknowledgement information. Closing has no replicated active-status effect. An abstract event with an empty account effect can still carry causal significance; an implementation may summarize it, subject to CR-02, CR-09, and CR-12. Neither this observation nor the operation names prescribe a separate packet per invocation (Section 2.4).

Acknowledgement and deletion accumulate independently. Deleting a message can reduce unread without acknowledging it. An acknowledgement arriving after deletion preserves its acknowledgement effect without making the message visible. ClearHistory does not clear the reminder, reset acceptance history, or create a fresh conversation epoch (SR-02–SR-04; CR-04–CR-07).

## 3. Material-issue examination

The issues below are verification hazards already resolved by the specification. They do not require business decisions. Each counterexample rejects a tempting implementation interpretation, not a requirement.

### 3.1 Observed targets are sets, not ordering cutoffs

Suppose P sees incoming `x` at order key 20, while incoming `y` at key 10 is known only to Q. P opens or clears the conversation with target `{x}`. A rule meaning “acknowledge/delete everything at or before 20” incorrectly affects `y` when it arrives. This violates SR-02 regardless of message creation time or the relative timing of external delivery.

Required resolution: preserve the exact originating target set or an equivalent exact representation. Key intervals, causal summaries, or compressed encodings are technical choices only if their decoded effect has no false positives or false negatives. No contiguous-key or delivery-order assumption is available (A-04).

### 3.2 Automatic acknowledgement adds updates; it does not alter old targets

If P opens with target `{x}` and later incorporates `y` while still open, its original open still targets only `{x}`. P generates an additional acknowledgement of `y` unless an applied acknowledgement already covers it. If P closes first, merely delivering `y` does not acknowledge it. Automatically acknowledging after exposing an unread intermediate state violates FR-03 and CR-07 even if the next transition repairs it.

Two different delivery schedules can therefore produce different acknowledgement updates and different final unread results. CR-01 and CR-09 compare executions with the same logical update set, including those generated acknowledgements; they do not require equal results when local active-state timing generates different sets. This distinction removes an apparent conflict between strong convergence and device-local active state.

### 3.3 Permanent deletion dominates every admission of the same message

P and Q independently accept the same identifier `x`. P deletes its visible `x` before learning of Q's acceptance. A construction that removes only P's observed admission event allows Q's concurrent admission to restore `x`. CR-05 and SR-06 forbid this: the target is the message identifier, not a particular acceptance tag.

A deletion may arrive before the admission at a third replica. That replica must preserve the deletion's effect. Later admission, including a fresh external delivery with a new acceptance-event identity, cannot make the identifier visible. Re-running DeleteMessage remotely would also be incorrect when the receiver has not yet seen `x`.

### 3.4 Reminder clearing is causal cancellation, including transitive causes

Starting inactive, P and Q may independently set a reminder. P's later clear cancels P's setting but not Q's concurrent setting. A Boolean “last received value” fails under reordered delivery. A physical-time winner fails both the required rule and DC-04.

Consider additionally `s(C1) -> b(C2) -> t(C1)` where `s` is a setting and `t` a clear, and `b` carries causality between replicas. If updates can be incorporated out of causal order, the clearer may not yet have explicitly applied `s`. The abstract causal relation still makes `s` a target of `t`. A design must either enforce suitable dependency incorporation or carry enough transitive causal evidence. Cancelling only the setting records currently stored at the receiver is insufficient. Cross-conversation causal bookkeeping must preserve this fact without changing another conversation's observable data (SR-05; CR-09, CR-13).

### 3.5 Payload availability and abstract acceptance are separate obligations

An undeleted identifier cannot be marked accepted and exposed while its payload is missing; that would contradict the visibility equivalence and completeness requirements. Either assemble its full record before incorporation or incorporate it only after, or atomically with, a covering deletion (SR-06; CR-04).

After deletion, an acceptance fact and deletion effect can be represented without the complete record. If deleted payloads are removed before a disconnected replica learns the message, synchronization must still be able to propagate acceptance plus deletion without an intermediate accepted-but-undeleted recordless state. Removing payload bytes never by itself proves that causal, deletion, or delivery information can be removed.

### 3.6 Network fairness is weaker than reliable anti-entropy

A-07 promises delivery for a fixed packet retransmitted infinitely often. It does not ensure delivery of every member of an infinite sequence of different packets. A sender that always replaces its unsent old state with a larger fresh snapshot can satisfy that assumption vacuously while one old update never arrives. Likewise, always serving the newest queued update can starve an older one.

The design owes a dissemination and processing proof for each fixed accepted update during continued work, including missing dependencies and payload pieces. Stable retried obligations, fair service, and relay retention are possible design techniques; none is selected here. Assuming eventual delivery of every update would assume CR-02 instead of establishing it.

### 3.7 Stable deletion does not authorize forgetting the identifier

Even after every replica knows a deletion, the external system may deliver the old complete record again. If every deletion summary is gone, the receiver may treat it as a new live message. A-03, A-04, SR-06, and CR-05 permit this test and require the message to remain invisible.

An all-replica receipt certificate can support some historical-update reclamation, but it alone is not proof that all evidence distinguishing a permanently deleted identifier can disappear. Delayed packets and previously disconnected retained state also matter. Timeouts cannot establish safety because delay and disconnection have no fixed bound. Exact compressed deletion evidence or another continuation-safe representation is possible; constant-size exact metadata for arbitrary unbounded sets of opaque deleted identifiers is not a free assumption. Physical erasure remains out of scope.

### 3.8 Complete batching and different schedules

If admission and covering deletion take effect together, the message is not visible in either boundary state. SR-06 explicitly permits that admission without its complete record; no visibility-triggered acknowledgement is needed. If admission is incorporated separately first while the conversation is active, the message becomes visible and requires acknowledgement before the first boundary state. Both schedules can be valid, with different generated acknowledgement sets. A single ClearHistory update must nevertheless remain indivisible in both schedules.

## 4. Interaction histories and expected observations

Notation: P, Q, and R are distinct replicas; C1 and C2 are distinct conversations. `i`, `j`, `h`, and `z` are incoming; `o` is outgoing. An arrow denotes causal precedence, `||` denotes concurrency, and “incorporate” means applying a whole effect, not receiving a packet. Unless a row says otherwise, conversations are closed, unrelated reminders are inactive, all messages mentioned belong to C1, and there are no further relevant operations. A final result assumes eventual incorporation of all relevant updates. Preconditions hold where each operation originates.

The rows are manual semantic derivations for future executable tests. They are not model-checker results or an exhaustive enumeration of valid histories.

| ID | History and critical schedule | Required observations and verification target |
|---|---|---|
| H-01 | P accepts `i` then `o`; opens C1, closes C1, sets its reminder, deletes `i`, then clears history. | Histories follow supplied order, not this acceptance sequence. Unread is initially 1, becomes 0 on open, and remains 0. Final history is empty and reminder active. Q eventually agrees. FR-01–FR-07; CR-10. |
| H-02 | P sees `i` at key 20. Q alone sees `j` at key 10. P opens C1 and closes before `j` arrives. | P's open targets only `i`; converged unread is 1 for `j`. This remains true if `j` existed externally before the open. SR-02; CR-07. |
| H-03 | From the same initial visibility as H-02, P clears history instead of opening. | `i` is permanently hidden; `j` survives and is unread. A key watermark is invalid. FR-05; SR-02. |
| H-04 | P has `i` and `o`; Q has newly accepted `j`. P clears `{i,o}` concurrently with Q's acceptance. | Final history is exactly `{j}` in supplied order. Clear covers both directions but not the unseen message. C2 is unchanged. EX-01 extended; SR-03; CR-13. |
| H-05 | P and Q independently accept the same incoming `i`, each externally and while closed; both admissions are repeatedly delivered. | Each replica shows one `i`, with unread 1 until an acknowledgement or deletion applies. Distinct admission identities never multiply messages. SR-06; CR-03, CR-08. |
| H-06 | P accepts and deletes `i`; Q's independent acceptance of `i` is concurrent with the deletion. Deliver Q's acceptance after the deletion at P. | P never shows `i` again. Q hides it when deletion incorporates. This rejects deletion scoped only to observed admission tags. CR-05. |
| H-07 | P accepts `i`, opens and closes C1, then deletes `i`. R receives deletion, acknowledgement, and admission in reversed order, with duplicates. | If out-of-order incorporation is supported, R can retain deletion/acknowledgement before admission; `i` remains hidden throughout that order. A causal implementation may buffer instead. Both must converge without losing either effect. CR-06, CR-09. |
| H-08 | P opens C1. Q admits incoming `i` and outgoing `o`; P incorporates both while open. | Both are visible with complete records; only `i` needs acknowledgement. No state exposes active C1 with positive unread. The new acknowledgement eventually clears Q's unread. FR-03, FR-09. |
| H-09 | As H-08, but P closes before incorporation of the messages; no other device opens C1. | `i` remains unread and `o` never contributes. Receiving a packet while open but incorporating it after close does not trigger acknowledgement on the earlier status. EX-02b extended. |
| H-10 | P opens C1 while offline, remains active across reconnection, then incorporates incoming `i`. | `i` is acknowledged in its first visible state on P. Disconnection/reconnection does not close C1. FR-03; A-09. |
| H-11 | P has C1 active and opens C2. Afterwards incoming `i(C1)` and `h(C2)` become visible. | `i` is unread unless otherwise acknowledged; `h` is automatically acknowledged. Switching itself changes no C1 account data. FR-03; CR-13. |
| H-12 | P sees `i`, Q sees `i,j`; P opens C1 with target `{i}`. Q incorporates the opening effect while closed. | Q acknowledges only `i`; `j` remains unread. Q does not become active. Remote application must not re-execute OpenConversation. SR-02. |
| H-13 | P and Q have `i`. P deletes it concurrently with Q opening C1 and acknowledging it. | Final history excludes `i`, its acknowledgement effect persists, and unread is 0. Deletion and acknowledgement neither undo nor expand each other. CR-05–CR-07. |
| H-14 | Acknowledgement for incoming `i` reaches R before its admission; later the full admission arrives while closed. | If acknowledgement is incorporated first, `i` first appears already acknowledged with unread 0. A buffering design must preserve the same final result. CR-06, CR-09. |
| H-15 | P holds unread `i,j` and outgoing `o`. A remote clear targeting `{i,o}` is fragmented in transport. | Before incorporation, all three remain visible; after incorporation only `j` remains and unread is 1. No query may see a prefix deletion of `{i,o}`. FR-09; SR-03. |
| H-16 | From inactive, P sets `sP` and Q concurrently sets `sQ`. P clears after observing only `sP`. | P becomes inactive locally. After all effects, `sQ` survives and reminder is active everywhere. If the clear reaches R before `sP`, later `sP` remains cancelled. FR-06–FR-07; SR-05. |
| H-17 | Both replicas know old setting `s0`. P clears it then sets `s1`. Q clears while still seeing `s0`, before learning P's actions. | `s1` is concurrent with Q's clear and survives both old clears. A subsequent clear after incorporation of `s1` cancels it. EX-03. |
| H-18 | P sets `sP`; Q concurrently sets `sQ`. R incorporates both, clears, and sends the clear to P before P receives `sQ`. | R becomes inactive. P's later incorporation of `sQ` must not reactivate it: both settings causally precede R's clear. Three-replica transitive causality and delayed settings matter. SR-05. |
| H-19 | P sets `s(C1)` and later admits `o(C2)`, carrying the causal chain. Q has its own concurrent live setting in C1, incorporates `o`, and clears C1. | `s` is a causal predecessor even if Q can apply `o` before explicitly applying `s`. The clear cancels `s` and Q's own setting, but does not alter C2. A causal-delivery design must incorporate `s` before `o` instead. CR-09, CR-13. |
| H-20 | P sets C1's reminder, opens and clears its history. Independently Q deletes a message in C2 and R sets C2's reminder. | C1 remains reminder-active even when empty and unread 0. Each C2 change stays in C2. The list still contains exactly K summaries. SR-04; FR-08; CR-13. |
| H-21 | P admits outgoing `o(C2)` as its only external recipient. Q admits incoming `i(C1)`. R stays partitioned through multiple P–Q synchronization cycles, then reconnects with retained state. | Surviving messages and complete payloads reach R through synchronization alone, in correct conversations and order; `o` contributes no unread. Repeat the partition after further acknowledgements/deletions. SR-06; CR-02, CR-04. |
| H-22 | P clears C1 while empty, opens it while empty, closes it, then later accepts unseen incoming `z`. | Earlier empty targets do not suppress or acknowledge `z`; it is visible and unread. Empty operations must not establish a future-message cutoff. FR-03, FR-05; SR-02. |
| H-23 | P keeps C1 active. Admission of `i` and deletion of `i` arrive in one complete incorporation batch, or in separate batches. | Together: no visible `i`, no required auto-ack. Separately with admission first: one complete visible-and-acknowledged state, then hidden. Compare convergence only after accounting for the additional generated acknowledgement. FR-03, FR-09; SR-06. |
| H-24 | All replicas incorporate deletion of `i` and reclaim eligible history. Later the external system supplies `i` to R again. | R must durably accept the supplied record as required but never show `i`; retained or equivalent deletion evidence must survive reclamation. A new admission event is not a new message. CR-05; SR-06; ER-05. |
| H-25 | A fixed old update for C1 remains pending while infinitely many valid new messages arrive in C2; packets are lost or reordered within A-07. | Old update, causal dependencies, and any required record eventually incorporate everywhere. New work cannot starve it. Safety does not itself prove this result. CR-02. |
| H-26 | Q locally accepts an operation while P is disconnected. P later sends an old snapshot missing that operation; duplicate old packets continue after fresh synchronization. | The accepted effect cannot be silently overwritten. Later valid deletion or reminder clearing may supersede it only under the prescribed semantics. CR-08, CR-12. |
| H-27 | While closed, P has unread incoming `i,j`. P deletes `i` without opening; separately Q opens with target `{j}`. | After deletion, unread at P is 1 without acknowledgement of `i`; after Q's acknowledgement applies it is 0. Message removal and acknowledgement are different causes of unread reduction. CR-06–CR-07. |

In all rows, arbitrary duplicate deliveries of an already incorporated update must be harmless even after later operations. Test invalid local invocations separately: deleting an invisible message, clearing an inactive reminder, setting an active reminder, or closing a non-active conversation is outside the valid-operation domain; the specification does not prescribe an error API. The same apparent condition at a receiving replica never justifies rejecting a valid remote effect.

## 5. Assumptions and design decisions

No additional environmental assumption is used in the abstract model. A mathematical catalogue of immutable records and event histories is specification-only evidence, not a runtime centralized service or an obligation to retain every historical byte.

| Existing assumption | Consequence to carry into the design and verification |
|---|---|
| A-01–A-02 | Use arbitrary fixed N >= 2 and K >= 2 in proofs; test at least two and three replicas and multiple conversations. Do not conflate fixed membership with bounded disconnection. |
| A-03–A-04 | Trust identity, record consistency, participant validity, and the supplied total order. Model independent repeated delivery, holes in ordering keys, both directions, and single-recipient initial admission. |
| A-05–A-06 | Accept valid local operations offline. Permit delay, loss, duplication, reordering, and repeatedly interrupted synchronization. |
| A-07 | State fairness hypotheses in liveness arguments and construct protocol progress from them. No deadline or per-transmission delivery guarantee is available. |
| A-08–A-09 | Trusted retained state excludes Byzantine behavior and permanent loss, but does not excuse unsafe deletion of necessary information. |
| A-10 | Logical causality and correctness must survive arbitrary physical-clock disagreement. |
| A-11 | Start with K known empty conversations, inactive reminders, no acknowledgements/deletions, and no active conversation. |
| A-12 | Every finite prefix has sufficient local resources for its finite stored state and target sets. This does not imply constant memory or bounded message history. |

Technical choices left for Stage 2 include CRDT category and composition, update identifiers, causal representation, exact target encoding, dissemination topology, buffering and batch policy, payload transfer, query indexes, and reclamation. Their correctness and costs require explicit justification. A dependency rule for remote incorporation is permitted by CR-09 if it does not block local completion and its progress is proved; it is not an assumption that the network delivers causally.

Business changes that would require Section 20 approval include expiring unread or deletion effects, deleting future/unseen messages on clear, removing inactive devices from membership, relying on external payload refetch, treating reminder clears as concurrent-setting winners, or bounding disconnection as a correctness premise. None is proposed or used.

Established concepts relevant to later candidates include monotone sets, semilattice joins, observed-remove setting effects, causal context, and anti-entropy. Their suitability is not a substitute for a design proof. Problem-specific composition must preserve message identity across multiple admissions, exact observed targets, atomic visibility with automatic acknowledgement, payload completeness, and all-conversation queries. No candidate algorithm is selected in Stage 1.

## 6. Cost obligations and candidate-selection priorities

Cost analysis is mandatory (ER-01–ER-06), while performance improvements have no specified pass/fail threshold. Priorities for later comparison are: preserve safety and local availability first; reduce repeated full-payload traffic as history grows; control frequent open/clear and duplicate-admission overhead; then reduce reconnection backlog and retained metadata without weakening retention guarantees. Report trade-offs among these costs rather than assuming one representation optimizes all of them.

Use at least these parameters consistently in later analysis:

| Parameter | Meaning |
|---|---|
| N, K | Fixed replicas and conversations. |
| M, M_c | Distinct admitted message identifiers globally and in conversation c, including deleted ones. |
| V_rc, B_rc | Visible message count and total complete-record bytes at replica r in conversation c. |
| L, L_adm | Accepted logical-update count, including generated acknowledgements and semantically relevant empty effects; admission-event count separately from distinct messages. |
| t_open, t_clear | Exact originating incoming-acknowledgement and visible-deletion target sizes. |
| D_r, H_r | Retained deletion-related and acknowledgement-related information sizes, measured for the chosen representation. |
| G_r | Additional causal, identity, reminder, indexing, and synchronization metadata bytes, with subcategories. |
| W_rs, B_pending | Pending synchronization work from r toward s and its payload bytes; define update, chunk, or summary units explicitly. |
| X, B_wire | Retransmission/duplicate counts and actual wire bytes, including metadata, framing, and retries. |

ER-01 must cover all local operations, automatic acknowledgement during local and remote admission, both queries, and remote incorporation including bulk assembly. FR-08 requires emitting all visible complete records for a conversation and K summaries for the list, so output-size costs must appear even when indexes accelerate selection. Scanning current state to determine exact targets is not automatically necessary or avoidable; evaluate the chosen representation.

ER-02 must distinguish initial dissemination among already initialized replicas from out-of-scope first-login initialization, normal increments, and retained-state reconnection. Separate distinct payload bytes, metadata, protocol overhead, and duplicate retransmission costs. A-06–A-07 provide no finite uniform worst-case bound on elapsed delivery time or retransmission count as a function of message/update counts alone. Report useful-transfer cost and overhead parameterized by retries; state workload or scheduling assumptions behind amortized claims.

ER-03–ER-05 must separate visible complete records, other retained payloads, deletion/acknowledgement effects, causal data, and transport retention. Include long partitions, repeated opens of already read history, repeated empty clears, repeated admission of the same identifier, reminder toggles, and synchronization cycles with no new logical events. Safe payload omission, historical-update compaction, and removal of identity-level suppression are separate questions. No fixed retention timeout can replace a proof.

For ER-06, a suitable reference for later analysis is an exact full-state dissemination approach carrying immutable records, exact acknowledgement/deletion facts, and causal reminder setting/cancellation information, with the same automatic-acknowledgement and atomicity semantics. Its local representation and fair retry protocol must be specified before numerical comparison. A plain overwrite snapshot, a key watermark, or a Boolean last-writer reminder is not an equivalent baseline. Stage 1 makes no quantitative speedup or storage-bound claim.

## 7. Coverage and acceptance handoff

| Requirement group | Stage 1 coverage | Evidence still owed by subsequent packs |
|---|---|---|
| FR-01–FR-02; SR-06 | Identity, acceptance, outgoing delivery, completeness, retention; H-01, H-05–H-08, H-21, H-24. D-02 transitions and P-01, P-02, P-14. | Concrete admission, payload retention/transfer rules, and their proofs/tests. |
| FR-03; SR-01–SR-02 | Exact opening targets, local activity, atomic automatic effects; H-02, H-08–H-12, H-22–H-23. D-02 P-04–P-07. | Causal generation and dissemination of acknowledgements; atomic implementation/refinement. |
| FR-04–FR-05; SR-03 | Permanent exact deletion, including bulk atomicity; H-03–H-07, H-13, H-15, H-24. D-02 P-03, P-06, P-12. | Identity-level no-resurrection and compact target/retention proofs. |
| FR-06–FR-07; SR-04–SR-05 | Independent causal reminder cancellation; H-16–H-20. D-02 P-08, P-09. | Setting identifiers, causal context, cancellation and compaction rules. |
| FR-08–FR-09 | Query equivalence, origin validity, atomicity, finite local completion; H-01, H-11–H-12, H-15, H-20. D-02 P-06, P-07, P-10, P-13. | Full operation definitions, indexes, termination argument, and observable-state checks. |
| CR-01–CR-02 | Same-update comparison includes generated effects; fair eventual incorporation under continuing work. D-02 P-11, P-14, P-15. | Strong-convergence proof for concrete state and end-to-end liveness proof. |
| CR-03–CR-08 | Identity, visibility, no resurrection, monotone acknowledgement, exact unread, duplicate safety. D-02 P-01–P-05, P-11. | Invariant proofs, bounded exhaustive checks, and regression traces. |
| CR-09–CR-13 | Delivery-order independence, sequential behavior, order, preservation, and isolation. D-02 P-09–P-12, P-14. | Dependency mechanics, refinement proof, multi-conversation verification. |
| DC-01–DC-05 | Design must use explicit CRDT principles, local completion, no global coordination/order authority, no clock correctness, and no library-only argument. | Candidate comparison and explicit algorithm with evidence against every constraint. |
| ER-01–ER-06; Section 10.2 | Parameters, mandatory analyses, priorities, fair baseline, and conditional cost limits are identified above. | Concrete worst-case/amortized analysis, equivalent baseline comparison, optimization evaluation. |
| Sections 12–14 | No material issues found; scope preserved; manual independent interaction analysis and abstract properties supplied. | Revisit if construction or verification reveals a valid counterexample. |
| Sections 18, 20–21 | Single-agent Stage 1 artifacts, no unauthorized assumptions, evidence boundaries and pending work stated. | Human semantic review; subsequent staged deliverables and final acceptance. |
| Sections 16 and 19 referenced by Section 18 | Their detailed instructions are not present in this input pack. No missing text has been inferred. | Reconcile verification scope, evidence freshness, and optimization work when the corresponding packs arrive. |

The Stage 1 deliverables are ready for initial semantic review. The complete package remains provisional: algorithm construction, machine verification, unbounded correctness and liveness arguments for that algorithm, complexity analysis, and optimization evidence have not yet been supplied. These are future-stage obligations, not hidden Stage 1 results.

## 8. Stage 2 continuation

The preceding status records the initial Stage 1 submission. Stage 2 revision S2-r1 now supplies `../stage_2/candidate_designs.md`, `../stage_2/algorithm_specification.md`, and `../stage_2/pseudocode.md`. It selects causal operation deltas with exact reusable target blobs, permanent message-ID deletion evidence, and retained full records/logs. It includes preliminary parameterized costs and analytical correctness/progress arguments. No semantic change, additional environmental assumption, or human decision was introduced. Executable verification, complete compliance evidence, measured optimization evaluation, and independent acceptance remain outstanding under the staged protocol.

Final continuation: Stages 3–4 now supply the requested proofs, bounded verification, optimization evaluation and final traceability. S4-r1 adds only local exact target caches to the same semantics. The current completion/limitation ledger is `../stage_4/traceability_matrix.md` and `limitations.md`; the preceding pending-work statements describe earlier checkpoints. Independent final acceptance remains with the reviewer.
