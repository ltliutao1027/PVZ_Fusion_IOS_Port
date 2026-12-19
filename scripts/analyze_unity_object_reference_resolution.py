#!/usr/bin/env python3
"""Resolve candidate Unity serialized object links by numeric fileID and GUID, conservatively."""
from pathlib import Path
from collections import defaultdict, Counter
import json, re

ROOT=Path("work/primary-export")
OUT=Path("unity-object-reference-resolution-report.json")
MAX_FILES=25000
MAX_BYTES=32*1024*1024
MAX_NODES=100000
MAX_DEPTH=32
MAX_SAMPLES=500
GUID_RE=re.compile(r"^[0-9a-fA-F]{32}$")
SENSITIVE=re.compile(r"token|secret|password|passwd|api.?key|authorization|credential|cookie|session",re.I)
files=sorted(ROOT.rglob("*.json"))[:MAX_FILES] if ROOT.exists() else []
fileid_defs=defaultdict(list)
guid_defs=defaultdict(list)
ref_counts=Counter()
samples=[]
parsed=invalid=oversize=truncated=0

def safe_path(p):
    return str(p.relative_to(ROOT))[:300]

for p in files:
    try:
        if p.stat().st_size>MAX_BYTES:
            oversize+=1; continue
        doc=json.loads(p.read_text(encoding="utf-8-sig",errors="replace")); parsed+=1
        stack=[(doc,0)]; budget=MAX_NODES
        while stack and budget:
            obj,depth=stack.pop(); budget-=1
            if depth>MAX_DEPTH: continue
            if isinstance(obj,dict):
                # Treat fileID/guid pairs as object identity only when present in serialized objects.
                fid=obj.get("fileID",obj.get("fileId"))
                guid=obj.get("guid")
                if isinstance(fid,(int,float)) and not isinstance(fid,bool):
                    fileid_defs[str(int(fid))].append({"file":safe_path(p),"guid":guid.lower() if isinstance(guid,str) and GUID_RE.match(guid) else None})
                if isinstance(guid,str) and GUID_RE.match(guid):
                    guid_defs[guid.lower()].append(safe_path(p))
                for k,v in obj.items():
                    if SENSITIVE.search(str(k)): continue
                    if str(k).lower() in ("fileid","file_id","file-id") and isinstance(v,(int,float)) and not isinstance(v,bool):
                        ref_counts["numeric_fileID_fields"]+=1
                        if len(samples)<MAX_SAMPLES: samples.append({"file":safe_path(p),"field":str(k),"target_fileID":str(int(v))})
                    elif str(k).lower()=="guid" and isinstance(v,str) and GUID_RE.match(v):
                        ref_counts["guid_fields"]+=1
                    if isinstance(v,(dict,list)): stack.append((v,depth+1))
            elif isinstance(obj,list):
                stack.extend((v,depth+1) for v in obj if isinstance(v,(dict,list)))
        if budget==0: truncated+=1
    except Exception: invalid+=1

resolved_fid=Counter(); unresolved_fid=Counter(); ambiguous_fid=Counter()
for s in samples:
    targets=fileid_defs.get(s["target_fileID"],[])
    if len(targets)==1: resolved_fid["unique_target_candidates"]+=1
    elif len(targets)>1: ambiguous_fid["ambiguous_target_candidates"]+=1
    else: unresolved_fid["unresolved_target_candidates"]+=1

report={
 "input_json_count":len(files),"parsed_count":parsed,"invalid_count":invalid,
 "oversize_skipped":oversize,"truncated_walk_count":truncated,
 "distinct_fileID_values":len(fileid_defs),"distinct_GUID_values":len(guid_defs),
 "field_counts":dict(ref_counts),
 "fileID_target_candidate_summary":{
  "unique":resolved_fid["unique_target_candidates"],
  "ambiguous":ambiguous_fid["ambiguous_target_candidates"],
  "unresolved":unresolved_fid["unresolved_target_candidates"]},
 "note":"AssetRipper JSON exports may omit original Unity serialized file boundaries; numeric fileID matches are candidates, not definitive object resolutions.",
 "reference_samples":samples[:100],
 "guid_file_sample":[{"guid":g,"files":paths[:5]} for g,paths in list(guid_defs.items())[:100]]
}
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:v for k,v in report.items() if k not in ("reference_samples","guid_file_sample")},ensure_ascii=False,indent=2))
print("report_file:",OUT,"report_size_bytes:",OUT.stat().st_size)
