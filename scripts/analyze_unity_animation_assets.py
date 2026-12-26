#!/usr/bin/env python3
"""Inventory Unity animation systems, serialized animation objects, and GLB animation channels.

AssetRipper's JSON output may omit native object-file relationships. This report
therefore separates directly observed fields from path/name-based candidates.
"""
from collections import Counter
from pathlib import Path
import json
import re
import struct

ROOT = Path("work/primary-export")
OUT = Path("unity-animation-assets-report.json")
MAX_JSON_BYTES = 32 * 1024 * 1024
MAX_JSON_FILES = 25000
MAX_GLB_FILES = 5000
MAX_WALK_NODES = 120000
MAX_DEPTH = 36
MAX_EXAMPLES = 500
SENSITIVE = re.compile(r"token|secret|password|passwd|api.?key|authorization|credential|cookie|session", re.I)
PATH_TERMS = re.compile(r"anim|reanim|rig|skeleton|avatar|controller|motion|timeline|clip", re.I)
KEY_TERMS = re.compile(r"anim|reanim|rig|skeleton|avatar|controller|motion|timeline|clip|curve|keyframe|track|frame|bone|binding", re.I)
ANIM_KEYS = {
    "m_AnimationClipSettings", "m_EditorCurves", "m_PPtrCurves",
    "m_FloatCurves", "m_PositionCurves", "m_RotationCurves",
    "m_ScaleCurves", "m_EulerCurves", "m_Events", "m_SampleRate",
    "m_AnimatorParameters", "m_AnimatorLayers", "m_Controller",
    "m_Avatar", "m_Clip", "m_Motion", "m_Transitions", "m_States",
    "m_Bindings", "m_Tracks", "m_AnimationClips", "m_RootMotion",
    "m_HumanDescription", "m_Skeleton", "m_BoneNameHashes",
}

def safe_text(value, limit=180):
    if not isinstance(value, str) or not value or len(value) > limit:
        return None
    if SENSITIVE.search(value) or any(ord(c) < 32 for c in value):
        return None
    return value

def walk_keys(root):
    stack = [(root, "$", 0)]
    budget = MAX_WALK_NODES
    key_counts = Counter()
    relevant = []
    while stack and budget:
        obj, loc, depth = stack.pop()
        budget -= 1
        if depth > MAX_DEPTH:
            continue
        if isinstance(obj, dict):
            for key, value in obj.items():
                key_s = str(key)
                key_counts[key_s] += 1
                if KEY_TERMS.search(key_s):
                    sample = {"key": key_s, "location": loc[:300], "value_type": type(value).__name__}
                    if isinstance(value, list):
                        sample["length"] = len(value)
                    elif isinstance(value, dict):
                        sample["keys"] = list(value.keys())[:20]
                    relevant.append(sample)
                if isinstance(value, (dict, list)):
                    stack.append((value, (loc + "." + key_s)[:400], depth + 1))
        elif isinstance(obj, list):
            for i, value in enumerate(obj):
                if isinstance(value, (dict, list)):
                    stack.append((value, f"{loc}[{i}]"[:400], depth + 1))
    return key_counts, relevant, budget == 0

json_files = sorted(ROOT.rglob("*.json"))[:MAX_JSON_FILES] if ROOT.exists() else []
bytes_files = sorted(ROOT.rglob("*.bytes"))[:5000] if ROOT.exists() else []
glb_files = sorted(ROOT.rglob("*.glb"))[:MAX_GLB_FILES] if ROOT.exists() else []

path_term_counts = Counter()
path_examples = []
json_parsed = json_invalid = json_oversize = json_truncated = 0
root_name_counts = Counter()
root_key_signatures = Counter()
relevant_key_counts = Counter()
relevant_object_count = Counter()
candidate_files = []
relevant_key_examples = []
for path in json_files:
    rel = str(path.relative_to(ROOT)).replace("\\", "/")
    terms = sorted(set(m.group(0).lower() for m in PATH_TERMS.finditer(rel)))
    for term in terms:
        path_term_counts[term] += 1
    if terms and len(path_examples) < MAX_EXAMPLES:
        path_examples.append({"path": rel, "terms": terms})
    try:
        if path.stat().st_size > MAX_JSON_BYTES:
            json_oversize += 1
            continue
        doc = json.loads(path.read_text(encoding="utf-8"))
        json_parsed += 1
    except Exception:
        json_invalid += 1
        continue
    if not isinstance(doc, dict):
        continue
    name = safe_text(doc.get("m_Name") or doc.get("name"))
    if name:
        root_name_counts[name] += 1
    root_keys = sorted(str(k) for k in doc.keys())
    root_key_signatures[tuple(k for k in root_keys if KEY_TERMS.search(k))] += 1
    counts, relevant, truncated = walk_keys(doc)
    if truncated:
        json_truncated += 1
    relevant_key_counts.update({k: v for k, v in counts.items() if KEY_TERMS.search(k)})
    if relevant:
        for item in relevant:
            relevant_object_count[item["key"]] += 1
        if len(candidate_files) < MAX_EXAMPLES:
            candidate_files.append({
                "file": rel, "name": name, "root_keys": root_keys[:100],
                "relevant_fields": relevant[:100],
            })
        if len(relevant_key_examples) < MAX_EXAMPLES:
            relevant_key_examples.extend(
                {"file": rel, **item} for item in relevant[:max(0, MAX_EXAMPLES-len(relevant_key_examples))]
            )

