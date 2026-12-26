#!/usr/bin/env python3
"""Guard Unity raw-object indexing against broad scene-object deserialization."""
from pathlib import Path

source = Path("scripts/analyze_unity_raw_object_index.py").read_text(encoding="utf-8")
expected_asset_types = ("SpriteAtlas", "Sprite", "Texture2D")
expected_selective_types = (
    "GameObject", "Transform", "RectTransform", "ParticleSystem",
    "ParticleSystemRenderer", "SpriteRenderer", "SortingGroup",
)
eager_gate = next(
    (line.strip() for line in source.splitlines()
     if line.strip().startswith("if typ not in (") and "SpriteAtlas" in line),
    None,
)
assert eager_gate is not None, "Eager target-object gate is missing"
for object_type in expected_asset_types:
    assert f'"{object_type}"' in eager_gate, f"{object_type} missing from eager pass"
for object_type in expected_selective_types:
    assert f'"{object_type}"' not in eager_gate, f"{object_type} must not be read eagerly"
assert "object_lookup[(fn, safe_name" in source, "Object handles must be indexed without reading"
assert 'ref.get("field_path") == "$.m_GameObject"' in source
assert "seen_selective" in source, "Selective traversal must deduplicate reads"
assert "successfully_read_selective" in source, "Successful reads must be tracked independently of traversal identity"
assert "counted_direct_components" in source, "Direct component identity must be counted once even after an ancestry read"
assert "elif key in successfully_read_selective:" in source, "Previously read Transform ancestry nodes must still count as direct components"
assert "if key in seen_selective:" in source, "Duplicate queue entries must not trigger another object read"
assert 'typ == "GameObject" and ".m_Component" in field_path' in source
assert '"m_Father" in field_path or "m_Children" in field_path' in source
assert 'pending.append(((fn,pid),False,True))' in source, "Direct components must be tagged independently of expansion"
assert 'if expand:' in source, "Only owner/hierarchy nodes may expand references"
assert 'expand = expand or typ in ("GameObject","Transform","RectTransform")' in source, "Direct Transform reads must preserve ancestry traversal"
assert "key,expand,is_direct_component=pending.pop()" in source
assert "if is_direct_component and key not in counted_direct_components:" in source, "Direct component counts must be recorded once after successful reads"
assert 'data = obj.read_typetree(' in source and 'nodes=base_header_node, wrap=False, check_read=False' in source, "MonoBehaviour fallback must parse the canonical header directly"
assert 'from UnityPy.helpers.TypeTreeNode import TypeTreeNode' in source
assert 'root = TypeTreeNode(' in source and 'm_Children=merged_children' in source, "Generated TypeTree must use the canonical MonoBehaviour root"
assert 'generator.cache[(assembly, fullname)] = root' in source, "Rebuilt TypeTree roots must be cached"
assert 'failed to dump nodes raw' in source, "The known generated-root failure must remain documented in the parser"
assert "mono_script_identity_index={}" in source, "All MonoBehaviour script identities must be indexed independently of keyword filtering"
assert '"custom_serialized_field_names"' in source, "MonoBehaviour custom serialized field availability must be reported"
assert '"read_mode": "typetree" if first_error is None else "base_header_fallback"' in source
assert "direct_component_mono_behaviours = []" in source, "Direct MonoBehaviour component identities must have a dedicated inventory"
assert '"direct_component_mono_behaviours":direct_component_mono_behaviours' in source
assert "if class_name and any(token in class_name.lower()" in source, "Particle/gameplay candidates must remain separately filtered"
assert '"selective_direct_component_counts"' in source
assert '"selective_direct_component_unresolved_reference_count"' in source
assert "data=obj.read()" in source, "Selected objects must still be deserialized"
assert 'row["object_name"]' in source
assert 'row["pointer_refs"]=walk(data)' in source
print("Unity raw-object selective parsing contract checks passed.")

assert 'direct_component_mono_behaviour_read_count = selective_component_type_counts["MonoBehaviour"]' in source, "Successful direct MonoBehaviour reads must be counted independently"
assert '"direct_component_mono_behaviour_inventory_count":len(direct_component_mono_behaviours)' in source
assert '"direct_component_mono_behaviour_identity_missing_count":direct_component_mono_behaviour_identity_missing_count' in source
assert '"direct_component_mono_behaviour_script_identity_unresolved_count":direct_component_mono_behaviour_script_identity_unresolved_count' in source
assert '"direct_component_mono_behaviour_custom_field_object_count":direct_component_mono_behaviour_custom_field_object_count' in source
assert '"direct_component_mono_behaviour_read_mode_counts":direct_component_mono_behaviour_read_mode_counts' in source

assert 'key not in base_header_fields and key != "object_reader"' in source, "UnityPy reader internals must not be classified as serialized custom fields"

