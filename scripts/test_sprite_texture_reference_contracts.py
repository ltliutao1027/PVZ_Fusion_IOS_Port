#!/usr/bin/env python3
"""Guard exact Texture2D PPtr resolution and non-authoritative PNG geometry checks."""
from pathlib import Path

source = Path("scripts/analyze_unity_sprite_texture_candidates.py").read_text(encoding="utf-8")

# Resolve texture identity by serialized collection + PathID, not by PNG name.
assert 'texture_object_index[(obj.get("assets_file"),str(obj.get("path_id")))]=obj' in source.replace(" ", "")
assert 'texture_object_index.get((texture_collection,texture_path_id))' in source
assert 'texture_path_id=="0"' in source
assert '"resolved_texture2d_object"' in source
assert '"null_reference"' in source
assert '"unresolved_texture2d_object"' in source
assert '"object_index_unavailable"' in source

# Texture dimensions must be checked against the referenced Texture2D object.
assert '"texture_rect_fits_referenced_texture":texture_rect_fits' in source
assert 'x+rwf<=float(texture_width)+1' in source
assert 'y+rhf<=float(texture_height)+1' in source
assert '"texture_object":texture_object_summary' in source

# PNG dimensions and filenames remain candidate evidence, never object identity.
assert '"rect_fits_inside_candidate"' in source
assert '"same_dimensions_as_sprite_rect"' in source
assert '"dimensions_do_not_validate_rect"' in source
assert '"PNG filename matches are candidates, not proof of the referenced Texture2D."' in source
assert '"No image is cropped unless the source texture object is identified unambiguously."' in source

# Preserve stream metadata for later binary extraction and detect invalid ranges.
assert 'stream_range_valid=(stream_offset>=0 and stream_size>=0)' in source
assert '"end_offset_exclusive":stream_range_end' in source
assert '"range_metadata_valid":stream_range_valid' in source
assert '"invalid_offset_or_size"' in source
assert '"missing_offset_or_size"' in source

print("Texture2D PPtr resolution and PNG-candidate safety contracts passed.")
