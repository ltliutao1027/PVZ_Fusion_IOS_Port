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
    /// Board-owned active input mode and context. This is a state boundary only;
    /// concrete mode behavior is implemented by dedicated dispatchers.
    /// </summary>
    [System.Serializable]
    public sealed class PVZBoardInputRuntime
    {
        public PVZBoardInputType CurrentInputType { get; private set; }
        public object CurrentContext { get; private set; }

        public bool ChangeInputType(PVZBoardInputType inputType, object context)
        {
            if (!System.Enum.IsDefined(typeof(PVZBoardInputType), inputType))
                return false;

            CurrentInputType = inputType;
            CurrentContext = inputType == PVZBoardInputType.None ? null : context;
            return true;
        }
    }
}
