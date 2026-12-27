#!/usr/bin/env python3
"""Map recovered scene MonoBehaviour components to IL2CPP serialized-field schemas.

Scene scripts are often absent from resources.assets. In that case, use the
merged Il2CppDumper dump.cs directly, keyed by namespace and class name.
"""
import json
import re
from collections import Counter
from pathlib import Path

SCENE_BRIDGE = Path("unity-scene-il2cpp-bridge-report.json")
FIELD_SCHEMA = Path("unity-monobehaviour-il2cpp-field-schema-report.json")
DUMP = Path("work/il2cpp-dump/dump.cs")
OUT = Path("unity-scene-field-schema-report.json")


def parse_dump_text(source):
    lines = source.splitlines()
    classes = {}
    namespace = ""
    i = 0
    declaration = re.compile(r'^\\s*(?:(?:public|private|protected|internal|sealed|abstract|static|partial|new)\\s+)*(class|struct)\\s+([^:{]+?)(?:\\s*:\\s*([^/{]+?))?\\s*(?:\\{|// TypeDefIndex:|$)')
    field_line = re.compile(r'^\\s*(.*?)\\s+([^\\s;=]+)\\s*;\\s*//\\s*(0x[0-9A-Fa-f]+)\\s*$')
    while i < len(lines):
        ns = re.match(r'^\\s*//\\s*Namespace:\\s*(.*?)\\s*$', lines[i])
        if ns:
            namespace = ns.group(1).strip()
            i += 1
            continue
        match = declaration.match(lines[i])
        if not match:
            i += 1
            continue
        kind, raw_name, raw_base = match.groups()
        name = raw_name.strip().split("<", 1)[0].strip()
        base = (raw_base or "").strip().split("<", 1)[0].strip()
        start = i
        depth = 0
        opened = False
        block = []
        while i < len(lines):
            line = lines[i]
            block.append(line)
            depth += line.count("{") - line.count("}")
            opened = opened or "{" in line
            i += 1
            if opened and depth <= 0:
                break
        fields = []
        in_fields = False
        pending_attributes = []
        for line in block:
            stripped = line.strip()
            if stripped.startswith("// Fields"):
                in_fields = True
                continue
            if stripped.startswith("// Properties") or stripped.startswith("// Methods"):
                in_fields = False
            if not in_fields:
                continue
            if stripped.startswith("[") and stripped.endswith("]"):
                pending_attributes.append(stripped)
                continue
            field_match = field_line.match(line)
            if not field_match:
                if stripped and not stripped.startswith("//"):
                    pending_attributes = []
                continue
            prefix, field_name, offset = field_match.groups()
            modifiers = prefix.split()
            if any(value in modifiers for value in ("static", "const")):
                pending_attributes = []
                continue
            visibility = next((value for value in ("public", "private", "protected", "internal") if value in modifiers), "private")
            serializable = (visibility == "public" or any("SerializeField" in value or "SerializeReference" in value for value in pending_attributes)) and "readonly" not in modifiers
            fields.append({
                "name": field_name, "type": prefix.strip(),
                "native_offset": int(offset, 16), "visibility": visibility,
                "attributes": pending_attributes,
                "serialization_candidate": serializable,
            })
            pending_attributes = []
        if name:
            classes.setdefault((namespace, name), {
                "namespace": namespace, "name": name, "kind": kind,
                "base_type": base, "fields": fields, "line": start + 1,
            })
        namespace = ""
    return classes


