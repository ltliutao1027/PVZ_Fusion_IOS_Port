#!/usr/bin/env python3
"""Extract the NewPVZ plant runtime schema and authoritative fusion enum."""
import json, re
from pathlib import Path

dump = Path("work/il2cpp-dump/dump.cs")
if not dump.is_file():
    raise SystemExit("Missing Il2CppDumper dump.cs")
lines = dump.read_text(encoding="utf-8", errors="replace").splitlines()

decl_re = re.compile(r'^\s*(?:(?:public|private|protected|internal|static|abstract|sealed|partial|readonly|\s)+)?(class|struct|enum|interface)\s+([^\s:{<]+)')
wanted_indices = {321, 322, 477, 1040, 14248, 14315, 14365, 2335, 3334, 3335, 3336}
types = []
current = None
depth = 0
for number, line in enumerate(lines, 1):
    match = decl_re.match(line)
    if match:
        kind, name = match.groups()
        idx_match = re.search(r'TypeDefIndex:\s*(\d+)', line)
        type_index = int(idx_match.group(1)) if idx_match else None
        current = {"kind": kind, "name": name, "type_def_index": type_index,
                   "line": number, "declaration": line.strip()[:500],
                   "fields": [], "methods": [], "enum_values": []}
        types.append(current)
        depth = line.count("{") - line.count("}")
        if depth <= 0 and "{" not in line:
            current = None
        continue
    if current is None:
        continue
    stripped = line.strip()
    if current["kind"] == "enum":
        enum_match = re.match(r'^(?:public\s+)?const\s+\w+\s+([A-Za-z_\u0080-\uffff][\w\u0080-\uffff]*)\s*=\s*([^;,]+)', stripped)
        if enum_match:
            current["enum_values"].append({"name": enum_match.group(1), "value": enum_match.group(2).strip(), "line": number})
    else:
        field_line = re.sub(r'\s*//.*$', '', stripped).strip()
        if ";" in field_line and "(" not in field_line and not field_line.startswith(("using ", "return ")):
            decl = field_line.split(";", 1)[0].strip()
            fm = re.match(r'(?:(?:public|private|protected|internal|static|readonly|const|volatile|new)\s+)*(.+?)\s+([A-Za-z_<>.$][\w<>.$]*)$', decl)
            if fm:
                offset = re.search(r'//\s*(0x[0-9A-Fa-f]+)', stripped)
                current["fields"].append({"type": fm.group(1), "name": fm.group(2),
                                          "offset": offset.group(1) if offset else None,
                                          "line": number, "declaration": stripped[:500]})
        if "(" in stripped and ")" in stripped and len(current["methods"]) < 1500:
            current["methods"].append({"line": number, "signature": stripped[:600]})
    depth += line.count("{") - line.count("}")
    if depth <= 0:
        current = None

selected = [t for t in types if t["type_def_index"] in wanted_indices]
plant_enum = next((t for t in selected if t["type_def_index"] == 14315 and t["kind"] == "enum"), None)
if not plant_enum:
    raise SystemExit("NewPVZ.PlantType enum TypeDefIndex 14315 not found")
# Keep only the exact target declarations; same short names in other assemblies are intentionally excluded.
report = {
    "source": str(dump),
    "assembly_scope": "NewPVZ",
    "plant_type_enum": {"type_def_index": plant_enum["type_def_index"],
                        "line": plant_enum["line"],
                        "values": plant_enum["enum_values"]},
    "plant_type_count": len(plant_enum["enum_values"]),
    "runtime_types": selected,
    "type_count": len(selected),
    "key_runtime_fields": {
        t["name"]: [f for f in t["fields"]]
        for t in selected if t["name"] in ("Plant", "Zombie", "Bullet", "CustomizedPlant", "Card")
    },
    "limitations": [
        "Il2CppDumper declarations expose static fields and signatures, not runtime values or method bodies.",
        "PlantType names and numeric IDs are taken only from NewPVZ TypeDefIndex 14315 to avoid collisions with the main game's enum.",
        "A field absent from this dump may be inherited, generated, stripped, or represented in a serialized asset/config."
    ]
}
Path("il2cpp-plant-runtime-catalog-report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "assembly_scope": report["assembly_scope"],
    "plant_type_count": report["plant_type_count"],
    "plant_type_sample": plant_enum["enum_values"][:12],
    "runtime_types": [{"name": t["name"], "type_def_index": t["type_def_index"],
                       "field_count": len(t["fields"]), "method_signature_count": len(t["methods"])}
                      for t in selected],
    "report": "il2cpp-plant-runtime-catalog-report.json"
}, ensure_ascii=False, indent=2))
