#!/usr/bin/env python3
"""Validate exported Sprite PNG candidates against SpriteAtlas render rectangles."""
from collections import Counter
from pathlib import Path
import json, struct

ROOT=Path("work/primary-export")
ATLAS_REPORT=Path("unity-sprite-atlas-map-report.json")
OBJECT_INDEX_REPORT=Path("unity-raw-object-index-report.json")
OUT=Path("unity-sprite-texture-validation-report.json")

def png_info(path):
    try:
        with path.open("rb") as f:
            h=f.read(29)
        if len(h)<26 or h[:8]!=b"\x89PNG\r\n\x1a\n" or h[12:16]!=b"IHDR":
            return None
        w,hg=struct.unpack(">II",h[16:24])
        return {"width":w,"height":hg,"bit_depth":h[24],"color_type":h[25]}
    except Exception:
        return None

if not ATLAS_REPORT.exists():
    raise SystemExit("Missing unity-sprite-atlas-map-report.json")
report=json.loads(ATLAS_REPORT.read_text(encoding="utf-8"))
# Resolve SpriteAtlas texture PPtrs against the raw Unity object index; PNG name/size
# matching remains heuristic and is kept separate from this object-identity check.
texture_object_index={}
if OBJECT_INDEX_REPORT.exists():
    object_report=json.loads(OBJECT_INDEX_REPORT.read_text(encoding="utf-8"))
    for obj in object_report.get("target_objects",[]):
        if obj.get("type")=="Texture2D":
            texture_object_index[(obj.get("assets_file"),str(obj.get("path_id")))]=obj
