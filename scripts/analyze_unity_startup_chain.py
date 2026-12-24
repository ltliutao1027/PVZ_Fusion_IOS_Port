#!/usr/bin/env python3
"""Decode Android AXML and inventory static Unity scene transition method candidates."""
import json, re, struct, zipfile
from pathlib import Path

APK=Path("PVZ_Fusion_4.2_AZ.apk")
DUMP=Path("work/il2cpp-dump/dump.cs")
OUT=Path("unity-startup-chain-report.json")

def length8(data, pos):
    a=data[pos]
    return ((((a&127)<<8)|data[pos+1],2) if a&128 else (a,1))
def length16(data, pos):
    a=struct.unpack_from("<H",data,pos)[0]
    return ((((a&32767)<<16)|struct.unpack_from("<H",data,pos+2)[0],4) if a&32768 else (a,2))

def decode_axml(data):
    kind, header, total=struct.unpack_from("<HHI",data,0)
    if kind!=3 or total>len(data): raise ValueError("invalid Android binary XML header")
    strings=[]; roots=[]; stack=[]; pos=header
    def s(i): return strings[i] if i<len(strings) else None
    while pos+8<=total:
        typ, hs, size=struct.unpack_from("<HHI",data,pos)
        if size<8 or pos+size>total: raise ValueError("invalid AXML chunk bounds")
        if typ==1:
            count,styles,flags,start,style_start=struct.unpack_from("<IIIII",data,pos+8)
            offsets=struct.unpack_from("<"+"I"*count,data,pos+hs) if count else []
            for off in offsets:
                p=pos+start+off
                if flags&0x100:
                    _,n=length8(data,p); p+=n
                    ln,n=length8(data,p); p+=n
                    strings.append(data[p:p+ln].decode("utf-8","replace"))
                else:
                    ln,n=length16(data,p); p+=n
                    strings.append(data[p:p+ln*2].decode("utf-16le","replace"))
        elif typ==0x0102:
            line=struct.unpack_from("<I",data,pos+8)[0]
            ns,name,astart,asz,acount=struct.unpack_from("<IIHHH",data,pos+16)
            attrs={}; p=pos+16+astart
            for _ in range(acount):
                ans,aname,raw=struct.unpack_from("<III",data,p)
                vsize,vres,vtype,value=struct.unpack_from("<HBBI",data,p+12)
                key=s(aname) or str(aname)
                val=s(raw) if raw!=0xffffffff else None
                if val is None:
                    val=s(value) if vtype==3 else (bool(value) if vtype==0x12 else value)
                attrs[key]=val; p+=asz
            node={"tag":s(name),"attributes":attrs,"line":line,"children":[]}
            (stack[-1]["children"] if stack else roots).append(node); stack.append(node)
        elif typ==0x0103:
            if stack: stack.pop()
        pos+=size
    return roots

def walk(nodes):
    for n in nodes:
        yield n
        yield from walk(n.get("children",[]))

if not APK.is_file() or not DUMP.is_file():
    raise SystemExit("Missing APK or IL2CPP dump.cs")
with zipfile.ZipFile(APK) as z: raw=z.read("AndroidManifest.xml")
status="decoded"; error=None
try: tree=decode_axml(raw)
except Exception as exc: tree=[]; status="decode_failed"; error=f"{type(exc).__name__}: {exc}"
nodes=list(walk(tree)); root=next((n for n in tree if n["tag"]=="manifest"),{})
app=next((n for n in nodes if n["tag"]=="application"),{})
summary={
 "package":root.get("attributes",{}).get("package"),
 "version_name":root.get("attributes",{}).get("versionName"),
 "version_code":root.get("attributes",{}).get("versionCode"),
 "permissions":[n["attributes"] for n in nodes if n["tag"].startswith("uses-permission")],
 "uses_sdk":[n["attributes"] for n in nodes if n["tag"]=="uses-sdk"],
 "application":app.get("attributes",{}),
 "activities":[n["attributes"] for n in nodes if n["tag"] in ("activity","activity-alias")],
 "services":[n["attributes"] for n in nodes if n["tag"]=="service"],
 "receivers":[n["attributes"] for n in nodes if n["tag"]=="receiver"],
 "providers":[n["attributes"] for n in nodes if n["tag"]=="provider"],
 "metadata":[n["attributes"] for n in nodes if n["tag"]=="meta-data"],
 "launcher_candidates":[]}
for n in nodes:
    if n["tag"] not in ("activity","activity-alias"): continue
    for f in n.get("children",[]):
        if f["tag"]!="intent-filter": continue
        actions=[x["attributes"].get("name") for x in f["children"] if x["tag"]=="action"]
        cats=[x["attributes"].get("name") for x in f["children"] if x["tag"]=="category"]
        if "android.intent.category.LAUNCHER" in cats:
            summary["launcher_candidates"].append({"activity":n["attributes"],"actions":actions,"categories":cats})

dump=DUMP.read_text(encoding="utf-8",errors="replace")
owner=""; namespace=""; pending=None; methods=[]
wanted={"MainMenu":{"ToNewPvz","Start"},"LegacySceneLifetime":{"RegisterSceneLoaded","OnSceneLoaded","BindLegacyApp","OnDestroy","SaveOnce"},"GameAPP":{"Awake","Start","InitManagers","LoadResources"}}
for line_no,line in enumerate(dump.splitlines(),1):
    m=re.match(r"// Namespace:\\s*(.*)",line)
    if m: namespace=m.group(1).strip()
    m=re.search(r"\\b(?:class|struct)\\s+([\\w.<>]+)",line)
    if m: owner=m.group(1)
    m=re.search(r"//\\s*RVA:\\s*0x([0-9a-fA-F]+)",line)
    if m: pending=int(m.group(1),16); continue
    if pending is not None:
        decl=line.strip()
        if "(" in decl and ")" in decl and not decl.startswith("//"):
            mm=re.search(r"([~\\w.<>]+)\\s*\\(",decl)
            if mm and mm.group(1) in wanted.get(owner,set()):
                methods.append({"owner":owner,"namespace":namespace,"name":mm.group(1),"rva":hex(pending),"declaration":decl,"dump_line":line_no})
            pending=None
        elif decl and not decl.startswith("//"): pending=None

report={
 "title":"Android manifest and Unity startup/scene-transition candidates",
 "android_manifest":{"status":status,"size_bytes":len(raw),"error":error,"summary":summary,"tree":tree},
 "build_scene_list":[{"build_index":0,"path":"Assets/Scenes/Main.unity"},{"build_index":1,"path":"Assets/ANewPVZ/NewPVZ.unity"}],
 "il2cpp_startup_methods":methods,
 "evidence_limits":[
  "Manifest data describes Android packaging, not Unity runtime scene-load order.",
  "Method names and RVAs come from Android IL2CPP metadata; declarations alone do not prove runtime execution.",
  "Build index order does not prove the runtime load sequence.",
  "Android native code and RVAs are not reusable iOS code."
 ]}
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\\n",encoding="utf-8")
print(json.dumps({"report":str(OUT),"manifest_status":status,"package":summary["package"],"permission_count":len(summary["permissions"]),"activity_count":len(summary["activities"]),"launcher_count":len(summary["launcher_candidates"]),"startup_method_count":len(methods)},ensure_ascii=False,indent=2))
