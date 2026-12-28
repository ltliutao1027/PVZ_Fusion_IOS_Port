#!/usr/bin/env python3
"""Build a focused IL2CPP gameplay system map from dump.cs signatures."""
import json, re
from collections import Counter
from pathlib import Path

dump = Path(__import__("os").environ.get("IL2CPP_DUMP_CS", "work/il2cpp-dump/dump.cs"))
if not dump.is_file():
    raise SystemExit("Missing work/il2cpp-dump/dump.cs")
lines = dump.read_text(encoding="utf-8", errors="replace").splitlines()
decl_re = re.compile(r'^\s*(?:(?:public|private|protected|internal|static|abstract|sealed|partial|readonly|\s)+)?(class|struct|enum|interface)\s+([^\s:{<]+)')
targets = {
    "Plant", "Zombie", "Bullet", "Level", "WaveManager", "ZombieSpawnData",
    "ParticleManager", "ParticlePoolManager", "Particle", "ParticleType", "BoardRow",
    "DamageSpriteComponent", "DamageSpriteStage",
    "OrderedSpawn", "GridSystem", "BoardGrid", "PlantFusionRecipes",
    "DrawCardManager", "Card", "Mower", "LawnMower", "BoardSpawner",
    "GameManager", "SpatialGrid2D", "PlantType", "ZombieType", "BulletType",
    "LevelType", "DamageType", "Layer", "BoxType", "SceneType", "GameMode",
    "ArmorType", "Team", "Board", "BoardManager", "BoardEntity",
    "Shooter", "ShootComponent", "IDamageable", "BulletHelper", "PlantEntity", "ZombieEntity",
    "SpawnData", "Sun", "SunManager", "PlantManager", "ZombieManager",
    "LevelManager", "SeedChooser", "SeedBank", "InGameUI", "HealthSlider",
    "EffectManager", "PlantEffect", "ZombieEffect", "PlantData", "ZombieData",
    "PlantFactory", "ZombieFactory", "DamageData", "Damageable",
    "PlantSpawnData", "ZombieSpawnData", "GameModeManager", "BattleManager"
}
all_types = []
active = None
depth = 0
for lineno, line in enumerate(lines, 1):
    m = decl_re.match(line)
    if m:
        kind, name = m.groups()
        item = {"kind": kind, "name": name, "line": lineno,
                "declaration": line.strip()[:500], "body_lines": []}
        all_types.append(item)
        active = item
        depth = line.count("{") - line.count("}")
        if depth <= 0 and "{" in line and kind == "enum":
            active = None
        continue
    if active is not None:
        active["body_lines"].append((lineno, line))
        depth += line.count("{") - line.count("}")
        if depth <= 0:
            active = None

