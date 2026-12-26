# Plant Runtime Evidence Boundaries

This note separates similarly named legacy and NewPVZ runtime types. It is intended to prevent accidental reuse of legacy fields or behavior in the NewPVZ port.

## Two distinct plant hierarchies

### Legacy plant

- Type: `Plant`, TypeDefIndex 1040.
- Base type: `Entity`.
- Recovered fields include:
  - `thePlantColumn` (int)
  - `thePlantRow` (int)
  - `thePlantType` (PlantType)
  - `theLilyType` (PlantType)
  - `thePlantHealth`, `thePlantMaxHealth`, `thePlantStage`, and other legacy gameplay state.
- Recovered methods include `TryUseCard(PlantType, out Plant)` and `OnMix(Plant, Plant)`.

These fields belong to the legacy hierarchy. They are not evidence that NewPVZ plants expose the same members.

### NewPVZ plant entity

- Type: `NewPVZ.PlantEntity`, TypeDefIndex 14322.
- Base type: `NewPVZ.GameEntity`.
- Confirmed fields:
  - `thePlantType` (PlantType)
  - private `Removed` event backing field of type `Action<PlantEntity>`
- Confirmed event accessors: `add_Removed`, `remove_Removed`.
- No direct row/column fields are established by the recovered declaration currently inspected.

Do not copy `thePlantColumn` / `thePlantRow` from legacy `Plant` into a NewPVZ adapter without further evidence.

## NewPVZ cell and board declarations

- `NewPVZ.Grid` owns `gridType` and `List<PlantEntity> plants`.
- `NewPVZ.Board` owns `Grid[,] grids`, entity lists, and declares:
  - `TryGetGrid(int column, int row, out Grid grid)`
  - `RegisterPlant(PlantEntity plant)`
  - `UnregisterPlant(PlantEntity plant)`
- `NewPVZ.GridManager` exposes spatial conversion, screen-point lookup, terrain assignment, and sorting APIs.

These declarations support the broad division of responsibilities but do not reveal the bodies of the methods.

## Evidence status

| Question | Status |
|---|---|
| Does NewPVZ Grid hold PlantEntity occupants? | Confirmed by field declaration |
| Does NewPVZ Board own a 2D Grid array? | Confirmed by field declaration |
| Do RegisterPlant/UnregisterPlant exist? | Confirmed by method declarations |
| Does NewPVZ PlantEntity expose row/column fields? | Not established |
| How does Board find a plant's cell? | Unresolved |
| Does registration subscribe to PlantEntity.Removed? | Unresolved |
| Does registration also add to Board.plants? | Plausible from fields/API, but method body not recovered |
| Exact removal semantics and duplicate handling? | Unresolved |
| Exact cell occupancy and support-layer rules? | Unresolved |

## Implementation guardrails

1. Keep the old `Plant` and NewPVZ `PlantEntity` adapters separate.
2. Do not implement NewPVZ Board registration based on legacy row/column fields.
3. Do not assume registration subscribes to `Removed` until method-body or cross-reference evidence confirms it.
4. Recover constructor/lifecycle and method callsites or native bodies for Board and Grid before implementing side effects.
5. The current `PVZGridModel` and `PVZPlantFusionService` remain port-side simplified logic, not a faithful implementation of NewPVZ Grid/Board.
