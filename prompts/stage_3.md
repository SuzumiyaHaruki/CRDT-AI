# Stage 3 — Correctness and Verification

Use this stage's input.md and the approved algorithm; read earlier workspace inputs
and artifacts as needed. Follow Sections 16.1–16.2. Write in English.

Produce under workspace/stage_3/:
- correctness_proof.md (D-05): convergence, progress, sequential correctness, application
  invariants, cleanup safety, and remaining proof obligations.
- counterexample_analysis.md (D-06): explored histories, actual traces, defects and risks.
- ChatHistory.tla, ChatHistory.cfg, verification_report.md (D-07); add configurations
  and raw output files as needed.

Model the actual algorithm and its abstraction, delivery versus incorporation, duplicates,
reordering, disconnection and fairness. Check safety and liveness. Cover both message
directions, conversation opening/closing/switching, automatic acknowledgement on external
delivery and synchronization, active-conversation unread zero, delayed visibility after
closing, duplicate acknowledgements and conversation isolation. Cover at least two
conversations and three replicas with
multiple messages where tractable; record the bounds actually reached.

Run TLC using .tools/tla2tools.jar with the correct path. Record tool and algorithm
versions, exact commands, configs, checked properties, outputs and traces in the report.
Use the requirements and algorithm revisions supplied by the orchestrator for all evidence.
Use Section 19.2 evidence categories. Distinguish proofs, bounded checks and unverified
claims. A zero command exit code is not by itself evidence of correctness.
Optional Python tests supplement TLA+; they do not replace it.

If the algorithm needs correction, report a blocker so Stage 2 can be reopened and the
verification rerun. Return the standard JSON report and stop before Stage 4.
