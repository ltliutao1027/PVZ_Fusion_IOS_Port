#!/usr/bin/env python3
"""Build a structured gameplay type/member index from an Il2CppDumper dump.cs."""
import json,re
from collections import Counter
from pathlib import Path

root=Path("work/il2cpp-dump")
dump=root/"dump.cs"
if not dump.is_file():
    raise SystemExit("Il2CppDumper did not produce dump.cs")
source=dump.read_text(encoding="utf-8",errors="replace")
lines=source.splitlines()
domain=re.compile(r"plant|zombie|animat|controller|spawn|level|scene|game.?manager|battle|wave|fusion|card|bullet|projectile|grid|map|sun|shovel|shop|entity|damage|attack|health|hp|pool|resource",re.I)
decl=re.compile(r"^\s*(?:(?:public|private|protected|internal|static|abstract|sealed|partial|readonly|\s)+)?(class|struct|enum|interface)\s+([^ :<{]+)")
method=re.compile(r"^\s*(?:(?:public|private|protected|internal|static|virtual|override|abstract|extern|new|sealed|async|\s)+)([\w<>\[\],.?]+)\s+([\w.$<>]+)\s*\((.*)\)\s*(?:\{|;|$)")
field=re.compile(r"^\s*(?:(?:public|private|protected|internal|static|readonly|const|\s)+)([\w<>\[\],.?]+)\s+([\w<>]+)\s*(?:=.*)?;")
types=[]
current=None
depth=0
for n,line in enumerate(lines,1):
    m=decl.match(line)
    if m:
        kind,name=m.groups()
        current={"kind":kind,"name":name,"line":n,"declaration":line.strip()[:400],"members":[]}
        types.append(current)
        depth=line.count("{")-line.count("}")
        continue
    if current is not None:
        if domain.search(line) and ("(" in line or ";" in line) and len(current["members"])<160:
            mm=method.match(line)
            ff=field.match(line)
            if mm:
                current["members"].append({"kind":"method","return_type":mm.group(1),"name":mm.group(2),"signature":line.strip()[:400],"line":n})
            elif ff:
                current["members"].append({"kind":"field","type":ff.group(1),"name":ff.group(2),"signature":line.strip()[:400],"line":n})
            elif "(" in line and ")" in line:
                current["members"].append({"kind":"member","signature":line.strip()[:400],"line":n})
        depth += line.count("{")-line.count("}")
        if depth<=0:
            current=None
interesting=[]
for t in types:
    blob=t["name"]+" "+t["declaration"]+" "+" ".join(x["signature"] for x in t["members"])
    if domain.search(blob):
        interesting.append(t)
enum_types=[{"name":t["name"],"line":t["line"],"declaration":t["declaration"]} for t in types if t["kind"]=="enum"]
counts=Counter(t["kind"] for t in types)
report={
 "dump_cs_bytes":dump.stat().st_size,
 "dump_line_count":len(lines),
 "type_declaration_count":len(types),
 "type_kind_counts":dict(counts),
 "gameplay_type_count":len(interesting),
 "gameplay_types":interesting[:5000],
 "enum_count":len(enum_types),
 "enums":enum_types[:3000],
 "domain_terms":["Plant","Zombie","Animator","Animation","Controller","Spawn","Level","Scene","GameManager","Battle","Wave","Fusion","Card","Projectile","Grid","Sun","Damage","Health"],
 "caveat":"Static symbol index from IL2CPP dump.cs. It maps declared types and visible member signatures, not runtime call flow; stripped names and unavailable method bodies remain limitations."
}
Path("il2cpp-gameplay-structure-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
# Keep a compact keyword index for backward compatibility.
hits=[{"line":i,"text":line[:500]} for i,line in enumerate(lines,1) if domain.search(line) and ("class " in line or "struct " in line or "enum " in line or "(" in line or ";" in line)]
legacy={"dump_cs_bytes":dump.stat().st_size,"dump_line_count":len(lines),"output_files":sorted(p.name for p in root.iterdir() if p.is_file()),"keyword_hit_count":len(hits),"keyword_hits":hits[:12000],"focus_terms":report["domain_terms"],"caveat":report["caveat"]}
Path("il2cpp-runtime-index-report.json").write_text(json.dumps(legacy,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:report[k] for k in ("dump_cs_bytes","dump_line_count","type_declaration_count","gameplay_type_count","enum_count","type_kind_counts")},ensure_ascii=False,indent=2))
