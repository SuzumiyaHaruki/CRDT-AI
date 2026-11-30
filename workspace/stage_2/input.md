# Stage 2 — Algorithm Construction

Source: `requirements/requirements_EN.md`, version 1.9.
This is a stage-specific input pack, NOT a completed deliverable.
Quoted sections below preserve the canonical English text. Earlier inputs and approved artifacts remain in the same session and workspace; read them as needed.
The source document's Parts I–IV are not the four execution stages.
Business decisions and revision feedback, if any, are supplied by the controller.

## 15. Candidate Designs and Algorithm Construction

### 15.1 Candidate Design Evaluation

Where materially different feasible approaches exist, propose and compare them. Explain differences in state representation or incorporation mechanism, correctness arguments, communication and storage costs, and implementation complexity.

If only one feasible approach is identified, explain why the alternatives considered were rejected.

Select one approach for a complete specification. Explain the selection rationale and identify conditions under which another candidate might be preferable.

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
- Precise pseudocode sufficient for implementation and independent verification.

No operation or critical state transition may be left as an unexplained call to a synchronization or conflict-resolution library.

---

## Assigned deliverables (Section 17)

| Deliverable | Required content |
|---|---|
| D-03 — Candidate Designs | Alternative approaches, trade-off analysis, and selection rationale. |
| D-04 — Algorithm Specification | Complete state and operation definitions, merge/incorporation rules, synchronization rules, and pseudocode. |

---

## 20. Execution Protocol

Part I defines the requirements, Part II the design tasks, and Part III the acceptance and evidence standard. Section 21 selects the work for the currently authorized stage.

- **Stage gates:** Start at Stage 1 unless the user explicitly authorizes a later stage and supplies its prerequisites. Complete only the authorized stage. Report deliverables, evidence, blockers, and decisions; stop and await explicit authorization before advancing. Stage 2 also requires approval of the business semantics and resolution of material issues affecting the design.
- **Approval of changes:** Preserve the original requirements and approved clarification record. Changes to mandatory requirements, observable business behavior, or restrictive system assumptions require explicit human approval. Report material issues under Section 12.2, continue unaffected work, and pause only the dependent work pending approval. Conditional results MAY be presented with their assumptions clearly stated.
- **Technical autonomy:** Within the authorized stage, choose technical details and revise the algorithm independently. Retain counterexample traces, identify affected obligations, and recheck them after revisions. Reopen requirements analysis only when a requirement or assumption must change.
- **Workspace and execution:** Save versioned artifacts, proof obligations, and verification evidence as files where tools permit; report paths and actual commands and results. Obtain necessary authorization before installing dependencies, accessing external systems, or expanding permissions.
- **Version integrity and acceptance:** Proofs, configurations, and results SHALL identify the design revision to which they apply. Reverify affected properties after any algorithm change. Unresolved mandatory obligations remain open; final independent acceptance belongs to the reviewer, not the designer.

---

## Authorized stage (Section 21)

| Stage | Inputs | Deliverables and task references | Restrictions and stopping condition |
|---|---|---|---|
| 2 — Algorithm Construction | Approved requirements and Stage 1 artifacts | D-03, D-04; Section 15 | Specify the selected candidate. Stop after saving its versioned specification; await authorization for Stage 3. |
