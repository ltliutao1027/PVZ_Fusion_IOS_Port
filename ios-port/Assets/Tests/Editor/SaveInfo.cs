using UnityEngine;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class SaveInfo : MonoBehaviour
    {
        public static int SaveCount;

        public void SavePlayerData()
        {
            SaveCount++;
        }
    }
}