bytes_path_counts = Counter()
bytes_examples = []
for path in bytes_files:
    rel = str(path.relative_to(ROOT)).replace("\\", "/")
    if PATH_TERMS.search(rel):
        bytes_path_counts["path_match"] += 1
        if len(bytes_examples) < 150:
            try:
                head = path.read_bytes()[:96]
            except Exception:
                head = b""
            printable = sum(32 <= b < 127 or b in (9,10,13) for b in head) / max(1, len(head))
            bytes_examples.append({
                "file": rel, "size": path.stat().st_size,
                "header_hex": head[:32].hex(), "header_printable_ratio": round(printable, 3),
            })

glb_parsed = glb_invalid = 0
glb_animation_files = []
glb_skin_files = []
glb_animation_count = glb_channel_count = glb_skin_count = glb_joint_count = 0
glb_target_paths = Counter()
for path in glb_files:
    try:
        size = path.stat().st_size
        with path.open("rb") as f:
            header = f.read(12)
            if len(header) != 12:
                glb_invalid += 1
                continue
            magic, version, total = struct.unpack("<4sII", header)
            if magic != b"glTF" or version != 2 or total > size or total < 20:
                glb_invalid += 1
                continue
            consumed = 12
            data = None
            while consumed + 8 <= min(total, size):
                chunk_header = f.read(8)
                if len(chunk_header) != 8:
                    break
                length, kind = struct.unpack("<II", chunk_header)
                consumed += 8
                if length > total - consumed:
                    break
                chunk = f.read(length)
                consumed += length
                if kind == 0x4E4F534A:
                    data = json.loads(chunk.decode("utf-8").rstrip(" \\t\\r\\n\\0"))
                    break
        if not isinstance(data, dict):
            glb_invalid += 1
            continue
        glb_parsed += 1
        animations = data.get("animations") or []
        skins = data.get("skins") or []
        nodes = data.get("nodes") or []
        channels = [ch for anim in animations if isinstance(anim, dict) for ch in (anim.get("channels") or []) if isinstance(ch, dict)]
        joints = sum(len(skin.get("joints") or []) for skin in skins if isinstance(skin, dict))
        glb_animation_count += len(animations)
        glb_channel_count += len(channels)
        glb_skin_count += len(skins)
        glb_joint_count += joints
        for ch in channels:
            target = ch.get("target") or {}
            p = target.get("path") if isinstance(target, dict) else None
            if p:
                glb_target_paths[str(p)] += 1
        rel = str(path.relative_to(ROOT)).replace("\\", "/")
        if animations and len(glb_animation_files) < MAX_EXAMPLES:
            glb_animation_files.append({
                "file": rel,
                "animation_names": [safe_text(a.get("name")) for a in animations if isinstance(a, dict)][:40],
                "animation_count": len(animations), "channel_count": len(channels),
                "node_count": len(nodes), "skin_count": len(skins), "joint_count": joints,
            })
        if skins and len(glb_skin_files) < MAX_EXAMPLES:
            glb_skin_files.append({
                "file": rel, "skin_count": len(skins), "joint_count": joints,
                "node_count": len(nodes),
            })
    except Exception:
        glb_invalid += 1

report = {
    "json_file_count": len(json_files), "json_parsed_count": json_parsed,
    "json_invalid_count": json_invalid, "json_oversize_skipped": json_oversize,
    "json_walk_truncated_count": json_truncated,
    "path_term_counts": dict(path_term_counts),
    "path_term_examples": path_examples,
    "animation_related_key_counts": relevant_object_count.most_common(120),
    "animation_related_root_signatures": [
        {"keys": list(keys), "count": count}
        for keys, count in root_key_signatures.most_common(80) if keys
    ],
    "candidate_json_files": candidate_files,
    "relevant_field_examples": relevant_key_examples[:MAX_EXAMPLES],
    "bytes_file_count": len(bytes_files),
    "animation_related_bytes_path_count": bytes_path_counts.get("path_match", 0),
    "animation_related_bytes_examples": bytes_examples,
    "glb_file_count": len(glb_files), "glb_parsed_count": glb_parsed,
    "glb_invalid_count": glb_invalid, "glb_animation_count": glb_animation_count,
    "glb_animation_channel_count": glb_channel_count,
    "glb_animation_target_path_counts": dict(glb_target_paths),
    "glb_skin_count": glb_skin_count, "glb_joint_count": glb_joint_count,
    "glb_animation_files": glb_animation_files, "glb_skin_files": glb_skin_files,
    "interpretation": [
        "Unity AnimationClip/Animator fields are direct serialized-field evidence only when present in candidate JSON.",
        "Path/name matches are discovery candidates, not proof of runtime references.",
        "GLB animation and skin counts describe exported glTF data; they do not prove the original Unity runtime used those clips.",
        "The game may use a custom or 2D reanimation system instead of Unity Mecanim."
    ]
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "json_parsed": json_parsed, "json_invalid": json_invalid,
    "path_term_counts": dict(path_term_counts),
    "animation_related_keys": relevant_object_count.most_common(30),
    "candidate_json_files": len(candidate_files),
    "bytes_animation_path_matches": bytes_path_counts.get("path_match", 0),
    "glb_parsed": glb_parsed, "glb_animation_count": glb_animation_count,
    "glb_skin_count": glb_skin_count, "glb_joint_count": glb_joint_count,
    "report": str(OUT)
}, ensure_ascii=False, indent=2))
