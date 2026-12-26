#!/usr/bin/env python3
"""Conservative MonoBehaviour semantic audit with filtered-index PPtr resolution.

Resolution is keyed by (assets_file, path_id). A miss in target_objects is
reported as unresolved_in_filtered_index, never as proof that an object is absent.
"""
import json
from collections import Counter
from pathlib import Path

ASSET_REPORT = Path("unity-monobehaviour-assetstools-report.json")
SCHEMA_REPORT = Path("unity-monobehaviour-il2cpp-field-schema-report.json")
RAW_REPORT = Path("unity-raw-object-index-report.json")
OUT = Path("unity-monobehaviour-semantic-audit-report.json")
REPRESENTATIVE = {"Particle", "Particle_doom", "BoardHealthSlider", "TextParticle", "FertilizerEffect"}


def flatten_fields(fields, prefix=""):
    rows = []
    for field in fields or []:
        name = str(field.get("name", ""))
        path = f"{prefix}.{name}" if prefix else name
        rows.append({"path": path, "name": name, "type": field.get("type"),
                     "value": field.get("value"), "children": field.get("children", [])})
        rows.extend(flatten_fields(field.get("children", []), path))
    return rows


def _integer(value):
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return None


def build_object_index(raw_report):
    index = {}
    for row in raw_report.get("target_objects", []):
        key = (Path(row.get("assets_file", "")).name, str(row.get("path_id")))
        index[key] = row
    return index


def resolve_pptr(assets_file, file_id, path_id, expected_type, object_index,
                 external_file_map=None):
    """Resolve a PPtr conservatively; external_file_map maps fileID to assets filename."""
    if path_id is None:
        return {"status": "invalid_pointer_value"}
    if path_id == 0:
        return {"status": "null_reference"}
    if file_id is None:
        return {"status": "invalid_file_id"}
    if file_id == 0:
        target_file = Path(assets_file or "").name
    else:
        target_file = (external_file_map or {}).get(str(file_id))
        if not target_file:
            return {"status": "external_file_mapping_unavailable"}
        target_file = Path(target_file).name
    target = object_index.get((target_file, str(path_id)))
    if target is None:
        return {"status": "unresolved_in_filtered_index",
                "target_assets_file": target_file}
    actual_type = target.get("type") or target.get("data_class")
    result = {"status": "resolved", "target_assets_file": target_file,
              "target_type": actual_type, "target_object_name": target.get("object_name") or None}
    if expected_type and actual_type and expected_type.lower() not in str(actual_type).lower():
        result["status"] = "resolved_type_mismatch"
        result["expected_type"] = expected_type
    return result


