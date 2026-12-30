# Form achievement catalogue

## Original request

Translated from the user's review message: “Create a list of achievements; the rare draw achievement can be one of the last ones.”

## Severity

Additive

## Priority

P3 — this is late-stage polish; the achievement system is explicitly outside the prototype.

## Context and constraints

- The GDD currently records a rare achievement for a match ending in a draw.
- The working title «Идеальное равновесие» is provisional and requires user review.
- The draw trigger is exact equality of authoritative integer `ScoreUnits`; it does not award a winner or crown.
- The catalogue must use confirmed gameplay events and preserve unresolved mechanics as open decisions.
- This task defines achievement design only. It does not implement an achievement service, unlock persistence or UI.

## Acceptance criteria

- The catalogue contains proposed names, observable triggers, unlock conditions, rarity, repeatability and visibility for each achievement.
- Every trigger is grounded in an established GDD/TDD mechanic or explicitly marked as requiring a user decision.
- The rare draw achievement is included among the late/polish achievements.
- Achievement descriptions do not alter match outcomes or imply prototype implementation.
- The user reviews and approves the catalogue before it becomes authoritative GDD content.

## Subtasks

- [ ] Inventory gameplay events and milestones | List confirmed player actions, match outcomes and rare events.
- [ ] Propose achievement categories and rarity | Group achievements and identify late/polish candidates.
- [ ] Define triggers and repeatability | Specify observable unlock conditions without inventing mechanics.
- [ ] Review catalogue with the user | Resolve names, visibility and rarity choices.
- [ ] Integrate approved achievement entries | Update the GDD after explicit user approval.

## Historical commit mappings

| Commit SHA | Original task | Subtask label | Reason |
| --- | --- | --- | --- |

## Pull-request allocation

- Unassigned — implementation and final GDD integration belong to a dedicated task branch.
