#!/usr/bin/env python3
"""Create a compact, non-binary summary of Il2CppDumper outputs."""
from pathlib import Path
import json, re

ROOT = Path(".")
PLATFORMS = {
    "android_arm64": ROOT / "work/dump/android-arm64",
    "windows_x64": ROOT / "work/dump/windows-x64",
}
KEYWORDS = re.compile(
    r"plant|zombie|fusion|level|stage|battle|game|card|seed|sun|"
    r"projectile|bullet|wave|boss|map|grid|shop|store|save|"
    r"resource|pool|scene|ui|menu|music|audio|skill|upgrade|"
    r"encyclopedia|achievement|challenge|minigame|particle|effect|row",
    re.IGNORECASE,
)

def summarize(folder):
    result = {"status": "not_run", "output_files": [], "dump_cs": None, "keyword_hits": []}
    if not folder.exists():
        return result
    files = [p for p in folder.rglob("*") if p.is_file()]
    result["output_files"] = [
        {"path": str(p.relative_to(folder)), "size": p.stat().st_size}
        for p in sorted(files)[:100]
    ]
    dump = folder / "dump.cs"
    if not dump.exists():
        logs = folder / "dumper.log"
        result["status"] = "no_dump_generated"
        if logs.exists():
            result["log_tail"] = logs.read_text(errors="replace")[-5000:]
        return result

    lines = dump.read_text(encoding="utf-8", errors="replace").splitlines()
    type_pattern = re.compile(r"\b(class|struct|enum|interface)\s+([A-Za-z_][A-Za-z0-9_<>]*)")
    types = []
    for line in lines:
        match = type_pattern.search(line)
        if match:
            types.append({"kind": match.group(1), "name": match.group(2), "line": line.strip()[:240]})
    method_offsets = sum(1 for line in lines if "// RVA:" in line or "// Offset:" in line)
    hits = [line.strip()[:300] for line in lines if KEYWORDS.search(line)][:400]

    # Preserve complete declaration blocks for the particle/effect/board/row
    # neighborhood. The compact artifact can then expose concrete fields,
    # method signatures, offsets and RVAs without shipping the 170MB dump.
    focused_types = []
    declaration = re.compile(
        r"^\s*(?:(?:public|private|protected|internal|static|abstract|sealed|partial|readonly)\s+)*"
        r"(class|struct|enum|interface)\s+([^\s:{<]+)"
    )
    for index, line in enumerate(lines):
        match = declaration.match(line)
        if not match or not re.search(r"particle|effect|board|row|damagesprite", match.group(2), re.I):
            continue
        block = [line.strip()[:500]]
        depth = line.count("{") - line.count("}")
        opened = "{" in line
        cursor = index + 1
        while cursor < len(lines) and len(block) < 500:
            current = lines[cursor]
            block.append(current.strip()[:500])
            depth += current.count("{") - current.count("}")
            opened = opened or "{" in current
            cursor += 1
            if opened and depth <= 0:
                break
        enum_values = []
        if match.group(1) == "enum":
            for offset, enum_line in enumerate(block[1:], 2):
                value = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*(?:=\s*([^,]+))?,?\s*$", enum_line)
                if value:
                    enum_values.append({
                        "name": value.group(1),
                        "value": value.group(2).strip() if value.group(2) else None,
                        "line": index + offset,
                    })
        focused_types.append({
            "kind": match.group(1),
            "name": match.group(2),
            "line_number": index + 1,
            "declaration_block": block,
            "enum_values": enum_values,
        })
    result["status"] = "dump_generated"
    result["dump_cs"] = {
        "size": dump.stat().st_size,
        "line_count": len(lines),
        "type_declaration_count": len(types),
        "method_offset_marker_count": method_offsets,
        "sample_types": types[:120],
    }
    result["keyword_hits"] = hits
    result["particle_board_row_types"] = focused_types[:300]
    return result

report_path = ROOT / "analysis-report.json"
report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
report["il2cpp_dumper"] = {
    "project": "https://github.com/ChanGu54/Il2CppDumper",
    "pinned_commit": "cbd5daba1e0cc1b6dcabda46191d988b694c5222",
    "metadata_version": 31,
    "platforms": {name: summarize(folder) for name, folder in PLATFORMS.items()},
    "limitations": [
        "Dumped declarations do not restore original managed method bodies.",
        "A missing dump may indicate registration discovery or binary-layout incompatibility; inspect dumper.log.",
        "Android and Windows outputs are independent builds, not interchangeable binaries."
    ]
}
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
summary = ROOT / "analysis-summary.txt"
with summary.open("a", encoding="utf-8") as f:
    f.write("\n\n## IL2CPP Dumper summary\n")
    for name, data in report["il2cpp_dumper"]["platforms"].items():
        f.write(f"\n### {name}: {data['status']}\n")
        if data.get("dump_cs"):
            d = data["dump_cs"]
            f.write(f"dump.cs: {d['size']} bytes; {d['line_count']} lines; "
                    f"{d['type_declaration_count']} type declarations; "
                    f"{d['method_offset_marker_count']} method offset markers\n")
        for hit in data.get("keyword_hits", [])[:80]:
            f.write(f"- {hit}\n")
print(json.dumps(report["il2cpp_dumper"], ensure_ascii=False, indent=2))
