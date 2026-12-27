#!/usr/bin/env python3
"""Validate recovered board coordinate and camera input evidence."""
import json
from pathlib import Path

p = Path("ios-port/docs/BOARD_COORDINATE_CAMERA_INPUT_EVIDENCE.json")
d = json.loads(p.read_text(encoding="utf-8"))
assert d["source"]["run_id"] == 52126468478
assert d["column_mapping"]["constants"]["0xcf3000+0x864"] == 1.35
assert d["column_mapping"]["constants"]["0xcf3000+0xe2c"] == 5.6
assert d["column_mapping"]["center_x"] == "column * 1.35 - 4.8"
rows = d["row_mapping"]
assert rows["constants"]["0xcf3000+0x818"] == 3.7
assert rows["constants"]["0xcf3000+0xe68"] == 1.45
assert rows["constants"]["0xcf3000+0xb10"] == 1.67
assert len(rows["branches"]) == 7
assert d["pointer_update"]["status"] == "confirmed"
assert "Mouse ScrollWheel" in d["camera_drag"]["zoom"]
assert d["camera_control"]["callers"]["owner"] == "LevelManager.<LevelStart>d__23.MoveNext()"
assert d["camera_control"]["callers"]["selecting_callsite"] == "0x3f461b4"
assert d["camera_control"]["callers"]["idle_callsite"] == "0x3f469c8"
assert "must not be assumed" in d["scope"]["legacy_mouse_and_camera"]
assert any("NewPVZ.GridManager" in x for x in d["ios_porting_constraints"])
print("Board coordinate constants, camera wheel axis, and animation call chain: PASS")
