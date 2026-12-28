# Minimal Unity project metadata bootstrap

This directory now contains the first Unity project metadata files, based on the AssetRipper analysis #326.

## Version basis
- Unity Editor: 2022.3.62f1, the version reported by the extracted Unity data archive.
- URP package: 14.0.11 (Unity 2022.3-compatible major line).
- TextMesh Pro: 3.0.6.
- Unity UI (UGUI): 1.0.0.
- Unity Test Framework: 1.1.33.

## Scope and limitation
These files initialize package resolution and identify the editor version; they do **not** constitute a complete Unity project. Unity Editor must open the folder and generate/normalize ProjectSettings. Scene files, serialized prefabs, original scripts and PPtr asset bindings remain to be reconstructed from the analysis evidence. Package versions are a bootstrap selection and must be checked against the actual installed editor/package resolver before build.

## Next reconstruction tranche
1. Restore minimal serialized scene files for the recovered startup paths Assets/Scenes/Main.unity and Assets/ANewPVZ/NewPVZ.unity.
2. Generate ProjectSettings/EditorBuildSettings.asset with build indices matching the observed menu transition to scene index 1.
3. Attach the lifecycle bridge only after validating the reflection targets against extracted metadata.
4. Add the evidence-backed asset mapping and project preflight checks.
