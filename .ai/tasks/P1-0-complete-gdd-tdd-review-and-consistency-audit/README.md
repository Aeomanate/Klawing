# Complete GDD/TDD review and consistency audit

## Original request

Complete the GDD/TDD review from the current dev baseline, reconcile shared gameplay and technical rules, preserve unresolved decisions and append-only review history, and reduce the quality backlog to current actionable work.

## Purpose

Continue the existing GDD/TDD review from the current protected `dev` baseline. Do not merge the stale audit branch wholesale.

## Branch audit and salvage decision

The former `audit/gdd-tdd-review-completion` branch diverged from current `dev` (94 commits ahead, 108 behind), so its full tree is not safe to merge. Selective comparison found valid unique changes that were missing from current `dev`: comment-driven reading progress, its outstanding GDD response, fuel-only suffering, the 30-second disconnect expiry rule, and the area/opacity-based paint-pass cost model. These are being ported selectively. The old all-in per-turn budget and final tie-policy changes are not ported because the available user decisions leave them unresolved.

This branch is based on current Klawing `dev` at `db164c9c1b9d4bd7ffe793712cab79b7dcfb5668`. Port only validated behavior; continue the full review against the current documents and records.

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
- [x] Audit unique content from the divergent branch | Preserve current reading-progress behavior and its response; exclude stale All-In budget, stale tie-policy edits, obsolete workflow triggers, and superseded prose/tests. The editor implementation matches current dev; review history paths are preserved.
- [ ] Apply only unambiguous corrections; preserve unresolved user decisions and review history.
- [x] Reconcile the quality backlog | Replace historical plans with the current issue inventory and implementation gaps.
- [x] Replace source-presence assertions with structural validation | Remove prose-string checks from host validators and retain parser, schema, geometry, and behavior tests.
- [ ] Run exact-head full CI and review the complete diff; leave the PR for user merge.

## Constraints

- GDD owns gameplay semantics and tester-facing configuration. TDD owns implementation and technical verification.
- Never rewrite append-only review records or silently change user decisions.
- Tests must verify behavior, branches, boundaries and combinations; do not add tests that merely assert the presence of literal strings in source documents.
- Preserve reading-progress identities and hashes. Changed or added content becomes unread; pure deletion or reordering of unchanged blocks does not invalidate prior reading progress.
- Keep Harness integration separate. Target `dev`; do not merge this task into `main`.

## Follow-up — refresh after Harness PR #32 merged (2026-12-28)

Harness pin refresh PR #32 merged into Klawing dev as db164c9c1b9d4bd7ffe793712cab79b7dcfb5668; the current consumer gitlink and both reusable-workflow callers now resolve to Harness dev d70782c63dd1fcb6c570db2f89af4810795b99f5. The post-merge stale-PR scan run 52286553340 published a failed freshness check for this PR's exact head 9bcc6a327c81a833dcf1dac5f9de2781a9b6f4f2; the failure was observed before refreshing this branch. The Harness comparison from 65243f0 to d70782c was already reviewed: 21 commits, task-record-only changes, no new shared instructions or workflows.

- [x] Refresh PR31 after dev pin update | Record the post-merge stale scan and exact current Harness revision before merging current dev into this feature branch.
- [x] Prepare current-dev refresh merge | Add a merge subtask before bringing the exact current dev head into this feature branch.
- [x] Align the legacy TDD all-in block with GDD #109 and #110 | Remove the stale EnemyPixelPaintCostUnits reference and old unresolved #110 wording; preserve same-player reactivation as unresolved.
- [x] Restore generated diagram source parity | Revert SVG-only edits to the current JSON-generated output or update JSON sources and regenerate; never keep hand-edited generated SVGs.
- [x] Correct the GDD suffering glossary | State that suffering reduces available fuel, not the next shot's area or opacity.
- [x] Align TDD all-in and diagram sources | Reconcile the legacy all-in block and restore both generated SVGs to their JSON source.
- [x] Remove obsolete per-pixel paint price parameter | Delete EnemyPixelPaintCostUnits from GDD; retain full-pass area-opacity cost.
- [x] Remove orphaned media and scene sources | Delete three unused diagram pairs after validating package references.
- [x] Plan orphaned asset cleanup | Record the six source/output paths and the release-package invariant.
- [ ] Reconcile the quality backlog and complete the exact-head audit | Recount records and preserve only current unresolved questions and implementation gaps.
- [x] Remove obsolete text-presence tests and replace formula checks with structural MathML validation | Drop tests tied to removed mechanics and deleted diagrams; retain rendered formula structure and numbering checks.
- [x] Support both accessible MathML render variants in formula inventory tests | Validate semantic annotations when present and accessible labels for direct MathML output.
- [x] Fix formula-test import ordering | Keep Ruff validation clean after the structural test rewrite.
- [x] Remove obsolete source-presence tests | Use structural formula validation instead of checking document strings.
- [x] Validate rendered MathML variants | Support semantic and accessible-label render paths.
- [x] Map overlength test-cleanup subjects | Preserve original commit subjects with exact SHA ownership.
- [x] Read equation numbers from MathML structure | Support accessible labels and semantic equation-number nodes.
- [x] Correct equation-number label parsing | Use the rendered label's actual parenthesized number.


