using NUnit.Framework;
using System.Text.RegularExpressions;
using PVZFusion.IOSPort.Core;
using PVZFusion.IOSPort.Data;
using UnityEngine;
using UnityEngine.TestTools;

namespace PVZFusion.IOSPort.Tests
{
    public sealed class PVZRuntimePlantLifecycleBridgeTests
    {
        private static PVZRuntimePlantAdapter CreateAdapter(out PVZBoardPlantRegistry board)
        {
            board = new PVZBoardPlantRegistry(5, 9);
            PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                Vector3.zero, Vector3.right, Vector3.down, 9, 5, 1f, 1f);
            PVZFusionRecipeDatabase recipes = new PVZFusionRecipeDatabase(
                new PVZFusionRecipeConfig { recipes = new PVZFusionRecipe[0] });
            return new PVZRuntimePlantAdapter(board, layout, recipes);
        }

        [Test]
        public void Initialize_MoveAndRemove_MirrorUnityObjectLifecycle()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            GameObject gameObject = new GameObject("PlantLifecycleBridge");
            try
            {
                PVZRuntimePlantLifecycleBridge bridge =
                    gameObject.AddComponent<PVZRuntimePlantLifecycleBridge>();
                gameObject.transform.position = new Vector3(2.2f, -1.2f, 0f);

                Assert.IsTrue(bridge.Initialize(adapter, 0));
                Assert.AreEqual(1, adapter.RegisteredPlantCount);

                gameObject.transform.position = new Vector3(4.2f, -2.2f, 0f);
                bridge.OnPlantMoved(new Vector3(2f, -1f, 0f));
                Assert.AreEqual(4, bridge.Record.Handle.Column);
                Assert.IsTrue(bridge.NotifyMoved());
                Assert.AreEqual(4, bridge.Record.Handle.Column);
                Assert.AreEqual(2, bridge.Record.Handle.Row);

                bridge.OnPlantRemoved(new object());
                bridge.NotifyRemoved();
                Assert.IsFalse(bridge.IsRegistered);
                Assert.AreEqual(0, adapter.RegisteredPlantCount);
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void BindCommittedRecord_DoesNotRegisterTheSamePlantTwice()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZRuntimePlantRecord record;
            Assert.IsTrue(adapter.TryCreateAndRegister(
                0, new Vector3(2.2f, -1.2f, 0f), out record));

            GameObject gameObject = new GameObject("CommittedPlantLifecycleBridge");
            try
            {
                PVZRuntimePlantLifecycleBridge bridge =
                    gameObject.AddComponent<PVZRuntimePlantLifecycleBridge>();
                gameObject.transform.position = new Vector3(2.2f, -1.2f, 0f);

                Assert.IsTrue(bridge.BindCommittedRecord(adapter, record));
                Assert.AreSame(record, bridge.Record);
                Assert.AreEqual(1, adapter.RegisteredPlantCount);
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
            Assert.AreEqual(0, adapter.RegisteredPlantCount);
        }

        [Test]
        public void TransferCommittedRecordTo_OldObjectDestroyDoesNotUnregisterReplacement()
        {
            PVZBoardPlantRegistry board = new PVZBoardPlantRegistry(5, 9);
            PVZGridSpatialLayout layout = new PVZGridSpatialLayout(
                Vector3.zero, Vector3.right, Vector3.down, 9, 5, 1f, 1f);
            PVZFusionRecipeDatabase recipes = new PVZFusionRecipeDatabase(
                new PVZFusionRecipeConfig
                {
                    recipes = new[] { new PVZFusionRecipe { incoming = 1, existing = 0, result = 1000 } }
                });
            PVZRuntimePlantAdapter adapter = new PVZRuntimePlantAdapter(board, layout, recipes);
            GameObject oldObject = new GameObject("OldFusionPlant");
            GameObject replacementObject = new GameObject("ReplacementFusionPlant");
            try
            {
                oldObject.transform.position = new Vector3(2.2f, -1.2f, 0f);
                replacementObject.transform.position = new Vector3(2.2f, -1.2f, 0f);
                PVZRuntimePlantLifecycleBridge oldBridge =
                    oldObject.AddComponent<PVZRuntimePlantLifecycleBridge>();
                PVZRuntimePlantLifecycleBridge replacementBridge =
                    replacementObject.AddComponent<PVZRuntimePlantLifecycleBridge>();

                Assert.IsTrue(oldBridge.Initialize(adapter, 0));
                PVZGridPlacementResult analysis;
                Assert.IsTrue(adapter.TryAnalyzePlacement(
                    replacementObject.transform.position, 1, 0,
                    false, false, false, false, null, false, out analysis));
                PVZRuntimePlantRecord committed;
                Assert.IsTrue(adapter.TryCommitPlacement(
                    replacementObject.transform.position, analysis, out committed));

                Assert.IsTrue(oldBridge.TransferCommittedRecordTo(replacementBridge));
                Assert.IsFalse(oldBridge.IsRegistered);
                Assert.AreSame(committed, replacementBridge.Record);
                Assert.AreEqual(1, adapter.RegisteredPlantCount);

                Object.DestroyImmediate(oldObject);
                Assert.AreEqual(1, adapter.RegisteredPlantCount);
                Assert.IsTrue(adapter.TryGetRecord(committed.Handle, out committed));
            }
            finally
            {
                Object.DestroyImmediate(oldObject);
                Object.DestroyImmediate(replacementObject);
            }
            Assert.AreEqual(0, adapter.RegisteredPlantCount);
        }

        [Test]
        public void ReplacedBridgeRemoval_DoesNotUnregisterCommittedReplacement()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            GameObject oldObject = new GameObject("OldPlantAfterCommit");
            GameObject replacementObject = new GameObject("NewPlantAfterCommit");
            PVZRuntimePlantRecord original;
            try
            {
                oldObject.transform.position = new Vector3(2.2f, -1.2f, 0f);
                replacementObject.transform.position = new Vector3(2.2f, -1.2f, 0f);
                PVZRuntimePlantLifecycleBridge oldBridge =
                    oldObject.AddComponent<PVZRuntimePlantLifecycleBridge>();
                PVZRuntimePlantLifecycleBridge replacementBridge =
                    replacementObject.AddComponent<PVZRuntimePlantLifecycleBridge>();

                Assert.IsTrue(oldBridge.Initialize(adapter, 0));
                original = oldBridge.Record;
                PVZGridPlacementResult analysis;
                Assert.IsTrue(adapter.TryAnalyzePlacement(
                    replacementObject.transform.position, 1, 0,
                    false, false, false, false, null, false, out analysis));

                PVZRuntimePlantRecord committed;
                Assert.IsTrue(adapter.TryCommitPlacement(
                    replacementObject.transform.position, analysis, out committed));
                Assert.IsTrue(replacementBridge.BindCommittedRecord(adapter, committed));

                // The coordinator retires the old bridge after the replacement
                // record has already taken the same Board cell.
                oldBridge.NotifyRemoved();

                PVZRuntimePlantRecord registered;
                Assert.AreEqual(1, adapter.RegisteredPlantCount);
                Assert.IsTrue(adapter.TryGetRecord(committed.Handle, out registered));
                Assert.AreSame(committed, registered);
                Assert.IsFalse(adapter.TryGetRecord(original.Handle, out registered));
                Assert.AreSame(committed, replacementBridge.Record);
            }
            finally
            {
                Object.DestroyImmediate(oldObject);
                Object.DestroyImmediate(replacementObject);
            }
            Assert.AreEqual(0, adapter.RegisteredPlantCount);
        }

