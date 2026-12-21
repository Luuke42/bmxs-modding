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

namespace Luuke42.HarzrollBMXHalle.Editor
{
    /// <summary>
    /// End-to-end Unity 2022.3.62f2 HDRP + MashBox SDK builder for
    /// Harzroll BMX Halle (Halberstadt).
    ///
    /// Photo-matched 2K/1K PBR overhaul:
    ///   - Warm lived-in birch plywood (2K) + ridden plywood floor (2K) + dark phenolic decks (1K)
    ///   - Signature golden-ochre knotty pine side panels (Seekiefer, 2K)
    ///   - German industrial red-terracotta clinker brick walls (2K) + corrugated steel gable (1K)
    ///   - Glossy crinkled white foil insulation ceiling (1K, smoothness 0.72)
    ///   - Luminous frosted industrial factory north windows with dark mullions & X-bracing (2K)
    ///   - Natural tumbled beige/sage/khaki/grey open-cell foam pit blocks (1K, non-colliding)
    ///   - Signature reference murals/decals: north-wall panoramic crimson HARZROLL mural,
    ///     west-wall HARZ PIT spray stencil w/ heart dot & arrow, rustic wooden barn double door,
    ///     and surface-hugging HARZROLL lip stencils on spine & foampit kicker.
    ///   - Official MashBox SDK shader enforcement (MG_Lit_Basic / MG_Lit_Basic_AlphaClip),
    ///     MapContentPackValidator (Errors=0, Warnings=0), 4 HDRP 1920x1080 PNGs, ChunkBasedCompression
    ///     AssetBundle installed to Documents\BMX Streets\Maps\HarzrollBMXHalle\.
    /// </summary>
    public static class HarzrollHdrpMapBuilder
    {
        private const string MapName = "Harzroll BMX Halle";
        private const string BundleName = "harzroll_bmx_halle";
        private const string InstallFileBase = "harzroll bmx halle";
        private const string SourceOutputDir = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/harzroll-bmx-halle/output";
        private const string AssetRoot = "Assets/HarzrollBMXHalle";
        private const string OutputDir = AssetRoot + "/output";
        private const string MeshPath = OutputDir + "/harzroll_bmx_halle.obj";
        private const string TexDir = OutputDir + "/textures";
        private const string GrindSplinesPath = OutputDir + "/grind_splines.json";
        private const string IndoorEnvTexPath = TexDir + "/harzroll_indoor_env.png";
        private const string MaterialsFolder = AssetRoot + "/Materials";
        private const string MapPackFolder = "Assets/Content/Map Pack Data";
        private const string SpawnPrefabPath = "Packages/com.mg.mashbox.sdk/Runtime/Maps/[MashBox] Spawn Location.prefab";
        private const string GrindPhysicMaterialPath = AssetRoot + "/BMX_GrindMetal.physicMaterial";
        private const int GrindLayer = 0; // Official BMX Streets 2.0 grind colliders + MBSplineComponent live on Default (0)
        private const string ScenePath = AssetRoot + "/HarzrollBMXHalle.unity";
        private const string ThumbAssetPath = AssetRoot + "/Harzroll BMX Halle.png";
        private const string IndoorProfilePath = AssetRoot + "/Harzroll_HDRP_IndoorProfile.asset";
        private const string HdrpAssetPath = AssetRoot + "/Harzroll_HDRPAsset.asset";

        private const string HdrpVerifyDir = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/harzroll-bmx-halle/output/hdrp_verify";
        private const string RepoThumbPath = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/harzroll-bmx-halle/output/Harzroll BMX Halle.png";
        private const string ModioZipPath = SourceOutputDir + "/HarzrollBMXHalle_modio_pc.zip";
        private const string LocalBuildsRoot = "C:/Users/roese/Documents/Modding/MashBoxMapsProject/LocalMapBuilds";
        private const string InstallDir = "C:/Users/roese/Documents/BMX Streets/Maps/HarzrollBMXHalle";

        // Bright daylight-window + warm overhead hall lighting calibrated for Fixed Exposure 9.25 EV
        private const float FixedExposureEV100 = 9.25f;
        private const float IndoorSkyEV = 10.25f;
        private const float WindowSunLux = 4200f;
        private const float CeilingLumens = 380000f;
        private const float WindowFillLumens = 460000f;
        private const float VolumePriority = 10000f;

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

        [Serializable]
        private class SpawnInfo
        {
            public float x = 0f;
            public float y = 0f;
            public float z = 0f;
            public float yaw_deg = -90f;
        }

        [Serializable]
        private class MapInfo
        {
            public float map_scale = 1.15f;
            public SpawnInfo spawn_point = new SpawnInfo();
            public GrindSpline[] grind_splines = Array.Empty<GrindSpline>();
        }

