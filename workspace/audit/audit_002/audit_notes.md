# Follow-up audit disposition

AUD-001 is closed. The candidate adopted the restricted adjacent-empty certificate composition proposed in the first audit, specified exact budget accounting, supplied the additional correctness argument and checks, and evaluated actual journal/planner behavior over mixed workloads. The evidence satisfies Sections 14.1, 15.3 and 19. No material open finding or unfinished examination remains. The ready decision submits the candidate for Section 17 human acceptance; it does not grant that acceptance.

This review used all four input packs and the previous audit's completed review, the latest Stage 4 report, the supplied audit_001 report, current artifacts and supporting evidence. The previously unfinished work concerned journal semantics, immutable captures, budget accounting, affected regressions, and mixed routine/recovery costs. All candidate and earlier audit files remained read-only. All new files and execution output are under audit_002.

`revision_integrity.json` independently validates all 64 current TLC manifests, their transitive local model imports and configurations, expected results and traces, plus six experiment manifests and current design hashes. All 52 previously reviewed model/configuration families remain unchanged. The Stage 1 requirements analysis/formal properties and executable codec/tree kernels match the previously reviewed versions. `reviewed_changes.diff` records the specification, pseudocode and efficiency changes against the saved pre-AUD-001 baseline. The only changed normative transition is journal caching; business operations, state projection, transport, retrieval and lifecycle rules are unchanged.

## Semantics and verification

In `stage_2/pseudocode.md:180` and Section 11.5, a current tail q and incoming p combine only when all six field collections are empty and q.end equals p.base componentwise. The resulting fresh immutable certificate preserves q.base and p.end. This is a representation step after canonical publication, so original identities, targets, causal prefixes, active status and content remain unchanged. P13 at `stage_3/correctness_proof.md:139` correctly derives the replacement from the existing universal P5 certificate contract. A receiver covering the earlier base can apply the first certificate, then the second; vector maximum preserves concurrent work. Iteration gives the finite-run argument.

The fit rule is also explicit and sound. The exact typed encoding `["J1",B,E,Fields]` contributes six framing bytes plus exact component sizes. Combination is attempted before rejecting an oversized incoming patch; an earlier base may make the replacement smaller. A failed combination leaves the old tail intact. Successful replacement subtracts the old charge once, evicts FIFO entries only as necessary, and charges the new entry once. The candidate's immutable certificate objects, captured tuples and specified independent root ownership prevent later journal replacement from mutating a captured planner or encoded response. No new remote wait, fairness premise or authority is introduced. Fixed-plan termination and absent-peer reclamation retain their previous arguments.

The model abstractions remain appropriately separated. The imported coalescing model checks generic monotone facts against original effects, allowing more matching-pair compositions than the implementation's tail-only rule. JournalCache checks actual tail order, fit/eviction, budget and capture invariants with abstract size units. Exact byte sizes and counter-encoding boundaries are exercised by the executable reference. The existing chat model and lifecycle regression carry the operation/acknowledgement/content semantics. The unchanged original proof/model correspondence and the new P13 argument support composition; no single bounded model is presented as a production implementation.

Eight TLC runs were independently reproduced from copies, with the following outcomes. All completed; no timeout or resource interruption was imposed.

| Result label | Outcome | Distinct states |
|---|---|---:|
| audit002_cache | Safety passes | 1,062 |
| audit002_coalesce_seeded | Safety and Terminates pass | 302,842 |
| audit002_lifecycle | Safety and Finished pass | 24 |
| audit002_capture_fault | Expected invariant failure | 117 |
| audit002_budget_fault | Expected invariant failure | 5 |
| audit002_adjacency_fault | Expected invariant failure | 31 |
| audit002_cache_witness | Expected witness of fitting composition when standalone p is oversized | 44 |
| audit002_lifecycle_fault | Expected rejection of a late deleted body | 22 |

Each `models/results/<label>.json` records exact absolute Java/TLC commands, hashes, working directory and exit code. Adjacent logs are unedited; expected failures retain JSON traces. Positive checks require TLC exit 0; faults and witnesses require 12. The copied wrapper itself returns zero even for expected TLC failures, so the manifests and logs were checked directly.

## Efficiency and AUD-001 closure

The copied `verify_journal.py` passed the same 2,000 generated cases / 120,000 actions and all fourteen boundary checks. It exercised 18,424 combinations, 12,922 evictions, 9,576 oversize rejections, mixed fields, remote incorporation, checkpoint repair and delayed frozen-plan completion. The eight workload results match the submitted measurements exactly. They use reachable shared chat cuts, valid OPEN/CLOSE and reminder operations, duplicate admissions, and concurrent remote operations, followed by actual journal selection rather than manually supplied successful replies.

For 100,000 messages, four historical origins, a 64 KiB journal and 512 empty-field effects, the baseline sends a 2,210,483-byte checkpoint. The final policy sends a 43-byte patch, retains one 243-byte journal certificate including its envelope, and leaves the 99-byte request unchanged. With 16 intervening nonempty reminder effects, the final selected reply is 129 bytes. Mixed remote/reminder updates produce 147 bytes in the 10,000-message workload. The nonempty-only control still falls back to a checkpoint under both policies; this limit is disclosed rather than hidden.

The broader nonempty-composition comparison also reproduced: after 100 new messages with a requester already covering 99, the selected narrow policy sends 133 bytes after 200 guard comparisons; broad composition sends 7,765 bytes after two comparisons. Both reconstruct the same final canonical state. This supports the documented traffic-versus-planner-work trade-off and retention of the restricted rule. Selective hierarchical alternatives may help other workloads, but the remaining choice is justified under Section 14.1 rather than rejected only for proof effort.

The revised complexity analysis discloses O(R) exact vector equality when roots differ and the O(1) shared-root fast path for consecutive local effects. Journal/capture memory ownership and remaining full-metadata fallback costs are retained. The measurements are exact byte counts and planner work, not production timing, network latency or universal savings. Prior accepted trade-offs concerning full metadata initialization, retained IDs/origins, pin placement and topology remain supported by the unchanged design and prior audit. No further optimization obligation was identified.

## Reproduction and limits

From `workspace/audit/audit_002`:

```powershell
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' -B inspect_revision.py
```

From its `prototype` directory, with fresh labels:

```powershell
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' -B verify_journal.py --label reproduce_journal --cases 2000 --seed 20261205
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' -B journal_tradeoffs.py --label reproduce_tradeoffs
```

From its `models` directory:

```powershell
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' -B run_verification.py JournalCache.tla JournalCache.cfg reproduce_cache
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' -B run_verification.py AuditCoalesceSeeded.tla AuditCoalesceSeeded.cfg reproduce_coalesce_seeded
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' -B run_verification.py AuditLifecycle.tla AuditLifecycle.cfg reproduce_lifecycle
```

Other configurations and exact executed commands are in the saved manifests. TLC checks are finite and fingerprint-based; P13 and the earlier general arguments were reviewed rather than mechanically proved. Generated tests use a monotone-fact abstraction, while byte workloads use valid chat histories. The lifecycle regression is scripted. All 64 submitted runs were validated for evidence integrity; eight relevant configurations were rerun in this follow-up. Production storage, service/network integration and end-to-end timing remain outside the supplied executable package. These are disclosed limits of completed checks, not unfinished required work.
