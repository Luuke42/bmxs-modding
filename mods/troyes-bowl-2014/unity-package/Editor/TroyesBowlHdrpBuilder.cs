#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Text;
using Luuke42.SharedFoliage.Editor;
using MashBoxSDK.ContentTools;
using MashBoxSDK.ContentTools.Editor;
using MashBoxSDK.Exporting;
using MashBoxSDK.Maps;
using MashBoxSDK.Maps.Spline;
using MashBoxSDK.MapTools;
using MashBoxSDK.Shaders;
using Unity.Mathematics;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.Splines;

namespace Luuke42.TroyesBowl2014.Editor
{
    /// <summary>
    /// End-to-end Unity 2022.3.62f2 HDRP + MashBox SDK builder for Troyes Bowl 2014
    /// (with La Chapelle-Saint-Luc plaza) and instanced AAA Blender 5.3 European trees.
    /// </summary>
    public static class TroyesBowlHdrpBuilder
    {
        private const string MapDisplayName = "Troyes Bowl 2014";
        private const string BundleName = "troyes bowl 2014";
        private const string AssetRoot = "Assets/TroyesBowl2014";
        private const string ScenePath = AssetRoot + "/TroyesBowl2014.unity";
        private const string OutputDir = AssetRoot + "/output";
        private const string MeshPath = OutputDir + "/troyes_bowl_2014.obj";
        private const string TexDir = OutputDir + "/textures";
        private const string SharedTexDir = "Assets/BockenemSkatepark/output/textures";
        private static string SkyboxTexPath => ResolveTexPath(TexDir + "/bockenem_skybox.png");
        private const string ThumbnailSrcPath = OutputDir + "/Troyes Bowl 2014.png";
        private const string GrindSplinesPath = OutputDir + "/grind_splines.json";
        private const string GrindPhysicMaterialPath = AssetRoot + "/BMX_GrindMetal.physicMaterial";
        private const string MaterialsFolder = AssetRoot + "/Materials";
        private const string MapPackFolder = "Assets/Content/Map Pack Data";
        private const string SpawnPrefabPath = "Packages/com.mg.mashbox.sdk/Runtime/Maps/[MashBox] Spawn Location.prefab";
        private const string HdrpAssetPath = AssetRoot + "/TroyesBowl2014_HDRPAsset.asset";
        private const string VolumeObjectName = "TroyesBowl2014_HDRP_GlobalVolume";
        private const int GrindLayer = 0; // Official BMX Streets 2.0 grind colliders + MBSplineComponent live on Default (0)

        private const string RepoOutputDir = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/troyes-bowl-2014/output";
        private const string ModioZipPath = RepoOutputDir + "/TroyesBowl2014_modio_pc.zip";
        private const string LocalBuildsRoot = "C:/Users/roese/Documents/Modding/MashBoxMapsProject/LocalMapBuilds";
        private const string InstallDir = "C:/Users/roese/Documents/BMX Streets/Maps/TroyesBowl2014";

        private const float SunLux = 25000f;
        private const float SkyExposureEV = 12.8f;
        private const float AutoExposureMinEV = 6.5f;
        private const float AutoExposureMaxEV = 11.8f;
        private const float ExposureCompensation = 0.6f;
        private const float FixedExposureEV100 = 10.8f;
        private const float VolumePriority = 10000f;

        private const string SunBakedPrefKey = "Luuke42." + nameof(TroyesBowlHdrpBuilder) + ".SunFullyBaked";
        private static bool SunFullyBaked => EditorPrefs.GetBool(SunBakedPrefKey, false);

        [MenuItem("Tools/BMX Streets/Troyes Bowl 2014 HDRP/1. Setup Troyes Bowl 2014 Scene")]
        public static void SetupTroyesBowlScene()
        {
            SetupTroyesBowlSceneInternal();
        }

