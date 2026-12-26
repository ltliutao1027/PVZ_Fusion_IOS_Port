#!/usr/bin/env python3
"""Map Unity SpriteAtlas entries to render data, texture refs and exported PNGs."""
from collections import Counter, defaultdict
from pathlib import Path
import json, struct

ROOT=Path("work/primary-export")
OUT=Path("unity-sprite-atlas-map-report.json")
RAW_INDEX=Path("unity-raw-object-index-report.json")
raw_index=json.loads(RAW_INDEX.read_text(encoding="utf-8")) if RAW_INDEX.exists() else {"target_objects": []}
atlas_object_by_name={}
sprite_object_by_ref={}
for obj in raw_index.get("target_objects", []):
    collection=str(obj.get("assets_file") or "").replace("\\\\","/")
    if obj.get("type") == "SpriteAtlas":
        fields=obj.get("top_level_fields", {})
        name=fields.get("m_Name")
        if name:
            atlas_object_by_name[(collection.lower(), str(name).casefold())] = {"m_Collection": obj.get("assets_file"), "m_PathID": obj.get("path_id")}
    elif obj.get("type") == "Sprite":
        sprite_object_by_ref[(collection.lower(), str(obj.get("path_id")))] = obj

def sprite_render_data_key(sprite):
    identity=sprite.get("sprite_serialized_identity", {}) if isinstance(sprite,dict) else {}
    key=identity.get("m_RenderDataKey")
    if not isinstance(key,list) or len(key)!=2 or not isinstance(key[0],dict):
        return None
    guid=key[0]
    names=("data_0_","data_1_","data_2_","data_3_")
    if not all(name in guid for name in names):
        return None
    return {"m_Data_0_":guid["data_0_"],"m_Data_1_":guid["data_1_"],
            "m_Data_2_":guid["data_2_"],"m_Data_3_":guid["data_3_"],
            "Value":key[1]}

def render_data_key_tuple(entry_key):
    if not isinstance(entry_key,dict) or not isinstance(entry_key.get("Key"),dict):
        return None
    guid=entry_key["Key"]
    names=("m_Data_0_","m_Data_1_","m_Data_2_","m_Data_3_")
    if not all(name in guid for name in names) or "Value" not in entry_key:
        return None
    return tuple(guid[name] for name in names)+(entry_key["Value"],)

def sprite_key_tuple(identity_key):
    if not isinstance(identity_key,dict):
        return None
    names=("m_Data_0_","m_Data_1_","m_Data_2_","m_Data_3_")
    if not all(name in identity_key for name in names) or "Value" not in identity_key:
        return None
    return tuple(identity_key[name] for name in names)+(identity_key["Value"],)

MAX_JSON=32*1024*1024

def rel(p): return str(p.relative_to(ROOT)).replace("\\","/")
def ref(v):
    if not isinstance(v,dict): return None
    return {k:v[k] for k in ("m_Collection","m_PathID","m_FileID","m_Guid") if k in v and isinstance(v[k],(str,int,float,bool))} or None
def rect(v):
    if not isinstance(v,dict): return None
    ks=("m_X","m_Y","m_Width","m_Height")
    return {k:v[k] for k in ks} if all(k in v for k in ks) else None
def load(p):
    try:
        if p.stat().st_size>MAX_JSON: return None
        d=json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d,dict) else None
    except Exception: return None
def png_size(p):
    try:
        b=p.read_bytes()[:24]
        if len(b)>=24 and b[:8]==b"\x89PNG\r\n\x1a\n" and b[12:16]==b"IHDR":
            return {"width":struct.unpack(">I",b[16:20])[0],"height":struct.unpack(">I",b[20:24])[0]}
    except Exception: pass
    return None

files=[p for p in ROOT.rglob("*") if p.is_file()] if ROOT.exists() else []
jsons=[p for p in files if p.suffix.lower()==".json"]
pngs=[p for p in files if p.suffix.lower()==".png"]
by_stem=defaultdict(list)
for p in files: by_stem[p.stem.casefold()].append(p)
atlas=[]; components=[]; parsed=0
for p in jsons:
    d=load(p)
    if d is None: continue
    parsed+=1; path=rel(p); low=("/"+path.casefold())
    if "m_PackedSpriteNamesToIndex" in d or ("m_RenderDataMap" in d and "atlas" in low):
        atlas.append((p,d))
    if "/reanim/plant/" in low and "m_RD" in d:
        components.append((p,d))

