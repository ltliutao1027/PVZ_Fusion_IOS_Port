#!/usr/bin/env python3
import importlib.util
s=importlib.util.spec_from_file_location("resolver","scripts/analyze_unity_monobehaviour_pptr_targets.py")
m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
assert m.pptr_expected_type("PPtr<$GameObject>")=="GameObject"
assert m.pptr_expected_type("PPtr<$MonoScript>")=="MonoScript"
refs=[{"source_assets_file":"resources.assets","file_id":0,"path_id":77,"expected_type":"Sprite"}]
catalog={("resources.assets","77"):{"type":"Sprite","byte_size":10}}
seen=[]
r=m.resolve(refs,catalog,{},lambda k: seen.append(k) or {"read_status":"success"})
assert r["resolved_target_count"]==1 and seen==[("resources.assets","77")]
assert m.resolve(refs,{}, {},lambda k:{})["resolution_status_counts"]["missing_from_complete_object_table"]==1
ext=[{"source_assets_file":"a.assets","file_id":1,"path_id":9,"expected_type":"Texture2D"}]
assert m.resolve(ext,{("b.assets","9"):{"type":"Texture2D"}},{},lambda k:{})["resolution_status_counts"]["external_file_mapping_unavailable"]==1
assert m.resolve(ext,{("b.assets","9"):{"type":"Texture2D"}},{("a.assets",1):"b.assets"},lambda k:{})["resolved_target_count"]==1
assert m.resolve([dict(refs[0],path_id=0)],catalog,{},lambda k:{})["resolution_status_counts"]["null_reference"]==1
# Generic MonoBehaviour is a resolved component, not a class mismatch.
component={("resources.assets","88"):{"type":"MonoBehaviour","byte_size":136}}
failed=m.resolve([dict(refs[0],path_id=88,expected_type="Image")],component,{},lambda k:{"read_status":"failed","error":"truncated payload"})
assert failed["resolution_status_counts"]["resolved_component"]==1
assert failed["resolution_status_counts"].get("resolved_type_mismatch",0)==0
assert failed["target_read_status_counts"]["failed"]==1
# Concrete incompatible Unity classes remain a mismatch.
wrong={("resources.assets","99"):{"type":"Texture2D","byte_size":20}}
mismatch=m.resolve([dict(refs[0],path_id=99,expected_type="Sprite")],wrong,{},lambda k:{"read_status":"success"})
assert mismatch["resolution_status_counts"]["resolved_type_mismatch"]==1
print("Full Unity object PPtr resolver tests passed.")
