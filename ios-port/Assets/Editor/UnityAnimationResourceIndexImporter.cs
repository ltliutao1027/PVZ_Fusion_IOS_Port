#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEditor;
using UnityEngine;

namespace PVZFusion.IOSPort.Editor
{
    [Serializable]
    internal sealed class UnityAnimationResourceIndexDocument
    {
        public int schema_version;
        public string identity_policy;
        public UnityAnimationResourceIndexSummary summary;
        public UnityAnimationResourceIndexClip[] clips;
        public UnityAnimationResourceIndexStateMotionLink[] state_motion_links;
    }

    [Serializable]
    internal sealed class UnityAnimationResourceIndexSummary
    {
        public int animation_clip_count;
        public int streamed_sprite_keyframe_count;
        public int unique_animated_sprite_object_count;
        public int animated_sprite_objects_with_crop;
        public int animated_sprite_objects_without_crop;
        public int direct_sprite_crop_records;
        public int exact_atlas_sprite_crop_records;
        public int binding_evidence_rows;
        public int state_motion_links;
    }

    [Serializable]
    internal sealed class UnityAnimationResourceIndexClip
    {
        public string clip_name;
        public UnityAnimationResourceIndexKeyframe[] keyframes;
        public UnityAnimationResourceIndexSpriteObject[] sprite_objects;
        public UnityAnimationResourceIndexBindingEvidence[] binding_evidence;
    }

    [Serializable]
    internal sealed class UnityAnimationResourceIndexKeyframe
    {
        public float time;
        public int mapping_index;
        public string[] sprite_key;
        public string sprite_name;
        public string resolution;
    }

    [Serializable]
    internal sealed class UnityAnimationResourceIndexSpriteObject
    {
        public string[] sprite_key;
        public string sprite_name;
        public UnityAnimationResourceIndexAsset[] assets;
    }

    [Serializable]
    internal sealed class UnityAnimationResourceIndexAsset
    {
        public string kind;
        public string crop_file;
        public string crop_status;
    }

    [Serializable]
    internal sealed class UnityAnimationResourceIndexStateMotionLink
    {
        public string controller;
        public string state;
        public string clip_name;
    }

    [Serializable]
    internal sealed class UnityAnimationResourceIndexBindingEvidence
    {
        public string controller;
        public string state;
        public string animator_path_id;
        public string animator_game_object_name;
        public float hierarchy_coverage;
        public int generic_binding_index;
        public int path_hash;
        public string[] candidate_relative_paths;
        public string[] candidate_component_types;
        public int mapping_index;
        public string initial_sprite_name;
        public string[] initial_sprite_object_key;
        public string initial_frame_indices_json;
        public string initial_resolution;
    }

    /// <summary>
    /// Import and validate the generated evidence index. It does not claim to
    /// recreate original runtime animation controllers or gameplay behavior.
    /// </summary>
    public static class UnityAnimationResourceIndexImporter
    {
        private const string Destination = "Assets/StreamingAssets/UnityAnimationResourceIndex.json";
        private const string ExactPolicy =
            "Exact serialized Sprite object identity (normalized collection + PathID); no name-only joins.";

        [MenuItem("PVZ Fusion iOS/Import Animation Resource Index")]
        public static void Import()
        {
            string source = EditorUtility.OpenFilePanel(
                "Select unity-animation-resource-index.json", "", "json");
            if (string.IsNullOrEmpty(source)) return;

            string json = File.ReadAllText(source);
            string issue = Validate(json, out UnityAnimationResourceIndexDocument document);
            if (!string.IsNullOrEmpty(issue))
            {
                EditorUtility.DisplayDialog("Animation index rejected", issue, "OK");
                return;
            }

            string directory = Path.GetDirectoryName(Destination);
            if (!Directory.Exists(directory)) Directory.CreateDirectory(directory);
            File.WriteAllText(Destination, json);
            AssetDatabase.Refresh();

            UnityAnimationResourceIndexSummary summary = document.summary;
            Debug.Log("[PVZ iOS] Animation index imported. Clips=" + summary.animation_clip_count +
                ", keyframes=" + summary.streamed_sprite_keyframe_count +
                ", Sprite objects with crop=" + summary.animated_sprite_objects_with_crop +
                ", without crop=" + summary.animated_sprite_objects_without_crop +
                ", state-motion links=" + summary.state_motion_links +
                ". This is serialized evidence, not runtime parity.");
        }

