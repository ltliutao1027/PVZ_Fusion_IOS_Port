#!/usr/bin/env python3
"""Extract raw image_data bytes for Texture2D objects referenced by SpriteAtlas Sprites."""
from collections import Counter
from pathlib import Path
import hashlib, json, re
from unity_texture_stream_ranges import classify_stream_range

INPUT=Path("work/unity-input/data.unity3d")
REPORT=Path("unity-sprite-texture-validation-report.json")
DIRECT_REPORT=Path("unity-animation-direct-sprite-texture-report.json")
OUT=Path("work/texture2d-raw")
OUT_REPORT=Path("unity-texture2d-raw-extraction-report.json")
if not INPUT.is_file(): raise SystemExit(f"Missing Unity bundle: {INPUT}")
if not REPORT.is_file(): raise SystemExit(f"Missing inventory report: {REPORT}")
validation=json.loads(REPORT.read_text(encoding="utf-8"))
wanted={}
wanted_roles=Counter()
for row in validation.get("atlas_sprite_validation",[]):
    for role, field in (("color","texture_object"),("alpha","alpha_texture_object")):
        obj=row.get(field) or {}
        if obj:
            object_key=(str(obj.get("assets_file")),str(obj.get("path_id")))
            wanted[object_key]=obj
            wanted_roles[role]+=1
# Include direct Sprite texture refs on the later workflow pass.
if DIRECT_REPORT.is_file():
    direct=json.loads(DIRECT_REPORT.read_text(encoding="utf-8"))
    for row in direct.get("direct_sprite_records", []):
        if row.get("status") != "direct_texture_resolved":
            continue
        obj=row.get("texture_ref") or {}
        if not obj.get("assets_file") or obj.get("path_id") in (None, "", "0"):
            continue
        key=(str(obj["assets_file"]),str(obj["path_id"]))
        wanted.setdefault(key,{"assets_file":key[0],"path_id":key[1],
            "name":row.get("texture_name"),"width":row.get("texture_width"),
            "height":row.get("texture_height")})
        wanted_roles["animation_direct"] += 1
# Include exact Texture2D PPtrs joined from unmatched animated Sprite objects.
UNMATCHED_REPORT=Path("unity-animation-unmatched-sprite-texture-map.json")
if UNMATCHED_REPORT.is_file():
    unmatched=json.loads(UNMATCHED_REPORT.read_text(encoding="utf-8"))
    for row in unmatched.get("sprite_records", []):
        obj=row.get("texture_ref") or {}
        if not obj.get("assets_file") or obj.get("path_id") in (None, "", "0"):
            continue
        key=(str(obj["assets_file"]),str(obj["path_id"]))
        wanted.setdefault(key,{"assets_file":key[0],"path_id":key[1],
            "name":obj.get("name"),"width":obj.get("width"),"height":obj.get("height")})
        wanted_roles["animation_unmatched_sprite"] += 1
if not wanted: raise SystemExit("No resolved Texture2D objects in SpriteAtlas or direct Sprite reports")
try: import UnityPy
except Exception as exc: raise SystemExit(f"UnityPy import failed: {exc}")
OUT.mkdir(parents=True,exist_ok=True)
env=UnityPy.load(str(INPUT))
disk_resource_inventory=[]
# Companion files are extracted beside data.unity3d, which is a file rather
# than a directory. Scan its parent tree (not INPUT.rglob, which is always empty).
for path in sorted(INPUT.parent.rglob("*")):
    if path.is_file() and path != INPUT and path.suffix.lower() in {".ress", ".resource"}:
        disk_resource_inventory.append({"path":str(path),
            "basename":path.name.lower(),"size_bytes":path.stat().st_size})
disk_by_basename={}
for item in disk_resource_inventory:
    disk_by_basename.setdefault(item["basename"],[]).append(item["path"])
