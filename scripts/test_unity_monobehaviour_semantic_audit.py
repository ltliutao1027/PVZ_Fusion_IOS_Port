#!/usr/bin/env python3
"""Unit tests for conservative MonoBehaviour PPtr resolution."""
import importlib.util

path = "scripts/audit_unity_monobehaviour_semantics.py"
spec = importlib.util.spec_from_file_location("mono_semantic_audit", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

asset = {"reader": "AssetsTools.NET.Cpp2IL", "error_count": 0, "objects": [{
    "assets_file": "resources.assets", "path_id": "12",
    "script": {"className": "Particle"}, "status": "read",
    "custom_fields": [{"name": "board", "type": "PPtr<$Board>", "children": [
        {"name": "m_FileID", "value": "0"}, {"name": "m_PathID", "value": "77"}]}],
    "fields": [{"name": "board", "type": "PPtr<$Board>", "children": [
        {"name": "m_FileID", "type": "int", "value": "0"},
        {"name": "m_PathID", "type": "SInt64", "value": "77"}]}]
}]}
schema = {"schema_matched_object_count": 1, "objects": [{
    "assets_file": "resources.assets", "path_id": "12",
    "il2cpp_declared_fields_including_bases": [
        {"name": "board", "serialization_candidate": True},
        {"name": "pool", "serialization_candidate": True}]}]}
raw = {"direct_component_mono_behaviours": [{
    "assets_file": "resources.assets", "path_id": "12", "byte_size": 64}],
    "target_objects": [{"assets_file": "resources.assets", "path_id": "77",
                        "type": "Board", "object_name": "Board_A"}]}
result = module.audit(asset, schema, raw)
assert result["asset_object_count"] == 1
assert result["pptr"]["observed_count"] == 1
record = result["representative_objects"][0]
assert record["pptrs"][0]["file_id"] == 0
assert record["pptrs"][0]["resolution"]["status"] == "resolved"
assert record["pptrs"][0]["resolution"]["target_object_name"] == "Board_A"
assert record["candidate_names_not_observed"] == ["pool"]
assert record["object_byte_size"] == 64

# Same PathID in another serialized file must not collide.
idx = module.build_object_index({"target_objects": [
    {"assets_file": "a.assets", "path_id": "9", "type": "Sprite"},
    {"assets_file": "b.assets", "path_id": "9", "type": "Texture2D"}]})
assert module.resolve_pptr("a.assets", 0, 9, "Sprite", idx)["target_type"] == "Sprite"
assert module.resolve_pptr("a.assets", 0, 9, "Texture2D", idx)["status"] == "resolved_type_mismatch"

assert module.resolve_pptr("a.assets", 0, 99, "Sprite", idx)["status"] == "unresolved_in_filtered_index"
assert module.resolve_pptr("a.assets", 2, 9, "Sprite", idx)["status"] == "external_file_mapping_unavailable"
assert module.resolve_pptr("a.assets", 2, 9, "Texture2D", idx,
                           {"2": "b.assets"})["status"] == "resolved"
assert module.resolve_pptr("a.assets", 0, 0, "Sprite", idx)["status"] == "null_reference"

fertilizer = {"reader": "test", "error_count": 0, "objects": [{
    "assets_file": "resources.assets", "path_id": "13",
    "script": {"className": "FertilizerEffect"}, "status": "read",
    "custom_fields": [], "fields": []}]}
schema_empty = {"schema_matched_object_count": 1, "objects": [{
    "assets_file": "resources.assets", "path_id": "13",
    "il2cpp_declared_fields_including_bases": []}]}
result = module.audit(fertilizer, schema_empty, raw)
assert "base-only serialization is plausible" in result["representative_objects"][0]["empty_custom_field_interpretation"]
print("MonoBehaviour semantic audit and PPtr resolver tests passed.")
