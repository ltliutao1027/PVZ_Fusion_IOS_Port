#!/usr/bin/env python3
"""Validate recovered board coordinate and camera input evidence."""
import json
from pathlib import Path

p = Path("ios-port/docs/BOARD_COORDINATE_CAMERA_INPUT_EVIDENCE.json")
d = json.loads(p.read_text(encoding="utf-8"))
assert d["source"]["run_id"] == 52126468478
assert d["column_mapping"]["rva"] == "0x244c7f8"
assert "Board.columns - 1" in " ".join(d["column_mapping"]["logic"])
rows = d["row_mapping"]
assert rows["board_mode_flag_offset"] == "0x268"
assert rows["board_row_count_offset"] == "0x150"
assert len(rows["branches"]) >= 7
assert d["pointer_update"]["status"] == "confirmed"
assert d["camera_drag"]["status"].startswith("drag and clamp")
assert "has not been resolved" in d["camera_drag"]["zoom"]
assert d["camera_control"]["status"].startswith("method behavior")
assert any("Do not hardcode" in x for x in d["ios_porting_constraints"])
print("Board coordinate and camera input evidence: PASS")
