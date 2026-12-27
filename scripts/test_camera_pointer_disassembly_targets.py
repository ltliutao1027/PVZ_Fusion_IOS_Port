#!/usr/bin/env python3
"""Ensure focused native disassembly includes camera and pointer input owners."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_il2cpp_native_disassembly import TARGET_TYPES, parse_target_methods

required = {"Mouse", "CamaraFollowMouse", "CameraControl", "InitBoard"}
assert required <= TARGET_TYPES
sample = """
public class Mouse // TypeDefIndex: 2455
{
// RVA: 0x244BD1C Offset: 0x244BD1C VA: 0x244BD1C
private void Update() { }
// RVA: 0x244C7F8 Offset: 0x244C7F8 VA: 0x244C7F8
public int GetColumnFromX(float x) { }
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
    ("CameraControl", 0x3F0956C),
}
print("Camera and pointer method disassembly targets: PASS")
