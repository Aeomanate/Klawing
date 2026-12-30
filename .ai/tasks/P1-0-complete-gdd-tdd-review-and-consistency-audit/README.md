# Complete GDD/TDD review and consistency audit

## Original request

Complete the GDD/TDD review from the current dev baseline, reconcile shared gameplay and technical rules, preserve unresolved decisions and append-only review history, and reduce the quality backlog to current actionable work.

## Purpose

Continue the existing GDD/TDD review from the current protected `dev` baseline. Do not merge the stale audit branch wholesale.

## Branch audit and salvage decision

The former `audit/gdd-tdd-review-completion` branch diverged from current `dev` (94 commits ahead, 108 behind), so its full tree is not safe to merge. Selective comparison found valid unique changes that were missing from current `dev`: comment-driven reading progress, its outstanding GDD response, fuel-only suffering, the 30-second disconnect expiry rule, and the area/opacity-based paint-pass cost model. These are being ported selectively. The old all-in per-turn budget and final tie-policy changes are not ported because the available user decisions leave them unresolved. The old branch's only additional paths are three SVG-only edits (`central-poison-marker-color-inversion.svg`, `paint-accumulation-anchoring-and-tie-pixel-handling.svg`, `platform-expansion-when-all-in-starts.svg`); their JSON sources were unchanged, so these edits are excluded and the current JSON renderer parity check remains authoritative.

This branch is based on current Klawing `dev` at `db164c9c1b9d4bd7ffe793712cab79b7dcfb5668`. Port only validated behavior; continue the full review against the current documents and records.

## Completed in this branch

- [x] Mark the chapter's continuous prefix read when a new linked review comment is created.
- [x] Apply the same behavior when a reply is added to an existing linked review.
- [x] Include paragraphs and table rows in document order; ignore non-content targets until the preceding content block.
- [x] Add browser-level integration assertions for both comment and reply events.
- [x] Add behavior tests for paragraph and table-row targets.
- [x] Add an assistant response to the outstanding GDD discussion without changing the review card status.

## Remaining audit work

