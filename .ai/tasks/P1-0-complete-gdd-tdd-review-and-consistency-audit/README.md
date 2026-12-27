# Complete GDD/TDD review and consistency audit

## Purpose

Continue the existing GDD/TDD review from the current protected `dev` baseline. Do not merge the stale audit branch wholesale.

## Branch audit and salvage decision

The former `audit/gdd-tdd-review-completion` branch diverged from current `dev` (94 commits ahead, 100 behind), so its full tree is not safe to merge. Selective comparison found valid unique changes that were missing from current `dev`: comment-driven reading progress, its outstanding GDD response, fuel-only suffering, the 30-second disconnect expiry rule, and the area/opacity-based paint-pass cost model. These are being ported selectively. The old all-in per-turn budget and final tie-policy changes are not ported because the available user decisions leave them unresolved.

This branch is based on current Klawing `dev` at `b35c4cb751695eb4aa2cfd01897051ce77a6ff43`. Port only that behavior; continue the full review against the current documents and records.

## Completed in this branch

- [x] Mark the chapter's continuous prefix read when a new linked review comment is created.
- [x] Apply the same behavior when a reply is added to an existing linked review.
- [x] Include paragraphs and table rows in document order; ignore non-content targets until the preceding content block.
- [x] Add browser-level integration assertions for both comment and reply events.
- [x] Add behavior tests for paragraph and table-row targets.
- [x] Add an assistant response to the outstanding GDD discussion without changing the review card status.

## Remaining audit work

- [ ] Inventory every GDD/TDD card, message, lifecycle event, deletion tombstone, retired question and `ПРАВКА:` marker on the current dev snapshot.
- [ ] Reconcile every shared mechanic, parameter, formula, unit, range, authority, lifecycle, state transition, protocol field, test contract, illustration and caption.
- [x] Replace the obsolete next-shot area/opacity fatigue model with fuel-only suffering costs; resolve GDD #112.
- [x] Define the 30-second disconnect grace expiry as an interrupted match with no winner and a new-session choice; retain process-restart recovery as an infrastructure question.
- [x] Remove the stale technical-forfeit policy from TDD protocol and connection-state diagram; apply the same temporary grace to client and arbiter network loss.
- [x] Port the confirmed relative-speed contact model and per-cell repaint cost inputs without adopting the stale all-in budget or tie-policy changes.
- [x] Align TDD repaint cost and canvas scoring with the GDD: area × enemy opacity, independent color maps, neutral remainder and integer score units.
- [x] Resolve GDD #110: cost the full repaint pass by area × enemy opacity and scale the entire pass uniformly when fuel is insufficient.
- [x] Record independent per-player all-in availability while leaving same-player repeat activation unresolved.
- [ ] Apply only unambiguous corrections; preserve unresolved user decisions and review history.
- [ ] Reconcile the quality backlog so it contains only current unresolved work and implementation gaps.
- [ ] Run exact-head full CI and review the complete diff; leave the PR for user merge.

## Constraints

- GDD owns gameplay semantics and tester-facing configuration. TDD owns implementation and technical verification.
- Never rewrite append-only review records or silently change user decisions.
- Tests must verify behavior, branches, boundaries and combinations; do not add tests that merely assert the presence of literal strings in source documents.
- Preserve reading-progress identities and hashes. Changed or added content becomes unread; pure deletion or reordering of unchanged blocks does not invalidate prior reading progress.
- Keep Harness integration separate. Target `dev`; do not merge this task into `main`.
