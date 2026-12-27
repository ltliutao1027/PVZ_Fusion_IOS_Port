using System;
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
            Assert.IsNotNull(method, "Expected lifecycle method: " + methodName);
            method.Invoke(host, null);
        }

        [Test]
        public void QuitAndDestroy_InvokeSaveCallbackAtMostOnce()
        {
            GameObject gameObject = new GameObject("LegacySceneLifetimeHost_SaveOnce");
            int saveCount = 0;
            try
            {
                LegacySceneLifetimeHost host = gameObject.AddComponent<LegacySceneLifetimeHost>();
                host.Configure(delegate { saveCount++; });

                InvokeLifecycle(host, "OnApplicationQuit");
                InvokeLifecycle(host, "OnDestroy");

                Assert.AreEqual(1, saveCount);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(gameObject);
            }
            Assert.AreEqual(1, saveCount);
        }

        [Test]
        public void SaveCallback_IsClearedBeforeInvocationAndCannotReenter()
        {
            GameObject gameObject = new GameObject("LegacySceneLifetimeHost_ReentrantSave");
            int saveCount = 0;
            try
            {
                LegacySceneLifetimeHost host = gameObject.AddComponent<LegacySceneLifetimeHost>();
                host.Configure(delegate
                {
                    saveCount++;
                    InvokeLifecycle(host, "OnDestroy");
                });

                InvokeLifecycle(host, "OnApplicationQuit");
                Assert.AreEqual(1, saveCount);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(gameObject);
            }
            Assert.AreEqual(1, saveCount);
        }

        [Test]
        public void Reconfigure_InstallsOneNewSaveAttempt()
        {
            GameObject gameObject = new GameObject("LegacySceneLifetimeHost_Reconfigure");
            int firstSaveCount = 0;
            int secondSaveCount = 0;
            try
            {
                LegacySceneLifetimeHost host = gameObject.AddComponent<LegacySceneLifetimeHost>();
                host.Configure(delegate { firstSaveCount++; });
                InvokeLifecycle(host, "OnDestroy");
                Assert.AreEqual(1, firstSaveCount);

                host.Configure(delegate { secondSaveCount++; });
                InvokeLifecycle(host, "OnApplicationQuit");
                InvokeLifecycle(host, "OnDestroy");

                Assert.AreEqual(1, firstSaveCount);
                Assert.AreEqual(1, secondSaveCount);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void MissingSaveCallback_DoesNotThrow()
        {
            GameObject gameObject = new GameObject("LegacySceneLifetimeHost_NoCallback");
            try
            {
                LegacySceneLifetimeHost host = gameObject.AddComponent<LegacySceneLifetimeHost>();
                Assert.DoesNotThrow(delegate { InvokeLifecycle(host, "OnApplicationQuit"); });
                Assert.DoesNotThrow(delegate { InvokeLifecycle(host, "OnDestroy"); });
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(gameObject);
            }
        }
    }
}