- [x] Inventory review records and document assets | GDD: 123 card files (122 active after one deletion tombstone), 259 messages, one delete event; TDD: 17 cards, 55 messages, no change events; 491 reading events; 26 retired questions; 10 active GDD issues and 5 active TDD issues; no `ПРАВКА:` markers. Assets: 44 JSON scenes, 4 Mermaid sources and 49 SVG files (44 JSON-generated outputs, 4 Graphviz state graphs, one separate infection timeline).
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
- [ ] Define disconnect grace timer semantics | Specify whether `RoundDeadline`, `TurnDeadline`, effect durations and in-flight projectile segments freeze during the 30-second disconnect pause; the grace countdown itself continues.
- [x] Clarify self-shot surface split scope | Keep body soiling tied to target opacity and current SoilingFraction; limit OppositePaintSplitFraction to surface repaint per formula (13).
- [x] Reconcile the quality backlog | Replace historical plans with the current issue inventory and implementation gaps.
- [x] Replace source-presence assertions with structural validation | Remove prose-string checks from host validators and retain parser, schema, geometry, and behavior tests.
- [x] Run exact-head full CI and review the complete diff; leave the PR for user merge. | HEAD `7fc7e254fff0359aa617e7a2fc7bfa7392fed51d`: DesignDocs CI `52560082447` and Harness target validation `52560083028` both passed; PR remains open, non-draft and mergeable for user merge.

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
| b600de5e7aae6f077d29c5f57a71e051866b4fc2 | Complete GDD/TDD review and consistency audit | Refresh Harness pin | The implementation subject exceeds the concise task-label limit; preserve the exact commit and map it to this canonical subtask. |
| 88d2a1be8547d8e9127257a56eb186f56a0ff913 | Complete GDD/TDD review and consistency audit | Audit document-dependent tests | Several late task entries could own this commit; preserve the exact SHA and bind it to the completed document-dependent test audit. |
| 8eaac747e2d24746cc34be16d86dc959b0c4e3f5 | Complete GDD/TDD review and consistency audit | Audit document-dependent tests | Preserve the exact SHA for the later implementation commit completing this audit subtask. |
| ce37c845819bfc91b7578c8b88e33484ea4c879a | Complete GDD/TDD review and consistency audit | Refresh Harness pin | Preserve the exact SHA for the task-record repair commit that records the original Harness pin refresh. |
| 4fcd788c96381294a3319fb75879063e0a91a203 | Complete GDD/TDD review and consistency audit | Escape issue-card table pipes | Preserve the exact SHA for the earlier escaped-table implementation commit; several late entries can own its subject. |
| c0264e3e77d96429ace736a04dbae76a40019712 | Complete GDD/TDD review and consistency audit | Escape issue-card table pipes | Preserve the exact SHA for the later implementation commit with the same concise task label. |
| 243feff344eb80066277da2c0d25bede52ec5cc8 | Complete GDD/TDD review and consistency audit | Remove discussion prose-location assertion | Preserve the exact SHA for the earlier browser-test change; its subject has several possible late task owners. |
| ef6b4abb36bc7fe16836077118f3a21621d1a197 | Complete GDD/TDD review and consistency audit | Escape issue-card table pipes | Preserve the exact SHA for the escaped-pipe fixture commit; the subject has multiple possible task owners. |
| 91f434d17575855dcff17866c539e268949dc41f | Complete GDD/TDD review and consistency audit | Escape issue-card table pipes | Preserve the exact SHA for the math-pipe escaping correction; its subject does not uniquely identify the canonical subtask. |
| 9f4b7e40c9aca8b2abdde243bd4ddb90d1c6beec | Complete GDD/TDD review and consistency audit | Inventory review records and document assets | Preserve the exact SHA for the review-record and asset inventory commit. |
| 084f0ed8c01a5674ba33be5517f4db2c4fa92a4a | Complete GDD/TDD review and consistency audit | Map overlength test-cleanup subjects | Preserve exact ownership for the mapping-table commit itself. |
| bfcdcaf969c54bd4514d5ec838e3430a9e161647 | Complete GDD/TDD review and consistency audit | Map overlength test-cleanup subjects | This follow-up corrected the exact historical mapping for the impact-parameter commit; keep its own SHA ownership explicit. |
| e781c2005032f0a0104fb998e231ad56c900f027 | Complete GDD/TDD review and consistency audit | Apply only unambiguous corrections; preserve unresolved user decisions and review history | Clarifies the self-shot scope as an unambiguous TDD correction; its dedicated checklist item was introduced in the same commit. |
| fe8018365533312b8b5ce27d73478e179a7757b2 | Complete GDD/TDD review and consistency audit | Inventory TDD block formulas | Records manual formula review and the paint/infection clarification; dedicated checklist entries were introduced in the same commit. |
| fdc20b1a40818b4f341f7ec3641f13c153c8e46f | Complete GDD/TDD review and consistency audit | Inventory TDD block formulas | Records the platform formula and inertia-domain audit; its detailed checklist entry was introduced in the same commit. |
| ca2cb2785b4b4d365b74f559ee1b9c3bcfdd7291 | Complete GDD/TDD review and consistency audit | Verify platform motion and area formulas | Continues the formula audit with launch and flight equations; its dedicated checklist entry was introduced in the same commit. |
| 29c281f5a2b1aa68de0f962e2b63cc92269a3be3 | Complete GDD/TDD review and consistency audit | Verify remaining numbered formula groups | Adds the final formula inventory status and confirms unreferenced numbering gaps; its checklist entry was introduced in the same commit. |
| 9526f6ddd485e192eae5828b094db84f3968d95e | Complete GDD/TDD review and consistency audit | Repair test-audit task mapping | Preserve exact ownership for the task-record mapping repair commit. |
| 85ceef2ca35ceb650619b2e4400e3f84d06e4e38 | Complete GDD/TDD review and consistency audit | Complete remaining commit mappings | Preserve exact ownership for the follow-up mapping inventory commit. |
| 2fa5cbd4304794125546f6e45460f7dac666a596 | Complete GDD/TDD review and consistency audit | Repair escaped-table task mapping | Preserve exact ownership for the additional escaped-table mapping commit. |
| b841e5fd42d5ff23ece2d3a28d551bc3b2d30fae | Complete GDD/TDD review and consistency audit | Formalize impact and suffering limits | Preserve exact ownership for the commit that formalized the known impact and suffering parameter values. |
| 40b773b5b278b2c04832d8c0b83084d33bd14ead | Complete GDD/TDD review and consistency audit | Correct audit inventories | Preserve exact ownership for the formula and asset inventory correction. |
| e0284951bbda92dcd293addc458efee024c7e4c2 | Complete GDD/TDD review and consistency audit | Separate infection diagrams | Preserve exact ownership for the state graph/timeline output separation. |
| 6c9111095cc7ea810663d317c2d4704dbb01336c | Complete GDD/TDD review and consistency audit | Repair rendered SVG asset | Preserve exact ownership for the boundary SVG repair commit. |
| 6b528c41f4f1141ae3eed5caadb108bcfb2d2a10 | Complete GDD/TDD review and consistency audit | Record figure numbering conflict | Preserve exact ownership for the duplicate figure-ID finding. |
| 26915b9ad6f01d3b8a73e79e0239775c71b4adc1 | Complete GDD/TDD review and consistency audit | Fix infection state SVG | Preserve exact ownership for the final well-formed infection state SVG. |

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