stats=Counter()
texture_ref_status_counts=Counter()
rows=[]
stream_range_status_counts=Counter()
stream_path_stats={}
for atlas in report.get("atlas_reports",[]):
    for sprite in atlas.get("sprite_entries",[]):
        rect=sprite.get("texture_rect") or {}
        texture_ref=sprite.get("texture_ref") or {}
        texture_collection=texture_ref.get("m_Collection")
        texture_path_id=str(texture_ref.get("m_PathID","0"))
        texture_object=texture_object_index.get((texture_collection,texture_path_id))
        if texture_path_id=="0": texture_object_status="null_reference"
        elif texture_object: texture_object_status="resolved_texture2d_object"
        elif not OBJECT_INDEX_REPORT.exists(): texture_object_status="object_index_unavailable"
        else: texture_object_status="unresolved_texture2d_object"
        texture_ref_status_counts[texture_object_status]+=1
        rw=rect.get("m_Width"); rh=rect.get("m_Height")
        try: rwf=float(rw); rhf=float(rh)
        except (TypeError,ValueError): rwf=rhf=None
        alpha_ref=sprite.get("alpha_texture_ref") or {}
        alpha_path_id=str(alpha_ref.get("m_PathID","0"))
        alpha_collection=alpha_ref.get("m_Collection")
        alpha_texture_object=texture_object_index.get((alpha_collection,alpha_path_id))
        alpha_texture_fields=(alpha_texture_object or {}).get("top_level_fields",{})
        alpha_texture_summary=None
        if alpha_texture_object:
            alpha_texture_summary={"type":alpha_texture_object.get("type"),
              "assets_file":alpha_texture_object.get("assets_file"),"path_id":alpha_texture_object.get("path_id"),
              "name":alpha_texture_fields.get("m_Name"),"width":alpha_texture_fields.get("m_Width"),
              "height":alpha_texture_fields.get("m_Height"),"texture_format":alpha_texture_fields.get("m_TextureFormat"),
              "complete_image_size":alpha_texture_fields.get("m_CompleteImageSize"),
              "stream_data":alpha_texture_fields.get("m_StreamData")}
        texture_fields=(texture_object or {}).get("top_level_fields",{})
        texture_width=texture_fields.get("m_Width")
        texture_height=texture_fields.get("m_Height")
        texture_rect_fits=None
        if rwf is not None and rhf is not None and texture_width is not None and texture_height is not None:
            x=float(rect.get("m_X",0)); y=float(rect.get("m_Y",0))
            texture_rect_fits=(x>=0 and y>=0 and x+rwf<=float(texture_width)+1 and y+rhf<=float(texture_height)+1)
        texture_object_summary=None
        if texture_object:
            texture_object_summary={"type":texture_object.get("type"),
              "assets_file":texture_object.get("assets_file"),"path_id":texture_object.get("path_id"),
              "name":texture_fields.get("m_Name"),"width":texture_width,"height":texture_height,
              "texture_format":texture_fields.get("m_TextureFormat"),
              "complete_image_size":texture_fields.get("m_CompleteImageSize"),
              "stream_data":texture_fields.get("m_StreamData")}
        candidates=[]
        for rel in sprite.get("png_candidates",[]):
            p=ROOT/rel
            info=png_info(p)
            if not info: continue
            exact=False
            if rwf is not None and rhf is not None:
                exact=round(rwf)==info["width"] and round(rhf)==info["height"]
            # A candidate is atlas-sized only if the rectangle fits inside it.
            fits=False
            if rwf is not None and rhf is not None:
                x=float(rect.get("m_X",0)); y=float(rect.get("m_Y",0))
                fits=(x>=0 and y>=0 and x+rwf<=info["width"]+1 and y+rhf<=info["height"]+1)
            classification=("same_dimensions_as_sprite_rect" if exact else
                            "rect_fits_inside_candidate" if fits else
                            "dimensions_do_not_validate_rect")
            stats[classification]+=1
            # Report remaining margins around the rectangle, which helps distinguish
            # a plausible atlas sheet from a coincidental dimension match.
            margins=None
            if rwf is not None and rhf is not None:
                x=float(rect.get("m_X",0)); y=float(rect.get("m_Y",0))
                margins={"left":round(x,4),"bottom":round(y,4),
                         "right":round(info["width"]-(x+rwf),4),
                         "top":round(info["height"]-(y+rhf),4)}
            candidates.append({"file":rel,**info,"classification":classification,
                               "rect_bounds_valid":fits,"edge_margins_px":margins})
        stream_data=(texture_fields.get("m_StreamData") or {})
        stream_offset=stream_data.get("offset")
        stream_size=stream_data.get("size")
        stream_path=stream_data.get("path")
        stream_range_valid=None
        stream_range_end=None
        try:
            if stream_offset is not None and stream_size is not None:
                stream_offset=int(stream_offset); stream_size=int(stream_size)
                stream_range_valid=(stream_offset>=0 and stream_size>=0)
                stream_range_end=stream_offset+stream_size
                key=stream_path or "<no_path>"
                if key not in stream_path_stats:
                    stream_path_stats[key]={"count":0,"max_end":0,"total_declared_size":0}
                stream_path_stats[key]["count"]+=1
                stream_path_stats[key]["max_end"]=max(stream_path_stats[key]["max_end"],stream_range_end)
                stream_path_stats[key]["total_declared_size"]+=stream_size
                stream_range_status_counts[str(stream_range_valid)]+=1
            else:
                stream_range_status_counts["missing_offset_or_size"]+=1
        except (TypeError,ValueError):
            stream_range_status_counts["invalid_offset_or_size"]+=1
        rows.append({"atlas":atlas.get("file"),"sprite_name":sprite.get("sprite_name"),
          "texture_ref":sprite.get("texture_ref"),"texture_object":texture_object_summary,
          "alpha_texture_ref":alpha_ref,"alpha_texture_object":alpha_texture_summary,
          "texture_rect":rect,"texture_rect_fits_referenced_texture":texture_rect_fits,
          "stream_range":{"path":stream_path,"offset":stream_offset,"size":stream_size,
                          "end_offset_exclusive":stream_range_end,"range_metadata_valid":stream_range_valid},
          "candidate_count":len(candidates),"png_candidates":candidates})
# Also summarize PNG dimensions grouped by exported folder to expose likely atlas sheets.
folder_dims=Counter()
for p in ROOT.rglob("*.png"):
    info=png_info(p)
    if info:
        folder=str(p.parent.relative_to(ROOT)).replace("\\","/")
        folder_dims[(folder,info["width"],info["height"])]+=1
largest=sorted(({"folder":k[0],"width":k[1],"height":k[2],"count":v}
                for k,v in folder_dims.items()),key=lambda x:x["count"],reverse=True)[:100]
