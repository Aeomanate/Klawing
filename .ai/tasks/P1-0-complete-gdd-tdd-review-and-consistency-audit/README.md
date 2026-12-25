# Complete GDD/TDD review and consistency audit

## Original request

Задача 2 — продолжить и закончить вычитку всех комментариев, всех несостыковок между GDD и TDD.

## Severity

Substantial

## Priority

P1 — finish the existing design review without losing review history or silently deciding unresolved gameplay questions.

## Context and constraints

- Continue the existing Klawing GDD/TDD review, not a new review from scratch.
- Inspect every review card, every message, every status/target/delete event, and every user-authored `ПРАВКА:` marker.
- Preserve append-only review records, IDs, authorship, timestamps, and existing user decisions.
- Never mark a user review item accepted or rejected without explicit user approval.
- Resolve concrete document inconsistencies where the current approved rules are unambiguous; keep genuinely unresolved gameplay/design choices open and present the decision-driving question.
- GDD owns gameplay semantics and tester-facing configuration. TDD owns implementation, algorithms, data structures, protocols, and technical verification. Do not duplicate tester parameter values in TDD.
- Compare all formulas, units, ranges, defaults, authority/lifecycle, state transitions, protocol fields, tests, and illustration captions across both documents.
- Preserve reading-progress identities and hashes. Changed/added content becomes unread; pure deletion and reordering of unchanged blocks do not invalidate prior reading progress.
- Use the latest exact-head GitHub Actions repository snapshot. Do not use Git Data API trees/blobs or an unpinned archive as a source snapshot.
- Keep this task separate from Harness integration PR #4. Target the existing protected `dev` branch; leave merge/release decisions to the user.

## Acceptance criteria

- Every GDD and TDD review card has been inspected with all associated messages and lifecycle events.
- Every review item has an explicit disposition: applied as a correction, retained as an open decision, already reflected in canonical text, superseded with a documented replacement, or retired with a recorded reason/location.
- Every `ПРАВКА:` marker is incorporated, explicitly rejected by an existing user decision, or retained as open.
- GDD and TDD agree on every shared mechanic, numeric value, unit, allowed range, authority, lifecycle, formula, state, network rule, and test contract.
- Formulas are dimensionally valid and stable at zero, boundary, and extreme valid inputs.
- Illustrations and captions match the canonical mechanics and formulas.
- No review history or reading progress is silently rewritten or lost.
- The quality backlog contains only genuinely unresolved work and concrete implementation gaps; resolved issues are removed or linked to their resolution using the repository's lifecycle rules.
- GDD/TDD build, schema/semantic validation, diagram checks, lint, unit tests, issue lifecycle tests, and browser tests pass.
- A concise review report identifies counts, applied fixes, open decisions, and any evidence limitation.
- The PR is reviewed and left for the user to merge.

## Subtasks

- [x] Capture task scope | Preserve the request, constraints, dependencies, and acceptance plan before implementation.
- [ ] Establish exact current snapshot | Obtain and validate the newest target Actions artifact for the current `dev` base. The first fresh snapshot attempt exposed one pre-existing TDD validation error: an unformatted program-identifier assignment; correcting it before re-requesting the snapshot.
- [ ] Inventory review history | Reconcile every card, message, status/target/delete event, retirement record, and source marker.
- [ ] Reconcile GDD and TDD | Inspect all chapters and technical sections, formulas, parameters, states, protocols, tests, and illustrations.
- [ ] Apply unambiguous corrections | Update canonical sources and affected illustrations without changing unresolved user decisions.
- [ ] Resolve review lifecycle bookkeeping | Record dispositions and retire/supersede cards only under the documented append-only contract.
- [ ] Verify document and editor invariants | Run all required validation and regression checks; verify reading progress and generated outputs.
- [x] Preserve migrated reading progress | Correct the stale fixture assertion to retain five independent completed chapters; browser tests continue to verify changed-chapter invalidation.
- [ ] Review audit PR | Inspect the complete diff and evidence; leave merge authority with the user.

## Historical commit mappings

| Commit SHA | Original task | Subtask label | Reason |
|---|---|---|---|

## Pull-request allocation

- Unassigned