type_names = {x["name"] for x in all_types}
selected = []
for item in all_types:
    name = item["name"]
    # Discover particle/effect and board-row types from the dump in addition
    # to the curated gameplay list. This is declaration evidence, not call flow.
    if (name not in targets
            and not any(name.startswith(t + ".") for t in targets)
            and not re.search(r"particle|effect|board|row", name, re.I)):
        continue
    members, fields, enum_values = [], [], []
    pending_rva = None
    for n, raw in item["body_lines"]:
        s = raw.strip()
        if not s or s in ("{", "}"):
            continue
        rva_match = re.match(r"^//\s*RVA:\s*(0x[0-9A-Fa-f]+)", s)
        if rva_match:
            pending_rva = rva_match.group(1)
            continue
        if s.startswith("//"):
            continue
        if item["kind"] == "enum":
            value = (re.match(r"^(?:public\s+)?const\s+\w+\s+([A-Za-z_][\w]*)\s*=\s*([^;,]+)", s)
                     or re.match(r"^([A-Za-z_][\w]*)\s*(?:=\s*([^,]+))?,?\s*$", s))
            if value:
                enum_values.append({"name": value.group(1), "value": value.group(2), "line": n})
            continue

        # Il2CppDumper field lines commonly end with an offset comment:
        #   private int health; // 0x18
        # Keep these separately from methods/properties so serialized gameplay
        # data (health, speed, damage, cooldowns, IDs, etc.) is not discarded.
        field_line = re.sub(r"\s*//.*$", "", s).strip()
        if "(" not in field_line and ";" in field_line:
            declaration = field_line.split(";", 1)[0].strip()
            if declaration and not declaration.startswith(("using ", "return ")):
                refs = sorted({token for token in re.findall(r"\b[A-Za-z_][A-Za-z0-9_.]*\b", declaration)
                               if token in type_names and token != name})
                fields.append({"line": n, "declaration": declaration,
                               "type_references": refs, "offset_comment": s[len(field_line):].strip()})
            continue
        if ("(" in s and ")" in s) or s.startswith("["):
            refs = sorted({token for token in re.findall(r"\b[A-Za-z_][A-Za-z0-9_.]*\b", s)
                           if token in type_names and token != name})
            members.append({"line": n, "signature": s[:600], "type_references": refs,
                            "rva": pending_rva})
            pending_rva = None
    # Classify method signatures into gameplay responsibilities. These are
    # evidence labels based on declared names, not inferred runtime call order.
    method_groups = {
        "lifecycle": r"Awake|Start|OnEnable|OnDisable|OnDestroy|Init|Initialize|Reset",
        "update_loop": r"Update|Tick|FixedUpdate|LateUpdate|OnUpdate",
        "movement": r"Move|Walk|Run|Jump|Track|Velocity|Speed|KnockBack|Push",
        "combat": r"Attack|Shoot|Fire|Throw|Hit|Damage|TakeDamage|OnTakeDamage|CanAttack",
        "health_death": r"Health|Heal|Recover|Die|Death|Alive|Dead|Revive",
        "targeting_collision": r"Target|Nearest|Overlap|Trigger|Collision|CheckPlant|CheckZombie|Blocked",
        "spawn_wave": r"Spawn|Summon|Wave|Create|Instantiate|Pool",
        "grid_board": r"Grid|Cell|Row|Column|Board|Position|Place|Remove",
        "economy_cards": r"Sun|Cost|Coin|Card|Pick|Draw|Cooldown|CD|Seed",
        "fusion": r"Fusion|Recipe|Combine|Merge|Replace",
        "animation_effect": r"Anim|Sprite|Effect|Particle|Sound",
        "particle_pool_lifecycle": r"Particle|Effect|Pool|Recycle|Release|Return|Clear|Board|Row"
    }
    grouped = {group: [] for group in method_groups}
    for entry in members:
        signature = entry["signature"]
        for group, pattern in method_groups.items():
            if re.search(pattern, signature, re.I):
                grouped[group].append(entry)
    selected.append({
        "kind": item["kind"], "name": name, "line": item["line"],
        "declaration": item["declaration"], "fields": fields[:2000],
        "members": members[:1200], "enum_values": enum_values,
        "method_groups": {k: v[:250] for k, v in grouped.items() if v}
    })

edges = []
for item in selected:
    for entry in item["fields"] + item["members"]:
        for ref in entry["type_references"]:
            label = entry.get("declaration", entry.get("signature", ""))
            edges.append({"from": item["name"], "to": ref,
                          "member": label[:240], "line": entry["line"]})
# Aggregate direct static references into graph-ready edges. These are
# declaration-level dependencies, not proof of runtime invocation.
edge_groups = {}
for edge in edges:
    key = (edge["from"], edge["to"])
    group = edge_groups.setdefault(key, {
        "from": key[0], "to": key[1], "reference_count": 0,
        "field_reference_count": 0, "member_reference_count": 0,
        "evidence_samples": []
    })
    group["reference_count"] += 1
    if "(" in edge["member"]:
        group["member_reference_count"] += 1
    else:
        group["field_reference_count"] += 1
    if len(group["evidence_samples"]) < 8:
        group["evidence_samples"].append({
            "member": edge["member"], "line": edge["line"]
        })
graph_edges = sorted(edge_groups.values(),
                     key=lambda x: (-x["reference_count"], x["from"], x["to"]))
graph_nodes = [{
    "name": item["name"], "kind": item["kind"],
    "declaration_line": item["line"],
    "field_count": len(item["fields"]),
    "member_signature_count": len(item["members"])
} for item in selected]
graph_adjacency = {}
for edge in graph_edges:
    graph_adjacency.setdefault(edge["from"], []).append({
        "target": edge["to"], "reference_count": edge["reference_count"],
        "field_reference_count": edge["field_reference_count"],
        "member_reference_count": edge["member_reference_count"]
    })