# UnityPy.load(data.unity3d) loads the bundle itself, but does not automatically
# register every neighboring loose .ress/.resource file. Register unambiguous
# companions explicitly so ResourceReader.get_resource_data can resolve CAB names.
preloaded_resource_files=[]
for basename, paths in sorted(disk_by_basename.items()):
    if len(paths) != 1:
        preloaded_resource_files.append({"basename":basename,"paths":paths,
            "status":"skipped_ambiguous_basename"})
        continue
    try:
        loaded=env.load_file(paths[0],is_dependency=True)
        # ResourceReader expects an EndianBinaryReader (Position/read_bytes),
        # while UnityPy may classify a resource-looking file as SerializedFile.
        # In that case register its underlying reader as the CAB payload.
        if loaded is not None and hasattr(loaded,"reader") and hasattr(loaded.reader,"read_bytes"):
            env.register_cab(basename,loaded.reader)
        cab=env.get_cab(basename)
        cab_length=None
        if cab is not None:
            for attr in ("Length","length","Size","size"):
                try:
                    value=getattr(cab,attr)
                    if isinstance(value,(int,float)) and value>=0:
                        cab_length=int(value)
                        break
                except Exception:
                    pass
        preloaded_resource_files.append({"basename":basename,"path":paths[0],
            "loaded_class":type(loaded).__name__ if loaded is not None else None,
            "cab_registered":cab is not None,"cab_class":type(cab).__name__ if cab is not None else None,
            "cab_length_bytes":cab_length,
            "status":"loaded" if loaded is not None and cab is not None else
                ("loaded_not_registered" if loaded is not None else "not_loaded")})
    except Exception as exc:
        preloaded_resource_files.append({"basename":basename,"path":paths[0],
            "status":"load_error","error":f"{type(exc).__name__}: {str(exc)[:500]}"})
results=[]; statuses=Counter()
resource_reader_diagnostics=[]
environment_file_inventory=[]
environment_cab_inventory=[]
for cab_key, cab_obj in getattr(env, "cabs", {}).items():
    cab_info={"key":str(cab_key),"class":type(cab_obj).__name__}
    for attr in ("Length","length","Size","size"):
        try:
            val=getattr(cab_obj,attr)
            if isinstance(val,(int,float,str)): cab_info[attr]=val
        except Exception: pass
    environment_cab_inventory.append(cab_info)
for file_key, file_obj in getattr(env, "files", {}).items():
    key_text=str(file_key)
    file_info={"key":key_text,"class":type(file_obj).__name__}
    for attr in ("Length","length","Size","size","Position","position"):
        try:
            val=getattr(file_obj,attr)
            if isinstance(val,(int,float,str)): file_info[attr]=val
        except Exception: pass
    environment_file_inventory.append(file_info)
    if "ress" in key_text.lower() or "resource" in key_text.lower():
        info={"key":key_text,"class":type(file_obj).__name__}
        for attr in ("Length","length","Size","size","Position","position"):
            try:
                val=getattr(file_obj,attr)
                if isinstance(val,(int,float,str)): info[attr]=val
            except Exception: pass
        resource_reader_diagnostics.append(info)
