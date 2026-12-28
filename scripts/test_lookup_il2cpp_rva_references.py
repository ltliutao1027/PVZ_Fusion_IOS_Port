#!/usr/bin/env python3
"""Tests for resolving native call-target RVAs in dump.cs."""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).with_name("lookup_il2cpp_rva_references.py")
spec = importlib.util.spec_from_file_location("rva_lookup", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

FIXTURE = """namespace Game
{
    public class Visual
    {
        // RVA: 0x0498E1B8
        public static Transform FindVisual(Transform source) { }
        // RVA: 0x03560AF4
        public bool TryGetValue(int key, out object value) { }
        // RVA: 0x02DC6604
        public object Get() { }
    }
    public class Other
    {
        // RVA: 0x00123456
        public void Ignore() { }
    }
}
"""


def main():
    result = module.lookup(FIXTURE, [0x498E1B8])
    assert 0x498E1B8 in result, result
    assert "FindVisual" in result[0x498E1B8][0]["signature"]
    assert 0x123456 not in result
    assert 0x3560AF4 in module.lookup(FIXTURE, [0x3560AF4])
    assert 0x2DC6604 in module.lookup(FIXTURE, [0x2DC6604])
    unrelated = module.lookup(FIXTURE, [0x123456])
    assert 0x123456 in unrelated, unrelated
    assert "Ignore" in unrelated[0x123456][0]["signature"]
    print("PASS: native call-target RVA to managed declaration lookup")


if __name__ == "__main__":
    main()