## Follow-up — complete test-contract audit (2026-12-28)

- [x] Audit document-dependent tests | Classify every test module and replace brittle document-content assumptions while preserving behavioral and structural contracts.
- [x] Remove discussion prose-location assertion | Verify closed discussion locations remain static and unlinked through DOM behavior.

### Planned changes

- `editor/tests/test_create_project.py`: replace exact starter-heading assertions with checks of generated Markdown structure and populated sections; remove the README `append-only` phrase assertion. Verify append-only persistence through actual event-write behavior already covered by review/reading tests.
- `tests/test_browser.py`: remove dependencies on the current chapter title, one named parameter key, one discussion's prose location, a fixed historical document revision, and one real glossary term. Move feature scenarios to a small synthetic document fixture where feasible; keep the real GDD/TDD run as an integration smoke test. Select tables, long keys and review targets from fixture data or DOM structure.
- `tests/test_source_citations.py`: remove the fixed S1–S34 inventory. Derive all citation and bibliography IDs from the document; require unique IDs, exactly one clickable bibliography entry per ID, a resolvable entry for every citation, and matching URLs. Permit any valid inventory size.
- `tests/validate_klawing.py`: remove the fixed Russian placeholder vocabulary. Validate required values through schema semantics (non-empty value/range and type/range compatibility where the parameter type permits it). Keep issue-heading and four-row card layout checks as document schema. Narrow issue-reference detection to explicit issue-reference contexts instead of every `#number` in prose.
- `tests/test_formula_inventory.py`: remove the fixed maximum formula number. Require every block formula to expose one positive, unique rendered number; allow intentional gaps and references whose order differs from chapter order. Keep MathML structure and accessibility checks.
- `tests/test_generated_diagrams.py`: retain JSON scene schema, renderer determinism, and actual mathematical invariants. Remove assertions tied only to specific layout coordinates, colors, primitive counts, or decorative arrangement.
- `tests/test_state_diagrams.py` and `editor/tools/render_state_diagrams.py`: remove the fixed four-source count, ASCII-content assertion, and the current `--check` path that only checks file existence and an `<svg` substring. Do not assert a Mermaid-source/SVG pair as a test contract. Keep the renderer as an authoring tool; test its parser on synthetic transitions. Validate shipped SVGs independently as XML assets when referenced by GDD/TDD.
- `tests/test_reading_progress.py`: keep the exact save-status assertion only if it remains a documented user-visible UI result; remove unrelated diagram-coordinate assertions from this reading-progress suite and retain them only if they express a genuine mathematical invariant elsewhere.
- `editor/tests/test_translation.py`: preserve tests for source/context separation, protected-token preservation, language validation and rejection of context leakage. Remove assertions tied only to prompt wording when an equivalent behavioral assertion is possible; keep exact delimiters only if they are a required model-facing protocol.
- `tests/test_issue_lifecycle.py`: retain synthetic-input parser and lifecycle behavior tests. Literal examples and expected errors are allowed here because they exercise parser input/output rather than requiring prose in canonical GDD/TDD.
- Keep behavior-focused modules unchanged unless the audit finds a specific source-content dependency: `editor/tests/test_configuration.py`, `test_markdown_source.py`, `test_project_paths.py`, `test_reading_progress.py`, `test_release_package.py`, `test_reviews.py`, `test_server_disconnects.py`, `test_table_classification.py`, `test_translation_cache_store.py`.
- Search every test, fixture and validator for retired parameters `ImpactAreaFactor`, `ImpactOpacityFactor`, `AreaFatigueFraction`, `OpacityFatigueFraction`, and `EnemyPixelPaintCostUnits`. Remove stale expectations; retain historical identifiers only where a migration/history test explicitly needs them.
- Keep the JSON-scene renderer parity check: JSON is the actual source consumed by `generate_diagrams.py`, and its `--check` compares generated SVG content against the committed output. This is a real reproducibility contract. Mermaid state SVG validation is a separate asset-integrity concern.

