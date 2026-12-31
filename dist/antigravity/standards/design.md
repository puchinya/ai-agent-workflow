# Design standard

## Purpose

Design documents explain decisions that satisfy approved specifications without becoming a second source of behavior.

## Rules

- Use Schema 2 markers and the design template.
- Link to the owning Issue and specifications.
- Every runtime-affecting Design entry names the runtime implementation-module paths that realize it. Keep that inventory aligned with the approved ADC Requirement path map and traceability matrix; use an explicit no-runtime-module statement for a design decision that is documentation-only.
- For ADCs with bounded implementation-change families, identify which paths are initial edits and which may be added through the append-only scope-record protocol. Record the REQ, artifact role, exact path, class, reason, and basis commit; preserve protected exclusions and read-only classifications.
- Describe context/goals, REQ traceability, architecture, data/control flow, ownership, failures/recovery, and rejected alternatives.
- Keep test procedures and results in docs/testing and verification evidence rather than repeating them in designs.
- A material specification change updates its specification before dependent design or implementation.
- For P-ASES work, use the approved ADC's Design artifact impact and specification decision to determine whether design is required. Establish the frozen Issue binding before phase artifacts are committed. Commit required design artifacts on the Issue branch after the specification receipt, then bind the design receipt to that exact commit and predecessor chain. The receipt records verification; it does not approve the design or expand the ADC.
- Keep unresolved choices visible; do not disguise them as implementation details.
- Apply the [issue-neutral architecture rule](technical-design.md#issue-neutral-architecture-required): never specialize generic P-ASES code by literal Issue/PR number or an equivalent one-off flag/path. Derive behavior from validated subject, typed evidence, approved policy and lifecycle state. A separately approved immutable historical adapter is an isolated compatibility exception, not authorization for new special-case writes.
- State the general behavior, historical boundaries, rejected one-off alternatives, and tests for at least two distinct eligible Issue/PR subjects; report an authorization/schema conflict rather than inventing a ticket-specific workaround.

## Validation

Run `python -m p_ases docs validate --root .`, then review the traceability table against current requirements and tests.

## Related resources

See [specification standard](specification.md), [documentation synchronization](documentation-sync.md), and [design template](../templates/design-template.md).
