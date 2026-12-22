#!/usr/bin/env python3
"""Aggregate declaration-level combat-core references into pairwise interaction candidates."""
import json
from collections import Counter, defaultdict
from pathlib import Path

SOURCE = Path("il2cpp-combat-core-reference-map-report.json")
OUT = Path("il2cpp-combat-core-pairwise-interaction-report.json")
if not SOURCE.exists():
    raise SystemExit(f"Required report missing: {SOURCE}")
data = json.loads(SOURCE.read_text(encoding="utf-8"))
core = {x["type_name"] for x in data.get("core_types", [])}
pairs = defaultdict(lambda: {"edge_count": 0, "categorized_edge_count": 0,
                             "category_counts": Counter(), "members": []})
category_totals = Counter()
for edge in data.get("static_reference_edges", []):
    source, target = edge.get("source_type", ""), edge.get("target_type", "")
    if source not in core or target not in core:
        continue
    key = (source, target)
    item = pairs[key]
    item["edge_count"] += 1
    categories = edge.get("combat_or_fusion_categories", [])
    if categories:
        item["categorized_edge_count"] += 1
    for category in categories:
        item["category_counts"][category] += 1
        category_totals[category] += 1
    signature = edge.get("member_signature", "")
    if signature and len(item["members"]) < 12 and signature not in item["members"]:
        item["members"].append(signature)

rows = []
for (source, target), item in pairs.items():
    rows.append({
        "source_type": source, "target_type": target,
        "edge_count": item["edge_count"],
        "categorized_edge_count": item["categorized_edge_count"],
        "category_counts": dict(sorted(item["category_counts"].items())),
        "member_signature_samples": sorted(item["members"]),
    })
rows.sort(key=lambda x: (-x["categorized_edge_count"], -x["edge_count"],
                         x["source_type"], x["target_type"]))
out = {
    "source_report": str(SOURCE),
    "core_type_count": len(core),
    "core_to_core_static_reference_edge_count": sum(x["edge_count"] for x in rows),
    "directed_type_pair_count": len(rows),
    "categorized_directed_type_pair_count": sum(bool(x["categorized_edge_count"]) for x in rows),
    "category_edge_counts": dict(sorted(category_totals.items())),
    "top_categorized_type_pairs": rows[:60],
    "all_directed_type_pairs": rows,
    "interpretation_limits": [
        "Pairs aggregate declaration-level type references, not executable method-body calls.",
        "A directed pair means a member declared on source references target; it does not prove runtime interaction.",
        "Signature samples are lexical inspection leads, not confirmed behavior."
    ]
}
OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Wrote {OUT}: {len(rows)} directed core-type pairs")
