# Stage 3 — Correctness and Verification

Source: `requirements/requirements_EN.md`, version 1.9.
This is a stage-specific input pack, NOT a completed deliverable.
Quoted sections below preserve the canonical English text. Earlier inputs and approved artifacts remain in the same session and workspace; read them as needed.
The source document's Parts I–IV are not the four execution stages.
Business decisions and revision feedback, if any, are supplied by the controller.

### 16.1 Correctness Argument

Provide a correctness argument for every requirement in Part I. Establish strong convergence, eventual incorporation under the stated progress assumptions, sequential correctness, and all application-specific invariants, including conversation isolation and unread count semantics.

Explain why local operations, remote incorporation, and any cleanup steps preserve the required properties. Distinguish abstract requirements from implementation-level invariants introduced by the design.

---

### 16.2 Verification Artifacts and Execution

Actively search for counterexamples to the selected design. Provide a syntactically valid TLA+ specification (`.tla`) and one or more TLC configuration files (`.cfg`), with a documented command for reproduction. A different machine-checkable formalism requires explicit approval.

The model SHALL represent the proposed algorithm and its relation to the abstract application semantics, including update delivery, incorporation, duplicate and reordered delivery, and disconnection/reconnection where relevant. It SHALL identify any abstractions, bounds, fairness conditions, and omitted behaviors and explain their relation to the design. Check the applicable safety and liveness properties within the finite model under explicitly stated progress assumptions. Include configurations exercising both message directions, at least two conversations, conversation opening, closing, and switching, automatic acknowledgement on external delivery and synchronization, cross-conversation isolation, and at least three replicas and multiple messages where tractable; if resource limits prevent a check, report that limitation and the actual bounds reached.

If the execution environment provides TLC, run the model checker, record the tool version, exact command, configuration, checked properties, actual output, and counterexample traces. If tooling is unavailable or execution fails, report the blocker and mark the corresponding claims unverified. Report only actual tool results; distinguish completed proofs from outstanding proof obligations.

An executable Python reference model and property-based tests (e.g., Hypothesis) MAY supplement the formal model. Record the actual commands, seeds or reproduction instructions, and results for any tests executed.

---

### 19.1 Independent Verification

The final artifacts SHALL allow an independent reviewer to reproduce the checks without access to the designer's conversation history. Each result SHALL identify its exact requirements and algorithm revisions.

---

### 19.2 Verification Evidence Report

For every mandatory requirement, report the applicable verification method and result. Use the following categories:

- **Proven:** A correctness argument establishes the property under the stated execution model, with assumptions and proof obligations identified.
- **Boundedly Checked:** A formal tool found no counterexample within stated finite bounds. This is not an unbounded theorem.
- **Experimentally Observed:** A reference execution or test produced the expected result under the stated conditions.
- **Unverified:** The claim remains proposed, incomplete, or unchecked.
- **Violated:** A valid counterexample has been found.
- **Not Applicable:** The property does not apply to a particular component's responsibility; the reason must be stated, and responsibility must be identified elsewhere if the property is mandatory.

A property may be supported by multiple evidence types.

---

## Assigned deliverables (Section 17)

| Deliverable | Required content |
|---|---|
| D-05 — Correctness Argument | Convergence argument, application-specific property proofs, and any remaining proof obligations. |
| D-06 — Counterexample Analysis | Execution histories that expose problems, design corrections, and remaining risks. |
| D-07 — Verification Package | TLA+ model, TLC configurations, reproducible commands, counterexample traces and verification report as specified in Section 16.2; optional executable reference model and property tests. |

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
| 3 — Correctness and Verification | Approved requirements and selected algorithm revision | D-05, D-06, D-07; Sections 16.1–16.2 | Iterate on defects within scope. Stop after saving proofs, formal artifacts, verification evidence, and unresolved obligations; await authorization for Stage 4. |
