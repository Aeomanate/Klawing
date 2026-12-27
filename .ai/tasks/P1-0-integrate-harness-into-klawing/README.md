# Integrate Harness into Klawing

## Original request

Задача 1 - интегрировать харнесс сюда тоже.

## Severity

Substantial

## Priority

P1 — establishes the shared repository workflow before further documentation maintenance.

## Context and constraints

- Preserve the observed consumer workflow: protected `main` and `dev`, short-lived task branches, pull requests into `dev`, and release PRs from `dev` into `main`, and user-owned review/merge.
- Do not create `dev`, change branch protection, change merge methods, or alter repository settings.
- GitHub automatically deletes merged head branches; retain that owner configuration.
- Use Harness's stable release channel. Pin `.harness/` to the exact current stable commit `99437a13ec6046c48aa43e0e3ce3cb8d016bca62`; reusable workflow callers use mutable `@stable` so future stable releases can update through reviewable draft pin PRs.
- Preserve the target-owned DesignDocs snapshot workflow and project validation; integrate Harness without replacing the canonical GDD/TDD, review history, or quality backlog.
- Keep shared Harness policy/procedure in the submodule; keep Klawing-specific rules, workflows, and project facts in the target repository.
- Do not merge the PR or change user review decisions.

## Acceptance criteria

- Harness is registered as a direct `.harness/` Git submodule at the selected stable release commit.
- The target root index and entry point establish a clear mandatory reading order without copying Harness policy.
- Klawing-specific repository snapshot and DesignDocs procedures have canonical target-owned locations.
- Harness reusable CI validates the existing protected-`main` PR workflow without post-merge validation or duplicate snapshot-triggered runs.
- Closed-PR branch cleanup uses the target's actual protected branch set.
- The exact-head Harness work-context package is generated and validated by CI.
- The existing DesignDocs snapshot, build, validation, diagram, lint, and test responsibilities remain available.
- The PR is reviewed, validated, and left for the user to merge.

## Subtasks

- [x] Capture task scope | Preserve the request, constraints, dependencies, and acceptance plan in this record.
- [x] Pin stable Harness submodule | Add the canonical `.harness/` gitlink at the exact current stable commit.
- [x] Reorganize target instructions | Add the target index and keep shared rules in Harness, local rules in Klawing.
- [x] Wire Harness CI and cleanup | Add the reusable CI caller and closed-PR cleanup for protected `main` and `dev`.
- [x] Enable stable pin maintenance | Add the required daily scan, workflow dispatch, permissions and `dev`-based draft pin-update PR routing.
- [x] Target dev workflow | Route feature PRs to `dev`, release PRs to `main`, and protect both branch names from cleanup.
- [x] Pin reusable workflows to release commit | Use the exact annotated-tag target commit so Harness receives a commit SHA, not the annotated tag-object SHA.
- [x] Migrate reusable workflow callers to stable channel | Use `@stable` for consumer CI and merge-deleter; let Harness resolve the exact tested commit.
- [x] Skip pin maintenance until integration lands | Defer pin PR creation while the target base lacks the Harness gitlink; enable it on dev pushes and scheduled scans.
- [x] Refresh DesignDocs workflow actions | Replace Node 20-deprecated actions with exact Node 24-compatible release commits.
- [x] Record exact subtask ownership | Add the exact task/subtask entries required to reconcile the branch's existing commits.
- [x] Preserve exact-head snapshots | Record submodule pins in manifests without adding gitlinks to the source archive.
- [x] Validate submodule-aware snapshot | Verify exact-head snapshot manifests preserve recorded submodule pins.
- [x] Stabilize reading-progress tests | Exercise reading-event replay with an isolated fixture.
- [x] Revalidate integration | Run full exact-head target checks after integration changes.
- [x] Remove brittle workflow text assertions | Exercise actual CI behavior instead of checking source-string presence.
- [x] Revalidate workflow and target checks | Request an exact-head snapshot and run relevant checks.
- [x] Validate review materialization | Compare loaded review history with append-only source records.
- [x] Revalidate review materialization | Request exact-head target checks after materialization changes.
- [x] Restore derived review counters | Preserve browser panel behavior assertions.
- [x] Revalidate browser review panel | Run exact-head target checks for browser review behavior.
- [x] Account for deleted review cards | Validate active append-only review records.
- [x] Revalidate active review materialization | Request exact-head checks after deletion handling.
- [x] Record missing historical task labels | Restore exact task labels referenced by existing implementation commits.
- [x] Preserve DesignDocs validation | Keep the one-shot snapshot flow and run full project validation at the non-draft PR gate.
- [x] Preserve snapshot build ordering | Build the exact-head source snapshot before generated documentation and test steps.
- [x] Validate integration snapshot | Run the exact-head target validation and verify that the source manifest records the pinned Harness submodule.
- [x] Configure commit-validation integration boundary | Set the exact first submodule integration timestamp and warn only for older commits.
- [x] Consume one-shot snapshot request | Clear the request with a task-linked `[skip ci]` commit so automated commits pass Harness ownership validation.
- [x] Validate work context and CI | Verify the exact target/Harness revisions, generated work context, workflow definitions, pin updater and target checks.
- [x] Review integration PR | Inspect the complete diff and evidence; merge after all required validation succeeds.
- [x] Record PR allocation | Link the task record to the created draft pull request.

