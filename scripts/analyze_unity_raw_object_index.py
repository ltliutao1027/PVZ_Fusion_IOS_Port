#!/usr/bin/env python3
"""Inspect original Unity serialized objects and SpriteAtlas/Texture2D PPtrs with UnityPy."""
from collections import Counter
from pathlib import Path
import json
import traceback
from types import SimpleNamespace

INPUT = Path("work/unity-input/data.unity3d")
OUT = Path("unity-raw-object-index-report.json")
MAX_DEPTH = 7

def safe_name(value):
    try:
        return str(value)
    except Exception:
        return "<unprintable>"

def attrs(value):
    """Read normal instance attributes and public/private slots without invoking arbitrary properties."""
    result = {}
    try:
        result.update(vars(value))
    except Exception:
        pass
    for cls in type(value).__mro__:
        slots = getattr(cls, "__slots__", ())
        if isinstance(slots, str):
            slots = (slots,)
        for name in slots:
            if name in ("__dict__", "__weakref__") or name in result:
                continue
            try:
                result[name] = getattr(value, name)
            except Exception:
                continue
    return result

def file_name(obj):
    af = getattr(obj, "assets_file", None)
    return safe_name(getattr(af, "name", "<unknown>"))


def generator_nodes_from_json(payload):
    """Convert TypeTreeGeneratorAPI JSON nodes into UnityPy-compatible node records."""
    decoded = json.loads(payload) if isinstance(payload, str) else payload
    if isinstance(decoded, dict):
        decoded = decoded.get("nodes", decoded.get("Nodes", decoded.get("typeTreeNodes")))
    if not isinstance(decoded, list) or not decoded:
        raise ValueError("TypeTreeGeneratorAPI JSON did not contain a non-empty node list")
    nodes = []
    for index, item in enumerate(decoded):
        if not isinstance(item, dict):
            raise ValueError(f"TypeTreeGeneratorAPI JSON node {index} is not an object")
        required = ("m_Type", "m_Name", "m_Level", "m_MetaFlag")
        missing = [key for key in required if key not in item]
        if missing:
            raise ValueError(f"TypeTreeGeneratorAPI JSON node {index} missing {missing}")
        nodes.append(SimpleNamespace(
            m_Type=safe_name(item["m_Type"]),
            m_Name=safe_name(item["m_Name"]),
            m_Level=int(item["m_Level"]),
            m_MetaFlag=int(item["m_MetaFlag"]),
        ))
    return nodes

def ptr_record(value):
    cls = type(value).__name__
    if isinstance(value, dict):
        d = value
    else:
        d = attrs(value)
    path_id = d.get("m_PathID", d.get("path_id", getattr(value, "m_PathID", None)))
    file_id = d.get("m_FileID", d.get("file_id", getattr(value, "m_FileID", None)))
    if path_id is not None and ("PPtr" in cls or file_id is not None or
                                (isinstance(value, dict) and ("m_PathID" in value or "path_id" in value))):
        return {"class": cls, "file_id": safe_name(file_id) if file_id is not None else "0",
                "path_id": safe_name(path_id)}
    return None

def external_file_candidates(external):
    """Return normalized serialized-file names exposed by UnityPy FileIdentifier."""
    values = []
    if isinstance(external, dict):
        values.extend(external.get(key) for key in ("name", "path", "file_path"))
    else:
        values.extend(getattr(external, key, None) for key in ("name", "path", "file_path"))
    values.append(external)
    candidates = []
    for value in values:
        if value is None:
            continue
        raw = safe_name(value).replace("\\", "/").strip()
        if not raw:
            continue
        for candidate in (raw, raw.rsplit("/", 1)[-1]):
            if candidate and candidate not in candidates:
                candidates.append(candidate)
    return candidates

def resolve_pointer_target(source_file, pointer):
    """Resolve a serialized PPtr to an indexed object; fileID 0 is local."""
    record = ptr_record(pointer)
    if not record or record.get("path_id") in (None, "0"):
        return None
    file_id = record.get("file_id", "0")
    if file_id in ("0", "None", ""):
        return object_lookup.get((source_file, record["path_id"]))
    # Unity external-file indices are one-based. Reuse the prebuilt source-file
    # index and match both FileIdentifier.name and FileIdentifier.path basenames.
    source = assets_file_objects.get(source_file)
    externals = getattr(source, "externals", []) if source is not None else []
    try:
        external_index = int(file_id) - 1
        external = externals[external_index]
        candidates = external_file_candidates(external)
        pointer_resolution_diagnostics[(source_file, file_id)] = {
            "external_index_zero_based": external_index,
            "externals_count": len(externals),
            "external_candidates": candidates,
            "external_record": compact_value(external),
        }
        for candidate in candidates:
            target = object_lookup.get((candidate, record["path_id"]))
            if target is not None:
                return target
    except (IndexError, TypeError, ValueError) as exc:
        pointer_resolution_diagnostics[(source_file, file_id)] = {
            "externals_count": len(externals),
            "error": type(exc).__name__ + ": " + safe_name(exc)[:200],
        }
    return None

