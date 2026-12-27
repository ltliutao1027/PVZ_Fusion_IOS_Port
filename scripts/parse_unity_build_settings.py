#!/usr/bin/env python3
"""Recover the ordered scene paths from Unity's unreadable BuildSettings raw payload."""
import json
import struct
from pathlib import Path

SOURCE = Path("unity-scene-reconstruction-report.json")
OUTPUT = Path("unity-build-settings-recovery-report.json")


def read_u32(data, offset):
    if offset + 4 > len(data):
        raise ValueError("truncated uint32")
    return struct.unpack_from("<I", data, offset)[0], offset + 4


def parse_scene_paths(raw):
    """Parse the stable BuildSettings prefix: scene count followed by length-prefixed UTF-8 paths."""
    count, offset = read_u32(raw, 0)
    if count > 4096:
        raise ValueError(f"implausible scene count: {count}")
    paths = []
    for index in range(count):
        length, offset = read_u32(raw, offset)
        if length == 0 or length > 16384 or offset + length > len(raw):
            raise ValueError(f"invalid scene path length at index {index}: {length}")
        value = raw[offset:offset + length].decode("utf-8")
        offset += length
        if not value.startswith("Assets/") or not value.endswith(".unity"):
            raise ValueError(f"unexpected scene path at index {index}: {value!r}")
        paths.append(value)
    return paths, offset


def recover(report):
    rows = report.get("build_settings_objects", [])
    candidates = [row for row in rows if row.get("type") == "BuildSettings"]
    if not candidates:
        raise ValueError("BuildSettings object is missing from scene report")
    row = candidates[0]
    raw_hex = row.get("raw_diagnostics", {}).get("raw_prefix_hex")
    if not raw_hex:
        raise ValueError("BuildSettings raw prefix is missing")
    raw = bytes.fromhex(raw_hex)
    paths, consumed = parse_scene_paths(raw)
    return {
        "title": "Unity BuildSettings scene path recovery",
        "source": {
            "serialized_file": row.get("serialized_file"),
            "path_id": row.get("path_id"),
            "read_status": row.get("read_status"),
            "raw_size_bytes": row.get("raw_diagnostics", {}).get("raw_size_bytes"),
        },
        "scene_count": len(paths),
        "scenes": [
            {"build_index": index, "path": path, "scene_name": Path(path).stem}
            for index, path in enumerate(paths)
        ],
        "parsed_prefix_bytes": consumed,
        "remaining_raw_bytes": max(0, row.get("raw_diagnostics", {}).get("raw_size_bytes", len(raw)) - consumed),
        "confidence": "high: count and every length-prefixed path were bounds-checked and decoded as UTF-8",
        "limitations": [
            "Only the stable scene-list prefix is decoded; remaining BuildSettings fields are retained but not interpreted.",
            "Build index order is recovered from the serialized BuildSettings scene list, not inferred from scene file names.",
        ],
    }


def main():
    report = json.loads(SOURCE.read_text(encoding="utf-8"))
    result = recover(report)
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(json.dumps({"output": str(OUTPUT), "scene_count": result["scene_count"], "scenes": result["scenes"], "parsed_prefix_bytes": result["parsed_prefix_bytes"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
