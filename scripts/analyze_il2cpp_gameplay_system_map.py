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
    members, fields, enum_values = [], [], []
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
            members.append({"line": n, "signature": s[:600], "type_references": refs})
    selected.append({
        "kind": item["kind"], "name": name, "line": item["line"],
        "declaration": item["declaration"], "fields": fields[:2000],
        "members": members[:1200], "enum_values": enum_values
    })

edges = []
for item in selected:
    for entry in item["fields"] + item["members"]:
        for ref in entry["type_references"]:
            label = entry.get("declaration", entry.get("signature", ""))
            edges.append({"from": item["name"], "to": ref,
                          "member": label[:240], "line": entry["line"]})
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
