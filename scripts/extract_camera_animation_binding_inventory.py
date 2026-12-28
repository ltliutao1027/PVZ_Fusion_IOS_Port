#!/usr/bin/env python3
"""Build a Camera-only binding inventory from the exact controller and hierarchy reports.

CRC32 hierarchy matches remain candidates; they are never promoted to exact paths.
"""
import argparse
import json
from pathlib import Path

def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def build(camera_doc, hierarchy_doc):
    source = camera_doc["source"]
    expected = {}
    for state in camera_doc["states"]:
        clip = state["clip"]
        key = (clip["serialized_file"], int(clip["path_id"]))
        expected[key] = {
            "state": state["name"].split(".")[-1],
            "clip_name": clip["name"],
            "clip_index": state["clip_index"],
        }
    indexed = {}
    for row in hierarchy_doc.get("clips", []):
        key = (str(row.get("assets_file", "")), int(row.get("path_id", -1)))
        indexed[key] = row
    clips = []
    missing = []
    for key, state in sorted(expected.items(), key=lambda item: item[1]["clip_index"]):
        row = indexed.get(key)
        if row is None:
            missing.append({"serialized_file": key[0], "path_id": key[1], **state})
            continue
        bindings = []
        for binding in row.get("bindings", []):
            candidates = binding.get("crc32_path_candidates", [])
            bindings.append({
                "binding_index": binding.get("binding_index"),
                "path_hash": binding.get("path_hash"),
                "attribute": binding.get("attribute"),
                "type_id": binding.get("type_id"),
                "class_id": binding.get("class_id"),
                "custom_type": binding.get("custom_type"),
                "is_pptr_curve": binding.get("is_pptr_curve"),
                "is_int_curve": binding.get("is_int_curve"),
                "hierarchy_path_candidates": candidates,
                "hierarchy_path_resolution": (
                    "single-crc32-candidate" if len(candidates) == 1 else
                    "multiple-crc32-candidates" if len(candidates) > 1 else
                    "no-crc32-candidate"
                ),
            })
        clips.append({
            "serialized_file": key[0], "path_id": key[1],
            **state, "binding_count": row.get("binding_count", len(bindings)),
            "bindings": bindings,
        })
    return {
        "title": "Camera Animator four-clip GenericBinding inventory",
        "source_controller": source,
        "clip_count_expected": len(expected),
        "clip_count_found": len(clips),
        "missing_clips": missing,
        "clips": clips,
        "interpretation": {
            "binding_path_hash": "Unity GenericBinding path hash; not a readable path string.",
            "hierarchy_candidates": "CRC32 path matches are diagnostic candidates only, not proof of Unity's internal path hash algorithm.",
            "parameter_writers": "Not covered by this asset-only report; managed IL2CPP call-site analysis remains separate."
        }
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--camera", default="ios-port/docs/CAMERA_ANIMATOR_STATE_MACHINE.json")
    parser.add_argument("--hierarchy", default="unity-animation-hierarchy-report.json")
    parser.add_argument("--output", default="unity-camera-animation-binding-report.json")
    args = parser.parse_args()
    report = build(load(args.camera), load(args.hierarchy))
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("clip_count_expected", "clip_count_found", "missing_clips")}, ensure_ascii=False))
    if report["missing_clips"]:
        raise SystemExit("Camera clip inventory is incomplete; see missing_clips")

if __name__ == "__main__":
    main()