        [MenuItem("PVZ Fusion iOS/Import Recovered Animation Sprite Crops")]
        public static void ImportRecoveredSpriteCrops()
        {
            if (!File.Exists(Destination))
            {
                Debug.LogWarning("[PVZ iOS] Import the animation index before importing recovered Sprite crops.");
                return;
            }

            string issue = Validate(File.ReadAllText(Destination),
                out UnityAnimationResourceIndexDocument document);
            if (!string.IsNullOrEmpty(issue))
            {
                Debug.LogError("[PVZ iOS] Sprite crop import stopped: " + issue);
                return;
            }

            string sourceRoot = EditorUtility.OpenFolderPanel(
                "Select extracted Unity analysis artifact root (contains work/)", "", "");
            if (string.IsNullOrEmpty(sourceRoot)) return;
            sourceRoot = Path.GetFullPath(sourceRoot);
            const string destinationRoot = "Assets/RecoveredAnimationSprites";
            if (!Directory.Exists(destinationRoot)) Directory.CreateDirectory(destinationRoot);

            HashSet<string> copied = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            int missing = 0;
            int invalid = 0;
            int duplicate = 0;
            foreach (UnityAnimationResourceIndexClip clip in document.clips)
            {
                if (clip.sprite_objects == null) continue;
                foreach (UnityAnimationResourceIndexSpriteObject sprite in clip.sprite_objects)
                {
                    if (sprite == null || sprite.assets == null) continue;
                    foreach (UnityAnimationResourceIndexAsset asset in sprite.assets)
                    {
                        if (asset == null || string.IsNullOrEmpty(asset.crop_file) ||
                            (asset.crop_status != "cropped" &&
                             asset.crop_status != "cropped_tight_mesh" &&
                             asset.crop_status != "cropped_unmatched_sprite"))
                            continue;

                        string relative = asset.crop_file.Replace('\\\\', '/');
                        if (Path.IsPathRooted(relative) || relative.Contains("../") ||
                            relative.StartsWith("/", StringComparison.Ordinal))
                        {
                            invalid++;
                            continue;
                        }
                        string source = Path.GetFullPath(Path.Combine(sourceRoot, relative));
                        if (!source.StartsWith(sourceRoot + Path.DirectorySeparatorChar,
                            StringComparison.OrdinalIgnoreCase))
                        {
                            invalid++;
                            continue;
                        }
                        if (!File.Exists(source))
                        {
                            missing++;
                            continue;
                        }

                        string targetRelative = relative.StartsWith("work/", StringComparison.Ordinal)
                            ? relative.Substring("work/".Length)
                            : relative;
                        string target = Path.Combine(destinationRoot,
                            targetRelative.Replace('/', Path.DirectorySeparatorChar));
                        string targetDirectory = Path.GetDirectoryName(target);
                        if (!Directory.Exists(targetDirectory)) Directory.CreateDirectory(targetDirectory);
                        if (copied.Contains(target))
                        {
                            duplicate++;
                            continue;
                        }
                        File.Copy(source, target, true);
                        copied.Add(target);
                    }
                }
            }

            AssetDatabase.Refresh();
            foreach (string target in copied)
                AssetDatabase.ImportAsset(target.Replace('\\\\', '/'),
                    ImportAssetOptions.ForceSynchronousImport);
            Debug.Log("[PVZ iOS] Recovered Sprite crop import finished. copied=" + copied.Count +
                ", missing=" + missing + ", invalid_paths=" + invalid +
                ", duplicate_references=" + duplicate +
                ". Imported PNGs are assets only; runtime Animator bindings are not assigned.");
        }

