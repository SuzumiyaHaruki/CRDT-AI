# D-07 — Verification Evidence Report

Requirements version: **1.9**. Experiment: **2**. Run: **stage_3_001**. Approved algorithm revision: **stage_2_001**. Authorized stage: **3**.

## 1. Result and evidence categories

The completed positive TLC checks found no counterexample within their documented finite models. The mathematical arguments in `correctness_proof.md` address the approved pseudocode beyond those finite bounds. No approved-algorithm change or new business clarification is proposed, and no Stage 2 reopening blocker was found. This is not independent final acceptance or verification of a concrete application implementation.

This report uses the Section 19.2 categories literally: **Proven** means the identified mathematical argument establishes the pseudocode-level property under stated assumptions; **Boundedly Checked** means TLC completed the stated finite exploration without a counterexample; **Experimentally Observed** would mean an actual reference execution (none was run); **Unverified** identifies unchecked claims; **Violated** identifies an actual counterexample to the particular claim being tested; and **Not Applicable** identifies a responsibility outside the component being assessed. The deliberately false negative-control claim and the no-fairness variant are Violated; the approved algorithm is not labelled Violated by those controls.

All output-file references and results in this report carry the common evidence label **requirements 1.9 / experiment 2 / run stage_3_001 / algorithm stage_2_001**. Raw TLC output remains unedited; this report supplies its revision association. No hashes or artifact manifests were created.

## 2. Tools, environment, and consulted inputs

- Java executable: `C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot\bin\java.EXE`. Actual `-version` result: OpenJDK **21.0.13.1**, Temurin **21.0.13.1+2-LTS**, build **21.0.13.1+2-LTS**, dated 2026-11-17. The version is taken from the tool, not inferred from the directory name.
- TLC jar: `C:\Users\23359\Desktop\CRDT\.tools\tla2tools.jar`. Actual banner: **TLC2 Version 2026.11.28.004411 (rev: 40a7882)**.
- Platform reported by TLC: Windows 11, amd64, eight cores; runs used one TLC worker, `-Xmx2g`, and (after the first parse attempt) `-XX:+UseParallelGC`. Positive logs report a 1,820 MB heap and 64 MB off-heap allocation for this JVM configuration. These are run settings, not measured algorithm memory requirements.
- All Java commands used the absolute executable and jar paths. The shell was `C:\Windows\System32\cmd.exe` with profile/login processing disabled. Working directory was `C:\Users\23359\Desktop\CRDT\workspace\stage_3`.
- The approved Stage 2 pseudocode and Stage 2 report were read using `Get-Content -LiteralPath ... -Encoding UTF8`; the earlier supplied requirements and approved artifacts remain in the conversation. The report schema was read at its supplied path. No full requirements file, later-stage material, repository scan, or unrelated source was used.

The first attempt to execute Java through PowerShell produced a FileSystem-provider/DriveNotFound error (command exit 1). Invoking the same installed executable through cmd.exe succeeded with exit 0. This was an invocation issue, not unavailable TLC. No dependency was installed and no permission escalation was requested.

## 3. Model and abstraction mapping

`ChatHistory.tla` models the selected grow-only immutable event-map algorithm. `log` is a global ghost catalogue of accepted immutable events; it is **not** information automatically known or incorporated at every replica. `have[r]` is that replica's incorporated event-key set. `payload[r]` records complete local record availability. `ready[r]` holds completely delivered but unapplied events. `clock`, `seq`, and `active` correspond to Stage 2 K, origin allocation, and device-local active status. No query uses active as an account-state component.

Events preserve origin/sequence dots, kinds, conversations, exact targets, and vector contexts. Ghost `past` sets independently track transitive predecessors; `snapshot` records original target-selection state. They do not alter the concrete vector-based reminder query. Publish incorporates one event and, if necessary, appends a fresh local automatic acknowledgement after advancing its causal clock, before exposing the new state. Remote original targets and preconditions are not re-evaluated. The pure query projection supplies stable histories, unread counts, and reminders for both conversations.

The following abstractions delimit the checked claim:

