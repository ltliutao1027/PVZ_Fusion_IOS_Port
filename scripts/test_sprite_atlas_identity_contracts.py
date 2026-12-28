#!/usr/bin/env python3
"""Guard exact SpriteAtlas identity joins and confidence-tiered plant correlations."""
from pathlib import Path

atlas_map = Path("scripts/analyze_unity_sprite_atlas_map.py").read_text(encoding="utf-8")
plant_map = Path("scripts/analyze_unity_plant_sprite_atlas.py").read_text(encoding="utf-8")

# Atlas RenderData is a dictionary keyed by the complete GUID + local value.
assert "def render_data_key_tuple(entry_key):" in atlas_map
assert "def sprite_key_tuple(identity_key):" in atlas_map
assert "render_data_by_key[render_key]=(render_index,render_entry)" in atlas_map
assert "target_key in render_data_by_key and target_key not in duplicate_render_keys" in atlas_map
assert '"duplicate_full_key"' in atlas_map
assert '"full_key_not_found"' in atlas_map
assert '"sprite_key_unavailable"' in atlas_map
assert "packed Sprite m_RenderDataKey full-key lookup" in atlas_map
assert "render data omitted because full key could not be verified" in atlas_map

# Do not silently regress to positional RenderData pairing or filename proof.
assert "not a positional" in atlas_map
assert "Same-stem PNG/JSON matches are filename candidates, not proof" in atlas_map
assert "entry=rdm[i]" not in atlas_map
assert "entry = rdm[i]" not in atlas_map

# Plant-to-atlas joins must preserve exact PPtr identity and distinguish weaker evidence.
assert '"exact packed Sprite PPtr collection + PathID"' in plant_map
assert '"exact Sprite.m_SpriteAtlas PPtr collection + PathID"' in plant_map
assert '"normalized exact name only; no serialized PPtr relationship"' in plant_map
assert '"confidence": "high"' in plant_map
assert '"confidence": "medium"' in plant_map
assert '"confidence": "low"' in plant_map
assert '"ambiguous_name_mapping": len(matches) > 1' in plant_map
assert "High-confidence entry links require exact equality" in plant_map
assert "Medium-confidence links resolve Sprite.m_SpriteAtlas directly" in plant_map
assert "Low-confidence fallback candidates are deduplicated" in plant_map

print("SpriteAtlas full-key identity and confidence-tier contracts passed.")