        [MenuItem("PVZ Fusion iOS/Export Animation Evidence CSV")]
        public static void ExportEvidenceCsv()
        {
            if (!File.Exists(Destination))
            {
                Debug.LogWarning("[PVZ iOS] Import the animation index before exporting evidence CSV.");
                return;
            }

            string issue = Validate(File.ReadAllText(Destination),
                out UnityAnimationResourceIndexDocument document);
            if (!string.IsNullOrEmpty(issue))
            {
                Debug.LogError("[PVZ iOS] CSV export stopped: " + issue);
                return;
            }

            StringBuilder csv = new StringBuilder();
            csv.AppendLine("clip_name,keyframe_time,mapping_index,sprite_name,sprite_collection,sprite_path_id,resolution,crop_files");
            foreach (UnityAnimationResourceIndexClip clip in document.clips)
            {
                if (clip.keyframes == null) continue;
                foreach (UnityAnimationResourceIndexKeyframe frame in clip.keyframes)
                {
                    string spriteCollection = frame.sprite_key == null || frame.sprite_key.Length < 1 ? "" : frame.sprite_key[0];
                    string spritePathId = frame.sprite_key == null || frame.sprite_key.Length < 2 ? "" : frame.sprite_key[1];
                    List<string> cropFiles = new List<string>();
                    if (frame.sprite_key != null && clip.sprite_objects != null)
                    {
                        foreach (UnityAnimationResourceIndexSpriteObject sprite in clip.sprite_objects)
                        {
                            if (sprite.sprite_key == null || sprite.sprite_key.Length != frame.sprite_key.Length ||
                                sprite.sprite_key[0] != spriteCollection || sprite.sprite_key[1] != spritePathId || sprite.assets == null) continue;
                            foreach (UnityAnimationResourceIndexAsset asset in sprite.assets)
                                if (!string.IsNullOrEmpty(asset.crop_file) &&
                                    (asset.crop_status == "cropped" || asset.crop_status == "cropped_tight_mesh" || asset.crop_status == "cropped_unmatched_sprite"))
                                    cropFiles.Add(asset.crop_file);
                        }
                    }
                    csv.AppendLine(Csv(clip.clip_name) + "," + frame.time.ToString(CultureInfo.InvariantCulture) + "," + frame.mapping_index.ToString(CultureInfo.InvariantCulture) + "," +
                        Csv(frame.sprite_name) + "," + Csv(spriteCollection) + "," + Csv(spritePathId) + "," + Csv(frame.resolution) + "," +
                        Csv(string.Join(";", cropFiles.ToArray())));
                }
            }

            string output = "Assets/StreamingAssets/UnityAnimationEvidence.csv";
            File.WriteAllText(output, csv.ToString(), new UTF8Encoding(true));
            AssetDatabase.Refresh();
            Debug.Log("[PVZ iOS] Animation evidence CSV exported: " + output + ". CSV records serialized keyframes and exact Sprite identity; it does not bind runtime renderers.");
        }