for reader in env.objects:
    typ=getattr(getattr(reader,"type",None),"name",str(getattr(reader,"type","")))
    if typ!="Texture2D": continue
    af=str(getattr(getattr(reader,"assets_file",None),"name","<unknown>"))
    pid=str(getattr(reader,"path_id",""))
    key=(af,pid)
    if key not in wanted: continue
    meta=wanted[key]
    record={"assets_file":af,"path_id":pid,"name":meta.get("name"),"width":meta.get("width"),
      "height":meta.get("height"),"texture_format":meta.get("texture_format"),
      "complete_image_size":meta.get("complete_image_size"),"stream_data":meta.get("stream_data")}
    try:
        tex=reader.read()
        # Record the authoritative fields parsed from this exact Texture2D object,
        # rather than relying only on the SpriteAtlas inventory's abbreviated metadata.
        sd=getattr(tex,"m_StreamData",None)
        record.update({
            "parsed_width":getattr(tex,"m_Width",None),
            "parsed_height":getattr(tex,"m_Height",None),
            "parsed_texture_format":getattr(tex,"m_TextureFormat",None),
            "parsed_complete_image_size":getattr(tex,"m_CompleteImageSize",None),
            "parsed_image_data_bytes":len(getattr(tex,"image_data",b"") or b""),
            "parsed_stream_data":({"path":getattr(sd,"path",None),
                "offset":getattr(sd,"offset",None),"size":getattr(sd,"size",None)} if sd is not None else None),
            "texture_object_class":type(tex).__name__,
        })
        raw=bytes(tex.image_data or b"")
        resource_resolution={}
        # UnityPy's supported Texture2D API lazily resolves m_StreamData via
        # ResourceReader. Try it before our diagnostic/manual fallback path.
        if not raw and callable(getattr(tex,"get_image_data",None)):
            try:
                lazy_raw=bytes(tex.get_image_data() or b"")
                if lazy_raw:
                    raw=lazy_raw
                    resource_resolution={"method":"Texture2D.get_image_data",
                        "resolved_byte_count":len(raw),"status":"resolved_via_texture_api"}
            except Exception as lazy_exc:
                resource_resolution={"method":"Texture2D.get_image_data",
                    "status":"texture_api_error",
                    "error":f"{type(lazy_exc).__name__}: {str(lazy_exc)[:400]}"}
        if not raw and sd is not None and getattr(sd,"path",None) and int(getattr(sd,"size",0) or 0)>0:
            from UnityPy.helpers.ResourceReader import get_resource_data
            import ntpath
            stream_path=str(sd.path)
            basename=ntpath.basename(stream_path)
            stem,ext=ntpath.splitext(basename)
            possible_names=[basename,f"{stem}.resource",f"{stem}.assets.resS",f"{stem}.resS"]
            offset=int(sd.offset)
            requested=int(sd.size)
            matched_cab=None
            matched_name=None
            for candidate_name in possible_names:
                candidate_cab=env.get_cab(candidate_name)
                if candidate_cab is not None:
                    matched_cab=candidate_cab
                    matched_name=candidate_name
                    break
            def reader_length(candidate):
                for target in (candidate,getattr(candidate,"reader",None),getattr(candidate,"_reader",None)):
                    if target is None: continue
                    for attr in ("Length","length","Size","size"):
                        try:
                            value=getattr(target,attr)
                            if isinstance(value,(int,float)) and value>=0:
                                return int(value)
                        except Exception:
                            pass
                return None
            cab_length=reader_length(matched_cab) if matched_cab is not None else None
            range_status=classify_stream_range(offset,requested,cab_length)
            base_resolution={"method":"UnityPy ResourceReader.get_resource_data",
                "path":stream_path,"offset":offset,"requested_size":requested,
                "range_end":offset+requested,"matched_cab_name":matched_name,
                "matched_cab_class":type(matched_cab).__name__ if matched_cab is not None else None,
                "cab_length_bytes":cab_length,"range_status":range_status}
            try:
                if range_status in {"invalid_negative_offset","invalid_negative_size","zero_size","out_of_bounds"}:
                    raise ValueError(f"StreamData range rejected before read: {range_status}")
                raw=bytes(get_resource_data(sd.path, reader.assets_file, offset, requested))
                if len(raw)!=requested:
                    raise IOError(f"UnityPy resource reader returned {len(raw)} bytes; expected {requested}")
                resource_resolution={**base_resolution,"resolved_byte_count":len(raw),
                    "status":"resolved"}
            except Exception as resource_exc:
                # Independent fallback: if UnityPy's CAB lookup/reader fails, read
                # the exact StreamData range from a uniquely matched extracted APK
                # companion. This separates CAB-registration problems from bad
                # offsets and can recover valid payloads without guessing filenames.
                disk_candidate_paths=sorted(set(
                    candidate_path
                    for candidate_name in possible_names
                    for candidate_path in disk_by_basename.get(candidate_name.lower(),[])
                ))
                fallback_info={"candidate_disk_matches":disk_candidate_paths,
                    "candidate_disk_match_count":len(disk_candidate_paths)}
                if len(disk_candidate_paths)==1:
                    candidate_path=Path(disk_candidate_paths[0])
                    candidate_size=candidate_path.stat().st_size
                    range_valid=classify_stream_range(offset,requested,candidate_size)=="valid_range"
                    fallback_info.update({"direct_disk_path":str(candidate_path),
                        "direct_disk_file_size":candidate_size,
                        "direct_disk_range_valid":range_valid})
                    if range_valid:
                        with candidate_path.open("rb") as source:
                            source.seek(offset)
                            direct_raw=source.read(requested)
                        fallback_info["direct_disk_bytes_read"]=len(direct_raw)
                        if len(direct_raw)==requested:
                            raw=direct_raw
                            resource_resolution={**base_resolution,**fallback_info,
                                "status":"resolved_direct_disk_fallback",
                                "resolved_byte_count":len(raw),
                                "fallback_reason":f"{type(resource_exc).__name__}: {str(resource_exc)[:300]}"}
                        else:
                            fallback_info["direct_disk_status"]="short_read"
                elif len(disk_candidate_paths)>1:
                    fallback_info["direct_disk_status"]="skipped_ambiguous_basename"
                else:
                    fallback_info["direct_disk_status"]="no_matching_disk_companion"
                if not raw:
                    cab_keys=[str(k) for k in getattr(env,"cabs",{}).keys()]
                    normalized={ntpath.basename(k).lower():k for k in cab_keys}
                    matched=[normalized[name.lower()] for name in possible_names if name.lower() in normalized]
                    resource_resolution={**base_resolution,**fallback_info,
                        "resource_reader_candidate_names":possible_names,"candidate_cab_matches":matched,
                        "environment_cab_count":len(cab_keys),
                        "status":"error","error":f"{type(resource_exc).__name__}: {str(resource_exc)[:500]}"}
        if not raw and not resource_resolution:
            if sd is None:
                resource_resolution={"status":"no_stream_data_object","detail":"Texture2D m_StreamData is absent and image_data is empty"}
            elif not getattr(sd,"path",None):
                resource_resolution={"status":"empty_stream_path","detail":"m_StreamData exists but path is empty"}
            elif int(getattr(sd,"size",0) or 0)<=0:
                resource_resolution={"status":"zero_stream_size","path":str(getattr(sd,"path","")),"detail":"m_StreamData path exists but size is zero"}
            else:
                import ntpath
                stream_path=str(sd.path)
                basename=ntpath.basename(stream_path)
                stem,ext=ntpath.splitext(basename)
                possible_names=[basename,f"{stem}.resource",f"{stem}.assets.resS",f"{stem}.resS"]
                cab_keys=[str(k) for k in getattr(env,"cabs",{}).keys()]
                normalized={ntpath.basename(k).lower():k for k in cab_keys}
                matched=[normalized[name.lower()] for name in possible_names if name.lower() in normalized]
                resource_resolution={"status":"resource_lookup_not_attempted","path":stream_path,
                    "offset":int(getattr(sd,"offset",0) or 0),"requested_size":int(getattr(sd,"size",0) or 0),
                    "resource_reader_candidate_names":possible_names,"candidate_cab_matches":matched,
                    "environment_cab_count":len(cab_keys)}
        if resource_resolution.get("path"):
            import ntpath
            stream_basename=ntpath.basename(str(resource_resolution["path"])).lower()
            stem,ext=ntpath.splitext(stream_basename)
            lookup_names=[stream_basename,f"{stem}.resource",f"{stem}.assets.ress",f"{stem}.ress"]
            disk_matches=[]
            for lookup_name in lookup_names:
                disk_matches.extend(disk_by_basename.get(lookup_name.lower(),[]))
            resource_resolution["resource_reader_candidate_names"]=resource_resolution.get("resource_reader_candidate_names",lookup_names)
            resource_resolution["candidate_disk_matches"]=sorted(set(disk_matches))
            resource_resolution["candidate_disk_match_count"]=len(resource_resolution["candidate_disk_matches"])
            resource_resolution["disk_range_checks"]=[]
            for candidate_path in resource_resolution["candidate_disk_matches"]:
                candidate_size=Path(candidate_path).stat().st_size
                offset=int(resource_resolution.get("offset",getattr(sd,"offset",0)) or 0)
                requested=int(resource_resolution.get("requested_size",getattr(sd,"size",0)) or 0)
                disk_check={"path":candidate_path,"file_size":candidate_size,"offset":offset,
                    "requested_size":requested,"range_end":offset+requested,
                    "range_valid":offset>=0 and requested>=0 and offset+requested<=candidate_size}
                try:
                    candidate_cab=env.get_cab(Path(candidate_path).name)
                    candidate_length=getattr(candidate_cab,"Length",None) if candidate_cab is not None else None
                    if isinstance(candidate_length,(int,float)):
                        disk_check["registered_cab_length"]=int(candidate_length)
                        disk_check["cab_length_matches_file"]=(int(candidate_length)==candidate_size)
                        disk_check["cab_range_valid"]=offset>=0 and requested>=0 and offset+requested<=int(candidate_length)
                except Exception as length_exc:
                    disk_check["cab_length_error"]=f"{type(length_exc).__name__}: {str(length_exc)[:200]}"
                resource_resolution["disk_range_checks"].append(disk_check)

        record["resource_resolution"]=resource_resolution
        stream_size=getattr(sd,"size",None) if sd is not None else None
        record["actual_byte_count"]=len(raw)
        record["sha256"]=hashlib.sha256(raw).hexdigest()
        record["stream_size_matches"]=(len(raw)==int(stream_size)) if stream_size not in (None,0) else None
        cis=getattr(tex,"m_CompleteImageSize",None)
        record["complete_image_size_matches"]=(len(raw)==int(cis)) if cis not in (None,0) else None
        safe_af=re.sub(r"[^A-Za-z0-9_.-]+","_",af).strip("_") or "assets"
        safe_nm=re.sub(r"[^A-Za-z0-9_.-]+","_",str(meta.get("name") or "texture")).strip("_") or "texture"
        dst=OUT/f"{safe_af}_path{pid}_{safe_nm}.bin"
        dst.write_bytes(raw); record["output_file"]=str(dst)
        record["status"]="extracted" if raw else "empty_image_data"
        # Decode the recovered payload through UnityPy's own Texture2D image
        # property. This validates both byte recovery and the recorded texture
        # format, and produces a visual atlas image for the next Sprite stage.
        if raw:
            try:
                tex.image_data=raw
                # Match UnityPy SpriteHelper.get_image(): atlas textures are decoded
                # without the default vertical flip. SpriteHelper flips only the
                # final extracted Sprite, after rect/rotation or tight-mesh rebuild.
                from UnityPy.export.Texture2DConverter import get_image_from_texture2d
                decoded_image=get_image_from_texture2d(tex, flip=False)
                png_dir=OUT/"png"
                png_dir.mkdir(parents=True,exist_ok=True)
                png_path=png_dir/f"{safe_af}_path{pid}_{safe_nm}.png"
                decoded_image.save(png_path,format="PNG")
                record["decoded_image"]={"status":"decoded","path":str(png_path),
                    "width":decoded_image.width,"height":decoded_image.height,
                    "mode":decoded_image.mode,"vertical_flip":False,
                    "orientation":"UnityPy SpriteHelper source texture orientation"}
            except Exception as decode_exc:
                record["decoded_image"]={"status":"decode_error",
                    "error":f"{type(decode_exc).__name__}: {str(decode_exc)[:500]}"}
        if record["status"]=="extracted" and record["stream_size_matches"] is False:
            record["status"]="extracted_stream_size_mismatch"
    except Exception as exc:
        record["status"]="extraction_error"; record["error"]=f"{type(exc).__name__}: {str(exc)[:500]}"
    statuses[record["status"]]+=1; results.append(record)
