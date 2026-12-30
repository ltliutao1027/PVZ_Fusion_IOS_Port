#!/usr/bin/env python3
"""Tests for serialized animation binding candidate audit."""
import unittest

from scripts.audit_unity_animation_binding_candidates import audit_binding_evidence, exact_sprite_key


class BindingCandidateAuditTests(unittest.TestCase):
    def test_exact_identity_requires_collection_and_nonzero_path_id(self):
        self.assertTrue(exact_sprite_key(["resources.assets", "123"]))
        self.assertFalse(exact_sprite_key(["", "123"]))
        self.assertFalse(exact_sprite_key(["resources.assets", "0"]))
        self.assertFalse(exact_sprite_key(["resources.assets"]))

    def test_unique_path_sprite_renderer_mapping_and_identity_make_candidate(self):
        report = audit_binding_evidence({"clips": [{
            "clip_key": ["resources.assets", "88"], "clip_name": "Idle",
            "binding_evidence": [{
                "candidate_relative_paths": ["Root/Body"],
                "candidate_component_types": ["SpriteRenderer"],
                "mapping_index": 2,
                "initial_sprite_object_key": ["resources.assets", "456"]
            }]
        }]})
        row = report["rows"][0]
        self.assertEqual(row["candidate_status"], "candidate_requires_unity_confirmation")
        self.assertEqual(row["runtime_assignment_status"], "not_assigned")
        self.assertEqual(report["summary"]["binding_evidence_rows"], 1)

    def test_transform_can_coexist_with_sprite_renderer(self):
        report = audit_binding_evidence({"clips": [{"binding_evidence": [{
            "candidate_relative_paths": ["Root/Body"],
            "candidate_component_types": ["Transform", "SpriteRenderer"],
            "mapping_index": 1,
            "initial_sprite_object_key": ["resources.assets", "457"]
        }]}]})
        self.assertEqual(report["rows"][0]["candidate_status"], "candidate_requires_unity_confirmation")

    def test_transform_alone_is_not_a_sprite_render_target(self):
        report = audit_binding_evidence({"clips": [{"binding_evidence": [{
            "candidate_relative_paths": ["Root/Sprite"],
            "candidate_component_types": ["Transform"],
            "mapping_index": 1,
            "initial_sprite_object_key": ["resources.assets", "458"]
        }]}]})
        row = report["rows"][0]
        self.assertEqual(row["candidate_status"], "insufficient_or_ambiguous_evidence")
        self.assertIn("render_target_component_not_unique_or_missing", row["review_reasons"])

    def test_ambiguous_path_is_not_promoted(self):
        report = audit_binding_evidence({"clips": [{
            "binding_evidence": [{
                "candidate_relative_paths": ["Root/A", "Root/B"],
                "candidate_component_types": ["SpriteRenderer"],
                "mapping_index": 0,
                "initial_sprite_object_key": ["resources.assets", "456"]
            }]
        }]})
        row = report["rows"][0]
        self.assertEqual(row["candidate_status"], "insufficient_or_ambiguous_evidence")
        self.assertIn("hierarchy_path_not_unique", row["review_reasons"])

    def test_missing_clips_array_is_rejected(self):
        with self.assertRaises(ValueError):
            audit_binding_evidence({})


if __name__ == "__main__":
    unittest.main()
