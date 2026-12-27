using System.Reflection;
using NUnit.Framework;
using UnityEngine;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class LegacySceneLifetimeHostTests
    {
        private static void InvokeLifecycle(LegacySceneLifetimeHost host, string methodName)
        {
            MethodInfo method = typeof(LegacySceneLifetimeHost).GetMethod(
                methodName, BindingFlags.Instance | BindingFlags.NonPublic);
            Assert.IsNotNull(method);
            method.Invoke(host, null);
        }

        [Test]
        public void QuitAndDestroy_InvokeSaveCallbackAtMostOnce()
        {
            GameObject go = new GameObject("LifetimeHost_SaveOnce");
            int saves = 0;
            try
            {
                LegacySceneLifetimeHost host = go.AddComponent<LegacySceneLifetimeHost>();
                host.Configure(delegate { saves++; });
                InvokeLifecycle(host, "OnApplicationQuit");
                InvokeLifecycle(host, "OnDestroy");
                Assert.AreEqual(1, saves);
            }
            finally { Object.DestroyImmediate(go); }
        }

        [Test]
        public void SaveCallback_CannotReenter()
        {
            GameObject go = new GameObject("LifetimeHost_Reentrant");
            int saves = 0;
            try
            {
                LegacySceneLifetimeHost host = go.AddComponent<LegacySceneLifetimeHost>();
                host.Configure(delegate { saves++; InvokeLifecycle(host, "OnDestroy"); });
                InvokeLifecycle(host, "OnApplicationQuit");
                Assert.AreEqual(1, saves);
            }
            finally { Object.DestroyImmediate(go); }
        }

        [Test]
        public void Reconfigure_InstallsOneNewSaveAttempt()
        {
            GameObject go = new GameObject("LifetimeHost_Reconfigure");
            int first = 0, second = 0;
            try
            {
                LegacySceneLifetimeHost host = go.AddComponent<LegacySceneLifetimeHost>();
                host.Configure(delegate { first++; });
                InvokeLifecycle(host, "OnDestroy");
                host.Configure(delegate { second++; });
                InvokeLifecycle(host, "OnApplicationQuit");
                InvokeLifecycle(host, "OnDestroy");
                Assert.AreEqual(1, first);
                Assert.AreEqual(1, second);
            }
            finally { Object.DestroyImmediate(go); }
        }

        [Test]
        public void MissingCallback_DoesNotThrow()
        {
            GameObject go = new GameObject("LifetimeHost_NoCallback");
            try
            {
                LegacySceneLifetimeHost host = go.AddComponent<LegacySceneLifetimeHost>();
                Assert.DoesNotThrow(delegate { InvokeLifecycle(host, "OnApplicationQuit"); });
                Assert.DoesNotThrow(delegate { InvokeLifecycle(host, "OnDestroy"); });
            }
            finally { Object.DestroyImmediate(go); }
        }
    }
}
