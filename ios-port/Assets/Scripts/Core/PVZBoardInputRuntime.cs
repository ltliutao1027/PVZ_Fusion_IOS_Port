namespace PVZFusion.IOSPort.Core
{
    /// <summary>InputType values recovered from NewPVZ.Game.BoardInput.</summary>
    public enum PVZBoardInputType
    {
        None = 0,
        Planting = 1,
        Planting_zombie = 2,
        Shovel = 3,
        Glove = 4,
        Fertilizer = 5,
        FusionShortcut = 6
    }

    /// <summary>
    /// Board-owned input mode state. Only the native None transition used by
    /// Board defeat is implemented until the six concrete input items are ported.
    /// </summary>
    [System.Serializable]
    public sealed class PVZBoardInputRuntime
    {
        public PVZBoardInputType CurrentInputType { get; private set; }

        public bool ChangeInputType(PVZBoardInputType inputType, object context)
        {
            if (inputType != PVZBoardInputType.None)
                return false;

            CurrentInputType = PVZBoardInputType.None;
            return true;
        }
    }
}
