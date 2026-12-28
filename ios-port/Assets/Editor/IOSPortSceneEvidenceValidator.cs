#if UNITY_EDITOR
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using UnityEngine.Rendering.Universal;
using PVZFusion.IOSPort.Core;

namespace PVZFusion.IOSPort.Editor
{
    /// <summary>
    /// Validates generated scenes in the Unity Editor. This is a structural
    /// check only; it does not claim gameplay or visual parity.
    /// </summary>
    public static class IOSPortSceneEvidenceValidator
    {
        private const string MainPath = "Assets/Scenes/Main.unity";
        private const string BoardPath = "Assets/ANewPVZ/NewPVZ.unity";

        [MenuItem("PVZ Fusion iOS/Validate Reconstructed Scenes")]
        public static void ValidateMenu()
        {
            List<string> issues = ValidateAll();
            if (issues.Count == 0)
            {
                Debug.Log("[PVZ iOS] Scene evidence validation passed: hierarchy, built-in components, and build order.");
                return;
            }

            Debug.LogError("[PVZ iOS] Scene evidence validation failed:\n - " +
                string.Join("\n - ", issues.ToArray()));
        }

        public static List<string> ValidateAll()
        {
            List<string> issues = new List<string>();
            ValidateBuildSettings(issues);
            var setup = EditorSceneManager.GetSceneManagerSetup();
            try
            {
                ValidateMainScene(issues);
                ValidateBoardScene(issues);
            }
            finally
            {
                EditorSceneManager.RestoreSceneManagerSetup(setup);
            }
            return issues;
        }

        private static void ValidateBuildSettings(List<string> issues)
        {
            EditorBuildSettingsScene[] scenes = EditorBuildSettings.scenes;
            if (scenes == null || scenes.Length < 2)
            {
                issues.Add("Build Settings must include Main at index 0 and NewPVZ at index 1.");
                return;
            }
            if (!scenes[0].enabled || scenes[0].path != MainPath)
                issues.Add("Build Settings index 0 must be enabled " + MainPath + ".");
            if (!scenes[1].enabled || scenes[1].path != BoardPath)
                issues.Add("Build Settings index 1 must be enabled " + BoardPath + ".");
        }

        private static void ValidateMainScene(List<string> issues)
        {
            if (!System.IO.File.Exists(MainPath))
            {
                issues.Add("Generated main scene file is missing: " + MainPath);
                return;
            }

            Scene scene = EditorSceneManager.OpenScene(MainPath, OpenSceneMode.Single);
            RequireRoot(scene, "EventSystem", issues);
            RequireRoot(scene, "Prelude", issues);
            RequireRoot(scene, "GameAPP", issues);
            RequireRoot(scene, "Canvas", issues);
            RequireRoot(scene, "CanvasUp", issues);

            GameObject camera = RequireRoot(scene, "Main Camera", issues);
            if (camera != null)
            {
                RequireComponent<Camera>(camera, "Main Camera", issues);
                RequireComponent<AudioListener>(camera, "Main Camera", issues);
                RequireComponent<AudioSource>(camera, "Main Camera", issues);
                RequireComponent<UniversalAdditionalCameraData>(camera, "Main Camera", issues);
                RequireChild(camera.transform, "ScreenShine", issues);
                RequireChild(camera.transform, "BlackMask", issues);
            }

            GameObject eventSystem = FindRoot(scene, "EventSystem");
            if (eventSystem != null)
            {
                RequireComponent<EventSystem>(eventSystem, "EventSystem", issues);
                RequireComponent<StandaloneInputModule>(eventSystem, "EventSystem", issues);
                if ((eventSystem.transform.position - new Vector3(-18.59888f, -12.14418f, 23.94501f)).sqrMagnitude > 0.0001f)
                    issues.Add("Main EventSystem position differs from serialized evidence.");
            }
            ValidateCanvas(scene, "Canvas", issues, true);
            ValidateCanvas(scene, "CanvasUp", issues, true);
        }

        private static void ValidateBoardScene(List<string> issues)
        {
            if (!System.IO.File.Exists(BoardPath))
            {
                issues.Add("Generated board scene file is missing: " + BoardPath);
                return;
            }

            Scene scene = EditorSceneManager.OpenScene(BoardPath, OpenSceneMode.Single);
            GameObject cameraRoot = RequireRoot(scene, "Camera", issues);
            if (cameraRoot != null)
            {
                Transform mainCamera = cameraRoot.transform.Find("Main Camera");
                if (mainCamera == null)
                    issues.Add("Board Camera root must contain child Main Camera.");
                else
                {
                    RequireComponent<Camera>(mainCamera.gameObject, "Camera/Main Camera", issues);
                    RequireComponent<AudioListener>(mainCamera.gameObject, "Camera/Main Camera", issues);
                    RequireComponent<Animator>(mainCamera.gameObject, "Camera/Main Camera", issues);
                    RequireComponent<UniversalAdditionalCameraData>(mainCamera.gameObject, "Camera/Main Camera", issues);
                    if ((mainCamera.localPosition - new Vector3(5f, -2.5f, -10f)).sqrMagnitude > 0.0001f)
                        issues.Add("Board Camera/Main Camera local position differs from serialized evidence.");
                }
            }

            GameObject eventSystem = RequireRoot(scene, "EventSystem", issues);
            if (eventSystem != null)
            {
                RequireComponent<EventSystem>(eventSystem, "EventSystem", issues);
                RequireComponent<StandaloneInputModule>(eventSystem, "EventSystem", issues);
            }

            GameObject gameApp = RequireRoot(scene, "GameAPP", issues);
            if (gameApp != null)
                RequireComponent<PVZBoardRuntimeHost>(gameApp, "GameAPP", issues);
            ValidateCanvas(scene, "Canvas", issues, false);
        }

        private static void ValidateCanvas(Scene scene, string name, List<string> issues, bool expectCanvasGroup)
        {
            GameObject canvas = FindRoot(scene, name);
            if (canvas == null)
            {
                issues.Add("Missing root GameObject: " + name);
                return;
            }
            RequireComponent<Canvas>(canvas, name, issues);
            RequireComponent<CanvasScaler>(canvas, name, issues);
            RequireComponent<GraphicRaycaster>(canvas, name, issues);
            if (expectCanvasGroup) RequireComponent<CanvasGroup>(canvas, name, issues);
            else if (canvas.GetComponent<CanvasGroup>() != null) issues.Add(name + " has an unexpected CanvasGroup component.");
        }

        private static GameObject RequireRoot(Scene scene, string name, List<string> issues)
        {
            GameObject value = FindRoot(scene, name);
            if (value == null)
                issues.Add("Missing root GameObject: " + name);
            return value;
        }

        private static GameObject FindRoot(Scene scene, string name)
        {
            if (!scene.IsValid() || !scene.isLoaded) return null;
            GameObject[] roots = scene.GetRootGameObjects();
            for (int i = 0; i < roots.Length; i++)
                if (roots[i].name == name) return roots[i];
            return null;
        }

        private static void RequireChild(Transform parent, string childName, List<string> issues)
        {
            if (parent.Find(childName) == null)
                issues.Add(parent.name + " is missing child " + childName + ".");
        }

        private static void RequireComponent<T>(GameObject target, string label, List<string> issues)
            where T : Component
        {
            if (target.GetComponent<T>() == null)
                issues.Add(label + " is missing component " + typeof(T).Name + ".");
        }
    }
}
#endif