## Follow-up — refresh the consumer pin to current Harness dev

The original stable-channel pin strategy above is superseded for ongoing consumer maintenance by the explicit instruction to pin the exact current Harness `dev` commit in `.harness/` and every reusable-workflow caller. When Harness `dev` advances, refresh the consumer's `dev` branch through a focused reviewed PR; then let stale feature PRs fail freshness and refresh each affected branch only after reading its new work context. CI never mutates pins.

- [x] Refresh Harness pin to current dev | Align the gitlink and both workflow callers to one exact SHA, rebuild and reread the work context, and pass exact-head validation.
## Follow-up — consume the Harness freshness publisher fix

Harness PR #205 merged the fresh-check-run publisher fix into Harness `dev` at `65243f05eada533522dcdf48b633e197f45c2389`. Klawing `dev` currently consumes the preceding Harness revision `a701a97c1acfd874e25fb62870cdfaff16b3f706`; refresh the consumer gitlink and both reusable-workflow callers before revalidating the pending exact `main` → `dev` synchronization PR.

- [x] Refresh Harness pin after freshness fix | Align the gitlink and both workflow callers to the exact merged Harness dev SHA, then rebuild and validate the consumer work context.
## Historical commit mappings

| Commit SHA | Original task | Subtask label | Reason |
|---|---|---|---|
| ce8076ea3c47a1eac5350f44d033a0f7a93da4c8 | Integrate Harness into Klawing | Migrate reusable workflow callers to stable channel | Preserve the stable-channel migration without rewriting the assistant-authored commit. |
| 0219f5fbfc42cf0a2229c5a5b6c9686c8c0daaf0 | Integrate Harness into Klawing | Consume one-shot snapshot request | Preserve the existing resolver commit without rewriting history. |
| fa912edea77a4607d8fee4cd9217480fae439ea0 | Integrate Harness into Klawing | Consume one-shot snapshot request | Preserve the existing resolver commit without rewriting history. |
| 0a77d3a849eb4a8c764f62bce481a5894e656b50 | Integrate Harness into Klawing | Consume one-shot snapshot request | Preserve the existing resolver commit without rewriting history. |
| 5dfda8ee6161ad9dc7cb865c7649d33bc89e29d7 | Integrate Harness into Klawing | Consume one-shot snapshot request | Preserve the existing resolver commit without rewriting history. |
| 918f779f0e7527b18d4e22e45b015fd0c6adde3e | Integrate Harness into Klawing | Consume one-shot snapshot request | Preserve the existing resolver commit without rewriting history. |
| 551435a9a02ad67d9c0c513a4a503414f35208c8 | Integrate Harness into Klawing | Consume one-shot snapshot request | Preserve the existing resolver commit without rewriting history. |
| 27876881c3a846b2bed4571d1d1c6690478b3630 | Integrate Harness into Klawing | Consume one-shot snapshot request | Preserve the existing resolver commit without rewriting history. |

## Pull-request allocation

- PR #4: https://github.com/Aeomanate/Klawing/pull/4
- PR #29: https://github.com/Aeomanate/Klawing/pull/29
- PR #30: https://github.com/Aeomanate/Klawing/pull/30
