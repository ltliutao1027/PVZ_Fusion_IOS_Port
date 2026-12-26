#!/usr/bin/env python3
"""Bounded survey of serialized Unity object references and hierarchy links."""
from collections import Counter
from pathlib import Path
import json
import re

ROOT = Path("work/primary-export")
OUT = Path("unity-serialized-links-report.json")
MAX_FILE_BYTES = 32 * 1024 * 1024
MAX_FILES = 25000
MAX_WALK_NODES = 100000
MAX_EXAMPLES = 300
SENSITIVE = re.compile(r"token|secret|password|passwd|api.?key|authorization|credential|cookie|session", re.I)
REF_KEYS = re.compile(r"fileID|guid|m_Father|m_Children|m_Component|m_GameObject|m_Roots|m_Transform|m_PrefabInstance|m_SourcePrefab", re.I)

def safe_name(value):
    if isinstance(value, str) and len(value) <= 160 and not SENSITIVE.search(value) and not any(ord(c) < 32 for c in value):
        return value
    return None

files = sorted(ROOT.rglob("*.json"))[:MAX_FILES] if ROOT.exists() else []
report = {
    "json_file_count": len(files), "parsed_count": 0, "invalid_count": 0,
    "oversize_skipped": 0, "truncated_walk_count": 0,
    "reference_field_counts": Counter(), "numeric_file_id_count": 0,
    "guid_like_count": 0, "hierarchy_link_count": 0,
    "examples": [], "file_examples": [],
}
guid_re = re.compile(r"^[0-9a-fA-F]{32}$")
for path in files:
    rel = str(path.relative_to(ROOT))
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            report["oversize_skipped"] += 1
            continue
        doc = json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
        report["parsed_count"] += 1
        budget = [MAX_WALK_NODES]
        stack = [(doc, 0)]
        file_hits = []
        while stack and budget[0] > 0:
            value, depth = stack.pop()
            budget[0] -= 1
            if depth > 30:
                continue
            if isinstance(value, dict):
                for key, child in value.items():
                    k = str(key)
                    if REF_KEYS.search(k):
                        report["reference_field_counts"][k] += 1
                        if k in ("m_Father", "m_Children", "m_Component", "m_GameObject", "m_Transform", "m_Roots"):
                            report["hierarchy_link_count"] += 1
                        if len(file_hits) < 20:
                            file_hits.append(k)
                    if k.lower() == "fileid" and isinstance(child, (int, float)):
                        report["numeric_file_id_count"] += 1
                    if k.lower() == "guid" and isinstance(child, str) and guid_re.match(child):
                        report["guid_like_count"] += 1
                    stack.append((child, depth + 1))
            elif isinstance(value, list):
                for child in value:
                    stack.append((child, depth + 1))
        if file_hits and len(report["file_examples"]) < MAX_EXAMPLES:
            report["file_examples"].append({"file": rel, "reference_fields": sorted(set(file_hits))})
        if budget[0] == 0:
            report["truncated_walk_count"] += 1
    except Exception:
        report["invalid_count"] += 1

report["reference_field_counts"] = report["reference_field_counts"].most_common(120)
report["examples"] = report["file_examples"][:30]
report["file_examples"] = report["file_examples"]
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
summary = {k: report[k] for k in ("json_file_count", "parsed_count", "invalid_count", "oversize_skipped", "truncated_walk_count", "numeric_file_id_count", "guid_like_count", "hierarchy_link_count", "reference_field_counts")}
summary["example_files"] = report["file_examples"][:30]
summary["report_file"] = str(OUT)
summary["report_size_bytes"] = OUT.stat().st_size
print(json.dumps(summary, ensure_ascii=False, indent=2))
