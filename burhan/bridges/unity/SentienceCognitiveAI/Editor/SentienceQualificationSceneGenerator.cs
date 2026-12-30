// Copyright (c) 2026 Emad Koso. All rights reserved. SENTIENCE proprietary software; use and distribution require a separate written license.

using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Tilemaps;

namespace Sentience.CognitiveAI.Editor
{
    /// <summary>
    /// Generates a deterministic, self-contained Tilemap qualification scene for the managed SentienceAgent path.
    /// The scene deliberately places the goal behind a wall barrier with one distant gap so direct movement is insufficient.
    /// </summary>
    public static class SentienceQualificationSceneGenerator
    {
        private const string Root = "Assets/BURHANQualification";
        private const string Art = Root + "/Art";
        private const string Configs = Root + "/Configs";
        private const string Scenes = Root + "/Scenes";
        private const string ScenePath = Scenes + "/BURHAN_NPCBrain_Tilemap_Qualification.unity";

        [MenuItem("BURHAN/Qualification/Generate Tilemap Navigation Scene")]
        public static void Generate()
        {
            if (!EditorUtility.DisplayDialog(
                "Generate BURHAN NPC Brain Qualification Scene",
                "This creates or replaces Assets/BURHANQualification and opens a new qualification scene. Existing files with these exact generated names may be replaced.",
                "Generate Scene", "Cancel"))
                return;

            EnsureFolder("Assets", "BURHANQualification");
            EnsureFolder(Root, "Art");
            EnsureFolder(Root, "Configs");
            EnsureFolder(Root, "Scenes");

            var floorSprite = CreateSprite("Floor.png", new Color32(54, 65, 78, 255), false);
            var wallSprite = CreateSprite("Wall.png", new Color32(160, 76, 67, 255), false);
            var goalSprite = CreateSprite("Goal.png", new Color32(245, 196, 66, 255), false);
            var agentSprite = CreateSprite("Agent.png", new Color32(70, 190, 220, 255), true);

            var floorTile = CreateTile("Floor.asset", floorSprite);
            var wallTile = CreateTile("Wall.asset", wallSprite);
            var goalTile = CreateTile("Goal.asset", goalSprite);

            var config = AssetDatabase.LoadAssetAtPath<SentienceConfig>(Configs + "/QualificationConfig.asset");
            if (config == null)
            {
                config = ScriptableObject.CreateInstance<SentienceConfig>();
                AssetDatabase.CreateAsset(config, Configs + "/QualificationConfig.asset");
            }
            config.maxEnergy = 100f;
            config.startEnergy = 100f;
            config.visionRadius = 10;
            // A radius-10 square observation contains 441 cells; keep the per-tick belief budget above that.
            config.maxBeliefUpdatesPerTick = 500;
            config.maxNodesExpandedPerTick = 1000;
            config.maxBeliefSize = 2000;
            config.rePlanInterval = 1;
            EditorUtility.SetDirty(config);

            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var gridObject = new GameObject("Qualification Grid", typeof(Grid));
            var grid = gridObject.GetComponent<Grid>();
            grid.cellSize = Vector3.one;

            var mapObject = new GameObject("World Tilemap", typeof(Tilemap), typeof(TilemapRenderer));
            mapObject.transform.SetParent(gridObject.transform, false);
            var tilemap = mapObject.GetComponent<Tilemap>();
            var renderer = mapObject.GetComponent<TilemapRenderer>();
            renderer.sortingOrder = 0;

            // Playable test area: the wall at x=0 blocks the direct route from start to goal.
            // The only crossing is at y=-5, requiring the agent to discover and travel around the barrier.
            for (int x = -5; x <= 8; x++)
            {
                for (int y = -6; y <= 6; y++)
                    tilemap.SetTile(new Vector3Int(x, y, 0), floorTile);
            }

            // Close the map perimeter so the agent cannot bypass the internal barrier outside the visible floor.
            for (int x = -5; x <= 8; x++)
            {
                tilemap.SetTile(new Vector3Int(x, -6, 0), wallTile);
                tilemap.SetTile(new Vector3Int(x, 6, 0), wallTile);
            }
            for (int y = -6; y <= 6; y++)
            {
                tilemap.SetTile(new Vector3Int(-5, y, 0), wallTile);
                tilemap.SetTile(new Vector3Int(8, y, 0), wallTile);
            }

            // Internal barrier: exactly one opening at (0, -5).
            for (int y = -6; y <= 6; y++)
            {
                if (y == -5) continue;
                tilemap.SetTile(new Vector3Int(0, y, 0), wallTile);
            }

            const int startX = -4;
            const int startY = 0;
            const int goalX = 5;
            const int goalY = 0;
            tilemap.SetTile(new Vector3Int(goalX, goalY, 0), goalTile);

            var agentObject = new GameObject("BURHAN Managed NPC Agent", typeof(SpriteRenderer), typeof(SentienceAgent));
            agentObject.transform.position = tilemap.GetCellCenterWorld(new Vector3Int(startX, startY, 0));
            var agentRenderer = agentObject.GetComponent<SpriteRenderer>();
            agentRenderer.sprite = agentSprite;
            agentRenderer.sortingOrder = 10;

            var agent = agentObject.GetComponent<SentienceAgent>();
            agent.config = config;
            agent.seed = 20261230;
            agent.tickIntervalSeconds = 0.15f;
            agent.worldTilemap = tilemap;
            agent.wallTile = wallTile;
            agent.goalTile = goalTile;
            agent.treatOutsideTilemapAsWall = true;
            agent.drawBeliefGizmos = true;
            agent.drawPlannedPath = true;

            var cameraObject = new GameObject("Qualification Camera", typeof(Camera));
            cameraObject.tag = "MainCamera";
            cameraObject.transform.position = new Vector3(1.5f, 0f, -10f);
            var camera = cameraObject.GetComponent<Camera>();
            camera.orthographic = true;
            camera.orthographicSize = 8f;
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = new Color(0.10f, 0.12f, 0.15f, 1f);

            var lightObject = new GameObject("Qualification Directional Light", typeof(Light));
            var light = lightObject.GetComponent<Light>();
            light.type = LightType.Directional;
            light.intensity = 0.8f;
            lightObject.transform.rotation = Quaternion.Euler(50f, -30f, 0f);

            Selection.activeGameObject = agentObject;
            EditorSceneManager.MarkSceneDirty(scene);
            if (!EditorSceneManager.SaveScene(scene, ScenePath))
                throw new System.InvalidOperationException("Unity could not save the qualification scene to " + ScenePath);
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();

            EditorGUIUtility.PingObject(AssetDatabase.LoadAssetAtPath<SceneAsset>(ScenePath));
            EditorUtility.DisplayDialog(
                "Qualification Scene Generated",
                "Scene saved to:\n" + ScenePath +
                "\n\nStart: (-4, 0)\nGoal: (5, 0)\nEnclosed map perimeter; internal barrier x=0 with one opening at y=-5\nOnly crossing: y=-5\nVision radius: 10 cells\n\nPress Play to test whether the managed agent perceives the wall and reaches the goal by the detour.",
                "OK");
        }

