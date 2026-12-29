using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;
using UnityEngine.Rendering.Universal;
using PVZFusion.IOSPort.Core;

/// <summary>
/// Recreates the verified GameObject hierarchy and Unity built-in components
/// from SCENE_RECONSTRUCTION_BASELINE.json. Unknown game scripts and unresolved
/// asset references are deliberately not fabricated.
/// </summary>
public static class IOSPortSceneShellGenerator
{
    private const string MainPath = "Assets/Scenes/Main.unity";
    private const string BoardPath = "Assets/ANewPVZ/NewPVZ.unity";

    [MenuItem("PVZ Fusion iOS/Generate Evidence-Based Scene Shells")]
    public static void Generate()
    {
        EnsureFolder("Assets/Scenes");
        EnsureFolder("Assets/ANewPVZ");
        CreateMainScene();
        CreateBoardScene();

        EditorBuildSettings.scenes = new[]
        {
            new EditorBuildSettingsScene(MainPath, true),
            new EditorBuildSettingsScene(BoardPath, true)
        };
        AssetDatabase.SaveAssets();
        AssetDatabase.Refresh();
        string indexIssue = PVZFusion.IOSPort.Editor.UnityAnimationResourceIndexImporter.GetImportedIndexValidation();
        if (string.IsNullOrEmpty(indexIssue))
            Debug.Log("[PVZ iOS] Scene shells generated; imported animation evidence index is present and schema-valid. Renderer/controller bindings remain pending.");
        else
            Debug.LogWarning("[PVZ iOS] Scene shells generated; animation index handoff is not yet valid: " + indexIssue);
        Debug.Log("[PVZ iOS] Unknown scripts/assets remain intentionally unresolved.");
    }

    private static void CreateMainScene()
    {
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

        CreateEventSystem(new Vector3(-18.59888f, -12.14418f, 23.94501f));

        var prelude = new GameObject("Prelude");
        prelude.AddComponent<AudioSource>();

        var cameraObject = new GameObject("Main Camera");
        cameraObject.tag = "MainCamera";
        cameraObject.transform.position = new Vector3(0f, 0f, -200f);
        var camera = cameraObject.AddComponent<Camera>();
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.backgroundColor = new Color(0.08f, 0.12f, 0.08f);
        camera.orthographic = true;
        cameraObject.AddComponent<AudioListener>();
        cameraObject.AddComponent<AudioSource>();
        cameraObject.AddComponent<UniversalAdditionalCameraData>();

        var shine = new GameObject("ScreenShine");
        shine.transform.SetParent(cameraObject.transform, false);
        shine.transform.localPosition = new Vector3(0f, 0f, 199.99481f);
        shine.transform.localScale = Vector3.one * 1.15f;
        shine.AddComponent<ParticleSystem>();

        var mask = new GameObject("BlackMask");
        mask.transform.SetParent(cameraObject.transform, false);
        mask.transform.localPosition = new Vector3(0f, 0f, 200f);
        mask.transform.localScale = new Vector3(100f, 100f, 1f);
        mask.AddComponent<SpriteRenderer>();

        var mainApp = new GameObject("GameAPP");
        mainApp.AddComponent<AudioSource>();
        mainApp.AddComponent<Rigidbody2D>();

        CreateCanvas("Canvas", true);
        CreateCanvas("CanvasUp", true);
        AddReconstructionNotice("Canvas", "Main menu hierarchy reconstructed from serialized evidence. Original scripts and visual links pending.");

        EditorSceneManager.SaveScene(scene, MainPath);
    }

    private static void CreateBoardScene()
    {
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

        var cameraRoot = new GameObject("Camera");
        var cameraObject = new GameObject("Main Camera");
        cameraObject.transform.SetParent(cameraRoot.transform, false);
        cameraObject.transform.localPosition = new Vector3(5f, -2.5f, -10f);
        cameraObject.tag = "MainCamera";
        var camera = cameraObject.AddComponent<Camera>();
        camera.orthographic = true;
        camera.orthographicSize = 4.5f;
        camera.nearClipPlane = 0.3f;
        camera.farClipPlane = 1000f;
        cameraObject.AddComponent<AudioListener>();
        cameraObject.AddComponent<Animator>();
        cameraObject.AddComponent<UniversalAdditionalCameraData>();

        CreateEventSystem(Vector3.zero);
        var gameApp = new GameObject("GameAPP");
        var boardRuntime = gameApp.AddComponent<PVZBoardRuntimeHost>();
        boardRuntime.ConfigureGridLayout(
            Vector3.zero, Vector3.right, Vector3.down,
            new Vector2Int(10, 5), 1f, 1.2f);
        boardRuntime.SetRuntimeState(PVZBoardStatus.InGame, false);
        var toolInput = gameApp.AddComponent<PVZBoardToolInputDispatcher>();
        toolInput.Board = boardRuntime;
        toolInput.WorldCamera = camera;
        toolInput.EventSystem = EventSystem.current;
        var gloveInput = gameApp.AddComponent<PVZGloveInputRuntime>();
        gloveInput.Board = boardRuntime;
        gloveInput.WorldCamera = camera;
        gloveInput.EventSystem = EventSystem.current;
        CreateCanvas("Canvas", false);
        AddReconstructionNotice("Canvas", "Board hierarchy reconstructed from serialized evidence. Original gameplay scripts and asset links pending.");

        EditorSceneManager.SaveScene(scene, BoardPath);
    }

    private static void CreateEventSystem(Vector3 position)
    {
        var eventSystem = new GameObject("EventSystem");
        eventSystem.transform.position = position;
        eventSystem.AddComponent<EventSystem>();
        eventSystem.AddComponent<StandaloneInputModule>();
    }

    private static void CreateCanvas(string name, bool includeCanvasGroup)
    {
        var components = includeCanvasGroup
            ? new[] { typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster), typeof(CanvasGroup) }
            : new[] { typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster) };
        var canvasObject = new GameObject(name, components);
        var canvas = canvasObject.GetComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceOverlay;
        var scaler = canvasObject.GetComponent<CanvasScaler>();
        scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution = new Vector2(1920f, 1080f);
    }

    private static void AddReconstructionNotice(string canvasName, string message)
    {
        var canvas = GameObject.Find(canvasName);
        if (canvas == null) return;
        var textObject = new GameObject("Reconstruction Notice", typeof(RectTransform), typeof(Text));
        textObject.transform.SetParent(canvas.transform, false);
        var rect = textObject.GetComponent<RectTransform>();
        rect.anchorMin = new Vector2(0.08f, 0.08f);
        rect.anchorMax = new Vector2(0.92f, 0.24f);
        rect.offsetMin = Vector2.zero;
        rect.offsetMax = Vector2.zero;
        var text = textObject.GetComponent<Text>();
        text.text = message;
        text.alignment = TextAnchor.MiddleCenter;
        text.font = Resources.GetBuiltinResource<Font>("Arial.ttf");
        text.fontSize = 24;
        text.color = Color.white;
    }

    private static void EnsureFolder(string path)
    {
        if (AssetDatabase.IsValidFolder(path)) return;
        string parent = System.IO.Path.GetDirectoryName(path).Replace("\\", "/");
        string name = System.IO.Path.GetFileName(path);
        if (!AssetDatabase.IsValidFolder(parent)) EnsureFolder(parent);
        AssetDatabase.CreateFolder(parent, name);
    }
}
