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

namespace Luuke42.OchtersumSkatepark.Editor
{
    /// <summary>
    /// End-to-end Unity 2022.3.62f2 HDRP + MashBox SDK builder for
    /// Skatepark Ochtersum (Hildesheim, the old wooden park).
    ///
    /// Automatically syncs repo output/, wires tileable PBR materials (wood, wood_dark, wood_grey,
    /// wood_white, wood_slats, pavers, mowed turf stripes, gravel shoulders, Landstrasse markings,
    /// signs, cars, + shared Bockenem PBR textures), enforces MashBox SDK shaders (MG_Lit_Basic /
    /// MG_Lit_Basic_AlphaClip), sets up grounded [MashBox] Spawn Location, bakes lighting +
    /// ReflectionProbe, validates with MapContentPackValidator, renders HDRP verification PNGs,
    /// builds a ChunkBasedCompression AssetBundle, and installs directly to:
    ///   Documents\BMX Streets\Maps\OchtersumSkatepark\skatepark ochtersum.{bundle,manifest,png}
    /// </summary>
    public static class OchtersumMapBuilder
    {
        private const string MapDisplayName = "Skatepark Ochtersum";
        private const string BundleName = "skatepark ochtersum";
        private const string AssetRoot = "Assets/OchtersumSkatepark";
        private const string ScenePath = AssetRoot + "/SkateparkOchtersum.unity";
        private const string OutputDir = AssetRoot + "/output";
        private const string MeshPath = OutputDir + "/ochtersum_skatepark.obj";
        private const string TexDir = OutputDir + "/textures";
        private const string SharedTexDir = "Assets/BockenemSkatepark/output/textures";
        private static string SkyboxTexPath => ResolveTexPath(TexDir + "/bockenem_skybox.png");
        private const string ThumbnailSrcPath = OutputDir + "/Skatepark Ochtersum.png";
        private const string GrindSplinesPath = OutputDir + "/grind_splines.json";
        private const string GrindPhysicMaterialPath = AssetRoot + "/BMX_GrindMetal.physicMaterial";
        private const string MaterialsFolder = AssetRoot + "/Materials";
        private const string MapPackFolder = "Assets/Content/Map Pack Data";
        private const string SpawnPrefabPath = "Packages/com.mg.mashbox.sdk/Runtime/Maps/[MashBox] Spawn Location.prefab";
        private const string HdrpAssetPath = AssetRoot + "/Ochtersum_HDRPAsset.asset";
        private const string VolumeObjectName = "Ochtersum_HDRP_GlobalVolume";
        private const string GrindLayerName = "Grind";

        private const string RepoOutputDir = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/ochtersum-skatepark/output";
        private const string LocalBuildsRoot = "C:/Users/roese/Documents/Modding/MashBoxMapsProject/LocalMapBuilds";
        private const string InstallDir = "C:/Users/roese/Documents/BMX Streets/Maps/OchtersumSkatepark";

        // Balanced HDRP daylight scale compatible with BMX Streets' TOD/lighting system
        private const float SunLux = 25000f;
        private const float SkyExposureEV = 12.8f;
        private const float AutoExposureMinEV = 6.5f;
        private const float AutoExposureMaxEV = 11.8f;
        private const float ExposureCompensation = 0.6f;
        private const float FixedExposureEV100 = 10.8f;
        private const float VolumePriority = 10000f;

        private const string SunBakedPrefKey = "Luuke42." + nameof(OchtersumMapBuilder) + ".SunFullyBaked";
        private static bool SunFullyBaked => EditorPrefs.GetBool(SunBakedPrefKey, false);