        private static void EnsureFolder(string parent, string child)
        {
            string path = parent + "/" + child;
            if (!AssetDatabase.IsValidFolder(path))
                AssetDatabase.CreateFolder(parent, child);
        }

        private static Tile CreateTile(string fileName, Sprite sprite)
        {
            string path = Art + "/" + Path.GetFileNameWithoutExtension(fileName) + ".asset";
            var tile = AssetDatabase.LoadAssetAtPath<Tile>(path);
            if (tile == null)
            {
                tile = ScriptableObject.CreateInstance<Tile>();
                AssetDatabase.CreateAsset(tile, path);
            }
            tile.sprite = sprite;
            tile.color = Color.white;
            EditorUtility.SetDirty(tile);
            return tile;
        }

        private static Sprite CreateSprite(string fileName, Color32 color, bool circle)
        {
            string path = Art + "/" + fileName;
            var texture = new Texture2D(32, 32, TextureFormat.RGBA32, false);
            texture.name = Path.GetFileNameWithoutExtension(fileName);
            var pixels = new Color32[32 * 32];
            var border = new Color32(24, 30, 38, 255);

            for (int y = 0; y < 32; y++)
            {
                for (int x = 0; x < 32; x++)
                {
                    int dx = x - 15;
                    int dy = y - 15;
                    bool insideCircle = dx * dx + dy * dy <= 210;
                    bool edge = x < 2 || y < 2 || x >= 30 || y >= 30;
                    if (circle)
                        pixels[y * 32 + x] = insideCircle ? (edge ? border : color) : new Color32(0, 0, 0, 0);
                    else
                        pixels[y * 32 + x] = edge ? border : color;
                }
            }
            texture.SetPixels32(pixels);
            texture.Apply();
            File.WriteAllBytes(path, texture.EncodeToPNG());
            Object.DestroyImmediate(texture);
            AssetDatabase.ImportAsset(path, ImportAssetOptions.ForceSynchronousImport | ImportAssetOptions.ForceUpdate);

            var importer = AssetImporter.GetAtPath(path) as TextureImporter;
            if (importer != null)
            {
                importer.textureType = TextureImporterType.Sprite;
                importer.spriteImportMode = SpriteImportMode.Single;
                importer.filterMode = FilterMode.Point;
                importer.textureCompression = TextureImporterCompression.Uncompressed;
                importer.alphaIsTransparency = true;
                importer.spritePixelsPerUnit = 32f;
                importer.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Sprite>(path);
        }
    }
}
