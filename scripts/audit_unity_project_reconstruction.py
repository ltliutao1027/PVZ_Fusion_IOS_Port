#!/usr/bin/env python3
"""Audit Unity project reconstruction inputs and Android native plugin evidence."""
import json
import shutil
import subprocess
import zipfile
from collections import Counter
from pathlib import Path

APK = Path("PVZ_Fusion_4.2_AZ.apk")
EXPORT = Path("work/primary-export")
OUT = Path("unity-project-reconstruction-audit-report.json")

def rel_inventory(root):
    rows = []
    if root.exists():
        for p in root.rglob("*"):
            if p.is_file():
                try:
                    rows.append((p.relative_to(root).as_posix(), p.stat().st_size))
                except OSError:
                    pass
    return rows

def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"_error": str(exc)}

def elf_report(data, name):
    result = {"path": name, "size_bytes": len(data), "elf": data[:4] == b"\x7fELF"}
    if not result["elf"]:
        return result
    readelf = shutil.which("readelf")
    if not readelf:
        result["readelf_available"] = False
        return result
    import tempfile
    with tempfile.NamedTemporaryFile() as tmp:
        tmp.write(data)
        tmp.flush()
        dyn = subprocess.run([readelf, "-d", tmp.name], capture_output=True, text=True)
        syms = subprocess.run([readelf, "--dyn-syms", "--wide", tmp.name], capture_output=True, text=True)
    needed = []
    soname = None
    for line in dyn.stdout.splitlines():
        if "(NEEDED)" in line and "[" in line:
            needed.append(line.split("[", 1)[1].split("]", 1)[0])
        if "(SONAME)" in line and "[" in line:
            soname = line.split("[", 1)[1].split("]", 1)[0]
    exported = []
    for line in syms.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 8 and parts[3] in ("FUNC", "OBJECT") and parts[4] == "GLOBAL" and parts[6] != "UND":
            exported.append(parts[7].split("@", 1)[0])
    result.update({"soname": soname, "needed_libraries": sorted(set(needed)),
                   "global_defined_dynamic_symbol_count": len(set(exported)),
                   "global_defined_dynamic_symbol_samples": sorted(set(exported))[:40],
                   "readelf_exit_codes": {"dynamic": dyn.returncode, "symbols": syms.returncode}})
    return result

