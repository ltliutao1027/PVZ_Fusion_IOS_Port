#!/usr/bin/env python3
import unittest
from analyze_unity_scene_field_schema import build_report


class SceneFieldSchemaTests(unittest.TestCase):
    def test_exact_script_identity_maps_serializable_fields(self):
        bridge = {"scene_scripts": [{
            "scene": "level1", "gameobject": "GameAPP", "component_path_id": 22,
            "assembly": "NewPVZ", "namespace": "NewPVZ", "class_name": "GameAPP",
            "match_status": "matched",
        }]}
        schema = {"objects": [{
            "script_assembly": "NewPVZ", "script_namespace": "NewPVZ",
            "script_class": "GameAPP", "schema_match": True,
            "schema_base_type": "MonoBehaviour", "declared_field_count": 4,
            "il2cpp_declared_fields_including_bases": [
                {"name": "board", "type": "GameObject", "visibility": "public",
                 "attributes": [], "serialization_candidate": True},
                {"name": "runtimeCache", "type": "object", "visibility": "private",
                 "attributes": [], "serialization_candidate": False},
            ],
        }]}
        report = build_report(bridge, schema)
        component = report["components"][0]
        self.assertEqual(report["field_schema_match_counts"], {"matched": 1})
        self.assertEqual(component["serialization_candidate_fields"][0]["name"], "board")
        self.assertFalse(component["instance_values_available"])

    def test_unmatched_identity_is_explicit_not_guessed(self):
        bridge = {"scene_scripts": [{
            "scene": "level0", "gameobject": "Prelude", "component_path_id": 38,
            "assembly": "Assembly-CSharp", "namespace": "", "class_name": "PreludeMusic",
            "match_status": "matched",
        }]}
        schema = {"objects": [{
            "script_assembly": "OtherAssembly", "script_namespace": "",
            "script_class": "PreludeMusic", "il2cpp_declared_fields_including_bases": [],
        }]}
        report = build_report(bridge, schema)
        self.assertEqual(report["field_schema_match_counts"], {"no_schema_record": 1})
        self.assertEqual(report["components"][0]["serialization_candidate_fields"], [])

    def test_scene_class_falls_back_to_dump_cs_namespace_and_name(self):
        bridge = {"scene_scripts": [{
            "scene": "level1", "gameobject": "GameAPP", "component_path_id": 22,
            "assembly": "NewPVZ", "namespace": "NewPVZ", "class_name": "GameAPP",
            "match_status": "matched",
        }]}
        dump = """// Namespace: NewPVZ
public class GameAPP : MonoBehaviour
{
    // Fields
    public GridManager grid; // 0x20
    [SerializeField]
    private int boardWidth; // 0x28
    private object runtimeCache; // 0x30
    // Properties
    // Methods
}
"""
        report = build_report({"scene_scripts": bridge["scene_scripts"]}, {"objects": []}, dump)
        component = report["components"][0]
        self.assertEqual(report["field_schema_match_counts"], {"matched": 1})
        self.assertEqual(component["schema_source"], "il2cpp_dump_cs")
        self.assertEqual(component["declared_field_count"], 3)
        self.assertEqual([f["name"] for f in component["serialization_candidate_fields"]], ["grid", "boardWidth"])


if __name__ == "__main__":
    unittest.main()