### Acceptance criteria

1. No test requires a particular prose phrase, chapter title, glossary term, current parameter key, fixed source-ID inventory, or historical document version to remain in GDD/TDD.
2. Tests still exercise document schema, review/reading behavior, citation integrity, MathML structure, diagram calculations, generated-asset integrity, and release packaging.
3. State-diagram tests do not claim source/output parity unless they actually render and compare semantics; SVG validity is checked independently.
4. No active test or fixture treats a retired gameplay parameter as current configuration.
5. Ruff, editor tests, host tests, document validation, browser integration, diagram checks and release-package validation pass on the exact PR head.

- [x] Escape issue-card table pipes | Preserve mathematical absolute-value notation without breaking Markdown table structure.


## Follow-up - refresh to current Harness dev (2026-12-29)

The exact-head stale-pin failure was already recorded for this PR before the update. Current Harness dev was verified as `9e2c2e8c4b70c44e03951afa6e7aa8435ef8c871`. Updated the `.harness` gitlink and both reusable-workflow callers (`.github/workflows/ci.yml` and `.github/workflows/merge-deleter.yml`) to that exact revision. The full work-context rebuild, manifest verification and exact-head CI are pending on this commit.


- [x] Refresh Harness pin | Update the gitlink and both reusable workflow callers to the exact current Harness dev revision.
- [x] Repair test-audit task mapping | Record exact ownership for the earlier document-dependent test audit commit.
- [x] Complete remaining commit mappings | Record exact SHA ownership for duplicate audit and Harness-refresh commits.
- [x] Repair escaped-table task mapping | Record exact ownership for the earlier Markdown table parser fix.


## Follow-up — claim-level parameter inventory (2026-12-29)

- [x] Inventory GDD parameter tables | Before this pass, 117 unique keys had concrete defaults, ranges, authority and lifecycle fields; every key was referenced in TDD. Three prose-only impact/suffering values are now formalized, bringing the table inventory to 120 unique keys.
- [x] Formalize impact and suffering limits | Add `ImpactMaxWindowTravelFraction=0.50`, `ContactBlotMaxFuelFraction=0.10` and `WarningTrailMaxFuelFraction=0.03` to the GDD parameter table and align the issue discussion.
- [x] Correct TDD parameter provenance | Treat `BaseShakeSpeed` as a derived reference speed; record that its exact conversion remains open, and stop claiming that `BaseStickiness` and `InertiaTransferGain` already have GDD definitions.
- [ ] Resolve missing inertia inputs | Approve defaults, ranges and authority/lifecycle for `BaseStickiness` and `InertiaTransferGain`; preserve both as unresolved.
- [x] Inventory TDD block formulas | 114 block MathML elements; 107 have unique positive equation labels, 7 are unnumbered expressions, and all formula references found by the scan resolve. This is an inventory result; semantic verification of all formulas remains open.
- [x] Verify projectile trail and scatter formulas | Audit equations (35)–(51): normalized-force bounds, monotonic spread/loss, area-preserving radius/opacity scaling, dimensionally consistent radii and uniform-disk sampling; no contradiction found.
- [x] Verify paint, layer and soiling formulas | Audit equations (52)–(68) for area aggregation, opacity weighting, inverse radial masks, layer allocation, coverage deltas, decay and quiet deadlines; no contradiction found.
- [x] Verify infection and self-shot formulas | Audit equations (69)–(78) for stage timing, bounded poison opacity, selected-fuel normalization and sequential own/enemy cleanup; clarify surface-only scope of OppositePaintSplitFraction.
- [x] Verify platform motion and area formulas | Audit equations (79)–(96), (100), (102)–(111) for units, time-step scaling, XPBD constraint signs, area preservation, cell scaling and equivalent diameter; no algebraic inconsistency found. Equations (97)–(99) and (101) remain open pending inertia inputs.
- [x] Verify painting, scoring and spin formulas | Audit numbered equations (1)–(5), (13)–(14), (17)–(34) for paint allocation, pixel ownership, score normalization, fuel limits, aim projection and signed spin; gaps (6)–(12) and (15)–(16) are absent and unreferenced.
- [x] Verify launch and continuous flight formulas | Audit equations (112)–(116) for launch-speed units, linear flight, mirror reflection, normalized directional input and analytic exponential stopping; no contradiction found.
- [x] Verify remaining numbered formula groups | Audit equations (1)–(5), (13)–(14), (17)–(34), (112)–(116); confirm numbering gaps (6)–(12) and (15)–(16) have no references.

