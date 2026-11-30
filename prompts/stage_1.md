# Stage 1 — Requirements Analysis and Formalization

Use this stage's English input.md supplied in the prompt.
Follow Section 14 and the Stage 1 restrictions in Section 21. Write in English.

Produce under workspace/stage_1/:
- requirements_analysis.md (D-01): classify requirements and assumptions; identify material
  issues, affected IDs, consequences/counterexamples and proposed clarifications.
- formal_properties.md (D-02): abstract semantics, invariants, safety/liveness properties
  and proof obligations, traced to requirements.

Consider causal chains, duplicates, reordering, bulk-operation atomicity, repeated
disconnection, two and three-or-more replicas, both message directions and multiple
conversations. Do not limit the analysis to the examples or pairwise conflicts.
Do not construct a concrete CRDT or implement an algorithm.

Separate device-local active conversations from replicated acknowledgement effects.
Analyze opening, closing, switching, and automatic acknowledgement on both external
delivery and synchronization, including atomic visibility and acknowledgement (FR-03,
FR-09), causal precedence, CR-01 convergence and CR-07 active-conversation unread zero.
Treat EX-02a and EX-02b as established examples of these requirements.
Report any newly discovered material ambiguity as a blocker; continue unaffected work.
Return the JSON report defined in orchestrator/stage_report.schema.json, then stop.
