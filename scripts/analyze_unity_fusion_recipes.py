#!/usr/bin/env python3
"""Decode PlantFusionRecipes MonoBehaviour data with an IL2CPP-generated typetree."""
from pathlib import Path
import json, re

UNITY_INPUT = Path("work/unity-input/data.unity3d")
IL2CPP = Path("work/il2cpp-input/libil2cpp.so")
METADATA = Path("work/il2cpp-input/global-metadata.dat")
OUT = Path("unity-fusion-recipes-report.json")
TARGET_CLASS = "PlantFusionRecipes"


def plain(value, depth=0):
    if depth > 12:
        return "<max-depth>"
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (list, tuple)):
        return [plain(x, depth + 1) for x in value]
    if isinstance(value, dict):
        return {str(k): plain(v, depth + 1) for k, v in value.items()
                if k not in ("object_reader",)}
    name = getattr(value, "name", None)
    enum_value = getattr(value, "value", None)
    if name is not None and enum_value is not None:
        return {"name": str(name), "value": plain(enum_value, depth + 1)}
    try:
        data = vars(value)
    except Exception:
        data = {}
    if data:
        result = {"__type__": type(value).__name__}
        for key, item in data.items():
            if key.startswith("_") or key == "object_reader":
                continue
            result[key] = plain(item, depth + 1)
        return result
    return {"__type__": type(value).__name__, "__repr__": repr(value)[:300]}


def get_field(value, key, default=None):
    if isinstance(value, dict):
        return value.get(key, default)
    return getattr(value, key, default)


DUMP_CS = Path("work/il2cpp-dump/dump.cs")


def load_plant_type_enum():
    """Parse PlantType enum members from Il2CppDumper dump.cs if available."""
    if not DUMP_CS.is_file():
        return {}, "dump.cs_missing"
    lines = DUMP_CS.read_text(encoding="utf-8", errors="replace").splitlines()
    enum_start = None
    brace_depth = 0
    enum_values = {}
    next_value = 0
    for line in lines:
        if enum_start is None:
            if re.match(r"^\\s*(?:(?:public|private|protected|internal|static|\\s)+)?enum\\s+PlantType\\b", line):
                enum_start = True
                brace_depth = line.count("{") - line.count("}")
            continue
        clean = re.sub(r"//.*$", "", line).strip()
        if clean and clean not in ("{", "}"):
            match = re.match(r"([A-Za-z_][\\w]*)\\s*(?:=\\s*(-?\\d+))?\\s*,?\\s*$", clean)
            if match:
                name, explicit = match.groups()
                value = int(explicit) if explicit is not None else next_value
                enum_values[value] = name
                next_value = value + 1
        brace_depth += line.count("{") - line.count("}")
        if brace_depth <= 0:
            break
    return enum_values, ("parsed" if enum_values else "PlantType_enum_not_found_or_unparsed")

if not all(p.is_file() for p in (UNITY_INPUT, IL2CPP, METADATA)):
    raise SystemExit("Unity bundle or matching Android IL2CPP inputs are missing")

import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

env = UnityPy.load(str(UNITY_INPUT))
unity_version = None
for obj in env.objects:
    if obj.type.name == "MonoBehaviour":
        unity_version = getattr(obj.assets_file, "unity_version", None)
        if unity_version:
            break
if not unity_version:
    raise SystemExit("Could not determine Unity version from serialized assets")

generator = TypeTreeGenerator(unity_version)
# Prefer Il2CppDumper's generated managed assemblies when available. They
# expose assembly/type names in the exact form expected by UnityPy's generator.
dummy_dll_dir = Path("work/il2cpp-dump/DummyDll")
dummy_dlls = list(dummy_dll_dir.glob("*.dll")) if dummy_dll_dir.is_dir() else []
generator_source = "il2cpp"
if dummy_dlls:
    generator.load_local_dll_folder(str(dummy_dll_dir))
    generator_source = "Il2CppDumper DummyDll"
else:
    generator.load_il2cpp(IL2CPP.read_bytes(), METADATA.read_bytes())
env.typetree_generator = generator