- [ ] Define reference-speed conversion | Specify how `ImpactMaxWindowTravelFraction` and the remaining allowed path per step produce `BaseShakeSpeed`.
- [x] Inventory document figures | All 54 embedded GDD/TDD image references resolve to existing assets and have a following figure caption.
- [x] Correct audit inventories | Correct formula and asset inventories and record the remaining technical inputs.
- [x] Separate infection diagrams | Give the MMD state graph its own SVG path, preserve the authored timeline, and refresh the affected Graphviz output.
- [ ] Add an editable source for the separately authored infection timeline SVG.
- [x] Repair rendered SVG asset | Restore the regenerated boundary-state SVG as valid XML after the file transfer.

- [x] Record figure numbering conflict | Preserve the duplicate `ДП-05` finding without choosing a renumbering scheme.
- [x] Resolve duplicate GDD figure ID | Keep `ДП-05` for the 17×17 fixed grid and assign `ДП-05а` to the multiple-anchored-arcs figure.

- [x] Fix infection state SVG | Restore well-formed XML for the generated state machine after file transfer.
- [x] Repair missing historical mapping for 084f | Add exact SHA ownership for the mapping-table commit.
- [x] Repair historical task mapping | Add exact SHA ownership for the follow-up mapping-table correction commit.


## Follow-up - refresh after consumer dev integration (2026-12-29)

The consumer dev refresh merged as Klawing PR #35. Its merge also made the exact current main commit reachable from dev. The dev-push stale-PR scan then published a failing `Harness freshness` status on this PR's unchanged head before any feature-branch pin changes. Current Klawing dev is `2b657380fe2d24c6223de990f31abde164c9e8db`; current Harness dev is `8dd8dc8b077d4ccf2518227273c9a6b86dd3cb19`. The branch still carries the prior Harness revision in its gitlink and both reusable-workflow callers.

- [x] Record post-refresh freshness failure | Capture the stale result after PR #35 merged and verify the exact current revisions.
- [x] Merge current dev into PR branch | Merge commit `ecea316a5d5b957151620156937987f251e2555d` retains current Klawing dev `2b657380fe2d24c6223de990f31abde164c9e8db` as its first parent.
- [x] Refresh Harness gitlink and callers | Set `.harness`, `ci.yml` and `merge-deleter.yml` to exact Harness dev `674eaaf28024fc4d682797d9f7b3562a408fd33c`.
- [ ] Rebuild and reread exact work context | Verify target/base/Harness revisions, package hashes and paired instructions.
- [ ] Pass full validation and review | Resolve actionable findings and validate the exact PR head before merge.

## Follow-up — approved diagram and formula corrections (2026-12-29)

The approved review correction pass closes three remaining review gaps while preserving all unresolved gameplay decisions.

### Scope, dependencies and acceptance

