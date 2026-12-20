#!/usr/bin/env python3
"""Correlate NewPVZ PlantType enum names with exported Unity model, sprite and prefab asset paths."""
import json, re
from pathlib import Path

catalog = json.loads(Path("il2cpp-plant-runtime-catalog-report.json").read_text(encoding="utf-8"))
content = json.loads(Path("unity-content-report.json").read_text(encoding="utf-8"))
glb = json.loads(Path("unity-glb-structure-report.json").read_text(encoding="utf-8"))
raw = json.loads(Path("unity-raw-object-index-report.json").read_text(encoding="utf-8"))
atlas = json.loads(Path("unity-sprite-atlas-map-report.json").read_text(encoding="utf-8"))
links = json.loads(Path("unity-object-link-report.json").read_text(encoding="utf-8"))

# Explicit bilingual aliases for the base and well-known fusion plants; all other IDs retain enum-derived terms.
aliases = {
 "Peashooter":["豌豆射手","peashooter","pea shooter"],
 "Sunflower":["向日葵","sunflower"],
 "CherryBomb":["樱桃炸弹","cherry bomb"],
 "Wallnut":["坚果墙","wallnut","wall nut"],
 "PotatoMine":["土豆雷","potato mine"],
 "Chomper":["大嘴花","chomper"],
 "PeaSunFlower":["豌豆向日葵","pea sunflower"],
 "TwinSunflower":["双子向日葵","twin sunflower"],
 "CherryShooter":["樱桃射手","cherry shooter"],
 "PeaNut":["豌豆坚果","pea nut"],
 "PeaMine":["豌豆土豆雷","pea mine"],
 "PeaChomper":["豌豆大嘴花","pea chomper"],
 "SunBomb":["阳光炸弹","sun bomb"],
 "SunNut":["阳光坚果","sun nut"],
 "SunMine":["阳光土豆雷","sun mine"],
 "SunChomper":["阳光大嘴花","sun chomper"],
 "CherryNut":["樱桃坚果","cherry nut"],
 "CherryMine":["樱桃土豆雷","cherry mine"],
 "CherryChomper":["樱桃大嘴花","cherry chomper"],
 "PotatoNut":["土豆坚果","potato nut"],
 "NutChomper":["坚果大嘴花","nut chomper"],
 "PotatoChomper":["土豆大嘴花","potato chomper"],
 "SuperGatling":["超级机枪射手","super gatling"],
 "SuperChomper":["超级大嘴花","super chomper"],
 "Repeater":["双发射手","repeater"],
 "GatlingPea":["机枪射手","gatling pea"],
 "Tallnut":["高坚果","tallnut","tall nut"],
 "LoonNut":["气球坚果","loon nut"],
 "LoonNut_explode":["气球坚果爆炸","loon nut explode"],
}
def norm(s):
 return re.sub(r"[^a-z0-9\u4e00-\u9fff]+","",str(s).lower())
def terms_for(name):
 vals = aliases.get(name, [])
 spaced = re.sub(r"([a-z])([A-Z])",r"\1 \2",name).replace("_"," ")
 vals += [name, spaced]
 # avoid ultra-short tokens yielding noisy matches
 return list(dict.fromkeys(norm(v) for v in vals if len(norm(v)) >= 4))

assets=[]
for obj in content.get("named_objects",[]):
 path=obj.get("file",""); name=obj.get("name","")
 if path: assets.append({"path":path,"name":name,"kind":"exported_named_object"})
for model in glb.get("model_examples",[]):
 path=model.get("file",""); name=Path(path).stem
 if path: assets.append({"path":path,"name":name,"kind":"glb_model"})
for obj in raw.get("target_objects",[]):
 typ=obj.get("type",""); name=obj.get("top_level_fields",{}).get("m_Name","")
 if name and typ in ("GameObject","Transform","Mesh","Sprite","Texture2D","AnimationClip","AnimatorController"):
  assets.append({"path":obj.get("assets_file","")+"#"+str(obj.get("path_id","")),"name":name,"kind":typ})
for comp in atlas.get("reanim_sprite_components",[]):
 name=comp.get("sprite_name") or comp.get("name") or ""
 if name: assets.append({"path":str(comp.get("source","reanim_sprite_component")),"name":name,"kind":"reanim_sprite"})