        [MenuItem("Tools/Luuke42/Build & Install Harzroll BMX Halle (HDRP)")]
        public static void BuildAndInstallAll()
        {
            Directory.CreateDirectory(HdrpVerifyDir);
            Directory.CreateDirectory(LocalBuildsRoot);
            EnsureFolderExists("Assets/Content");
            EnsureFolderExists(MapPackFolder);
            EnsureFolderExists(AssetRoot);
            EnsureFolderExists(MaterialsFolder);

            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");
            EditorPrefs.SetString("ModIo.ApiBase", "https://g-2835.modapi.io/v1");

            var report = new StringBuilder();
            report.AppendLine("=== HARZROLL BMX HALLE (HALBERSTADT) HDRP BUILD REPORT ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");

            // 0. Sync fresh OBJ, grind_splines.json & 2K/1K PBR textures from repo into Assets/
            SyncSourceOutput();
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            if (!File.Exists(MeshPath))
                throw new FileNotFoundException($"Expected OBJ at {MeshPath}");

            // 1. Ensure Linear color space & HDRP pipeline asset
            EnsureLinearAndHdrp();

            // 2. Import OBJ preserving smoothed ramp normals & readable mesh
            var modelImp = AssetImporter.GetAtPath(MeshPath) as ModelImporter;
            if (modelImp != null)
            {
                modelImp.globalScale = 1.0f;
                modelImp.isReadable = true;
                modelImp.addCollider = false;
                modelImp.importNormals = ModelImporterNormals.Import;
                modelImp.generateSecondaryUV = true;
                modelImp.secondaryUVPackMargin = 4.0f;
                modelImp.SaveAndReimport();
            }

            // 3. Create clean new scene
            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            MapInfo info = ReadMapInfo();

            // 4. Instantiate hall mesh root
            GameObject prefab = AssetDatabase.LoadAssetAtPath<GameObject>(MeshPath);
            if (prefab == null)
                throw new InvalidOperationException($"Failed to load OBJ prefab at {MeshPath}");
            GameObject park = (GameObject)PrefabUtility.InstantiatePrefab(prefab, scene);
            park.name = "HarzrollBMXHalle_Root";
            park.transform.position = Vector3.zero;
            park.transform.rotation = Quaternion.identity;

            // 5. Build 2K/1K PBR + graphic decal materials & assign + MeshColliders (skip scenery_foampit_cubes & flatbar rail bar!)
            var materials = BuildAllMaterials();
            PhysicMaterial grindMat = GetOrCreateGrindPhysicMaterial();
            int colliderCount = AssignMaterialsAndColliders(park, materials, grindMat, out int railBarSkipped, out int railPostCols, out int lowFrictionMeshCols);
            Debug.Log($"[HarzrollHdrpBuilder] Assigned {materials.Count} materials, created {colliderCount} MeshCollider(s), lowFrictionMeshCols={lowFrictionMeshCols}, railBarsSkipped={railBarSkipped}, railPostCols={railPostCols}.");
            report.AppendLine($"Materials: {materials.Count}, MeshColliders: {colliderCount}");

            // 6. Place signature reference murals, HARZ PIT brick stencil, wooden barn door & lip stencils
            PlaceReferenceDecals(scene, park, materials);

            // 7. Create SplineContainer + MBSplineComponent + smooth low-friction (0.02) rail BoxCollider & recessed CapsuleColliders
            GrindBuildStats grindStats = CreateGrindColliders(scene, info, grindMat);
            grindStats.RailBarSkippedCount = railBarSkipped;
            grindStats.RailPostColliderCount = railPostCols;
            grindStats.LowFrictionMeshColliderCount = lowFrictionMeshCols;
            AppendGrindStatsToReport(report, grindStats);

            // 8. Setup bright indoor HDRP lighting (frosted north windows + 18 ceiling LEDs + Volume)
            SetupIndoorLights(scene);
            SetupIndoorHdrpVolume(scene);

            // 9. Baked ReflectionProbes (ViaScripting, res 128, boxProjection)
            EnsureBakedReflectionProbes(scene);

            // 10. Strip stray Cameras, AudioListeners & unbaked LightProbeGroups
            StripCamerasAudioAndLightProbes(scene);

            // 11. Enforce official MashBox SDK shaders & restore emissive / double-sided flags
            HashSet<Material> sceneMaterials = ExtractAndEnforceMaterials(scene);
            RestorePostEnforcementMaterialProps(materials);
            FixNormalMapsAndTextureSizes(scene, sceneMaterials);

            // 12. Place grounded [MashBox] Spawn Location.prefab
            Vector3 spawnOrigin = new Vector3(info.spawn_point.x, 4.0f, info.spawn_point.z);
            float yawRad = info.spawn_point.yaw_deg * Mathf.Deg2Rad;
            Vector3 spawnFacing = new Vector3(Mathf.Sin(yawRad), 0f, Mathf.Cos(yawRad));
            EnsureGroundedSpawnLocation(
                scene,
                spawnOrigin,
                new[]
                {
                    new Vector3(-12.0f, 4.0f, 0.0f),
                    new Vector3(0.0f, 4.0f, -6.5f),
                    new Vector3(-5.0f, 4.0f, -2.0f)
                },
                spawnFacing);

            // 13. Audit missing scripts
            int missingScripts = 0;
            foreach (var root in scene.GetRootGameObjects())
            {
                foreach (var t in root.GetComponentsInChildren<Transform>(true))
                    missingScripts += GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(t.gameObject);
            }
            report.AppendLine($"MissingScripts: {missingScripts}");
            if (missingScripts > 0)
                throw new InvalidOperationException($"Scene contains {missingScripts} missing script(s)!");

            // 14. Save scene & render 4 HDRP 1920x1080 verification PNGs
            EditorSceneManager.MarkSceneDirty(scene);
            if (!EditorSceneManager.SaveScene(scene, ScenePath))
                throw new InvalidOperationException($"Failed to save scene: {ScenePath}");
            AssetDatabase.SaveAssets();

            RenderAllPreviewScreenshots();

            string heroSrc = Path.Combine(HdrpVerifyDir, "01_hall_wide_windows.png");
            File.Copy(heroSrc, ThumbAssetPath, true);
            File.Copy(heroSrc, RepoThumbPath, true);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            ConfigureThumbnailImport(ThumbAssetPath);

            // 15. Register MapContentPackDefinition + MapContentDatabase & validate (0 Errors, 0 Warnings)
            MapContentPackDefinition pack = RegisterMapPack();
            var issues = MapContentPackValidator.Validate(pack, forceOpenScene: true, includePerformanceScan: true);
            int errCount = 0;
            int warnCount = 0;
            foreach (var issue in issues)
            {
                if (issue.Severity == MapValidationSeverity.Error)
                {
                    errCount++;
                    Debug.LogError($"[VALIDATE][ERROR][{MapName}] {issue.Message}");
                    report.AppendLine($"[ERROR] {issue.Message}");
                }
                else
                {
                    warnCount++;
                    Debug.LogWarning($"[VALIDATE][WARN][{MapName}] {issue.Message}");
                    report.AppendLine($"[WARN] {issue.Message}");
                }
            }
            Debug.Log($"[VALIDATE][SUMMARY][{MapName}] Errors={errCount} Warnings={warnCount}");
            report.AppendLine($"ValidationSummary: Errors={errCount}, Warnings={warnCount}");

            string reportPath = Path.Combine(LocalBuildsRoot, "harzroll_hdrp_build_report.txt");
            if (errCount > 0 || warnCount > 0)
            {
                File.WriteAllText(reportPath, report.ToString(), Encoding.UTF8);
                if (errCount > 0)
                    throw new InvalidOperationException($"MapContentPackValidator failed with Errors={errCount}, Warnings={warnCount}. See {reportPath}");
            }

            // 16. Build ChunkBasedCompression AssetBundle & install to Documents\BMX Streets\Maps\HarzrollBMXHalle\
            BuildAndInstallMapBundle(report);

            AssetDatabase.SaveAssets();
            File.WriteAllText(reportPath, report.ToString(), Encoding.UTF8);
            Debug.Log($"[HarzrollHdrpBuilder] ===== ALL DONE! Report: {reportPath} =====");
        }

        private static void SyncSourceOutput()
        {
            string dstOut = Path.GetFullPath(OutputDir);
            string dstTex = Path.GetFullPath(TexDir);
            Directory.CreateDirectory(dstOut);
            Directory.CreateDirectory(dstTex);

            foreach (var f in new[] { "harzroll_bmx_halle.obj", "grind_splines.json" })
            {
                string src = Path.Combine(SourceOutputDir, f);
                if (File.Exists(src))
                    File.Copy(src, Path.Combine(dstOut, f), true);
            }

            string srcTexDir = Path.Combine(SourceOutputDir, "textures");
            foreach (var srcFile in Directory.GetFiles(srcTexDir, "*.png"))
            {
                File.Copy(srcFile, Path.Combine(dstTex, Path.GetFileName(srcFile)), true);
            }
        }

        // =====================================================================
        // Materials, Colliders & Reference Decals
        // =====================================================================