- Restore five numeric diagram invariants through normalized scene geometry: All-In remaining area (60%), opacity-weighted four-layer contamination (40% contribution and its geometric mask share), capture-band partition (10% / 8% / 82%), paint transfer (35% / 40% to 40% / 35%), and eight flight droplets split evenly across force cases.
- Number the seven standalone TDD formulas currently lacking labels with (6)–(12). Strengthen the rendered MathML inventory so every block formula has one unique number. Keep (15)–(16) intentionally unassigned.
- Add an editable JSON scene for the infection timeline and generate its existing SVG from that source. Keep the Mermaid state parser and SVG XML checks independent.
- Update the test index and quality backlog to reflect the authoritative source and validation coverage.
- Preserve open gameplay decisions, review-card statuses, append-only records and reading-progress identities.

Dependencies: canonical GDD/TDD sources, the existing JSON scene renderer, the host-project test suite, and the current Harness pin already present on this branch.

Acceptance: all five geometry invariants pass without assertions on diagram prose, literal labels, colours or fixed coordinates; all TDD block formulas are numbered uniquely with only the documented (15)–(16) gaps; the infection timeline SVG is reproducible from its JSON scene; full DesignDocs validation and Harness consumer validation pass on the final PR head.

### Implementation subtasks

- [x] Add approved correction plan | Record the scoped follow-up, dependencies and acceptance criteria before implementation.
- [x] Restore numeric diagram invariants | Test the five documented quantities from normalized scene geometry.
- [x] Number standalone TDD formulas | Assign (6)–(12) to the seven existing unnumbered blocks.
- [x] Strengthen formula inventory coverage | Require every block formula to have a unique number and preserve only intentional gaps.
- [x] Add editable infection timeline source | Generate infection-state.svg from a committed JSON scene.
- [x] Update validation documentation | Refresh the test index and current quality-backlog inventory.
- [x] Run complete validation and prepare PR | Targeted, full DesignDocs and Harness consumer validation passed on the completed correction head.

## Follow-up — final claim-level audit and confirmed match-tie decision (2026-12-30)

### Severity and priority

- **Severity: Substantial.** The audit reconciles authoritative GDD/TDD gameplay and technical contracts, including the match-ending rule for equal canvas scores.
- **Priority: P1.** A complete and internally consistent document contract is a prerequisite for dependent implementation work and user review.

### Request, scope and constraints

Complete the remaining claim-level GDD/TDD audit on this PR's exact current development baseline. Preserve user decisions and append-only review history. Apply the already-confirmed match-tie decision from the user's 2026-12-20 review message: exact equality ends in a draw and earns a rare achievement. The current documents still expose `ExtraRounds` as a configurable alternative, so reconcile that stale contract.

Scope:
- Review the remaining active GDD/TDD questions and their linked review records, related formulas, parameter definitions, units, ranges, authority/lifecycle, state transitions, protocol fields, verification statements, illustrations and captions.
- Apply only corrections supported by explicit user decisions or unambiguous cross-document evidence.
- Retire GDD #58 after documenting the fixed draw rule, exact integer-score comparison and rare draw achievement. Preserve the review card and message records unchanged.
- Refresh the quality backlog's current-state section from the exact source tree, including the latest TOI and poison-transfer work and the remaining implementation gaps.
- Version the paired GDD/TDD release and add its concise changelog entry.
- Refresh the PR body after exact-head validation, preserving the full original scope and current handoff.

Constraints:
- GDD owns gameplay semantics and tester-facing configuration; TDD owns technical algorithms and verification.
- Exact score equality uses authoritative integer `ScoreUnits`; display percentages and floating-point tolerances do not decide a draw.
- Keep unresolved questions #17, #61, #93, #103, #106–#109, #113 and TDD #80–#83, #114 open unless the source contains a later explicit user decision.
- Do not change review-card statuses, rewrite append-only records, invent missing gameplay rules, or claim runtime behavior before a runtime implementation exists.
- Keep PR #36's five-window implementation scope independent and untouched.

### Dependencies

- Exact PR head and current target base.
- Current paired Harness/target work-context package and mandatory instruction sets.
- Canonical GDD/TDD, review-card/message/event records, retired-question registry, quality backlog, project manifest, changelog and diagram sources.
- DesignDocs build/validation, diagram reproducibility, editor/host tests, browser integration and Harness consumer validation.