def read_monoscript_identity(source_file, pointer):
    target = resolve_pointer_target(source_file, pointer)
    if target is None:
        return {}, None
    try:
        data = target.read()
    except Exception:
        try:
            data = target.read(check_read=False)
        except Exception:
            return {}, target
    def get_field(value, key, default=None):
        if isinstance(value, dict):
            return value.get(key, default)
        return getattr(value, key, default)
    identity = {}
    for key in ("m_ClassName", "m_Namespace", "m_AssemblyName"):
        value = get_field(data, key)
        if value is not None:
            identity[key] = safe_name(value)
    return identity, target

def walk(value, path="$", depth=0, seen=None, out=None):
    if seen is None: seen=set()
    if out is None: out=[]
    if depth > MAX_DEPTH or len(out) >= 250: return out
    ident=id(value)
    if ident in seen: return out
    if isinstance(value, (dict, list, tuple)) or hasattr(value, "__dict__"):
        seen.add(ident)
    ptr=ptr_record(value)
    if ptr:
        ptr["field_path"]=path
        out.append(ptr)
        return out
    if isinstance(value, dict):
        for k,v in list(value.items())[:300]:
            walk(v, f"{path}.{k}", depth+1, seen, out)
    elif isinstance(value, (list, tuple)):
        for i,v in enumerate(value[:300]):
            walk(v, f"{path}[{i}]", depth+1, seen, out)
    else:
        for k,v in list(attrs(value).items())[:300]:
            if k.startswith("_"): continue
            if isinstance(v, (str,int,float,bool,type(None))): continue
            walk(v, f"{path}.{k}", depth+1, seen, out)
    return out

def structured_value(value, depth=0):
    """Preserve bounded serialized identity/geometry values for Sprite correlation."""
    if depth > 5:
        return {"kind": type(value).__name__, "truncated": True}
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    pointer = ptr_record(value)
    if pointer:
        return pointer
    if isinstance(value, dict):
        return {str(k): structured_value(v, depth + 1) for k, v in list(value.items())[:50]}
    if isinstance(value, (list, tuple)):
        return [structured_value(v, depth + 1) for v in list(value)[:50]]
    value_attrs = attrs(value)
    if value_attrs:
        result = {"kind": type(value).__name__}
        for key, child in list(value_attrs.items())[:50]:
            if key.startswith("__") or key == "object_reader":
                continue
            result[key] = structured_value(child, depth + 1)
        return result
    return {"kind": type(value).__name__}

def compact_value(value):
    if isinstance(value, (str,int,float,bool)) or value is None:
        return value
    if isinstance(value, (list,tuple)):
        return {"kind":type(value).__name__,"length":len(value)}
    d=attrs(value)
    if d:
        result={"kind":type(value).__name__}
        for k,v in list(d.items())[:40]:
            if k == "object_reader":
                continue
            if isinstance(v,(str,int,float,bool)) or v is None:
                result[k]=v
            elif isinstance(v,(list,tuple,dict)):
                result[k]={"kind":type(v).__name__,"length":len(v)}
            else:
                p=ptr_record(v)
                if p: result[k]=p
                else: result[k]={"kind":type(v).__name__}
        return result
    return {"kind":type(value).__name__}

if not INPUT.is_file():
    raise SystemExit(f"Missing original Unity bundle: {INPUT}")

try:
    import UnityPy
except Exception as exc:
    raise SystemExit(f"UnityPy import failed: {exc}")