        private static GrindBuildStats SetupTroyesBowlSceneInternal()
        {
            SyncOutputFromRepo();
            EnsureLinearAndHdrp();
            EnsureFolderExists("Assets/Content");
            EnsureFolderExists(MapPackFolder);
            EnsureFolderExists(AssetRoot);
            EnsureFolderExists(MaterialsFolder);

            if (!File.Exists(MeshPath))
                throw new FileNotFoundException($"Expected OBJ at {MeshPath}. Run generate_park.py first.");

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

            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            ConfigureSun();
            ConfigureLightingSettings();
            SetupSkyboxAndVolume();

            GameObject prefab = AssetDatabase.LoadAssetAtPath<GameObject>(MeshPath);
            if (prefab == null)
                throw new InvalidOperationException($"Failed to load OBJ prefab at {MeshPath}");
            GameObject park = (GameObject)PrefabUtility.InstantiatePrefab(prefab, scene);
            park.name = "TroyesBowl2014_Root";
            park.transform.position = Vector3.zero;
            park.transform.rotation = Quaternion.identity;

            Material matAsphalt = CreatePbrMaterial("Mat_Troyes_Asphalt", "asphalt", new Vector2(1.2f, 1.2f), 0.0f, 0.16f, new Color(0.28f, 0.28f, 0.29f));
            Material matGrass = CreatePbrMaterial("Mat_Troyes_Grass", "grass", new Vector2(0.65f, 0.65f), 0.0f, 0.12f, new Color(0.28f, 0.44f, 0.20f));
            Material matFoliage = CreatePbrMaterial("Mat_Troyes_Foliage", "foliage", new Vector2(0.85f, 0.85f), 0.0f, 0.18f, new Color(0.20f, 0.34f, 0.16f));
            Material matBark = CreatePbrMaterial("Mat_Troyes_Bark", "bark", new Vector2(1.0f, 0.6f), 0.0f, 0.12f, new Color(0.32f, 0.24f, 0.18f));

            Material matBowl = CreatePbrMaterial("Mat_Troyes_BowlConcrete", "bowl_concrete", new Vector2(1.15f, 1.15f), 0.0f, 0.28f, new Color(0.70f, 0.69f, 0.67f));
            Material matFlatbottom = CreatePbrMaterial("Mat_Troyes_Flatbottom", "bowl_flatbottom", new Vector2(1.15f, 1.15f), 0.0f, 0.26f, new Color(0.66f, 0.65f, 0.63f));
            Material matWall = CreatePbrMaterial("Mat_Troyes_VertWall", "bowl_wall_concrete", new Vector2(1.0f, 1.0f), 0.0f, 0.22f, new Color(0.75f, 0.74f, 0.72f));
            Material matDeck = CreatePbrMaterial("Mat_Troyes_DeckConcrete", "deck_concrete", new Vector2(1.15f, 1.15f), 0.0f, 0.22f, new Color(0.70f, 0.69f, 0.66f));
            Material matChapelle = CreatePbrMaterial("Mat_Chapelle_Concrete", "chapelle_concrete", new Vector2(1.15f, 1.15f), 0.0f, 0.42f, new Color(0.72f, 0.72f, 0.71f));
            Material matChapelleRed = CreatePbrMaterial("Mat_Chapelle_RedLedge", "chapelle_red_ledge", new Vector2(1.15f, 1.15f), 0.0f, 0.34f, new Color(0.76f, 0.34f, 0.30f));
            Material matChapelleCream = CreatePbrMaterial("Mat_Chapelle_PlanterCream", "chapelle_planter_cream", new Vector2(1.15f, 1.15f), 0.0f, 0.26f, new Color(0.84f, 0.78f, 0.68f));
            Material matCopingSteel = CreatePbrMaterial("Mat_Troyes_CopingSteel", "coping_steel", new Vector2(1.4f, 1.4f), 0.85f, 0.62f, new Color(0.62f, 0.64f, 0.66f));
            Material matHubbaRust = CreatePbrMaterial("Mat_Troyes_HubbaRustSteel", "hubba_rust_steel", new Vector2(1.2f, 1.2f), 0.55f, 0.44f, new Color(0.44f, 0.29f, 0.22f));
            Material matRedPlaza = CreatePbrMaterial("Mat_Troyes_RedPlazaPaving", "plaza_red_paving", new Vector2(1.0f, 1.0f), 0.0f, 0.16f, new Color(0.47f, 0.37f, 0.35f));
            Material matGravel = CreatePbrMaterial("Mat_Troyes_GravelBorder", "gravel_border", new Vector2(1.2f, 1.2f), 0.0f, 0.10f, new Color(0.51f, 0.49f, 0.44f));
            Material matStucco = CreatePbrMaterial("Mat_Troyes_Stucco", "troyes_stucco", new Vector2(0.55f, 0.55f), 0.0f, 0.16f, new Color(0.80f, 0.75f, 0.67f));

            Material matRoofSlate = CreateSimpleMaterial("Mat_Troyes_RoofSlate", new Color(0.34f, 0.36f, 0.40f), 0.0f, 0.25f);
            Material matPlanterSoil = CreateSimpleMaterial("Mat_Chapelle_PlanterSoil", new Color(0.50f, 0.44f, 0.35f), 0.0f, 0.10f);
            Material matCortenPole = CreateSimpleMaterial("Mat_Chapelle_CortenPole", new Color(0.52f, 0.28f, 0.17f), 0.45f, 0.32f);

            PhysicMaterial grindMat = GetOrCreateGrindPhysicMaterial();
            int colliderCount = 0;
            int railBarSkipped = 0;
            int lowFrictionMeshCols = 0;
            foreach (MeshRenderer mr in park.GetComponentsInChildren<MeshRenderer>(true))
            {
                string n = mr.gameObject.name.ToLowerInvariant();
                bool isScenery = n.StartsWith("scenery_");
                bool isRailMesh = n.StartsWith("rail_");

                if (n.Contains("chapelle_red_ledge")) mr.sharedMaterial = matChapelleRed;
                else if (n.Contains("chapelle_planter_cream")) mr.sharedMaterial = matChapelleCream;
                else if (n.Contains("chapelle_concrete")) mr.sharedMaterial = matChapelle;
                else if (n.Contains("bowl_wall_concrete")) mr.sharedMaterial = matWall;
                else if (n.Contains("bowl_flatbottom")) mr.sharedMaterial = matFlatbottom;
                else if (n.Contains("bowl_concrete")) mr.sharedMaterial = matBowl;
                else if (n.Contains("deck_concrete")) mr.sharedMaterial = matDeck;
                else if (n.Contains("hubba_rust_steel")) mr.sharedMaterial = matHubbaRust;
                else if (n.Contains("coping_steel") || n.Contains("coping") || n.Contains("rail")) mr.sharedMaterial = matCopingSteel;
                else if (n.Contains("plaza_red_paving")) mr.sharedMaterial = matRedPlaza;
                else if (n.Contains("gravel_border")) mr.sharedMaterial = matGravel;
                else if (n.Contains("troyes_stucco")) mr.sharedMaterial = matStucco;
                else if (n.Contains("planter_soil")) mr.sharedMaterial = matPlanterSoil;
                else if (n.Contains("corten_pole")) mr.sharedMaterial = matCortenPole;
                else if (n.Contains("roof_slate")) mr.sharedMaterial = matRoofSlate;
                else if (n.Contains("asphalt")) mr.sharedMaterial = matAsphalt;
                else if (n.Contains("grass")) mr.sharedMaterial = matGrass;
                else if (n.Contains("foliage") || n.Contains("canopy") || n.Contains("shrub")) mr.sharedMaterial = matFoliage;
                else if (n.Contains("trunk")) mr.sharedMaterial = matBark;
                else mr.sharedMaterial = matBowl;

                StaticEditorFlags staticFlags = isScenery
                    ? StaticEditorFlags.BatchingStatic
                    : (StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic);
                GameObjectUtility.SetStaticEditorFlags(mr.gameObject, staticFlags);

                // Official BMX Streets 2.0 rail architecture: skip visual rail MeshColliders (rail_troyes_rail_west/east)!
                // Smooth top-bar BoxColliders + clean post & mid-bar BoxColliders are built in CreateGrindCollidersInternal().
                if (isRailMesh)
                {
                    railBarSkipped++;
                    continue;
                }

                if (!isScenery || n.Contains("ground") || n.Contains("road") || n.Contains("plaza")
                    || n.Contains("gravel") || n.Contains("bldg") || n.Contains("pole") || n.Contains("grass"))
                {
                    if (mr.gameObject.GetComponent<MeshCollider>() == null)
                    {
                        MeshCollider mc = mr.gameObject.AddComponent<MeshCollider>();
                        colliderCount++;

                        bool isLowFrictionGrindMesh = !isScenery && (
                            n.StartsWith("coping_")
                            || n.Contains("_hubba_")
                            || n.Contains("chapelle_red_")
                            || n.Contains("chapelle_grey_")
                            || (n.Contains("chapelle_planter_") && !n.Contains("_soil"))
                            || n.Contains("troyes_east_block_")
                            || n.Contains("troyes_nw_corner_block")
                            || n.Contains("troyes_retaining_wall_east")
                            || n.Contains("chapelle_deep_top_bench_seat")
                            || n.Contains("chapelle_west_bench_wall")
                            || n.Contains("chapelle_east_retaining_mid")
                            || n.Contains("chapelle_east_stepin_wall")
                        );
                        if (isLowFrictionGrindMesh)
                        {
                            mc.sharedMaterial = grindMat;
                            lowFrictionMeshCols++;
                        }
                    }
                }
            }

            MapInfo info = ReadMapInfo();
            CreateParkReflectionProbe(scene, info.map_scale);
            GrindBuildStats stats = CreateGrindCollidersInternal();
            stats.RailBarSkippedCount = railBarSkipped;
            stats.LowFrictionMeshColliderCount = lowFrictionMeshCols;

            SharedFoliageSpawner.SpawnMapFoliage(scene, OutputDir + "/foliage_placements.json", "TroyesBowl_AAATrees", mixBroadleafIntoPoplars: true);

            PlaceLuuke42GraffitiDecal(
                new Vector3(-10.45f * info.map_scale, 2.55f * info.map_scale, 2.7f * info.map_scale),
                Quaternion.Euler(0f, 90f, 0f),
                1.45f * info.map_scale,
                0.62f * info.map_scale,
                0.76f
            );

            HashSet<Material> sceneMaterials = ExtractAndEnforceMaterials(scene);
            FixNormalMapsAndTextureSizes(sceneMaterials);

            Vector3 spawnOrigin = new Vector3(info.spawn_point.x, 4.0f, info.spawn_point.z);
            float yawRad = info.spawn_point.yaw_deg * Mathf.Deg2Rad;
            Vector3 spawnFacing = new Vector3(Mathf.Sin(yawRad), 0f, Mathf.Cos(yawRad));
            EnsureGroundedSpawnLocation(scene, spawnOrigin, spawnFacing);

            StripCamerasAudioAndLightProbes(scene);

            int missingScripts = 0;
            foreach (var root in scene.GetRootGameObjects())
            {
                foreach (var t in root.GetComponentsInChildren<Transform>(true))
                    missingScripts += GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(t.gameObject);
            }
            if (missingScripts > 0)
                throw new InvalidOperationException($"Scene contains {missingScripts} missing script(s)!");

            Directory.CreateDirectory(Path.GetDirectoryName(ScenePath)!);
            EditorSceneManager.SaveScene(scene, ScenePath);
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();

            Debug.Log($"[TroyesBowlHdrpBuilder] Scene ready at {ScenePath} ({colliderCount} MeshColliders, lowFrictionMeshCols={stats.LowFrictionMeshColliderCount}, railBarsSkipped={stats.RailBarSkippedCount}, railPostCols={stats.RailPostColliderCount}).");
            return stats;
        }

        [MenuItem("Tools/BMX Streets/Troyes Bowl 2014 HDRP/Build All (Setup + Bake + Validate + Export & Install)")]
        public static void BuildAll()
        {
            Directory.CreateDirectory(LocalBuildsRoot);
            Directory.CreateDirectory(RepoOutputDir);
            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");
            EditorPrefs.SetString("ModIo.ApiBase", "https://g-2835.modapi.io/v1");

            var report = new StringBuilder();
            report.AppendLine("=== TROYES BOWL 2014 HDRP BUILD REPORT ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");

            GrindBuildStats grindStats = SetupTroyesBowlSceneInternal();
            AppendGrindStatsToReport(report, grindStats);
            if (!File.Exists(ScenePath))
                throw new InvalidOperationException("[TroyesBowlHdrpBuilder] BuildAll: scene was not created.");

            Debug.Log("[TroyesBowlHdrpBuilder] BuildAll: baking lighting (synchronous)...");
            bool baked = Lightmapping.Bake();
            Debug.Log($"[TroyesBowlHdrpBuilder] BuildAll: bake {(baked ? "finished" : "skipped/incomplete (continuing)")}.");
            report.AppendLine($"LightmappingBake: {(baked ? "OK" : "INCOMPLETE")}");

            EditorSceneManager.SaveOpenScenes();
            AssetDatabase.SaveAssets();

            RenderVerificationScreenshots(report);

            string heroSrc = Path.Combine(RepoOutputDir, "hdrp_troyes_hero.png");
            if (File.Exists(heroSrc))
            {
                File.Copy(heroSrc, ThumbnailSrcPath, true);
                File.Copy(heroSrc, Path.Combine(RepoOutputDir, "Troyes Bowl 2014.png"), true);
                AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
                ConfigureThumbnailImport(ThumbnailSrcPath);
            }

            MapContentPackDefinition pack = RegisterMapPack();
            var issues = MapContentPackValidator.Validate(pack, forceOpenScene: true, includePerformanceScan: true);
            int errCount = 0;
            int warnCount = 0;
            foreach (var issue in issues)
            {
                if (issue.Severity == MapValidationSeverity.Error)
                {
                    errCount++;
                    Debug.LogError($"[VALIDATE][ERROR][{MapDisplayName}] {issue.Message}");
                    report.AppendLine($"[ERROR] {issue.Message}");
                }
                else
                {
                    warnCount++;
                    Debug.LogWarning($"[VALIDATE][WARN][{MapDisplayName}] {issue.Message}");
                    report.AppendLine($"[WARN] {issue.Message}");
                }
            }
            Debug.Log($"[VALIDATE][SUMMARY][{MapDisplayName}] Errors={errCount} Warnings={warnCount}");
            report.AppendLine($"ValidationSummary: Errors={errCount}, Warnings={warnCount}");

            string reportPath = Path.Combine(LocalBuildsRoot, "troyes_build_report.txt");
            if (errCount > 0)
            {
                File.WriteAllText(reportPath, report.ToString(), Encoding.UTF8);
                throw new InvalidOperationException($"MapContentPackValidator failed with Errors={errCount}, Warnings={warnCount}. See {reportPath}");
            }

            BuildAndInstallMapBundle(report);

            AssetDatabase.SaveAssets();
            File.WriteAllText(reportPath, report.ToString(), Encoding.UTF8);
            Debug.Log($"[TroyesBowlHdrpBuilder] ===== ALL DONE! Report: {reportPath} =====");
        }

