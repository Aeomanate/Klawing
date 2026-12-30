# Build interactive visualization core

## Original request

Translated from the user's review message: “I see many parameters but only two interactive. Make it possible to see the effect of every parameter through an interactive selection where feasible. Build several scenes from the existing components, identify shared graphic components and scene controllers, and extract them into a reusable core library for other scenes.”

## Severity

Substantial

## Priority

P2 — the core improves design review and parameter calibration, while depending on approved mechanics and the current static scene inventory.

## Context and constraints

- Current parameter sliders provide values, but most do not drive a visible scene.
- Reuse existing scene geometry and visual components where possible; do not rebuild every diagram independently.
- Keep parameter state, scene logic and rendering responsibilities separated.
- Classify parameters that require runtime simulation or server behavior; never imply that an unimplemented mechanic is simulated.
- Tests must verify observable behavior, parameter-to-scene mapping and state transitions. Avoid source-string presence tests.
- Preserve reduced-motion and keyboard-accessibility behavior.

## Acceptance criteria

- A reusable core separates scene primitives, parameter state, mapping/controller logic and rendering.
- At least three representative scenes respond visibly and deterministically to their supported parameter controls.
- Every tester parameter is classified as directly visualized, derived from a documented model, dependent on future simulation, server/session-only, or unsuitable for a visual preview.
- Unsupported parameters display an explicit limitation and do not imply a simulated result.
- Behavioral tests cover parameter changes, boundary values, reset behavior and scene-state transitions.
- The architecture and supported mappings are documented for future scene authors.

## Subtasks

- [ ] Inventory parameters and scene links | Classify all tester parameters and identify representative scenes.
- [ ] Design reusable visualization core | Define scene, state, controller and rendering boundaries.
- [ ] Implement parameter-driven controllers | Map supported controls to deterministic scene state.
- [ ] Connect representative scenes | Demonstrate live effects in at least three existing scenes.
- [ ] Add behavioral scene tests | Verify observable changes, limits, reset and state transitions.
- [ ] Document supported parameter mappings | Record limitations and future simulation dependencies.

## Historical commit mappings

| Commit SHA | Original task | Subtask label | Reason |
| --- | --- | --- | --- |

## Pull-request allocation

- Unassigned — implementation belongs to a dedicated task branch.
