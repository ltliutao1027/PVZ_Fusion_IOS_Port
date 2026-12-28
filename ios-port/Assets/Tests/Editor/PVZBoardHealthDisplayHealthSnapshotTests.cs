using NUnit.Framework;
using PVZFusion.IOSPort.Core;
using UnityEngine;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZBoardHealthDisplayHealthSnapshotTests
    {
        private GameObject _entityObject;
        private GameObject _targetObject;

        [TearDown]
        public void TearDown()
        {
            if (_targetObject != null) Object.DestroyImmediate(_targetObject);
            if (_entityObject != null) Object.DestroyImmediate(_entityObject);
        }

        [Test]
        public void Snapshot_KeepsHealthArmorAndShieldAsSixIndependentValues()
        {
            _entityObject = new GameObject("health-snapshot-entity");
            _targetObject = new GameObject("health-snapshot-target");
            PVZGameEntityRuntimeHost entity = _entityObject.AddComponent<PVZGameEntityRuntimeHost>();
            PVZHealthComponentRuntime health = _entityObject.AddComponent<PVZHealthComponentRuntime>();
            PVZFirstArmorComponentRuntime armor = _entityObject.AddComponent<PVZFirstArmorComponentRuntime>();
            PVZSecondArmorComponentRuntime shield = _entityObject.AddComponent<PVZSecondArmorComponentRuntime>();
            PVZBoardHealthDisplayTargetRuntime target =
                _targetObject.AddComponent<PVZBoardHealthDisplayTargetRuntime>();

            Assert.IsTrue(health.RefreshArmor());
            Assert.IsTrue(health.Initialize(125f, 74.2f));
            Assert.IsTrue(armor.Initialize(40f, 12.2f));
            Assert.IsTrue(shield.Initialize(30f, 7.1f));
            Assert.IsTrue(target.Bind(health, armor, shield, null, null, null));

            PVZBoardHealthDisplayHealthSnapshot snapshot;
            Assert.IsTrue(target.TryGetHealthSnapshot(out snapshot));
            Assert.AreEqual(74.2f, snapshot.Health, 0.001f);
            Assert.AreEqual(125f, snapshot.MaxHealth, 0.001f);
            Assert.AreEqual(12.2f, snapshot.Armor, 0.001f);
            Assert.AreEqual(40f, snapshot.MaxArmor, 0.001f);
            Assert.AreEqual(7.1f, snapshot.Shield, 0.001f);
            Assert.AreEqual(30f, snapshot.MaxShield, 0.001f);
            Assert.AreEqual(75, snapshot.DisplayHealth);
            Assert.AreEqual(125, snapshot.DisplayMaxHealth);
            Assert.AreEqual(13, snapshot.DisplayArmor);
            Assert.AreEqual(40, snapshot.DisplayMaxArmor);
            Assert.AreEqual(8, snapshot.DisplayShield);
            Assert.AreEqual(30, snapshot.DisplayMaxShield);
            target.Detach();
        }

        [Test]
        public void Snapshot_UsesZeroPairsWhenArmorAndShieldAreMissing()
        {
            _entityObject = new GameObject("health-snapshot-no-armor-entity");
            _targetObject = new GameObject("health-snapshot-no-armor-target");
            PVZGameEntityRuntimeHost entity = _entityObject.AddComponent<PVZGameEntityRuntimeHost>();
            PVZHealthComponentRuntime health = _entityObject.AddComponent<PVZHealthComponentRuntime>();
            PVZBoardHealthDisplayTargetRuntime target =
                _targetObject.AddComponent<PVZBoardHealthDisplayTargetRuntime>();

            Assert.IsTrue(health.Initialize(90f, 45.5f));
            Assert.IsTrue(target.Bind(health, null, null, null, null, null));
            PVZBoardHealthDisplayHealthSnapshot snapshot;
            Assert.IsTrue(target.TryGetHealthSnapshot(out snapshot));

            Assert.AreEqual(0f, snapshot.Armor);
            Assert.AreEqual(0f, snapshot.MaxArmor);
            Assert.AreEqual(0f, snapshot.Shield);
            Assert.AreEqual(0f, snapshot.MaxShield);
            Assert.AreEqual(46, snapshot.DisplayHealth);
            target.Detach();
        }

        [Test]
        public void DisplayConversion_RoundsTowardPositiveInfinityAndMapsInfinityToIntMin()
        {
            Assert.AreEqual(2, PVZBoardHealthDisplayHealthSnapshot.ToNativeDisplayInteger(1.01f));
            Assert.AreEqual(-1, PVZBoardHealthDisplayHealthSnapshot.ToNativeDisplayInteger(-1.01f));
            Assert.AreEqual(int.MinValue, PVZBoardHealthDisplayHealthSnapshot.ToNativeDisplayInteger(float.PositiveInfinity));
            Assert.AreEqual(int.MinValue, PVZBoardHealthDisplayHealthSnapshot.ToNativeDisplayInteger(float.NegativeInfinity));
            Assert.AreEqual(int.MinValue, PVZBoardHealthDisplayHealthSnapshot.ToNativeDisplayInteger(float.NaN));
        }

        [Test]
        public void NoChangeComparison_UsesAllSixConvertedValues()
        {
            PVZBoardHealthDisplayHealthSnapshot first =
                new PVZBoardHealthDisplayHealthSnapshot(10.1f, 20f, 3f, 4f, 5f, 6f);
            PVZBoardHealthDisplayHealthSnapshot sameRoundedValues =
                new PVZBoardHealthDisplayHealthSnapshot(10.8f, 20f, 3.1f, 4f, 5f, 6f);
            PVZBoardHealthDisplayHealthSnapshot changedShield =
                new PVZBoardHealthDisplayHealthSnapshot(10.8f, 20f, 3.1f, 4f, 6f, 6f);

            Assert.IsTrue(first.HasSameDisplayValues(sameRoundedValues));
            Assert.IsFalse(first.HasSameDisplayValues(changedShield));
        }
    }
}