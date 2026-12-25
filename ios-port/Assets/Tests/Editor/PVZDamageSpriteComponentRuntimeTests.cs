using NUnit.Framework;
using PVZFusion.IOSPort.Core;
using UnityEngine;
namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZDamageSpriteComponentRuntimeTests
    {
        private GameObject _root;
        private PVZDamageSpriteComponentRuntime _damageSprite;
        [SetUp]
        public void SetUp()
        {
            _root = new GameObject("damage-sprite-test-root");
            GameObject visual = new GameObject("visual");
            visual.transform.SetParent(_root.transform);
            visual.AddComponent<SpriteRenderer>();
            _damageSprite = _root.AddComponent<PVZDamageSpriteComponentRuntime>();
            _damageSprite.VisualRoot = _root.transform;
            _damageSprite.RendererPath = "visual";
            Assert.IsTrue(_damageSprite.RefreshVisualBinding());
        }
        [TearDown]
        public void TearDown() { if (_root != null) Object.DestroyImmediate(_root); }
        [Test]
        public void ConstructorThreshold_IsNegativeInfinity()
        {
            Assert.IsTrue(float.IsNegativeInfinity(_damageSprite.CurrentThreshold));
        }
        [Test]
        public void InitialRefresh_DoesNotCountAsDamageTransition()
        {
            _damageSprite.Stages = new[] { new PVZDamageSpriteStageRuntime { MaxHealthRatio = 0.5f } };
            Assert.IsTrue(_damageSprite.ApplyHealth(80f, 100f, 0.016f));
            Assert.IsFalse(_damageSprite.LastApplyWasDamageTransition);
            Assert.IsTrue(float.IsPositiveInfinity(_damageSprite.CurrentThreshold));
        }
        [Test]
        public void CrossingToLowerThreshold_ReportsDamageTransition()
        {
            _damageSprite.StrictThresholds = true;
            _damageSprite.Stages = new[] { new PVZDamageSpriteStageRuntime { MaxHealthRatio = 0.5f } };
            _damageSprite.ApplyHealth(80f, 100f, 0.016f);
            Assert.IsTrue(_damageSprite.ApplyHealth(40f, 100f, 0.016f));
            Assert.IsTrue(_damageSprite.LastApplyWasDamageTransition);
            Assert.AreEqual(0.5f, _damageSprite.CurrentThreshold);
        }
        [Test]
        public void RecoveryToHigherThreshold_DoesNotReportDamageTransition()
        {
            _damageSprite.StrictThresholds = true;
            _damageSprite.Stages = new[]
            {
                new PVZDamageSpriteStageRuntime { MaxHealthRatio = 0.5f },
                new PVZDamageSpriteStageRuntime { MaxHealthRatio = 0.8f }
            };
            _damageSprite.ApplyHealth(40f, 100f, 0.016f);
            Assert.AreEqual(0.5f, _damageSprite.CurrentThreshold);
            _damageSprite.ApplyHealth(70f, 100f, 0.016f);
            Assert.IsFalse(_damageSprite.LastApplyWasDamageTransition);
            Assert.AreEqual(0.8f, _damageSprite.CurrentThreshold);
        }
        [Test]
        public void SameThresholdAndZeroDeltaTime_DoNotReportDamageTransition()
        {
            _damageSprite.StrictThresholds = true;
            _damageSprite.Stages = new[] { new PVZDamageSpriteStageRuntime { MaxHealthRatio = 0.5f } };
            _damageSprite.ApplyHealth(40f, 100f, 0.016f);
            Assert.IsFalse(_damageSprite.LastApplyWasDamageTransition);
            _damageSprite.ApplyHealth(30f, 100f, 0f);
            Assert.IsFalse(_damageSprite.LastApplyWasDamageTransition);
        }
    }
}