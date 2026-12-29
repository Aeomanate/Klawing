# Five-window arena and common coordinate space

## Original request

> Make a branch for a task for me. I'll implement 5 windows and its common coordinate space.

## Severity

Additive

## Priority

P2 — a planned client presentation capability with no immediate release blocker.

## Context and constraints

- The project README defines one logical five-window arena on each player's computer: one shared canvas window, two player-territory windows, and two character/platform windows.
- GDD, “Холст, территория и окна”, defines the canvas placement and movement, territory and character-window placement, platform containment, and non-overlap constraints.
- TDD, “Поверхности, карты цвета и координаты”, gives each paint surface its own local coordinate space. Platform paint follows the platform; territory paint remains in territory/world coordinates; the canvas follows `CanvasOffsetY`.
- TDD uses game coordinates with X directed right and Y directed up. Screen coordinates must be transformed before they enter game-space calculations.
- Display scaling and monitor resolution affect presentation transforms only. The deterministic game grid and simulation result remain consistent across display sizes, including 720p and 4K.
- Implement the native desktop-window layout described by the current project stage. Virtual-window presentation, new gameplay rules, network/protocol changes, and unrelated renderer work are outside this task unless a concrete dependency is found and approved.
- Keep GDD/TDD as the canonical owners of durable behavior. Preserve their current contracts; raise unresolved design decisions before changing them.
- PR #35 is the pending consumer Harness refresh. After it merges, follow the Harness freshness failure and exact-head work-context refresh sequence before continuing implementation or requesting full validation.

## Acceptance criteria

- The client presents exactly five arena windows: one shared canvas, two player territories, and two character/platform windows.
- All five windows represent one shared logical arena coordinate space with an explicit origin, axis directions, units, and coordinate transforms. Game-space X points right and Y points up.
- Screen, client-window, window-local, surface-local, and shared game coordinates are converted consistently wherever layout, rendering, pointer input, or hit-testing crosses those spaces.
- The canvas remains horizontally centered, moves vertically within screen bounds, and does not technically overlap either territory or either character window.
- The two territory windows occupy their respective sides of the canvas. Each character/platform window remains within its own territory, and its character remains on its platform.
- Surface mapping preserves ownership: platform paint follows the platform, territory paint remains in territory/world coordinates, and canvas geometry follows its shared game-space position.
- Changing display resolution or scale changes only presentation transforms; logical positions, deterministic grid indices, and simulation results remain stable.
- Behavior tests cover coordinate conversion, round-trip precision, window/surface mapping, layout boundaries, containment, and representative display sizes. Tests verify behavior and meaningful input combinations.

## Subtasks

- [x] Capture original request and task plan | Record the user's request, scope, constraints, dependencies, acceptance criteria, and ordered implementation plan.
- [ ] Inspect client window architecture | Identify current window creation, ownership, geometry, input, rendering, and test extension points.
- [ ] Define shared arena coordinates | Establish the common origin, axes, units, extents, and transforms while preserving the TDD coordinate conventions.
- [ ] Implement five-window layout | Create and arrange the canvas, two territory, and two character/platform windows.
- [ ] Implement coordinate transforms | Convert between desktop, window-local, surface-local, and shared game coordinates.
- [ ] Map surfaces and input | Keep rendering, pointer input, hit-testing, and surface ownership consistent through the transforms.
- [ ] Enforce layout constraints | Apply canvas bounds, non-overlap, territory placement, and character/platform containment.
- [ ] Add behavior coverage | Verify transforms, precision, layout boundaries, surface mapping, and display-scale independence.
- [ ] Run focused validation | Build and run the relevant behavior tests; record exact results before PR readiness.
- [x] Open and record task PR | Create the draft PR against dev and record its number here.

## Historical commit mappings

| Commit SHA | Original task | Subtask label | Reason |
|---|---|---|---|

## Pull-request allocation

- Branch: `P2-0-five-window-layout-and-common-coordinate-space`
- Base: `dev`
- PR: [#36](https://github.com/Aeomanate/Klawing/pull/36)


## Follow-up - refresh after consumer dev integration (2026-12-29)

The consumer dev refresh merged as Klawing PR #35. Its merge also made the exact current main commit reachable from dev. The dev-push stale-PR scan then published a failing `Harness freshness` status on this draft's unchanged head before any feature-branch pin changes. Current Klawing dev is `2b657380fe2d24c6223de990f31abde164c9e8db`; current Harness dev is `8dd8dc8b077d4ccf2518227273c9a6b86dd3cb19`. The branch still carries the prior Harness revision in its gitlink and both reusable-workflow callers.

- [x] Record post-refresh freshness failure | Capture the stale result after PR #35 merged and verify the exact current revisions.
- [x] Merge current dev into PR branch | Merge commit `06af27dfa2194acb7663d37b10444948f4db9913` retains current Klawing dev `2b657380fe2d24c6223de990f31abde164c9e8db` as its first parent.
- [x] Refresh Harness gitlink and callers | Set `.harness`, `ci.yml` and `merge-deleter.yml` to exact Harness dev `674eaaf28024fc4d682797d9f7b3562a408fd33c`.
- [ ] Rebuild and reread exact work context | Verify target/base/Harness revisions, package hashes and paired instructions.
- [ ] Keep draft until implementation is complete | Preserve the user's implementation ownership and validate only the refresh work.
