#!/usr/bin/env python3
"""Build an evidence-ranked startup/lifecycle inventory from recovered Unity scene metadata."""
import json
from collections import Counter
from pathlib import Path

SCENE = Path("unity-scene-reconstruction-report.json")
BRIDGE = Path("unity-scene-il2cpp-bridge-report.json")
OUT = Path("unity-startup-lifecycle-report.json")

for p in (SCENE, BRIDGE):
    if not p.is_file():
        raise SystemExit(f"Missing {p}")

scene = json.loads(SCENE.read_text(encoding="utf-8"))
bridge = json.loads(BRIDGE.read_text(encoding="utf-8"))
lifecycle_names = {"Awake", "OnEnable", "Start", "Update", "LateUpdate", "OnDisable", "OnDestroy"}
priority_names = {"Awake": 1, "OnEnable": 2, "Start": 3, "Update": 4, "LateUpdate": 5, "OnDisable": 6, "OnDestroy": 7}
scripts = []
for row in bridge.get("scene_scripts", []):
    methods = []
    for candidate in row.get("il2cpp_candidates", []):
        for method in candidate.get("methods", []):
            signature = method.get("signature", "")
            name = signature.split("(")[0].split()[-1] if "(" in signature and signature.split("(")[0].split() else ""
            if name in lifecycle_names:
                methods.append({"name": name, "signature": signature, "android_rva": method.get("rva"),
                                "phase_rank": priority_names[name], "type_def_index": candidate.get("type_def_index")})
    scripts.append({
        "scene": row.get("scene"), "gameobject": row.get("gameobject"),
        "assembly": row.get("assembly"), "namespace": row.get("namespace"),
        "class_name": row.get("class_name"), "match_status": row.get("match_status"),
        "lifecycle_methods": sorted(methods, key=lambda x: x["phase_rank"])
    })

counts = Counter(m["name"] for s in scripts for m in s["lifecycle_methods"])
startup = scene.get("startup_metadata", {}).get("entries", {})
runtime_init = startup.get("assets/bin/Data/RuntimeInitializeOnLoads.json", {}).get("parsed", [])
assemblies = startup.get("assets/bin/Data/ScriptingAssemblies.json", {}).get("parsed", [])
# BuildSettings may be unreadable to UnityPy while its raw serialized payload is intact.
# Decode the leading Unity string-array (scene path list) directly from the captured bytes.
build_scene_paths = []
build_scene_decode = {"status": "unavailable"}
for candidate in scene.get("build_settings_objects", []):
    raw_hex = candidate.get("raw_diagnostics", {}).get("raw_prefix_hex")
    if not raw_hex:
        continue
    try:
        import struct
        raw = bytes.fromhex(raw_hex)
        offset = 0
        count = struct.unpack_from("<i", raw, offset)[0]
        offset += 4
        if count < 0 or count > 512:
            raise ValueError(f"implausible scene count: {count}")
        decoded = []
        for index in range(count):
            length = struct.unpack_from("<i", raw, offset)[0]
            offset += 4
            if length < 0 or length > 16384 or offset + length > len(raw):
                raise ValueError(f"invalid string length at scene {index}: {length}")
            decoded.append(raw[offset:offset + length].decode("utf-8"))
            offset += length
        build_scene_paths = [{"build_index": i, "path": path} for i, path in enumerate(decoded)]
        build_scene_decode = {"status": "decoded_from_raw_serialized_payload",
                              "scene_count": count, "bytes_consumed": offset,
                              "serialized_file": candidate.get("serialized_file"),
                              "path_id": candidate.get("path_id")}
        break
    except Exception as exc:
        build_scene_decode = {"status": "decode_failed", "error": type(exc).__name__ + ": " + str(exc)}

report = {
    "title": "Unity startup and scene lifecycle evidence map",
    "scene_script_count": len(scripts),
    "matched_scene_script_count": sum(1 for s in scripts if s["match_status"] == "matched"),
    "scripts_with_lifecycle_methods": sum(1 for s in scripts if s["lifecycle_methods"]),
    "lifecycle_method_counts": dict(counts),
    "scene_lifecycle_inventory": scripts,
    "runtime_initialize_on_loads": runtime_init,
    "scripting_assemblies_metadata": assemblies,
    "build_settings_status": scene.get("build_settings_objects", []),
    "build_scene_decode": build_scene_decode,
    "build_scene_paths": build_scene_paths,
    "scene_asset_status": scene.get("scene_asset_objects", []),
    "evidence_limits": [
        "Lifecycle methods are inferred from IL2CPP metadata signatures, not observed runtime execution.",
        "The ordering Awake/OnEnable/Start is Unity lifecycle semantics, not a proven ordering between different GameObjects.",
        "RuntimeInitializeOnLoads entries are static metadata and do not establish which scene is loaded first.",
        "Android RVAs are not reusable iOS addresses.",
        "BuildSettings and SceneAsset data remain unavailable if their serialized objects cannot be decoded."
    ]
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({
    "report": str(OUT), "scene_script_count": len(scripts),
    "scripts_with_lifecycle_methods": report["scripts_with_lifecycle_methods"],
    "lifecycle_method_counts": dict(counts),
    "runtime_initialize_entry_count": len(runtime_init) if isinstance(runtime_init, list) else None
}, ensure_ascii=False, indent=2))