# Cross-system relationship candidates are built from concrete field/member
# references and method-name evidence. They are hypotheses, not runtime call flow.
system_nodes = {x["name"]: x for x in selected}
relationship_specs = [
    ("Plant", "Bullet", r"Shoot|Fire|Attack|Bullet|Projectile", "plant_attack_projectile"),
    ("Bullet", "Zombie", r"Hit|Damage|Target|Collision|Zombie", "projectile_hit_zombie"),
    ("Zombie", "Plant", r"Attack|Damage|Target|Plant|Eat", "zombie_attack_plant"),
    ("Plant", "BoardGrid", r"Grid|Cell|Place|Row|Column|Board", "plant_board_placement"),
    ("Zombie", "SpatialGrid2D", r"Grid|Nearest|Overlap|Target|Position", "zombie_spatial_lookup"),
    ("BoardSpawner", "Zombie", r"Spawn|Summon|Create|Wave|Zombie", "wave_spawn_zombie"),
    ("Card", "Plant", r"Plant|Seed|Pick|Place|Cost|Card", "card_select_plant"),
    ("DrawCardManager", "Card", r"Draw|Card|Seed|Pick|Cooldown", "draw_card_flow"),
    ("PlantFusionRecipes", "Plant", r"Fusion|Recipe|Combine|Merge|Plant", "plant_fusion_recipe"),
    ("Sun", "Card", r"Sun|Cost|Coin|Buy|Card", "sun_card_cost"),
]
relationship_candidates = []
for source, target, pattern, relation in relationship_specs:
    src = system_nodes.get(source)
    dst = system_nodes.get(target)
    if not src or not dst:
        relationship_candidates.append({
            "source": source, "target": target, "relation": relation,
            "status": "endpoint_type_unmatched",
            "evidence": [], "confidence": "unavailable"
        })
        continue
    evidence = []
    direct_field_refs = 0
    direct_member_refs = 0
    source_name_hits = 0
    # Direct type references are collected from both endpoints. Keyword-only
    # matches are restricted to source-side members to avoid inflating the
    # relationship with unrelated target-side method names.
    for owner_name, peer_name, owner in ((source, target, src), (target, source, dst)):
        for entry in owner["fields"] + owner["members"]:
            text_value = entry.get("declaration", entry.get("signature", ""))
            refs = entry.get("type_references", [])
            direct = peer_name in refs
            is_field = "declaration" in entry
            name_hit = owner_name == source and not is_field and bool(re.search(pattern, text_value, re.I))
            if direct or name_hit:
                if direct and is_field:
                    direct_field_refs += 1
                elif direct:
                    direct_member_refs += 1
                if name_hit:
                    source_name_hits += 1
                evidence.append({
                    "owner_type": owner_name,
                    "peer_type": peer_name,
                    "evidence_kind": ("direct_field_type_reference" if direct and is_field
                                      else "direct_member_type_reference" if direct
                                      else "source_member_name_pattern"),
                    "line": entry["line"],
                    "member": text_value[:240],
                    "direct_type_reference": direct,
                    "name_pattern_match": name_hit
                })
    direct_evidence = direct_field_refs + direct_member_refs > 0
    owner_evidence_counts = Counter(item["owner_type"] for item in evidence)
    peer_direction_counts = Counter(
        "source_to_target" if item["owner_type"] == source else "target_to_source"
        for item in evidence
    )
    direct_owner_counts = Counter(
        item["owner_type"] for item in evidence if item["direct_type_reference"]
    )
    relationship_candidates.append({
        "source": source, "target": target, "relation": relation,
        "status": "candidate_with_signature_evidence" if evidence else "no_signature_evidence",
        "evidence_count": len(evidence),
        "direct_field_reference_count": direct_field_refs,
        "direct_member_reference_count": direct_member_refs,
        "source_name_pattern_count": source_name_hits,
        "evidence": evidence[:60],
        "confidence": ("static_type_reference" if direct_evidence
                       else "source_name_pattern_only" if evidence else "none"),
        "runtime_call_order_verified": False,
        "evidence_direction_counts": dict(peer_direction_counts),
        "evidence_owner_type_counts": dict(owner_evidence_counts),
        "direct_reference_owner_type_counts": dict(direct_owner_counts),
        "evidence_quality_summary": {
            "direct_type_reference_evidence": direct_field_refs + direct_member_refs,
            "source_member_name_only_evidence": source_name_hits,
            "tier": ("direct_static_type_link" if direct_evidence
                     else "keyword_name_candidate" if evidence else "no_evidence")
        }
    })

