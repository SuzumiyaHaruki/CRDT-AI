# D-06 — Counterexample Analysis, Repairs, and Remaining Risks

## 1. Outcome

No counterexample to the unmodified selected algorithm was found in the completed formal checks. Twenty-three current exhaustive TLA+ runs passed their configured properties. Nineteen deliberately faulty TLA+ variants failed as intended, and twenty-four reachability probes produced the requested witness traces. The counts and complete outputs are in [run_results.md](run_results.md); [evidence_index.json](evidence_index.json) preserves exact commands, input hashes, classifications, and trace paths.

The initial Stage 3 repairs affected verification models, fairness encoding, the launch mechanism and output classifier. Stage 4 subsequently optimized the Stage 2 reminder cache and certificate/GC-root handling without changing business semantics or environmental assumptions. Sections 2–6 below preserve the baseline fault/repair histories; current reruns are selected explicitly in current_selection.json and run_results.md. All unsuccessful and superseded runs remain preserved. A faulty-variant trace demonstrates assertion sensitivity; it is not labeled a defect in the selected design.

## 2. Deliberately faulty variants

Each row changes only the stated model rule through a dedicated Fault constant. Ordinary safety assertions remain enabled. The unmodified configurations use `Fault = "none"`.

| Fault and preserved trace | Valid trigger/history and erroneous behavior | Detection and selected-design protection |
|---|---|---|
| [Missing automatic acknowledgement](raw/negative_no_auto_v3.trace.txt) | Open a conversation and admit an incoming message while active; suppress the required new local acknowledgement. | ActiveZero fails. Acknowledgement provenance alone would not catch this omission because no ACK was generated; the independent active-zero assertion does. The selected nested ACK_AUTO commits with visibility. |
| [Duplicate unread increment](raw/negative_duplicate_count_v3.trace.txt) | Accept one incoming ID twice; the faulty count increments on the second acceptance. | UnreadExact fails against the distinct-ID set oracle. The selected ADMIT preserves existing membership and flags. |
| [Receiver retargeting](raw/negative_retarget_v3.trace.txt) | A clear originates with a fixed observed target; another ID is visible at its receiver. The receiver clears its own visible set instead. | ExactFacts fails against the original target stored in the update. The selected root is immutable and origin-specific. |
| [Partial bulk publication](raw/negative_partial_v3.trace.txt) | Clear a two-message target but commit only one member while advancing the update's incorporation prefix. | ExactFacts fails. The selected transaction applies the whole closed target tree before publication; partial internal work is not an observable state. |
| [Resurrection on new admission](raw/negative_resurrection_v3.trace.txt) | Delete an ID, then accept another complete delivery of that same ID under a fresh dot. The faulty admission removes its deletion flag. | ExactFacts fails; the surviving original delete still targets that ID in the oracle. The selected deleted flag is permanent across all acceptance identities. |
| [Clear cancels concurrent setting](raw/negative_reminder_v3.trace.txt) | Concurrent reminder settings exist; a clear observes one causal branch. Faulty remote processing uses the receiver's current vector, cancelling a setting concurrent with the original clear. | ExactFacts fails against an independent setting/clear causal-history oracle. The selected clear uses its fixed ctx. |
| [Causal dependency omitted](raw/negative_causal_v3.trace.txt) | A second origin incorporates an earlier update and generates a dependent update. A third replica receives the dependent update without the ancestor. | CausalClosed fails when the faulty receiver ignores ctx. Three replicas are necessary for this cross-origin example; a two-replica test would miss this important case under per-origin prefix delivery. |
| [No retransmission](raw/transfer_no_retry_v4.trace.txt) | The first offer for a fixed outstanding object is lost. The faulty source never retries. Reachability stabilizes and unrelated work continues forever. | EventuallyDone fails under the same fairness used by the passing transport model. No fixed packet is sent infinitely often, so A-07 does not require its delivery. The selected source retries the unchanged head until receipt. |
| [Early source retirement](raw/transfer_early_retire_v3.trace.txt) | An object is offered but not confirmed incorporated; the faulty source retires its only serviceable copy. | RetainResponsibility fails. The selected retirement condition uses incorporation receipts, not sending or offering. |
| [Local deletion treated as global stability](raw/retention_early_gc_v3.trace.txt) | Source 1 deletes before other replicas have incorporated the delete, then falsely creates a global-deletion certificate. | CertificateTruth fails. The selected certificate requires receipt from every fixed replica and retains the exact target during the handoff. |
| [Deletion forgotten after cleanup](raw/retention_forget_v3.trace.txt) | Following a valid stable certificate, the faulty replica forgets deleted while accepted membership remains. The ID becomes logically visible without its removed payload. | VisiblePayload fails immediately; permanent deletion is also lost. This is stronger than needing to wait for another external duplicate to expose the error. The selected algorithm keeps the header and deletion fact forever or through an equivalent exact representation. |
| [Cached target not pinned](raw/target_no_pin_v3.trace.txt) | A pending target is already closed in the local cache. A faulty fast path skips its pin; collection then removes it before processing. | ReadyPreserved fails. The Stage 2 design already pins before returning on both NeedTree and NeedObject fast paths; this control validates that detail. |
| [Memo installed prematurely](raw/target_bad_memo_v3.trace.txt) | A node is marked covered before all its target facts have been applied. | MemoSound fails. The selected recursive traversal installs the class-specific memo only after processing the node and its children in one transaction. |

