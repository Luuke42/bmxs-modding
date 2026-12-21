#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Text;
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

namespace Luuke42.BockenemSkatepark.Editor
{
    /// <summary>
    /// End-to-end HDRP + MashBox SDK builder for the photorealistic Waldbad Bockenem Pool overhaul.
    /// Builds, validates (0 errors), captures 6 HDRP 1920x1080 preview renders, and installs ONLY:
    ///   1. Bockenem Skatepark (bockenem_skatepark) -> Documents\BMX Streets\Maps\BockenemSkatepark\
    /// Integrated sub-maps (Waldbad Pool, Forest Miniramp) are built locally only and NOT installed separately.
    /// </summary>
    public static class BockenemFreibadMapBuilder
    {
        private const string AssetRoot = "Assets/BockenemSkatepark";
        private const string MaterialsFolder = AssetRoot + "/Materials";
        private const string MapPackFolder = "Assets/Content/Map Pack Data";
        private const string SpawnPrefabPath = "Packages/com.mg.mashbox.sdk/Runtime/Maps/[MashBox] Spawn Location.prefab";
        private const string GrindPhysicMaterialPath = AssetRoot + "/BMX_GrindMetal.physicMaterial";
        private const string GrindSplinesAssetPath = AssetRoot + "/output/grind_splines.json";
        private const string BockenemModioZipPath = BockenemOutDir + "/BockenemSkatepark_modio_pc.zip";
        private const int GrindLayer = 0; // Official BMX Streets 2.0 grind colliders + MBSplineComponent live on Default (0)
        private const string DaylightProfilePath = AssetRoot + "/BockenemBlender_HDRP_DaylightProfile.asset";

        private const string BockenemScenePath = AssetRoot + "/BockenemBlender.unity";
        private const string BockenemThumbAssetPath = AssetRoot + "/Bockenem Skatepark.png";
        private const string WaldbadScenePath = AssetRoot + "/WaldbadPool.unity";
        private const string WaldbadThumbAssetPath = AssetRoot + "/Waldbad Pool.png";
        private const string ForestMinirampScenePath = AssetRoot + "/ForestMiniramp.unity";
        private const string ForestMinirampThumbAssetPath = AssetRoot + "/Forest Miniramp.png";

        private const string HdrpVerifyDir = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/bockenem-skatepark/output/hdrp_pool_verify";
        private const string BockenemOutDir = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/bockenem-skatepark/output";
        private const string LocalBuildsRoot = "C:/Users/roese/Documents/Modding/MashBoxMapsProject/LocalMapBuilds";
        private const string InstallBockenemDir = "C:/Users/roese/Documents/BMX Streets/Maps/BockenemSkatepark";
        private const string InstallWaldbadDir = "C:/Users/roese/Documents/BMX Streets/Maps/WaldbadPool";
        private const string InstallForestMinirampDir = "C:/Users/roese/Documents/BMX Streets/Maps/ForestMiniramp";

        private sealed class MapBuildSpec
        {
            public string MapName;
            public string BundleName;
            public string ScenePath;
            public string ScreenshotAssetPath;
            public string InstallDir;
            public bool InstallToGame;
            public string ModIoId;
            public Vector3 SpawnRayOrigin;
            public Vector3[] SpawnFallbacks;
            public Vector3 SpawnFacing;
        }