| Model choice | Relation to the algorithm and limitation |
|---|---|
| Whole immutable event delivery | Represents completion of canonical fragment assembly. It cannot publish a partial target. Fragment bytes, codec parsing, and MTU details are not model checked; P-03/P-12/P-14 address their semantics and progress. |
| Separate Deliver and Apply | A delivered event is not incorporated and cannot affect causal knowledge, visibility, unread, or active. The negative delivery trace demonstrates a reachable separation state. |
| Arbitrary Apply selection | Overapproximates the concrete FIFO's safety interleavings. Weak fairness models its finite-service progress consequence, justified in P-11/P-12. |
| Stuttering and postponed delivery | Abstract finite losses and arbitrary delays. No FIFO network assumption is imposed. Repeated delivery is explicit and can toggle a diagnostic bit while leaving account state unchanged. |
| `online`, Toggle, Heal | Allows repeated disconnection/reconnection, with local operations still enabled offline. Once Heal occurs, reachability remains stable. Exploratory weak fairness forces Heal eventually, representing A-07's eventual-reachability premise. Logical endpoint reachability abstracts direct/relay routing. |
| Fair Deliver/Apply | Per-dot weak fairness is an event-level consequence of the actual fixed-fragment retry and finite-queue proof, not a stronger packet-network axiom silently assumed by the algorithm. |
| Fixed valid records | IDs 1,2,4 are C1; ID 3 is C2. ID 2 is outgoing, others incoming. IDs supply the stable display order. Arbitrary record bytes and alternative stable ordering permutations are covered by the mathematical argument, not enumerated by TLC. |
| Bounded user workload | MaxUser limits user/acceptance transitions, including empty open/clear. Automatic acknowledgements are not disabled by that budget. MaxSeq=MaxUser+NM reserves room for at most one automatic visibility acknowledgement per ID per replica. No state constraint truncates an in-flight bulk update. |
| Pure observations | Query execution is a read-only/stuttering observation; full-record bytes are represented by immutable IDs plus payload presence. List consistency follows from the same per-conversation projections and P-07. |
| Retention | Logical events and payloads are never removed. The model does not invent a reclamation rule or claim a bounded-memory implementation. Transport receipts and queue cleanup are proved, not represented byte for byte. |

In exploratory mode the model nondeterministically selects enabled local actions, delivery/application pairs, and connection changes. In scenario mode it follows the nine explicit business/communication schedules, then heals and drains remaining events in canonical order. Fairness in scenario mode ensures that this selected workload is processed; it is not a claim that arbitrary users must eventually choose new operations. Scenario checking is intentionally narrower than exhaustive three-replica exploration.

## 4. Checked properties

| TLC name | Meaning |
|---|---|
| TypeOK | Finite identifiers, conversations, payload sets, local budgets, and origin counters remain within the configured universe. |
| ActiveZero | Every active conversation has unread zero at every published state. |
| PayloadExact | Complete local payload IDs equal the IDs of incorporated admissions, including retained deleted records. |
| CausalExact | Original vector comparisons agree with independent transitive predecessor sets for all accepted event pairs. |
| ClockExact | K equals the componentwise maximum of incorporated event timestamps and K[self]=seq. |
| AbstractAgreement | The concrete vector-based reminder predicate agrees with the ghost causal-set semantics. |
| Convergence | Equal incorporated event sets give equal per-conversation query projections. This is partly an extensional consistency check of the shared immutable event model; the full convergence argument is P-09. |
| TargetValidity | Original open/bulk/singleton targets satisfy their snapshots; targets are conversation-local; automatic acknowledgements cover incoming trigger targets in the recorded active conversation and causally follow the trigger. |
| ScenarioOutcome | The designated scenario outcomes remain true after the scheduled prefix, with case 9's final assertion conditional on complete synchronization. |
| StepSafety | Action property: deletion and acknowledgement effects never shrink, and account observations outside the action's replica/conversation scope remain unchanged. |
| EventuallyIncorporated | Every accepted dot eventually belongs to every replica's incorporated set. |
| Healed | Reachability eventually stabilizes. |

The positive configurations check all applicable rows; ScenarioOutcome is used only for scenarios. Deadlock checking is disabled because a completed finite workload may terminate and stutter. Temporal checking remains enabled, so prematurely stuck schedules or pending updates are not accepted merely because deadlock checking is off: Healed and EventuallyIncorporated still have to hold.

## 5. Actual completed results

