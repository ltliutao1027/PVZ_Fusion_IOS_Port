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
        // RVA: 0x03EF7298
        public void .ctor(Board board) { }
        // RVA: 0x03EF7698
        private BulletEntity CreateBullet(BulletType type) { }
        // RVA: 0x03EF7834
        private void GetBullet(BulletEntity obj) { }
        // RVA: 0x03EF78BC
        private void ReleaseBullet(BulletEntity obj) { }
        // RVA: 0x03EF79DC
        private void DestoryBullet(BulletEntity obj) { }
        // RVA: 0x03EF7A50
        internal BulletEntity CreateFromPrefab() { }
        // RVA: 0x02DC643C
        public void ObjectPoolCtor() { }
        // RVA: 0x0355E690
        public void BoardInitHelper() { }
        // RVA: 0x0355F064
        public void DictionaryAddHelper() { }
        // RVA: 0x0355F49C
        public void PoolDictionaryLookupHelper() { }
        // RVA: 0x036D3804
        public void ConfigCompareHelper() { }
        // RVA: 0x03891660
        public void PoolCallbackBindingHelper() { }
        // RVA: 0x0352E300
        public void ManagerCallbackBindingHelper() { }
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
    for target, name in ((0x3EF7298, ".ctor"), (0x3EF7698, "CreateBullet"),
                         (0x3EF7834, "GetBullet"), (0x3EF78BC, "ReleaseBullet"),
                         (0x3EF79DC, "DestoryBullet"), (0x3EF7A50, "CreateFromPrefab")):
        found = module.lookup(FIXTURE, [target])
        assert target in found and name in found[target][0]["signature"], (target, found)
    for target in (0x2DC643C, 0x355E690, 0x355F064, 0x355F49C, 0x36D3804, 0x3891660, 0x352E300):
        assert target in module.lookup(FIXTURE, [target]), target
    unrelated = module.lookup(FIXTURE, [0x123456])
    assert 0x123456 in unrelated, unrelated
    assert "Ignore" in unrelated[0x123456][0]["signature"]
    print("PASS: native call-target RVA to managed declaration lookup")


if __name__ == "__main__":
    main()