        [MenuItem("Tools/Luuke42/Build & Install Bockenem + Waldbad Pool (HDRP)")]
        public static void BuildAndInstallAll()
        {
            Directory.CreateDirectory(HdrpVerifyDir);
            Directory.CreateDirectory(LocalBuildsRoot);
            EnsureFolderExists("Assets/Content");
            EnsureFolderExists(MapPackFolder);
            EnsureFolderExists(MaterialsFolder);

            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");
            EditorPrefs.SetString("ModIo.ApiBase", "https://g-2835.modapi.io/v1");

            var report = new StringBuilder();
            report.AppendLine("=== BOCKENEM + WALDBAD POOL HDRP BUILD & INSTALL REPORT ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");

            // 1. Ensure Linear color space + HDRP pipeline asset & sync latest audited grind_splines.json
            EnsureLinearAndHdrp();
            SyncGrindSplinesFromRepo();

            // 2. Build base scene from updated Blender OBJ + 2K PBR textures
            Debug.Log("[BockenemFreibadMapBuilder] Calling BockenemMapBuilder.SetupBockenemScene()...");
            BockenemMapBuilder.SetupBockenemScene();
            Scene scene = SceneManager.GetActiveScene();
            if (!scene.IsValid())
                throw new InvalidOperationException("SetupBockenemScene() did not leave a valid active scene.");

            // 3. Strip Cameras, AudioListeners & unbaked LightProbeGroups
            StripCamerasAudioAndLightProbes(scene);

            // 4. Disable solid transparent waterline tint mesh so AlphaClip never turns it into a white band
            DisableWaterlineTintBand(scene);

            // 5. Ensure BOTH baked ReflectionProbes exist with ViaScripting + res 128
            EnsureBakedReflectionProbes(scene);

            // 6. Place Bockenem wall/hubba decals before ShaderEnforcer converts them
            PlacePopulaerHubbaLogo();
            PlaceButterflyGraffitiOnNorthQuarter();

            // 7. Apply crisp neutral-daylight HDRP lighting (PhysicallyBasedSky, 100k Lux sun from WNW lighting BOTH Konfetti & South Quarterpipe!)
            Vector3 sunForward = new Vector3(0.54f, -0.76f, -0.36f).normalized;
            ApplyPhotorealisticDaylightLighting(sunForward, DaylightProfilePath);

            // 8. Official BMX Streets 2.0 grind-spline (SplineContainer + MBSplineComponent) & smooth low-friction (0.02) collider architecture
            GrindBuildStats grindStats = UpgradeGrindPhysicsAndSplines(scene);
            AppendGrindStatsToReport(report, grindStats);

            // 9. Extract standalone materials & enforce official MashBox SDK shaders (MG_Lit_Basic / MG_Lit_Basic_AlphaClip)
            HashSet<Material> sceneMaterials = ExtractAndEnforceMaterials(scene);
            FixNormalMapsAndTextureSizes(scene, sceneMaterials);

            // Audit missing scripts
            int missingScripts = 0;
            foreach (var root in scene.GetRootGameObjects())
            {
                foreach (var t in root.GetComponentsInChildren<Transform>(true))
                    missingScripts += GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(t.gameObject);
            }
            Debug.Log($"[BockenemFreibadMapBuilder] Missing scripts: {missingScripts}");
            report.AppendLine($"MissingScripts: {missingScripts}");

            // Ensure grounded Spawn Location for Scene 1 (Bockenem Skatepark)
            EnsureGroundedSpawnLocation(
                scene,
                new Vector3(0f, 25f, -4f),
                new[] { new Vector3(0f, 25f, 0f), new Vector3(-3f, 25f, -2f), new Vector3(3f, 25f, -2f) },
                Vector3.forward);

            // 10. Save Scene 1 (BockenemBlender.unity) and render 6 HDRP 1920x1080 preview PNGs
            EditorSceneManager.MarkSceneDirty(scene);
            if (!EditorSceneManager.SaveScene(scene, BockenemScenePath))
                throw new InvalidOperationException($"Failed to save scene: {BockenemScenePath}");
            AssetDatabase.SaveAssets();

            RenderAllPreviewScreenshots();

            // Copy thumbnails into Assets/BockenemSkatepark/ and mods/bockenem-skatepark/output/ and reimport
            string poolOverviewSrc = Path.Combine(HdrpVerifyDir, "hdrp_pool_01_overview.png");
            string bockenemHeroSrc = Path.Combine(HdrpVerifyDir, "hdrp_bockenem_hero.png");
            string forestHeroSrc = Path.Combine(HdrpVerifyDir, "hdrp_forest_miniramp_01_hero.png");
            File.Copy(poolOverviewSrc, WaldbadThumbAssetPath, true);
            File.Copy(bockenemHeroSrc, BockenemThumbAssetPath, true);
            File.Copy(bockenemHeroSrc, Path.Combine(BockenemOutDir, "Skatepark Bockenem.png"), true);
            File.Copy(forestHeroSrc, ForestMinirampThumbAssetPath, true);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            ConfigureThumbnailImport(WaldbadThumbAssetPath);
            ConfigureThumbnailImport(BockenemThumbAssetPath);
            ConfigureThumbnailImport(ForestMinirampThumbAssetPath);

            // 11. Save copy as Scene 2 (WaldbadPool.unity) and move spawn poolside
            if (!EditorSceneManager.SaveScene(scene, WaldbadScenePath, true))
                throw new InvalidOperationException($"Failed to save copy of scene: {WaldbadScenePath}");
            Scene waldbadScene = EditorSceneManager.OpenScene(WaldbadScenePath, OpenSceneMode.Single);
            if (!waldbadScene.IsValid())
                throw new InvalidOperationException($"Failed to open scene: {WaldbadScenePath}");

            EnsureGroundedSpawnLocation(
                waldbadScene,
                new Vector3(-27.2f, 10.0f, -7.8f),
                new[] { new Vector3(-28.0f, 10.0f, -7.8f), new Vector3(-26.8f, 10.0f, -6.5f), new Vector3(-27.2f, 10.0f, -5.0f) },
                new Vector3(-9.6f, 0f, 7.8f));

            EditorSceneManager.MarkSceneDirty(waldbadScene);
            if (!EditorSceneManager.SaveScene(waldbadScene, WaldbadScenePath))
                throw new InvalidOperationException($"Failed to save scene: {WaldbadScenePath}");
            AssetDatabase.SaveAssets();

            // 11b. Save copy as Scene 3 (ForestMiniramp.unity) and move spawn onto miniramp flatbottom
            if (!EditorSceneManager.SaveScene(waldbadScene, ForestMinirampScenePath, true))
                throw new InvalidOperationException($"Failed to save copy of scene: {ForestMinirampScenePath}");
            Scene forestScene = EditorSceneManager.OpenScene(ForestMinirampScenePath, OpenSceneMode.Single);
            if (!forestScene.IsValid())
                throw new InvalidOperationException($"Failed to open scene: {ForestMinirampScenePath}");

            EnsureGroundedSpawnLocation(
                forestScene,
                new Vector3(-39.725f, 10.0f, 69.0f),
                new[] { new Vector3(-38.5f, 10.0f, 69.0f), new Vector3(-41.0f, 10.0f, 69.0f), new Vector3(-39.725f, 10.0f, 67.5f) },
                Vector3.forward);

            EditorSceneManager.MarkSceneDirty(forestScene);
            if (!EditorSceneManager.SaveScene(forestScene, ForestMinirampScenePath))
                throw new InvalidOperationException($"Failed to save scene: {ForestMinirampScenePath}");
            AssetDatabase.SaveAssets();

            var specs = new[]
            {
                new MapBuildSpec
                {
                    MapName = "Bockenem Skatepark",
                    BundleName = "bockenem_skatepark",
                    ScenePath = BockenemScenePath,
                    ScreenshotAssetPath = BockenemThumbAssetPath,
                    InstallDir = InstallBockenemDir,
                    InstallToGame = true,
                    ModIoId = "6601855",
                    SpawnRayOrigin = new Vector3(0f, 25f, -4f),
                    SpawnFallbacks = new[] { new Vector3(0f, 25f, 0f) },
                    SpawnFacing = Vector3.forward
                },
                new MapBuildSpec
                {
                    MapName = "Waldbad Pool",
                    BundleName = "waldbad_pool",
                    ScenePath = WaldbadScenePath,
                    ScreenshotAssetPath = WaldbadThumbAssetPath,
                    InstallDir = InstallWaldbadDir,
                    // Integrated inside Bockenem Skatepark; do not install separately to Documents\BMX Streets\Maps\
                    InstallToGame = false,
                    SpawnRayOrigin = new Vector3(-27.2f, 10.0f, -7.8f),
                    SpawnFallbacks = new[] { new Vector3(-28.0f, 10.0f, -7.8f) },
                    SpawnFacing = new Vector3(-9.6f, 0f, 7.8f)
                },
                new MapBuildSpec
                {
                    MapName = "Forest Miniramp",
                    BundleName = "forest_miniramp",
                    ScenePath = ForestMinirampScenePath,
                    ScreenshotAssetPath = ForestMinirampThumbAssetPath,
                    InstallDir = InstallForestMinirampDir,
                    // Integrated inside Bockenem Skatepark; do not install separately to Documents\BMX Streets\Maps\
                    InstallToGame = false,
                    SpawnRayOrigin = new Vector3(-39.725f, 10.0f, 69.0f),
                    SpawnFallbacks = new[] { new Vector3(-38.5f, 10.0f, 69.0f), new Vector3(-41.0f, 10.0f, 69.0f), new Vector3(-39.725f, 10.0f, 67.5f) },
                    SpawnFacing = Vector3.forward
                }
            };

            // 12. Register MapContentPackDefinition + MapContentDatabase, validate (fail if Errors > 0), build & install
            foreach (var spec in specs)
            {
                Debug.Log($"[BockenemFreibadMapBuilder] ===== Registering & Validating {spec.MapName} =====");
                report.AppendLine($"\n--- {spec.MapName} ({spec.BundleName}) ---");

                MapContentPackDefinition pack = RegisterMapPack(spec);
                var issues = MapContentPackValidator.Validate(pack, forceOpenScene: true, includePerformanceScan: true);
                int errCount = 0;
                int warnCount = 0;
                foreach (var issue in issues)
                {
                    if (issue.Severity == MapValidationSeverity.Error)
                    {
                        errCount++;
                        Debug.LogError($"[VALIDATE][ERROR][{spec.MapName}] {issue.Message}");
                        report.AppendLine($"[ERROR] {issue.Message}");
                    }
                    else
                    {
                        warnCount++;
                        Debug.LogWarning($"[VALIDATE][WARN][{spec.MapName}] {issue.Message}");
                        report.AppendLine($"[WARN] {issue.Message}");
                    }
                }
                Debug.Log($"[VALIDATE][SUMMARY][{spec.MapName}] Errors={errCount} Warnings={warnCount}");
                report.AppendLine($"ValidationSummary: Errors={errCount}, Warnings={warnCount}");

                if (errCount > 0)
                {
                    File.WriteAllText(Path.Combine(LocalBuildsRoot, "waldbad_build_report.txt"), report.ToString(), Encoding.UTF8);
                    throw new InvalidOperationException($"MapContentPackValidator failed for {spec.MapName} with {errCount} error(s). See report.");
                }

                BuildAndInstallMapBundle(spec, report);
            }

            AssetDatabase.SaveAssets();
            string reportPath = Path.Combine(LocalBuildsRoot, "waldbad_build_report.txt");
            File.WriteAllText(reportPath, report.ToString(), Encoding.UTF8);
            Debug.Log($"[BockenemFreibadMapBuilder] ===== ALL DONE! Report: {reportPath} =====");
        }

        private static void StripCamerasAudioAndLightProbes(Scene scene)
        {
            int removedCams = 0;
            int removedAudio = 0;
            int removedProbes = 0;

            var cams = scene.GetRootGameObjects().Where(r => r != null).SelectMany(r => r.GetComponentsInChildren<Camera>(true)).ToList();
            foreach (var cam in cams)
            {
                if (cam == null) continue;
                GameObject go = cam.gameObject;
                if (go.transform.childCount == 0 && go.GetComponent<MeshRenderer>() == null && go.GetComponent<Collider>() == null)
                {
                    UnityEngine.Object.DestroyImmediate(go);
                }
                else
                {
                    UnityEngine.Object.DestroyImmediate(cam);
                }
                removedCams++;
            }

            var listeners = scene.GetRootGameObjects().Where(r => r != null).SelectMany(r => r.GetComponentsInChildren<AudioListener>(true)).ToList();
            foreach (var al in listeners)
            {
                if (al == null) continue;
                UnityEngine.Object.DestroyImmediate(al);
                removedAudio++;
            }

            var lpgs = scene.GetRootGameObjects().Where(r => r != null).SelectMany(r => r.GetComponentsInChildren<LightProbeGroup>(true)).ToList();
            foreach (var lpg in lpgs)
            {
                if (lpg == null) continue;
                GameObject go = lpg.gameObject;
                if (go.transform.childCount == 0 && go.GetComponent<MeshRenderer>() == null)
                    UnityEngine.Object.DestroyImmediate(go);
                else
                    UnityEngine.Object.DestroyImmediate(lpg);
                removedProbes++;
            }

            Debug.Log($"[BockenemFreibadMapBuilder] Stripped {removedCams} camera(s), {removedAudio} AudioListener(s), {removedProbes} unbaked LightProbeGroup(s).");
        }

        private static void DisableWaterlineTintBand(Scene scene)
        {
            int disabled = 0;
            foreach (var mr in scene.GetRootGameObjects().SelectMany(r => r.GetComponentsInChildren<MeshRenderer>(true)))
            {
                string n = mr.gameObject.name.ToLowerInvariant();
                if (n.Contains("freibad_debris_waterline"))
                {
                    mr.sharedMaterials = Array.Empty<Material>();
                    mr.enabled = false;
                    mr.gameObject.SetActive(false);
                    disabled++;
                }
            }
            Debug.Log($"[BockenemFreibadMapBuilder] Disabled {disabled} freibad_debris_waterline tint mesh(es) to prevent opaque AlphaClip stripe.");
        }

