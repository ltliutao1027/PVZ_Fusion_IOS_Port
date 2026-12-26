#!/usr/bin/env python3
"""Summarize hub types and connected groups in the combat-core static reference map."""
import json
from collections import Counter, defaultdict, deque
from pathlib import Path

INPUT = Path("il2cpp-combat-core-reference-map-report.json")
OUTPUT = Path("il2cpp-combat-core-dependency-centrality-report.json")

if not INPUT.exists():
    raise SystemExit(f"Required report missing: {INPUT}")
report = json.loads(INPUT.read_text(encoding="utf-8"))
edges = report.get("static_reference_edges", [])
type_names = [x.get("type_name", "") for x in report.get("core_types", []) if x.get("type_name")]
out_degree = Counter()
in_degree = Counter()
categorized_out = Counter()
categorized_in = Counter()
undirected = defaultdict(set)
edge_category_counts = Counter()

for edge in edges:
    source = edge.get("source_type", "")
    target = edge.get("target_type", "")
    if not source or not target:
        continue
    out_degree[source] += 1
    in_degree[target] += 1
    undirected[source].add(target)
    undirected[target].add(source)
    categories = edge.get("combat_or_fusion_categories", [])
    for category in categories:
        edge_category_counts[category] += 1
    if categories:
        categorized_out[source] += 1
        categorized_in[target] += 1

nodes = set(type_names)
for edge in edges:
    if edge.get("source_type"): nodes.add(edge["source_type"])
    if edge.get("target_type"): nodes.add(edge["target_type"])

ranked = []
for name in sorted(nodes):
    ranked.append({
        "type_name": name,
        "is_declared_core_type": name in type_names,
        "outbound_reference_count": out_degree[name],
        "inbound_reference_count": in_degree[name],
        "total_incident_reference_count": out_degree[name] + in_degree[name],
        "outbound_categorized_candidate_count": categorized_out[name],
        "inbound_categorized_candidate_count": categorized_in[name],
        "undirected_neighbor_count": len(undirected[name]),
    })
ranked.sort(key=lambda row: (-row["total_incident_reference_count"],
                             -row["outbound_categorized_candidate_count"],
                             row["type_name"]))

components = []
visited = set()
for start in sorted(nodes):
    if start in visited:
        continue
    queue = deque([start])
    visited.add(start)
    component = []
    while queue:
        current = queue.popleft()
        component.append(current)
        for neighbor in sorted(undirected[current]):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)
    components.append(sorted(component))
components.sort(key=lambda c: (-len(c), c[0] if c else ""))

output = {
    "source_report": str(INPUT),
    "input_static_reference_edge_count": len(edges),
    "node_count": len(nodes),
    "declared_core_type_count": len(type_names),
    "top_dependency_hubs": ranked[:30],
    "declared_core_types_ranked": [row for row in ranked if row["is_declared_core_type"]],
    "connected_component_count": len(components),
    "connected_components": [
        {"component_id": index + 1, "node_count": len(component), "types": component}
        for index, component in enumerate(components)
    ],
    "categorized_edge_counts": dict(sorted(edge_category_counts.items())),
    "interpretation_limits": [
        "Degree counts are based on declaration-level static references, not method-body calls.",
        "High degree indicates a signature/reference hub and does not prove runtime execution centrality.",
        "Connected components are computed over an undirected projection of the filtered reference graph."
    ]
}
OUTPUT.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Wrote {OUTPUT}: {len(nodes)} nodes, {len(components)} connected components")