env=UnityPy.load(str(INPUT))
objects=list(env.objects)
typetree_generator_status={"enabled":False,"unity_version":None,"error":None}
# The workflow extracts the matching Android IL2CPP binary and metadata before
# this pass. Use them to synthesize stripped MonoBehaviour TypeTrees.
try:
    from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
    from UnityPy.helpers.TypeTreeNode import TypeTreeNode
    if objects:
        unity_version = safe_name(getattr(objects[0].assets_file, "unity_version", ""))
        il2cpp_path = Path("work/il2cpp-input/libil2cpp.so")
        metadata_path = Path("work/il2cpp-input/global-metadata.dat")
        if il2cpp_path.is_file() and metadata_path.is_file():
            generator = TypeTreeGenerator(unity_version)
            generator.load_il2cpp(il2cpp_path.read_bytes(), metadata_path.read_bytes())
            # Keep UnityPy's canonical MonoBehaviour header nodes. Some generated
            # backends mark m_GameObject/m_Script alignment differently, shifting
            # the script PPtr and corrupting every following serialized field.
            header_alignment_patch = {"enabled":False,"error":None}
            generator_node_diagnostics = {
                "raw_api_failure_count": 0,
                "json_fallback_success_count": 0,
                "json_fallback_failure_count": 0,
                "samples": [],
            }
            original_get_nodes = generator.get_nodes
            def get_nodes_with_json_fallback(assembly, fullname):
                try:
                    return original_get_nodes(assembly, fullname)
                except Exception as raw_exc:
                    generator_node_diagnostics["raw_api_failure_count"] += 1
                    try:
                        json_method = getattr(generator, "get_nodes_as_json", None)
                        if not callable(json_method):
                            raise RuntimeError("get_nodes_as_json is unavailable")
                        payload = json_method(assembly, fullname)
                        nodes = generator_nodes_from_json(payload)
                        generator_node_diagnostics["json_fallback_success_count"] += 1
                        if len(generator_node_diagnostics["samples"]) < 20:
                            generator_node_diagnostics["samples"].append({
                                "assembly": safe_name(assembly),
                                "class": safe_name(fullname),
                                "node_count": len(nodes),
                                "raw_error": type(raw_exc).__name__ + ": " + safe_name(raw_exc)[:240],
                                "json_fallback": "success",
                            })
                        return nodes
                    except Exception as json_exc:
                        generator_node_diagnostics["json_fallback_failure_count"] += 1
                        if len(generator_node_diagnostics["samples"]) < 20:
                            generator_node_diagnostics["samples"].append({
                                "assembly": safe_name(assembly),
                                "class": safe_name(fullname),
                                "raw_error": type(raw_exc).__name__ + ": " + safe_name(raw_exc)[:240],
                                "json_error": type(json_exc).__name__ + ": " + safe_name(json_exc)[:400],
                                "json_fallback": "failed",
                            })
                        raise RuntimeError(
                            "TypeTreeGenerator raw and JSON node export both failed: "
                            + type(raw_exc).__name__ + ": " + safe_name(raw_exc)[:180]
                            + " | JSON: " + type(json_exc).__name__ + ": " + safe_name(json_exc)[:240]
                        ) from json_exc
            generator.get_nodes = get_nodes_with_json_fallback
            try:
                header_object = next(obj for obj in objects
                                     if safe_name(getattr(getattr(obj,"type",None),"name",None)) == "MonoBehaviour")
                base_header_node = header_object._get_typetree_node()
                original_get_nodes_up = generator.get_nodes_up
                def get_nodes_up_with_canonical_header(assembly, fullname):
                    generated_node = original_get_nodes_up(assembly, fullname)
                    base_children = list(base_header_node.m_Children)
                    generated_children = list(generated_node.m_Children)
                    expected_header = ["m_GameObject", "m_Enabled", "m_Script", "m_Name"]
                    base_header_names = [node.m_Name for node in base_children[:4]]
                    generated_header_names = [node.m_Name for node in generated_children[:4]]
                    if base_header_names != expected_header:
                        raise ValueError("Unexpected canonical MonoBehaviour header: " + repr(base_header_names))
                    if generated_header_names != expected_header:
                        raise ValueError("Unexpected generated MonoBehaviour header: " + repr(generated_header_names))
                    base_name_index = next(i for i,node in enumerate(base_children) if node.m_Name == "m_Name")
                    generated_name_index = next(i for i,node in enumerate(generated_children) if node.m_Name == "m_Name")
                    # TypeTreeGeneratorAPI currently returns a flat tree whose first
                    # node can be level 1. Reusing that root makes UnityPy's raw-node
                    # dumper reject the tree ("failed to dump nodes raw"). Rebuild
                    # the root from UnityPy's canonical MonoBehaviour node instead.
                    merged_children = (
                        base_children[:base_name_index + 1]
                        + generated_children[generated_name_index + 1:]
                    )
                    root = TypeTreeNode(
                        base_header_node.m_Level,
                        base_header_node.m_Type,
                        base_header_node.m_Name,
                        0,
                        0,
                        m_MetaFlag=base_header_node.m_MetaFlag,
                        m_Children=merged_children,
                        m_Index=base_header_node.m_Index,
                    )
                    generator.cache[(assembly, fullname)] = root
                    return root
                generator.get_nodes_up = get_nodes_up_with_canonical_header
                header_alignment_patch["enabled"] = True
            except Exception as exc:
                header_alignment_patch["error"] = type(exc).__name__ + ": " + safe_name(exc)[:300]
            env.typetree_generator = generator
            typetree_generator_status.update({
                "enabled":True,"unity_version":unity_version,
                "header_alignment_patch":header_alignment_patch,
                "node_export_diagnostics":generator_node_diagnostics
            })
        else:
            typetree_generator_status.update({"error":"matching IL2CPP binary or metadata is unavailable"})
    else:
        typetree_generator_status.update({"error":"Unity environment contains no objects"})
except Exception as exc:
    typetree_generator_status.update({"error":type(exc).__name__ + ": " + safe_name(exc)[:400]})
