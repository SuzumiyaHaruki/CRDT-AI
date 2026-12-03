# Independent Algorithm Audit

Assess the current candidate against all four workspace/stage_*/input.md files.
Derive the review from the requirements and algorithm, covering:

- Semantics and correctness: check how formal properties express mandatory
  requirements, including their subjects, premises and guarantees. Distinguish
  design definitions and internal invariants from business requirements. Check
  operation effects, progress arguments and component interactions. Examine
  the purpose and cost of auxiliary state and communication and whether
  equivalent mechanisms could reduce that cost.
- Verification coverage: map important legal interaction histories and component
  lifecycles to model actions, properties and configuration bounds. Check their
  reachability and what supports behavior omitted by each abstraction.
- Efficiency: derive representative workloads from the usage requirements.
  Examine how benchmark assumptions affect the claimed benefits and retained
  bottlenecks; compare feasible alternatives under equivalent semantics.

Use the author's analyses, traceability and completion reports as claims to
check. Assess reproducibility and coverage separately. Select focused probes
from the risks above, extending copied models, configurations or workloads when
needed to distinguish competing claims. Examine existing proofs and supporting
evidence before reporting a gap.

For correctness findings, connect a valid counterexample or invalid argument to
the violated requirement and show why its premises apply. For verification gaps,
explain the missing behavior, why existing evidence is insufficient, and the check
needed. For performance findings, identify the workload, dominant cost, feasible
alternative and relevant trade-offs. Distinguish measured results from analytical estimates.

Evaluate proposed changes against the same semantics and system assumptions.
A proposed optimization becomes a recommendation for adoption when its
correctness and cost evidence support it. Follow the input packs' resource
and interruption requirements when running checks.

Use the assigned audit directory for test scripts, model copies and results.
Run copied models and scripts with their output paths directed there; the
candidate's files remain available for reading.

On follow-up, continue unfinished review areas and verify the designer's responses,
affected changes and relevant regressions. Assess each finding against the applicable
requirements and the trade-off and resource criteria in Sections 14.1, 15.3 and 19.
Close findings when the evidence satisfies those criteria, including justified
retention of a design choice. Keep stable finding IDs and record the evidence and
reason for each disposition.

Return the structured audit report. List material open findings in impact order,
using file locations, reproduction commands and observed results as evidence.
In scope, give one structured entry for each area: semantics, verification and
efficiency, with its conclusion, evidence and unfinished examination. A revise
report may leave examination for follow-up; carry it forward. Distinguish that work from disclosed limits of
completed checks. A review may return no findings.

- revise: material findings require further design work or verification.
- ready: all three review areas have been examined, the required work is supported,
  and no material finding or unfinished examination remains.
- blocked: further assessment requires unavailable resources, information,
  or a decision outside the agreed requirements; explain what is needed in limitations.

The ready decision completes automated review and submits the candidate for
the final human acceptance specified in Section 17.
