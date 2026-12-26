#!/usr/bin/env python3
"""Extract focused IL2CPP type declarations and enum values."""
import argparse
import re
from pathlib import Path

TARGET_TYPES = {"Board", "DamageSpriteComponent", "DamageSpriteStage", "Particle",
                "ParticleManager", "ParticlePoolManager", "ParticleType"}
TYPE_RE = re.compile(r"\b(class|enum|struct)\s+(\w+)\b")
TYPEDEF_RE = re.compile(r"TypeDefIndex:\s*(\d+)")
NAMESPACE_RE = re.compile(r"^\s*namespace\s+([\w.]+)")


def extract(text, targets=TARGET_TYPES):
    lines = text.splitlines()
    results = []
    namespaces = []
    brace_depth = 0
    pending_namespace = None
    i = 0
    while i < len(lines):
        raw = lines[i]
        match = TYPE_RE.search(raw)
        if match and match.group(2) in targets:
            kind, name = match.groups()
            block = []
            depth = 0
            opened = False
            j = i
            while j < len(lines):
                line = lines[j]
                block.append(line)
                op, cl = line.count("{"), line.count("}")
                opened = opened or op > 0
                depth += op - cl
                j += 1
                if opened and depth == 0:
                    break
            td = TYPEDEF_RE.search(raw)
            results.append({
                "name": name, "kind": kind,
                "namespace": namespaces[-1][1] if namespaces else "(global)",
                "typedef": td.group(1) if td else None,
                "start_line": i + 1, "lines": block,
            })
            i = j
            continue

        ns = NAMESPACE_RE.match(raw)
        if ns:
            pending_namespace = ns.group(1)
        delta = raw.count("{") - raw.count("}")
        if pending_namespace and raw.count("{"):
            namespaces.append((brace_depth + delta, pending_namespace))
            pending_namespace = None
        brace_depth += delta
        while namespaces and brace_depth < namespaces[-1][0]:
            namespaces.pop()
        i += 1
    return results


def render(types):
    out = ["Focused IL2CPP declarations (Android ARM64 dump.cs)",
           "Method bodies are IL2CPP stubs, not source implementations.", ""]
    for item in types:
        out.append("## {}.{} ({}, TypeDefIndex={}, dump.cs line {})".format(
            item["namespace"], item["name"], item["kind"],
            item["typedef"], item["start_line"]))
        out.extend(item["lines"])
        out.append("")
    if not types:
        out.append("NO TARGET TYPE DECLARATIONS FOUND")
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dump", required=True)
    parser.add_argument("--output", default="focused-particle-declarations.txt")
    args = parser.parse_args()
    types = extract(Path(args.dump).read_text(encoding="utf-8", errors="replace"))
    Path(args.output).write_text(render(types), encoding="utf-8")
    counts = {}
    for item in types:
        counts[item["name"]] = counts.get(item["name"], 0) + 1
    print({"matched_type_blocks": len(types), "by_name": counts})


if __name__ == "__main__":
    main()