        private static Dictionary<string, Material> BuildAllMaterials()
        {
            var mats = new Dictionary<string, Material>(StringComparer.Ordinal);

            mats["Mat_HZ_BirchPlywood"] = CreatePbrMaterial("Mat_HZ_BirchPlywood", "birch_plywood", new Vector2(0.80f, 0.80f), 0.0f, 0.46f, 0.95f);
            mats["Mat_HZ_PlywoodFloor"] = CreatePbrMaterial("Mat_HZ_PlywoodFloor", "plywood_floor", new Vector2(0.75f, 0.75f), 0.0f, 0.44f, 0.95f);
            mats["Mat_HZ_DeckPhenolic"] = CreatePbrMaterial("Mat_HZ_DeckPhenolic", "deck_phenolic", new Vector2(0.90f, 0.90f), 0.0f, 0.40f, 1.00f);
            mats["Mat_HZ_RawWood"] = CreatePbrMaterial("Mat_HZ_RawWood", "raw_wood_side", new Vector2(0.70f, 0.70f), 0.0f, 0.28f, 1.15f);
            mats["Mat_HZ_BrickWall"] = CreatePbrMaterial("Mat_HZ_BrickWall", "brick_wall", new Vector2(0.80f, 0.80f), 0.0f, 0.18f, 1.25f);
            mats["Mat_HZ_CorrugatedSteel"] = CreatePbrMaterial("Mat_HZ_CorrugatedSteel", "corrugated_steel", new Vector2(0.85f, 0.85f), 0.78f, 0.46f, 1.15f);
            mats["Mat_HZ_CeilingWhite"] = CreatePbrMaterial("Mat_HZ_CeilingWhite", "ceiling_white", new Vector2(0.55f, 0.55f), 0.0f, 0.72f, 1.20f);
            mats["Mat_HZ_OrangeWall"] = CreatePbrMaterial("Mat_HZ_OrangeWall", "orange_wall_panel", new Vector2(0.80f, 0.80f), 0.0f, 0.36f, 0.95f);
            mats["Mat_HZ_FrostedWindow"] = CreatePbrMaterial("Mat_HZ_FrostedWindow", "frosted_window", new Vector2(0.55f, 0.55f), 0.0f, 0.76f, 0.85f);
            mats["Mat_HZ_FoamCubes"] = CreatePbrMaterial("Mat_HZ_FoamCubes", "foam_cubes", new Vector2(1.10f, 1.10f), 0.0f, 0.08f, 1.25f);
            mats["Mat_HZ_CopingSteel"] = CreatePbrMaterial("Mat_HZ_CopingSteel", "coping_steel", new Vector2(1.35f, 1.35f), 0.88f, 0.68f, 0.75f);
            mats["Mat_HZ_EmissiveLamp"] = CreateSimpleMaterial("Mat_HZ_EmissiveLamp", new Color(1.0f, 0.97f, 0.90f), 0.0f, 0.25f);

            // Reference murals & graphic decals
            mats["Mat_HZ_WallMural"] = CreateGraphicMaterial("Mat_HZ_WallMural", "harzroll_wall_mural.png", 0.32f, alphaClip: false, doubleSided: true);
            mats["Mat_HZ_HarzPit"] = CreateGraphicMaterial("Mat_HZ_HarzPit", "harzpit_graffiti.png", 0.16f, alphaClip: true, doubleSided: true);
            mats["Mat_HZ_RampStencil"] = CreateGraphicMaterial("Mat_HZ_RampStencil", "harzroll_ramp_stencil.png", 0.24f, alphaClip: true, doubleSided: true);
            mats["Mat_HZ_BarnDoor"] = CreateGraphicMaterial("Mat_HZ_BarnDoor", "harzroll_barn_door.png", 0.26f, alphaClip: false, doubleSided: true);
            return mats;
        }

        private static void RestorePostEnforcementMaterialProps(Dictionary<string, Material> mats)
        {
            if (mats.TryGetValue("Mat_HZ_EmissiveLamp", out var lampMat))
                ApplyMgEmissive(lampMat, null, new Color(1.0f, 0.95f, 0.86f), 4.8f, exposureWeight: 0.0f);

            if (mats.TryGetValue("Mat_HZ_FrostedWindow", out var winMat))
            {
                Texture2D winAlb = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/frosted_window_albedo.png");
                ApplyMgEmissive(winMat, winAlb, new Color(0.92f, 0.96f, 1.0f), 3.2f, exposureWeight: 0.0f, tiling: new Vector2(0.55f, 0.55f));
            }

            foreach (var key in new[] { "Mat_HZ_WallMural", "Mat_HZ_HarzPit", "Mat_HZ_RampStencil", "Mat_HZ_BarnDoor" })
            {
                if (mats.TryGetValue(key, out var m))
                {
                    if (m.HasProperty("_DoubleSidedEnable")) m.SetFloat("_DoubleSidedEnable", 1f);
                    if (m.HasProperty("_CullMode")) m.SetFloat("_CullMode", 0f);
                    if (m.HasProperty("_CullModeForward")) m.SetFloat("_CullModeForward", 0f);
                    m.EnableKeyword("_DOUBLESIDED_ON");
                    EditorUtility.SetDirty(m);
                }
            }
        }

        private static void ApplyMgEmissive(Material mat, Texture2D map, Color color, float intensity, float exposureWeight, Vector2? tiling = null)
        {
            if (mat == null) return;
            Texture2D useMap = map != null ? map : Texture2D.whiteTexture;
            if (mat.HasProperty("_EmissiveColorMap"))
            {
                mat.SetTexture("_EmissiveColorMap", useMap);
                if (tiling.HasValue) mat.SetTextureScale("_EmissiveColorMap", tiling.Value);
            }
            if (mat.HasProperty("_EmissiveColor")) mat.SetColor("_EmissiveColor", color * intensity);
            if (mat.HasProperty("_EmissionColor")) mat.SetColor("_EmissionColor", color * intensity);
            if (mat.HasProperty("_EmissiveIntensity")) mat.SetFloat("_EmissiveIntensity", intensity);
            if (mat.HasProperty("_EmissiveExposureWeight")) mat.SetFloat("_EmissiveExposureWeight", exposureWeight);
            mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
            EditorUtility.SetDirty(mat);
        }

        private static int AssignMaterialsAndColliders(GameObject park, Dictionary<string, Material> mats, PhysicMaterial grindMat, out int railBarSkipped, out int railPostCols, out int lowFrictionMeshCols)
        {
            int colliderCount = 0;
            railBarSkipped = 0;
            railPostCols = 0;
            lowFrictionMeshCols = 0;
            foreach (MeshRenderer mr in park.GetComponentsInChildren<MeshRenderer>(true))
            {
                string n = mr.gameObject.name.ToLowerInvariant();
                bool isScenery = n.StartsWith("scenery_");
                // rail_street_flatbar_coping_steel.003 is the horizontal rail bar; unnumbered/.001/.002 are the 3 posts!
                bool isRailBar = n.Contains("rail_street_flatbar_coping_steel.003");
                bool isRailPost = (!isRailBar && n.Contains("rail_street_flatbar_coping_steel"))
                    || n.Contains("obst_street_flatbar_foot_");

                if (n.Contains("emissive_lamp")) mr.sharedMaterial = mats["Mat_HZ_EmissiveLamp"];
                else if (n.Contains("frosted_window")) mr.sharedMaterial = mats["Mat_HZ_FrostedWindow"];
                else if (n.Contains("orange_wall_panel")) mr.sharedMaterial = mats["Mat_HZ_OrangeWall"];
                else if (n.Contains("_deck_") && n.Contains("birch_plywood")) mr.sharedMaterial = mats["Mat_HZ_DeckPhenolic"];
                else if (n.Contains("plywood_floor")) mr.sharedMaterial = mats["Mat_HZ_PlywoodFloor"];
                else if (n.Contains("birch_plywood")) mr.sharedMaterial = mats["Mat_HZ_BirchPlywood"];
                else if (n.Contains("raw_wood_side")) mr.sharedMaterial = mats["Mat_HZ_RawWood"];
                else if (n.Contains("brick_wall")) mr.sharedMaterial = mats["Mat_HZ_BrickWall"];
                else if (n.Contains("corrugated_steel")) mr.sharedMaterial = mats["Mat_HZ_CorrugatedSteel"];
                else if (n.Contains("ceiling_white")) mr.sharedMaterial = mats["Mat_HZ_CeilingWhite"];
                else if (n.Contains("foam_cubes")) mr.sharedMaterial = mats["Mat_HZ_FoamCubes"];
                else if (n.Contains("coping_steel") || n.Contains("rail_")) mr.sharedMaterial = mats["Mat_HZ_CopingSteel"];
                else mr.sharedMaterial = mats["Mat_HZ_BirchPlywood"];

                if (n.Contains("frosted_window") || n.Contains("emissive_lamp"))
                    mr.shadowCastingMode = ShadowCastingMode.Off;
                else if (n.StartsWith("hall_"))
                    mr.shadowCastingMode = ShadowCastingMode.TwoSided;

                GameObjectUtility.SetStaticEditorFlags(
                    mr.gameObject,
                    StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic);

                // Official BMX Streets 2.0 rail architecture: skip visual rail-bar MeshCollider so pegs slide smoothly on BoxCollider!
                if (isRailBar)
                {
                    railBarSkipped++;
                    continue;
                }

                // Skip MeshCollider on foam cubes so riders visually sink into the foam pit!
                if (!isScenery && mr.gameObject.GetComponent<MeshCollider>() == null)
                {
                    MeshCollider mc = mr.gameObject.AddComponent<MeshCollider>();
                    colliderCount++;
                    if (isRailPost)
                        railPostCols++;

                    bool isLowFrictionGrindMesh = n.StartsWith("coping_")
                        || n.Contains("obst_street_hubba_")
                        || n.Contains("obst_street_mannypad_")
                        || (n.Contains("obst_bench_") && n.Contains("_seat"))
                        || n.Contains("obst_se_wallride_board");
                    if (isLowFrictionGrindMesh)
                    {
                        mc.sharedMaterial = grindMat;
                        lowFrictionMeshCols++;
                    }
                }
            }
            return colliderCount;
        }

