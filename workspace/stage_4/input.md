# Stage 4 — Efficiency and Final Evaluation

Source: `requirements/requirements_EN.md`, version 1.9.
This is a stage-specific input pack, NOT a completed deliverable.
Quoted sections below preserve the canonical English text. Earlier inputs and approved artifacts remain in the same session and workspace; read them as needed.
The source document's Parts I–IV are not the four execution stages.
Business decisions and revision feedback, if any, are supplied by the controller.

## 10. Efficiency Requirements and Objectives

Correctness and safety are mandatory. Efficiency is an optimization objective subject to those requirements.

### 10.1 Required Analysis

| ID | Requirement |
|---|---|
| ER-01 | The design SHALL analyze the computational cost of local operations, queries, and the application of remote updates. |
| ER-02 | The design SHALL analyze synchronization communication costs, including initial synchronization, incremental updates, and reconnection after disconnection. Distinguish message payload bytes from metadata and protocol overhead, including retransmission costs. |
| ER-03 | Storage analysis SHALL distinguish complete visible message records, other retained message data, and additional algorithm metadata. Explain how the complete records of admitted, non-deleted messages remain available for replication without depending on retrieval from the external system, and under what conditions deleted payloads can be omitted or removed. |
| ER-04 | The design SHALL analyze metadata growth under repeated operations, synchronization cycles, and prolonged replica disconnection. |
| ER-05 | The design SHALL identify the conditions for safely removing historical information, or explain why safe removal cannot be guaranteed. |
| ER-06 | The design SHALL compare its costs with a clearly described reference approach under equivalent application semantics. If semantic differences prevent direct comparison, those differences SHALL be stated. |

The analysis SHALL define its complexity parameters and distinguish worst-case guarantees from workload-dependent or amortized behavior. Relevant parameters include replica count, conversation count, message count and size, number of accepted operations, conversation-opening and history-clearing target-set sizes, pending synchronization work, and retained metadata.

### 10.2 Optimization Objectives

- Reduce synchronization traffic compared with unnecessary full-history transmission.
- Reduce the cost and communication overhead of conversation opening and history clearing where feasible.
- Reduce redundant metadata and unnecessary retained data without losing required information.
- Maintain practical local-operation and query costs as conversation count and history size grow.

No numeric performance threshold is specified. Quantitative claims SHALL identify their baseline and supporting evidence.

---

### 16.3 Efficiency Analysis and Optimization

Complete the analyses required by Section 10. Where possible, compare the selected design with a correctness-first reference approach. Also discuss trade-offs against a centralized server or snapshot-based reference approach where relevant.

Define the comparison workload or provide parameterized results. If concrete measurements are reported, record the workload, environment, and reproduction procedure. If no experiment was run, label results as theoretical analysis or proposed evaluation rather than measured results.

Investigate resource optimizations without weakening correctness. If an optimization changes state representation or synchronization rules, update the correctness argument and verification obligations accordingly.

---

## 18. Acceptance Criteria

| Dimension | Acceptance rule |
|---|---|
| Requirement coverage | Every mandatory requirement has a corresponding algorithm rule and verification argument, or is explicitly marked as an unresolved obligation. A design with unresolved mandatory requirements is provisional. |
| Functional correctness | The specified operation effects and sequential behavior are satisfied. |
| Safety | All required invariants hold in every observable state of every valid execution under the stated model. Any valid counterexample to a mandatory safety property prevents acceptance. |
| Strong eventual consistency | Strong convergence and eventual incorporation/convergence under the stated progress assumptions are justified. |
| Local availability | Local operations and queries satisfy FR-09 and DC-02–DC-03. |
| Verifiability | The design is precise enough for independent verification and includes proof obligations and a reproducible verification approach. |
| Efficiency | Resource costs, worst-case behavior, reference comparisons, and trade-offs are explicitly analyzed; no numeric threshold is implied. |
| Scope integrity | The design does not silently change application semantics, introduce restrictive assumptions, or expand the required feature set. |

---

## 19. Evidence and Requirements Traceability

### 19.1 Independent Verification

The final artifacts SHALL allow an independent reviewer to reproduce the checks without access to the designer's conversation history. Each result SHALL identify its exact requirements and algorithm revisions.

### 19.2 Verification Evidence Report

For every mandatory requirement, report the applicable verification method and result. Use the following categories:

- **Proven:** A correctness argument establishes the property under the stated execution model, with assumptions and proof obligations identified.
- **Boundedly Checked:** A formal tool found no counterexample within stated finite bounds. This is not an unbounded theorem.
- **Experimentally Observed:** A reference execution or test produced the expected result under the stated conditions.
- **Unverified:** The claim remains proposed, incomplete, or unchecked.
- **Violated:** A valid counterexample has been found.
- **Not Applicable:** The property does not apply to a particular component's responsibility; the reason must be stated, and responsibility must be identified elsewhere if the property is mandatory.

A property may be supported by multiple evidence types.

### 19.3 Traceability Matrix

D-10 SHALL cover every mandatory requirement and contain these six columns: Requirement ID, Formal Property or Proof Obligation, Algorithm Component, Verification Method, Evidence Reference, and Verification Status.

---

## Assigned deliverables (Section 17)

| Deliverable | Required content |
|---|---|
| D-08 — Efficiency Analysis | Computational, storage, and communication costs; reference comparison; assumptions and trade-offs. |
| D-09 — Limitations | Design assumptions, scope boundaries, unresolved decisions, and unverified claims. |
| D-10 — Traceability Matrix | Mapping from mandatory requirement IDs to algorithm components and verification evidence. |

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
| 4 — Efficiency and Final Evaluation | Selected algorithm and Stage 3 evidence | D-08, D-09, D-10; Section 16.3 and Part III | Reverify affected properties if optimization changes the algorithm (Section 20). Submit the final package with any remaining obligations for independent review. |
