#!/usr/bin/env python3
"""Unit tests for the conservative MonoBehaviour semantic audit."""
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
    "assets_file": "resources.assets", "path_id": "12", "byte_size": 64}]}
result = module.audit(asset, schema, raw)
assert result["asset_object_count"] == 1
assert result["pptr"] == {"observed_count": 1, "nonzero_path_id_count": 1, "zero_path_id_count": 0}
record = result["representative_objects"][0]
assert record["pptrs"][0]["file_id"] == 0
assert record["pptrs"][0]["path_id"] == 77
assert record["candidate_names_not_observed"] == ["pool"]
assert record["object_byte_size"] == 64

fertilizer = {"reader": "test", "error_count": 0, "objects": [{
    "assets_file": "resources.assets", "path_id": "13",
    "script": {"className": "FertilizerEffect"}, "status": "read",
    "custom_fields": [], "fields": []}]}
schema_empty = {"schema_matched_object_count": 1, "objects": [{
    "assets_file": "resources.assets", "path_id": "13",
    "il2cpp_declared_fields_including_bases": []}]}
result = module.audit(fertilizer, schema_empty, raw)
assert "base-only serialization is plausible" in result["representative_objects"][0]["empty_custom_field_interpretation"]
print("MonoBehaviour semantic audit tests passed.")
