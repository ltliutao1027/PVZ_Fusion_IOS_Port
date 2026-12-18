#!/usr/bin/env python3
"""Fingerprint Unity .bytes exports to identify level/config formats without modifying them."""
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import math
import re
import zlib

ROOT = Path("work/primary-export")
OUT = Path("unity-bytes-report.json")
MAX_SAMPLES = 400
MAX_TEXT = 500

def entropy(data):
    if not data:
        return 0.0
    counts = Counter(data)
    n = len(data)
    return round(-sum((c/n) * math.log2(c/n) for c in counts.values()), 3)

def printable_runs(data, minimum=5):
    text = data.decode("utf-8", errors="ignore")
    runs = re.findall(r"[\x20-\x7e\u4e00-\u9fff]{%d,}" % minimum, text)
    return [x[:120] for x in runs[:12]]

files = sorted(ROOT.rglob("*.bytes")) if ROOT.exists() else []
report = {
    "root": str(ROOT),
    "bytes_file_count": len(files),
    "total_size_bytes": 0,
    "size_buckets": Counter(),
    "parent_directories": Counter(),
    "magic_prefixes": Counter(),
    "likely_formats": Counter(),
    "samples": [],
    "largest_files": [],
}
records = []
for path in files:
    try:
        data = path.read_bytes()
    except OSError as exc:
        continue
    size = len(data)
    rel = str(path.relative_to(ROOT))
    report["total_size_bytes"] += size
    report["size_buckets"][("<1KB" if size < 1024 else "1-16KB" if size < 16384 else "16-256KB" if size < 262144 else "256KB-1MB" if size < 1048576 else ">=1MB")] += 1
    report["parent_directories"][str(path.parent.relative_to(ROOT))] += 1
    prefix = data[:16].hex()
    report["magic_prefixes"][prefix[:16]] += 1
    kind = "unknown_binary"
    if data.startswith((b"{", b"[")):
        kind = "json_or_text"
    elif data.startswith((b"PK\x03\x04",)):
        kind = "zip"
    elif data.startswith(b"UnityFS"):
        kind = "unityfs"
    elif data.startswith((b"\x1f\x8b",)):
        kind = "gzip"
    elif len(data) >= 2 and data[0] == 0x78 and data[1] in (0x01, 0x5e, 0x9c, 0xda):
        kind = "zlib_candidate"
    elif data and all((b in (9, 10, 13) or 32 <= b < 127 or b >= 0xC2) for b in data[:min(len(data), 2048)]):
        kind = "text_or_utf8"
    report["likely_formats"][kind] += 1
    try:
        zlib_ok = len(zlib.decompress(data)) if kind == "zlib_candidate" else None
    except zlib.error:
        zlib_ok = "decompression_failed"
    records.append({
        "path": rel, "size_bytes": size, "sha256": hashlib.sha256(data).hexdigest(),
        "entropy": entropy(data), "format_guess": kind, "prefix_hex": prefix,
        "zlib_decompressed_size": zlib_ok,
    })

report["samples"] = records[:MAX_SAMPLES]
report["largest_files"] = sorted(
    [{"path": r["path"], "size_bytes": r["size_bytes"], "entropy": r["entropy"], "format_guess": r["format_guess"]} for r in records],
    key=lambda x: x["size_bytes"], reverse=True
)[:50]
report["size_buckets"] = dict(report["size_buckets"])
report["parent_directories"] = dict(report["parent_directories"].most_common(100))
report["magic_prefixes"] = dict(report["magic_prefixes"].most_common(40))
report["likely_formats"] = dict(report["likely_formats"])
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "bytes_file_count": report["bytes_file_count"],
    "total_size_bytes": report["total_size_bytes"],
    "size_buckets": report["size_buckets"],
    "parent_directories": report["parent_directories"],
    "likely_formats": report["likely_formats"],
    "sample_files": [{k: v for k, v in r.items() if k != "printable_strings"} for r in report["samples"][:30]],
    "largest_files": report["largest_files"][:20],
    "report_file": str(OUT),
    "report_size_bytes": OUT.stat().st_size,
}, ensure_ascii=False, indent=2))
