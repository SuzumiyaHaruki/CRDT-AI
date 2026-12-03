# Stage 4 — Optimization and Final Evaluation

All four input packs are now available. Continue design, verification, repair and optimization
in the same session, revising existing artifacts as needed.

Use Section 15.3 and the final traceability requirements in the supplied input.md. Earlier
material remains available at:

- workspace/stage_1/input.md: business requirements, efficiency objectives (Section 10),
  acceptance criteria (Section 17) and execution protocol (Sections 19–20).
- workspace/stage_2/input.md: candidate comparison and algorithm definition (Section 14).
- workspace/stage_3/input.md: correctness, TLC checks and evidence reporting (Sections
  15.1–15.2 and 18.1–18.2).

Produce under workspace/stage_4/:

- complexity_analysis.md (D-08).
- limitations.md (D-09).
- traceability_matrix.md (D-10).

Submit the final candidate for independent audit when Section 15.3's completion conditions
are met. If work is interrupted, report the remaining work and its impact under Section 19.
Feedback continues from the current files.

Evaluate audit feedback against the agreed business semantics, checking both the
reported defect and the formal property's interpretation and premises. Address
findings through algorithm repair, correction of analysis or verification, cost
comparison, or evidence-backed rebuttal; refer material business ambiguities to
Section 12.2. Record substantive reasoning in the relevant existing deliverables
and summarize each finding's disposition by ID in your report. After algorithm
changes, update affected arguments and checks and run the required regressions.
Incorporate useful audit tests into your verification artifacts.
