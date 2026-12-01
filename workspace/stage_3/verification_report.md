# D-07 — Verification Evidence Report

Status: Stage 3 baseline evidence archive with final Stage 4 handoff. Sections 1–6 record **S2-r1** and its original results. The current design is **S4-r1**; Section 7 and Stage 4 D-08–D-10 identify its refinement, current-source rechecks and final status. ChatHistory.tla and Regressions.tla retain the same abstract semantics. Historical incomplete runs are not relabeled complete. No algorithm defect or material semantic question requiring approval was found.

## 1. Reproduction package and evidence identity

Read `../stage_1/input.md` for requirements; D-01/D-02 for the abstract oracle; and `../stage_2/candidate_designs.md`, `algorithm_specification.md`, `pseudocode.md` for the selected design and preliminary costs. D-05 (`correctness_proof.md`) supplies numbered general arguments L-01–L-17. D-06 (`counterexample_analysis.md`) classifies failures and gives trace explanations.

Every run is under `runs/<name>/`. `output.log` contains raw TLC output, including full counterexample states, coverage statistics, timestamps, tool version and search statistics. `run.json` contains the exact Java argument vector, working directory, configuration, budget, heap setting, elapsed time, exit code, run mode and SHA-256 source identities. From small_fixed onward, `sources/` preserves the checked model, configuration, algorithm/pseudocode snapshots and runner. The initial syntax-failing source is separately retained as `runs/small_initial/model_failed.tla`. `artifact_hashes.json` identifies the final submitted artifacts and input/design/tool dependencies; `results_summary.json` indexes runs without replacing their raw evidence.

The checked healthy ChatHistory source hash is `8ef7c17c055496f13d0debaf7155eb724185945f262324e14c94650e844dda36`. The archived S2-r1 design specification hash is `4c1864131a8295aca258fff0973b6373eea496f2259b79a90b48225125b870df`; its pseudocode hash is `e343c78c92cbfb1a8290e4f4eaf0f0fd6f080b35c1185479f5bac7fada1fc4f1`. Copies with these identities are preserved in Stage 4/baseline and the original run snapshots. Live Stage 2 files now define S4-r1 and have their own current-source run hashes. F-02's earlier model is superseded and supports no positive verification claim. Runner reporting repairs did not change checked semantics.

Tools actually used:

- Python 3.13.17 at `C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe`.
- Eclipse Adoptium Java 21.0.13.1 at `C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot\bin\java.exe`.
- `C:\Users\23359\Desktop\CRDT\.tools\tla2tools.jar`, TLC2 Version **2026.11.28.004411**, revision **40a7882**.

The PowerShell provider failed to launch native executables in this environment; execution succeeded through `C:\Windows\System32\cmd.exe`. No PATH lookup, network installation, or additional approval was used. D-06 records this repaired invocation issue.

From a Windows cmd.exe working directory of `C:\Users\23359\Desktop\CRDT\workspace\stage_3`, representative reproduction commands are:

```text
"C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe" run_tlc.py repro_small --config ChatHistory.cfg --seconds 60
"C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe" run_tlc.py repro_triple --config TripleSmall.cfg --seconds 60
"C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe" run_tlc.py repro_large --config ThreeReplica.cfg --seconds 90
"C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe" run_tlc.py repro_sim --config Simulation.cfg --simulate 40 --depth 60 --seed 1703 --seconds 60
"C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe" run_regressions.py repro_
```

Use a fresh run-name/prefix on another invocation; the runner intentionally refuses to overwrite evidence. `make_configs.py` can regenerate its supplementary configs from their saved definitions; the checked primary and TripleSmall configs are already present. The runner constructs the full command with absolute Java/JAR paths, `-Xmx1024m -XX:+UseParallelGC`, one worker, `-coverage 1`, a unique metadir, and the selected config/module. The exact command for each existing result is in its run.json. For direct TLC use, substitute that argument vector; no conversation context is needed. Exhaustive runs record their generated fingerprint/seed in the raw log. Simulation explicitly records seed 1703.

## 2. Budgets, exploration, and results

Before execution, the initial checks were limited to 60 seconds and 1 GiB Java heap per run. Expansion to three replicas/three messages/two user operations had a declared 90-second cap. Scenarios and simulations had 60-second caps. After those larger runs stopped, a smaller three-replica one-operation exhaustive check and a 40-trace simulation were each given a fresh 60-second cap. All runs used one TLC worker; no hidden state constraint stopped a search. The log-growth bound is an action-generation bound on user events, not a claim that real workloads stop at that bound.

