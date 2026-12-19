// Copyright (c) 2026 Emad Koso. All rights reserved. BURHAN proprietary software; use and distribution require a separate written license.

using UnityEditor;
using UnityEngine;

namespace Burhan.CognitiveAI.Editor
{
    [CustomEditor(typeof(BurhanAgent))]
    public class BurhanAgentEditor : UnityEditor.Editor
    {
        public override void OnInspectorGUI()
        {
            DrawDefaultInspector();
            var agent = (BurhanAgent)target;
            if (Application.isPlaying && agent.Brain != null)
            {
                EditorGUILayout.Space();
                EditorGUILayout.LabelField("BURHAN Live Telemetry", EditorStyles.boldLabel);
                EditorGUILayout.LabelField("Beliefs Stored", agent.Brain.Beliefs.Cells.Count.ToString());
                EditorGUILayout.LabelField("Deceptions Detected", agent.Brain.Beliefs.DeceptionsDetected.ToString());
                EditorGUILayout.LabelField("Confidence", agent.Brain.Homeostasis.State.Confidence.ToString("F2"));
                EditorGUILayout.LabelField("Stress", agent.Brain.Homeostasis.State.Stress.ToString("F2"));
                EditorGUILayout.LabelField("Uncertainty", agent.Brain.Homeostasis.State.Uncertainty.ToString("F2"));
                EditorGUILayout.LabelField("Last Tick (ms)", agent.Brain.LastTickTimeMs.ToString("F3"));
            }
        }
    }
}