        private static void SyncOutputFromRepo()
        {
            if (!Directory.Exists(RepoOutputDir)) return;
            string destOut = Path.GetFullPath(OutputDir);
            string destTex = Path.Combine(destOut, "textures");
            Directory.CreateDirectory(destOut);
            Directory.CreateDirectory(destTex);

            foreach (string file in Directory.GetFiles(RepoOutputDir))
            {
                string name = Path.GetFileName(file);
                if (name.EndsWith("_orig_backup.obj", StringComparison.OrdinalIgnoreCase)) continue;
                if (name.StartsWith("hdrp_", StringComparison.OrdinalIgnoreCase)) continue;
                if (name.EndsWith(".obj", StringComparison.OrdinalIgnoreCase)
                    || name.EndsWith(".glb", StringComparison.OrdinalIgnoreCase)
                    || name.Equals("grind_splines.json", StringComparison.OrdinalIgnoreCase)
                    || name.Equals("foliage_placements.json", StringComparison.OrdinalIgnoreCase)
                    || name.Equals("Troyes Bowl 2014.png", StringComparison.OrdinalIgnoreCase))
                {
                    File.Copy(file, Path.Combine(destOut, name), true);
                }
            }

            string srcTex = Path.Combine(RepoOutputDir, "textures");
            if (Directory.Exists(srcTex))
            {
                foreach (string file in Directory.GetFiles(srcTex, "*.png"))
                    File.Copy(file, Path.Combine(destTex, Path.GetFileName(file)), true);
            }
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            Debug.Log($"[TroyesBowlHdrpBuilder] Synced repo output -> {OutputDir}");
        }

        private static void RenderVerificationScreenshots(StringBuilder report)
        {
            float s = ReadMapInfo().map_scale;

            string overviewPath = Path.Combine(RepoOutputDir, "hdrp_troyes_overview.png");
            RenderPreviewScreenshot(
                overviewPath,
                new Vector3(-10f * s, 46f * s, -62f * s),
                new Vector3(-14f * s, 1.0f, 0f),
                56f, 1920, 1080, 900f);

            string heroPath = Path.Combine(RepoOutputDir, "hdrp_troyes_hero.png");
            RenderPreviewScreenshot(
                heroPath,
                new Vector3(16f * s, 12f * s, -22f * s),
                new Vector3(-2.0f * s, 1.6f * s, 2.0f * s),
                56f, 1920, 1080, 900f);

            report.AppendLine($"PreviewOverview: {overviewPath}");
            report.AppendLine($"PreviewHero: {heroPath}");
        }

        private static void RenderPreviewScreenshot(string filename, Vector3 pos, Vector3 lookAt, float fov, int width, int height, float farClip)
        {
            var camGo = new GameObject("TempPreviewCam");
            camGo.transform.position = pos;
            camGo.transform.LookAt(lookAt);
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = fov;
            cam.nearClipPlane = 0.1f;
            cam.farClipPlane = farClip;
            Type hdCamType = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalCameraData");
            if (hdCamType != null) camGo.AddComponent(hdCamType);

            var rt = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            cam.targetTexture = rt;
            cam.Render();
            cam.Render();
            RenderTexture.active = rt;
            var outTex = new Texture2D(width, height, TextureFormat.RGB24, false);
            outTex.ReadPixels(new Rect(0, 0, width, height), 0, 0);
            outTex.Apply();
            File.WriteAllBytes(filename, outTex.EncodeToPNG());
            RenderTexture.active = null;
            cam.targetTexture = null;
            UnityEngine.Object.DestroyImmediate(rt);
            UnityEngine.Object.DestroyImmediate(outTex);
            UnityEngine.Object.DestroyImmediate(camGo);
            Debug.Log($"[TroyesBowlHdrpBuilder] Rendered {filename}");
        }

        private static MapContentPackDefinition RegisterMapPack()
        {
            var sceneAsset = AssetDatabase.LoadAssetAtPath<SceneAsset>(ScenePath);
            var screenshotTex = AssetDatabase.LoadAssetAtPath<Texture2D>(ThumbnailSrcPath);
            if (sceneAsset == null) throw new InvalidOperationException($"SceneAsset null for {ScenePath}");
            if (screenshotTex == null) throw new InvalidOperationException($"Screenshot Texture2D null for {ThumbnailSrcPath}");

            string packPath = $"{MapPackFolder}/{MapDisplayName}.asset";
            var pack = AssetDatabase.LoadAssetAtPath<MapContentPackDefinition>(packPath);
            if (pack == null)
            {
                pack = ScriptableObject.CreateInstance<MapContentPackDefinition>();
                AssetDatabase.CreateAsset(pack, packPath);
            }

            pack.MapName = MapDisplayName;
            pack.Scene = sceneAsset;
            pack.Screenshot = screenshotTex;
            pack.IncludeInBuild = true;
            pack.SetPublishTargetGame("BMXS");
            pack.SyncToAddressables();
            EditorUtility.SetDirty(pack);

            var db = MapContentDatabase.GetOrCreate();
            db.Packs ??= new List<MapContentPackDefinition>();
            db.entries ??= new List<MapBundleEntry>();
            if (!db.Packs.Contains(pack)) db.Packs.Add(pack);

            var existingEntry = db.entries.FirstOrDefault(e => e != null && e.scene == sceneAsset);
            if (existingEntry == null)
            {
                db.entries.Add(new MapBundleEntry
                {
                    scene = sceneAsset,
                    bundleName = BundleName,
                    includeInBuild = true,
                    screenshot = screenshotTex
                });
            }
            else
            {
                existingEntry.bundleName = BundleName;
                existingEntry.includeInBuild = true;
                existingEntry.screenshot = screenshotTex;
            }
            EditorUtility.SetDirty(db);
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            return pack;
        }

