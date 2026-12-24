#!/usr/bin/env python3
"""Audit whether extracted Android Unity inputs are sufficient to start an iOS port."""
import json
import platform
import shutil
import zipfile
from pathlib import Path

APK = Path("PVZ_Fusion_4.2_AZ.apk")
OUT = Path("ios-port-feasibility-audit-report.json")
ROOT = Path(".")
EXPORT = Path("work/primary-export")

def read_json(name):
    p = ROOT / name
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"_read_error": str(exc)}

def file_inventory():
    counts = {}
    total = 0
    samples = []
    if EXPORT.exists():
        for p in EXPORT.rglob("*"):
            if p.is_file():
                total += 1
                ext = p.suffix.lower() or "<no extension>"
                counts[ext] = counts.get(ext, 0) + 1
                if len(samples) < 30:
                    samples.append(str(p.relative_to(EXPORT)))
    return {"exists": EXPORT.exists(), "file_count": total,
            "extension_counts": dict(sorted(counts.items(), key=lambda x: (-x[1], x[0]))),
            "sample_paths": samples}

def apk_inventory():
    result = {"present": APK.exists(), "native_libraries": [], "unity_entries": [],
              "ios_native_payloads": [], "abis": []}
    if not APK.exists():
        return result
    with zipfile.ZipFile(APK) as z:
        names = z.namelist()
        for n in names:
            low = n.lower()
            if low.startswith("lib/") and low.endswith((".so", ".a", ".dylib")):
                result["native_libraries"].append({"path": n, "size_bytes": z.getinfo(n).file_size})
            if "assets/bin/data/" in low and low.endswith((".unity3d", ".resource", ".assets")):
                result["unity_entries"].append({"path": n, "size_bytes": z.getinfo(n).file_size})
            if low.endswith((".xcframework", ".framework", ".a", ".dylib")) and ("ios" in low or "iphone" in low):
                result["ios_native_payloads"].append(n)
        result["abis"] = sorted({entry["path"].split("/")[1] for entry in result["native_libraries"] if isinstance(entry, dict) and entry.get("path", "").startswith("lib/") and len(entry["path"].split("/")) > 2})
    return result

