#!/usr/bin/env python3
"""Identify evidence-backed combat/fusion interaction pipeline candidates."""
import json
from collections import defaultdict
from pathlib import Path

SOURCE = Path("il2cpp-combat-core-pairwise-interaction-report.json")
OUT = Path("il2cpp-combat-core-pipeline-candidates-report.json")
if not SOURCE.exists():
    raise SystemExit(f"Required report missing: {SOURCE}")
data = json.loads(SOURCE.read_text(encoding="utf-8"))
pairs = {(x["source_type"], x["target_type"]): x
         for x in data.get("all_directed_type_pairs", [])}
patterns = [
    ("plant_attack_projectile", ["Shooter", "Bullet", "Zombie"],
     "植物射击到子弹，再关联僵尸的候选链"),
    ("zombie_attack_plant", ["Zombie", "Plant"],
     "僵尸攻击植物的候选关系"),
    ("bullet_plant_interaction", ["Bullet", "Plant"],
     "子弹与植物发生命中、反弹或其他交互的候选关系"),
    ("bullet_zombie_interaction", ["Bullet", "Zombie"],
     "子弹与僵尸发生命中或攻击交互的候选关系"),
    ("board_spawn_zombie", ["Board", "BoardSpawner", "Zombie"],
     "战场经生成器关联僵尸的候选链"),
    ("spawner_zombie_entity", ["BoardSpawner", "ZombieEntity"],
     "生成器与僵尸实体的候选关系"),
    ("ui_fusion_card", ["InGameUI", "Card"],
     "游戏界面与卡片、融合入口的候选关系"),
    ("board_plant_lifecycle", ["Board", "Plant"],
     "战场与植物创建、死亡等生命周期候选关系"),
]
results = []
for key, nodes, description in patterns:
    legs = []
    complete = True
    for a, b in zip(nodes, nodes[1:]):
        edge = pairs.get((a, b))
        if not edge:
            complete = False
            break
        legs.append({
            "from": a, "to": b,
            "edge_count": edge["edge_count"],
            "categorized_edge_count": edge["categorized_edge_count"],
            "category_counts": edge["category_counts"],
            "member_signature_samples": edge["member_signature_samples"],
        })
    if complete:
        results.append({
            "pipeline_id": key, "node_sequence": nodes,
            "description": description, "all_legs_present": True,
            "total_edge_count": sum(x["edge_count"] for x in legs),
            "total_categorized_edge_count": sum(x["categorized_edge_count"] for x in legs),
            "legs": legs,
        })
results.sort(key=lambda x: (-x["total_categorized_edge_count"],
                            -x["total_edge_count"], x["pipeline_id"]))
out = {
    "source_report": str(SOURCE),
    "candidate_pattern_count": len(patterns),
    "supported_pipeline_candidate_count": len(results),
    "supported_pipeline_candidates": results,
    "limitations": [
        "A pipeline is a sequence of supported directed type-reference pairs, not a proven runtime call chain.",
        "Missing pairwise edges do not prove that a behavior is absent; references may be indirect, inherited, or hidden in method bodies.",
        "Use these candidates to prioritize deeper metadata, native-code, and runtime validation."
    ]
}
OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Wrote {OUT}: {len(results)} supported pipeline candidates")
