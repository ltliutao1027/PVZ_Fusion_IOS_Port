#!/usr/bin/env python3
"""Extract focused IL2CPP type declarations, field offsets, methods and enum values."""
import argparse
import re
from pathlib import Path

TARGET_TYPES = {
    "Board",
    "DamageSpriteComponent",
    "DamageSpriteStage",
    "Particle",
    "ParticleManager",
    "ParticlePoolManager",
    "ParticleType",
}
TYPE_RE = re.compile(r"\\b(class|enum|struct)\\s+(\\w+)\\b")
TYPEDEF_RE = re.compile(r"TypeDefIndex:\\s*(\\d+)")
NAMESPACE_RE = re.compile(r"^\\s*namespace\\s+([\\w.]+)")


def extract(text, targets=TARGET_TYPES):
    lines = text.splitlines()
    results = []
    namespace_stack = []
    brace_depth = 0
    pending_namespace = None
    i = 0
    while i < len(lines):
        raw = lines[i]
        ns = NAMESPACE_RE.match(raw)
        if ns:
            pending_namespace = ns.group(1)
        # Keep a lightweight namespace stack for declarations nested in namespace blocks.
        opens = raw.count("{")
        closes = raw.count("}")
        if pending_namespace and opens:
            namespace_stack.append((brace_depth + opens - closes, pending_namespace))
            pending_namespace = None

        match = TYPE_RE.search(raw)
        if match and match.group(2) in targets:
            kind, name = match.groups()
            start = i
            block = [raw]
            depth = opens - closes
            j = i + 1
            while j < len(lines) and depth > 0:
                block.append(lines[j])
                depth += lines[j].count("{") - lines[j].count("}")
                j += 1
            typedef = TYPEDEF_RE.search(raw)
            active_ns = namespace_stack[-1][1] if namespace_stack else "(global)"
            results.append({
                "name": name,
                "kind": kind,
                "namespace": active_ns,
                "typedef": typedef.group(1) if typedef else None,
                "start_line": start + 1,
                "lines": block,
            })
            # Type body is consumed as a unit; adjust the outer depth as well.
            brace_depth += depth
            i = j
            continue

        brace_depth += opens - closes
        while namespace_stack and brace_depth < namespace_stack[-1][0]:
            namespace_stack.pop()
        i += 1
    return results


def render(types):
    out = [
        "Focused IL2CPP declarations (Android ARM64 dump.cs)",
        "Includes declaration blocks only; method bodies are IL2CPP stubs.",
        "",
    ]
    for item in types:
        out.append(
            f"## {item['namespace']}.{item['name']} "
            f"({item['kind']}, TypeDefIndex={item['typedef']}, dump.cs line {item['start_line']})"
        )
        out.extend(item["lines"])
        out.append("")
    if not types:
        out.append("NO TARGET TYPE DECLARATIONS FOUND")
    return "\\n".join(out)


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
    print({"matched_type_blocks": len(types), "by_name": counts, "output": args.output})


if __name__ == "__main__":
    main()
