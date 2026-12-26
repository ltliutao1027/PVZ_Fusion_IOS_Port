# Plant Placement Branch Test Matrix

Purpose: freeze the native-evidence branch decisions currently represented by
`PVZGridPlacementResolver`. This is a review matrix and static source-contract
suite, not proof of runtime behavior.

## Branch matrix

| Branch | Positive path | Negative cases | Repair target / follow-up |
|---|---|---|---|
| GraveBuster (11) | hasGrave=true and NormalPlant=null | no grave; NormalPlant present | Dedicated return; no repair |
| CoffeeBean (35) | Fly layer empty; NormalPlant is mushroom ID 8,9,10,12,13,14,15,24,31,42; raw bytes 0x80/0x81/0x82 = 1/0/0 | Fly occupied; no NormalPlant; non-mushroom; any byte mismatch | Dedicated return; no repair |
| GridType-2 IDs (16,19,24,43) | terrain flags clear; GridType=2; NormalPlant=null; SupportPlant=null | any terrain flag; wrong GridType; either query occupied | Dedicated return; no repair |
| PotatoMine (4) | no usable LilyPad; CanPlaceOrRepair(NormalPlant) succeeds | usable LilyPad; occupied target without permitted repair | NormalPlant |
| CobCannon (47) | Pumpkin layer empty; CanPlaceOrRepair(NormalPlant) succeeds | Pumpkin layer occupied; NormalPlant cannot pass repair | NormalPlant, then adjacent cell must independently pass and support state must match |
| Pumpkin (30) | support/GridType route passes; NormalPlant not CobCannon; CanPlaceOrRepair(Pumpkin layer) succeeds | GridType-2 route lacks Cattail when LilyPad unusable; GridType-3 lacks usable FlowerPot; CobCannon normal occupant; repair fails | Pumpkin layer |
| FlowerPot (33) | NormalPlant, SupportPlant, Pumpkin layer all empty | any of those query results occupied | Dedicated return; no repair |
| Spikeweed/Spikerock (21/46) | GridType=0 and SupportPlant empty; common tail passes | wrong GridType; support occupied; common terrain/repair gate fails | Common Pumpkin-layer tail |
| Other common types | terrain flags clear; GridType in 0,2,3; Pumpkin-layer CanPlaceOrRepair succeeds | terrain flag; GridType outside 0..3 or =1; repair gate fails | Pumpkin layer |

## Cross-cutting repair predicate

An occupied target can be repaired only when all native conditions hold:

- Board `hasWallnutFirstAid` is enabled.
- The occupant has a HealthComponent and is not grabbed.
- Incoming type equals occupant type and is one of 3 (Wall-nut), 1020
  (Tall-nut), or 30 (Pumpkin).
- MaxHealth > 0 and CurrentHealth < floor(2 * MaxHealth / 3).
- At the placement call site, `allowRepair` is true only when both the
  fusion-target argument and moving-occupant argument are null.

An empty tested slot succeeds regardless of `allowRepair`.

## CobCannon pair predicate

Both the current cell and the adjacent cell must pass their own
`CanPlaceInCell(47,...)` check. The adjacent Grid must exist. The selected
support occupant on each side must either both be absent or both be present
with the same PlantType. This matrix helper does not itself discover the
neighboring cell or run its placement analysis.

## Automated guard

Run:

```sh
python3 scripts/test_placement_branch_contracts.py
python3 scripts/validate_ios_scaffold.py
```

The first command checks source-level branch contracts and expected call
arguments. The second checks scaffold structure and required evidence strings.
Neither command compiles C# or tests Unity runtime behavior.


## Executable Unity EditMode tests

A Unity Test Framework EditMode suite is now included at
`Assets/Tests/Editor/PVZGridPlacementResolverTests.cs`. It covers:

- Occupant query filtering and LilyPad-before-Pot support selection.
- GraveBuster, CoffeeBean, GridType-2, FlowerPot, PotatoMine and CobCannon
  placement branches.
- Pumpkin repair threshold, fusion-target suppression and moving-occupant
  suppression.
- CobCannon adjacent-grid and support-equivalence conjunction.
- The strict `CurrentHealth < floor(2 * MaxHealth / 3)` repair boundary.

The project manifest pins Unity Test Framework 1.1.33 and uses a runtime
assembly definition plus an Editor-only test assembly. To execute these tests,
open the project in Unity 2022.3.62f1, wait for package resolution and script
compilation, then open **Window > General > Test Runner**, select **EditMode**,
and run the suite.

The repository's Linux asset-analysis workflow only checks that the EditMode
suite and its expected test cases are present. It does not run Unity or execute
NUnit tests. No EditMode test pass is claimed until a Unity Editor test run
produces a result.


## Placement transaction layer

`PVZGridPlacementService` now sits between the evidence-based resolver and
the ordered `PVZGridModel` projection:

1. Analyze the requested cell without mutating state.
2. Reject any failed branch without changing the model.
3. Verify that the ordered cell snapshot exactly matches the model's PlantType
   sequence; stale or ambiguous snapshots are refused.
4. Replace the exact fusion/repair target slot, or append the resolved type.
5. Update the supplied snapshot projection in the same transaction.

CobCannon deliberately returns `RequiresAdjacentCellValidation` and performs
no mutation. Its second-cell scene ownership and two-cell commit semantics are
not assumed until the native caller/manager behavior is recovered.

The EditMode suite now also checks successful single-cell commit, exact fusion
slot replacement, stale-snapshot refusal, and CobCannon mutation deferral.
This service is a data-model integration seam; it is not yet wired into the
original Unity GridManager or a live PlantEntity collection.