| Run directory / config | Bounds and mode | Actual outcome |
|---|---|---|
| small_initial / ChatHistory.cfg | 2 replicas, 2 conversations, 1 incoming ID, user budget 2; exhaustive attempt | Semantic-analysis failure, exit 150, 0.495 s. No states checked. Superseded model retained. |
| small_fixed / ChatHistory.cfg | Same bounds; exhaustive safety plus temporal checks | **Completed**, exit 0, 29.880 s; 82,571 generated, **11,545 distinct**, queue 0, depth 12. Safety, EventuallyIncorporated and QuiescentConvergence passed. |
| three_exhaustive / ThreeReplica.cfg | 3 replicas, 2 conversations, 3 IDs (incoming C1, outgoing C1, incoming C2), user budget 2; exhaustive safety attempt | **Incomplete**, killed at 90.082 s. Last periodic progress: 1,617,118 generated, 323,535 distinct, 164,083 queued, depth 8. These are last printed counts, not final totals. No violation reported before termination; no complete-bound claim. |
| triple_small / TripleSmall.cfg | 3 replicas, 2 conversations, 3 IDs, user budget 1; exhaustive safety plus temporal checks | **Completed**, exit 0, 53.349 s; 23,541 generated, **3,492 distinct**, queue 0, depth 11. Both temporal properties and Safety passed. Deeper concurrency is outside this bound. |
| simulation / Simulation.cfg | 3 replicas, 2 conversations, 3 IDs, user budget 8; requested 1,000 traces, depth 100, seed 1703 | **Incomplete**, killed at 60.034 s, no final trace count emitted. No completed simulation result claimed. |
| simulation_short / Simulation.cfg | Same state bounds; requested 40 traces, depth 60, seed 1703 | **Completed simulation**, exit 0, 2.848 s; **40 traces**, length mean 60, variance 0; TLC reports 17,817 states checked/generated. No Safety violation. These are simulator evaluation counts, not 17,817 distinct exhaustive states. |
| final_auto / Auto.cfg | 3 replicas, 2 conversations, 4-ID domain, user budget 12; fixed scenario | Completed, exit 0, 0.986 s; 18 distinct states. Safety, Expected and Finished passed. |
| final_reminder / Reminder.cfg | Same domain; fixed concurrency/cancellation scenario | Completed, exit 0, 0.914 s; 11 distinct states. Safety, Expected and Finished passed. |
| final_duplicate / Duplicate.cfg | Same domain; fixed duplicate-admission/deletion scenario | Completed, exit 0, 0.899 s; 8 distinct states. Safety, Expected and Finished passed. |
| final_clear / Clear.cfg | Same domain; fixed exact-clear/direction/isolation scenario | Completed, exit 0, 0.867 s; 13 distinct states. Safety, Expected and Finished passed. |
| final_witness / Witness.cfg | Auto scenario with intentionally false NoWitness invariant | Expected exit 12, 0.982 s; violation at state 18 proves all six flags reachable. |
| final_noauto / NoAuto.cfg | 2 replicas, 1 incoming ID, budget 2; faulty auto-ack suppression | Expected exit 12, 0.960 s; 39 distinct states encountered, 35 still queued. Safety caught a missing atomic acknowledgement. |
| final_resurrect / Resurrect.cfg | Duplicate scenario, deliberately faulty ADMIT | Expected exit 12, 0.930 s; failure at state 6, 6 distinct states. Safety caught deleted-ID revival. |
| final_resetall / ResetAll.cfg | Reminder scenario, deliberately faulty RESET | Expected exit 12, 0.854 s; failure at state 10, 10 distinct states. Safety caught cancellation of a concurrent setting. |

The initial unprefixed scenario/control suite is retained but superseded for concrete scenario correspondence (D-06 F-10). It completed with the same pass/expected-failure classifications; old Auto/Witness had 14 states instead of 18, and old Reminder allowed an unrealizable same-origin receipt order. All initial run counts, durations and sources remain in their run.json/output.log and results_summary.json. The corrected `final_*` suite uses realizable per-origin stream order while still delaying cross-origin dependencies and incorporation. Both suites had unchanged 60-second per-run caps and identical healthy invariants.

Each scenario's graph exploration is complete for its prescribed plan and stuttering, not exhaustive over arbitrary user/network actions. User budget counts only locally invoked operations, including duplicate admissions and no-op management calls. Generated AUTO_ACKs are not suppressed by that budget: total event bound is `Budget + NR*NM`, justified by at most one first visibility per incoming ID per replica. The bounds include two conversations even in the smallest one-message check; its second conversation has no message but its management operations remain enabled.

