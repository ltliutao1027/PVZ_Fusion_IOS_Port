#!/usr/bin/env python3
"""Build a focused IL2CPP gameplay system map from dump.cs signatures."""
import json, re
from collections import Counter
from pathlib import Path

dump = Path("work/il2cpp-dump/dump.cs")
if not dump.is_file():
    raise SystemExit("Missing work/il2cpp-dump/dump.cs")
lines = dump.read_text(encoding="utf-8", errors="replace").splitlines()
decl_re = re.compile(r'^\s*(?:(?:public|private|protected|internal|static|abstract|sealed|partial|readonly|\s)+)?(class|struct|enum|interface)\s+([^\s:{<]+)')
targets = {
    "Plant", "Zombie", "Bullet", "Level", "WaveManager", "ZombieSpawnData",
    "OrderedSpawn", "GridSystem", "BoardGrid", "PlantFusionRecipes",
    "DrawCardManager", "Card", "Mower", "LawnMower", "BoardSpawner",
    "GameManager", "SpatialGrid2D", "PlantType", "ZombieType", "BulletType",
    "LevelType", "DamageType", "Layer", "BoxType", "SceneType", "GameMode",
    "ArmorType", "Team"
}
all_types = []
blocks = []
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
    if name not in targets and not any(name.startswith(t + ".") for t in targets):
        continue
    members = []
    enum_values = []
    for n, raw in item["body_lines"]:
        s = raw.strip()
        if not s or s in ("{", "}") or s.startswith("//"):
            continue
        if item["kind"] == "enum":
            value = (re.match(r"^(?:public\s+)?const\s+\w+\s+([A-Za-z_][\w]*)\s*=\s*([^;,]+)", s)
                     or re.match(r"^([A-Za-z_][\w]*)\s*(?:=\s*([^,]+))?,?\s*$", s))
            if value:
                enum_values.append({"name": value.group(1), "value": value.group(2), "line": n})
            continue
        if ("(" in s and ")" in s) or s.endswith(";") or s.startswith("["):
            refs = sorted({token for token in re.findall(r"\b[A-Za-z_][A-Za-z0-9_.]*\b", s)
                           if token in type_names and token != name})
            members.append({"line": n, "signature": s[:600], "type_references": refs})
    selected.append({
        "kind": item["kind"], "name": name, "line": item["line"],
        "declaration": item["declaration"], "members": members[:1200],
        "enum_values": enum_values
    })

# Cross-system links are grounded only in visible signatures/type names.
edges = []
for item in selected:
    for member in item["members"]:
        for ref in member["type_references"]:
            edges.append({"from": item["name"], "to": ref,
                          "member": member["signature"][:240], "line": member["line"]})
report = {
    "source": "work/il2cpp-dump/dump.cs",
    "dump_cs_bytes": dump.stat().st_size,
    "dump_line_count": len(lines),
    "all_type_declarations": len(all_types),
    "type_kind_counts": dict(Counter(x["kind"] for x in all_types)),
    "target_type_names": sorted(targets),
    "matched_target_type_count": len(selected),
    "systems": selected,
    "type_reference_edges": edges,
    "limitations": [
        "This is a static map of Il2CppDumper declarations and visible signatures, not runtime call-flow reconstruction.",
        "Method bodies are not available in this dump; inferred relationships are limited to explicit type references in signatures and fields.",
        "A missing target class may be renamed, nested, stripped, or absent from the selected binary."
    ]
}
Path("il2cpp-gameplay-system-map-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "matched_target_type_count": len(selected),
    "matched_names": [x["name"] for x in selected],
    "member_signature_count": sum(len(x["members"]) for x in selected),
    "type_reference_edge_count": len(edges),
    "enum_value_count": sum(len(x["enum_values"]) for x in selected)
}, ensure_ascii=False, indent=2))
