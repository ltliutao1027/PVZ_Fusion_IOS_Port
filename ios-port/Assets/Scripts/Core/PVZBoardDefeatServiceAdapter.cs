using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Scene-facing service contract for recovered Board defeat side effects.
    /// A concrete scene adapter must bind actual input, UI, audio and level
    /// services; this abstract contract intentionally supplies no fake behavior.
    /// </summary>
    public abstract class PVZBoardDefeatServiceAdapter : MonoBehaviour
    {
        public abstract void ResetBoardInput(PVZBoardRuntimeHost board, PVZZombieEntityRuntimeHost zombie);
        public abstract void DisposeHealthDisplay(PVZBoardRuntimeHost board, PVZZombieEntityRuntimeHost zombie);
        public abstract void PauseMusic(PVZBoardRuntimeHost board, PVZZombieEntityRuntimeHost zombie);
        public abstract void NotifyLevelDataOfLoss(PVZBoardRuntimeHost board, PVZZombieEntityRuntimeHost zombie);
        public abstract void PopAllMenus(PVZBoardRuntimeHost board, PVZZombieEntityRuntimeHost zombie);
        public abstract void PushLoseMenu(PVZBoardRuntimeHost board, PVZZombieEntityRuntimeHost zombie);
        public abstract void BindLoseMenuToBoard(PVZBoardRuntimeHost board, PVZZombieEntityRuntimeHost zombie);
        public abstract void PlayRollInSound(PVZBoardRuntimeHost board, PVZZombieEntityRuntimeHost zombie);
    }
}