        [MenuItem("PVZ Fusion iOS/Export Animation Binding Path Evidence CSV")]
        public static void ExportBindingPathEvidenceCsv()
        {
            if (!File.Exists(Destination))
            {
                Debug.LogWarning("[PVZ iOS] Import the animation index before exporting binding path evidence.");
                return;
            }

            string issue = Validate(File.ReadAllText(Destination),
                out UnityAnimationResourceIndexDocument document);
            if (!string.IsNullOrEmpty(issue))
            {
                Debug.LogError("[PVZ iOS] Binding path evidence export stopped: " + issue);
                return;
            }

            StringBuilder csv = new StringBuilder();
            csv.AppendLine("clip_name,controller,state,animator_path_id,animator_game_object_name,hierarchy_coverage,generic_binding_index,path_hash,candidate_relative_paths,candidate_component_types,mapping_index,initial_sprite_name,initial_sprite_collection,initial_sprite_path_id,initial_resolution,initial_frame_indices_json");
            foreach (UnityAnimationResourceIndexClip clip in document.clips)
            {
                if (clip.binding_evidence == null) continue;
                foreach (UnityAnimationResourceIndexBindingEvidence evidence in clip.binding_evidence)
                {
                    if (evidence == null) continue;
                    string[] spriteKey = evidence.initial_sprite_object_key;
                    string spriteCollection = spriteKey == null || spriteKey.Length < 1 ? "" : spriteKey[0];
                    string spritePathId = spriteKey == null || spriteKey.Length < 2 ? "" : spriteKey[1];
                    csv.AppendLine(Csv(clip.clip_name) + "," + Csv(evidence.controller) + "," + Csv(evidence.state) + "," +
                        Csv(evidence.animator_path_id) + "," + Csv(evidence.animator_game_object_name) + "," +
                        evidence.hierarchy_coverage.ToString(CultureInfo.InvariantCulture) + "," +
                        evidence.generic_binding_index.ToString(CultureInfo.InvariantCulture) + "," +
                        evidence.path_hash.ToString(CultureInfo.InvariantCulture) + "," +
                        Csv(string.Join(";", evidence.candidate_relative_paths ?? new string[0])) + "," +
                        Csv(string.Join(";", evidence.candidate_component_types ?? new string[0])) + "," +
                        evidence.mapping_index.ToString(CultureInfo.InvariantCulture) + "," +
                        Csv(evidence.initial_sprite_name) + "," + Csv(spriteCollection) + "," +
                        Csv(spritePathId) + "," + Csv(evidence.initial_resolution) + "," + Csv(evidence.initial_frame_indices_json));
                }
            }

            string output = "Assets/StreamingAssets/UnityAnimationBindingPathEvidence.csv";
            File.WriteAllText(output, csv.ToString(), new UTF8Encoding(true));
            AssetDatabase.Refresh();
            Debug.Log("[PVZ iOS] Binding path evidence CSV exported: " + output +
                ". Paths and hierarchy coverage are serialized candidates, not confirmed runtime renderer assignments.");
        }
        private static string Csv(string value)
        {
            if (value == null) return "";
            return "\"" + value.Replace("\"", "\"\"") + "\"";
        }

        public static string GetImportedIndexValidation()
        {
            if (!File.Exists(Destination)) return "Animation index not imported: " + Destination;
            return Validate(File.ReadAllText(Destination), out UnityAnimationResourceIndexDocument document);
        }

        [MenuItem("PVZ Fusion iOS/Validate Imported Animation Resource Index")]
        public static void ValidateImported()
        {
            if (!File.Exists(Destination))
            {
                Debug.LogWarning("[PVZ iOS] Animation index not imported yet: " + Destination);
                return;
            }

            string issue = Validate(File.ReadAllText(Destination),
                out UnityAnimationResourceIndexDocument document);
            if (!string.IsNullOrEmpty(issue))
            {
                Debug.LogError("[PVZ iOS] Animation resource index validation failed: " + issue);
                return;
            }

            Debug.Log("[PVZ iOS] Animation resource index validation passed. schema=" +
                document.schema_version + ", clips=" + document.summary.animation_clip_count +
                ", keyframes=" + document.summary.streamed_sprite_keyframe_count +
                ", linked state motions=" + document.summary.state_motion_links + ".");
        }