| Configuration and raw output | Bounds and method | Actual result |
|---|---|---|
| `ChatHistory.cfg`; `tlc_scenarios_complete.out` | Nine selected schedules; 3 replicas, 2 conversations, 4-message universe; MaxUser=12, MaxSeq=16. Schedules actually include four distinct admitted IDs and seven user operations in case 9, multi-target operations, and automatic follow-on events. Breadth-first state exploration plus temporal checking. | **Boundedly Checked.** Exit 0; explicit `Model checking completed. No error has been found.` 283 generated, **238 distinct**, queue 0, depth **41**; 49 temporal branches, 11,662 temporal-product states. TLC-reported time 02s. |
| `ChatHistory_explore.cfg`; `tlc_explore.out` | All enabled exploratory choices within 2 replicas, 2 conversations, 3-message universe, MaxUser=2, MaxSeq=5. No imposed network-delivery order; offline/local interleavings and duplicate loops included. | **Boundedly Checked.** Exit 0 confirmed by process completion. 142,983 generated, **24,505 distinct**, queue 0, depth **10**; 11 temporal branches, 269,555 temporal-product states. Explicit no-error completion; time 02min 44s. |
| `ChatHistory_negative_delivery.cfg`; `tlc_negative_delivery.out` | Case 2 only; 3 replicas, 4-message universe. Intentionally asserts that delivered Ready events must already be incorporated. | **Violated**, intentionally. Exit 12; IncorrectDeliveryImpliesIncorporation fails after 4 generated/4 distinct states, depth 4. Actual trace preserved in output and summarized in D-06. |
| `ChatHistory_negative_fairness.cfg`; `tlc_negative_fairness.out` | Case 2 only, with fairness removed from Spec. Same account transitions. | **Violated**, intentionally. Exit 13; EventuallyIncorporated fails with a stuttering suffix while a ready event remains unapplied. 24 generated/20 distinct, depth 20, 48 temporal branches. Actual 17-state prefix plus stuttering preserved. |

The scenario universe has four IDs, but does not explore every possible combination up to the configured MaxUser=12 bound: its schedules fix a smaller workload. The broad run's three-message universe does not mean three distinct messages were admitted in one execution with only two local operations. The declared bounds, actual schedules, and explored-state counts are distinguished deliberately. Neither positive run ended from a resource limit or timeout.

TLC uses fingerprints. The final scenario log reports optimistic collision probability 5.8E-16. The broad log reports optimistic 1.6E-10 and actual-fingerprint estimate 2.4E-11. These are TLC's reported estimates, not independent guarantees. Seed 1 is recorded, and the observed fingerprint polynomial for the original broad run was 16; the final scenario command pins polynomial 0.

The original broad run loaded the final checked transition/property definitions before two unused negative-control definitions and scenario-only cases 8/9 were added. Those additions do not affect explore mode. A repeat against the final saved model, pinning fingerprint polynomial 16, also completed with **exit 0**, explicit no-error completion, **142,983 generated / 24,505 distinct states / queue 0 / depth 10**, and **269,555 temporal-product states**. Its TLC-reported duration was **02min 56s**. Raw output is `tlc_explore_current.out`; this confirms the same bounded result on the final source. Earlier completed evidence is not discarded or rewritten.

## 6. Exact commands and reproduction

Run these from `C:\Users\23359\Desktop\CRDT\workspace\stage_3` in cmd.exe. The absolute executable and jar paths are intentional. The following are the exact executed positive and negative commands associated with the table above:

```bat
"C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot\bin\java.EXE" -XX:+UseParallelGC -Xmx2g -cp "C:\Users\23359\Desktop\CRDT\.tools\tla2tools.jar" tlc2.TLC -workers 1 -seed 1 -fp 0 -config ChatHistory.cfg -metadir tlc_scenario_states ChatHistory.tla > tlc_scenarios_complete.out 2>&1
"C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot\bin\java.EXE" -XX:+UseParallelGC -Xmx2g -cp "C:\Users\23359\Desktop\CRDT\.tools\tla2tools.jar" tlc2.TLC -workers 1 -seed 1 -config ChatHistory_explore.cfg -metadir tlc_explore_states ChatHistory.tla > tlc_explore.out 2>&1
"C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot\bin\java.EXE" -XX:+UseParallelGC -Xmx2g -cp "C:\Users\23359\Desktop\CRDT\.tools\tla2tools.jar" tlc2.TLC -workers 1 -seed 1 -config ChatHistory_negative_delivery.cfg -metadir tlc_negative_delivery_states ChatHistory.tla > tlc_negative_delivery.out 2>&1
"C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot\bin\java.EXE" -XX:+UseParallelGC -Xmx2g -cp "C:\Users\23359\Desktop\CRDT\.tools\tla2tools.jar" tlc2.TLC -workers 1 -seed 1 -config ChatHistory_negative_fairness.cfg -metadir tlc_negative_fairness_states ChatHistory.tla > tlc_negative_fairness.out 2>&1
```

