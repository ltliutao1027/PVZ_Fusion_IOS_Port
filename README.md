# PVZ_Fusion_IOS_Port

## Animation evidence handoff

The Unity Editor menu `PVZ Fusion iOS/Import Animation Resource Index` validates and copies the generated exact-identity index to `Assets/StreamingAssets/UnityAnimationResourceIndex.json`.

Importer validation checks the declared schema and identity policy, summary-to-array counts, crop coverage arithmetic, and the aggregate keyframe count across clips. It rejects null clip/keyframe entries, empty clip names, invalid (negative/NaN/infinite) keyframe times, negative mapping indices, and malformed serialized Sprite identity pairs. Sprite names remain descriptive only; they are never used to substitute for exact collection + PathID identity.

`PVZ Fusion iOS/Export Animation Evidence CSV` exports the validated serialized keyframe and crop evidence to `Assets/StreamingAssets/UnityAnimationEvidence.csv`. This CSV is an evidence handoff, not a runtime Animator/SpriteRenderer binding.

`PVZ Fusion iOS/Export Animation Binding Path Evidence CSV` exports the separate Animator-relative hierarchy-path correlation to `Assets/StreamingAssets/UnityAnimationBindingPathEvidence.csv`. It includes controller/state, candidate Transform-relative paths and component types, serialized initial Sprite identity, initial frame-index evidence (JSON text), and mapping indices. These are correlation candidates reconstructed from serialized evidence, not confirmed runtime renderer assignments; CRC32/path-hash matching and runtime reassignment remain caveats.

The generated index summary also classifies animated Sprite crop coverage by status, separating identities with no crop link from linked-but-uncropped assets and successfully cropped assets. Both rectangular atlas crops (`cropped`) and tight-mesh atlas crops (`cropped_tight_mesh`) count as usable when an output PNG is present. This makes extraction gaps actionable without treating missing files as successful matches.

After building `unity-animation-resource-index.json`, run `python scripts/export_unmatched_animation_sprites.py` to write `unity-animation-unmatched-sprites.json` and `unity-animation-unmatched-sprites.csv`. The manifest groups missing crops by exact collection + PathID, distinguishes identities with no crop link from linked assets without a usable crop, and includes clip names and keyframe times so extraction gaps can be traced without name-based matching.

The CI source-contract test `scripts/test_unity_animation_resource_index_importer.py` guards these importer validation conditions. Static CI does not compile C# with Unity or verify rendered gameplay. Original runtime bindings, Unity Editor compile/play-mode validation, iOS build/Xcode validation, and device testing remain outstanding.
