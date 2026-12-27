using System.Reflection;
using System.Threading.Tasks;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class LegacySceneLifecycleBridgeTests
    {
        private sealed class GameAPP : MonoBehaviour
        {
            public static GameAPP Instance;
        }

        private sealed class SaveInfo : MonoBehaviour
        {
            public static int SaveCount;

            public void SavePlayerData()
            {
                SaveCount++;
            }
        }

        [Test]
        public void BindLegacyApp_MovesSingletonAndBindsSaveCallbackOnce()
        {
            GameObject legacyObject = new GameObject("LegacyApp_Test");
            Scene destination = SceneManager.CreateScene("LegacySceneLifecycleBridge_Test");
            try
            {
                GameAPP app = legacyObject.AddComponent<GameAPP>();
                legacyObject.AddComponent<SaveInfo>();
                GameAPP.Instance = app;
                SaveInfo.SaveCount = 0;

                MethodInfo bind = typeof(LegacySceneLifecycleBridge).GetMethod(
                    "BindLegacyApp", BindingFlags.Static | BindingFlags.NonPublic);
                Assert.IsNotNull(bind);
                bind.Invoke(null, new object[] { destination });

                Assert.AreEqual(destination, legacyObject.scene);
                LegacySceneLifetimeHost host = legacyObject.GetComponent<LegacySceneLifetimeHost>();
                Assert.IsNotNull(host, "Bridge should attach the save-once lifetime host.");

                MethodInfo quit = typeof(LegacySceneLifetimeHost).GetMethod(
                    "OnApplicationQuit", BindingFlags.Instance | BindingFlags.NonPublic);
                MethodInfo destroy = typeof(LegacySceneLifetimeHost).GetMethod(
                    "OnDestroy", BindingFlags.Instance | BindingFlags.NonPublic);
                Assert.IsNotNull(quit);
                Assert.IsNotNull(destroy);

                quit.Invoke(host, null);
                destroy.Invoke(host, null);
                Assert.AreEqual(1, SaveInfo.SaveCount);
            }
            finally
            {
                GameAPP.Instance = null;
                Object.DestroyImmediate(legacyObject);
                if (destination.IsValid() && destination.isLoaded)
                {
                    AsyncOperation unload = SceneManager.UnloadSceneAsync(destination);
                    if (unload != null)
                        while (!unload.isDone) { }
                }
            }
        }
    }
}