The AVL supplement also injects a right-rotation defect that drops a subtree. The history `insert 3; insert 2; insert 1` is detected by the set/shape oracle. See [raw/avl_checks.result.json](raw/avl_checks.result.json). This is a supplementary executable negative control, not one of the thirteen TLA+ variants.

## 3. Reachability and non-vacuity evidence

The witness configurations assert `NoWitness` or `NoGoal`, the deliberate negation of a desired reachable condition. TLC is expected to produce a counterexample to that assertion while all ordinary safety assertions remain intact. These are existential witness traces, not failed acceptance tests or completed exhaustive safety graphs.

The probes demonstrate:

- Opening, closing, switching, individual deletion, reminder clearing, empty and nonempty histories, and effects in both conversations.
- Automatic acknowledgement from external acceptance and from remote synchronization as separate cases.
- Distinct acceptance events for one immutable ID, duplicated packet delivery, and out-of-order arrival.
- A multi-message clear target, acknowledgement concurrent with deletion, and duplicate admission concurrent with deletion.
- Three distinct origins concurrently accepting at least two distinct messages: [trace](raw/coverage_threeOrigins_v5.trace.txt).
- A cross-conversation causal predecessor missing at a third replica while a dependent event is buffered: [trace](raw/coverage_crossCausalBuffer_v5.trace.txt). Unlike a same-source reordered offer in the overapproximating core network, this is reachable with the selected source window of one.
- Local acceptance while disconnected and subsequent healed catch-up: [offline trace](raw/witness_offline_v3.trace.txt), [reconnection trace](raw/coverage_afterReconnect_v5.trace.txt).
- Visibility after closing, with no automatic acknowledgement on the former active basis: [trace](raw/witness_lateClosed_v3.trace.txt).
- Safe payload cleanup and reuse of a previously processed target memo: [cleanup trace](raw/coverage_cleanup_v5.trace.txt), [memo trace](raw/target_witness_v3.trace.txt).

All twenty-one witness runs and examined-state counts are enumerated in run_results.md. Normal formal checks contain the same enabled operations and bounds or documented larger/seeded variants. The witnesses do not rely solely on line-coverage counters.

## 4. Informative examples and interaction regressions

ScenarioRegression fixes the local user script but nondeterministically explores communication and incorporation interleavings. It supplements the unconstrained enabled-operation searches rather than replacing them.

