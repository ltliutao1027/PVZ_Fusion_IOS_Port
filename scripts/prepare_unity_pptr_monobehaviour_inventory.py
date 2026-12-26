#!/usr/bin/env python3
"""Build a focused AssetsTools.NET inventory for MonoBehaviour PPtr targets."""
import json
from pathlib import Path

PPTR = Path("unity-monobehaviour-pptr-targets-report.json")
RAW = Path("unity-raw-object-index-report.json")
OUT = Path("unity-monobehaviour-pptr-inventory.json")

def build(pptr_report, raw_report):
    direct = {
        (Path(row.get("assets_file", "")).name, str(row.get("path_id")))
        for row in raw_report.get("direct_component_mono_behaviours", [])
    }
    targets = {}
    for ref in pptr_report.get("references", []):
        resolution = ref.get("resolution") or {}
        if resolution.get("target_type") != "MonoBehaviour":
            continue
        file_name = Path(resolution.get("target_assets_file", "")).name
        path_id = str(resolution.get("target_path_id", ""))
        if not file_name or not path_id or path_id == "0" or (file_name, path_id) in direct:
            continue
        key = (file_name, path_id)
        row = targets.setdefault(key, {
            "assets_file": file_name,
            "path_id": path_id,
            "script": None,
            "source_references": [],
            "target_byte_size": resolution.get("target_byte_size"),
        })
        row["source_references"].append({
            "source_class": ref.get("source_class"),
            "source_path_id": str(ref.get("source_path_id")),
            "field_path": ref.get("field_path"),
            "expected_type": ref.get("expected_type"),
        })
    rows = [targets[key] for key in sorted(targets)]
    return {
        "reader": "PPtr target inventory derived from complete Unity object table",
        "direct_inventory_excluded_count": len(direct),
        "referenced_monobehaviour_target_count": len(rows),
        "direct_component_mono_behaviours": rows,
        "limitations": [
            "This inventory selects referenced MonoBehaviour payloads only; it does not infer their script class.",
            "AssetsTools.NET/Cpp2IL resolves each target's actual MonoScript and serialized fields.",
        ],
    }

def main():
    for path in (PPTR, RAW):
        if not path.is_file():
            raise SystemExit(f"Missing required report: {path}")
    result = build(json.loads(PPTR.read_text(encoding="utf-8")),
                   json.loads(RAW.read_text(encoding="utf-8")))
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: result[k] for k in (
        "direct_inventory_excluded_count", "referenced_monobehaviour_target_count"
    )}, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