        private static void EnsureBakedReflectionProbes(Scene scene)
        {
            EnsureOrConfigureProbe(scene, "Bockenem_ReflectionProbe", new Vector3(0f, 4.5f, 0f), new Vector3(75f, 24f, 75f), 128);
            EnsureOrConfigureProbe(scene, "Bockenem_Freibad_ReflectionProbe", new Vector3(-36.8f, 2.2f, 0f), new Vector3(32f, 12f, 34f), 128);
            EnsureOrConfigureProbe(scene, "Bockenem_ForestMiniramp_ReflectionProbe", new Vector3(-38.0f, 3.8f, 63.65f), new Vector3(36f, 16f, 40f), 128);

            foreach (var probe in scene.GetRootGameObjects().SelectMany(r => r.GetComponentsInChildren<ReflectionProbe>(true)))
            {
                probe.mode = ReflectionProbeMode.Baked;
                probe.refreshMode = ReflectionProbeRefreshMode.ViaScripting;
                probe.resolution = 128;
                probe.boxProjection = true;
                EditorUtility.SetDirty(probe);
            }
        }

        private static void EnsureOrConfigureProbe(Scene scene, string goName, Vector3 pos, Vector3 size, int res)
        {
            GameObject go = scene.GetRootGameObjects()
                .SelectMany(r => r.GetComponentsInChildren<Transform>(true))
                .Select(t => t.gameObject)
                .FirstOrDefault(g => string.Equals(g.name, goName, StringComparison.Ordinal));

            if (go == null)
            {
                go = new GameObject(goName);
                SceneManager.MoveGameObjectToScene(go, scene);
            }
            go.transform.position = pos;
            var rp = go.GetComponent<ReflectionProbe>();
            if (rp == null)
                rp = go.AddComponent<ReflectionProbe>();
            rp.mode = ReflectionProbeMode.Baked;
            rp.refreshMode = ReflectionProbeRefreshMode.ViaScripting;
            rp.boxProjection = true;
            rp.size = size;
            rp.resolution = res;
            EditorUtility.SetDirty(rp);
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
            public float map_scale = 1.15f;
            public GrindSpline[] grind_splines = Array.Empty<GrindSpline>();
        }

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

        private static void SyncGrindSplinesFromRepo()
        {
            string src = Path.Combine(BockenemOutDir, "grind_splines.json");
            if (!File.Exists(src)) return;
            string dst = Path.GetFullPath(GrindSplinesAssetPath);
            Directory.CreateDirectory(Path.GetDirectoryName(dst)!);
            File.Copy(src, dst, true);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
        }

        private static PhysicMaterial GetOrCreateGrindPhysicMaterial()
        {
            var pm = AssetDatabase.LoadAssetAtPath<PhysicMaterial>(GrindPhysicMaterialPath);
            if (pm == null)
            {
                pm = new PhysicMaterial("BMX_GrindMetal");
                AssetDatabase.CreateAsset(pm, GrindPhysicMaterialPath);
            }
            pm.dynamicFriction = 0.02f;
            pm.staticFriction = 0.02f;
            pm.bounciness = 0.0f;
            pm.frictionCombine = PhysicMaterialCombine.Minimum;
            pm.bounceCombine = PhysicMaterialCombine.Minimum;
            EditorUtility.SetDirty(pm);
            return pm;
        }

        private static GrindBuildStats UpgradeGrindPhysicsAndSplines(Scene scene)
        {
            PhysicMaterial grindMat = GetOrCreateGrindPhysicMaterial();
            int railBarSkipped = 0;
            int railPostCols = 0;
            int lowFrictionMeshCols = 0;

            foreach (var mr in scene.GetRootGameObjects().SelectMany(r => r.GetComponentsInChildren<MeshRenderer>(true)))
            {
                string n = mr.gameObject.name.ToLowerInvariant();
                bool isScenery = n.StartsWith("scenery_");
                MeshCollider mc = mr.gameObject.GetComponent<MeshCollider>();

                // Official BMX Streets 2.0 rail architecture: skip visual rail-bar MeshColliders so pegs never snag!
                // Rail posts/legs keep MeshColliders.
                if (n.Contains("west_square_flatbar_metal_rail") || n.Contains("freibad_metal_railing.005"))
                {
                    if (mc != null) UnityEngine.Object.DestroyImmediate(mc);
                    railBarSkipped++;
                    continue;
                }

                // Strip ONLY the two 3m Sprungturm top rail bar cylinders from freibad_metal_chrome_sprungturm's MeshCollider
                if (n.Contains("freibad_metal_chrome_sprungturm") && mc != null)
                {
                    MeshFilter mf = mr.GetComponent<MeshFilter>();
                    if (mf != null && mf.sharedMesh != null)
                    {
                        Mesh stripped = BuildFilteredColliderMesh(mf.sharedMesh, mr.transform, c =>
                            (Mathf.Abs(c.x - (-37.58f)) < 0.055f || Mathf.Abs(c.x - (-36.02f)) < 0.055f)
                            && c.y >= 2.88f && c.z >= -13.48f && c.z <= -10.72f, out int removedTris);
                        if (removedTris > 0)
                        {
                            string colMeshPath = AssetRoot + "/Bockenem_Sprungturm_ColliderMesh.asset";
                            AssetDatabase.DeleteAsset(colMeshPath);
                            AssetDatabase.CreateAsset(stripped, colMeshPath);
                            mc.sharedMesh = stripped;
                            mc.sharedMaterial = grindMat;
                            EditorUtility.SetDirty(mc);
                            railBarSkipped += 2;
                        }
                    }
                    continue;
                }

                if (mc == null) continue;

                if (n.Contains("west_square_flatbar_metal_leg_")
                    || n.Contains("freibad_metal_railing.006")
                    || n.Contains("freibad_metal_railing.007")
                    || n.Contains("freibad_metal_railing.008")
                    || n.Contains("freibad_metal_railing.010"))
                {
                    railPostCols++;
                }

                bool isLowFrictionGrindMesh = !isScenery && (
                    n.Contains("west_mannypad_curb")
                    || n.Contains("funbox_hubba")
                    || n.Contains("funbox_stairs_landing")
                    || n.Contains("metal_coping")
                    || n.Contains("coping_coping_")
                    || n.Contains("return_wallride_board")
                    || n.Contains("freibad_coping_stone.001")
                    || n.Contains("freibad_coping_stone.002")
                    || n.Contains("freibad_slide_yellow_trough")
                );
                if (isLowFrictionGrindMesh)
                {
                    mc.sharedMaterial = grindMat;
                    EditorUtility.SetDirty(mc);
                    lowFrictionMeshCols++;
                }
            }

            // Destroy legacy Bockenem_GrindEdges and rebuild with SplineContainer + MBSplineComponent + smooth Box/recessed Capsule colliders
            foreach (var oldRoot in scene.GetRootGameObjects().Where(g => g != null && g.name == "Bockenem_GrindEdges").ToList())
                UnityEngine.Object.DestroyImmediate(oldRoot);

            GrindBuildStats stats = CreateGrindCollidersInternal(scene, grindMat);
            stats.RailBarSkippedCount = railBarSkipped;
            stats.RailPostColliderCount = railPostCols;
            stats.LowFrictionMeshColliderCount = lowFrictionMeshCols;

            Debug.Log($"[BockenemFreibadMapBuilder] Grind system ready: segs={stats.TotalSegments}, "
                + $"SplineContainers={stats.SplineContainerCount}, MBSplineComponents={stats.MBSplineComponentCount} "
                + $"({stats.MultiKnotSplineCount} multi-knot + {stats.TwoKnotSplineCount} 2-knot), "
                + $"railBoxes={stats.RailBoxColliderCount}, recessedCapsules={stats.RecessedCapsuleColliderCount}, "
                + $"lowFrictionMeshCols={stats.LowFrictionMeshColliderCount}, railBarsSkipped={stats.RailBarSkippedCount}, "
                + $"railPostCols={stats.RailPostColliderCount}, maxKnotErr={stats.MaxSplineKnotErrorMeters * 1000f:F4} mm, layer=Default(0).");
            return stats;
        }

