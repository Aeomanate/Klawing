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
- [x] Repin after latest Harness dev advance | .harness, consumer-ci.yml and merge-deleter.yml now all pin a26bd4a4d561f9968d62a5e0182214a5556d106c.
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
- Draft until exact-head validation passes.


## Follow-up finding — Harness dev advanced after the consumer refresh

Harness PR #163 merged the exact-workflow-source checkout fix to dev. Klawing PR #7 first failed its freshness check at head `25c108c` while the `.harness` gitlink still referenced `a8f672eef2e48a9d5a87f730699117a2b10efb96`.

The manual refresh then moved the gitlink and both reusable-workflow callers to current Harness dev `a26bd4a4d561f9968d62a5e0182214a5556d106c`. The exact PR head `b775c9e` passed the local pin check and reusable workflow, including work-context generation. Full validation remains pending the owner-controlled Ready for review transition.


## Merge gate finding

The active repository ruleset `MainProtect` applies to the default branch and `dev`. Its current rules require deletion protection, non-fast-forward protection and pull requests with merge commits, but do not include a `required_status_checks` rule. The exact PR head `ae5cb6e` has successful `Harness pin freshness` and `Harness freshness` checks, but the active ruleset does not currently make `Harness freshness` a merge blocker.

**Owner action required:** add the `Harness freshness` status check as a required check to `MainProtect` for both `main` and `dev`. The connector cannot update repository rulesets or read classic branch-protection settings; no merge should occur until the required-check rule is confirmed.


## Follow-up finding — Harness release-note PRs advanced dev again

Harness PRs #162 and #165 have both merged. Current Harness `dev` is now `c7d15abc3cee4a905927ead3d385c970916a27ed`, while this consumer PR still pins `a26bd4a4d561f9968d62a5e0182214a5556d106c` in the submodule and reusable-workflow callers.

The earlier successful PR run #51987076351 validated the previous Harness revision only; it is not evidence for the current pin. The exact PR-head gate was rerun without changing the pin and failed closed, reporting the current Harness SHA. The new Harness instructions and affected integration files have been reviewed. Next update the submodule and every caller to the exact current SHA, then rebuild and verify the exact-head work context before resuming implementation.
