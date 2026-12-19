#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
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

namespace Luuke42.BraunschweigSkatehalle.Editor
{
    /// <summary>
    /// End-to-end Unity 2022.3.62f2 HDRP + MashBox SDK builder for
    /// Skatehalle Braunschweig ("Why'O'Land" / SC Walhalla e.V.).
    ///
    /// Builds scene with 2K photo-calibrated PBR materials, smooth 38-deg curved ramp normals,
    /// MeshColliders on all rideable surfaces, CapsuleColliders + BMX_GrindMetal.physicMaterial
    /// on all grind splines, photorealistic indoor HDRP lighting (skylight/clerestory daylight +
    /// 15 high-bay hall lights + Fixed Exposure + ACES + SSAO + Bloom + Baked ReflectionProbes),
    /// enforces official MashBox SDK shaders (MG_Lit_Basic / MG_Lit_Basic_AlphaClip),
    /// renders 4 HDRP 1920x1080 PNGs, validates (Errors=0, Warnings=0), builds ChunkBasedCompression
    /// AssetBundle, and installs to Documents\BMX Streets\Maps\BraunschweigSkatehalle\.
    /// </summary>
    public static class BraunschweigSkatehalleMapBuilder
    {
        private const string MapName = "Skatehalle Braunschweig";
        private const string BundleName = "braunschweig_skatehalle";
        private const string AssetRoot = "Assets/BraunschweigSkatehalle";
        private const string OutputDir = AssetRoot + "/output";
        private const string MeshPath = OutputDir + "/braunschweig_skatehalle.obj";
        private const string TexDir = OutputDir + "/textures";
        private const string GrindSplinesPath = OutputDir + "/grind_splines.json";
        private const string IndoorEnvTexPath = TexDir + "/braunschweig_indoor_env.png";
        private const string MaterialsFolder = AssetRoot + "/Materials";
        private const string MapPackFolder = "Assets/Content/Map Pack Data";
        private const string SpawnPrefabPath = "Packages/com.mg.mashbox.sdk/Runtime/Maps/[MashBox] Spawn Location.prefab";
        private const string GrindPhysicMaterialPath = AssetRoot + "/BMX_GrindMetal.physicMaterial";
        private const string ScenePath = AssetRoot + "/BraunschweigSkatehalle.unity";
        private const string ThumbAssetPath = AssetRoot + "/Skatehalle Braunschweig.png";
        private const string IndoorProfilePath = AssetRoot + "/Braunschweig_HDRP_IndoorProfile.asset";
        private const string HdrpAssetPath = AssetRoot + "/Braunschweig_HDRPAsset.asset";

        private const string HdrpVerifyDir = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/braunschweig-skatehalle/output/hdrp_verify";
        private const string RepoThumbPath = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/braunschweig-skatehalle/output/Skatehalle Braunschweig.png";
        private const string LocalBuildsRoot = "C:/Users/roese/Documents/Modding/MashBoxMapsProject/LocalMapBuilds";
        private const string InstallDir = "C:/Users/roese/Documents/BMX Streets/Maps/BraunschweigSkatehalle";

        // Calibrated indoor HDRP lighting constants (bright balanced daylight-skylight + industrial high-bay hall)
        private const float FixedExposureEV100 = 9.25f;
        private const float IndoorSkyEV = 10.20f;
        private const float SkylightSunLux = 4400f;
        private const float HighBayLumens = 560000f;
        private const float ClerestoryFillLumens = 320000f;
        private const float StageCafeFillLumens = 340000f;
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
            public float x = 15.64f;
            public float y = 0.0f;
            public float z = -4.37f;
            public float yaw_deg = -82.0f;
        }

        [Serializable]
        private class MapInfo
        {
            public float map_scale = 1.15f;
            public SpawnInfo spawn_point = new SpawnInfo();
            public GrindSpline[] grind_splines = Array.Empty<GrindSpline>();
        }

        [MenuItem("Tools/Luuke42/Build & Install Skatehalle Braunschweig (HDRP)")]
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
            report.AppendLine("=== SKATEHALLE BRAUNSCHWEIG (WHY'O'LAND / SC WALHALLA) HDRP BUILD REPORT ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");

            if (!File.Exists(MeshPath))
                throw new FileNotFoundException($"Expected upgraded OBJ at {MeshPath}. Sync output/ first.");

            // 1. Ensure Linear color space & HDRP pipeline asset
            EnsureLinearAndHdrp();

            // 2. Import OBJ preserving smooth 38-deg curved ramp normals & readable meshes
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

