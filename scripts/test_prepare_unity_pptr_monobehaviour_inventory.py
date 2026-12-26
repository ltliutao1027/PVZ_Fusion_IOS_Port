#!/usr/bin/env python3
import importlib.util
spec=importlib.util.spec_from_file_location("inventory","scripts/prepare_unity_pptr_monobehaviour_inventory.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
raw={"direct_component_mono_behaviours":[{"assets_file":"resources.assets","path_id":"10"}]}
pptr={"references":[
 {"source_class":"BoardHealthSlider","source_path_id":"212969","field_path":"backImage","expected_type":"Image",
  "resolution":{"target_type":"MonoBehaviour","target_assets_file":"resources.assets","target_path_id":"20","target_byte_size":136}},
 {"source_class":"BoardHealthSlider","source_path_id":"212969","field_path":"slider","expected_type":"Slider",
  "resolution":{"target_type":"MonoBehaviour","target_assets_file":"resources.assets","target_path_id":"21","target_byte_size":356}},
 {"source_class":"Particle","source_path_id":"22","field_path":"board","expected_type":"Board",
  "resolution":{"target_type":"GameObject","target_assets_file":"resources.assets","target_path_id":"30"}},
 {"source_class":"Other","source_path_id":"11","field_path":"component","expected_type":"MonoBehaviour",
  "resolution":{"target_type":"MonoBehaviour","target_assets_file":"resources.assets","target_path_id":"10","target_byte_size":99}}
]}
r=m.build(pptr,raw)
assert r["direct_inventory_excluded_count"]==1
assert r["referenced_monobehaviour_target_count"]==2
assert [x["path_id"] for x in r["direct_component_mono_behaviours"]]==["20","21"]
assert r["direct_component_mono_behaviours"][0]["script"] is None
print("Referenced MonoBehaviour inventory tests passed.")