        private static void PlaceReferenceDecals(Scene scene, GameObject park, Dictionary<string, Material> mats)
        {
            var root = new GameObject("Harzroll_ReferenceDecals");
            SceneManager.MoveGameObjectToScene(root, scene);

            // 1. North wall panoramic crimson HARZROLL mural (facing -Z into hall, exact Unity backboard X[-16.78..3.24], Y[0..4.05], Z=10.39)
            CreateDecalQuad(root.transform, "Decal_NorthWallMural", mats["Mat_HZ_WallMural"],
                new Vector3(-6.77f, 2.025f, 10.36f), Quaternion.identity, new Vector3(19.75f, 3.98f, 1f));

            // 2. West brick wall "HARZ PIT" spray stencil w/ heart dot & curved arrow (facing +X into hall, wall face Unity X=-22.08)
            CreateDecalQuad(root.transform, "Decal_HarzPitBrick", mats["Mat_HZ_HarzPit"],
                new Vector3(-22.04f, 3.85f, -7.65f), Quaternion.Euler(0f, -90f, 0f), new Vector3(5.4f, 4.6f, 1f));

            // 3. South brick wall rustic wooden double barn door beside foampit (facing +Z into hall, wall face Z=-10.67)
            CreateDecalQuad(root.transform, "Decal_BarnDoor", mats["Mat_HZ_BarnDoor"],
                new Vector3(-18.20f, 2.15f, -10.63f), Quaternion.Euler(0f, 180f, 0f), new Vector3(3.6f, 4.2f, 1f));

            // 4. Subtle HARZROLL ramp lip stencils hugging exact ramp geometry (zero floating!)
            TryPlaceRampStencil(root.transform, park, "Decal_SpineStencil", "obst_center_spine_east_birch_plywood_s17", mats["Mat_HZ_RampStencil"], 2.2f, 0.55f);
            TryPlaceRampStencil(root.transform, park, "Decal_FoampitKickerStencil", "obst_foampit_kicker_birch_plywood_s17", mats["Mat_HZ_RampStencil"], 2.2f, 0.55f);
        }

        private static void TryPlaceRampStencil(Transform parent, GameObject park, string name, string meshContains, Material mat, float width, float height)
        {
            MeshFilter target = null;
            foreach (var mf in park.GetComponentsInChildren<MeshFilter>(true))
            {
                if (mf.gameObject.name.IndexOf(meshContains, StringComparison.OrdinalIgnoreCase) >= 0)
                {
                    target = mf;
                    break;
                }
            }
            if (target == null || target.sharedMesh == null) return;

            var b = target.sharedMesh.bounds;
            Vector3 center = target.transform.TransformPoint(b.center);
            // Compute dominant upward-facing lip normal from mesh triangles
            var verts = target.sharedMesh.vertices;
            var tris = target.sharedMesh.triangles;
            Vector3 bestNormal = Vector3.zero;
            float bestArea = 0f;
            for (int i = 0; i < tris.Length; i += 3)
            {
                Vector3 v0 = target.transform.TransformPoint(verts[tris[i]]);
                Vector3 v1 = target.transform.TransformPoint(verts[tris[i + 1]]);
                Vector3 v2 = target.transform.TransformPoint(verts[tris[i + 2]]);
                Vector3 n = Vector3.Cross(v1 - v0, v2 - v0);
                float area = n.magnitude;
                if (area > bestArea && Vector3.Dot(n.normalized, Vector3.up) > 0.05f && Mathf.Abs(n.normalized.x) > 0.5f)
                {
                    bestArea = area;
                    bestNormal = n.normalized;
                }
            }
            if (bestNormal.sqrMagnitude < 0.01f) return;

            // Quad front face points along -Z, so rotate -Z -> bestNormal
            Quaternion rot = Quaternion.LookRotation(-bestNormal, Vector3.up);
            Vector3 pos = center + bestNormal * 0.025f;
            // Shift slightly toward lower portion of s17 strip to sit cleanly below coping
            pos.y = b.max.y - height * 0.65f;
            CreateDecalQuad(parent, name, mat, pos, rot, new Vector3(width, height, 1f));
        }

