#!/usr/bin/env python3
"""Check the recovered BulletPoolManager/ObjectPool native evidence anchors."""
import re
import sys
from pathlib import Path


def sections(text):
    found = {}
    current = None
    body = []
    for line in text.splitlines():
        match = re.match(r"METHOD (0x[0-9a-f]+)\.\.", line)
        if match:
            if current is not None:
                found[current] = "\n".join(body)
            current = int(match.group(1), 16)
            body = [line]
        elif current is not None:
            body.append(line)
    if current is not None:
        found[current] = "\n".join(body)
    return found


def require(body, patterns, label):
    for pattern in patterns:
        if not re.search(pattern, body):
            raise AssertionError(f"{label}: missing native evidence pattern {pattern!r}")


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: test_bullet_pool_native_contract.py METHOD_BODY_REPORT")
    methods = sections(Path(sys.argv[1]).read_text(encoding="utf-8"))
    targets = (0x3EF7298, 0x3EF7698, 0x3EF7834, 0x3EF78BC, 0x3EF79DC,
               0x3EF7A50, 0x2DC643C, 0x2DC6604, 0x2DC6BA4,
               0x355E690, 0x355F064, 0x355F49C, 0x36D3804, 0x3891660, 0x352E300)
    missing = [hex(target) for target in targets if target not in methods]
    if missing:
        raise AssertionError("missing expected native method sections: " + ", ".join(missing))

    # BulletPoolManager ctor creates Unity ObjectPool<T> with collectionCheck=true,
    # defaultCapacity=10 and maxSize=10000 (args passed as w5/w6/w7).
    require(methods[0x3EF7298], [
        r"mov w5, #1", r"mov w6, #0xa", r"mov w7, #0x2710",
        r"bl #0x2dc643c", r"bl #0x355f064",
    ], "BulletPoolManager constructor")

    # Manager constructor traverses the type dictionary and binds callback delegates.
    manager_ctor = methods[0x3EF7298]
    require(manager_ctor, [
        r"bl #0x355e690", r"bl #0x355f49c", r"bl #0x36d3804",
        r"bl #0x3891660", r"bl #0x352e300",
    ], "BulletPoolManager callback binding")
    if len(re.findall(r"bl #0x352e300", manager_ctor)) != 3:
        raise AssertionError("BulletPoolManager constructor: expected three Action delegate bindings")

    # Generic ObjectPool<T> constructor stores callback delegates and limit fields.
    require(methods[0x2DC643C], [
        r"str x25,", r"str x23,", r"str x22,", r"str x21,",
        r"#0x18", r"#0x20", r"#0x28", r"#0x30", r"#0x38", r"#0xc",
        r"bl #0x3af8080",
    ], "ObjectPool constructor")

    # The per-type factory retrieves a prefab entry by BulletType, instantiates
    # it, writes BulletType into BulletEntity and invokes two initialization helpers.
    require(methods[0x3EF7698], [
        r"bl #0x3560af4", r"bl #0x4980798", r"str w19, \[x0, #0x7c\]",
        r"bl #0x3f12dac", r"bl #0x3f0cb04",
    ], "CreateBullet factory")

    # Get callback activates the pooled GameObject and performs a component callback.
    require(methods[0x3EF7834], [
        r"mov w8, #1", r"strb w8, \[x0, #0x20\]",
        r"bl #0x2aabecc", r"b #0x49835f8",
    ], "GetBullet callback")

    # Release callback deactivates and resets cached Rigidbody2D velocity/angular velocity.
    require(methods[0x3EF78BC], [
        r"mov w1, wzr", r"bl #0x49835f8", r"stur d0, \[x20, #0x24\]",
        r"stur d0, \[x20, #0x2c\]", r"fmov s0, wzr", r"b #0x49ced24",
    ], "ReleaseBullet callback")

    # Destroy callback reaches Unity's object destruction path.
    require(methods[0x3EF79DC], [r"bl #0x49807d4", r"b #0x4987608"],
            "DestoryBullet callback")

    # Generic ObjectPool<T>.Release invokes actionOnRelease before returning
    # the element to the backing collection.
    require(methods[0x2DC6BA4], [r"ldr x8, \[x0, #0x20\]", r"blr x9",
                                 r"ldr x0, \[x21, #0x10\]", r"b #0x2f08d68"],
            "ObjectPool.Release")

    print("PASS: native BulletPoolManager/ObjectPool lifecycle and callback-binding evidence")


if __name__ == "__main__":
    main()
