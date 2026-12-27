using System;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Injectable ports for the ordered native Board.TryLoseFromZombie
    /// post-status side effects. Null hooks are intentional no-ops until the
    /// corresponding Unity service has been reconstructed.
    /// </summary>
    public sealed class PVZBoardDefeatTransitionEffects
    {
        /// <summary>
        /// Creates the verified Unity-native time-scale operation. Other services
        /// remain unbound until their concrete runtime adapters are available.
        /// </summary>
        public static PVZBoardDefeatTransitionEffects CreateUnityDefaults()
        {
            return new PVZBoardDefeatTransitionEffects
            {
                ResetBoardInput = delegate(PVZBoardRuntimeHost board, PVZZombieEntityRuntimeHost zombie)
                {
                    if (board.BoardInput != null)
                        board.BoardInput.ChangeInputType(PVZBoardInputType.None, null);
                },
                PauseScaledTime = delegate { UnityEngine.Time.timeScale = 0f; },
                NotifyLevelDataOfLoss = delegate(PVZBoardRuntimeHost board, PVZZombieEntityRuntimeHost zombie)
                {
                    if (board.LevelData != null)
                        board.LevelData.OnBoardLose(board);
                }
            };
        }
        public Action<PVZBoardRuntimeHost, PVZZombieEntityRuntimeHost> ResetBoardInput { get; set; }
        public Action<PVZBoardRuntimeHost, PVZZombieEntityRuntimeHost> PauseScaledTime { get; set; }
        public Action<PVZBoardRuntimeHost, PVZZombieEntityRuntimeHost> DisposeHealthDisplay { get; set; }
        public Action<PVZBoardRuntimeHost, PVZZombieEntityRuntimeHost> PauseMusic { get; set; }
        public Action<PVZBoardRuntimeHost, PVZZombieEntityRuntimeHost> NotifyLevelDataOfLoss { get; set; }
        public Action<PVZBoardRuntimeHost, PVZZombieEntityRuntimeHost> PopAllMenus { get; set; }
        public Action<PVZBoardRuntimeHost, PVZZombieEntityRuntimeHost> PushLoseMenu { get; set; }
        public Action<PVZBoardRuntimeHost, PVZZombieEntityRuntimeHost> BindLoseMenuToBoard { get; set; }
        public Action<PVZBoardRuntimeHost, PVZZombieEntityRuntimeHost> PlayRollInSound { get; set; }

        public void Execute(PVZBoardRuntimeHost board, PVZZombieEntityRuntimeHost zombie)
        {
            if (board == null) throw new ArgumentNullException("board");
            if (zombie == null) throw new ArgumentNullException("zombie");

            Invoke(ResetBoardInput, board, zombie);
            Invoke(PauseScaledTime, board, zombie);
            Invoke(DisposeHealthDisplay, board, zombie);
            Invoke(PauseMusic, board, zombie);
            Invoke(NotifyLevelDataOfLoss, board, zombie);
            Invoke(PopAllMenus, board, zombie);
            Invoke(PushLoseMenu, board, zombie);
            Invoke(BindLoseMenuToBoard, board, zombie);
            Invoke(PlayRollInSound, board, zombie);
        }

        private static void Invoke(
            Action<PVZBoardRuntimeHost, PVZZombieEntityRuntimeHost> callback,
            PVZBoardRuntimeHost board,
            PVZZombieEntityRuntimeHost zombie)
        {
            if (callback != null) callback(board, zombie);
        }
    }
}
