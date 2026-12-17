using System;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Luuke42.GardenMiniramp.Editor
{
    /// <summary>
    /// 1-click Unity 2022.3.5f1 HDRP Editor builder & BMX Streets Scene AssetBundle exporter
    /// for Garden Miniramp (fictional dark-wood backyard miniramp with spine, subbox, wooden railings,
    /// 2-story wood-clad single-family house & dense 360-degree forest of real 3D spruce/poplar trees).
    /// </summary>
    public static class GardenMinirampBuilder
    {
        private const string MapDisplayName = "Garden Miniramp";
        private const string AssetRoot = "Assets/GardenMiniramp";
        private const string ScenePath = AssetRoot + "/GardenMiniramp.unity";
        private const string MeshPath = AssetRoot + "/output/garden_miniramp.obj";
        private const string TexDir = AssetRoot + "/output/textures";
        private const string SharedTexDir = "Assets/BockenemSkatepark/output/textures";
        private const string FoliagePlacementsPath = AssetRoot + "/output/foliage_placements.json";
        private const string LocalFoliageDir = AssetRoot + "/output/foliage";
        private const string SharedFoliageDir = "Assets/BockenemSkatepark/output/foliage";
        private static string SkyboxTexPath => ResolveTexPath(TexDir + "/bockenem_skybox.png");
        private const string ThumbnailSrcPath = AssetRoot + "/output/Garden Miniramp.png";
        private const string ExportDir = "Exports/GardenMiniramp";
        private const string GrindSplinesPath = AssetRoot + "/output/grind_splines.json";
        private const string GrindLayerName = "Grind";

        private const float SunLux = 25000f;
        private const float SkyExposureEV = 12.8f;
        private const float AutoExposureMinEV = 6.5f;
        private const float AutoExposureMaxEV = 11.8f;
        private const float ExposureCompensation = 0.6f;
        private const float FixedExposureEV100 = 10.8f;
        private const float VolumePriority = 10000f;

        [MenuItem("Tools/BMX Streets/Garden Miniramp/1. Setup Garden Miniramp Scene")]
        public static void SetupGardenMinirampScene()
        {
            if (!File.Exists(MeshPath))
            {
                EditorUtility.DisplayDialog(
                    "Garden Miniramp Mesh Not Found",
                    $"Expected OBJ at:\n{MeshPath}\n\nCopy mods/garden-miniramp/output/ into {AssetRoot}/output/ first.",
                    "OK"
                );
                return;
            }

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

            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.DefaultGameObjects, NewSceneMode.Single);
            ConfigureSun();
            ConfigureLightingSettings();
            SetupSkyboxAndVolume();

            GameObject prefab = AssetDatabase.LoadAssetAtPath<GameObject>(MeshPath);
            GameObject park = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            park.name = "GardenMiniramp_Root";
            park.transform.position = Vector3.zero;
            park.transform.rotation = Quaternion.identity;

            // Photorealistic AI-generated wood & grass PBR materials (UVs are meters x 0.5 -> tiling t covers 2 / t meters)
            Material matRampWood = CreatePbrMaterial("Mat_Garden_DarkWoodRamp", "dark_wood_ramp", new Vector2(0.85f, 0.85f), 0.0f, 0.40f, new Color(0.28f, 0.25f, 0.22f));
            Material matDeckWood = CreatePbrMaterial("Mat_Garden_DarkWoodDeck", "dark_wood_deck", new Vector2(0.85f, 0.85f), 0.0f, 0.30f, new Color(0.22f, 0.19f, 0.17f));
            Material matTimber = CreatePbrMaterial("Mat_Garden_DarkTimber", "dark_wood_timber", new Vector2(0.90f, 0.90f), 0.0f, 0.24f, new Color(0.32f, 0.24f, 0.17f));
            Material matHouseWood = CreatePbrMaterial("Mat_Garden_HouseWood", "house_wood_cladding", new Vector2(0.75f, 0.75f), 0.0f, 0.26f, new Color(0.68f, 0.52f, 0.34f));
            Material matGrass = CreatePbrMaterial("Mat_Garden_LushGrass", "garden_grass", new Vector2(0.75f, 0.75f), 0.0f, 0.12f, new Color(0.26f, 0.45f, 0.18f));
            Material matRoof = CreatePbrMaterial("Mat_Garden_RoofSlate", "roof_slate", new Vector2(0.70f, 0.70f), 0.0f, 0.32f, new Color(0.22f, 0.24f, 0.26f));
            Material matCoping = CreatePbrMaterial("Mat_Garden_CopingSteel", "coping_steel", new Vector2(1.4f, 1.4f), 0.88f, 0.66f, new Color(0.65f, 0.67f, 0.69f));
            Material matWinFrame = CreateSimpleMaterial("Mat_Garden_WindowFrame", new Color(0.15f, 0.16f, 0.17f), 0.2f, 0.42f);
            Material matWinGlass = CreateSimpleMaterial("Mat_Garden_WindowGlass", new Color(0.14f, 0.20f, 0.25f), 0.15f, 0.92f);

            int colliderCount = 0;
            foreach (MeshRenderer mr in park.GetComponentsInChildren<MeshRenderer>(true))
            {
                string n = mr.gameObject.name.ToLowerInvariant();
                bool isScenery = n.StartsWith("scenery_");

                if (n.Contains("dark_wood_ramp")) mr.sharedMaterial = matRampWood;
                else if (n.Contains("dark_wood_deck")) mr.sharedMaterial = matDeckWood;
                else if (n.Contains("dark_wood_timber")) mr.sharedMaterial = matTimber;
                else if (n.Contains("house_wood_cladding")) mr.sharedMaterial = matHouseWood;
                else if (n.Contains("garden_grass")) mr.sharedMaterial = matGrass;
                else if (n.Contains("roof_slate")) mr.sharedMaterial = matRoof;
                else if (n.Contains("coping_steel")) mr.sharedMaterial = matCoping;
                else if (n.Contains("window_glass")) mr.sharedMaterial = matWinGlass;
                else if (n.Contains("window_frame")) mr.sharedMaterial = matWinFrame;
                else mr.sharedMaterial = matRampWood;

                GameObjectUtility.SetStaticEditorFlags(
                    mr.gameObject,
                    StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic
                );

                if (!isScenery || n.Contains("house_body") || n.Contains("house_balcony"))
                {
                    if (mr.gameObject.GetComponent<MeshCollider>() == null)
                    {
                        mr.gameObject.AddComponent<MeshCollider>();
                        colliderCount++;
                    }
                }
            }

            // Spawn dense surrounding forest using real CC-BY-4.0 Sketchfab Spruce & Poplar trees
            SpawnForestTrees();

            MapInfo info = ReadMapInfo();
            float s = info.map_scale;

            // Subtle Luuke42 B&W stencil tag on the open east dark-wood side wall of the north quarter (facing the house)
            PlaceLuuke42GraffitiDecal(
                new Vector3(5.015f * s, 1.05f * s, 4.65f * s),
                Quaternion.Euler(0f, -90f, 0f),
                1.45f * s,
                0.62f * s,
                0.78f
            );

            CreateParkLightProbes(s);
            CreateParkReflectionProbe(s);
            CreateGrindColliders();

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

            Debug.Log($"[GardenMinirampBuilder] Scene created at {ScenePath} ({colliderCount} MeshColliders, AI wood/grass PBR + real forest). Ready to bake & export!");
        }

        [MenuItem("Tools/BMX Streets/Garden Miniramp/Build All (Setup + Bake + Export)")]
        public static void BuildAll()
        {
            SetupGardenMinirampScene();
            if (!File.Exists(ScenePath)) return;
            Debug.Log("[GardenMinirampBuilder] BuildAll: baking lighting (synchronous)...");
            Lightmapping.Bake();
            EditorSceneManager.SaveOpenScenes();
            ExportBmxStreetsMapBundle();
        }

        [MenuItem("Tools/BMX Streets/Garden Miniramp/2. Bake Realistic Lighting")]
        public static void BakeParkLighting()
        {
            if (!File.Exists(ScenePath)) return;
            EditorSceneManager.SaveOpenScenes();
            Lightmapping.BakeAsync();
        }

        [MenuItem("Tools/BMX Streets/Garden Miniramp/3. Export BMX Streets Map Bundle")]
        public static void ExportBmxStreetsMapBundle()
        {
            if (!File.Exists(ScenePath)) return;
            EditorSceneManager.SaveOpenScenes();
            Directory.CreateDirectory(ExportDir);

            var builds = new[]
            {
                new AssetBundleBuild { assetBundleName = MapDisplayName, assetNames = new[] { ScenePath } }
            };

            BuildPipeline.BuildAssetBundles(ExportDir, builds, BuildAssetBundleOptions.None, BuildTarget.StandaloneWindows64);

            string builtLower = Path.Combine(ExportDir, MapDisplayName.ToLowerInvariant());
            string finalBundle = Path.Combine(ExportDir, MapDisplayName);
            if (File.Exists(builtLower) && !string.Equals(builtLower, finalBundle, StringComparison.Ordinal))
            {
                if (File.Exists(finalBundle)) File.Delete(finalBundle);
                File.Move(builtLower, finalBundle);
            }

            string finalThumb = Path.Combine(ExportDir, MapDisplayName + ".png");
            if (File.Exists(ThumbnailSrcPath)) File.Copy(ThumbnailSrcPath, finalThumb, overwrite: true);

            foreach (string extra in Directory.GetFiles(ExportDir, "*.manifest")) File.Delete(extra);
            string rootManifest = Path.Combine(ExportDir, Path.GetFileName(ExportDir));
            if (File.Exists(rootManifest)) File.Delete(rootManifest);

            Debug.Log($"[GardenMinirampBuilder] Exported BMX Streets map to:\n  {Path.GetFullPath(finalBundle)}\n  {Path.GetFullPath(finalThumb)}");
            EditorUtility.RevealInFinder(finalBundle);
        }

        [Serializable] private class FoliagePlacement { public float x, y, z, height, rot_y_deg; }
        [Serializable] private class FoliagePlacementData
        {
            public FoliagePlacement[] spruce_trees = Array.Empty<FoliagePlacement>();
            public FoliagePlacement[] poplar_trees = Array.Empty<FoliagePlacement>();
        }

        private static string ResolveFoliageDir()
        {
            if (File.Exists(LocalFoliageDir + "/spruce_tree.obj")) return LocalFoliageDir;
            if (File.Exists(SharedFoliageDir + "/spruce_tree.obj")) return SharedFoliageDir;
            return LocalFoliageDir;
        }

        private static void SpawnForestTrees()
        {
            if (!File.Exists(FoliagePlacementsPath)) return;
            string folDir = ResolveFoliageDir();
            if (!File.Exists(folDir + "/spruce_tree.obj"))
            {
                Debug.LogWarning($"[GardenMinirampBuilder] Real Sketchfab tree assets not found in {LocalFoliageDir} or {SharedFoliageDir}. Copy mods/bockenem-skatepark/output/foliage/ into Assets/BockenemSkatepark/output/foliage/ or {LocalFoliageDir}.");
                return;
            }

            var data = JsonUtility.FromJson<FoliagePlacementData>(File.ReadAllText(FoliagePlacementsPath));
            var parent = new GameObject("GardenMiniramp_ForestTrees");

            Material spruceBark = CreateFoliageMaterial(folDir, "Mat_Garden_SpruceBark", "spruce_bark", alphaCutout: false);
            Material spruceBranch = CreateFoliageMaterial(folDir, "Mat_Garden_SpruceBranch", "spruce_branch", alphaCutout: true);
            Material poplarBark = CreateFoliageMaterial(folDir, "Mat_Garden_PoplarBark", "poplar_bark", alphaCutout: false);
            Material poplarBranch = CreateFoliageMaterial(folDir, "Mat_Garden_PoplarBranch", "poplar_branch", alphaCutout: true);

            SpawnFoliageGroup(parent.transform, folDir + "/spruce_tree.obj", data.spruce_trees, "ForestSpruce", spruceBark, spruceBranch);
            SpawnFoliageGroup(parent.transform, folDir + "/poplar_tree.obj", data.poplar_trees, "ForestPoplar", poplarBark, poplarBranch);

            Debug.Log($"[GardenMinirampBuilder] Spawned dense surrounding forest: {data.spruce_trees.Length} spruces, {data.poplar_trees.Length} poplars (from {folDir}).");
        }

        private static void SpawnFoliageGroup(Transform parent, string objPath, FoliagePlacement[] placements, string prefix, Material barkMat, Material leafMat)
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

        private static Material CreateFoliageMaterial(string folDir, string name, string prefix, bool alphaCutout)
        {
            Material mat = CreateSimpleMaterial(name, Color.white, 0.0f, alphaCutout ? 0.18f : 0.14f);
            string albedoPath = $"{folDir}/{prefix}_albedo.png";
            string normalPath = $"{folDir}/{prefix}_normal.png";

            if (alphaCutout)
            {
                var tiA = AssetImporter.GetAtPath(albedoPath) as TextureImporter;
                if (tiA != null)
                {
                    tiA.alphaIsTransparency = true;
                    tiA.sRGBTexture = true;
                    tiA.mipmapEnabled = true;
                    tiA.filterMode = FilterMode.Trilinear;
                    tiA.anisoLevel = 16;
                    tiA.maxTextureSize = 2048;
                    tiA.textureCompression = TextureImporterCompression.CompressedHQ;
                    tiA.SaveAndReimport();
                }
            }
            else
            {
                ConfigureTextureImport(albedoPath, isNormal: false, isSrgb: true);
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
                mat.EnableKeyword("_NORMALMAP");
                mat.EnableKeyword("_NORMALMAP_TANGENT_SPACE");
            }
            if (alphaCutout)
            {
                if (mat.HasProperty("_AlphaCutoffEnable")) mat.SetFloat("_AlphaCutoffEnable", 1f);
                if (mat.HasProperty("_AlphaCutoff")) mat.SetFloat("_AlphaCutoff", 0.42f);
                if (mat.HasProperty("_DoubleSidedEnable")) mat.SetFloat("_DoubleSidedEnable", 1f);
                if (mat.HasProperty("_CullMode")) mat.SetFloat("_CullMode", 0f);
                if (mat.HasProperty("_Cull")) mat.SetFloat("_Cull", 0f);
                if (mat.HasProperty("_AlphaClip")) mat.SetFloat("_AlphaClip", 1f);
                if (mat.HasProperty("_Cutoff")) mat.SetFloat("_Cutoff", 0.42f);
                mat.EnableKeyword("_ALPHATEST_ON");
                mat.renderQueue = 2450;
            }
            ValidateHdrpMaterial(mat);
            EditorUtility.SetDirty(mat);
            return mat;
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
            // Configure HDRP Transparent surface so clean stencil blends naturally onto the wall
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

        [Serializable] private class GrindSpline { public string id = ""; public string type = ""; public float[] p0 = Array.Empty<float>(); public float[] p1 = Array.Empty<float>(); }
        [Serializable] private class SpawnInfo { public float x, y, z, yaw_deg; }
        [Serializable] private class MapInfo { public float map_scale = 1.15f; public SpawnInfo spawn_point = new SpawnInfo(); public GrindSpline[] grind_splines = Array.Empty<GrindSpline>(); }

        private static MapInfo ReadMapInfo()
        {
            if (!File.Exists(GrindSplinesPath)) return new MapInfo();
            MapInfo info = JsonUtility.FromJson<MapInfo>(File.ReadAllText(GrindSplinesPath)) ?? new MapInfo();
            if (info.map_scale <= 0f) info.map_scale = 1.15f;
            return info;
        }

        [MenuItem("Tools/BMX Streets/Garden Miniramp/Rebuild Grind Colliders (current scene)")]
        public static void CreateGrindColliders()
        {
            if (!File.Exists(GrindSplinesPath)) return;
            GameObject? old = GameObject.Find("GardenMiniramp_GrindEdges");
            if (old != null) UnityEngine.Object.DestroyImmediate(old);

            MapInfo data = ReadMapInfo();
            var root = new GameObject("GardenMiniramp_GrindEdges");
            int layer = LayerMask.NameToLayer(GrindLayerName);
            if (layer < 0) layer = LayerMask.NameToLayer("Grindable");

            int count = 0, splineCount = 0;
            foreach (GrindSpline s in data.grind_splines)
            {
                if (s.p0.Length < 3 || s.p1.Length < 3) continue;
                Vector3 a = new Vector3(s.p0[0], s.p0[1], s.p0[2]);
                Vector3 b = new Vector3(s.p1[0], s.p1[1], s.p1[2]);
                Vector3 dir = b - a;
                float len = dir.magnitude;
                if (len < 0.05f) continue;

                var go = new GameObject("Grind_" + s.id);
                go.transform.SetParent(root.transform, false);
                go.transform.position = (a + b) * 0.5f;
                go.transform.rotation = Quaternion.FromToRotation(Vector3.up, dir / len);
                if (layer >= 0) go.layer = layer;
                TryAssignGrindTag(go, s.type);
                GameObjectUtility.SetStaticEditorFlags(go, StaticEditorFlags.BatchingStatic);

                var cap = go.AddComponent<CapsuleCollider>();
                cap.direction = 1;
                cap.radius = 0.03f;
                cap.height = len + 0.06f;

                if (TryAttachGrindSplineComponent(go, a, b)) splineCount++;
                count++;
            }
            EditorSceneManager.MarkSceneDirty(SceneManager.GetActiveScene());
            Debug.Log($"[GardenMinirampBuilder] Created {count} grind edge colliders ({splineCount} with Unity/Dreamteck spline components).");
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
            Type? scType = FindType("UnityEngine.Splines.SplineContainer");
            Type? bkType = FindType("UnityEngine.Splines.BezierKnot");
            Type? f3Type = FindType("Unity.Mathematics.float3");
            if (scType != null && bkType != null && f3Type != null)
            {
                try
                {
                    Component container = go.AddComponent(scType);
                    object? spline = scType.GetProperty("Spline")?.GetValue(container);
                    if (spline != null)
                    {
                        Vector3 la = go.transform.InverseTransformPoint(worldA);
                        Vector3 lb = go.transform.InverseTransformPoint(worldB);
                        object ka = Activator.CreateInstance(bkType, Activator.CreateInstance(f3Type, la.x, la.y, la.z)!)!;
                        object kb = Activator.CreateInstance(bkType, Activator.CreateInstance(f3Type, lb.x, lb.y, lb.z)!)!;
                        MethodInfo? addKnot = spline.GetType().GetMethod("Add", new[] { bkType });
                        if (addKnot != null) { addKnot.Invoke(spline, new[] { ka }); addKnot.Invoke(spline, new[] { kb }); return true; }
                    }
                }
                catch { }
            }
            Type? dtComp = FindType("Dreamteck.Splines.SplineComputer");
            Type? dtPt = FindType("Dreamteck.Splines.SplinePoint");
            if (dtComp != null && dtPt != null)
            {
                try
                {
                    Component comp = go.AddComponent(dtComp);
                    Array pts = Array.CreateInstance(dtPt, 2);
                    pts.SetValue(Activator.CreateInstance(dtPt, worldA), 0);
                    pts.SetValue(Activator.CreateInstance(dtPt, worldB), 1);
                    MethodInfo? setPts = dtComp.GetMethod("SetPoints", new[] { pts.GetType(), typeof(int) }) ?? dtComp.GetMethod("SetPoints", new[] { pts.GetType() });
                    if (setPts != null)
                    {
                        setPts.Invoke(comp, setPts.GetParameters().Length == 2 ? new object[] { pts, 0 } : new object[] { pts });
                        return true;
                    }
                }
                catch { }
            }
            return false;
        }

        private static bool IsHdrpProject() => Shader.Find("HDRP/Lit") != null;

        private static void ConfigureSun()
        {
            Light? sun = null;
            foreach (Light l in UnityEngine.Object.FindObjectsOfType<Light>()) { if (l.type == LightType.Directional) { sun = l; break; } }
            if (sun == null)
            {
                var go = new GameObject("Directional Light (Afternoon Sun)");
                sun = go.AddComponent<Light>();
                sun.type = LightType.Directional;
            }
            sun.transform.rotation = Quaternion.Euler(38f, -132f, 0f);
            sun.color = new Color(1.0f, 0.96f, 0.90f);
            sun.lightmapBakeType = LightmapBakeType.Mixed;
            sun.shadows = LightShadows.Soft;
            sun.shadowStrength = 0.82f;

            if (IsHdrpProject())
            {
                Type? hdLightType = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalLightData");
                Type? lightUnitType = FindType("UnityEngine.Rendering.HighDefinition.LightUnit");
                if (hdLightType != null)
                {
                    Component hd = sun.gameObject.GetComponent(hdLightType) ?? sun.gameObject.AddComponent(hdLightType);
                    MethodInfo? setInt = lightUnitType != null ? hdLightType.GetMethod("SetIntensity", new[] { typeof(float), lightUnitType }) : null;
                    if (setInt != null && lightUnitType != null) setInt.Invoke(hd, new object[] { SunLux, Enum.Parse(lightUnitType, "Lux") });
                    else sun.intensity = SunLux;
                    SetMember(hd, "intensity", SunLux);
                    EditorUtility.SetDirty(hd);
                }
                else sun.intensity = SunLux;
            }
            else sun.intensity = 1.25f;
        }

        private static void ConfigureLightingSettings()
        {
            var ls = new LightingSettings
            {
                name = "GardenMinirampLightingSettings",
                bakedGI = true,
                realtimeGI = false,
                mixedBakeMode = MixedLightingMode.IndirectOnly,
                lightmapper = LightingSettings.Lightmapper.ProgressiveGPU,
                directSampleCount = 32,
                indirectSampleCount = 192,
                environmentSampleCount = 128,
                maxBounces = 3,
                ao = true,
                aoMaxDistance = 1.8f,
                lightmapResolution = 16f,
                lightmapMaxSize = 2048,
                lightmapCompression = LightmapCompression.HighQuality,
                filteringMode = LightingSettings.FilterMode.Auto,
            };
            string path = AssetRoot + "/GardenMinirampLightingSettings.lighting";
            Directory.CreateDirectory(AssetRoot);
            if (AssetDatabase.LoadAssetAtPath<LightingSettings>(path) != null) AssetDatabase.DeleteAsset(path);
            AssetDatabase.CreateAsset(ls, path);
            Lightmapping.lightingSettings = ls;
        }

        private static void CreateParkLightProbes(float s)
        {
            var go = new GameObject("GardenMiniramp_LightProbes");
            var grp = go.AddComponent<LightProbeGroup>();
            var list = new System.Collections.Generic.List<Vector3>();
            for (float x = -16f; x <= 14f; x += 4f)
                for (float z = -10f; z <= 10f; z += 4f)
                {
                    list.Add(new Vector3(x * s, 0.6f * s, z * s));
                    list.Add(new Vector3(x * s, 3.2f * s, z * s));
                }
            grp.probePositions = list.ToArray();
        }

        private static void CreateParkReflectionProbe(float s)
        {
            var go = new GameObject("GardenMiniramp_ReflectionProbe");
            go.transform.position = new Vector3(-2f * s, 3.5f * s, 0f);
            var rp = go.AddComponent<ReflectionProbe>();
            rp.mode = UnityEngine.Rendering.ReflectionProbeMode.Baked;
            rp.size = new Vector3(40f * s, 18f * s, 32f * s);
            rp.resolution = 256;
            rp.hdr = true;
            rp.intensity = 1.0f;
        }

        private static void SetupSkyboxAndVolume()
        {
            if (File.Exists(SkyboxTexPath))
            {
                var ti = AssetImporter.GetAtPath(SkyboxTexPath) as TextureImporter;
                if (ti != null)
                {
                    ti.textureType = TextureImporterType.Default;
                    ti.textureShape = TextureImporterShape.TextureCube;
                    ti.generateCubemap = TextureImporterGenerateCubemap.Cylindrical;
                    ti.sRGBTexture = true;
                    ti.maxTextureSize = 2048;
                    ti.mipmapEnabled = true;
                    ti.SaveAndReimport();
                }
            }

            try
            {
                Type? volType = FindType("UnityEngine.Rendering.Volume");
                Type? profType = FindType("UnityEngine.Rendering.VolumeProfile");
                Type? visType = FindType("UnityEngine.Rendering.HighDefinition.VisualEnvironment");
                Type? hdriType = FindType("UnityEngine.Rendering.HighDefinition.HDRISky");
                Type? expType = FindType("UnityEngine.Rendering.HighDefinition.Exposure");
                if (volType == null || profType == null || visType == null || hdriType == null) return;

                var volGo = new GameObject("GardenMiniramp_HDRP_Volume");
                Component volComp = volGo.AddComponent(volType);
                SetMember(volComp, "isGlobal", true);
                SetMember(volComp, "priority", VolumePriority);

                string profPath = AssetRoot + "/GardenMinirampSkyProfile.asset";
                Directory.CreateDirectory(AssetRoot);
                if (AssetDatabase.LoadAssetAtPath<ScriptableObject>(profPath) != null) AssetDatabase.DeleteAsset(profPath);
                ScriptableObject profile = ScriptableObject.CreateInstance(profType);
                AssetDatabase.CreateAsset(profile, profPath);

                MethodInfo? addMethod = profType.GetMethod("Add", new[] { typeof(Type), typeof(bool) });
                object AddOverride(Type t)
                {
                    var comp = (ScriptableObject)addMethod!.Invoke(profile, new object[] { t, false })!;
                    comp.hideFlags = HideFlags.HideInInspector | HideFlags.HideInHierarchy;
                    AssetDatabase.AddObjectToAsset(comp, profile);
                    return comp;
                }

                object visEnv = AddOverride(visType);
                SetVolumeParam(visEnv, "skyType", 1);
                SetVolumeParam(visEnv, "skyAmbientMode", "Dynamic");

                object hdri = AddOverride(hdriType);
                Cubemap? cube = AssetDatabase.LoadAssetAtPath<Cubemap>(SkyboxTexPath);
                if (cube != null) SetVolumeParam(hdri, "hdriSky", cube);
                SetVolumeParam(hdri, "skyIntensityMode", "Exposure");
                SetVolumeParam(hdri, "exposure", SkyExposureEV);
                SetVolumeParam(hdri, "multiplier", 1.0f);

                if (expType != null)
                {
                    object exp = AddOverride(expType);
                    SetVolumeParam(exp, "mode", "Automatic");
                    SetVolumeParam(exp, "limitMin", AutoExposureMinEV);
                    SetVolumeParam(exp, "limitMax", AutoExposureMaxEV);
                    SetVolumeParam(exp, "compensation", ExposureCompensation);
                    SetVolumeParam(exp, "fixedExposure", FixedExposureEV100);
                }

                Type? tmType = FindType("UnityEngine.Rendering.HighDefinition.Tonemapping");
                if (tmType != null) SetVolumeParam(AddOverride(tmType), "mode", "Neutral");

                Type? indType = FindType("UnityEngine.Rendering.HighDefinition.IndirectLightingController");
                if (indType != null)
                {
                    object ic = AddOverride(indType);
                    SetVolumeParam(ic, "indirectDiffuseLightingMultiplier", 1.15f);
                    SetVolumeParam(ic, "reflectionLightingMultiplier", 1.0f);
                }

                SetMember(volComp, "sharedProfile", profile);
                EditorUtility.SetDirty(profile);
                EditorUtility.SetDirty(volComp);

                Type? staticSkyType = FindType("UnityEngine.Rendering.HighDefinition.StaticLightingSky");
                if (staticSkyType != null)
                {
                    Component ss = volGo.AddComponent(staticSkyType);
                    SetMember(ss, "profile", profile);
                    SetMember(ss, "staticLightingSkyUniqueID", 1);
                    EditorUtility.SetDirty(ss);
                }
                AssetDatabase.SaveAssets();
            }
            catch (Exception ex)
            {
                Debug.LogWarning($"[GardenMinirampBuilder] HDRP Volume setup skipped ({ex.Message}).");
            }
        }

        private static void SetVolumeParam(object? component, string fieldName, object value)
        {
            if (component == null) return;
            object? param = component.GetType().GetField(fieldName, BindingFlags.Public | BindingFlags.Instance)?.GetValue(component);
            if (param == null) return;
            param.GetType().GetProperty("overrideState")?.SetValue(param, true);
            PropertyInfo? vp = param.GetType().GetProperty("value");
            if (vp == null) return;
            if (value is string s && vp.PropertyType.IsEnum) value = Enum.Parse(vp.PropertyType, s);
            vp.SetValue(param, value);
        }

        private static void SetMember(object target, string name, object value)
        {
            Type t = target.GetType();
            FieldInfo? f = t.GetField(name, BindingFlags.Public | BindingFlags.Instance);
            if (f != null) { f.SetValue(target, value); return; }
            PropertyInfo? p = t.GetProperty(name, BindingFlags.Public | BindingFlags.Instance);
            if (p != null && p.CanWrite) p.SetValue(target, value);
        }

        private static Type? FindType(string fullName)
        {
            foreach (Assembly asm in AppDomain.CurrentDomain.GetAssemblies()) { Type? t = asm.GetType(fullName); if (t != null) return t; }
            return null;
        }

        private static Shader FindLitShader() => Shader.Find("HDRP/Lit") ?? Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");

        private static Material CreateSimpleMaterial(string name, Color color, float metallic, float smoothness)
        {
            string matDir = AssetRoot + "/Materials";
            Directory.CreateDirectory(matDir);
            var mat = new Material(FindLitShader());
            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", color);
            if (mat.HasProperty("_Color")) mat.SetColor("_Color", color);
            if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", metallic);
            if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", smoothness);
            if (mat.HasProperty("_Glossiness")) mat.SetFloat("_Glossiness", smoothness);
            AssetDatabase.CreateAsset(mat, $"{matDir}/{name}.mat");
            return mat;
        }

        private static string ResolveTexPath(string path)
        {
            if (File.Exists(path) || !path.StartsWith(TexDir)) return path;
            string alt = SharedTexDir + path.Substring(TexDir.Length);
            return File.Exists(alt) ? alt : path;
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
            hdMatType?.GetMethod("ValidateMaterial", BindingFlags.Public | BindingFlags.Static, null, new[] { typeof(Material) }, null)
                ?.Invoke(null, new object[] { mat });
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
    }
}