type_counts=Counter()
file_counts=Counter()
targets=[]
scriptable_objects=[]
mono_script_identity_index={}
object_lookup={}
assets_file_objects={}
pointer_resolution_diagnostics={}
# Build the complete (serialized file, path ID) index before resolving any PPtrs.
for indexed_obj in objects:
    indexed_file_name = file_name(indexed_obj)
    object_lookup[(indexed_file_name, safe_name(getattr(indexed_obj, "path_id", None)))] = indexed_obj
    assets_file_objects.setdefault(indexed_file_name, indexed_obj.assets_file)
read_errors=Counter()
mono_read_error_details=Counter()
mono_script_pointer_count=0
mono_script_resolved_count=0
mono_script_unresolved_samples=[]
typetree_failure_samples=[]
for obj in objects:
    typ=getattr(getattr(obj,"type",None),"name",None) or safe_name(getattr(obj,"type", "unknown"))
    typ=safe_name(typ)
    fn=file_name(obj)
    object_lookup[(fn, safe_name(getattr(obj,"path_id",None)))]=obj
    type_counts[typ]+=1
    file_counts[fn]+=1
    if typ == "MonoBehaviour":
        try:
            data = None
            first_error = None
            first_error_traceback = None
            try:
                data = obj.read()
            except Exception as exc:
                first_error = exc
                first_error_traceback = traceback.format_exc()
                # UnityPy consults env.typetree_generator even for check_read=False.
                # If generated-node construction fails, temporarily detach the
                # generator so the canonical class-database MonoBehaviour header
                # can still recover m_Name, m_Script and GameObject identity.
                active_generator = env.typetree_generator
                try:
                    env.typetree_generator = None
                    # Parse the canonical header explicitly; ObjectReader.read()
                    # can still enter wrapper/conversion paths that depend on
                    # generated nodes or Unity default resources.
                    data = obj.read_typetree(
                        nodes=base_header_node, wrap=False, check_read=False
                    )
                finally:
                    env.typetree_generator = active_generator
            def field(value, key, default=None):
                if isinstance(value, dict):
                    return value.get(key, default)
                return getattr(value, key, default)
            script_ptr = field(data, "m_Script")
            # read_typetree(..., wrap=False) may return raw PPtr dictionaries;
            # calling read/deref on those silently loses every script identity.
            script_pointer_record = ptr_record(script_ptr)
            if script_pointer_record:
                mono_script_pointer_count += 1
            script_info, script_object = read_monoscript_identity(fn, script_ptr)
            if not script_info and script_pointer_record and len(mono_script_unresolved_samples) < 20:
                mono_script_unresolved_samples.append({
                    "assets_file": fn,
                    "path_id": safe_name(getattr(obj, "path_id", None)),
                    "script_pointer": script_pointer_record,
                    "target_found": script_object is not None,
                    "external_resolution": pointer_resolution_diagnostics.get(
                        (fn, script_pointer_record.get("file_id"))
                    ),
                })
            if not script_info and script_ptr is not None:
                # Keep the old wrapper-based resolution as a secondary fallback.
                for method_name in ("read", "deref", "resolve"):
                    method = getattr(script_ptr, method_name, None)
                    if callable(method):
                        try:
                            script_data = method()
                            if script_data is not None:
                                for key in ("m_ClassName", "m_Namespace", "m_AssemblyName"):
                                    value = field(script_data, key)
                                    if value is not None:
                                        script_info[key] = safe_name(value)
                                if script_info:
                                    break
                        except Exception:
                            pass
            if script_info:
                mono_script_resolved_count += 1
            class_name = script_info.get("m_ClassName", "")
            mono_path_id = safe_name(getattr(obj, "path_id", None))
            if first_error is not None and len(typetree_failure_samples) < 12:
                typetree_failure_samples.append({
                    "path_id": mono_path_id,
                    "assets_file": fn,
                    "script": script_info,
                    "error": type(first_error).__name__ + ": " + safe_name(first_error)[:500],
                    "traceback": (first_error_traceback or "")[-6000:]
                })
            data_fields = data if isinstance(data, dict) else attrs(data)
            base_header_fields = {
                "m_CorrespondingSourceObject", "m_PrefabInstance", "m_PrefabAsset",
                "m_GameObject", "m_Enabled", "m_EditorHideFlags", "m_Script", "m_Name"
            }
            custom_field_names = [
                key for key in data_fields
                if not key.startswith("_") and key not in base_header_fields and key != "object_reader"
            ]
            mono_script_identity_index[(fn, mono_path_id)] = {
                "path_id": mono_path_id,
                "assets_file": fn,
                "object_name": safe_name(field(data, "m_Name", "")),
                "script": script_info,
                "script_pointer": ptr_record(script_ptr),
                "script_object_path_id": safe_name(getattr(script_object, "path_id", "")) if script_object is not None else None,
                "game_object_pointer": ptr_record(field(data, "m_GameObject")),
                "read_mode": "typetree" if first_error is None else "base_header_fallback",
                "typetree_error": safe_name(first_error)[:500] if first_error is not None else None,
                "serialized_field_names": [
                    key for key in data_fields
                    if not key.startswith("_") and key not in ("object_reader",)
                ],
                "custom_serialized_field_names": custom_field_names,
                "has_custom_serialized_fields": bool(custom_field_names),
                "byte_size": getattr(obj, "byte_size", None)
            }
            if class_name and any(token in class_name.lower() for token in ("fusion", "recipe", "evolution", "leveldata", "particle", "board", "damage", "effect")):
                data_fields = data if isinstance(data, dict) else attrs(data)
                row = {"type": typ, "path_id": safe_name(getattr(obj, "path_id", None)),
                       "assets_file": fn, "byte_size": getattr(obj, "byte_size", None),
                       "script": script_info, "script_pointer": ptr_record(script_ptr), "object_name": safe_name(field(data, "m_Name", ""))}
                try:
                    row["serialized_fields"] = {k: compact_value(v) for k, v in list(data_fields.items())[:120]
                                                if not k.startswith("_") and k not in ("object_reader", "m_Script")}
                    row["pointer_refs"] = walk(data)
                except Exception as exc:
                    row["field_error"] = safe_name(exc)[:300]
                scriptable_objects.append(row)
        except Exception as exc:
            read_errors["MonoBehaviour"] += 1
            error_key = type(exc).__name__ + ": " + safe_name(exc)[:180]
            mono_read_error_details[error_key] += 1
        continue
    if typ not in ("SpriteAtlas","Sprite","Texture2D"):
        continue
    row={"type":typ,"path_id":safe_name(getattr(obj,"path_id",None)),
         "assets_file":fn,"byte_size":getattr(obj,"byte_size",None)}
    if typ in ("SpriteAtlas","Sprite","Texture2D"):
        try:
            data=obj.read()
            row["data_class"]=type(data).__name__
            row["top_level_fields"]={}
            for k,v in list(attrs(data).items())[:100]:
                if k.startswith("_"): continue
                row["top_level_fields"][k]=compact_value(v)
            # SpriteRenderData is nested; expose texture and geometry evidence.
            if typ == "Sprite":
                render_data = getattr(data, "m_RD", None)
                render_fields = {}
                for field_name in (
                    "texture", "alpha_texture", "texture_rect", "texture_rect_offset",
                    "settings_raw", "uv_transform", "downscale_multiplier",
                    "secondary_textures"
                ):
                    try:
                        value = getattr(render_data, field_name)
                    except Exception:
                        continue
                    pointer = ptr_record(value)
                    if pointer:
                        render_fields[field_name] = pointer
                    elif isinstance(value, (str, int, float, bool)) or value is None:
                        render_fields[field_name] = value
                    elif isinstance(value, (list, tuple)):
                        render_fields[field_name] = {
                            "kind": type(value).__name__, "length": len(value)
                        }
                        if field_name == "secondary_textures":
                            render_fields[field_name]["items"] = [
                                {
                                    "name": safe_name(getattr(item, "name", "")),
                                    "texture": ptr_record(getattr(item, "texture", None))
                                }
                                for item in value[:32]
                            ]
                    else:
                        value_attrs = attrs(value)
                        compact = {}
                        for sub_name, sub_value in list(value_attrs.items())[:24]:
                            sub_pointer = ptr_record(sub_value)
                            if sub_pointer:
                                compact[sub_name] = sub_pointer
                            elif isinstance(sub_value, (str, int, float, bool)) or sub_value is None:
                                compact[sub_name] = sub_value
                        render_fields[field_name] = {
                            "kind": type(value).__name__, "fields": compact
                        }
                row["sprite_render_data"] = {
                    "kind": type(render_data).__name__ if render_data is not None else None,
                    "fields": render_fields
                }
            if typ == "Sprite":
                # Decode the actual SpriteRenderData mesh through UnityPy's
                # MeshHandler so vertex layout, index width and submesh topology
                # are interpreted using the source asset version.
                try:
                    from UnityPy.helpers.MeshHelper import MeshHandler
                    render_data = getattr(data, "m_RD", None)
                    source_version = getattr(getattr(data, "object_reader", None), "version", None)
                    render_settings = getattr(render_data, "settingsRaw", None) if render_data is not None else None
                    atlas_tags = getattr(data, "m_AtlasTags", None) or []
                    atlas_ptr = getattr(data, "m_SpriteAtlas", None)
                    atlas_path_id = getattr(atlas_ptr, "path_id", 0) if atlas_ptr is not None else 0
                    has_atlas_reference = bool(atlas_tags) or bool(atlas_path_id)
                    is_tight_packed = (
                        render_settings is None
                        or ((int(render_settings) >> 1) & 1) == 1
                        or has_atlas_reference
                    )
                    if not is_tight_packed:
                        row["sprite_mesh"] = {"status": "not_required",
                            "settings_raw": render_settings}
                    elif render_data is not None and source_version is not None:
                        mesh_handler = MeshHandler(render_data, source_version)
                        mesh_handler.process()
                        mesh_vertices = mesh_handler.m_Vertices or []
                        mesh_uv = mesh_handler.m_UV0 or []
                        mesh_triangles = mesh_handler.get_triangles()
                        row["sprite_mesh"] = {
                            "status": "decoded",
                            "settings_raw": render_settings,
                            "mesh_decode_reason": ("atlas_referenced_sprite" if has_atlas_reference else "tight_packing_mode"),
                            "unity_version": list(source_version),
                            "vertex_count": len(mesh_vertices),
                            "uv_count": len(mesh_uv),
                            "submesh_triangle_counts": [len(items) for items in mesh_triangles],
                            "vertices": [list(vertex) for vertex in mesh_vertices],
                            "uv0": [list(uv) for uv in mesh_uv],
                            "triangles": [[list(triangle) for triangle in items] for items in mesh_triangles],
                            "pixels_to_units": getattr(data, "m_PixelsToUnits", None),
                            "rect": structured_value(getattr(data, "m_Rect", None)),
                        }
                    else:
                        row["sprite_mesh"] = {"status": "unavailable",
                            "reason": "SpriteRenderData or source Unity version is missing"}
                except Exception as mesh_exc:
                    row["sprite_mesh"] = {"status": "decode_error",
                        "error": f"{type(mesh_exc).__name__}: {safe_name(mesh_exc)[:400]}"}
                identity_fields = {}
                for field_name in ("m_RenderDataKey", "m_Rect", "m_Pivot", "m_Offset", "m_SpriteAtlas", "m_AtlasTags"):
                    try:
                        identity_fields[field_name] = structured_value(getattr(data, field_name))
                    except Exception:
                        continue
                row["sprite_serialized_identity"] = identity_fields
            if typ in ("GameObject","Transform","RectTransform","ParticleSystem","ParticleSystemRenderer","SpriteRenderer","SortingGroup"):
                data_fields = data if isinstance(data, dict) else attrs(data)
                row["object_name"] = safe_name(data_fields.get("m_Name", ""))
                row["top_level_fields"] = {
                    k: compact_value(v) for k, v in list(data_fields.items())[:100]
                    if not k.startswith("_") and k not in ("object_reader",)
                }
            row["pointer_refs"]=walk(data)
        except Exception as exc:
            read_errors[typ]+=1
            row["read_error"]=safe_name(exc)[:300]
    targets.append(row)

