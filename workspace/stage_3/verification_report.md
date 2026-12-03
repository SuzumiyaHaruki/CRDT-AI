# D-07 — Verification Evidence Report

The selected design is the state CRDT with exact message flags, causal prefix coverage, per-origin reminder maxima, guarded deltas and fixed metadata checkpoints. [D-05](correctness_proof.md) establishes its abstract safety and progress under A-01–A-13. [D-06](counterexample_analysis.md) records counterexamples, verification repairs and adversarial histories. This package verifies the specified algorithm; it is not a production implementation or Section 17 acceptance.

The Stage 3 baseline inventory is [results_summary.md](results_summary.md); [results_index.json](results_index.json) validates its relevant saved model/configuration hashes and records historical design hashes. That baseline has 19 successful exhaustive configurations, one seeded simulation, ten detected faulty variants and eleven reachability witnesses, all 41 with their expected results. Diagnostic, superseded and incomplete exploratory runs are separate. The current post-audit inventory is [Stage 4 final_evidence.json](../stage_4/final_evidence.json): 64 completed runs, comprising reruns of all 52 previously submitted configurations and twelve audit/cache additions. D-05 P12–P13 and the Stage 4 D-10 matrix supersede later-stage placeholders below. Existing model abstractions are unchanged; the added journal model and refinement supply AUD-001's new proof obligations.

## 1. Reproduction and evidence integrity

Tools actually used: TLC2 **2026.11.28.004411**, revision **40a7882**; Eclipse Adoptium Java **21.0.13.1**, 64-bit Windows 11; Python 3.13. No additional package or network access is needed. TLC ran with a 1536 MiB maximum Java heap, ParallelGC, fingerprint polynomial 0, `-fpmem 0.2`, one worker unless the manifest says two, and coverage statistics enabled. Logs report TLC's probabilistic fingerprint-collision estimates; these are bounded model-checking results, not a collision-free formal proof.

From `C:\Users\23359\Desktop\CRDT`, one current core check is reproduced with:

```powershell
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' -B `
  'workspace/stage_3/run_verification.py' ChatHistory.tla ChatHistory.cfg reproduce_core
```

The runner executes Java using the exact absolute paths supplied by the input pack. Each `results/<label>.json` contains its full argument array, working directory, UTC start, elapsed time, exit code, mode and SHA-256 input hashes. Each `.log` contains unedited TLC output including version, bounds via configuration parsing, coverage, completion statistics and any trace. For expected failures, `_trace.json` is the machine-readable full counterexample. The runner refuses to overwrite evidence labels. Console output is only a short tail; use the saved log for the actual result.

The corresponding direct command shape, with the exact run-specific values available in the manifest, is:

```powershell
& 'C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot\bin\java.exe' `
  -Xmx1536m -XX:+UseParallelGC -cp 'C:\Users\23359\Desktop\CRDT\.tools\tla2tools.jar' `
  tlc2.TLC -workers 1 -fp 0 -fpmem 0.2 -coverage 1 -noGenerateSpecTE `
  -config ChatHistory.cfg -metadir results/reproduce_direct_states `
  -dumpTrace json results/reproduce_direct_trace.json ChatHistory.tla
```

Run that direct command from `workspace/stage_3`. To reproduce the entire current suite, using fresh output labels:

```powershell
$py = 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe'
$suite = Get-Content -LiteralPath 'workspace/stage_3/verification_suite.json' -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($case in $suite) {
    $runLabel = 'reproduce_' + $case.label
    $extra = @($case.options)
    & $py -B 'workspace/stage_3/run_verification.py' $case.module $case.config $runLabel @extra
    $result = Get-Content -LiteralPath "workspace/stage_3/results/$runLabel.json" -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($result.returncode -ne $case.expected_exit) { throw "Unexpected result for $runLabel" }
}
```

Exit 0 is required for positive checks; exit 12 and an invariant trace are required for the faulty/witness configurations. The Python runner itself reports rather than propagates TLC's exit code, so the suite checks the manifest. Use a different prefix for another reproduction. To verify the submitted evidence and regenerate its index:

```powershell
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' -B `
  'workspace/stage_3/summarize_results.py'
