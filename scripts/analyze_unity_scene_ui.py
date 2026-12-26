#!/usr/bin/env python3
"""Bounded survey of Unity-exported scene/UI-like JSON objects and hierarchy fields."""
from collections import Counter
from pathlib import Path
import json
import re

ROOT = Path("work/primary-export")
OUT = Path("unity-scene-ui-report.json")
MAX_FILE_BYTES = 32 * 1024 * 1024
MAX_FILES = 25000
MAX_EXAMPLES = 250
MAX_WALK_NODES = 100000
SENSITIVE = re.compile(r"token|secret|password|passwd|api.?key|authorization|credential|cookie|session", re.I)
SCENE_UI = re.compile(r"scene|canvas|ui|button|panel|menu|hud|dialog|window|text|image|layout|eventsystem|selectable|graphic|recttransform", re.I)
HIERARCHY_KEYS = re.compile(r"m_GameObject|m_Father|m_Children|m_Component|m_Roots|m_Scene|m_Transform|m_Parent|m_Child", re.I)

def safe(value):
    if not isinstance(value, str) or not value or len(value) > 180 or SENSITIVE.search(value):
        return None
    if any(ord(c) < 32 for c in value):
        return None
    return value

files = sorted(ROOT.rglob("*.json"))[:MAX_FILES] if ROOT.exists() else []
report = {
    "json_file_count": len(files), "parsed_count": 0, "invalid_count": 0,
    "oversize_skipped": 0, "scene_ui_path_counts": Counter(),
    "root_type_counts": Counter(), "root_key_counts": Counter(),
    "hierarchy_field_counts": Counter(), "scene_ui_examples": [],
    "named_scene_ui_objects": [], "truncated_walk_count": 0,
}
for path in files:
    rel = str(path.relative_to(ROOT))
    path_hits = sorted(set(SCENE_UI.findall(rel.lower())))
    if path_hits:
        report["scene_ui_path_counts"]["/".join(path_hits)] += 1
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            report["oversize_skipped"] += 1
            continue
        doc = json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
        report["parsed_count"] += 1
        report["root_type_counts"][type(doc).__name__] += 1
        if isinstance(doc, dict):
            report["root_key_counts"].update(str(k) for k in doc.keys())
            root_name = safe(doc.get("m_Name") or doc.get("name") or doc.get("Name"))
            relevant = bool(SCENE_UI.search(rel)) or bool(root_name and SCENE_UI.search(root_name)) or any(SCENE_UI.search(str(k)) for k in doc.keys())
            if relevant and len(report["scene_ui_examples"]) < MAX_EXAMPLES:
                report["scene_ui_examples"].append({
                    "file": rel, "root_name": root_name,
                    "root_keys": [str(k)[:100] for k in list(doc.keys())[:60]],
                })
            if root_name and relevant and len(report["named_scene_ui_objects"]) < MAX_EXAMPLES:
                report["named_scene_ui_objects"].append({"name": root_name, "file": rel})
        budget = [MAX_WALK_NODES]
        stack = [(doc, 0)]
        while stack and budget[0] > 0:
            val, depth = stack.pop()
            budget[0] -= 1
            if depth > 30:
                continue
            if isinstance(val, dict):
                for k, child in val.items():
                    key = str(k)
                    if HIERARCHY_KEYS.search(key):
                        report["hierarchy_field_counts"][key] += 1
                    stack.append((child, depth + 1))
            elif isinstance(val, list):
                for child in val:
                    stack.append((child, depth + 1))
        if budget[0] == 0:
            report["truncated_walk_count"] += 1
    except Exception:
        report["invalid_count"] += 1

report["scene_ui_path_counts"] = dict(report["scene_ui_path_counts"].most_common(100))
report["root_type_counts"] = dict(report["root_type_counts"])
report["root_key_counts"] = report["root_key_counts"].most_common(200)
report["hierarchy_field_counts"] = report["hierarchy_field_counts"].most_common(100)
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
summary = {k: report[k] for k in ("json_file_count", "parsed_count", "invalid_count", "oversize_skipped", "truncated_walk_count", "scene_ui_path_counts", "hierarchy_field_counts")}
summary["scene_ui_examples"] = report["scene_ui_examples"][:30]
summary["named_scene_ui_objects"] = report["named_scene_ui_objects"][:30]
summary["report_file"] = str(OUT)
summary["report_size_bytes"] = OUT.stat().st_size
print(json.dumps(summary, ensure_ascii=False, indent=2))
