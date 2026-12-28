#!/usr/bin/env python3
"""Regression tests for generic-instantiated IL2CPP method RVA discovery."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_il2cpp_method_bodies import methods_from_dump

DUMP = """
public class EntityManager
{
// RVA: 0x3F18998 Offset: 0x3F18998 VA: 0x3F18998
public BulletEntity CreateBullet(Board board, BulletType bulletType, int row, Vector3 position) { }
}
public class ObjectPool<T>
{
// RVA: -1 Offset: -1
public T Get() { }
/* GenericInstMethod :
|
|-RVA: 0x2DC6AB4 Offset: 0x2DC2AB4 VA: 0x2DC6AB4
|-ObjectPool<object>.Get
|
|-RVA: 0x2DC6D40 Offset: 0x2DC2D40 VA: 0x2DC6D40
|-ObjectPool<__Il2CppFullySharedGenericType>.Get
*/
 // RVA: -1 Offset: -1
public void Release(T element) { }
/* GenericInstMethod :
|
|-RVA: 0x2DC6BA4 Offset: 0x2DC2B A4 VA: 0x2DC6BA4
|-ObjectPool<object>.Release
|
|-RVA: 0x2DC7108 Offset: 0x2DC3108 VA: 0x2DC7108
|-ObjectPool<__Il2CppFullySharedGenericType>.Release
*/
}
"""

with tempfile.TemporaryDirectory() as temp:
    path = Path(temp) / "dump.cs"
    path.write_text(DUMP, encoding="utf-8")
    methods = methods_from_dump(path)

found = {(r[0], r[1], r[2]) for r in methods}
assert (0x3F18998, "EntityManager",
        "public BulletEntity CreateBullet(Board board, BulletType bulletType, int row, Vector3 position) { }") in found
assert (0x2DC6AB4, "ObjectPool",
        "public T Get() { }") in found
assert (0x2DC6D40, "ObjectPool",
        "public T Get() { }") in found
assert (0x2DC6BA4, "ObjectPool",
        "public void Release(T element) { }") in found
assert (0x2DC7108, "ObjectPool",
        "public void Release(T element) { }") in found
print("Generic ObjectPool<T> Get/Release RVA extraction: PASS")
