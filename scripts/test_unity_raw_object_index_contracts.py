#!/usr/bin/env python3
"""Guard the Unity raw-object reader against skipping GameObject parsing."""
from pathlib import Path

source = Path("scripts/analyze_unity_raw_object_index.py").read_text(encoding="utf-8")
expected_types = (
    "SpriteAtlas", "Sprite", "Texture2D", "GameObject", "Transform",
    "RectTransform", "ParticleSystem", "ParticleSystemRenderer",
    "SpriteRenderer", "SortingGroup",
)
branch = next(
    (line.strip() for line in source.splitlines()
     if line.strip().startswith("if typ in (") and "GameObject" in line),
    None,
)
assert branch is not None, "GameObject types must enter the Unity object read branch"
for object_type in expected_types:
    assert f'"{object_type}"' in branch, f"{object_type} missing from object read branch"
assert 'data=obj.read()' in source, "Target Unity objects must be deserialized"
assert 'row["object_name"]' in source, "Deserialized GameObject names must be retained"
assert 'row["pointer_refs"]=walk(data)' in source, "Deserialized component PPtrs must be retained"
print("Unity raw-object GameObject parsing contract checks passed.")
