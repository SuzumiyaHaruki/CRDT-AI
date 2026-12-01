# Stage 4 — Optimization and Final Evaluation

## 16.3 Efficiency Analysis and Optimization

Complete Section 10's analysis and the optimization process below.

1. **Establish a baseline.** Complete the required correctness work and satisfy mandatory design constraints before optimization.

   Discuss centralized or snapshot-based alternatives where relevant to Section 10's cost comparison. For measurements, record the environment and reproduction procedure; label theoretical results accordingly.

2. **Evaluate improvements.** Prioritize the bottlenecks that dominate computation, communication or long-term storage in representative workloads under Section 10.

   Develop and implement justified feasible improvements in the specification/pseudocode, compare costs and record affected requirements and trade-offs. For each remaining major bottleneck, explain the alternatives investigated and apply Section 15.1's criteria to justify retaining the current design.

3. **Reverify and decide.** After local checks, assess the change against all mandatory requirements. Update affected arguments, models and tests, and run established correctness regressions. Explain why retained evidence still applies, including unchanged model abstractions.

   If correctness or a design constraint fails, repair or revert and reverify before continuing optimization; reassess costs after repairs.

   Retain a change when both correctness evidence and cost comparisons support it; otherwise retain the verified baseline and record the rejected attempt and evidence.

Before submitting a final candidate, complete mandatory work and required verification coverage. Improve major bottlenecks or justify their retention against evaluated alternatives under Section 15.1's criteria. Handle interruptions under Section 20.

---

## 19.3 Traceability Matrix

D-10 SHALL cover every mandatory requirement in Part I and contain these six columns: Requirement ID, Formal Property or Proof Obligation, Algorithm Component, Verification Method, Evidence Reference, and Verification Status. Reference unnumbered requirements by section. Consolidate unresolved requirements against current evidence. Report completion of the work required by Parts II–IV in the corresponding deliverables and Section 20 review reports.

---

## Assigned deliverables (Section 17)

| Deliverable | Required content |
|---|---|
| D-08 — Efficiency Analysis | Costs, baseline comparison, optimization attempts, rechecks, trade-offs and retention justifications for remaining major bottlenecks under Sections 10 and 16.3. |
| D-09 — Limitations | Assumptions, scope boundaries, unresolved decisions and unverified claims. |
| D-10 — Traceability Matrix | Requirement-to-design-and-evidence mapping under Section 19.3. |
