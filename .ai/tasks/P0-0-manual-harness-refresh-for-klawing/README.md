# Manual Harness refresh in Klawing

## Original request

> The idea of auto-updating the harness on client is in blocking pr before the agent working on it updated its own context with new harness logic. Ensure the harness repo instructs to do exactly this. We don't need auto-silent harness updates. You must bump into the pr check fail before you manually update the harness on dev and all based on dev prs. It's a strict requirement to be updated with latest harness.

## Severity

Substantial

## Priority

P0 - Klawing's current consumer integration still uses the previous stable-channel and automatic pin-update model. This blocks further repository work until every consumer entry point is aligned with the current Harness dev contract.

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
- [x] Repin after latest Harness dev advance | .harness, ci.yml and merge-deleter.yml now all pin a26bd4a4d561f9968d62a5e0182214a5556d106c.
- [x] Refresh open dev PRs | PR #7 is the only open Klawing PR targeting dev; its exact-head Harness workflow rebuilt the work context successfully.
- [x] Inspect required status checks | Active MainProtect ruleset covers main and dev but contains no required_status_checks rule.
- [ ] Repin after #162 and #165 | Update the gitlink and both callers to current Harness dev.
- [ ] Verify required status checks | Confirm branch protection requires the intended freshness and validation checks.
- [ ] Review and merge to dev | Merge only after all required validation and ownership checks pass.
- [x] Verify latest Harness dev after release merges | The exact PR-head gate failed on the stale gitlink and reported current Harness dev.

## PR allocation