atlas_stats=Counter()
valid_sprite_count=0
multi_candidate_sprite_count=0
valid_candidate_sprite_counts=Counter()
resolution_groups=Counter()
for row in rows:
    candidates=row.get("png_candidates",[])
    valid_candidates=sum(1 for candidate in candidates if candidate.get("rect_bounds_valid"))
    atlas_stats[row.get("atlas") or "<unknown>"] += valid_candidates
    valid_candidate_sprite_counts[valid_candidates] += 1
    valid_sprite_count += valid_candidates > 0
    multi_candidate_sprite_count += len(candidates) > 1
    exact_dim_candidates=sum(1 for candidate in candidates
        if candidate.get("classification")=="same_dimensions_as_sprite_rect")
    rect_fit_candidates=sum(1 for candidate in candidates
        if candidate.get("classification")=="rect_fits_inside_candidate")
    if not candidates:
        group="no_png_candidate"
    elif exact_dim_candidates==1 and rect_fit_candidates==0 and len(candidates)==1:
        group="single_standalone_dimension_match"
    elif rect_fit_candidates==1 and exact_dim_candidates==0 and len(candidates)==1:
        group="single_atlas_geometry_match"
    elif exact_dim_candidates>1 or rect_fit_candidates>1 or len(candidates)>1:
        group="ambiguous_multiple_candidates"
    else:
        group="candidate_without_geometry_match"
    resolution_groups[group]+=1
texture_rect_fit_counts=Counter(str(row.get("texture_rect_fits_referenced_texture")) for row in rows)
# Deduplicate per-Sprite records into the actual Texture2D object inventory.
unique_texture_objects={}
unique_stream_ranges={}
for row in rows:
    obj=row.get("texture_object") or {}
    ref=row.get("texture_ref") or {}
    object_key=(ref.get("m_Collection"),str(ref.get("m_PathID","0")))
    if object_key[1]!="0" and obj:
        unique_texture_objects[object_key]={
          "assets_file":obj.get("assets_file"),"path_id":obj.get("path_id"),
          "name":obj.get("name"),"width":obj.get("width"),"height":obj.get("height"),
          "texture_format":obj.get("texture_format"),"complete_image_size":obj.get("complete_image_size"),
          "stream_data":obj.get("stream_data")}
    sr=row.get("stream_range") or {}
    if sr.get("path") and sr.get("offset") is not None and sr.get("size") is not None:
        range_key=(sr["path"],int(sr["offset"]),int(sr["size"]))
        unique_stream_ranges[range_key]=True
unique_texture_format_counts=Counter(str(v.get("texture_format")) for v in unique_texture_objects.values())
unique_stream_path_stats={}
for path,offset,size in unique_stream_ranges:
    entry=unique_stream_path_stats.setdefault(path,{"unique_range_count":0,"total_unique_declared_size":0,"max_end":0})
    entry["unique_range_count"]+=1
    entry["total_unique_declared_size"]+=size
    entry["max_end"]=max(entry["max_end"],offset+size)
out={"sprite_entry_count":len(rows),"candidate_classification_counts":dict(stats),
     "texture_ref_object_resolution_counts":dict(texture_ref_status_counts),
     "referenced_texture_rect_fit_counts":dict(texture_rect_fit_counts),
     "stream_range_status_counts":dict(stream_range_status_counts),
     "stream_path_range_summaries":stream_path_stats,
     "unique_texture_object_count":len(unique_texture_objects),
     "unique_texture_format_counts":dict(unique_texture_format_counts),
     "unique_stream_range_count":len(unique_stream_ranges),
     "unique_stream_path_range_summaries":unique_stream_path_stats,
     "unique_texture_objects":list(unique_texture_objects.values()),
     "candidate_resolution_groups":dict(resolution_groups),
     "candidate_entry_count":sum(len(row.get("png_candidates",[])) for row in rows),
     "sprites_with_candidates_count":sum(bool(row.get("png_candidates")) for row in rows),
     "sprites_with_multiple_candidates_count":multi_candidate_sprite_count,
     "sprites_with_at_least_one_valid_rect_candidate_count":valid_sprite_count,
     "valid_rect_candidate_count":sum(atlas_stats.values()),
     "valid_rect_candidate_counts_per_sprite":dict(valid_candidate_sprite_counts),
     "atlas_valid_rect_candidate_counts":dict(atlas_stats),
     "atlas_sprite_validation":rows,"common_png_dimension_groups":largest,
     "limitations":["PNG filename matches are candidates, not proof of the referenced Texture2D.",
       "A matching sprite-rectangle size suggests an already-exported standalone sprite, not the original atlas texture.",
       "A rectangle fitting a PNG is only a geometric check; texture PathID resolution is still required.",
       "No image is cropped unless the source texture object is identified unambiguously."]}
OUT.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"sprite_entries":len(rows),"candidate_classification_counts":dict(stats),
 "common_png_dimension_groups":largest[:20],"report":str(OUT)},ensure_ascii=False,indent=2))