matches = []
errors = []
for obj in env.objects:
    if obj.type.name != "MonoBehaviour" or str(getattr(obj, "path_id", "")) != "211268":
        continue
    try:
        # With env.typetree_generator set, UnityPy generates the missing
        # custom typetree from the matching IL2CPP binary + metadata.
        data = obj.read()
        # The target MonoBehaviour was independently identified by its
        # serialized m_Script metadata (NewPVZ.PlantFusionRecipes). Its
        # m_Script PPtr uses external fileID=1, which is not resolvable from
        # this standalone data.unity3d load. Do not dereference that pointer:
        # the generated typetree already describes the target object's fields.
        class_name = TARGET_CLASS
        namespace = "NewPVZ"
        assembly_name = "NewPVZ"

        recipes = get_field(data, "recipes", [])
        rows = []
        for index, recipe in enumerate(recipes or []):
            rows.append({
                "index": index,
                "incoming": plain(get_field(recipe, "incoming")),
                "existing": plain(get_field(recipe, "existing")),
                "result": plain(get_field(recipe, "result")),
                "unordered": plain(get_field(recipe, "unordered")),
                "raw": plain(recipe),
            })
        matches.append({
            "path_id": str(getattr(obj, "path_id", "")),
            "assets_file": getattr(getattr(obj, "assets_file", None), "name", ""),
            "unity_version": unity_version,
            "script": {
                "class": class_name,
                "namespace": namespace,
                "assembly": assembly_name,
            },
            "object_name": plain(get_field(data, "m_Name", "")),
            "top_level_fields": sorted(list(data.keys())) if isinstance(data, dict) else sorted(
                k for k in vars(data).keys() if not k.startswith("_") and k != "object_reader"
            ),
            "recipe_count": len(rows),
            "recipes": rows,
        })
    except Exception as exc:
        # Retain errors only for the previously identified target instance.
        if str(getattr(obj, "path_id", "")) == "211268":
            errors.append({"path_id": str(obj.path_id), "error": type(exc).__name__ + ": " + str(exc)[:500]})

plant_type_enum, plant_type_enum_status = load_plant_type_enum()

# Add compact normalized recipe statistics alongside the raw decoded rows.
recipe_summary = []
for instance in matches:
    rows = instance.get("recipes", [])
    unordered_counts = {}
    incoming_counts = {}
    existing_counts = {}
    result_counts = {}
    unique_recipe_keys = set()
    duplicate_recipe_count = 0
    for row in rows:
        incoming = row.get("incoming")
        existing = row.get("existing")
        result = row.get("result")
        unordered = row.get("unordered")
        key = (incoming, existing, result, unordered)
        if key in unique_recipe_keys:
            duplicate_recipe_count += 1
        unique_recipe_keys.add(key)
        for counts, value in ((unordered_counts, unordered),
                              (incoming_counts, incoming),
                              (existing_counts, existing),
                              (result_counts, result)):
            counts[str(value)] = counts.get(str(value), 0) + 1
    recipe_summary.append({
        "path_id": instance.get("path_id"),
        "recipe_count": len(rows),
        "unique_recipe_tuple_count": len(unique_recipe_keys),
        "duplicate_recipe_tuple_count": duplicate_recipe_count,
        "unordered_flag_frequency": unordered_counts,
        "incoming_plant_type_numeric_frequency": incoming_counts,
        "existing_plant_type_numeric_frequency": existing_counts,
        "result_plant_type_numeric_frequency": result_counts,
        "normalized_recipes": [
            {"index": row.get("index"), "incoming": row.get("incoming"),
             "existing": row.get("existing"), "result": row.get("result"),
             "unordered": row.get("unordered")}
            for row in rows
        ],
        "unresolved_enum_values": sorted({value for row in rows for value in (row.get("incoming"), row.get("existing"), row.get("result")) if isinstance(value, int) and value not in plant_type_enum}),
        "enum_names_resolved": bool(plant_type_enum),
        "enum_resolution_status": plant_type_enum_status,
        "normalized_recipes_with_enum_names": [
            {"index": row.get("index"),
             "incoming": row.get("incoming"),
             "incoming_name": plant_type_enum.get(row.get("incoming")) if isinstance(row.get("incoming"), int) else None,
             "existing": row.get("existing"),
             "existing_name": plant_type_enum.get(row.get("existing")) if isinstance(row.get("existing"), int) else None,
             "result": row.get("result"),
             "result_name": plant_type_enum.get(row.get("result")) if isinstance(row.get("result"), int) else None,
             "unordered": row.get("unordered")}
            for row in rows
        ]
    })

report = {
    "input": str(UNITY_INPUT),
    "unitypy_version": getattr(UnityPy, "__version__", "unknown"),
    "unity_version": unity_version,
    "typetree_generator": generator_source,
    "target_class": TARGET_CLASS,
    "plant_type_enum_source": str(DUMP_CS),
    "plant_type_enum_status": plant_type_enum_status,
    "plant_type_enum_member_count": len(plant_type_enum),
    "plant_type_enum": {str(value): name for value, name in sorted(plant_type_enum.items())},
    "instance_count": len(matches),
    "instances": matches,
    "recipe_summary": recipe_summary,
    "target_instance_errors": errors,
    "limitations": [
        "Enum values may be numeric; map them to PlantType names using the IL2CPP enum report.",
        "An empty recipe list is reported as decoded data, not proof that the game has no fusion recipes.",
    ],
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "unity_version": unity_version,
    "typetree_generator": generator_source,
    "dummy_dll_count": len(dummy_dlls),
    "dummy_dll_names": [p.name for p in dummy_dlls],
    "instance_count": len(matches),
    "instances": [{
        "path_id": x["path_id"],
        "recipe_count": x["recipe_count"],
        "top_level_fields": x["top_level_fields"],
        "sample_recipes": x["recipes"][:5],
    } for x in matches],
    "target_instance_errors": errors,
    "report": str(OUT),
}, ensure_ascii=False, indent=2))