assert 'from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator' in source, "MonoBehaviour TypeTree generator must be wired"
assert 'generator.load_il2cpp(il2cpp_path.read_bytes(), metadata_path.read_bytes())' in source, "Generator must load the matching Android IL2CPP binary and metadata"
assert 'env.typetree_generator = generator' in source, "Generated TypeTrees must be attached to the Unity environment"
assert '"typetree_generator":typetree_generator_status' in source, "Generator availability and failures must be reported"
assert '"typetree_error": safe_name(first_error)' in source, "Per-object TypeTree failures must be retained"
assert 'active_generator = env.typetree_generator' in source and 'env.typetree_generator = None' in source, "Failed generated reads must retry the canonical base header without the generator"
assert 'first_error_traceback = traceback.format_exc()' in source, "Generated TypeTree failures must retain a diagnostic traceback"
assert '"mono_behaviour_typetree_failure_samples":typetree_failure_samples' in source, "Representative generated TypeTree failures must be included in the report"

assert 'base_header_node = header_object._get_typetree_node()' in source, "Canonical MonoBehaviour header must be captured before generated reads"
assert 'merged_children = (' in source and 'm_Children=merged_children' in source, "Generated TypeTree must retain the canonical Unity header alignment under a canonical root"
assert 'base_children[:base_name_index + 1]' in source and 'generated_children[generated_name_index + 1:]' in source, "Only generated custom fields may follow the canonical header"

assert 'expected_header = ["m_GameObject", "m_Enabled", "m_Script", "m_Name"]' in source, "Canonical MonoBehaviour header order must be checked before merging"
assert 'if base_header_names != expected_header:' in source and 'if generated_header_names != expected_header:' in source, "Header alignment must fail closed when node order differs"

workflow = Path(".github/workflows/unity-assets-analysis.yml").read_text(encoding="utf-8")
assert "Preflight IL2CPP-backed MonoBehaviour TypeTree generator" in workflow, "TypeTree generator must be preflighted before the long AssetRipper export"
assert workflow.index("Preflight IL2CPP-backed MonoBehaviour TypeTree generator") < workflow.index("Download pinned AssetRipper Linux x64 release"), "TypeTree generator preflight must run before expensive AssetRipper work"
assert "Functional MonoBehaviour TypeTree generation probe" in workflow or "Functional TypeTree probe passed" in workflow, "Preflight must exercise actual script-to-TypeTree generation before AssetRipper"

assert 'if isinstance(value, dict):' in source and 'd = value' in source, "Raw PPtr dictionaries must be recognized"
assert 'def resolve_pointer_target(source_file, pointer):' in source, "MonoScript PPtrs must resolve through the serialized object index"
assert 'def read_monoscript_identity(source_file, pointer):' in source, "MonoScript identity must be read independently from MonoBehaviour TypeTree generation"
assert 'for indexed_obj in objects:' in source, "The complete object index must exist before resolving cross-object pointers"
assert 'script_info, script_object = read_monoscript_identity(fn, script_ptr)' in source
assert '"mono_script_pointer_count":mono_script_pointer_count' in source
assert '"mono_script_resolved_count":mono_script_resolved_count' in source
assert '"mono_script_unresolved_count":max(0, mono_script_pointer_count - mono_script_resolved_count)' in source

assert "def external_file_candidates(external):" in source, "Unity external file identifiers must support name and path fields"
assert "assets_file_objects.setdefault(indexed_file_name, indexed_obj.assets_file)" in source, "SerializedFile handles must be indexed once rather than rescanned for every external PPtr"
assert "pointer_resolution_diagnostics" in source and '"external_candidates": candidates' in source, "Unresolved external PPtrs must expose the selected external mapping"
assert 'data = obj.read_typetree(' in source and 'nodes=base_header_node, wrap=False, check_read=False' in source, "Selective direct MonoBehaviour reads must have a canonical-header fallback"
assert 'row["read_mode"] = "base_header_fallback"' in source, "Selective fallback reads must be distinguished from full TypeTree reads"
assert '"mono_script_external_resolution_diagnostics"' in source, "External MonoScript resolution diagnostics must be included in the report"


schema_indexer = Path("scripts/index_il2cpp_mono_behaviour_fields.py").read_text(encoding="utf-8")
assert "def parse_dump(path):" in schema_indexer
assert "def inherited_fields(schema, seen=None):" in schema_indexer
assert "il2cpp_declared_fields_including_bases" in schema_indexer
assert '"native_offsets_are_serialized_offsets": False' in schema_indexer
assert "SerializeField" in schema_indexer and "SerializeReference" in schema_indexer

assert "def generator_nodes_from_json(payload):" in source, "JSON node export fallback parser is missing"
assert "original_get_nodes(assembly, fullname)" in source, "Raw TypeTree node export must remain the primary path"
assert 'getattr(generator, "get_nodes_as_json", None)' in source, "JSON node export must be used when raw marshalling fails"
assert '"json_fallback_success_count"' in source and '"json_fallback_failure_count"' in source
assert '"typetree_node_export_diagnostics"' in source, "The raw-vs-JSON TypeTree export result must be reported"