atlas_reports=[]; component_reports=[]
tex_counts=Counter(); alpha_counts=Counter()
match_one=match_multi=match_none=0
for p,d in atlas:
    names=d.get("m_PackedSpriteNamesToIndex"); packed=d.get("m_PackedSprites"); rdm=d.get("m_RenderDataMap")
    names=names if isinstance(names,list) else []
    packed=packed if isinstance(packed,list) else []
    rdm=rdm if isinstance(rdm,list) else []
    # SpriteAtlas.m_RenderDataMap is a key/value map, not a positional
    # companion array to m_PackedSpriteNamesToIndex/m_PackedSprites. Resolve
    # each packed Sprite through its complete m_RenderDataKey instead.
    render_data_by_key={}
    duplicate_render_keys=set()
    for render_index, render_entry in enumerate(rdm):
        if not isinstance(render_entry,dict):
            continue
        render_key=render_data_key_tuple(render_entry.get("Key"))
        if render_key is None:
            continue
        if render_key in render_data_by_key:
            duplicate_render_keys.add(render_key)
        else:
            render_data_by_key[render_key]=(render_index,render_entry)
    rows=[]
    for i,n in enumerate(names):
        n=n if isinstance(n,str) else str(n)
        pe=packed[i] if i<len(packed) else None
        packed_ref=ref(pe)
        packed_obj=None
        packed_identity_key=None
        exact_key_match=None
        if packed_ref and packed_ref.get("m_Collection") is not None and packed_ref.get("m_PathID") is not None:
            packed_obj=sprite_object_by_ref.get((str(packed_ref["m_Collection"]).replace("\\\\","/").lower(),str(packed_ref["m_PathID"])))
            packed_identity_key=sprite_render_data_key(packed_obj) if packed_obj else None
            target_key=sprite_key_tuple(packed_identity_key)
            if target_key is not None:
                exact_key_match=(target_key in render_data_by_key and target_key not in duplicate_render_keys)
        entry_index=None
        entry={}
        if exact_key_match is True:
            entry_index,entry=render_data_by_key[sprite_key_tuple(packed_identity_key)]
        value=entry.get("Value") if isinstance(entry.get("Value"),dict) else {}
        t=ref(value.get("m_Texture")); a=ref(value.get("m_AlphaTexture"))
        if t: tex_counts[(str(t.get("m_Collection")),str(t.get("m_PathID")))]+=1
        if a: alpha_counts[(str(a.get("m_Collection")),str(a.get("m_PathID")))]+=1
        matches=by_stem.get(n.casefold(),[])
        png_candidates=[rel(x) for x in matches if x.suffix.lower()==".png"]
        json_candidates=[rel(x) for x in matches if x.suffix.lower()==".json" and x!=p]
        if len(png_candidates)==1: match_one+=1
        elif len(png_candidates)>1: match_multi+=1
        else: match_none+=1
        rows.append({
            "index":i,"sprite_name":n,"packed_sprite_entry":packed_ref,
            "packed_sprite_render_data_key":packed_identity_key,
            "packed_sprite_render_data_key_exact_match":exact_key_match,
            "packed_sprite_mesh": (packed_obj.get("sprite_mesh") if packed_obj and exact_key_match is True else None),
            "packed_sprite_mesh_mapping_status": ("exact_key_match" if exact_key_match is True else
                "duplicate_full_key" if sprite_key_tuple(packed_identity_key) in duplicate_render_keys else
                "full_key_not_found" if exact_key_match is False else "sprite_key_unavailable"),
            "render_map_key":entry.get("Key"),"render_map_value":entry.get("Value"),
            "render_map_original_index":entry_index,
            "render_map_lookup_status":("exact_full_key_match" if exact_key_match is True else
                "duplicate_full_key" if sprite_key_tuple(packed_identity_key) in duplicate_render_keys else
                "full_key_not_found" if exact_key_match is False else "sprite_key_unavailable"),
            "texture_ref":t,"alpha_texture_ref":a,"settings_raw":value.get("m_SettingsRaw", value.get("settingsRaw")),
            "texture_rect":rect(value.get("m_TextureRect")),
            "texture_rect_offset":value.get("m_TextureRectOffset"),
            "atlas_rect_offset":value.get("m_AtlasRectOffset"),"uv_transform":value.get("m_UvTransform"),
            "png_candidates":png_candidates[:10],"same_stem_json_candidates":json_candidates[:10],
            "mapping_basis":"packed Sprite m_RenderDataKey full-key lookup" if exact_key_match is True else
                            "render data omitted because full key could not be verified"
        })
    atlas_name=d.get("m_Name")
    atlas_object_ref=atlas_object_by_name.get(("resources.assets", str(atlas_name or "").casefold()))
    atlas_reports.append({"file":rel(p),"name":atlas_name,"atlas_object_ref":atlas_object_ref,"sprite_name_count":len(names),
      "packed_sprite_count":len(packed),"render_data_count":len(rdm),
      "array_lengths_equal":len(names)==len(packed)==len(rdm),
      "master_atlas_ref":ref(d.get("m_MasterAtlas")),"sprite_entries":rows})