for edge in links.get("edges",[]):
 for p in edge.get("asset_paths",[]):
  assets.append({"path":p,"name":Path(p).stem,"kind":"config_link_asset"})
# deduplicate normalized name/path
seen=set(); unique=[]
for a in assets:
 k=(norm(a["name"]),a["path"],a["kind"])
 if k not in seen: seen.add(k); unique.append(a)
results=[]
for item in catalog["plant_type_enum"]["values"]:
 name=item["name"]; terms=terms_for(name); candidates=[]
 for a in unique:
  hay=norm(a["name"]+" "+a["path"])
  hits=[t for t in terms if t and t in hay]
  if hits:
   score=max(len(t) for t in hits)
   # explicit Chinese alias matches are more discriminative than enum fragments
   if any(any("\u4e00" <= ch <= "\u9fff" for ch in t) for t in hits): score+=100
   candidates.append({**a,"score":score,"matched_terms":hits})
 # Label candidate evidence by path context, and raise dedicated plant preview entries above incidental name hits.
 for candidate in candidates:
  path_norm=norm(candidate["path"])
  name_norm=norm(candidate["name"])
  enum_norm=norm(name)
  if "/gameentity/plant/_previews/" in candidate["path"].lower() and name_norm == enum_norm:
   candidate["evidence_class"]="exact_plant_preview"
   candidate["score"]+=1000
  elif "/gameentity/plant/" in candidate["path"].lower() and name_norm == enum_norm:
   candidate["evidence_class"]="exact_plant_asset"
   candidate["score"]+=300
  elif name_norm == enum_norm:
   candidate["evidence_class"]="exact_name"
   candidate["score"]+=100
  elif "/gameentity/plant/" in candidate["path"].lower():
   candidate["evidence_class"]="plant_directory_match"
   candidate["score"]+=30
  else:
   candidate["evidence_class"]="incidental_match"
  # Penalize common unrelated asset locations (sound, bullets, UI and generic textures).
  if any(part in candidate["path"].lower() for part in ("/audio/","/bullet/","/ui/","/effects/")):
   candidate["score"]-=150
 candidates.sort(key=lambda x:(-x["score"],x["kind"],x["path"]))
 kind_counts=dict(sorted(__import__("collections").Counter(x["kind"] for x in candidates).items()))
 visual_kinds={"glb_model","GameObject","Mesh","AnimationClip","AnimatorController","exported_named_object"}
 preferred=[x for x in candidates if x["kind"] in visual_kinds and x["evidence_class"]!="incidental_match"]
 preview=[x for x in candidates if x["evidence_class"]=="exact_plant_preview"]
 results.append({"plant_type":name,"id":item["value"],"aliases":aliases.get(name,[]),
                 "candidate_count":len(candidates),"candidate_kind_counts":kind_counts,
                 "exact_preview_count":len(preview),"exact_preview_candidates":preview[:10],
                 "preferred_candidate_count":len(preferred),
                 "preferred_asset_candidates":preferred[:20],
                 "asset_candidates":candidates[:30]})
report={"source_enum_type_def_index":catalog["plant_type_enum"]["type_def_index"],
 "plant_count":len(results),"asset_index_count":len(unique),"plants":results,
 "limitations":["Candidates are lexical path/name correlations, not proof of runtime binding.",
 "Unity export may omit or rename runtime-generated objects; scores are heuristic.",
 "Prefab references and animation-controller links require validation in a reconstructed Unity project."]}
Path("unity-plant-asset-correlation-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"plant_count":len(results),"asset_index_count":len(unique),
 "matched_plants":sum(bool(x["asset_candidates"]) for x in results),
 "plants_with_preferred_candidates":sum(bool(x["preferred_asset_candidates"]) for x in results),\n "plants_with_exact_previews":sum(bool(x["exact_preview_candidates"]) for x in results),\n "exact_preview_total":sum(x["exact_preview_count"] for x in results),
 "aggregate_candidate_kinds":dict(sorted(__import__("collections").Counter(k for x in results for k in x["candidate_kind_counts"]).items())),
 "top_candidates":[{"plant":x["plant_type"],"id":x["id"],"matches":x["candidate_count"],"best":x["asset_candidates"][:3]} for x in results[:12]],
 "report":"unity-plant-asset-correlation-report.json"},ensure_ascii=False,indent=2))
