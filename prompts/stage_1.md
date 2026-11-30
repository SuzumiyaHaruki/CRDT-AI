# Stage 1 — Requirements Analysis and Formalization

Read the English requirements, this stage's input.md and state/notes.md.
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

EX-02 is awaiting the user's decision. Do not change it or select a final unread
interpretation. Continue unaffected analysis and report the pending issue as a blocker.
Return the JSON report defined in orchestrator/stage_report.schema.json, then stop.
