#!/usr/bin/env python3
"""Contract checks for recovered Android pointer/camera behavior."""
import json
from pathlib import Path

DOC = Path("ios-port/docs/CAMERA_DRAG_POINTER_COORDINATES.json")
data = json.loads(DOC.read_text(encoding="utf-8"))

camera = data["camera_follow_mouse"]
mouse = data["mouse_board_pointer"]
assert camera["methods"]["Update"] == "0x2463104"
assert camera["methods"]["AdjustCameraPosition"] == "0x2463468"
assert camera["fields"]["moveSpeed"]["scene_value"] == 300
assert camera["fields"]["minPosition"]["scene_value"] == [-17, -21]
assert camera["fields"]["maxPosition"]["scene_value"] == [42, 9]
assert "Input.GetMouseButtonDown(0)" in " ".join(camera["update_evidence"])
assert "Input.GetMouseButtonUp(0)" in " ".join(camera["update_evidence"])
assert "Time.deltaTime" in " ".join(camera["update_evidence"])
assert "orthographicSize * camera.aspect" == camera["clamp_evidence"]["horizontal_half_extent"]
assert mouse["methods"]["GetColumnFromX"] == "0x244C7F8"
assert mouse["methods"]["GetRowFromY"] == "0x244C8A4"
assert any("ScreenToWorldPoint" in item for item in mouse["update_evidence"])
assert data["limitations"] and data["unresolved"]
print("Camera drag and board pointer coordinate evidence: PASS")