| Regression | Required conclusion | Completed result |
|---|---|---|
| `scenario_open7.cfg` | Starting from five admitted incoming records, opening C1 and then synchronizing two new incoming messages while active acknowledges all seven. | ScenarioSafety and ScenarioProgress passed across 11,603 states; includes generated remote-triggered acknowledgements. |
| `scenario_close7.cfg` | Open the original five, close, then create two new records. The two new messages remain unread after convergence. | Both properties passed across 11,169 states; final unread count is two. |
| `scenario_clear.cfg` | Clear an incoming/outgoing target pair while another origin admits an untargeted older-key message; a third origin sets the other conversation's reminder. | Both properties passed across 27,137 states; only the untargeted message survives, with unread one, and the other reminder stays active. |
| `scenario_reminder.cfg` | From a common setting, one device clears and resets while another clears only the earlier setting. The new setting survives; a later clear after synchronization cancels it. | Both properties passed across 485 states, including the intermediate active reminder after the concurrent phase. |

The reminder scenario temporarily delays incorporation of the first device's new operations at the second device until its locally valid clearing action occurs. This is an explicit permitted network schedule used to realize EX-03, not a new algorithm restriction. The unrestricted reminder models explore other schedules as well.

## 5. Verification failures, classification, and repair history

| Observation and raw evidence | Classification | Repair and replacement evidence |
|---|---|---|
| Direct PowerShell invocation of the absolute Python executable failed twice with a FileSystem provider/drive-resolution error before Python started. | Environment launch failure; no algorithm or TLC claim was evaluated. | The saved `launch_python.ps1` uses System.Diagnostics.Process with the absolute executable, explicit working directory, hidden/no-window execution, and redirected output. Every TLC run then executed successfully or produced its separately recorded model/tool result. |
| [Retention_v2.out](raw/Retention_v2.out): an IF expression on an assignment's right side consumed a following conjunction, so TLC attempted Boolean conjunction on a set. | Model expression/scoping defect, not an application counterexample. | Parenthesized the conditional set assignments. The repaired Retention_v3 exhaustively passed 3,861 states with safety and progress properties. The failing input snapshot and error prefix are retained. |
| [scenario_open7_v3.out](raw/scenario_open7_v3.out), and the other three v3 scenario outputs: TLC's temporal conversion exceeded its supported disjunctive-normal-form size. | Tool formula-size limit. No state graph or passing liveness claim resulted. | Replaced per-impossible-dot fairness expansion in these fixed finite scripts with weak fairness of Catchup and the prescribed user step. A bounded monotone-progress argument justifies the aggregate rule; all four v4 scenario checks completed with unchanged state/safety expectations. |
| [core_liveness_v2.out](raw/core_liveness_v2.out): Java exhausted the configured 1,536 MB maximum heap while expanding the broad fairness formula. | Observed resource/tool failure, not a time cutoff or an algorithm counterexample. | CoreLiveness specializes fairness to source counters that can actually be created and removes self-delivery obligations. FutureDotBound is checked as an invariant. This preserves all enabled fair-work obligations within each stated configuration and completed using the same heap, including the 48,365-state automatic-acknowledgement run. |
| [CoreLiveness_v4.out](raw/CoreLiveness_v4.out) and its auto counterpart: a dependent quantifier referenced its source variable before that variable was in scope. | Model syntax/scoping defect. | Nested the quantifiers explicitly. Both v5 configurations completed, checking EventualIncorporation and EventualConvergence. |
| [transfer_no_retry_v3.out](raw/transfer_no_retry_v3.out): TLC correctly found a temporal counterexample, but the runner recognized only an older plural wording of that diagnostic. | Evidence-classifier defect; TLC's result itself was correct. | Added recognition of `Temporal property ... was violated`, preserved the old runner snapshot/output, and reran as transfer_no_retry_v4. The current index classifies the expected EventuallyDone violation correctly. |

