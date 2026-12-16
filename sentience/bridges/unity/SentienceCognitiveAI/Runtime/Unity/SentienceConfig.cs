// Copyright (c) 2026 Emad Koso. All rights reserved. SENTIENCE proprietary software; use and distribution require a separate written license.

using Sentience.CognitiveAI.Native;
using UnityEngine;

namespace Sentience.CognitiveAI
{
    [CreateAssetMenu(fileName = "SentienceConfig", menuName = "SENTIENCE/NPC Cognitive Config")]
    public class SentienceConfig : ScriptableObject
    {
        [Header("Energy & Homeostasis")]
        public float maxEnergy = 100f;
        public float startEnergy = 100f;

        [Header("Budgeted Cognition")]
        public int maxNodesExpandedPerTick = 200;
        public int maxBeliefUpdatesPerTick = 50;
        public int maxBeliefSize = 10000;
        public int rePlanInterval = 5;
        public bool unbounded = false;

        [Header("Perception & Trust")]
        [Range(1, 10)]
        public int visionRadius = 3;
        [Range(0f, 1f)]
        public float minTrustedClaimScore = 0.45f;
        public bool persistSourceTrustAcrossEpisodes = true;

        // Managed C# brain configuration.
        public BudgetConfig ToBudgetConfig()
        {
            return new BudgetConfig
            {
                MaxNodesExpandedPerTick = maxNodesExpandedPerTick,
                MaxBeliefUpdatesPerTick = maxBeliefUpdatesPerTick,
                MaxBeliefSize = maxBeliefSize,
                RePlanInterval = rePlanInterval,
                Unbounded = unbounded
            };
        }

        // Native ABI configuration. Keep this separate from BudgetConfig:
        // the two structs intentionally have different layouts and purposes.
        public SentienceBudgetConfig ToNativeBudgetConfig()
        {
            SentienceBudgetConfig result = SentienceNative.sentience_default_config();
            result.max_nodes_expanded_per_tick = maxNodesExpandedPerTick;
            result.max_belief_updates_per_tick = maxBeliefUpdatesPerTick;
            result.max_belief_size = maxBeliefSize;
            result.re_plan_interval = rePlanInterval;
            return result;
        }
    }
}