        private static void BuildAndInstallMapBundle(StringBuilder report)
        {
            MGBundleBuildPreparation.Prepare(new[] { ScenePath });

            var tempRoot = Path.Combine(Path.GetTempPath(), "MashBoxSDK", "MapBuild", "troyes_bowl_2014", EditorUserBuildSettings.activeBuildTarget.ToString());
            if (Directory.Exists(tempRoot)) Directory.Delete(tempRoot, true);
            Directory.CreateDirectory(tempRoot);

            var build = new AssetBundleBuild
            {
                assetBundleName = BundleName,
                assetNames = new[] { ScenePath }
            };

            var manifest = BuildPipeline.BuildAssetBundles(
                tempRoot,
                new[] { build },
                BuildAssetBundleOptions.ChunkBasedCompression,
                BuildTarget.StandaloneWindows64);

            if (manifest == null)
                throw new InvalidOperationException($"BuildPipeline.BuildAssetBundles returned null for {MapDisplayName}");

            string builtBundle = Path.Combine(tempRoot, BundleName);
            string builtManifest = Path.Combine(tempRoot, BundleName + ".manifest");
            if (!File.Exists(builtBundle))
                throw new FileNotFoundException($"Built bundle not found at {builtBundle}");

            // Clean 5-file install to Documents\BMX Streets\Maps\TroyesBowl2014\ (delete stale files first)
            if (Directory.Exists(InstallDir))
            {
                foreach (string stale in Directory.GetFiles(InstallDir))
                    File.Delete(stale);
            }
            Directory.CreateDirectory(InstallDir);
            string instBundle = Path.Combine(InstallDir, BundleName + ".bundle");
            string instManifest = Path.Combine(InstallDir, BundleName + ".manifest");
            string instPng = Path.Combine(InstallDir, BundleName + ".png");
            string instManifestJson = Path.Combine(InstallDir, "manifest.json");
            string instVersionJson = Path.Combine(InstallDir, "version_log.json");

            File.Copy(builtBundle, instBundle, true);
            if (File.Exists(builtManifest)) File.Copy(builtManifest, instManifest, true);
            if (File.Exists(ThumbnailSrcPath)) File.Copy(ThumbnailSrcPath, instPng, true);

            long bundleSize = new FileInfo(instBundle).Length;
            var utf8NoBom = new UTF8Encoding(false);
            string manifestJson = "{\n  \"maps\": {\n    \"" + BundleName + "\": { \"version\": 1, \"filename\": \"" + BundleName + ".bundle\", \"size\": " + bundleSize + " }\n  }\n}\n";
            string versionJson = "{\n  \"versions\": {\n    \"" + BundleName + "\": 1\n  }\n}\n";
            File.WriteAllText(instManifestJson, manifestJson, utf8NoBom);
            File.WriteAllText(instVersionJson, versionJson, utf8NoBom);

            // Package clean mod.io PC ZIP directly from the 5 installed files (100% SHA256 parity)
            if (File.Exists(ModioZipPath)) File.Delete(ModioZipPath);
            using (var zip = ZipFile.Open(ModioZipPath, ZipArchiveMode.Create))
            {
                zip.CreateEntryFromFile(instBundle, BundleName + ".bundle", System.IO.Compression.CompressionLevel.Optimal);
                if (File.Exists(instManifest))
                    zip.CreateEntryFromFile(instManifest, BundleName + ".manifest", System.IO.Compression.CompressionLevel.Optimal);
                if (File.Exists(instPng))
                    zip.CreateEntryFromFile(instPng, BundleName + ".png", System.IO.Compression.CompressionLevel.Optimal);
                zip.CreateEntryFromFile(instManifestJson, "manifest.json", System.IO.Compression.CompressionLevel.Optimal);
                zip.CreateEntryFromFile(instVersionJson, "version_log.json", System.IO.Compression.CompressionLevel.Optimal);
            }
            long zipBytes = new FileInfo(ModioZipPath).Length;

            if (Directory.Exists(tempRoot)) Directory.Delete(tempRoot, true);

            Debug.Log($"[BUILD+INSTALL][OK][{MapDisplayName}] {instBundle} ({bundleSize} bytes) | ZIP: {ModioZipPath} ({zipBytes} bytes)");
            report.AppendLine($"InstalledBundle: {instBundle} ({bundleSize} bytes)");
            report.AppendLine($"ModIoZip: {ModioZipPath} ({zipBytes} bytes)");
        }

        [Serializable]
        private class GrindSpline
        {
            public string id = "";
            public string type = "";
            public string chain = "";
            public float[] p0 = Array.Empty<float>();
            public float[] p1 = Array.Empty<float>();
            public float[] inward = Array.Empty<float>();
            public float[] top_normal = Array.Empty<float>();
            public float[] side_normal = Array.Empty<float>();
            public float bar_width = 0f;
            public float bar_height = 0f;
        }

        [Serializable]
        private class GrindSplineFile
        {
            public float map_scale = 1.2f;
            public GrindSpline[] grind_splines = Array.Empty<GrindSpline>();
        }

        [Serializable] private class SpawnInfo { public float x = 0f; public float y = 0f; public float z = 0f; public float yaw_deg = 0f; }
        [Serializable] private class MapInfo { public float map_scale = 1.2f; public SpawnInfo spawn_point = new SpawnInfo(); }

        private sealed class GrindBuildStats
        {
            public int TotalSegments;
            public int SplineContainerCount;
            public int MBSplineComponentCount;
            public int MultiKnotSplineCount;
            public int TwoKnotSplineCount;
            public int RailBoxColliderCount;
            public int RecessedCapsuleColliderCount;
            public int LowFrictionMeshColliderCount;
            public int RailBarSkippedCount;
            public int RailPostColliderCount;
            public float MaxSplineKnotErrorMeters;
        }

        private static MapInfo ReadMapInfo()
        {
            if (!File.Exists(GrindSplinesPath)) return new MapInfo();
            MapInfo info = JsonUtility.FromJson<MapInfo>(File.ReadAllText(GrindSplinesPath)) ?? new MapInfo();
            if (info.map_scale <= 0f) info.map_scale = 1.2f;
            return info;
        }

        private static PhysicMaterial GetOrCreateGrindPhysicMaterial()
        {
            var pm = AssetDatabase.LoadAssetAtPath<PhysicMaterial>(GrindPhysicMaterialPath);
            if (pm == null)
            {
                pm = new PhysicMaterial("BMX_GrindMetal");
                AssetDatabase.CreateAsset(pm, GrindPhysicMaterialPath);
            }
            // Official BMX Streets 2.0 low-friction rail/curb grind material (0.02 friction, Minimum combine)
            pm.dynamicFriction = 0.02f;
            pm.staticFriction = 0.02f;
            pm.bounciness = 0.0f;
            pm.frictionCombine = PhysicMaterialCombine.Minimum;
            pm.bounceCombine = PhysicMaterialCombine.Minimum;
            EditorUtility.SetDirty(pm);
            return pm;
        }

        public static void CreateGrindColliders()
        {
            CreateGrindCollidersInternal();
        }

