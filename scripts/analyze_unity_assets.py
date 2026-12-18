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

    with target.open("rb") as f:
        head = f.read(256)
    parts = head.split(b"\\0")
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
        "looks_like_unityfs": head.startswith(b"UnityFS\\0"),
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
Path("unity-export-report.json").write_text(json.dumps(export_report, indent=2), encoding="utf-8")
print(json.dumps(export_report, indent=2))
