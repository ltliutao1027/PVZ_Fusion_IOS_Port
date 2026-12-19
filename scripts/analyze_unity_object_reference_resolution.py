#!/usr/bin/env python3
"""Analyze Unity exported JSON reference-like fields, including case variants."""
from pathlib import Path
from collections import defaultdict, Counter
import json, re

ROOT=Path("work/primary-export")
OUT=Path("unity-object-reference-resolution-report.json")
MAX_FILES=25000
MAX_BYTES=32*1024*1024
MAX_NODES=100000
MAX_DEPTH=32
MAX_SAMPLES=200
GUID_RE=re.compile(r"^[0-9a-fA-F]{32}$")
SENSITIVE=re.compile(r"token|secret|password|passwd|api.?key|authorization|credential|cookie|session",re.I)
files=sorted(ROOT.rglob("*.json"))[:MAX_FILES] if ROOT.exists() else []
guid_values=Counter()
field_counts=Counter()
field_types=Counter()
prefab_instance_shapes=Counter()
guid_samples=[]
reference_samples=[]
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
                for k,v in obj.items():
                    key=str(k)
                    if SENSITIVE.search(key): continue
                    low=key.lower()
                    if "guid" in low:
                        field_counts[key]+=1
                        field_types[key+":"+type(v).__name__]+=1
                        if isinstance(v,str) and GUID_RE.match(v):
                            guid_values[v.lower()]+=1
                            if len(guid_samples)<MAX_SAMPLES:
                                guid_samples.append({"field":key,"guid":v.lower(),"file":safe_path(p)})
                    if "fileid" in low:
                        field_counts[key]+=1
                        field_types[key+":"+type(v).__name__]+=1
                        if isinstance(v,(int,float)) and not isinstance(v,bool) and len(reference_samples)<MAX_SAMPLES:
                            reference_samples.append({"field":key,"fileID":str(int(v)),"file":safe_path(p)})
                    if low=="m_prefabinstance":
                        field_types[key+":"+type(v).__name__]+=1
                        if v is not None:
                            if isinstance(v,dict): prefab_instance_shapes["dict"]+=1
                            elif isinstance(v,list): prefab_instance_shapes["list"]+=1
                            else: prefab_instance_shapes[type(v).__name__]+=1
                    if isinstance(v,(dict,list)): stack.append((v,depth+1))
            elif isinstance(obj,list):
                stack.extend((v,depth+1) for v in obj if isinstance(v,(dict,list)))
        if budget==0: truncated+=1
    except Exception: invalid+=1

report={
 "input_json_count":len(files),"parsed_count":parsed,"invalid_count":invalid,
 "oversize_skipped":oversize,"truncated_walk_count":truncated,
 "distinct_guid_values":len(guid_values),
 "guid_field_counts":dict(field_counts),
 "guid_and_fileID_field_types":dict(field_types.most_common(100)),
 "non_null_m_PrefabInstance_shapes":dict(prefab_instance_shapes),
 "guid_value_frequency_top":guid_values.most_common(50),
 "guid_samples":guid_samples[:100],
 "numeric_fileID_samples":reference_samples[:100],
 "note":"AssetRipper exports may not preserve original serialized-file object IDs. GUID-shaped strings are candidates; they do not establish a definitive Unity object link."
}
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:v for k,v in report.items() if k not in ("guid_samples","numeric_fileID_samples")},ensure_ascii=False,indent=2))
print("report_file:",OUT,"report_size_bytes:",OUT.stat().st_size)