```

The summarizer rejects unfinished final runs, wrong exit codes, missing expected traces and changed relevant model/configuration hashes. A manifest hashes all TLA files present at that run; only its module and transitive local imports are relevant to that run, so later addition of an unrelated component does not invalidate it. `verification_suite.json` is the reproduction inventory, not a second model implementation. All text is UTF-8. Inputs/prompts/audits and controller-owned reports were not edited.

## 2. Model correspondence

### 2.1 Main model: ChatHistory.tla

`ev` is a verification-only immutable sequence of original event descriptions. Its index names a ghost effect; each effect also records origin, origin-local dot, kind, conversation, original add/ack/delete targets and causal predecessor set. Sequence order records the checker execution, not a central runtime order. `seen[r]` describes incorporated effects; `kn`, `ak`, `dl`, `sm`, `cm` are independently maintained concrete canonical projections. `Projection` compares these fields to unions and an explicit causal setting/clear oracle. It is an invariant to be tested, not used as a transition guard. Headers/body bytes are abstracted to immutable IDs with fixed conversation/sender/order assignments.

| Algorithm transition / observable state | Main-model action / variable | Correspondence and supporting check |
|---|---|---|
| External incoming/outgoing full-record acceptance | `Local(...,"add",...)`; `pins` | Fresh origin event; immutable keyed membership; first accepting body pinned. Incoming is a configured subset, outgoing its complement. |
| Open, close, switch, clear, delete, set/clear reminder | `Local` kinds `open`, `close`, `clear`, `delete`, `set`, `remclear` | Origin preconditions and full targets; delete requires active conversation and pin/cache availability. Opening ignores cache completeness. |
| Same-publication external automatic acknowledgement | `Local` add's `ack` target | Contracts the real acceptance plus its immediate automatic dot into one observable bundle; see the refinement explanation below. |
| Remote join plus new automatic effect | `ApplySnapshot`, `Incorporate`, new `auto` event | Complete original snapshot targets; causal closure; active closure with a separately identified local event. |
| Send, delivery, staging and incorporation | `Send`, `Deliver`, `Drop`, `Incorporate`; `wire`, `mail` | A frozen packet remains separate from canonical state; delivery alone does not apply it. Retained packets allow duplicate delivery; source state can change after capture. |
| Coarse complete synchronization | `Direct` in `DirectSpec` | Used for a larger semantic state check; concrete fixed transfer is independently checked below. |
| History/unread/reminder query projection | `Hist`, `Unread`, `Flag` | Exact message membership and summaries after every observable step; actual keyset paging is handled by Initialization plus D-05 P6. |
| Fixed body request, source reply, final result, eviction | `FetchStart`, `FetchReply`, `FetchFinish`, `Evict` | Requested IDs fixed; source must have a live complete copy; receiver rechecks deletion before exposure. `ok` is a sticky failure observation. |
| Joining device / offline retained state | `ready`, `NewReplica`, `Availability` | New device can accept external records before a baseline; management waits for ready; offline devices retain state and can run local operations. Main join contracts a zero-body-limit initialization. Full selected-body lifecycle is separately checked. |
| Service and cleanup | `Service`, `report`, `Cleanup`, `logHeld` | Reports are independent of actual availability; log cleanup leaves semantic summaries and live pins intact. Detailed session release/progress is in components. |

The main-model contraction of acceptance and immediate automatic acknowledgement preserves target sets, visible state and causal boundaries: no legal observable state or local command exists between them; every later effect observing the bundle follows both. The runtime's two dots are order-preservingly renamed to one bundle rank in this model, so reminder maxima comparisons and prefix relations are unchanged. This is a verified-state abstraction, not permission for an implementation to lose the two runtime identities. D-05 P1/P3 and PatchTransfer's complete-effect coverage justify the refinement. Remote auto effects remain explicit, allowing the convergence check to include them.

`StateOK` contains `TypeOK`, `Projection`, `CausalClosed`, `ActiveZero`, `ContentPreserved`, `Convergence`, `NoResurrection` and `ok`. Sets directly enforce one instance per ID; fixed message mappings directly enforce conversation assignment. Immutable header/record equality and stable ordering therefore rely on the input assumptions plus D-04's checks, rather than being adversarial malformed-data tests. Monotone acknowledgement/deletion follows from append-only ghost events/seen sets and the checked projection. Convergence is conditioned on equal seen effects, including generated auto-acks; local active/cache states are deliberately excluded.

### 2.2 Focused models for essential mechanisms

| Module | Concrete mechanism represented | Assertions / progress and refinement |
|---|---|---|
| `PatchTransfer.tla` | Per-origin complete prefixes, event contexts and omitted redundant fields; arbitrary journal discard; frozen planner journal/cut; receiver/source changes during planning; delta chain or checkpoint fallback | `CompletePrefixes` independently unions original full effects; `PlanCertificate` checks base-plus-fields equals covered effects; `Terminates` checks fixed planning completion. Arbitrary monotone fact sets abstract message flags and max-register downsets. D-05 P5 proves the general semilattice lifting and bounded-comparison fallback. |
| `SessionSafety.tla` | Two successive requests, two separately delivered chunks, persistent highest sequence, stale requests/replies/controls, cancellation and arbitrary false availability reports | `Safety` checks reconstructed payload equals the response captured for that request and is applied once. Packets remain replayable indefinitely. Finite request bound is a safety bound, not a liveness guarantee. Encoding and durable handle publication are refined by D-05 P8. |
| `FixedTransfer.tla` | Arbitrarily wrong reports before stabilization; correct eligible or persistently absent suffix; immutable finite response with lossy/repeated chunks; source changes forever | `Safety`, and `Progress` for either complete transfer or absent-peer release. Two- and four-chunk configurations. A fresh eligible session after stabilization is the abstraction boundary; SessionSafety and P9 cover the finite stale prefix and retries leading to it. |
| `Initialization.tla` | Reachable seeded source history, bootstrap ID, fixed source cut/recent selection, per-conversation and byte limits including oversized records, concurrent source admission/deletion/sync, body response races, pending pages at every bounded boundary, cache eviction | `Safety` checks fixed selection/budgets, bootstrap preservation and live-only returned results. `Initialized` and `PagesFinish` are temporal. Source records are retained at the source; the model contracts transport into fair response steps, justified by FixedTransfer/P9. Main model covers the acknowledgement/reminder part of the baseline. |
| `ReminderCompression.tla` | Explicit setting/clear events keyed by `(origin,counter)` and known event sets, versus independently maintained two-maxima summaries; three replicas, two conversations, five local operations | `Safety` checks causal closure, both exact maxima and equivalence to surviving setting tokens. Removing the main model's arbitrary global enumeration order merges equivalent histories; all enabled reminder operations and merge interleavings remain. D-05 P4 proves the unbounded specialization. |
| `Scenarios.tla`, `Witnesses.tla` | Scripted required histories and reachability predicates using the same main actions | Eight safety/completion regressions and eleven expected-false invariant witnesses. They supplement nondeterministic exploration; they do not substitute for it. |

For monotone maxima in the patch abstraction, a field value n can be represented by facts `(field,1)..(field,n)` in a finite bounded domain; joining these downsets is maximum. Omitting an already-covered downset is exactly guarded redundant-field omission. Thus the patch component tests a more general monotone-fact mechanism, while the reminder component checks the specific compressed business interpretation. No component is asserted to be a full executable implementation of D-04.

## 3. Bounds, exploration and results

Final numbers and links are generated in [results_summary.md](results_summary.md). Main completed exhaustive results:

| Run / configuration | Bounds and search | Distinct states / depth | Result |
|---|---|---:|---|
| `core_small_05` / ChatHistory.cfg | 2 replicas, 2 conversations, 2 messages (one incoming, one outgoing), at most 2 local business operations, at most 1 wire and 1 delivered snapshot, no environment toggles; full send/deliver/incorporate/content actions | 164,692 / 24 | Boundedly Checked, StateOK |
| `core_three_02` / ChatHistoryThree.cfg | 3 replicas, 2 conversations, 3 messages (2 incoming, 1 outgoing), 3 local operations with at most one non-auto operation per origin; complete direct joins; replica symmetry and CoreView | 147,307 / 12 | Boundedly Checked, StateOK |
| `single_replica_01` / SingleReplica.cfg | 1 replica, 2 conversations, incoming/outgoing messages, 4 local operations; no remote peer required | 11,347 / 6 | Boundedly Checked, StateOK |
| `patches_02` / PatchTransfer.cfg | 2 origins, 2 arbitrary facts, 2 local effects, all target subsets, journal loss, arbitrary merges and frozen plans | 205,658 / 14 | Boundedly Checked, Safety and Terminates |
| `sessions_03` / SessionSafety.cfg | 2 request IDs, 2 chunks, source state changes, arbitrary availability/report booleans and replayed packet/control sets | 27,280 / 21 | Boundedly Checked, Safety |
| `initialization_02` / Initialization.cfg | 4 IDs across 2 conversations, lengths 5/1/2/1, initial budget 3, per-conversation count 2, page size 2; every boundary in {0,1,2,3,4} | 157,322 / 22 | Boundedly Checked, Safety, Initialized, PagesFinish |
| `initialization_zero_01` / InitializationZero.cfg | Same IDs/source with zero initial body budget and page size 1 | 87,506 / 21 | Boundedly Checked, same properties |
| `transfer_live_02` / FixedTransfer.cfg | 2 chunks; eligible endpoints after arbitrary unstable prefix; lossy transport; ongoing source noise | 174 / 14 | Boundedly Checked, Safety and Progress |
| `transfer_four_01` / FourChunks.cfg | Expanded to 4 independently lossy chunks | 2,142 / 20 | Boundedly Checked, Safety and Progress |
| `transfer_absent_01` / AbsentTransfer.cfg | Peer persists unavailable; stale reports eventually correct; local source remains running | 28 / 5 | Boundedly Checked, Safety and eventual release |
| `reminder_compression_01` / ReminderCompression.cfg | 3 origins, 2 conversations, 5 setting/clearing operations, every valid causal context and merge order within the bound, origin symmetry | 394,141 / 14 | Boundedly Checked, Safety |

The three-replica main configuration restricts each origin's non-auto events to expose concurrency economically; it does **not** cover repeated management operations at one origin. Single-replica, reminder, patch, scenario and simulation checks cover that separate dimension. `CoreView` omits only `logHeld`: with Fault=None, dropping that optional log is an observational stutter, and deleted-pin cleanup remains enabled independently of it. It changes neither future canonical transitions nor the checked invariants. Fault configurations do not use that view. Replica symmetry is used only where replica names are interchangeable, never with a designated joining device or temporal liveness checks.

Exploration began with the small full-network model; parse/model errors were repaired, then bounds expanded to three replicas, four local operations on one replica, more reminder operations, four chunks, bounded initialization/pages and the targeted histories. Diagnostic runs and repairs are detailed in D-06, including superseded boolean guards. No failure is hidden by relabeling a model error as an algorithm proof. Coverage goals, rather than a single large monolithic configuration, determine the component decomposition.

One exploratory run is incomplete: `reminders_five_01`, the main sequence-history model restricted to five reminder operations, was closed after the focused `reminder_compression_01` finished the same reminder coverage. Its last recorded progress was 4,820,495 generated / 1,038,605 distinct states, depth 10, with 623,783 queued states; it is not counted as a bounded pass. The cause of redundant exploration was the main model's global ghost-event enumeration order. Renaming each ghost event to `(origin,dot)` preserves its kind, conversation, context edges and each replica's known set, as well as all reminder maxima and enabled set/clear/merge transitions. Conversely, any focused event graph has a topological enumeration giving a main-model reminder history; log-only cleanup is a stutter. Thus this decomposition keeps three replicas, both conversations, all valid repeated reminder operations and causal interleavings at the five-operation bound. The completed component explored 2,521,927 generated / 394,141 distinct states in 206.110 seconds. This was a coverage-preserving verification reorganization, not an external resource-limit claim or abandoned required check. The interrupted manifest retains its command/hashes and disposition; its exec session ended with code 1 without a TLC completion code.

The seeded full-model simulation `core_simulation_02` used **3 replicas, 4 messages, 2 conversations, 12 local business operations, 2 wire/2 delivered packets, one designated joining replica, and 6 availability/report toggles**, with seed **20261203**, maximum depth **160**, **1,000 traces** and **203,511 states checked**. It found no violation. This is **Experimentally Observed**, not exhaustive at those bounds. The exact command includes `-simulate num=1000 -depth 160 -seed 20261203`. State checks can exceed the sum of retained trace lengths because TLC examines generated successors during simulation.

Eight finite scenario configurations each completed all scripted steps and checked their endpoint and intermediate assertions; depths range from 10 to 19. Eleven expected-counterexample witness checks prove the listed endpoints, three-way concurrency and both automatic acknowledgement paths are reachable. Ten deliberately faulty variants each produced the intended invariant failure. Their traces and repairs are in D-06; they are meaningful checks of the assertions, not normal-algorithm failures.

## 4. Fairness, progress and nonvacuity

Safety configurations have no fairness premises and permit indefinite network delay/absence. They disable deadlock reporting because operation bounds and completed scripted histories can legitimately stop producing nonstuttering successors. For progress, explicit temporal properties still reject a forever-stalled required milestone.

- PatchTransfer uses weak fairness of Extend and Finish. The captured journal and source goal are finite; new events cannot extend that plan's work set. When applicable entries end or the target is covered, Finish stays enabled. `plan.on ~> ~plan.on` is checked. Begin and nonempty Extend/Finish have nonzero coverage in the raw output, so the premise is reachable.
- FixedTransfer uses weak fairness of Stabilize, Correct, Start, Publish and Reclaim, and each Offer; it uses strong fairness of each fixed-chunk Deliver. This is the finite channel abstraction of A-07: if a fixed chunk remains needed, the scheduler retries that exact packet infinitely, and repeated transmissions between reachable endpoints must yield deliveries. Deliver can be only intermittently enabled because Loss removes offers, so weak fairness alone would be too weak. This is not an added reliable-single-send assumption. Stabilize/Correct express A-07/A-13's eventual suffix; arbitrary finite flapping remains possible before it.
- FixedTransfer's `Noise` can change the source forever without changing the captured response. Noise need not be fair, so the checked behaviors include both ongoing change and quiescence. No progress property requires updates to stop. The moving-response negative control reaches an active transfer, demonstrating that its antecedent is possible.
- Initialization uses weak fairness of Capture, Sync, Respond, Resolve and FinishInit. These stand for local work and the eventual completion of eligible concrete transfers. Selected IDs never expand. Any missing selected/page ID has a live source body or eventual deletion evidence under the model's source-access premise. `Initialized` and `(pagePending != {}) ~> (pagePending = {})` are checked. Positive coverage includes nonempty selections, pending pages, replies and resolution; the late-body control demonstrates the important deletion/reply race.
- Scenarios use weak fairness of the next scripted step. `Finished` catches invalid scripts/preconditions. Endpoint witness traces separately demonstrate all steps actually occur.

The complete network's unbounded CR-02 theorem is **Proven by D-05 P9**, supported by these bounded progress components; it is not labeled an exhaustive TLC check of infinitely many origins/updates. The scheduler's finite-round/FIFO argument, eventual per-peer discovery, repeated fixed requests and preservation of canonical cuts connect the components. Arbitrary delay, no-online reports and ongoing arrivals do not become a hidden time bound. A permanently inaccessible sole copy remains A-09's explicit exclusion.

## 5. Interaction coverage and abstraction limits

The following map covers D-01's histories and Section 15.2's interaction list. “Proof” means the indicated D-05 lemma; the precise small-instance configuration is given where machine evidence exists. Larger numerical examples are covered by induction, not claimed as literal TLC history sizes.

| Histories / interaction | Evidence |
|---|---|
| H-01/02: same-ID duplicates, both senders, single-device operations, active state across disconnect/switch | SingleReplica, main simulation; external-auto witness; P2/P3/P6. |
| H-03/04/15: unknown lower-key arrival, exact clear, missing-body open/clear including outgoing messages | Scenarios 1/2, main projection; P2/P5. No numeric watermark exists. |
| H-05/23: automatic acknowledgement before/after close, body downloads independent | Scenario 6; both auto witnesses; small nondeterministic model and P3. |
| H-06/07: independent admissions, deletion/acknowledgement delivery orders, effects retained | Core/patch projections; Scenario 2 for independent same-ID admissions; P1–P3/P7 prove arbitrary conflicting target unions, including schedules beyond the small operation bound. |
| H-08/09: overlapping clears and fragmented atomic bulk effects | PatchTransfer permits arbitrary {a,b} target subsets and complete-effect application; partial-effect control and Scenario 8. P2/P5/P8 prove general overlap and atomicity. A literal three-message overlapping-clear trace is not separately claimed. |
| H-10/11/12: causal/concurrent reminder settings and clears, stale setting replay | ReminderCompression, Scenario 7, ClearWins control, guarded patch model; P4/P5. |
| H-13: two-conversation isolation and switches | Core projections with K=2, Scenarios 1/6/8; P6 frame argument. |
| H-14: joining during admission/deletion, bounded recent selection, bootstrap | Scenario 3, Initialization/InitializationZero and fixed transfer; P10. |
| H-16/17: offline targets/active state survive cleanup and recovery; later incoming auto-ack | Scenario 4 plus Scenario 6's active incorporation, core simulation; P3/P7/P10 compose the retained-active/offline-operation case. |
| H-18/19: lone survivor, stale online/offline reports, report-only safety and eventual discovery | SingleReplica, SessionSafety's arbitrary reports, FixedTransfer eligible/absent configurations; P9/P10. Service reports never imply a receipt. |
| H-20: sole live-body retention during eviction | Main ContentPreserved, EvictPin control and P7. Custody handoff is not selected; the optional handoff branch is Not Applicable to this design. |
| H-21/22: missing versus end, different page ranges/sizes, cursor deletion/insertion, late body | Initialization explores every bounded boundary for both conversations with concurrent source updates and page sizes 1/2; Scenario 5 and LateBody control. P6 proves stable keyset continuation and gaps; page presentation uses a set window in the component, so sorted serialization is a proof claim. |
| H-24: continuing operations/joins while fixed old obligations remain | FixedTransfer source noise, PatchTransfer changing source/receiver during a captured plan, Initialization fixed selection; P9's general scheduler and per-fixed-update quantifiers. No finite run proves infinitely many joins. |
| H-25/26: empty/no-op effects, old updates before dependencies, complete causal repair | Core local constructors, NoGuard/Partial controls, PatchTransfer fallback; P2/P5. A standalone causally dependent effect is not incorporated early; its packet may arrive early without becoming a logical effect. |

Safety-essential abstractions are backed by focused checks or explicit refinement arguments: byte transport by SessionSafety/FixedTransfer plus exact codec rules; contextual patches by PatchTransfer; reminder compression by ReminderCompression; full initialization/content selection by Initialization; pins and retained offline state by core invariants/P7. These are not a machine-checked composition proof. The production actor, persistent-tree implementation, byte codec, durable filesystem writes, real device service and real network stack have no supplied implementation to execute. Their specified primitive contracts and mapping are proof obligations for any future implementation, not blockers to verifying this algorithm specification.

## 6. Mandatory requirement evidence

Categories use Section 18.2 literally. **Proven** denotes the mathematical argument in D-05 under the stated model, not a TLC theorem-prover certificate. **Boundedly Checked** applies only to completed finite configurations; **Experimentally Observed** to simulation. **Unverified** is used for genuinely unfinished later-stage work. No selected-algorithm mandatory behavior is currently classified Violated. Not Applicable is used only for excluded components, not as a waiver.

### 6.1 Functional and semantic requirements

| ID | Result and evidence |
|---|---|
| FR-01 | Proven P2/P7: complete incoming record and pin durable before publication. Boundedly Checked add/pin/projection; external-auto witness. |
| FR-02 | Proven P2/P7: same constructor for successful outgoing send/additional outgoing delivery; no unread contribution. Boundedly Checked outgoing IDs in core, SingleReplica and Scenario 1. External send success is supplied by A-04, not reimplemented. |
| FR-03 | Proven P2/P3/P6: exact open targets, local switch/close, active closure independent of bodies, disconnect retains active. Boundedly Checked core, Scenarios 1/4/6 and auto witnesses. |
| FR-04 | Proven P2: active/live/complete-body origin preconditions and singleton delete; preserved remote effect. Boundedly Checked SingleReplica and Scenarios 3/5. |
| FR-05 | Proven P2/P5: full pre-state target including missing/outgoing IDs. Boundedly Checked Scenarios 1/4/8; Retarget/Partial controls. |
| FR-06 | Proven P4: inactive-only set and concurrent survival. Boundedly Checked reminder oracle and Scenario 7. |
| FR-07 | Proven P4: active-only clear cancels causal predecessor settings. Boundedly Checked reminder oracle; ClearWins control. |
| FR-08 | Proven P6/P9: one-state query/list, all K summaries, bounded keyset pages, missing/range/end distinction, finite fixed retrieval with deletion checks. Boundedly Checked core summary predicates and Initialization Safety/PagesFinish; ordering serialization and list construction are direct pseudocode proofs, not GUI tests. |
| FR-09 | Proven P2/P3/P5/P8: local finite work, exact preconditions/targets, all-or-nothing root publication and complete remote batches. Boundedly Checked single-device, patch, session and bulk scenario; Partial control. |
| FR-10 | Proven P10: coherent metadata, source-cut bounded selection, no implicit full-body download/no init acknowledgement, finite certificate and continuing sync. Boundedly Checked Scenario 3 and both initialization configurations. |
| FR-11 | Proven P9/P10: repeated discovery, report-only scheduling, fair peer probes and safety with no online peers. Boundedly Checked arbitrary reports in SessionSafety and eventual correction in FixedTransfer. |
| FR-12 | Proven P7/P9/P10: retained-state local usability and specified recovery certificate, original offline effects/active preserved; eventual reconciliation. Boundedly Checked offline Scenario 4 and component mechanisms; global remote freshness at completion is not promised. |
| SR-01 | Proven P9: every accepted management effect disseminates account-wide; P6 retains conversation scope. Boundedly Checked merges/projections. |
| SR-02 | Proven P2/P3/P5: fixed original targets; auto-acks are additional effects. Boundedly Checked Scenario 2; Retarget control. |
| SR-03 | Proven P2: union of singleton targets equals bulk target, with separate bulk atomicity. Boundedly Checked exact union fields and Scenario 8; Partial control. |
| SR-04 | Proven P2/P4/P6: separate fields/frame property. Boundedly Checked reminder oracle and core projection. |
| SR-05 | Proven P4: prefix cancellation is equivalent to explicit causal setting tokens. Boundedly Checked ReminderCompression and Scenario 7. |
| SR-06 | Proven P1/P2/P7/P9: immutable ID deduplication, metadata-only acceptance with exact targets/counts/causality, pins and external-independent dissemination. Boundedly Checked duplicate admissions/merges and content invariant. |

### 6.2 Correctness requirements and constraints

| ID | Result and evidence |
|---|---|
| CR-01 | Proven P1–P6/P11: deterministic projection of equal complete effects including auto-acks. Boundedly Checked Projection/Convergence. |
| CR-02 | Proven P9/P10/P11: each fixed accessible effect reaches each eligible replica; finite-cut joins and quiescent agreement. Boundedly Checked component temporal properties; not an exhaustive unbounded network liveness result. |
| CR-03 | Proven P1/P2/P6; set-based uniqueness and fixed assignments directly represented, with TypeOK/Projection checked. |
| CR-04 | Proven P2/P7/P9: exact accepted-minus-deleted history and origin pin preservation; Boundedly Checked ContentPreserved and retrieval components. |
| CR-05 | Proven P3/P6/P7: persistent del, filtered bodies/current query. Boundedly Checked NoResurrection/ok/good and ForgetDeletion/LateBody controls. |
| CR-06 | Proven P2/P3: acknowledgement iff valid applied target, monotone. Boundedly Checked explicit target oracle; NoAuto control. |
| CR-07 | Proven P3/P6: exact set cardinality and active zero. Boundedly Checked Unread/ActiveZero; counts independent of cache. |
| CR-08 | Proven P1/P3/P5/P8: idempotence with future continuation and session one-application guard; Boundedly Checked repeated snapshots/chunks and StaleApply control. |
| CR-09 | Proven P1/P5: join order independence with complete causal-prefix dependency enforcement and fallback. Boundedly Checked patch certificates, replayed session packets and core snapshots. |
| CR-10 | Proven P2–P4/P11 by causal-chain induction; Boundedly Checked SingleReplica and sequential scenario segments. |
| CR-11 | Proven P6 using immutable supplied total order; bounded Initialization window selection checked. No assumption of consecutive keys. |
| CR-12 | Proven P1/P5/P7/P10: identities/effects/causal comparisons survive joins, cleanup and retained recovery. Boundedly Checked prefix/projection invariants and Scenario 4; NoGuard/ForgetDeletion controls. |
| CR-13 | Proven P6 frame/isolation argument; Boundedly Checked two-conversation projections and Scenarios 1/6/8. |
| CR-14 | Proven P7/P10: logs dispensable after canonical durability; offline reports release wait-only transfers even with one available device; Boundedly Checked Discard, Cleanup and absent-transfer Progress. |
| DC-01 | Proven P1/P5: explicit join-semilattice plus guarded delta certificates. Boundedly Checked oracle refinement, not reliance on a library name. |
| DC-02 | Proven P2: local actor jobs need no global barrier/lock/consensus. SingleReplica checks reinforce independent completion; the code paths contain no remote wait. |
| DC-03 | Proven P1/P2: local identities and causal conflict resolution, no authority approves ordinary operations. External sending remains explicitly outside this restriction. |
| DC-04 | Proven P1/P4/P9/P10: counters/causality and eventual service reports; no physical clock/delay bound establishes correctness. |
| DC-05 | Proven/documented by D-04 constructors, D-05 algebra and all explicit models. No third-party CRDT library substitutes for the argument. |

### 6.3 Analysis, prose requirements and whole-package status

| Requirement or clause | Evidence / status |
|---|---|
| ER-01 | Proven analytical bounds in D-04 Section 11 and D-03: local/query/remote work, target-size costs, tree/context overhead. No measured latency claim. |
| ER-02 | Analytical work complete in D-03/D-04: new usability, updates, recovery and pages; full metadata scans disclosed; payload/metadata/protocol and unbounded retries/service queries distinguished. Workload timings at tens/hundreds of thousands of messages remain Unverified pending Stage 4. |
| ER-03 | Proven P7 and analytical accounting: origin pins versus cache versus owned results versus metadata, no custody handoff, deleted-payload release. Boundedly Checked pin invariant/eviction fault. |
| ER-04 | Analytical growth complete in D-03/D-04: historical R versus available A, retained N headers/tombstones, counters/log-bit growth, bounded journal versus current transfer memory and old identities. Empirical long-run characterization remains Stage 4. |
| ER-05 | Proven P5/P7/P10; justified retained suppression/prefix/reminder/watermark data and CR-14 progress. More compact equivalent summaries are an optimization opportunity, not an unproved deletion rule. |
| ER-06 | D-03 compares full canonical exchange baseline with identical semantics/body policy, selected contextual deltas, and persistent exact-target DAG alternative. Symbolic cost comparison supplied; quantitative evaluation/selection refinement remains Stage 4. |
| Section 2.4 and 3.2 | Proven P2/P3/P8: business target sets and observable transitions respected; no API-granularity restriction introduced; all eventual claims conditional on stated execution conditions. |
| Section 4 normative body/cache distinction and causal auto-ack ordering | Proven P1/P3/P6/P7; model contraction explicitly explained above; downloads alone do not accept a new logical message or acknowledge it. |
| A-01–A-13 applicability | D-05 Section 1 and P1/P7/P9/P10 identify every environment premise. Stable identities, fixed participants, valid immutable records, retained state, no physical-clock reliance, sufficient finite local resources and trusted service are preserved; eventual status is not a receipt. Assumptions are premises, not independently proven services. |
| Sections 9.1/9.2 local versus lifecycle waiting | D-04 and P2/P9/P10: lifecycle/content may wait; initialized local management/query and supplied full-message acceptance do not. |
| Section 10 optimization objectives/workloads | Candidate costs/priorities and feasible reductions documented in D-03; no optimization threshold fabricated. Full quantitative evaluation is Unverified until Stage 4. |
| Sections 12/13 | D-01/D-02 material-issue review, boundaries, property derivation and interaction histories; Stage 3 finds no pending business decision. Technical verification repairs retained in D-06. |
| Section 14.1 | D-03 compares materially different state/transport approaches, equivalent baseline, costs and circumstances favoring alternatives. Correctness/efficiency, rather than proof difficulty alone, justify selection. |
| Section 14.2 | D-04 defines state/meaning, every operation, joins/deltas, IDs/dependencies, fixed transport/discovery, lifecycle, queries, cleanup and precise primitive semantics. P1–P10 establish those rules. |
| Section 15.1 | D-05 and this full matrix establish abstract/implementation invariants and mandatory compliance under stated assumptions; optimization evidence separated. |
| Section 15.2 | TLA+/TLC executed; correspondence, bounds, fairness, three-way concurrency, interactions, nonvacuity, negative controls, raw outputs and repairs supplied. Bounded/unbounded and exhaustive/simulation distinctions explicit. |
| Sections 17/19/20 | Required Stage 3 work submitted; valid verification defects repaired; no requirements relaxed without approval; continued earlier design preserved. Stage 4 and independent audit/human acceptance remain the prescribed later workflow. |
| Section 18.1 | Saved models/configurations, a single TLC runner, suite/validator, raw logs/traces/manifests and relative artifact links permit reproduction without this conversation. Superseded evidence marked; no temporary generator is required. |
| Section 18.2 | Per-requirement categories and responsible evidence provided here; expected faulty-variant violations are separate from the selected design. |
| D-01–D-04 | Available and used as the semantic/design basis; no business-semantic repair required in this stage. |
| D-05–D-07 | Current proof, counterexample analysis and executed verification package supplied. |
| D-08–D-10 / Sections 15.3, 18.3 | Unverified / not yet assigned by an available input pack. Stage 4 performance experiments, optimization and final evaluation remain substantive whole-package obligations. |
| Explicit out-of-scope components | Not Applicable to this algorithm: external inter-account transmission/initial admission guarantee, device-registration implementation, malicious/security handling, lost-storage crash recovery, permanent sole-copy inaccessibility, physical erasure and UI. Responsible environment is identified by Sections 1/2.3 and A-04/A-09/A-13; no in-scope mandatory behavior is waived. |

The limitations of finite TLC bounds are not converted into additional system assumptions. The required arbitrary-history argument is D-05; the component checks search for counterexamples to its mechanisms. No production performance benefit, full-history-free metadata initialization, constant metadata bound, bounded retry traffic or globally fresh recovery certificate is claimed.