The initial runner's `started_utc` field was a completion timestamp in the first three runs; use raw TLC timestamps and recorded elapsed durations for those runs. This reporting defect is documented in D-06 F-09. No numerical result was inferred from an uncompleted run or from coverage-expression evaluation counts.

## 3. Model correspondence and checked properties

| Saved algorithm component | Model representation/action | Boundary and limitation |
|---|---|---|
| Unique dots, origin log, vv/causal contexts | `log` events carry origin, local sequence, `ctx` set and `vc` prefix vector; `seen` records incorporation | The global sequence index is a ghost identifier allocator for exploration, not a runtime central order. `ctx` equals the local seen set. Original fields never change. |
| All local operations and target capture | `User`, `Local`, `Event` with origin preconditions; scenario `Invoke` | Open/clear capture exact visible sets. No target blob byte encoding or cache sharing is modeled. |
| ADMIT and durable full-record availability | `payload[r]`, local admission, separate `Fetch` | A bit denotes one complete immutable valid record. Content, byte size, validation and fragmentation are omitted. Cache arrival alone does not accept the message. |
| ApplyBase and unread indexes | `Base`, maintained `b,d,h,v,n,s,k` | The oracle independently unions original event targets and uses setting identities/causal sets for reminder cancellation; `n` and `v` are maintained, not defined as aliases of the oracle. |
| CompleteAuto and atomic transaction | `Commit`, potentially appending/applying a new auto event before the next state | Atomicity is represented by construction. There is no implementation-level transaction refinement checker. |
| Event arrival and causal incorporation | Separate `Deliver` into durable `pending`, then `Incorporate` with ctx, sequence and payload guards | Arrival can precede causal prerequisites and incorporation. Payload can precede acceptance. |
| Duplicate transport/update | Repeated `Deliver` unions the same ID; `Replay` changes only optional diagnostic flags | Prefix/set deduplication is represented directly. Repeated external delivery is a new ADMIT event and is separately explored. |
| Disconnection/reconnection | `online`, arbitrary `Toggle` before `Heal`; activity and retained state are unchanged | Buffered local incorporation is still allowed while offline. One global eventual stable phase abstracts A-07; unlimited finite pre-heal toggles represent repeated disruption. |
| Delay, loss, reordering | Nondeterministic successful Deliver/Fetch; arbitrary stuttering/delayed actions before fairness requires progress | No explicit in-flight packet bag or outgoing retry queue. Loss is an absent successful arrival; pending already denotes retained received data and is not dropped. |
| Per-origin stop-and-wait/chunk protocol | Abstracted; Deliver may select any existing event from any origin | This overapproximates arrival orders, including some disallowed by a concrete same-origin stream. Safety checking is therefore not dependent on FIFO arrival. D-05 proves the concrete stream/object progress argument separately. |
| Queries, stable sorting and K summaries | Account projection checked through state/oracle; C is fixed | Query serialization, total-order tree implementation and list enumeration are **not executed** by TLC. Their proofs are D-05 L-06/L-10. |
| Transport cleanup and target reuse | Not modeled as separate actions | Concrete preservation is argued by L-03/L-12; no historical data cleanup is implemented. |

`Safety` conjoins Typing, Oracle, ActiveZero, Complete, CausalClosed and Convergence. Oracle checks the admitted/deleted/acknowledged sets against original effects, visibility against acceptance minus deletion, exact maintained unread counts, and compact reminder vectors against independently evaluated setting cancellation. Convergence compares states for replicas with equal incorporated event sets. Complete checks every accepted ID has a record bit; ActiveZero checks the activity antecedent. Type/domain and conversation mapping are partly true by construction.

`EventuallyIncorporated` checks every existing event eventually enters every replica's seen set, including generated auto events. `QuiescentConvergence` checks eventual permanent equality in the finite event-budget model. `Spec` adds weak fairness for Heal and each fixed Deliver, Fetch and Incorporate action. Heal is irreversible and reconnects all replicas. Once healed, readiness/data availability is monotone; weak fairness suffices at this abstract level. There is no fairness obligation to generate user operations.

CHECK_DEADLOCK is false because quiescence after exhausting the user-event budget is a permitted terminal behavior. Progress is checked by the explicit temporal properties instead. In regressions, Finished detects a stuck planned step even if its guard disables Step and therefore disables its weak-fairness obligation.