# Selectively deserialize particle owners, their direct components, and Transform ancestry.
# Queue entries carry an expansion flag: direct GameObject components are read once,
# but their renderer/material/texture references are deliberately not traversed.
selective_types={"GameObject","Transform","RectTransform","ParticleSystem",
                 "ParticleSystemRenderer","SpriteRenderer","SortingGroup"}
pending=[]
for component in scriptable_objects:
    for ref in component.get("pointer_refs", []):
        if ref.get("field_path") == "$.m_GameObject" and ref.get("path_id") not in (None,"0"):
            pending.append(((component["assets_file"], ref["path_id"]), True, False))
seen_selective=set()
successfully_read_selective=set()
counted_direct_components=set()
selective_type_counts=Counter()
selective_component_type_counts=Counter()
selective_unresolved_count=0
selective_component_unresolved_count=0
while pending:
    key,expand,is_direct_component=pending.pop()
    obj=object_lookup.get(key)
    # A Transform can be reached first through ancestry and later as a direct
    # GameObject component. Count its direct-component identity even though its
    # serialized object has already been read; never deserialize it twice.
    if is_direct_component and key not in counted_direct_components:
        if obj is None:
            counted_direct_components.add(key)
            selective_component_unresolved_count+=1
        elif key in successfully_read_selective:
            direct_type=safe_name(getattr(getattr(obj,"type",None),"name",None) or getattr(obj,"type","unknown"))
            selective_component_type_counts[direct_type]+=1
            counted_direct_components.add(key)
    if key in seen_selective:
        continue
    seen_selective.add(key)
    if obj is None:
        selective_unresolved_count+=1
        continue
    typ=safe_name(getattr(getattr(obj,"type",None),"name",None) or getattr(obj,"type","unknown"))
    # Direct Transform components are counted as components and also expand ancestry.
    expand = expand or typ in ("GameObject","Transform","RectTransform")
    if expand and typ not in selective_types:
        continue
    fn=key[0]
    row={"type":typ,"path_id":key[1],"assets_file":fn,"byte_size":getattr(obj,"byte_size",None)}
    try:
        # Direct MonoBehaviour components often have no dumpable generated
        # TypeTree. Preserve their canonical Unity header and PPtrs so owner
        # links and component inventories remain available without claiming
        # that custom serialized fields were recovered.
        selective_first_error = None
        try:
            data=obj.read()
            row["read_mode"] = "typetree"
        except Exception as exc:
            selective_first_error = exc
            if typ != "MonoBehaviour" or expand or "base_header_node" not in globals():
                raise
            active_generator = env.typetree_generator
            try:
                env.typetree_generator = None
                data = obj.read_typetree(
                    nodes=base_header_node, wrap=False, check_read=False
                )
            finally:
                env.typetree_generator = active_generator
            row["read_mode"] = "base_header_fallback"
            row["typetree_error"] = type(selective_first_error).__name__ + ": " + safe_name(selective_first_error)[:300]
        successfully_read_selective.add(key)
        if expand:
            selective_type_counts[typ]+=1
        if is_direct_component and key not in counted_direct_components:
            selective_component_type_counts[typ]+=1
            counted_direct_components.add(key)
        data_fields=data if isinstance(data,dict) else attrs(data)
        row["data_class"]=type(data).__name__
        row["object_name"]=safe_name(data_fields.get("m_Name",""))
        row["top_level_fields"]={k:compact_value(v) for k,v in list(data_fields.items())[:100]
                                 if not k.startswith("_") and k not in ("object_reader",)}
        row["pointer_refs"]=walk(data)
        if expand:
            for ref in row["pointer_refs"]:
                pid=ref.get("path_id")
                field_path=ref.get("field_path","")
                if pid in (None,"0"):
                    continue
                if typ == "GameObject" and ".m_Component" in field_path:
                    pending.append(((fn,pid),False,True))
                elif typ in ("Transform","RectTransform") and (
                    "m_Father" in field_path or "m_Children" in field_path
                ):
                    pending.append(((fn,pid),True,False))
    except Exception as exc:
        read_errors[typ]+=1
        row["read_error"]=safe_name(exc)[:300]
    targets.append(row)
