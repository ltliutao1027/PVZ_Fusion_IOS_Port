#if UNITY_EDITOR
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

/// <summary>
/// Rebuilds the Camera controller from the recovered serialized state graph.
/// Curve binding is intentionally marked as a candidate until sampled in Unity.
/// </summary>
public static class IOSPortCameraAnimatorGenerator
{
    private const string OutputFolder = "Assets/Animation/RecoveredCamera";
    private const string ControllerPath = OutputFolder + "/Camera.controller";
    private const string IdleClipPath = OutputFolder + "/idle.anim";
    private const string SelectingClipPath = OutputFolder + "/selecting.anim";
    private const string IdleToSelectingClipPath = OutputFolder + "/idleToSelecting.anim";
    private const string SelectingToIdleClipPath = OutputFolder + "/selectingToIdle.anim";
    private const string BoardScenePath = "Assets/ANewPVZ/NewPVZ.unity";

    [MenuItem("PVZ Fusion iOS/Generate Recovered Camera Animator (Curve Candidate)")]
    public static void Generate()
    {
        EnsureFolder("Assets/Animation");
        EnsureFolder(OutputFolder);

        AnimationClip idle = CreateConstantClip("idle", new Vector3(5f, -2.5f, -10f), true);
        AnimationClip selecting = CreateConstantClip("selecting", new Vector3(9f, -2.5f, -10f), true);
        AnimationClip idleToSelecting = CreateTransitionClip("idleToSelecting",
            new Vector3(5f, -2.5f, -10f), new Vector3(9f, -2.5f, -10f));
        AnimationClip selectingToIdle = CreateTransitionClip("selectingToIdle",
            new Vector3(9f, -2.5f, -10f), new Vector3(5f, -2.5f, -10f));

        SaveClip(idle, IdleClipPath);
        SaveClip(selecting, SelectingClipPath);
        SaveClip(idleToSelecting, IdleToSelectingClipPath);
        SaveClip(selectingToIdle, SelectingToIdleClipPath);

        AnimatorController controller = AnimatorController.CreateAnimatorControllerAtPath(ControllerPath);
        controller.AddParameter("selecting", AnimatorControllerParameterType.Bool);
        controller.AddParameter("idle", AnimatorControllerParameterType.Bool);
        AnimatorStateMachine machine = controller.layers[0].stateMachine;
        machine.states = new ChildAnimatorState[0];

        AnimatorState idleState = machine.AddState("idle");
        AnimatorState selectingState = machine.AddState("selecting");
        AnimatorState idleToSelectingState = machine.AddState("idleToSelecting");
        AnimatorState selectingToIdleState = machine.AddState("selectingToIdle");
        idleState.motion = idle;
        selectingState.motion = selecting;
        idleToSelectingState.motion = idleToSelecting;
        selectingToIdleState.motion = selectingToIdle;
        machine.defaultState = idleState;

        AnimatorStateTransition idleToTransition = idleState.AddTransition(idleToSelectingState);
        idleToTransition.hasExitTime = false;
        idleToTransition.hasFixedDuration = true;
        idleToTransition.duration = 0f;
        idleToTransition.AddCondition(AnimatorConditionMode.If, 0f, "selecting");

        AnimatorStateTransition selectingToTransition = selectingState.AddTransition(selectingToIdleState);
        selectingToTransition.hasExitTime = false;
        selectingToTransition.hasFixedDuration = true;
        selectingToTransition.duration = 0f;
        selectingToTransition.AddCondition(AnimatorConditionMode.If, 0f, "idle");

        AnimatorStateTransition enteringSelecting = idleToSelectingState.AddTransition(selectingState);
        enteringSelecting.hasExitTime = true;
        enteringSelecting.exitTime = 1f;
        enteringSelecting.hasFixedDuration = true;
        enteringSelecting.duration = 0f;

        AnimatorStateTransition returningIdle = selectingToIdleState.AddTransition(idleState);
        returningIdle.hasExitTime = true;
        returningIdle.exitTime = 1f;
        returningIdle.hasFixedDuration = true;
        returningIdle.duration = 0f;

        AssignControllerToBoardCamera(controller);
        AssetDatabase.SaveAssets();
        AssetDatabase.Refresh();
        Debug.Log("[PVZ iOS] Camera controller generated from recovered four-state graph. localPosition curves remain a candidate pending Unity sampling.");
    }

    private static AnimationClip CreateConstantClip(string clipName, Vector3 value, bool loop)
    {
        AnimationClip clip = new AnimationClip();
        clip.name = clipName;
        clip.frameRate = 60f;
        SetVectorCurves(clip, value, value, 0f, 0.5f);
        SetLoop(clip, loop);
        return clip;
    }

    private static AnimationClip CreateTransitionClip(string clipName, Vector3 from, Vector3 to)
    {
        AnimationClip clip = new AnimationClip();
        clip.name = clipName;
        clip.frameRate = 60f;
        SetVectorCurves(clip, from, to, 0f, 1f);
        SetLoop(clip, false);
        return clip;
    }

    // Evidence candidate: root Transform.localPosition (attribute=1, type_id=4).
    // This curve is deliberately isolated here for Editor sampling/verification.
    private static void SetVectorCurves(AnimationClip clip, Vector3 from, Vector3 to, float start, float end)
    {
        clip.SetCurve("", typeof(Transform), "m_LocalPosition.x", Curve(from.x, to.x, start, end));
        clip.SetCurve("", typeof(Transform), "m_LocalPosition.y", Curve(from.y, to.y, start, end));
        clip.SetCurve("", typeof(Transform), "m_LocalPosition.z", Curve(from.z, to.z, start, end));
    }

    private static AnimationCurve Curve(float from, float to, float start, float end)
    {
        return new AnimationCurve(
            new Keyframe(start, from, 0f, 0f),
            new Keyframe(end, to, 0f, 0f));
    }

    private static void SetLoop(AnimationClip clip, bool loop)
    {
        SerializedObject serialized = new SerializedObject(clip);
        SerializedProperty settings = serialized.FindProperty("m_AnimationClipSettings");
        if (settings != null)
        {
            SerializedProperty loopTime = settings.FindPropertyRelative("m_LoopTime");
            if (loopTime != null) loopTime.boolValue = loop;
        }
        serialized.ApplyModifiedPropertiesWithoutUndo();
    }

    private static void SaveClip(AnimationClip clip, string path)
    {
        AssetDatabase.CreateAsset(clip, path);
    }

    private static void AssignControllerToBoardCamera(AnimatorController controller)
    {
        if (!System.IO.File.Exists(BoardScenePath))
        {
            Debug.LogWarning("[PVZ iOS] Board scene not found; controller asset generated but not assigned.");
            return;
        }

        var scene = UnityEditor.SceneManagement.EditorSceneManager.OpenScene(
            BoardScenePath, UnityEditor.SceneManagement.OpenSceneMode.Single);
        GameObject root = GameObject.Find("Camera");
        Transform camera = root == null ? null : root.transform.Find("Main Camera");
        if (camera == null)
        {
            Debug.LogWarning("[PVZ iOS] Camera/Main Camera missing; controller asset generated but not assigned.");
            return;
        }

        Animator animator = camera.GetComponent<Animator>();
        if (animator == null) animator = camera.gameObject.AddComponent<Animator>();
        animator.runtimeAnimatorController = controller;
        UnityEditor.SceneManagement.EditorSceneManager.SaveScene(scene);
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
#endif