The abstract delivery/fetch fairness is **not identical to A-07's raw network-send assumption**. D-05 L-14–L-16 derives the corresponding eventual arrival/incorporation behavior from fixed packets, retries, fair task service and retained sources. The TLC temporal result checks the event layer under that derived fairness, not the derivation itself. No simulation result is used as a liveness proof. Unbounded progress with continued operations rests on the induction in D-05, since every finite model bounds user-event creation.

## 4. Reachability and assertion sensitivity

Generic exploration chooses enabled local operations and communication interleavings nondeterministically. Auto.cfg additionally checks concrete success conditions for external/synchronization auto-acks, switch, duplicate, out-of-order receipt and reconnection. Witness.cfg intentionally asserts these flags can never all be reached; its saved counterexample disproves that assertion. Reminder, Duplicate and Clear plans exercise preconditions requiring existing live state, concurrent settings, independent same-ID admissions, outgoing history, a nonempty bulk clear, and conversation isolation. Their Finished property prevents a disabled plan from silently passing through stuttering.

Three independent mutants are detected without weakening the healthy invariants: missing auto-ack, resurrection after an independent admission, and receiver-state reminder cancellation. D-06 explains the concrete counterexamples. These controls establish sensitivity to important faults; they do not demonstrate that every possible implementation defect is detectable by this abstraction.

## 5. Mandatory requirement evidence ledger

Categories have the Section 19.2 meanings. **Proven** below refers to the stated mathematical/inspection argument for the specified design under A-01–A-12, not a mechanized unbounded proof or deployed-code certification. **Boundedly Checked** applies only to the completed configs listed above. **Experimentally Observed** includes the completed simulation. Unmodeled implementation behavior is identified explicitly rather than assigned a blanket pass.

