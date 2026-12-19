using System;
using System.Collections.Generic;

namespace Sentience.CognitiveAI
{
    /// <summary>
    /// Adds the immediately adjacent cells outside a finite grid as known walls.
    /// This prevents frontier exploration from repeatedly proposing impossible coordinates.
    /// </summary>
    public static class GridBoundaryPerception
    {
        public static void AddVisibleBoundaryWalls(
            List<CellPerception> visible,
            int minX,
            int maxX,
            int minY,
            int maxY,
            int width,
            int height)
        {
            if (visible == null) throw new ArgumentNullException(nameof(visible));
            if (width <= 0 || height <= 0) throw new ArgumentOutOfRangeException("Grid dimensions must be positive.");

            for (int x = minX; x <= maxX; x++)
            {
                for (int y = minY; y <= maxY; y++)
                {
                    bool outside = x < 0 || y < 0 || x >= width || y >= height;
                    bool withinOneCellRing =
                        x >= -1 && x <= width &&
                        y >= -1 && y <= height &&
                        (x == -1 || y == -1 || x == width || y == height);
                    if (!outside || !withinOneCellRing) continue;

                    visible.Add(new CellPerception
                    {
                        X = x,
                        Y = y,
                        TileType = TileType.Wall
                    });
                }
            }
        }
    }
}