targets.sort(key=lambda x:(x["type"],x["assets_file"],int(x["path_id"]) if str(x["path_id"]).lstrip("-").isdigit() else 0))
# Preserve script identities for every selectively read direct MonoBehaviour,
# independently from the keyword-filtered particle/gameplay candidate list.
direct_component_mono_behaviours = []
for key in sorted(counted_direct_components):
    obj = object_lookup.get(key)
    if obj is None:
        continue
    direct_type = safe_name(getattr(getattr(obj, "type", None), "name", None) or getattr(obj, "type", "unknown"))
    if direct_type != "MonoBehaviour":
        continue
    identity = mono_script_identity_index.get(key)
    if identity is not None:
        direct_component_mono_behaviours.append(identity)

# Keep successful direct-component reads separate from script-identity coverage:
# a MonoBehaviour can be readable as a Unity component even when its MonoScript
# identity could not be recovered from the object-level index.
direct_component_mono_behaviour_read_count = selective_component_type_counts["MonoBehaviour"]
direct_component_mono_behaviour_identity_missing_count = max(
    0, direct_component_mono_behaviour_read_count - len(direct_component_mono_behaviours)
)
direct_component_mono_behaviour_script_identity_unresolved_count = sum(
    not item.get("script", {}).get("m_ClassName")
    for item in direct_component_mono_behaviours
)
direct_component_mono_behaviour_custom_field_object_count = sum(
    bool(item.get("custom_serialized_field_names"))
    for item in direct_component_mono_behaviours
)
direct_component_mono_behaviour_read_mode_counts = dict(Counter(
    item.get("read_mode", "unknown") for item in direct_component_mono_behaviours
))

