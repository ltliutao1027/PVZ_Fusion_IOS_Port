# Grid placement test matrix

Purpose: convert the recovered Android IL2CPP branch trace into deterministic port-side test cases. This is a specification for tests; it is **not evidence that Unity runtime tests have passed**.

## Snapshot/query semantics

| ID | Setup | Expected query result |
|---|---|---|
| Q-01 | Occupant is Unity-null, dead, or off-ground | It is not a live cell occupant |
| Q-02 | Occupant is grabbed but otherwise live | It remains visible to GetNormalPlant/GetPlantOnLayer |
| Q-03 | Normal query sees layers 0 and 1 | First live occupant with PlaceLayer < 2 wins |
| Q-04 | Support query sees both LilyPad and Pot | LilyPad wins; Pot is fallback only |
| Q-05 | Query excludes fusion target and moving occupant | Neither excluded object is returned |

## Special branches

| ID | Incoming | Setup | Expected |
|---|---:|---|---|
| GB-01 | GraveBuster 11 | no grave; any NormalPlant | Reject: missing grave |
| GB-02 | GraveBuster 11 | grave; NormalPlant null | Accept special branch |
| GB-03 | GraveBuster 11 | grave; NormalPlant present | Reject: existing NormalPlant |
| CB-01 | CoffeeBean 35 | Fly layer occupied | Reject |
| CB-02 | CoffeeBean 35 | Fly empty; NormalPlant null | Reject |
| CB-03 | CoffeeBean 35 | Fly empty; non-mushroom NormalPlant | Reject |
| CB-04 | CoffeeBean 35 | Fly empty; mushroom ID in {8,9,10,12,13,14,15,24,31,42}; state bytes 1/0/0 | Accept special branch |
| CB-05 | CoffeeBean 35 | same as CB-04, but any required state byte differs | Reject |
| G2-01 | 16, 19, 24, or 43 | GridType 2; terrain flags clear; NormalPlant null; SupportPlant null | Accept special branch |
| G2-02 | 16, 19, 24, or 43 | GridType not 2 or any recovered terrain flag set | Reject terrain gate |
| G2-03 | 16, 19, 24, or 43 | GridType 2; NormalPlant present | Reject occupancy gate |
| G2-04 | 16, 19, 24, or 43 | GridType 2; SupportPlant present | Reject occupancy gate |
| FP-01 | FlowerPot 33 | NormalPlant, SupportPlant, Pumpkin layer all null | Accept special branch |
| FP-02 | FlowerPot 33 | any one of those three query results present | Reject |
| SP-01 | Spikeweed 21 / Spikerock 46 | GridType 0; SupportPlant null; common terrain clear; Pumpkin layer empty | Accept common tail |
| SP-02 | Spikeweed 21 / Spikerock 46 | GridType not 0 | Reject terrain gate |
| SP-03 | Spikeweed 21 / Spikerock 46 | SupportPlant present | Reject occupancy gate |

## Repair call-site matrix

For the recovered call sites, the repair target is part of the behavior and must not be replaced by a generic occupant scan.

| ID | Incoming | Tested occupant | Additional gate |
|---|---:|---|---|
| PM-01 | PotatoMine 4 | NormalPlant | usable LilyPad support rejects first |
| CC-01 | CobCannon 47 | NormalPlant | Pumpkin-layer occupant must be null; then adjacent-cell validation remains |
| PK-01 | Pumpkin 30 | Pumpkin-layer occupant | GridType 2 without usable LilyPad requires NormalPlant type 43 |
| PK-02 | Pumpkin 30 | Pumpkin-layer occupant | GridType 3 requires usable FlowerPot support |
| PK-03 | Pumpkin 30 | Pumpkin-layer occupant | NormalPlant type 47 rejects |
| CM-01 | common branch | Pumpkin-layer occupant | terrain flags clear; GridType in 0..3 except 1 |
| RP-01 | any repair-capable branch | selected target null | CanPlaceOrRepair succeeds without repair |
| RP-02 | any repair-capable branch | selected target occupied; fusionTarget null; moving occupant null | allowRepair true; then exact CanRepair predicate decides |
| RP-03 | any repair-capable branch | selected target occupied; fusionTarget non-null | allowRepair false; reject |
| RP-04 | any repair-capable branch | selected target occupied; moving occupant non-null | allowRepair false; reject |

The source expression is `fusionTarget == null && movingOccupant == null`. A non-null fusion target is not itself a universal rejection: it disables repair, while an empty selected target still passes CanPlaceOrRepair.

## CanRepair predicate matrix

| ID | Setup | Expected |
|---|---|---|
| CR-01 | feature flag disabled | Reject |
| CR-02 | occupant grabbed | Reject |
| CR-03 | incoming and occupant PlantType differ | Reject |
| CR-04 | type is not 3, 1020, or 30 | Reject |
| CR-05 | MaxHealth <= 0 | Reject |
| CR-06 | type matches; feature enabled; not grabbed; CurrentHealth < floor(2*MaxHealth/3) | Accept |
| CR-07 | CurrentHealth equals floor(2*MaxHealth/3) | Reject |
| CR-08 | CurrentHealth above threshold | Reject |

## CobCannon pair matrix

| ID | Setup | Expected |
|---|---|---|
| CC-P01 | adjacent Grid absent | Reject pair |
| CC-P02 | adjacent Grid present but adjacent CanPlaceInCell(47) fails | Reject pair |
| CC-P03 | both support results null; adjacent cell passes | Accept pair |
| CC-P04 | both support results present with same PlantType; adjacent cell passes | Accept pair |
| CC-P05 | only one support result present | Reject pair |
| CC-P06 | both support results present with different PlantType | Reject pair |

## Execution status

- The rows above are expected cases to implement in executable tests.
- Current repository validation checks source/evidence consistency and this matrix's coverage labels only.
- No Unity Editor, C# compilation, or runtime test result is implied.
