# Independent audit evidence

The review used all four input packs, D-01 through D-10, the saved models and supporting experiments, and the current Stage 4 completion report. Candidate artifacts were read only. Copies, additional models, scripts and results reside under this audit directory. No restricted Stage 1–3 completion report was read.

The semantic review found no valid counterexample in the examined construction. Original message targets, acknowledgement provenance, incoming/outgoing distinctions, causal reminder cancellation, atomic active closure, retained offline effects and absorbing tombstones match the required observable semantics. Causal closure is a design invariant rather than an additional business requirement. Recovery completion explicitly means retained-state recovery, while CR-02 separately requires eventual incorporation; it does not assert remote freshness. The fixed-response progress argument uses the supplied packet fairness rather than one-shot reliable delivery. Origin pins preserve undeleted content, and absent-peer cleanup does not erase canonical evidence.

The verification review checked the small main-model bounds, the one-operation-per-origin restriction in the three-replica configuration, simulation versus exhaustive results, component abstractions, conditional fairness, negative controls and scenario reachability. The separate patch, transport, initialization and reminder arguments support the mechanisms omitted from the main model. These are bounded checks plus mathematical composition arguments, not a mechanically verified production implementation. `audit_probe_results.json` validates the source/configuration hashes, completion results and raw logs/traces for all 52 submitted final TLC runs by invoking the inspected, read-only `validate_run` helper. It does not rerun all 52.

Independent reproduction results are retained under `models/results/`:

| Label | Result | Distinct states | Scope |
|---|---|---:|---|
| audit_core | Pass | 164,692 | Two replicas, two messages/conversations, delivery versus incorporation, StateOK |
| audit_sessions | Pass | 27,280 | Two request identities, stale packets/controls, immutable response and single application |
| audit_initialization | Pass | 157,322 | Bounded selection and pages during updates, bootstrap, deletion/body races, temporal completion |
| audit_patches | Pass | 205,658 | Guarded fields, causal prefixes, frozen planning, journal loss and fallback; temporal termination |
| audit_transfer | Pass | 2,142 | Four fixed chunks, arbitrary unstable prefix, source changes and fair completion |
| audit_lifecycle | Pass | 24 | Additional scripted three-replica lifecycle described below |
| audit_lifecycle_fault | Expected invariant failure, exit 12 | 22 | Removing final body deletion filtering is detected |
| audit_coalesce | Pass | 229,954 | Audit-only empty-certificate coalescing, two origins/facts and two effects |
| audit_coalesce_seeded | Pass | 302,842 | One shared nonempty original effect followed by two arbitrary effects, including redundant targets |
| audit_coalesce_fault | Expected invariant failure, exit 12 | 1,386 | Dropping nonempty fields during coalescing is detected |
| audit_coalesce_witness | Expected witness, exit 12 | 151 | A coalesced certificate is reachable after a nonempty shared baseline |

The additional lifecycle fixes a two-ID fetch whose first body arrives from one holder before disconnection. The receiver opens and clears the undownloaded history offline, keeps a reminder, and returns after another device has cleaned up and accepted a new message. Switching and synchronization produce the required automatic acknowledgement in the other conversation. The old partial body result cannot reappear, the deleted second slot resolves without downloading it, and surviving pins remain. `AuditFinished` checks the full path is executable. This scripted regression supplements the nondeterministic models; it is not exhaustive lifecycle exploration. The faulty version fails at final fetch publication.

The copied Python checks in `prototype/results/audit_checks.json` pass all 2,000 core and 2,000 patch round trips, 4,000 content round trips, 6,000 tree equivalences, 2,001 continuation checks, five malformed-input checks and 729 tombstone algebra cases. `prototype/results/audit_fields.json` independently reproduces the submitted final field byte counts, including the adaptive generic choice for random-ID clears. The main cost formulas, body/metadata separation, full-metadata initialization disclosure, retained N/R growth and limitations of measured timings are supported. No runtime timing claim was newly measured by this audit.

## AUD-001: avoidable checkpoint fallback after empty-field effects

The unresolved issue concerns Sections 10.2, 14.1 and 15.3's required workload evaluation and optimization, not a violated safety rule or an invented performance threshold.

`stage_2/pseudocode.md:180` charges and stores both full vectors for each journal entry. `OPEN` and `CLOSE` at lines 225 and 241 generate new effects even when all incoming messages are already acknowledged. `BUILD_SYNC_REPLY` at line 296 requires a retained applicable chain and otherwise sends a complete checkpoint. Its send-time aggregation cannot recover an evicted prerequisite. The Stage 4 42-byte no-field comparison at `complexity_analysis.md:119` assumes a patch is available; the missed-journal estimate at line 154 does not examine how routine empty-field effects themselves cause misses. Section 7's generic fallback alternatives do not evaluate the narrow coalescing rule below.

The probe builds a reachable shared cut: each historical origin admits its assigned immutable IDs; all cuts are joined; one origin opens and closes both conversations to acknowledge every incoming ID; the requester incorporates this cut. The requester then misses 256 valid OPEN/CLOSE cycles on that already-read conversation. These 512 distinct accepted effects retain their original counters and cause no new replicated field. Both compared designs use the same histories, causal prefixes, body placement, request, byte budget and final wire codec.