The source/configurations are sufficient to reproduce the checks. TLC may create working-state directories and diagnostic trace-exploration auxiliaries in the configured Stage 3 paths. The authoritative negative traces are also fully printed in the retained `.out` files; generated trace-exploration modules are not a corrected algorithm.

Tool version command executed successfully:

```bat
"C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot\bin\java.EXE" -version
```

No Python command, reference implementation, random seed-based Python test, benchmark, or proof-assistant run was performed.

Exact final-source broad-repeat command:

```bat
"C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot\bin\java.EXE" -XX:+UseParallelGC -Xmx2g -cp "C:\Users\23359\Desktop\CRDT\.tools\tla2tools.jar" tlc2.TLC -workers 1 -seed 1 -fp 16 -config ChatHistory_explore.cfg -metadir tlc_explore_states ChatHistory.tla > tlc_explore_current.out 2>&1
```

## 7. Initial failures and intermediate runs

The initial TLC command was the scenario command above without `-XX:+UseParallelGC` or `-fp 0`, with output `tlc_scenarios.out`. It exited **150** at SANY parsing: `Encountered "|->" at line 132, column 5 and token "1"`. Numeric record fields in Schedules were corrected to a sequence. An attempted PowerShell `Move-Item -LiteralPath 'C:\Users\23359\Desktop\CRDT\workspace\stage_3\tlc_scenarios.out' -Destination 'C:\Users\23359\Desktop\CRDT\workspace\stage_3\tlc_parse_attempt.out'` failed with Access denied. Consequently the next run overwrote the first raw output; only the actual diagnostic excerpt recorded here remains for the first attempt. No nonexistent archive is claimed.

The second run added `-XX:+UseParallelGC`, still omitted `-fp`, and again wrote `tlc_scenarios.out`. It exited **150**, reporting `[] followed by action not of form [A]_v`. The retained file contains that semantic-analysis failure. StepSafety's temporal syntax was corrected.

The third run used the same command options, changing only the output to `tlc_scenarios_final.out`. It exited **75** because successor variable `test` was unspecified. It generated eight states/seven distinct at depth one. Next/fairness were corrected to preserve test. This raw output is diagnostic, despite its historical filename containing “final”.

The next same-options scenario run wrote `tlc_scenarios_pass.out` and completed successfully for the original seven cases: 200 generated, 168 distinct, queue zero, depth 28; 49 temporal branches and 8,232 product states. An additional run pinning `-fp 0` wrote `tlc_scenarios_current.out` with the same results. The final nine-case run in the main results table supersedes those narrower scenario runs. Changes after the first pass added the required unseen-lower-key and overlapping-bulk cases; they did not change the approved algorithm or existing model transition rules.

All fixes in this section are to Stage 3 verification artifacts. No failed or partial run is labelled Boundedly Checked. Tool outputs were inspected for completed state exploration and explicit property results, not merely for exit 0.

## 8. Requirement-by-requirement evidence

Proof labels P-01–P-14 refer to `correctness_proof.md`. TLC labels refer to section 4 and completed positive configurations. A bounded result supports only its modeled projection; the separate proof supports the pseudocode-level unbounded claim.

