#!/usr/bin/env python3
"""Create a compact IL2CPP dump index focused on game runtime and animation logic."""
import json,re
from pathlib import Path
root=Path("work/il2cpp-dump")
dump=root/"dump.cs"
if not dump.is_file(): raise SystemExit("Il2CppDumper did not produce dump.cs")
text=dump.read_text(encoding="utf-8",errors="replace")
terms=re.compile(r"zombie|animator|animation|controller|spawn|plant|level|scene|game.?manager|battle|wave|fusion",re.I)
lines=text.splitlines()
hits=[]
for i,line in enumerate(lines):
    if terms.search(line) and (("class " in line) or ("struct " in line) or ("(" in line) or ("// " in line)):
        hits.append({"line":i+1,"text":line[:500]})
files=sorted(p.name for p in root.iterdir() if p.is_file())
report={"dump_cs_bytes":dump.stat().st_size,"dump_line_count":len(lines),"output_files":files,
        "keyword_hit_count":len(hits),"keyword_hits":hits[:12000],
        "focus_terms":["Zombie","Animator","Animation","Controller","Spawn","Plant","Level","Scene","GameManager","Battle","Wave","Fusion"],
        "caveat":"Keyword index only; method bodies are generally unavailable in IL2CPP dump and names can be stripped."}
Path("il2cpp-runtime-index-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:report[k] for k in ("dump_cs_bytes","dump_line_count","output_files","keyword_hit_count")},ensure_ascii=False,indent=2))
