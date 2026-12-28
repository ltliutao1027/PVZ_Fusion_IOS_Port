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
            RequireRootNames(scene, issues, "EventSystem", "Prelude", "Main Camera", "GameAPP", "Canvas", "CanvasUp");

            GameObject camera = RequireRoot(scene, "Main Camera", issues);
            if (camera != null)
            {
                RequireComponent<Camera>(camera, "Main Camera", issues);
                RequireComponent<AudioListener>(camera, "Main Camera", issues);
                RequireComponent<AudioSource>(camera, "Main Camera", issues);
                RequireComponent<UniversalAdditionalCameraData>(camera, "Main Camera", issues);
                Transform shine = RequireChild(camera.transform, "ScreenShine", issues);
                if (shine != null)
                {
                    RequireComponent<ParticleSystem>(shine.gameObject, "Main Camera/ScreenShine", issues);
                    RequireComponent<ParticleSystemRenderer>(shine.gameObject, "Main Camera/ScreenShine", issues);
                    if ((shine.localPosition - new Vector3(0f, 0f, 199.99481f)).sqrMagnitude > 0.0001f)
                        issues.Add("ScreenShine local position differs from serialized evidence.");
                    if ((shine.localScale - Vector3.one * 1.15f).sqrMagnitude > 0.0001f)
                        issues.Add("ScreenShine local scale differs from serialized evidence.");
                }
                Transform mask = RequireChild(camera.transform, "BlackMask", issues);
                if (mask != null)
                {
                    RequireComponent<SpriteRenderer>(mask.gameObject, "Main Camera/BlackMask", issues);
                    if ((mask.localPosition - new Vector3(0f, 0f, 200f)).sqrMagnitude > 0.0001f)
                        issues.Add("BlackMask local position differs from serialized evidence.");
                    if ((mask.localScale - new Vector3(100f, 100f, 1f)).sqrMagnitude > 0.0001f)
                        issues.Add("BlackMask local scale differs from serialized evidence.");
                }
            }

            GameObject eventSystem = FindRoot(scene, "EventSystem");
            if (eventSystem != null)
            {
                RequireComponent<EventSystem>(eventSystem, "EventSystem", issues);
                RequireComponent<StandaloneInputModule>(eventSystem, "EventSystem", issues);
                if ((eventSystem.transform.position - new Vector3(-18.59888f, -12.14418f, 23.94501f)).sqrMagnitude > 0.0001f)
                    issues.Add("Main EventSystem position differs from serialized evidence.");
            }
            GameObject prelude = FindRoot(scene, "Prelude");
            if (prelude != null) RequireComponent<AudioSource>(prelude, "Prelude", issues);
            GameObject mainApp = FindRoot(scene, "GameAPP");
            if (mainApp != null)
            {
                RequireComponent<AudioSource>(mainApp, "GameAPP", issues);
                RequireComponent<Rigidbody2D>(mainApp, "GameAPP", issues);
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
            {
                PVZBoardRuntimeHost board = gameApp.GetComponent<PVZBoardRuntimeHost>();
                if (board == null)
                    issues.Add("GameAPP is missing component PVZBoardRuntimeHost.");
                else
                    ValidateGridConfiguration(board, issues);

                PVZBoardToolInputDispatcher toolInput =
                    gameApp.GetComponent<PVZBoardToolInputDispatcher>();
                if (toolInput == null)
                    issues.Add("GameAPP is missing component PVZBoardToolInputDispatcher.");
                else
                {
                    RequireSerializedReference(toolInput, "board", board, "Tool input board", issues);
                    RequireSerializedReference(toolInput, "worldCamera",
                        cameraRoot == null ? null : cameraRoot.transform.Find("Main Camera")?.GetComponent<Camera>(),
                        "Tool input camera", issues);
                    RequireSerializedReference(toolInput, "eventSystem",
                        eventSystem == null ? null : eventSystem.GetComponent<EventSystem>(),
                        "Tool input EventSystem", issues);
                }

                PVZGloveInputRuntime gloveInput = gameApp.GetComponent<PVZGloveInputRuntime>();
                if (gloveInput == null)
                    issues.Add("GameAPP is missing component PVZGloveInputRuntime.");
                else
                {
                    RequireSerializedReference(gloveInput, "board", board, "Glove input board", issues);
                    RequireSerializedReference(gloveInput, "worldCamera",
                        cameraRoot == null ? null : cameraRoot.transform.Find("Main Camera")?.GetComponent<Camera>(),
                        "Glove input camera", issues);
                    RequireSerializedReference(gloveInput, "eventSystem",
                        eventSystem == null ? null : eventSystem.GetComponent<EventSystem>(),
                        "Glove input EventSystem", issues);
                }
            }
            RequireRootNames(scene, issues, "Camera", "EventSystem", "GameAPP", "Canvas");
            ValidateCanvas(scene, "Canvas", issues, false);
        }

        private static void ValidateGridConfiguration(PVZBoardRuntimeHost board, List<string> issues)
        {
            SerializedObject serialized = new SerializedObject(board);
            RequireVector3(serialized, "gridStart", Vector3.zero, "Grid start", issues);
            RequireVector3(serialized, "columnDirection", Vector3.right, "Grid column direction", issues);
            RequireVector3(serialized, "rowDirection", Vector3.down, "Grid row direction", issues);

            SerializedProperty size = serialized.FindProperty("gridSize");
            if (size == null || size.vector2IntValue != new Vector2Int(10, 5))
                issues.Add("Board grid dimensions must match recovered 10 columns by 5 rows.");

            RequireFloat(serialized, "columnWidth", 1f, "Grid column width", issues);
            RequireFloat(serialized, "rowWidth", 1.2f, "Grid row width", issues);
        }

        private static void RequireVector3(
            SerializedObject serialized, string propertyName, Vector3 expected,
            string label, List<string> issues)
        {
            SerializedProperty property = serialized.FindProperty(propertyName);
            if (property == null || (property.vector3Value - expected).sqrMagnitude > 0.0001f)
                issues.Add(label + " differs from the recovered board configuration.");
        }

        private static void RequireFloat(
            SerializedObject serialized, string propertyName, float expected,
            string label, List<string> issues)
        {
            SerializedProperty property = serialized.FindProperty(propertyName);
            if (property == null || Mathf.Abs(property.floatValue - expected) > 0.0001f)
                issues.Add(label + " differs from the recovered board configuration.");
        }

        private static void RequireSerializedReference(
            Component owner, string propertyName, UnityEngine.Object expected,
            string label, List<string> issues)
        {
            SerializedObject serialized = new SerializedObject(owner);
            SerializedProperty property = serialized.FindProperty(propertyName);
            if (property == null || property.objectReferenceValue != expected || expected == null)
                issues.Add(label + " is missing or does not reference the expected scene object.");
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

        private static void RequireRootNames(Scene scene, List<string> issues, params string[] expected)
        {
            if (!scene.IsValid() || !scene.isLoaded) return;
            GameObject[] roots = scene.GetRootGameObjects();
            HashSet<string> actual = new HashSet<string>();
            for (int i = 0; i < roots.Length; i++) actual.Add(roots[i].name);
            HashSet<string> wanted = new HashSet<string>(expected);
            foreach (string name in wanted)
                if (!actual.Contains(name)) issues.Add("Missing expected scene root: " + name + ".");
            foreach (string name in actual)
                if (!wanted.Contains(name)) issues.Add("Unexpected scene root: " + name + ".");
        }

        private static Transform RequireChild(Transform parent, string childName, List<string> issues)
        {
            Transform child = parent.Find(childName);
            if (child == null) issues.Add(parent.name + " is missing child " + childName + ".");
            return child;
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
