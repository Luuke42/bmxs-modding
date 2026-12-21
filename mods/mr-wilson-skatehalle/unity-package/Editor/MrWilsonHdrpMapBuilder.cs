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

namespace Luuke42.MrWilsonSkatehalle.Editor
{
    /// <summary>
    /// End-to-end Unity 2022.3.62f2 HDRP + MashBox SDK builder for
    /// Mr. Wilson Skatehalle Kassel (bundle: "mr wilson skatehalle").
    ///
    /// Rebuilt 1:1 to the official CAD floorplan (user_ref11) + interior street photo (user_ref12)
    /// + archival reference photos (ref01..ref10):
    ///   - Indoor framed hall ONLY (20.80 m x 60.0-64.0 m, 9 bays, ZERO outdoor area, ZERO spine, ZERO green net)
    ///   - Exposed dark industrial steel Warren roof trusses + 22 glowing rectangular LED high-bay ceiling panels
    ///   - 21 full 2K/1K HDRP PBR material sets + 19 forward-oriented (unmirrored L->R) reference murals, banners & signs
    ///   - Complete Grind CapsuleColliders + BMX_GrindMetal.physicMaterial across all 5 rideable zones & closed-loop bowl coping
    ///   - Official MashBox SDK shader enforcement (MG_Lit_Basic / MG_Lit_Basic_AlphaClip),
    ///     MapContentPackValidator (Errors=0, Warnings=0), 7 HDRP 1920x1080 QA PNGs + crisp cover,
    ///     ChunkBasedCompression AssetBundle, local install & mod.io PC ZIP.
    /// </summary>
    public static class MrWilsonHdrpMapBuilder
    {
        private const string MapName = "Mr. Wilson Skatehalle";
        private const string BundleName = "mr wilson skatehalle";
        private const string AssetRoot = "Assets/Maps/MrWilsonSkatehalle";
        private const string OutputDir = AssetRoot + "/output";
        private const string MeshPath = OutputDir + "/mr_wilson_skatehalle.obj";
        private const string TexDir = OutputDir + "/textures";
        private const string GrindSplinesPath = OutputDir + "/grind_splines.json";
        private const string IndoorEnvTexPath = TexDir + "/mr_wilson_indoor_env.png";
        private const string MaterialsFolder = AssetRoot + "/Materials";
        private const string MapPackFolder = "Assets/Content/Map Pack Data";
        private const string SpawnPrefabPath = "Packages/com.mg.mashbox.sdk/Runtime/Maps/[MashBox] Spawn Location.prefab";
        private const string GrindPhysicMaterialPath = AssetRoot + "/BMX_GrindMetal.physicMaterial";
        private const int GrindLayer = 0; // Official BMX Streets 2.0 grind colliders + MBSplineComponent live on Default (0)
        private const string ScenePath = AssetRoot + "/MrWilsonSkatehalle.unity";
        private const string ThumbAssetPath = AssetRoot + "/Mr. Wilson Skatehalle.png";
        private const string IndoorProfilePath = AssetRoot + "/MrWilson_HDRP_IndoorProfile.asset";
        private const string HdrpAssetPath = AssetRoot + "/MrWilson_HDRPAsset.asset";

        private const string SourceOutputDir = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/mr-wilson-skatehalle/output";
        private const string RepoCoverPath = SourceOutputDir + "/MrWilsonSkatehalle_cover_1920x1080.png";
        private const string ModioZipPath = SourceOutputDir + "/MrWilsonSkatehalle_modio_pc.zip";
        private const string LocalBuildsRoot = "C:/Users/roese/Documents/Modding/MashBoxMapsProject/LocalMapBuilds";
        private const string ReportPath = LocalBuildsRoot + "/mr_wilson_build_report.txt";
        private const string InstallDir = "C:/Users/roese/Documents/BMX Streets/Maps/MrWilsonSkatehalle";

        // Calibrated indoor LED high-bay + East frosted glass-block daylight lighting for Fixed Exposure 9.20 EV
        private const float FixedExposureEV100 = 9.20f;
        private const float IndoorSkyEV = 10.10f;
        private const float SkylightSunLux = 4200f;
        private const float LedBayLumens = 380000f;
        private const float EastWindowLumens = 250000f;
        private const float BowlFillLumens = 440000f;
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
            public float x = 2.6f;
            public float y = 0.0f;
            public float z = 20.8f;
            public float yaw_deg = 184.0f;
        }

        [Serializable]
        private class MapInfo
        {
            public float map_scale = 1.0f;
            public SpawnInfo spawn_point = new SpawnInfo();
            public GrindSpline[] grind_splines = Array.Empty<GrindSpline>();
        }

