#!/usr/bin/env python3
"""Ensure focused native disassembly includes legacy and NewPVZ input owners."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_il2cpp_native_disassembly import TARGET_TYPES, parse_target_methods

required = {"Mouse", "CamaraFollowMouse", "CameraControl", "InitBoard", "GridManager", "InputManager"}
assert required <= TARGET_TYPES
sample = """
public class Mouse // TypeDefIndex: 2455
{
// RVA: 0x244BD1C Offset: 0x244BD1C VA: 0x244BD1C
private void Update() { }
// RVA: 0x244C7F8 Offset: 0x244C7F8 VA: 0x244C7F8
public int GetColumnFromX(float x) { }
}
namespace NewPVZ {
public class GridManager // TypeDefIndex: 14218
{
// RVA: 0x3EFC100 Offset: 0x3EFC100 VA: 0x3EFC100
public bool TryGetGridFromScreenPoint(Camera camera, Vector3 screenPosition, out Vector2Int grid) { }
// RVA: 0x3EFC400 Offset: 0x3EFC400 VA: 0x3EFC400
public Vector3 GetPositionFromGrid(int column, int row) { }
}
public class InputManager // TypeDefIndex: 14225
{
// RVA: 0x3EFB508 Offset: 0x3EFB508 VA: 0x3EFB508
private void UpdateMouseGrid() { }
}
}
public class CameraControl // TypeDefIndex: 14269
{
// RVA: 0x3F0956C Offset: 0x3F0956C VA: 0x3F0956C
public UniTask Selecting() { }
}
"""
rows = parse_target_methods(sample)
assert {(x["type"], x["rva"]) for x in rows} == {
    ("Mouse", 0x244BD1C), ("Mouse", 0x244C7F8),
    ("GridManager", 0x3EFC100), ("GridManager", 0x3EFC400),
    ("InputManager", 0x3EFB508), ("CameraControl", 0x3F0956C),
}
assert any("TryGetGridFromScreenPoint" in x["signature"] for x in rows)
assert any("UpdateMouseGrid" in x["signature"] for x in rows)
print("Legacy and NewPVZ grid input method disassembly targets: PASS")
