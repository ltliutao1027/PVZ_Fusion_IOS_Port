using System;
using System.Collections.Generic;
using UnityEngine;

namespace PVZFusion.IOSPort.Core
{
    /// <summary>
    /// Port-side condition contract for recovered conditional plant components.
    /// Implementations must be based on verified native condition behavior.
    /// </summary>
    public abstract class PVZPlantRuntimeComponentCondition : ScriptableObject
    {
        public abstract bool IsMet(PVZPlantEntityRuntimeHost plant);
    }

    [Serializable]
    public sealed class PVZConditionalRuntimeComponentTemplate
    {
        public PVZPlantRuntimeComponentCondition condition;
        public PVZEntityComponentRuntime componentTemplate;
    }

    /// <summary>
    /// Ordered, data-driven component configuration for a plant type.
    /// The animation adapter is kept separate because native creation attaches
    /// AnimComponent before the serialized and conditional component lists.
    /// </summary>
    [CreateAssetMenu(menuName = "PVZ Fusion/Plant Runtime Component Profile")]
    public sealed class PVZPlantRuntimeComponentProfile : ScriptableObject
    {
        public PVZEntityComponentRuntime animationComponentTemplate;
        public PVZEntityComponentRuntime[] componentTemplates =
            new PVZEntityComponentRuntime[0];
        public PVZConditionalRuntimeComponentTemplate[] conditionalComponents =
            new PVZConditionalRuntimeComponentTemplate[0];
    }

    /// <summary>
    /// Materializes configured component templates as independent runtime
    /// components, in native CreateRunTimeData order. This is an explicit
    /// adapter boundary, not a parser for unavailable native SerializeReference
    /// PlantDataAsset payloads.
    /// </summary>
    public static class PVZPlantRuntimeComponentInitializer
    {
        public static bool TryInitialize(
            PVZPlantEntityRuntimeHost plant,
            PVZPlantRuntimeComponentProfile profile,
            out string error)
        {
            error = null;
            if (plant == null || profile == null || plant.IsRemoved)
            {
                error = "A live plant and component profile are required.";
                return false;
            }
            if (plant.gameObject.activeInHierarchy)
            {
                error = "Plant components must be initialized while the plant is inactive.";
                return false;
            }

            List<PVZEntityComponentRuntime> created =
                new List<PVZEntityComponentRuntime>();

            if (profile.animationComponentTemplate != null &&
                !TryAttach(plant, profile.animationComponentTemplate, created, out error))
                return Rollback(plant, created, error, out error);

            PVZEntityComponentRuntime[] configured = profile.componentTemplates ??
                new PVZEntityComponentRuntime[0];
            for (int i = 0; i < configured.Length; i++)
            {
                if (configured[i] == null)
                {
                    error = "Configured component template at index " + i + " is null.";
                    return Rollback(plant, created, error, out error);
                }
                if (!TryAttach(plant, configured[i], created, out error))
                    return Rollback(plant, created, error, out error);
            }

            PVZConditionalRuntimeComponentTemplate[] conditional =
                profile.conditionalComponents ??
                new PVZConditionalRuntimeComponentTemplate[0];
            for (int i = 0; i < conditional.Length; i++)
            {
                PVZConditionalRuntimeComponentTemplate entry = conditional[i];
                if (entry == null || entry.condition == null ||
                    entry.componentTemplate == null)
                {
                    error = "Conditional component entry at index " + i +
                        " is incomplete.";
                    return Rollback(plant, created, error, out error);
                }

                bool enabled;
                try
                {
                    enabled = entry.condition.IsMet(plant);
                }
                catch (Exception exception)
                {
                    error = "Conditional component evaluation failed at index " +
                        i + ": " + exception.Message;
                    return Rollback(plant, created, error, out error);
                }

                if (enabled &&
                    !TryAttach(plant, entry.componentTemplate, created, out error))
                    return Rollback(plant, created, error, out error);
            }

            return true;
        }

        private static bool TryAttach(
            PVZPlantEntityRuntimeHost plant,
            PVZEntityComponentRuntime template,
            List<PVZEntityComponentRuntime> created,
            out string error)
        {
            PVZEntityComponentRuntime runtime;
            if (!plant.TryAddRuntimeComponentFromTemplate(template, out runtime))
            {
                error = "Could not materialize component template " +
                    template.GetType().FullName + ".";
                return false;
            }
            created.Add(runtime);
            error = null;
            return true;
        }

        private static bool Rollback(
            PVZPlantEntityRuntimeHost plant,
            List<PVZEntityComponentRuntime> created,
            string cause,
            out string error)
        {
            for (int i = created.Count - 1; i >= 0; i--)
            {
                PVZEntityComponentRuntime component = created[i];
                if (component == null) continue;
                plant.DetachComponent(component);
                UnityEngine.Object.Destroy(component);
            }
            error = cause;
            return false;
        }
    }
}