        private static GrindBuildStats CreateGrindCollidersInternal()
        {
            var stats = new GrindBuildStats();
            if (!File.Exists(GrindSplinesPath)) return stats;
            GameObject old = GameObject.Find("TroyesBowl2014_GrindEdges");
            if (old != null) UnityEngine.Object.DestroyImmediate(old);

            var data = JsonUtility.FromJson<GrindSplineFile>(File.ReadAllText(GrindSplinesPath));
            float mapScale = data.map_scale > 0f ? data.map_scale : 1.2f;
            var root = new GameObject("TroyesBowl2014_GrindEdges");
            root.layer = GrindLayer;
            PhysicMaterial grindMat = GetOrCreateGrindPhysicMaterial();

            var chainOrder = new List<string>();
            var chains = new Dictionary<string, List<GrindSpline>>(StringComparer.Ordinal);
            var standalones = new List<GrindSpline>();

            foreach (GrindSpline s in data.grind_splines)
            {
                if (s.p0 == null || s.p1 == null || s.p0.Length < 3 || s.p1.Length < 3) continue;
                Vector3 a = ToVec3(s.p0);
                Vector3 b = ToVec3(s.p1);
                if (Vector3.Distance(a, b) < 0.05f) continue;

                stats.TotalSegments++;
                if (!string.IsNullOrEmpty(s.chain))
                {
                    if (!chains.TryGetValue(s.chain, out var list))
                    {
                        list = new List<GrindSpline>();
                        chains[s.chain] = list;
                        chainOrder.Add(s.chain);
                    }
                    list.Add(s);
                }
                else
                {
                    standalones.Add(s);
                }
            }

            foreach (string chainName in chainOrder)
            {
                List<GrindSpline> segs = chains[chainName];
                var worldPts = new List<Vector3>(segs.Count + 1);
                worldPts.Add(ToVec3(segs[0].p0));
                for (int i = 0; i < segs.Count; i++)
                {
                    Vector3 segP0 = ToVec3(segs[i].p0);
                    Vector3 segP1 = ToVec3(segs[i].p1);
                    if (i > 0 && Vector3.Distance(worldPts[worldPts.Count - 1], segP0) > 0.002f)
                        throw new InvalidOperationException($"[TroyesBowlHdrpBuilder] Chain '{chainName}' discontinuity at '{segs[i].id}'!");
                    worldPts.Add(segP1);
                }

                var parentGo = new GameObject("Grind_" + chainName);
                parentGo.transform.SetParent(root.transform, false);
                Vector3 centroid = Vector3.zero;
                for (int i = 0; i < worldPts.Count; i++) centroid += worldPts[i];
                parentGo.transform.position = centroid / worldPts.Count;
                parentGo.transform.rotation = Quaternion.identity;
                parentGo.transform.localScale = Vector3.one;
                parentGo.layer = GrindLayer;
                TryAssignGrindTag(parentGo, segs[0].type);
                GameObjectUtility.SetStaticEditorFlags(parentGo, StaticEditorFlags.BatchingStatic);

                AttachLinearMBSpline(parentGo, worldPts, ref stats.MaxSplineKnotErrorMeters);
                stats.SplineContainerCount++;
                stats.MBSplineComponentCount++;
                stats.MultiKnotSplineCount++;

                foreach (GrindSpline seg in segs)
                {
                    var colGo = new GameObject("Col_" + seg.id);
                    colGo.transform.SetParent(parentGo.transform, false);
                    colGo.layer = GrindLayer;
                    TryAssignGrindTag(colGo, seg.type);
                    GameObjectUtility.SetStaticEditorFlags(colGo, StaticEditorFlags.BatchingStatic);

                    Vector3 a = ToVec3(seg.p0);
                    Vector3 b = ToVec3(seg.p1);
                    if (seg.type == "rail")
                    {
                        AddSmoothRailBoxCollider(colGo, seg, a, b, mapScale, grindMat);
                        stats.RailBoxColliderCount++;
                    }
                    else
                    {
                        AddRecessedEdgeCapsuleCollider(colGo, seg, a, b, grindMat);
                        stats.RecessedCapsuleColliderCount++;
                    }
                }
            }

            foreach (GrindSpline seg in standalones)
            {
                Vector3 a = ToVec3(seg.p0);
                Vector3 b = ToVec3(seg.p1);

                var go = new GameObject("Grind_" + seg.id);
                go.transform.SetParent(root.transform, false);
                go.layer = GrindLayer;
                TryAssignGrindTag(go, seg.type);
                GameObjectUtility.SetStaticEditorFlags(go, StaticEditorFlags.BatchingStatic);

                if (seg.type == "rail")
                {
                    AddSmoothRailBoxCollider(go, seg, a, b, mapScale, grindMat);
                    stats.RailBoxColliderCount++;
                }
                else
                {
                    AddRecessedEdgeCapsuleCollider(go, seg, a, b, grindMat);
                    stats.RecessedCapsuleColliderCount++;
                }

                AttachLinearMBSpline(go, new List<Vector3> { a, b }, ref stats.MaxSplineKnotErrorMeters);
                stats.SplineContainerCount++;
                stats.MBSplineComponentCount++;
                stats.TwoKnotSplineCount++;
            }

            // Clean post + mid-bar BoxColliders for Troyes west & east rails (since rail_troyes_rail_* MeshColliders were skipped)
            var postsRoot = new GameObject("RailPosts_troyes_rails");
            postsRoot.transform.SetParent(root.transform, false);
            postsRoot.layer = GrindLayer;
            float[] railXs = { -0.48f, 2.40f };
            float[] postZs = { 20.40f, 18.72f, 16.32f, 13.92f };
            float[] postBaseYs = { 1.98f, 1.98f, 1.38f, 0.78f };
            float[] postTopYs = { 2.78f, 2.78f, 2.18f, 1.58f };
            for (int ri = 0; ri < railXs.Length; ri++)
            {
                string side = ri == 0 ? "west" : "east";
                float rx = railXs[ri];
                for (int pi = 0; pi < postZs.Length; pi++)
                {
                    float h = postTopYs[pi] - postBaseYs[pi];
                    var pGo = new GameObject($"RailPost_troyes_{side}_{pi}");
                    pGo.transform.SetParent(postsRoot.transform, false);
                    pGo.transform.position = new Vector3(rx, postBaseYs[pi] + h * 0.5f, postZs[pi]);
                    pGo.layer = GrindLayer;
                    GameObjectUtility.SetStaticEditorFlags(pGo, StaticEditorFlags.BatchingStatic);
                    var pBox = pGo.AddComponent<BoxCollider>();
                    pBox.size = new Vector3(0.058f, h, 0.058f);
                    pBox.sharedMaterial = grindMat;
                    stats.RailPostColliderCount++;
                }
                // Lower horizontal/sloped mid-bar 0.42 m below top rail
                Vector3[] midPts = { new Vector3(rx, 2.40f, 20.40f), new Vector3(rx, 2.40f, 18.72f), new Vector3(rx, 1.20f, 13.92f) };
                for (int mi = 0; mi < 2; mi++)
                {
                    Vector3 a = midPts[mi];
                    Vector3 b = midPts[mi + 1];
                    Vector3 u = (b - a).normalized;
                    var mGo = new GameObject($"RailMidBar_troyes_{side}_{mi}");
                    mGo.transform.SetParent(postsRoot.transform, false);
                    mGo.transform.position = (a + b) * 0.5f;
                    mGo.transform.rotation = Quaternion.LookRotation(u, Vector3.up);
                    mGo.layer = GrindLayer;
                    GameObjectUtility.SetStaticEditorFlags(mGo, StaticEditorFlags.BatchingStatic);
                    var mBox = mGo.AddComponent<BoxCollider>();
                    mBox.size = new Vector3(0.044f, 0.044f, Vector3.Distance(a, b));
                    mBox.sharedMaterial = grindMat;
                    stats.RailPostColliderCount++;
                }
            }

            Debug.Log($"[TroyesBowlHdrpBuilder] Grind system ready: {stats.TotalSegments} segments -> "
                + $"{stats.SplineContainerCount} SplineContainer + {stats.MBSplineComponentCount} MBSplineComponent "
                + $"({stats.MultiKnotSplineCount} multi-knot + {stats.TwoKnotSplineCount} 2-knot), "
                + $"{stats.RailBoxColliderCount} rail BoxColliders, {stats.RecessedCapsuleColliderCount} recessed CapsuleColliders, "
                + $"{stats.RailPostColliderCount} post/midbar BoxColliders, maxKnotErr={stats.MaxSplineKnotErrorMeters * 1000f:F4} mm, layer=Default(0).");
            return stats;
        }

        private static Vector3 ToVec3(float[] v) => new Vector3(v[0], v[1], v[2]);

        private static void AddSmoothRailBoxCollider(GameObject go, GrindSpline s, Vector3 a, Vector3 b, float mapScale, PhysicMaterial grindMat)
        {
            Vector3 dir = b - a;
            float len = dir.magnitude;
            Vector3 u = dir / len;
            float barW = s.bar_width > 0f ? s.bar_width : 0.064f * mapScale;
            float barH = s.bar_height > 0f ? s.bar_height : 0.046f * mapScale;

            Vector3 right = Vector3.Cross(Vector3.up, u);
            Vector3 barUp = right.sqrMagnitude > 1e-6f ? Vector3.Cross(u, right.normalized).normalized : Vector3.up;
            if (barUp.y < 0f) barUp = -barUp;

            go.transform.position = (a + b) * 0.5f - barUp * (barH * 0.5f);
            go.transform.rotation = Quaternion.LookRotation(u, barUp);
            go.transform.localScale = Vector3.one;

            var box = go.AddComponent<BoxCollider>();
            box.center = Vector3.zero;
            box.size = new Vector3(barW, barH, len);
            box.sharedMaterial = grindMat;
        }

        private static void AddRecessedEdgeCapsuleCollider(GameObject go, GrindSpline s, Vector3 a, Vector3 b, PhysicMaterial grindMat)
        {
            Vector3 dir = b - a;
            float len = dir.magnitude;
            Vector3 u = dir / len;
            float radius = (s.type == "coping") ? 0.024f : 0.020f;

            Vector3 recessWorld;
            if (s.type == "coping")
            {
                Vector3 nTop;
                if (Mathf.Abs(u.y) < 1e-4f)
                {
                    nTop = Vector3.up;
                }
                else
                {
                    Vector3 hPerp = Vector3.Cross(Vector3.up, u).normalized;
                    nTop = Vector3.Cross(u, hPerp).normalized;
                    if (nTop.y < 0f) nTop = -nTop;
                }
                recessWorld = -nTop * radius;
            }
            else
            {
                Vector3 inw = (s.inward != null && s.inward.Length >= 2)
                    ? new Vector3(s.inward[0], 0f, s.inward[1])
                    : Vector3.zero;
                if (inw.sqrMagnitude > 1e-6f) inw.Normalize();

                Vector3 u1 = (s.side_normal != null && s.side_normal.Length >= 3)
                    ? new Vector3(s.side_normal[0], s.side_normal[1], s.side_normal[2]).normalized
                    : -inw;

                Vector3 u2;
                if (s.top_normal != null && s.top_normal.Length >= 3)
                {
                    u2 = new Vector3(s.top_normal[0], s.top_normal[1], s.top_normal[2]).normalized;
                }
                else if (inw.sqrMagnitude > 1e-6f)
                {
                    u2 = Vector3.Cross(inw, u).normalized;
                    if (u2.y < 0f) u2 = -u2;
                }
                else
                {
                    u2 = Vector3.up;
                }

                if (u1.sqrMagnitude > 1e-6f)
                {
                    float denom = Mathf.Max(0.25f, 1f + Vector3.Dot(u1, u2));
                    recessWorld = (-radius / denom) * (u1 + u2);
                }
                else
                {
                    recessWorld = -u2 * radius;
                }
            }

            go.transform.position = (a + b) * 0.5f + recessWorld;
            go.transform.rotation = Quaternion.FromToRotation(Vector3.up, u);
            go.transform.localScale = Vector3.one;

            var cap = go.AddComponent<CapsuleCollider>();
            cap.direction = 1;
            cap.radius = radius;
            cap.height = Mathf.Max(len, 2f * radius);
            cap.sharedMaterial = grindMat;
        }

