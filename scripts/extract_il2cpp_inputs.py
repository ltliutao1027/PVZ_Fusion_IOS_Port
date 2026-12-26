#!/usr/bin/env python3
"""Extract IL2CPP binaries and metadata from the original Android and Windows archives."""
from pathlib import Path
from zipfile import ZipFile
import hashlib, json, struct, sys

root = Path(".")
out = root / "work" / "extracted"
out.mkdir(parents=True, exist_ok=True)

def extract_unique(archive_path, suffix, target_name, basename_only=False):
    archive_path = Path(archive_path)
    wanted = suffix.lower().replace("\\\\", "/")
    with ZipFile(archive_path) as zf:
        names = [n for n in zf.namelist() if not n.endswith("/")]
        if basename_only:
            matches = [n for n in names if n.replace("\\\\", "/").split("/")[-1].lower() == wanted]
        else:
            matches = [n for n in names if n.replace("\\\\", "/").lower().endswith(wanted)]
        if len(matches) != 1:
            candidates = [n for n in names if Path(n).name.lower() in {
                "global-metadata.dat", "libil2cpp.so", "gameassembly.dll"
            }]
            raise RuntimeError(
                f"{archive_path}: expected exactly one match for {suffix!r}, "
                f"found {len(matches)}. Relevant archive entries: {candidates[:30]}"
            )
        dest = out / target_name
        with zf.open(matches[0]) as src, dest.open("wb") as dst:
            while True:
                chunk = src.read(8 * 1024 * 1024)
                if not chunk:
                    break
                dst.write(chunk)
        return {
            "archive": str(archive_path),
            "member": matches[0],
            "output": str(dest),
            "size": dest.stat().st_size,
        }

def inspect(path):
    p = Path(path)
    h = hashlib.sha256()
    with p.open("rb") as f:
        head = f.read(16)
        h.update(head)
        while True:
            chunk = f.read(8 * 1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    result = {
        "file": str(p),
        "size": p.stat().st_size,
        "sha256": h.hexdigest(),
        "first16_hex": head.hex(),
    }
    if "global-metadata" in p.name and len(head) >= 8:
        magic, version = struct.unpack("<II", head[:8])
        result.update({"metadata_magic_hex": hex(magic), "metadata_version_field": version})
    return result

apk = root / "PVZ_Fusion_4.2_AZ.apk"
pc = root / "PVZ_Fusion_4.2_PC.zip"
records = [
    extract_unique(apk, "lib/arm64-v8a/libil2cpp.so", "android-arm64-libil2cpp.so"),
    # APK layouts vary between Unity builds; locate this by its unique filename.
    extract_unique(apk, "global-metadata.dat", "android-global-metadata.dat", basename_only=True),
    extract_unique(pc, "GameAssembly.dll", "windows-GameAssembly.dll", basename_only=True),
    extract_unique(pc, "global-metadata.dat", "windows-global-metadata.dat", basename_only=True),
]
report = {
    "release_tag": sys.argv[1] if len(sys.argv) > 1 else "v0.1",
    "extracted": records,
    "inspection": [
        inspect(out / name)
        for name in (
            "android-arm64-libil2cpp.so",
            "android-global-metadata.dat",
            "windows-GameAssembly.dll",
            "windows-global-metadata.dat",
        )
    ],
    "notes": [
        "This is an initial binary/metadata inventory, not a recovered Unity source project.",
        "IL2CPP metadata can restore type/method declarations and analysis scaffolding, but not original method bodies.",
    ],
}
Path("analysis-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