        private static Mesh BuildFilteredColliderMesh(Mesh src, Transform tr, Func<Vector3, bool> shouldStripWorldCentroid, out int removedTris)
        {
            removedTris = 0;
            Vector3[] verts = src.vertices;
            int[] tris = src.triangles;
            var kept = new List<int>(tris.Length);
            for (int i = 0; i < tris.Length; i += 3)
            {
                Vector3 a = tr.TransformPoint(verts[tris[i]]);
                Vector3 b = tr.TransformPoint(verts[tris[i + 1]]);
                Vector3 c = tr.TransformPoint(verts[tris[i + 2]]);
                Vector3 centroid = (a + b + c) / 3f;
                if (shouldStripWorldCentroid(centroid))
                {
                    removedTris++;
                    continue;
                }
                kept.Add(tris[i]);
                kept.Add(tris[i + 1]);
                kept.Add(tris[i + 2]);
            }
            var dst = new Mesh { name = src.name + "_ColliderMesh" };
            dst.indexFormat = src.indexFormat;
            dst.vertices = verts;
            dst.triangles = kept.ToArray();
            dst.RecalculateBounds();
            return dst;
        }

        private static GrindBuildStats CreateGrindCollidersInternal(Scene scene, PhysicMaterial grindMat)
        {
            var stats = new GrindBuildStats();
            if (!File.Exists(GrindSplinesAssetPath))
                throw new FileNotFoundException($"[BockenemFreibadMapBuilder] Missing grind splines JSON at {GrindSplinesAssetPath}");

            var data = JsonUtility.FromJson<GrindSplineFile>(File.ReadAllText(GrindSplinesAssetPath));
            float mapScale = data.map_scale > 0f ? data.map_scale : 1.15f;

            var root = new GameObject("Bockenem_GrindEdges");
            SceneManager.MoveGameObjectToScene(root, scene);
            root.layer = GrindLayer;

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
                        throw new InvalidOperationException($"[BockenemFreibadMapBuilder] Chain '{chainName}' discontinuity at '{segs[i].id}'!");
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
                    throw new InvalidOperationException($"[BockenemFreibadMapBuilder] Spline '{go.name}' knot {i} round-trip error {err:F6} m >= 1 mm!");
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
                            Debug.Log($"[BockenemFreibadMapBuilder] Extracted standalone material: {dest} (from '{path}')");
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
                if (sName.StartsWith("MGShaders/", StringComparison.OrdinalIgnoreCase) ||
                    string.Equals(sName, "HDRP/TerrainLit", StringComparison.Ordinal) ||
                    string.Equals(sName, "HDRP/Decal", StringComparison.Ordinal))
                {
                    continue;
                }

                bool isTransparent = (mat.HasProperty("_SurfaceType") && mat.GetFloat("_SurfaceType") > 0.5f) ||
                                     mat.IsKeywordEnabled("_SURFACE_TYPE_TRANSPARENT");
                bool isAlphaClip = (mat.HasProperty("_AlphaCutoffEnable") && mat.GetFloat("_AlphaCutoffEnable") > 0.5f) ||
                                   mat.IsKeywordEnabled("_ALPHATEST_ON");
                bool hasMaskMap = mat.HasProperty("_MaskMap") && mat.GetTexture("_MaskMap") != null;
                float origMetallic = mat.HasProperty("_Metallic") ? mat.GetFloat("_Metallic") : 0f;
                float origSmoothness = mat.HasProperty("_Smoothness") ? mat.GetFloat("_Smoothness") : 0.25f;
                float normalScale = mat.HasProperty("_NormalScale") ? mat.GetFloat("_NormalScale") : 1f;
                bool hadNormalScale = mat.HasProperty("_NormalScale");
                bool wasDoubleSided = (mat.HasProperty("_DoubleSidedEnable") && mat.GetFloat("_DoubleSidedEnable") > 0.5f) ||
                                      (mat.HasProperty("_CullMode") && mat.GetFloat("_CullMode") < 0.5f);

                if (isTransparent || isAlphaClip)
                {
                    ShaderEnforcer.EnforceLitBasicAlphaClipShader(mat);
                    if (mat.HasProperty("_AlphaCutoffEnable")) mat.SetFloat("_AlphaCutoffEnable", 1f);
                    if (mat.HasProperty("_AlphaCutoff")) mat.SetFloat("_AlphaCutoff", 0.35f);
                    if (mat.HasProperty("_AlphaClipThreshold")) mat.SetFloat("_AlphaClipThreshold", 0.35f);
                    if (mat.HasProperty("_AlphaClipThresholdShadow")) mat.SetFloat("_AlphaClipThresholdShadow", 0.35f);
                }
                else
                {
                    ShaderEnforcer.EnforceLitBasicShader(mat);
                }

                if (hadNormalScale && mat.HasProperty("_NormalStrength"))
                    mat.SetFloat("_NormalStrength", normalScale);

                // Preserve solid-material metallic/smoothness (e.g. Chrome ladder, glossy lifebuoys, matte black trim, glass)
                if (!hasMaskMap)
                {
                    if (mat.HasProperty("_MetallicRemapMin")) mat.SetFloat("_MetallicRemapMin", origMetallic);
                    if (mat.HasProperty("_MetallicRemapMax")) mat.SetFloat("_MetallicRemapMax", origMetallic);
                    if (mat.HasProperty("_SmoothnessRemapMin")) mat.SetFloat("_SmoothnessRemapMin", origSmoothness);
                    if (mat.HasProperty("_SmoothnessRemapMax")) mat.SetFloat("_SmoothnessRemapMax", origSmoothness);
                }

                if (wasDoubleSided)
                {
                    if (mat.HasProperty("_DoubleSidedEnable")) mat.SetFloat("_DoubleSidedEnable", 1f);
                    if (mat.HasProperty("_CullMode")) mat.SetFloat("_CullMode", 0f);
                    if (mat.HasProperty("_CullModeForward")) mat.SetFloat("_CullModeForward", 0f);
                }

                EditorUtility.SetDirty(mat);
                converted++;
            }

            Debug.Log($"[BockenemFreibadMapBuilder] Checked {mats.Count} material(s), converted {converted} to MG_Lit_Basic / MG_Lit_Basic_AlphaClip.");
            return mats;
        }

