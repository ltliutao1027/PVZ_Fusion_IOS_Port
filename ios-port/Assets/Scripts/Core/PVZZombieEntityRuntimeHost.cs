namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Port-side zombie entity shell using the recovered shared GameEntity
    /// component/lifecycle boundary. Zombie-specific movement, attack, armor,
    /// eating, stun, and death-effect semantics are intentionally not guessed.
    /// </summary>
    public sealed class PVZZombieEntityRuntimeHost : PVZGameEntityRuntimeHost
    {
    }
}
