using System.Collections.Generic;
using NUnit.Framework;
using UnityEngine;
using PVZFusion.IOSPort.Core;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZInitializerTestComponent : PVZEntityComponentRuntime
    {
        public static readonly List<int> AttachOrder = new List<int>();
        public int order;
        public int configuredValue;

        protected override void OnAttached()
        {
            AttachOrder.Add(order);
        }
    }

    public sealed class PVZInitializerTestCondition : PVZPlantRuntimeComponentCondition
    {
        public bool result;

        public override bool IsMet(PVZPlantEntityRuntimeHost plant)
        {
            return result && plant != null && !plant.IsRemoved;
        }
    }

    public sealed class PVZPlantRuntimeComponentInitializerTests
    {
        [SetUp]
        public void SetUp()
        {
            PVZInitializerTestComponent.AttachOrder.Clear();
        }

        [Test]
        public void TryInitialize_AttachesAnimationThenConfiguredThenSatisfiedConditionalComponents()
        {
            GameObject plantObject = new GameObject("InactivePlant");
            GameObject templates = new GameObject("ComponentTemplates");
            templates.SetActive(false);
            plantObject.SetActive(false);
            PVZPlantRuntimeComponentProfile profile =
                ScriptableObject.CreateInstance<PVZPlantRuntimeComponentProfile>();
            PVZInitializerTestCondition condition =
                ScriptableObject.CreateInstance<PVZInitializerTestCondition>();
            condition.result = true;

            try
            {
                PVZPlantEntityRuntimeHost plant =
                    plantObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZInitializerTestComponent animation =
                    templates.AddComponent<PVZInitializerTestComponent>();
                animation.order = 1;
                animation.configuredValue = 11;
                PVZInitializerTestComponent regular =
                    templates.AddComponent<PVZInitializerTestComponent>();
                regular.order = 2;
                regular.configuredValue = 22;
                PVZInitializerTestComponent conditional =
                    templates.AddComponent<PVZInitializerTestComponent>();
                conditional.order = 3;
                conditional.configuredValue = 33;
                PVZInitializerTestComponent skipped =
                    templates.AddComponent<PVZInitializerTestComponent>();
                skipped.order = 4;

                PVZInitializerTestCondition falseCondition =
                    ScriptableObject.CreateInstance<PVZInitializerTestCondition>();
                falseCondition.result = false;
                profile.animationComponentTemplate = animation;
                profile.componentTemplates = new PVZEntityComponentRuntime[] { regular };
                profile.conditionalComponents = new[]
                {
                    new PVZConditionalRuntimeComponentTemplate
                    {
                        condition = condition,
                        componentTemplate = conditional
                    },
                    new PVZConditionalRuntimeComponentTemplate
                    {
                        condition = falseCondition,
                        componentTemplate = skipped
                    }
                };

                string error;
                Assert.IsTrue(PVZPlantRuntimeComponentInitializer.TryInitialize(
                    plant, profile, out error), error);
                Assert.IsNull(error);
                CollectionAssert.AreEqual(new[] { 1, 2, 3 },
                    PVZInitializerTestComponent.AttachOrder);
                Assert.AreEqual(3, plant.ComponentCount);

                PVZEntityComponentRuntime[] runtime =
                    plantObject.GetComponents<PVZEntityComponentRuntime>();
                Assert.AreEqual(3, runtime.Length);
                Assert.AreNotSame(animation, runtime[0]);
                Assert.AreNotSame(regular, runtime[1]);
                Assert.AreNotSame(conditional, runtime[2]);
                Assert.AreEqual(11, ((PVZInitializerTestComponent)runtime[0]).configuredValue);
                Assert.AreEqual(22, ((PVZInitializerTestComponent)runtime[1]).configuredValue);
                Assert.AreEqual(33, ((PVZInitializerTestComponent)runtime[2]).configuredValue);
                for (int i = 0; i < runtime.Length; i++)
                    Assert.AreSame(plant, runtime[i].Entity);

                Object.DestroyImmediate(falseCondition);
            }
            finally
            {
                Object.DestroyImmediate(profile);
                Object.DestroyImmediate(condition);
                Object.DestroyImmediate(plantObject);
                Object.DestroyImmediate(templates);
            }
        }

        [Test]
        public void TryInitialize_RejectsActivePlantWithoutCreatingComponents()
        {
            GameObject plantObject = new GameObject("ActivePlant");
            GameObject templates = new GameObject("ComponentTemplates");
            PVZPlantRuntimeComponentProfile profile =
                ScriptableObject.CreateInstance<PVZPlantRuntimeComponentProfile>();
            try
            {
                PVZPlantEntityRuntimeHost plant =
                    plantObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZInitializerTestComponent template =
                    templates.AddComponent<PVZInitializerTestComponent>();
                profile.componentTemplates = new PVZEntityComponentRuntime[] { template };

                string error;
                Assert.IsFalse(PVZPlantRuntimeComponentInitializer.TryInitialize(
                    plant, profile, out error));
                StringAssert.Contains("inactive", error);
                Assert.AreEqual(0, plant.ComponentCount);
            }
            finally
            {
                Object.DestroyImmediate(profile);
                Object.DestroyImmediate(plantObject);
                Object.DestroyImmediate(templates);
            }
        }
    }
}