for p,d in components:
    rd=d.get("m_RD") if isinstance(d.get("m_RD"),dict) else {}
    n=d.get("m_Name") if isinstance(d.get("m_Name"),str) else p.stem
    t=ref(rd.get("m_Texture")); a=ref(rd.get("m_AlphaTexture"))
    if t: tex_counts[(str(t.get("m_Collection")),str(t.get("m_PathID")))]+=1
    if a: alpha_counts[(str(a.get("m_Collection")),str(a.get("m_PathID")))]+=1
    matches=by_stem.get(n.casefold(),[])
    component_reports.append({"file":rel(p),"sprite_name":n,"sprite_id":d.get("m_SpriteID"),
      "atlas_name":d.get("m_AtlasName"),"sprite_atlas_ref":ref(d.get("m_SpriteAtlas")),
      "texture_ref":t,"alpha_texture_ref":a,"texture_rect":rect(rd.get("m_TextureRect")),
      "texture_rect_offset":rd.get("m_TextureRectOffset"),"atlas_rect_offset":rd.get("m_AtlasRectOffset"),
      "uv_transform":rd.get("m_UvTransform"),
      "png_candidates":[rel(x) for x in matches if x.suffix.lower()==".png"][:10],
      "same_stem_json_candidates":[rel(x) for x in matches if x.suffix.lower()==".json" and x!=p][:10]})

png_dims=[]
for p in pngs:
    if "/reanim/" in ("/"+rel(p).casefold()):
        s=png_size(p)
        if s and len(png_dims)<300: png_dims.append({"file":rel(p),**s})
report={"export_file_count":len(files),"json_file_count":len(jsons),"json_parsed_count":parsed,
 "png_file_count":len(pngs),"atlas_count":len(atlas_reports),"atlas_reports":atlas_reports,
 "reanim_sprite_component_count":len(component_reports),"reanim_sprite_components":component_reports,
 "texture_reference_counts":[{"collection":k[0],"path_id":k[1],"count":v} for k,v in tex_counts.most_common(300)],
 "alpha_texture_reference_counts":[{"collection":k[0],"path_id":k[1],"count":v} for k,v in alpha_counts.most_common(100)],
 "atlas_sprite_png_match_counts":{"exactly_one_png_candidate":match_one,"multiple_png_candidates":match_multi,"no_png_candidate":match_none},
 "reanim_png_dimension_samples":png_dims,
 "notes":[
  "SpriteAtlas RenderData entries are resolved by the complete Sprite m_RenderDataKey (GUID plus Value), not by array position.",
  "m_Collection and m_PathID are preserved as exported; zero or unresolved IDs are not resolved object links.",
  "Atlas object references are joined by exact SpriteAtlas m_Name plus serialized object type and collection; they enable Sprite.m_SpriteAtlas PPtr correlation.",
  "Same-stem PNG/JSON matches are filename candidates, not proof of runtime references.",
  "TextureRect coordinates are atlas regions, not animation timing data."
 ]}
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"export_files":len(files),"json_parsed":parsed,"png_files":len(pngs),
 "atlas_count":len(atlas_reports),"atlas_lengths":[{"file":x["file"],"names":x["sprite_name_count"],
 "packed":x["packed_sprite_count"],"render_data":x["render_data_count"],"equal":x["array_lengths_equal"]} for x in atlas_reports],
 "reanim_sprite_components":len(component_reports),"texture_refs":len(tex_counts),
 "png_matches":{"one":match_one,"multiple":match_multi,"none":match_none},"report":str(OUT)},ensure_ascii=False,indent=2))