        private static void AttachLinearMBSpline(GameObject go, List<Vector3> worldPoints, ref float maxErr)
        {
            SplineContainer container = go.GetComponent<SplineContainer>();
            if (container == null) container = go.AddComponent<SplineContainer>();

            UnityEngine.Splines.Spline spline = container.Spline;
            if (spline == null)
            {
                spline = new UnityEngine.Splines.Spline();
                container.Spline = spline;
            }
            spline.Clear();

            bool isClosed = worldPoints.Count >= 4 && Vector3.Distance(worldPoints[0], worldPoints[worldPoints.Count - 1]) < 0.002f;
            int knotCount = isClosed ? worldPoints.Count - 1 : worldPoints.Count;
            spline.Closed = isClosed;

            for (int i = 0; i < knotCount; i++)
            {
                Vector3 localPos = go.transform.InverseTransformPoint(worldPoints[i]);
                var knot = new BezierKnot((float3)localPos, float3.zero, float3.zero, quaternion.identity);
                spline.Add(knot, TangentMode.Linear);
            }
            spline.SetTangentMode(TangentMode.Linear);

            for (int i = 0; i < knotCount; i++)
            {
                Vector3 worldEval = go.transform.TransformPoint((Vector3)spline[i].Position);
                float err = Vector3.Distance(worldEval, worldPoints[i]);
                if (err > maxErr) maxErr = err;
                if (err >= 0.001f)
                    throw new InvalidOperationException($"[TroyesBowlHdrpBuilder] Spline '{go.name}' knot {i} round-trip error {err:F6} m >= 1 mm!");
            }

            MBSplineComponent mbSpline = go.GetComponent<MBSplineComponent>();
            if (mbSpline == null) mbSpline = go.AddComponent<MBSplineComponent>();
            mbSpline.container = container;

            EditorUtility.SetDirty(container);
            EditorUtility.SetDirty(mbSpline);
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

        private static void AppendGrindStatsToReport(StringBuilder report, GrindBuildStats s)
        {
            report.AppendLine($"GrindSegmentsTotal: {s.TotalSegments}");
            report.AppendLine($"SplineContainerCount: {s.SplineContainerCount}");
            report.AppendLine($"MBSplineComponentCount: {s.MBSplineComponentCount}");
            report.AppendLine($"MultiKnotSplines: {s.MultiKnotSplineCount}");
            report.AppendLine($"TwoKnotSplines: {s.TwoKnotSplineCount}");
            report.AppendLine($"RailBoxColliderCount: {s.RailBoxColliderCount}");
            report.AppendLine($"RecessedCapsuleColliderCount: {s.RecessedCapsuleColliderCount}");
            report.AppendLine($"LowFrictionMeshColliderCount: {s.LowFrictionMeshColliderCount}");
            report.AppendLine($"RailBarMeshCollidersSkipped: {s.RailBarSkippedCount}");
            report.AppendLine($"RailPostColliderCount: {s.RailPostColliderCount}");
            report.AppendLine($"MaxSplineErrMm: {s.MaxSplineKnotErrorMeters * 1000f:F4}");
        }

        private static void ConfigureSun()
        {
            Light sun = null;
            foreach (Light l in UnityEngine.Object.FindObjectsOfType<Light>())
                if (l.type == LightType.Directional) { sun = l; break; }
            if (sun == null)
            {
                sun = new GameObject("Directional Light").AddComponent<Light>();
                sun.type = LightType.Directional;
            }
            sun.lightmapBakeType = SunFullyBaked ? LightmapBakeType.Baked : LightmapBakeType.Mixed;
            sun.transform.rotation = Quaternion.LookRotation(new Vector3(0.52f, -0.58f, 0.63f).normalized, Vector3.up);
            sun.color = new Color(1.0f, 0.96f, 0.90f);
            sun.shadows = LightShadows.Soft;
            sun.intensity = SunLux;

            Type hdLightType = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalLightData");
            if (hdLightType != null)
            {
                Component hdLight = sun.GetComponent(hdLightType);
                if (hdLight == null) hdLight = sun.gameObject.AddComponent(hdLightType);
                Type lightUnitType = FindType("UnityEngine.Rendering.HighDefinition.LightUnit");
                MethodInfo setIntensityWithUnit = lightUnitType != null
                    ? hdLightType.GetMethod("SetIntensity", new[] { typeof(float), lightUnitType })
                    : null;
                if (setIntensityWithUnit != null && lightUnitType != null)
                    setIntensityWithUnit.Invoke(hdLight, new object[] { SunLux, Enum.Parse(lightUnitType, "Lux") });
                else
                {
                    MethodInfo setIntensity = hdLightType.GetMethod("SetIntensity", new[] { typeof(float) });
                    if (setIntensity != null) setIntensity.Invoke(hdLight, new object[] { SunLux });
                    else hdLightType.GetProperty("intensity")?.SetValue(hdLight, SunLux);
                }
                EditorUtility.SetDirty(hdLight);
            }
            EditorUtility.SetDirty(sun);
        }

        private static void ConfigureLightingSettings()
        {
            string settingsPath = AssetRoot + "/TroyesBowl2014_LightingSettings.lighting";
            AssetDatabase.DeleteAsset(settingsPath);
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
                lightmapResolution = 10f,
                lightmapMaxSize = 1024,
                directSampleCount = 16,
                indirectSampleCount = 32,
                environmentSampleCount = 32,
                filteringMode = LightingSettings.FilterMode.Auto
            };
            AssetDatabase.CreateAsset(settings, settingsPath);
            Lightmapping.lightingSettings = settings;
        }

        private static void CreateParkReflectionProbe(Scene scene, float s)
        {
            var go = new GameObject("TroyesBowl2014_ReflectionProbe");
            SceneManager.MoveGameObjectToScene(go, scene);
            go.transform.position = new Vector3(-14f * s, 3.8f, 0f);
            var rp = go.AddComponent<ReflectionProbe>();
            rp.mode = ReflectionProbeMode.Baked;
            rp.refreshMode = ReflectionProbeRefreshMode.ViaScripting;
            rp.boxProjection = true;
            rp.size = new Vector3(62f * s, 16f, 58f * s);
            rp.resolution = 128;
            EditorUtility.SetDirty(rp);
        }

        private static void SetupSkyboxAndVolume()
        {
            if (!File.Exists(SkyboxTexPath)) return;
            var ti = AssetImporter.GetAtPath(SkyboxTexPath) as TextureImporter;
            if (ti != null && (ti.textureShape != TextureImporterShape.TextureCube || ti.maxTextureSize != 2048))
            {
                ti.maxTextureSize = 2048;
                ti.sRGBTexture = true;
                ti.textureShape = TextureImporterShape.TextureCube;
                ti.generateCubemap = TextureImporterGenerateCubemap.AutoCubemap;
                ti.SaveAndReimport();
            }

            try
            {
                Type volumeType = FindType("UnityEngine.Rendering.Volume");
                Type profileType = FindType("UnityEngine.Rendering.VolumeProfile");
                Type visEnvType = FindType("UnityEngine.Rendering.HighDefinition.VisualEnvironment");
                Type hdriSkyType = FindType("UnityEngine.Rendering.HighDefinition.HDRISky");
                Type fogType = FindType("UnityEngine.Rendering.HighDefinition.Fog");
                Type exposureType = FindType("UnityEngine.Rendering.HighDefinition.Exposure");
                if (volumeType == null || profileType == null || visEnvType == null || hdriSkyType == null) return;

                var volGo = new GameObject(VolumeObjectName);
                Component volComp = volGo.AddComponent(volumeType);
                SetMember(volComp, "isGlobal", true);
                SetMember(volComp, "priority", VolumePriority);
                SetMember(volComp, "weight", 1.0f);

                string profilePath = AssetRoot + "/TroyesBowl2014_HDRP_Profile.asset";
                AssetDatabase.DeleteAsset(profilePath);
                ScriptableObject profile = ScriptableObject.CreateInstance(profileType);
                AssetDatabase.CreateAsset(profile, profilePath);

                MethodInfo addMethod = profileType.GetMethod("Add", new[] { typeof(Type), typeof(bool) });
                object AddOverride(Type t)
                {
                    var comp = (ScriptableObject)addMethod.Invoke(profile, new object[] { t, false });
                    comp.hideFlags = HideFlags.HideInInspector | HideFlags.HideInHierarchy;
                    AssetDatabase.AddObjectToAsset(comp, profile);
                    return comp;
                }

                object visEnv = AddOverride(visEnvType);
                SetVolumeParam(visEnv, "skyType", 1);
                SetVolumeParam(visEnv, "skyAmbientMode", "Dynamic");

                object hdriSky = AddOverride(hdriSkyType);
                Cubemap skyCube = AssetDatabase.LoadAssetAtPath<Cubemap>(SkyboxTexPath);
                if (skyCube != null) SetVolumeParam(hdriSky, "hdriSky", skyCube);
                SetVolumeParam(hdriSky, "skyIntensityMode", "Exposure");
                SetVolumeParam(hdriSky, "exposure", SkyExposureEV);
                SetVolumeParam(hdriSky, "multiplier", 1.0f);

                if (fogType != null)
                {
                    object fog = AddOverride(fogType);
                    SetVolumeParam(fog, "enabled", true);
                    SetVolumeParam(fog, "meanFreePath", 650.0f);
                    SetVolumeParam(fog, "baseHeight", 0.0f);
                    SetVolumeParam(fog, "maximumHeight", 60.0f);
                    SetVolumeParam(fog, "colorMode", "SkyColor");
                    SetVolumeParam(fog, "enableVolumetricFog", false);
                }

                if (exposureType != null)
                {
                    object exp = AddOverride(exposureType);
                    SetVolumeParam(exp, "mode", "Automatic");
                    SetVolumeParam(exp, "limitMin", AutoExposureMinEV);
                    SetVolumeParam(exp, "limitMax", AutoExposureMaxEV);
                    SetVolumeParam(exp, "compensation", ExposureCompensation);
                    SetVolumeParam(exp, "fixedExposure", FixedExposureEV100);
                }

                Type colorAdjType = FindType("UnityEngine.Rendering.HighDefinition.ColorAdjustments");
                if (colorAdjType != null)
                {
                    object ca = AddOverride(colorAdjType);
                    SetVolumeParam(ca, "postExposure", 0.0f);
                    SetVolumeParam(ca, "contrast", 0.0f);
                    SetVolumeParam(ca, "saturation", 0.0f);
                    SetVolumeParam(ca, "hueShift", 0.0f);
                    SetVolumeParam(ca, "colorFilter", Color.white);
                }
                Type whiteBalanceType = FindType("UnityEngine.Rendering.HighDefinition.WhiteBalance");
                if (whiteBalanceType != null)
                {
                    object wb = AddOverride(whiteBalanceType);
                    SetVolumeParam(wb, "temperature", 0.0f);
                    SetVolumeParam(wb, "tint", 0.0f);
                }
                Type vignetteType = FindType("UnityEngine.Rendering.HighDefinition.Vignette");
                if (vignetteType != null) SetVolumeParam(AddOverride(vignetteType), "intensity", 0.0f);
                Type tonemappingType = FindType("UnityEngine.Rendering.HighDefinition.Tonemapping");
                if (tonemappingType != null) SetVolumeParam(AddOverride(tonemappingType), "mode", "Neutral");
                Type indirectType = FindType("UnityEngine.Rendering.HighDefinition.IndirectLightingController");
                if (indirectType != null)
                {
                    object ic = AddOverride(indirectType);
                    SetVolumeParam(ic, "indirectDiffuseLightingMultiplier", 1.15f);
                    SetVolumeParam(ic, "reflectionLightingMultiplier", 1.0f);
                }

                SetMember(volComp, "sharedProfile", profile);
                EditorUtility.SetDirty(profile);
                EditorUtility.SetDirty(volComp);

                Type staticSkyType = FindType("UnityEngine.Rendering.HighDefinition.StaticLightingSky");
                if (staticSkyType != null)
                {
                    Component staticSky = volGo.AddComponent(staticSkyType);
                    SetMember(staticSky, "profile", profile);
                    SetMember(staticSky, "staticLightingSkyUniqueID", 1);
                    EditorUtility.SetDirty(staticSky);
                }
                AssetDatabase.SaveAssets();
            }
            catch (Exception ex)
            {
                Debug.LogWarning($"[TroyesBowlHdrpBuilder] HDRP Volume warning: {ex.Message}");
            }
        }