| Requirement | Method and result |
|---|---|
| FR-01 | **Proven**, P-01/P-03/P-05/P-11/P-13: complete incoming admission, automatic acknowledgement, local completion and propagation. **Boundedly Checked** by Admit, PayloadExact, ActiveZero and progress. Physical disk code is not tested. |
| FR-02 | **Proven**, same admission argument for supplied successful outgoing records; P-04 excludes outgoing unread. **Boundedly Checked** with m2. External sending remains outside this algorithm. |
| FR-03 | **Proven**, P-02/P-03/P-05: exact opening targets, close/switch, active persistence and fresh causal acknowledgements. **Boundedly Checked**, including cases 1/2/6/7/8. |
| FR-04 | **Proven**, P-03/P-04: visible singleton target, no collateral visibility/acknowledgement change. **Boundedly Checked**, Delete and TargetValidity/StepSafety. |
| FR-05 | **Proven**, P-03/P-04/P-08: exact two-direction bulk snapshot and atomic application. **Boundedly Checked**, cases 3/7/9. Byte-fragment partial states are abstracted, not tested. |
| FR-06 | **Proven**, P-06: valid inactive-origin setting activates; concurrent settings survive. **Boundedly Checked**, exploratory reminder actions and cases 4/5. |
| FR-07 | **Proven**, P-02/P-06: exact causal cancellation and origin precondition. **Boundedly Checked**, CausalExact/AbstractAgreement and cases 4/5. |
| FR-08 | **Proven**, P-01/P-07: complete sorted histories, exact consistent summaries, pure queries. **Boundedly Checked** for the modeled History/Obs projections; concrete list API execution is not modeled. |
| FR-09 | **Proven**, P-03/P-05/P-11: local finite processing, atomic whole effects, origin preconditions and targets. **Boundedly Checked** for publication/active/target safety. Actual processing time is not measured. |
| SR-01 | **Proven**, P-12/P-13 with isolation P-07. **Boundedly Checked**, EventuallyIncorporated. |
| SR-02 | **Proven**, P-03/P-05: immutable exact targets, separate fresh automatic effects. **Boundedly Checked**, TargetValidity and cases 2/7/8. |
| SR-03 | **Proven**, P-08 union equivalence for final visibility, with separate atomicity argument. **Boundedly Checked** for target application, not a separate exhaustive relational equivalence test. |
| SR-04 | **Proven**, P-04/P-06/P-07 disjoint projections; reminder may be active on empty history. **Boundedly Checked** for modeled actions/StepSafety and reminder paths. |
| SR-05 | **Proven**, P-02/P-06, including transitive missing predecessors. **Boundedly Checked**, CausalExact and AbstractAgreement. |
| SR-06 | **Proven**, P-01/P-04/P-12/P-13: message/event identity distinction, full retained records, self-sufficient propagation. **Boundedly Checked**, PayloadExact and duplicate admission/delivery cases. Optional payload omission is not used. |
| CR-01 | **Proven**, P-09 for equal full incorporated updates and causal relations, including generated acknowledgements and future updates. **Boundedly Checked**, Convergence projection consistency. |
| CR-02 | **Proven**, P-12/P-13 from fixed retries and A-07, even with continued arrivals. **Boundedly Checked**, EventuallyIncorporated and Healed under finite-model fairness. Unbounded continued traffic is a proof claim, not a finite experiment. |
| CR-03 | **Proven**, P-01 set membership and immutable conversation. **Boundedly Checked** in visible-ID projections and TargetValidity. |
| CR-04 | **Proven**, P-01/P-04/P-13: exact local visibility, full records, eventual undeleted visibility and final histories. **Boundedly Checked** for PayloadExact, projections and eventual incorporation. |
| CR-05 | **Proven**, P-04 persistent deletion union. **Boundedly Checked**, StepSafety and reordered deletion/admission cases 3/6/7. |
| CR-06 | **Proven**, P-04/P-05 acknowledgement provenance/iff/permanence. **Boundedly Checked**, TargetValidity, ActiveZero and StepSafety. |
| CR-07 | **Proven**, P-04/P-05 cardinality and active closure. **Boundedly Checked**, ActiveZero and scenario unread outcomes for both directions. |
| CR-08 | **Proven**, P-01/P-10 same-dot idempotence and continuation behavior. **Boundedly Checked** for duplicate delivery/admission interleavings; comparison against every unbounded future is mathematical. |
| CR-09 | **Proven**, P-02/P-09/P-10; no causal-delivery dependency gate. **Boundedly Checked** with arbitrary small-bound delivery/application order and explicit reordered histories. |
| CR-10 | **Proven**, P-08 operation-by-operation sequential refinement. **Boundedly Checked** within the explored prefixes and fixed schedules. |
| CR-11 | **Proven**, P-07 supplied stable total-order sorting. **Boundedly Checked** for the fixed ascending record order used by History; other stable orders are not enumerated. |
| CR-12 | **Proven**, P-01/P-12/P-13 persistent effects and eventual semantic incorporation. **Boundedly Checked**, monotonicity and progress properties. |
| CR-13 | **Proven**, P-07 filters and same-conversation generated acknowledgement; global knowledge is not global application. **Boundedly Checked**, StepSafety/TargetValidity and cross-conversation cases. |
| DC-01 | **Proven**, P-09: compatible immutable-map join is an inflationary associative/commutative/idempotent least upper bound. |
| DC-02 | **Proven**, P-03/P-11 inspection of finite local transitions; no distributed lock/barrier/consensus. |
| DC-03 | **Proven**, P-11/P-12: origins allocate their own updates, transport only relays bytes and receipts; no central management sequencer. |
| DC-04 | **Proven**, P-02/P-11/P-12: vector causality and no correctness dependence on physical time or delay bounds. |
| DC-05 | **Proven**, explicit join/projections/transitions/progress arguments P-01–P-14; no unexplained CRDT library call. |
| ER-01 | **Unverified** as a complete cost-analysis deliverable in this stage. Stage 2 provides parameterized work descriptions; P-11 establishes finite local work. Full cost accounting is the later efficiency-analysis responsibility. |
| ER-02 | **Unverified** as complete communication-cost evidence. P-12 establishes progress and no finite retransmission bound under arbitrary loss; no quantitative traffic experiment was run. Responsibility remains with the later efficiency analysis. |
| ER-03 | **Proven** for payload retention/availability and the absence of payload removal (P-01/P-13/P-14). **Unverified** for the complete storage-cost analysis, which is a separate later-stage deliverable. |
| ER-04 | **Unverified** for full metadata-growth evaluation; indefinite growth is explicitly admitted and no bounded-storage claim is made. Later efficiency analysis owns that evaluation. |
| ER-05 | **Proven**, P-14, for the cleanup actually performed and its safety conditions; logical-history removal is explicitly not guaranteed or implemented. Full cost discussion belongs to the later analysis. |
| ER-06 | **Unverified** for complete quantified baseline comparison. Stage 2 describes a semantics-equivalent frozen-snapshot reference, but no full comparison or benchmark is claimed here. |