            // 4. Instantiate park mesh root
            GameObject prefab = AssetDatabase.LoadAssetAtPath<GameObject>(MeshPath);
            if (prefab == null)
                throw new InvalidOperationException($"Failed to load OBJ prefab at {MeshPath}");
            GameObject park = (GameObject)PrefabUtility.InstantiatePrefab(prefab, scene);
            park.name = "BraunschweigSkatehalle_Root";
            park.transform.position = Vector3.zero;
            park.transform.rotation = Quaternion.identity;

            // 5. Build full 2K PBR + Emissive + Banner materials & assign to all meshes + MeshColliders
            var materials = BuildAllMaterials();
            int colliderCount = AssignMaterialsAndColliders(park, materials);
            Debug.Log($"[BraunschweigBuilder] Assigned {materials.Count} materials, created {colliderCount} MeshCollider(s).");
            report.AppendLine($"Materials: {materials.Count}, MeshColliders: {colliderCount}");

            // 6. Create Grind CapsuleColliders + BMX_GrindMetal.physicMaterial for every spline
            int grindCount = CreateGrindColliders(scene, info);
            report.AppendLine($"GrindColliders: {grindCount}");

            // 7. Setup photorealistic indoor HDRP lighting (skylight sun + 15 high-bay + clerestory fills + Volume)
            SetupIndoorLights(scene, info);
            SetupIndoorHdrpVolume(scene);

            // 8. Baked ReflectionProbes (ViaScripting, res 128, boxProjection, NO ?? on UnityEngine.Object!)
            EnsureBakedReflectionProbes(scene);

            // 9. Strip Cameras, AudioListeners & unbaked LightProbeGroups
            StripCamerasAudioAndLightProbes(scene);

            // 10. Enforce official MashBox SDK shaders (MG_Lit_Basic / MG_Lit_Basic_AlphaClip) + restore emission/double-sided
            HashSet<Material> sceneMaterials = ExtractAndEnforceMaterials(scene);
            RestorePostEnforcementMaterialProps(materials);
            FixNormalMapsAndTextureSizes(scene, sceneMaterials);

            // 11. Place grounded [MashBox] Spawn Location.prefab
            Vector3 spawnOrigin = new Vector3(info.spawn_point.x, 3.0f, info.spawn_point.z);
            float yawRad = info.spawn_point.yaw_deg * Mathf.Deg2Rad;
            Vector3 spawnFacing = new Vector3(Mathf.Sin(yawRad), 0f, Mathf.Cos(yawRad));
            EnsureGroundedSpawnLocation(
                scene,
                spawnOrigin,
                new[]
                {
                    new Vector3(14.0f, 3.0f, -4.0f),
                    new Vector3(12.0f, 3.0f, -2.0f),
                    new Vector3(0.0f, 3.0f, -4.0f)
                },
                spawnFacing);

            // 12. Audit missing scripts
            int missingScripts = 0;
            foreach (var root in scene.GetRootGameObjects())
            {
                foreach (var t in root.GetComponentsInChildren<Transform>(true))
                    missingScripts += GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(t.gameObject);
            }
            Debug.Log($"[BraunschweigBuilder] MissingScripts: {missingScripts}");
            report.AppendLine($"MissingScripts: {missingScripts}");
            if (missingScripts > 0)
                throw new InvalidOperationException($"Scene contains {missingScripts} missing script(s)!");

            // 13. Save scene & render 4 HDRP 1920x1080 verification PNGs
            EditorSceneManager.MarkSceneDirty(scene);
            if (!EditorSceneManager.SaveScene(scene, ScenePath))
                throw new InvalidOperationException($"Failed to save scene: {ScenePath}");
            AssetDatabase.SaveAssets();

            RenderAllPreviewScreenshots();

            // Copy hero render as official 1920x1080 thumbnail into Assets + repo output
            string heroSrc = Path.Combine(HdrpVerifyDir, "hdrp_bs_01_hero.png");
            File.Copy(heroSrc, ThumbAssetPath, true);
            File.Copy(heroSrc, RepoThumbPath, true);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            ConfigureThumbnailImport(ThumbAssetPath);

            // 14. Register MapContentPackDefinition + MapContentDatabase & run MapContentPackValidator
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

            string reportPath = Path.Combine(LocalBuildsRoot, "braunschweig_build_report.txt");
            if (errCount > 0 || warnCount > 0)
            {
                File.WriteAllText(reportPath, report.ToString(), Encoding.UTF8);
                if (errCount > 0)
                    throw new InvalidOperationException($"MapContentPackValidator failed with Errors={errCount}, Warnings={warnCount}. See {reportPath}");
            }

            // 15. Build ChunkBasedCompression AssetBundle & install to BMX Streets\Maps\BraunschweigSkatehalle\
            BuildAndInstallMapBundle(report);