        private static void EnsureGroundedSpawnLocation(Scene scene, Vector3 rayOrigin, Vector3 facingDir)
        {
            var existing = scene.GetRootGameObjects().SelectMany(r => r.GetComponentsInChildren<MBSpawnLocation>(true)).ToList();
            GameObject spawnGo;
            if (existing.Count > 0)
            {
                spawnGo = existing[0].gameObject;
                for (int i = 1; i < existing.Count; i++) UnityEngine.Object.DestroyImmediate(existing[i].gameObject);
            }
            else
            {
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(SpawnPrefabPath);
                if (prefab != null)
                {
                    spawnGo = PrefabUtility.InstantiatePrefab(prefab, scene) as GameObject;
                    if (spawnGo == null) spawnGo = UnityEngine.Object.Instantiate(prefab);
                }
                else
                {
                    spawnGo = new GameObject("[MashBox] Spawn Location");
                    SceneManager.MoveGameObjectToScene(spawnGo, scene);
                }
                if (spawnGo.GetComponent<MBSpawnLocation>() == null) spawnGo.AddComponent<MBSpawnLocation>();
            }
            Physics.SyncTransforms();
            Vector3 flatFacing = new Vector3(facingDir.x, 0f, facingDir.z);
            Quaternion rot = flatFacing.sqrMagnitude > 0.001f ? Quaternion.LookRotation(flatFacing.normalized, Vector3.up) : Quaternion.identity;
            if (Physics.Raycast(rayOrigin, Vector3.down, out var hit, 20f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore))
            {
                spawnGo.transform.position = hit.point;
                spawnGo.transform.rotation = rot;
            }
            else
            {
                spawnGo.transform.position = new Vector3(rayOrigin.x, 0f, rayOrigin.z);
                spawnGo.transform.rotation = rot;
            }
            EditorUtility.SetDirty(spawnGo);
        }

        private static void StripCamerasAudioAndLightProbes(Scene scene)
        {
            foreach (var cam in scene.GetRootGameObjects().Where(r => r != null).SelectMany(r => r.GetComponentsInChildren<Camera>(true)).ToList())
            {
                if (cam == null) continue;
                GameObject go = cam.gameObject;
                if (go.transform.childCount == 0 && go.GetComponent<MeshRenderer>() == null && go.GetComponent<Collider>() == null) UnityEngine.Object.DestroyImmediate(go);
                else UnityEngine.Object.DestroyImmediate(cam);
            }
            foreach (var al in scene.GetRootGameObjects().Where(r => r != null).SelectMany(r => r.GetComponentsInChildren<AudioListener>(true)).ToList())
                if (al != null) UnityEngine.Object.DestroyImmediate(al);
            foreach (var lpg in scene.GetRootGameObjects().Where(r => r != null).SelectMany(r => r.GetComponentsInChildren<LightProbeGroup>(true)).ToList())
            {
                if (lpg == null) continue;
                GameObject go = lpg.gameObject;
                if (go.transform.childCount == 0 && go.GetComponent<MeshRenderer>() == null) UnityEngine.Object.DestroyImmediate(go);
                else UnityEngine.Object.DestroyImmediate(lpg);
            }
        }

        private static HashSet<Material> ExtractAndEnforceMaterials(Scene scene)
        {
            var extracted = new Dictionary<Material, Material>();
            var mats = new HashSet<Material>();
            var renderers = scene.GetRootGameObjects().SelectMany(r => r.GetComponentsInChildren<Renderer>(true))
                .Where(r => r is MeshRenderer || r is SkinnedMeshRenderer);

            foreach (var renderer in renderers)
            {
                var shared = renderer.sharedMaterials;
                bool changed = false;
                for (int i = 0; i < shared.Length; i++)
                {
                    var mat = shared[i];
                    if (mat == null) continue;
                    string path = AssetDatabase.GetAssetPath(mat).Replace('\\', '/');
                    if (string.IsNullOrWhiteSpace(path) || !path.StartsWith("Assets/", StringComparison.OrdinalIgnoreCase) || !path.EndsWith(".mat", StringComparison.OrdinalIgnoreCase))
                    {
                        if (!extracted.TryGetValue(mat, out var clone))
                        {
                            clone = new Material(mat);
                            string safe = SanitizeFileName(string.IsNullOrWhiteSpace(mat.name) ? "Material" : mat.name);
                            string dest = AssetDatabase.GenerateUniqueAssetPath($"{MaterialsFolder}/Extracted_{safe}.mat");
                            AssetDatabase.CreateAsset(clone, dest);
                            extracted[mat] = clone;
                        }
                        shared[i] = clone;
                        mat = clone;
                        changed = true;
                    }
                    mats.Add(mat);
                }
                if (changed) { renderer.sharedMaterials = shared; EditorUtility.SetDirty(renderer); }
            }

            foreach (var mat in mats)
            {
                if (mat == null) continue;
                string sName = mat.shader != null ? mat.shader.name : string.Empty;
                if (sName.StartsWith("MGShaders/", StringComparison.OrdinalIgnoreCase)) continue;

                bool isTransparent = (mat.HasProperty("_SurfaceType") && mat.GetFloat("_SurfaceType") > 0.5f) || mat.IsKeywordEnabled("_SURFACE_TYPE_TRANSPARENT");
                bool isAlphaClip = (mat.HasProperty("_AlphaCutoffEnable") && mat.GetFloat("_AlphaCutoffEnable") > 0.5f) || mat.IsKeywordEnabled("_ALPHATEST_ON");
                bool hasMaskMap = mat.HasProperty("_MaskMap") && mat.GetTexture("_MaskMap") != null;
                float origMetallic = mat.HasProperty("_Metallic") ? mat.GetFloat("_Metallic") : 0f;
                float origSmoothness = mat.HasProperty("_Smoothness") ? mat.GetFloat("_Smoothness") : 0.25f;
                float normalScale = mat.HasProperty("_NormalScale") ? mat.GetFloat("_NormalScale") : 1f;
                bool hadNormalScale = mat.HasProperty("_NormalScale");

                if (isTransparent || isAlphaClip)
                {
                    ShaderEnforcer.EnforceLitBasicAlphaClipShader(mat);
                    if (mat.HasProperty("_AlphaCutoffEnable")) mat.SetFloat("_AlphaCutoffEnable", 1f);
                    if (mat.HasProperty("_AlphaCutoff")) mat.SetFloat("_AlphaCutoff", 0.30f);
                    if (mat.HasProperty("_AlphaClipThreshold")) mat.SetFloat("_AlphaClipThreshold", 0.30f);
                    if (mat.HasProperty("_AlphaClipThresholdShadow")) mat.SetFloat("_AlphaClipThresholdShadow", 0.30f);
                }
                else
                {
                    ShaderEnforcer.EnforceLitBasicShader(mat);
                }
                if (hadNormalScale && mat.HasProperty("_NormalStrength")) mat.SetFloat("_NormalStrength", normalScale);
                if (!hasMaskMap)
                {
                    if (mat.HasProperty("_MetallicRemapMin")) mat.SetFloat("_MetallicRemapMin", origMetallic);
                    if (mat.HasProperty("_MetallicRemapMax")) mat.SetFloat("_MetallicRemapMax", origMetallic);
                    if (mat.HasProperty("_SmoothnessRemapMin")) mat.SetFloat("_SmoothnessRemapMin", origSmoothness);
                    if (mat.HasProperty("_SmoothnessRemapMax")) mat.SetFloat("_SmoothnessRemapMax", origSmoothness);
                }
                EditorUtility.SetDirty(mat);
            }
            return mats;
        }