A-01–A-12 are environmental assumptions, not mandatory algorithm outcomes to “pass” experimentally. Their truth in a deployment is **Not Applicable** to this model check's responsibility: the fixed sets/valid records/retained storage/trusted execution define valid histories; progress uses A-07; physical clocks are not used; sufficient finite-prefix resources are assumed exactly as supplied. Deployment validation owns whether those premises hold. Out-of-scope security, external sending/delivery mechanisms, membership change, crash recovery, and physical erasure are also Not Applicable to this algorithm component. No new restrictive environmental assumption was added to obtain a positive result.

Sections 2–3/12–14/20–21 set scope, interpretation, and stage discipline. The proof/refinement uses Stage 1's established semantics and independent per-conversation behavior; all authored deliverables remain in Stage 3. The scenario examples are illustrative checks and do not replace universal properties. Optimization objectives have no numerical acceptance thresholds and are not reported as met by these correctness results.

## 9. Remaining scope and stage disposition

No mandatory Stage 3 artifact, proof argument, requested TLC execution, or counterexample analysis is left unfinished. There is no blocker for this approved algorithm. The pending complete efficiency evaluation is scheduled later-stage work and is intentionally not listed as an unfinished Stage 3 obligation. Stage 4 must carry forward the explicit limits: bounded workloads and selected three-replica schedules, abstract transport/codec/storage rather than implementation verification, probabilistic fingerprints, unbounded retained history, and the ER analyses not completed here.

No independent final acceptance, production suitability, finite latency guarantee, bounded resource guarantee, or implementation correctness claim is made. Only the controller owns stage_report.json; it was not read or written in this stage. The final response uses the schema's four report fields and does not advance to Stage 4.

Final file-persistence check: a PowerShell loop over only the five required deliverable paths used `$stage3Utf8 = [System.Text.UTF8Encoding]::new($false, $true)` and `$stage3Text = $stage3Utf8.GetString([System.IO.File]::ReadAllBytes($stage3Path))`. Actual result: exit code 0; all five decoded successfully as UTF-8 and returned their expected document/module titles. This check does not add safety/liveness evidence beyond the TLC results and proof arguments above.