| Requirement | Method, result and evidence |
|---|---|
| FR-01 | Proven L-01/L-06/L-07/L-11; Boundedly Checked Local ADMIT/Commit, including active incoming delivery. |
| FR-02 | Proven same admission path with outgoing direction; Boundedly Checked triple_small and Auto/Clear domains/scenarios; simulation also includes outgoing ID 2. External send success itself is Not Applicable to the CRDT; supplied by A-04. |
| FR-03 | Proven L-07/L-10; Boundedly Checked open/close/switch, both auto paths, retained active status on reconnect; NoAuto control detects a violation. |
| FR-04 | Proven L-03/L-08/L-10; Boundedly Checked delete preconditions, exact target and persistent deletion in Duplicate. |
| FR-05 | Proven L-03/L-08/L-10; Boundedly Checked nonempty mixed-direction clear and unseen-message survival in Clear. Atomic whole-effect application is by construction in the model. |
| FR-06 | Proven L-05; Boundedly Checked valid inactive-to-active setting and concurrent settings. |
| FR-07 | Proven L-02/L-05; Boundedly Checked local active-to-inactive and concurrent-setting preservation; ResetAll control detects wrong cancellation. |
| FR-08 | Proven L-06/L-10 by index and query pseudocode; record availability Boundedly Checked. Executable history sorting, list enumeration and read-only query implementation are Unverified (not modeled or implemented). |
| FR-09 | Proven L-03/L-10/L-13: origin pre-state targets, local finite completion, no remote wait, atomic local/remote effects. Atomic boundaries and origin guards Boundedly Checked/by construction. Real transaction machinery is Unverified. |
| SR-01 | Proven L-16/L-17 for every account replica, preserving isolation; abstract eventual incorporation Boundedly Checked. |
| SR-02 | Proven L-03; Boundedly Checked exact frozen targets and new auto-event identities. Receiver never recomputes user targets. |
| SR-03 | Proven L-08 by set-union identity; clear effect Boundedly Checked. No equivalence of intermediate traces or costs is claimed. |
| SR-04 | Proven L-05/L-10; Boundedly Checked independent message and reminder state, including active reminder with cleared history. |
| SR-05 | Proven L-02/L-05; Boundedly Checked independent setting/cancellation oracle and three-replica regression. |
| SR-06 | Proven L-01/L-08/L-11/L-16; Boundedly Checked duplicate admission and payload prerequisites. All full records are retained; payloadless acceptance is permitted by the requirements but unused. |
| CR-01 | Proven L-04–L-09; Boundedly Checked Convergence and Oracle for equal seen sets, including auto events. |
| CR-02 | Proven L-14–L-17 under A-07; Boundedly Checked abstract EventuallyIncorporated/QuiescentConvergence in small_fixed/triple_small. Concrete frame/queue protocol is not mechanically checked. |
| CR-03 | Proven L-01/L-06; Boundedly Checked identity sets and immutable conversation mapping, including independent admissions. |
| CR-04 | Proven L-06/L-11/L-17; Boundedly Checked visible/accepted/deleted equivalence and Complete. Full byte contents are abstracted. |
| CR-05 | Proven L-04/L-08/L-12; Boundedly Checked Duplicate and deletion projection; Resurrect control detected. |
| CR-06 | Proven L-04/L-07; Boundedly Checked exact acknowledgement-effect oracle and maintained unread interactions. |
| CR-07 | Proven L-06/L-07; Boundedly Checked maintained count vs independent cardinality oracle and ActiveZero. |
| CR-08 | Proven L-01/L-04/L-09/L-12; Boundedly Checked replay, repeated arrival, and duplicate external admission continuations. |
| CR-09 | Proven L-02/L-09/L-16; Boundedly Checked nondeterministic delivery, payload arrival and causal incorporation with fixed original contexts. |
| CR-10 | Proven L-10 from each operation branch; Boundedly Checked reachable sequential prefixes and scenario assertions. |
| CR-11 | Proven L-06 using the supplied total comparator and exact visible index. Executable sorted-index verification is Unverified; TLC does not encode ordering keys. |
| CR-12 | Proven L-04/L-08/L-12/L-16; Boundedly Checked monotone original-effect projections and abstract eventual incorporation. |
| CR-13 | Proven L-03/L-05/L-10 frame conditions; Boundedly Checked two-conversation effects and Clear/Auto regression observations. |
| DC-01 | Proven by explicit product join and fixed deltas, D-04 Section 9 and L-04/L-05. No external CRDT library premise. |
| DC-02 | Proven L-13: local serialized transactions only; no global lock/barrier/consensus. |
| DC-03 | Proven L-01/L-02/L-13: independent origin counters and contexts; no centralized approval or definitive management order. Model global IDs are ghost labels only. |
| DC-04 | Proven by inspection of all saved algorithm transitions and L-02/L-14–L-16: no physical clock or maximum-delay premise. |
| DC-05 | Proven by artifact inspection: D-04 defines critical state, operations, collection semantics and protocol; D-05 provides explicit arguments. |
| ER-01 | Proven analytical cost accounting in D-03 Section 4, including output sizes, target loops, causal readiness and auto-ack; implementation measurements remain Unverified for Stage 4. |
| ER-02 | Proven parameterized useful-transfer/retry accounting in D-03 Sections 2/5; initial dissemination, increments and retained-state reconnect distinguished. No finite retry/latency bound is claimed under A-06/A-07. Empirical traffic evaluation pending. |
| ER-03 | Proven retention/custody L-11 and D-03 categories: visible payloads, other full records, metadata and transport buffers. No deleted-payload removal is enabled. |
| ER-04 | Proven analytical growth cases in D-03: repeated opens/empty operations, independent admission events, changing targets, idle cycles and prolonged disconnection. Transient queue growth depends on offered load/loss; no universal constant buffer bound. |
| ER-05 | Proven L-12 for the only enabled cleanup; records/logs/tombstones never reclaimed. Future historical/payload reclamation needs a new protocol/proof and is Unverified. |
| ER-06 | Proven symbolic comparison and equivalent-semantics baseline definition in D-03, with batching differences disclosed. Quantitative measured comparison/optimization evaluation remains Unverified pending Stage 4. |

The following tracks mandatory prose/artifact obligations separately from optimization objectives:

