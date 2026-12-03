# Stage 3 — Requirements Compliance, Verification and Repair

## 15.1 Correctness Argument

Establish all mandatory properties in Part I under the stated assumptions. Explain preservation by local operations, remote incorporation, initialization, recovery, content retrieval and cleanup. Distinguish abstract properties from implementation invariants.

Check compliance with design constraints and required analysis, verification and deliverables, and report evidence under Section 18.2. Cover all mandatory requirements, including those expressed in prose; evaluate optimization objectives separately.

---

## 15.2 Verification Artifacts and Execution

Search for counterexamples using a TLA+ model and TLC configurations. A different machine-checkable formalism requires explicit approval.

- **Model correspondence:** Map algorithm transitions to model actions and observable state to checked properties. Represent delivery, incorporation, duplication, reordering and relevant disconnection/reconnection behavior.

  Explain the model's abstractions, bounds and fairness assumptions, and which properties its state representation or transition rules guarantee directly. For omitted mechanisms essential to safety or liveness, add focused model or refinement checks and explain how their results support the main abstraction; identify remaining gaps.

- **Exploration:** Nondeterministically explore enabled operations and communication interleavings, including concurrent updates with at least three replicas and multiple messages. Check applicable safety and liveness properties under explicit progress assumptions; use scenario regressions as a supplement.

  Cover both message directions, at least two conversations, opening/closing/switching, automatic acknowledgement through external delivery and synchronization, and conversation isolation. Include initialization and history retrieval concurrent with updates, stale online-status reports, recovery after cleanup with offline operations, and different download ranges. Cover opening and clearing with undownloaded content, single-message deletion under FR-04's preconditions, and deletion racing with retrieval. Model the service through A-13's contract. Use multiple configurations or component models as needed and identify their coverage.

- **Coverage and results:** Start with small exhaustive checks, then expand bounds to cover these interactions under Section 19. Record bounds, completed and incomplete runs, remaining coverage gaps and stopping reasons; distinguish exhaustive checks from simulation.

- **Meaningful checks:** Demonstrate that key actions and the listed interaction scenarios can occur within the configured bounds, and that the antecedents of conditional properties can be satisfied.

  Use targeted negative controls or deliberately faulty variants to test whether assertions detect relevant faults. Formal verification SHALL preserve the required semantics; justify changes to checked properties or fairness assumptions.

- **Execution and repair:** Run TLC when available. Record its version, exact commands, configurations, properties, raw output and counterexample traces. Report unavailable tools or failed executions as blockers and leave their claims unverified.

  Classify failures as algorithm defects, model/abstraction defects, tool failures or specification issues. Retain counterexamples, repair technical defects within scope, and rerun affected checks and regressions.

An executable Python reference model and property-based tests (e.g., Hypothesis) MAY supplement the formal model. Record commands, seeds or other reproduction instructions, and actual results for tests executed.

---

## 18.1 Independent Verification

The final package SHALL support reproduction without the conversation history and include supporting evidence and reproduction commands for each claim. Evidence SHALL match the saved design, with superseded results marked. Retain the entry points, models, configurations, tests and results needed for reproduction; consolidate duplicate entry points and remove temporary scripts no longer needed.

---

## 18.2 Verification Evidence Report

For each mandatory requirement, report the verification method and result using one or more categories:

- **Proven:** An argument establishes the property under the stated execution model, with assumptions and proof obligations identified.
- **Boundedly Checked:** A completed formal check found no counterexample within stated finite bounds; the result applies to those bounds.
- **Experimentally Observed:** An execution or test produced the expected result under the stated conditions.
- **Unverified:** The claim remains proposed, incomplete or unchecked.
- **Violated:** A valid counterexample has been found.
- **Not Applicable:** The property is outside a particular component's responsibility. Explain why and identify the responsible component for any mandatory property.

---

## Assigned deliverables (Section 16)

| Deliverable | Required content |
|---|---|
| D-05 — Correctness Argument | Property proofs and remaining proof obligations under Section 15.1. |
| D-06 — Counterexample Analysis | Problematic execution histories, repairs and remaining risks. |
| D-07 — Verification Package | Model, configurations, commands, raw results, traces and verification report under Section 15.2; optional reference model and property tests. |
