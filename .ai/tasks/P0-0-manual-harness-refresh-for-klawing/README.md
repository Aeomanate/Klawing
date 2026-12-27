# Manual Harness refresh in Klawing

## Original request

> The idea of auto-updating the harness on client is in blocking pr before the agent working on it updated its own context with new harness logic. Ensure the harness repo instructs to do exactly this. We don't need auto-silent harness updates. You must bump into the pr check fail before you manually update the harness on dev and all based on dev prs. It's a strict requirement to be updated with latest harness.

## Severity

Substantial

## Priority

P0 — Klawing's current consumer integration still uses the previous stable-channel and automatic pin-update model. This blocks further repository work until every consumer entry point is aligned with the current Harness dev contract.

## Context and constraints

- Harness PR #155 is merged into Harness `dev`; current exact commit at task creation: `98b237622adcbcc18bc0308b62c8c94314332818`.
- Harness PR #160 later advanced `dev` to `a8f672eef2e48a9d5a87f730699117a2b10efb96`; Klawing PR #6 was an obsolete automatic stable-pin PR and was closed, with its branch removed by merge-deleter.
- Klawing PR #4 integrated the previous model: `.harness` at stable `99437a1`, reusable callers at `@stable`, automatic pin maintenance and `workflow_dispatch`.
- Harness now requires an exact current-dev SHA in the submodule and every reusable-workflow caller. A local consumer freshness gate must fail before the reusable workflow executes when any pin is stale.
- No silent or automatic pin updates, generated pin-update PRs, mutable channel refs, or workflow dispatch.
- Keep the daily schedule and `dev` push for stale-PR scanning only. Do not run post-merge repository validation on protected long-lived branches.
- Preserve Klawing's `main <- dev <- feature` routing, owner-controlled release promotion, target snapshot procedure, DesignDocs validation, and merge-deleter behavior.
- At task start, Klawing had no open PRs. Recheck before updating any PR based on `dev`; every such PR must receive the same manual exact-SHA refresh and rebuilt work context.

## Scope

Update the existing consumer integration in Klawing to the current Harness manual-refresh contract. Do not change DesignDocs behavior, project rules, GDD/TDD content, or unrelated branch-cleanup/backlog work.

## Acceptance criteria

- `.harness` is a direct Git submodule pinned to the exact current Harness `dev` commit.
- Every Harness reusable-workflow caller uses that same full commit SHA.
- A local preflight job checks the committed gitlink and every caller ref against live Harness `dev` before invoking the reusable workflow; stale or malformed pins fail closed.
- The reusable workflow independently verifies its selected workflow SHA, consumer gitlink, and current Harness `dev`.
- No mutable `@stable`, automatic pin updater, generated pin-update PR, `workflow_dispatch`, `actions: write`, or `pull-requests: write`.
- Daily schedule and `dev` pushes still invoke scan-only stale-PR notification; `main` pushes do not run validation.
- A Harness `dev` advance makes stale consumer PRs fail until the agent manually updates the submodule and all callers, then rebuilds and rereads the work context.
- Existing target snapshot and DesignDocs workflows remain unchanged and pass their exact-head validation.
- The final PR targets `dev`; full validation passes before merge.

## Subtasks