        [Test]
        public void BindCommittedRecord_RejectsPrefabAtDifferentCell()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            PVZRuntimePlantRecord record;
            Assert.IsTrue(adapter.TryCreateAndRegister(
                0, new Vector3(2.2f, -1.2f, 0f), out record));

            GameObject gameObject = new GameObject("WrongCellReplacement");
            try
            {
                gameObject.transform.position = new Vector3(3.2f, -1.2f, 0f);
                PVZRuntimePlantLifecycleBridge bridge =
                    gameObject.AddComponent<PVZRuntimePlantLifecycleBridge>();
                Assert.IsFalse(bridge.BindCommittedRecord(adapter, record));
                Assert.IsFalse(bridge.IsRegistered);
                Assert.AreEqual(1, adapter.RegisteredPlantCount);
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
            Assert.AreEqual(0, adapter.RegisteredPlantCount);
        }

        [Test]
        public void EntityHost_BindsMovementStateAndDeathRemovalOrder()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            GameObject gameObject = new GameObject("PlantEntityRuntimeHost");
            try
            {
                PVZRuntimePlantLifecycleBridge bridge =
                    gameObject.AddComponent<PVZRuntimePlantLifecycleBridge>();
                PVZPlantEntityRuntimeHost host =
                    gameObject.AddComponent<PVZPlantEntityRuntimeHost>();
                gameObject.transform.position = new Vector3(2.2f, -1.2f, 0f);

                Assert.IsTrue(bridge.Initialize(adapter, 30));
                Assert.IsTrue(bridge.BindEntityLifecycle(host));
                Assert.IsFalse(bridge.BindEntityLifecycle(host));

                Assert.IsTrue(host.SetRuntimeState(
                    true, false, true, false,
                    true, false, true, true, 40f, 100f));
                Assert.IsTrue(bridge.Record.Placement.IsBeingGrabbed);
                Assert.IsTrue(bridge.Record.Placement.NativeState80);
                Assert.IsTrue(bridge.Record.Placement.NativeState82);
                Assert.AreEqual(40f, bridge.Record.Placement.CurrentHealth);
                Assert.AreEqual(100f, bridge.Record.Placement.MaxHealth);

                gameObject.transform.position = new Vector3(3.2f, -1.2f, 0f);
                host.NotifyMoved(new Vector3(1f, 0f, 0f));
                Assert.AreEqual(3, bridge.Record.Handle.Column);

                bool diedAfterRemoval = false;
                host.Died += delegate(PVZPlantEntityRuntimeHost entity)
                {
                    diedAfterRemoval = entity.IsRemoved &&
                                       adapter.RegisteredPlantCount == 0;
                };

                Assert.IsTrue(host.NotifyDeath());
                Assert.IsTrue(diedAfterRemoval);
                Assert.IsNull(bridge.Record);
                Assert.IsFalse(host.NotifyDeath());
                Assert.IsFalse(host.NotifyRemoved());
                Assert.AreEqual(0, adapter.RegisteredPlantCount);
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void EntityHost_DestroyDispatchesRemovedOnlyOnce()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            GameObject gameObject = new GameObject("PlantEntityDestroyHost");
            int removedCount = 0;
            try
            {
                PVZRuntimePlantLifecycleBridge bridge =
                    gameObject.AddComponent<PVZRuntimePlantLifecycleBridge>();
                PVZPlantEntityRuntimeHost host =
                    gameObject.AddComponent<PVZPlantEntityRuntimeHost>();
                gameObject.transform.position = new Vector3(2.2f, -1.2f, 0f);
                Assert.IsTrue(bridge.Initialize(adapter, 0));
                Assert.IsTrue(bridge.BindEntityLifecycle(host));
                host.Removed += delegate { removedCount++; };

                Assert.IsTrue(host.NotifyRemoved());
                Assert.IsFalse(host.NotifyRemoved());
                Assert.AreEqual(1, removedCount);
                Assert.AreEqual(0, adapter.RegisteredPlantCount);
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
            Assert.AreEqual(1, removedCount);
        }

        [Test]
        public void HealthComponent_DamageHealingAndDeathUpdateEntityAndBoard()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            GameObject gameObject = new GameObject("PlantHealthComponent");
            try
            {
                gameObject.transform.position = new Vector3(2.2f, -1.2f, 0f);
                PVZRuntimePlantLifecycleBridge bridge =
                    gameObject.AddComponent<PVZRuntimePlantLifecycleBridge>();
                PVZPlantEntityRuntimeHost host =
                    gameObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZHealthComponentRuntime health =
                    gameObject.AddComponent<PVZHealthComponentRuntime>();

                Assert.IsTrue(bridge.Initialize(adapter, 0));
                Assert.IsTrue(bridge.BindEntityLifecycle(host));
                Assert.AreEqual(1, host.ComponentCount);
                Assert.AreSame(health, host.GetEntityComponent<PVZHealthComponentRuntime>());
                Assert.IsTrue(bridge.Record.Placement.HasHealthComponent);
                Assert.AreEqual(100f, bridge.Record.Placement.CurrentHealth);

                Assert.IsTrue(health.ApplyDamage(40f));
                Assert.AreEqual(60f, host.CurrentHealth);
                Assert.AreEqual(60f, bridge.Record.Placement.CurrentHealth);
                Assert.IsTrue(health.Heal(20f));
                Assert.AreEqual(60f, health.CurrentHealth);
                Assert.IsTrue(health.Heal(100f));
                Assert.AreEqual(100f, health.CurrentHealth);

                bool diedAfterBoardRemoval = false;
                host.Died += delegate(PVZPlantEntityRuntimeHost entity)
                {
                    diedAfterBoardRemoval = entity.IsRemoved &&
                                            adapter.RegisteredPlantCount == 0;
                };
                Assert.IsTrue(health.ApplyDamage(100f));
                Assert.IsTrue(host.IsDead);
                Assert.IsTrue(diedAfterBoardRemoval);
                Assert.AreEqual(0, host.ComponentCount);
                Assert.IsFalse(health.ApplyDamage(1f));
                Assert.IsFalse(health.Heal(1f));
                Assert.IsFalse(health.ApplyDamage(float.NaN));
                Assert.IsFalse(health.Heal(float.PositiveInfinity));
                Assert.IsFalse(health.SetMaxHealth(float.NaN, false));
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
            Assert.AreEqual(0, adapter.RegisteredPlantCount);
        }

        [Test]
        public void HealthComponent_UsesArmorComponentReferencesAndRecoveredShieldRouting()
        {
            GameObject gameObject = new GameObject("RecoveredHealthArmorComponents");
            try
            {
                PVZPlantEntityRuntimeHost host =
                    gameObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZFirstArmorComponentRuntime first =
                    gameObject.AddComponent<PVZFirstArmorComponentRuntime>();
                PVZSecondArmorComponentRuntime second =
                    gameObject.AddComponent<PVZSecondArmorComponentRuntime>();
                PVZHealthComponentRuntime health =
                    gameObject.AddComponent<PVZHealthComponentRuntime>();

                Assert.IsTrue(first.Initialize(50f, 50f));
                Assert.IsTrue(second.Initialize(30f, 30f));
                Assert.IsTrue(health.Initialize(100f, 100f));
                Assert.IsTrue(health.RefreshArmor());
                Assert.AreSame(first, health.FirstArmor);
                Assert.AreSame(second, health.SecondArmor);
                Assert.AreEqual(180f, health.TotalHealth);

                float firstLost = 0f;
                float secondLost = 0f;
                first.Changed += delegate { firstLost++; };
                second.Changed += delegate { secondLost++; };
                Assert.IsTrue(health.TakeDamage(60f, PVZZombieDeathReason.Normal,
                    PVZShieldDamageMode.Block, true));
                Assert.AreEqual(0f, second.Health);
                Assert.AreEqual(20f, first.Health);
                Assert.AreEqual(100f, health.CurrentHealth);
                Assert.AreEqual(1f, firstLost);
                Assert.AreEqual(1f, secondLost);

                Assert.IsTrue(health.TakeDamage(60f, PVZZombieDeathReason.Normal,
                    PVZShieldDamageMode.HitBoth, true));
                Assert.AreEqual(0f, first.Health);
                Assert.AreEqual(0f, second.Health);
                Assert.AreEqual(60f, health.CurrentHealth);

                Assert.AreEqual(0, (int)PVZShieldDamageMode.Block);
                Assert.AreEqual(1, (int)PVZShieldDamageMode.Bypass);
                Assert.AreEqual(2, (int)PVZShieldDamageMode.HitBoth);
                Assert.AreEqual(3, host.ComponentCount);
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void HealthComponent_ResolvesArmorAddedAfterHealthAndClearsDetachedArmor()
        {
            GameObject gameObject = new GameObject("ArmorLateAttachment");
            try
            {
                gameObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZHealthComponentRuntime health =
                    gameObject.AddComponent<PVZHealthComponentRuntime>();
                Assert.IsNull(health.FirstArmor);
                PVZFirstArmorComponentRuntime first =
                    gameObject.AddComponent<PVZFirstArmorComponentRuntime>();
                Assert.AreSame(first, health.FirstArmor);

                Assert.IsTrue(first.Initialize(40f, 40f));
                Assert.IsTrue(health.TakeDamage(10f, PVZZombieDeathReason.Normal,
                    PVZShieldDamageMode.Block, true));
                Assert.AreEqual(30f, first.Health);
                Assert.AreEqual(100f, health.CurrentHealth);

                Assert.IsTrue(gameObject.GetComponent<PVZGameEntityRuntimeHost>()
                    .DetachComponent(first));
                Assert.IsNull(health.FirstArmor);
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void ArmorComponents_OnBrokenRestoreCoveredSpriteAndSwapSecondArmorArms()
        {
            GameObject gameObject = new GameObject("ArmorBrokenVisuals");
            try
            {
                gameObject.AddComponent<PVZPlantEntityRuntimeHost>();
                GameObject covered = new GameObject("Covered");
                covered.transform.SetParent(gameObject.transform, false);
                SpriteRenderer coveredRenderer = covered.AddComponent<SpriteRenderer>();
                PVZFirstArmorComponentRuntime first =
                    gameObject.AddComponent<PVZFirstArmorComponentRuntime>();
                first.CoveredRendererPath = "Covered";
                Assert.IsTrue(first.RefreshVisualBinding());
                Assert.IsFalse(coveredRenderer.enabled);
                Assert.IsTrue(first.Initialize(10f, 10f));
                Assert.AreEqual(0f, first.AbsorbDamage(10f));
                Assert.IsTrue(coveredRenderer.enabled);

                GameObject holding = new GameObject("HoldingArm");
                holding.transform.SetParent(gameObject.transform, false);
                SpriteRenderer holdingRenderer = holding.AddComponent<SpriteRenderer>();
                GameObject normal = new GameObject("NormalArm");
                normal.transform.SetParent(gameObject.transform, false);
                SpriteRenderer normalRenderer = normal.AddComponent<SpriteRenderer>();
                holdingRenderer.enabled = true;
                normalRenderer.enabled = false;

                PVZSecondArmorComponentRuntime second =
                    gameObject.AddComponent<PVZSecondArmorComponentRuntime>();
                second.HoldingArmPaths = new[] { "HoldingArm" };
                second.NormalArmPaths = new[] { "NormalArm" };
                Assert.IsTrue(second.Initialize(5f, 5f));
                Assert.AreEqual(0f, second.AbsorbDamage(5f));
                Assert.IsFalse(holdingRenderer.enabled);
                Assert.IsTrue(normalRenderer.enabled);
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void HealthComponent_BypassSkipsSecondArmorAndOverflowFalseStopsAtArmor()
        {
            GameObject gameObject = new GameObject("RecoveredArmorBypass");
            try
            {
                gameObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZFirstArmorComponentRuntime first =
                    gameObject.AddComponent<PVZFirstArmorComponentRuntime>();
                PVZSecondArmorComponentRuntime second =
                    gameObject.AddComponent<PVZSecondArmorComponentRuntime>();
                PVZHealthComponentRuntime health =
                    gameObject.AddComponent<PVZHealthComponentRuntime>();
                Assert.IsTrue(first.Initialize(25f, 25f));
                Assert.IsTrue(second.Initialize(40f, 40f));
                Assert.IsTrue(health.Initialize(100f, 100f));

                Assert.IsTrue(health.TakeDamage(30f, PVZZombieDeathReason.Normal,
                    PVZShieldDamageMode.Bypass, true));
                Assert.AreEqual(0f, first.Health);
                Assert.AreEqual(40f, second.Health);
                Assert.AreEqual(95f, health.CurrentHealth);

                Assert.IsTrue(health.TakeDamage(10f, PVZZombieDeathReason.Normal,
                    PVZShieldDamageMode.Block, false));
                Assert.AreEqual(30f, second.Health);
                Assert.AreEqual(95f, health.CurrentHealth);
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void EntityComponent_DetachRemovesOwnershipAndCanReattach()
        {
            GameObject gameObject = new GameObject("EntityComponentOwnership");
            try
            {
                PVZPlantEntityRuntimeHost host =
                    gameObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZHealthComponentRuntime health =
                    gameObject.AddComponent<PVZHealthComponentRuntime>();
                Assert.AreEqual(1, host.ComponentCount);
                Assert.IsTrue(host.DetachComponent(health));
                Assert.AreEqual(0, host.ComponentCount);
                Assert.IsTrue(host.AttachComponent(health));
                Assert.AreEqual(1, host.ComponentCount);
                Assert.AreSame(host, health.Entity);
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void ZombieEntity_UsesSharedComponentAndDeathLifecycle()
        {
            GameObject gameObject = new GameObject("ZombieEntityRuntimeHost");
            try
            {
                PVZZombieEntityRuntimeHost zombie =
                    gameObject.AddComponent<PVZZombieEntityRuntimeHost>();
                PVZHealthComponentRuntime health =
                    gameObject.AddComponent<PVZHealthComponentRuntime>();

                Assert.IsTrue(zombie.SetGridPosition(4, 2));
                Assert.AreEqual(4, zombie.TheColumn);
                Assert.AreEqual(2, zombie.TheRow);
                Assert.AreEqual(1, zombie.ComponentCount);
                Assert.AreSame(health, zombie.GetEntityComponent<PVZHealthComponentRuntime>());

                bool diedAfterRemoval = false;
                zombie.EntityDied += delegate(PVZGameEntityRuntimeHost entity)
                {
                    diedAfterRemoval = entity.IsRemoved &&
                                       entity.ComponentCount == 0;
                };
                Assert.IsTrue(health.ApplyDamage(100f));
                Assert.IsTrue(zombie.IsDead);
                Assert.IsTrue(zombie.IsRemoved);
                Assert.IsTrue(diedAfterRemoval);
                Assert.IsFalse(health.Heal(10f));
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void ZombieEntity_RecoversDeclaredStateAndDeathReasonValues()
        {
            GameObject gameObject = new GameObject("ZombieRecoveredStateHost");
            try
            {
                PVZZombieEntityRuntimeHost zombie =
                    gameObject.AddComponent<PVZZombieEntityRuntimeHost>();
                Collider2D collider = gameObject.AddComponent<BoxCollider2D>();

                Assert.IsTrue(zombie.SetZombieRuntimeState(
                    54, collider, true, true, 2.5f, true, false));
                Assert.AreEqual(54, zombie.ZombieTypeId);
                Assert.AreSame(collider, zombie.DamageCollider);
                Assert.IsTrue(zombie.IsAirborne);
                Assert.IsTrue(zombie.IgnoresGroundMines);
                Assert.AreEqual(2.5f, zombie.DeathFallbackDelay);
                Assert.IsTrue(zombie.HasLostArm);
                Assert.IsFalse(zombie.HasLostHead);

                Assert.IsFalse(zombie.SetZombieRuntimeState(
                    54, collider, false, false, float.NaN, false, false));
                Assert.IsFalse(zombie.HasDeathReason);
                Assert.IsTrue(zombie.NotifyZombieDeath(PVZZombieDeathReason.Ash));
                Assert.IsTrue(zombie.HasDeathReason);
                Assert.AreEqual(PVZZombieDeathReason.Ash, zombie.DeathReason);
                Assert.IsTrue(zombie.IsDead);
                Assert.IsTrue(zombie.IsRemoved);
                Assert.IsFalse(zombie.NotifyZombieDeath(PVZZombieDeathReason.Normal));
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void HealthComponent_RecoverNativeUsesNegativeTenPercentFormula()
        {
            GameObject gameObject = new GameObject("NativeRecoverFormula");
            try
            {
                gameObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZHealthComponentRuntime health =
                    gameObject.AddComponent<PVZHealthComponentRuntime>();
                Assert.IsTrue(health.Initialize(200f, 150f));

                Assert.IsTrue(health.RecoverNative(1.5f));
                Assert.AreEqual(120f, health.CurrentHealth);
                Assert.IsTrue(health.RecoverNative(20f));
                Assert.AreEqual(0f, health.CurrentHealth);
                Assert.IsFalse(health.RecoverNative(1f));
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void HealWhileChewing_ProcessesOnlyNewWholeSecondsAndPreservesNativeSign()
        {
            GameObject gameObject = new GameObject("NativeChewingAccumulator");
            try
            {
                gameObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZHealthComponentRuntime health =
                    gameObject.AddComponent<PVZHealthComponentRuntime>();
                PVZHealWhileChewingComponentRuntime chewing =
                    gameObject.AddComponent<PVZHealWhileChewingComponentRuntime>();
                Assert.IsTrue(health.Initialize(100f, 100f));
                chewing.HealthPerSecond = 2f;

                Assert.IsFalse(chewing.ProcessElapsed(0.99f));
                Assert.AreEqual(100f, health.CurrentHealth);
                Assert.IsTrue(chewing.ProcessElapsed(1.1f));
                Assert.AreEqual(80f, health.CurrentHealth);
                Assert.AreEqual(1, chewing.ProcessedSeconds);
                Assert.IsFalse(chewing.ProcessElapsed(1.9f));
                Assert.IsTrue(chewing.ProcessElapsed(3.2f));
                Assert.AreEqual(40f, health.CurrentHealth);
                Assert.AreEqual(3, chewing.ProcessedSeconds);
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void DamageSpriteComponent_BindsHealthAndSelectsOrderedDamageStages()
        {
            GameObject entity = new GameObject("DamageSpriteEntity");
            Texture2D texture = new Texture2D(2, 2);
            Sprite intact = Sprite.Create(texture, new Rect(0, 0, 2, 2), new Vector2(0.5f, 0.5f));
            Sprite damaged = Sprite.Create(texture, new Rect(0, 0, 2, 2), new Vector2(0.5f, 0.5f));
            Sprite critical = Sprite.Create(texture, new Rect(0, 0, 2, 2), new Vector2(0.5f, 0.5f));
            try
            {
                entity.AddComponent<PVZPlantEntityRuntimeHost>();
                GameObject visual = new GameObject("Visual");
                visual.transform.SetParent(entity.transform, false);
                GameObject body = new GameObject("Body");
                body.transform.SetParent(visual.transform, false);
                SpriteRenderer renderer = body.AddComponent<SpriteRenderer>();

                // Attach DamageSprite before HealthComponent. The entity host must
                // resolve this late dependency when HealthComponent is attached.
                PVZDamageSpriteComponentRuntime damage =
                    entity.AddComponent<PVZDamageSpriteComponentRuntime>();
                damage.VisualRoot = visual.transform;
                damage.RendererPath = "Body";
                damage.IntactSprite = intact;
                damage.StrictThresholds = true;
                damage.Stages = new[]
                {
                    new PVZDamageSpriteStageRuntime { MaxHealthRatio = 0.75f, Sprite = damaged },
                    new PVZDamageSpriteStageRuntime { MaxHealthRatio = 0.5f, Sprite = critical }
                };
                Assert.IsTrue(damage.RefreshVisualBinding());

                PVZHealthComponentRuntime health =
                    entity.AddComponent<PVZHealthComponentRuntime>();
                Assert.IsTrue(health.Initialize(100f, 100f));
                Assert.AreSame(intact, renderer.sprite);

                Assert.IsTrue(health.TakeDamage(30f));
                Assert.AreSame(damaged, renderer.sprite);
                Assert.AreEqual(0.75f, damage.CurrentThreshold);

                Assert.IsTrue(health.TakeDamage(30f));
                Assert.AreSame(critical, renderer.sprite);
                Assert.AreEqual(0.5f, damage.CurrentThreshold);
            }
            finally
            {
                Object.DestroyImmediate(entity);
                Object.DestroyImmediate(intact);
                Object.DestroyImmediate(damaged);
                Object.DestroyImmediate(critical);
                Object.DestroyImmediate(texture);
            }
        }

        [Test]
        public void Initialize_RejectsPlantOutsideConfiguredBoard()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            GameObject gameObject = new GameObject("OutOfBoundsPlantLifecycleBridge");
            try
            {
                PVZRuntimePlantLifecycleBridge bridge =
                    gameObject.AddComponent<PVZRuntimePlantLifecycleBridge>();
                gameObject.transform.position = new Vector3(20f, -1f, 0f);

                Assert.IsFalse(bridge.Initialize(adapter, 0));
                Assert.IsFalse(bridge.IsRegistered);
                Assert.AreEqual(0, adapter.RegisteredPlantCount);
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }
        [Test]
        public void EntityHost_AttachFailureRollsBackOwnershipAndComponentCache()
        {
            GameObject gameObject = new GameObject("ComponentAttachFailure");
            try
            {
                PVZGameEntityRuntimeHost host =
                    gameObject.AddComponent<PVZGameEntityRuntimeHost>();
                PVZThrowingAttachComponentRuntime component =
                    gameObject.AddComponent<PVZThrowingAttachComponentRuntime>();

                Assert.IsFalse(host.AttachComponent(component));
                Assert.AreEqual(0, host.ComponentCount);
                Assert.IsNull(component.Entity);
                Assert.IsTrue(component.DetachHookCalled);
                Assert.IsNull(host.GetEntityComponent<PVZThrowingAttachComponentRuntime>());
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }


        [Test]
        public void EntityHost_DetachHookFailureStillClearsOwnershipAndReturnsSuccess()
        {
            GameObject gameObject = new GameObject("ComponentDetachFailure");
            try
            {
                PVZGameEntityRuntimeHost host =
                    gameObject.AddComponent<PVZGameEntityRuntimeHost>();
                PVZThrowingDetachComponentRuntime component =
                    gameObject.AddComponent<PVZThrowingDetachComponentRuntime>();
                Assert.IsTrue(host.AttachComponent(component));

                Assert.IsTrue(host.DetachComponent(component));
                Assert.IsNull(component.Entity);
                Assert.AreEqual(0, host.ComponentCount);
                Assert.IsNull(host.GetEntityComponent<PVZThrowingDetachComponentRuntime>());
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void EntityHost_RemovalContinuesAfterOneComponentCleanupThrows()
        {
            GameObject gameObject = new GameObject("ComponentRemovalFailure");
            try
            {
                PVZGameEntityRuntimeHost host =
                    gameObject.AddComponent<PVZGameEntityRuntimeHost>();
                PVZTrackingDetachComponentRuntime tracked =
                    gameObject.AddComponent<PVZTrackingDetachComponentRuntime>();
                PVZThrowingDetachComponentRuntime throwing =
                    gameObject.AddComponent<PVZThrowingDetachComponentRuntime>();
                Assert.IsTrue(host.AttachComponent(tracked));
                Assert.IsTrue(host.AttachComponent(throwing));

                Assert.IsTrue(host.NotifyRemoved());
                Assert.IsNull(tracked.Entity);
                Assert.IsNull(throwing.Entity);
                Assert.IsTrue(tracked.DetachHookCalled);
                Assert.AreEqual(0, host.ComponentCount);
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void EntityHost_ClonesRuntimeComponentTemplateIntoInactiveStaging()
        {
            GameObject source = new GameObject("RuntimeComponentTemplate");
            GameObject staged = new GameObject("RuntimeComponentStaging");
            staged.SetActive(false);
            try
            {
                PVZHealthComponentRuntime template =
                    source.AddComponent<PVZHealthComponentRuntime>();
                JsonUtility.FromJsonOverwrite(
                    "{\"_currentHealth\":63,\"_unbreakable\":true}", template);

                PVZGameEntityRuntimeHost host =
                    staged.AddComponent<PVZGameEntityRuntimeHost>();
                PVZEntityComponentRuntime created;
                Assert.IsTrue(host.TryAddRuntimeComponentFromTemplate(
                    template, out created));

                PVZHealthComponentRuntime cloned = created as PVZHealthComponentRuntime;
                Assert.IsNotNull(cloned);
                Assert.AreNotSame(template, cloned);
                Assert.AreSame(host, cloned.Entity);
                Assert.AreSame(cloned, host.GetEntityComponent<PVZHealthComponentRuntime>());
                Assert.AreEqual(63f, cloned.CurrentHealth);
                Assert.IsTrue(cloned.IsUnbreakable);
                Assert.AreEqual(1, host.ComponentCount);

                JsonUtility.FromJsonOverwrite("{\"_currentHealth\":12}", template);
                Assert.AreEqual(63f, cloned.CurrentHealth);
            }
            finally
            {
                Object.DestroyImmediate(source);
                Object.DestroyImmediate(staged);
            }
        }

        [Test]
        public void PlantRemoval_ThrowingObserverDoesNotBlockBridgeOrDeathDispatch()
        {
            PVZBoardPlantRegistry board;
            PVZRuntimePlantAdapter adapter = CreateAdapter(out board);
            GameObject gameObject = new GameObject("ThrowingPlantRemovalObserver");
            try
            {
                PVZPlantEntityRuntimeHost host =
                    gameObject.AddComponent<PVZPlantEntityRuntimeHost>();
                PVZRuntimePlantLifecycleBridge bridge =
                    gameObject.AddComponent<PVZRuntimePlantLifecycleBridge>();
                gameObject.transform.position = new Vector3(2.2f, -1.2f, 0f);
                Assert.IsTrue(bridge.Initialize(adapter, 0));

                host.Removed += delegate(PVZPlantEntityRuntimeHost ignored)
                {
                    throw new System.InvalidOperationException(
                        "Intentional plant removal observer failure.");
                };
                Assert.IsTrue(bridge.BindEntityLifecycle(host));
                bool diedDispatched = false;
                host.Died += delegate(PVZPlantEntityRuntimeHost ignored)
                {
                    diedDispatched = true;
                };

                LogAssert.Expect(LogType.Exception,
                    new Regex("Intentional plant removal observer failure"));
                Assert.IsTrue(host.NotifyDeath());
                Assert.IsTrue(host.IsRemoved);
                Assert.IsTrue(host.IsDead);
                Assert.IsTrue(diedDispatched);
                Assert.IsFalse(bridge.IsRegistered);
                Assert.AreEqual(0, adapter.RegisteredPlantCount);
            }
            finally
            {
                Object.DestroyImmediate(gameObject);
            }
        }

        [Test]
        public void EntityHost_RejectsRuntimeTemplateCloneAfterActivation()
        {
            GameObject staged = new GameObject("ActiveRuntimeComponentHost");
            try
            {
                PVZGameEntityRuntimeHost host =
                    staged.AddComponent<PVZGameEntityRuntimeHost>();
                PVZHealthComponentRuntime template =
                    staged.AddComponent<PVZHealthComponentRuntime>();
                PVZEntityComponentRuntime created;
                Assert.IsFalse(host.TryAddRuntimeComponentFromTemplate(
                    template, out created));
                Assert.IsNull(created);
            }
            finally
            {
                Object.DestroyImmediate(staged);
            }
        }

    }


    public sealed class PVZThrowingDetachComponentRuntime : PVZEntityComponentRuntime
    {
        protected override void OnDetached()
        {
            throw new System.InvalidOperationException("Intentional test cleanup failure.");
        }
    }

    public sealed class PVZTrackingDetachComponentRuntime : PVZEntityComponentRuntime
    {
        public bool DetachHookCalled { get; private set; }

        protected override void OnDetached()
        {
            DetachHookCalled = true;
        }
    }

    public sealed class PVZThrowingAttachComponentRuntime : PVZEntityComponentRuntime
    {
        public bool DetachHookCalled { get; private set; }

        protected override void OnAttached()
        {
            throw new System.InvalidOperationException("Intentional test initialization failure.");
        }

        protected override void OnDetached()
        {
            DetachHookCalled = true;
        }
    }
}