        [MenuItem("Tools/BMX Streets/Ochtersum/1. Setup Ochtersum Scene")]
        public static void SetupOchtersumScene()
        {
            SyncOutputFromRepo();
            EnsureLinearAndHdrp();
            EnsureFolderExists("Assets/Content");
            EnsureFolderExists(MapPackFolder);
            EnsureFolderExists(AssetRoot);
            EnsureFolderExists(MaterialsFolder);

            if (!File.Exists(MeshPath))
                throw new FileNotFoundException($"Expected OBJ at {MeshPath}. Run generate_park.py first.");

            // Import OBJ at 1:1 meter scale with readable mesh & auto-generated Lightmap UVs (UV2)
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
            park.name = "OchtersumSkatepark_Root";
            park.transform.position = Vector3.zero;
            park.transform.rotation = Quaternion.identity;

            // Shared PBR materials (resolved from BockenemSkatepark/output/textures if absent locally)
            Material matAsphalt = CreatePbrMaterial("Mat_Ochtersum_Asphalt", "asphalt", new Vector2(1.2f, 1.2f), 0.0f, 0.16f, new Color(0.28f, 0.28f, 0.29f));
            Material matConcrete = CreatePbrMaterial("Mat_Ochtersum_Concrete", "concrete", new Vector2(1.1f, 1.1f), 0.0f, 0.28f, new Color(0.72f, 0.72f, 0.70f));
            Material matSteel = CreatePbrMaterial("Mat_Ochtersum_GalvanizedSteel", "galvanized_steel", new Vector2(1.5f, 1.5f), 0.85f, 0.58f, new Color(0.62f, 0.64f, 0.66f));
            Material matRoof = CreatePbrMaterial("Mat_Ochtersum_RoofTile", "roof_tiles", new Vector2(0.65f, 0.65f), 0.0f, 0.25f, new Color(0.65f, 0.28f, 0.18f));
            Material matPlaster = CreatePbrMaterial("Mat_Ochtersum_WhitePlaster", "white_plaster", new Vector2(0.65f, 0.65f), 0.0f, 0.16f, new Color(0.84f, 0.83f, 0.80f));
            Material matGrass = CreatePbrMaterial("Mat_Ochtersum_Grass", "grass", new Vector2(0.65f, 0.65f), 0.0f, 0.12f, new Color(0.28f, 0.44f, 0.20f));
            Material matFoliage = CreatePbrMaterial("Mat_Ochtersum_Foliage", "foliage", new Vector2(0.85f, 0.85f), 0.0f, 0.18f, new Color(0.20f, 0.34f, 0.16f));
            Material matBark = CreatePbrMaterial("Mat_Ochtersum_Bark", "bark", new Vector2(1.0f, 0.6f), 0.0f, 0.12f, new Color(0.32f, 0.24f, 0.18f));

            // Ochtersum-specific plywood & paver textures
            Material matPlywood = CreatePbrMaterial("Mat_Ochtersum_Plywood", "wood", new Vector2(0.82f, 0.82f), 0.0f, 0.22f, new Color(0.55f, 0.34f, 0.24f));
            Material matPlywoodDark = CreatePbrMaterial("Mat_Ochtersum_PlywoodCharcoal", "wood_dark", new Vector2(0.82f, 0.82f), 0.0f, 0.20f, new Color(0.24f, 0.24f, 0.25f));
            Material matPlywoodGrey = CreatePbrMaterial("Mat_Ochtersum_PlywoodGrey", "wood_grey", new Vector2(0.82f, 0.82f), 0.0f, 0.20f, new Color(0.56f, 0.56f, 0.54f));
            Material matPlywoodWhite = CreatePbrMaterial("Mat_Ochtersum_PlywoodWhite", "wood_white", new Vector2(0.82f, 0.82f), 0.0f, 0.24f, new Color(0.84f, 0.83f, 0.80f));
            Material matSlats = CreatePbrMaterial("Mat_Ochtersum_WoodSlats", "wood_slats", new Vector2(1.0f, 1.0f), 0.0f, 0.20f, new Color(0.38f, 0.28f, 0.20f));
            Material matPavers = CreatePbrMaterial("Mat_Ochtersum_Pavers", "pavers", new Vector2(1.0f, 1.0f), 0.0f, 0.15f, new Color(0.52f, 0.50f, 0.48f));

            // Upgraded Football Pitch (mowed stripes with real grass PBR maps) & Landstrasse gravel shoulders
            Material matTurfLight = CreateTintedPbrMaterial("Mat_Ochtersum_TurfLight", "grass", new Vector2(0.40f, 0.40f), 0.0f, 0.10f, new Color(0.95f, 1.00f, 0.82f));
            Material matTurfDark = CreateTintedPbrMaterial("Mat_Ochtersum_TurfDark", "grass", new Vector2(0.40f, 0.40f), 0.0f, 0.10f, new Color(0.56f, 0.66f, 0.52f));
            Material matGravel = CreateTintedPbrMaterial("Mat_Ochtersum_Gravel", "concrete", new Vector2(1.35f, 1.35f), 0.0f, 0.10f, new Color(0.68f, 0.63f, 0.55f));

            // Accent & scenery materials
            Material matPink = CreateSimpleMaterial("Mat_Ochtersum_PinkRail", new Color(0.86f, 0.20f, 0.55f), 0.55f, 0.50f);
            Material matGlass = CreateSimpleMaterial("Mat_Ochtersum_Glass", new Color(0.14f, 0.19f, 0.24f), 0.15f, 0.90f);
            Material matBinRed = CreateSimpleMaterial("Mat_Ochtersum_BinRed", new Color(0.72f, 0.12f, 0.10f), 0.0f, 0.45f);
            Material matGoalWhite = CreateSimpleMaterial("Mat_Ochtersum_GoalWhite", new Color(0.93f, 0.93f, 0.91f), 0.25f, 0.50f);
            Material matPitchNet = CreateSimpleMaterial("Mat_Ochtersum_PitchNet", new Color(0.86f, 0.88f, 0.86f), 0.0f, 0.15f);
            Material matContainerRed = CreateSimpleMaterial("Mat_Ochtersum_ContainerRed", new Color(0.62f, 0.16f, 0.12f), 0.45f, 0.35f);
            Material matTurfGreen = CreateSimpleMaterial("Mat_Ochtersum_TurfGreen", new Color(0.20f, 0.42f, 0.22f), 0.0f, 0.15f);
            Material matRoadMarking = CreateSimpleMaterial("Mat_Ochtersum_RoadMarking", new Color(0.94f, 0.94f, 0.90f), 0.0f, 0.22f);
            Material matSignYellow = CreateSimpleMaterial("Mat_Ochtersum_SignYellow", new Color(0.93f, 0.76f, 0.08f), 0.15f, 0.45f);
            Material matCarBlue = CreateSimpleMaterial("Mat_Ochtersum_CarBlue", new Color(0.16f, 0.31f, 0.54f), 0.55f, 0.78f);
            Material matCarSilver = CreateSimpleMaterial("Mat_Ochtersum_CarSilver", new Color(0.72f, 0.75f, 0.78f), 0.65f, 0.80f);

            int colliderCount = 0;
            int brownWallrideParts = 0;
            foreach (MeshRenderer mr in park.GetComponentsInChildren<MeshRenderer>(true))
            {
                string n = mr.gameObject.name.ToLowerInvariant();
                bool isScenery = n.StartsWith("scenery_");

                // Specific scenery tags FIRST before generic substrings
                if (n.Contains("turf_light")) mr.sharedMaterial = matTurfLight;
                else if (n.Contains("turf_dark")) mr.sharedMaterial = matTurfDark;
                else if (n.Contains("turf_green")) mr.sharedMaterial = matTurfGreen;
                else if (n.Contains("gravel")) mr.sharedMaterial = matGravel;
                else if (n.Contains("road_marking")) mr.sharedMaterial = matRoadMarking;
                else if (n.Contains("pitch_net")) mr.sharedMaterial = matPitchNet;
                else if (n.Contains("sign_yellow")) mr.sharedMaterial = matSignYellow;
                else if (n.Contains("car_blue")) mr.sharedMaterial = matCarBlue;
                else if (n.Contains("car_silver")) mr.sharedMaterial = matCarSilver;
                else if (n.Contains("wood_slats")) mr.sharedMaterial = matSlats;
                else if (n.Contains("wood_dark")) mr.sharedMaterial = matPlywoodDark;
                else if (n.Contains("wood_grey")) mr.sharedMaterial = matPlywoodGrey;
                else if (n.Contains("wood_white")) mr.sharedMaterial = matPlywoodWhite;
                else if (n.Contains("_wood")) mr.sharedMaterial = matPlywood;
                else if (n.Contains("concrete_steps")) mr.sharedMaterial = matPlaster;
                else if (n.Contains("pink")) mr.sharedMaterial = matPink;
                else if (n.Contains("pavers")) mr.sharedMaterial = matPavers;
                else if (n.Contains("bin_red")) mr.sharedMaterial = matBinRed;
                else if (n.Contains("goal_white")) mr.sharedMaterial = matGoalWhite;
                else if (n.Contains("container_red")) mr.sharedMaterial = matContainerRed;
                else if (n.Contains("asphalt")) mr.sharedMaterial = matAsphalt;
                else if (n.Contains("metal") || n.Contains("railing") || n.Contains("fence")) mr.sharedMaterial = matSteel;
                else if (n.Contains("grass")) mr.sharedMaterial = matGrass;
                else if (n.Contains("canopy") || n.Contains("hedge")) mr.sharedMaterial = matFoliage;
                else if (n.Contains("trunk")) mr.sharedMaterial = matBark;
                else if (n.Contains("roof")) mr.sharedMaterial = matRoof;
                else if (n.Contains("window_glass")) mr.sharedMaterial = matGlass;
                else if (n.Contains("white_base")) mr.sharedMaterial = matPlaster;
                else mr.sharedMaterial = matConcrete;

                if ((n.Contains("wallride_ramp") || n.Contains("wallride_wall")) && !n.Contains("side") && mr.sharedMaterial == matPlywood)
                    brownWallrideParts++;

                bool isThinNoShadowNoCol = n.Contains("road_marking") || n.Contains("pitch_lines") || n.Contains("pitch_net") || n.Contains("ballnet");
                if (isThinNoShadowNoCol)
                    mr.shadowCastingMode = ShadowCastingMode.Off;

                // Only mark the skatepark itself (~26 x 60 m) for baked lightmaps so the vast
                // 384 x 384 m surrounding grass/roads/pitch stay realtime-lit without overflowing GPU VRAM.
                StaticEditorFlags staticFlags = isScenery
                    ? StaticEditorFlags.BatchingStatic
                    : (StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic);
                GameObjectUtility.SetStaticEditorFlags(mr.gameObject, staticFlags);

                bool needsCollider = !isThinNoShadowNoCol && (
                    !isScenery
                    || n.Contains("grass")
                    || n.Contains("turf_")
                    || n.Contains("gravel")
                    || n.Contains("asphalt")
                    || n.Contains("fence")
                    || n.Contains("walls")
                    || n.Contains("white_base")
                    || n.Contains("path")
                    || n.Contains("bike_rack")
                    || n.Contains("bin_red")
                    || n.Contains("goal_white")
                    || n.Contains("container")
                    || n.Contains("car_")
                    || n.Contains("dugout")
                    || n.Contains("floodlight")
                    || n.Contains("spectator_rail")
                    || n.Contains("guardrail")
                    || n.Contains("sign_")
                    || n.Contains("parking")
                );

                if (needsCollider && mr.gameObject.GetComponent<MeshCollider>() == null)
                {
                    mr.gameObject.AddComponent<MeshCollider>();
                    colliderCount++;
                }
            }

            Debug.Log($"[OchtersumMapBuilder] Brown wallride plywood parts verified: {brownWallrideParts}");

            CreateParkReflectionProbe(scene);
            CreateGrindColliders();

            // Replace crude low-poly icosphere trees with instanced AAA Blender 5.3 European trees!
            SharedFoliageSpawner.SpawnMapFoliage(scene, OutputDir + "/foliage_placements.json", "Ochtersum_AAATrees");

            MapInfo info = ReadMapInfo();

            // Subtle Luuke42 B&W stencil tag on the south wooden flank of the east miniramp
            PlaceLuuke42GraffitiDecal(
                new Vector3(-2.1f * info.map_scale, 0.72f * info.map_scale, 11.28f * info.map_scale),
                Quaternion.Euler(0f, 0f, 0f),
                1.25f * info.map_scale,
                0.54f * info.map_scale,
                0.76f
            );

            // Enforce official MashBox SDK shaders (MG_Lit_Basic / MG_Lit_Basic_AlphaClip)
            HashSet<Material> sceneMaterials = ExtractAndEnforceMaterials(scene);
            FixNormalMapsAndTextureSizes(scene, sceneMaterials);

            // Grounded official MashBox Spawn Location prefab
            Vector3 spawnOrigin = new Vector3(info.spawn_point.x, 3.0f, info.spawn_point.z);
            float yawRad = info.spawn_point.yaw_deg * Mathf.Deg2Rad;
            Vector3 spawnFacing = new Vector3(Mathf.Sin(yawRad), 0f, Mathf.Cos(yawRad));
            EnsureGroundedSpawnLocation(scene, spawnOrigin, spawnFacing);

            StripCamerasAudioAndLightProbes(scene);

            // Missing script check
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

            Debug.Log($"[OchtersumMapBuilder] Scene ready at {ScenePath} ({colliderCount} MeshColliders, MG_Lit_Basic materials + 360 Skybox).");
        }

