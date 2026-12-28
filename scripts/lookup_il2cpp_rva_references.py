#!/usr/bin/env python3
"""Resolve selected native call-target RVAs to managed dump.cs declarations."""
import argparse
import re
from pathlib import Path

RVA_RE = re.compile(r"^//\s*RVA:\s*(0x[0-9A-Fa-f]+)")
METHOD_RE = re.compile(r"\([^;{}]*\)\s*(?:;|\{\s*\})$")
# Known call targets plus key legacy-particle lifecycle methods. Keep RVAs
# sourced from the Run #4 Android ARM64 report; these are not iOS addresses.
DEFAULT_TARGETS = (
    0x498E1B8, 0x498E988, 0x498E94C, 0x498D668,
    0x498CCF0, 0x4980798, 0x49833F0, 0x3F1E09C,
    0x3EFBEC0, 0x3EFC664, 0x3EFC830, 0x3EFC870,
    0x3EFC938, 0x3EFCA28, 0x3F0B380,
    0x3F23430, 0x3F23864, 0x3F23980,
    # Run #11: BulletType dictionary lookup and CreateBullet pool acquisition.
    0x3560AF4, 0x2DC6604,
    # Run #12: original BulletPoolManager construction and lifecycle callbacks.
    0x3EF7298, 0x3EF7698, 0x3EF7834, 0x3EF78BC, 0x3EF79DC, 0x3EF7A50,
    # Run #14: ObjectPool constructor and BulletPoolManager constructor helper calls.
    0x2DC643C, 0x355E690, 0x355F064, 0x355F49C, 0x36D3804, 0x3891660, 0x352E300,
)


def lookup(dump_text, targets=DEFAULT_TARGETS):
    wanted = set(targets)
    found = {}
    pending = None
    for number, raw in enumerate(dump_text.splitlines(), 1):
        line = raw.strip()
        match = RVA_RE.match(line)
        if match:
            pending = int(match.group(1), 16)
            continue
        if pending is None or not line or line.startswith("//"):
            continue
        if METHOD_RE.search(line):
            if pending in wanted:
                found.setdefault(pending, []).append({
                    "line": number,
                    "signature": line,
                })
            pending = None
        elif line.startswith("["):
            continue
        elif line.startswith("namespace ") or line in ("{", "}"):
            pending = None
    return found


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dump", required=True)
    parser.add_argument("--output", default="rva-reference-report.txt")
    args = parser.parse_args()
    found = lookup(Path(args.dump).read_text(encoding="utf-8", errors="replace"))
    lines = ["IL2CPP managed declaration lookup for native call targets", ""]
    for target in DEFAULT_TARGETS:
        lines.append(f"## RVA {target:#x}")
        matches = found.get(target, [])
        if not matches:
            lines.append("NO MANAGED DECLARATION MATCH")
        else:
            for item in matches:
                lines.append(f"dump.cs:{item['line']}: {item['signature']}")
        lines.append("")
    Path(args.output).write_text("\n".join(lines), encoding="utf-8")
    print({"targets": len(DEFAULT_TARGETS), "matched_targets": len(found),
           "output": args.output})


if __name__ == "__main__":
    main()