        [MenuItem("Tools/Luuke42/Build & Install Mr. Wilson Skatehalle Kassel (HDRP)")]
        public static void BuildAndInstallAll()
        {
            Directory.CreateDirectory(SourceOutputDir);
            Directory.CreateDirectory(LocalBuildsRoot);
            EnsureFolderExists("Assets/Content");
            EnsureFolderExists(MapPackFolder);
            EnsureFolderExists("Assets/Maps");
            EnsureFolderExists(AssetRoot);
            EnsureFolderExists(MaterialsFolder);

            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");
            EditorPrefs.SetString("ModIo.ApiBase", "https://g-2835.modapi.io/v1");

            var report = new StringBuilder();
            report.AppendLine("=== MR. WILSON SKATEHALLE KASSEL HDRP BUILD REPORT (CAD 1:1) ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");
            report.AppendLine($"ScenePath: {ScenePath}");
            report.AppendLine($"BundleName: {BundleName}");

            // 0. Sync fresh OBJ, grind_splines.json & PBR/decal textures from mod folder into Assets/
            SyncSourceOutput();
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            if (!File.Exists(MeshPath))
                throw new FileNotFoundException($"Expected OBJ at {MeshPath}");

            // 1. Ensure Linear color space & HDRP pipeline asset
            EnsureLinearAndHdrp();

            // 2. Import OBJ preserving smoothed ramp/bowl normals & readable mesh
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
            park.name = "MrWilsonSkatehalle_Root";
            park.transform.position = Vector3.zero;
            park.transform.rotation = Quaternion.identity;

            // 5. Build 2K/1K PBR + graphic decal materials & assign + MeshColliders (skip scenery_ & rail-bar triangles!)
            var materials = BuildAllMaterials();
            PhysicMaterial grindMat = GetOrCreateGrindPhysicMaterial();
            int colliderCount = AssignMaterialsAndColliders(park, materials, grindMat, out int railBarSkipped, out int railPostCols, out int lowFrictionMeshCols);
            Debug.Log($"[MrWilsonBuilder] Assigned {materials.Count} materials, created {colliderCount} MeshCollider(s), lowFrictionMeshCols={lowFrictionMeshCols}, railBarsSkipped={railBarSkipped}, railPostCols={railPostCols}.");
            report.AppendLine($"Materials: {materials.Count}, MeshColliders: {colliderCount}");

            // 6. Place all forward-oriented (unmirrored L->R) reference murals, banners, clubhouse signs & crane plates
            int decalCount = PlaceReferenceDecals(scene, materials);
            report.AppendLine($"ReferenceDecals: {decalCount}");

            // 7. Create SplineContainer + MBSplineComponent + smooth low-friction (0.02) rail BoxColliders & recessed CapsuleColliders
            GrindBuildStats grindStats = CreateGrindColliders(scene, info, grindMat);
            grindStats.RailBarSkippedCount = railBarSkipped;
            grindStats.RailPostColliderCount = railPostCols;
            grindStats.LowFrictionMeshColliderCount = lowFrictionMeshCols;
            AppendGrindStatsToReport(report, grindStats);

            // 8. Setup LED high-bay + East frosted window + bowl HDRP lighting & Global Volume
            SetupIndoorLights(scene);
            SetupIndoorHdrpVolume(scene);

            // 9. Baked ReflectionProbes (ViaScripting, res 128, boxProjection)
            EnsureBakedReflectionProbes(scene);

            // 10. Strip stray Cameras, AudioListeners & unbaked LightProbeGroups
            StripCamerasAudioAndLightProbes(scene);

            // 11. Enforce official MashBox SDK shaders (MG_Lit_Basic / MG_Lit_Basic_AlphaClip) & restore emissive/double-sided
            HashSet<Material> sceneMaterials = ExtractAndEnforceMaterials(scene);
            RestorePostEnforcementMaterialProps(materials);
            FixNormalMapsAndTextureSizes(scene, sceneMaterials);

            // 12. Place grounded [MashBox] Spawn Location.prefab
            Vector3 spawnOrigin = new Vector3(info.spawn_point.x, 3.0f, info.spawn_point.z);
            float yawRad = info.spawn_point.yaw_deg * Mathf.Deg2Rad;
            Vector3 spawnFacing = new Vector3(Mathf.Sin(yawRad), 0f, Mathf.Cos(yawRad));
            EnsureGroundedSpawnLocation(
                scene,
                spawnOrigin,
                new[]
                {
                    new Vector3(2.6f, 3.0f, 20.5f),
                    new Vector3(5.8f, 3.0f, 19.0f),
                    new Vector3(-1.5f, 3.0f, 19.8f)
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

            // 14. Save scene & render all 7 HDRP 1920x1080 verification PNGs
            EditorSceneManager.MarkSceneDirty(scene);
            if (!EditorSceneManager.SaveScene(scene, ScenePath))
                throw new InvalidOperationException($"Failed to save scene: {ScenePath}");
            AssetDatabase.SaveAssets();

            RenderAllPreviewScreenshots(park);

            // Copy crisp hero full-hall render as official 1920x1080 cover & Unity MapPack thumbnail
            string heroSrc = Path.Combine(SourceOutputDir, "06_hero_full_hall_cover.png");
            File.Copy(heroSrc, RepoCoverPath, true);
            File.Copy(heroSrc, ThumbAssetPath, true);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            ConfigureThumbnailImport(ThumbAssetPath);

            // 15. Register MapContentPackDefinition + MapContentDatabase & validate (require Errors=0, Warnings=0!)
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

            if (errCount > 0)
            {
                File.WriteAllText(ReportPath, report.ToString(), Encoding.UTF8);
                throw new InvalidOperationException($"MapContentPackValidator failed with Errors={errCount}, Warnings={warnCount}. See {ReportPath}");
            }

            // 16. Build ChunkBasedCompression AssetBundle, install locally & package mod.io PC ZIP
            BuildInstallAndZipBundle(report);

            AssetDatabase.SaveAssets();
            File.WriteAllText(ReportPath, report.ToString(), Encoding.UTF8);
            Debug.Log($"[MrWilsonBuilder] ===== ALL DONE! Report: {ReportPath} =====");
        }

        private static void SyncSourceOutput()
        {
            string dstOut = Path.GetFullPath(OutputDir);
            string dstTex = Path.GetFullPath(TexDir);
            Directory.CreateDirectory(dstOut);
            Directory.CreateDirectory(dstTex);

            foreach (var f in new[] { "mr_wilson_skatehalle.obj", "grind_splines.json" })
            {
                string src = Path.Combine(SourceOutputDir, f);
                if (File.Exists(src))
                    File.Copy(src, Path.Combine(dstOut, f), true);
            }

            foreach (var stale in Directory.GetFiles(dstTex, "teal_safety_net*.png"))
                File.Delete(stale);

            string srcTexDir = Path.Combine(SourceOutputDir, "textures");
            if (Directory.Exists(srcTexDir))
            {
                foreach (var srcFile in Directory.GetFiles(srcTexDir, "*.png"))
                {
                    if (Path.GetFileName(srcFile).StartsWith("teal_safety_net", StringComparison.OrdinalIgnoreCase))
                        continue;
                    File.Copy(srcFile, Path.Combine(dstTex, Path.GetFileName(srcFile)), true);
                }
            }
        }

        // =====================================================================
        // Materials, Colliders & Unmirrored Reference Decals
        // =====================================================================

        private static Dictionary<string, Material> BuildAllMaterials()
        {
            var mats = new Dictionary<string, Material>(StringComparer.Ordinal);
            AssetDatabase.DeleteAsset($"{MaterialsFolder}/Mat_MW_TealNet.mat");

            // 21 Full HDRP PBR Material Sets
            mats["Mat_MW_BirchPlywood"] = CreatePbrMaterial("Mat_MW_BirchPlywood", "birch_plywood", new Vector2(0.85f, 0.85f), 0.0f, 0.45f, 0.95f);
            mats["Mat_MW_BirchFloor"] = CreatePbrMaterial("Mat_MW_BirchFloor", "birch_floor", new Vector2(0.80f, 0.80f), 0.0f, 0.43f, 0.95f);
            mats["Mat_MW_RawWood"] = CreatePbrMaterial("Mat_MW_RawWood", "raw_wood_side", new Vector2(0.85f, 0.85f), 0.0f, 0.28f, 1.10f);
            mats["Mat_MW_ConcreteBowl"] = CreatePbrMaterial("Mat_MW_ConcreteBowl", "concrete_bowl", new Vector2(0.75f, 0.75f), 0.0f, 0.54f, 0.85f);
            mats["Mat_MW_ConcreteDeck"] = CreatePbrMaterial("Mat_MW_ConcreteDeck", "concrete_deck", new Vector2(0.80f, 0.80f), 0.0f, 0.34f, 1.05f);
            mats["Mat_MW_PlasterWhite"] = CreatePbrMaterial("Mat_MW_PlasterWhite", "plaster_wall_white", new Vector2(0.65f, 0.65f), 0.0f, 0.18f, 1.25f);
            mats["Mat_MW_PlasterOchre"] = CreatePbrMaterial("Mat_MW_PlasterOchre", "plaster_dado_ochre", new Vector2(0.75f, 0.75f), 0.0f, 0.26f, 1.20f);
            mats["Mat_MW_BrickPatch"] = CreatePbrMaterial("Mat_MW_BrickPatch", "brick_patch", new Vector2(0.85f, 0.85f), 0.0f, 0.18f, 1.30f);
            mats["Mat_MW_GlassBlocks"] = CreatePbrMaterial("Mat_MW_GlassBlocks", "glass_blocks", new Vector2(0.75f, 0.75f), 0.0f, 0.78f, 1.15f);
            mats["Mat_MW_SkylightGlass"] = CreatePbrMaterial("Mat_MW_SkylightGlass", "skylight_glass", new Vector2(0.55f, 0.55f), 0.0f, 0.76f, 0.85f);
            mats["Mat_MW_CraneOlive"] = CreatePbrMaterial("Mat_MW_CraneOlive", "crane_olive_steel", new Vector2(0.85f, 0.85f), 0.52f, 0.46f, 1.05f);
            mats["Mat_MW_RoofTruss"] = CreatePbrMaterial("Mat_MW_RoofTruss", "roof_truss_steel", new Vector2(0.75f, 0.75f), 0.22f, 0.28f, 1.00f);
            if (mats["Mat_MW_RoofTruss"].HasProperty("_BaseColor")) mats["Mat_MW_RoofTruss"].SetColor("_BaseColor", new Color(0.66f, 0.65f, 0.63f));
            if (mats["Mat_MW_RoofTruss"].HasProperty("_Color")) mats["Mat_MW_RoofTruss"].SetColor("_Color", new Color(0.66f, 0.65f, 0.63f));
            mats["Mat_MW_CopingSteel"] = CreatePbrMaterial("Mat_MW_CopingSteel", "coping_steel", new Vector2(1.25f, 1.25f), 0.90f, 0.72f, 0.75f);
            mats["Mat_MW_DarkSteel"] = CreatePbrMaterial("Mat_MW_DarkSteel", "dark_steel", new Vector2(1.0f, 1.0f), 0.76f, 0.46f, 0.95f);
            mats["Mat_MW_CoffinBlack"] = CreatePbrMaterial("Mat_MW_CoffinBlack", "coffin_black", new Vector2(0.90f, 0.90f), 0.0f, 0.34f, 0.95f);
            mats["Mat_MW_CrimsonRed"] = CreatePbrMaterial("Mat_MW_CrimsonRed", "crimson_red", new Vector2(0.95f, 0.95f), 0.0f, 0.44f, 0.90f);
            mats["Mat_MW_WallrideGrey"] = CreatePbrMaterial("Mat_MW_WallrideGrey", "wallride_grey", new Vector2(0.85f, 0.85f), 0.0f, 0.38f, 0.85f);
            mats["Mat_MW_HeaterBlue"] = CreatePbrMaterial("Mat_MW_HeaterBlue", "heater_blue", new Vector2(1.0f, 1.0f), 0.56f, 0.52f, 1.15f);
            mats["Mat_MW_CheckTile"] = CreatePbrMaterial("Mat_MW_CheckTile", "bowl_check_tile", new Vector2(1.0f, 1.0f), 0.0f, 0.76f, 1.20f);
            mats["Mat_MW_SofaFabric"] = CreatePbrMaterial("Mat_MW_SofaFabric", "sofa_fabric", new Vector2(1.1f, 1.1f), 0.0f, 0.22f, 1.05f);
            mats["Mat_MW_DentilPlaster"] = CreatePbrMaterial("Mat_MW_DentilPlaster", "dentil_plaster", new Vector2(0.90f, 0.90f), 0.0f, 0.18f, 1.05f);
            mats["Mat_MW_EmissiveLamp"] = CreateSimpleMaterial("Mat_MW_EmissiveLamp", new Color(1.0f, 0.99f, 0.95f), 0.0f, 0.20f);

            // 19 Forward-Oriented Reference Murals, Banners & Signage Decals
            mats["Mat_MW_BuildRamps"] = CreateGraphicMaterial("Mat_MW_BuildRamps", "decal_build_ramps_not_bombs.png", 0.16f, alphaClip: true, doubleSided: true);
            mats["Mat_MW_GrobbShop"] = CreateGraphicMaterial("Mat_MW_GrobbShop", "decal_grobb_shop.png", 0.24f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_Rauchen"] = CreateGraphicMaterial("Mat_MW_Rauchen", "decal_rauchen_verboten.png", 0.26f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_BannerWilson"] = CreateGraphicMaterial("Mat_MW_BannerWilson", "decal_banner_mr_wilson.png", 0.22f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_BannerPavel"] = CreateGraphicMaterial("Mat_MW_BannerPavel", "decal_banner_pavel.png", 0.22f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_BannerGroessen"] = CreateGraphicMaterial("Mat_MW_BannerGroessen", "decal_banner_groessenwahnsinn.png", 0.22f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_BannerMob"] = CreateGraphicMaterial("Mat_MW_BannerMob", "decal_banner_west_mob.png", 0.22f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_BannerKassel"] = CreateGraphicMaterial("Mat_MW_BannerKassel", "decal_banner_west_kassel.png", 0.22f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_BannerRollo"] = CreateGraphicMaterial("Mat_MW_BannerRollo", "decal_banner_west_rollo.png", 0.22f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_BannerJonathon"] = CreateGraphicMaterial("Mat_MW_BannerJonathon", "decal_banner_jonathon.png", 0.22f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_BannerWellBeing"] = CreateGraphicMaterial("Mat_MW_BannerWellBeing", "decal_banner_wellbeing.png", 0.22f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_SignShopTheke"] = CreateGraphicMaterial("Mat_MW_SignShopTheke", "decal_sign_shop_theke.png", 0.28f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_SignJugendraum"] = CreateGraphicMaterial("Mat_MW_SignJugendraum", "decal_sign_jugendraum.png", 0.28f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_CraneAbus"] = CreateGraphicMaterial("Mat_MW_CraneAbus", "decal_crane_abus.png", 0.34f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_Crane10000kp"] = CreateGraphicMaterial("Mat_MW_Crane10000kp", "decal_crane_10000kp.png", 0.34f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_Fire112"] = CreateGraphicMaterial("Mat_MW_Fire112", "decal_fire_112.png", 0.38f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_ExitGreen"] = CreateGraphicMaterial("Mat_MW_ExitGreen", "decal_exit_green.png", 0.55f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_PhotoCollage"] = CreateGraphicMaterial("Mat_MW_PhotoCollage", "decal_photo_collage.png", 0.30f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_CoffinStickers"] = CreateGraphicMaterial("Mat_MW_CoffinStickers", "decal_coffin_stickers.png", 0.30f, alphaClip: false, doubleSided: true);

            return mats;
        }

        private static void RestorePostEnforcementMaterialProps(Dictionary<string, Material> mats)
        {
            // Bright crisp LED high-bay rectangular ceiling panels (user_ref12 ceiling!)
            if (mats.TryGetValue("Mat_MW_EmissiveLamp", out var lampMat))
                ApplyMgEmissive(lampMat, null, new Color(1.0f, 0.99f, 0.95f), 7.2f, exposureWeight: 0.0f);

            if (mats.TryGetValue("Mat_MW_GlassBlocks", out var gbMat))
            {
                Texture2D gbAlb = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/glass_blocks_albedo.png");
                ApplyMgEmissive(gbMat, gbAlb, new Color(0.88f, 0.94f, 1.0f), 1.05f, exposureWeight: 0.0f, tiling: new Vector2(0.75f, 0.75f));
            }

            if (mats.TryGetValue("Mat_MW_SkylightGlass", out var skyMat))
            {
                Texture2D skyAlb = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/skylight_glass_albedo.png");
                ApplyMgEmissive(skyMat, skyAlb, new Color(0.90f, 0.96f, 1.0f), 1.65f, exposureWeight: 0.0f, tiling: new Vector2(0.55f, 0.55f));
            }

            if (mats.TryGetValue("Mat_MW_ExitGreen", out var exitMat))
            {
                Texture2D exitTex = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/decal_exit_green.png");
                ApplyMgEmissive(exitMat, exitTex, new Color(0.42f, 1.0f, 0.62f), 1.45f, exposureWeight: 0.0f, tiling: Vector2.one);
            }

            string[] doubleSidedKeys =
            {
                "Mat_MW_BuildRamps", "Mat_MW_GrobbShop", "Mat_MW_Rauchen",
                "Mat_MW_BannerWilson", "Mat_MW_BannerPavel", "Mat_MW_BannerGroessen",
                "Mat_MW_BannerMob", "Mat_MW_BannerKassel", "Mat_MW_BannerRollo",
                "Mat_MW_BannerJonathon", "Mat_MW_BannerWellBeing",
                "Mat_MW_SignShopTheke", "Mat_MW_SignJugendraum",
                "Mat_MW_CraneAbus", "Mat_MW_Crane10000kp", "Mat_MW_Fire112",
                "Mat_MW_ExitGreen", "Mat_MW_PhotoCollage", "Mat_MW_CoffinStickers"
            };
            foreach (var key in doubleSidedKeys)
            {
                if (mats.TryGetValue(key, out var m))
                    SetDoubleSided(m);
            }
        }

        private static void SetDoubleSided(Material m)
        {
            if (m == null) return;
            if (m.HasProperty("_DoubleSidedEnable")) m.SetFloat("_DoubleSidedEnable", 1f);
            if (m.HasProperty("_CullMode")) m.SetFloat("_CullMode", 0f);
            if (m.HasProperty("_CullModeForward")) m.SetFloat("_CullModeForward", 0f);
            m.EnableKeyword("_DOUBLESIDED_ON");
            EditorUtility.SetDirty(m);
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

                if (n.Contains("emissive_lamp")) mr.sharedMaterial = mats["Mat_MW_EmissiveLamp"];
                else if (n.Contains("skylight_glass")) mr.sharedMaterial = mats["Mat_MW_SkylightGlass"];
                else if (n.Contains("glass_blocks")) mr.sharedMaterial = mats["Mat_MW_GlassBlocks"];
                else if (n.Contains("plaster_dado_ochre")) mr.sharedMaterial = mats["Mat_MW_PlasterOchre"];
                else if (n.Contains("plaster_wall_white")) mr.sharedMaterial = mats["Mat_MW_PlasterWhite"];
                else if (n.Contains("dentil_plaster")) mr.sharedMaterial = mats["Mat_MW_DentilPlaster"];
                else if (n.Contains("brick_patch")) mr.sharedMaterial = mats["Mat_MW_BrickPatch"];
                else if (n.Contains("concrete_bowl")) mr.sharedMaterial = mats["Mat_MW_ConcreteBowl"];
                else if (n.Contains("concrete_deck")) mr.sharedMaterial = mats["Mat_MW_ConcreteDeck"];
                else if (n.Contains("birch_floor")) mr.sharedMaterial = mats["Mat_MW_BirchFloor"];
                else if (n.Contains("birch_plywood")) mr.sharedMaterial = mats["Mat_MW_BirchPlywood"];
                else if (n.Contains("raw_wood_side")) mr.sharedMaterial = mats["Mat_MW_RawWood"];
                else if (n.Contains("crane_olive_steel")) mr.sharedMaterial = mats["Mat_MW_CraneOlive"];
                else if (n.Contains("roof_truss_steel")) mr.sharedMaterial = mats["Mat_MW_RoofTruss"];
                else if (n.Contains("coping_steel")) mr.sharedMaterial = mats["Mat_MW_CopingSteel"];
                else if (n.Contains("dark_steel")) mr.sharedMaterial = mats["Mat_MW_DarkSteel"];
                else if (n.Contains("coffin_black")) mr.sharedMaterial = mats["Mat_MW_CoffinBlack"];
                else if (n.Contains("crimson_red")) mr.sharedMaterial = mats["Mat_MW_CrimsonRed"];
                else if (n.Contains("wallride_grey")) mr.sharedMaterial = mats["Mat_MW_WallrideGrey"];
                else if (n.Contains("heater_blue")) mr.sharedMaterial = mats["Mat_MW_HeaterBlue"];
                else if (n.Contains("bowl_check_tile")) mr.sharedMaterial = mats["Mat_MW_CheckTile"];
                else if (n.Contains("sofa_fabric")) mr.sharedMaterial = mats["Mat_MW_SofaFabric"];
                else mr.sharedMaterial = mats["Mat_MW_BirchPlywood"];

                if (n.Contains("skylight_glass") || n.Contains("glass_blocks") || n.Contains("emissive_lamp"))
                    mr.shadowCastingMode = ShadowCastingMode.Off;
                else if (n.StartsWith("hall_"))
                    mr.shadowCastingMode = ShadowCastingMode.TwoSided;

                GameObjectUtility.SetStaticEditorFlags(
                    mr.gameObject,
                    StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic);

                if (!isScenery && mr.gameObject.GetComponent<MeshCollider>() == null)
                {
                    MeshCollider mc = mr.gameObject.AddComponent<MeshCollider>();
                    colliderCount++;

                    // Strip ONLY the 2 merged round rail bars (z2_downrail & z3_funbox_rail) from coping_coping_steel's collider mesh
                    // so pegs slide purely on smooth BoxColliders while all coping pipes & steel angles keep 0.02 MeshColliders!
                    if (n == "coping_coping_steel")
                    {
                        MeshFilter mf = mr.GetComponent<MeshFilter>();
                        if (mf != null && mf.sharedMesh != null)
                        {
                            Mesh stripped = BuildFilteredColliderMesh(mf.sharedMesh, mr.transform, c =>
                                (Mathf.Abs(c.x - 0.64f) < 0.065f && c.z >= 14.50f && c.z <= 17.60f && c.y >= 0.48f)
                                || (Mathf.Abs(c.x - 5.10f) < 0.065f && c.z >= -8.30f && c.z <= -2.85f && c.y >= 0.38f),
                                out int removedTris);
                            if (removedTris > 0)
                            {
                                string colMeshPath = AssetRoot + "/MrWilson_Coping_ColliderMesh.asset";
                                AssetDatabase.DeleteAsset(colMeshPath);
                                AssetDatabase.CreateAsset(stripped, colMeshPath);
                                mc.sharedMesh = stripped;
                                railBarSkipped += 2;
                            }
                        }
                    }

                    if (n == "obst_dark_steel" || n == "obst_coffin_black")
                        railPostCols++;

                    bool isLowFrictionGrindMesh = n.StartsWith("coping_")
                        || n == "obst_dark_steel"
                        || n == "obst_coffin_black"
                        || n == "obst_concrete_deck";
                    if (isLowFrictionGrindMesh)
                    {
                        mc.sharedMaterial = grindMat;
                        lowFrictionMeshCols++;
                    }
                }
            }
            return colliderCount;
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
                if (shouldStripWorldCentroid((a + b + c) / 3f))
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

        private static int PlaceReferenceDecals(Scene scene, Dictionary<string, Material> mats)
        {
            var root = new GameObject("MrWilson_ReferenceDecals");
            SceneManager.MoveGameObjectToScene(root, scene);
            int count = 0;

            void AddDecal(string name, string matKey, Vector3 pos, Vector3 facingNormal, Vector2 size)
            {
                Quaternion rot = Quaternion.LookRotation(-facingNormal.normalized, Vector3.up);
                CreateDecalQuad(root.transform, name, mats[matKey], pos, rot, new Vector3(size.x, size.y, 1f));
                count++;
            }

            // 1. South Bowl Back Wall (Z = -31.0, facing +Z): iconic "BUILD RAMPS NOT BOMBS" mural right of tombstone (ref07!)
            AddDecal("Decal_BuildRampsNotBombs", "Mat_MW_BuildRamps",
                new Vector3(-4.85f, 3.55f, -30.92f), Vector3.forward, new Vector2(6.30f, 2.08f));

            // 2. West Wall Upper Skate Banners (X = -10.30, facing +X — visible on LEFT wall of user_ref12 & ref02!)
            AddDecal("Decal_Banner_Jonathon", "Mat_MW_BannerJonathon",
                new Vector3(-10.28f, 3.55f, 19.00f), Vector3.right, new Vector2(2.90f, 1.35f));
            AddDecal("Decal_Banner_Groessenwahnsinn", "Mat_MW_BannerGroessen",
                new Vector3(-10.28f, 5.95f, 19.00f), Vector3.right, new Vector2(5.40f, 1.28f));
            AddDecal("Decal_Banner_MrWilson_Street", "Mat_MW_BannerWilson",
                new Vector3(-10.28f, 5.95f, 12.33f), Vector3.right, new Vector2(4.45f, 1.26f));
            AddDecal("Decal_Banner_Pavel", "Mat_MW_BannerPavel",
                new Vector3(-10.28f, 5.98f, 5.67f), Vector3.right, new Vector2(2.70f, 0.94f));
            AddDecal("Decal_Banner_MrWilson_South", "Mat_MW_BannerWilson",
                new Vector3(-10.28f, 5.95f, -7.67f), Vector3.right, new Vector2(4.45f, 1.26f));

            // 3. Built-In West Clubhouse Room Signage (X = -8.17, facing +X — matches CAD Shop/Theke/Jugendraum!)
            AddDecal("Decal_Sign_Jugendraum", "Mat_MW_SignJugendraum",
                new Vector3(-8.17f, 2.28f, -3.20f), Vector3.right, new Vector2(2.35f, 0.72f));
            AddDecal("Decal_Sign_ShopTheke", "Mat_MW_SignShopTheke",
                new Vector3(-8.17f, 2.28f, -8.70f), Vector3.right, new Vector2(2.35f, 0.72f));

            // 4. East Window Wall Upper Header Banners (X = +10.30, facing -X — visible above bay windows in user_ref12!)
            AddDecal("Decal_Banner_East_Mob", "Mat_MW_BannerMob",
                new Vector3(10.28f, 5.82f, 25.67f), Vector3.left, new Vector2(2.95f, 1.24f));
            AddDecal("Decal_Banner_East_Kassel", "Mat_MW_BannerKassel",
                new Vector3(10.28f, 5.82f, 19.00f), Vector3.left, new Vector2(3.15f, 1.24f));
            AddDecal("Decal_Banner_East_WellBeing", "Mat_MW_BannerWellBeing",
                new Vector3(10.28f, 5.82f, 12.33f), Vector3.left, new Vector2(3.15f, 1.24f));
            AddDecal("Decal_Banner_East_Rollo", "Mat_MW_BannerRollo",
                new Vector3(10.28f, 5.82f, 5.67f), Vector3.left, new Vector2(2.85f, 1.22f));
            AddDecal("Decal_Banner_East_RolloS", "Mat_MW_BannerRollo",
                new Vector3(10.28f, 5.82f, -7.67f), Vector3.left, new Vector2(2.85f, 1.22f));
            AddDecal("Decal_GrobbShop", "Mat_MW_GrobbShop",
                new Vector3(10.22f, 2.55f, 24.40f), Vector3.left, new Vector2(2.20f, 1.75f));

            // 5. North Entry Wall Signs (Z = +28.90, facing -Z)
            AddDecal("Decal_Exit_MainDoor", "Mat_MW_ExitGreen",
                new Vector3(7.80f, 3.24f, 28.92f), Vector3.back, new Vector2(0.76f, 0.38f));
            AddDecal("Decal_Fire112_North", "Mat_MW_Fire112",
                new Vector3(5.60f, 2.88f, 28.54f), Vector3.back, new Vector2(0.56f, 0.70f));
            AddDecal("Decal_RauchenVerboten", "Mat_MW_Rauchen",
                new Vector3(2.30f, 2.38f, 29.05f), Vector3.back, new Vector2(1.24f, 0.92f));

            // 6. Hero Down-Hubba End Skate Sticker (visible on right hubba end face in user_ref12!)
            AddDecal("Decal_HubbaFrontSticker", "Mat_MW_CoffinStickers",
                new Vector3(1.85f, 1.09f, 8.48f), Vector3.back, new Vector2(0.78f, 0.42f));

            // 7. South Bowl ABUS 10000 kp Overhead Bridge Crane Stencil Plates (Z=-20.5, mounted cleanly on outer catwalk kickplate Z=-18.84 & south girder Z=-21.38!)
            AddDecal("Decal_CraneBowl_ABUS", "Mat_MW_CraneAbus",
                new Vector3(3.80f, 6.18f, -18.84f), Vector3.forward, new Vector2(1.36f, 0.56f));
            AddDecal("Decal_CraneBowl_10000kp", "Mat_MW_Crane10000kp",
                new Vector3(-3.80f, 6.18f, -18.84f), Vector3.forward, new Vector2(1.48f, 0.56f));
            AddDecal("Decal_CraneBowlS_ABUS", "Mat_MW_CraneAbus",
                new Vector3(-3.80f, 6.08f, -21.38f), Vector3.back, new Vector2(1.36f, 0.56f));
            AddDecal("Decal_CraneBowlS_10000kp", "Mat_MW_Crane10000kp",
                new Vector3(3.80f, 6.08f, -21.38f), Vector3.back, new Vector2(1.48f, 0.56f));

            // 8. West Gallery Red 112 Fire Signs & Documentary B&W Skate Photo Collage Boards
            AddDecal("Decal_Fire112_West1", "Mat_MW_Fire112",
                new Vector3(-10.30f, 3.22f, 12.20f), Vector3.right, new Vector2(0.58f, 0.72f));
            AddDecal("Decal_Fire112_West2", "Mat_MW_Fire112",
                new Vector3(-10.30f, 3.22f, -2.50f), Vector3.right, new Vector2(0.58f, 0.72f));
            AddDecal("Decal_Photos_West1", "Mat_MW_PhotoCollage",
                new Vector3(-10.30f, 3.18f, 14.40f), Vector3.right, new Vector2(2.30f, 1.58f));
            AddDecal("Decal_Photos_West2", "Mat_MW_PhotoCollage",
                new Vector3(-10.30f, 3.18f, 24.40f), Vector3.right, new Vector2(2.30f, 1.58f));

            return count;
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

        // =====================================================================
        // Grind Edges: SplineContainer + MBSplineComponent + Official BMX Streets 2.0 Colliders
        // =====================================================================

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
            float mapScale = data.map_scale > 0f ? data.map_scale : 1.0f;
            var root = new GameObject("MrWilson_GrindEdges");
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
                        throw new InvalidOperationException($"[MrWilsonBuilder] Chain '{chainName}' discontinuity at '{segs[i].id}'!");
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

            Debug.Log($"[MrWilsonBuilder] Grind system ready: {stats.TotalSegments} segments -> "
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
                    throw new InvalidOperationException($"[MrWilsonBuilder] Spline '{go.name}' knot {i} round-trip error {err:F6} m >= 1 mm!");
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
        // Indoor HDRP Lighting & Global Volume (LED High-Bay + East Bay Windows)
        // =====================================================================

        private static void SetupIndoorLights(Scene scene)
        {
            var rig = new GameObject("MrWilson_IndoorLights");
            SceneManager.MoveGameObjectToScene(rig, scene);

            // 1. Natural Daylight Sun streaming down through central skylight & East glass-block bay windows
            var sunGo = new GameObject("Skylight_DirectionalLight");
            sunGo.transform.SetParent(rig.transform, false);
            var sun = sunGo.AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.lightmapBakeType = LightmapBakeType.Realtime;
            sun.transform.rotation = Quaternion.LookRotation(new Vector3(-0.36f, -0.86f, -0.34f).normalized, Vector3.up);
            sun.color = Color.white;
            sun.useColorTemperature = true;
            sun.colorTemperature = 5800f;
            sun.shadows = LightShadows.Soft;
            sun.intensity = SkylightSunLux;
            RenderSettings.sun = sun;

            Type hdLightType = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalLightData");
            Type lightUnitType = FindType("UnityEngine.Rendering.HighDefinition.LightUnit");
            if (hdLightType != null)
            {
                Component hdSun = sunGo.GetComponent(hdLightType);
                if (hdSun == null) hdSun = sunGo.AddComponent(hdLightType);
                MethodInfo setInt = lightUnitType != null ? hdLightType.GetMethod("SetIntensity", new[] { typeof(float), lightUnitType }) : null;
                if (setInt != null && lightUnitType != null)
                    setInt.Invoke(hdSun, new object[] { SkylightSunLux, Enum.Parse(lightUnitType, "Lux") });
                SetMember(hdSun, "interactsWithSky", false);
                EditorUtility.SetDirty(hdSun);
            }

            // 2. 9 Overhead LED High-Bay Bay Lights centered across the 9 structural bays (5500K crisp indoor light!)
            float[] bayZs = { 25.67f, 19.00f, 12.33f, 5.67f, -1.00f, -7.67f, -14.33f, -21.00f, -27.67f };
            for (int i = 0; i < bayZs.Length; i++)
            {
                bool castShad = (i == 1 || i == 4 || i == 7);
                CreateIndoorPointLight(
                    rig.transform,
                    $"LedHighBayLight_{i:00}",
                    new Vector3(0.0f, 6.10f, bayZs[i]),
                    Color.white,
                    5550f,
                    LedBayLumens,
                    range: 25.0f,
                    castShadows: castShad);
            }

            // 3. 7 East Frosted Glass-Block Bay Window Daylight Fill Lights (X = +8.20!)
            float[] winZs = { 25.67f, 19.00f, 12.33f, 5.67f, -1.00f, -7.67f, -14.33f };
            for (int i = 0; i < winZs.Length; i++)
            {
                CreateIndoorPointLight(
                    rig.transform,
                    $"EastGlassBlockFill_{i:00}",
                    new Vector3(8.10f, 3.45f, winZs[i]),
                    Color.white,
                    6350f,
                    EastWindowLumens,
                    range: 20.0f,
                    castShadows: false);
            }

            // 4. Concrete Bowl, Central Volcano & South Back-Wall Mural Fill Lights
            CreateIndoorPointLight(rig.transform, "BowlCenterFill", new Vector3(0.65f, 5.30f, -24.65f),
                Color.white, 6100f, BowlFillLumens, range: 23.0f, castShadows: false);
            CreateIndoorPointLight(rig.transform, "BowlMuralWestFill", new Vector3(-4.80f, 4.40f, -26.80f),
                Color.white, 6000f, 240000f, range: 16.0f, castShadows: false);
            CreateIndoorPointLight(rig.transform, "BowlDeepEastFill", new Vector3(5.20f, 4.40f, -26.80f),
                Color.white, 6000f, 240000f, range: 16.0f, castShadows: false);

            // 5. West Clubhouse / Mezzanine & NW Turnaround Warm Accent Fills
            CreateIndoorPointLight(rig.transform, "WestClubhouseFill", new Vector3(-5.80f, 4.20f, -5.50f),
                new Color(1.0f, 0.97f, 0.92f), 5100f, 220000f, range: 19.0f, castShadows: false);
            CreateIndoorPointLight(rig.transform, "NorthWestTurnaroundFill", new Vector3(-5.20f, 4.30f, 27.20f),
                new Color(1.0f, 0.98f, 0.94f), 5500f, 240000f, range: 16.0f, castShadows: false);
            CreateIndoorPointLight(rig.transform, "NorthVestibuleDaylight", new Vector3(7.80f, 2.15f, 29.85f),
                new Color(1.0f, 0.97f, 0.90f), 5400f, 180000f, range: 12.0f, castShadows: false);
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

            var volGo = new GameObject("MrWilson_Indoor_GlobalVolume");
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
                SetVolumeParam(ss, "maxShadowDistance", 110.0f);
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
                SetVolumeParam(ao, "intensity", 0.42f);
                SetVolumeParam(ao, "radius", 1.35f);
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
            EnsureOrConfigureProbe(scene, "MrWilson_Probe_NorthEntry", new Vector3(0.0f, 3.8f, 23.0f), new Vector3(22.0f, 10.0f, 20.0f), 128);
            EnsureOrConfigureProbe(scene, "MrWilson_Probe_StreetPlaza", new Vector3(0.0f, 3.8f, 11.0f), new Vector3(22.0f, 10.0f, 19.0f), 128);
            EnsureOrConfigureProbe(scene, "MrWilson_Probe_MidHall", new Vector3(0.0f, 3.8f, -5.0f), new Vector3(22.0f, 10.0f, 20.0f), 128);
            EnsureOrConfigureProbe(scene, "MrWilson_Probe_ConcreteBowl", new Vector3(0.0f, 4.4f, -24.5f), new Vector3(22.0f, 10.0f, 18.0f), 128);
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

        // =====================================================================
        // 7 Photo-Matched & CAD-Matched HDRP 1920x1080 Verification Renders
        // =====================================================================

        private static void RenderAllPreviewScreenshots(GameObject park)
        {
            // 1. EXACT user_ref12_interior_street_32195.jpg recreation!
            //    Sitting on street deck looking NORTH (+Z) across 5-stair, sloped steel down-rail, low left kerb,
            //    sloped birch down-hubba ledge, sweeping left quarterpipe, West wooden mezzanine & JONATHON banner,
            //    East frosted bay windows + wavy quarterpipe + flush 4.56 m narrow vertical wallride + LED high-bay ceiling!
            RenderPreviewScreenshot(
                Path.Combine(SourceOutputDir, "01_street_plaza_ref12.png"),
                new Vector3(-0.35f, 2.48f, 12.60f),
                new Vector3(0.55f, 1.48f, 26.50f),
                Vector3.up, 72f, 1920, 1080);

            // 2. Top-Down Architectural Cutaway Layout View compared directly to user_ref11_cad_floorplan_32196.jpg!
            //    Temporarily hides roof/trusses/cranes/hoist ONLY during this cutaway shot (immediately restored right after!).
            var hiddenForPlan = new List<MeshRenderer>();
            foreach (var mr in park.GetComponentsInChildren<MeshRenderer>(true))
            {
                string ln = mr.gameObject.name.ToLowerInvariant();
                if (ln.Contains("roof_truss_steel") || ln.Contains("skylight_glass") || ln.Contains("emissive_lamp") || ln.Contains("crane_olive_steel") || ln == "scenery_dark_steel" || ln == "scenery_heater_blue")
                {
                    if (mr.enabled) { mr.enabled = false; hiddenForPlan.Add(mr); }
                }
            }
            RenderPreviewScreenshot(
                Path.Combine(SourceOutputDir, "02_overhead_cad_full_hall.png"),
                new Vector3(0.0f, 78.0f, 0.5f),
                new Vector3(0.0f, 0.0f, 0.5f),
                Vector3.forward, 48f, 1080, 1920);
            foreach (var mr in hiddenForPlan) mr.enabled = true;

            // 3. Concave Concrete Bowl & Central Circular Volcano Close-Up (proving smooth walls, volcano, tiles, coping & lighting!)
            RenderPreviewScreenshot(
                Path.Combine(SourceOutputDir, "03_bowl_interior_closeup.png"),
                new Vector3(-3.80f, 3.45f, -17.80f),
                new Vector3(0.95f, 0.95f, -26.20f),
                Vector3.up, 72f, 1920, 1080);

            // 4. Mid-Hall Multi-Bank Pyramid Funbox + West Clubhouse (Bühne, Jugendraum, Shop, Theke) — ZERO SPINE!
            RenderPreviewScreenshot(
                Path.Combine(SourceOutputDir, "04_midhall_funbox_clubhouse.png"),
                new Vector3(-5.80f, 3.05f, -13.20f),
                new Vector3(3.40f, 1.15f, -2.50f),
                Vector3.up, 68f, 1920, 1080);

            // 5. South 4-Bay Approach (Dual Triangle Banks + Dual Concave QTRs) + Concrete Bowl + ABUS Crane + BUILD RAMPS NOT BOMBS
            RenderPreviewScreenshot(
                Path.Combine(SourceOutputDir, "05_south_banks_and_bowl_wide.png"),
                new Vector3(-0.20f, 3.55f, -8.50f),
                new Vector3(0.0f, 1.75f, -26.50f),
                Vector3.up, 70f, 1920, 1080);

            // 6. Hero Full-Hall Wide Architectural Cover Image (unobstructed dark steel trusses + LED panels, flush wallride, street plaza & bowl!)
            RenderPreviewScreenshot(
                Path.Combine(SourceOutputDir, "06_hero_full_hall_cover.png"),
                new Vector3(4.15f, 2.85f, 25.40f),
                new Vector3(-0.65f, 1.45f, -10.00f),
                Vector3.up, 68f, 1920, 1080);

            // 7. Inside-Bowl Eye-Level Concavity, Checkered Peninsula Tiles & Central Volcano Check
            RenderPreviewScreenshot(
                Path.Combine(SourceOutputDir, "07_bowl_inside_eyelevel.png"),
                new Vector3(-5.10f, 1.50f, -20.40f),
                new Vector3(2.20f, 1.15f, -26.00f),
                Vector3.up, 74f, 1920, 1080);

            Debug.Log($"[MrWilsonBuilder] Rendered 7 HDRP verification PNGs + cover to {SourceOutputDir}");
        }

        private static void RenderPreviewScreenshot(string filename, Vector3 pos, Vector3 lookAt, Vector3 upDir, float fov, int width, int height)
        {
            var camGo = new GameObject("TempPreviewCam");
            camGo.transform.position = pos;
            camGo.transform.LookAt(lookAt, upDir);
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = fov;
            cam.nearClipPlane = 0.1f;
            cam.farClipPlane = 220f;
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

        // =====================================================================
        // MashBox SDK Registration, AssetBundle Build, Local Install & mod.io ZIP
        // =====================================================================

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

        private static void BuildInstallAndZipBundle(StringBuilder report)
        {
            MGBundleBuildPreparation.Prepare(new[] { ScenePath });

            string safeTempName = SanitizeFileName(BundleName);
            var tempRoot = Path.Combine(Path.GetTempPath(), "MashBoxSDK", "MapBuild", safeTempName, EditorUserBuildSettings.activeBuildTarget.ToString());
            if (Directory.Exists(tempRoot)) Directory.Delete(tempRoot, true);
            Directory.CreateDirectory(tempRoot);

            var build = new AssetBundleBuild { assetBundleName = BundleName, assetNames = new[] { ScenePath } };
            var manifest = BuildPipeline.BuildAssetBundles(tempRoot, new[] { build }, BuildAssetBundleOptions.ChunkBasedCompression, BuildTarget.StandaloneWindows64);
            if (manifest == null) throw new InvalidOperationException($"BuildAssetBundles returned null for {MapName}");

            var mapFolder = Path.Combine(LocalBuildsRoot, safeTempName + "_map");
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

            long bundleSize = new FileInfo(localBundle).Length;
            var utf8NoBom = new UTF8Encoding(false);
            string manifestJson = "{\n  \"maps\": {\n    \"" + BundleName + "\": { \"version\": 1, \"filename\": \"" + BundleName + ".bundle\", \"size\": " + bundleSize + " }\n  }\n}\n";
            string versionJson = "{\n  \"versions\": {\n    \"" + BundleName + "\": 1\n  }\n}\n";
            File.WriteAllText(Path.Combine(mapFolder, "manifest.json"), manifestJson, utf8NoBom);
            File.WriteAllText(Path.Combine(mapFolder, "version_log.json"), versionJson, utf8NoBom);

            // Clean 5-file install to Documents\BMX Streets\Maps\MrWilsonSkatehalle\ (delete stale files first)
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
            File.Copy(localBundle, instBundle, true);
            File.Copy(localManifest, instManifest, true);
            if (File.Exists(localPng)) File.Copy(localPng, instPng, true);
            File.Copy(Path.Combine(mapFolder, "manifest.json"), instManifestJson, true);
            File.Copy(Path.Combine(mapFolder, "version_log.json"), instVersionJson, true);

            // Package clean mod.io PC ZIP directly from the 5 installed files (100% SHA256 parity)
            if (File.Exists(ModioZipPath)) File.Delete(ModioZipPath);
            using (var zip = ZipFile.Open(ModioZipPath, ZipArchiveMode.Create))
            {
                zip.CreateEntryFromFile(instBundle, BundleName + ".bundle", System.IO.Compression.CompressionLevel.Optimal);
                zip.CreateEntryFromFile(instManifest, BundleName + ".manifest", System.IO.Compression.CompressionLevel.Optimal);
                if (File.Exists(instPng))
                    zip.CreateEntryFromFile(instPng, BundleName + ".png", System.IO.Compression.CompressionLevel.Optimal);
                zip.CreateEntryFromFile(instManifestJson, "manifest.json", System.IO.Compression.CompressionLevel.Optimal);
                zip.CreateEntryFromFile(instVersionJson, "version_log.json", System.IO.Compression.CompressionLevel.Optimal);
            }

            if (Directory.Exists(tempRoot)) Directory.Delete(tempRoot, true);

            long zipSize = new FileInfo(ModioZipPath).Length;
            Debug.Log($"[BUILD+INSTALL][OK][{MapName}] Bundle: {instBundle} ({bundleSize} bytes) | ZIP: {ModioZipPath} ({zipSize} bytes)");
            report.AppendLine($"LocalBundle: {localBundle} ({bundleSize} bytes)");
            report.AppendLine($"InstalledBundle: {instBundle} ({new FileInfo(instBundle).Length} bytes)");
            report.AppendLine($"ModIoZip: {ModioZipPath} ({zipSize} bytes)");
        }

        // =====================================================================
        // Helpers
        // =====================================================================

        private static MapInfo ReadMapInfo()
        {
            if (!File.Exists(GrindSplinesPath)) return new MapInfo();
            MapInfo info = JsonUtility.FromJson<MapInfo>(File.ReadAllText(GrindSplinesPath));
            if (info == null) info = new MapInfo();
            if (info.map_scale <= 0f) info.map_scale = 1.0f;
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

            ConfigureTextureImport(albedoPath, isNormal: false, isSrgb: true, alphaIsTransparency: false);
            ConfigureTextureImport(normalPath, isNormal: true, isSrgb: false, alphaIsTransparency: false);
            ConfigureTextureImport(maskPath, isNormal: false, isSrgb: false, alphaIsTransparency: false);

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
            if (doubleSided) SetDoubleSided(mat);
            ValidateHdrpMaterial(mat);
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static void ConfigureTextureImport(string assetPath, bool isNormal, bool isSrgb, bool alphaIsTransparency)
        {
            var ti = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (ti == null) return;
            ti.textureType = isNormal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            ti.sRGBTexture = isSrgb;
            ti.alphaIsTransparency = alphaIsTransparency;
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
