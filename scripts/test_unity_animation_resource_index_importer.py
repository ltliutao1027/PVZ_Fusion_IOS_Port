#!/usr/bin/env python3
"""Static regression checks for the Unity Editor animation evidence importer."""
from pathlib import Path

source = Path("ios-port/Assets/Editor/UnityAnimationResourceIndexImporter.cs").read_text(encoding="utf-8")

required_contracts = (
    "using System.Collections.Generic;",
    "List<string> cropFiles = new List<string>();",
    "observedKeyframeCount",
    "summary.streamed_sprite_keyframe_count does not match total clip keyframes.",
    "clips array contains a null entry",
    "contains a null keyframe",
    "float.IsNaN(frame.time)",
    "float.IsInfinity(frame.time)",
    "frame.time < 0f",
    "frame.mapping_index < 0",
    "frame.sprite_key.Length != 2",
    "frame.sprite_key[1] == \"0\"",
    "GetImportedIndexValidation",
    'Import Recovered Animation Sprite Crops',
    "OpenFolderPanel",
    "Path.IsPathRooted(relative)",
    "Replace('\\\\', '/')",
    'relative.Contains("../")',
    "File.Exists(source)",
    "Assets/RecoveredAnimationSprites",
    "ImportAssetOptions.ForceSynchronousImport",
    "runtime Animator bindings are not assigned.",
    "Export Animation Evidence CSV",
    "sprite_collection,sprite_path_id",
    "sprite.sprite_key.Length != frame.sprite_key.Length",
    "sprite.sprite_key[0] != spriteCollection",
    "sprite.sprite_key[1] != spritePathId",
    "CultureInfo.InvariantCulture",
    "UnityAnimationResourceIndexBindingEvidence[] binding_evidence",
    "Export Animation Binding Path Evidence CSV",
    "UnityAnimationBindingPathEvidence.csv",
    "contains a null binding evidence entry",
    "negative binding evidence index",
    "candidate_relative_paths",
    "candidate_component_types",
    "generic_binding_index",
    "initial_sprite_object_key",
    "initial_frame_indices_json",
    "Csv(evidence.initial_frame_indices_json)",
    'asset.crop_status == "cropped_tight_mesh"',
    'asset.crop_status == "cropped_unmatched_sprite"',
    "serialized candidates, not confirmed runtime renderer assignments.",
)
if "\\n" in source:
    raise SystemExit("Animation index importer contains literal \\n escape sequences instead of source newlines")

for contract in required_contracts:
    if contract not in source:
        raise SystemExit("Animation index importer is missing validation contract: " + contract)

print("Animation index importer static integrity contracts: passed")
