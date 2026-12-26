#if UNITY_EDITOR
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace PVZFusion.IOSPort.Editor
{
    /// <summary>
    /// Explicit preflight checks for the reconstruction scaffold.
    /// This does not claim that missing original scenes/assets have been recreated.
    /// </summary>
    public sealed class IOSPortPreflight : IPreprocessBuildWithReport
    {
        private static readonly string[] RequiredFiles =
        {
            "Assets/Scripts/Compatibility/LegacySceneLifecycleBridge.cs",
            "Assets/Scripts/Compatibility/LegacySceneLifetimeHost.cs",
            "Assets/Scenes/Main.unity",
            "Assets/ANewPVZ/NewPVZ.unity"
        };

        public int callbackOrder { get { return -1000; } }

        [MenuItem("PVZ Fusion iOS/Run Reconstruction Preflight")]
        public static void RunMenuCheck()
        {
            List<string> missing = FindMissingFiles();
            if (missing.Count == 0)
            {
                Debug.Log("[PVZ iOS] Preflight passed: required source and scene paths exist.");
                return;
            }

            Debug.LogWarning("[PVZ iOS] Preflight incomplete. Missing:\n - " +
                string.Join("\n - ", missing.ToArray()));
        }

        public void OnPreprocessBuild(BuildReport report)
        {
            List<string> missing = FindMissingFiles();
            if (missing.Count > 0)
            {
                throw new BuildFailedException(
                    "PVZ iOS reconstruction is incomplete. Missing required files:\n - " +
                    string.Join("\n - ", missing.ToArray()));
            }

            if (report.summary.platform != BuildTarget.iOS)
                Debug.LogWarning("[PVZ iOS] This preflight ran for a non-iOS target.");
        }

        private static List<string> FindMissingFiles()
        {
            List<string> missing = new List<string>();
            for (int i = 0; i < RequiredFiles.Length; i++)
            {
                if (!File.Exists(Path.Combine(Directory.GetCurrentDirectory(), RequiredFiles[i])))
                    missing.Add(RequiredFiles[i]);
            }
            return missing;
        }
    }
}
#endif