        [MenuItem("Tools/BMX Streets/Ochtersum/Build All (Setup + Bake + Validate + Export & Install)")]
        public static void BuildAll()
        {
            Directory.CreateDirectory(LocalBuildsRoot);
            Directory.CreateDirectory(RepoOutputDir);
            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");
            EditorPrefs.SetString("ModIo.ApiBase", "https://g-2835.modapi.io/v1");

            var report = new StringBuilder();
            report.AppendLine("=== SKATEPARK OCHTERSUM HDRP BUILD REPORT ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");

            SetupOchtersumScene();
            if (!File.Exists(ScenePath))
                throw new InvalidOperationException("[OchtersumMapBuilder] BuildAll: scene was not created.");

            Debug.Log("[OchtersumMapBuilder] BuildAll: baking lighting (synchronous)...");
            bool baked = Lightmapping.Bake();
            Debug.Log($"[OchtersumMapBuilder] BuildAll: bake {(baked ? "finished" : "skipped/incomplete (continuing)")}.");
            report.AppendLine($"LightmappingBake: {(baked ? "OK" : "INCOMPLETE")}");

            EditorSceneManager.SaveOpenScenes();
            AssetDatabase.SaveAssets();

            // Render 3 crisp HDRP verification screenshots (temp camera destroyed immediately)
            RenderVerificationScreenshots(report);

            // Copy hero overview as thumbnail into Assets & repo output
            string heroSrc = Path.Combine(RepoOutputDir, "hdrp_ochtersum_hero.png");
            if (File.Exists(heroSrc))
            {
                File.Copy(heroSrc, ThumbnailSrcPath, true);
                File.Copy(heroSrc, Path.Combine(RepoOutputDir, "Skatepark Ochtersum.png"), true);
                AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
                ConfigureThumbnailImport(ThumbnailSrcPath);
            }

            // Register MapContentPackDefinition + validate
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

            string reportPath = Path.Combine(LocalBuildsRoot, "ochtersum_build_report.txt");
            if (errCount > 0)
            {
                File.WriteAllText(reportPath, report.ToString(), Encoding.UTF8);
                throw new InvalidOperationException($"MapContentPackValidator failed with Errors={errCount}, Warnings={warnCount}. See {reportPath}");
            }

            // Build ChunkBasedCompression bundle via MGBundleBuildPreparation and install
            BuildAndInstallMapBundle(report);

            AssetDatabase.SaveAssets();
            File.WriteAllText(reportPath, report.ToString(), Encoding.UTF8);
            Debug.Log($"[OchtersumMapBuilder] ===== ALL DONE! Report: {reportPath} =====");
        }