- [x] Capture task scope | Preserve the manual-refresh requirement and exact current-dev contract.
- [x] Inspect canonical integration example | Read Harness dev guide, target caller example, and current Klawing workflows.
- [x] Pin Harness submodule to current dev | Update `.harness` to the exact current Harness dev SHA.
- [x] Pin all reusable callers | Use the same full SHA in CI and merge-deleter callers.
- [x] Add local freshness gate | Fail before reusable workflow on stale gitlink or caller refs.
- [x] Remove automatic pin maintenance | Remove mutable refs, updater inputs, dispatch and write permissions.
- [x] Preserve scan-only triggers | Keep schedule and dev-push stale scans without post-merge validation.
- [x] Verify stale-pin failure | Confirm stale gitlink and stale caller each block PR validation.
- [x] Verify current-pin success | PR #7 head b775c9e passes the local gitlink/caller gate and reusable workflow; both pin a26bd4a4d561f9968d62a5e0182214a5556d106c.
- [x] Recheck after Harness dev advances | Confirm the existing consumer PR fails on the new current-dev SHA before manual refresh.
- [x] Recheck after latest Harness dev advance | PR head 25c108c failed on stale Harness pins before the manual refresh.
- [x] Repin after latest Harness dev advance | .harness, ci.yml and merge-deleter.yml now all pin 94f752f870cbc62f8422d17854b2b029f92948e1.
- [x] Refresh open dev PRs | PR #7 is the only open Klawing PR targeting dev; its exact-head Harness workflow rebuilt the work context successfully.
- [x] Inspect required status checks | Initial inspection found no required check; the owner later configured and we verified Harness freshness for both main and dev.
- [x] Repin after #162 and #165 | Updated the gitlink and both callers to current Harness dev; later advances are recorded below.
- [ ] Verify required status checks | Confirm branch protection requires the intended freshness and validation checks.
- [ ] Review and merge to dev | Merge only after all required validation and ownership checks pass.
- [x] Verify latest Harness dev after release merges | The exact PR-head gate failed on the stale gitlink and reported current Harness dev.

## PR allocation