## Historical commit mappings

| Commit SHA | Original task | Subtask label | Reason |
|---|---|---|---|
| 7a598e856c44a6aa68bf1d38e8b81c0870c1ad6f | Complete GDD/TDD review and consistency audit | Align TDD all-in and diagram sources | The implementation subject used a combined overlength label; this exact mapping binds it to the concise canonical subtask without rewriting history. |
| 5bd60e6b702b4e94a36d1eb5ba53f2beb4f25888 | Complete GDD/TDD review and consistency audit | Remove obsolete source-presence tests | The original subject exceeded the task-label word limit; preserve it and map to this concise canonical subtask. |
| 0019c7a6bab827b75ed05ad5ec6415da7bbcaf49 | Complete GDD/TDD review and consistency audit | Validate rendered MathML variants | The original subject exceeded the task-label word limit; preserve it and map to this concise canonical subtask. |
| 7236609ab931113017f234e0d4065c476db2b029 | Complete GDD/TDD review and consistency audit | Retire resolved GDD issues 110 and 112 | Preserve the exact commit and bind it to the matching task entry; no history rewrite. |

- [x] Repair source-alignment task mapping | Record the exact SHA mapping for the source-alignment implementation commit.

- [x] Consolidate reviewed audit changes | Port validated docs, tests, and editor behavior.

- [x] Combine MathML number checks | Satisfy Ruff without changing the formula test behavior.

- [x] Find nested equation-number nodes | Detect rendered equation numbers across nested MathML rows.

- [x] Correct nested equation-number regex | Match actual MathML parenthesis labels.

- [x] Remove remaining documentation-presence assertions | Keep automated tests focused on behavior and scene geometry.

- [x] Allow intentional equation-number gaps | Validate unique ordered labels without requiring obsolete contiguous numbering.

- [x] Add original request task metadata | Satisfy Harness task ownership validation for this task record.

- [x] Allow formula references outside chapter order | Validate uniqueness and range without imposing document order.

- [x] Replace formula presence checks with structural validation | Parse rendered MathML labels instead of searching for literal equation numbers.

- [x] Correct MathML label parsing in validator | Match the rendered equation-number format.

- [x] Clarify paint-pass step bound | Replace the malformed prose expansion of the step-count expression.

- [x] Clarify repaint split prose | Avoid inline standalone equations where the document validator requires display formulas.

- [x] Keep paint split equations in prose | Avoid standalone inline MathML for the coefficient rule.

- [x] Retire resolved GDD issues 110 and 112 | Keep the decisions in canonical mechanics, move history to the retired registry, and remove obsolete issue cards from source.
- [x] Resolve stale All-In shortage policy wording | State the accepted uniform scaling rule and area-opacity cost basis.

- [x] Correct retired blot-sizing parameter reference | Remove obsolete `ImpactAreaFactor` and stale `RadialFalloffExponent` from the historical replacement list.


- [x] Align issue retirement task mapping | Match the exact commit subtask label to its owning task entry.

- [x] Clarify retired replacement references | Include the current pixel-ownership and full-pass fuel-cost contracts.

- [x] Fix validator and diagram-test import formatting | Apply Ruff's required separation after future imports.