            AssetDatabase.SaveAssets();
            File.WriteAllText(reportPath, report.ToString(), Encoding.UTF8);
            Debug.Log($"[BraunschweigBuilder] ===== ALL DONE! Report: {reportPath} =====");
        }

        // =====================================================================
        // Materials & Colliders
        // =====================================================================

        private static Dictionary<string, Material> BuildAllMaterials()
        {
            var mats = new Dictionary<string, Material>(StringComparer.Ordinal);

            mats["Mat_BS_BirchPlywood"] = CreatePbrMaterial("Mat_BS_BirchPlywood", "birch_plywood", new Vector2(0.75f, 0.75f), 0.0f, 0.42f, 0.90f);
            mats["Mat_BS_DarkRamp"] = CreatePbrMaterial("Mat_BS_DarkRamp", "dark_ramp_surface", new Vector2(0.75f, 0.75f), 0.0f, 0.48f, 0.90f);
            mats["Mat_BS_RawWood"] = CreatePbrMaterial("Mat_BS_RawWood", "raw_wood_side", new Vector2(0.85f, 0.85f), 0.0f, 0.24f, 1.00f);
            mats["Mat_BS_HallFloor"] = CreatePbrMaterial("Mat_BS_HallFloor", "hall_concrete_floor", new Vector2(0.42f, 0.42f), 0.0f, 0.38f, 1.00f);
            mats["Mat_BS_WhiteWall"] = CreatePbrMaterial("Mat_BS_WhiteWall", "white_hall_wall", new Vector2(0.65f, 0.65f), 0.0f, 0.16f, 0.95f);
            mats["Mat_BS_WallDado"] = CreatePbrMaterial("Mat_BS_WallDado", "wall_dado_dark", new Vector2(0.75f, 0.75f), 0.0f, 0.20f, 0.90f);
            mats["Mat_BS_RoofDeck"] = CreatePbrMaterial("Mat_BS_RoofDeck", "roof_deck_light", new Vector2(0.55f, 0.55f), 0.44f, 0.34f, 1.15f);
            mats["Mat_BS_TrussOchre"] = CreatePbrMaterial("Mat_BS_TrussOchre", "truss_ochre_steel", new Vector2(0.90f, 0.90f), 0.45f, 0.38f, 0.85f);
            mats["Mat_BS_BlueBeam"] = CreatePbrMaterial("Mat_BS_BlueBeam", "blue_steel_beam", new Vector2(0.90f, 0.90f), 0.56f, 0.44f, 0.80f);
            mats["Mat_BS_RedCrane"] = CreatePbrMaterial("Mat_BS_RedCrane", "red_crane_beam", new Vector2(0.90f, 0.90f), 0.46f, 0.38f, 0.85f);
            mats["Mat_BS_CopingSteel"] = CreatePbrMaterial("Mat_BS_CopingSteel", "coping_steel", new Vector2(1.35f, 1.35f), 0.88f, 0.68f, 0.65f);
            mats["Mat_BS_SteelPlate"] = CreatePbrMaterial("Mat_BS_SteelPlate", "steel_plate", new Vector2(1.20f, 1.20f), 0.84f, 0.62f, 0.60f);
            mats["Mat_BS_StageWood"] = CreatePbrMaterial("Mat_BS_StageWood", "stage_wood", new Vector2(0.85f, 0.85f), 0.0f, 0.28f, 0.90f);
            mats["Mat_BS_WhiteRampSide"] = CreatePbrMaterial("Mat_BS_WhiteRampSide", "white_ramp_side", new Vector2(0.75f, 0.75f), 0.0f, 0.24f, 0.85f);
            mats["Mat_BS_NorthBackWall"] = CreatePbrMaterial("Mat_BS_NorthBackWall", "north_back_wall", new Vector2(0.65f, 0.65f), 0.0f, 0.18f, 0.90f);
            mats["Mat_BS_RedOsbPatch"] = CreatePbrMaterial("Mat_BS_RedOsbPatch", "red_osb_patch", new Vector2(0.85f, 0.85f), 0.0f, 0.26f, 0.90f);
            mats["Mat_BS_BurgundyPanel"] = CreatePbrMaterial("Mat_BS_BurgundyPanel", "burgundy_wall_panel", new Vector2(0.85f, 0.85f), 0.0f, 0.26f, 0.85f);
            mats["Mat_BS_HazardStripe"] = CreatePbrMaterial("Mat_BS_HazardStripe", "hazard_stripe", new Vector2(1.0f, 1.0f), 0.0f, 0.36f, 0.70f);
            mats["Mat_BS_FrostedWindow"] = CreatePbrMaterial("Mat_BS_FrostedWindow", "frosted_window", new Vector2(0.45f, 0.45f), 0.0f, 0.72f, 0.80f);

            mats["Mat_BS_EmissiveLamp"] = CreateSimpleMaterial("Mat_BS_EmissiveLamp", new Color(1.0f, 0.97f, 0.90f), 0.0f, 0.20f);
            mats["Mat_BS_BannerHilltown"] = CreateGraphicMaterial("Mat_BS_BannerHilltown", "hilltown_banner.png", 0.16f, alphaClip: false, doubleSided: true);
            mats["Mat_BS_SkatePosters"] = CreateGraphicMaterial("Mat_BS_SkatePosters", "skate_posters_row.png", 0.22f, alphaClip: true, doubleSided: true);
            mats["Mat_BS_HouseRules"] = CreateGraphicMaterial("Mat_BS_HouseRules", "house_rules_sign.png", 0.28f, alphaClip: false, doubleSided: true);
            mats["Mat_BS_BackBanner"] = CreateGraphicMaterial("Mat_BS_BackBanner", "walhalla_back_banner.png", 0.18f, alphaClip: false, doubleSided: true);
            mats["Mat_BS_BannerWalhalla"] = CreateGraphicMaterial("Mat_BS_BannerWalhalla", "walhalla_banner.png", 0.18f, alphaClip: false, doubleSided: true);
            mats["Mat_BS_BannerStage"] = CreateGraphicMaterial("Mat_BS_BannerStage", "whyoland_stage_banner.png", 0.20f, alphaClip: false, doubleSided: true);
            mats["Mat_BS_SignCafe"] = CreateGraphicMaterial("Mat_BS_SignCafe", "cafe_sign_walhalla.png", 0.20f, alphaClip: false, doubleSided: true);
            mats["Mat_BS_SignExit"] = CreateGraphicMaterial("Mat_BS_SignExit", "exit_sign_green.png", 0.65f, alphaClip: false, doubleSided: true);
            mats["Mat_BS_Luuke42"] = CreateGraphicMaterial("Mat_BS_Luuke42", "luuke42_graffiti.png", 0.18f, alphaClip: true, doubleSided: true);

            return mats;
        }

        private static void RestorePostEnforcementMaterialProps(Dictionary<string, Material> mats)
        {
            // Restore clean emissive glow on glowing ceiling shop lights, frosted daylight windows & green EXIT sign
            if (mats.TryGetValue("Mat_BS_EmissiveLamp", out var lampMat))
            {
                ApplyMgEmissive(lampMat, null, new Color(1.0f, 0.95f, 0.86f), 4.5f, exposureWeight: 0.0f);
            }
            if (mats.TryGetValue("Mat_BS_FrostedWindow", out var winMat))
            {
                Texture2D winAlb = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/frosted_window_albedo.png");
                ApplyMgEmissive(winMat, winAlb, new Color(0.90f, 0.95f, 1.0f), 2.8f, exposureWeight: 0.0f, tiling: new Vector2(0.45f, 0.45f));
            }
            if (mats.TryGetValue("Mat_BS_SignExit", out var exitMat))
            {
                Texture2D exitTex = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/exit_sign_green.png");
                ApplyMgEmissive(exitMat, exitTex, new Color(0.55f, 1.0f, 0.68f), 1.4f, exposureWeight: 0.0f, tiling: Vector2.one);
            }
            foreach (var key in new[] { "Mat_BS_BannerHilltown", "Mat_BS_SkatePosters", "Mat_BS_HouseRules", "Mat_BS_BackBanner", "Mat_BS_BannerWalhalla", "Mat_BS_BannerStage", "Mat_BS_SignCafe", "Mat_BS_SignExit", "Mat_BS_Luuke42" })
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

        private static int AssignMaterialsAndColliders(GameObject park, Dictionary<string, Material> mats)
        {
            int colliderCount = 0;
            foreach (MeshRenderer mr in park.GetComponentsInChildren<MeshRenderer>(true))
            {
                string n = mr.gameObject.name.ToLowerInvariant();
                bool isScenery = n.StartsWith("scenery_");

                if (n.Contains("banner_hilltown")) mr.sharedMaterial = mats["Mat_BS_BannerHilltown"];
                else if (n.Contains("banner_posters")) mr.sharedMaterial = mats["Mat_BS_SkatePosters"];
                else if (n.Contains("sign_house_rules")) mr.sharedMaterial = mats["Mat_BS_HouseRules"];
                else if (n.Contains("banner_back_wall")) mr.sharedMaterial = mats["Mat_BS_BackBanner"];
                else if (n.Contains("white_ramp_side")) mr.sharedMaterial = mats["Mat_BS_WhiteRampSide"];
                else if (n.Contains("north_back_wall")) mr.sharedMaterial = mats["Mat_BS_NorthBackWall"];
                else if (n.Contains("red_osb_patch")) mr.sharedMaterial = mats["Mat_BS_RedOsbPatch"];
                else if (n.Contains("banner_walhalla")) mr.sharedMaterial = mats["Mat_BS_BannerWalhalla"];
                else if (n.Contains("banner_stage_whyoland")) mr.sharedMaterial = mats["Mat_BS_BannerStage"];
                else if (n.Contains("sign_cafe_menu")) mr.sharedMaterial = mats["Mat_BS_SignCafe"];
                else if (n.Contains("sign_exit_green")) mr.sharedMaterial = mats["Mat_BS_SignExit"];
                else if (n.Contains("luuke42")) mr.sharedMaterial = mats["Mat_BS_Luuke42"];
                else if (n.Contains("emissive_lamp")) mr.sharedMaterial = mats["Mat_BS_EmissiveLamp"];
                else if (n.Contains("frosted_window") || n.Contains("window_glass")) mr.sharedMaterial = mats["Mat_BS_FrostedWindow"];
                else if (n.Contains("floor_stripes")) mr.sharedMaterial = mats["Mat_BS_TrussOchre"];
                else if (n.Contains("hazard_stripe") || n.Contains("safety_columns")) mr.sharedMaterial = mats["Mat_BS_HazardStripe"];
                else if (n.Contains("steel_plate")) mr.sharedMaterial = mats["Mat_BS_SteelPlate"];
                else if (n.Contains("truss_ochre")) mr.sharedMaterial = mats["Mat_BS_TrussOchre"];
                else if (n.Contains("blue_steel_beam") || n.Contains("blue_beams")) mr.sharedMaterial = mats["Mat_BS_BlueBeam"];
                else if (n.Contains("red_crane")) mr.sharedMaterial = mats["Mat_BS_RedCrane"];
                else if (n.Contains("roof_deck")) mr.sharedMaterial = mats["Mat_BS_RoofDeck"];
                else if (n.Contains("burgundy")) mr.sharedMaterial = mats["Mat_BS_BurgundyPanel"];
                else if (n.Contains("dark_ramp")) mr.sharedMaterial = mats["Mat_BS_DarkRamp"];
                else if (n.Contains("birch_plywood")) mr.sharedMaterial = mats["Mat_BS_BirchPlywood"];
                else if (n.Contains("stage_wood")) mr.sharedMaterial = mats["Mat_BS_StageWood"];
                else if (n.Contains("raw_wood") || n.Contains("wood_props")) mr.sharedMaterial = mats["Mat_BS_RawWood"];
                else if (n.Contains("hall_concrete_floor") || n.Contains("pad_hall_")) mr.sharedMaterial = mats["Mat_BS_HallFloor"];
                else if (n.Contains("wall_dado") || n.Contains("dark_props")) mr.sharedMaterial = mats["Mat_BS_WallDado"];
                else if (n.Contains("white_hall_wall") || n.Contains("hall_wall_white")) mr.sharedMaterial = mats["Mat_BS_WhiteWall"];
                else if (n.Contains("coping") || n.Contains("rail_") || n.Contains("stage_metal")) mr.sharedMaterial = mats["Mat_BS_CopingSteel"];
                else mr.sharedMaterial = mats["Mat_BS_BirchPlywood"];

                // Windows, decals, floor stripes, lamps & thin entry plates do not cast solid shadows (lets daylight sun stream through skylights!)
                bool noShadow = n.Contains("frosted_window") || n.Contains("window_glass") || n.Contains("emissive_lamp")
                    || n.Contains("floor_stripes") || n.Contains("steel_plate") || n.Contains("banner_")
                    || n.Contains("sign_") || n.Contains("luuke42") || n.Contains("red_osb_patch");
                if (noShadow)
                {
                    mr.shadowCastingMode = ShadowCastingMode.Off;
                }
                else if (n.StartsWith("hall_"))
                {
                    mr.shadowCastingMode = ShadowCastingMode.TwoSided;
                }

                GameObjectUtility.SetStaticEditorFlags(
                    mr.gameObject,
                    StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic);

                if (!isScenery)
                {
                    if (mr.gameObject.GetComponent<MeshCollider>() == null)
                    {
                        mr.gameObject.AddComponent<MeshCollider>();
                        colliderCount++;
                    }
                }
            }
            return colliderCount;
        }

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
            var root = new GameObject("Braunschweig_GrindEdges");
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

                float radius = s.type == "rail" ? 0.036f : 0.026f;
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
            Debug.Log($"[BraunschweigBuilder] Created {count} Grind_* CapsuleColliders with BMX_GrindMetal.physicMaterial.");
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
        // Indoor HDRP Lighting & Global Volume
        // =====================================================================

        private static void SetupIndoorLights(Scene scene, MapInfo info)
        {
            var rig = new GameObject("Braunschweig_IndoorLights");
            SceneManager.MoveGameObjectToScene(rig, scene);
            float s = info.map_scale;

            // 1. Directional Daylight Sun streaming diagonally through the 2 pitched roof skylights & clerestories
            var sunGo = new GameObject("Skylight_DirectionalLight");
            sunGo.transform.SetParent(rig.transform, false);
            var sun = sunGo.AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.lightmapBakeType = LightmapBakeType.Realtime;
            sun.transform.rotation = Quaternion.LookRotation(new Vector3(-0.30f, -0.84f, -0.45f).normalized, Vector3.up);
            sun.color = new Color(1.0f, 0.985f, 0.95f, 1.0f);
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

                var soSun = new SerializedObject(hdSun);
                SerializedProperty pUseOvr = soSun.FindProperty("m_ShadowResolution.m_UseOverride");
                SerializedProperty pLevel = soSun.FindProperty("m_ShadowResolution.m_Level");
                SerializedProperty pOvrVal = soSun.FindProperty("m_ShadowResolution.m_Override");
                if (pUseOvr != null) pUseOvr.boolValue = false;
                if (pLevel != null) pLevel.intValue = 3;
                if (pOvrVal != null) pOvrVal.intValue = 2048;
                SerializedProperty pCsUse = soSun.FindProperty("m_UseContactShadow.m_UseOverride");
                SerializedProperty pCsVal = soSun.FindProperty("m_UseContactShadow.m_Override");
                if (pCsUse != null) pCsUse.boolValue = true;
                if (pCsVal != null) pCsVal.boolValue = true;
                soSun.ApplyModifiedPropertiesWithoutUndo();
                EditorUtility.SetDirty(hdSun);
            }

            // 2. 24 Overhead Linear LED Hall Lights (3 rows x 8) matching photo-matched corridor layout.json
            float[] xs = { -8.0f, 0.0f, 8.0f };
            float[] zs = { -21.0f, -15.0f, -9.0f, -3.0f, 3.0f, 9.0f, 15.0f, 21.0f };
            Color lampCol = new Color(1.0f, 0.96f, 0.91f);
            int idx = 0;
            for (int r = 0; r < zs.Length; r++)
            {
                for (int c = 0; c < xs.Length; c++)
                {
                    bool castShad = (c == 1) && (r == 2 || r == 4 || r == 6);
                    CreateIndoorPointLight(
                        rig.transform,
                        $"HighBayLight_{idx:00}",
                        new Vector3(xs[c] * s, 5.65f * s, zs[r] * s),
                        lampCol,
                        4800f,
                        HighBayLumens * 0.65f,
                        range: 20.0f * s,
                        castShadows: castShad);
                    idx++;
                }
            }

            // 3. Balanced hallway corner & back-wall fills
            CreateIndoorPointLight(rig.transform, "SouthDeckFill", new Vector3(0.0f * s, 4.4f * s, -22.0f * s), lampCol, 4800f, StageCafeFillLumens * 0.9f, 20.0f * s, false);
            CreateIndoorPointLight(rig.transform, "AlcoveFill", new Vector3(10.0f * s, 3.2f * s, -16.8f * s), new Color(1.0f, 0.94f, 0.85f), 4300f, StageCafeFillLumens * 0.7f, 14.0f * s, false);
            CreateIndoorPointLight(rig.transform, "NorthQuarterFill", new Vector3(0.0f * s, 5.0f * s, 21.0f * s), lampCol, 5000f, StageCafeFillLumens * 1.1f, 22.0f * s, false);
        }

        private static void CreateIndoorPointLight(
            Transform parent,
            string name,
            Vector3 pos,
            Color color,
            float tempK,
            float lumens,
            float range,
            bool castShadows)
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
                if (castShadows)
                {
                    var so = new SerializedObject(hd);
                    SerializedProperty pUseOvr = so.FindProperty("m_ShadowResolution.m_UseOverride");
                    SerializedProperty pOvrVal = so.FindProperty("m_ShadowResolution.m_Override");
                    if (pUseOvr != null) pUseOvr.boolValue = true;
                    if (pOvrVal != null) pOvrVal.intValue = 512;
                    so.ApplyModifiedPropertiesWithoutUndo();
                }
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

            var volGo = new GameObject("Braunschweig_Indoor_GlobalVolume");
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

            // HDRI Sky (type = 1) using warm-neutral indoor ambient cubemap (zero outdoor blue sky bleed!)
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

            // Tuned Fixed Exposure for consistent bright indoor skatehall look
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
                SetVolumeParam(ca, "saturation", 2.0f);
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
                SetVolumeParam(bl, "intensity", 0.14f);
                SetVolumeParam(bl, "threshold", 1.25f);
            }

            if (aoType != null)
            {
                object ao = AddClean(aoType);
                SetVolumeParam(ao, "intensity", 0.38f);
                SetVolumeParam(ao, "radius", 1.25f);
            }

            Type smhType = FindType("UnityEngine.Rendering.HighDefinition.ShadowsMidtonesHighlights");
            if (smhType != null)
            {
                object smh = AddClean(smhType);
                SetVolumeParam(smh, "shadows", new Vector4(1.02f, 1.01f, 0.99f, 0.16f));
                SetVolumeParam(smh, "midtones", new Vector4(1.0f, 1.0f, 1.0f, 0.04f));
                SetVolumeParam(smh, "highlights", new Vector4(1.0f, 1.0f, 1.0f, 0.0f));
            }

            if (indType != null)
            {
                object ic = AddClean(indType);
                SetVolumeParam(ic, "indirectDiffuseLightingMultiplier", 1.48f);
                SetVolumeParam(ic, "reflectionLightingMultiplier", 1.05f);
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
            EnsureOrConfigureProbe(scene, "Braunschweig_Probe_South", new Vector3(0.0f, 3.6f, -16.5f), new Vector3(34.0f, 9.5f, 28.0f), 128);
            EnsureOrConfigureProbe(scene, "Braunschweig_Probe_Center", new Vector3(0.0f, 3.6f, 0.0f), new Vector3(34.0f, 9.5f, 28.0f), 128);
            EnsureOrConfigureProbe(scene, "Braunschweig_Probe_North", new Vector3(0.0f, 3.6f, 16.5f), new Vector3(34.0f, 9.5f, 28.0f), 128);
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

        // =====================================================================
        // Validation, Shader Enforcement, Spawn, Screenshots & Bundle Export
        // =====================================================================

        private static void StripCamerasAudioAndLightProbes(Scene scene)
        {
            var cams = scene.GetRootGameObjects().Where(r => r != null).SelectMany(r => r.GetComponentsInChildren<Camera>(true)).ToList();
            foreach (var cam in cams)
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

            Debug.Log($"[BraunschweigBuilder] Checked {mats.Count} material(s), converted {converted} to MG_Lit_Basic / MG_Lit_Basic_AlphaClip.");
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
                    Debug.Log($"[BraunschweigBuilder] Fixed NormalMap import type: {p.texturePath}");
                }
            }

            foreach (var mat in allMats)
            {
                if (mat == null) continue;
                foreach (var propName in new[] { "_BaseColorMap", "_MaskMap", "_NormalMap", "_BaseMap", "_MainTex", "_EmissiveColorMap" })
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
                    }
                }
            }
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
                if (Physics.Raycast(cand, Vector3.down, out var hit, 20f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore))
                {
                    spawnGo.transform.position = hit.point;
                    spawnGo.transform.rotation = rot;
                    EditorUtility.SetDirty(spawnGo);
                    Debug.Log($"[BraunschweigBuilder] Placed grounded spawn at {hit.point} (hit {hit.collider.name}), rot={rot.eulerAngles}");
                    return;
                }
            }

            spawnGo.transform.position = new Vector3(rayOrigin.x, 0f, rayOrigin.z);
            spawnGo.transform.rotation = rot;
            EditorUtility.SetDirty(spawnGo);
        }

        private static void RenderAllPreviewScreenshots()
        {
            // 1. Hero shot matching user_ref_02_alcove_2026.webp (31922.webp): floor-level wide looking down corridor
            RenderPreviewScreenshot(
                Path.Combine(HdrpVerifyDir, "hdrp_bs_01_hero.png"),
                new Vector3(1.8f, 2.95f, -24.5f),
                new Vector3(-1.2f, 2.1f, 8.0f),
                58f, 1920, 1080);

            // 2. Elevated foreground-deck view matching user_ref_01_wide_2026.webp (31921.webp): black wall + rules sign + PA alcove + full hall!
            RenderPreviewScreenshot(
                Path.Combine(HdrpVerifyDir, "hdrp_bs_02_alcove_wide.png"),
                new Vector3(9.6f, 4.35f, -28.2f),
                new Vector3(-2.5f, 1.9f, 5.0f),
                60f, 1920, 1080);

            // 3. Mid-hall street plaza: black manual pad, center flatbar, A-frame funbox, jumpbox & dark North back wall
            RenderPreviewScreenshot(
                Path.Combine(HdrpVerifyDir, "hdrp_bs_03_mid_plaza.png"),
                new Vector3(5.6f, 2.65f, -7.8f),
                new Vector3(-2.8f, 1.5f, 14.0f),
                56f, 1920, 1080);

            // 4. Reverse view from North Endless Quarter wall looking South across jumpbox, quarters & couch deck
            RenderPreviewScreenshot(
                Path.Combine(HdrpVerifyDir, "hdrp_bs_04_back_quarter.png"),
                new Vector3(-2.5f, 4.15f, 24.5f),
                new Vector3(1.5f, 1.6f, -14.0f),
                58f, 1920, 1080);

            Debug.Log($"[BraunschweigBuilder] Rendered 4 HDRP 1920x1080 PNGs to {HdrpVerifyDir}");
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
            if (sceneAsset == null)
                throw new InvalidOperationException($"SceneAsset null for {ScenePath}");
            if (screenshotTex == null)
                throw new InvalidOperationException($"Screenshot Texture2D null for {ThumbAssetPath}");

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

            var tempRoot = Path.Combine(Path.GetTempPath(), "MashBoxSDK", "MapBuild", BundleName, EditorUserBuildSettings.activeBuildTarget.ToString());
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
                throw new InvalidOperationException($"BuildPipeline.BuildAssetBundles returned null for {MapName}");

            var mapFolder = Path.Combine(LocalBuildsRoot, BundleName + "_map");
            if (Directory.Exists(mapFolder))
                Directory.Delete(mapFolder, true);
            Directory.CreateDirectory(mapFolder);

            string builtBundle = Path.Combine(tempRoot, BundleName);
            string builtManifest = Path.Combine(tempRoot, BundleName + ".manifest");
            string localBundle = Path.Combine(mapFolder, BundleName + ".bundle");
            string localManifest = Path.Combine(mapFolder, BundleName + ".manifest");
            string localPng = Path.Combine(mapFolder, BundleName + ".png");

            File.Copy(builtBundle, localBundle, true);
            File.Copy(builtManifest, localManifest, true);
            if (File.Exists(ThumbAssetPath))
                File.Copy(ThumbAssetPath, localPng, true);

            long bundleSize = new FileInfo(localBundle).Length;
            string manifestJson = "{\n  \"maps\": {\n    \"" + BundleName + "\": { \"version\": 1, \"filename\": \"" + BundleName + ".bundle\", \"size\": " + bundleSize + " }\n  }\n}\n";
            string versionJson = "{\n  \"versions\": {\n    \"" + BundleName + "\": 1\n  }\n}\n";
            File.WriteAllText(Path.Combine(mapFolder, "manifest.json"), manifestJson, Encoding.UTF8);
            File.WriteAllText(Path.Combine(mapFolder, "version_log.json"), versionJson, Encoding.UTF8);

            // Install directly to Documents\BMX Streets\Maps\BraunschweigSkatehalle\
            Directory.CreateDirectory(InstallDir);
            string instBundle = Path.Combine(InstallDir, MapName + ".bundle");
            string instManifest = Path.Combine(InstallDir, MapName + ".manifest");
            string instPng = Path.Combine(InstallDir, MapName + ".png");
            File.Copy(localBundle, instBundle, true);
            File.Copy(localManifest, instManifest, true);
            if (File.Exists(localPng))
                File.Copy(localPng, instPng, true);

            if (Directory.Exists(tempRoot))
                Directory.Delete(tempRoot, true);

            Debug.Log($"[BUILD+INSTALL][OK][{MapName}] {instBundle} ({bundleSize} bytes)");
            report.AppendLine($"LocalBundle: {localBundle} ({bundleSize} bytes)");
            report.AppendLine($"Installed: {instBundle} ({new FileInfo(instBundle).Length} bytes)");
        }

        // =====================================================================
        // Helpers
        // =====================================================================

        private static MapInfo ReadMapInfo()
        {
            if (!File.Exists(GrindSplinesPath)) return new MapInfo();
            MapInfo info = JsonUtility.FromJson<MapInfo>(File.ReadAllText(GrindSplinesPath)) ?? new MapInfo();
            if (info.map_scale <= 0f) info.map_scale = 1.15f;
            return info;
        }

        private static Material CreateSimpleMaterial(string name, Color color, float metallic, float smoothness)
        {
            string matPath = $"{MaterialsFolder}/{name}.mat";
            AssetDatabase.DeleteAsset(matPath);
            Shader lit = Shader.Find("HDRP/Lit") ?? Shader.Find("Standard");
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
