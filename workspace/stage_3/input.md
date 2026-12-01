# Stage 3 — Requirements Compliance, Verification and Repair

## 16.1 Correctness Argument

Provide a correctness argument for the mandatory properties in Part I: strong convergence, eventual incorporation and convergence under the stated progress assumptions, local completion, sequential correctness, and application-specific invariants. Explain preservation by local operations, remote incorporation and cleanup. Distinguish abstract properties from implementation invariants.

Also check design constraints and required analysis, verification and deliverables using appropriate evidence. Track all mandatory requirements, including those expressed in prose, separately from optimization objectives.

---

## 16.2 Verification Artifacts and Execution

Search for counterexamples using a syntactically valid TLA+ model and TLC configurations. A different machine-checkable formalism requires explicit approval.

- **Model correspondence:** Map algorithm transitions to model actions and observable state to checked properties. Represent delivery, incorporation, duplication, reordering and relevant disconnection/reconnection behavior.

  Explain abstractions, bounds, fairness assumptions and properties true by construction. For omitted mechanisms essential to safety or liveness, add focused model or refinement checks and explain how their results support the main abstraction; identify remaining gaps.

- **Exploration:** Nondeterministically explore enabled operations and communication interleavings, including concurrent updates with at least three replicas and multiple messages. Check applicable safety and liveness properties under explicit progress assumptions; use scenario regressions as a supplement.

  Cover both message directions, at least two conversations, opening/closing/switching, automatic acknowledgement through external delivery and synchronization, and conversation isolation. Use multiple configurations or component models as needed; show which of these interactions each covers.

- **Coverage and results:** Start with small exhaustive checks, then expand bounds to cover these interactions under Section 20. Record bounds, completed and incomplete runs, remaining coverage gaps and stopping reasons; distinguish exhaustive checks from simulation.

- **Meaningful checks:** Demonstrate that important actions, property antecedents and claimed interaction histories are reachable within the configured bounds.

  Use justified negative controls or deliberately faulty variants to test whether assertions detect relevant faults. Preserve the required semantics and explain any changes to properties or fairness assumptions.

- **Execution and repair:** Run TLC when available. Record its version, exact commands, configurations, properties, raw output and counterexample traces. Report unavailable tools or failed executions as blockers and leave their claims unverified.

  Classify failures as algorithm defects, model/abstraction defects, tool failures or specification issues. Retain counterexamples, repair technical defects within scope, and rerun affected checks and regressions.

An executable Python reference model and property-based tests (e.g., Hypothesis) MAY supplement the formal model. Record commands, seeds or other reproduction instructions, and actual results for tests executed.

---

## 19.1 Independent Verification

The final package SHALL support reproduction without the conversation history. Identify the algorithm components, models, configurations and commands supporting each claim. Keep evidence consistent with the saved design and mark superseded results.

---

## 19.2 Verification Evidence Report

For each mandatory requirement, report the verification method and result using one or more categories:

- **Proven:** An argument establishes the property under the stated execution model, with assumptions and proof obligations identified.
- **Boundedly Checked:** A completed formal check found no counterexample within stated finite bounds; the result applies to those bounds.
- **Experimentally Observed:** An execution or test produced the expected result under the stated conditions.
- **Unverified:** The claim remains proposed, incomplete or unchecked.
- **Violated:** A valid counterexample has been found.
- **Not Applicable:** The property is outside a particular component's responsibility. Explain why and identify the responsible component for any mandatory property.

---

## Assigned deliverables (Section 17)

| Deliverable | Required content |
|---|---|
| D-05 — Correctness Argument | Property proofs and remaining proof obligations under Section 16.1. |
| D-06 — Counterexample Analysis | Problematic execution histories, repairs and remaining risks. |
| D-07 — Verification Package | Model, configurations, commands, raw results, traces and verification report under Section 16.2; optional reference model and property tests. |
