namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Port-side LoseMenu binding. Visual layout and serialized assets belong
    /// to the assigned prefab; this component only owns the Board relationship.
    /// </summary>
    public sealed class PVZLoseMenuRuntime : PVZBaseMenuRuntime
    {
        public PVZBoardRuntimeHost BoundBoard { get; private set; }

        public bool BindBoard(PVZBoardRuntimeHost board)
        {
            if (board == null) return false;
            BoundBoard = board;
            return true;
        }

        public override void OnMenuPopped()
        {
            BoundBoard = null;
        }
    }
}
