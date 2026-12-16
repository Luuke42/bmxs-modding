using System;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Luuke42.OchtersumSkatepark.Editor
{
    /// <summary>
    /// 1-click Unity 2022.3.5f1 Editor builder & BMX Streets Scene AssetBundle exporter.
    ///
    /// Automatically wires:
    ///   - Tileable 1024px PBR materials (Albedo + Normal + HDRP MaskMap): plywood, wood slats, pavers + shared textures
    ///   - 360-degree equirectangular cloud skybox (RenderSettings.skybox + HDRP Global Volume HDRISky/Fog/Exposure)
    ///   - Matching afternoon sunlight direction
    ///   - MeshColliders on all rideable surfaces + SpawnPoint
    ///   - Exact UnityFS 2022.3.5f1 LZMA Scene AssetBundle export ("Skatepark Ochtersum" + "Skatepark Ochtersum.png")
    /// </summary>
    public static class OchtersumMapBuilder
    {
        private const string MapDisplayName = "Skatepark Ochtersum";
        private const string AssetRoot = "Assets/OchtersumSkatepark";
        private const string ScenePath = AssetRoot + "/SkateparkOchtersum.unity";
        private const string MeshPath = AssetRoot + "/output/ochtersum_skatepark.obj";
        private const string TexDir = AssetRoot + "/output/textures";
        private const string FoliageDir = AssetRoot + "/output/foliage";
        // Shared textures (asphalt, concrete, grass, skybox ...) come from the Bockenem map. They belong in TexDir (see README);
        // if one is missing there, the builder takes it from the Bockenem folder when that map is in the same project.
        private const string SharedTexDir = "Assets/BockenemSkatepark/output/textures";
        private static string SkyboxTexPath => ResolveTexPath(TexDir + "/bockenem_skybox.png");
        private const string ThumbnailSrcPath = AssetRoot + "/output/Skatepark Ochtersum.png";
        private const string ExportDir = "Exports/OchtersumSkatepark";

        [MenuItem("Tools/BMX Streets/Ochtersum/1. Setup Ochtersum Scene")]
        public static void SetupOchtersumScene()
        {
            if (!File.Exists(MeshPath))
            {
                EditorUtility.DisplayDialog(
                    "Ochtersum Mesh Not Found",
                    $"Expected OBJ at:\n{MeshPath}\n\nCopy mods/ochtersum-skatepark/output/ into {AssetRoot}/output/ first.",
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

            // Instantiate Ochtersum Skatepark root
            GameObject prefab = AssetDatabase.LoadAssetAtPath<GameObject>(MeshPath);
            GameObject park = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            park.name = "OchtersumSkatepark_Root";
            park.transform.position = Vector3.zero;
            park.transform.rotation = Quaternion.identity;

            // Shared PBR materials (textures from ../bockenem-skatepark/output/textures/, see README)
            Material matAsphalt = CreatePbrMaterial("Mat_Ochtersum_Asphalt", "asphalt", new Vector2(1.0f, 1.0f), 0.0f, 0.20f);
            Material matConcrete = CreatePbrMaterial("Mat_Ochtersum_Concrete", "concrete", new Vector2(0.5f, 0.5f), 0.0f, 0.36f);
            Material matSteel = CreatePbrMaterial("Mat_Ochtersum_GalvanizedSteel", "galvanized_steel", new Vector2(1.5f, 1.5f), 0.85f, 0.58f);
            Material matRoof = CreatePbrMaterial("Mat_Ochtersum_RoofTile", "roof_tiles", new Vector2(0.45f, 0.45f), 0.0f, 0.25f);
            Material matPlaster = CreatePbrMaterial("Mat_Ochtersum_WhitePlaster", "white_plaster", new Vector2(0.4f, 0.4f), 0.0f, 0.16f);
            Material matGrass = CreatePbrMaterial("Mat_Ochtersum_Grass", "grass", new Vector2(0.18f, 0.18f), 0.0f, 0.12f);
            Material matFoliage = CreatePbrMaterial("Mat_Ochtersum_Foliage", "foliage", new Vector2(0.6f, 0.6f), 0.0f, 0.18f);
            Material matBark = CreatePbrMaterial("Mat_Ochtersum_Bark", "bark", new Vector2(1.0f, 0.5f), 0.0f, 0.12f);

            // Ochtersum textures from generate_textures.py (after the owner's photos of the old wooden park).
            // UVs are meters x 0.5: tiling t covers 2 / t meters. Plywood sheets are 2.44 m -> 0.82.
            Material matPlywood = CreatePbrMaterial("Mat_Ochtersum_Plywood", "wood", new Vector2(0.82f, 0.82f), 0.0f, 0.22f);
            Material matPlywoodDark = CreatePbrMaterial("Mat_Ochtersum_PlywoodCharcoal", "wood_dark", new Vector2(0.82f, 0.82f), 0.0f, 0.20f);
            Material matPlywoodGrey = CreatePbrMaterial("Mat_Ochtersum_PlywoodGrey", "wood_grey", new Vector2(0.82f, 0.82f), 0.0f, 0.20f);
            Material matPlywoodWhite = CreatePbrMaterial("Mat_Ochtersum_PlywoodWhite", "wood_white", new Vector2(0.82f, 0.82f), 0.0f, 0.24f);
            Material matSlats = CreatePbrMaterial("Mat_Ochtersum_WoodSlats", "wood_slats", new Vector2(1.0f, 1.0f), 0.0f, 0.20f);
            Material matPavers = CreatePbrMaterial("Mat_Ochtersum_Pavers", "pavers", new Vector2(1.0f, 1.0f), 0.0f, 0.15f);

            // Small accent materials
            Material matPink = CreateSimpleMaterial("Mat_Ochtersum_PinkRail", new Color(0.86f, 0.20f, 0.55f), 0.55f, 0.50f);
            Material matGlass = CreateSimpleMaterial("Mat_Ochtersum_Glass", new Color(0.14f, 0.19f, 0.24f), 0.15f, 0.90f);
            Material matBinRed = CreateSimpleMaterial("Mat_Ochtersum_BinRed", new Color(0.72f, 0.12f, 0.10f), 0.0f, 0.45f);
            Material matGoalWhite = CreateSimpleMaterial("Mat_Ochtersum_GoalWhite", new Color(0.92f, 0.92f, 0.90f), 0.3f, 0.50f);
            Material matContainerRed = CreateSimpleMaterial("Mat_Ochtersum_ContainerRed", new Color(0.62f, 0.16f, 0.12f), 0.45f, 0.35f);
            Material matTurfGreen = CreateSimpleMaterial("Mat_Ochtersum_TurfGreen", new Color(0.20f, 0.42f, 0.22f), 0.0f, 0.15f);

            bool hasSketchfabFoliage = File.Exists(FoliageDir + "/spruce_tree.obj")
                && File.Exists(FoliageDir + "/foliage_placements.json");

            int colliderCount = 0;
            foreach (MeshRenderer mr in park.GetComponentsInChildren<MeshRenderer>(true))
            {
                string n = mr.gameObject.name.ToLowerInvariant();
                bool isScenery = n.StartsWith("scenery_");

                if (n.Contains("wood_slats")) mr.sharedMaterial = matSlats;          // steep quarter: vertical planks
                else if (n.Contains("wood_dark")) mr.sharedMaterial = matPlywoodDark;  // curbs, manny pad divider
                else if (n.Contains("wood_grey")) mr.sharedMaterial = matPlywoodGrey;  // plateau ramps, wallride slope
                else if (n.Contains("wood_white")) mr.sharedMaterial = matPlywoodWhite; // plateau curbs, wallride wall
                else if (n.Contains("_wood")) mr.sharedMaterial = matPlywood;        // all other ramps: reddish brown plywood
                else if (n.Contains("concrete_steps")) mr.sharedMaterial = matPlaster; // white painted stairs
                else if (n.Contains("pink")) mr.sharedMaterial = matPink;            // pink rails (funbox, stairs)
                else if (n.Contains("pavers")) mr.sharedMaterial = matPavers;        // floor
                else if (n.Contains("bin_red")) mr.sharedMaterial = matBinRed;
                else if (n.Contains("goal_white")) mr.sharedMaterial = matGoalWhite;
                else if (n.Contains("container_red")) mr.sharedMaterial = matContainerRed; // KREO shipping containers
                else if (n.Contains("turf_green")) mr.sharedMaterial = matTurfGreen;       // artificial turf court
                else if (n.Contains("asphalt")) mr.sharedMaterial = matAsphalt;
                else if (n.Contains("metal") || n.Contains("railing") || n.Contains("fence")) mr.sharedMaterial = matSteel;
                else if (n.Contains("grass")) mr.sharedMaterial = matGrass;
                else if (n.Contains("canopy") || n.Contains("hedge")) mr.sharedMaterial = matFoliage;
                else if (n.Contains("trunk")) mr.sharedMaterial = matBark;
                else if (n.Contains("roof")) mr.sharedMaterial = matRoof;
                else if (n.Contains("window_glass")) mr.sharedMaterial = matGlass;
                else if (n.Contains("white_base")) mr.sharedMaterial = matPlaster;
                else mr.sharedMaterial = matConcrete;                                 // spine, plateau deck

                // Mark all static park meshes as ContributeGI + ReflectionProbeStatic for baked GI & AO
                GameObjectUtility.SetStaticEditorFlags(
                    mr.gameObject,
                    StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic
                );

                if (!isScenery || n.Contains("grass") || n.Contains("fence") || n.Contains("walls") || n.Contains("white_base")
                    || n.Contains("path") || n.Contains("bike_rack") || n.Contains("bin_red") || n.Contains("goal") || n.Contains("container"))
                {
                    if (mr.gameObject.GetComponent<MeshCollider>() == null)
                    {
                        mr.gameObject.AddComponent<MeshCollider>();
                        colliderCount++;
                    }
                }
            }

            // Spawn real CC-BY-4.0 Sketchfab Spruce Trees, Poplar Trees & Fence Ivy from output/foliage/
            if (hasSketchfabFoliage)
            {
                SpawnSketchfabFoliage();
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
            var spawn = new GameObject("SpawnPoint");
            spawn.transform.position = new Vector3(info.spawn_point.x, 0.55f, info.spawn_point.z);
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

            Debug.Log($"[OchtersumMapBuilder] Scene created at {ScenePath} ({colliderCount} MeshColliders, PBR materials + 360 Skybox). Ready to export!");
        }

        /// <summary>
        /// One-shot build for agents / command line: Setup -> synchronous lightmap bake -> export.
        /// Unity.exe -batchmode -projectPath "&lt;project&gt;" -executeMethod Luuke42.OchtersumSkatepark.Editor.OchtersumMapBuilder.BuildAll -logFile build.log -quit
        /// </summary>
        [MenuItem("Tools/BMX Streets/Ochtersum/Build All (Setup + Bake + Export)")]
        public static void BuildAll()
        {
            SetupOchtersumScene();
            if (!File.Exists(ScenePath))
            {
                Debug.LogError("[OchtersumMapBuilder] BuildAll: scene was not created, aborting.");
                return;
            }
            Debug.Log("[OchtersumMapBuilder] BuildAll: baking lighting (synchronous)...");
            bool baked = Lightmapping.Bake();
            Debug.Log($"[OchtersumMapBuilder] BuildAll: bake {(baked ? "finished" : "FAILED (exporting without lightmaps)")}.");
            EditorSceneManager.SaveOpenScenes();
            ExportBmxStreetsMapBundle();
        }

        [MenuItem("Tools/BMX Streets/Ochtersum/2. Bake Realistic Lighting (Mixed GI + AO)")]
        public static void BakeParkLighting()
        {
            if (!File.Exists(ScenePath))
            {
                EditorUtility.DisplayDialog("Scene Missing", "Run '1. Setup Ochtersum Scene' first.", "OK");
                return;
            }
            EditorSceneManager.SaveOpenScenes();
            Debug.Log("[OchtersumMapBuilder] Starting Progressive GPU/CPU Lightmap Bake (Mixed GI + Baked AO + Light Probes)...");
            Lightmapping.BakeAsync();
        }

        [MenuItem("Tools/BMX Streets/Ochtersum/3. Export BMX Streets Map Bundle")]
        public static void ExportBmxStreetsMapBundle()
        {
            if (!File.Exists(ScenePath))
            {
                EditorUtility.DisplayDialog("Scene Missing", "Run '1. Setup Ochtersum Scene' first.", "OK");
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

            Debug.Log($"[OchtersumMapBuilder] Exported BMX Streets map to:\n  {Path.GetFullPath(finalBundle)}\n  {Path.GetFullPath(finalThumb)}\nCopy both files to Documents\\BMX Streets\\Maps\\");
            EditorUtility.RevealInFinder(finalBundle);
        }

        [Serializable]
        private class FoliagePlacement
        {
            public float x;
            public float y;
            public float z;
            public float height;
            public float rot_y_deg;
        }

        // ---------------------------------------------------------------------------------
        // Grind edges. BMX Streets does not document how custom maps mark grindables; map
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

        [MenuItem("Tools/BMX Streets/Ochtersum/Rebuild Grind Colliders (current scene)")]
        public static void CreateGrindColliders()
        {
            if (!File.Exists(GrindSplinesPath))
            {
                Debug.LogWarning($"[OchtersumMapBuilder] {GrindSplinesPath} not found, no grind colliders created.");
                return;
            }

            GameObject? old = GameObject.Find("Ochtersum_GrindEdges");
            if (old != null) UnityEngine.Object.DestroyImmediate(old);

            var data = JsonUtility.FromJson<GrindSplineFile>(File.ReadAllText(GrindSplinesPath));
            var root = new GameObject("Ochtersum_GrindEdges");
            int layer = LayerMask.NameToLayer(GrindLayerName);
            if (layer < 0)
                Debug.LogWarning($"[OchtersumMapBuilder] Layer '{GrindLayerName}' does not exist, grind colliders stay on 'Default'.");

            int count = 0;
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
                GameObjectUtility.SetStaticEditorFlags(go, StaticEditorFlags.BatchingStatic);

                var cap = go.AddComponent<CapsuleCollider>();
                cap.direction = 1; // Y axis = along the edge
                cap.radius = radius;
                cap.height = len + 2f * radius;
                count++;
            }
            EditorSceneManager.MarkSceneDirty(SceneManager.GetActiveScene());
            Debug.Log($"[OchtersumMapBuilder] Created {count} grind edge colliders.");
        }

        [Serializable]
        private class FoliagePlacementData
        {
            public FoliagePlacement[] spruce_trees = Array.Empty<FoliagePlacement>();
            public FoliagePlacement[] poplar_trees = Array.Empty<FoliagePlacement>();
            public FoliagePlacement[] fence_ivy = Array.Empty<FoliagePlacement>();
        }

        private static void SpawnSketchfabFoliage()
        {
            string jsonPath = FoliageDir + "/foliage_placements.json";
            if (!File.Exists(jsonPath)) return;

            var data = JsonUtility.FromJson<FoliagePlacementData>(File.ReadAllText(jsonPath));
            var parent = new GameObject("Ochtersum_SketchfabFoliage");

            Material spruceBark = CreateFoliageMaterial("Mat_Sketchfab_SpruceBark", "spruce_bark", alphaCutout: false);
            Material spruceBranch = CreateFoliageMaterial("Mat_Sketchfab_SpruceBranch", "spruce_branch", alphaCutout: true);
            Material poplarBark = CreateFoliageMaterial("Mat_Sketchfab_PoplarBark", "poplar_bark", alphaCutout: false);
            Material poplarBranch = CreateFoliageMaterial("Mat_Sketchfab_PoplarBranch", "poplar_branch", alphaCutout: true);
            Material ivyMat = CreateFoliageMaterial("Mat_Sketchfab_Ivy", "ivy", alphaCutout: true);

            SpawnFoliageGroup(parent.transform, FoliageDir + "/spruce_tree.obj", data.spruce_trees, "Spruce", spruceBark, spruceBranch);
            SpawnFoliageGroup(parent.transform, FoliageDir + "/poplar_tree.obj", data.poplar_trees, "Poplar", poplarBark, poplarBranch);
            SpawnFoliageGroup(parent.transform, FoliageDir + "/ivy_fence.obj", data.fence_ivy, "FenceIvy", ivyMat, ivyMat);

            Debug.Log($"[OchtersumMapBuilder] Spawned Sketchfab CC-BY foliage: {data.spruce_trees.Length} spruces, {data.poplar_trees.Length} poplars, {data.fence_ivy.Length} fence ivy clusters.");
        }

        private static void SpawnFoliageGroup(
            Transform parent,
            string objPath,
            FoliagePlacement[] placements,
            string prefix,
            Material barkMat,
            Material leafMat)
        {
            if (!File.Exists(objPath) || placements == null) return;
            var importer = AssetImporter.GetAtPath(objPath) as ModelImporter;
            if (importer != null)
            {
                importer.globalScale = 1.0f;
                importer.generateSecondaryUV = true;
                importer.SaveAndReimport();
            }

            GameObject prefab = AssetDatabase.LoadAssetAtPath<GameObject>(objPath);
            if (prefab == null) return;

            for (int i = 0; i < placements.Length; i++)
            {
                FoliagePlacement p = placements[i];
                GameObject inst = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
                inst.name = $"{prefix}_{i:00}";
                inst.transform.SetParent(parent, false);
                inst.transform.position = new Vector3(p.x, p.y, p.z);
                inst.transform.rotation = Quaternion.Euler(0f, p.rot_y_deg, 0f);
                inst.transform.localScale = Vector3.one * p.height;

                foreach (MeshRenderer mr in inst.GetComponentsInChildren<MeshRenderer>(true))
                {
                    string n = mr.gameObject.name.ToLowerInvariant();
                    mr.sharedMaterial = n.Contains("bark") ? barkMat : leafMat;
                    GameObjectUtility.SetStaticEditorFlags(mr.gameObject, StaticEditorFlags.ContributeGI | StaticEditorFlags.BatchingStatic);
                }
            }
        }

        private static Material CreateFoliageMaterial(string name, string prefix, bool alphaCutout)
        {
            Material mat = CreateSimpleMaterial(name, Color.white, 0.0f, alphaCutout ? 0.18f : 0.14f);
            string albedoPath = $"{FoliageDir}/{prefix}_albedo.png";
            string normalPath = $"{FoliageDir}/{prefix}_normal.png";

            if (alphaCutout)
            {
                var tiA = AssetImporter.GetAtPath(albedoPath) as TextureImporter;
                if (tiA != null) { tiA.alphaIsTransparency = true; tiA.sRGBTexture = true; tiA.SaveAndReimport(); }
            }
            ConfigureTextureImport(normalPath, isNormal: true, isSrgb: false);

            Texture2D albedo = AssetDatabase.LoadAssetAtPath<Texture2D>(albedoPath);
            Texture2D normal = AssetDatabase.LoadAssetAtPath<Texture2D>(normalPath);
            if (albedo != null)
            {
                if (mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", albedo);
                if (mat.HasProperty("_BaseMap")) mat.SetTexture("_BaseMap", albedo);
                if (mat.HasProperty("_MainTex")) mat.SetTexture("_MainTex", albedo);
            }
            if (normal != null)
            {
                if (mat.HasProperty("_NormalMap")) mat.SetTexture("_NormalMap", normal);
                if (mat.HasProperty("_BumpMap")) mat.SetTexture("_BumpMap", normal);
            }

            if (alphaCutout)
            {
                // HDRP Alpha Clip + Double-Sided
                if (mat.HasProperty("_AlphaCutoffEnable")) mat.SetFloat("_AlphaCutoffEnable", 1f);
                if (mat.HasProperty("_AlphaCutoff")) mat.SetFloat("_AlphaCutoff", 0.42f);
                if (mat.HasProperty("_DoubleSidedEnable")) mat.SetFloat("_DoubleSidedEnable", 1f);
                if (mat.HasProperty("_CullMode")) mat.SetFloat("_CullMode", 0f);
                if (mat.HasProperty("_Cull")) mat.SetFloat("_Cull", 0f);
                // URP / Standard Cutout fallback
                if (mat.HasProperty("_AlphaClip")) mat.SetFloat("_AlphaClip", 1f);
                if (mat.HasProperty("_Cutoff")) mat.SetFloat("_Cutoff", 0.42f);
                mat.EnableKeyword("_ALPHATEST_ON");
                mat.renderQueue = 2450;
            }

            EditorUtility.SetDirty(mat);
            return mat;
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
        private const string SunBakedPrefKey = "Luuke42." + nameof(OchtersumMapBuilder) + ".SunFullyBaked";
        private static bool SunFullyBaked => EditorPrefs.GetBool(SunBakedPrefKey, false);

        [MenuItem("Tools/BMX Streets/Ochtersum/Option: Toggle Sun Fully Baked (fallback)")]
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
        private const string VolumeObjectName = "Ochtersum_HDRP_GlobalVolume";

        [MenuItem("Tools/BMX Streets/Ochtersum/Fix Lighting & Exposure (current scene)")]
        public static void FixLightingAndExposure()
        {
            ConfigureSun();
            GameObject? oldVolume = GameObject.Find(VolumeObjectName);
            if (oldVolume != null) UnityEngine.Object.DestroyImmediate(oldVolume);
            SetupSkyboxAndVolume();
            EditorSceneManager.MarkSceneDirty(SceneManager.GetActiveScene());
            EditorUtility.DisplayDialog(
                "Ochtersum Lighting",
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
            string settingsPath = AssetRoot + "/Ochtersum_LightingSettings.lighting";
            AssetDatabase.CreateAsset(settings, settingsPath);
            Lightmapping.lightingSettings = settings;
        }

        private static void CreateParkLightProbes()
        {
            var go = new GameObject("Ochtersum_LightProbeGroup");
            var lpg = go.AddComponent<LightProbeGroup>();
            var probes = new System.Collections.Generic.List<Vector3>();
            float s = ReadMapInfo().map_scale;
            for (float x = -12f * s; x <= 12f * s; x += 4.0f)        // pad about 22 x 50 m
            {
                for (float z = -25f * s; z <= 25f * s; z += 5.0f)
                {
                    probes.Add(new Vector3(x, 0.45f, z));
                    probes.Add(new Vector3(x, 2.65f, z));
                }
            }
            lpg.probePositions = probes.ToArray();
        }

        private static void CreateParkReflectionProbe()
        {
            var go = new GameObject("Ochtersum_ReflectionProbe");
            float s = ReadMapInfo().map_scale;
            go.transform.position = new Vector3(0f, 3.2f, 0f);
            var rp = go.AddComponent<ReflectionProbe>();
            rp.mode = UnityEngine.Rendering.ReflectionProbeMode.Baked;
            rp.boxProjection = true;
            rp.size = new Vector3(26f * s, 14f, 52f * s);
            rp.resolution = 256;
        }

        private static void SetupSkyboxAndVolume()
        {
            if (!File.Exists(SkyboxTexPath))
            {
                Debug.LogWarning($"[OchtersumMapBuilder] Skybox texture not found at {SkyboxTexPath}");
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
                string skyMatPath = matDir + "/Mat_Ochtersum_Skybox.mat";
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

                string profilePath = AssetRoot + "/Ochtersum_HDRP_Profile.asset";
                AssetDatabase.DeleteAsset(profilePath);
                ScriptableObject profile = ScriptableObject.CreateInstance(profileType);
                AssetDatabase.CreateAsset(profile, profilePath);

                MethodInfo? addMethod = profileType.GetMethod("Add", new[] { typeof(Type), typeof(bool) });
                if (addMethod == null) throw new MissingMethodException("VolumeProfile.Add(Type, bool)");

                // Every override must be stored INSIDE the profile asset, otherwise it is lost on
                // scene reload and is missing from the exported AssetBundle (= empty profile in game).
                object AddOverride(Type t)
                {
                    var comp = (ScriptableObject)addMethod.Invoke(profile, new object[] { t, true })!;
                    comp.hideFlags = HideFlags.HideInInspector | HideFlags.HideInHierarchy;
                    AssetDatabase.AddObjectToAsset(comp, profile);
                    return comp;
                }

                // VisualEnvironment -> sky type HDRI Sky (SkyType.HDRI = 1)
                object visEnv = AddOverride(visEnvType);
                SetVolumeParam(visEnv, "skyType", 1);

                // HDRISky -> 360 cubemap, EV 14.1 = ~20,000 lux upper hemisphere (measured from the PNG)
                object hdriSky = AddOverride(hdriSkyType);
                Cubemap? skyCube = AssetDatabase.LoadAssetAtPath<Cubemap>(SkyboxTexPath);
                if (skyCube != null) SetVolumeParam(hdriSky, "hdriSky", skyCube);
                else Debug.LogWarning("[OchtersumMapBuilder] bockenem_skybox.png did not import as a Cubemap; HDRI Sky stays empty.");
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
                    SetVolumeParam(ic, "indirectDiffuseLightingMultiplier", 1.6f);
                    SetVolumeParam(ic, "reflectionLightingMultiplier", 1.2f);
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
                Debug.Log($"[OchtersumMapBuilder] HDRP volume: HDRI sky EV {SkyExposureEV}, sun {SunLux} lux, auto exposure EV [{AutoExposureMinEV}..{AutoExposureMaxEV}] +{ExposureCompensation} (neutral tonemap), volume priority {VolumePriority}, sun {(SunFullyBaked ? "baked" : "mixed")}.");
            }
            catch (Exception ex)
            {
                Debug.LogWarning($"[OchtersumMapBuilder] HDRP Volume setup skipped ({ex.Message}). You can assign bockenem_skybox.png manually to your HDRI Sky Volume.");
            }
        }

        private static void SetVolumeParam(object? component, string fieldName, object value)
        {
            if (component == null) return;
            FieldInfo? fi = component.GetType().GetField(fieldName, BindingFlags.Public | BindingFlags.Instance);
            object? param = fi?.GetValue(component);
            if (param == null)
            {
                Debug.LogWarning($"[OchtersumMapBuilder] {component.GetType().Name}.{fieldName} not found.");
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
            Debug.LogWarning($"[OchtersumMapBuilder] {t.Name}.{name} not found.");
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
                Debug.LogWarning($"[OchtersumMapBuilder] {path} missing, using {alt}. Copy the Bockenem textures into {TexDir} (README).");
                return alt;
            }
            Debug.LogError($"[OchtersumMapBuilder] Texture missing: {path}. Copy mods/bockenem-skatepark/output/textures/ into {TexDir} (README).");
            return path;
        }

        private static Material CreatePbrMaterial(string name, string texPrefix, Vector2 tiling, float metallic, float smoothness)
        {
            Material mat = CreateSimpleMaterial(name, Color.white, metallic, smoothness);

            string albedoPath = ResolveTexPath($"{TexDir}/{texPrefix}_albedo.png");
            string normalPath = ResolveTexPath($"{TexDir}/{texPrefix}_normal.png");
            string maskPath = ResolveTexPath($"{TexDir}/{texPrefix}_hdrp_maskmap.png");

            ConfigureTextureImport(normalPath, isNormal: true, isSrgb: false);
            ConfigureTextureImport(maskPath, isNormal: false, isSrgb: false);

            Texture2D albedo = AssetDatabase.LoadAssetAtPath<Texture2D>(albedoPath);
            Texture2D normal = AssetDatabase.LoadAssetAtPath<Texture2D>(normalPath);
            Texture2D mask = AssetDatabase.LoadAssetAtPath<Texture2D>(maskPath);

            if (albedo != null)
            {
                if (mat.HasProperty("_BaseColorMap")) { mat.SetTexture("_BaseColorMap", albedo); mat.SetTextureScale("_BaseColorMap", tiling); }
                if (mat.HasProperty("_BaseMap")) { mat.SetTexture("_BaseMap", albedo); mat.SetTextureScale("_BaseMap", tiling); }
                if (mat.HasProperty("_MainTex")) { mat.SetTexture("_MainTex", albedo); mat.SetTextureScale("_MainTex", tiling); }
            }
            if (normal != null)
            {
                if (mat.HasProperty("_NormalMap")) { mat.SetTexture("_NormalMap", normal); mat.SetTextureScale("_NormalMap", tiling); }
                if (mat.HasProperty("_BumpMap")) { mat.SetTexture("_BumpMap", normal); mat.SetTextureScale("_BumpMap", tiling); }
                mat.EnableKeyword("_NORMALMAP");
                mat.EnableKeyword("_NORMALMAP_TANGENT_SPACE");
            }
            if (mask != null && mat.HasProperty("_MaskMap"))
            {
                mat.SetTexture("_MaskMap", mask);
                mat.SetTextureScale("_MaskMap", tiling);
                mat.EnableKeyword("_MASKMAP");
            }

            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static void ConfigureTextureImport(string assetPath, bool isNormal, bool isSrgb)
        {
            var ti = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (ti == null) return;
            ti.textureType = isNormal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            ti.sRGBTexture = isSrgb;
            ti.SaveAndReimport();
        }
    }
}