| Source obligation | Status/evidence |
|---|---|
| Section 2 scope and 2.4 every valid history/operation abstraction | Proven design arguments are for arbitrary finite prefixes and fixed finite N/K; finite model restrictions are disclosed, not applied to the system requirements. Out-of-scope features remain outside the design. |
| Section 3.2 pre-state targets, original remote effect, intermediate-state safety, eventual guarantees without deadline | Proven L-03/L-07/L-10/L-16; observation boundaries and delay abstraction documented; corresponding predicates Boundedly Checked. |
| Section 4 triggered acknowledgement causality | Proven L-02; Boundedly Checked Commit's new auto context includes its causing admission. |
| A-01–A-12 and Section 5 additional-assumption declaration | Environmental assumptions, not algorithm outputs to prove. All are explicitly used/stated in D-01/D-05. No extra restrictive premise is introduced. Model bounds/fairness abstraction are disclosed. |
| Section 10 mandatory parameters, worst-case vs amortized/workload behavior, priorities and fair quantitative baseline | D-03 gives explicit parameters, analytical bounds and trade-offs; no unmeasured speedup claimed. Stage 4 quantitative evaluation remains Unverified. Optimization gains themselves are objectives without a threshold. |
| Sections 12–14 material-issue discovery and independent interactions | D-01/D-02, D-06: no unresolved semantic issue; technical hazards and counterexamples identified. Bounded exploration supplements, rather than replaces, the manual histories. |
| Section 13 established techniques vs problem-specific design | D-01 Section 5, D-03, D-04 and L-04–L-07 explain established CRDT/causal techniques and the message/acknowledgement composition. |
| Section 15.1 candidate evaluation and choice | D-03 compares four feasible approaches with states, incorporation, arguments, costs, bottlenecks and preferred workloads; chosen B is explicit. |
| Section 15.2 full definition | D-04 Sections 2–10 plus pseudocode supply initial/state/queries/local preconditions/effects/update identity/remote processing/progress/duplicates/dependencies/join/cleanup/library semantics. No new construction item is left undefined for S2-r1. |
| Section 16.1 correctness, constraints and mandatory-work tracking | D-05 and this ledger completed at design-proof level; implementation-level omissions explicitly Unverified. |
| Section 16.2 TLA+, actual execution, nondeterminism, budgets, coverage, witnesses, negative controls and repair | Completed as documented. Two exhaustive safety/liveness checks and four scenario checks completed; larger runs incomplete and preserved. Three mutants detected; witness proves nonvacuity; model authoring defects repaired and rerun. No replacement formalism used. |
| Section 17 D-01–D-07 | All currently assigned artifacts exist, with supplementary configs, runner, sources and raw output. D-08–D-10 are not yet assigned by an available pack. |
| Section 18 acceptance/current evidence | Evidence identified against the saved design; final independent human acceptance and later required evaluation remain pending. No self-awarded final acceptance. |
| Section 19.1 reproduction and evidence freshness | Commands, tool versions, model/config/source snapshots, hashes, raw results and classification supplied. Initial broken model explicitly superseded. |
| Section 19.2 per-requirement categories | This ledger distinguishes Proven, Boundedly Checked, Experimentally Observed, Unverified and Not Applicable responsibilities. Violated appears only for deliberate mutants/witness, not a known S2-r1 defect. |
| Sections 20–21 execution/revision/staging | One agent/session used; no restrictive assumption or business-rule change; technical model/runner fixes preserved; assigned Stage 3 work submitted before Stage 4. No pending human decisions introduced. |

## 6. Remaining work and review decision

No currently known algorithm violation or unavailable-tool blocker remains. The package is ready for Stage 3 review with explicit limits: the larger three-replica state space is not exhausted; no machine-checked concrete chunk/queue/index/encoding refinement or production implementation is supplied; empirical cost/optimization evaluation and final independent acceptance remain pending. The general correctness/progress arguments cover the saved pseudocode under its stated primitives, and the bounded evidence supports only the listed model configurations. Further expansion should be chosen for a specific uncovered property with a new finite budget, rather than treating more simulation as a proof of the unbounded system.

## 7. Final S4-r1 evidence handoff

The pending optimization/cost deliverables in the historical sections above are now supplied by Stage 4 D-08–D-10. S4-r1 adds only local membership-generation and acknowledgement-coverage caches. D-05 L-18–L-20 proves exact refinement to the same event targets/effects; the original ChatHistory and Regressions models therefore remain applicable without semantic edits. `runs/s4_core/` reruns the 11,545-state exhaustive safety/liveness check with current specification/pseudocode hashes, and `runs/s4_auto/`, `s4_reminder/`, `s4_duplicate/`, `s4_clear/` rerun all four established scenarios successfully. The s4_ witness and three faulty controls retain expected violations. Stage 4/runs/cache_checked checks 409 states of the cache refinement; its stale-generation and uncovered-ack controls detect the intended faults.

Current-source hashes, exact commands, the component experiment and final matrix are indexed by `../stage_4/final_manifest.json` and `final_evidence.json`. Historical Stage 3 run files and artifact_hashes.json remain baseline evidence rather than being overwritten to impersonate current bytes. The modified audit helper distinguishes archived baseline designs from current s4_ runs. The larger incomplete state space and unmechanized concrete transport/index/encoding/transaction implementation remain evidence limits. Independent final acceptance is still pending, but no Stage 4 artifact is outstanding.
