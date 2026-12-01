# Stage 2 — Algorithm Construction

## 15. Candidate Designs and Algorithm Construction

### 15.1 Candidate Design Evaluation

Compare materially different feasible approaches by state representation, incorporation mechanism, correctness argument and implementation complexity. Give preliminary parameterized costs under Section 10, workload priorities, likely bottlenecks and a baseline with equivalent semantics.

Select an approach based on correctness and costs for those priorities. Explain the trade-offs and when another candidate would be preferable. If only one feasible approach is found, explain why the alternatives considered were rejected.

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
