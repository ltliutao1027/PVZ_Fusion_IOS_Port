using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Optional scene-wired implementation of the recovered AudioManager calls.
    /// The source and clip are deliberately Inspector-assigned: native asset
    /// mapping has not yet been proven by the serialized scene inventory.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PVZBoardAudioRuntime : MonoBehaviour
    {
        [SerializeField] private AudioSource musicSource;
        [SerializeField] private AudioSource effectsSource;
        [SerializeField] private AudioClip rollInClip;

        public bool PauseMusic()
        {
            if (musicSource == null)
                return false;

            musicSource.Pause();
            return true;
        }

        public bool PlayRollInSound()
        {
            if (effectsSource == null || rollInClip == null)
                return false;

            effectsSource.PlayOneShot(rollInClip, 0.5f);
            return true;
        }
    }
}
