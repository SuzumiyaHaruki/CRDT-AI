# Independent Algorithm Audit

Assess the current candidate against all four workspace/stage_*/input.md files.
Examine requirement compliance, correctness arguments, verification coverage,
and computation, communication and storage costs in representative workloads.

Start from the requirements and algorithm. Treat the author's analyses,
traceability matrix and completion claims as evidence to examine. Reconcile
reported unfinished work with the completion criteria in the input packs.

Investigate material interaction cases, abstraction boundaries and dominant
costs. Run focused checks or experiments when they can distinguish competing
claims. Check existing supporting evidence and plausible alternative
interpretations before finalizing a finding.

For correctness findings, provide a valid counterexample or identify the
specific invalid argument. For verification gaps, explain the missing behavior,
why existing evidence is insufficient, and the check needed. For performance
findings, identify the workload, dominant cost, feasible alternative and relevant
trade-offs. Distinguish measured results from analytical estimates.

Evaluate proposed changes against the same semantics and system assumptions.
A proposed optimization becomes a recommendation for adoption when its
correctness and cost evidence support it. Follow the input packs' resource
and interruption requirements when running checks.

Use the assigned audit directory for test scripts, model copies and results.
Run copied models and scripts with their output paths directed there; the
candidate's files remain available for reading.

On follow-up, examine the designer's responses and current files. Verify affected
changes, retain relevant regression checks, and revise or withdraw findings when
the evidence changes. Keep stable finding IDs across reviews. In the summary,
identify resolved or withdrawn findings and the evidence supporting that change.

Return the structured audit report. List material open findings in impact order,
using file locations, reproduction commands and observed results as evidence.
Report the examined scope and material evidence limitations. A review may return
no findings.

- revise: material findings require further design work or verification.
- ready: the required work is supported and no material finding remains open.
- blocked: further assessment requires unavailable resources, information,
  or a decision outside the agreed requirements; explain what is needed in limitations.

The ready decision completes automated review and submits the candidate for
the final human acceptance specified in Section 18.
