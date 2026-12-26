#!/usr/bin/env python3
"""Extract the Unity data archive from the Android APK and summarize AssetRipper output."""
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
import hashlib
import json
import sys

APK = Path(sys.argv[1] if len(sys.argv) > 1 else "PVZ_Fusion_4.2_AZ.apk")
INPUT = Path("work/unity-input")
EXPORT = Path("work/primary-export")
INPUT.mkdir(parents=True, exist_ok=True)

if APK.exists():
    with ZipFile(APK) as zf:
        candidates = [n for n in zf.namelist() if not n.endswith("/") and Path(n).name.lower() == "data.unity3d"]
        if len(candidates) != 1:
            raise SystemExit(f"Expected one data.unity3d in APK, found {len(candidates)}: {candidates[:20]}")
        member = candidates[0]
        target = INPUT / "data.unity3d"
        h = hashlib.sha256()
        with zf.open(member) as src, target.open("wb") as dst:
            while True:
                chunk = src.read(8 * 1024 * 1024)
                if not chunk:
                    break
                h.update(chunk)
                dst.write(chunk)

        # Texture2D StreamingInfo may refer to any companion resource CAB,
        # not only the conventional resources.assets.resS filename. Inventory and
        # extract all APK members with resource-stream extensions beside data.unity3d.
        resource_candidates = [
            n for n in zf.namelist()
            if not n.endswith("/") and Path(n).suffix.lower() in {".ress", ".resource"}
        ]
        resource_reports = []
        basename_counts = Counter(Path(n).name.lower() for n in resource_candidates)
        collision_dir = INPUT / "resource-basename-collisions"
        for resource_member in resource_candidates:
            basename = Path(resource_member).name
            is_collision = basename_counts[basename.lower()] > 1
            # UnityPy resolves external resources by basename. Never silently let
            # two APK members overwrite each other in the lookup directory.
            resource_target = (collision_dir / hashlib.sha256(resource_member.encode("utf-8")).hexdigest()[:12] / basename
                if is_collision else INPUT / basename)
            resource_target.parent.mkdir(parents=True, exist_ok=True)
            resource_hash = hashlib.sha256()
            with zf.open(resource_member) as src, resource_target.open("wb") as dst:
                while True:
                    chunk = src.read(8 * 1024 * 1024)
                    if not chunk:
                        break
                    resource_hash.update(chunk)
                    dst.write(chunk)
            resource_reports.append({"archive_member": resource_member,
                "extracted_file": str(resource_target), "lookup_basename": basename,
                "basename_collision": is_collision, "size_bytes": resource_target.stat().st_size,
                "sha256": resource_hash.hexdigest(),
                "status": "extracted_ambiguous_basename" if is_collision else "extracted"})
        # Preserve the original single-companion report fields for consumers,
        # while retaining the expanded inventory for multi-resource APKs.
        preferred = next((item for item in resource_reports
            if Path(item["archive_member"]).name.lower() == "resources.assets.ress"), None)
        primary = preferred or (resource_reports[0] if resource_reports else {})
        basename_counts = Counter(Path(item["archive_member"]).name.lower()
            for item in resource_reports)
        basename_collisions = sorted(name for name, count in basename_counts.items() if count > 1)
        resource_report = {
            "archive_members": resource_candidates,
            "extracted_files": [item["extracted_file"] for item in resource_reports],
            "total_size_bytes": sum(item["size_bytes"] for item in resource_reports),
            "resources": resource_reports,
            "basename_collisions": basename_collisions,
            "extracted_file": primary.get("extracted_file"),
            "size_bytes": primary.get("size_bytes"),
            "sha256": primary.get("sha256"),
            "status": "extracted" if resource_reports else "not_found"
        }

    with target.open("rb") as f:
        head = f.read(256)
    parts = head.split(b"\0")
    header_strings = []
    for part in parts[:4]:
        if not part:
            continue
        try:
            header_strings.append(part.decode("ascii"))
        except UnicodeDecodeError:
            break

    input_report = {
        "apk": APK.name,
        "archive_member": member,
        "extracted_file": str(target),
        "size_bytes": target.stat().st_size,
        "sha256": h.hexdigest(),
        "first_32_bytes_hex": head[:32].hex(),
        "header_strings": header_strings,
        "looks_like_unityfs": head.startswith(b"UnityFS\0"),
        "stream_resource_companion": resource_report,
    }
    Path("unity-input-report.json").write_text(json.dumps(input_report, indent=2), encoding="utf-8")
    print(json.dumps(input_report, indent=2))
elif not Path("unity-input-report.json").exists():
    raise SystemExit(f"APK not found: {APK}; no previous input report exists.")

if EXPORT.exists():
    files = [p for p in EXPORT.rglob("*") if p.is_file()]
else:
    files = []
counts = Counter(p.suffix.lower() or "[no extension]" for p in files)
total_bytes = sum(p.stat().st_size for p in files)
export_report = {
    "export_directory": str(EXPORT),
    "export_exists": EXPORT.exists(),
    "file_count": len(files),
    "total_size_bytes": total_bytes,
    "extensions": dict(sorted(counts.items(), key=lambda item: (-item[1], item[0]))),
    "sample_files": [str(p.relative_to(EXPORT)) for p in sorted(files)[:80]],
}
# Build a lightweight inventory to identify game-specific assets without uploading the
# full 1.5 GB export. Match both paths and filenames; keep only a bounded sample.
KEYWORDS = {
    "plants": ["plant", "pea", "sunflower", "wallnut", "wall-nut", "potato", "cherry", "cactus", "gatling", "torchwood"],
    "zombies": ["zombie", "gargantuar", "imp", "conehead", "buckethead", "football", "newspaper", "dancing"],
    "levels_and_modes": ["level", "stage", "scene", "world", "map", "battle", "challenge", "minigame", "survival", "adventure"],
    "ui": ["ui", "button", "panel", "menu", "hud", "canvas", "icon", "font"],
    "audio": ["audio", "sound", "music", "voice", "bgm", "sfx"],
    "effects": ["effect", "particle", "projectile", "bullet", "explosion", "animation", "anim"],
}
path_hits = {group: [] for group in KEYWORDS}
for path in files:
    lowered = str(path.relative_to(EXPORT)).lower()
    for group, words in KEYWORDS.items():
        if any(word in lowered for word in words):
            if len(path_hits[group]) < 250:
                path_hits[group].append(str(path.relative_to(EXPORT)))

top_level = Counter()
for path in files:
    rel = path.relative_to(EXPORT)
    top_level[rel.parts[0] if rel.parts else "[root]"] += 1

export_report["top_level_directories"] = dict(top_level.most_common(80))
export_report["keyword_path_matches"] = path_hits
export_report["scene_files"] = [str(p.relative_to(EXPORT)) for p in files if p.suffix.lower() in {".unity", ".scene"}][:250]
export_report["prefab_files"] = [str(p.relative_to(EXPORT)) for p in files if p.suffix.lower() == ".prefab"][:250]
export_report["asset_bundle_files"] = [str(p.relative_to(EXPORT)) for p in files if p.suffix.lower() in {".asset", ".bundle", ".ab"}][:250]
Path("unity-export-report.json").write_text(json.dumps(export_report, indent=2), encoding="utf-8")
print(json.dumps(export_report, indent=2))