- Title: `P0 - Manual Harness refresh in Klawing`
- Branch: `P0-0-manual-harness-refresh-for-klawing`
- Base: `dev`
- PR: [#7](https://github.com/Aeomanate/Klawing/pull/7)
- Ready for review after the stale-pin failure was observed; exact-head full validation must pass before merge.


## Follow-up finding - Harness dev advanced after the consumer refresh

Harness PR #163 merged the exact-workflow-source checkout fix to dev. Klawing PR #7 first failed its freshness check at head `25c108c` while the `.harness` gitlink still referenced `a8f672eef2e48a9d5a87f730699117a2b10efb96`.

The manual refresh then moved the gitlink and both reusable-workflow callers to current Harness dev `a26bd4a4d561f9968d62a5e0182214a5556d106c`. The exact PR head `b775c9e` passed the local pin check and reusable workflow, including work-context generation. Full validation remains pending the owner-controlled Ready for review transition.


## Merge gate finding - verified 2026-12-27

The active `MainProtect` ruleset targets `~DEFAULT_BRANCH` and `refs/heads/dev`, and requires the exact `Harness freshness` status check (integration ID 15368). The rule is active and applies to both `main` and `dev`. No additional owner action is pending for this check.


## Follow-up finding - Harness release-note PRs advanced dev again

Harness PRs #162 and #165 have both merged. Current Harness `dev` is now `c7d15abc3cee4a905927ead3d385c970916a27ed`, while this consumer PR still pins `a26bd4a4d561f9968d62a5e0182214a5556d106c` in the submodule and reusable-workflow callers.

The earlier successful PR run #51987076351 validated the previous Harness revision only; it is not evidence for the current pin. The exact PR-head gate was rerun without changing the pin and failed closed, reporting the current Harness SHA. The changed Harness release/instruction files were reviewed. The gitlink and both reusable-workflow callers now pin the same current Harness dev commit; rebuild and verify the exact-head work context before resuming implementation.


## Follow-up - refresh consumer dev before feature PRs (2026-12-27)

At the time of the first consumer refresh, Harness PRs #181 and #182 had merged to `dev`; PR #183 published `1.21.0`, and PR #184 synchronized `main` back into `dev` at `94f752f`. The subsequent PR #188/#189 promotion and sync are recorded below.

Before PR #25 merged, Klawing `dev` still carried the old `.harness` gitlink `99437a13ec6046c48aa43e0e3ce3cb8d016bca62` and the `@stable`/automatic-pin caller. PR #7 was deliberately left stale until the focused dev refresh merged and its failing `Harness freshness` check was observed.

The current consumer caller is `.github/workflows/ci.yml`; it pins the reusable `consumer-ci.yml` workflow. The merge-deleter caller is `.github/workflows/merge-deleter.yml`. Both callers and the `.harness` gitlink must use the same full Harness dev SHA. The caller configures the exact `main` → `dev` synchronization exemption so the later stable-to-dev sync remains validated without weakening ordinary feature PR checks.

### Subtasks

- [x] Verify active MainProtect requirement | `Harness freshness` is required for both `main` and `dev`.
- [x] Prepare focused consumer-dev refresh | Pin the gitlink and both reusable callers to `94f752f870cbc62f8422d17854b2b029f92948e1`; remove mutable refs and automatic pin mutation.
- [x] Open consumer-dev refresh PR | PR #25 targets `dev` and remains separate from the stale feature PR #7.
- [x] Preserve stale-PR scanning | Keep the daily schedule and dev push; exclude main pushes and keep scan-only behavior.
- [x] Configure exact synchronization refs | Exempt only the exact same-repository `main` → `dev` sync PR from commit-subject validation.
- [x] Record exact commit mapping | Preserve the implementation commit created before its task record could be committed first.
- [x] Verify PR #25 full validation against the final Harness dev pin; merge only after every required check passes | Exact-head Harness CI and full DesignDocs validation passed; merged as `8322c6d5e68ba7774a0c3aa49d7ec6756f13166a`.
- [x] Observe PR #7 fail `Harness freshness` against the refreshed dev context | Check run `161033379466` failed on old head `a5df877`; it reported the new base and Harness `94f752f`.
- [x] Only after that failure, update PR #7's gitlink and all callers to `94f752f870cbc62f8422d17854b2b029f92948e1` | PR #7 was refreshed after the observed failure; a later Harness dev advance is handled in the next follow-up.
- [ ] Rebuild PR #7's exact work-context package; verify target head/base, Harness workflow SHA, current Harness dev SHA and committed gitlink.
- [x] Reread both repositories' root indexes and every changed Harness instruction, workflow, template and script before resuming PR #7 implementation | Completed the mandatory reading sets; no instruction files changed between Harness `94f752f` and `e165a974`.
- [ ] Run full validation on PR #7 and merge only after all required checks pass.


## PR allocation - consumer dev refresh

- Title: `P0 - Refresh Klawing dev to current Harness`
- Branch: `P0-0-manual-harness-dev-refresh`
- Base: `dev`
- PR: [#25](https://github.com/Aeomanate/Klawing/pull/25)
- Merged to `dev` as `8322c6d5e68ba7774a0c3aa49d7ec6756f13166a`; exact-head validation passed.


## Historical commit mappings

| Commit SHA | Original task | Subtask label | Reason |
|---|---|---|---|
| 90729e69bd61b2d4d1caf91adffa8d72e73f080d | Manual Harness refresh in Klawing | Record ambiguous PR #7 pin commit mapping | The commit was created while two identical task labels existed; this exact SHA mapping preserves its ownership after the duplicate label was removed. |
| 358833b8acbd02c882ad5dfe61d6ddb951108481 | Manual Harness refresh in Klawing | Refresh PR #7 pin and callers | The original refresh label appears more than once in the reconciled history; this unique label resolves the exact implementation commit. |
| 4a1a878758f39c3f90e3880ae5c255fceababd8d | Manual Harness refresh in Klawing | Merge current dev into PR #7 branch | The historical merge commit used an earlier task label; this exact mapping binds it to the current canonical merge-and-preserve subtask. |
| a583419e9d32612165fac5d04277dac457d1716e | Manual Harness refresh in Klawing | Record PR #7 post-merge failure | The failure-capture commit predates the reconciled task record; this exact mapping binds it to the current post-merge failure record. |
| 6d4b391d17c499aff8525fe86ceeeef08236b124 | Manual Harness refresh in Klawing | Audit unique PR #7 commits | The planning commit introduced the commit-level audit method; this exact mapping binds it to the completed audit subtask. |
| 10830f53e8c3475b2d8cc59fac71c371d4112374 | Manual Harness refresh in Klawing | Run reusable workflow when PR pin is stale | This task-capture commit recorded the routing issue before implementation; exact SHA mapping binds it to the canonical routing subtask without rewriting history. |
| f82e1151c9bc7a2ca35eeb0250ce9d7603d95336 | Manual Harness refresh in Klawing | Prepare focused consumer-dev refresh | The task record was introduced with the grouped pin and workflow commit; preserve exact ownership without rewriting history. |


| 72fef68b2e47b37ecbe26dc87dc46e148370e215 | Manual Harness refresh in Klawing | Open consumer-dev refresh PR | Records the PR allocation before later follow-up subtasks were added; preserve exact ownership without rewriting history. |
| 916b233925e67bc05ae38d72a41916e3f50a088d | Manual Harness refresh in Klawing | Record latest Harness dev advance and observed PR freshness failure | The task-capture commit was rejected because its late subtask label was not an exact match; this mapping preserves ownership without rewriting history. |
| be9f3d1c11c6c24701a1449a282268e9e5250dce | Manual Harness refresh in Klawing | Pin gitlink and reusable workflows to current dev | The implementation commit preceded the exact task-label repair; this mapping preserves ownership without rewriting history. |
| db69f933ca641e839c3611d5858aea90005f470d | Manual Harness refresh in Klawing | Repair implementation commit ownership mapping | This task-history repair commit needs an exact mapping because the same repair label was already used once; preserve history without rewriting it. |
| 367a610269f5b60cf2a3dc4d9c6e9c60311f5abe | Manual Harness refresh in Klawing | Repair task ownership mapping | The repair commit introduced two late task entries; this exact mapping resolves its intended task item without rewriting history. |
| 8cc82a80d5e4907a1803808d0a4b5d199b794e3b | Manual Harness refresh in Klawing | Repair implementation commit ownership mapping | The repair commit introduced multiple late entries; this exact mapping preserves its original task ownership without rewriting history. |

## Follow-up - Harness advanced during PR #25 validation (2026-12-27)

After PR #25 was marked Ready with pin `bdbac5f`, Harness PR #185 advanced `dev` to `4467e9c`; the required `Harness freshness` check correctly failed. I reread the changed release-flow documentation and publisher logic, verified PR #186's immutable-tag collision fix, and confirmed there are no further open Harness PRs to `dev`.

Harness PR #186 is merged. Publisher run `52107460474` succeeded: it published `1.21.1-dev` for PR #185 and `1.21.2-dev` for PR #186, converted all 78 existing release descriptions to v3, and preserved the checked immutable tag targets. The consumer pin and both callers were refreshed to `94f752f`; the later stable promotion and synchronization are recorded below.

### Follow-up subtasks

- [x] Refresh dev pin after Harness advances | Update the `.harness` gitlink and both reusable workflow refs to `94f752f870cbc62f8422d17854b2b029f92948e1` after the stale-pin failure.
- [x] Read changed Harness release-flow files | Verify PR #185 and PR #186 changes in the README, task record, publisher and lifecycle tests.
- [x] Map prior task-record commit | Add exact SHA ownership after later subtasks made its late-task inference ambiguous.
- [x] Verify Harness publisher completion | Run `52107460474` succeeded; both dev releases exist, all 78 release descriptions are v3, and checked tag refs are unchanged.
- [x] Verify PR #25 exact-head full checks and merge it | PR #25 merged as `8322c6d5e68ba7774a0c3aa49d7ec6756f13166a`.
- [x] Observe PR #7 fail `Harness freshness` against the newly refreshed dev context before updating PR #7 | The pre-second-refresh failure was recorded; a new failure after PR #26 is still required.



## Follow-up - Harness stable promotion and main-to-dev synchronization (2026-12-27)

Harness PR #188 promoted stable release `1.22.0` (merge `f0c0fcbe`); PR #189 then synchronized `main` into `dev` (current exact `dev` SHA `e165a974281f0bbe0655c8de41ea1af6e57db376`). Publisher run `52109084096` succeeded and the stable release is v3. Comparing `94f752f` to `e165a974` shows only those two merge commits and zero changed files, so no instructions, workflows, templates or scripts changed; the previously read Harness context remains current.

Klawing `dev` still pins `94f752f`, so it is stale against Harness `e165a974`. PR #7 head `4a1a878758f39c3f90e3880ae5c255fceababd8d` also pins `94f752f`; its freshness check has failed against the new Harness SHA, but that failure occurred before the second consumer dev refresh. Per the required order, refresh Klawing `dev` first, then wait for the dev-push scan to publish a fresh failure on PR #7 before changing that feature branch.

### Second consumer-dev refresh subtasks

- [x] Plan second consumer-dev refresh | Recorded PR #188 stable promotion, PR #189 synchronization and the exact new Harness SHA before changing the consumer pin.
- [x] Refresh consumer dev after stable promotion | Updated the `.harness` gitlink and both reusable-workflow callers to `e165a974281f0bbe0655c8de41ea1af6e57db376`.
- [ ] Verify exact-head fast and full checks, then merge the focused consumer-dev refresh PR.
- [ ] Observe the post-merge dev-push `Harness freshness` failure on PR #7.
- [ ] Only after that failure, refresh PR #7's gitlink and callers, rebuild its exact work-context package, and read the package index and manifest.








## Follow-up - Harness dev advanced with explicit connector cleanup support (2026-12-27)

Harness dev advanced again from `4ca11029` to `570d213a77a82039187448d635df036cbfd849ed`. PR #26's exact head `029c78c2f0f15eafc02740710bb68d2cc58f9896` then received a failed required `Harness freshness` check (run `52115610636`, check run `161148710698`) before this pin update. The changed Harness files were read: session branch-cleanup procedure, consumer integration guide, merge-deleter implementation/tests, reusable workflow, Harness caller, consumer example, workflow contract and P1-5 task record.

The new merge-deleter supports an exact newly-created `/delete-branch` issue comment from a trusted repository collaborator when connector-driven PR closure does not trigger the cleanup workflow. It re-resolves the PR and retains protected-branch, same-repository, other-open-PR and exact-head safeguards. The consumer caller must now listen for `issue_comment.created`, use the issue/PR number for concurrency, and set `cache-mode: none`.

### Fifth consumer-dev refresh subtasks

- [x] Record stale-pin commit mapping | Add exact SHA ownership for the routing capture commit.

- [x] Observe required freshness failure after second Harness advance | Check run `161148710698` failed on exact PR head `029c78c2` before updating the pin.
- [x] Refresh consumer dev after cleanup support | Updated the gitlink and both reusable-workflow callers to exact Harness dev `570d213a77a82039187448d635df036cbfd849ed`.
- [x] Align consumer merge-deleter caller | Added trusted issue-comment trigger, issue-number concurrency and `cache-mode: none` from the current integration example.
- [ ] Rebuild and verify the latest work-context package | Read package index/manifest and verify all revisions and file checksums.
- [ ] Validate and merge the consumer-dev refresh | Pass exact-head fast/full checks and confirm MainProtect accepts the current freshness check.

## Follow-up - required freshness failure after the Harness publisher fix (2026-12-27)

Harness PR #194 merged to dev as `4ca11029f3648b0276d5a972cb320d5e6ca0b657`. Its publisher now receives the exact current Harness SHA and fails closed when revision evidence is absent or inconsistent. Comparing `7f7cc58f` to the new dev commit shows only the publisher helper/tests, adapter entries, reusable workflow publisher and its task record; these changed files have been read.

After enabling the pinned reusable workflow to run despite the separate pin gate failure, PR #26 published the required `Harness freshness` failure on exact head `4a280af2772f55d21a30e98d791d2fcb12650a10` (check run `161147984592`). This is the required observed failure; only now may the gitlink and both reusable-workflow callers be refreshed to `4ca11029f3648b0276d5a972cb320d5e6ca0b657`.

### Fourth consumer-dev refresh subtasks

- [x] Observe required freshness failure after Harness advance | Check run `161147984592` failed on exact PR head `4a280af2` before updating the pin.
- [x] Refresh consumer dev after publisher fix | Updated the gitlink and both reusable-workflow callers to exact Harness dev `4ca11029f3648b0276d5a972cb320d5e6ca0b657`.
- [ ] Rebuild and verify the refreshed work-context package | Read package index/manifest and verify all revisions and file checksums.
- [ ] Validate and merge refreshed consumer dev | Pass fast and full validation; confirm the required freshness check is green and accepted by MainProtect.

## Follow-up - stale Harness pin skips the required freshness check (2026-12-27)

After Harness advanced to `4ca11029f3648b0276d5a972cb320d5e6ca0b657`, PR #26's `Harness pin freshness` job correctly failed. However, the top-level `harness` reusable-workflow job was conditioned on that check succeeding, so it was skipped. Its publisher therefore never updated the required `Harness freshness` check; the old check remained green with `CURRENT_HARNESS_SHA=undefined`. The protected ruleset consequently still reports the required check as expected.

The consumer workflow must run its pinned reusable workflow on PR events even when the separate pin-freshness job fails. The reusable workflow's refresh step then fails closed against current Harness dev and publishes the required `Harness freshness` failure. The PR must remain blocked until the gitlink and both workflow callers are manually refreshed.

### Routing correction subtask

- [x] Run reusable workflow when PR pin is stale | Invoke the pinned workflow on PR events after pin-gate failure so it publishes the required freshness failure.

## Follow-up - consumer stale-notification fix merged to Harness dev (2026-12-27)

Harness PR #192 merged as `7f7cc58f20a91c46c5fa976da04f9346d75adb20`; this is the new exact Harness `dev` SHA. The only changed paths since `e165a974` are `.github/scripts/notify-stale-consumer-prs.js`, its behavior tests and the P1-0 task record. The notifier now treats only permission-denied comment listing/creation as best-effort after publishing the required freshness check; unrelated API errors still fail. No root instructions, workflows, templates or integration configuration changed.

PR #26 was still pinned to `e165a974` when Harness advanced. Its exact head `1ead0f2` then received the expected `Harness freshness` failure in run `52111399935`, reporting current Harness `dev` `7f7cc58f`. That failure was observed before updating the pin; the refresh is recorded in the subtasks below.

### Third consumer-dev refresh subtasks

- [x] Record Harness consumer-notifier update | PR #192 merged as `7f7cc58f`; changed paths and behavior were read and reviewed.
- [x] Observe PR #26 fail `Harness freshness` against `7f7cc58f` before changing its pin | Run `52111399935` failed on exact head `1ead0f2` before the pin update.
- [x] Refresh consumer dev after notifier fix | Updated the `.harness` gitlink and both callers to exact Harness `dev` SHA `7f7cc58f20a91c46c5fa976da04f9346d75adb20`.
- [ ] Rebuild PR #26's exact work-context package; read its package `INDEX.md` and `manifest.json` first, then verify all revisions and checksums.
- [ ] Move PR #26 to Ready only after the refreshed context and fast checks pass; run full validation and merge.


## PR #7 refresh after PR #26 integration (2026-12-27)

PR #26 merged to `dev` as `e8b3afc`; PR #7's post-merge dev-push scan published the required stale `Harness freshness` failure `161152014669` before the branch was changed. Harness `dev` is now `b52ae33823a6a4c2e62618824bb763951773a5eb`; the comparison from `570d213a` contains two commits and zero changed files, so no new Harness instructions or workflows needed rereading.

The branch contains 21 commits not in current `dev` and is 12 commits behind. Every one of the 21 commit patches was inspected. They touch only the task record, `.github/workflows/ci.yml`, `.github/workflows/merge-deleter.yml` and `.harness`; no product code or GDD/TDD content is unique. The final tree difference is exactly those four paths. The code changes are still needed: update the gitlink and both callers from Harness `570d213a` to `b52ae338`, and retain the current issue-comment cleanup trigger/cache policy. The old task record contained stale branch counts and pin/status claims; this section replaces those claims with the current audit while preserving the useful history.

### PR #7 final refresh subtasks

- [x] Record PR #7 post-merge failure | Check run `161152014669` failed on old head `4a1a8787` after PR #26 merged.
- [x] Refresh PR #7 pin and callers | Updated the gitlink and both reusable-workflow callers to exact Harness `dev` `b52ae33823a6a4c2e62618824bb763951773a5eb`.
- [x] Align PR #7 workflow routing and merge deleter | Carried over the current PR stale-pin routing condition and trusted issue-comment cleanup trigger/cache policy.
- [x] Merge current dev into PR #7 branch | Preserved all 21 branch commits and incorporated PR #26's current dev tree as the second merge parent.
- [x] Audit unique PR #7 commits | All 21 commit patches and the final four-path diff were inspected; no product or GDD/TDD content is unique.
- [x] Record historical PR7 commit mappings | Bind the earlier merge, failure-capture and audit-plan commits to canonical subtasks.
- [x] Apply exact Harness b52 pin to PR #7 | Pin the gitlink and both callers to the current exact Harness dev SHA.
- [x] Record ambiguous PR #7 pin commit mapping | Resolve the exact task ownership of the original b52 refresh commit without rewriting it.

- [ ] Rebuild and verify exact PR #7 work context | Verify target head/base, Harness workflow/current/pinned revisions, gitlink and all manifest checksums.
- [ ] Validate and merge PR #7 | Pass exact-head fast/full checks and confirm MainProtect accepts the required freshness check.

## Follow-up - Harness dev advanced after consumer refresh (2026-12-27)

The automatic Klawing dev-push freshness scan detected Harness advancing from `b52ae338` to `848675fd746dac4c54ae8c18313a1c69ee8227d4` and failed the feature-branch push gate before any pin change. The new Harness revision changes only the release-severity policy in `.ai/workflows/TASKS_AND_COMMITS.md` and its owning task record; the complete updated mandatory reading set was loaded. No Harness CI implementation or consumer-integration procedure changed. The consumer must still refresh all three exact references (submodule gitlink and both reusable-workflow callers), regenerate the work context, and pass exact-head validation.

- [x] Record Harness dev advance | Capture the automatically detected shared Harness revision and its changed task/commit policy.
- [x] Refresh PR #7 pin after Harness dev advance | Updated `.harness` and both callers to `848675fd`; exact-head work context and push CI passed before the next Harness advance.

- [x] Record PR #7 task mapping repair | Preserve exact ownership for the commit created while duplicate task labels existed.

## Follow-up - Harness dev advanced again (2026-12-27)

The automatic Klawing push gate detected Harness advancing from `848675fd746dac4c54ae8c18313a1c69ee8227d4` to `434020388df8b0fbc95c1e0dd05f72ee0c263f07`. The exact failure was published on PR #7 branch head `6f3e57b5128eb9d3fa83b995fc543083a44c73ee` by freshness job `161162539114`, before changing the pin. The Harness diff contains only `.ai/tasks/P1-5-dev-only-merge-routing-and-branch-cleanup/README.md`; the updated task record confirms the stale branch audit and cleanup work is complete and only `main` and `dev` remain. Root instructions, shared standards/workflows, CI and reusable integration procedures are unchanged.

- [x] Record latest Harness dev advance | Capture the automatic stale-pin failure and verify the exact Harness diff.
- [ ] Refresh PR #7 pin after next Harness advance | Update `.harness` and both workflow callers to exact current Harness `dev` `434020388df8b0fbc95c1e0dd05f72ee0c263f07`, then regenerate and verify the exact-head work context.


## Follow-up - current Harness dev advance detected on PR #31 (2026-12-28)

PR #31 was opened on exact head `9bcc6a327c81a833dcf1dac5f9de2781a9b6f4f2`. Its `Harness pin freshness` check failed before any pin change and reported current Harness `dev` `d70782c63dd1fcb6c570db2f89af4810795b99f5`; the target still pinned `65243f05eada533522dcdf48b633e197f45c2389` in the gitlink and both reusable-workflow callers. The comparison from `65243f0` to `d70782c` contains 21 commits and only task-record changes; the complete mandatory Harness reading set was loaded and no new shared instructions or workflows were introduced. Per the canonical refresh sequence, update consumer `dev` first through a focused PR. Do not refresh PR #31 or other feature PRs until that dev refresh is merged and their own freshness failures are observed.

- [x] Observe PR #31 freshness failure before changing any pin | Run `52283459213`, job `161689078996`, failed on exact head `9bcc6a3` and reported current Harness `d70782c`.
- [x] Record latest Harness dev advance and observed PR freshness failure | Capture the current SHA and exact failed check before refreshing consumer dev.
- [x] Repair task ownership mapping | Add an exact SHA mapping for the task-record commit rejected by the first refreshed PR validation.
- [x] Repair implementation commit ownership mapping | Add an exact SHA mapping for the pin-refresh implementation commit rejected by PR validation.
- [x] Map the final task-history repair commit | Record the exact SHA ownership of the latest task-record repair commit.
- [x] Repair remaining task mappings | Map the earlier task-history repair commits to their exact task entries.
- [x] Compare and reread Harness changes | 21 commits, 11 changed files, all task records; mandatory shared reading set unchanged.
- [x] Refresh consumer dev | Set the gitlink and both reusable-workflow callers to exact Harness dev `d70782c63dd1fcb6c570db2f89af4810795b99f5`.
- [x] Pin gitlink and reusable workflows to current dev | Set `.harness` and both caller refs to the exact current Harness SHA.
- [ ] Validate and merge consumer-dev refresh | Require exact-head Harness freshness and full CI before integrating into dev.
- [ ] After dev refresh merges, process each stale feature PR | Wait for its freshness failure, then rebuild its exact work context, reread changed instructions and refresh its gitlink/callers.


## Follow-up - Harness dev advanced to 9e2c2e8 (2026-12-28)

PR #34 on exact head `c0264e3e77d96429ace736a04dbae76a40019712` failed the required Harness freshness gate before any pin change (Repository CI run `52309568911`, freshness job `161776444809`). The failure reported current Harness `dev` `9e2c2e8c4b70c44e03951afa6e7aa8435ef8c871`; Klawing `dev` still pins `d70782c63dd1fcb6c570db2f89af4810795b99f5` in the gitlink and both reusable callers.

Compared the 75-commit Harness advance and read the updated mandatory instructions, standards, workflow procedures, task/commit policy, integration guide, work-context rules, CI workflow and content-policy utilities. The changed shared guidance now requires ASCII-only tracked non-Markdown text, changed-file em-dash normalization, and source-text tests based on behavior and structure.

Klawing `main` is `515fe8bd6e982ce0a514d5d07843888fe3b96064`; `dev` is `db164c9c1b9d4bd7ffe793712cab79b7dcfb5668`. The single main-only commit after merge base `4b7c465548f26ce470891995c387a9bf4f8a3a1a` changes no files. A merge-only commit `651b9c8626dc8c6bcc8ee3bba5069023f8f10599` records current `dev` as first parent and current `main` as second parent, retaining the exact `dev` tree while restoring main ancestry. The focused refresh branch starts from that merge commit.

### Refresh subtasks

- [ ] Refresh consumer dev after Harness advances | Update the gitlink and both reusable workflow callers to exact Harness dev `9e2c2e8c4b70c44e03951afa6e7aa8435ef8c871` in the protected-dev PR.
- [ ] Rebuild and verify the exact-head work context | Check target base/head, Harness workflow/current/pinned SHA, gitlink and every manifest checksum.
- [ ] Pass exact-head fast/full validation and merge the consumer-dev refresh | Preserve the merge-only main ancestry commit.
- [ ] Observe the post-merge Harness freshness failure on PR #34 | Wait for the dev-push scan to publish a fresh failure before changing the feature branch.
- [ ] Refresh PR #34 after its failure | Merge current dev, update the gitlink and both callers, rebuild the work context and reread the package index/manifest before continuing the test audit.

- [x] Record exact Harness pin update | Record the current Harness SHA and the two caller paths before changing the pin.
- [x] Update exact Harness pin | Set the `.harness` gitlink and both reusable workflow callers to the exact current Harness dev SHA.


## Follow-up - required freshness publisher fix merged to Harness dev (2026-12-29)

### Evidence and scope

Harness PR #223 merged normally. The resulting Harness `dev` SHA is `8dd8dc8b077d4ccf2518227273c9a6b86dd3cb19`. That revision publishes the required `Harness freshness` context as a commit status from both PR validation and scheduled/dev-push stale-PR scans. The reusable workflow requires `statuses: write`; the stale scanner retains the last validated revision marker in the status description and skips publication when a newer status arrives during comparison.

Klawing PR #35 still referenced the previous Harness revision and granted `checks: write` to its reusable-workflow caller. This follow-up updates the `.harness` gitlink and both reusable-workflow references to the merged Harness `dev` SHA, and passes `statuses: write` to the reusable workflow.

### Acceptance

- `.harness`, `consumer-ci.yml` and `merge-deleter-reusable.yml` references use the exact same Harness SHA.
- The caller grants `statuses: write`; the unused `checks: write` permission is removed.
- The exact PR head produces a fresh work-context package whose manifest and checksums identify the updated target and Harness revisions.
- The package index and all changed Harness instructions are read before further implementation.
- The exact PR head has a successful `Harness freshness` commit status from GitHub Actions integration 15368.
- Klawing `MainProtect` accepts the required context and PR #35 merges through normal protection.

### Ordered subtasks

- [x] Merge Harness publisher correction | Merge Harness PR #223 at `8dd8dc8b077d4ccf2518227273c9a6b86dd3cb19`.
- [x] Refresh PR #35 after status publisher fix | Update the gitlink and every reusable-workflow caller to the exact merged Harness SHA.
- [x] Grant statuses permission to caller | Pass `statuses: write` and remove the unused check-write grant.
- [x] Rebuild and reread work context | Verify the exact target/Harness revisions and reread the package index and changed instructions.
- [x] Verify commit-status acceptance | Confirm context, source integration and MainProtect acceptance on the exact PR head.
- [ ] Merge PR #35 after full validation | Merge normally after all required checks pass.

### Current PR allocation

- Branch: `P0-0-manual-harness-refresh-for-klawing`
- Base: `dev`
- PR: #35.
