#!/usr/bin/env python3
"""Map recovered scene MonoBehaviour components to IL2CPP serialized-field schemas.

This reports field declarations only. It deliberately does not invent serialized
instance values when the scene object's TypeTree could not expose them.
"""
import json
from collections import Counter
from pathlib import Path

SCENE_BRIDGE = Path("unity-scene-il2cpp-bridge-report.json")
FIELD_SCHEMA = Path("unity-monobehaviour-il2cpp-field-schema-report.json")
OUT = Path("unity-scene-field-schema-report.json")


def build_report(bridge, schema):
    by_class = {}
    for row in schema.get("objects", []):
        key = (
            row.get("script_assembly", ""),
            row.get("script_namespace", ""),
            row.get("script_class", ""),
        )
        if not key[2]:
            continue
        fields = row.get("il2cpp_declared_fields_including_bases", [])
        serializable = [
            {
                "name": f.get("name"),
                "type": f.get("type"),
                "visibility": f.get("visibility"),
                "attributes": f.get("attributes", []),
                "serialization_candidate": bool(f.get("serialization_candidate")),
            }
            for f in fields
            if f.get("serialization_candidate")
        ]
        current = by_class.get(key)
        candidate = {
            "schema_match": bool(row.get("schema_match")),
            "base_type": row.get("schema_base_type"),
            "declared_field_count": row.get("declared_field_count", len(fields)),
            "serialization_candidate_fields": serializable,
        }
        if current is None or len(candidate["serialization_candidate_fields"]) > len(current["serialization_candidate_fields"]):
            by_class[key] = candidate

    components = []
    for item in bridge.get("scene_scripts", []):
        key = (item.get("assembly", ""), item.get("namespace", ""), item.get("class_name", ""))
        schema_row = by_class.get(key)
        # Unity package classes can be present in dump.cs while the field-schema
        # inventory intentionally covers game MonoBehaviours only. Keep them explicit.
        components.append({
            "scene": item.get("scene"),
            "gameobject": item.get("gameobject"),
            "component_path_id": item.get("component_path_id"),
            "assembly": key[0],
            "namespace": key[1],
            "class_name": key[2],
            "type_match_status": item.get("match_status"),
            "field_schema_status": "matched" if schema_row else "no_schema_record",
            "schema_base_type": schema_row.get("base_type") if schema_row else None,
            "declared_field_count": schema_row.get("declared_field_count", 0) if schema_row else 0,
            "serialization_candidate_fields": schema_row.get("serialization_candidate_fields", []) if schema_row else [],
            "instance_values_available": False,
        })

    statuses = Counter(x["field_schema_status"] for x in components)
    matched_classes = {
        (x["assembly"], x["namespace"], x["class_name"])
        for x in components if x["field_schema_status"] == "matched"
    }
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
            "Exact assembly, namespace, and class identity is required; unresolved components remain explicit."
        ],
    }


def main():
    for path in (SCENE_BRIDGE, FIELD_SCHEMA):
        if not path.is_file():
            raise SystemExit(f"Missing input report: {path}")
    bridge = json.loads(SCENE_BRIDGE.read_text(encoding="utf-8"))
    schema = json.loads(FIELD_SCHEMA.read_text(encoding="utf-8"))
    report = build_report(bridge, schema)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "report": str(OUT),
        "scene_component_count": report["scene_component_count"],
        "field_schema_match_counts": report["field_schema_match_counts"],
        "matched_unique_class_count": report["matched_unique_class_count"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
