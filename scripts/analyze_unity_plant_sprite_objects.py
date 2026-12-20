#!/usr/bin/env python3
"""Correlate NewPVZ plant names with raw Unity Sprite objects and atlas references."""
import json, re
from pathlib import Path

catalog=json.loads(Path("il2cpp-plant-runtime-catalog-report.json").read_text(encoding="utf-8"))
raw=json.loads(Path("unity-raw-object-index-report.json").read_text(encoding="utf-8"))
correlation=json.loads(Path("unity-plant-asset-correlation-report.json").read_text(encoding="utf-8"))
def norm(s):
 return re.sub(r"[^a-z0-9\\u4e00-\\u9fff]+","",str(s).lower())
plants=[]
for p in correlation["plants"]:
 terms=[norm(p["plant_type"])] + [norm(a) for a in p.get("aliases",[]) if norm(a)]
 terms=[t for t in terms if len(t)>=4]
 matches=[]
 for obj in raw.get("target_objects",[]):
  if obj.get("type")!="Sprite": continue
  fields=obj.get("top_level_fields",{})
  name=fields.get("m_Name","")
  n=norm(name)
  if not n: continue
  hit=[t for t in terms if t in n]
  if not hit: continue
  refs=obj.get("pointer_refs",[])
  atlas=[r for r in refs if r.get("field_path")=="$.m_SpriteAtlas"]
  matches.append({"sprite_name":name,"path_id":obj.get("path_id"),"assets_file":obj.get("assets_file"),
                  "byte_size":obj.get("byte_size"),"matched_terms":hit,"atlas_refs":atlas,
                  "match_kind":"exact_name" if n in terms else "name_contains_plant_term"})
 matches.sort(key=lambda x:(x["match_kind"]!="exact_name",x["sprite_name"],str(x["path_id"])))
 plants.append({"plant_type":p["plant_type"],"plant_id":p["id"],"sprite_object_count":len(matches),
                "sprite_objects":matches[:100]})
report={"plant_count":len(plants),"plants_with_sprite_objects":sum(bool(p["sprite_objects"]) for p in plants),
        "total_sprite_candidates":sum(p["sprite_object_count"] for p in plants),"plants":plants,
        "limitations":["Sprite name correlation is heuristic; object names may denote component fragments rather than whole-plant previews.",
                       "Atlas PPtr references are retained for downstream linkage; path IDs need resolution against serialized files."]}
Path("unity-plant-sprite-object-correlation-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"plant_count":report["plant_count"],"plants_with_sprite_objects":report["plants_with_sprite_objects"],
                  "total_sprite_candidates":report["total_sprite_candidates"],"report":"unity-plant-sprite-object-correlation-report.json"},ensure_ascii=False,indent=2))
