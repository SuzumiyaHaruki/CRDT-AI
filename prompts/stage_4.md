# Stage 4 — Efficiency and Final Evaluation

Use the approved algorithm and Stage 3 evidence. Follow Section 10, Section 16.3 and
Part III. Write in English.

Produce under workspace/stage_4/:
- complexity_analysis.md (D-08): computation, queries, remote incorporation, communication
  including retransmission/reconnection, payload storage, metadata growth, cleanup and
  comparison against an equivalent-semantics reference approach.
- limitations.md (D-09): assumptions, scope boundaries, open decisions and unverified claims.
- traceability_matrix.md (D-10): Requirement ID; Formal Property or Proof Obligation;
  Algorithm Component; Verification Method; Evidence Reference; Verification Status.

Cover every mandatory requirement, including prose referenced by section. Identify the
source/algorithm versions supported by the evidence. Define cost parameters and distinguish
worst-case, amortized, theoretical and actually measured results. Never fabricate measurements.
Changes to the algorithm require reopening Stage 2 and rerunning verification.

Return the standard JSON report, retaining unresolved obligations, and stop for independent
human review. Do not declare your own design accepted.
