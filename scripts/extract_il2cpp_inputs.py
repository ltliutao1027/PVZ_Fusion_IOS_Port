#!/usr/bin/env python3
"""Extract only the IL2CPP binaries and metadata needed for initial inspection."""
from pathlib import Path
from zipfile import ZipFile
import hashlib, json, struct, sys

root = Path(".")
out = root / "work" / "extracted"
out.mkdir(parents=True, exist_ok=True)

def extract_unique(archive_path, suffix, target_name):
    archive_path = Path(archive_path)
    with ZipFile(archive_path) as zf:
        matches = [n for n in zf.namelist() if n.replace("\\", "/").endswith(suffix)]
        if len(matches) != 1:
            raise RuntimeError(f"{archive_path}: expected exactly one {suffix}, found {len(matches)}: {matches[:8]}")
        dest = out / target_name
        with zf.open(matches[0]) as src, dest.open("wb") as dst:
            while True:
                chunk = src.read(8 * 1024 * 1024)
                if not chunk: break
                dst.write(chunk)
        return {"archive": str(archive_path), "member": matches[0], "output": str(dest), "size": dest.stat().st_size}

def inspect(path):
    p = Path(path)
    h = hashlib.sha256()
    with p.open("rb") as f:
        head = f.read(16)
        h.update(head)
        while True:
            chunk = f.read(8 * 1024 * 1024)
            if not chunk: break
            h.update(chunk)
    result = {"file": str(p), "size": p.stat().st_size, "sha256": h.hexdigest(), "first16_hex": head.hex()}
    if p.name == "global-metadata.dat" and len(head) >= 8:
        magic, version = struct.unpack("<II", head[:8])
        result.update({"metadata_magic_hex": hex(magic), "metadata_version_field": version})
    return result

apk = root / "PVZ_Fusion_4.2_AZ.apk"
pc = root / "PVZ_Fusion_4.2_PC.zip"
records = []
records.append(extract_unique(apk, "lib/arm64-v8a/libil2cpp.so", "android-arm64-libil2cpp.so"))
records.append(extract_unique(apk, "asset/bin/Data/Managed/Metadata/global-metadata.dat", "android-global-metadata.dat"))
records.append(extract_unique(pc, "GameAssembly.dll", "windows-GameAssembly.dll"))
records.append(extract_unique(pc, "PlantsVsZombiesRH_Data/il2cpp_data/Metadata/global-metadata.dat", "windows-global-metadata.dat"))
report = {
    "release_tag": sys.argv[1] if len(sys.argv) > 1 else "v0.1",
    "extracted": records,
    "inspection": [inspect(out / name) for name in (
        "android-arm64-libil2cpp.so", "android-global-metadata.dat",
        "windows-GameAssembly.dll", "windows-global-metadata.dat"
    )],
    "notes": [
        "This is an initial binary/metadata inventory, not a recovered Unity source project.",
        "IL2CPP metadata can restore type/method declarations and analysis scaffolding, but not original method bodies."
    ]
}
Path("analysis-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