        private static void FixNormalMapsAndTextureSizes(HashSet<Material> mats)
        {
            var fixedNormals = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var p in ContentPackValidator.FindNormalMapImportProblems(new List<Material>(mats)))
            {
                if (string.IsNullOrWhiteSpace(p.texturePath) || !fixedNormals.Add(p.texturePath)) continue;
                var ti = AssetImporter.GetAtPath(p.texturePath) as TextureImporter;
                if (ti != null && ti.textureType != TextureImporterType.NormalMap)
                {
                    ti.textureType = TextureImporterType.NormalMap;
                    ti.SaveAndReimport();
                }
            }
        }

        private static Shader FindLitShader()
        {
            Shader s = Shader.Find("HDRP/Lit");
            if (s == null) s = Shader.Find("MGShaders/HDRP/Lit/MG_Lit_Basic");
            if (s == null) s = Shader.Find("Standard");
            return s;
        }

        private static Material CreateSimpleMaterial(string name, Color color, float metallic, float smoothness)
        {
            string matPath = $"{MaterialsFolder}/{name}.mat";
            AssetDatabase.DeleteAsset(matPath);
            var mat = new Material(FindLitShader());
            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", color);
            if (mat.HasProperty("_Color")) mat.SetColor("_Color", color);
            if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", metallic);
            if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", smoothness);
            AssetDatabase.CreateAsset(mat, matPath);
            return mat;
        }

        private static string ResolveTexPath(string path)
        {
            if (File.Exists(path) || !path.StartsWith(TexDir, StringComparison.OrdinalIgnoreCase)) return path;
            string alt = SharedTexDir + path.Substring(TexDir.Length);
            return File.Exists(alt) ? alt : path;
        }

        private static Material CreatePbrMaterial(string name, string texPrefix, Vector2 tiling, float metallic, float smoothness, Color fallbackColor)
        {
            Material mat = CreateSimpleMaterial(name, fallbackColor, metallic, smoothness);
            string albedoPath = ResolveTexPath($"{TexDir}/{texPrefix}_albedo.png");
            string normalPath = ResolveTexPath($"{TexDir}/{texPrefix}_normal.png");
            string maskPath = ResolveTexPath($"{TexDir}/{texPrefix}_hdrp_maskmap.png");

            ConfigureTextureImport(albedoPath, false, true);
            ConfigureTextureImport(normalPath, true, false);
            ConfigureTextureImport(maskPath, false, false);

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
            if (mat.HasProperty("_AlphaCutoffEnable")) mat.SetFloat("_AlphaCutoffEnable", 1f);
            if (mat.HasProperty("_AlphaCutoff")) mat.SetFloat("_AlphaCutoff", 0.30f);
            mat.EnableKeyword("_ALPHATEST_ON");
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
            mr.shadowCastingMode = ShadowCastingMode.Off;
        }

        private static void ConfigureTextureImport(string assetPath, bool isNormal, bool isSrgb)
        {
            var ti = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (ti == null) return;
            TextureImporterType targetType = isNormal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            if (ti.textureType == targetType && ti.sRGBTexture == isSrgb && ti.maxTextureSize <= 2048) return;
            ti.textureType = targetType;
            ti.sRGBTexture = isSrgb;
            ti.mipmapEnabled = true;
            ti.filterMode = FilterMode.Trilinear;
            ti.anisoLevel = 16;
            ti.maxTextureSize = 2048;
            ti.textureCompression = TextureImporterCompression.CompressedHQ;
            ti.SaveAndReimport();
        }

        private static void ConfigureThumbnailImport(string texPath)
        {
            var ti = AssetImporter.GetAtPath(texPath) as TextureImporter;
            if (ti == null) return;
            ti.textureType = TextureImporterType.Default;
            ti.sRGBTexture = true;
            ti.maxTextureSize = 2048;
            ti.SaveAndReimport();
        }

        private static void ValidateHdrpMaterial(Material mat)
        {
            Type hdMatType = FindType("UnityEditor.Rendering.HighDefinition.HDMaterial");
            hdMatType?.GetMethod("ValidateMaterial", BindingFlags.Public | BindingFlags.Static, null, new[] { typeof(Material) }, null)
                ?.Invoke(null, new object[] { mat });
        }

        private static void EnsureLinearAndHdrp()
        {
            if (PlayerSettings.colorSpace != ColorSpace.Linear) { PlayerSettings.colorSpace = ColorSpace.Linear; AssetDatabase.SaveAssets(); }
            if (GraphicsSettings.defaultRenderPipeline != null) return;
            Type hdrpAssetType = FindType("UnityEngine.Rendering.HighDefinition.HDRenderPipelineAsset");
            if (hdrpAssetType == null) return;
            RenderPipelineAsset rpAsset = AssetDatabase.LoadAssetAtPath<RenderPipelineAsset>(HdrpAssetPath);
            if (rpAsset == null)
            {
                rpAsset = (RenderPipelineAsset)ScriptableObject.CreateInstance(hdrpAssetType);
                AssetDatabase.CreateAsset(rpAsset, HdrpAssetPath);
                AssetDatabase.SaveAssets();
            }
            GraphicsSettings.defaultRenderPipeline = rpAsset;
            QualitySettings.renderPipeline = rpAsset;
            AssetDatabase.SaveAssets();
        }

        private static void SetVolumeParam(object component, string fieldName, object value)
        {
            if (component == null) return;
            object param = component.GetType().GetField(fieldName, BindingFlags.Public | BindingFlags.Instance)?.GetValue(component);
            if (param == null) return;
            param.GetType().GetProperty("overrideState")?.SetValue(param, true);
            PropertyInfo vp = param.GetType().GetProperty("value");
            if (vp == null) return;
            if (value is string s && vp.PropertyType.IsEnum) value = Enum.Parse(vp.PropertyType, s);
            vp.SetValue(param, value);
        }

        private static void SetMember(object target, string name, object value)
        {
            Type t = target.GetType();
            FieldInfo f = t.GetField(name, BindingFlags.Public | BindingFlags.Instance);
            if (f != null) { f.SetValue(target, value); return; }
            PropertyInfo p = t.GetProperty(name, BindingFlags.Public | BindingFlags.Instance);
            if (p != null && p.CanWrite) p.SetValue(target, value);
        }

        private static Type FindType(string fullName)
        {
            foreach (Assembly asm in AppDomain.CurrentDomain.GetAssemblies())
            {
                Type t = asm.GetType(fullName);
                if (t != null) return t;
            }
            return null;
        }

        private static string SanitizeFileName(string raw)
        {
            var invalid = Path.GetInvalidFileNameChars();
            return new string(raw.Select(c => invalid.Contains(c) || c == ' ' ? '_' : c).ToArray());
        }

        private static void EnsureFolderExists(string assetPath)
        {
            if (AssetDatabase.IsValidFolder(assetPath)) return;
            var parent = Path.GetDirectoryName(assetPath)?.Replace('\\', '/');
            var name = Path.GetFileName(assetPath);
            if (!string.IsNullOrEmpty(parent) && !AssetDatabase.IsValidFolder(parent)) EnsureFolderExists(parent);
            if (!string.IsNullOrEmpty(parent) && !string.IsNullOrEmpty(name)) AssetDatabase.CreateFolder(parent, name);
        }
    }
}
#endif
