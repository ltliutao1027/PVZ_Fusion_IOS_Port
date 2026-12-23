#!/usr/bin/env python3
"""Correlate fusion and plant lifecycle signatures using IL2CPP metadata only."""
import json
import re
from pathlib import Path

BRIDGE = Path("unity-il2cpp-fusion-evidence-bridge-report.json")
REFERENCE = Path("il2cpp-combat-core-reference-map-report.json")
SYSTEM = Path("il2cpp-gameplay-system-map-report.json")
OUT = Path("il2cpp-fusion-execution-chain-candidates-report.json")

def load(path):
    if not path.is_file():
        raise SystemExit(f"Required evidence report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))

bridge, reference, system = load(BRIDGE), load(REFERENCE), load(SYSTEM)
bridge_methods = bridge.get("il2cpp_fusion_entrypoint_evidence", {}).get("candidate_methods", []) or []
static_edges = reference.get("static_reference_edges", []) or []
known_types = {x.get("name", "") for x in system.get("systems", []) if x.get("name")}
known_types.update({"PlantType", "Card", "Plant", "PlantEntity", "FusionRecipeDisplay",
                    "PlantFusionRecipes", "PlantFusionRecipes.Recipe", "Board", "InGameUI"})

# Keep the full declared method inventory for the relevant owners. The IL2CPP
# dump contains declaration/signature evidence, not executable method bodies.
owners = {"InGameUI", "Card", "PlantFusionRecipes", "PlantFusionRecipes.Recipe",
          "Plant", "Board", "PlantEntity", "PlantManager", "PlantFactory"}
all_methods = {}
for declaration in system.get("systems", []):
    owner = declaration.get("name", "")
    if owner not in owners:
        continue
    for member in declaration.get("members", []):
        signature = member.get("signature", "")
        line = member.get("line")
        if not signature:
            continue
        key = (owner, line, signature)
        all_methods[key] = {
            "owner": owner, "line": line, "signature": signature,
            "type_references": member.get("type_references", []) or [],
            "source": "gameplay_system_map_member_declaration",
        }
for method in bridge_methods:
    key = (method.get("type_name", ""), method.get("line"), method.get("signature", ""))
    if key in all_methods:
        all_methods[key]["bridge_relevance_score"] = method.get("relevance_score")
        all_methods[key]["bridge_evidence_labels"] = method.get("evidence_labels", [])

stages = [
    ("fusion_ui_entry", "融合界面入口与卡片交互候选", ["InGameUI", "Card"],
     ["ShowCardFusions", "RefreshFusionList", "ShowFusionDetails", "HideFusionDetails",
      "InitUnlockedFusions", "CreateCard", "MoveCardToSeed", "OnCardUsedInConveyBelt"]),
    ("recipe_match", "配方材料匹配与配方展示候选", ["PlantFusionRecipes", "PlantFusionRecipes.Recipe"],
     ["UsesMaterial", "PlantFusionRecipes", "FusionRecipeDisplay"]),
    ("card_to_plant", "卡片到植物类型解析及植物对象候选", ["Plant"],
     ["TryUseCard", "get_PreviewType", "get_PotType", "get_PumpkinType", "OnMix", "OnCreate"]),
    ("board_lifecycle", "植物注册、创建和战场生命周期候选", ["Board", "PlantEntity", "Plant"],
     ["OnPlantCreate", "OnPlantDie", "RegisterPlant", "UnregisterPlant", "PlantEntity",
      "OnCreate", "add_Removed", "remove_Removed"]),
]

def signature_tokens(signature):
    tokens = set()
    for name in known_types:
        if name and re.search(r"(?<![A-Za-z0-9_])" + re.escape(name) + r"(?![A-Za-z0-9_])", signature):
            tokens.add(name)
    return tokens

stage_results = []
for stage_id, purpose, stage_owners, terms in stages:
    selected = []
    for method in all_methods.values():
        if method["owner"] not in stage_owners:
            continue
        sig = method["signature"]
        if any(term.lower() in sig.lower() for term in terms):
            row = dict(method)
            row["signature_type_tokens"] = sorted(signature_tokens(sig))
            selected.append(row)
    selected.sort(key=lambda x: (x.get("line") or 0, x["owner"], x["signature"]))
    matching_edges = [
        edge for edge in static_edges
        if (edge.get("source_type") in stage_owners or edge.get("target_type") in stage_owners)
        and any(term.lower() in edge.get("member_signature", "").lower() for term in terms)
    ]
    stage_results.append({
        "stage_id": stage_id, "purpose": purpose,
        "candidate_method_count": len(selected), "candidate_methods": selected,
        "matching_static_reference_edge_count": len(matching_edges),
        "matching_static_reference_edges": matching_edges[:100],
        "evidence_status": "declared_method_signatures_and_static_type_references",
    })

links = []
for left, right in zip(stage_results, stage_results[1:]):
    left_tokens = {t for m in left["candidate_methods"] for t in m["signature_type_tokens"]}
    right_tokens = {t for m in right["candidate_methods"] for t in m["signature_type_tokens"]}
    shared = sorted(left_tokens & right_tokens)
    # Show the exact signature pairs that share a declared type token.
    pairs = []
    for lm in left["candidate_methods"]:
        for rm in right["candidate_methods"]:
            common = sorted(set(lm["signature_type_tokens"]) & set(rm["signature_type_tokens"]))
            if common:
                pairs.append({
                    "shared_types": common,
                    "left": {"owner": lm["owner"], "line": lm.get("line"), "signature": lm["signature"]},
                    "right": {"owner": rm["owner"], "line": rm.get("line"), "signature": rm["signature"]},
                })
    links.append({
        "from_stage": left["stage_id"], "to_stage": right["stage_id"],
        "shared_signature_type_names": shared,
        "signature_pair_count": len(pairs), "signature_pairs": pairs[:80],
        "link_strength": "shared_signature_type_only" if shared else "no_shared_signature_type_found",
        "interpretation": "共享参数/返回/字段类型的声明级关联；不代表一个方法调用另一个方法。",
    })

report = {
    "title": "Fusion execution chain candidates from IL2CPP declaration evidence",
    "source_reports": [str(BRIDGE), str(REFERENCE), str(SYSTEM)],
    "recipe_count": bridge.get("summary", {}).get("recipe_count"),
    "stages": stage_results,
    "adjacent_stage_type_links": links,
    "summary": {
        "stage_count": len(stage_results),
        "stages_with_candidate_methods": sum(bool(x["candidate_method_count"]) for x in stage_results),
        "candidate_method_count": sum(x["candidate_method_count"] for x in stage_results),
        "matching_static_reference_edge_count": sum(x["matching_static_reference_edge_count"] for x in stage_results),
        "adjacent_links_with_shared_type": sum(bool(x["shared_signature_type_names"]) for x in links),
        "signature_pair_count": sum(x["signature_pair_count"] for x in links),
    },
    "limitations": [
        "IL2CPP dump signatures and declared type references are metadata, not method-body call instructions.",
        "Shared parameter or return types establish a structural relationship only, not invocation or runtime order.",
        "The dump may contain duplicate or partial declarations; records are deduplicated by owner, line, and signature.",
        "Recipe serialization and matching assets/controllers do not prove that a particular fusion was executed.",
    ],
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
print(json.dumps({"output": str(OUT), "summary": report["summary"],
                  "stage_candidate_counts": {x["stage_id"]: x["candidate_method_count"] for x in stage_results},
                  "shared_types": {x["from_stage"] + "->" + x["to_stage"]: x["shared_signature_type_names"] for x in links}},
                 ensure_ascii=False, indent=2))