### Acceptance criteria

- Every remaining active issue and cross-document contract is classified as confirmed, unresolved user decision, or future implementation/runtime dependency.
- GDD/TDD use one fixed draw rule: compare exact integer `ScoreUnits`; equal scores end the match with no winner or crown; a rare draw achievement is documented; `ExtraRounds` and its configuration fields are removed.
- GDD #58 is moved to the retired-question registry with its user-confirmed replacement; review records remain byte-for-byte unchanged.
- The backlog's current-state section accurately lists 9 active GDD questions, 5 active TDD questions and the remaining documented implementation gaps.
- GDD/TDD/project metadata, README release label, changelog index and release note agree on the new paired revision.
- All local document links and illustration references resolve; every JSON scene has a reproducible referenced SVG; diagram geometry and captions remain semantically aligned.
- Focused and full exact-head validation pass; PR description reports current evidence and semantic overlap review.

### Implementation subtasks

- [ ] Audit remaining open questions and linked review records | Classify all 14 active questions and preserve user-owned decisions.
- [ ] Reconcile confirmed match-tie decision | Remove ExtraRounds configuration, document exact Draw and rare achievement, retire GDD #58.
- [ ] Complete cross-document contract audit | Verify formulas, parameters, units, ranges, state transitions, protocols, tests and illustrations.
- [ ] Refresh current quality backlog | Recount active questions and update latest TOI, poison and runtime gaps.
- [ ] Version the paired document release | Update project/document metadata, README, changelog and release index.
- [ ] Run focused and full validation | Fix actionable findings and repeat checks on each new exact head.
- [ ] Refresh PR description and handoff | Record exact-head evidence, remaining decisions and overlap review.

### Additional review-card reconciliation — visual and document-order requests (2026-12-30)

The remaining user messages on this review branch include specific visual and document-structure requests. They are part of this audit and must be classified against the current source before the PR handoff.

Confirmed in-scope corrections:
- Keep match-start and first-player selection in the early round/gameplay chapter; remove the duplicated gameplay/configuration paragraph from the final development chapter.
- Constrain document illustrations to content-proportional dimensions; keep their aspect ratio and prevent small figures from expanding to viewport size.
- Require explicit legends or callouts for every meaningful colour, symbol, arrow and stage in a schematic.
- Rework the central-window mockup into a recognizable UI composition, the confirmed-shot diagram into four real presentation stages, and the All-In liquid diagram to distinguish remaining reserve, desaturated volume and selected shot.
- Depict fuel as a gently moving liquid surface; reserve bubbling for infection on the character and allow it on poisoned surfaces alongside colour inversion.
- Add the generated third character-icon concept as a clearly marked candidate. Keep final icon approval pending user selection.
- Inspect all remaining illustrations and captions; retain only claims supported by the canonical mechanics.

Deferred or unresolved items:
- The spatial split of contact paint between platform and territory, including the absence of a continuous trail beneath the platform, has no complete canonical distribution rule. The misleading earlier figure is absent from the current GDD; do not invent a replacement until the rule is specified.
- The complete interactive parameter-to-scene visualization core is a separate P2 task.
- The full achievement catalogue is a separate P3 polish task; the rare draw achievement remains one candidate entry.
- The final mascot/icon selection remains pending user review of the generated candidate.

Additional acceptance criteria:
- The final development chapter contains only development, testing and tool concerns; core match-start rules are located in the early gameplay chapter.
- The central-window, shot-presentation and All-In figures visibly communicate the mechanics named by their captions.
- Poison and fuel visuals follow the user's distinction between wave-like liquid and bubbling infection.
- Every figure has a useful caption and no unexplained visual encoding.
- Deferred tasks are captured as canonical task records in this PR, with implementation left for their own task branches.

Additional subtasks:
- [ ] Reconcile visual review requests | Fix confirmed figure, sizing, legend and visual-language defects.
- [ ] Remove late gameplay duplication | Keep match-start and tester configuration claims in their owning early sections.
- [ ] Capture deferred design work | Add separate P2 interactive-scene and P3 achievement-catalogue task records.
- [ ] Verify all remaining illustrations | Review scene source, generated SVG, caption and adjacent mechanics.