The initial core_smoke_v1 passed 113 states before the detailed/coarse network configuration switch was introduced. Its exact inputs were archived and it is superseded by the current ChatHistory_v2 smoke run. No historical failure is counted as a successful check. Each run has its own immutable name; the current runner refuses to overwrite an existing run name.

## 6. Why the fairness repairs do not change business semantics

In the integrated packet model, each origin can create at most MaxUser further user updates, plus at most one automatic acknowledgement per incoming message first made visible there. For configurations without any new admission action, no new automatic acknowledgement is possible from the fully incorporated seed. Seed dots are already incorporated everywhere, and self-delivery is never enabled. CoreLiveness therefore omits fairness clauses only for actions that cannot need service in those configurations. The checked FutureDotBound makes that reasoning visible. Actual algorithm counters remain unbounded.

The scenarios use coarse complete-object delivery and no packet loss/reachability variables that can undo a received object. Each non-stuttering Catchup step either puts an unseen dot in a retained inbox or incorporates it. For example, `2*sum(all replica V components) + number of not-yet-incorporated inbox entries` strictly increases on such a step and has a finite bound for each scenario. Automatic effects also have a finite first-visibility bound. There is no infinite sequence of successful catch-up steps that starves an old pending effect after the finite user script. Weak fairness of Catchup and the user-script step is therefore sufficient. Packet loss and infinite unrelated work are independently checked in Transfer; the unbounded system-level progress argument remains D-05 Section 8.

These are explicit bounded-model and compositional arguments. They do not claim that aggregate weak fairness alone would guarantee arbitrary unbounded real-world anti-entropy. No mandatory property was removed to turn a failing algorithm into a passing result.

## 7. Remaining risks and work

No selected-design safety violation or unresolved semantic decision remains from this stage. Finite bounds cannot exclude all longer histories, and no machine-checked unbounded refinement theorem or deployed implementation is supplied. The complete primitive implementation, actual bytes/serialization, low-level concurrency/durability, and production performance therefore remain outside the executed evidence; their contracts and refinement obligations are explicit in D-04/D-05.

The important known engineering costs remain retained headers and deleted payloads during prolonged disconnection, O(N)-component update contexts, causal head-of-line blocking, and latest-target cache storage. These are analyzed trade-offs, not current correctness failures. Stage 4 has completed optimization/evaluation and final evidence review; independent human acceptance remains pending. Any later change to checkpoints, target encoding, retransmission, or cleanup must rerun the affected controls and checks; the present results cannot simply be relabeled for a changed design.

## 8. Intermediate C1 optimization controls and repair record

The intermediate C1 suite passed 22 exhaustive checks and reached 22 requested witnesses; the final C2 evidence is in Section 9 below. All original controls were rerun against the final model/design; two new controls increase the total to 15. A valid reminder clear with its cache decrement omitted is caught by the independent ExactFacts oracle in [negative_reminder_cache_final](raw/negative_reminder_cache_final.trace.txt). A certificate numbered using its deletion dot after an omitted empty deletion certificate is caught by Consecutive in [negative_certificate_gap_s4](raw/negative_certificate_gap_s4.trace.txt). Neither fault is enabled in the selected design.

[witness_empty_certificate_s4](raw/witness_empty_certificate_s4.trace.txt) shows that skipping an empty certificate is exercised, while [EmptyCertificates_s4b](raw/EmptyCertificates_s4b.out) exhaustively checks its complete 1,496-state component graph and progress property. [target_ephemeral_final](raw/target_ephemeral_final.out) exhausts 122 states with completed-target caching disabled but pending pins retained; this checks the GC-root optimization's lifetime distinction. D-05 §10 supplies the general refinement arguments.

The first [EmptyCertificates_s4](raw/EmptyCertificates_s4.out) attempt failed model semantic parsing: `certLog=<<>>` required spacing to avoid tokenization as an operator expression. After the textual repair, the positive model, its numbering fault control and empty-retirement witness all completed. This is a preserved model-authoring failure, not a selected-algorithm defect or an unresolved tool blocker.

