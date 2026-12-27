using System;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Values recovered from NewPVZ.BoardStatus.
    /// </summary>
    public enum PVZBoardStatus
    {
        Cutscene = 0,
        Selecting = 1,
        InGame = 2,
        Pause = 3,
        Victory = 4,
        Defeat = 5
    }

    /// <summary>
    /// Port-side Board loss-policy adapter. It reproduces verified guards,
    /// status write, and ordered injectable native defeat side effects.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZBoardRuntimeHost : MonoBehaviour
    {
        public event Action<PVZBoardRuntimeHost, PVZZombieEntityRuntimeHost>
            DefeatTransitionRequested;

        [SerializeField] private PVZBoardDefeatServiceAdapter defeatServiceAdapter;
        [SerializeField] private PVZBoardAudioRuntime audioRuntime;
        [SerializeField] private PVZBoardHealthDisplayRuntime healthDisplayRuntime;
        [SerializeField] private PVZBoardMenuRuntime menuRuntime;

        public PVZBoardDefeatTransitionEffects DefeatEffects { get; set; }
        public PVZBoardInputRuntime BoardInput { get; private set; }
        public PVZLevelDataRuntime LevelData { get; set; }

        public PVZBoardStatus Status { get; private set; }
        public bool IsExiting { get; private set; }
        public int ColumnBoundary { get; private set; }
        public bool HasColumnBoundary { get; private set; }

        protected void Awake()
        {
            if (BoardInput == null)
                BoardInput = new PVZBoardInputRuntime();

            if (DefeatEffects == null)
                DefeatEffects = PVZBoardDefeatTransitionEffects.CreateUnityDefaults();

            if (defeatServiceAdapter != null)
                BindDefeatServiceAdapter(defeatServiceAdapter);

            if (healthDisplayRuntime != null)
                BindHealthDisplayRuntime(healthDisplayRuntime);

            if (audioRuntime != null)
            {
                DefeatEffects.PauseMusic = delegate { audioRuntime.PauseMusic(); };
                DefeatEffects.PlayRollInSound = delegate { audioRuntime.PlayRollInSound(); };
            }

            if (menuRuntime != null)
            {
                DefeatEffects.PopAllMenus = delegate { menuRuntime.PopAll(); };
                DefeatEffects.PushLoseMenu = delegate { menuRuntime.TryPushLoseMenu(); };
                DefeatEffects.BindLoseMenuToBoard = delegate { menuRuntime.BindCurrentLoseMenu(this); };
            }

        }

        public void BindHealthDisplayRuntime(PVZBoardHealthDisplayRuntime runtime)
        {
            healthDisplayRuntime = runtime;
            if (DefeatEffects == null)
                DefeatEffects = PVZBoardDefeatTransitionEffects.CreateUnityDefaults();
            DefeatEffects.DisposeHealthDisplay = runtime == null
                ? null
                : delegate { runtime.Dispose(); };
        }

        public void BindDefeatServiceAdapter(PVZBoardDefeatServiceAdapter adapter)
        {
            if (adapter == null)
                throw new ArgumentNullException("adapter");

            if (DefeatEffects == null)
                DefeatEffects = PVZBoardDefeatTransitionEffects.CreateUnityDefaults();

            DefeatEffects.ResetBoardInput = adapter.ResetBoardInput;
            DefeatEffects.DisposeHealthDisplay = adapter.DisposeHealthDisplay;
            DefeatEffects.PauseMusic = adapter.PauseMusic;
            DefeatEffects.NotifyLevelDataOfLoss = adapter.NotifyLevelDataOfLoss;
            DefeatEffects.PopAllMenus = adapter.PopAllMenus;
            DefeatEffects.PushLoseMenu = adapter.PushLoseMenu;
            DefeatEffects.BindLoseMenuToBoard = adapter.BindLoseMenuToBoard;
            DefeatEffects.PlayRollInSound = adapter.PlayRollInSound;
        }

        public void SetRuntimeState(PVZBoardStatus status, bool isExiting)
        {
            Status = status;
            IsExiting = isExiting;
        }

        public bool SetColumnBoundary(int boundary)
        {
            if (boundary < 0) return false;
            ColumnBoundary = boundary;
            HasColumnBoundary = true;
            return true;
        }

        /// <summary>
        /// Mirrors the verified TryLoseFromZombie guards:
        /// not exiting, non-null threat zombie, AI team, then InGame -> Defeat.
        /// An already-defeated board returns true; other statuses return false.
        /// The event represents native follow-up side effects, not their completion.
        /// </summary>
        public bool TryLoseFromZombie(PVZZombieEntityRuntimeHost zombie)
        {
            if (IsExiting || zombie == null || !zombie.IsThreat ||
                zombie.Team != PVZEntityTeam.AI)
                return false;

            if (Status == PVZBoardStatus.Defeat)
                return true;

            if (Status != PVZBoardStatus.InGame)
                return false;

            Status = PVZBoardStatus.Defeat;
            if (DefeatEffects != null)
                DefeatEffects.Execute(this, zombie);
            Action<PVZBoardRuntimeHost, PVZZombieEntityRuntimeHost> callback =
                DefeatTransitionRequested;
            if (callback != null)
                callback(this, zombie);
            return Status == PVZBoardStatus.Defeat;
        }

        protected void OnDestroy()
        {
            DefeatTransitionRequested = null;
            DefeatEffects = null;
            BoardInput = null;
            LevelData = null;
            defeatServiceAdapter = null;
            audioRuntime = null;
            healthDisplayRuntime = null;
            menuRuntime = null;
        }
    }
}
