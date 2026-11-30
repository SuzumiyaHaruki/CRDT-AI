# Stage 2 — Algorithm Construction

Use the English requirements, state/notes.md and approved Stage 1 artifacts.
Business semantics must be confirmed. Follow Section 15. Write in English.

Produce under workspace/stage_2/:
- candidate_designs.md (D-03): feasible alternatives, trade-offs and selection rationale.
- algorithm_specification.md (D-04): state and initial state, abstraction, queries,
  local operations, update identity, remote incorporation, synchronization/progress,
  dependency handling, and safe cleanup.
- pseudocode.md (part of D-04): precise rules for all critical transitions.

Explain the defining mathematical CRDT conditions. Preserve original target sets and
atomic bulk effects, distinguish message and event identities, and account for duplicate
and reordered delivery. Do not assume stronger networks, synchronized clocks, or continued
availability of payloads from the external messaging system.
Label the chosen algorithm revision in the artifacts. No unexplained library calls.

Report new business issues as blockers. Return the standard JSON report and stop before
the verification stage.
