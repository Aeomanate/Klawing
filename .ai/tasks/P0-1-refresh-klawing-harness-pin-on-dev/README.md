# Refresh Klawing Harness pin on dev

## Original request

> автоматически мы двигаем harness pin в dev. Дальше ты сам видишь фейл ci и читаешь новые инструкции из нового харнесс.

## Severity

Fixes

## Priority

P0 — a Harness dev advance must reach the consumer integration branch before feature PRs are refreshed, so stale work is blocked and the agent observes the freshness failure.

## Context and constraints

- Harness `dev` advanced after the previous Klawing refresh. Current observed Harness `dev` at task capture: `c7d15abc3cee4a905927ead3d385c970916a27ed`.
- Klawing `dev` currently pins `a26bd4a4d561f9968d62a5e0182214a5556d106c` in `.harness` and reusable-workflow callers.
- Klawing PR #7 is an open feature PR based on `dev`; do not refresh its branch before the dev-first pin update has landed and its stale freshness result has been observed.
- "Automatically" means the agent performs the dev-first refresh as the next integration step when Harness `dev` advances. Do not add a silent CI pin updater or generated pin-update PR; Harness owns the canonical manual refresh procedure.
- Update the consumer `dev` branch through a dedicated reviewed PR. Change the submodule gitlink and every Harness reusable-workflow caller to the same exact current Harness `dev` commit.
- After the dev refresh merges, inspect the failing `Harness freshness` check on each affected open PR. Stop implementation on a stale PR, read the changed Harness instructions and generated work-context manifest, then manually refresh that PR branch and rebuild/reread its work context.
- Preserve the protected `main <- dev <- feature` flow, owner-controlled readiness, no post-merge validation, and target-owned DesignDocs workflows.

## Acceptance criteria

- A focused PR to Klawing `dev` updates `.harness` and every reusable-workflow caller to the exact current Harness `dev` SHA.
- The PR's freshness check and full Harness/target validation pass on its exact head.
- After merge, open PRs based on Klawing `dev` visibly fail `Harness freshness` while they still carry the old pin.
- No feature PR is refreshed before that failure is observed.
- Each affected feature PR is refreshed only after reading the current Harness work-context package and changed instructions; its submodule and all callers then match current Harness `dev`.
- No automatic pin updater, generated update PR, mutable branch/tag caller, or post-merge validation is introduced.

## Subtasks

- [x] Capture dev-first refresh workflow | Record the request, constraints, dependency order and acceptance gates.
- [ ] Refresh consumer dev pin | Update the gitlink and all Harness callers to the exact current Harness dev SHA.
- [ ] Validate dev refresh PR | Pass freshness and full target validation on the exact PR head.
- [ ] Integrate refreshed dev pin | Merge the reviewed refresh PR into Klawing dev after checks pass.
- [ ] Observe stale feature PR gate | Confirm affected open PRs fail Harness freshness before refreshing their branches.
- [ ] Refresh affected feature PRs | Read the new work context and Harness instructions before updating each branch.
- [ ] Validate refreshed feature PRs | Recheck freshness and full validation after applying the current Harness requirements.

## PR allocation

- Branch: `P0-1-refresh-klawing-harness-pin-on-dev`
- Base: `dev`
- PR: pending creation after task capture.