        private static void CreateDecalQuad(Transform parent, string name, Material mat, Vector3 pos, Quaternion rot, Vector3 scale)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Quad);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.position = pos;
            go.transform.rotation = rot;
            go.transform.localScale = scale;
            var col = go.GetComponent<Collider>();
            if (col != null) UnityEngine.Object.DestroyImmediate(col);
            var mr = go.GetComponent<MeshRenderer>();
            mr.sharedMaterial = mat;
            mr.shadowCastingMode = ShadowCastingMode.Off;
            GameObjectUtility.SetStaticEditorFlags(go, StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic);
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
            AssetDatabase.SaveAssets();
            return pm;
        }

        private static GrindBuildStats CreateGrindColliders(Scene scene, MapInfo data, PhysicMaterial grindMat)
        {
            var stats = new GrindBuildStats();
            float mapScale = data.map_scale > 0f ? data.map_scale : 1.472f;
            var root = new GameObject("Harzroll_GrindEdges");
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
                        throw new InvalidOperationException($"[HarzrollHdrpBuilder] Chain '{chainName}' discontinuity at '{segs[i].id}'!");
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

            Debug.Log($"[HarzrollHdrpBuilder] Grind system ready: {stats.TotalSegments} segments -> "
                + $"{stats.SplineContainerCount} SplineContainer + {stats.MBSplineComponentCount} MBSplineComponent "
                + $"({stats.MultiKnotSplineCount} multi-knot + {stats.TwoKnotSplineCount} 2-knot), "
                + $"{stats.RailBoxColliderCount} rail BoxColliders, {stats.RecessedCapsuleColliderCount} recessed CapsuleColliders, "
                + $"maxKnotErr={stats.MaxSplineKnotErrorMeters * 1000f:F4} mm, layer=Default(0).");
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
                    throw new InvalidOperationException($"[HarzrollHdrpBuilder] Spline '{go.name}' knot {i} round-trip error {err:F6} m >= 1 mm!");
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
                if (string.Equals(tag, wanted, StringComparison.OrdinalIgnoreCase)
                    || string.Equals(tag, "Grind", StringComparison.OrdinalIgnoreCase))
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

        // =====================================================================
        // Indoor HDRP Lighting & Global Volume
        // =====================================================================

        private static void SetupIndoorLights(Scene scene)
        {
            var rig = new GameObject("Harzroll_IndoorLights");
            SceneManager.MoveGameObjectToScene(rig, scene);

            // Soft daylight directional sun streaming obliquely from the giant frosted north window wall (+Z -> -Z)
            var sunGo = new GameObject("NorthWindow_DirectionalLight");
            sunGo.transform.SetParent(rig.transform, false);
            var sun = sunGo.AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.lightmapBakeType = LightmapBakeType.Realtime;
            sun.transform.rotation = Quaternion.LookRotation(new Vector3(0.22f, -0.52f, -0.82f).normalized, Vector3.up);
            sun.color = new Color(0.97f, 0.99f, 1.0f, 1.0f);
            sun.useColorTemperature = true;
            sun.colorTemperature = 6000f;
            sun.shadows = LightShadows.Soft;
            sun.intensity = WindowSunLux;
            RenderSettings.sun = sun;

            Type hdLightType = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalLightData");
            Type lightUnitType = FindType("UnityEngine.Rendering.HighDefinition.LightUnit");
            if (hdLightType != null)
            {
                Component hdSun = sunGo.GetComponent(hdLightType);
                if (hdSun == null) hdSun = sunGo.AddComponent(hdLightType);
                MethodInfo setInt = lightUnitType != null ? hdLightType.GetMethod("SetIntensity", new[] { typeof(float), lightUnitType }) : null;
                if (setInt != null && lightUnitType != null)
                    setInt.Invoke(hdSun, new object[] { WindowSunLux, Enum.Parse(lightUnitType, "Lux") });
                SetMember(hdSun, "interactsWithSky", false);
                EditorUtility.SetDirty(hdSun);
            }

            // 18 Overhead warm-white LED ceiling lights matching OBJ lamp positions
            float[] xs = { -17.37f, -10.75f, -3.83f, 3.09f, 10.01f, 16.93f };
            float[] zs = { -5.89f, 0.00f, 5.89f };
            int idx = 0;
            for (int r = 0; r < zs.Length; r++)
            {
                for (int c = 0; c < xs.Length; c++)
                {
                    bool castShad = (r == 1) && (c == 1 || c == 2 || c == 3 || c == 4);
                    CreateIndoorPointLight(
                        rig.transform,
                        $"CeilingLight_{idx:00}",
                        new Vector3(xs[c], 10.05f, zs[r]),
                        new Color(1.0f, 0.96f, 0.90f),
                        4900f,
                        CeilingLumens,
                        range: 24.0f,
                        castShadows: castShad);
                    idx++;
                }
            }

            // 5 Bright cool-daylight fills inside the north frosted window bank (Z = +9.2m)
            float[] wxs = { -16.0f, -8.0f, 0.0f, 8.0f, 16.0f };
            for (int i = 0; i < wxs.Length; i++)
            {
                CreateIndoorPointLight(
                    rig.transform,
                    $"NorthWindowFill_{i:00}",
                    new Vector3(wxs[i], 7.4f, 8.6f),
                    new Color(0.90f, 0.95f, 1.0f),
                    6400f,
                    WindowFillLumens,
                    range: 26.0f,
                    castShadows: false);
            }

            // Warm brick-side fill above foam pit & entrance corner so brick walls read cleanly
            CreateIndoorPointLight(rig.transform, "FoampitFill", new Vector3(-17.5f, 6.2f, -6.5f), new Color(1.0f, 0.95f, 0.88f), 5000f, 280000f, 18.0f, false);
        }

        private static void CreateIndoorPointLight(Transform parent, string name, Vector3 pos, Color color, float tempK, float lumens, float range, bool castShadows)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.position = pos;

            var lt = go.AddComponent<Light>();
            lt.type = LightType.Point;
            lt.color = color;
            lt.useColorTemperature = true;
            lt.colorTemperature = tempK;
            lt.range = range;
            lt.lightmapBakeType = LightmapBakeType.Realtime;
            lt.shadows = castShadows ? LightShadows.Soft : LightShadows.None;
            lt.intensity = lumens;

            Type hdLightType = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalLightData");
            Type lightUnitType = FindType("UnityEngine.Rendering.HighDefinition.LightUnit");
            if (hdLightType != null)
            {
                Component hd = go.GetComponent(hdLightType);
                if (hd == null) hd = go.AddComponent(hdLightType);
                MethodInfo setInt = lightUnitType != null ? hdLightType.GetMethod("SetIntensity", new[] { typeof(float), lightUnitType }) : null;
                if (setInt != null && lightUnitType != null)
                    setInt.Invoke(hd, new object[] { lumens, Enum.Parse(lightUnitType, "Lumen") });
                SetMember(hd, "intensity", lumens);
                EditorUtility.SetDirty(hd);
            }
        }

        private static void SetupIndoorHdrpVolume(Scene scene)
        {
            if (File.Exists(IndoorEnvTexPath))
            {
                var ti = AssetImporter.GetAtPath(IndoorEnvTexPath) as TextureImporter;
                if (ti != null)
                {
                    ti.textureType = TextureImporterType.Default;
                    ti.textureShape = TextureImporterShape.TextureCube;
                    ti.generateCubemap = TextureImporterGenerateCubemap.AutoCubemap;
                    ti.sRGBTexture = true;
                    ti.maxTextureSize = 1024;
                    ti.mipmapEnabled = true;
                    ti.SaveAndReimport();
                }
            }

            Type volumeType = FindType("UnityEngine.Rendering.Volume");
            Type profileType = FindType("UnityEngine.Rendering.VolumeProfile");
            Type visEnvType = FindType("UnityEngine.Rendering.HighDefinition.VisualEnvironment");
            Type hdriSkyType = FindType("UnityEngine.Rendering.HighDefinition.HDRISky");
            Type fogType = FindType("UnityEngine.Rendering.HighDefinition.Fog");
            Type exposureType = FindType("UnityEngine.Rendering.HighDefinition.Exposure");
            Type tonemapType = FindType("UnityEngine.Rendering.HighDefinition.Tonemapping");
            Type colorAdjType = FindType("UnityEngine.Rendering.HighDefinition.ColorAdjustments");
            Type wbType = FindType("UnityEngine.Rendering.HighDefinition.WhiteBalance");
            Type vigType = FindType("UnityEngine.Rendering.HighDefinition.Vignette");
            Type bloomType = FindType("UnityEngine.Rendering.HighDefinition.Bloom");
            Type aoType = FindType("UnityEngine.Rendering.HighDefinition.ScreenSpaceAmbientOcclusion");
            Type indType = FindType("UnityEngine.Rendering.HighDefinition.IndirectLightingController");
            Type shadowSettingsType = FindType("UnityEngine.Rendering.HighDefinition.HDShadowSettings");
            Type staticSkyType = FindType("UnityEngine.Rendering.HighDefinition.StaticLightingSky");

            var volGo = new GameObject("Harzroll_Indoor_GlobalVolume");
            SceneManager.MoveGameObjectToScene(volGo, scene);
            Component volComp = volGo.AddComponent(volumeType);
            SetMember(volComp, "isGlobal", true);
            SetMember(volComp, "priority", VolumePriority);
            SetMember(volComp, "weight", 1.0f);

            AssetDatabase.DeleteAsset(IndoorProfilePath);
            ScriptableObject profile = ScriptableObject.CreateInstance(profileType);
            AssetDatabase.CreateAsset(profile, IndoorProfilePath);

            MethodInfo addMethod = profileType.GetMethod("Add", new[] { typeof(Type), typeof(bool) });
            object AddClean(Type t)
            {
                var comp = (ScriptableObject)addMethod.Invoke(profile, new object[] { t, false });
                comp.hideFlags = HideFlags.HideInInspector | HideFlags.HideInHierarchy;
                AssetDatabase.AddObjectToAsset(comp, profile);
                return comp;
            }

            object visEnv = AddClean(visEnvType);
            SetVolumeParam(visEnv, "skyType", 1);
            SetVolumeParam(visEnv, "skyAmbientMode", 1);
            SetVolumeParam(visEnv, "cloudType", 0);

            object hdri = AddClean(hdriSkyType);
            Cubemap envCube = AssetDatabase.LoadAssetAtPath<Cubemap>(IndoorEnvTexPath);
            if (envCube != null) SetVolumeParam(hdri, "hdriSky", envCube);
            SetVolumeParam(hdri, "skyIntensityMode", "Exposure");
            SetVolumeParam(hdri, "exposure", IndoorSkyEV);
            SetVolumeParam(hdri, "multiplier", 1.0f);

            if (fogType != null)
            {
                object fog = AddClean(fogType);
                SetVolumeParam(fog, "enabled", false);
                SetVolumeParam(fog, "enableVolumetricFog", false);
            }
            if (shadowSettingsType != null)
            {
                object ss = AddClean(shadowSettingsType);
                SetVolumeParam(ss, "maxShadowDistance", 85.0f);
                SetVolumeParam(ss, "cascadeShadowSplitCount", 4);
            }
            if (exposureType != null)
            {
                object exp = AddClean(exposureType);
                SetVolumeParam(exp, "mode", "Fixed");
                SetVolumeParam(exp, "fixedExposure", FixedExposureEV100);
                SetVolumeParam(exp, "compensation", 0.0f);
            }
            if (tonemapType != null)
            {
                object tm = AddClean(tonemapType);
                SetVolumeParam(tm, "mode", "ACES");
            }
            if (colorAdjType != null)
            {
                object ca = AddClean(colorAdjType);
                SetVolumeParam(ca, "postExposure", 0.0f);
                SetVolumeParam(ca, "contrast", 6.0f);
                SetVolumeParam(ca, "saturation", 4.0f);
                SetVolumeParam(ca, "hueShift", 0.0f);
                SetVolumeParam(ca, "colorFilter", Color.white);
            }
            if (wbType != null)
            {
                object wb = AddClean(wbType);
                SetVolumeParam(wb, "temperature", 2.0f);
                SetVolumeParam(wb, "tint", 0.0f);
            }
            if (vigType != null)
            {
                object vg = AddClean(vigType);
                SetVolumeParam(vg, "intensity", 0.0f);
            }
            if (bloomType != null)
            {
                object bl = AddClean(bloomType);
                SetVolumeParam(bl, "intensity", 0.16f);
                SetVolumeParam(bl, "threshold", 1.20f);
            }
            if (aoType != null)
            {
                object ao = AddClean(aoType);
                SetVolumeParam(ao, "intensity", 0.36f);
                SetVolumeParam(ao, "radius", 1.20f);
            }
            if (indType != null)
            {
                object ic = AddClean(indType);
                SetVolumeParam(ic, "indirectDiffuseLightingMultiplier", 1.50f);
                SetVolumeParam(ic, "reflectionLightingMultiplier", 1.15f);
            }

            SetMember(volComp, "sharedProfile", profile);
            EditorUtility.SetDirty(profile);
            EditorUtility.SetDirty(volComp);

            if (staticSkyType != null)
            {
                var skyGo = new GameObject("StaticLightingSky");
                SceneManager.MoveGameObjectToScene(skyGo, scene);
                Component skyComp = skyGo.AddComponent(staticSkyType);
                var soSky = new SerializedObject(skyComp);
                SerializedProperty pProf = soSky.FindProperty("m_Profile");
                SerializedProperty pSkyId = soSky.FindProperty("m_StaticLightingSkyUniqueID");
                SerializedProperty pCloudId = soSky.FindProperty("m_StaticLightingCloudsUniqueID");
                SerializedProperty pVolCloud = soSky.FindProperty("m_StaticLightingVolumetricClouds");
                if (pProf != null) pProf.objectReferenceValue = profile;
                if (pSkyId != null) pSkyId.intValue = 1;
                if (pCloudId != null) pCloudId.intValue = 0;
                if (pVolCloud != null) pVolCloud.boolValue = false;
                soSky.ApplyModifiedPropertiesWithoutUndo();
                EditorUtility.SetDirty(skyComp);
            }
            AssetDatabase.SaveAssets();
        }

        private static void EnsureBakedReflectionProbes(Scene scene)
        {
            EnsureOrConfigureProbe(scene, "Harzroll_Probe_East", new Vector3(-11.0f, 5.2f, 0.0f), new Vector3(26.0f, 12.0f, 23.0f), 128);
            EnsureOrConfigureProbe(scene, "Harzroll_Probe_Center", new Vector3(0.0f, 5.2f, 0.0f), new Vector3(26.0f, 12.0f, 23.0f), 128);
            EnsureOrConfigureProbe(scene, "Harzroll_Probe_West", new Vector3(11.0f, 5.2f, 0.0f), new Vector3(26.0f, 12.0f, 23.0f), 128);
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
            if (rp == null) rp = go.AddComponent<ReflectionProbe>();
            rp.mode = ReflectionProbeMode.Baked;
            rp.refreshMode = ReflectionProbeRefreshMode.ViaScripting;
            rp.boxProjection = true;
            rp.size = size;
            rp.resolution = res;
            EditorUtility.SetDirty(rp);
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

        private static HashSet<Material> ExtractAndEnforceMaterials(Scene scene)
        {
            var extracted = new Dictionary<Material, Material>();
            var mats = new HashSet<Material>();
            foreach (var renderer in scene.GetRootGameObjects().SelectMany(r => r.GetComponentsInChildren<Renderer>(true)).Where(r => r is MeshRenderer || r is SkinnedMeshRenderer))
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
                            string dest = AssetDatabase.GenerateUniqueAssetPath($"{MaterialsFolder}/Extracted_{SanitizeFileName(string.IsNullOrWhiteSpace(mat.name) ? "Material" : mat.name)}.mat");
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

                bool isAlphaClip = (mat.HasProperty("_AlphaCutoffEnable") && mat.GetFloat("_AlphaCutoffEnable") > 0.5f) || mat.IsKeywordEnabled("_ALPHATEST_ON");
                bool hasMaskMap = mat.HasProperty("_MaskMap") && mat.GetTexture("_MaskMap") != null;
                float origMetallic = mat.HasProperty("_Metallic") ? mat.GetFloat("_Metallic") : 0f;
                float origSmoothness = mat.HasProperty("_Smoothness") ? mat.GetFloat("_Smoothness") : 0.25f;
                float normalScale = mat.HasProperty("_NormalScale") ? mat.GetFloat("_NormalScale") : 1f;
                bool hadNormalScale = mat.HasProperty("_NormalScale");

                if (isAlphaClip)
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
            }
            return mats;
        }

        private static void FixNormalMapsAndTextureSizes(Scene scene, HashSet<Material> mats)
        {
            var allMats = new List<Material>(mats);
            if (!string.IsNullOrWhiteSpace(scene.path))
                allMats.AddRange(AssetDatabase.GetDependencies(scene.path, true).Select(AssetDatabase.LoadAssetAtPath<Material>).Where(m => m != null));

            var fixedNormals = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var p in ContentPackValidator.FindNormalMapImportProblems(allMats))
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

        private static void EnsureGroundedSpawnLocation(Scene scene, Vector3 rayOrigin, Vector3[] fallbacks, Vector3 facingDir)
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
            var candidates = new List<Vector3> { rayOrigin };
            if (fallbacks != null) candidates.AddRange(fallbacks);
            Vector3 flatFacing = new Vector3(facingDir.x, 0f, facingDir.z);
            Quaternion rot = flatFacing.sqrMagnitude > 0.001f ? Quaternion.LookRotation(flatFacing.normalized, Vector3.up) : Quaternion.identity;

            foreach (var cand in candidates)
            {
                if (Physics.Raycast(cand, Vector3.down, out var hit, 20f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore))
                {
                    spawnGo.transform.position = hit.point;
                    spawnGo.transform.rotation = rot;
                    EditorUtility.SetDirty(spawnGo);
                    return;
                }
            }
            spawnGo.transform.position = new Vector3(rayOrigin.x, 0f, rayOrigin.z);
            spawnGo.transform.rotation = rot;
            EditorUtility.SetDirty(spawnGo);
        }

        private static void RenderAllPreviewScreenshots()
        {
            RenderPreviewScreenshot(Path.Combine(HdrpVerifyDir, "01_hall_wide_windows.png"),
                new Vector3(17.5f, 4.35f, -2.5f), new Vector3(-10.0f, 2.2f, 3.8f), 60f, 1920, 1080);

            RenderPreviewScreenshot(Path.Combine(HdrpVerifyDir, "02_spine_boxjump_mural.png"),
                new Vector3(-1.5f, 3.15f, -4.8f), new Vector3(-6.8f, 2.0f, 8.5f), 58f, 1920, 1080);

            RenderPreviewScreenshot(Path.Combine(HdrpVerifyDir, "03_foampit_brick_harzpit.png"),
                new Vector3(-11.2f, 3.35f, -3.0f), new Vector3(-19.8f, 2.15f, -8.2f), 58f, 1920, 1080);

            RenderPreviewScreenshot(Path.Combine(HdrpVerifyDir, "04_brick_wall_overview.png"),
                new Vector3(-4.0f, 3.85f, 7.8f), new Vector3(-13.5f, 1.85f, -7.2f), 62f, 1920, 1080);

            Debug.Log($"[HarzrollHdrpBuilder] Rendered 4 HDRP 1920x1080 PNGs to {HdrpVerifyDir}");
        }

        private static void RenderPreviewScreenshot(string filename, Vector3 pos, Vector3 lookAt, float fov, int width, int height)
        {
            var camGo = new GameObject("TempPreviewCam");
            camGo.transform.position = pos;
            camGo.transform.LookAt(lookAt);
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = fov;
            cam.nearClipPlane = 0.1f;
            cam.farClipPlane = 200f;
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

        private static MapContentPackDefinition RegisterMapPack()
        {
            var sceneAsset = AssetDatabase.LoadAssetAtPath<SceneAsset>(ScenePath);
            var screenshotTex = AssetDatabase.LoadAssetAtPath<Texture2D>(ThumbAssetPath);
            if (sceneAsset == null) throw new InvalidOperationException($"SceneAsset null for {ScenePath}");
            if (screenshotTex == null) throw new InvalidOperationException($"Screenshot null for {ThumbAssetPath}");

            string packPath = $"{MapPackFolder}/{MapName}.asset";
            var pack = AssetDatabase.LoadAssetAtPath<MapContentPackDefinition>(packPath);
            if (pack == null)
            {
                pack = ScriptableObject.CreateInstance<MapContentPackDefinition>();
                AssetDatabase.CreateAsset(pack, packPath);
            }
            pack.MapName = MapName;
            pack.Scene = sceneAsset;
            pack.Screenshot = screenshotTex;
            pack.IncludeInBuild = true;
            pack.SetPublishTargetGame("BMXS");
            pack.SyncToAddressables();
            EditorUtility.SetDirty(pack);

            var db = MapContentDatabase.GetOrCreate();
            if (db.Packs == null) db.Packs = new List<MapContentPackDefinition>();
            if (db.entries == null) db.entries = new List<MapBundleEntry>();
            if (!db.Packs.Contains(pack)) db.Packs.Add(pack);
            var entry = db.entries.FirstOrDefault(e => e != null && e.scene == sceneAsset);
            if (entry == null)
                db.entries.Add(new MapBundleEntry { scene = sceneAsset, bundleName = BundleName, includeInBuild = true, screenshot = screenshotTex });
            else
            {
                entry.bundleName = BundleName;
                entry.includeInBuild = true;
                entry.screenshot = screenshotTex;
            }
            EditorUtility.SetDirty(db);
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            return pack;
        }

        private static void BuildAndInstallMapBundle(StringBuilder report)
        {
            MGBundleBuildPreparation.Prepare(new[] { ScenePath });

            var tempRoot = Path.Combine(Path.GetTempPath(), "MashBoxSDK", "MapBuild", BundleName, EditorUserBuildSettings.activeBuildTarget.ToString());
            if (Directory.Exists(tempRoot)) Directory.Delete(tempRoot, true);
            Directory.CreateDirectory(tempRoot);

            var build = new AssetBundleBuild { assetBundleName = BundleName, assetNames = new[] { ScenePath } };
            var manifest = BuildPipeline.BuildAssetBundles(tempRoot, new[] { build }, BuildAssetBundleOptions.ChunkBasedCompression, BuildTarget.StandaloneWindows64);
            if (manifest == null) throw new InvalidOperationException($"BuildAssetBundles returned null for {MapName}");

            var mapFolder = Path.Combine(LocalBuildsRoot, BundleName + "_map");
            if (Directory.Exists(mapFolder)) Directory.Delete(mapFolder, true);
            Directory.CreateDirectory(mapFolder);

            string builtBundle = Path.Combine(tempRoot, BundleName);
            string builtManifest = Path.Combine(tempRoot, BundleName + ".manifest");
            string localBundle = Path.Combine(mapFolder, BundleName + ".bundle");
            string localManifest = Path.Combine(mapFolder, BundleName + ".manifest");
            string localPng = Path.Combine(mapFolder, BundleName + ".png");

            File.Copy(builtBundle, localBundle, true);
            File.Copy(builtManifest, localManifest, true);
            if (File.Exists(ThumbAssetPath)) File.Copy(ThumbAssetPath, localPng, true);

            // Clean 5-file install to Documents\BMX Streets\Maps\HarzrollBMXHalle\ (delete stale files first)
            if (Directory.Exists(InstallDir))
            {
                foreach (string stale in Directory.GetFiles(InstallDir))
                    File.Delete(stale);
            }
            Directory.CreateDirectory(InstallDir);
            string instBundle = Path.Combine(InstallDir, InstallFileBase + ".bundle");
            string instManifest = Path.Combine(InstallDir, InstallFileBase + ".manifest");
            string instPng = Path.Combine(InstallDir, InstallFileBase + ".png");
            string instManifestJson = Path.Combine(InstallDir, "manifest.json");
            string instVersionJson = Path.Combine(InstallDir, "version_log.json");
            File.Copy(localBundle, instBundle, true);
            File.Copy(localManifest, instManifest, true);
            if (File.Exists(localPng)) File.Copy(localPng, instPng, true);

            long bundleSize = new FileInfo(instBundle).Length;
            var utf8NoBom = new UTF8Encoding(false);
            string manifestJson = "{\n  \"maps\": {\n    \"" + InstallFileBase + "\": { \"version\": 1, \"filename\": \"" + InstallFileBase + ".bundle\", \"size\": " + bundleSize + " }\n  }\n}\n";
            string versionJson = "{\n  \"versions\": {\n    \"" + InstallFileBase + "\": 1\n  }\n}\n";
            File.WriteAllText(instManifestJson, manifestJson, utf8NoBom);
            File.WriteAllText(instVersionJson, versionJson, utf8NoBom);

            // Package clean mod.io PC ZIP directly from the 5 installed files (100% SHA256 parity)
            if (File.Exists(ModioZipPath)) File.Delete(ModioZipPath);
            using (var zip = ZipFile.Open(ModioZipPath, ZipArchiveMode.Create))
            {
                zip.CreateEntryFromFile(instBundle, InstallFileBase + ".bundle", System.IO.Compression.CompressionLevel.Optimal);
                zip.CreateEntryFromFile(instManifest, InstallFileBase + ".manifest", System.IO.Compression.CompressionLevel.Optimal);
                if (File.Exists(instPng))
                    zip.CreateEntryFromFile(instPng, InstallFileBase + ".png", System.IO.Compression.CompressionLevel.Optimal);
                zip.CreateEntryFromFile(instManifestJson, "manifest.json", System.IO.Compression.CompressionLevel.Optimal);
                zip.CreateEntryFromFile(instVersionJson, "version_log.json", System.IO.Compression.CompressionLevel.Optimal);
            }
            long zipBytes = new FileInfo(ModioZipPath).Length;

            if (Directory.Exists(tempRoot)) Directory.Delete(tempRoot, true);

            Debug.Log($"[BUILD+INSTALL][OK][{MapName}] {instBundle} ({bundleSize} bytes) | ZIP: {ModioZipPath} ({zipBytes} bytes)");
            report.AppendLine($"InstalledBundle: {instBundle} ({bundleSize} bytes)");
            report.AppendLine($"ModIoZip: {ModioZipPath} ({zipBytes} bytes)");
        }

        private static MapInfo ReadMapInfo()
        {
            if (!File.Exists(GrindSplinesPath)) return new MapInfo();
            MapInfo info = JsonUtility.FromJson<MapInfo>(File.ReadAllText(GrindSplinesPath));
            if (info == null) info = new MapInfo();
            if (info.map_scale <= 0f) info.map_scale = 1.15f;
            return info;
        }

        private static Material CreateSimpleMaterial(string name, Color color, float metallic, float smoothness)
        {
            string matPath = $"{MaterialsFolder}/{name}.mat";
            AssetDatabase.DeleteAsset(matPath);
            Shader lit = Shader.Find("HDRP/Lit");
            if (lit == null) lit = Shader.Find("Standard");
            var mat = new Material(lit);
            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", color);
            if (mat.HasProperty("_Color")) mat.SetColor("_Color", color);
            if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", metallic);
            if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", smoothness);
            AssetDatabase.CreateAsset(mat, matPath);
            return mat;
        }

        private static Material CreatePbrMaterial(string name, string texPrefix, Vector2 tiling, float metallic, float smoothness, float normalScale)
        {
            Material mat = CreateSimpleMaterial(name, Color.white, metallic, smoothness);
            string albedoPath = $"{TexDir}/{texPrefix}_albedo.png";
            string normalPath = $"{TexDir}/{texPrefix}_normal.png";
            string maskPath = $"{TexDir}/{texPrefix}_hdrp_maskmap.png";

            ConfigureTextureImport(albedoPath, isNormal: false, isSrgb: true);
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
                if (mat.HasProperty("_NormalScale")) mat.SetFloat("_NormalScale", normalScale);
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

        private static Material CreateGraphicMaterial(string name, string fileName, float smoothness, bool alphaClip, bool doubleSided)
        {
            string texPath = $"{TexDir}/{fileName}";
            var ti = AssetImporter.GetAtPath(texPath) as TextureImporter;
            if (ti != null)
            {
                ti.textureType = TextureImporterType.Default;
                ti.sRGBTexture = true;
                ti.alphaIsTransparency = alphaClip;
                ti.mipmapEnabled = true;
                ti.filterMode = FilterMode.Trilinear;
                ti.anisoLevel = 16;
                ti.maxTextureSize = 2048;
                ti.wrapMode = TextureWrapMode.Clamp;
                ti.textureCompression = TextureImporterCompression.CompressedHQ;
                ti.SaveAndReimport();
            }

            Material mat = CreateSimpleMaterial(name, Color.white, 0.0f, smoothness);
            Texture2D tex = AssetDatabase.LoadAssetAtPath<Texture2D>(texPath);
            if (tex != null)
            {
                if (mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", tex);
                if (mat.HasProperty("_BaseMap")) mat.SetTexture("_BaseMap", tex);
                if (mat.HasProperty("_MainTex")) mat.SetTexture("_MainTex", tex);
            }
            if (alphaClip)
            {
                if (mat.HasProperty("_AlphaCutoffEnable")) mat.SetFloat("_AlphaCutoffEnable", 1f);
                if (mat.HasProperty("_AlphaCutoff")) mat.SetFloat("_AlphaCutoff", 0.30f);
                mat.EnableKeyword("_ALPHATEST_ON");
            }
            if (doubleSided)
            {
                if (mat.HasProperty("_DoubleSidedEnable")) mat.SetFloat("_DoubleSidedEnable", 1f);
                if (mat.HasProperty("_CullMode")) mat.SetFloat("_CullMode", 0f);
            }
            ValidateHdrpMaterial(mat);
            EditorUtility.SetDirty(mat);
            return mat;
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
            MethodInfo validate = hdMatType != null ? hdMatType.GetMethod("ValidateMaterial", BindingFlags.Public | BindingFlags.Static, null, new[] { typeof(Material) }, null) : null;
            if (validate != null) validate.Invoke(null, new object[] { mat });
        }

        private static void EnsureLinearAndHdrp()
        {
            if (PlayerSettings.colorSpace != ColorSpace.Linear)
            {
                PlayerSettings.colorSpace = ColorSpace.Linear;
                AssetDatabase.SaveAssets();
            }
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
            FieldInfo fi = component.GetType().GetField(fieldName, BindingFlags.Public | BindingFlags.Instance);
            object param = fi != null ? fi.GetValue(component) : null;
            if (param == null) return;
            PropertyInfo os = param.GetType().GetProperty("overrideState");
            if (os != null) os.SetValue(param, true);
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
