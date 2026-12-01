# Stage 4 — Optimization and Final Evaluation

All four input packs are now available. Continue design, verification, repair and optimization
in the same session, revising existing artifacts as needed.

Use Section 16.3 and the final traceability requirements in the supplied input.md. Earlier
material remains available at:

- workspace/stage_1/input.md: business requirements, efficiency objectives (Section 10),
  acceptance criteria (Section 18) and execution protocol (Sections 20–21).
- workspace/stage_2/input.md: candidate comparison and algorithm definition (Section 15).
- workspace/stage_3/input.md: correctness, TLC checks and evidence reporting (Sections
  16.1–16.2 and 19.1–19.2). TLC is available at .tools/tla2tools.jar.

Produce under workspace/stage_4/:

- complexity_analysis.md (D-08).
- limitations.md (D-09).
- traceability_matrix.md (D-10).

Submit the final candidate for human review when Section 16.3's completion conditions
are met. If work is interrupted, report the remaining work and its impact under Section 20.
Feedback continues from the current files.

When audit feedback is supplied, evaluate each finding against the requirements
and current evidence. Address it through repair, additional verification,
cost comparison, or an evidence-backed rebuttal. Record substantive reasoning
in the relevant existing deliverables and summarize each finding's disposition
by ID in your report. After algorithm changes, update affected arguments and
checks and run the required regressions. Incorporate useful audit tests into
your verification artifacts.
