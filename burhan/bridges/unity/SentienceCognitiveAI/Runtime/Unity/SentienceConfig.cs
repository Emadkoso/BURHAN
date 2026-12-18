// Copyright (c) 2026 Emad Koso. All rights reserved. SENTIENCE proprietary software; use and distribution require a separate written license.

using UnityEngine;
using Sentience.CognitiveAI.Native;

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
        public int localUncertaintyRadius = 5;
        public bool liteMode = false;
        public bool unbounded = false;

        [Header("Perception & Trust")]
        [Range(1, 10)]
        public int visionRadius = 3;
        [Range(0f, 1f)]
        public float minTrustedClaimScore = 0.45f;
        public bool persistSourceTrustAcrossEpisodes = true;

        public BudgetConfig ToBudgetConfig()
        {
            return new BudgetConfig
            {
                MaxNodesExpandedPerTick = maxNodesExpandedPerTick,
                MaxBeliefUpdatesPerTick = maxBeliefUpdatesPerTick,
                MaxBeliefSize = maxBeliefSize,
                RePlanInterval = rePlanInterval,
                LocalUncertaintyRadius = localUncertaintyRadius,
                Unbounded = unbounded
            };
        }

        public SentienceBudgetConfig ToNativeBudgetConfig()
        {
            return new SentienceBudgetConfig
            {
                max_nodes_expanded_per_tick = maxNodesExpandedPerTick,
                max_belief_updates_per_tick = maxBeliefUpdatesPerTick,
                max_belief_size = maxBeliefSize,
                re_plan_interval = rePlanInterval,
                local_uncertainty_radius = localUncertaintyRadius,
                lite_mode = liteMode ? (byte)1 : (byte)0
            };
        }
    }
}