def build_report(bridge, schema, dump_text=""):
    by_class = {}
    for row in schema.get("objects", []):
        key = (row.get("script_assembly", ""), row.get("script_namespace", ""), row.get("script_class", ""))
        if not key[2]:
            continue
        fields = row.get("il2cpp_declared_fields_including_bases", [])
        serializable = [
            {"name": f.get("name"), "type": f.get("type"),
             "visibility": f.get("visibility"), "attributes": f.get("attributes", []),
             "serialization_candidate": bool(f.get("serialization_candidate"))}
            for f in fields if f.get("serialization_candidate")
        ]
        candidate = {"schema_match": bool(row.get("schema_match")),
                     "base_type": row.get("schema_base_type"),
                     "declared_field_count": row.get("declared_field_count", len(fields)),
                     "serialization_candidate_fields": serializable,
                     "schema_source": "asset_monobehaviour_inventory"}
        if key not in by_class or len(serializable) > len(by_class[key]["serialization_candidate_fields"]):
            by_class[key] = candidate

    dump_classes = parse_dump_text(dump_text) if dump_text else {}
    def inherited_fields(item, seen=None):
        if item is None:
            return []
        seen = set() if seen is None else seen
        key = (item["namespace"], item["name"])
        if key in seen:
            return []
        seen.add(key)
        base = item.get("base_type", "")
        parent = dump_classes.get((item["namespace"], base)) or dump_classes.get(("", base))
        if parent is None:
            candidates = [v for (ns, name), v in dump_classes.items() if name == base]
            parent = candidates[0] if len(candidates) == 1 else None
        return inherited_fields(parent, seen) + list(item.get("fields", []))

    components = []
    for item in bridge.get("scene_scripts", []):
        key = (item.get("assembly", ""), item.get("namespace", ""), item.get("class_name", ""))
        schema_row = by_class.get(key)
        source = "asset_monobehaviour_inventory"
        if schema_row is None:
            parsed = dump_classes.get((key[1], key[2]))
            if parsed is None:
                candidates = [v for (ns, name), v in dump_classes.items() if name == key[2]]
                parsed = candidates[0] if len(candidates) == 1 else None
            if parsed is not None:
                fields = inherited_fields(parsed)
                schema_row = {
                    "schema_match": True, "base_type": parsed.get("base_type") or None,
                    "declared_field_count": len(fields),
                    "serialization_candidate_fields": [
                        {"name": f.get("name"), "type": f.get("type"),
                         "visibility": f.get("visibility"), "attributes": f.get("attributes", []),
                         "serialization_candidate": bool(f.get("serialization_candidate"))}
                        for f in fields if f.get("serialization_candidate")
                    ],
                    "schema_source": "il2cpp_dump_cs",
                }
                source = "il2cpp_dump_cs"
        components.append({
            "scene": item.get("scene"), "gameobject": item.get("gameobject"),
            "component_path_id": item.get("component_path_id"),
            "assembly": key[0], "namespace": key[1], "class_name": key[2],
            "type_match_status": item.get("match_status"),
            "field_schema_status": "matched" if schema_row else "no_schema_record",
            "schema_base_type": schema_row.get("base_type") if schema_row else None,
            "declared_field_count": schema_row.get("declared_field_count", 0) if schema_row else 0,
            "serialization_candidate_fields": schema_row.get("serialization_candidate_fields", []) if schema_row else [],
            "schema_source": schema_row.get("schema_source") if schema_row else None,
            "instance_values_available": False,
        })

    statuses = Counter(x["field_schema_status"] for x in components)
    matched_classes = {(x["namespace"], x["class_name"]) for x in components if x["field_schema_status"] == "matched"}
    return {
        "title": "Recovered scene MonoBehaviour serialized-field schema mapping",
        "scene_component_count": len(components),
        "field_schema_match_counts": dict(statuses),
        "matched_unique_class_count": len(matched_classes),
        "components": components,
        "limitations": [
            "This maps IL2CPP field declarations to scene script identities; it does not recover serialized instance values.",
            "A serialization candidate is inferred from IL2CPP visibility and SerializeField metadata, not proof that a value exists in the scene file.",
            "Static fields and runtime-only fields are excluded when the upstream schema marks them as non-serializable.",
            "dump.cs is a merged metadata view; fallback matching uses namespace and class name because assembly ownership is not retained for every declaration.",
            "IL2CPP native field offsets are not Unity serialized stream offsets.",
        ],
    }


def main():
    for path in (SCENE_BRIDGE, FIELD_SCHEMA, DUMP):
        if not path.is_file():
            raise SystemExit(f"Missing input report: {path}")
    bridge = json.loads(SCENE_BRIDGE.read_text(encoding="utf-8"))
    schema = json.loads(FIELD_SCHEMA.read_text(encoding="utf-8"))
    report = build_report(bridge, schema, DUMP.read_text(encoding="utf-8", errors="replace"))
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(json.dumps({
        "report": str(OUT), "scene_component_count": report["scene_component_count"],
        "field_schema_match_counts": report["field_schema_match_counts"],
        "matched_unique_class_count": report["matched_unique_class_count"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
