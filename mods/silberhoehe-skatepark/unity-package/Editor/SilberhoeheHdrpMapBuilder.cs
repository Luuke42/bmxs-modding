#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using Luuke42.SharedFoliage.Editor;
using MashBoxSDK.ContentTools;
using MashBoxSDK.ContentTools.Editor;
using MashBoxSDK.Exporting;
using MashBoxSDK.Maps;
using MashBoxSDK.MapTools;
using MashBoxSDK.Shaders;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace Luuke42.SilberhoeheSkatepark.Editor
{
    /// <summary>
    /// End-to-end Unity 2022.3.62f2 HDRP + MashBox SDK builder for Skatepark Silberhoehe (Halle/Saale).
    /// Film-reference AAA build matched 1:1 to user_ref01..user_ref05:
    ///   - True sunken-in-earth perimeter (1.00 m basin + 1.40 m raised south terrace -> ZERO drop-off!)
    ///   - 2K weathered meadow-green epoxy ramps (zero tiled graffiti), interlocking grey paver flank banks,
    ///     50x50 cm concrete slabs, raw cast concrete cheeks/curbs/Betonpalisaden, galvanized steel metalwork
    ///   - Multi-layered DDR Plattenbau schools (blue-yellow & yellow-orange) & WBS-70 Hochhaeuser with
    ///     forward L->R blue HOTEL roof sign, basketball hoop & outdoor ping-pong table
    ///   - Instanced AAA Blender 5.3 autumn broadleaf trees & multi-branch broadleaf shrubs (zero spheres!)
    ///   - Crisp German autumn partly-overcast HDRI skybox & natural daylight exposure.
    /// </summary>
    public static class SilberhoeheHdrpMapBuilder
    {
        private const string MapDisplayName = "Skatepark Silberhoehe";
        private const string BundleName = "skatepark silberhoehe";
        private const string AssetRoot = "Assets/SilberhoeheSkatepark";
        private const string ScenePath = AssetRoot + "/SkateparkSilberhoehe.unity";
        private const string OutputDir = AssetRoot + "/output";
        private const string MeshPath = OutputDir + "/silberhoehe_skatepark.obj";
        private const string TexDir = OutputDir + "/textures";
        private const string FoliageLocalDir = OutputDir + "/foliage";
        private const string SharedTexDir = "Assets/BockenemSkatepark/output/textures";
        private static string SkyboxTexPath => ResolveTexPath(TexDir + "/silberhoehe_autumn_skybox.png");
        private const string ThumbnailSrcPath = OutputDir + "/Skatepark Silberhoehe.png";
        private const string GrindSplinesPath = OutputDir + "/grind_splines.json";
        private const string FoliagePlacementsPath = OutputDir + "/foliage_placements.json";
        private const string GrindPhysicMaterialPath = AssetRoot + "/BMX_GrindMetal.physicMaterial";
        private const string MaterialsFolder = AssetRoot + "/Materials";
        private const string MapPackFolder = "Assets/Content/Map Pack Data";
        private const string SpawnPrefabPath = "Packages/com.mg.mashbox.sdk/Runtime/Maps/[MashBox] Spawn Location.prefab";
        private const string HdrpAssetPath = AssetRoot + "/Silberhoehe_HDRPAsset.asset";
        private const string VolumeObjectName = "Silberhoehe_HDRP_GlobalVolume";
        private const string GrindLayerName = "Grind";

        private const string RepoOutputDir = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/silberhoehe-skatepark/output";
        private const string LocalBuildsRoot = "C:/Users/roese/Documents/Modding/MashBoxMapsProject/LocalMapBuilds";
        private const string InstallDir = "C:/Users/roese/Documents/BMX Streets/Maps/SilberhoeheSkatepark";

        // Crisp bright German autumn daylight matched to user_ref01..user_ref05:
        // Warm-neutral afternoon sun (22,000 lux) + soft shadowless cool-overcast sky fill (10,500 lux opposite sun)
        // + balanced HDRI overcast sky (EV 12.9) -> bright, natural illumination on BOTH North Schools & South HOTEL Hochhaus!
        private const float SunLux = 22000f;
        private const float SkyFillLux = 10500f;
        private const float SkyExposureEV = 12.9f;
        private const float AutoExposureMinEV = 6.5f;
        private const float AutoExposureMaxEV = 11.6f;
        private const float ExposureCompensation = 0.55f;
        private const float FixedExposureEV100 = 10.8f;
        private const float VolumePriority = 10000f;

        private const string SunBakedPrefKey = "Luuke42." + nameof(SilberhoeheHdrpMapBuilder) + ".SunFullyBaked";
        private static bool SunFullyBaked => EditorPrefs.GetBool(SunBakedPrefKey, false);

        [MenuItem("Tools/BMX Streets/Silberhoehe HDRP/1. Setup Silberhoehe Scene")]
        public static void SetupSilberhoeheScene()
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
            park.name = "SilberhoeheSkatepark_Root";
            park.transform.position = Vector3.zero;
            park.transform.rotation = Quaternion.identity;

            // Park & structural PBR materials (2048 px)
            Material matAsphalt = CreatePbrMaterial("Mat_Silberhoehe_Asphalt", "asphalt", new Vector2(1.2f, 1.2f), 0.0f, 0.16f, new Color(0.28f, 0.28f, 0.29f));
            Material matConcrete = CreatePbrMaterial("Mat_Silberhoehe_ConcreteWeathered", "concrete_weathered", new Vector2(1.0f, 1.0f), 0.0f, 0.22f, new Color(0.62f, 0.61f, 0.59f));
            Material matSteel = CreatePbrMaterial("Mat_Silberhoehe_GalvanizedSteel", "galvanized_steel_aaa", new Vector2(1.5f, 1.5f), 0.88f, 0.58f, new Color(0.66f, 0.68f, 0.70f));
            Material matPlaster = CreatePbrMaterial("Mat_Silberhoehe_WhitePlaster", "white_plaster", new Vector2(0.65f, 0.65f), 0.0f, 0.16f, new Color(0.84f, 0.83f, 0.80f));
            Material matBrick = CreatePbrMaterial("Mat_Silberhoehe_BrickPavers", "brick_pavers", new Vector2(0.85f, 0.85f), 0.0f, 0.22f, new Color(0.54f, 0.44f, 0.38f));
            Material matGrassAutumn = CreatePbrMaterial("Mat_Silberhoehe_GrassAutumn", "grass_autumn", new Vector2(0.85f, 0.85f), 0.0f, 0.12f, new Color(0.26f, 0.35f, 0.16f));

            Material matGreenPaint = CreatePbrMaterial("Mat_Silberhoehe_GreenRampPaint", "green_paint", new Vector2(1.0f, 1.0f), 0.0f, 0.28f, new Color(0.29f, 0.54f, 0.27f));
            Material matPaverBank = CreatePbrMaterial("Mat_Silberhoehe_PaverBank", "paver_bank", new Vector2(1.0f, 1.0f), 0.0f, 0.18f, new Color(0.54f, 0.53f, 0.51f));
            Material matDeckPavers = CreatePbrMaterial("Mat_Silberhoehe_DeckPavers", "deck_pavers", new Vector2(1.0f, 1.0f), 0.0f, 0.16f, new Color(0.58f, 0.57f, 0.55f));
            Material matSlabs = CreatePbrMaterial("Mat_Silberhoehe_ConcreteSlabs", "slabs", new Vector2(1.0f, 1.0f), 0.0f, 0.18f, new Color(0.65f, 0.64f, 0.62f));

            // DDR Plattenbau schools & WBS-70 Hochhaeuser 2K PBR facades
            Material matSchoolBlue = CreatePbrMaterial("Mat_Silberhoehe_SchoolBlueFacade", "school_blue_facade", new Vector2(1.0f, 1.0f), 0.0f, 0.44f, new Color(0.18f, 0.42f, 0.68f));
            Material matSchoolYellow = CreatePbrMaterial("Mat_Silberhoehe_SchoolYellowFacade", "school_yellow_facade", new Vector2(1.0f, 1.0f), 0.0f, 0.44f, new Color(0.86f, 0.67f, 0.19f));
            Material matSchoolYellowOrange = CreatePbrMaterial("Mat_Silberhoehe_SchoolYellowOrangeFacade", "school_yellow_orange_facade", new Vector2(1.0f, 1.0f), 0.0f, 0.44f, new Color(0.89f, 0.70f, 0.16f));
            Material matSchoolOrange = CreatePbrMaterial("Mat_Silberhoehe_SchoolOrangeFacade", "school_orange_facade", new Vector2(1.0f, 1.0f), 0.0f, 0.44f, new Color(0.84f, 0.41f, 0.16f));
            Material matPlattenbauWbs70 = CreatePbrMaterial("Mat_Silberhoehe_PlattenbauWbs70", "plattenbau_wbs70_facade", new Vector2(1.0f, 1.0f), 0.0f, 0.26f, new Color(0.61f, 0.58f, 0.54f));
            Material matPlattenbauBalcony = CreatePbrMaterial("Mat_Silberhoehe_PlattenbauBalcony", "plattenbau_balcony_facade", new Vector2(1.0f, 1.0f), 0.0f, 0.26f, new Color(0.60f, 0.58f, 0.54f));
            Material matPlattenbauTerracotta = CreatePbrMaterial("Mat_Silberhoehe_PlattenbauTerracotta", "plattenbau_terracotta_facade", new Vector2(1.0f, 1.0f), 0.0f, 0.26f, new Color(0.60f, 0.38f, 0.29f));
            Material matPlasterFacade = CreatePbrMaterial("Mat_Silberhoehe_PlasterFacade", "plaster_facade", new Vector2(1.0f, 1.0f), 0.0f, 0.20f, new Color(0.85f, 0.83f, 0.78f));
            Material matHallFacade = CreatePbrMaterial("Mat_Silberhoehe_HallFacade", "hall_facade", new Vector2(1.0f, 1.0f), 0.40f, 0.52f, new Color(0.77f, 0.79f, 0.80f));

            // Specialty props & AlphaClip materials
            Material matDarkRoof = CreateSimpleMaterial("Mat_Silberhoehe_BitumenRoof", new Color(0.24f, 0.25f, 0.26f), 0.0f, 0.18f);
            Material matSignBlue = CreateSimpleMaterial("Mat_Silberhoehe_SignBlue", new Color(0.12f, 0.42f, 0.78f), 0.0f, 0.45f);
            Material matPingPong = CreateSimpleMaterial("Mat_Silberhoehe_TableTennisTop", new Color(0.38f, 0.44f, 0.40f), 0.0f, 0.32f);
            Material matHoopOrange = CreateSimpleMaterial("Mat_Silberhoehe_BasketballRing", new Color(0.92f, 0.34f, 0.06f), 0.45f, 0.52f);
            Material matBackboard = CreateClampedAlbedoMaterial("Mat_Silberhoehe_BasketballBackboard", $"{TexDir}/basketball_backboard_albedo.png", 0.0f, 0.45f);
            Material matHotelSign = CreateAlphaClipCutoutMaterial("Mat_Silberhoehe_HotelSign", $"{TexDir}/hotel_sign_albedo.png", null, null, 0.38f, clamp: true, smoothnessMax: 0.35f);
            Material matFallenLeaves = CreateAlphaClipCutoutMaterial(
                "Mat_Silberhoehe_FallenLeaves",
                $"{TexDir}/fallen_leaves_albedo.png",
                $"{TexDir}/fallen_leaves_normal.png",
                $"{TexDir}/fallen_leaves_hdrp_maskmap.png",
                0.35f,
                clamp: false,
                smoothnessMax: 0.22f);

            int colliderCount = 0;
            foreach (MeshRenderer mr in park.GetComponentsInChildren<MeshRenderer>(true))
            {
                string n = mr.gameObject.name.ToLowerInvariant();
                bool isScenery = n.StartsWith("scenery_");
                bool skipCollider = false;

                if (n.Contains("hotel_sign"))
                {
                    mr.sharedMaterial = matHotelSign;
                    mr.shadowCastingMode = ShadowCastingMode.Off;
                    skipCollider = true;
                }
                else if (n.Contains("fallen_leaves"))
                {
                    mr.sharedMaterial = matFallenLeaves;
                    mr.shadowCastingMode = ShadowCastingMode.Off;
                    skipCollider = true;
                }
                else if (n.Contains("basketball_net"))
                {
                    mr.sharedMaterial = matSteel;
                    skipCollider = true;
                }
                else if (n.Contains("basketball_backboard")) mr.sharedMaterial = matBackboard;
                else if (n.Contains("basketball_hoop_ring")) mr.sharedMaterial = matHoopOrange;
                else if (n.Contains("pingpong_top")) mr.sharedMaterial = matPingPong;
                else if (n.Contains("roof")) mr.sharedMaterial = matDarkRoof;
                else if (n.Contains("green_paint")) mr.sharedMaterial = matGreenPaint;
                else if (n.Contains("paver_bank")) mr.sharedMaterial = matPaverBank;
                else if (n.Contains("brick_deck")) mr.sharedMaterial = matDeckPavers;
                else if (n.Contains("slabs")) mr.sharedMaterial = matSlabs;
                else if (n.Contains("metal") || n.Contains("railing") || n.Contains("flatbar") || n.Contains("fence") || n.StartsWith("coping_") || n.Contains("antenna") || n.Contains("fascia"))
                    mr.sharedMaterial = matSteel;
                else if (n.Contains("concrete_weathered") || n.Contains("palisade") || n.Contains("plinth") || n.Contains("parapet") || n.Contains("curb") || n.Contains("steps") || n.Contains("cheek") || n.Contains("hubba"))
                    mr.sharedMaterial = matConcrete;
                else if (n.Contains("school_yellow_orange")) mr.sharedMaterial = matSchoolYellowOrange;
                else if (n.Contains("school_orange")) mr.sharedMaterial = matSchoolOrange;
                else if (n.Contains("school_yellow")) mr.sharedMaterial = matSchoolYellow;
                else if (n.Contains("school_blue")) mr.sharedMaterial = matSchoolBlue;
                else if (n.Contains("plattenbau_balcony")) mr.sharedMaterial = matPlattenbauBalcony;
                else if (n.Contains("plattenbau_terracotta")) mr.sharedMaterial = matPlattenbauTerracotta;
                else if (n.Contains("plattenbau") || n.Contains("highrise_")) mr.sharedMaterial = matPlattenbauWbs70;
                else if (n.Contains("hall_facade")) mr.sharedMaterial = matHallFacade;
                else if (n.Contains("kinderschutzbund") || n.Contains("shed_white_base")) mr.sharedMaterial = matPlasterFacade;
                else if (n.Contains("sign_blue")) mr.sharedMaterial = matSignBlue;
                else if (n.Contains("sportsground")) mr.sharedMaterial = matBrick;
                else if (n.Contains("asphalt")) mr.sharedMaterial = matAsphalt;
                else if (n.Contains("grass") || n.Contains("berm") || n.Contains("lawn") || n.Contains("terrace")) mr.sharedMaterial = matGrassAutumn;
                else if (n.Contains("white_base")) mr.sharedMaterial = matPlaster;
                else mr.sharedMaterial = matConcrete;

                StaticEditorFlags staticFlags = (isScenery || skipCollider)
                    ? StaticEditorFlags.BatchingStatic
                    : (StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic);
                GameObjectUtility.SetStaticEditorFlags(mr.gameObject, staticFlags);

                if (!skipCollider && (!isScenery || n.Contains("grass") || n.Contains("berm") || n.Contains("lawn") || n.Contains("terrace")
                    || n.Contains("entry_ramp") || n.Contains("palisade") || n.Contains("curb") || n.Contains("corner_cap")
                    || n.Contains("brick") || n.Contains("fence") || n.Contains("walls") || n.Contains("roof")
                    || n.Contains("plinth") || n.Contains("parapet") || n.Contains("path") || n.Contains("basketball") || n.Contains("pingpong")))
                {
                    if (mr.gameObject.GetComponent<MeshCollider>() == null)
                    {
                        mr.gameObject.AddComponent<MeshCollider>();
                        colliderCount++;
                    }
                }
            }

            MapInfo info = ReadMapInfo();
            CreateParkReflectionProbe(scene, info.map_scale);
            CreateGrindColliders();

            // Spawn AAA Blender 5.3 autumn broadleaf trees + multi-branch broadleaf shrubs (ZERO spheres!)
            SpawnSilberhoeheAutumnFoliage(scene);

            // Subtle unique non-repeating Luuke42 stencil tag on the south concrete wall of the west pool transfer
            PlaceLuuke42GraffitiDecal(
                new Vector3(0.58f * info.map_scale, 0.50f * info.map_scale, 8.58f * info.map_scale),
                Quaternion.Euler(0f, 0f, 0f),
                1.10f * info.map_scale,
                0.46f * info.map_scale,
                0.72f
            );

            HashSet<Material> sceneMaterials = ExtractAndEnforceMaterials(scene);
            FixNormalMapsAndTextureSizes(sceneMaterials);

            Vector3 spawnOrigin = new Vector3(info.spawn_point.x, 3.0f, info.spawn_point.z);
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

            Debug.Log($"[SilberhoeheHdrpMapBuilder] Scene ready at {ScenePath} ({colliderCount} MeshColliders, AAA autumn trees + shrubs + Plattenbau).");
        }

        [MenuItem("Tools/BMX Streets/Silberhoehe HDRP/Build All (Setup + Bake + Validate + Export & Install)")]
        public static void BuildAll()
        {
            Directory.CreateDirectory(LocalBuildsRoot);
            Directory.CreateDirectory(RepoOutputDir);
            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");
            EditorPrefs.SetString("ModIo.ApiBase", "https://g-2835.modapi.io/v1");

            var report = new StringBuilder();
            report.AppendLine("=== SKATEPARK SILBERHOEHE HDRP BUILD REPORT ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");

            SetupSilberhoeheScene();
            if (!File.Exists(ScenePath))
                throw new InvalidOperationException("[SilberhoeheHdrpMapBuilder] BuildAll: scene was not created.");

            Debug.Log("[SilberhoeheHdrpMapBuilder] BuildAll: baking lighting (synchronous)...");
            bool baked = Lightmapping.Bake();
            Debug.Log($"[SilberhoeheHdrpMapBuilder] BuildAll: bake {(baked ? "finished" : "skipped/incomplete (continuing)")}.");
            report.AppendLine($"LightmappingBake: {(baked ? "OK" : "INCOMPLETE")}");

            EditorSceneManager.SaveOpenScenes();
            AssetDatabase.SaveAssets();

            RenderVerificationScreenshots(report);

            string heroSrc = Path.Combine(RepoOutputDir, "hdrp_silberhoehe_hero.png");
            if (File.Exists(heroSrc))
            {
                File.Copy(heroSrc, ThumbnailSrcPath, true);
                File.Copy(heroSrc, Path.Combine(RepoOutputDir, "Skatepark Silberhoehe.png"), true);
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

            string reportPath = Path.Combine(LocalBuildsRoot, "silberhoehe_build_report.txt");
            if (errCount > 0)
            {
                File.WriteAllText(reportPath, report.ToString(), Encoding.UTF8);
                throw new InvalidOperationException($"MapContentPackValidator failed with Errors={errCount}, Warnings={warnCount}. See {reportPath}");
            }

            BuildAndInstallMapBundle(report);

            AssetDatabase.SaveAssets();
            File.WriteAllText(reportPath, report.ToString(), Encoding.UTF8);
            Debug.Log($"[SilberhoeheHdrpMapBuilder] ===== ALL DONE! Report: {reportPath} =====");
        }

        // -----------------------------------------------------------------------------------------
        // Dedicated Silberhoehe Autumn Foliage Spawner (reuses SharedFoliage FBXs + adds autumn
        // branch materials inside Assets/SilberhoeheSkatepark/Materials/ so other maps stay untouched!)
        // -----------------------------------------------------------------------------------------

        [Serializable] private class AutumnTreePlacement { public float x; public float y; public float z; public float height = 12f; public float rot_y_deg; public string species = "autumn_olive"; }
        [Serializable] private class AutumnShrubPlacement { public float x; public float y; public float z; public float height = 1.2f; public float rot_y_deg; public string variant = "a"; public string tone = "olive"; }
        [Serializable] private class AutumnFoliageData { public AutumnTreePlacement[] trees = Array.Empty<AutumnTreePlacement>(); public AutumnShrubPlacement[] shrubs = Array.Empty<AutumnShrubPlacement>(); }

        private static void SpawnSilberhoeheAutumnFoliage(Scene scene)
        {
            if (!File.Exists(FoliagePlacementsPath))
            {
                Debug.LogWarning($"[SilberhoeheHdrpMapBuilder] Foliage placements not found at {FoliagePlacementsPath}");
                return;
            }

            // Ensure shared AAA Blender 5.3 tree FBX meshes & bark/normal/maskmap textures exist in Assets/SharedFoliage
            SharedFoliageSpawner.SyncSharedFoliageToAssets();

            // Configure local AAA Blender 5.3 shrub FBXs (preserving custom volumetric canopy split normals!)
            foreach (string fn in new[] { "silberhoehe_shrub_a.fbx", "silberhoehe_shrub_b.fbx" })
            {
                string fbxPath = $"{FoliageLocalDir}/{fn}";
                var mi = AssetImporter.GetAtPath(fbxPath) as ModelImporter;
                if (mi != null)
                {
                    mi.globalScale = 1.0f;
                    mi.isReadable = false;
                    mi.addCollider = false;
                    mi.importNormals = ModelImporterNormals.Import;
                    mi.importTangents = ModelImporterTangents.CalculateMikk;
                    mi.generateSecondaryUV = false;
                    mi.materialImportMode = ModelImporterMaterialImportMode.None;
                    mi.SaveAndReimport();
                }
            }

            // Build dedicated Silberhoehe autumn branch materials (never modifies SharedFoliage!)
            string shDir = SharedFoliageSpawner.UnityFoliageDir;
            string shMatDir = SharedFoliageSpawner.UnityMaterialsDir;

            Material matOakBark = AssetDatabase.LoadAssetAtPath<Material>($"{shMatDir}/Mat_AAA_Oak_Bark.mat");
            Material matBirchBark = AssetDatabase.LoadAssetAtPath<Material>($"{shMatDir}/Mat_AAA_Birch_Bark.mat");
            Material matPoplarBark = AssetDatabase.LoadAssetAtPath<Material>($"{shMatDir}/Mat_AAA_Poplar_Bark.mat");
            Material matSpruceBark = AssetDatabase.LoadAssetAtPath<Material>($"{shMatDir}/Mat_AAA_Spruce_Bark.mat");
            Material matSpruceBranch = AssetDatabase.LoadAssetAtPath<Material>($"{shMatDir}/Mat_AAA_Spruce_Branch.mat");

            Material matOliveBranch = CreateAutumnBranchMaterial("Mat_Silberhoehe_AutumnOlive_Branch", $"{TexDir}/autumn_olive_branch_albedo.png", $"{shDir}/oak_branch_normal.png", $"{shDir}/oak_branch_maskmap.png");
            Material matAmberBranch = CreateAutumnBranchMaterial("Mat_Silberhoehe_AutumnAmber_Branch", $"{TexDir}/autumn_amber_branch_albedo.png", $"{shDir}/oak_branch_normal.png", $"{shDir}/oak_branch_maskmap.png");
            Material matGoldBranch = CreateAutumnBranchMaterial("Mat_Silberhoehe_AutumnGold_Branch", $"{TexDir}/autumn_gold_branch_albedo.png", $"{shDir}/birch_branch_normal.png", $"{shDir}/birch_branch_maskmap.png");
            Material matRussetBranch = CreateAutumnBranchMaterial("Mat_Silberhoehe_AutumnRusset_Branch", $"{TexDir}/autumn_russet_branch_albedo.png", $"{shDir}/poplar_branch_normal.png", $"{shDir}/poplar_branch_maskmap.png");
            Material matShrubBranch = CreateAutumnBranchMaterial("Mat_Silberhoehe_AutumnShrub_Branch", $"{TexDir}/autumn_shrub_branch_albedo.png", $"{shDir}/oak_branch_normal.png", $"{shDir}/oak_branch_maskmap.png");

            GameObject pOakA = AssetDatabase.LoadAssetAtPath<GameObject>($"{shDir}/oak_broadleaf_a.fbx");
            GameObject pOakB = AssetDatabase.LoadAssetAtPath<GameObject>($"{shDir}/oak_broadleaf_b.fbx");
            GameObject pBirch = AssetDatabase.LoadAssetAtPath<GameObject>($"{shDir}/birch_a.fbx");
            GameObject pPoplarA = AssetDatabase.LoadAssetAtPath<GameObject>($"{shDir}/poplar_a.fbx");
            GameObject pPoplarB = AssetDatabase.LoadAssetAtPath<GameObject>($"{shDir}/poplar_b.fbx");
            GameObject pSpruceA = AssetDatabase.LoadAssetAtPath<GameObject>($"{shDir}/spruce_a.fbx");
            GameObject pSpruceB = AssetDatabase.LoadAssetAtPath<GameObject>($"{shDir}/spruce_b.fbx");
            GameObject pShrubA = AssetDatabase.LoadAssetAtPath<GameObject>($"{FoliageLocalDir}/silberhoehe_shrub_a.fbx");
            GameObject pShrubB = AssetDatabase.LoadAssetAtPath<GameObject>($"{FoliageLocalDir}/silberhoehe_shrub_b.fbx");

            var data = JsonUtility.FromJson<AutumnFoliageData>(File.ReadAllText(FoliagePlacementsPath));
            if (data == null) return;

            var treeParent = new GameObject("Silberhoehe_AutumnTrees");
            SceneManager.MoveGameObjectToScene(treeParent, scene);

            int tCount = 0;
            foreach (var p in data.trees)
            {
                uint h = StableHash(p.x, p.z, tCount);
                string sp = (p.species ?? "autumn_olive").ToLowerInvariant();
                GameObject pf;
                Material bMat, fMat;

                if (sp.Contains("spruce"))
                {
                    pf = (h % 2 == 0) ? pSpruceA : pSpruceB;
                    bMat = matSpruceBark;
                    fMat = matSpruceBranch;
                }
                else if (sp.Contains("gold") || sp.Contains("birch"))
                {
                    pf = (h % 3 == 0) ? pOakB : pBirch;
                    bMat = (pf == pBirch) ? matBirchBark : matOakBark;
                    fMat = matGoldBranch;
                }
                else if (sp.Contains("russet") || sp.Contains("poplar"))
                {
                    pf = (h % 2 == 0) ? pPoplarA : pPoplarB;
                    bMat = matPoplarBark;
                    fMat = matRussetBranch;
                }
                else if (sp.Contains("amber"))
                {
                    pf = (h % 2 == 0) ? pOakA : pOakB;
                    bMat = matOakBark;
                    fMat = matAmberBranch;
                }
                else
                {
                    pf = (h % 2 == 0) ? pOakA : pOakB;
                    bMat = matOakBark;
                    fMat = matOliveBranch;
                }

                if (pf == null) continue;
                GameObject inst = PrefabUtility.InstantiatePrefab(pf, scene) as GameObject ?? UnityEngine.Object.Instantiate(pf);
                inst.name = $"AutumnTree_{sp}_{tCount:000}";
                inst.transform.SetParent(treeParent.transform, false);

                float th = Mathf.Max(3.0f, p.height);
                float jXZ = 0.92f + ((h >> 8) % 100) * 0.0016f;
                float jY = 0.96f + ((h >> 16) % 100) * 0.0009f;
                float lx = -1.8f + ((h >> 20) % 100) * 0.036f;
                float lz = -1.8f + ((h >> 24) % 100) * 0.036f;

                inst.transform.position = new Vector3(p.x, p.y, p.z);
                inst.transform.rotation = Quaternion.Euler(lx, p.rot_y_deg, lz);
                inst.transform.localScale = new Vector3(th * jXZ, th * jY, th * jXZ);

                foreach (MeshRenderer mr in inst.GetComponentsInChildren<MeshRenderer>(true))
                {
                    mr.sharedMaterial = mr.gameObject.name.ToLowerInvariant().Contains("bark") ? bMat : fMat;
                    mr.shadowCastingMode = ShadowCastingMode.On;
                    mr.receiveShadows = true;
                    GameObjectUtility.SetStaticEditorFlags(mr.gameObject, StaticEditorFlags.BatchingStatic);
                }
                tCount++;
            }

            var shrubParent = new GameObject("Silberhoehe_AutumnShrubs");
            SceneManager.MoveGameObjectToScene(shrubParent, scene);

            int sCount = 0;
            foreach (var sh in data.shrubs)
            {
                GameObject pf = (sh.variant == "b" && pShrubB != null) ? pShrubB : pShrubA;
                if (pf == null) continue;
                GameObject inst = PrefabUtility.InstantiatePrefab(pf, scene) as GameObject ?? UnityEngine.Object.Instantiate(pf);
                inst.name = $"AutumnShrub_{sCount:000}";
                inst.transform.SetParent(shrubParent.transform, false);

                uint h = StableHash(sh.x, sh.z, 9000 + sCount);
                float shH = Mathf.Max(0.6f, sh.height);
                float jXZ = 0.92f + ((h >> 8) % 100) * 0.0020f;
                inst.transform.position = new Vector3(sh.x, sh.y, sh.z);
                inst.transform.rotation = Quaternion.Euler(0f, sh.rot_y_deg, 0f);
                inst.transform.localScale = new Vector3(shH * jXZ, shH, shH * jXZ);

                string tone = (sh.tone ?? "olive").ToLowerInvariant();
                Material fMat = tone == "amber" ? matAmberBranch : (tone == "gold" ? matGoldBranch : matShrubBranch);
                foreach (MeshRenderer mr in inst.GetComponentsInChildren<MeshRenderer>(true))
                {
                    mr.sharedMaterial = mr.gameObject.name.ToLowerInvariant().Contains("bark") ? matOakBark : fMat;
                    mr.shadowCastingMode = ShadowCastingMode.On;
                    mr.receiveShadows = true;
                    GameObjectUtility.SetStaticEditorFlags(mr.gameObject, StaticEditorFlags.BatchingStatic);
                }
                sCount++;
            }

            Debug.Log($"[SilberhoeheHdrpMapBuilder] Spawned {tCount} AAA autumn trees + {sCount} AAA Blender broadleaf shrubs.");
        }

        private static Material CreateAutumnBranchMaterial(string matName, string albedoPath, string normalPath, string maskPath)
        {
            SharedFoliageSpawner.ConfigureBranchAlbedoImport(albedoPath);
            string matPath = $"{MaterialsFolder}/{matName}.mat";
            AssetDatabase.DeleteAsset(matPath);
            Material mat = new Material(FindLitShader());
            mat.name = matName;
            AssetDatabase.CreateAsset(mat, matPath);
            ShaderEnforcer.EnforceLitBasicAlphaClipShader(mat);

            Texture2D alb = AssetDatabase.LoadAssetAtPath<Texture2D>(albedoPath);
            Texture2D nrm = AssetDatabase.LoadAssetAtPath<Texture2D>(normalPath);
            Texture2D msk = AssetDatabase.LoadAssetAtPath<Texture2D>(maskPath);

            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", Color.white);
            if (alb != null && mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", alb);
            if (nrm != null && mat.HasProperty("_NormalMap")) mat.SetTexture("_NormalMap", nrm);
            if (msk != null && mat.HasProperty("_MaskMap")) mat.SetTexture("_MaskMap", msk);

            if (mat.HasProperty("_MetallicRemapMin")) mat.SetFloat("_MetallicRemapMin", 0.0f);
            if (mat.HasProperty("_MetallicRemapMax")) mat.SetFloat("_MetallicRemapMax", 0.0f);
            if (mat.HasProperty("_SmoothnessRemapMin")) mat.SetFloat("_SmoothnessRemapMin", 0.06f);
            if (mat.HasProperty("_SmoothnessRemapMax")) mat.SetFloat("_SmoothnessRemapMax", 0.16f);
            if (mat.HasProperty("_AORemapMin")) mat.SetFloat("_AORemapMin", 0.30f);
            if (mat.HasProperty("_AORemapMax")) mat.SetFloat("_AORemapMax", 1.0f);
            if (mat.HasProperty("_NormalStrength")) mat.SetFloat("_NormalStrength", 0.70f);
            if (mat.HasProperty("_Saturation")) mat.SetFloat("_Saturation", 1.06f);
            if (mat.HasProperty("_Contrast")) mat.SetFloat("_Contrast", 1.02f);
            if (mat.HasProperty("_Darken")) mat.SetFloat("_Darken", 0.0f);
            if (mat.HasProperty("_WhiteBoost")) mat.SetFloat("_WhiteBoost", 0.0f);

            if (mat.HasProperty("_AlphaCutoffEnable")) mat.SetFloat("_AlphaCutoffEnable", 1.0f);
            if (mat.HasProperty("_AlphaClipThreshold")) mat.SetFloat("_AlphaClipThreshold", 0.36f);
            if (mat.HasProperty("_AlphaClipThresholdShadow")) mat.SetFloat("_AlphaClipThresholdShadow", 0.40f);
            if (mat.HasProperty("_DoubleSidedEnable")) mat.SetFloat("_DoubleSidedEnable", 1.0f);
            if (mat.HasProperty("_CullMode")) mat.SetFloat("_CullMode", 0.0f);
            if (mat.HasProperty("_CullModeForward")) mat.SetFloat("_CullModeForward", 0.0f);
            if (mat.HasProperty("_DoubleSidedNormalMode")) mat.SetFloat("_DoubleSidedNormalMode", 2.0f);
            if (mat.HasProperty("_TransmissionEnable")) mat.SetFloat("_TransmissionEnable", 0.0f);
            if (mat.HasProperty("_EmissiveIntensity")) mat.SetFloat("_EmissiveIntensity", 0.0f);
            if (mat.HasProperty("_EmissiveColor")) mat.SetColor("_EmissiveColor", Color.black);

            mat.doubleSidedGI = true;
            mat.enableInstancing = true;
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static uint StableHash(float x, float z, int idx)
        {
            unchecked
            {
                uint h = (uint)idx * 2654435761u;
                h ^= (uint)Mathf.RoundToInt(x * 13.7f) * 2246822519u;
                h ^= (uint)Mathf.RoundToInt(z * 17.3f) * 3266489917u;
                h ^= h >> 15;
                h *= 2246822519u;
                h ^= h >> 13;
                return h;
            }
        }

        private static void SyncOutputFromRepo()
        {
            if (!Directory.Exists(RepoOutputDir)) return;
            string destOut = Path.GetFullPath(OutputDir);
            string destTex = Path.Combine(destOut, "textures");
            string destFol = Path.Combine(destOut, "foliage");
            Directory.CreateDirectory(destOut);
            Directory.CreateDirectory(destTex);
            Directory.CreateDirectory(destFol);

            foreach (string file in Directory.GetFiles(RepoOutputDir))
            {
                string name = Path.GetFileName(file);
                if (name.EndsWith("_orig_backup.obj", StringComparison.OrdinalIgnoreCase)) continue;
                if (name.StartsWith("hdrp_", StringComparison.OrdinalIgnoreCase)) continue;
                if (name.EndsWith(".obj", StringComparison.OrdinalIgnoreCase)
                    || name.EndsWith(".glb", StringComparison.OrdinalIgnoreCase)
                    || name.Equals("grind_splines.json", StringComparison.OrdinalIgnoreCase)
                    || name.Equals("foliage_placements.json", StringComparison.OrdinalIgnoreCase)
                    || name.Equals("Skatepark Silberhoehe.png", StringComparison.OrdinalIgnoreCase))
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

            string srcFol = Path.Combine(RepoOutputDir, "foliage");
            if (Directory.Exists(srcFol))
            {
                foreach (string file in Directory.GetFiles(srcFol, "*.fbx"))
                    File.Copy(file, Path.Combine(destFol, Path.GetFileName(file)), true);
            }

            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            Debug.Log($"[SilberhoeheHdrpMapBuilder] Synced repo output -> {OutputDir}");
        }

        // -----------------------------------------------------------------------------------------
        // 6 Targeted HDRP Verification Renders (Direct side-by-side match to user_ref01..user_ref05)
        // -----------------------------------------------------------------------------------------

        private static void RenderVerificationScreenshots(StringBuilder report)
        {
            float s = ReadMapInfo().map_scale;

            // 1. Hero 3/4 view (also used as Skatepark Silberhoehe.png map cover!)
            string heroPath = Path.Combine(RepoOutputDir, "hdrp_silberhoehe_hero.png");
            RenderPreviewScreenshot(
                heroPath,
                new Vector3(16.5f * s, 8.2f * s, -22.5f * s),
                new Vector3(-1.0f * s, 1.4f * s, 4.0f * s),
                56f, 1920, 1080, 900f);

            // 2. High aerial overview (full sunken perimeter, raised south terrace, schools, Hochhaeuser & autumn canopy)
            string overviewPath = Path.Combine(RepoOutputDir, "hdrp_silberhoehe_overview.png");
            RenderPreviewScreenshot(
                overviewPath,
                new Vector3(36f * s, 36f * s, -48f * s),
                new Vector3(0f, 1.0f * s, 0f),
                56f, 1920, 1080, 900f);

            // 3. Photo-match to user_ref03 & user_ref05: from spine looking SOUTH across green quarter,
            //    twin interlocking grey paver flank banks, south vertical-picket railing, basketball hoop,
            //    ping-pong table, autumn amber/olive trees & WBS-70 Hochhaeuser with forward L->R HOTEL sign!
            string photoPath = Path.Combine(RepoOutputDir, "hdrp_silberhoehe_photo_match.png");
            RenderPreviewScreenshot(
                photoPath,
                new Vector3(4.8f * s, 1.85f * s, -0.5f * s),
                new Vector3(4.8f * s, 6.4f * s, -32.0f * s),
                58f, 1920, 1080, 900f);

            // 4. Sunken edge match to user_ref04 & user_ref02: low view along the south-west paver bank,
            //    flush top deck, zero drop-off, Betonpalisaden curb, autumn grass berm & footpaths!
            string sunkenPath = Path.Combine(RepoOutputDir, "hdrp_silberhoehe_sunken_edge.png");
            RenderPreviewScreenshot(
                sunkenPath,
                new Vector3(0.5f * s, 1.75f * s, -9.2f * s),
                new Vector3(-3.2f * s, 1.45f * s, -18.5f * s),
                58f, 1920, 1080, 900f);

            // 5. School & subbox match to user_ref01 & user_ref02: low skater-POV looking NORTH across
            //    the spine, hubba, green hip & curved-corner subbox railing towards BOTH the yellow-orange
            //    and blue-yellow Plattenbau schools + NW cobbled entry + palisade broadleaf shrubs!
            string schoolPath = Path.Combine(RepoOutputDir, "hdrp_silberhoehe_school_hochhaus.png");
            RenderPreviewScreenshot(
                schoolPath,
                new Vector3(3.5f * s, 1.35f * s, -7.8f * s),
                new Vector3(0.5f * s, 4.0f * s, 48.0f * s),
                58f, 1920, 1080, 900f);

            // 6. Close-up inspecting AAA Blender autumn trees, multi-branch shrubs, concrete palisades,
            //    non-tiled green epoxy ramps, 24-seg coping & interlocking paver bank relief!
            string treesPath = Path.Combine(RepoOutputDir, "hdrp_silberhoehe_trees_closeup.png");
            RenderPreviewScreenshot(
                treesPath,
                new Vector3(-1.5f * s, 1.55f * s, 5.8f * s),
                new Vector3(-5.2f * s, 2.2f * s, 16.5f * s),
                56f, 1920, 1080, 900f);

            report.AppendLine($"PreviewHero: {heroPath}");
            report.AppendLine($"PreviewOverview: {overviewPath}");
            report.AppendLine($"PreviewPhotoMatch: {photoPath}");
            report.AppendLine($"PreviewSunkenEdge: {sunkenPath}");
            report.AppendLine($"PreviewSchoolHochhaus: {schoolPath}");
            report.AppendLine($"PreviewTreesCloseup: {treesPath}");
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
            Debug.Log($"[SilberhoeheHdrpMapBuilder] Rendered {filename}");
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

            var tempRoot = Path.Combine(Path.GetTempPath(), "MashBoxSDK", "MapBuild", "silberhoehe_skatepark", EditorUserBuildSettings.activeBuildTarget.ToString());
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

            Directory.CreateDirectory(InstallDir);
            string instBundle = Path.Combine(InstallDir, BundleName + ".bundle");
            string instManifest = Path.Combine(InstallDir, BundleName + ".manifest");
            string instPng = Path.Combine(InstallDir, BundleName + ".png");

            File.Copy(builtBundle, instBundle, true);
            if (File.Exists(builtManifest)) File.Copy(builtManifest, instManifest, true);
            if (File.Exists(ThumbnailSrcPath)) File.Copy(ThumbnailSrcPath, instPng, true);

            long bundleSize = new FileInfo(instBundle).Length;
            if (Directory.Exists(tempRoot)) Directory.Delete(tempRoot, true);

            Debug.Log($"[BUILD+INSTALL][OK][{MapDisplayName}] {instBundle} ({bundleSize} bytes)");
            report.AppendLine($"InstalledBundle: {instBundle} ({bundleSize} bytes)");
        }

        [Serializable] private class GrindSpline { public string id = ""; public string type = ""; public float[] p0 = Array.Empty<float>(); public float[] p1 = Array.Empty<float>(); }
        [Serializable] private class GrindSplineFile { public GrindSpline[] grind_splines = Array.Empty<GrindSpline>(); }
        [Serializable] private class SpawnInfo { public float x = 0f; public float y = 0f; public float z = 0f; public float yaw_deg = 0f; }
        [Serializable] private class MapInfo { public float map_scale = 1.35f; public SpawnInfo spawn_point = new SpawnInfo(); }

        private static MapInfo ReadMapInfo()
        {
            if (!File.Exists(GrindSplinesPath)) return new MapInfo();
            MapInfo info = JsonUtility.FromJson<MapInfo>(File.ReadAllText(GrindSplinesPath)) ?? new MapInfo();
            if (info.map_scale <= 0f) info.map_scale = 1.35f;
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
            pm.dynamicFriction = 0.05f;
            pm.staticFriction = 0.05f;
            pm.bounciness = 0.0f;
            pm.frictionCombine = PhysicMaterialCombine.Minimum;
            pm.bounceCombine = PhysicMaterialCombine.Minimum;
            EditorUtility.SetDirty(pm);
            return pm;
        }

        public static void CreateGrindColliders()
        {
            if (!File.Exists(GrindSplinesPath)) return;
            GameObject old = GameObject.Find("Silberhoehe_GrindEdges");
            if (old != null) UnityEngine.Object.DestroyImmediate(old);

            var data = JsonUtility.FromJson<GrindSplineFile>(File.ReadAllText(GrindSplinesPath));
            var root = new GameObject("Silberhoehe_GrindEdges");
            PhysicMaterial grindMat = GetOrCreateGrindPhysicMaterial();
            int layer = LayerMask.NameToLayer(GrindLayerName);
            if (layer < 0) layer = LayerMask.NameToLayer("Grindable");

            int count = 0, splineCompCount = 0;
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
                cap.direction = 1;
                cap.radius = radius;
                cap.height = len + 2f * radius;
                cap.sharedMaterial = grindMat;

                if (TryAttachGrindSplineComponent(go, a, b)) splineCompCount++;
                count++;
            }
            Debug.Log($"[SilberhoeheHdrpMapBuilder] Created {count} grind edge colliders ({splineCompCount} with spline components).");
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
            Type splineContainerType = FindType("UnityEngine.Splines.SplineContainer");
            Type bezierKnotType = FindType("UnityEngine.Splines.BezierKnot");
            Type float3Type = FindType("Unity.Mathematics.float3");
            if (splineContainerType != null && bezierKnotType != null && float3Type != null)
            {
                try
                {
                    Component container = go.AddComponent(splineContainerType);
                    object spline = splineContainerType.GetProperty("Spline")?.GetValue(container);
                    if (spline != null)
                    {
                        Vector3 la = go.transform.InverseTransformPoint(worldA);
                        Vector3 lb = go.transform.InverseTransformPoint(worldB);
                        object ka = Activator.CreateInstance(bezierKnotType, Activator.CreateInstance(float3Type, la.x, la.y, la.z));
                        object kb = Activator.CreateInstance(bezierKnotType, Activator.CreateInstance(float3Type, lb.x, lb.y, lb.z));
                        MethodInfo addKnot = spline.GetType().GetMethod("Add", new[] { bezierKnotType });
                        if (addKnot != null) { addKnot.Invoke(spline, new[] { ka }); addKnot.Invoke(spline, new[] { kb }); return true; }
                    }
                }
                catch { }
            }
            Type dtComputer = FindType("Dreamteck.Splines.SplineComputer");
            Type dtPoint = FindType("Dreamteck.Splines.SplinePoint");
            if (dtComputer != null && dtPoint != null)
            {
                try
                {
                    Component comp = go.AddComponent(dtComputer);
                    Array pts = Array.CreateInstance(dtPoint, 2);
                    pts.SetValue(Activator.CreateInstance(dtPoint, worldA), 0);
                    pts.SetValue(Activator.CreateInstance(dtPoint, worldB), 1);
                    MethodInfo setPts = dtComputer.GetMethod("SetPoints", new[] { pts.GetType(), typeof(int) })
                        ?? dtComputer.GetMethod("SetPoints", new[] { pts.GetType() });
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

        private static void ConfigureSun()
        {
            Light sun = null;
            foreach (Light l in UnityEngine.Object.FindObjectsOfType<Light>())
                if (l.type == LightType.Directional && l.name != "OvercastSkyFill_Directional") { sun = l; break; }
            if (sun == null)
            {
                sun = new GameObject("Directional Light").AddComponent<Light>();
                sun.type = LightType.Directional;
            }
            sun.lightmapBakeType = SunFullyBaked ? LightmapBakeType.Baked : LightmapBakeType.Mixed;
            // Crisp autumn daylight from South-West shining NE-Down (illuminates north schools, park ramps, slabs & trees)
            sun.transform.rotation = Quaternion.LookRotation(new Vector3(0.48f, -0.62f, 0.62f).normalized, Vector3.up);
            sun.color = new Color(1.0f, 0.97f, 0.92f);
            sun.shadows = LightShadows.Soft;
            sun.intensity = SunLux;
            ApplyHdLightIntensity(sun, SunLux);
            EditorUtility.SetDirty(sun);

            // Soft shadowless cool-overcast sky bounce fill opposite the sun (illuminates north-facing South HOTEL Hochhaus,
            // basketball backboard, south green quarter, Betonpalisaden & tree shadow sides — ZERO double shadows!)
            GameObject oldFill = GameObject.Find("OvercastSkyFill_Directional");
            if (oldFill != null) UnityEngine.Object.DestroyImmediate(oldFill);
            Light skyFill = new GameObject("OvercastSkyFill_Directional").AddComponent<Light>();
            skyFill.type = LightType.Directional;
            skyFill.lightmapBakeType = LightmapBakeType.Realtime;
            skyFill.transform.rotation = Quaternion.LookRotation(new Vector3(-0.44f, -0.54f, -0.72f).normalized, Vector3.up);
            skyFill.color = new Color(0.88f, 0.93f, 1.0f);
            skyFill.shadows = LightShadows.None;
            skyFill.intensity = SkyFillLux;
            ApplyHdLightIntensity(skyFill, SkyFillLux);
            EditorUtility.SetDirty(skyFill);
        }

        private static void ApplyHdLightIntensity(Light light, float lux)
        {
            Type hdLightType = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalLightData");
            if (hdLightType == null) return;
            Component hdLight = light.GetComponent(hdLightType);
            if (hdLight == null) hdLight = light.gameObject.AddComponent(hdLightType);
            Type lightUnitType = FindType("UnityEngine.Rendering.HighDefinition.LightUnit");
            MethodInfo setIntensityWithUnit = lightUnitType != null
                ? hdLightType.GetMethod("SetIntensity", new[] { typeof(float), lightUnitType })
                : null;
            if (setIntensityWithUnit != null && lightUnitType != null)
                setIntensityWithUnit.Invoke(hdLight, new object[] { lux, Enum.Parse(lightUnitType, "Lux") });
            else
            {
                MethodInfo setIntensity = hdLightType.GetMethod("SetIntensity", new[] { typeof(float) });
                if (setIntensity != null) setIntensity.Invoke(hdLight, new object[] { lux });
                else hdLightType.GetProperty("intensity")?.SetValue(hdLight, lux);
            }
            EditorUtility.SetDirty(hdLight);
        }

        private static void ConfigureLightingSettings()
        {
            string settingsPath = AssetRoot + "/Silberhoehe_LightingSettings.lighting";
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
            var go = new GameObject("Silberhoehe_ReflectionProbe");
            SceneManager.MoveGameObjectToScene(go, scene);
            go.transform.position = new Vector3(0f, 3.2f, 0f);
            var rp = go.AddComponent<ReflectionProbe>();
            rp.mode = ReflectionProbeMode.Baked;
            rp.refreshMode = ReflectionProbeRefreshMode.ViaScripting;
            rp.boxProjection = true;
            rp.size = new Vector3(36f * s, 16f, 44f * s);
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

                string profilePath = AssetRoot + "/Silberhoehe_HDRP_Profile.asset";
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
                    SetVolumeParam(fog, "meanFreePath", 750.0f);
                    SetVolumeParam(fog, "baseHeight", 0.0f);
                    SetVolumeParam(fog, "maximumHeight", 65.0f);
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
                    SetVolumeParam(ca, "contrast", 6.0f);
                    SetVolumeParam(ca, "saturation", 4.0f);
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
                if (vignetteType != null)
                {
                    object vg = AddOverride(vignetteType);
                    SetVolumeParam(vg, "intensity", 0.0f);
                }
                Type tonemappingType = FindType("UnityEngine.Rendering.HighDefinition.Tonemapping");
                if (tonemappingType != null)
                {
                    object tm = AddOverride(tonemappingType);
                    SetVolumeParam(tm, "mode", "ACES");
                }
                Type indirectType = FindType("UnityEngine.Rendering.HighDefinition.IndirectLightingController");
                if (indirectType != null)
                {
                    object il = AddOverride(indirectType);
                    SetVolumeParam(il, "indirectDiffuseLightingMultiplier", 1.25f);
                    SetVolumeParam(il, "reflectionLightingMultiplier", 1.05f);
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
                Debug.LogWarning($"[SilberhoeheHdrpMapBuilder] HDRP Volume warning: {ex.Message}");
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

        private static Material CreateClampedAlbedoMaterial(string name, string texPath, float metallic, float smoothness)
        {
            var ti = AssetImporter.GetAtPath(texPath) as TextureImporter;
            if (ti != null)
            {
                ti.textureType = TextureImporterType.Default;
                ti.sRGBTexture = true;
                ti.mipmapEnabled = true;
                ti.filterMode = FilterMode.Trilinear;
                ti.anisoLevel = 8;
                ti.wrapMode = TextureWrapMode.Clamp;
                ti.maxTextureSize = 2048;
                ti.textureCompression = TextureImporterCompression.CompressedHQ;
                ti.SaveAndReimport();
            }
            Material mat = CreateSimpleMaterial(name, Color.white, metallic, smoothness);
            Texture2D tex = AssetDatabase.LoadAssetAtPath<Texture2D>(texPath);
            if (tex != null)
            {
                if (mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", tex);
                if (mat.HasProperty("_BaseMap")) mat.SetTexture("_BaseMap", tex);
                if (mat.HasProperty("_MainTex")) mat.SetTexture("_MainTex", tex);
            }
            ValidateHdrpMaterial(mat);
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static Material CreateAlphaClipCutoutMaterial(string name, string albedoPath, string normalPath, string maskPath, float cutoff, bool clamp, float smoothnessMax)
        {
            var ti = AssetImporter.GetAtPath(albedoPath) as TextureImporter;
            if (ti != null)
            {
                ti.textureType = TextureImporterType.Default;
                ti.sRGBTexture = true;
                ti.alphaIsTransparency = true;
                ti.mipmapEnabled = true;
                ti.mipMapsPreserveCoverage = true;
                ti.alphaTestReferenceValue = cutoff;
                ti.filterMode = FilterMode.Trilinear;
                ti.anisoLevel = 16;
                ti.wrapMode = clamp ? TextureWrapMode.Clamp : TextureWrapMode.Repeat;
                ti.maxTextureSize = 2048;
                ti.textureCompression = TextureImporterCompression.CompressedHQ;
                ti.SaveAndReimport();
            }
            if (!string.IsNullOrEmpty(normalPath)) ConfigureTextureImport(normalPath, true, false);
            if (!string.IsNullOrEmpty(maskPath)) ConfigureTextureImport(maskPath, false, false);

            string matPath = $"{MaterialsFolder}/{name}.mat";
            AssetDatabase.DeleteAsset(matPath);
            var mat = new Material(FindLitShader());
            mat.name = name;
            AssetDatabase.CreateAsset(mat, matPath);
            ShaderEnforcer.EnforceLitBasicAlphaClipShader(mat);

            Texture2D alb = AssetDatabase.LoadAssetAtPath<Texture2D>(albedoPath);
            Texture2D nrm = string.IsNullOrEmpty(normalPath) ? null : AssetDatabase.LoadAssetAtPath<Texture2D>(normalPath);
            Texture2D msk = string.IsNullOrEmpty(maskPath) ? null : AssetDatabase.LoadAssetAtPath<Texture2D>(maskPath);

            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", Color.white);
            if (alb != null && mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", alb);
            if (nrm != null && mat.HasProperty("_NormalMap")) mat.SetTexture("_NormalMap", nrm);
            if (msk != null && mat.HasProperty("_MaskMap")) mat.SetTexture("_MaskMap", msk);

            if (mat.HasProperty("_MetallicRemapMin")) mat.SetFloat("_MetallicRemapMin", 0.0f);
            if (mat.HasProperty("_MetallicRemapMax")) mat.SetFloat("_MetallicRemapMax", 0.0f);
            if (mat.HasProperty("_SmoothnessRemapMin")) mat.SetFloat("_SmoothnessRemapMin", 0.05f);
            if (mat.HasProperty("_SmoothnessRemapMax")) mat.SetFloat("_SmoothnessRemapMax", smoothnessMax);
            if (mat.HasProperty("_AlphaCutoffEnable")) mat.SetFloat("_AlphaCutoffEnable", 1.0f);
            if (mat.HasProperty("_AlphaClipThreshold")) mat.SetFloat("_AlphaClipThreshold", cutoff);
            if (mat.HasProperty("_AlphaClipThresholdShadow")) mat.SetFloat("_AlphaClipThresholdShadow", cutoff);
            if (mat.HasProperty("_DoubleSidedEnable")) mat.SetFloat("_DoubleSidedEnable", 1.0f);
            if (mat.HasProperty("_CullMode")) mat.SetFloat("_CullMode", 0.0f);
            if (mat.HasProperty("_CullModeForward")) mat.SetFloat("_CullModeForward", 0.0f);
            if (mat.HasProperty("_TransmissionEnable")) mat.SetFloat("_TransmissionEnable", 0.0f);
            EditorUtility.SetDirty(mat);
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