        [MenuItem("Tools/BMX Streets/Ochtersum/Option: Toggle Sun Fully Baked (fallback)")]
        public static void ToggleSunFullyBaked()
        {
            EditorPrefs.SetBool(SunBakedPrefKey, !SunFullyBaked);
            ConfigureSun();
            EditorSceneManager.MarkSceneDirty(SceneManager.GetActiveScene());
        }

        private static void SyncOutputFromRepo()
        {
            if (!Directory.Exists(RepoOutputDir))
                return;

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
                    || name.Equals("Skatepark Ochtersum.png", StringComparison.OrdinalIgnoreCase))
                {
                    File.Copy(file, Path.Combine(destOut, name), true);
                }
            }

            string srcTex = Path.Combine(RepoOutputDir, "textures");
            if (Directory.Exists(srcTex))
            {
                foreach (string file in Directory.GetFiles(srcTex, "*.png"))
                {
                    string name = Path.GetFileName(file);
                    File.Copy(file, Path.Combine(destTex, name), true);
                }
            }

            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            Debug.Log($"[OchtersumMapBuilder] Synced repo output -> {OutputDir}");
        }

        private static void RenderVerificationScreenshots(StringBuilder report)
        {
            float s = ReadMapInfo().map_scale;

            // 1. Wide aerial overview: Skatepark + full 68x105 m Fussballfeld (east) + Landstrasse B243/ramp loop (west) + parking pullout
            string overviewPath = Path.Combine(RepoOutputDir, "hdrp_ochtersum_overview.png");
            RenderPreviewScreenshot(
                overviewPath,
                new Vector3(20f * s, 72f * s, -108f * s),
                new Vector3(8f * s, 0f, -6f * s),
                58f, 1920, 1080, 900f);

            // 2. Plateau wallride closeup looking south-east from the park flat (verify brown plywood!)
            string wallridePath = Path.Combine(RepoOutputDir, "hdrp_ochtersum_plateau_wallride.png");
            RenderPreviewScreenshot(
                wallridePath,
                new Vector3(4.2f * s, 2.8f * s, -10.5f * s),
                new Vector3(2.4f * s, 1.35f * s, -24.5f * s),
                55f, 1920, 1080, 600f);

            // 3. Hero park thumbnail (used as skatepark ochtersum.png)
            string heroPath = Path.Combine(RepoOutputDir, "hdrp_ochtersum_hero.png");
            RenderPreviewScreenshot(
                heroPath,
                new Vector3(13.5f * s, 10.5f * s, -22.5f * s),
                new Vector3(-0.5f * s, 0.9f * s, 6.0f * s),
                56f, 1920, 1080, 900f);

            report.AppendLine($"PreviewOverview: {overviewPath}");
            report.AppendLine($"PreviewWallride: {wallridePath}");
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
            Debug.Log($"[OchtersumMapBuilder] Rendered {filename}");
        }

        private static MapContentPackDefinition RegisterMapPack()
        {
            var sceneAsset = AssetDatabase.LoadAssetAtPath<SceneAsset>(ScenePath);
            var screenshotTex = AssetDatabase.LoadAssetAtPath<Texture2D>(ThumbnailSrcPath);
            if (sceneAsset == null)
                throw new InvalidOperationException($"SceneAsset null for {ScenePath}");
            if (screenshotTex == null)
                throw new InvalidOperationException($"Screenshot Texture2D null for {ThumbnailSrcPath}");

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
            if (!db.Packs.Contains(pack))
                db.Packs.Add(pack);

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

            var tempRoot = Path.Combine(Path.GetTempPath(), "MashBoxSDK", "MapBuild", "ochtersum_skatepark", EditorUserBuildSettings.activeBuildTarget.ToString());
            if (Directory.Exists(tempRoot))
                Directory.Delete(tempRoot, true);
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
            if (File.Exists(builtManifest))
                File.Copy(builtManifest, instManifest, true);
            if (File.Exists(ThumbnailSrcPath))
                File.Copy(ThumbnailSrcPath, instPng, true);

            long bundleSize = new FileInfo(instBundle).Length;
            if (Directory.Exists(tempRoot))
                Directory.Delete(tempRoot, true);

            Debug.Log($"[BUILD+INSTALL][OK][{MapDisplayName}] {instBundle} ({bundleSize} bytes)");
            report.AppendLine($"InstalledBundle: {instBundle} ({bundleSize} bytes)");
            report.AppendLine($"InstalledManifest: {instManifest}");
            report.AppendLine($"InstalledThumb: {instPng}");
        }

        // ---------------------------------------------------------------------------------
        // Grind edges
        // ---------------------------------------------------------------------------------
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
            public float map_scale = 1.2f;
            public SpawnInfo spawn_point = new SpawnInfo();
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
            if (!File.Exists(GrindSplinesPath))
            {
                Debug.LogWarning($"[OchtersumMapBuilder] {GrindSplinesPath} not found, no grind colliders created.");
                return;
            }

            GameObject old = GameObject.Find("Ochtersum_GrindEdges");
            if (old != null) UnityEngine.Object.DestroyImmediate(old);

            var data = JsonUtility.FromJson<GrindSplineFile>(File.ReadAllText(GrindSplinesPath));
            var root = new GameObject("Ochtersum_GrindEdges");
            PhysicMaterial grindMat = GetOrCreateGrindPhysicMaterial();
            int layer = LayerMask.NameToLayer(GrindLayerName);
            if (layer < 0) layer = LayerMask.NameToLayer("Grindable");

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
                cap.direction = 1;
                cap.radius = radius;
                cap.height = len + 2f * radius;
                cap.sharedMaterial = grindMat;

                if (TryAttachGrindSplineComponent(go, a, b)) splineCompCount++;
                count++;
            }
            Debug.Log($"[OchtersumMapBuilder] Created {count} grind edge colliders ({splineCompCount} with spline components).");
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
                        object f3a = Activator.CreateInstance(float3Type, la.x, la.y, la.z);
                        object f3b = Activator.CreateInstance(float3Type, lb.x, lb.y, lb.z);
                        object ka = Activator.CreateInstance(bezierKnotType, f3a);
                        object kb = Activator.CreateInstance(bezierKnotType, f3b);
                        MethodInfo addKnot = spline.GetType().GetMethod("Add", new[] { bezierKnotType });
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
                        var args = setPts.GetParameters().Length == 2 ? new object[] { pts, 0 } : new object[] { pts };
                        setPts.Invoke(comp, args);
                        return true;
                    }
                }
                catch { }
            }
            return false;
        }

        // ---------------------------------------------------------------------------------
        // Lighting, Sky, ReflectionProbe & Spawn
        // ---------------------------------------------------------------------------------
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
                {
                    object luxEnum = Enum.Parse(lightUnitType, "Lux");
                    setIntensityWithUnit.Invoke(hdLight, new object[] { SunLux, luxEnum });
                }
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
            string settingsPath = AssetRoot + "/Ochtersum_LightingSettings.lighting";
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

        private static void CreateParkReflectionProbe(Scene scene)
        {
            float s = ReadMapInfo().map_scale;
            var go = new GameObject("Ochtersum_ReflectionProbe");
            SceneManager.MoveGameObjectToScene(go, scene);
            go.transform.position = new Vector3(0f, 3.6f, 0f);
            var rp = go.AddComponent<ReflectionProbe>();
            rp.mode = ReflectionProbeMode.Baked;
            rp.refreshMode = ReflectionProbeRefreshMode.ViaScripting;
            rp.boxProjection = true;
            rp.size = new Vector3(32f * s, 16f, 68f * s);
            rp.resolution = 128;
            EditorUtility.SetDirty(rp);
        }

        private static void SetupSkyboxAndVolume()
        {
            if (!File.Exists(SkyboxTexPath))
            {
                Debug.LogWarning($"[OchtersumMapBuilder] Skybox texture not found at {SkyboxTexPath}");
                return;
            }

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

                string profilePath = AssetRoot + "/Ochtersum_HDRP_Profile.asset";
                AssetDatabase.DeleteAsset(profilePath);
                ScriptableObject profile = ScriptableObject.CreateInstance(profileType);
                AssetDatabase.CreateAsset(profile, profilePath);

                MethodInfo addMethod = profileType.GetMethod("Add", new[] { typeof(Type), typeof(bool) });
                if (addMethod == null) throw new MissingMethodException("VolumeProfile.Add(Type, bool)");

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
                if (vignetteType != null)
                {
                    object vg = AddOverride(vignetteType);
                    SetVolumeParam(vg, "intensity", 0.0f);
                }
                Type tonemappingType = FindType("UnityEngine.Rendering.HighDefinition.Tonemapping");
                if (tonemappingType != null)
                {
                    object tm = AddOverride(tonemappingType);
                    SetVolumeParam(tm, "mode", "Neutral");
                }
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
                Debug.LogWarning($"[OchtersumMapBuilder] HDRP Volume setup warning: {ex.Message}");
            }
        }

        private static void EnsureGroundedSpawnLocation(Scene scene, Vector3 rayOrigin, Vector3 facingDir)
        {
            var existing = scene.GetRootGameObjects()
                .SelectMany(r => r.GetComponentsInChildren<MBSpawnLocation>(true))
                .ToList();

            GameObject spawnGo;
            if (existing.Count > 0)
            {
                spawnGo = existing[0].gameObject;
                for (int i = 1; i < existing.Count; i++)
                    UnityEngine.Object.DestroyImmediate(existing[i].gameObject);
            }
            else
            {
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(SpawnPrefabPath);
                if (prefab != null)
                {
                    spawnGo = PrefabUtility.InstantiatePrefab(prefab, scene) as GameObject;
                    if (spawnGo == null)
                        spawnGo = UnityEngine.Object.Instantiate(prefab);
                }
                else
                {
                    spawnGo = new GameObject("[MashBox] Spawn Location");
                    SceneManager.MoveGameObjectToScene(spawnGo, scene);
                }
                if (spawnGo.GetComponent<MBSpawnLocation>() == null)
                    spawnGo.AddComponent<MBSpawnLocation>();
            }

            Physics.SyncTransforms();
            Vector3 flatFacing = new Vector3(facingDir.x, 0f, facingDir.z);
            Quaternion rot = flatFacing.sqrMagnitude > 0.001f ? Quaternion.LookRotation(flatFacing.normalized, Vector3.up) : Quaternion.identity;

            if (Physics.Raycast(rayOrigin, Vector3.down, out var hit, 20f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore))
            {
                spawnGo.transform.position = hit.point;
                spawnGo.transform.rotation = rot;
                Debug.Log($"[OchtersumMapBuilder] Grounded MBSpawnLocation at {hit.point} (hit {hit.collider.name})");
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
                if (go.transform.childCount == 0 && go.GetComponent<MeshRenderer>() == null && go.GetComponent<Collider>() == null)
                    UnityEngine.Object.DestroyImmediate(go);
                else
                    UnityEngine.Object.DestroyImmediate(cam);
            }
            foreach (var al in scene.GetRootGameObjects().Where(r => r != null).SelectMany(r => r.GetComponentsInChildren<AudioListener>(true)).ToList())
                if (al != null) UnityEngine.Object.DestroyImmediate(al);
            foreach (var lpg in scene.GetRootGameObjects().Where(r => r != null).SelectMany(r => r.GetComponentsInChildren<LightProbeGroup>(true)).ToList())
            {
                if (lpg == null) continue;
                GameObject go = lpg.gameObject;
                if (go.transform.childCount == 0 && go.GetComponent<MeshRenderer>() == null)
                    UnityEngine.Object.DestroyImmediate(go);
                else
                    UnityEngine.Object.DestroyImmediate(lpg);
            }
        }

        // ---------------------------------------------------------------------------------
        // MashBox SDK Shader Enforcement & Materials
        // ---------------------------------------------------------------------------------
        private static HashSet<Material> ExtractAndEnforceMaterials(Scene scene)
        {
            var extracted = new Dictionary<Material, Material>();
            var mats = new HashSet<Material>();

            var renderers = scene.GetRootGameObjects()
                .SelectMany(r => r.GetComponentsInChildren<Renderer>(true))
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
                if (changed)
                {
                    renderer.sharedMaterials = shared;
                    EditorUtility.SetDirty(renderer);
                }
            }

            int converted = 0;
            foreach (var mat in mats)
            {
                if (mat == null) continue;
                string sName = mat.shader != null ? mat.shader.name : string.Empty;
                if (sName.StartsWith("MGShaders/", StringComparison.OrdinalIgnoreCase))
                    continue;

                bool isTransparent = (mat.HasProperty("_SurfaceType") && mat.GetFloat("_SurfaceType") > 0.5f)
                                     || mat.IsKeywordEnabled("_SURFACE_TYPE_TRANSPARENT");
                bool isAlphaClip = (mat.HasProperty("_AlphaCutoffEnable") && mat.GetFloat("_AlphaCutoffEnable") > 0.5f)
                                   || mat.IsKeywordEnabled("_ALPHATEST_ON");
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

                if (hadNormalScale && mat.HasProperty("_NormalStrength"))
                    mat.SetFloat("_NormalStrength", normalScale);

                if (!hasMaskMap)
                {
                    if (mat.HasProperty("_MetallicRemapMin")) mat.SetFloat("_MetallicRemapMin", origMetallic);
                    if (mat.HasProperty("_MetallicRemapMax")) mat.SetFloat("_MetallicRemapMax", origMetallic);
                    if (mat.HasProperty("_SmoothnessRemapMin")) mat.SetFloat("_SmoothnessRemapMin", origSmoothness);
                    if (mat.HasProperty("_SmoothnessRemapMax")) mat.SetFloat("_SmoothnessRemapMax", origSmoothness);
                }

                EditorUtility.SetDirty(mat);
                converted++;
            }

            Debug.Log($"[OchtersumMapBuilder] Checked {mats.Count} material(s), converted {converted} to MG_Lit_Basic / MG_Lit_Basic_AlphaClip.");
            return mats;
        }

        private static void FixNormalMapsAndTextureSizes(Scene scene, HashSet<Material> mats)
        {
            var allMats = new List<Material>(mats);
            var fixedNormals = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var problems = ContentPackValidator.FindNormalMapImportProblems(allMats);
            foreach (var p in problems)
            {
                if (string.IsNullOrWhiteSpace(p.texturePath) || !fixedNormals.Add(p.texturePath))
                    continue;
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
            return Shader.Find("HDRP/Lit")
                ?? Shader.Find("MGShaders/HDRP/Lit/MG_Lit_Basic")
                ?? Shader.Find("Standard");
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
            if (File.Exists(alt)) return alt;
            Debug.LogError($"[OchtersumMapBuilder] Texture missing: {path} (and fallback {alt})");
            return path;
        }

        private static Material CreatePbrMaterial(string name, string texPrefix, Vector2 tiling, float metallic, float smoothness, Color fallbackColor)
        {
            return CreatePbrMaterialInternal(name, texPrefix, tiling, metallic, smoothness, fallbackColor, Color.white, keepTintWithAlbedo: false);
        }

        private static Material CreateTintedPbrMaterial(string name, string texPrefix, Vector2 tiling, float metallic, float smoothness, Color albedoTint)
        {
            return CreatePbrMaterialInternal(name, texPrefix, tiling, metallic, smoothness, albedoTint, albedoTint, keepTintWithAlbedo: true);
        }

        private static Material CreatePbrMaterialInternal(string name, string texPrefix, Vector2 tiling, float metallic, float smoothness, Color fallbackColor, Color tint, bool keepTintWithAlbedo)
        {
            Material mat = CreateSimpleMaterial(name, fallbackColor, metallic, smoothness);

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
                Color c = keepTintWithAlbedo ? tint : Color.white;
                if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", c);
                if (mat.HasProperty("_Color")) mat.SetColor("_Color", c);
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
            if (ti.textureType == targetType && ti.sRGBTexture == isSrgb && ti.maxTextureSize <= 2048)
                return;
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
            MethodInfo validate = hdMatType?.GetMethod("ValidateMaterial", BindingFlags.Public | BindingFlags.Static, null, new[] { typeof(Material) }, null);
            validate?.Invoke(null, new object[] { mat });
        }

        private static void EnsureLinearAndHdrp()
        {
            if (PlayerSettings.colorSpace != ColorSpace.Linear)
            {
                PlayerSettings.colorSpace = ColorSpace.Linear;
                AssetDatabase.SaveAssets();
            }
            if (GraphicsSettings.defaultRenderPipeline != null)
                return;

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
            FieldInfo fi = component.GetType().GetField(fieldName, BindingFlags.Public | BindingFlags.Instance);
            object param = fi?.GetValue(component);
            if (param == null) return;
            param.GetType().GetProperty("overrideState")?.SetValue(param, true);
            PropertyInfo valueProp = param.GetType().GetProperty("value");
            if (valueProp == null) return;
            if (value is string s && valueProp.PropertyType.IsEnum)
                value = Enum.Parse(valueProp.PropertyType, s);
            valueProp.SetValue(param, value);
        }

        private static void SetMember(object target, string name, object value)
        {
            Type t = target.GetType();
            FieldInfo f = t.GetField(name, BindingFlags.Public | BindingFlags.Instance);
            if (f != null) { f.SetValue(target, value); return; }
            PropertyInfo p = t.GetProperty(name, BindingFlags.Public | BindingFlags.Instance);
            if (p != null && p.CanWrite) { p.SetValue(target, value); return; }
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
            if (AssetDatabase.IsValidFolder(assetPath))
                return;
            var parent = Path.GetDirectoryName(assetPath)?.Replace('\\', '/');
            var name = Path.GetFileName(assetPath);
            if (!string.IsNullOrEmpty(parent) && !AssetDatabase.IsValidFolder(parent))
                EnsureFolderExists(parent);
            if (!string.IsNullOrEmpty(parent) && !string.IsNullOrEmpty(name))
                AssetDatabase.CreateFolder(parent, name);
        }
    }
}
#endif