def audit(asset_report, schema_report, raw_report):
    schema_by_key = {(row.get("assets_file"), str(row.get("path_id"))): row
                     for row in schema_report.get("objects", [])}
    raw_by_key = {(Path(row.get("assets_file", "")).name, str(row.get("path_id"))): row
                  for row in raw_report.get("direct_component_mono_behaviours", [])}
    object_index = build_object_index(raw_report)
    # This artifact currently exports serialized file names/counts but no authoritative
    # PPtr fileID-to-file mapping. Do not infer nonzero mappings from list order.
    external_file_map = {}
    link_by_component = {
        (Path(row.get("assets_file", "")).name, str(row.get("component_path_id"))): row
        for row in raw_report.get("particle_component_links", [])
    }

    class_counts = Counter()
    pptr_total = pptr_resolved = pptr_null = 0
    resolution_counts = Counter()
    objects = []
    for item in asset_report.get("objects", []):
        script = item.get("script") or {}
        class_name = script.get("className") or "<unknown>"
        class_counts[class_name] += 1
        flat = flatten_fields(item.get("fields", []))
        pptrs = []
        for field in flat:
            if not str(field.get("type") or "").startswith("PPtr<"):
                continue
            members = {c.get("name"): c.get("value") for c in field.get("children", [])}
            if "m_PathID" not in members:
                continue
            pptr_total += 1
            path_id = _integer(members.get("m_PathID"))
            file_id = _integer(members.get("m_FileID"))
            expected = str(field.get("type"))[6:-1].strip() if str(field.get("type")).endswith(">") else None
            resolution = resolve_pptr(item.get("assets_file"), file_id, path_id,
                                      expected, object_index, external_file_map)
            resolution_counts[resolution["status"]] += 1
            if path_id == 0:
                pptr_null += 1
            elif resolution["status"] in ("resolved", "resolved_type_mismatch"):
                pptr_resolved += 1
            pptrs.append({"field": field["path"], "file_id": file_id, "path_id": path_id,
                          "expected_type": expected, "resolution": resolution})
        key = (Path(item.get("assets_file", "")).name, str(item.get("path_id")))
        schema = schema_by_key.get((item.get("assets_file"), str(item.get("path_id"))), {})
        raw = raw_by_key.get(key, {})
        serialized_names = {f.get("name") for f in item.get("custom_fields", [])}
        candidates = {f.get("name") for f in schema.get("il2cpp_declared_fields_including_bases", [])
                      if f.get("serialization_candidate")}
        record = {
            "assets_file": item.get("assets_file"), "path_id": item.get("path_id"),
            "class_name": class_name, "read_status": item.get("status"),
            "object_byte_size": raw.get("byte_size"),
            "serialized_custom_field_names": sorted(n for n in serialized_names if n),
            "il2cpp_serialization_candidate_names": sorted(n for n in candidates if n),
            "candidate_names_not_observed": sorted(n for n in candidates - serialized_names if n),
            "pptr_count": len(pptrs), "pptrs": pptrs,
        }
        link = link_by_component.get(key)
        if link:
            record["game_object"] = {
                "path_id": link.get("game_object_path_id"),
                "name": link.get("game_object_name"),
                "found": link.get("game_object_found"),
                "component_reference_count": len(link.get("game_object_component_refs", [])),
            }
        if class_name in REPRESENTATIVE:
            objects.append(record)

    fertilizer = [r for r in objects if r["class_name"] == "FertilizerEffect"]
    for item in fertilizer:
        if not item["serialized_custom_field_names"]:
            item["empty_custom_field_interpretation"] = (
                "No IL2CPP serialization candidates were found; base-only serialization is plausible."
                if not item["il2cpp_serialization_candidate_names"]
                else "IL2CPP candidates exist but no custom serialized fields were observed; investigate schema/serialization mismatch."
            )
    links = raw_report.get("particle_component_links", [])
    component_ref_counts = Counter()
    component_ref_misses = []
    for link in links:
        for ref in link.get("game_object_component_refs", []):
            resolved = object_index.get((Path(link.get("assets_file", "")).name, str(ref.get("path_id"))))
            component_ref_counts[resolved.get("type") if resolved else "unresolved_in_filtered_index"] += 1
            if resolved is None:
                component_ref_misses.append({"game_object": link.get("game_object_name"),
                                             "path_id": ref.get("path_id")})
    return {
        "source_reader": asset_report.get("reader"),
        "asset_object_count": len(asset_report.get("objects", [])),
        "asset_read_error_count": asset_report.get("error_count"),
        "schema_matched_object_count": schema_report.get("schema_matched_object_count"),
        "representative_class_counts": {k: class_counts.get(k, 0) for k in sorted(REPRESENTATIVE)},
        "pptr": {"observed_count": pptr_total, "resolved_count": pptr_resolved,
                 "zero_path_id_count": pptr_null, "resolution_status_counts": dict(sorted(resolution_counts.items()))},
        "component_link_audit": {
            "link_count": len(links), "component_reference_type_counts": dict(sorted(component_ref_counts.items())),
            "component_reference_filtered_index_miss_count": len(component_ref_misses),
            "component_reference_filtered_index_miss_samples": component_ref_misses[:50],
        },
        "representative_objects": objects,
        "limitations": [
            "PPtr lookup uses (assets_file, path_id); PathID alone is not globally unique.",
            "A target missing from target_objects is unresolved_in_filtered_index, not proof that it is absent from the full SerializedFile.",
            "Nonzero PPtr fileID values are not resolved because this artifact does not provide an authoritative external-fileID mapping.",
            "IL2CPP native offsets are not serialized byte offsets and are not used as such.",
            "Object byte sizes are contextual bounds only; exact per-field byte ranges are not exposed by the reader.",
            "A missing IL2CPP candidate is not proof of a reader defect because runtime/schema declarations are not authoritative serialization metadata.",
        ],
    }


def main():
    for path in (ASSET_REPORT, SCHEMA_REPORT, RAW_REPORT):
        if not path.is_file():
            raise SystemExit(f"Required input report missing: {path}")
    result = audit(*(json.loads(p.read_text(encoding="utf-8"))
                     for p in (ASSET_REPORT, SCHEMA_REPORT, RAW_REPORT)))
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: result[k] for k in
                      ("asset_object_count", "asset_read_error_count", "schema_matched_object_count",
                       "representative_class_counts", "pptr", "component_link_audit")},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