def main():
    export_report = read_json("unity-export-report.json") or {}
    input_report = read_json("unity-input-report.json") or {}
    gameplay = read_json("unity-gameplay-config-report.json") or {}
    recipes = read_json("unity-fusion-recipes-report.json") or {}
    asset_deps = read_json("unity-fusion-asset-dependency-report.json") or {}
    anim_logic = read_json("unity-plant-animation-runtime-logic-report.json") or {}
    runtime_catalog = read_json("il2cpp-plant-runtime-catalog-report.json") or {}
    gameplay_systems = read_json("il2cpp-gameplay-system-map-report.json") or {}
    combat_inventory = read_json("il2cpp-combat-core-method-inventory-report.json") or {}
    lifecycle = read_json("il2cpp-plant-lifecycle-override-native-report.json") or {}
    cfg_refine = read_json("il2cpp-plant-lifecycle-override-cfg-refinement-report.json") or {}

    apk = apk_inventory()
    project_markers = {
        "Assets": (ROOT / "Assets").is_dir(),
        "ProjectSettings": (ROOT / "ProjectSettings").is_dir(),
        "Packages_manifest": (ROOT / "Packages/manifest.json").is_file(),
        "Xcode_project": any(ROOT.glob("*.xcodeproj")),
        "Unity_export_is_project": (EXPORT / "ProjectSettings").is_dir() and (EXPORT / "Packages/manifest.json").is_file(),
    }
    ios_native = []
    if EXPORT.exists():
        for p in EXPORT.rglob("*"):
            if p.is_file() and (p.suffix.lower() in (".xcframework", ".framework", ".a", ".dylib")):
                ios_native.append(str(p.relative_to(EXPORT)))

    unity_version = input_report.get("first_32_bytes_hex")
    fusion = {}
    try:
        inst = (recipes.get("instances") or [{}])[0]
        fusion = {"recipe_count": inst.get("recipe_count"),
                  "plant_type_enum_member_count": recipes.get("plant_type_enum_member_count"),
                  "asset_exact_preview_recipe_count": asset_deps.get("result_asset_match_status_frequency", {}).get("exact_preview_found")}
    except Exception:
        pass

    report = {
      "title": "iOS port feasibility audit",
      "audit_scope": "Evidence-based inventory of current Android APK extraction, Unity exports, IL2CPP analysis outputs, and the current build runner. This is not an iOS build.",
      "source_identity": {"apk": input_report.get("apk"), "unity_data_member": input_report.get("archive_member"),
        "data_unity3d_size_bytes": input_report.get("size_bytes"), "data_unity3d_sha256": input_report.get("sha256"),
        "unity_header_is_unityfs": input_report.get("looks_like_unityfs")},
      "unity_export": {"reported_file_count": export_report.get("file_count"),
        "reported_total_size_bytes": export_report.get("total_size_bytes"),
        "extensions": export_report.get("extensions"), "actual_inventory": file_inventory(),
        "gameplay_config_bytes_files": gameplay.get("bytes_file_count"),
        "parsed_gameplay_config_files": gameplay.get("json_parsed_count")},
      "gameplay_and_assets": {"fusion": fusion,
        "plant_runtime_type_count": runtime_catalog.get("plant_type_count"),
        "plant_animation": (anim_logic.get("summary") or {}),
        "gameplay_system_matched_type_count": gameplay_systems.get("matched_target_type_count"),
        "combat_core_inventory_present": bool(combat_inventory)},
      "android_binary_inventory": {"abi_directories": apk.get("abis"),
        "native_library_count": len(apk.get("native_libraries", [])),
        "native_libraries": apk.get("native_libraries"),
        "unity_data_entries": apk.get("unity_entries")},
      "ios_payload_inventory": {"ios_native_payloads_in_apk": apk.get("ios_native_payloads"),
        "ios_native_libraries_in_export": ios_native},
      "il2cpp_evidence": {"lifecycle_override_declarations": (lifecycle.get("summary") or {}).get("override_declaration_count"),
        "lifecycle_nonempty_native_bodies": (lifecycle.get("summary") or {}).get("nonempty_native_body_count"),
        "lifecycle_unresolved_bodies": (lifecycle.get("summary") or {}).get("unresolved_count"),
        "cfg_refinement_summary": cfg_refine.get("summary")},
      "project_readiness": {"project_markers": project_markers,
        "unity_editor_on_runner": shutil.which("Unity") or shutil.which("unity"),
        "xcodebuild_on_runner": shutil.which("xcodebuild"),
        "runner_platform": platform.platform(),
        "ios_build_host_available": bool(shutil.which("xcodebuild"))},
      "readiness_assessment": [
        {"area":"Unity resource extraction","status":"strong_evidence","detail":"A large UnityFS archive and companion resources were extracted; AssetRipper exported a substantial asset set."},
        {"area":"Gameplay configuration and visual assets","status":"substantial_analysis","detail":"Level/configuration files, plant recipes, sprite/texture crops, models and animation graphs are indexed; export is not automatically a rebuildable Unity project."},
        {"area":"Android IL2CPP logic","status":"static_analysis_only","detail":"The available native binary and metadata are Android ARM64. These code addresses and machine code are not an iOS executable and cannot be copied into an iOS build."},
        {"area":"iOS native plugin compatibility","status":"not_demonstrated","detail":"The audit inventories Android .so files and searches for iOS frameworks/libraries; each required plugin still needs an iOS implementation or a verified Unity-compatible iOS package."},
        {"area":"Rebuildable Unity project","status":"missing_project_scaffold" if not project_markers["Unity_export_is_project"] else "project_scaffold_detected","detail":"A full project requires compatible Assets, ProjectSettings, Packages/manifest.json, scenes/build settings and scripts; AssetRipper's asset export alone is not sufficient."},
        {"area":"IPA build and signing","status":"not_available_on_current_runner" if not shutil.which("xcodebuild") else "xcodebuild_detected","detail":"The current GitHub Actions runner is Linux; iOS player builds require a supported macOS/Xcode toolchain and signing/provisioning configuration."}
      ],
      "critical_blockers": [
        "Obtain or reconstruct a complete, compatible Unity project scaffold (ProjectSettings, Packages, scenes/build settings and required scripts).",
        "Determine a viable iOS game-logic strategy: original Unity project/source, legitimate iOS IL2CPP build inputs, or a substantial reimplementation. Android libil2cpp.so is not reusable as iOS code.",
        "Map every required Android native .so dependency to an iOS-compatible equivalent or replace it.",
        "Run a Unity iOS build on macOS with the required Unity version/modules, Xcode version, Apple signing certificate and provisioning profile."
      ],
      "recommended_next_phase": [
        "Generate a complete native-library dependency table: APK library, imported Unity plugin owner, symbols/imports, and iOS replacement status.",
        "Audit project reconstruction inputs: scenes, serialized assets, scripts, package manifest, PlayerSettings, graphics/input settings and build scenes.",
        "Choose the logic recovery route before attempting an IPA build; do not treat Android ARM64 IL2CPP disassembly as a ported iOS player.",
        "Create a minimal macOS Unity iOS build pipeline only after the missing project and plugin inputs are supplied."
      ],
      "limitations": [
        "Presence/absence checks are limited to the repository workspace and exported asset tree available to this workflow.",
        "An absent iOS framework in the APK does not prove no iOS plugin source exists elsewhere; it only means this input set does not provide one.",
        "The audit does not prove that the exported assets can be reimported without loss or that the game will run after reconstruction.",
        "No Xcode project, Unity iOS player, IPA, device deployment or runtime test is produced by this audit."
      ]
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output":str(OUT),"project_markers":project_markers,
      "android_abi_directories":apk.get("abis"),"android_native_library_count":len(apk.get("native_libraries",[])),
      "unity_export_file_count":export_report.get("file_count"),"critical_blocker_count":len(report["critical_blockers"])},ensure_ascii=False,indent=2))

if __name__ == "__main__":
    main()
