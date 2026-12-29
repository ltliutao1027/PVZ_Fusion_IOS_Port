#!/usr/bin/env python3
"""Export exact-identity diagnostics for animated Sprites without usable crops."""
import csv
import json
from collections import defaultdict
from pathlib import Path

INDEX = Path("unity-animation-resource-index.json")
JSON_OUT = Path("unity-animation-unmatched-sprites.json")
CSV_OUT = Path("unity-animation-unmatched-sprites.csv")


def identity(value):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return None
    collection, path_id = value
    if not collection or path_id in (None, "", 0, "0"):
        return None
    return (str(collection).replace("\\", "/").casefold(), str(path_id))


def build_report(document):
    if not isinstance(document, dict) or not isinstance(document.get("clips"), list):
        raise ValueError("Animation resource index must contain a clips array")

    sprites = {}
    for clip in document["clips"]:
        if not isinstance(clip, dict):
            continue
        clip_name = clip.get("clip_name") or ""
        keyframes_by_identity = defaultdict(list)
        for frame in clip.get("keyframes") or []:
            if not isinstance(frame, dict):
                continue
            sid = identity(frame.get("sprite_key"))
            if sid:
                keyframes_by_identity[sid].append(frame)

        for sprite in clip.get("sprite_objects") or []:
            if not isinstance(sprite, dict):
                continue
            sid = identity(sprite.get("sprite_key"))
            if not sid:
                continue
            record = sprites.setdefault(sid, {
                "sprite_key": list(sid), "sprite_names": set(),
                "assets": [], "_asset_signatures": set(), "clips": {},
            })
            if sprite.get("sprite_name"):
                record["sprite_names"].add(str(sprite["sprite_name"]))
            for asset in sprite.get("assets") or []:
                if isinstance(asset, dict):
                    signature = (asset.get("kind"), asset.get("crop_status"),
                                 asset.get("crop_file"), asset.get("atlas_file"))
                    if signature not in record["_asset_signatures"]:
                        record["_asset_signatures"].add(signature)
                        record["assets"].append({
                            "kind": asset.get("kind"),
                            "crop_status": asset.get("crop_status"),
                            "crop_file": asset.get("crop_file"),
                            "atlas_file": asset.get("atlas_file"),
                        })
            frames = keyframes_by_identity.get(sid, [])
            clip_record = record["clips"].setdefault(clip_name, {
                "keyframe_times": [], "keyframe_count": 0,
            })
            clip_record["keyframe_count"] += len(frames)
            clip_record["keyframe_times"].extend(
                frame.get("time") for frame in frames if frame.get("time") is not None
            )

    unmatched = []
    for sid, record in sprites.items():
        assets = record["assets"]
        if any(asset.get("crop_file") for asset in assets):
            continue
        status = "no_crop_link" if not assets else "linked_without_usable_crop"
        clips = []
        for name, detail in sorted(record["clips"].items()):
            clips.append({
                "clip_name": name,
                "keyframe_count": detail["keyframe_count"],
                "keyframe_times": sorted(detail["keyframe_times"]),
            })
        unmatched.append({
            "sprite_key": record["sprite_key"],
            "sprite_names": sorted(record["sprite_names"]),
            "status": status,
            "assets": assets,
            "clips": clips,
            "keyframe_count": sum(item["keyframe_count"] for item in clips),
        })

    unmatched.sort(key=lambda item: (item["status"], item["sprite_key"][0],
                                     item["sprite_key"][1]))
    counts = {
        "unmatched_sprite_count": len(unmatched),
        "no_crop_link": sum(x["status"] == "no_crop_link" for x in unmatched),
        "linked_without_usable_crop": sum(
            x["status"] == "linked_without_usable_crop" for x in unmatched
        ),
    }
    return {"summary": counts, "sprites": unmatched}


def write_report(report):
    JSON_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
    with CSV_OUT.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=[
            "sprite_collection", "sprite_path_id", "sprite_names", "status",
            "clip_names", "keyframe_count", "keyframe_times", "asset_statuses",
        ])
        writer.writeheader()
        for sprite in report["sprites"]:
            writer.writerow({
                "sprite_collection": sprite["sprite_key"][0],
                "sprite_path_id": sprite["sprite_key"][1],
                "sprite_names": ";".join(sprite["sprite_names"]),
                "status": sprite["status"],
                "clip_names": ";".join(x["clip_name"] for x in sprite["clips"]),
                "keyframe_count": sprite["keyframe_count"],
                "keyframe_times": ";".join(
                    str(t) for clip in sprite["clips"] for t in clip["keyframe_times"]
                ),
                "asset_statuses": ";".join(
                    str(x.get("crop_status") or "") for x in sprite["assets"]
                ),
            })


def main():
    if not INDEX.is_file():
        raise SystemExit(f"Required report missing: {INDEX}")
    report = build_report(json.loads(INDEX.read_text(encoding="utf-8")))
    write_report(report)
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
