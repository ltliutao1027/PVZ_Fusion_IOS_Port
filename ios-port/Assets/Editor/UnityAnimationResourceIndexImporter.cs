#if UNITY_EDITOR
using System;
using System.IO;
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
        public string[] keyframes;
    }

    [Serializable]
    internal sealed class UnityAnimationResourceIndexStateMotionLink
    {
        public string controller;
        public string state;
        public string clip_name;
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

            return null;
        }
    }
}
#endif
