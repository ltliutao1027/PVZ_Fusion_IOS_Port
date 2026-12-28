using NUnit.Framework;
using PVZFusion.IOSPort.Core;
using UnityEngine;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZAnimComponentRuntimeTests
    {
        [Test]
        public void FixedStep_MovesEntityOnlyAfterConfiguredSquaredThreshold()
        {
            GameObject entityObject = new GameObject("AnimComponentEntity");
            entityObject.SetActive(false);
            try
            {
                Rigidbody2D body = entityObject.AddComponent<Rigidbody2D>();
                PVZPlantEntityRuntimeHost host =
                    entityObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZMovementComponentRuntime movement =
                    entityObject.AddComponent<PVZMovementComponentRuntime>();
                PVZAnimComponentRuntime animation =
                    entityObject.AddComponent<PVZAnimComponentRuntime>();

                Assert.IsTrue(animation.ConfigureRootMotionSquaredThreshold(0.04f));
                Assert.IsTrue(host.AttachComponent(movement));
                Assert.IsTrue(host.AttachComponent(animation));
                Assert.IsTrue(animation.AccumulateRootMotionDelta(
                    new Vector2(0.1f, 0f)));

                host.DispatchFixedUpdate(0.02f);
                Assert.AreEqual(Vector2.zero, body.position);
                Assert.AreEqual(new Vector2(0.1f, 0f),
                    animation.AccumulatedRootMotionDelta);

                Assert.IsTrue(animation.AccumulateRootMotionDelta(
                    new Vector2(0.2f, 0f)));
                host.DispatchFixedUpdate(0.02f);

                Assert.AreEqual(new Vector2(0.3f, 0f), body.position);
                Assert.AreEqual(Vector2.zero,
                    animation.AccumulatedRootMotionDelta);
            }
            finally
            {
                Object.DestroyImmediate(entityObject);
            }
        }

        [Test]
        public void Initializer_AttachesAnimationAdapterBeforeMovementComponent()
        {
            GameObject plantObject = new GameObject("AnimFirstPlant");
            GameObject templates = new GameObject("AnimFirstTemplates");
            plantObject.SetActive(false);
            templates.SetActive(false);
            PVZPlantRuntimeComponentProfile profile =
                ScriptableObject.CreateInstance<PVZPlantRuntimeComponentProfile>();
            try
            {
                plantObject.AddComponent<Rigidbody2D>();
                PVZPlantEntityRuntimeHost host =
                    plantObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZAnimComponentRuntime animationTemplate =
                    templates.AddComponent<PVZAnimComponentRuntime>();
                PVZMovementComponentRuntime movementTemplate =
                    templates.AddComponent<PVZMovementComponentRuntime>();
                profile.animationComponentTemplate = animationTemplate;
                profile.componentTemplates =
                    new PVZEntityComponentRuntime[] { movementTemplate };

                string error;
                Assert.IsTrue(PVZPlantRuntimeComponentInitializer.TryInitialize(
                    host, profile, out error), error);

                PVZEntityComponentRuntime[] attached =
                    plantObject.GetComponents<PVZEntityComponentRuntime>();
                Assert.AreEqual(2, attached.Length);
                Assert.IsInstanceOf<PVZAnimComponentRuntime>(attached[0]);
                Assert.IsInstanceOf<PVZMovementComponentRuntime>(attached[1]);
                Assert.AreSame(host, attached[0].Entity);
                Assert.AreSame(host, attached[1].Entity);
            }
            finally
            {
                Object.DestroyImmediate(profile);
                Object.DestroyImmediate(plantObject);
                Object.DestroyImmediate(templates);
            }
        }

        [Test]
        public void ConfigureRootMotionSquaredThreshold_RejectsInvalidValues()
        {
            GameObject entityObject = new GameObject("AnimThresholdValidation");
            try
            {
                PVZAnimComponentRuntime animation =
                    entityObject.AddComponent<PVZAnimComponentRuntime>();
                Assert.IsFalse(animation.ConfigureRootMotionSquaredThreshold(-1f));
                Assert.IsFalse(animation.ConfigureRootMotionSquaredThreshold(float.NaN));
                Assert.IsFalse(animation.HasRootMotionThreshold);
                Assert.IsTrue(animation.ConfigureRootMotionSquaredThreshold(0f));
                Assert.IsTrue(animation.HasRootMotionThreshold);
            }
            finally
            {
                Object.DestroyImmediate(entityObject);
            }
        }
    }
}
