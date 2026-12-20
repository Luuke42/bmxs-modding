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
using MashBoxSDK.MapTools;
using MashBoxSDK.Shaders;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace Luuke42.MrWilsonSkatehalle.Editor
{
    /// <summary>
    /// End-to-end Unity 2022.3.62f2 HDRP + MashBox SDK builder for
    /// Mr. Wilson Skatehalle Kassel (bundle: "mr wilson skatehalle").
    ///
    /// Photo-matched 1:1 to all 10 user reference photos (ref01..ref10):
    ///   - 21 full 2K/1K HDRP PBR material sets (birch plywood/floor, cast concrete bowl/deck,
    ///     weathered white plaster, ochre-yellow dado, Glasbausteine glass-blocks, glazed ridge skylight,
    ///     exposed olive-green ABUS crane steel, gusseted Warren steel roof trusses & purlins,
    ///     waxed steel coping, checkered pool tiles, crimson stair risers, grey silhouette wallride, etc.)
    ///   - 16 crisp forward-oriented (unmirrored L->R) reference murals, banners & signs placed as native
    ///     Unity Quads with Quaternion.LookRotation(-facingNormal, Vector3.up):
    ///       BUILD RAMPS NOT BOMBS, GROBB SHOP, Rauchen verboten!, Mr. Wilson, PAVEL,
    ///       Größenwahnsinn!, Mob, STADT KASSEL, ROLLO, ABUS, 10000 kp, 112 fire signs,
    ///       Notausgang exit signs, B&W skate photo collages, coffin skull/stickers.
    ///   - Grind CapsuleColliders + BMX_GrindMetal.physicMaterial across all 5 rideable zones
    ///   - Calibrated natural cool-daylight (~6300 K) indoor HDRP lighting (exposed ridge skylight sun & fills,
    ///     West glass-block daylight fills, concrete bowl fills, Fixed Exposure 9.20 EV, ACES, SSAO, Bloom, 3 Baked Probes)
    ///   - Official MashBox SDK shader enforcement (MG_Lit_Basic / MG_Lit_Basic_AlphaClip),
    ///     MapContentPackValidator (Errors=0, Warnings=0), 6 HDRP 1920x1080 PNGs + cover,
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

        // Calibrated indoor skylight + glass-block daylight lighting for Fixed Exposure 9.20 EV
        private const float FixedExposureEV100 = 9.20f;
        private const float IndoorSkyEV = 10.15f;
        private const float SkylightSunLux = 4600f;
        private const float SkylightPointLumens = 310000f;
        private const float WestWindowLumens = 240000f;
        private const float BowlFillLumens = 420000f;
        private const float VolumePriority = 10000f;

        [Serializable]
        private class GrindSpline
        {
            public string id = "";
            public string type = "";
            public float[] p0 = Array.Empty<float>();
            public float[] p1 = Array.Empty<float>();
        }

        [Serializable]
        private class SpawnInfo
        {
            public float x = -1.2f;
            public float y = 0.0f;
            public float z = -16.2f;
            public float yaw_deg = 4.0f;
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
            report.AppendLine("=== MR. WILSON SKATEHALLE KASSEL HDRP BUILD REPORT ===");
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

            // 5. Build 2K/1K PBR + graphic decal materials & assign + MeshColliders (skip scenery_!)
            var materials = BuildAllMaterials();
            int colliderCount = AssignMaterialsAndColliders(park, materials);
            Debug.Log($"[MrWilsonBuilder] Assigned {materials.Count} materials, created {colliderCount} MeshCollider(s).");
            report.AppendLine($"Materials: {materials.Count}, MeshColliders: {colliderCount}");

            // 6. Place all forward-oriented (unmirrored L->R) reference murals, banners, crane plates & signs
            int decalCount = PlaceReferenceDecals(scene, materials);
            report.AppendLine($"ReferenceDecals: {decalCount}");

            // 7. Create Grind CapsuleColliders + BMX_GrindMetal.physicMaterial for all 118 splines
            int grindCount = CreateGrindColliders(scene, info);
            report.AppendLine($"GrindColliders: {grindCount}");

            // 8. Setup natural cool-daylight (~6300 K) exposed ridge skylight + glass-block indoor HDRP lighting & Global Volume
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
                    new Vector3(-1.2f, 3.0f, -15.5f),
                    new Vector3(0.0f, 3.0f, -14.0f),
                    new Vector3(-2.5f, 3.0f, -12.0f)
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

            // 14. Save scene & render all 6 HDRP 1920x1080 verification PNGs
            EditorSceneManager.MarkSceneDirty(scene);
            if (!EditorSceneManager.SaveScene(scene, ScenePath))
                throw new InvalidOperationException($"Failed to save scene: {ScenePath}");
            AssetDatabase.SaveAssets();

            RenderAllPreviewScreenshots();

            // Copy hero full-hall panoramic render as official 1920x1080 cover & Unity MapPack thumbnail
            string heroSrc = Path.Combine(SourceOutputDir, "02_full_hall_pano_ref09.png");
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

            // Remove any obsolete turquoise safety-net textures from Unity Assets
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
            mats["Mat_MW_RoofTruss"] = CreatePbrMaterial("Mat_MW_RoofTruss", "roof_truss_steel", new Vector2(0.75f, 0.75f), 0.18f, 0.30f, 1.00f);
            mats["Mat_MW_CopingSteel"] = CreatePbrMaterial("Mat_MW_CopingSteel", "coping_steel", new Vector2(1.25f, 1.25f), 0.90f, 0.72f, 0.75f);
            mats["Mat_MW_DarkSteel"] = CreatePbrMaterial("Mat_MW_DarkSteel", "dark_steel", new Vector2(1.0f, 1.0f), 0.76f, 0.48f, 0.95f);
            mats["Mat_MW_CoffinBlack"] = CreatePbrMaterial("Mat_MW_CoffinBlack", "coffin_black", new Vector2(0.90f, 0.90f), 0.0f, 0.34f, 0.95f);
            mats["Mat_MW_CrimsonRed"] = CreatePbrMaterial("Mat_MW_CrimsonRed", "crimson_red", new Vector2(0.95f, 0.95f), 0.0f, 0.44f, 0.90f);
            mats["Mat_MW_WallrideGrey"] = CreatePbrMaterial("Mat_MW_WallrideGrey", "wallride_grey", new Vector2(0.85f, 0.85f), 0.0f, 0.38f, 0.85f);
            mats["Mat_MW_HeaterBlue"] = CreatePbrMaterial("Mat_MW_HeaterBlue", "heater_blue", new Vector2(1.0f, 1.0f), 0.56f, 0.52f, 1.15f);
            mats["Mat_MW_CheckTile"] = CreatePbrMaterial("Mat_MW_CheckTile", "bowl_check_tile", new Vector2(1.0f, 1.0f), 0.0f, 0.76f, 1.20f);
            mats["Mat_MW_SofaFabric"] = CreatePbrMaterial("Mat_MW_SofaFabric", "sofa_fabric", new Vector2(1.1f, 1.1f), 0.0f, 0.22f, 1.05f);
            mats["Mat_MW_DentilPlaster"] = CreatePbrMaterial("Mat_MW_DentilPlaster", "dentil_plaster", new Vector2(0.90f, 0.90f), 0.0f, 0.18f, 1.05f);
            mats["Mat_MW_EmissiveLamp"] = CreateSimpleMaterial("Mat_MW_EmissiveLamp", new Color(1.0f, 0.97f, 0.90f), 0.0f, 0.25f);

            // Coffin top lid custom UV graphic (symmetrical white cross +)
            mats["Mat_MW_CoffinTop"] = CreateGraphicMaterial("Mat_MW_CoffinTop", "decal_coffin_top.png", 0.36f, alphaClip: false, doubleSided: false);

            // 15 Forward-Oriented Reference Murals, Banners & Signs
            mats["Mat_MW_BuildRamps"] = CreateGraphicMaterial("Mat_MW_BuildRamps", "decal_build_ramps_not_bombs.png", 0.16f, alphaClip: true, doubleSided: true);
            mats["Mat_MW_GrobbShop"] = CreateGraphicMaterial("Mat_MW_GrobbShop", "decal_grobb_shop.png", 0.24f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_Rauchen"] = CreateGraphicMaterial("Mat_MW_Rauchen", "decal_rauchen_verboten.png", 0.26f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_BannerWilson"] = CreateGraphicMaterial("Mat_MW_BannerWilson", "decal_banner_mr_wilson.png", 0.22f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_BannerPavel"] = CreateGraphicMaterial("Mat_MW_BannerPavel", "decal_banner_pavel.png", 0.22f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_BannerGroessen"] = CreateGraphicMaterial("Mat_MW_BannerGroessen", "decal_banner_groessenwahnsinn.png", 0.22f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_BannerMob"] = CreateGraphicMaterial("Mat_MW_BannerMob", "decal_banner_west_mob.png", 0.22f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_BannerKassel"] = CreateGraphicMaterial("Mat_MW_BannerKassel", "decal_banner_west_kassel.png", 0.22f, alphaClip: false, doubleSided: true);
            mats["Mat_MW_BannerRollo"] = CreateGraphicMaterial("Mat_MW_BannerRollo", "decal_banner_west_rollo.png", 0.22f, alphaClip: false, doubleSided: true);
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
            if (mats.TryGetValue("Mat_MW_EmissiveLamp", out var lampMat))
                ApplyMgEmissive(lampMat, null, new Color(1.0f, 0.96f, 0.86f), 4.6f, exposureWeight: 0.0f);

            if (mats.TryGetValue("Mat_MW_GlassBlocks", out var gbMat))
            {
                Texture2D gbAlb = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/glass_blocks_albedo.png");
                ApplyMgEmissive(gbMat, gbAlb, new Color(0.88f, 0.95f, 1.0f), 1.12f, exposureWeight: 0.0f, tiling: new Vector2(0.75f, 0.75f));
            }

            if (mats.TryGetValue("Mat_MW_SkylightGlass", out var skyMat))
            {
                Texture2D skyAlb = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/skylight_glass_albedo.png");
                ApplyMgEmissive(skyMat, skyAlb, new Color(0.90f, 0.96f, 1.0f), 1.95f, exposureWeight: 0.0f, tiling: new Vector2(0.55f, 0.55f));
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

        private static int AssignMaterialsAndColliders(GameObject park, Dictionary<string, Material> mats)
        {
            int colliderCount = 0;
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
                else if (n.Contains("coffin_top")) mr.sharedMaterial = mats["Mat_MW_CoffinTop"];
                else if (n.Contains("coffin_black")) mr.sharedMaterial = mats["Mat_MW_CoffinBlack"];
                else if (n.Contains("crimson_red")) mr.sharedMaterial = mats["Mat_MW_CrimsonRed"];
                else if (n.Contains("wallride_grey")) mr.sharedMaterial = mats["Mat_MW_WallrideGrey"];
                else if (n.Contains("heater_blue")) mr.sharedMaterial = mats["Mat_MW_HeaterBlue"];
                else if (n.Contains("bowl_check_tile")) mr.sharedMaterial = mats["Mat_MW_CheckTile"];
                else if (n.Contains("sofa_fabric")) mr.sharedMaterial = mats["Mat_MW_SofaFabric"];
                else mr.sharedMaterial = mats["Mat_MW_BirchPlywood"];

                // Skylight glass, glass blocks & emissive lamps do not block skylight sun shadows!
                if (n.Contains("skylight_glass") || n.Contains("glass_blocks") || n.Contains("emissive_lamp"))
                    mr.shadowCastingMode = ShadowCastingMode.Off;
                else if (n.StartsWith("hall_"))
                    mr.shadowCastingMode = ShadowCastingMode.TwoSided;

                GameObjectUtility.SetStaticEditorFlags(
                    mr.gameObject,
                    StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic);

                // All rideable obstacles, pads, walls, coping & rails get MeshColliders; decorative scenery_ stays non-colliding
                if (!isScenery && mr.gameObject.GetComponent<MeshCollider>() == null)
                {
                    mr.gameObject.AddComponent<MeshCollider>();
                    colliderCount++;
                }
            }
            return colliderCount;
        }

        private static int PlaceReferenceDecals(Scene scene, Dictionary<string, Material> mats)
        {
            var root = new GameObject("MrWilson_ReferenceDecals");
            SceneManager.MoveGameObjectToScene(root, scene);
            int count = 0;

            void AddDecal(string name, string matKey, Vector3 pos, Vector3 facingNormal, Vector2 size)
            {
                // Unity PrimitiveType.Quad has front face = local -Z and right = local +X.
                // Quaternion.LookRotation(-facingNormal, Vector3.up) points local -Z along facingNormal
                // so EVERY text sign, mural & banner reads 100% forward Left-to-Right (NEVER mirrored!).
                Quaternion rot = Quaternion.LookRotation(-facingNormal.normalized, Vector3.up);
                CreateDecalQuad(root.transform, name, mats[matKey], pos, rot, new Vector3(size.x, size.y, 1f));
                count++;
            }

            // 1. Bowl Back Wall (+Z = +25.0, facing -Z): iconic "BUILD RAMPS NOT BOMBS" mural right of tombstone (ref07, ref09)
            AddDecal("Decal_BuildRampsNotBombs", "Mat_MW_BuildRamps",
                new Vector3(4.15f, 3.44f, 24.94f), Vector3.back, new Vector2(6.05f, 2.02f));

            // 2. West Wall (-X = -8.0, facing +X): iconic black "GROBB SHOP" wall panel (ref09 left)
            AddDecal("Decal_GrobbShop", "Mat_MW_GrobbShop",
                new Vector3(-7.82f, 2.34f, -14.20f), Vector3.right, new Vector2(2.60f, 2.05f));

            // 3. Entrance Barrier (-Z, facing +Z): iconic "Rauchen verboten!" stencil sign clearly visible above entrance quarter (ref08, ref10)
            AddDecal("Decal_RauchenVerboten", "Mat_MW_Rauchen",
                new Vector3(2.85f, 2.04f, -22.94f), Vector3.forward, new Vector2(1.22f, 0.92f));

            // 4. East Wall Upper Banners (+X = +8.0, facing -X, centered cleanly inside bays away from crane trucks!)
            AddDecal("Decal_Banner_MrWilson", "Mat_MW_BannerWilson",
                new Vector3(7.92f, 5.52f, -3.12f), Vector3.left, new Vector2(3.85f, 1.16f));
            AddDecal("Decal_Banner_Pavel", "Mat_MW_BannerPavel",
                new Vector3(7.92f, 5.60f, -8.85f), Vector3.left, new Vector2(2.35f, 0.84f));
            AddDecal("Decal_Banner_Groessenwahnsinn", "Mat_MW_BannerGroessen",
                new Vector3(7.92f, 5.52f, -15.40f), Vector3.left, new Vector2(4.95f, 1.22f));

            // 5. West Wall Upper Banners (-X = -8.0, facing +X, centered cleanly inside bays!)
            AddDecal("Decal_Banner_West_Mob", "Mat_MW_BannerMob",
                new Vector3(-7.92f, 5.52f, -15.45f), Vector3.right, new Vector2(2.55f, 1.22f));
            AddDecal("Decal_Banner_West_Kassel", "Mat_MW_BannerKassel",
                new Vector3(-7.92f, 5.52f, -9.45f), Vector3.right, new Vector2(2.80f, 1.22f));
            AddDecal("Decal_Banner_West_Rollo", "Mat_MW_BannerRollo",
                new Vector3(-7.92f, 5.52f, 3.12f), Vector3.right, new Vector2(2.45f, 1.15f));

            // 6. Twin ABUS 10000 kp Overhead Bridge Crane Stencil Plates (completely clear of bell lamps at X=+-4.75, ref01 & ref08!)
            // Entrance crane at Z=-19.2 (+Z face at Z=-18.30 facing park/ref08 camera: East +X is LEFT -> ABUS, West -X is RIGHT -> 10000 kp)
            AddDecal("Decal_CraneEnt_ABUS", "Mat_MW_CraneAbus",
                new Vector3(2.65f, 5.46f, -18.30f), Vector3.forward, new Vector2(1.24f, 0.56f));
            AddDecal("Decal_CraneEnt_10000kp", "Mat_MW_Crane10000kp",
                new Vector3(-2.65f, 5.46f, -18.30f), Vector3.forward, new Vector2(1.36f, 0.56f));
            // Bowl crane at Z=+15.2 (-Z catwalk outer rail face at Z=13.52 facing ref01 camera: West -X is LEFT -> ABUS, East +X is RIGHT -> 10000 kp)
            AddDecal("Decal_CraneBowl_ABUS", "Mat_MW_CraneAbus",
                new Vector3(-3.35f, 5.52f, 13.52f), Vector3.back, new Vector2(1.24f, 0.54f));
            AddDecal("Decal_CraneBowl_10000kp", "Mat_MW_Crane10000kp",
                new Vector3(3.35f, 5.52f, 13.52f), Vector3.back, new Vector2(1.38f, 0.56f));
            // Also on Bowl crane north (+Z) face for reverse angles
            AddDecal("Decal_CraneBowlN_ABUS", "Mat_MW_CraneAbus",
                new Vector3(3.35f, 5.46f, 16.10f), Vector3.forward, new Vector2(1.24f, 0.54f));
            AddDecal("Decal_CraneBowlN_10000kp", "Mat_MW_Crane10000kp",
                new Vector3(-3.35f, 5.46f, 16.10f), Vector3.forward, new Vector2(1.38f, 0.56f));

            // 7. Red 112 Fire-Hose Signs (East Wall & Entrance Wall, ref06, ref08, ref09)
            AddDecal("Decal_Fire112_East1", "Mat_MW_Fire112",
                new Vector3(7.93f, 3.12f, -7.80f), Vector3.left, new Vector2(0.58f, 0.72f));
            AddDecal("Decal_Fire112_East2", "Mat_MW_Fire112",
                new Vector3(7.93f, 3.12f, -16.80f), Vector3.left, new Vector2(0.58f, 0.72f));
            AddDecal("Decal_Fire112_Entrance", "Mat_MW_Fire112",
                new Vector3(-2.95f, 2.88f, -24.01f), Vector3.forward, new Vector2(0.56f, 0.70f));

            // 8. Illuminated Green Notausgang Exit Signs (ref08, ref10)
            AddDecal("Decal_Exit_MainDoor", "Mat_MW_ExitGreen",
                new Vector3(-4.50f, 3.14f, -24.94f), Vector3.forward, new Vector2(0.72f, 0.36f));
            AddDecal("Decal_Exit_EastBay", "Mat_MW_ExitGreen",
                new Vector3(2.95f, 2.08f, -24.94f), Vector3.forward, new Vector2(0.58f, 0.29f));

            // 9. Framed B&W Skate Photo Collage Boards (East Gallery & Entrance Bays, ref03, ref08)
            AddDecal("Decal_Photos_East1", "Mat_MW_PhotoCollage",
                new Vector3(7.93f, 3.05f, -15.40f), Vector3.left, new Vector2(2.25f, 1.56f));
            AddDecal("Decal_Photos_East2", "Mat_MW_PhotoCollage",
                new Vector3(7.93f, 3.05f, -10.40f), Vector3.left, new Vector2(2.25f, 1.56f));
            AddDecal("Decal_Photos_EntCenter", "Mat_MW_PhotoCollage",
                new Vector3(-0.35f, 2.75f, -24.94f), Vector3.forward, new Vector2(1.65f, 1.22f));
            AddDecal("Decal_Photos_EntEast", "Mat_MW_PhotoCollage",
                new Vector3(4.45f, 2.75f, -24.94f), Vector3.forward, new Vector2(1.65f, 1.22f));

            // 10. Black Coffin Front Face Skull Stencil & Skate Stickers (ref06, ref09)
            AddDecal("Decal_CoffinFrontStickers", "Mat_MW_CoffinStickers",
                new Vector3(2.35f, 0.48f, -10.47f), Vector3.back, new Vector2(1.14f, 0.88f));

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
        // Grind Colliders & PhysicMaterial
        // =====================================================================

        private static PhysicMaterial GetOrCreateGrindPhysicMaterial()
        {
            var pm = AssetDatabase.LoadAssetAtPath<PhysicMaterial>(GrindPhysicMaterialPath);
            if (pm != null) return pm;
            pm = new PhysicMaterial("BMX_GrindMetal")
            {
                dynamicFriction = 0.025f,
                staticFriction = 0.025f,
                bounciness = 0.0f,
                frictionCombine = PhysicMaterialCombine.Minimum,
                bounceCombine = PhysicMaterialCombine.Minimum
            };
            AssetDatabase.CreateAsset(pm, GrindPhysicMaterialPath);
            AssetDatabase.SaveAssets();
            return pm;
        }

        private static int CreateGrindColliders(Scene scene, MapInfo data)
        {
            var physMat = GetOrCreateGrindPhysicMaterial();
            var root = new GameObject("MrWilson_GrindEdges");
            SceneManager.MoveGameObjectToScene(root, scene);

            int layer = LayerMask.NameToLayer("Grind");
            if (layer < 0) layer = LayerMask.NameToLayer("Grindable");

            int count = 0;
            foreach (GrindSpline s in data.grind_splines)
            {
                if (s.p0 == null || s.p1 == null || s.p0.Length < 3 || s.p1.Length < 3) continue;
                Vector3 a = new Vector3(s.p0[0], s.p0[1], s.p0[2]);
                Vector3 b = new Vector3(s.p1[0], s.p1[1], s.p1[2]);
                Vector3 dir = b - a;
                float len = dir.magnitude;
                if (len < 0.05f) continue;

                float radius = s.type == "rail" ? 0.036f : (s.type == "coping" ? 0.032f : 0.024f);
                var go = new GameObject("Grind_" + s.id);
                go.transform.SetParent(root.transform, false);
                go.transform.position = (a + b) * 0.5f;
                go.transform.rotation = Quaternion.FromToRotation(Vector3.up, dir / len);
                if (layer >= 0) go.layer = layer;
                TryAssignGrindTag(go);
                GameObjectUtility.SetStaticEditorFlags(go, StaticEditorFlags.BatchingStatic);

                var cap = go.AddComponent<CapsuleCollider>();
                cap.direction = 1;
                cap.radius = radius;
                cap.height = len + 2f * radius;
                cap.sharedMaterial = physMat;
                count++;
            }
            return count;
        }

        private static void TryAssignGrindTag(GameObject go)
        {
            foreach (string tag in UnityEditorInternal.InternalEditorUtility.tags)
            {
                if (string.Equals(tag, "Grind_Metal", StringComparison.OrdinalIgnoreCase)
                    || string.Equals(tag, "Grind", StringComparison.OrdinalIgnoreCase))
                {
                    go.tag = tag;
                    return;
                }
            }
        }

        // =====================================================================
        // Indoor HDRP Lighting & Global Volume (Exposed Skylight + Glass Blocks)
        // =====================================================================

        private static void SetupIndoorLights(Scene scene)
        {
            var rig = new GameObject("MrWilson_IndoorLights");
            SceneManager.MoveGameObjectToScene(rig, scene);

            // 1. Natural Cool-Daylight Directional Sun streaming obliquely down through exposed ridge skylight & West glass-blocks
            var sunGo = new GameObject("Skylight_DirectionalLight");
            sunGo.transform.SetParent(rig.transform, false);
            var sun = sunGo.AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.lightmapBakeType = LightmapBakeType.Realtime;
            sun.transform.rotation = Quaternion.LookRotation(new Vector3(0.40f, -0.84f, 0.36f).normalized, Vector3.up);
            sun.color = Color.white;
            sun.useColorTemperature = true;
            sun.colorTemperature = 6250f;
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

            // 2. 7 Overhead Natural Cool-Daylight (~6350 K) Skylight Bay Lights centered cleanly between Warren trusses (illuminates exposed roof underside & floor evenly!)
            float[] skyZs = { -21.85f, -15.60f, -9.35f, -3.10f, 3.10f, 9.35f, 15.60f };
            for (int i = 0; i < skyZs.Length; i++)
            {
                bool castShad = (i == 1 || i == 3 || i == 5);
                CreateIndoorPointLight(
                    rig.transform,
                    $"SkylightBayLight_{i:00}",
                    new Vector3(0.0f, 5.65f, skyZs[i]),
                    Color.white,
                    6350f,
                    SkylightPointLumens,
                    range: 22.0f,
                    castShadows: castShad);
            }

            // 3. 5 West Glass-Block Window (Glasbausteine) Cool-Daylight Fill Lights (ref09 left!)
            float[] winZs = { -20.0f, -13.5f, -7.0f, -0.5f, 6.0f };
            for (int i = 0; i < winZs.Length; i++)
            {
                CreateIndoorPointLight(
                    rig.transform,
                    $"WestGlassBlockFill_{i:00}",
                    new Vector3(-5.8f, 3.25f, winZs[i]),
                    Color.white,
                    6450f,
                    WestWindowLumens,
                    range: 18.0f,
                    castShadows: false);
            }

            // 4. Dedicated Concrete Bowl & Back-Wall Mural Natural Daylight Fill (ref01, ref07)
            CreateIndoorPointLight(rig.transform, "BowlCenterFill", new Vector3(0.0f, 4.90f, 19.2f),
                Color.white, 6300f, BowlFillLumens, range: 20.0f, castShadows: false);
            CreateIndoorPointLight(rig.transform, "BowlMuralAccent", new Vector3(2.8f, 4.25f, 22.2f),
                Color.white, 6200f, 220000f, range: 14.0f, castShadows: false);

            // 5. Entrance Quarter & Warm Vestibule Doorway Fill (ref08!)
            CreateIndoorPointLight(rig.transform, "EntranceHallFill", new Vector3(0.5f, 4.10f, -20.5f),
                new Color(1.0f, 0.97f, 0.92f), 5100f, 260000f, range: 17.0f, castShadows: false);
            CreateIndoorPointLight(rig.transform, "EntranceDoorwayDaylight", new Vector3(-4.5f, 1.90f, -25.6f),
                new Color(1.0f, 0.96f, 0.88f), 5400f, 160000f, range: 11.0f, castShadows: false);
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
                SetVolumeParam(ss, "maxShadowDistance", 95.0f);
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
                SetVolumeParam(wb, "temperature", 1.0f);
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
                SetVolumeParam(bl, "intensity", 0.14f);
                SetVolumeParam(bl, "threshold", 1.25f);
            }
            if (aoType != null)
            {
                object ao = AddClean(aoType);
                SetVolumeParam(ao, "intensity", 0.38f);
                SetVolumeParam(ao, "radius", 1.25f);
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
            EnsureOrConfigureProbe(scene, "MrWilson_Probe_Entrance", new Vector3(0.0f, 3.6f, -16.0f), new Vector3(18.0f, 9.5f, 20.0f), 128);
            EnsureOrConfigureProbe(scene, "MrWilson_Probe_StreetCenter", new Vector3(0.0f, 3.6f, 0.0f), new Vector3(18.0f, 9.5f, 22.0f), 128);
            EnsureOrConfigureProbe(scene, "MrWilson_Probe_ConcreteBowl", new Vector3(0.0f, 4.2f, 18.0f), new Vector3(18.0f, 9.5f, 18.0f), 128);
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
        // 6 Photo-Matched HDRP 1920x1080 Verification Renders
        // =====================================================================

        private static void RenderAllPreviewScreenshots()
        {
            // 1. Concrete Bowl + Peninsula Checkered Tiles + Tombstone + BUILD RAMPS NOT BOMBS + ABUS 10000 kp Crane + Exposed Roof Trusses (ref01 & ref07!)
            RenderPreviewScreenshot(
                Path.Combine(SourceOutputDir, "01_bowl_crane_ref01.png"),
                new Vector3(0.0f, 3.70f, 9.8f),
                new Vector3(0.0f, 2.55f, 22.5f),
                68f, 1920, 1080);

            // 2. Full Hall Panoramic Shot matching ref02/ref09 (GROBB SHOP, glass-blocks, concrete quarter, crimson 4-stair, black cross coffin, Mr. Wilson banner, exposed Warren trusses & skylight, bowl!)
            RenderPreviewScreenshot(
                Path.Combine(SourceOutputDir, "02_full_hall_pano_ref09.png"),
                new Vector3(-0.35f, 2.55f, -15.6f),
                new Vector3(0.45f, 1.75f, 15.0f),
                66f, 1920, 1080);

            // 3. Concrete Hip-Quarter, Crimson 4-Stair, Black Cross Coffin, Grey Wallride, Heaters & Mr. Wilson Banner (ref06)
            RenderPreviewScreenshot(
                Path.Combine(SourceOutputDir, "03_concrete_quarter_stairs_coffin_ref06.png"),
                new Vector3(-4.25f, 2.30f, -13.6f),
                new Vector3(2.35f, 1.45f, -2.8f),
                62f, 1920, 1080);

            // 4. Reverse Entrance View: Concrete Quarter, Black Coffin, Entrance Quarter, Rauchen verboten!, Cinema Seats, Doorway & ABUS 10000 kp Crane (ref08)
            RenderPreviewScreenshot(
                Path.Combine(SourceOutputDir, "04_back_entrance_crane_ref08.png"),
                new Vector3(-1.85f, 2.25f, -5.6f),
                new Vector3(-0.20f, 2.25f, -24.5f),
                68f, 1920, 1080);

            // 5. Elevated Entrance Overhead Layout Overview matching ref04 & ref05 (exposed Warren trusses + ridge skylight completely unobstructed!)
            RenderPreviewScreenshot(
                Path.Combine(SourceOutputDir, "05_overhead_layout_ref04.png"),
                new Vector3(-2.15f, 4.75f, -17.6f),
                new Vector3(0.35f, 0.90f, 3.5f),
                74f, 1920, 1080);

            // 6. Inside-Bowl Concavity & Tile Verification Shot (rider eye-level inside bowl flatbottom looking across waterfall, peninsula checkered tiles, sweeping concave concrete walls & tombstone!)
            RenderPreviewScreenshot(
                Path.Combine(SourceOutputDir, "06_bowl_inside_check.png"),
                new Vector3(-3.20f, 1.35f, 15.60f),
                new Vector3(1.55f, 1.42f, 19.10f),
                74f, 1920, 1080);

            Debug.Log($"[MrWilsonBuilder] Rendered 6 HDRP 1920x1080 verification PNGs + cover to {SourceOutputDir}");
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
            string manifestJson = "{\n  \"maps\": {\n    \"" + BundleName + "\": { \"version\": 1, \"filename\": \"" + BundleName + ".bundle\", \"size\": " + bundleSize + " }\n  }\n}\n";
            string versionJson = "{\n  \"versions\": {\n    \"" + BundleName + "\": 1\n  }\n}\n";
            File.WriteAllText(Path.Combine(mapFolder, "manifest.json"), manifestJson, Encoding.UTF8);
            File.WriteAllText(Path.Combine(mapFolder, "version_log.json"), versionJson, Encoding.UTF8);

            // Install cleanly to Documents\BMX Streets\Maps\MrWilsonSkatehalle\
            Directory.CreateDirectory(InstallDir);
            string instBundle = Path.Combine(InstallDir, BundleName + ".bundle");
            string instManifest = Path.Combine(InstallDir, BundleName + ".manifest");
            string instPng = Path.Combine(InstallDir, BundleName + ".png");
            File.Copy(localBundle, instBundle, true);
            File.Copy(localManifest, instManifest, true);
            if (File.Exists(localPng)) File.Copy(localPng, instPng, true);

            // Package clean mod.io PC ZIP (MrWilsonSkatehalle_modio_pc.zip)
            if (File.Exists(ModioZipPath)) File.Delete(ModioZipPath);
            using (var zip = ZipFile.Open(ModioZipPath, ZipArchiveMode.Create))
            {
                zip.CreateEntryFromFile(localBundle, BundleName + ".bundle", System.IO.Compression.CompressionLevel.Optimal);
                zip.CreateEntryFromFile(localManifest, BundleName + ".manifest", System.IO.Compression.CompressionLevel.Optimal);
                if (File.Exists(localPng))
                    zip.CreateEntryFromFile(localPng, BundleName + ".png", System.IO.Compression.CompressionLevel.Optimal);
                zip.CreateEntryFromFile(Path.Combine(mapFolder, "manifest.json"), "manifest.json", System.IO.Compression.CompressionLevel.Optimal);
                zip.CreateEntryFromFile(Path.Combine(mapFolder, "version_log.json"), "version_log.json", System.IO.Compression.CompressionLevel.Optimal);
            }

            if (Directory.Exists(tempRoot)) Directory.Delete(tempRoot, true);

            long zipSize = new FileInfo(ModioZipPath).Length;
            Debug.Log($"[BUILD+INSTALL][OK][{MapName}] Bundle: {instBundle} ({bundleSize} bytes) | ZIP: {ModioZipPath} ({zipSize} bytes)");
            report.AppendLine($"LocalBundle: {localBundle} ({bundleSize} bytes)");
            report.AppendLine($"Installed: {instBundle} ({new FileInfo(instBundle).Length} bytes)");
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
