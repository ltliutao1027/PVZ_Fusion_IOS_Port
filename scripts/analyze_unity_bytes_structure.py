#!/usr/bin/env python3
"""Parse readable Unity .bytes JSON configs and summarize schemas with secret redaction."""
from collections import Counter
from pathlib import Path
import json
import re

ROOT = Path("work/primary-export")
OUT = Path("unity-bytes-structure-report.json")
SECRET_KEY = re.compile(r"token|secret|password|passwd|api.?key|authorization|credential", re.I)
MAX_EXAMPLES = 30

def summarize(value, depth=0):
    if depth > 5:
        return "<max-depth>"
    if isinstance(value, dict):
        return {
            "type": "object",
            "keys": list(value.keys())[:80],
            "fields": {str(k): ("<redacted>" if SECRET_KEY.search(str(k)) else summarize(v, depth + 1))
                       for k, v in list(value.items())[:30]}
        }
    if isinstance(value, list):
        return {
            "type": "array",
            "length": len(value),
            "item_type_counts": dict(Counter(type(x).__name__ for x in value)),
            "first_item": summarize(value[0], depth + 1) if value else None
        }
    if isinstance(value, str):
        return {"type": "string", "length": len(value)}
    if value is None:
        return {"type": "null"}
    return {"type": type(value).__name__}

files = sorted(ROOT.rglob("*.bytes")) if ROOT.exists() else []
report = {
    "file_count": len(files),
    "json_parsed_count": 0,
    "non_json_count": 0,
    "errors": [],
    "top_level_key_frequency": Counter(),
    "schemas": [],
    "leveldata_samples": [],
    "izleveldata_samples": [],
}
for path in files:
    rel = str(path.relative_to(ROOT))
    try:
        raw = path.read_text(encoding="utf-8-sig")
        data = json.loads(raw)
    except Exception as exc:
        report["non_json_count"] += 1
        if len(report["errors"]) < 30:
            report["errors"].append({"file": rel, "reason": type(exc).__name__})
        continue
    report["json_parsed_count"] += 1
    if isinstance(data, dict):
        report["top_level_key_frequency"].update(map(str, data.keys()))
    entry = {
        "file": rel,
        "size_bytes": path.stat().st_size,
        "structure": summarize(data),
    }
    if "izleveldata" in rel:
        if len(report["izleveldata_samples"]) < MAX_EXAMPLES:
            report["izleveldata_samples"].append(entry)
    elif "leveldata" in rel:
        if len(report["leveldata_samples"]) < MAX_EXAMPLES:
            report["leveldata_samples"].append(entry)
    elif len(report["schemas"]) < 100:
        report["schemas"].append(entry)

report["top_level_key_frequency"] = report["top_level_key_frequency"].most_common(150)
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "file_count": report["file_count"],
    "json_parsed_count": report["json_parsed_count"],
    "non_json_count": report["non_json_count"],
    "top_level_key_frequency": report["top_level_key_frequency"][:60],
    "leveldata_sample_count": len(report["leveldata_samples"]),
    "izleveldata_sample_count": len(report["izleveldata_samples"]),
    "other_schema_samples": report["schemas"][:15],
    "leveldata_samples": report["leveldata_samples"][:8],
    "izleveldata_samples": report["izleveldata_samples"][:8],
    "report_file": str(OUT),
    "report_size_bytes": OUT.stat().st_size,
}, ensure_ascii=False, indent=2))
