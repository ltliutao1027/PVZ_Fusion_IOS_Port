using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;
using PVZFusion.IOSPort.Core;

/// <summary>
/// Creates temporary, clearly-labeled scene shells required by the iOS port preflight.
/// These are reconstruction scaffolds, not recovered original game scenes.
/// </summary>
public static class IOSPortSceneShellGenerator
{
    private const string MainPath = "Assets/Scenes/Main.unity";
    private const string BoardPath = "Assets/ANewPVZ/NewPVZ.unity";

    [MenuItem("PVZ Fusion iOS/Generate Scene Shells (Scaffold)")]
    public static void Generate()
    {
        EnsureFolder("Assets/Scenes");
        EnsureFolder("Assets/ANewPVZ");

        CreateShell(MainPath, "PVZ Fusion - Main Menu", "Main menu scene shell\nOriginal scene reconstruction pending.");
        CreateShell(BoardPath, "PVZ Fusion - Board", "Gameplay board scene shell\nOriginal scene reconstruction pending.");

        EditorBuildSettings.scenes = new[]
        {
            new EditorBuildSettingsScene(MainPath, true),
            new EditorBuildSettingsScene(BoardPath, true)
        };
        AssetDatabase.SaveAssets();
        AssetDatabase.Refresh();
        Debug.Log("IOSPortSceneShellGenerator: generated placeholder scene shells and set build order (Main=0, Board=1).");
    }

    private static void EnsureFolder(string path)
    {
        if (AssetDatabase.IsValidFolder(path)) return;
        string parent = System.IO.Path.GetDirectoryName(path).Replace("\\", "/");
        string name = System.IO.Path.GetFileName(path);
        if (!AssetDatabase.IsValidFolder(parent)) EnsureFolder(parent);
        AssetDatabase.CreateFolder(parent, name);
    }

    private static void CreateShell(string path, string title, string message)
    {
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        var cameraObject = new GameObject("Main Camera");
        var camera = cameraObject.AddComponent<Camera>();
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.backgroundColor = new Color(0.08f, 0.12f, 0.08f);
        camera.orthographic = true;
        cameraObject.tag = "MainCamera";

        var canvasObject = new GameObject("Scaffold Canvas", typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
        var canvas = canvasObject.GetComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceOverlay;
        var scaler = canvasObject.GetComponent<CanvasScaler>();
        scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution = new Vector2(1920, 1080);

        var textObject = new GameObject("Scaffold Notice", typeof(RectTransform), typeof(Text));
        textObject.transform.SetParent(canvasObject.transform, false);
        var rect = textObject.GetComponent<RectTransform>();
        rect.anchorMin = new Vector2(0.1f, 0.35f);
        rect.anchorMax = new Vector2(0.9f, 0.65f);
        rect.offsetMin = Vector2.zero;
        rect.offsetMax = Vector2.zero;
        var text = textObject.GetComponent<Text>();
        text.text = title + "\n\n" + message;
        text.alignment = TextAnchor.MiddleCenter;
        text.font = Resources.GetBuiltinResource<Font>("Arial.ttf");
        text.fontSize = 48;
        text.color = Color.white;

        if (path == BoardPath)\n            new GameObject("PVZ Board Runtime Host").AddComponent<PVZBoardRuntimeHost>();\n\n        EditorSceneManager.SaveScene(scene, path);
    }
}