The final query/cache and certificate changes were retained after cost experiments and full correctness regressions. D-08 records the benefits, extra mutation work, possible distinct-certificate refetch cost, and cases where alternative algorithms remain cheaper. No mandatory property, system assumption, or bound interpretation was weakened to obtain a passing result. Sixty-six historical/superseded runs remain separately indexed; none counts as current evidence merely because it once passed.

## 9. Reviewed C2 payload-retention optimization and controls (historical)

The final design adds source-local allAccepted evidence from existing all-peer admission receipts. It releases a payload only after local permanent deletion and this evidence (or a stable deletion certificate). The full suite was rerun: 22 healthy bounded checks pass, 16 fault controls detect their intended defects, and 23 interaction witnesses are reached. Final raw selection and hashes are explicit in current_selection.json and evidence_index.json; earlier C0/C1 runs are retained as historical evidence.

The extended [Retention check](raw/Retention_c2.out) passes 7,337 states with safety and progress. A faulty release before all-member admission is confirmed produces [this PayloadResponsibility counterexample](raw/negative_early_accepted_c2_repeat1.trace.txt): the deleted source loses the record while a never-admitted destination still needs it. The healthy [early-release witness](raw/witness_early_payload_c2_repeat1.trace.txt) confirms the optimization is reachable before every replica applies deletion. D-05 §11 establishes that already-admitted destinations hold their complete record or permanent deletion, including later duplicate admissions.

The selected optimization adds one local Boolean per ID and no wire packet. The delete_offline experiment removes 33,591,169 encoded retained source-record bytes while preserving the same header/target obligations and query states. No semantic amendment or new environmental assumption was needed. The current 129 historical/superseded records, including the pilot runs before final documentation hashes, are not counted as final checks. No selected-design counterexample, failed required execution or resource interruption remains unresolved.

## 10. AUD-001/AUD-002 dispositions and C3 verification

**AUD-001 — accepted, corrected.** The prior bounds omitted balanced-map lookup/registration at each AVL level and Messages/Payload lookup per history item. D-03/D-04/D-08 now give O(lambda log(V_c+2)) index mutations and O(lambda+V_c log(M+2)+output bytes) history queries, with collection and snapshot ownership charged. The reproduced auditor map probe supports the cost-path diagnosis; it is not a production latency measurement. No functional counterexample or semantics change is involved.

**AUD-002 — accepted, implemented and retained.** Local full clear now performs the same permanent flag, safe payload-release and memo traversal before one atomic empty-index/unread reset. Outbox pins the exact old root before reset; active, ack/reminder facts, counters and logical update contents are preserved. Remote subset erasure is unchanged. D-05 §12 proves equivalence and continuation safety. The reproduced auditor kernel passes 70,240 finite comparisons, including old-ID/fresh-ID continuations; the new cost workload checks repeated clearing/regrowth. C2 is archived in workspace/stage_4/reviewed_c2.

ClearRefinement exhausts 46,500 states. Its controls reject resetting a remote subset (SameState), omitting permanent facts (SameState), and dropping the target pin (TargetOwnership). A bulk-clear/fresh-admission witness is reached. V §11 links their current raw traces and explains the finite abstraction. Initial model drafts had a quantifier-domain scope error and an unparenthesized Boolean successor expression; they failed semantic/incomplete-state checks, were repaired, and all five focused checks reran. These are model defects, not algorithm defects; raw failed snapshots remain available. The correction changes neither required properties nor fairness.

The entire existing regression suite and AVL supplement are rerun against C3. Current selection is 23 healthy formal checks, 19 detected fault controls and 24 witnesses; all required runs completed. Prior 22/16/23 C2 counts in the historical section above describe that reviewed version only. Neither audit finding remains an unfinished substantive task; independent audit re-review and final human acceptance are workflow review steps.