| History IDs | Historical origins | Journal budget | Candidate maximum retained entries | Candidate response bytes | Coalesced response bytes | Coalesced journal bytes before envelope |
|---:|---:|---:|---:|---:|---:|---:|
| 10,000 | 4 | 65,536 | 286 | 220,479 | 43 | 229 |
| 100,000 | 4 | 65,536 | 276 | 2,210,483 | 43 | 237 |
| 100,000 | 128 | 1,048,576 | 192 | 2,213,581 | 43 | 5,439 |

These are exact encoded response sizes and a simulation of the specified journal/planner rules. The journal charge omits the unspecified fixed envelope, favoring the candidate: retained entry counts are upper bounds. Adding ordinary fixed envelope bytes only makes its eviction earlier. The coalesced entry still requires that envelope; the proposed optimization applies when one entry fits the configured budget. Budgets are experimental choices, not proposed defaults. Request metadata remains 95, 99 and 2,700 bytes respectively. Payload is unchanged; framing, retries and service bytes are excluded from this comparison. The full response also requires history-size serialization and receiver processing, although that CPU cost was not timed here.

The feasible reduction is deliberately narrow. Replace consecutive immutable certified entries `(B,E,empty)` and `(E,F,empty)` by `(B,F,empty)`, retaining all original accepted dots in canonical coverage. Require both fields to be empty and exact end/base equality. Do not infer missing effects from an arbitrary vector gap, drop nonempty fields, merge across an unmatched base, mutate a captured transfer, or suppress the original local operations. This is a journal representation change; local active status, targets and acceptance identities remain unchanged.

Correctness follows directly from the candidate's P5 certificate contract. For any compatible receiver covering B, the first certificate allows extension to E with no field changes. The second is then applicable and allows extension to F with no field changes. Thus the composed certificate satisfies the same contract. A receiver already covering E also covers B; concurrent receiver work is preserved by componentwise maximum. The result includes all original effect prefixes, so future operations preserve causal precedence. Repeating the argument proves any finite adjacent run. An old captured plan retains its immutable old entries; only the current journal gets a replacement. The same cache budget, fallback and fair cleanup remain valid, with no new peer wait, environmental premise or distributed operation.

`AuditCoalesce.tla` changes the copied patch model's journal from original-event indices to immutable certificate records, preserving its independent original-event oracle. It adds the rule above while retaining direct applications, arbitrary journal discard, checkpoint repair, frozen planning, concurrent effects and the unchanged Safety/Terminates assertions. The positive exhaustive run passes. Its negative control coalesces nonempty entries into an empty one and is rejected. `AuditCoalesceSeeded.tla` additionally starts from a reachable shared nonempty baseline so redundant semantic targets can produce empty fields; its exhaustive check passes with 302,842 distinct states, and its witness reaches an actual coalesced entry. The Python probe checks 2,240 receiver-prefix/concurrent-vector continuations in addition to the cost cases. These checks support the restricted transformation; they do not support discarding arbitrary missing fields.

Adoption of this restricted coalescing rule is recommended by the certificate argument and cost evidence. Implementation should retain immutable captures and exact budget accounting. Add mixed empty/nonempty and remote-interleaving regressions, and evaluate actual journal selection over routine/return histories rather than only hand-constructed successful patch replies. An alternative reduction or evidence-backed retention decision can also close AUD-001 under Sections 14.1/15.3. Raising the budget alone moves the same avoidable eviction boundary. The candidate files have not been changed; follow-up must inspect the designer's response and affected regressions.

## Reproduction

From this audit directory, the byte/journal and saved-evidence probe is:

```powershell
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' -B audit_probes.py
```

From its `models` subdirectory, the focused optimization/lifecycle commands are:

```powershell
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' -B run_verification.py AuditCoalesce.tla AuditCoalesce.cfg reproduce_coalesce
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' -B run_verification.py AuditCoalesceSeeded.tla AuditCoalesceSeeded.cfg reproduce_coalesce_seeded
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' -B run_verification.py AuditCoalesce.tla AuditCoalesceFault.cfg reproduce_coalesce_fault
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' -B run_verification.py AuditCoalesceSeeded.tla AuditCoalesceWitness.cfg reproduce_coalesce_witness
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' -B run_verification.py AuditLifecycle.tla AuditLifecycle.cfg reproduce_lifecycle
& 'C:\Users\23359\AppData\Local\Programs\Python\Python313\python.exe' -B run_verification.py AuditLifecycle.tla AuditLifecycleFault.cfg reproduce_lifecycle_fault
```

Use fresh result labels. Each result manifest contains the full absolute Java/TLC invocation, input hashes, working directory and completion code; its adjacent log contains unedited output and coverage, and expected failures retain JSON traces. Positive runs require exit 0 in the manifest, negative controls/witnesses exit 12. The wrapper itself does not propagate TLC's exit code. The supplied Java executable and JAR are used with the candidate's 1536 MiB heap, one worker and no arbitrary run deadline. All audit runs were allowed to complete.
