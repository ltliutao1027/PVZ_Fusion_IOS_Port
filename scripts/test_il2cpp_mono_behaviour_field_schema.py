#!/usr/bin/env python3
"""Exercise the IL2CPP MonoBehaviour field-schema parser on a small fixture."""
import importlib.util
import tempfile
from pathlib import Path

module_path = Path("scripts/index_il2cpp_mono_behaviour_fields.py")
spec = importlib.util.spec_from_file_location("mono_field_schema", module_path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

fixture = """// Namespace: Demo
public class Base : MonoBehaviour // TypeDefIndex: 1
{
    // Fields
    public int visible; // 0x20
    [SerializeField]
    private float hidden; // 0x24
    private bool runtimeOnly; // 0x28
}
// Namespace: Demo
public class Child : Base // TypeDefIndex: 2
{
    // Fields
    public Vector3 position; // 0x30
}
"""
with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "dump.cs"
    path.write_text(fixture, encoding="utf-8")
    classes = module.parse_dump(path)

base = classes[("Demo", "Base")]
child = classes[("Demo", "Child")]
assert len(base["fields"]) == 3
assert base["fields"][0]["serialization_candidate"] is True
assert base["fields"][1]["serialization_candidate"] is True
assert base["fields"][2]["serialization_candidate"] is False
assert child["base_type"] == "Base"
assert child["fields"][0]["native_offset"] == 0x30
print("IL2CPP MonoBehaviour field-schema parser tests passed.")