- Title: `P0 - Manual Harness refresh in Klawing`
- Branch: `P0-0-manual-harness-refresh-for-klawing`
- Base: `dev`
- PR: [#7](https://github.com/Aeomanate/Klawing/pull/7)
- Ready for review after the stale-pin failure was observed; exact-head full validation must pass before merge.


## Follow-up finding — Harness dev advanced after the consumer refresh

Harness PR #163 merged the exact-workflow-source checkout fix to dev. Klawing PR #7 first failed its freshness check at head `25c108c` while the `.harness` gitlink still referenced `a8f672eef2e48a9d5a87f730699117a2b10efb96`.

The manual refresh then moved the gitlink and both reusable-workflow callers to current Harness dev `a26bd4a4d561f9968d62a5e0182214a5556d106c`. The exact PR head `b775c9e` passed the local pin check and reusable workflow, including work-context generation. Full validation remains pending the owner-controlled Ready for review transition.


## Merge gate finding — verified 2026-12-27

The active `MainProtect` ruleset targets `~DEFAULT_BRANCH` and `refs/heads/dev`, and requires the exact `Harness freshness` status check (integration ID 15368). The rule is active and applies to both `main` and `dev`. No additional owner action is pending for this check.


## Follow-up finding — Harness release-note PRs advanced dev again

Harness PRs #162 and #165 have both merged. Current Harness `dev` is now `c7d15abc3cee4a905927ead3d385c970916a27ed`, while this consumer PR still pins `a26bd4a4d561f9968d62a5e0182214a5556d106c` in the submodule and reusable-workflow callers.

The earlier successful PR run #51987076351 validated the previous Harness revision only; it is not evidence for the current pin. The exact PR-head gate was rerun without changing the pin and failed closed, reporting the current Harness SHA. The changed Harness release/instruction files were reviewed. The gitlink and both reusable-workflow callers now pin the same current Harness dev commit; rebuild and verify the exact-head work context before resuming implementation.


## Follow-up — refresh consumer dev before feature PRs (2026-12-27)

Harness PRs #181 and #182 were merged to Harness `dev`. Stable promotion PR #183 published `1.21.0` with exactly those two PRs; the earlier missing `1.20.0` release was also backfilled for its own batch. PR #184 synchronized the stable main tree back into Harness dev. The current exact Harness dev commit is `94f752f870cbc62f8422d17854b2b029f92948e1`.

At the start of this follow-up, Klawing `dev` still carried the old `.harness` gitlink `99437a13ec6046c48aa43e0e3ce3cb8d016bca62` and the `@stable`/automatic-pin caller. PR #7 was deliberately left stale at `c7d15abc3cee4a905927ead3d385c970916a27ed` until the focused dev refresh merged and its failing `Harness freshness` check was observed; that gate has now been satisfied.

The current consumer caller is `.github/workflows/ci.yml`; it pins the reusable `consumer-ci.yml` workflow. The merge-deleter caller is `.github/workflows/merge-deleter.yml`. Both callers and the `.harness` gitlink must use the same full Harness dev SHA. The caller configures the exact `main` → `dev` synchronization exemption so the later stable-to-dev sync remains validated without weakening ordinary feature PR checks.

### Subtasks

- [x] Verify active MainProtect requirement | `Harness freshness` is required for both `main` and `dev`.
- [x] Prepare focused consumer-dev refresh | Pin the gitlink and both reusable callers to `94f752f870cbc62f8422d17854b2b029f92948e1`; remove mutable refs and automatic pin mutation.
- [x] Open consumer-dev refresh PR | PR #25 targets `dev` and remains separate from the stale feature PR #7.
- [x] Preserve stale-PR scanning | Keep the daily schedule and dev push; exclude main pushes and keep scan-only behavior.
- [x] Configure exact synchronization refs | Exempt only the exact same-repository `main` → `dev` sync PR from commit-subject validation.
- [x] Record exact commit mapping | Preserve the implementation commit created before its task record could be committed first.
- [x] Verify PR #25 full validation against the final Harness dev pin; merge only after every required check passes | Exact-head Harness CI and full DesignDocs validation passed; merged as `8322c6d5e68ba7774a0c3aa49d7ec6756f13166a`.
- [x] Observe PR #7 fail `Harness freshness` against the refreshed dev context | Check run `161033379466` failed on old head `a5df877`; it reported base `8322c6d5` and Harness dev `94f752f`.
- [x] Only after that failure, update PR #7's gitlink and all callers to `94f752f870cbc62f8422d17854b2b029f92948e1` | Merged the current dev tree into the feature branch, preserving its history.
- [ ] Rebuild PR #7's exact work-context package; verify target head/base, Harness workflow SHA, current Harness dev SHA and committed gitlink.
- [x] Reread both repositories' root indexes and every changed Harness instruction, workflow, template and script before resuming PR #7 implementation | Completed the mandatory Harness and target reading sets, including the release publisher, consumer workflow and stale-PR notifier.
- [ ] Run full validation on PR #7 and merge only after all required checks pass.


## PR allocation — consumer dev refresh

- Title: `P0 - Refresh Klawing dev to current Harness`
- Branch: `P0-0-manual-harness-dev-refresh`
- Base: `dev`
- PR: [#25](https://github.com/Aeomanate/Klawing/pull/25)
- Merged to `dev` in commit `8322c6d5e68ba7774a0c3aa49d7ec6756f13166a`; exact-head validation passed.


## Historical commit mappings

| Commit SHA | Original task | Subtask label | Reason |
|---|---|---|---|
| f82e1151c9bc7a2ca35eeb0250ce9d7603d95336 | Manual Harness refresh in Klawing | Prepare focused consumer-dev refresh | The task record was introduced with the grouped pin and workflow commit; preserve exact ownership without rewriting history. |


| 72fef68b2e47b37ecbe26dc87dc46e148370e215 | Manual Harness refresh in Klawing | Open consumer-dev refresh PR | Records the PR allocation before later follow-up subtasks were added; preserve exact ownership without rewriting history. |

## Follow-up — Harness advanced during PR #25 validation (2026-12-27)

After PR #25 was marked Ready with pin `bdbac5f`, Harness PR #185 advanced `dev` to `4467e9c`; the required `Harness freshness` check correctly failed. I reread the changed release-flow documentation and publisher logic, verified PR #186's immutable-tag collision fix, and confirmed there are no further open Harness PRs to `dev`.

Harness PR #186 is merged. The current exact Harness `dev` SHA is `94f752f870cbc62f8422d17854b2b029f92948e1`. Publisher run `52107460474` succeeded: it published `1.21.1-dev` for PR #185 and `1.21.2-dev` for PR #186, converted all 78 existing release descriptions to v3, and preserved the checked immutable tag targets. The consumer pin and both callers were refreshed to this final SHA; no further Harness code changes are pending.

### Follow-up subtasks

- [x] Refresh dev pin after Harness advances | Update the `.harness` gitlink and both reusable workflow refs to `94f752f870cbc62f8422d17854b2b029f92948e1` after the stale-pin failure.
- [x] Read changed Harness release-flow files | Verify PR #185 and PR #186 changes in the README, task record, publisher and lifecycle tests.
- [x] Map prior task-record commit | Add exact SHA ownership after later subtasks made its late-task inference ambiguous.
- [x] Verify Harness publisher completion | Run `52107460474` succeeded; both dev releases exist, all 78 release descriptions are v3, and checked tag refs are unchanged.
- [x] Verify PR #25 exact-head full checks and merge it | PR #25 merged as `8322c6d5e68ba7774a0c3aa49d7ec6756f13166a`.
- [x] Observe PR #7 fail `Harness freshness` against the newly refreshed dev context before updating PR #7 | The failure was recorded before the pin refresh.



## Follow-up — PR #7 stale failure and exact-dev branch refresh (2026-12-27)

After PR #25 merged, the current Klawing `dev` base became `8322c6d5e68ba7774a0c3aa49d7ec6756f13166a`; the current Harness `dev` remained `94f752f870cbc62f8422d17854b2b029f92948e1`. PR #7's old head `a5df877dd036d83cc716fc4fa025e1be675f3659` received the expected required `Harness freshness` failure (check run `161033379466`) before any pin change. Its summary identified the new consumer base and current Harness SHA.

The dev-push scanner created the failing check, then its optional issue-comment request returned 403 `Resource not accessible by integration` despite `issues: write` being present in both the caller and reusable job. The check run is authoritative and required by Klawing `MainProtect`; no PAT or broader token permission was introduced. The failure was also recorded manually on PR #7.

Klawing `MainProtect` (ruleset `30493016`) requires `Harness freshness` for `main` and `dev`. Harness `MainProtect` (ruleset `29922125`) requires `validate` for both branches. Bot-generated stable-pin PR #24 was closed as superseded by manual exact-dev PR #25; no automatic pin update was merged.

The PR #7 branch had 16 commits ahead and 7 behind. Every unique commit was inspected: all touched only the task record, `.github/workflows/ci.yml`, `.github/workflows/merge-deleter.yml`, or the `.harness` gitlink. The current dev tree already contains the local freshness gate and scan-only behavior; the remaining implementation differences were the stale Harness SHA and missing exact synchronization inputs. Merging current dev into PR #7 preserves all 16 commits and incorporates the current workflow callers, pin and task history; no product or GDD/TDD content is being discarded.

The feature branch now uses the current dev versions of `ci.yml`, `merge-deleter.yml` and the `.harness` gitlink. The exact-head work-context package and full PR validation remain pending.

### PR #7 refresh subtasks

- [x] Merge current dev into manual refresh branch | Preserve the 16 unique PR commits and incorporate the focused PR #25 refresh.
- [x] Refresh PR #7 pin and callers after observed failure | The gitlink and both reusable-workflow callers now use `94f752f870cbc62f8422d17854b2b029f92948e1`.
- [x] Audit unique PR #7 content | All 16 commits and four changed paths were inspected; the final implementation is already represented in current dev.
- [x] Verify branch protection | Klawing requires `Harness freshness`; Harness requires `validate` on both protected branches.
- [x] Close obsolete bot stable-pin PR #24 | Closed as superseded by manual current-dev PR #25.
- [ ] Rebuild the exact PR #7 work-context package and verify target head/base, Harness workflow SHA, current Harness dev SHA and committed gitlink.
- [ ] Read the generated package `INDEX.md` and `manifest.json` first; compare the task plan and implementation against the refreshed context.
- [ ] Run exact-head full validation and merge PR #7 only if every required check passes.


## Follow-up — PR #7 stale again after PR #26 merged (2026-12-27)

Klawing PR #26 merged to `dev` as `e8b3afcec207527a410ac08c3ae4d2330f71997f`. The dev-push scan run `52116690851` published the required `Harness freshness` failure (check run `161152014669`) on exact PR #7 head `4a1a878758f39c3f90e3880ae5c255fceababd8d`. The check reports current consumer base `e8b3afc` and current Harness `dev` `b52ae33823a6a4c2e62618824bb763951773a5eb`; this failure was observed before any PR #7 pin change.

Harness advanced from `570d213a` to `b52ae338` by two commits with zero changed files. No new Harness instructions, workflows, scripts or templates were introduced after the context used for PR #26. PR #7 still pins `94f752f` in its gitlink and both callers. The next steps are to refresh that exact pin, rebuild and verify the work-context package, then compare every unique PR commit against the new `dev` tree before deciding whether any useful implementation remains.

### PR #7 second refresh subtasks

- [x] Record PR #7 stale failure | Check run `161152014669` failed on exact old head `4a1a8787` after PR #26 merged.
- [ ] Refresh PR #7 pin and callers | Update the gitlink and both reusable-workflow callers to exact Harness `dev` `b52ae33823a6a4c2e62618824bb763951773a5eb`.
- [ ] Rebuild exact PR #7 work context | Verify target head/base, workflow SHA, current Harness SHA, gitlink and all manifest checksums.
- [ ] Reread package indexes and changed instructions | Read package `INDEX.md` and `manifest.json` first; no Harness instruction paths changed since `570d213a`.
- [ ] Reassess unique PR #7 content against current dev | Verify every unique commit and path is still useful, not obsolete or already superseded by PR #26.
- [ ] Validate and merge or retire PR #7 | Merge only if meaningful work remains and exact-head checks pass; otherwise close as superseded after proving no useful unique content remains.


## Follow-up — PR #7 failed freshness after PR #26 merged (2026-12-27)

PR #26 merged to Klawing `dev` as `e8b3afcec207527a410ac08c3ae4d2330f71997f`. The dev-push scan run `52116690851` published required `Harness freshness` failure `161152014669` on PR #7's exact head `4a1a878758f39c3f90e3880ae5c255fceababd8d`; the check reports current consumer base `e8b3afc` and Harness `dev` `b52ae33823a6a4c2e62618824bb763951773a5eb`. The failure was observed before any PR #7 change.

Harness advanced from `570d213a` to `b52ae338` by two commits with zero changed files. No new Harness instructions, workflows, scripts or templates were introduced. The PR #7 branch still pins `94f752f` in its gitlink and both callers. A preliminary branch comparison shows 18 commits ahead and 12 behind current dev, with only the task record in the net file diff; the full unique-commit history still requires inspection after context refresh.

### Unique-content audit method

Before deciding whether to merge or retire PR #7:

1. Enumerate every commit reachable from the PR head but not from current `dev`; inspect each commit's complete changed-file list and patch, not only the net PR diff.
2. Compare the branch's final tree against current `dev` and identify any file that remains different after the current base is included.
3. For every unique change, classify it as still-needed implementation, superseded implementation, historical task evidence, or obsolete/conflicting state. A commit being unique by SHA is not proof that its content is still useful.
4. Preserve useful historical task evidence in the current `dev` task record before closing the PR. Do not preserve stale pin values, outdated branch counts, or completed checklist states as current facts.
5. Close PR #7 as superseded only if every implementation change is already represented in current `dev` and all remaining task-history facts have been reconciled.

### PR #7 post-merge refresh subtasks

- [x] Record PR #7 post-merge failure | Check run `161152014669` failed on exact old head `4a1a8787` after PR #26 merged.
- [x] Refresh PR #7 pin and callers | Updated gitlink and both reusable-workflow callers to exact Harness `dev` `b52ae33823a6a4c2e62618824bb763951773a5eb`.
- [x] Align PR #7 workflow routing and merge deleter | Carried over the PR #26 stale-pin routing fix and current issue-comment cleanup trigger/cache policy.
- [ ] Rebuild exact PR #7 work context | Verify target head/base, Harness workflow/current/pinned revisions, gitlink and every manifest checksum.
- [ ] Reassess all unique PR #7 commits | Inspect each commit's files and determine whether its content is already in current dev or is still useful.
- [ ] Preserve useful task history and retire superseded PR #7 | Archive any unique historical information in dev before closing; never discard useful work.
