# PVZ_Fusion_IOS_Port

## Animation evidence handoff

The Unity Editor menu `PVZ Fusion iOS/Import Animation Resource Index` validates and copies the generated exact-identity index to `Assets/StreamingAssets/UnityAnimationResourceIndex.json`.

Importer validation checks the declared schema and identity policy, summary-to-array counts, crop coverage arithmetic, and the aggregate keyframe count across clips. It rejects null clip/keyframe entries, empty clip names, invalid (negative/NaN/infinite) keyframe times, negative mapping indices, and malformed serialized Sprite identity pairs. Sprite names remain descriptive only; they are never used to substitute for exact collection + PathID identity.

`PVZ Fusion iOS/Export Animation Evidence CSV` exports the validated serialized keyframe and crop evidence to `Assets/StreamingAssets/UnityAnimationEvidence.csv`. This CSV is an evidence handoff, not a runtime Animator/SpriteRenderer binding.

The CI source-contract test `scripts/test_unity_animation_resource_index_importer.py` guards these importer validation conditions. Static CI does not compile C# with Unity or verify rendered gameplay. Original runtime bindings, Unity Editor compile/play-mode validation, iOS build/Xcode validation, and device testing remain outstanding.