# Join MonoBehaviour script instances to their owning GameObjects and component lists.
game_object_index = {
    (row["assets_file"], row["path_id"]): row
    for row in targets if row["type"] == "GameObject"
}
particle_component_links = []
for component in scriptable_objects:
    game_object_ptr = next((ref for ref in component.get("pointer_refs", [])
                            if ref.get("field_path") == "$.m_GameObject"), None)
    if not game_object_ptr or game_object_ptr.get("path_id") in (None, "0"):
        continue
    owner = game_object_index.get((component["assets_file"], game_object_ptr["path_id"]))
    particle_component_links.append({
        "component_path_id": component["path_id"],
        "component_class": component.get("script", {}).get("m_ClassName"),
        "namespace": component.get("script", {}).get("m_Namespace"),
        "assembly": component.get("script", {}).get("m_AssemblyName"),
        "assets_file": component["assets_file"],
        "game_object_path_id": game_object_ptr["path_id"],
        "game_object_found": owner is not None,
        "game_object_name": owner.get("object_name") if owner else None,
        "game_object_component_refs": [
            ref for ref in (owner.get("pointer_refs", []) if owner else [])
            if ".m_Component" in ref.get("field_path", "")
        ]
    })

report={
 "input":str(INPUT),"unitypy_version":getattr(UnityPy,"__version__","unknown"),
 "environment_object_count":len(objects),
 "typetree_generator":typetree_generator_status,
 "serialized_file_count":len(file_counts),
 "serialized_files":[{"name":k,"object_count":v} for k,v in file_counts.most_common()],
 "object_type_counts":[{"type":k,"count":v} for k,v in type_counts.most_common()],
 "target_object_counts":dict(Counter(x["type"] for x in targets)),
 "target_objects":targets,
 "target_object_total":len(targets),
 "selective_object_read_count":sum(selective_type_counts.values()),
 "selective_object_counts":dict(selective_type_counts),
 "selective_unresolved_reference_count":selective_unresolved_count,
  "selective_direct_component_counts":dict(selective_component_type_counts),
  "selective_direct_component_read_count":sum(selective_component_type_counts.values()),
  "selective_direct_component_unresolved_reference_count":selective_component_unresolved_count,
 "particle_component_links":particle_component_links,
 "particle_component_link_count":len(particle_component_links),
 "mono_behaviour_object_count":type_counts["MonoBehaviour"],
 "mono_script_pointer_count":mono_script_pointer_count,
 "mono_script_resolved_count":mono_script_resolved_count,
 "mono_script_unresolved_count":max(0, mono_script_pointer_count - mono_script_resolved_count),
 "mono_script_unresolved_samples":mono_script_unresolved_samples,
 "mono_script_external_resolution_diagnostics":[
     {"assets_file":key[0],"file_id":key[1],"details":value}
     for key,value in sorted(pointer_resolution_diagnostics.items())
 ],
 "direct_component_mono_behaviour_count":direct_component_mono_behaviour_read_count,
 "direct_component_mono_behaviour_inventory_count":len(direct_component_mono_behaviours),
 "direct_component_mono_behaviour_identity_missing_count":direct_component_mono_behaviour_identity_missing_count,
 "direct_component_mono_behaviour_script_identity_unresolved_count":direct_component_mono_behaviour_script_identity_unresolved_count,
 "direct_component_mono_behaviour_custom_field_object_count":direct_component_mono_behaviour_custom_field_object_count,
 "direct_component_mono_behaviour_read_mode_counts":direct_component_mono_behaviour_read_mode_counts,
 "direct_component_mono_behaviours":direct_component_mono_behaviours,
 "scriptable_object_candidates":scriptable_objects,
 "scriptable_object_candidate_count":len(scriptable_objects),
 "read_errors":dict(read_errors),
 "mono_behaviour_read_error_details":[{"error":k,"count":v} for k,v in mono_read_error_details.most_common(20)],
 "mono_behaviour_typetree_failure_samples":typetree_failure_samples,
 "typetree_node_export_diagnostics":typetree_generator_status.get("node_export_diagnostics", {}),
 "limitations":[
  "This report indexes SpriteAtlas/Sprite/Texture2D objects and selectively follows particle owner GameObjects, attached components, and Transform ancestry; it does not deserialize every scene object.",
  "PPtr references are recorded as stored in object fields; file_id resolution still requires mapping each file_id to the serialized-file table.",
  "Texture2D metadata is read for object names, dimensions, and references where exposed by UnityPy; pixel extraction and atlas reconstruction are not performed."
 ]
}
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({"unitypy_version":report["unitypy_version"],"typetree_generator":typetree_generator_status,
 "environment_object_count":len(objects),"serialized_file_count":len(file_counts),
 "target_object_counts":report["target_object_counts"],
 "target_object_total":len(targets),"selective_object_read_count":sum(selective_type_counts.values()),
 "selective_object_counts":dict(selective_type_counts),"selective_unresolved_reference_count":selective_unresolved_count,
 "selective_direct_component_counts":dict(selective_component_type_counts),
 "selective_direct_component_read_count":sum(selective_component_type_counts.values()),
 "selective_direct_component_unresolved_reference_count":selective_component_unresolved_count,
 "scriptable_object_candidate_count":len(scriptable_objects),
 "direct_component_mono_behaviour_count":direct_component_mono_behaviour_read_count,
 "direct_component_mono_behaviour_inventory_count":len(direct_component_mono_behaviours),
 "direct_component_mono_behaviour_identity_missing_count":direct_component_mono_behaviour_identity_missing_count,
 "direct_component_mono_behaviour_script_identity_unresolved_count":direct_component_mono_behaviour_script_identity_unresolved_count,
 "direct_component_mono_behaviour_custom_field_object_count":direct_component_mono_behaviour_custom_field_object_count,
 "direct_component_mono_behaviour_read_mode_counts":direct_component_mono_behaviour_read_mode_counts,
 "direct_component_mono_behaviour_script_classes":dict(Counter(
     item.get("script", {}).get("m_ClassName", "unknown")
     for item in direct_component_mono_behaviours
 )),
 "scriptable_object_candidates":scriptable_objects[:30],"read_errors":dict(read_errors),"mono_behaviour_read_error_details":[{"error":k,"count":v} for k,v in mono_read_error_details.most_common(20)],
 "report":str(OUT)},ensure_ascii=False,indent=2))