relationship_candidate_summary = {
    "candidate_relation_count": sum(1 for item in relationship_candidates if item.get("evidence_count", 0)),
    "relations_with_direct_static_type_links": sum(1 for item in relationship_candidates if item.get("confidence") == "static_type_reference"),
    "keyword_only_relation_count": sum(1 for item in relationship_candidates if item.get("confidence") == "source_name_pattern_only"),
    "relations_without_signature_evidence": sum(1 for item in relationship_candidates if item.get("confidence") == "none"),
    "total_direct_field_reference_evidence": sum(item.get("direct_field_reference_count", 0) for item in relationship_candidates),
    "total_direct_member_reference_evidence": sum(item.get("direct_member_reference_count", 0) for item in relationship_candidates),
    "total_keyword_name_evidence": sum(item.get("source_name_pattern_count", 0) for item in relationship_candidates),
    "runtime_call_order_verified": False,
    "note": "Counts summarize static declaration-level links and name-pattern candidates; they do not represent runtime invocation counts."
}

report = {
    "source": str(dump),
    "dump_cs_bytes": dump.stat().st_size,
    "dump_line_count": len(lines),
    "all_type_declarations": len(all_types),
    "type_kind_counts": dict(Counter(x["kind"] for x in all_types)),
    "target_type_names": sorted(targets),
    "matched_target_type_count": len(selected),
    "systems": selected,
    "type_reference_edges": edges,
    "graph_nodes": graph_nodes,
    "graph_edges": graph_edges,
    "graph_adjacency": graph_adjacency,
    "graph_summary": {
        "node_count": len(graph_nodes),
        "aggregated_edge_count": len(graph_edges),
        "raw_reference_count": len(edges),
        "nodes_with_outgoing_references": len(graph_adjacency),
        "highest_out_degree_nodes": sorted(
            [{"name": name, "outgoing_edge_count": len(items),
              "outgoing_reference_count": sum(x["reference_count"] for x in items)}
             for name, items in graph_adjacency.items()],
            key=lambda x: (-x["outgoing_edge_count"], -x["outgoing_reference_count"], x["name"])
        )[:15]
    },
    "relationship_candidates": relationship_candidates,
    "relationship_candidate_summary": relationship_candidate_summary,
    "system_role_summary": {
        "combat_types": [x["name"] for x in selected if x["name"] in {"Plant", "Zombie", "Bullet", "Shooter", "IDamageable", "BulletHelper", "PlantEntity", "ZombieEntity"}],
        "board_types": [x["name"] for x in selected if x["name"] in {"Board", "BoardGrid", "GridSystem", "SpatialGrid2D", "BoardSpawner", "LawnMower", "Mower"}],
        "spawn_types": [x["name"] for x in selected if x["name"] in {"BoardSpawner", "SpawnData", "ZombieSpawnData", "OrderedSpawn", "WaveManager"}],
        "economy_types": [x["name"] for x in selected if x["name"] in {"Card", "DrawCardManager", "Sun", "SunManager", "SeedChooser", "SeedBank"}],
        "fusion_types": [x["name"] for x in selected if "Fusion" in x["name"] or "Recipe" in x["name"]],
        "effect_types": [x["name"] for x in selected if "Effect" in x["name"]]
    },
    "limitations": [
        "This is a static map of Il2CppDumper declarations and visible signatures, not runtime call-flow reconstruction.",
        "Field declarations and offsets are static metadata; they do not by themselves provide runtime values or method bodies.",
        "A missing target class may be renamed, nested, stripped, or absent from the selected binary."
    ]
}
Path("il2cpp-gameplay-system-map-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "matched_target_type_count": len(selected),
    "matched_names": [x["name"] for x in selected],
    "field_count": sum(len(x["fields"]) for x in selected),
    "member_signature_count": sum(len(x["members"]) for x in selected),
    "type_reference_edge_count": len(edges),
    "enum_value_count": sum(len(x["enum_values"]) for x in selected)
}, ensure_ascii=False, indent=2))
