#!/usr/bin/env python3
"""Static source-contract tests for the recovered plant-placement branch matrix.

These checks prevent accidental drift in the evidence-backed C# reconstruction.
They do NOT execute C#, compile Unity assemblies, or prove runtime parity.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "ios-port/Assets/Scripts/Core"
resolver = (CORE / "PVZGridPlacementResolver.cs").read_text(encoding="utf-8")
catalog = (CORE / "PVZPlantPlacementCatalog.cs").read_text(encoding="utf-8")


def section(source: str, start: str, end: str) -> str:
    a = source.index(start)
    b = source.index(end, a + len(start))
    return source[a:b]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit("PLACEMENT CONTRACT FAILED: " + message)


# Dedicated branch outcomes and the exact occupant query used by each branch.
grave = section(resolver, "if (type == 11)", "if (type == 35)")
require("!cell.HasGrave" in grave, "GraveBuster must require hasGrave.")
require("result.NormalPlant != null" in grave, "GraveBuster must reject an existing NormalPlant.")
require("RejectedExistingNormalPlant" in grave, "GraveBuster rejection status drifted.")

coffee = section(resolver, "if (type == 35)", "if (PVZPlantPlacementCatalog.IsSpecialGridTypeTwoPlant(type))")
for token in ("result.FlyLayerPlant != null", "result.NormalPlant == null",
              "IsMushroom(result.NormalPlant.PlantType)", "NativeState80",
              "NativeState81", "NativeState82"):
    require(token in coffee, "CoffeeBean gate missing: " + token)

special = section(resolver, "if (PVZPlantPlacementCatalog.IsSpecialGridTypeTwoPlant(type))",
                  "// Common branch:")
for token in ("cell.GridType != 2", "result.NormalPlant != null",
              "result.SupportPlant != null"):
    require(token in special, "GridType-2 special gate missing: " + token)
require("plantType == 16" in catalog and "plantType == 19" in catalog and
        "plantType == 24" in catalog and "plantType == 43" in catalog,
        "GridType-2 allowlist must be exactly represented by IDs 16,19,24,43.")
require("plantType == 39" not in catalog, "Stale ID 39 must not re-enter GridType-2 allowlist.")

potato = section(resolver, "if (type == 4)", "if (type == 47)")
require("result.IsLilyPadSupportUsable" in potato, "PotatoMine LilyPad rejection missing.")
require("CanPlaceOrRepair(result.NormalPlant, type," in potato,
        "PotatoMine repair target must be NormalPlant.")
require("result.FusionTarget == null && movingOccupant == null" in potato,
        "PotatoMine repair allowance must require both references null.")

cob = section(resolver, "if (type == 47)", "if (type == 30)")
require("result.PumpkinPlant != null" in cob, "CobCannon must reject occupied Pumpkin layer.")
require("CanPlaceOrRepair(result.NormalPlant, type," in cob,
        "CobCannon repair target must be NormalPlant.")
require("RequiresAdjacentCellValidation" in cob,
        "CobCannon must retain separate adjacent-cell validation.")

pumpkin = section(resolver, "if (type == 30)", "if (type == 21 || type == 46)")
require("CanPlaceOrRepair(result.PumpkinPlant, type," in pumpkin,
        "Pumpkin repair target must be Pumpkin layer.")
require("result.NormalPlant.PlantType != 43" in pumpkin,
        "GridType-2 Pumpkin route must require Cattail 43 when LilyPad is unusable.")
require("result.NormalPlant.PlantType == 47" in pumpkin,
        "Pumpkin must reject CobCannon NormalPlant.")

flowerpot = section(resolver, "if (type == 33)", "if (PVZPlantPlacementCatalog.IsSpecialGridTypeTwoPlant(type))")
for token in ("result.NormalPlant != null", "result.SupportPlant != null",
              "result.PumpkinPlant != null"):
    require(token in flowerpot, "FlowerPot empty-cell gate missing: " + token)

common = section(resolver, "bool allowCommonRepair", "return result;")
require("CanPlaceOrRepair(result.PumpkinPlant, type," in common,
        "Common tail repair target must be Pumpkin layer.")
require("result.FusionTarget == null && movingOccupant == null" in common,
        "Common repair allowance must require both references null.")

# Repair predicate and CobCannon two-cell conjunction.
repair = section(catalog, "public static bool CanRepair(", "/// <summary>")
for token in ("!wallnutFirstAidEnabled", "isBeingGrabbed",
              "incomingPlantType != occupantPlantType", "incomingPlantType != 3",
              "incomingPlantType != 1020", "incomingPlantType != 30",
              "maxHealth <= 0f", "currentHealth < repairThreshold"):
    require(token in repair, "CanRepair prerequisite missing: " + token)

pair = section(resolver, "public static bool CanCompleteCobCannonPair(", "/// <summary>")
for token in ("adjacentGridExists", "adjacentCellPlacementAccepted",
              "HasEquivalentSupportOccupant"):
    require(token in pair, "CobCannon pair conjunction missing: " + token)

# Layer map guardrails: CoffeeBean is Fly; Cattail is Water.
layer_map = section(catalog, "public static PVZPlaceLayer GetPlaceLayer(", "/// <summary>")
require("case 35: return PVZPlaceLayer.Fly;" in layer_map,
        "CoffeeBean (35) must map to Fly.")
require("case 43: return PVZPlaceLayer.Water;" in layer_map,
        "Cattail (43) must map to Water.")

print("PASS: placement branch source contracts (GraveBuster, CoffeeBean, GridType-2, PotatoMine, CobCannon, Pumpkin, FlowerPot, common tail, repair, adjacency, layer map).")
print("LIMIT: static source assertions only; no C# execution, Unity compilation, or runtime parity.")
