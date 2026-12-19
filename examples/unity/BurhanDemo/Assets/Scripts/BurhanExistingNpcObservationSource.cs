using System.Collections.Generic;
using Burhan.CognitiveAI.Integration;
using Burhan.CognitiveAI.Native;
using UnityEngine;

namespace Burhan.Demo
{
    [DisallowMultipleComponent]
    public sealed class BurhanExistingNpcObservationSource : MonoBehaviour,
        IBurhanObservationSource
    {
        [SerializeField] private Transform goalTransform;
        [SerializeField] private float maxEnergy = 100.0f;
        [SerializeField] private float currentEnergy = 100.0f;
        [SerializeField] private int visionRadius = 3;
        [SerializeField] private float worldUnitsPerGridCell = 1.0f;
        [SerializeField] private LayerMask blockedLayers;

        private const int MaxVisionRadius = 32;
        private const float MinGridScale = 0.01f;
        private ulong _sequence;

        private void OnValidate()
        {
            maxEnergy = Mathf.Max(MinGridScale, maxEnergy);
            currentEnergy = Mathf.Clamp(currentEnergy, 0.0f, maxEnergy);
            visionRadius = Mathf.Clamp(visionRadius, 0, MaxVisionRadius);
            worldUnitsPerGridCell = Mathf.Max(MinGridScale, worldUnitsPerGridCell);
        }

        public bool TryCapture(out BurhanObservationFrame frame)
        {
            frame = null;
            _sequence++;

            float gridScale = Mathf.Max(MinGridScale, worldUnitsPerGridCell);
            float safeMaxEnergy = Mathf.Max(MinGridScale, maxEnergy);
            int safeVisionRadius = Mathf.Clamp(visionRadius, 0, MaxVisionRadius);
            Vector3 position = transform.position;
            var world = new BurhanObservationInput
            {
                step = (int)(_sequence & 0x7fffffff),
                pos_x = Mathf.RoundToInt(position.x / gridScale),
                pos_y = Mathf.RoundToInt(position.z / gridScale),
                energy = Mathf.Clamp(currentEnergy, 0.0f, safeMaxEnergy),
                max_energy = safeMaxEnergy,
                has_goal = goalTransform != null ? (byte)1 : (byte)0,
                goal_x = goalTransform != null
                    ? Mathf.RoundToInt(goalTransform.position.x / gridScale)
                    : 0,
                goal_y = goalTransform != null
                    ? Mathf.RoundToInt(goalTransform.position.z / gridScale)
                    : 0,
                has_key = 0,
                goal_reached = goalTransform != null &&
                    Vector3.Distance(transform.position, goalTransform.position) <
                    gridScale * 0.6f
                        ? (byte)1
                        : (byte)0
            };

            var cells = new List<BurhanCellInput>();
            for (int dx = -safeVisionRadius; dx <= safeVisionRadius; dx++)
            {
                for (int dz = -safeVisionRadius; dz <= safeVisionRadius; dz++)
                {
                    Vector3 sample = position +
                        new Vector3(dx * gridScale, 0.5f,
                                    dz * gridScale);
                    bool blocked = Physics.CheckSphere(
                        sample, gridScale * 0.25f, blockedLayers);
                    cells.Add(new BurhanCellInput
                    {
                        x = world.pos_x + dx,
                        y = world.pos_y + dz,
                        tile_type = blocked
                            ? (byte)BurhanTileType.Wall
                            : (byte)BurhanTileType.Empty,
                        sign_source_id = -1
                    });
                }
            }

            frame = new BurhanObservationFrame
            {
                Sequence = _sequence,
                World = world,
                Cells = cells.ToArray()
            };
            return true;
        }

        public void SetCurrentEnergy(float energy)
        {
            currentEnergy = Mathf.Clamp(energy, 0.0f, Mathf.Max(MinGridScale, maxEnergy));
        }

        public void ConsumeEnergy(float amount)
        {
            SetCurrentEnergy(currentEnergy - Mathf.Max(0.0f, amount));
        }
    }
}
