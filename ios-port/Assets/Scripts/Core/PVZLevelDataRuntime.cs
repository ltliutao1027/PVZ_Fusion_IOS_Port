namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Port-side base for level-specific Board loss callbacks. Concrete level
    /// runtimes override OnBoardLose so normal virtual dispatch is preserved.
    /// </summary>
    public class PVZLevelDataRuntime
    {
        public virtual void OnBoardLose(PVZBoardRuntimeHost board)
        {
        }
    }
}