found={(r["assets_file"],r["path_id"]) for r in results}
missing=[{"assets_file":k[0],"path_id":k[1],"name":v.get("name")} for k,v in wanted.items() if k not in found]
out={"input":str(INPUT),"unitypy_version":getattr(UnityPy,"__version__","unknown"),
 "referenced_unique_texture_count":len(wanted),"processed_texture_count":len(results),
 "texture_role_reference_counts":dict(wanted_roles),
 "missing_texture_objects":missing,"status_counts":dict(statuses),"resource_reader_diagnostics":resource_reader_diagnostics,"disk_resource_inventory":disk_resource_inventory,
 "preloaded_resource_files":preloaded_resource_files,
 "environment_cab_inventory":environment_cab_inventory,"environment_file_inventory":environment_file_inventory,
 "total_extracted_bytes":sum(r.get("actual_byte_count",0) for r in results),
 "decoded_png_count":sum(1 for r in results if (r.get("decoded_image") or {}).get("status")=="decoded"),
 "texture_decode_status_counts":dict(Counter((r.get("decoded_image") or {}).get("status","not_attempted") for r in results)),
 "texture_records":results,
 "limitations":[".bin contains UnityPy-resolved Texture2D image_data raw payload; compressed formats are not converted to PNG.",
 "Stream size and CompleteImageSize checks are distinct because their meanings may differ for mip-chain layouts.",
 "Texture2D objects referenced by SpriteAtlas entries, animation-bound direct Sprite objects, and exact Texture2D PPtrs from unmatched animated Sprite objects are extracted when their reports are available."]}
OUT_REPORT.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"referenced_unique_texture_count":len(wanted),"processed_texture_count":len(results),
 "missing_texture_object_count":len(missing),"status_counts":dict(statuses),
 "total_extracted_bytes":out["total_extracted_bytes"],"report":str(OUT_REPORT),"output_directory":str(OUT)},ensure_ascii=False,indent=2))
if missing: raise SystemExit(f"{len(missing)} referenced Texture2D objects could not be located")
if out["total_extracted_bytes"] == 0:
    raise SystemExit("Texture2D raw extraction produced zero bytes across all referenced textures; inspect resource_resolution diagnostics")
if any(s in statuses for s in ("extraction_error","extracted_stream_size_mismatch")):
    raise SystemExit("Texture2D raw extraction completed with hard validation errors")
