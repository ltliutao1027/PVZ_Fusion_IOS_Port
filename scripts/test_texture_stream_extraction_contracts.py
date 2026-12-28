#!/usr/bin/env python3
"""Guard bounded Texture2D stream extraction and unambiguous companion resolution."""
from pathlib import Path

source = Path("scripts/extract_unity_referenced_texture2d_raw.py").read_text(encoding="utf-8")
range_helper = Path("scripts/unity_texture_stream_ranges.py").read_text(encoding="utf-8")
compact = "".join(source.split())
helper_compact = "".join(range_helper.split())

# Companion discovery must inspect the bundle's parent tree and restrict file types.
assert 'INPUT.parent.rglob("*")' in compact
assert 'path.suffix.lower()in{".ress",".resource"}' in compact
assert 'path!=INPUT' in compact

# A companion basename must be unique before it is registered as a CAB.
assert 'iflen(paths)!=1:' in compact
assert '"skipped_ambiguous_basename"' in source
assert 'env.register_cab(basename,loaded.reader)' in compact

# Resolve only a bounded, positive byte range; reject known out-of-bounds ranges
# before calling UnityPy's resource reader.
assert 'classify_stream_range(offset,requested,cab_length)' in compact
assert 'classify_stream_range(offset,requested,candidate_size)=="valid_range"' in compact
assert 'ifoffset<0:' in helper_compact
assert 'ifsize<0:' in helper_compact
assert 'ifsize==0:' in helper_compact
assert 'size>container_size-offset' in helper_compact
assert 'ifrange_statusin{"invalid_negative_offset","invalid_negative_size","zero_size","out_of_bounds"}:' in compact
assert 'get_resource_data(sd.path,reader.assets_file,offset,requested)' in compact
assert 'len(raw)!=requested' in compact

# Disk fallback is permitted only for one exact companion candidate and a valid range.
assert 'iflen(disk_candidate_paths)==1:' in compact
assert 'source.seek(offset)' in compact
assert 'source.read(requested)' in compact
assert 'len(direct_raw)==requested' in compact
assert '"skipped_ambiguous_basename"' in source
assert '"no_matching_disk_companion"' in source

# Preserve independent integrity evidence; do not conflate stream size and image size.
assert 'hashlib.sha256(raw).hexdigest()' in compact
assert 'record["stream_size_matches"]' in compact
assert 'record["complete_image_size_matches"]' in compact
assert 'parsed_complete_image_size' in source
assert 'parsed_stream_data' in source

print("Texture2D stream extraction bounds and companion identity contracts passed.")
