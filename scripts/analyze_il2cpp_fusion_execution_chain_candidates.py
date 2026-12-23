#!/usr/bin/env python3
"""Build a conservative fusion-to-plant-lifecycle evidence chain from IL2CPP metadata."""
import json
import re
from pathlib import Path

BRIDGE = Path("unity-il2cpp-fusion-evidence-bridge-report.json")
REFERENCE = Path("il2cpp-combat-core-reference-map-report.json")
OUT = Path("il2cpp-fusion-execution-chain-candidates-report.json")

def load(path):
    if not path.is_file():
        raise SystemExit(f"Required evidence report missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))

bridge = load(BRIDGE)
reference = load(REFERENCE)
methods = bridge.get("il2cpp_fusion_entrypoint_evidence", {}).get("candidate_methods", []) or []
edges = bridge.get("il2cpp_fusion_related_static_reference_edges", []) or []
by_owner = {}
for method in methods:
    by_owner.setdefault(method.get("type_name", ""), []).append(method)

stages = [
    {
        "stage_id": "fusion_ui_entry",
        "purpose": "融合界面入口与卡片交互候选",
        "owners": ["InGameUI", "Card"],
        "terms": ["ShowCardFusions", "RefreshFusionList", "Card"],
    },
    {
        "stage_id": "recipe_match",
        "purpose": "配方材料匹配候选",
        "owners": ["PlantFusionRecipes", "PlantFusionRecipes.Recipe"],
        "terms": ["UsesMaterial", "PlantFusionRecipes"],
    },
    {
        "stage_id": "card_to_plant",
        "purpose": "卡片与植物类型解析/创建候选",
        "owners": ["Plant"],
        "terms": ["TryUseCard", "get_PreviewType", "get_PotType", "get_PumpkinType"],
    },
    {
        "stage_id": "board_lifecycle",
        "purpose": "植物进入战场生命周期候选",
        "owners": ["Board", "Plant", "PlantEntity", "PlantManager", "PlantFactory"],
        "terms": ["OnPlantCreate", "PlantEntity", "PlantManager", "PlantFactory"],
    },
]
stage_results = []
for stage in stages:
    selected = []
    for owner in stage["owners"]:
        for method in by_owner.get(owner, []):
            signature = method.get("signature", "")
            if any(term.lower() in signature.lower() for term in stage["terms"]):
                selected.append({
                    "owner": owner,
                    "line": method.get("line"),
                    "signature": signature,
                    "relevance_score": method.get("relevance_score"),
                    "evidence_labels": method.get("evidence_labels", []),
                    "type_references": method.get("type_references", []),
                })
    related_edges = []
    for edge in edges:
        sig = edge.get("member_signature", "")
        if any(owner in (edge.get("source_type"), edge.get("target_type")) for owner in stage["owners"]):
            if any(term.lower() in sig.lower() for term in stage["terms"]):
                related_edges.append(edge)
    stage_results.append({
        "stage_id": stage["stage_id"],
        "purpose": stage["purpose"],
        "candidate_method_count": len(selected),
        "candidate_methods": selected,
        "matching_static_reference_edge_count": len(related_edges),
        "matching_static_reference_edges": related_edges[:80],
        "evidence_status": "signature_and_declared_type_reference_candidates",
    })

links = []
for left, right in zip(stage_results, stage_results[1:]):
    left_refs = {t for m in left["candidate_methods"] for t in (m.get("type_references") or [])}
    right_owners = {m["owner"] for m in right["candidate_methods"]}
    shared = sorted(left_refs & right_owners)
    links.append({
        "from_stage": left["stage_id"],
        "to_stage": right["stage_id"],
        "shared_declared_type_names": shared,
        "link_strength": "shared_type_reference" if shared else "no_direct_shared_type_reference_found",
        "interpretation": "元数据类型引用关联；不是方法体调用或运行时先后关系。",
    })

report = {
    "title": "Fusion execution chain candidates from IL2CPP metadata",
    "source_reports": [str(BRIDGE), str(REFERENCE)],
    "recipe_count": bridge.get("summary", {}).get("recipe_count"),
    "stages": stage_results,
    "adjacent_stage_type_links": links,
    "summary": {
        "stage_count": len(stage_results),
        "stages_with_candidate_methods": sum(bool(x["candidate_method_count"]) for x in stage_results),
        "candidate_method_count": sum(x["candidate_method_count"] for x in stage_results),
        "matching_static_reference_edge_count": sum(x["matching_static_reference_edge_count"] for x in stage_results),
        "adjacent_links_with_shared_type": sum(x["link_strength"] == "shared_type_reference" for x in links),
    },
    "limitations": [
        "This report correlates method signatures, declared type references, and static reference-map edges only.",
        "A stage sequence is an analysis hypothesis, not a reconstructed method-body call graph or proven runtime order.",
        "A missing shared type reference does not prove that no runtime relationship exists.",
        "Recipe serialization and matching assets/controllers do not prove that a particular fusion was executed.",
    ],
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"output": str(OUT), "summary": report["summary"],
                  "stage_candidate_counts": {x["stage_id"]: x["candidate_method_count"] for x in stage_results}},
                 ensure_ascii=False, indent=2))
