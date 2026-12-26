#!/usr/bin/env python3
"""Audit AssetsTools.NET serialized MonoBehaviour values against IL2CPP schema evidence.

This report is deliberately conservative: IL2CPP native offsets are not serialized
offsets, and schema candidates are not treated as proof of serialization.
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


def audit(asset_report, schema_report, raw_report):
    schema_by_key = {}
    for row in schema_report.get("objects", []):
        schema_by_key[(row.get("assets_file"), str(row.get("path_id")))] = row
    raw_by_key = {}
    for row in raw_report.get("direct_component_mono_behaviours", []):
        raw_by_key[(Path(row.get("assets_file", "")).name, str(row.get("path_id")))] = row

    class_counts = Counter()
    pptr_total = 0
    pptr_resolved = 0
    pptr_null = 0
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
            # The parent is a struct; its direct children carry m_FileID/m_PathID.
            node = next((n for n in flat if n["path"] == field["path"]), None)
            children = node.get("children", []) if node else []
            members = {c.get("name"): c.get("value") for c in children}
            if "m_PathID" not in members:
                continue
            pptr_total += 1
            try:
                path_id = int(str(members.get("m_PathID")))
            except (TypeError, ValueError):
                path_id = None
            try:
                file_id = int(str(members.get("m_FileID")))
            except (TypeError, ValueError):
                file_id = None
            if path_id == 0:
                pptr_null += 1
            else:
                pptr_resolved += 1
            pptrs.append({"field": field["path"], "file_id": file_id, "path_id": path_id})
        schema = schema_by_key.get((item.get("assets_file"), str(item.get("path_id"))), {})
        raw = raw_by_key.get((item.get("assets_file"), str(item.get("path_id"))), {})
        serialized_names = {f.get("name") for f in item.get("custom_fields", [])}
        candidates = {f.get("name") for f in schema.get("il2cpp_declared_fields_including_bases", [])
                      if f.get("serialization_candidate")}
        missing_candidates = sorted(n for n in candidates - serialized_names if n)
        record = {
            "assets_file": item.get("assets_file"), "path_id": item.get("path_id"),
            "class_name": class_name, "read_status": item.get("status"),
            "object_byte_size": raw.get("byte_size"),
            "serialized_custom_field_names": sorted(n for n in serialized_names if n),
            "il2cpp_serialization_candidate_names": sorted(n for n in candidates if n),
            "candidate_names_not_observed": missing_candidates,
            "pptr_count": len(pptrs), "pptrs": pptrs,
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
    return {
        "source_reader": asset_report.get("reader"),
        "asset_object_count": len(asset_report.get("objects", [])),
        "asset_read_error_count": asset_report.get("error_count"),
        "schema_matched_object_count": schema_report.get("schema_matched_object_count"),
        "representative_class_counts": {k: class_counts.get(k, 0) for k in sorted(REPRESENTATIVE)},
        "pptr": {"observed_count": pptr_total, "nonzero_path_id_count": pptr_resolved,
                 "zero_path_id_count": pptr_null},
        "representative_objects": objects,
        "limitations": [
            "PPtr values are reported as serialized references only; this audit does not resolve target objects.",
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
                       "representative_class_counts", "pptr")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