def main():
    exported = rel_inventory(EXPORT)
    ext_counts = Counter(Path(p).suffix.lower() or "<none>" for p, _ in exported)
    paths = [p for p, _ in exported]
    lower_paths = [p.lower() for p in paths]
    settings_names = [
        "Assets/PlayerSettings/PlayerSettings.json",
        "Assets/GraphicsSettings/GraphicsSettings.json",
        "Assets/InputManager/InputManager.json",
        "Assets/QualitySettings/QualitySettings.json",
        "Assets/BuildSettings/UnreadableBuildSettings_897188C4.json",
        "Assets/EditorSettings/EditorSettings.json",
    ]
    settings = {}
    for rel in settings_names:
        p = EXPORT / rel
        if p.exists():
            obj = read_json(p)
            keys = list(obj) if isinstance(obj, dict) else []
            settings[rel] = {"present": True, "top_level_keys": keys[:100], "read_error": obj.get("_error") if isinstance(obj, dict) else None}
        else:
            settings[rel] = {"present": False}
    project_markers = {
        "exported_Assets_directory": (EXPORT / "Assets").is_dir(),
        "ProjectSettings_directory": (EXPORT / "ProjectSettings").is_dir(),
        "Packages_manifest": (EXPORT / "Packages/manifest.json").is_file(),
        "CSharp_source_files": sum(p.endswith(".cs") for p in paths),
        "managed_assemblies": sum(p.lower().endswith(".dll") for p in paths),
        "unity_scene_files": sum(p.lower().endswith(".unity") for p in paths),
        "unity_prefab_files": sum(p.lower().endswith(".prefab") for p in paths),
        "glb_hierarchy_exports": sum(p.lower().endswith(".glb") for p in paths),
        "asset_bundle_files": sum("assetbundle" in p.lower() or p.lower().endswith(".bundle") for p in paths),
    }
    glb_samples = [p for p in paths if p.lower().endswith(".glb")][:80]
    unity_config_assets = [p for p in paths if any(x in p.lower() for x in
        ("playersettings", "graphicssettings", "inputmanager", "buildsettings", "qualitysettings"))][:80]

    apk_result = {"present": APK.exists(), "native_libraries": [], "plugin_payload_paths": [],
                  "unity_runtime_payloads": [], "other_runtime_metadata": [], "abis": []}
    if APK.exists():
        with zipfile.ZipFile(APK) as z:
            names = z.namelist()
            for name in names:
                low = name.lower()
                if low.startswith("lib/") and low.endswith(".so"):
                    apk_result["native_libraries"].append(elf_report(z.read(name), name))
                if (low.startswith("assets/plugins/") or "/plugins/" in low or
                    low.startswith("assets/bin/data/plugins/")):
                    apk_result["plugin_payload_paths"].append({"path": name, "size_bytes": z.getinfo(name).file_size})
                if any(token in low for token in ("globalgamemanagers", "boot.config", "resources.assets",
                    "sharedassets", "global-metadata.dat", "data.unity3d", "resources.resource")):
                    apk_result["unity_runtime_payloads"].append({"path": name, "size_bytes": z.getinfo(name).file_size})
                if any(token in low for token in ("manifest", "runtimeinitializeonloads", "scriptingassemblies")):
                    apk_result["other_runtime_metadata"].append(name)
            apk_result["abis"] = sorted({x["path"].split("/")[1] for x in apk_result["native_libraries"] if len(x["path"].split("/")) > 2})
    libs = apk_result["native_libraries"]
    core_names = {"libunity.so", "libil2cpp.so", "libmain.so", "lib_burst_generated.so"}
    for lib in libs:
        base = Path(lib["path"]).name
        lib["initial_classification"] = "Unity/IL2CPP runtime candidate" if base in core_names else "third-party or game-specific native library candidate"
        lib["classification_note"] = "Name-based triage only; verify ownership from plugin metadata and symbol/dependency evidence."

    report = {
        "title": "Unity project reconstruction and Android native dependency audit",
        "scope": "Inventory of the AssetRipper export and APK runtime/plugin inputs. Does not claim that an exported asset tree is a rebuildable Unity project.",
        "unity_export": {
            "exists": EXPORT.exists(), "file_count": len(exported),
            "total_size_bytes": sum(size for _, size in exported),
            "extension_counts": dict(sorted(ext_counts.items())),
            "project_markers": project_markers,
            "scene_prefab_interpretation": {
                "scene_file_count": project_markers["unity_scene_files"],
                "prefab_file_count": project_markers["unity_prefab_files"],
                "glb_hierarchy_export_count": project_markers["glb_hierarchy_exports"],
                "glb_samples": glb_samples,
                "note": "GLB hierarchy exports are useful structural evidence but are not native Unity .prefab assets or a substitute for scene serialization."
            },
            "serialized_project_settings_assets": settings,
            "project_setting_related_export_paths": unity_config_assets,
            "top_level_directories": sorted({p.split("/", 1)[0] for p in paths}),
        },
        "android_apk": apk_result,
        "ios_replacement_assessment": {
            "android_native_library_count": len(libs),
            "ios_native_payloads_found_in_this_apk": 0,
            "replacement_status": "unresolved",
            "note": "The APK contains Android ELF .so binaries. Unity core libraries are not portable to iOS; any non-core plugin needs a verified iOS package or replacement. Name-based classification is preliminary."
        },
        "reconstruction_gaps": [
            "No native Unity scene (.unity) or prefab (.prefab) files were found in the AssetRipper export inventory; inspect raw serialized scene/object references and determine whether they can be reconstructed.",
            "AssetRipper export does not include ProjectSettings/ProjectVersion.txt or Packages/manifest.json as a complete project scaffold.",
            "No C# source files or managed DLLs were found in the exported file inventory; gameplay logic must be sourced, recovered from IL2CPP evidence, or reimplemented.",
            "The Android native libraries require ownership and iOS replacement analysis before an iOS player can be built."
        ],
        "recommended_next_actions": [
            "Recover scene/build-scene references and serialized hierarchy/object links from the original Unity data, then decide whether scenes can be reconstructed.",
            "Identify any non-core Android .so owners and their Unity plugin/import metadata; confirm required iOS equivalents.",
            "Choose the gameplay logic source strategy (original project/source, a legitimate iOS build input set, or reimplementation).",
            "Only then create a Unity 2022.3.62f1-compatible project scaffold and move to a macOS/Xcode build pipeline."
        ]
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(OUT),
        "export_file_count": len(exported),
        "scene_files": project_markers["unity_scene_files"],
        "prefab_files": project_markers["unity_prefab_files"],
        "glb_hierarchy_exports": project_markers["glb_hierarchy_exports"],
        "csharp_sources": project_markers["CSharp_source_files"],
        "managed_assemblies": project_markers["managed_assemblies"],
        "android_native_libraries": len(libs),
        "plugin_payload_paths": len(apk_result["plugin_payload_paths"]),
        "unity_runtime_payloads": len(apk_result["unity_runtime_payloads"])
    }, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
