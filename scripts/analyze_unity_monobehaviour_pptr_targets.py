#!/usr/bin/env python3
"""Resolve MonoBehaviour PPtrs against UnityPy's complete object table."""
import json
from collections import Counter
from pathlib import Path

INPUT=Path("work/unity-input/data.unity3d")
SOURCE=Path("unity-monobehaviour-assetstools-report.json")
OUT=Path("unity-monobehaviour-pptr-targets-report.json")

def base(v):
    return str(v or "").replace("\\","/").rsplit("/",1)[-1]

def pptr_expected_type(value):
    text=str(value or "")
    if not text.startswith("PPtr<") or not text.endswith(">"):
        return ""
    return text[5:-1].strip().lstrip("$")

def pptrs(report):
    out=[]
    for obj in report.get("objects",[]):
        stack=[(f,str(f.get("name",""))) for f in obj.get("fields",[])]
        while stack:
            f,path=stack.pop()
            children=f.get("children") or []
            expected=pptr_expected_type(f.get("type"))
            if expected:
                vals={x.get("name"):x.get("value") for x in children}
                if "m_PathID" in vals:
                    out.append({"source_assets_file":obj.get("assets_file"),
                      "source_path_id":str(obj.get("path_id")),
                      "source_class":(obj.get("script") or {}).get("className"),
                      "field_path":path,"expected_type":expected,
                      "file_id":vals.get("m_FileID",0),"path_id":vals["m_PathID"]})
            for child in reversed(children):
                stack.append((child,path+"."+str(child.get("name",""))))
    return out

def resolve(refs,catalog,external_map,reader):
    out=[]; counts=Counter(); read_counts=Counter()
    for ref in refs:
        row=dict(ref)
        try: fid,pid=int(ref["file_id"]),int(ref["path_id"])
        except (TypeError,ValueError):
            row["resolution"]={"status":"invalid_pointer_value"}
        else:
            if pid==0:
                row["resolution"]={"status":"null_reference"}
            else:
                source=base(ref["source_assets_file"])
                target_file=source if fid==0 else external_map.get((source,fid))
                if target_file is None:
                    row["resolution"]={"status":"external_file_mapping_unavailable"}
                else:
                    key=(base(target_file),str(pid)); target=catalog.get(key)
                    if target is None:
                        row["resolution"]={"status":"missing_from_complete_object_table","target_assets_file":key[0]}
                    else:
                        expected=ref.get("expected_type","")
                        actual=str(target.get("type") or "")
                        if actual.lower()=="monobehaviour":
                            status="resolved_component"
                        elif expected and actual and expected.lower() not in actual.lower():
                            status="resolved_type_mismatch"
                        else:
                            status="resolved"
                        target_read=reader(key)
                        read_status=str(target_read.get("read_status","unknown"))
                        read_counts[read_status]+=1
                        row["resolution"]={"status":status,"target_assets_file":key[0],
                          "target_path_id":key[1],"target_type":actual,
                          "target_byte_size":target.get("byte_size"),"target":target_read}
        counts[row["resolution"]["status"]]+=1; out.append(row)
    return {"pptr_count":len(out),
      "resolved_target_count":counts["resolved"]+counts["resolved_component"]+counts["resolved_type_mismatch"],
      "resolution_status_counts":dict(sorted(counts.items())),
      "target_read_status_counts":dict(sorted(read_counts.items())),"references":out}

def main():
    if not INPUT.is_file() or not SOURCE.is_file():
        raise SystemExit("Unity bundle or MonoBehaviour source report missing")
    import UnityPy
    env=UnityPy.load(str(INPUT)); objects=list(env.objects)
    handles={}; files={}
    for obj in objects:
        fn=base(getattr(getattr(obj,"assets_file",None),"name",""))
        pid=str(getattr(obj,"path_id",""))
        typ=str(getattr(getattr(obj,"type",None),"name","unknown"))
        handles[(fn,pid)]=obj; files.setdefault(fn,getattr(obj,"assets_file",None))
    external={}
    for fn,asset in files.items():
        for fid,entry in enumerate(getattr(asset,"externals",[]) or [],1):
            for attr in ("name","path","file_path"):
                value=getattr(entry,attr,None); candidate=base(value) if value else ""
                if candidate in files:
                    external[(fn,fid)]=candidate; break
    def read(key):
        try:
            data=handles[key].read()
            name=getattr(data,"name",None) or getattr(data,"m_Name",None)
            return {"read_status":"success","data_type":type(data).__name__,
                    "name":str(name) if name is not None else None}
        except Exception as exc:
            return {"read_status":"failed","error":type(exc).__name__+": "+str(exc)[:250]}
    source=json.loads(SOURCE.read_text(encoding="utf-8"))
    catalog={k:{"type":str(getattr(getattr(v,"type",None),"name","unknown")),
      "byte_size":getattr(v,"byte_size",None)} for k,v in handles.items()}
    result=resolve(pptrs(source),catalog,external,read)
    result.update({"source_object_count":len(source.get("objects",[])),
      "environment_object_count":len(objects),"serialized_file_count":len(files),
      "external_file_mapping_count":len(external),
      "classification_notes":["MonoBehaviour is a generic serialized Unity object class; its script type is not inferred from PPtr expected_type alone.",
      "A resolved pointer remains resolved when reading its target payload fails; inspect target.read_status separately.",
      "resolved_type_mismatch is reserved for concrete non-MonoBehaviour Unity class mismatches."],
      "limitations":["Lookup uses complete UnityPy object inventory; only referenced targets are read.",
      "Target read failure is distinct from pointer lookup failure.",
      "This report does not extract texture pixels or rebuild atlases."]})
    OUT.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:result[k] for k in ("source_object_count","pptr_count",
      "resolved_target_count","resolution_status_counts","target_read_status_counts",
      "environment_object_count","external_file_mapping_count")},ensure_ascii=False,indent=2))

if __name__=="__main__": main()
