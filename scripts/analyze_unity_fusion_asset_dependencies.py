#!/usr/bin/env python3
"""Join decoded fusion recipes to plant runtime IDs and Unity visual asset candidates."""
import json
from pathlib import Path

fusion = json.loads(Path("unity-fusion-recipes-report.json").read_text(encoding="utf-8"))
assets = json.loads(Path("unity-plant-asset-correlation-report.json").read_text(encoding="utf-8"))
catalog = json.loads(Path("il2cpp-plant-runtime-catalog-report.json").read_text(encoding="utf-8"))

plants_by_id = {str(p.get("id")): p for p in assets.get("plants", [])}
plants_by_name = {p.get("plant_type"): p for p in assets.get("plants", [])}
summary_rows = []
for instance in fusion.get("recipe_summary", []):
    for row in instance.get("normalized_recipes_with_enum_names", []):
        def resolve(role):
            plant_id = row.get(role)
            plant_name = row.get(role + "_name")
            plant = plants_by_id.get(str(plant_id)) or plants_by_name.get(plant_name)
            if not plant:
                return {"id": plant_id, "name": plant_name, "asset_match_status": "no_plant_asset_record"}
            previews = plant.get("exact_preview_candidates", [])
            preferred = plant.get("preferred_asset_candidates", [])
            return {
                "id": plant_id,
                "name": plant_name,
                "asset_match_status": "exact_preview_found" if previews else (
                    "preferred_candidates_found" if preferred else "no_preferred_candidate"
                ),
                "exact_preview_candidates": previews[:5],
                "preferred_asset_candidates": preferred[:8],
            }
        summary_rows.append({
            "recipe_index": row.get("index"),
            "incoming": resolve("incoming"),
            "existing": resolve("existing"),
            "result": resolve("result"),
            "unordered": row.get("unordered"),
        })

result_status = {}
for row in summary_rows:
    result = row["result"]
    status = result.get("asset_match_status", "unknown")
    result_status[status] = result_status.get(status, 0) + 1

report = {
    "source": {
        "fusion_recipe_report": "unity-fusion-recipes-report.json",
        "plant_asset_correlation_report": "unity-plant-asset-correlation-report.json",
        "plant_runtime_catalog_report": "il2cpp-plant-runtime-catalog-report.json",
        "plant_type_enum_type_def_index": catalog.get("plant_type_enum", {}).get("type_def_index"),
    },
    "recipe_count": len(summary_rows),
    "unique_recipe_count": len({(r["incoming"]["id"], r["existing"]["id"], r["result"]["id"], r["unordered"]) for r in summary_rows}),
    "result_asset_match_status_frequency": result_status,
    "recipes": summary_rows,
    "limitations": [
        "Asset candidates are inherited from lexical/name-based plant asset correlation; they are not proof of runtime instantiation.",
        "Exact preview candidates identify named preview resources, not necessarily the in-game animation or prefab selected at runtime.",
        "The report joins decoded recipe IDs to the plant catalog and asset index; it does not infer gameplay behavior or fusion timing.",
    ],
}
Path("unity-fusion-asset-dependency-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
)
print(json.dumps({
    "recipe_count": report["recipe_count"],
    "unique_recipe_count": report["unique_recipe_count"],
    "result_asset_match_status_frequency": result_status,
    "report": "unity-fusion-asset-dependency-report.json",
}, ensure_ascii=False, indent=2))
