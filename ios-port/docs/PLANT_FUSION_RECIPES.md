# Recovered PlantFusionRecipes asset

## Source and extraction status

- Unity archive: `resources.assets` inside the Android game's `data.unity3d`.
- Unity version: `2022.3.62f1c1`.
- Serialized object: `NewPVZ.PlantFusionRecipes`, path ID `211268`, object name
  `PlantFusionRecipes`.
- Extraction: Unity asset analysis workflow #325, artifact
  `pvz-unity-assets-analysis`; report `unity-fusion-recipes-report.json`.
- Result: one matching ScriptableObject instance, 23 recipe entries, all three
  PlantType enum values resolved against NewPVZ TypeDefIndex 14315.
- The recipe schema's comments define `incoming` as the plant in the player's
  hand and `existing` as the plant on the grid that will be replaced.

## Complete recovered recipe table

| # | Incoming (hand) | Existing (grid) | Result | Unordered |
| ---: | --- | --- | --- | --- |
| 0 | Sunflower | Sunflower | TwinSunflower | No |
| 1 | Peashooter | Peashooter | Repeater | No |
| 2 | Peashooter | Repeater | GatlingPea | Yes |
| 3 | Peashooter | Sunflower | PeaSunFlower | Yes |
| 4 | Peashooter | CherryBomb | CherryShooter | Yes |
| 5 | Peashooter | Wallnut | PeaNut | Yes |
| 6 | Peashooter | PotatoMine | PeaMine | Yes |
| 7 | Peashooter | Chomper | PeaChomper | Yes |
| 8 | Sunflower | CherryBomb | SunBomb | Yes |
| 9 | Sunflower | Wallnut | SunNut | Yes |
| 10 | Sunflower | PotatoMine | SunMine | Yes |
| 11 | Sunflower | Chomper | SunChomper | Yes |
| 12 | CherryBomb | Wallnut | CherryNut | Yes |
| 13 | CherryBomb | PotatoMine | CherryMine | Yes |
| 14 | CherryBomb | Chomper | CherryChomper | Yes |
| 15 | Wallnut | PotatoMine | PotatoNut | Yes |
| 16 | Wallnut | Chomper | NutChomper | Yes |
| 17 | Chomper | PotatoMine | PotatoChomper | Yes |
| 18 | Peashooter | GatlingPea | SuperGatling | Yes |
| 19 | Wallnut | PeaChomper | SuperChomper | Yes |
| 20 | Peashooter | NutChomper | SuperChomper | Yes |
| 21 | Chomper | PeaNut | SuperChomper | Yes |
| 22 | Wallnut | Wallnut | Tallnut | Yes |

## Rule interpretation

- 23 unique serialized recipe tuples were recovered; no duplicate tuple was
  reported.
- 21 recipes set `unordered = true`; 2 recipes set it to false.
- For an unordered recipe, the native EntityManager constructor inserts both
  `(incoming, existing) -> result` and
  `(existing, incoming) -> result` into the runtime dictionary.
- For the two ordered recipes, only the listed orientation is inserted.
- Three different recipe pairs produce `SuperChomper`.
- The same-type `Wallnut + Wallnut -> Tallnut` recipe is explicitly unordered.

## Implementation guidance

A reimplementation should load this table as data rather than hard-code a
universal commutative fusion rule. For each row, register the forward pair; if
and only if `unordered` is true, register the reverse pair. Preserve the
incoming/existing roles for ordered rows.

The extracted recipe asset is strong evidence for the configured fusion table.
It does not by itself establish all placement rejection rules, costs, effects,
or the complete lifecycle side effects in `CreateResolvedPlant`; those remain
separate runtime contracts to reconstruct.
