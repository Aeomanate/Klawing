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

- [ ] Remove literal-presence documentation tests | Remove tests that only assert source strings or formulas; retain behavior and repository-wide text-quality checks.

- [ ] Correct MathML prose formatting | Format variable identifiers and arithmetic prose so the existing document validator accepts the TDD.

- [x] Capture task scope | Preserve the request, constraints, dependencies, and acceptance plan before implementation.
- [x] Establish exact current snapshot | Obtained and validated Actions artifact `repo-snapshot-09e0e034780ea615d23ee6b5ec587aa63a6198c9` from run `51775444118`; snapshot commit `09e0e034780ea615d23ee6b5ec587aa63a6198c9`, tree `fcc0e7050cdab2d0078bf288822929649ef96b97`. Installer content/hash/mode validation and installer self-test passed. The first fresh snapshot attempt exposed one pre-existing TDD validation error: an unformatted program-identifier assignment; it was corrected before the latest request. The existing reading-state migration test also had stale counts; the current five read chapters, 210 paragraph marks, 148 block marks, and 22 chapter baselines are now asserted.
- [x] Format poison policy assignment | Wrap the unformatted `PoisonContactProcessingOrder=...` assignment as code so the existing TDD MathML/code validator accepts it.
- [x] Map snapshot requests | Record exact SHA mappings for one-shot snapshot request commits without task-prefixed subjects.
- [ ] Inventory review history | Reconcile every card, message, status/target/delete event, retirement record, and source marker.
- [x] Implement comment-triggered reading progress | New review and reply events mark all prior paragraphs/table rows through the target; unit and browser tests cover paragraph and table-row targets.
- [x] Reply to outstanding GDD comment | Added the missing assistant response to `gdd-patch-0366a174-d3a0-4170-bd1e-826d4b5ce261`; preserved its open review status.
- [ ] Reconcile GDD and TDD | Inspect all chapters and technical sections, formulas, parameters, states, protocols, tests, and illustrations.
- [ ] Apply unambiguous corrections | Update canonical sources and affected illustrations without changing unresolved user decisions.
- [ ] Resolve review lifecycle bookkeeping | Record dispositions and retire/supersede cards only under the documented append-only contract.
- [ ] Verify document and editor invariants | Run all required validation and regression checks; verify reading progress and generated outputs.
- [x] Preserve migrated reading progress | Correct stale fixture assertions to retain five independent completed chapters, 210 paragraph marks, 148 block marks, and 22 chapter baselines; browser tests continue to verify changed-chapter invalidation.
- [x] Update review migration test counts | Derive current card/message expectations from append-only records and deletion tombstones; retain all five accepted decisions and all 17 TDD cards/55 messages.
- [ ] Review audit PR | Inspect the complete diff and evidence; leave merge authority with the user.

## Historical commit mappings

| Commit SHA | Original task | Subtask label | Reason |
|---|---|---|---|
| 16865cac608c7d2d37a5ecdc20ac1255a7ee690e | Complete GDD/TDD review and consistency audit | Establish exact current snapshot | Initial one-shot request for an exact-head repository snapshot. |
| 41f6c64cac004c7b2f385c32cf35fd155baceab8 | Complete GDD/TDD review and consistency audit | Establish exact current snapshot | Re-request snapshot after correcting the TDD identifier formatting. |
| c114718d55ecf64d0276bab07594e0fcd29cfe1c | Complete GDD/TDD review and consistency audit | Establish exact current snapshot | Re-request snapshot after updating the preserved reading-progress chapter and paragraph counts. |
| 1e816092f167002f9d38e6a54130d3cbf3f4a699 | Complete GDD/TDD review and consistency audit | Establish exact current snapshot | Re-request snapshot after updating the preserved table-row count. |
| db327d67cb49db6143f1771750a3e312d7de8165 | Complete GDD/TDD review and consistency audit | Establish exact current snapshot | Re-request snapshot after updating the chapter baseline count. |
| ab4a596189da0bc8e7acffaae1389110aa5e711f | Complete GDD/TDD review and consistency audit | Establish exact current snapshot | Latest one-shot request for a passing exact-head snapshot. |
| 61f5ce81f15f1da0cf8108dc7b193ab29679efdc | Complete GDD/TDD review and consistency audit | Establish exact current snapshot | Re-request exact-head snapshot after deriving review migration expectations from deletion tombstones. |
| 79126d74bc1585dfbe4b17581f3d89c902675d62 | Complete GDD/TDD review and consistency audit | Establish exact current snapshot | Final one-shot request that produced the passing snapshot artifact. |

## Pull-request allocation

- Unassigned
