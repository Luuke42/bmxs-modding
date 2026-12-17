using System;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Luuke42.SilberhoeheSkatepark.Editor
{
    /// <summary>
    /// 1-click Unity 2022.3.5f1 Editor builder & BMX Streets Scene AssetBundle exporter.
    ///
    /// Automatically wires:
    ///   - All 10 tileable 1024px PBR materials (Albedo + Normal + HDRP MaskMap)
    ///   - 360-degree equirectangular cloud skybox (RenderSettings.skybox + HDRP Global Volume HDRISky/Fog/Exposure)
    ///   - Matching afternoon sunlight direction
    ///   - MeshColliders on all rideable surfaces + SpawnPoint
    ///   - Exact UnityFS 2022.3.5f1 LZMA Scene AssetBundle export ("Skatepark Silberhoehe" + "Skatepark Silberhoehe.png")
    /// </summary>
    public static class SilberhoeheMapBuilder
    {
        private const string MapDisplayName = "Skatepark Silberhoehe";
        private const string AssetRoot = "Assets/SilberhoeheSkatepark";
        private const string ScenePath = AssetRoot + "/SkateparkSilberhoehe.unity";
        private const string MeshPath = AssetRoot + "/output/silberhoehe_skatepark.obj";
        private const string TexDir = AssetRoot + "/output/textures";
        // Shared textures (asphalt, concrete, grass, foliage, bark, skybox ...) come from the Bockenem map.
        // If one is missing in TexDir, the builder falls back automatically to Assets/BockenemSkatepark/output/textures.
        private const string SharedTexDir = "Assets/BockenemSkatepark/output/textures";
        private static string SkyboxTexPath => ResolveTexPath(TexDir + "/bockenem_skybox.png");
        private const string ThumbnailSrcPath = AssetRoot + "/output/Skatepark Silberhoehe.png";
        private const string ExportDir = "Exports/SilberhoeheSkatepark";

        [MenuItem("Tools/BMX Streets/Silberhoehe/1. Setup Silberhoehe Scene")]
        public static void SetupSilberhoeheScene()
        {
            if (!File.Exists(MeshPath))
            {
                EditorUtility.DisplayDialog(
                    "Silberhoehe Mesh Not Found",
                    $"Expected OBJ at:\n{MeshPath}\n\nCopy mods/silberhoehe-skatepark/output/ into {AssetRoot}/output/ first.",
                    "OK"
                );
                return;
            }

            // Ensure OBJ imports at 1:1 meter scale with readable mesh & auto-generated Lightmap UVs (UV2) for Baked GI
            var importer = AssetImporter.GetAtPath(MeshPath) as ModelImporter;
            if (importer != null)
            {
                importer.globalScale = 1.0f;
                importer.isReadable = true;
                importer.addCollider = false;
                importer.importNormals = ModelImporterNormals.Import;
                importer.generateSecondaryUV = true;
                importer.secondaryUVPackMargin = 4.0f;
                importer.SaveAndReimport();
            }

            // Create clean new scene
            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.DefaultGameObjects, NewSceneMode.Single);

            // Configure Mixed afternoon sun (Baked Indirect GI + crisp realtime bike/rider shadows)
            ConfigureSun();

            // Configure Unity Progressive Lightmapper defaults (Baked Indirect + Ambient Occlusion)
            ConfigureLightingSettings();

            // Setup 360 Skybox + HDRP Global Volume (HDRISky + Fog + Exposure)
            SetupSkyboxAndVolume();

            // Instantiate Silberhoehe Skatepark root
            GameObject prefab = AssetDatabase.LoadAssetAtPath<GameObject>(MeshPath);
            GameObject park = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            park.name = "SilberhoeheSkatepark_Root";
            park.transform.position = Vector3.zero;
            park.transform.rotation = Quaternion.identity;

            // Create all PBR materials (Albedo + Normal + HDRP MaskMap) with realistic fallback colors
            // UVs are meters x 0.5 -> tiling t covers 2 / t meters.
            Material matAsphalt = CreatePbrMaterial("Mat_Silberhoehe_Asphalt", "asphalt", new Vector2(1.2f, 1.2f), 0.0f, 0.16f, new Color(0.28f, 0.28f, 0.29f));
            Material matConcrete = CreatePbrMaterial("Mat_Silberhoehe_Concrete", "concrete", new Vector2(1.1f, 1.1f), 0.0f, 0.28f, new Color(0.72f, 0.72f, 0.70f));
            Material matSteel = CreatePbrMaterial("Mat_Silberhoehe_GalvanizedSteel", "galvanized_steel", new Vector2(1.5f, 1.5f), 0.85f, 0.58f, new Color(0.62f, 0.64f, 0.66f));
            Material matRoof = CreatePbrMaterial("Mat_Silberhoehe_RoofTile", "roof_tiles", new Vector2(0.65f, 0.65f), 0.0f, 0.25f, new Color(0.65f, 0.28f, 0.18f));
            Material matWood = CreatePbrMaterial("Mat_Silberhoehe_KonfettiWood", "wood_cladding", new Vector2(0.55f, 0.55f), 0.0f, 0.24f, new Color(0.45f, 0.20f, 0.15f));
            Material matPlaster = CreatePbrMaterial("Mat_Silberhoehe_WhitePlaster", "white_plaster", new Vector2(0.65f, 0.65f), 0.0f, 0.16f, new Color(0.84f, 0.83f, 0.80f));
            Material matBrick = CreatePbrMaterial("Mat_Silberhoehe_BrickPavers", "brick_pavers", new Vector2(0.85f, 0.85f), 0.0f, 0.22f, new Color(0.54f, 0.44f, 0.38f));
            Material matGrass = CreatePbrMaterial("Mat_Silberhoehe_Grass", "grass", new Vector2(0.65f, 0.65f), 0.0f, 0.12f, new Color(0.28f, 0.44f, 0.20f));
            Material matFoliage = CreatePbrMaterial("Mat_Silberhoehe_Foliage", "foliage", new Vector2(0.85f, 0.85f), 0.0f, 0.18f, new Color(0.20f, 0.34f, 0.16f));
            Material matBark = CreatePbrMaterial("Mat_Silberhoehe_Bark", "bark", new Vector2(1.0f, 0.6f), 0.0f, 0.12f, new Color(0.32f, 0.24f, 0.18f));

            // Small accent materials
            Material matWinFrame = CreateSimpleMaterial("Mat_Silberhoehe_GreenWindow", new Color(0.22f, 0.41f, 0.24f), 0.0f, 0.40f);
            Material matGlass = CreateSimpleMaterial("Mat_Silberhoehe_Glass", new Color(0.14f, 0.19f, 0.24f), 0.15f, 0.90f);
            Material matWheelie = CreateSimpleMaterial("Mat_Silberhoehe_Biomuelltonne_HDPE", new Color(0.16f, 0.35f, 0.19f), 0.0f, 0.48f);
            Material matRubber = CreateSimpleMaterial("Mat_Silberhoehe_WheelieRubber", new Color(0.12f, 0.12f, 0.13f), 0.0f, 0.25f);
            Material matKickerRed = CreateSimpleMaterial("Mat_Silberhoehe_PopulaerKickerRed", new Color(0.86f, 0.24f, 0.08f), 0.35f, 0.45f);
            Material matBackboard = CreateSimpleMaterial("Mat_Silberhoehe_BasketballBackboard", new Color(0.92f, 0.92f, 0.90f), 0.0f, 0.55f);
            Material matHoopOrange = CreateSimpleMaterial("Mat_Silberhoehe_BasketballRing", new Color(0.95f, 0.38f, 0.06f), 0.4f, 0.5f);
            // Silberhoehe textures from generate_textures.py (after the owner's colour photos of the park)
            Material matGreenPaint = CreatePbrMaterial("Mat_Silberhoehe_GreenRampPaint", "green_paint", new Vector2(1.0f, 1.0f), 0.0f, 0.26f, new Color(0.22f, 0.44f, 0.20f));
            Material matDeckPavers = CreatePbrMaterial("Mat_Silberhoehe_DeckPavers", "deck_pavers", new Vector2(1.0f, 1.0f), 0.0f, 0.16f, new Color(0.58f, 0.57f, 0.55f));
            Material matSlabs = CreatePbrMaterial("Mat_Silberhoehe_ConcreteSlabs", "slabs", new Vector2(1.0f, 1.0f), 0.0f, 0.14f, new Color(0.62f, 0.61f, 0.59f));
            Material matSchoolYellow = CreateSimpleMaterial("Mat_Silberhoehe_SchoolYellow", new Color(0.86f, 0.70f, 0.30f), 0.0f, 0.30f);
            Material matSchoolBlue = CreateSimpleMaterial("Mat_Silberhoehe_SchoolBlue", new Color(0.20f, 0.34f, 0.70f), 0.0f, 0.30f);
            Material matSignBlue = CreateSimpleMaterial("Mat_Silberhoehe_SignBlue", new Color(0.12f, 0.42f, 0.78f), 0.0f, 0.45f);
            Material matPingPong = CreateSimpleMaterial("Mat_Silberhoehe_TableTennisTop", new Color(0.18f, 0.32f, 0.26f), 0.0f, 0.35f);

            int colliderCount = 0;
            foreach (MeshRenderer mr in park.GetComponentsInChildren<MeshRenderer>(true))
            {
                string n = mr.gameObject.name.ToLowerInvariant();
                bool isScenery = n.StartsWith("scenery_");

                if (n.Contains("green_paint")) mr.sharedMaterial = matGreenPaint;
                else if (n.Contains("school_yellow_walls")) mr.sharedMaterial = matSchoolYellow;
                else if (n.Contains("school_blue_walls")) mr.sharedMaterial = matSchoolBlue;
                else if (n.Contains("sign_blue")) mr.sharedMaterial = matSignBlue;
                else if (n.Contains("sportsground") || n.Contains("grass_pavers")) mr.sharedMaterial = matBrick;
                else if (n.Contains("brick_deck")) mr.sharedMaterial = matDeckPavers;   // decks: grey 20 x 10 cm pavers
                else if (n.Contains("slabs")) mr.sharedMaterial = matSlabs;             // floor: 40 x 40 cm concrete slabs
                else if (n.Contains("kicker_frame")) mr.sharedMaterial = matKickerRed;
                else if (n.Contains("basketball_backboard")) mr.sharedMaterial = matBackboard;
                else if (n.Contains("basketball_hoop_ring")) mr.sharedMaterial = matHoopOrange;
                else if (n.Contains("pingpong_top")) mr.sharedMaterial = matPingPong;
                else if (n.Contains("asphalt")) mr.sharedMaterial = matAsphalt;
                else if (n.Contains("metal") || n.Contains("railing") || n.Contains("flatbar") || n.Contains("fence")) mr.sharedMaterial = matSteel;
                else if (n.Contains("grass")) mr.sharedMaterial = matGrass;
                else if (n.Contains("canopy") || n.Contains("hedge") || n.Contains("ivy")) mr.sharedMaterial = matFoliage;
                else if (n.Contains("trunk")) mr.sharedMaterial = matBark;
                else if (n.Contains("roof")) mr.sharedMaterial = matRoof;
                else if (n.Contains("white_base")) mr.sharedMaterial = matPlaster;
                else if (n.Contains("window_frame")) mr.sharedMaterial = matWinFrame;
                else if (n.Contains("window_glass")) mr.sharedMaterial = matGlass;
                else if (n.Contains("wheelie_bin_rubber")) mr.sharedMaterial = matRubber;
                else if (n.Contains("wheelie_bin")) mr.sharedMaterial = matWheelie;
                else if (n.Contains("brick_border")) mr.sharedMaterial = matBrick;
                else if (n.Contains("konfetti_walls") || n.Contains("north_annex_walls")) mr.sharedMaterial = matWood;
                else mr.sharedMaterial = matConcrete;

                // Mark all static park meshes as ContributeGI + ReflectionProbeStatic for baked GI & AO
                GameObjectUtility.SetStaticEditorFlags(
                    mr.gameObject,
                    StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic
                );

                if (!isScenery || n.Contains("grass") || n.Contains("brick") || n.Contains("fence") || n.Contains("walls") || n.Contains("white_base") || n.Contains("wheelie")
                    || n.Contains("path") || n.Contains("basketball") || n.Contains("pingpong"))
                {
                    if (mr.gameObject.GetComponent<MeshCollider>() == null)
                    {
                        mr.gameObject.AddComponent<MeshCollider>();
                        colliderCount++;
                    }
                }
            }

            // Place Light Probe Grid across the park (0.4m ride height + 2.6m air height) so the dynamic BMX rider & bike
            // receive smooth baked concrete/sky bounce lighting everywhere
            CreateParkLightProbes();

            // Place a baked Reflection Probe over the park center so galvanized steel & chrome bike parts reflect the park + sky
            CreateParkReflectionProbe();

            // Dedicated capsule colliders along every rail / ledge / coping edge (grind_splines.json)
            CreateGrindColliders();

            // Create Player Spawn point slightly above asphalt (matching layout.json)
            // Spawn in the open flat between street line and funbox (from grind_splines.json, already scaled)
            MapInfo info = ReadMapInfo();
            // Subtle Luuke42 B&W stencil tag on the south concrete outer face of the west pool transfer
            PlaceLuuke42GraffitiDecal(
                new Vector3(0.58f * info.map_scale, 0.50f * info.map_scale, 8.58f * info.map_scale),
                Quaternion.Euler(0f, 0f, 0f),
                1.15f * info.map_scale,
                0.49f * info.map_scale,
                0.76f
            );
            var spawn = new GameObject("SpawnPoint");
            spawn.transform.position = new Vector3(info.spawn_point.x, Mathf.Max(0.55f, info.spawn_point.y + 0.45f), info.spawn_point.z);
            spawn.transform.rotation = Quaternion.Euler(0f, info.spawn_point.yaw_deg, 0f);

            Directory.CreateDirectory(Path.GetDirectoryName(ScenePath)!);
            EditorSceneManager.SaveScene(scene, ScenePath);
            AssetDatabase.Refresh();

            var sceneImporter = AssetImporter.GetAtPath(ScenePath);
            if (sceneImporter != null)
            {
                sceneImporter.assetBundleName = MapDisplayName;
                sceneImporter.SaveAndReimport();
            }

            Debug.Log($"[SilberhoeheMapBuilder] Scene created at {ScenePath} ({colliderCount} MeshColliders, 10 PBR materials + 360 Skybox). Ready to export!");
        }

        /// <summary>
        /// One-shot build for agents / command line: Setup -> synchronous lightmap bake -> export.
        /// Unity.exe -batchmode -projectPath "&lt;project&gt;" -executeMethod Luuke42.SilberhoeheSkatepark.Editor.SilberhoeheMapBuilder.BuildAll -logFile build.log -quit
        /// </summary>
        [MenuItem("Tools/BMX Streets/Silberhoehe/Build All (Setup + Bake + Export)")]
        public static void BuildAll()
        {
            SetupSilberhoeheScene();
            if (!File.Exists(ScenePath))
            {
                Debug.LogError("[SilberhoeheMapBuilder] BuildAll: scene was not created, aborting.");
                return;
            }
            Debug.Log("[SilberhoeheMapBuilder] BuildAll: baking lighting (synchronous)...");
            bool baked = Lightmapping.Bake();
            Debug.Log($"[SilberhoeheMapBuilder] BuildAll: bake {(baked ? "finished" : "FAILED (exporting without lightmaps)")}.");
            EditorSceneManager.SaveOpenScenes();
            ExportBmxStreetsMapBundle();
        }

        [MenuItem("Tools/BMX Streets/Silberhoehe/2. Bake Realistic Lighting (Mixed GI + AO)")]
        public static void BakeParkLighting()
        {
            if (!File.Exists(ScenePath))
            {
                EditorUtility.DisplayDialog("Scene Missing", "Run '1. Setup Silberhoehe Scene' first.", "OK");
                return;
            }
            EditorSceneManager.SaveOpenScenes();
            Debug.Log("[SilberhoeheMapBuilder] Starting Progressive GPU/CPU Lightmap Bake (Mixed GI + Baked AO + Light Probes)...");
            Lightmapping.BakeAsync();
        }

        [MenuItem("Tools/BMX Streets/Silberhoehe/3. Export BMX Streets Map Bundle")]
        public static void ExportBmxStreetsMapBundle()
        {
            if (!File.Exists(ScenePath))
            {
                EditorUtility.DisplayDialog("Scene Missing", "Run '1. Setup Silberhoehe Scene' first.", "OK");
                return;
            }

            EditorSceneManager.SaveOpenScenes();
            Directory.CreateDirectory(ExportDir);

            // Exact build settings matching Chelmski spot (UnityFS v8, Unity 2022.3.5f1, LZMA Scene Bundle)
            var builds = new[]
            {
                new AssetBundleBuild
                {
                    assetBundleName = MapDisplayName,
                    assetNames = new[] { ScenePath }
                }
            };

            BuildPipeline.BuildAssetBundles(
                ExportDir,
                builds,
                BuildAssetBundleOptions.None,
                BuildTarget.StandaloneWindows64
            );

            string builtLower = Path.Combine(ExportDir, MapDisplayName.ToLowerInvariant());
            string finalBundle = Path.Combine(ExportDir, MapDisplayName);
            if (File.Exists(builtLower) && !string.Equals(builtLower, finalBundle, StringComparison.Ordinal))
            {
                if (File.Exists(finalBundle)) File.Delete(finalBundle);
                File.Move(builtLower, finalBundle);
            }

            string finalThumb = Path.Combine(ExportDir, MapDisplayName + ".png");
            if (File.Exists(ThumbnailSrcPath))
            {
                File.Copy(ThumbnailSrcPath, finalThumb, overwrite: true);
            }

            foreach (string extra in Directory.GetFiles(ExportDir, "*.manifest"))
            {
                File.Delete(extra);
            }
            string rootManifest = Path.Combine(ExportDir, Path.GetFileName(ExportDir));
            if (File.Exists(rootManifest)) File.Delete(rootManifest);

            Debug.Log($"[SilberhoeheMapBuilder] Exported BMX Streets map to:\n  {Path.GetFullPath(finalBundle)}\n  {Path.GetFullPath(finalThumb)}\nCopy both files to Documents\\BMX Streets\\Maps\\");
            EditorUtility.RevealInFinder(finalBundle);
        }

        // ---------------------------------------------------------------------------------
        // Grind edges. Every spline gets a thin CapsuleCollider + Unity/Dreamteck spline component if installed.
        // authors report that rails became grindable once they had their own colliders.
        // So every spline gets a thin CapsuleCollider. If the game expects a specific layer,
        // put its name in GrindLayerName (it is only applied when that layer exists).
        // ---------------------------------------------------------------------------------
        private const string GrindSplinesPath = AssetRoot + "/output/grind_splines.json";
        private const string GrindLayerName = "Grind";

        [Serializable]
        private class GrindSpline
        {
            public string id = "";
            public string type = "";
            public float[] p0 = Array.Empty<float>();
            public float[] p1 = Array.Empty<float>();
        }

        [Serializable]
        private class GrindSplineFile
        {
            public GrindSpline[] grind_splines = Array.Empty<GrindSpline>();
        }

        [Serializable]
        private class SpawnInfo
        {
            public float x = 0f;
            public float y = 0f;
            public float z = 0f;
            public float yaw_deg = 0f;
        }

        [Serializable]
        private class MapInfo
        {
            public float map_scale = 1f;
            public SpawnInfo spawn_point = new SpawnInfo();
        }

        // map_scale + spawn point written by generate_park.py into grind_splines.json
        private static MapInfo ReadMapInfo()
        {
            if (!File.Exists(GrindSplinesPath)) return new MapInfo();
            MapInfo info = JsonUtility.FromJson<MapInfo>(File.ReadAllText(GrindSplinesPath)) ?? new MapInfo();
            if (info.map_scale <= 0f) info.map_scale = 1f;
            return info;
        }

        [MenuItem("Tools/BMX Streets/Silberhoehe/Rebuild Grind Colliders (current scene)")]
        public static void CreateGrindColliders()
        {
            if (!File.Exists(GrindSplinesPath))
            {
                Debug.LogWarning($"[SilberhoeheMapBuilder] {GrindSplinesPath} not found, no grind colliders created.");
                return;
            }

            GameObject? old = GameObject.Find("Silberhoehe_GrindEdges");
            if (old != null) UnityEngine.Object.DestroyImmediate(old);

            var data = JsonUtility.FromJson<GrindSplineFile>(File.ReadAllText(GrindSplinesPath));
            var root = new GameObject("Silberhoehe_GrindEdges");
            int layer = LayerMask.NameToLayer(GrindLayerName);
            if (layer < 0) layer = LayerMask.NameToLayer("Grindable");
            if (layer < 0)
                Debug.LogWarning($"[SilberhoeheMapBuilder] Layer '{GrindLayerName}' / 'Grindable' does not exist, grind colliders stay on 'Default'.");

            int count = 0;
            int splineCompCount = 0;
            foreach (GrindSpline s in data.grind_splines)
            {
                if (s.p0.Length < 3 || s.p1.Length < 3) continue;
                Vector3 a = new Vector3(s.p0[0], s.p0[1], s.p0[2]);
                Vector3 b = new Vector3(s.p1[0], s.p1[1], s.p1[2]);
                Vector3 dir = b - a;
                float len = dir.magnitude;
                if (len < 0.05f) continue;

                float radius = s.type == "rail" ? 0.035f : 0.025f;
                var go = new GameObject("Grind_" + s.id);
                go.transform.SetParent(root.transform, false);
                go.transform.position = (a + b) * 0.5f;
                go.transform.rotation = Quaternion.FromToRotation(Vector3.up, dir / len);
                if (layer >= 0) go.layer = layer;
                TryAssignGrindTag(go, s.type);
                GameObjectUtility.SetStaticEditorFlags(go, StaticEditorFlags.BatchingStatic);

                var cap = go.AddComponent<CapsuleCollider>();
                cap.direction = 1; // Y axis = along the edge
                cap.radius = radius;
                cap.height = len + 2f * radius;

                if (TryAttachGrindSplineComponent(go, a, b)) splineCompCount++;
                count++;
            }
            EditorSceneManager.MarkSceneDirty(SceneManager.GetActiveScene());
            Debug.Log($"[SilberhoeheMapBuilder] Created {count} grind edge colliders ({splineCompCount} with Unity/Dreamteck spline components).");
        }

        private static void TryAssignGrindTag(GameObject go, string splineType)
        {
            string wanted = (splineType == "rail" || splineType == "coping" || splineType == "angle") ? "Grind_Metal" : "Grind_Concrete";
            foreach (string tag in UnityEditorInternal.InternalEditorUtility.tags)
            {
                if (string.Equals(tag, wanted, StringComparison.OrdinalIgnoreCase) || string.Equals(tag, "Grind", StringComparison.OrdinalIgnoreCase))
                {
                    go.tag = tag;
                    return;
                }
            }
        }

        private static bool TryAttachGrindSplineComponent(GameObject go, Vector3 worldA, Vector3 worldB)
        {
            Type? splineContainerType = FindType("UnityEngine.Splines.SplineContainer");
            Type? bezierKnotType = FindType("UnityEngine.Splines.BezierKnot");
            Type? float3Type = FindType("Unity.Mathematics.float3");
            if (splineContainerType != null && bezierKnotType != null && float3Type != null)
            {
                try
                {
                    Component container = go.AddComponent(splineContainerType);
                    object? spline = splineContainerType.GetProperty("Spline")?.GetValue(container);
                    if (spline != null)
                    {
                        Vector3 la = go.transform.InverseTransformPoint(worldA);
                        Vector3 lb = go.transform.InverseTransformPoint(worldB);
                        object f3a = Activator.CreateInstance(float3Type, la.x, la.y, la.z)!;
                        object f3b = Activator.CreateInstance(float3Type, lb.x, lb.y, lb.z)!;
                        object ka = Activator.CreateInstance(bezierKnotType, f3a)!;
                        object kb = Activator.CreateInstance(bezierKnotType, f3b)!;
                        MethodInfo? addKnot = spline.GetType().GetMethod("Add", new[] { bezierKnotType });
                        if (addKnot != null)
                        {
                            addKnot.Invoke(spline, new[] { ka });
                            addKnot.Invoke(spline, new[] { kb });
                            return true;
                        }
                    }
                }
                catch { }
            }
            Type? dtComputer = FindType("Dreamteck.Splines.SplineComputer");
            Type? dtPoint = FindType("Dreamteck.Splines.SplinePoint");
            if (dtComputer != null && dtPoint != null)
            {
                try
                {
                    Component comp = go.AddComponent(dtComputer);
                    Array pts = Array.CreateInstance(dtPoint, 2);
                    pts.SetValue(Activator.CreateInstance(dtPoint, worldA), 0);
                    pts.SetValue(Activator.CreateInstance(dtPoint, worldB), 1);
                    MethodInfo? setPts = dtComputer.GetMethod("SetPoints", new[] { pts.GetType(), typeof(int) })
                        ?? dtComputer.GetMethod("SetPoints", new[] { pts.GetType() });
                    if (setPts != null)
                    {
                        var args = setPts.GetParameters().Length == 2 ? new object[] { pts, 0 } : new object[] { pts };
                        setPts.Invoke(comp, args);
                        return true;
                    }
                }
                catch { }
            }
            return false;
        }

        private static bool IsHdrpProject() => Shader.Find("HDRP/Lit") != null;

        // ---------------------------------------------------------------------------------
        // Physically consistent HDRP daylight (all values in real-world units):
        //   Sun 80,000 lux  +  sky ~20,000 lux (HDRISky EV 14.1, measured from bockenem_skybox.png)
        //   viewed with a FIXED camera exposure of EV100 13.5.
        // The old setup used sky EV 11 (~2,300 lux, 8x too dark next to a 95,000 lux sun) and its
        // exposure override never reached the scene, so HDRP fell back to auto exposure.
        // ---------------------------------------------------------------------------------
        // Standard HDRP daylight scale compatible with BMX Streets' own lighting/TOD system:
        // Fixed EV100 13.5 was 2-3 stops too dark whenever the game replaced or dimmed the map sun.
        // Clamped Automatic exposure (limitMin..limitMax) adapts cleanly to both our sun and the game's sun.
        private const float SunLux = 25000f;
        private const float SkyExposureEV = 12.8f;
        private const float AutoExposureMinEV = 6.5f;
        private const float AutoExposureMaxEV = 11.8f;
        private const float ExposureCompensation = 0.6f;
        private const float FixedExposureEV100 = 10.8f; // fallback if Automatic is ever switched to Fixed
        // BMX Streets puts its own global volume (fog, colour grading) over mod maps. This map's
        // volume gets a very high priority so every parameter it overrides wins in game.
        private const float VolumePriority = 10000f;
        // Fallback if the game drops the map's realtime sun (no sun shadows in game):
        // bake the sun's direct light and shadows into the lightmaps as well.
        private const string SunBakedPrefKey = "Luuke42." + nameof(SilberhoeheMapBuilder) + ".SunFullyBaked";
        private static bool SunFullyBaked => EditorPrefs.GetBool(SunBakedPrefKey, false);

        [MenuItem("Tools/BMX Streets/Silberhoehe/Option: Toggle Sun Fully Baked (fallback)")]
        public static void ToggleSunFullyBaked()
        {
            EditorPrefs.SetBool(SunBakedPrefKey, !SunFullyBaked);
            ConfigureSun();
            EditorSceneManager.MarkSceneDirty(SceneManager.GetActiveScene());
            EditorUtility.DisplayDialog(
                "Sun bake mode",
                SunFullyBaked
                    ? "Sun is now BAKED: direct sunlight and shadows go into the lightmaps (works even if the game removes the map's sun; the rider casts no sun shadow from this light).\n\nSave, bake and export again."
                    : "Sun is MIXED again (realtime direct light and shadows, baked indirect light).\n\nSave, bake and export again.",
                "OK");
        }
        private const string VolumeObjectName = "Silberhoehe_HDRP_GlobalVolume";

        [MenuItem("Tools/BMX Streets/Silberhoehe/Fix Lighting & Exposure (current scene)")]
        public static void FixLightingAndExposure()
        {
            ConfigureSun();
            GameObject? oldVolume = GameObject.Find(VolumeObjectName);
            if (oldVolume != null) UnityEngine.Object.DestroyImmediate(oldVolume);
            SetupSkyboxAndVolume();
            EditorSceneManager.MarkSceneDirty(SceneManager.GetActiveScene());
            EditorUtility.DisplayDialog(
                "Silberhoehe Lighting",
                "Sun, sky and fixed exposure repaired.\n\nSave the scene, then run\n'2. Bake Realistic Lighting' again before exporting.",
                "OK");
        }

        private static void ConfigureSun()
        {
            Light? sun = null;
            foreach (Light l in UnityEngine.Object.FindObjectsOfType<Light>())
                if (l.type == LightType.Directional) { sun = l; break; }
            if (sun == null)
            {
                sun = new GameObject("Directional Light").AddComponent<Light>();
                sun.type = LightType.Directional;
            }

            sun.lightmapBakeType = SunFullyBaked ? LightmapBakeType.Baked : LightmapBakeType.Mixed;
            // Afternoon sun from the South-West (Unity world: +X East, +Z North), shining NE and down
            sun.transform.rotation = Quaternion.LookRotation(new Vector3(0.52f, -0.58f, 0.63f).normalized, Vector3.up);
            sun.color = new Color(1.0f, 0.96f, 0.90f);
            sun.shadows = LightShadows.Soft;

            if (!IsHdrpProject())
            {
                sun.intensity = 1.35f; // unitless in URP / Built-in
                return;
            }

            // HDRP keeps its own intensity in HDAdditionalLightData and overwrites Light.intensity
            // from it, so the value has to go through SetIntensity(), not Light.intensity.
            sun.intensity = SunLux;
            Type? hdLightType = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalLightData");
            if (hdLightType != null)
            {
                Component hdLight = sun.GetComponent(hdLightType) ?? sun.gameObject.AddComponent(hdLightType);
                Type? lightUnitType = FindType("UnityEngine.Rendering.HighDefinition.LightUnit");
                MethodInfo? setIntensityWithUnit = lightUnitType != null
                    ? hdLightType.GetMethod("SetIntensity", new[] { typeof(float), lightUnitType })
                    : null;
                if (setIntensityWithUnit != null && lightUnitType != null)
                {
                    object luxEnum = Enum.Parse(lightUnitType, "Lux");
                    setIntensityWithUnit.Invoke(hdLight, new object[] { SunLux, luxEnum });
                }
                else
                {
                    MethodInfo? setIntensity = hdLightType.GetMethod("SetIntensity", new[] { typeof(float) });
                    if (setIntensity != null) setIntensity.Invoke(hdLight, new object[] { SunLux });
                    else hdLightType.GetProperty("intensity")?.SetValue(hdLight, SunLux);
                }
                EditorUtility.SetDirty(hdLight);
            }
            EditorUtility.SetDirty(sun);
        }

        private static void ConfigureLightingSettings()
        {
            var settings = new LightingSettings
            {
                bakedGI = true,
                realtimeGI = false,
                mixedBakeMode = MixedLightingMode.IndirectOnly,
                lightmapper = LightingSettings.Lightmapper.ProgressiveGPU,
                ao = true,
                aoMaxDistance = 1.4f,
                aoExponentIndirect = 1.25f,
                aoExponentDirect = 0.35f,
                lightmapResolution = 24f,
                lightmapMaxSize = 2048,
                filteringMode = LightingSettings.FilterMode.Auto
            };
            string settingsPath = AssetRoot + "/Silberhoehe_LightingSettings.lighting";
            AssetDatabase.CreateAsset(settings, settingsPath);
            Lightmapping.lightingSettings = settings;
        }

        private static void CreateParkLightProbes()
        {
            var go = new GameObject("Silberhoehe_LightProbeGroup");
            var lpg = go.AddComponent<LightProbeGroup>();
            var probes = new System.Collections.Generic.List<Vector3>();
            float s = ReadMapInfo().map_scale;
            for (float x = -13f * s; x <= 13f * s; x += 4.33f)
            {
                for (float z = -17f * s; z <= 17f * s; z += 4.85f)
                {
                    probes.Add(new Vector3(x, 0.45f, z));
                    probes.Add(new Vector3(x, 2.65f, z));
                }
            }
            lpg.probePositions = probes.ToArray();
        }

        private static void CreateParkReflectionProbe()
        {
            var go = new GameObject("Silberhoehe_ReflectionProbe");
            float s = ReadMapInfo().map_scale;
            go.transform.position = new Vector3(0f, 3.2f, 0f);
            var rp = go.AddComponent<ReflectionProbe>();
            rp.mode = UnityEngine.Rendering.ReflectionProbeMode.Baked;
            rp.boxProjection = true;
            rp.size = new Vector3(30f * s, 14f, 38f * s);
            rp.resolution = 256;
        }

        private static void SetupSkyboxAndVolume()
        {
            if (!File.Exists(SkyboxTexPath))
            {
                Debug.LogWarning($"[SilberhoeheMapBuilder] Skybox texture not found at {SkyboxTexPath}");
                return;
            }

            var ti = AssetImporter.GetAtPath(SkyboxTexPath) as TextureImporter;
            if (ti != null)
            {
                ti.maxTextureSize = 2048;
                ti.sRGBTexture = true;
                // In HDRP, HDRISky expects a Cubemap generated from Equirectangular (LatLong);
                // in Built-in/URP, Skybox/Panoramic expects a 2D LatLong texture.
                ti.textureShape = IsHdrpProject() ? TextureImporterShape.TextureCube : TextureImporterShape.Texture2D;
                if (IsHdrpProject())
                    ti.generateCubemap = TextureImporterGenerateCubemap.AutoCubemap; // 2:1 image -> LatLong (equirectangular)
                ti.SaveAndReimport();
            }

            // 1. Standard / URP Panoramic Skybox Material (also great fallback in Scene View)
            Shader skyShader = Shader.Find("Skybox/Panoramic");
            if (!IsHdrpProject() && skyShader != null)
            {
                string matDir = AssetRoot + "/Materials";
                Directory.CreateDirectory(matDir);
                string skyMatPath = matDir + "/Mat_Silberhoehe_Skybox.mat";
                var skyMat = new Material(skyShader);
                Texture2D skyTex2D = AssetDatabase.LoadAssetAtPath<Texture2D>(SkyboxTexPath);
                if (skyTex2D != null) skyMat.SetTexture("_MainTex", skyTex2D);
                AssetDatabase.CreateAsset(skyMat, skyMatPath);
                RenderSettings.skybox = skyMat;
                DynamicGI.UpdateEnvironment();
            }

            // 2. HDRP Global Volume (VisualEnvironment + HDRISky + Fog + Exposure) via Reflection
            // so this script compiles cleanly in HDRP, URP, and Standard Unity projects alike!
            if (IsHdrpProject())
            {
                TryCreateHdrpSkyVolume();
            }
        }

        private static void TryCreateHdrpSkyVolume()
        {
            try
            {
                Type? volumeType = FindType("UnityEngine.Rendering.Volume");
                Type? profileType = FindType("UnityEngine.Rendering.VolumeProfile");
                Type? visEnvType = FindType("UnityEngine.Rendering.HighDefinition.VisualEnvironment");
                Type? hdriSkyType = FindType("UnityEngine.Rendering.HighDefinition.HDRISky");
                Type? fogType = FindType("UnityEngine.Rendering.HighDefinition.Fog");
                Type? exposureType = FindType("UnityEngine.Rendering.HighDefinition.Exposure");
                if (volumeType == null || profileType == null || visEnvType == null || hdriSkyType == null) return;

                var volGo = new GameObject(VolumeObjectName);
                Component volComp = volGo.AddComponent(volumeType);
                // Volume.isGlobal / Volume.sharedProfile are public FIELDS, not properties.
                SetMember(volComp, "isGlobal", true);
                SetMember(volComp, "priority", VolumePriority);
                SetMember(volComp, "weight", 1.0f);

                string profilePath = AssetRoot + "/Silberhoehe_HDRP_Profile.asset";
                AssetDatabase.DeleteAsset(profilePath);
                ScriptableObject profile = ScriptableObject.CreateInstance(profileType);
                AssetDatabase.CreateAsset(profile, profilePath);

                MethodInfo? addMethod = profileType.GetMethod("Add", new[] { typeof(Type), typeof(bool) });
                if (addMethod == null) throw new MissingMethodException("VolumeProfile.Add(Type, bool)");

                // Every override must be stored INSIDE the profile asset, otherwise it is lost on
                // scene reload and is missing from the exported AssetBundle (= empty profile in game).
                object AddOverride(Type t)
                {
                    var comp = (ScriptableObject)addMethod.Invoke(profile, new object[] { t, false })!;
                    comp.hideFlags = HideFlags.HideInInspector | HideFlags.HideInHierarchy;
                    AssetDatabase.AddObjectToAsset(comp, profile);
                    return comp;
                }

                // VisualEnvironment -> sky type HDRI Sky (SkyType.HDRI = 1) + Dynamic sky ambient
                object visEnv = AddOverride(visEnvType);
                SetVolumeParam(visEnv, "skyType", 1);
                SetVolumeParam(visEnv, "skyAmbientMode", "Dynamic");

                // HDRISky -> 360 cubemap, EV 14.1 = ~20,000 lux upper hemisphere (measured from the PNG)
                object hdriSky = AddOverride(hdriSkyType);
                Cubemap? skyCube = AssetDatabase.LoadAssetAtPath<Cubemap>(SkyboxTexPath);
                if (skyCube != null) SetVolumeParam(hdriSky, "hdriSky", skyCube);
                else Debug.LogWarning("[SilberhoeheMapBuilder] bockenem_skybox.png did not import as a Cubemap; HDRI Sky stays empty.");
                SetVolumeParam(hdriSky, "skyIntensityMode", "Exposure");
                SetVolumeParam(hdriSky, "exposure", SkyExposureEV);
                SetVolumeParam(hdriSky, "multiplier", 1.0f);

                // Subtle afternoon atmospheric fog
                if (fogType != null)
                {
                    object fog = AddOverride(fogType);
                    SetVolumeParam(fog, "enabled", true);
                    SetVolumeParam(fog, "meanFreePath", 450.0f);
                    // the game's own fog may be dense, tinted and volumetric: pin the defaults
                    SetVolumeParam(fog, "baseHeight", 0.0f);
                    SetVolumeParam(fog, "maximumHeight", 50.0f);
                    SetVolumeParam(fog, "colorMode", "SkyColor");
                    SetVolumeParam(fog, "enableVolumetricFog", false);
                }

                // Clamped AUTOMATIC exposure so the map stays bright and balanced both in Unity
                // and in BMX Streets even if the game swaps/dims the directional light or changes time of day.
                if (exposureType != null)
                {
                    object exp = AddOverride(exposureType);
                    SetVolumeParam(exp, "mode", "Automatic");
                    SetVolumeParam(exp, "limitMin", AutoExposureMinEV);
                    SetVolumeParam(exp, "limitMax", AutoExposureMaxEV);
                    SetVolumeParam(exp, "compensation", ExposureCompensation);
                    SetVolumeParam(exp, "fixedExposure", FixedExposureEV100);
                }

                // Neutral colour grading and lighting multipliers. Without them the game's grading
                // (blue tint, contrast, vignette, dimmed indirect light) applies to the map.
                Type? colorAdjType = FindType("UnityEngine.Rendering.HighDefinition.ColorAdjustments");
                if (colorAdjType != null)
                {
                    object ca = AddOverride(colorAdjType);
                    SetVolumeParam(ca, "postExposure", 0.0f);
                    SetVolumeParam(ca, "contrast", 0.0f);
                    SetVolumeParam(ca, "saturation", 0.0f);
                    SetVolumeParam(ca, "hueShift", 0.0f);
                    SetVolumeParam(ca, "colorFilter", Color.white);
                }
                Type? whiteBalanceType = FindType("UnityEngine.Rendering.HighDefinition.WhiteBalance");
                if (whiteBalanceType != null)
                {
                    object wb = AddOverride(whiteBalanceType);
                    SetVolumeParam(wb, "temperature", 0.0f);
                    SetVolumeParam(wb, "tint", 0.0f);
                }
                Type? vignetteType = FindType("UnityEngine.Rendering.HighDefinition.Vignette");
                if (vignetteType != null)
                {
                    object vg = AddOverride(vignetteType);
                    SetVolumeParam(vg, "intensity", 0.0f);
                }
                Type? tonemappingType = FindType("UnityEngine.Rendering.HighDefinition.Tonemapping");
                if (tonemappingType != null)
                {
                    object tm = AddOverride(tonemappingType);
                    // Neutral avoids ACES crushing dark concrete/asphalt shadows
                    SetVolumeParam(tm, "mode", "Neutral");
                }
                Type? indirectType = FindType("UnityEngine.Rendering.HighDefinition.IndirectLightingController");
                if (indirectType != null)
                {
                    object ic = AddOverride(indirectType);
                    SetVolumeParam(ic, "indirectDiffuseLightingMultiplier", 1.15f);
                    SetVolumeParam(ic, "reflectionLightingMultiplier", 1.0f);
                }

                SetMember(volComp, "sharedProfile", profile);
                EditorUtility.SetDirty(profile);
                EditorUtility.SetDirty(volComp);

                // Baked GI in HDRP takes its sky light from StaticLightingSky, not from the Volume.
                // Without it the lightmaps get no sky bounce and every shadow bakes near black.
                Type? staticSkyType = FindType("UnityEngine.Rendering.HighDefinition.StaticLightingSky");
                if (staticSkyType != null)
                {
                    Component staticSky = volGo.AddComponent(staticSkyType);
                    SetMember(staticSky, "profile", profile);
                    SetMember(staticSky, "staticLightingSkyUniqueID", 1);
                    EditorUtility.SetDirty(staticSky);
                }

                AssetDatabase.SaveAssets();
                Debug.Log($"[SilberhoeheMapBuilder] HDRP volume: HDRI sky EV {SkyExposureEV}, sun {SunLux} lux, auto exposure EV [{AutoExposureMinEV}..{AutoExposureMaxEV}] +{ExposureCompensation} (neutral tonemap), volume priority {VolumePriority}, sun {(SunFullyBaked ? "baked" : "mixed")}.");
            }
            catch (Exception ex)
            {
                Debug.LogWarning($"[SilberhoeheMapBuilder] HDRP Volume setup skipped ({ex.Message}). You can assign bockenem_skybox.png manually to your HDRI Sky Volume.");
            }
        }

        private static void SetVolumeParam(object? component, string fieldName, object value)
        {
            if (component == null) return;
            FieldInfo? fi = component.GetType().GetField(fieldName, BindingFlags.Public | BindingFlags.Instance);
            object? param = fi?.GetValue(component);
            if (param == null)
            {
                Debug.LogWarning($"[SilberhoeheMapBuilder] {component.GetType().Name}.{fieldName} not found.");
                return;
            }
            param.GetType().GetProperty("overrideState")?.SetValue(param, true);
            PropertyInfo? valueProp = param.GetType().GetProperty("value");
            if (valueProp == null) return;
            // Enum parameters (ExposureMode, SkyIntensityMode, ...) are passed by member name.
            if (value is string s && valueProp.PropertyType.IsEnum)
                value = Enum.Parse(valueProp.PropertyType, s);
            valueProp.SetValue(param, value);
        }

        // Sets a public field or property, whichever the type exposes.
        private static void SetMember(object target, string name, object value)
        {
            Type t = target.GetType();
            FieldInfo? f = t.GetField(name, BindingFlags.Public | BindingFlags.Instance);
            if (f != null) { f.SetValue(target, value); return; }
            PropertyInfo? p = t.GetProperty(name, BindingFlags.Public | BindingFlags.Instance);
            if (p != null && p.CanWrite) { p.SetValue(target, value); return; }
            Debug.LogWarning($"[SilberhoeheMapBuilder] {t.Name}.{name} not found.");
        }

        private static Type? FindType(string fullName)
        {
            foreach (Assembly asm in AppDomain.CurrentDomain.GetAssemblies())
            {
                Type? t = asm.GetType(fullName);
                if (t != null) return t;
            }
            return null;
        }

        private static Shader FindLitShader()
        {
            return Shader.Find("HDRP/Lit")
                ?? Shader.Find("Universal Render Pipeline/Lit")
                ?? Shader.Find("Standard");
        }

        private static Material CreateSimpleMaterial(string name, Color color, float metallic, float smoothness)
        {
            string matDir = AssetRoot + "/Materials";
            Directory.CreateDirectory(matDir);
            string matPath = $"{matDir}/{name}.mat";

            var mat = new Material(FindLitShader());
            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", color);
            if (mat.HasProperty("_Color")) mat.SetColor("_Color", color);
            if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", metallic);
            if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", smoothness);
            if (mat.HasProperty("_Glossiness")) mat.SetFloat("_Glossiness", smoothness);

            AssetDatabase.CreateAsset(mat, matPath);
            return mat;
        }

        private static string ResolveTexPath(string path)
        {
            if (File.Exists(path) || !path.StartsWith(TexDir)) return path;
            string alt = SharedTexDir + path.Substring(TexDir.Length);
            if (File.Exists(alt))
            {
                return alt;
            }
            Debug.LogWarning($"[SilberhoeheMapBuilder] Texture missing: {path} (also checked {alt}). Copy mods/bockenem-skatepark/output/textures/ into {TexDir} or {SharedTexDir}.");
            return path;
        }

        private static Material CreatePbrMaterial(string name, string texPrefix, Vector2 tiling, float metallic, float smoothness, Color? fallbackColor = null)
        {
            Material mat = CreateSimpleMaterial(name, fallbackColor ?? Color.white, metallic, smoothness);

            string albedoPath = ResolveTexPath($"{TexDir}/{texPrefix}_albedo.png");
            string normalPath = ResolveTexPath($"{TexDir}/{texPrefix}_normal.png");
            string maskPath = ResolveTexPath($"{TexDir}/{texPrefix}_hdrp_maskmap.png");

            ConfigureTextureImport(albedoPath, isNormal: false, isSrgb: true);
            ConfigureTextureImport(normalPath, isNormal: true, isSrgb: false);
            ConfigureTextureImport(maskPath, isNormal: false, isSrgb: false);

            Texture2D albedo = AssetDatabase.LoadAssetAtPath<Texture2D>(albedoPath);
            Texture2D normal = AssetDatabase.LoadAssetAtPath<Texture2D>(normalPath);
            Texture2D mask = AssetDatabase.LoadAssetAtPath<Texture2D>(maskPath);

            if (albedo != null)
            {
                if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", Color.white);
                if (mat.HasProperty("_Color")) mat.SetColor("_Color", Color.white);
                if (mat.HasProperty("_BaseColorMap")) { mat.SetTexture("_BaseColorMap", albedo); mat.SetTextureScale("_BaseColorMap", tiling); }
                if (mat.HasProperty("_BaseMap")) { mat.SetTexture("_BaseMap", albedo); mat.SetTextureScale("_BaseMap", tiling); }
                if (mat.HasProperty("_MainTex")) { mat.SetTexture("_MainTex", albedo); mat.SetTextureScale("_MainTex", tiling); }
            }
            if (normal != null)
            {
                if (mat.HasProperty("_NormalMap")) { mat.SetTexture("_NormalMap", normal); mat.SetTextureScale("_NormalMap", tiling); }
                if (mat.HasProperty("_BumpMap")) { mat.SetTexture("_BumpMap", normal); mat.SetTextureScale("_BumpMap", tiling); }
                if (mat.HasProperty("_NormalScale")) mat.SetFloat("_NormalScale", 1.0f);
                mat.EnableKeyword("_NORMALMAP");
                mat.EnableKeyword("_NORMALMAP_TANGENT_SPACE");
            }
            if (mask != null && mat.HasProperty("_MaskMap"))
            {
                mat.SetTexture("_MaskMap", mask);
                mat.SetTextureScale("_MaskMap", tiling);
                mat.EnableKeyword("_MASKMAP");
            }

            ValidateHdrpMaterial(mat);
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static void ValidateHdrpMaterial(Material mat)
        {
            Type? hdMatType = FindType("UnityEditor.Rendering.HighDefinition.HDMaterial");
            MethodInfo? validate = hdMatType?.GetMethod("ValidateMaterial", BindingFlags.Public | BindingFlags.Static, null, new[] { typeof(Material) }, null);
            validate?.Invoke(null, new object[] { mat });
        }

        private static void ConfigureTextureImport(string assetPath, bool isNormal, bool isSrgb)
        {
            var ti = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (ti == null) return;
            ti.textureType = isNormal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            ti.sRGBTexture = isSrgb;
            ti.mipmapEnabled = true;
            ti.filterMode = FilterMode.Trilinear;
            ti.anisoLevel = 16;
            ti.maxTextureSize = 2048;
            ti.textureCompression = TextureImporterCompression.CompressedHQ;
            ti.SaveAndReimport();
        }

        private static void PlaceLuuke42GraffitiDecal(Vector3 pos, Quaternion rot, float width, float height, float alpha)
        {
            string texPath = ResolveTexPath($"{TexDir}/luuke42_graffiti.png");
            if (!File.Exists(texPath)) return;
            var ti = AssetImporter.GetAtPath(texPath) as TextureImporter;
            if (ti != null)
            {
                ti.textureType = TextureImporterType.Default;
                ti.sRGBTexture = true;
                ti.alphaIsTransparency = true;
                ti.mipmapEnabled = true;
                ti.filterMode = FilterMode.Trilinear;
                ti.anisoLevel = 16;
                ti.wrapMode = TextureWrapMode.Clamp;
                ti.SaveAndReimport();
            }
            Texture2D tex = AssetDatabase.LoadAssetAtPath<Texture2D>(texPath);
            if (tex == null) return;

            Material mat = CreateSimpleMaterial("Mat_Luuke42_GraffitiDecal", new Color(1f, 1f, 1f, alpha), 0.0f, 0.14f);
            if (mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", tex);
            if (mat.HasProperty("_BaseMap")) mat.SetTexture("_BaseMap", tex);
            if (mat.HasProperty("_MainTex")) mat.SetTexture("_MainTex", tex);
            if (mat.HasProperty("_SurfaceType")) mat.SetFloat("_SurfaceType", 1f);
            if (mat.HasProperty("_BlendMode")) mat.SetFloat("_BlendMode", 0f);
            if (mat.HasProperty("_SrcBlend")) mat.SetFloat("_SrcBlend", (float)UnityEngine.Rendering.BlendMode.SrcAlpha);
            if (mat.HasProperty("_DstBlend")) mat.SetFloat("_DstBlend", (float)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
            if (mat.HasProperty("_ZWrite")) mat.SetFloat("_ZWrite", 0f);
            if (mat.HasProperty("_TransparentZWrite")) mat.SetFloat("_TransparentZWrite", 0f);
            mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            mat.renderQueue = 3000;
            ValidateHdrpMaterial(mat);
            EditorUtility.SetDirty(mat);

            GameObject quad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            quad.name = "Luuke42_GraffitiDecal";
            UnityEngine.Object.DestroyImmediate(quad.GetComponent<Collider>());
            quad.transform.position = pos;
            quad.transform.rotation = rot;
            quad.transform.localScale = new Vector3(width, height, 1f);
            var mr = quad.GetComponent<MeshRenderer>();
            mr.sharedMaterial = mat;
            mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
        }
    }
}
