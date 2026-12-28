using System.Collections.Generic;
using NUnit.Framework;
using UnityEngine;
using PVZFusion.IOSPort.Core;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZDispatchProbeComponent : PVZEntityComponentRuntime
    {
        public static readonly List<string> Calls = new List<string>();
        public string key;
        public PVZEntityComponentRuntime detachOnUpdate;

        protected override void OnAttached()
        {
            RegisterNotice(17);
        }

        protected override void OnUpdate(float deltaTime)
        {
            Calls.Add(key + ":update:" + deltaTime);
            if (detachOnUpdate != null)
                Entity.DetachComponent(detachOnUpdate);
        }

        protected override void OnNotice(int noticeType)
        {
            Calls.Add(key + ":notice:" + noticeType);
        }
    }

    public sealed class PVZEntityComponentDispatchTests
    {
        [SetUp]
        public void SetUp() { PVZDispatchProbeComponent.Calls.Clear(); }

        [Test]
        public void DispatchUpdate_PreservesOrderAndSkipsPeerDetachedDuringDispatch()
        {
            GameObject owner = new GameObject("DispatchOwner");
            owner.SetActive(false);
            try
            {
                PVZGameEntityRuntimeHost entity = owner.AddComponent<PVZGameEntityRuntimeHost>();
                PVZDispatchProbeComponent first = owner.AddComponent<PVZDispatchProbeComponent>();
                PVZDispatchProbeComponent second = owner.AddComponent<PVZDispatchProbeComponent>();
                PVZDispatchProbeComponent third = owner.AddComponent<PVZDispatchProbeComponent>();
                first.key = "first"; second.key = "second"; third.key = "third";
                first.detachOnUpdate = second;
                Assert.IsTrue(entity.AttachComponent(first));
                Assert.IsTrue(entity.AttachComponent(second));
                Assert.IsTrue(entity.AttachComponent(third));

                entity.DispatchUpdate(0.25f);

                CollectionAssert.AreEqual(new[] { "first:update:0.25", "third:update:0.25" },
                    PVZDispatchProbeComponent.Calls);
                Assert.IsNull(second.Entity);
            }
            finally { Object.DestroyImmediate(owner); }
        }

        [Test]
        public void DispatchNotice_UsesRawValueAndRegistrationOrder()
        {
            GameObject owner = new GameObject("NoticeOwner");
            owner.SetActive(false);
            try
            {
                PVZGameEntityRuntimeHost entity = owner.AddComponent<PVZGameEntityRuntimeHost>();
                PVZDispatchProbeComponent first = owner.AddComponent<PVZDispatchProbeComponent>();
                PVZDispatchProbeComponent second = owner.AddComponent<PVZDispatchProbeComponent>();
                first.key = "first"; second.key = "second";
                Assert.IsTrue(entity.AttachComponent(first));
                Assert.IsTrue(entity.AttachComponent(second));

                entity.DispatchNotice(17);
                entity.DispatchNotice(4);

                CollectionAssert.AreEqual(new[] { "first:notice:17", "second:notice:17" },
                    PVZDispatchProbeComponent.Calls);
            }
            finally { Object.DestroyImmediate(owner); }
        }

        [Test]
        public void DispatchNotice_DetachedComponentLosesSubscription()
        {
            GameObject owner = new GameObject("NoticeDetachOwner");
            owner.SetActive(false);
            try
            {
                PVZGameEntityRuntimeHost entity = owner.AddComponent<PVZGameEntityRuntimeHost>();
                PVZDispatchProbeComponent component = owner.AddComponent<PVZDispatchProbeComponent>();
                component.key = "probe";
                Assert.IsTrue(entity.AttachComponent(component));
                Assert.IsTrue(entity.DetachComponent(component));
                entity.DispatchNotice(17);
                Assert.IsEmpty(PVZDispatchProbeComponent.Calls);
            }
            finally { Object.DestroyImmediate(owner); }
        }

        [Test]
        public void DispatchUpdate_RejectsInvalidDeltaAndRemovedEntity()
        {
            GameObject owner = new GameObject("InvalidDeltaOwner");
            owner.SetActive(false);
            try
            {
                PVZGameEntityRuntimeHost entity = owner.AddComponent<PVZGameEntityRuntimeHost>();
                PVZDispatchProbeComponent component = owner.AddComponent<PVZDispatchProbeComponent>();
                component.key = "probe";
                Assert.IsTrue(entity.AttachComponent(component));
                entity.DispatchUpdate(float.NaN);
                entity.DispatchUpdate(-1f);
                Assert.IsTrue(entity.NotifyRemoved());
                entity.DispatchUpdate(0.1f);
                entity.DispatchNotice(4);
                Assert.IsEmpty(PVZDispatchProbeComponent.Calls);
            }
            finally { Object.DestroyImmediate(owner); }
        }
    }
}