        private static void FixNormalMapsAndTextureSizes(Scene scene, HashSet<Material> mats)
        {
            var allMats = new List<Material>(mats);
            if (!string.IsNullOrWhiteSpace(scene.path))
            {
                allMats.AddRange(AssetDatabase.GetDependencies(scene.path, true)
                    .Select(AssetDatabase.LoadAssetAtPath<Material>)
                    .Where(m => m != null));
            }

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
                    Debug.Log($"[BockenemFreibadMapBuilder] Fixed NormalMap import type: {p.texturePath}");
                }
            }

            foreach (var mat in allMats)
            {
                if (mat == null) continue;
                foreach (var propName in new[] { "_BaseColorMap", "_MaskMap", "_NormalMap", "_BaseMap", "_MainTex" })
                {
                    if (!mat.HasProperty(propName)) continue;
                    var tex = mat.GetTexture(propName);
                    if (tex == null) continue;
                    string dep = AssetDatabase.GetAssetPath(tex);
                    if (string.IsNullOrWhiteSpace(dep) || !dep.StartsWith("Assets/", StringComparison.OrdinalIgnoreCase)) continue;
                    var ti = AssetImporter.GetAtPath(dep) as TextureImporter;
                    if (ti != null && ti.maxTextureSize > 4096)
                    {
                        ti.maxTextureSize = 4096;
                        ti.SaveAndReimport();
                        Debug.Log($"[BockenemFreibadMapBuilder] Clamped maxTextureSize to 4096: {dep}");
                    }
                }
            }
        }

        private static void RenderAllPreviewScreenshots()
        {
            Directory.CreateDirectory(BockenemOutDir);
            RenderPreviewScreenshot(Path.Combine(HdrpVerifyDir, "hdrp_pool_01_overview.png"), new Vector3(-24.0f, 15.5f, 14.5f), new Vector3(-37.5f, -1.2f, -1.5f), 50f, 1920, 1080);
            RenderPreviewScreenshot(Path.Combine(HdrpVerifyDir, "hdrp_pool_02_deep_end.png"), new Vector3(-36.8f, -0.6f, 5.2f), new Vector3(-36.8f, 0.8f, -11.5f), 56f, 1920, 1080);
            RenderPreviewScreenshot(Path.Combine(HdrpVerifyDir, "hdrp_pool_03_kiosk_slide.png"), new Vector3(-32.0f, 2.2f, -6.2f), new Vector3(-45.5f, 1.3f, 1.5f), 52f, 1920, 1080);
            RenderPreviewScreenshot(Path.Combine(HdrpVerifyDir, "hdrp_pool_04_shallow_ladder_kiddie.png"), new Vector3(-31.5f, 3.8f, 12.8f), new Vector3(-34.5f, -0.8f, 4.5f), 52f, 1920, 1080);
            RenderPreviewScreenshot(Path.Combine(HdrpVerifyDir, "hdrp_pool_05_skatepark_hidden.png"), new Vector3(-4.5f, 1.65f, -2.0f), new Vector3(-22.0f, 1.65f, -2.0f), 54f, 1920, 1080);
            RenderPreviewScreenshot(Path.Combine(HdrpVerifyDir, "hdrp_bockenem_hero.png"), new Vector3(-3.6f, 2.35f, -8.2f), new Vector3(3.2f, 1.45f, 7.2f), 52f, 1920, 1080);
            RenderPreviewScreenshot(Path.Combine(HdrpVerifyDir, "hdrp_forest_miniramp_01_hero.png"), new Vector3(-24.5f, 5.2f, 66.5f), new Vector3(-40.5f, 1.7f, 63.5f), 54f, 1920, 1080);
            RenderPreviewScreenshot(Path.Combine(HdrpVerifyDir, "hdrp_forest_miniramp_02_aerial.png"), new Vector3(-18.0f, 15.5f, 46.0f), new Vector3(-39.5f, 1.2f, 64.5f), 52f, 1920, 1080);

            // Photo-matched AAA visual verification gauntlet (user_ref01..user_ref03 + Konfetti/Waldbad + Overview)
            RenderPreviewScreenshot(Path.Combine(BockenemOutDir, "hdrp_bockenem_photo_quarter_spruce.png"), new Vector3(0.45f, 1.46f, -4.45f), new Vector3(3.45f, 1.66f, -12.35f), 42f, 1920, 1080);
            RenderPreviewScreenshot(Path.Combine(BockenemOutDir, "hdrp_bockenem_photo_pyramid.png"), new Vector3(-1.45f, 0.68f, 0.45f), new Vector3(3.05f, 1.30f, -11.96f), 34f, 1920, 1080);
            RenderPreviewScreenshot(Path.Combine(BockenemOutDir, "hdrp_bockenem_curb_macro.png"), new Vector3(-15.05f, 0.68f, -7.65f), new Vector3(-13.72f, 0.24f, -5.85f), 30f, 1920, 1080);
            RenderPreviewScreenshot(Path.Combine(BockenemOutDir, "hdrp_bockenem_konfetti_waldbad_check.png"), new Vector3(-18.5f, 22.0f, -24.0f), new Vector3(-7.0f, 1.2f, 0.5f), 62f, 1920, 1080);
            RenderPreviewScreenshot(Path.Combine(BockenemOutDir, "hdrp_bockenem_overview.png"), new Vector3(-15.5f, 11.4f, -16.5f), new Vector3(2.8f, 1.4f, 1.8f), 50f, 1920, 1080);

            Debug.Log($"[BockenemFreibadMapBuilder] Rendered 13 HDRP 1920x1080 verification PNGs to {HdrpVerifyDir} & {BockenemOutDir}");
        }

        private static void RenderPreviewScreenshot(string filename, Vector3 pos, Vector3 lookAt, float fov, int width, int height)
        {
            var camGo = new GameObject("TempPreviewCam");
            camGo.transform.position = pos;
            camGo.transform.LookAt(lookAt);
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = fov;
            cam.farClipPlane = 500f;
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
        }

        private static void EnsureGroundedSpawnLocation(Scene scene, Vector3 rayOrigin, Vector3[] fallbacks, Vector3 facingDir)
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
            var candidates = new List<Vector3> { rayOrigin };
            if (fallbacks != null) candidates.AddRange(fallbacks);

            Vector3 flatFacing = new Vector3(facingDir.x, 0f, facingDir.z);
            Quaternion rot = flatFacing.sqrMagnitude > 0.001f ? Quaternion.LookRotation(flatFacing.normalized, Vector3.up) : Quaternion.identity;

            foreach (var cand in candidates)
            {
                if (Physics.Raycast(cand, Vector3.down, out var hit, 60f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore))
                {
                    spawnGo.transform.position = hit.point;
                    spawnGo.transform.rotation = rot;
                    EditorUtility.SetDirty(spawnGo);
                    Debug.Log($"[BockenemFreibadMapBuilder] Placed grounded spawn in '{scene.name}' at {hit.point} (hit {hit.collider.name}), rot={rot.eulerAngles}");
                    return;
                }
            }

            spawnGo.transform.position = new Vector3(rayOrigin.x, 0f, rayOrigin.z);
            spawnGo.transform.rotation = rot;
            EditorUtility.SetDirty(spawnGo);
            Debug.LogWarning($"[BockenemFreibadMapBuilder] Raycast missed for spawn in '{scene.name}'; placed fallback at {spawnGo.transform.position}");
        }

        private static MapContentPackDefinition RegisterMapPack(MapBuildSpec spec)
        {
            var sceneAsset = AssetDatabase.LoadAssetAtPath<SceneAsset>(spec.ScenePath);
            var screenshotTex = AssetDatabase.LoadAssetAtPath<Texture2D>(spec.ScreenshotAssetPath);
            if (sceneAsset == null)
                throw new InvalidOperationException($"SceneAsset null for {spec.ScenePath}");
            if (screenshotTex == null)
                throw new InvalidOperationException($"Screenshot Texture2D null for {spec.ScreenshotAssetPath}");

            string packPath = $"{MapPackFolder}/{spec.MapName}.asset";
            var pack = AssetDatabase.LoadAssetAtPath<MapContentPackDefinition>(packPath);
            if (pack == null)
            {
                pack = ScriptableObject.CreateInstance<MapContentPackDefinition>();
                AssetDatabase.CreateAsset(pack, packPath);
            }

            pack.MapName = spec.MapName;
            pack.Scene = sceneAsset;
            pack.Screenshot = screenshotTex;
            pack.IncludeInBuild = true;
            pack.SetPublishTargetGame("BMXS");
            if (!string.IsNullOrWhiteSpace(spec.ModIoId))
                pack.SetModIdForGame("BMXS", spec.ModIoId);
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
                    bundleName = spec.BundleName,
                    includeInBuild = true,
                    screenshot = screenshotTex
                });
            }
            else
            {
                existingEntry.bundleName = spec.BundleName;
                existingEntry.includeInBuild = true;
                existingEntry.screenshot = screenshotTex;
            }
            EditorUtility.SetDirty(db);
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            return pack;
        }

        private static void BuildAndInstallMapBundle(MapBuildSpec spec, StringBuilder report)
        {
            MGBundleBuildPreparation.Prepare(new[] { spec.ScenePath });

            var tempRoot = Path.Combine(Path.GetTempPath(), "MashBoxSDK", "MapBuild", spec.BundleName, EditorUserBuildSettings.activeBuildTarget.ToString());
            if (Directory.Exists(tempRoot))
                Directory.Delete(tempRoot, true);
            Directory.CreateDirectory(tempRoot);

            var build = new AssetBundleBuild
            {
                assetBundleName = spec.BundleName,
                assetNames = new[] { spec.ScenePath }
            };

            var manifest = BuildPipeline.BuildAssetBundles(
                tempRoot,
                new[] { build },
                BuildAssetBundleOptions.ChunkBasedCompression,
                BuildTarget.StandaloneWindows64);

            if (manifest == null)
                throw new InvalidOperationException($"BuildPipeline.BuildAssetBundles returned null for {spec.MapName}");

            var mapFolder = Path.Combine(LocalBuildsRoot, spec.BundleName + "_map");
            if (Directory.Exists(mapFolder))
                Directory.Delete(mapFolder, true);
            Directory.CreateDirectory(mapFolder);

            string builtBundle = Path.Combine(tempRoot, spec.BundleName);
            string builtManifest = Path.Combine(tempRoot, spec.BundleName + ".manifest");
            string localBundle = Path.Combine(mapFolder, spec.BundleName + ".bundle");
            string localManifest = Path.Combine(mapFolder, spec.BundleName + ".manifest");
            string localPng = Path.Combine(mapFolder, spec.BundleName + ".png");

            File.Copy(builtBundle, localBundle, true);
            File.Copy(builtManifest, localManifest, true);
            if (File.Exists(spec.ScreenshotAssetPath))
                File.Copy(spec.ScreenshotAssetPath, localPng, true);

            long bundleSize = new FileInfo(localBundle).Length;
            var utf8NoBom = new UTF8Encoding(false);
            string manifestJson = "{\n  \"maps\": {\n    \"" + spec.BundleName + "\": { \"version\": 1, \"filename\": \"" + spec.BundleName + ".bundle\", \"size\": " + bundleSize + " }\n  }\n}\n";
            string versionJson = "{\n  \"versions\": {\n    \"" + spec.BundleName + "\": 1\n  }\n}\n";
            File.WriteAllText(Path.Combine(mapFolder, "manifest.json"), manifestJson, utf8NoBom);
            File.WriteAllText(Path.Combine(mapFolder, "version_log.json"), versionJson, utf8NoBom);

            // Install directly into BMX Streets Maps directory only for standalone maps (not integrated Bockenem sub-maps)
            if (spec.InstallToGame && !string.IsNullOrEmpty(spec.InstallDir))
            {
                if (Directory.Exists(spec.InstallDir))
                {
                    foreach (string stale in Directory.GetFiles(spec.InstallDir))
                        File.Delete(stale);
                }
                Directory.CreateDirectory(spec.InstallDir);
                string instBundle = Path.Combine(spec.InstallDir, spec.BundleName + ".bundle");
                string instManifest = Path.Combine(spec.InstallDir, spec.BundleName + ".manifest");
                string instPng = Path.Combine(spec.InstallDir, spec.BundleName + ".png");
                string instManifestJson = Path.Combine(spec.InstallDir, "manifest.json");
                string instVersionJson = Path.Combine(spec.InstallDir, "version_log.json");
                File.Copy(localBundle, instBundle, true);
                File.Copy(localManifest, instManifest, true);
                if (File.Exists(localPng))
                    File.Copy(localPng, instPng, true);
                File.Copy(Path.Combine(mapFolder, "manifest.json"), instManifestJson, true);
                File.Copy(Path.Combine(mapFolder, "version_log.json"), instVersionJson, true);

                // Repackage BockenemSkatepark_modio_pc.zip directly from the 5 installed files (100% SHA256 parity)
                if (File.Exists(BockenemModioZipPath)) File.Delete(BockenemModioZipPath);
                using (var zip = ZipFile.Open(BockenemModioZipPath, ZipArchiveMode.Create))
                {
                    zip.CreateEntryFromFile(instBundle, spec.BundleName + ".bundle", System.IO.Compression.CompressionLevel.Optimal);
                    zip.CreateEntryFromFile(instManifest, spec.BundleName + ".manifest", System.IO.Compression.CompressionLevel.Optimal);
                    if (File.Exists(instPng))
                        zip.CreateEntryFromFile(instPng, spec.BundleName + ".png", System.IO.Compression.CompressionLevel.Optimal);
                    zip.CreateEntryFromFile(instManifestJson, "manifest.json", System.IO.Compression.CompressionLevel.Optimal);
                    zip.CreateEntryFromFile(instVersionJson, "version_log.json", System.IO.Compression.CompressionLevel.Optimal);
                }
                long zipBytes = new FileInfo(BockenemModioZipPath).Length;

                Debug.Log($"[BUILD+INSTALL][OK][{spec.MapName}] {instBundle} ({bundleSize} bytes) | ZIP: {BockenemModioZipPath} ({zipBytes} bytes)");
                report.AppendLine($"LocalBundle: {localBundle} ({bundleSize} bytes)");
                report.AppendLine($"Installed: {instBundle} ({new FileInfo(instBundle).Length} bytes)");
                report.AppendLine($"ModIoZip: {BockenemModioZipPath} ({zipBytes} bytes)");
            }
            else
            {
                Debug.Log($"[BUILD][SKIP-GAME-INSTALL][{spec.MapName}] Built locally only (integrated in Bockenem Skatepark): {localBundle} ({bundleSize} bytes)");
                report.AppendLine($"LocalBundle: {localBundle} ({bundleSize} bytes)");
                report.AppendLine($"Installed: SKIPPED (integrated inside Bockenem Skatepark)");
            }

            if (Directory.Exists(tempRoot))
                Directory.Delete(tempRoot, true);
        }

        private const string BockenemModIoId = "6601855";

        [MenuItem("Tools/Luuke42/Preflight Bockenem for Mod.io (ID 6601855)")]
        public static void PrepareAndValidateBockenemForModIoPublish()
        {
            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");
            EditorPrefs.SetString("ModIo.ApiBase", "https://g-2835.modapi.io/v1");

            string packPath = $"{MapPackFolder}/Bockenem Skatepark.asset";
            var pack = AssetDatabase.LoadAssetAtPath<MapContentPackDefinition>(packPath);
            if (pack == null)
                throw new InvalidOperationException($"MapContentPackDefinition missing at {packPath}");

            pack.SetPublishTargetGame("BMXS");
            pack.SetModIdForGame("BMXS", BockenemModIoId);
            pack.StampMashBoxSdkVersion();
            EditorUtility.SetDirty(pack);
            AssetDatabase.SaveAssets();

            Scene scene = EditorSceneManager.OpenScene(BockenemScenePath, OpenSceneMode.Single);
            if (!scene.IsValid())
                throw new InvalidOperationException($"Failed to open scene: {BockenemScenePath}");

            int freibadCount = 0;
            int minirampCount = 0;
            int konfettiCount = 0;
            foreach (var root in scene.GetRootGameObjects())
            {
                foreach (var mr in root.GetComponentsInChildren<MeshRenderer>(false))
                {
                    if (!mr.enabled || !mr.gameObject.activeInHierarchy) continue;
                    string n = mr.gameObject.name.ToLowerInvariant();
                    if (n.Contains("freibad")) freibadCount++;
                    if (n.Contains("forest_miniramp")) minirampCount++;
                    if (n.Contains("konfetti")) konfettiCount++;
                }
            }
            Debug.Log($"[PREFLIGHT][ZONES][Bockenem Skatepark] active MeshRenderers: freibad={freibadCount}, forest_miniramp={minirampCount}, konfetti={konfettiCount}");
            if (freibadCount == 0 || minirampCount == 0 || konfettiCount == 0)
                throw new InvalidOperationException($"Missing expected zone geometry in {BockenemScenePath}: freibad={freibadCount}, forest_miniramp={minirampCount}, konfetti={konfettiCount}");

            int errCount = 0;
            int warnCount = 0;

            var issues = MapContentPackValidator.Validate(pack, forceOpenScene: true, includePerformanceScan: true);
            foreach (var issue in issues)
            {
                if (issue.Severity == MapValidationSeverity.Error)
                {
                    errCount++;
                    Debug.LogError($"[PREFLIGHT][ERROR][Bockenem Skatepark] {issue.Message}");
                }
                else
                {
                    warnCount++;
                    Debug.LogWarning($"[PREFLIGHT][WARN][Bockenem Skatepark] {issue.Message}");
                }
            }

            Debug.Log($"[PREFLIGHT][SUMMARY][Bockenem Skatepark] ModId={pack.GetModIdForGame("BMXS")} SdkVersion={pack.MashBoxSdkVersion} Errors={errCount} Warnings={warnCount}");
            if (errCount > 0)
                throw new InvalidOperationException($"Bockenem preflight validation failed with Errors={errCount}, Warnings={warnCount}.");
        }

        [MenuItem("Tools/Luuke42/Open MashBox SDK for Bockenem (Mod.io 6601855)")]
        public static void OpenMashBoxSdkGuiForPublish()
        {
            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");
            EditorPrefs.SetString("ModIo.ApiBase", "https://g-2835.modapi.io/v1");

            if (File.Exists(BockenemScenePath))
                EditorSceneManager.OpenScene(BockenemScenePath, OpenSceneMode.Single);

            string packPath = $"{MapPackFolder}/Bockenem Skatepark.asset";
            var pack = AssetDatabase.LoadAssetAtPath<MapContentPackDefinition>(packPath);
            if (pack != null)
            {
                pack.SetPublishTargetGame("BMXS");
                pack.SetModIdForGame("BMXS", BockenemModIoId);
                pack.StampMashBoxSdkVersion();
                EditorUtility.SetDirty(pack);
                AssetDatabase.SaveAssets();
                Selection.activeObject = pack;
            }

            EditorApplication.delayCall += () => EditorApplication.ExecuteMenuItem("MashBox/SDK");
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

        private static void PlacePopulaerHubbaLogo()
        {
            const string texPath = AssetRoot + "/output/textures/populaer_hubba_logo.png";
            if (!File.Exists(texPath)) return;

            MeshRenderer hubbaMr = null;
            foreach (MeshRenderer mr in UnityEngine.Object.FindObjectsOfType<MeshRenderer>(true))
            {
                if (mr.gameObject.name.ToLowerInvariant().Contains("funbox_hubba"))
                {
                    hubbaMr = mr;
                    break;
                }
            }
            if (hubbaMr == null) return;

            var ti = AssetImporter.GetAtPath(texPath) as TextureImporter;
            if (ti != null)
            {
                ti.textureType = TextureImporterType.Default;
                ti.sRGBTexture = true;
                ti.alphaIsTransparency = true;
                ti.wrapMode = TextureWrapMode.Clamp;
                ti.SaveAndReimport();
            }
            Texture2D tex = AssetDatabase.LoadAssetAtPath<Texture2D>(texPath);
            if (tex == null) return;

            Shader hdrpLit = Shader.Find("HDRP/Lit");
            if (hdrpLit == null) return;
            var mat = new Material(hdrpLit);
            mat.name = "Mat_Bockenem_PopulaerLogo";
            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", new Color(1f, 1f, 1f, 0.90f));
            if (mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", tex);
            if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", 0.14f);
            if (mat.HasProperty("_SurfaceType")) mat.SetFloat("_SurfaceType", 1f);
            if (mat.HasProperty("_BlendMode")) mat.SetFloat("_BlendMode", 0f);
            if (mat.HasProperty("_SrcBlend")) mat.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha);
            if (mat.HasProperty("_DstBlend")) mat.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha);
            if (mat.HasProperty("_ZWrite")) mat.SetFloat("_ZWrite", 0f);
            if (mat.HasProperty("_TransparentZWrite")) mat.SetFloat("_TransparentZWrite", 0f);
            mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            mat.renderQueue = 3000;
            Type hdMatType = FindType("UnityEditor.Rendering.HighDefinition.HDMaterial");
            hdMatType?.GetMethod("ValidateMaterial", BindingFlags.Public | BindingFlags.Static, null, new[] { typeof(Material) }, null)?.Invoke(null, new object[] { mat });
            AssetDatabase.DeleteAsset(AssetRoot + "/Mat_Bockenem_PopulaerLogo.mat");
            AssetDatabase.CreateAsset(mat, AssetRoot + "/Mat_Bockenem_PopulaerLogo.mat");

            Bounds b = hubbaMr.bounds;
            GameObject quad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            quad.name = "Bockenem_PopulaerHubbaLogo";
            UnityEngine.Object.DestroyImmediate(quad.GetComponent<Collider>());
            quad.transform.position = new Vector3(b.min.x - 0.008f, b.max.y - 0.21f, b.center.z + 0.15f);
            quad.transform.rotation = Quaternion.Euler(0f, 90f, 0f);
            quad.transform.localScale = new Vector3(0.56f, 0.26f, 1f);
            var mrq = quad.GetComponent<MeshRenderer>();
            mrq.sharedMaterial = mat;
            mrq.shadowCastingMode = ShadowCastingMode.Off;
        }

        private static void PlaceButterflyGraffitiOnNorthQuarter()
        {
            const string texPath = AssetRoot + "/output/textures/bockenem_butterfly_graffiti.png";
            if (!File.Exists(texPath)) return;

            MeshRenderer targetMr = null;
            foreach (MeshRenderer mr in UnityEngine.Object.FindObjectsOfType<MeshRenderer>(true))
            {
                if (mr.gameObject.name.ToLowerInvariant().Contains("north_populaer_rollin"))
                {
                    targetMr = mr;
                    break;
                }
            }
            if (targetMr == null) return;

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

            Shader hdrpLit = Shader.Find("HDRP/Lit");
            if (hdrpLit == null) return;
            var mat = new Material(hdrpLit);
            mat.name = "Mat_Bockenem_ButterflyGraffiti";
            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", new Color(0.12f, 0.12f, 0.12f, 0.96f));
            if (mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", tex);
            if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", 0.14f);
            if (mat.HasProperty("_SurfaceType")) mat.SetFloat("_SurfaceType", 1f);
            if (mat.HasProperty("_BlendMode")) mat.SetFloat("_BlendMode", 0f);
            if (mat.HasProperty("_SrcBlend")) mat.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha);
            if (mat.HasProperty("_DstBlend")) mat.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha);
            if (mat.HasProperty("_ZWrite")) mat.SetFloat("_ZWrite", 0f);
            if (mat.HasProperty("_TransparentZWrite")) mat.SetFloat("_TransparentZWrite", 0f);
            mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            mat.renderQueue = 3000;
            Type hdMatType = FindType("UnityEditor.Rendering.HighDefinition.HDMaterial");
            hdMatType?.GetMethod("ValidateMaterial", BindingFlags.Public | BindingFlags.Static, null, new[] { typeof(Material) }, null)?.Invoke(null, new object[] { mat });
            AssetDatabase.DeleteAsset(AssetRoot + "/Mat_Bockenem_ButterflyGraffiti.mat");
            AssetDatabase.CreateAsset(mat, AssetRoot + "/Mat_Bockenem_ButterflyGraffiti.mat");

            Bounds b = targetMr.bounds;
            float flatZMin = b.max.z;
            float flatZMax = b.min.z;
            float wallHeight = b.size.y;
            MeshFilter mf = targetMr.GetComponent<MeshFilter>();
            if (mf != null && mf.sharedMesh != null)
            {
                Transform tr = targetMr.transform;
                foreach (Vector3 lv in mf.sharedMesh.vertices)
                {
                    Vector3 wv = tr.TransformPoint(lv);
                    if (wv.x <= b.min.x + 0.08f && wv.y >= b.min.y + wallHeight * 0.88f)
                    {
                        if (wv.z < flatZMin) flatZMin = wv.z;
                        if (wv.z > flatZMax) flatZMax = wv.z;
                    }
                }
            }
            if (flatZMin >= flatZMax)
            {
                flatZMin = b.max.z - b.size.z * 0.42f;
                flatZMax = b.max.z - 0.15f;
            }
            float quadW = Mathf.Clamp((flatZMax - flatZMin) * 1.15f, 1.35f, 2.25f);
            float quadH = Mathf.Clamp(wallHeight * 0.62f, 0.85f, 1.18f);
            float quadCenterZ = flatZMax - quadW * 0.50f - 0.12f;
            float quadCenterY = b.min.y + 0.24f + quadH * 0.5f;

            GameObject quad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            quad.name = "Bockenem_ButterflyBMX_Graffiti";
            UnityEngine.Object.DestroyImmediate(quad.GetComponent<Collider>());
            quad.transform.position = new Vector3(b.min.x - 0.008f, quadCenterY, quadCenterZ);
            quad.transform.rotation = Quaternion.Euler(0f, 90f, 0f);
            quad.transform.localScale = new Vector3(quadW, quadH, 1f);
            var mrq = quad.GetComponent<MeshRenderer>();
            mrq.sharedMaterial = mat;
            mrq.shadowCastingMode = ShadowCastingMode.Off;
        }

        private static void ApplyPhotorealisticDaylightLighting(Vector3 sunForward, string profilePath)
        {
            Light sun = null;
            foreach (Light l in UnityEngine.Object.FindObjectsOfType<Light>(true))
            {
                if (l.type == LightType.Directional) { sun = l; break; }
            }
            if (sun == null)
            {
                sun = new GameObject("Directional Light").AddComponent<Light>();
                sun.type = LightType.Directional;
            }
            sun.lightmapBakeType = LightmapBakeType.Realtime;
            sun.transform.rotation = Quaternion.LookRotation(sunForward.normalized, Vector3.up);
            sun.color = new Color(1.0f, 0.992f, 0.975f, 1.0f);
            sun.useColorTemperature = true;
            sun.colorTemperature = 6200f;
            sun.shadows = LightShadows.Soft;
            sun.intensity = 100000f;
            RenderSettings.sun = sun;

            Type hdLightType = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalLightData");
            if (hdLightType != null)
            {
                Component hdLight = sun.GetComponent(hdLightType) ?? sun.gameObject.AddComponent(hdLightType);
                Type lightUnitType = FindType("UnityEngine.Rendering.HighDefinition.LightUnit");
                MethodInfo setIntensityWithUnit = lightUnitType != null
                    ? hdLightType.GetMethod("SetIntensity", new[] { typeof(float), lightUnitType })
                    : null;
                if (setIntensityWithUnit != null && lightUnitType != null)
                {
                    object luxEnum = Enum.Parse(lightUnitType, "Lux");
                    setIntensityWithUnit.Invoke(hdLight, new object[] { 100000f, luxEnum });
                }
                SetMember(hdLight, "interactsWithSky", true);
                var soLight = new SerializedObject(hdLight);
                SerializedProperty pUseOvr = soLight.FindProperty("m_ShadowResolution.m_UseOverride");
                SerializedProperty pLevel = soLight.FindProperty("m_ShadowResolution.m_Level");
                SerializedProperty pOvrVal = soLight.FindProperty("m_ShadowResolution.m_Override");
                if (pUseOvr != null) pUseOvr.boolValue = false;
                if (pLevel != null) pLevel.intValue = 3;
                if (pOvrVal != null) pOvrVal.intValue = 2048;
                SerializedProperty pCsUse = soLight.FindProperty("m_UseContactShadow.m_UseOverride");
                SerializedProperty pCsVal = soLight.FindProperty("m_UseContactShadow.m_Override");
                if (pCsUse != null) pCsUse.boolValue = true;
                if (pCsVal != null) pCsVal.boolValue = true;
                soLight.ApplyModifiedPropertiesWithoutUndo();
                EditorUtility.SetDirty(hdLight);
            }
            EditorUtility.SetDirty(sun);

            Type volumeType = FindType("UnityEngine.Rendering.Volume");
            if (volumeType != null)
            {
                foreach (UnityEngine.Object oldV in UnityEngine.Object.FindObjectsOfType(volumeType, true))
                    UnityEngine.Object.DestroyImmediate(((Component)oldV).gameObject);
            }
            Type staticSkyType = FindType("UnityEngine.Rendering.HighDefinition.StaticLightingSky");
            if (staticSkyType != null)
            {
                foreach (UnityEngine.Object oldS in UnityEngine.Object.FindObjectsOfType(staticSkyType, true))
                    UnityEngine.Object.DestroyImmediate(((Component)oldS).gameObject);
            }

            Type profileType = FindType("UnityEngine.Rendering.VolumeProfile");
            Type visEnvType = FindType("UnityEngine.Rendering.HighDefinition.VisualEnvironment");
            Type pbsSkyType = FindType("UnityEngine.Rendering.HighDefinition.PhysicallyBasedSky");
            Type cloudLayerType = FindType("UnityEngine.Rendering.HighDefinition.CloudLayer");
            Type volCloudsType = FindType("UnityEngine.Rendering.HighDefinition.VolumetricClouds");
            Type giType = FindType("UnityEngine.Rendering.HighDefinition.GlobalIllumination");
            Type shadowSettingsType = FindType("UnityEngine.Rendering.HighDefinition.HDShadowSettings");
            Type fogType = FindType("UnityEngine.Rendering.HighDefinition.Fog");
            Type exposureType = FindType("UnityEngine.Rendering.HighDefinition.Exposure");
            Type tonemapType = FindType("UnityEngine.Rendering.HighDefinition.Tonemapping");
            Type colorAdjType = FindType("UnityEngine.Rendering.HighDefinition.ColorAdjustments");
            Type wbType = FindType("UnityEngine.Rendering.HighDefinition.WhiteBalance");
            Type vigType = FindType("UnityEngine.Rendering.HighDefinition.Vignette");
            Type bloomType = FindType("UnityEngine.Rendering.HighDefinition.Bloom");
            Type smhType = FindType("UnityEngine.Rendering.HighDefinition.ShadowsMidtonesHighlights");
            Type aoType = FindType("UnityEngine.Rendering.HighDefinition.ScreenSpaceAmbientOcclusion");
            Type indType = FindType("UnityEngine.Rendering.HighDefinition.IndirectLightingController");

            var volGo = new GameObject("Global Volume");
            Component volComp = volGo.AddComponent(volumeType);
            SetMember(volComp, "isGlobal", true);
            SetMember(volComp, "priority", 100f);
            SetMember(volComp, "weight", 1.0f);

            AssetDatabase.DeleteAsset(profilePath);
            ScriptableObject profile = ScriptableObject.CreateInstance(profileType);
            AssetDatabase.CreateAsset(profile, profilePath);

            MethodInfo addMethod = profileType.GetMethod("Add", new[] { typeof(Type), typeof(bool) });
            object AddClean(Type t)
            {
                var comp = (ScriptableObject)addMethod.Invoke(profile, new object[] { t, false });
                comp.hideFlags = HideFlags.HideInInspector | HideFlags.HideInHierarchy;
                AssetDatabase.AddObjectToAsset(comp, profile);
                return comp;
            }

            object visEnv = AddClean(visEnvType);
            SetVolumeParam(visEnv, "skyType", 4);
            SetVolumeParam(visEnv, "skyAmbientMode", 1);
            SetVolumeParam(visEnv, "cloudType", 0);

            if (volCloudsType != null)
            {
                object vc = AddClean(volCloudsType);
                SetVolumeParam(vc, "enable", false);
                SetVolumeParam(vc, "shadows", false);
            }
            if (cloudLayerType != null)
            {
                object cl = AddClean(cloudLayerType);
                SetVolumeParam(cl, "opacity", 0.0f);
                SetVolumeParam(cl, "shadowMultiplier", 0.0f);
            }

            object pbs = AddClean(pbsSkyType);
            SetVolumeParam(pbs, "groundTint", new Color(0.38f, 0.39f, 0.38f, 1.0f));
            SetVolumeParam(pbs, "exposure", 0.0f);
            SetVolumeParam(pbs, "aerosolDensity", 0.0085f);

            if (giType != null)
            {
                object gi = AddClean(giType);
                SetVolumeParam(gi, "enable", true);
            }

            if (shadowSettingsType != null)
            {
                object ss = AddClean(shadowSettingsType);
                SetVolumeParam(ss, "maxShadowDistance", 160.0f);
                SetVolumeParam(ss, "cascadeShadowSplitCount", 4);
            }

            object fog = AddClean(fogType);
            SetVolumeParam(fog, "enabled", false);

            object exp = AddClean(exposureType);
            SetVolumeParam(exp, "mode", "Fixed");
            SetVolumeParam(exp, "fixedExposure", 12.82f);
            SetVolumeParam(exp, "compensation", 0.0f);

            object tm = AddClean(tonemapType);
            SetVolumeParam(tm, "mode", "ACES");

            object ca = AddClean(colorAdjType);
            SetVolumeParam(ca, "postExposure", 0.0f);
            SetVolumeParam(ca, "contrast", 5.0f);
            SetVolumeParam(ca, "saturation", 0.0f);
            SetVolumeParam(ca, "hueShift", 0.0f);
            SetVolumeParam(ca, "colorFilter", Color.white);

            object wb = AddClean(wbType);
            SetVolumeParam(wb, "temperature", 0.5f);
            SetVolumeParam(wb, "tint", 0.0f);

            object vg = AddClean(vigType);
            SetVolumeParam(vg, "intensity", 0.0f);

            if (bloomType != null)
            {
                object bl = AddClean(bloomType);
                SetVolumeParam(bl, "intensity", 0.10f);
                SetVolumeParam(bl, "threshold", 1.20f);
            }

            if (smhType != null)
            {
                object smh = AddClean(smhType);
                SetVolumeParam(smh, "shadows", new Vector4(1.00f, 1.00f, 1.00f, 0.05f));
                SetVolumeParam(smh, "midtones", new Vector4(1f, 1f, 1f, 0f));
                SetVolumeParam(smh, "highlights", new Vector4(1f, 1f, 1f, 0f));
            }

            if (aoType != null)
            {
                object ao = AddClean(aoType);
                SetVolumeParam(ao, "intensity", 0.42f);
                SetVolumeParam(ao, "radius", 1.4f);
            }

            if (indType != null)
            {
                object ic = AddClean(indType);
                SetVolumeParam(ic, "indirectDiffuseLightingMultiplier", 1.15f);
                SetVolumeParam(ic, "reflectionLightingMultiplier", 1.0f);
            }

            SetMember(volComp, "sharedProfile", profile);
            EditorUtility.SetDirty(profile);
            EditorUtility.SetDirty(volComp);

            if (staticSkyType != null)
            {
                var skyGo = new GameObject("StaticLightingSky");
                Component skyComp = skyGo.AddComponent(staticSkyType);
                var soSky = new SerializedObject(skyComp);
                SerializedProperty pProf = soSky.FindProperty("m_Profile");
                SerializedProperty pSkyId = soSky.FindProperty("m_StaticLightingSkyUniqueID");
                SerializedProperty pCloudId = soSky.FindProperty("m_StaticLightingCloudsUniqueID");
                SerializedProperty pVolCloud = soSky.FindProperty("m_StaticLightingVolumetricClouds");
                if (pProf != null) pProf.objectReferenceValue = profile;
                if (pSkyId != null) pSkyId.intValue = 4;
                if (pCloudId != null) pCloudId.intValue = 0;
                if (pVolCloud != null) pVolCloud.boolValue = false;
                soSky.ApplyModifiedPropertiesWithoutUndo();
                EditorUtility.SetDirty(skyComp);
            }
            AssetDatabase.SaveAssets();
        }

        private static void EnsureLinearAndHdrp()
        {
            if (PlayerSettings.colorSpace != ColorSpace.Linear)
            {
                PlayerSettings.colorSpace = ColorSpace.Linear;
                AssetDatabase.SaveAssets();
            }

            Type hdrpAssetType = FindType("UnityEngine.Rendering.HighDefinition.HDRenderPipelineAsset");
            if (hdrpAssetType == null) return;

            string assetPath = AssetRoot + "/Bockenem_HDRPAsset.asset";
            RenderPipelineAsset rpAsset = AssetDatabase.LoadAssetAtPath<RenderPipelineAsset>(assetPath);
            if (rpAsset == null)
            {
                rpAsset = (RenderPipelineAsset)ScriptableObject.CreateInstance(hdrpAssetType);
                Directory.CreateDirectory(AssetRoot);
                AssetDatabase.CreateAsset(rpAsset, assetPath);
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
