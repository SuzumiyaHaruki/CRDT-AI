# Stage 2 — Algorithm Construction

## 15. Candidate Designs and Algorithm Construction

### 15.1 Candidate Design Evaluation

Derive representative workloads and priorities from the usage patterns in Section 10. Compare materially different feasible approaches by state representation, incorporation mechanism, correctness argument, implementation complexity and computation, communication and long-term storage costs across those workloads. Identify dominant bottlenecks and establish a baseline with equivalent semantics.

Select an approach based on correctness and these costs. Justify higher costs in priority workloads by semantic requirements, system-model limits, specific cost trade-offs or correctness obstacles in alternative designs; identify feasible reductions for subsequent optimization. Greater modeling or proof effort alone is insufficient. Explain when alternatives would be preferable, or why they were rejected if only one approach is feasible.

### 15.2 Complete Algorithm Definition

The selected design SHALL define:

- State space, initial state, and the abstract meaning of internal state.
- Observable state and query functions.
- Preconditions and effects of every local operation.
- Representation and identity of logical updates.
- Remote update processing and merge or incorporation rules.
- Synchronization and progress mechanisms consistent with the network assumptions.
- Handling of duplicate, delayed, and reordered communication.
- Any required causal dependencies and how they are obtained or enforced.
- The CRDT construction used, its defining mathematical conditions, and why the design satisfies them.
- Any compression or cleanup mechanisms and their safety conditions.
- Precise pseudocode sufficient for implementation and independent verification, including the semantics of any library calls used for critical transitions.

---

## Assigned deliverables (Section 17)

| Deliverable | Required content |
|---|---|
| D-03 — Candidate Designs | Alternatives, preliminary costs, workload priorities, trade-offs and selection rationale. |
| D-04 — Algorithm Specification | Complete state, operations, merge/incorporation, synchronization and pseudocode under Section 15.2. |