        private static string Validate(string json, out UnityAnimationResourceIndexDocument document)
        {
            document = null;
            if (string.IsNullOrWhiteSpace(json)) return "JSON input is empty.";

            try
            {
                document = JsonUtility.FromJson<UnityAnimationResourceIndexDocument>(json);
            }
            catch (Exception exception)
            {
                return "JSON parse error: " + exception.Message;
            }

            if (document == null) return "JSON root could not be parsed.";
            if (document.schema_version != 1) return "Unsupported schema_version; expected 1.";
            if (document.identity_policy != ExactPolicy)
                return "Identity policy is absent or differs from the exact-identity policy.";
            if (document.summary == null) return "summary object is missing.";
            if (document.clips == null) return "clips array is missing.";
            if (document.state_motion_links == null) return "state_motion_links array is missing.";

            UnityAnimationResourceIndexSummary summary = document.summary;
            if (summary.animation_clip_count < 0 ||
                summary.streamed_sprite_keyframe_count < 0 ||
                summary.unique_animated_sprite_object_count < 0 ||
                summary.animated_sprite_objects_with_crop < 0 ||
                summary.animated_sprite_objects_without_crop < 0 ||
                summary.state_motion_links < 0)
                return "Summary contains negative counts.";

            if (summary.animated_sprite_objects_with_crop +
                summary.animated_sprite_objects_without_crop !=
                summary.unique_animated_sprite_object_count)
                return "Sprite crop coverage counts do not add up to unique animated Sprite objects.";

            if (summary.animation_clip_count != document.clips.Length)
                return "summary.animation_clip_count does not match clips array length.";
            if (summary.state_motion_links != document.state_motion_links.Length)
                return "summary.state_motion_links does not match state_motion_links array length.";

            int observedKeyframeCount = 0;
            for (int clipIndex = 0; clipIndex < document.clips.Length; clipIndex++)
            {
                UnityAnimationResourceIndexClip clip = document.clips[clipIndex];
                if (clip == null) return "clips array contains a null entry at index " + clipIndex + ".";
                if (string.IsNullOrWhiteSpace(clip.clip_name))
                    return "clips array contains an entry without clip_name at index " + clipIndex + ".";
                if (clip.binding_evidence != null)
                {
                    for (int evidenceIndex = 0; evidenceIndex < clip.binding_evidence.Length; evidenceIndex++)
                    {
                        UnityAnimationResourceIndexBindingEvidence evidence = clip.binding_evidence[evidenceIndex];
                        if (evidence == null)
                            return "Clip " + clip.clip_name + " contains a null binding evidence entry at index " + evidenceIndex + ".";
                        if (evidence.generic_binding_index < 0 || evidence.mapping_index < 0)
                            return "Clip " + clip.clip_name + " contains a negative binding evidence index at index " + evidenceIndex + ".";
                    }
                }

                if (clip.keyframes == null) continue;

                observedKeyframeCount += clip.keyframes.Length;
                for (int frameIndex = 0; frameIndex < clip.keyframes.Length; frameIndex++)
                {
                    UnityAnimationResourceIndexKeyframe frame = clip.keyframes[frameIndex];
                    if (frame == null)
                        return "Clip " + clip.clip_name + " contains a null keyframe at index " + frameIndex + ".";
                    if (float.IsNaN(frame.time) || float.IsInfinity(frame.time) || frame.time < 0f)
                        return "Clip " + clip.clip_name + " contains an invalid keyframe time at index " + frameIndex + ".";
                    if (frame.mapping_index < 0)
                        return "Clip " + clip.clip_name + " contains a negative mapping_index at index " + frameIndex + ".";
                    if (frame.sprite_key != null &&
                        (frame.sprite_key.Length != 2 ||
                         string.IsNullOrWhiteSpace(frame.sprite_key[0]) ||
                         string.IsNullOrWhiteSpace(frame.sprite_key[1]) ||
                         frame.sprite_key[1] == "0"))
                        return "Clip " + clip.clip_name + " contains a malformed exact Sprite identity at keyframe " + frameIndex + ".";
                }
            }

            if (observedKeyframeCount != summary.streamed_sprite_keyframe_count)
                return "summary.streamed_sprite_keyframe_count does not match total clip keyframes.";

            return null;
        }
    }
}
#endif
