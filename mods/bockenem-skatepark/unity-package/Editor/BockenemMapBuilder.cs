using System;
using System.IO;
using System.Reflection;
using Luuke42.SharedFoliage.Editor;
#if UNITY_EDITOR
using MashBoxSDK.Shaders;
#endif
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Luuke42.BockenemSkatepark.Editor
{
    /// <summary>
    /// 1-click Unity 2022.3.5f1 Editor builder & BMX Streets Scene AssetBundle exporter.
    ///
    /// Automatically wires:
    ///   - All 10 tileable 1024px PBR materials (Albedo + Normal + HDRP MaskMap)
    ///   - 360-degree equirectangular cloud skybox (RenderSettings.skybox + HDRP Global Volume HDRISky/Fog/Exposure)
    ///   - Matching afternoon sunlight direction
    ///   - MeshColliders on all rideable surfaces + SpawnPoint
    ///   - Exact UnityFS 2022.3.5f1 LZMA Scene AssetBundle export ("Skatepark Bockenem" + "Skatepark Bockenem.png")
    /// </summary>
    public static class BockenemMapBuilder
    {
        private const string MapDisplayName = "Skatepark Bockenem";
        private const string AssetRoot = "Assets/BockenemSkatepark";
        private const string ScenePath = AssetRoot + "/SkateparkBockenem.unity";
        private const string MeshPath = AssetRoot + "/output/bockenem_skatepark.obj";
        private const string TexDir = AssetRoot + "/output/textures";
        private const string FoliageDir = AssetRoot + "/output/foliage";
        private const string SkyboxTexPath = TexDir + "/bockenem_skybox.png";
        private const string ThumbnailSrcPath = AssetRoot + "/output/Skatepark Bockenem.png";
        private const string ExportDir = "Exports/BockenemSkatepark";

        [MenuItem("Tools/BMX Streets/1. Setup Bockenem Scene")]
        public static void SetupBockenemScene()
        {
            if (!File.Exists(MeshPath))
            {
                EditorUtility.DisplayDialog(
                    "Bockenem Mesh Not Found",
                    $"Expected OBJ at:\n{MeshPath}\n\nCopy mods/bockenem-skatepark/output/ into {AssetRoot}/output/ first.",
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

            // Instantiate Bockenem Skatepark root
            GameObject prefab = AssetDatabase.LoadAssetAtPath<GameObject>(MeshPath);
            GameObject park = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            park.name = "BockenemSkatepark_Root";
            park.transform.position = Vector3.zero;
            park.transform.rotation = Quaternion.identity;

            // Create all PBR materials (Albedo + Normal + HDRP MaskMap)
            // Bockenem OBJ UVs use uv_scale=0.25 scaled by map_scale=1.15 (~4.6 m per UV unit):
            // Asphalt tiling 4.6 yields razor-sharp ~1.0 m/2K tile matching user_ref01..03 macro grit!
            Material matAsphalt = CreatePbrMaterial("Mat_Bockenem_Asphalt", "asphalt", new Vector2(4.6f, 4.6f), 0.0f, 0.14f, new Color(0.24f, 0.25f, 0.26f));
            Material matConcrete = CreatePbrMaterial("Mat_Bockenem_Concrete", "concrete", new Vector2(2.6f, 2.6f), 0.0f, 0.26f, new Color(0.81f, 0.80f, 0.76f));
            Material matQuarterConcrete = CreatePbrMaterial("Mat_Bockenem_QuarterConcrete", "quarter_concrete", new Vector2(1.0f, 1.0f), 0.0f, 0.26f, new Color(0.81f, 0.80f, 0.76f), clampWrap: true);
            Material matCurbConcrete = CreatePbrMaterial("Mat_Bockenem_CurbConcrete", "curb_concrete", new Vector2(1.0f, 1.0f), 0.0f, 0.09f, new Color(0.76f, 0.75f, 0.72f), clampWrap: true);
            if (matCurbConcrete.HasProperty("_SmoothnessRemapMin")) matCurbConcrete.SetFloat("_SmoothnessRemapMin", 0.02f);
            if (matCurbConcrete.HasProperty("_SmoothnessRemapMax")) matCurbConcrete.SetFloat("_SmoothnessRemapMax", 0.14f);
            ValidateHdrpMaterial(matCurbConcrete);
            EditorUtility.SetDirty(matCurbConcrete);
            Material matCurbAngleSteel = CreatePbrMaterial("Mat_Bockenem_CurbAngleSteel", "curb_angle_steel", new Vector2(1.0f, 1.0f), 0.86f, 0.62f, new Color(0.64f, 0.66f, 0.68f), clampWrap: true);
            Material matToePlateSteel = CreatePbrMaterial("Mat_Bockenem_ToePlateSteel", "toeplate_steel", new Vector2(1.6f, 1.6f), 0.80f, 0.56f, new Color(0.54f, 0.60f, 0.66f));
            Material matFenceGreen = CreateSimpleMaterial("Mat_Bockenem_FenceGreen", new Color(0.11f, 0.23f, 0.15f), 0.58f, 0.44f);
            Material matSteel = CreatePbrMaterial("Mat_Bockenem_GalvanizedSteel", "galvanized_steel", new Vector2(2.8f, 2.8f), 0.85f, 0.58f, new Color(0.62f, 0.64f, 0.66f));
            Material matRoof = CreatePbrMaterial("Mat_Bockenem_RoofTile", "roof_tiles", new Vector2(1.2f, 1.2f), 0.0f, 0.25f, new Color(0.65f, 0.28f, 0.18f));
            Material matWood = CreatePbrMaterial("Mat_Bockenem_KonfettiWood", "wood_cladding", new Vector2(1.0f, 1.0f), 0.0f, 0.24f, new Color(0.45f, 0.20f, 0.15f));
            Material matPlaster = CreatePbrMaterial("Mat_Bockenem_WhitePlaster", "white_plaster", new Vector2(1.2f, 1.2f), 0.0f, 0.16f, new Color(0.84f, 0.83f, 0.80f));
            Material matBrick = CreatePbrMaterial("Mat_Bockenem_BrickPavers", "brick_pavers", new Vector2(2.0f, 2.0f), 0.0f, 0.22f, new Color(0.54f, 0.44f, 0.38f));
            Material matGrass = CreatePbrMaterial("Mat_Bockenem_Grass", "grass", new Vector2(1.1f, 1.1f), 0.0f, 0.12f, new Color(0.28f, 0.44f, 0.20f));
            Material matFoliage = CreatePbrMaterial("Mat_Bockenem_Foliage", "foliage", new Vector2(1.4f, 1.4f), 0.0f, 0.18f, new Color(0.20f, 0.34f, 0.16f));
            Material matBark = CreatePbrMaterial("Mat_Bockenem_Bark", "bark", new Vector2(1.8f, 1.0f), 0.0f, 0.12f, new Color(0.32f, 0.24f, 0.18f));

            // Small accent materials
            Material matWinFrame = CreateSimpleMaterial("Mat_Bockenem_GreenWindow", new Color(0.22f, 0.41f, 0.24f), 0.0f, 0.40f);
            Material matGlass = CreateSimpleMaterial("Mat_Bockenem_Glass", new Color(0.14f, 0.19f, 0.24f), 0.15f, 0.90f);
            Material matWheelie = CreateSimpleMaterial("Mat_Bockenem_Biomuelltonne_HDPE", new Color(0.16f, 0.35f, 0.19f), 0.0f, 0.48f);
            Material matRubber = CreateSimpleMaterial("Mat_Bockenem_WheelieRubber", new Color(0.12f, 0.12f, 0.13f), 0.0f, 0.25f);
            Material matConcreteJoint = CreateSimpleMaterial("Mat_Bockenem_ConcreteJoint", new Color(0.24f, 0.24f, 0.23f), 0.0f, 0.14f);
            Material matKickerPlate = CreateSimpleMaterial("Mat_Bockenem_PopulaerKickerBlackPlate", new Color(0.05f, 0.05f, 0.055f), 0.0f, 0.35f);
            Material matKickerRed = CreateSimpleMaterial("Mat_Bockenem_PopulaerKickerRed", new Color(0.86f, 0.24f, 0.08f), 0.35f, 0.45f);
            Material matBackboard = CreateSimpleMaterial("Mat_Bockenem_BasketballBackboard", new Color(0.92f, 0.92f, 0.90f), 0.0f, 0.55f);
            Material matHoopOrange = CreateSimpleMaterial("Mat_Bockenem_BasketballRing", new Color(0.95f, 0.38f, 0.06f), 0.4f, 0.5f);
            Material matPingPong = CreateSimpleMaterial("Mat_Bockenem_TableTennisTop", new Color(0.18f, 0.32f, 0.26f), 0.0f, 0.35f);

            // Secret Waldbad Bockenem Freibad Photorealistic 2K PBR, Metal, Glass & Graphic Decal Materials
            Material matPoolPlaster = CreatePbrMaterial("Mat_Bockenem_PoolPlaster", "pool_plaster", new Vector2(1.5f, 1.5f), 0.0f, 0.48f, new Color(0.40f, 0.72f, 0.83f));
            Material matPoolTile = CreatePbrMaterial("Mat_Bockenem_PoolTile", "pool_tile", new Vector2(2.4f, 2.4f), 0.0f, 0.84f, new Color(0.16f, 0.48f, 0.78f));
            Material matPoolDeck = CreatePbrMaterial("Mat_Bockenem_PoolDeck", "pool_deck", new Vector2(1.1f, 1.1f), 0.0f, 0.22f, new Color(0.76f, 0.74f, 0.69f));
            Material matPoolCoping = CreatePbrMaterial("Mat_Bockenem_FreibadCoping", "pool_coping", new Vector2(0.95f, 0.95f), 0.0f, 0.30f, new Color(0.86f, 0.82f, 0.74f));
            Material matPoolBoardform = CreatePbrMaterial("Mat_Bockenem_FreibadBoardform", "pool_concrete_boardform", new Vector2(1.0f, 1.0f), 0.0f, 0.26f, new Color(0.70f, 0.69f, 0.66f));
            Material matPoolSlideYellow = CreatePbrMaterial("Mat_Bockenem_FreibadSlideYellow", "pool_slide_gelcoat", new Vector2(1.0f, 1.0f), 0.04f, 0.82f, new Color(0.95f, 0.73f, 0.09f));
            Material matPoolAwningCanvas = CreatePbrMaterial("Mat_Bockenem_FreibadAwningCanvas", "pool_awning_canvas", new Vector2(1.0f, 1.0f), 0.0f, 0.16f, new Color(0.82f, 0.24f, 0.22f));
            Material matPoolDivingGrip = CreatePbrMaterial("Mat_Bockenem_FreibadDivingGrip", "pool_diving_grip", new Vector2(1.0f, 1.0f), 0.0f, 0.35f, new Color(0.91f, 0.93f, 0.95f));
            Material matPoolCabinWood = CreatePbrMaterial("Mat_Bockenem_FreibadCabinWood", "pool_cabin_wood", new Vector2(0.9f, 0.9f), 0.0f, 0.26f, new Color(0.45f, 0.29f, 0.18f));
            Material matFreibadKioskRoof = CreatePbrMaterial("Mat_Bockenem_FreibadKioskRoof", "galvanized_steel", new Vector2(1.4f, 1.4f), 0.72f, 0.52f, new Color(0.44f, 0.47f, 0.50f));
            if (matFreibadKioskRoof.HasProperty("_BaseColor")) matFreibadKioskRoof.SetColor("_BaseColor", new Color(0.48f, 0.51f, 0.54f));
            if (matFreibadKioskRoof.HasProperty("_Color")) matFreibadKioskRoof.SetColor("_Color", new Color(0.48f, 0.51f, 0.54f));
            ValidateHdrpMaterial(matFreibadKioskRoof);
            EditorUtility.SetDirty(matFreibadKioskRoof);

            Material matFreibadHedgeFoliage = CreatePbrMaterial("Mat_Bockenem_FreibadHedgeFoliage", "foliage", new Vector2(2.4f, 2.4f), 0.0f, 0.14f, new Color(0.24f, 0.40f, 0.18f));
            if (matFreibadHedgeFoliage.HasProperty("_BaseColor")) matFreibadHedgeFoliage.SetColor("_BaseColor", new Color(0.86f, 0.98f, 0.76f));
            if (matFreibadHedgeFoliage.HasProperty("_Color")) matFreibadHedgeFoliage.SetColor("_Color", new Color(0.86f, 0.98f, 0.76f));
            ValidateHdrpMaterial(matFreibadHedgeFoliage);
            EditorUtility.SetDirty(matFreibadHedgeFoliage);

            Material matFreibadChrome = CreateSimpleMaterial("Mat_Bockenem_FreibadChrome", new Color(0.88f, 0.90f, 0.93f), 0.96f, 0.88f);
            Material matFreibadDarkTrim = CreateSimpleMaterial("Mat_Bockenem_FreibadDarkTrim", new Color(0.11f, 0.12f, 0.13f), 0.05f, 0.18f);
            Material matFreibadLaneBlue = CreateSimpleMaterial("Mat_Bockenem_FreibadLaneBlue", new Color(0.08f, 0.22f, 0.50f), 0.0f, 0.52f);
            Material matFreibadWhiteEnamel = CreateSimpleMaterial("Mat_Bockenem_FreibadWhiteEnamel", new Color(0.92f, 0.91f, 0.87f), 0.02f, 0.66f);
            Material matFreibadLifebuoyRed = CreateSimpleMaterial("Mat_Bockenem_FreibadLifebuoyRed", new Color(0.84f, 0.13f, 0.09f), 0.0f, 0.68f);
            Material matFreibadLifebuoyWhite = CreateSimpleMaterial("Mat_Bockenem_FreibadLifebuoyWhite", new Color(0.95f, 0.94f, 0.90f), 0.0f, 0.65f);
            Material matFreibadRope = CreateSimpleMaterial("Mat_Bockenem_FreibadRope", new Color(0.84f, 0.80f, 0.72f), 0.0f, 0.10f);
            Material matFreibadDebrisLeaf = CreateSimpleMaterial("Mat_Bockenem_FreibadDebrisLeaf", new Color(0.44f, 0.25f, 0.09f), 0.0f, 0.16f);
            if (matFreibadDebrisLeaf.HasProperty("_DoubleSidedEnable")) matFreibadDebrisLeaf.SetFloat("_DoubleSidedEnable", 1f);
            if (matFreibadDebrisLeaf.HasProperty("_CullMode")) matFreibadDebrisLeaf.SetFloat("_CullMode", 0f);
            ValidateHdrpMaterial(matFreibadDebrisLeaf);

            Material matFreibadCalciumStain = CreateTransparentTintMaterial("Mat_Bockenem_FreibadCalciumStain", new Color(0.74f, 0.86f, 0.90f, 0.26f), 0.12f, doubleSided: true);
            Material matFreibadSignWaldbad = CreateDecalMaterial("Mat_Bockenem_FreibadSignWaldbad", "freibad_sign_waldbad.png", metallic: 0.12f, smoothness: 0.72f, doubleSided: true);
            Material matFreibadKioskMenu = CreateDecalMaterial("Mat_Bockenem_FreibadKioskMenu", "freibad_kiosk_menu.png", metallic: 0.0f, smoothness: 0.16f, doubleSided: true);
            Material matFreibadDepthShallow = CreateDecalMaterial("Mat_Bockenem_FreibadDepthShallow", "freibad_depth_shallow.png", metallic: 0.0f, smoothness: 0.22f, doubleSided: true);
            Material matFreibadDepthDeep = CreateDecalMaterial("Mat_Bockenem_FreibadDepthDeep", "freibad_depth_deep.png", metallic: 0.0f, smoothness: 0.22f, doubleSided: true);

            // Forest Miniramp dark-stained wood & steel coping PBR materials
            Material matFmRampWood = CreatePbrMaterial("Mat_Bockenem_FMRampWood", "dark_wood_ramp", new Vector2(0.85f, 0.85f), 0.0f, 0.40f, new Color(0.28f, 0.25f, 0.22f));
            Material matFmDeckWood = CreatePbrMaterial("Mat_Bockenem_FMDeckWood", "dark_wood_deck", new Vector2(0.85f, 0.85f), 0.0f, 0.30f, new Color(0.22f, 0.19f, 0.17f));
            Material matFmTimber = CreatePbrMaterial("Mat_Bockenem_FMTimber", "dark_wood_timber", new Vector2(0.90f, 0.90f), 0.0f, 0.24f, new Color(0.32f, 0.24f, 0.17f));
            Material matFmCoping = CreatePbrMaterial("Mat_Bockenem_FMCopingSteel", "coping_steel", new Vector2(1.4f, 1.4f), 0.88f, 0.66f, new Color(0.65f, 0.67f, 0.69f));

            bool hasSketchfabFoliage = File.Exists(FoliageDir + "/spruce_tree.obj")
                && File.Exists(FoliageDir + "/foliage_placements.json");

            int colliderCount = 0;
            foreach (MeshRenderer mr in park.GetComponentsInChildren<MeshRenderer>(true))
            {
                string n = mr.gameObject.name.ToLowerInvariant();
                bool isScenery = n.StartsWith("scenery_");

                // When real CC-BY Sketchfab trees/ivy are present in output/foliage/, hide the procedural placeholder trees & east ivy
                if (hasSketchfabFoliage && (n.Contains("_spruce_") || n.Contains("_poplar_") || n.Contains("east_ivy")))
                {
                    mr.gameObject.SetActive(false);
                    continue;
                }

                // Forest Miniramp checked FIRST so wooden railings (_rail_) never receive galvanized steel!
                if (n.Contains("forest_miniramp_"))
                {
                    if (n.Contains("coping_steel")) mr.sharedMaterial = matFmCoping;
                    else if (n.Contains("dark_wood_deck")) mr.sharedMaterial = matFmDeckWood;
                    else if (n.Contains("dark_wood_timber")) mr.sharedMaterial = matFmTimber;
                    else mr.sharedMaterial = matFmRampWood;
                }
                else if (n.Contains("freibad_pool_plaster")) mr.sharedMaterial = matPoolPlaster;
                else if (n.Contains("freibad_pool_tile")) mr.sharedMaterial = matPoolTile;
                else if (n.Contains("freibad_deck_pavers")) mr.sharedMaterial = matPoolDeck;
                else if (n.Contains("freibad_coping_stone")) mr.sharedMaterial = matPoolCoping;
                else if (n.Contains("freibad_diving_concrete")) mr.sharedMaterial = matPoolBoardform;
                else if (n.Contains("freibad_diving_grip") || n.Contains("freibad_diving_board")) mr.sharedMaterial = matPoolDivingGrip;
                else if (n.Contains("freibad_slide_yellow")) mr.sharedMaterial = matPoolSlideYellow;
                else if (n.Contains("freibad_awning_canvas") || n.Contains("freibad_awning_red")) mr.sharedMaterial = matPoolAwningCanvas;
                else if (n.Contains("freibad_cabin_wood")) mr.sharedMaterial = matPoolCabinWood;
                else if (n.Contains("freibad_kiosk_roof")) mr.sharedMaterial = matFreibadKioskRoof;
                else if (n.Contains("freibad_metal_chrome")) mr.sharedMaterial = matFreibadChrome;
                else if (n.Contains("freibad_dark_trim")) mr.sharedMaterial = matFreibadDarkTrim;
                else if (n.Contains("freibad_lane_lines")) mr.sharedMaterial = matFreibadLaneBlue;
                else if (n.Contains("freibad_white_enamel")) mr.sharedMaterial = matFreibadWhiteEnamel;
                else if (n.Contains("freibad_lifebuoy_red")) mr.sharedMaterial = matFreibadLifebuoyRed;
                else if (n.Contains("freibad_lifebuoy_white")) mr.sharedMaterial = matFreibadLifebuoyWhite;
                else if (n.Contains("freibad_rope_white")) mr.sharedMaterial = matFreibadRope;
                else if (n.Contains("freibad_debris_waterline")) mr.sharedMaterial = matFreibadCalciumStain;
                else if (n.Contains("freibad_debris_leaf")) mr.sharedMaterial = matFreibadDebrisLeaf;
                else if (n.Contains("freibad_hedge_foliage")) mr.sharedMaterial = matFreibadHedgeFoliage;
                else if (n.Contains("freibad_hedge_wall")) mr.sharedMaterial = matFoliage;
                else if (n.Contains("freibad_sign_waldbad")) mr.sharedMaterial = matFreibadSignWaldbad;
                else if (n.Contains("freibad_kiosk_menu")) mr.sharedMaterial = matFreibadKioskMenu;
                else if (n.Contains("freibad_depth_shallow")) mr.sharedMaterial = matFreibadDepthShallow;
                else if (n.Contains("freibad_depth_deep")) mr.sharedMaterial = matFreibadDepthDeep;
                else if (n.Contains("freibad_window_glass")) mr.sharedMaterial = matGlass;
                else if (n.Contains("kicker_frame")) mr.sharedMaterial = matKickerRed;
                else if (n.Contains("kicker_deck_plate")) mr.sharedMaterial = matKickerPlate;
                else if (n.Contains("basketball_backboard")) mr.sharedMaterial = matBackboard;
                else if (n.Contains("basketball_hoop_ring")) mr.sharedMaterial = matHoopOrange;
                else if (n.Contains("pingpong_top")) mr.sharedMaterial = matPingPong;
                else if (n.StartsWith("south_populaer_quarter") && !n.Contains("metal") && !n.Contains("railing") && !n.Contains("coping") && !n.Contains("anchor")) mr.sharedMaterial = matQuarterConcrete;
                else if (n.Contains("west_mannypad_curb_block")) mr.sharedMaterial = matCurbConcrete;
                else if (n.Contains("west_mannypad_curb_metal_angle")) mr.sharedMaterial = matCurbAngleSteel;
                else if (n.Contains("metal_toeplate")) mr.sharedMaterial = matToePlateSteel;
                else if (n.Contains("fence_green")) mr.sharedMaterial = matFenceGreen;
                else if (n.Contains("scenery_seams_")) mr.sharedMaterial = matConcreteJoint;
                else if (n.Contains("asphalt")) mr.sharedMaterial = matAsphalt;
                else if (n.Contains("metal") || n.Contains("railing") || n.Contains("flatbar") || n.Contains("fence")) mr.sharedMaterial = matSteel;
                else if (n.Contains("grass")) mr.sharedMaterial = matGrass;
                else if (n.Contains("canopy") || n.Contains("hedge") || n.Contains("ivy")) mr.sharedMaterial = matFoliage;
                else if (n.Contains("trunk")) mr.sharedMaterial = matBark;
                else if (n.Contains("roof")) mr.sharedMaterial = matRoof;
                else if (n.Contains("white_base")) mr.sharedMaterial = matPlaster;
                else if (n.Contains("window_frame")) mr.sharedMaterial = matWinFrame;
                else if (n.Contains("window_glass")) mr.sharedMaterial = matGlass;
                else if (n.Contains("wheelie_bin_rubber")) mr.sharedMaterial = matRubber;
                else if (n.Contains("wheelie_bin")) mr.sharedMaterial = matWheelie;
                else if (n.Contains("brick_border")) mr.sharedMaterial = matBrick;
                else if (n.Contains("konfetti_walls") || n.Contains("north_annex_walls")) mr.sharedMaterial = matWood;
                else mr.sharedMaterial = matConcrete;

                // Disable shadow casting on flat alpha decals & waterline mineral stain so they never cast boxy shadows
                bool isFlatDecal = n.Contains("freibad_depth_") || n.Contains("freibad_debris_waterline") || n.Contains("freibad_lane_lines");
                if (isFlatDecal)
                {
                    mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                }

                // Mark all static park meshes as ContributeGI + ReflectionProbeStatic for baked GI & AO
                GameObjectUtility.SetStaticEditorFlags(
                    mr.gameObject,
                    StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic
                );

                // Skip MeshColliders on non-rideable visual details so coping/pool/deck surfaces stay 100% silky smooth!
                bool skipNonRideableDetail =
                    n.Contains("lane_lines")
                    || n.Contains("debris")
                    || n.Contains("leaf")
                    || n.Contains("depth_")
                    || n.Contains("sign_")
                    || n.Contains("kiosk_menu")
                    || n.Contains("dark_trim")
                    || n.Contains("hedge_foliage")
                    || n.Contains("rope_white")
                    || n.Contains("anchor_pins")
                    || n.Contains("metal_detail_overflow");

                if (!skipNonRideableDetail && (!isScenery || n.Contains("grass") || n.Contains("brick") || n.Contains("fence") || n.Contains("walls") || n.Contains("white_base") || n.Contains("wheelie")
                    || n.Contains("path") || n.Contains("basketball") || n.Contains("pingpong")))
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
            // Subtle Luuke42 B&W stencil tag on the back wall of the south quarterpipe
            PlaceLuuke42GraffitiDecal(
                new Vector3(2.8f * info.map_scale, 0.85f * info.map_scale, -11.67f * info.map_scale),
                Quaternion.Euler(0f, 0f, 0f),
                1.35f * info.map_scale,
                0.58f * info.map_scale,
                0.76f
            );
            // Subtle Luuke42 B&W stencil tag on the open east dark-wood side wall of the Forest Miniramp north quarter
            PlaceLuuke42GraffitiDecal(
                new Vector3(-38.0f + 5.015f * 1.15f, -0.0345f + 1.05f * 1.15f, 69.0f + 4.65f * 1.15f),
                Quaternion.Euler(0f, -90f, 0f),
                1.45f * 1.15f,
                0.62f * 1.15f,
                0.78f,
                "Mat_Luuke42_GraffitiDecal_FM",
                "Luuke42_GraffitiDecal_FM"
            );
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

            Debug.Log($"[BockenemMapBuilder] Scene created at {ScenePath} ({colliderCount} MeshColliders, 10 PBR materials + 360 Skybox). Ready to export!");
        }

        /// <summary>
        /// One-shot build for agents / command line: Setup -> synchronous lightmap bake -> export.
        /// Unity.exe -batchmode -projectPath "&lt;project&gt;" -executeMethod Luuke42.BockenemSkatepark.Editor.BockenemMapBuilder.BuildAll -logFile build.log -quit
        /// </summary>
        [MenuItem("Tools/BMX Streets/Build All (Setup + Bake + Export)")]
        public static void BuildAll()
        {
            SetupBockenemScene();
            if (!File.Exists(ScenePath))
            {
                Debug.LogError("[BockenemMapBuilder] BuildAll: scene was not created, aborting.");
                return;
            }
            Debug.Log("[BockenemMapBuilder] BuildAll: baking lighting (synchronous)...");
            bool baked = Lightmapping.Bake();
            Debug.Log($"[BockenemMapBuilder] BuildAll: bake {(baked ? "finished" : "FAILED (exporting without lightmaps)")}.");
            EditorSceneManager.SaveOpenScenes();
            ExportBmxStreetsMapBundle();
        }

        [MenuItem("Tools/BMX Streets/2. Bake Realistic Lighting (Mixed GI + AO)")]
        public static void BakeParkLighting()
        {
            if (!File.Exists(ScenePath))
            {
                EditorUtility.DisplayDialog("Scene Missing", "Run '1. Setup Bockenem Scene' first.", "OK");
                return;
            }
            EditorSceneManager.SaveOpenScenes();
            Debug.Log("[BockenemMapBuilder] Starting Progressive GPU/CPU Lightmap Bake (Mixed GI + Baked AO + Light Probes)...");
            Lightmapping.BakeAsync();
        }

        [MenuItem("Tools/BMX Streets/3. Export BMX Streets Map Bundle")]
        public static void ExportBmxStreetsMapBundle()
        {
            if (!File.Exists(ScenePath))
            {
                EditorUtility.DisplayDialog("Scene Missing", "Run '1. Setup Bockenem Scene' first.", "OK");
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

            Debug.Log($"[BockenemMapBuilder] Exported BMX Streets map to:\n  {Path.GetFullPath(finalBundle)}\n  {Path.GetFullPath(finalThumb)}\nCopy both files to Documents\\BMX Streets\\Maps\\");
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

        [MenuItem("Tools/BMX Streets/Rebuild Grind Colliders (current scene)")]
        public static void CreateGrindColliders()
        {
            if (!File.Exists(GrindSplinesPath))
            {
                Debug.LogWarning($"[BockenemMapBuilder] {GrindSplinesPath} not found, no grind colliders created.");
                return;
            }

            GameObject? old = GameObject.Find("Bockenem_GrindEdges");
            if (old != null) UnityEngine.Object.DestroyImmediate(old);

            var data = JsonUtility.FromJson<GrindSplineFile>(File.ReadAllText(GrindSplinesPath));
            var root = new GameObject("Bockenem_GrindEdges");
            int layer = LayerMask.NameToLayer(GrindLayerName);
            if (layer < 0) layer = LayerMask.NameToLayer("Grindable");
            if (layer < 0)
                Debug.LogWarning($"[BockenemMapBuilder] Layer '{GrindLayerName}' / 'Grindable' does not exist, grind colliders stay on 'Default'.");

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
                cap.direction = 1; // Y axis = along the edge
                cap.radius = radius;
                cap.height = len + 2f * radius;

                if (TryAttachGrindSplineComponent(go, a, b)) splineCompCount++;
                count++;
            }
            EditorSceneManager.MarkSceneDirty(SceneManager.GetActiveScene());
            Debug.Log($"[BockenemMapBuilder] Created {count} grind edge colliders ({splineCompCount} with Unity/Dreamteck spline components).");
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
            // 1. Unity official Splines package (com.unity.splines -> UnityEngine.Splines.SplineContainer)
            Type? splineContainerType = FindType("UnityEngine.Splines.SplineContainer");
            Type? bezierKnotType = FindType("UnityEngine.Splines.BezierKnot");
            Type? float3Type = FindType("Unity.Mathematics.float3");
            if (splineContainerType != null && bezierKnotType != null && float3Type != null)
            {
                try
                {
                    Component container = go.AddComponent(splineContainerType);
                    object? spline = splineContainerType.GetProperty("Spline")?.GetValue(container);
                    if (spline != null)
                    {
                        Vector3 la = go.transform.InverseTransformPoint(worldA);
                        Vector3 lb = go.transform.InverseTransformPoint(worldB);
                        object f3a = Activator.CreateInstance(float3Type, la.x, la.y, la.z)!;
                        object f3b = Activator.CreateInstance(float3Type, lb.x, lb.y, lb.z)!;
                        object ka = Activator.CreateInstance(bezierKnotType, f3a)!;
                        object kb = Activator.CreateInstance(bezierKnotType, f3b)!;
                        MethodInfo? addKnot = spline.GetType().GetMethod("Add", new[] { bezierKnotType });
                        if (addKnot != null)
                        {
                            addKnot.Invoke(spline, new[] { ka });
                            addKnot.Invoke(spline, new[] { kb });
                            return true;
                        }
                    }
                }
                catch { /* ignore if Unity.Splines API differs */ }
            }

            // 2. Dreamteck Splines (Dreamteck.Splines.SplineComputer) if present in the Unity project
            Type? dtComputer = FindType("Dreamteck.Splines.SplineComputer");
            Type? dtPoint = FindType("Dreamteck.Splines.SplinePoint");
            if (dtComputer != null && dtPoint != null)
            {
                try
                {
                    Component comp = go.AddComponent(dtComputer);
                    Array pts = Array.CreateInstance(dtPoint, 2);
                    pts.SetValue(Activator.CreateInstance(dtPoint, worldA), 0);
                    pts.SetValue(Activator.CreateInstance(dtPoint, worldB), 1);
                    MethodInfo? setPts = dtComputer.GetMethod("SetPoints", new[] { pts.GetType(), typeof(int) })
                        ?? dtComputer.GetMethod("SetPoints", new[] { pts.GetType() });
                    if (setPts != null)
                    {
                        var args = setPts.GetParameters().Length == 2 ? new object[] { pts, 0 } : new object[] { pts };
                        setPts.Invoke(comp, args);
                        return true;
                    }
                }
                catch { /* ignore if Dreamteck API differs */ }
            }
            return false;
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

            string bockSpruceA = FoliageDir + "/bockenem_spruce_a.fbx";
            string bockSpruceB = FoliageDir + "/bockenem_spruce_b.fbx";
            bool hasDedicatedSpruces = File.Exists(bockSpruceA) && File.Exists(bockSpruceB);

            if (hasDedicatedSpruces)
            {
                // Spawn poplars/oaks/birches via SharedFoliageSpawner (passing empty spruce array so spruces use dedicated Bockenem FBXs!)
                var nonSpruce = new FoliagePlacementData
                {
                    spruce_trees = Array.Empty<FoliagePlacement>(),
                    poplar_trees = data.poplar_trees ?? Array.Empty<FoliagePlacement>(),
                    fence_ivy = Array.Empty<FoliagePlacement>()
                };
                string tmpJson = Path.Combine(Path.GetTempPath(), "bockenem_broadleaf_only.json");
                File.WriteAllText(tmpJson, JsonUtility.ToJson(nonSpruce, true));
                SharedFoliageSpawner.SpawnMapFoliage(
                    SceneManager.GetActiveScene(),
                    tmpJson,
                    "Bockenem_AAATrees",
                    mixBroadleafIntoPoplars: true);

                SpawnDedicatedBockenemSpruces(data.spruce_trees);
            }
            else
            {
                SharedFoliageSpawner.SpawnMapFoliage(
                    SceneManager.GetActiveScene(),
                    jsonPath,
                    "Bockenem_AAATrees",
                    mixBroadleafIntoPoplars: true);
            }

            // Keep CC-BY-4.0 fence ivy clusters (calibrated matte green, no white transmission blowout!)
            var parent = new GameObject("Bockenem_SketchfabFoliage");
            Material ivyMat = CreateFoliageMaterial("Mat_Sketchfab_Ivy", "ivy", alphaCutout: true);
            SpawnFoliageGroup(parent.transform, FoliageDir + "/ivy_fence.obj", data.fence_ivy, "FenceIvy", ivyMat, ivyMat);

            Debug.Log($"[BockenemMapBuilder] Spawned AAA trees (dedicatedSpruces={hasDedicatedSpruces}, spruces={data.spruce_trees?.Length ?? 0}) + {data.fence_ivy.Length} CC-BY fence ivy clusters.");
        }

        private static void SpawnDedicatedBockenemSpruces(FoliagePlacement[] placements)
        {
            if (placements == null || placements.Length == 0) return;

            string fbxA = FoliageDir + "/bockenem_spruce_a.fbx";
            string fbxB = FoliageDir + "/bockenem_spruce_b.fbx";
            foreach (string fbxPath in new[] { fbxA, fbxB })
            {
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

            GameObject prefabA = AssetDatabase.LoadAssetAtPath<GameObject>(fbxA);
            GameObject prefabB = AssetDatabase.LoadAssetAtPath<GameObject>(fbxB);
            if (prefabA == null || prefabB == null)
            {
                Debug.LogWarning("[BockenemMapBuilder] Failed to load dedicated Bockenem spruce FBX prefabs.");
                return;
            }

            // Configure dedicated 2K dark Norway spruce textures
            string barkAlbPath = FoliageDir + "/bockenem_spruce_bark_albedo.png";
            string barkNrmPath = FoliageDir + "/bockenem_spruce_bark_normal.png";
            string barkMskPath = FoliageDir + "/bockenem_spruce_bark_hdrp_maskmap.png";
            string brAlbPath = FoliageDir + "/bockenem_spruce_branch_albedo.png";
            string brNrmPath = FoliageDir + "/bockenem_spruce_branch_normal.png";
            string brMskPath = FoliageDir + "/bockenem_spruce_branch_maskmap.png";

            ConfigureTextureImport(barkAlbPath, isNormal: false, isSrgb: true);
            ConfigureTextureImport(barkNrmPath, isNormal: true, isSrgb: false);
            ConfigureTextureImport(barkMskPath, isNormal: false, isSrgb: false);
            SharedFoliageSpawner.ConfigureBranchAlbedoImport(brAlbPath);
            ConfigureTextureImport(brNrmPath, isNormal: true, isSrgb: false);
            ConfigureTextureImport(brMskPath, isNormal: false, isSrgb: false);

            // Create standalone MG_Lit_Basic bark material & MG_Lit_Basic_AlphaClip branch material
            string matDir = AssetRoot + "/Materials";
            Directory.CreateDirectory(matDir);

            Material barkMat = CreateSimpleMaterial("Mat_Bockenem_Spruce_Bark", Color.white, 0.0f, 0.12f);
            Material branchMat = CreateSimpleMaterial("Mat_Bockenem_Spruce_Branch", Color.white, 0.0f, 0.12f);
#if UNITY_EDITOR
            ShaderEnforcer.EnforceLitBasicShader(barkMat);
            ShaderEnforcer.EnforceLitBasicAlphaClipShader(branchMat);
#endif
            Texture2D bAlb = AssetDatabase.LoadAssetAtPath<Texture2D>(barkAlbPath);
            Texture2D bNrm = AssetDatabase.LoadAssetAtPath<Texture2D>(barkNrmPath);
            Texture2D bMsk = AssetDatabase.LoadAssetAtPath<Texture2D>(barkMskPath);
            if (barkMat.HasProperty("_BaseColor")) barkMat.SetColor("_BaseColor", Color.white);
            if (bAlb != null && barkMat.HasProperty("_BaseColorMap")) barkMat.SetTexture("_BaseColorMap", bAlb);
            if (bNrm != null && barkMat.HasProperty("_NormalMap")) barkMat.SetTexture("_NormalMap", bNrm);
            if (bMsk != null && barkMat.HasProperty("_MaskMap")) barkMat.SetTexture("_MaskMap", bMsk);
            if (barkMat.HasProperty("_MetallicRemapMin")) barkMat.SetFloat("_MetallicRemapMin", 0.0f);
            if (barkMat.HasProperty("_MetallicRemapMax")) barkMat.SetFloat("_MetallicRemapMax", 0.0f);
            if (barkMat.HasProperty("_SmoothnessRemapMin")) barkMat.SetFloat("_SmoothnessRemapMin", 0.05f);
            if (barkMat.HasProperty("_SmoothnessRemapMax")) barkMat.SetFloat("_SmoothnessRemapMax", 0.14f);
            if (barkMat.HasProperty("_AORemapMin")) barkMat.SetFloat("_AORemapMin", 0.35f);
            if (barkMat.HasProperty("_AORemapMax")) barkMat.SetFloat("_AORemapMax", 1.0f);
            if (barkMat.HasProperty("_NormalStrength")) barkMat.SetFloat("_NormalStrength", 1.15f);
            barkMat.enableInstancing = true;
            EditorUtility.SetDirty(barkMat);

            Texture2D fAlb = AssetDatabase.LoadAssetAtPath<Texture2D>(brAlbPath);
            Texture2D fNrm = AssetDatabase.LoadAssetAtPath<Texture2D>(brNrmPath);
            Texture2D fMsk = AssetDatabase.LoadAssetAtPath<Texture2D>(brMskPath);
            if (branchMat.HasProperty("_BaseColor")) branchMat.SetColor("_BaseColor", Color.white);
            if (fAlb != null && branchMat.HasProperty("_BaseColorMap")) branchMat.SetTexture("_BaseColorMap", fAlb);
            if (fNrm != null && branchMat.HasProperty("_NormalMap")) branchMat.SetTexture("_NormalMap", fNrm);
            if (fMsk != null && branchMat.HasProperty("_MaskMap")) branchMat.SetTexture("_MaskMap", fMsk);
            if (branchMat.HasProperty("_MetallicRemapMin")) branchMat.SetFloat("_MetallicRemapMin", 0.0f);
            if (branchMat.HasProperty("_MetallicRemapMax")) branchMat.SetFloat("_MetallicRemapMax", 0.0f);
            if (branchMat.HasProperty("_SmoothnessRemapMin")) branchMat.SetFloat("_SmoothnessRemapMin", 0.05f);
            if (branchMat.HasProperty("_SmoothnessRemapMax")) branchMat.SetFloat("_SmoothnessRemapMax", 0.14f);
            if (branchMat.HasProperty("_AORemapMin")) branchMat.SetFloat("_AORemapMin", 0.28f);
            if (branchMat.HasProperty("_AORemapMax")) branchMat.SetFloat("_AORemapMax", 1.0f);
            if (branchMat.HasProperty("_NormalStrength")) branchMat.SetFloat("_NormalStrength", 0.72f);
            if (branchMat.HasProperty("_Saturation")) branchMat.SetFloat("_Saturation", 1.04f);
            if (branchMat.HasProperty("_Contrast")) branchMat.SetFloat("_Contrast", 1.04f);
            if (branchMat.HasProperty("_AlphaCutoffEnable")) branchMat.SetFloat("_AlphaCutoffEnable", 1.0f);
            if (branchMat.HasProperty("_AlphaClipThreshold")) branchMat.SetFloat("_AlphaClipThreshold", 0.36f);
            if (branchMat.HasProperty("_AlphaClipThresholdShadow")) branchMat.SetFloat("_AlphaClipThresholdShadow", 0.40f);
            if (branchMat.HasProperty("_DoubleSidedEnable")) branchMat.SetFloat("_DoubleSidedEnable", 1.0f);
            if (branchMat.HasProperty("_CullMode")) branchMat.SetFloat("_CullMode", 0.0f);
            if (branchMat.HasProperty("_CullModeForward")) branchMat.SetFloat("_CullModeForward", 0.0f);
            if (branchMat.HasProperty("_DoubleSidedNormalMode")) branchMat.SetFloat("_DoubleSidedNormalMode", 2.0f);
            if (branchMat.HasProperty("_TransmissionEnable")) branchMat.SetFloat("_TransmissionEnable", 0.0f);
            if (branchMat.HasProperty("_EmissiveIntensity")) branchMat.SetFloat("_EmissiveIntensity", 0.0f);
            if (branchMat.HasProperty("_EmissiveColor")) branchMat.SetColor("_EmissiveColor", Color.black);
            branchMat.doubleSidedGI = true;
            branchMat.enableInstancing = true;
            EditorUtility.SetDirty(branchMat);

            var parent = new GameObject("Bockenem_AAASpruces");
            for (int i = 0; i < placements.Length; i++)
            {
                FoliagePlacement p = placements[i];
                uint h;
                unchecked
                {
                    h = (uint)i * 2654435761u;
                    h ^= (uint)Mathf.RoundToInt(p.x * 13.7f) * 2246822519u;
                    h ^= (uint)Mathf.RoundToInt(p.z * 17.3f) * 3266489917u;
                    h ^= h >> 15;
                    h *= 2246822519u;
                }
                GameObject prefab = (h % 2 == 0) ? prefabA : prefabB;
                GameObject inst = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
                inst.name = $"bockenem_spruce_{(h % 2 == 0 ? "a" : "b")}_{i:000}";
                inst.transform.SetParent(parent.transform, false);

                float treeH = Mathf.Max(4.0f, p.height);
                float jitterXZ = 0.94f + ((h >> 8) % 100) * 0.0014f;
                float jitterY = 0.96f + ((h >> 16) % 100) * 0.0009f;
                float leanX = -1.6f + ((h >> 20) % 100) * 0.032f;
                float leanZ = -1.6f + ((h >> 24) % 100) * 0.032f;
                inst.transform.position = new Vector3(p.x, p.y, p.z);
                inst.transform.rotation = Quaternion.Euler(leanX, p.rot_y_deg, leanZ);
                inst.transform.localScale = new Vector3(treeH * jitterXZ, treeH * jitterY, treeH * jitterXZ);

                foreach (MeshRenderer mr in inst.GetComponentsInChildren<MeshRenderer>(true))
                {
                    string mn = mr.gameObject.name.ToLowerInvariant();
                    mr.sharedMaterial = mn.Contains("bark") ? barkMat : branchMat;
                    mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.On;
                    mr.receiveShadows = true;
                    GameObjectUtility.SetStaticEditorFlags(mr.gameObject, StaticEditorFlags.BatchingStatic);
                }
            }
            Debug.Log($"[BockenemMapBuilder] Spawned {placements.Length} dedicated Bockenem Norway Spruce trees.");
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
                if (tiA != null)
                {
                    tiA.alphaIsTransparency = true;
                    tiA.sRGBTexture = true;
                    tiA.mipmapEnabled = true;
                    tiA.mipMapsPreserveCoverage = true;
                    tiA.alphaTestReferenceValue = 0.40f;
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
                // HDRP Alpha Clip + Double-Sided (no white transmission blowout!)
                if (mat.HasProperty("_AlphaCutoffEnable")) mat.SetFloat("_AlphaCutoffEnable", 1f);
                if (mat.HasProperty("_AlphaCutoff")) mat.SetFloat("_AlphaCutoff", 0.40f);
                if (mat.HasProperty("_DoubleSidedEnable")) mat.SetFloat("_DoubleSidedEnable", 1f);
                if (mat.HasProperty("_CullMode")) mat.SetFloat("_CullMode", 0f);
                if (mat.HasProperty("_Cull")) mat.SetFloat("_Cull", 0f);
                if (mat.HasProperty("_TransmissionEnable")) mat.SetFloat("_TransmissionEnable", 0f);
                if (mat.HasProperty("_SmoothnessRemapMin")) mat.SetFloat("_SmoothnessRemapMin", 0.08f);
                if (mat.HasProperty("_SmoothnessRemapMax")) mat.SetFloat("_SmoothnessRemapMax", 0.16f);
                // URP / Standard Cutout fallback
                if (mat.HasProperty("_AlphaClip")) mat.SetFloat("_AlphaClip", 1f);
                if (mat.HasProperty("_Cutoff")) mat.SetFloat("_Cutoff", 0.40f);
                mat.EnableKeyword("_ALPHATEST_ON");
                mat.renderQueue = 2450;
            }

            ValidateHdrpMaterial(mat);
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static Material CreateTransparentTintMaterial(string name, Color color, float smoothness, bool doubleSided = true)
        {
            Material mat = CreateSimpleMaterial(name, color, 0.0f, smoothness);
            if (mat.HasProperty("_SurfaceType")) mat.SetFloat("_SurfaceType", 1f);
            if (mat.HasProperty("_BlendMode")) mat.SetFloat("_BlendMode", 0f);
            if (mat.HasProperty("_SrcBlend")) mat.SetFloat("_SrcBlend", (float)UnityEngine.Rendering.BlendMode.SrcAlpha);
            if (mat.HasProperty("_DstBlend")) mat.SetFloat("_DstBlend", (float)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
            if (mat.HasProperty("_ZWrite")) mat.SetFloat("_ZWrite", 0f);
            if (mat.HasProperty("_TransparentZWrite")) mat.SetFloat("_TransparentZWrite", 0f);
            if (doubleSided)
            {
                if (mat.HasProperty("_DoubleSidedEnable")) mat.SetFloat("_DoubleSidedEnable", 1f);
                if (mat.HasProperty("_CullMode")) mat.SetFloat("_CullMode", 0f);
                if (mat.HasProperty("_Cull")) mat.SetFloat("_Cull", 0f);
            }
            mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            mat.renderQueue = 3000;
            ValidateHdrpMaterial(mat);
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static Material CreateDecalMaterial(string name, string fileName, float metallic, float smoothness, bool doubleSided = true)
        {
            string texPath = $"{TexDir}/{fileName}";
            var ti = AssetImporter.GetAtPath(texPath) as TextureImporter;
            if (ti != null)
            {
                ti.textureType = TextureImporterType.Default;
                ti.sRGBTexture = true;
                ti.alphaIsTransparency = true;
                ti.mipmapEnabled = true;
                ti.filterMode = FilterMode.Trilinear;
                ti.anisoLevel = 16;
                ti.maxTextureSize = 2048;
                ti.wrapMode = TextureWrapMode.Clamp;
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
            if (mat.HasProperty("_SurfaceType")) mat.SetFloat("_SurfaceType", 1f);
            if (mat.HasProperty("_BlendMode")) mat.SetFloat("_BlendMode", 0f);
            if (mat.HasProperty("_SrcBlend")) mat.SetFloat("_SrcBlend", (float)UnityEngine.Rendering.BlendMode.SrcAlpha);
            if (mat.HasProperty("_DstBlend")) mat.SetFloat("_DstBlend", (float)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
            if (mat.HasProperty("_ZWrite")) mat.SetFloat("_ZWrite", 0f);
            if (mat.HasProperty("_TransparentZWrite")) mat.SetFloat("_TransparentZWrite", 0f);
            if (doubleSided)
            {
                if (mat.HasProperty("_DoubleSidedEnable")) mat.SetFloat("_DoubleSidedEnable", 1f);
                if (mat.HasProperty("_CullMode")) mat.SetFloat("_CullMode", 0f);
                if (mat.HasProperty("_Cull")) mat.SetFloat("_Cull", 0f);
            }
            mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            mat.renderQueue = 3000;
            ValidateHdrpMaterial(mat);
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
        private const string SunBakedPrefKey = "Luuke42." + nameof(BockenemMapBuilder) + ".SunFullyBaked";
        private static bool SunFullyBaked => EditorPrefs.GetBool(SunBakedPrefKey, false);

        [MenuItem("Tools/BMX Streets/Option: Toggle Sun Fully Baked (fallback)")]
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
        private const string VolumeObjectName = "Bockenem_HDRP_GlobalVolume";

        [MenuItem("Tools/BMX Streets/Fix Lighting & Exposure (current scene)")]
        public static void FixLightingAndExposure()
        {
            ConfigureSun();
            GameObject? oldVolume = GameObject.Find(VolumeObjectName);
            if (oldVolume != null) UnityEngine.Object.DestroyImmediate(oldVolume);
            SetupSkyboxAndVolume();
            EditorSceneManager.MarkSceneDirty(SceneManager.GetActiveScene());
            EditorUtility.DisplayDialog(
                "Bockenem Lighting",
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
            string settingsPath = AssetRoot + "/Bockenem_LightingSettings.lighting";
            AssetDatabase.CreateAsset(settings, settingsPath);
            Lightmapping.lightingSettings = settings;
        }

        private static void CreateParkLightProbes()
        {
            var go = new GameObject("Bockenem_LightProbeGroup");
            var lpg = go.AddComponent<LightProbeGroup>();
            var probes = new System.Collections.Generic.List<Vector3>();
            float s = ReadMapInfo().map_scale;
            for (float x = -14f * s; x <= 10f * s; x += 4.4f)
            {
                for (float z = -12f * s; z <= 15f * s; z += 5.2f)
                {
                    probes.Add(new Vector3(x, 0.45f, z));
                    probes.Add(new Vector3(x, 2.65f, z));
                }
            }
            // Secret Waldbad Bockenem Freibad light probes (sun-deck, air height & sunken pool basin!)
            for (float x = -48f; x <= -24f; x += 4.8f)
            {
                for (float z = -14f; z <= 14f; z += 5.6f)
                {
                    probes.Add(new Vector3(x, 0.45f, z));
                    probes.Add(new Vector3(x, 2.85f, z));
                    if (x >= -42f && x <= -31.5f && z >= -9.0f && z <= 8.5f)
                        probes.Add(new Vector3(x, -1.35f, z));
                }
            }
            lpg.probePositions = probes.ToArray();
        }

        private static void CreateParkReflectionProbe()
        {
            var go = new GameObject("Bockenem_ReflectionProbe");
            float s = ReadMapInfo().map_scale;
            go.transform.position = new Vector3(-1.5f * s, 3.2f, 1.5f * s);
            var rp = go.AddComponent<ReflectionProbe>();
            rp.mode = UnityEngine.Rendering.ReflectionProbeMode.Baked;
            rp.boxProjection = true;
            rp.size = new Vector3(34f * s, 14f, 38f * s);
            rp.resolution = 256;

            // Dedicated baked Reflection Probe for the Waldbad Freibad (chrome ladder, glossy slide, glass mosaic tiles!)
            var goPool = new GameObject("Bockenem_Freibad_ReflectionProbe");
            goPool.transform.position = new Vector3(-36.8f, 1.8f, 0.0f);
            var rpPool = goPool.AddComponent<ReflectionProbe>();
            rpPool.mode = UnityEngine.Rendering.ReflectionProbeMode.Baked;
            rpPool.boxProjection = true;
            rpPool.size = new Vector3(28f, 12f, 34f);
            rpPool.resolution = 256;
        }

        private static void SetupSkyboxAndVolume()
        {
            if (!File.Exists(SkyboxTexPath))
            {
                Debug.LogWarning($"[BockenemMapBuilder] Skybox texture not found at {SkyboxTexPath}");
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
                string skyMatPath = matDir + "/Mat_Bockenem_Skybox.mat";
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

                string profilePath = AssetRoot + "/Bockenem_HDRP_Profile.asset";
                AssetDatabase.DeleteAsset(profilePath);
                ScriptableObject profile = ScriptableObject.CreateInstance(profileType);
                AssetDatabase.CreateAsset(profile, profilePath);

                MethodInfo? addMethod = profileType.GetMethod("Add", new[] { typeof(Type), typeof(bool) });
                if (addMethod == null) throw new MissingMethodException("VolumeProfile.Add(Type, bool)");

                // Every override must be stored INSIDE the profile asset, otherwise it is lost on
                // scene reload and is missing from the exported AssetBundle (= empty profile in game).
                // Pass overrides=false so ONLY parameters explicitly configured via SetVolumeParam are overridden.
                object AddOverride(Type t)
                {
                    var comp = (ScriptableObject)addMethod.Invoke(profile, new object[] { t, false })!;
                    comp.hideFlags = HideFlags.HideInInspector | HideFlags.HideInHierarchy;
                    AssetDatabase.AddObjectToAsset(comp, profile);
                    return comp;
                }

                // VisualEnvironment -> sky type HDRI Sky (SkyType.HDRI = 1) + Dynamic sky ambient
                object visEnv = AddOverride(visEnvType);
                SetVolumeParam(visEnv, "skyType", 1);
                SetVolumeParam(visEnv, "skyAmbientMode", "Dynamic");

                // HDRISky -> 360 cubemap, EV 14.1 = ~20,000 lux upper hemisphere (measured from the PNG)
                object hdriSky = AddOverride(hdriSkyType);
                Cubemap? skyCube = AssetDatabase.LoadAssetAtPath<Cubemap>(SkyboxTexPath);
                if (skyCube != null) SetVolumeParam(hdriSky, "hdriSky", skyCube);
                else Debug.LogWarning("[BockenemMapBuilder] bockenem_skybox.png did not import as a Cubemap; HDRI Sky stays empty.");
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
                    SetVolumeParam(ic, "indirectDiffuseLightingMultiplier", 1.15f);
                    SetVolumeParam(ic, "reflectionLightingMultiplier", 1.0f);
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
                Debug.Log($"[BockenemMapBuilder] HDRP volume: HDRI sky EV {SkyExposureEV}, sun {SunLux} lux, auto exposure EV [{AutoExposureMinEV}..{AutoExposureMaxEV}] +{ExposureCompensation} (neutral tonemap), volume priority {VolumePriority}, sun {(SunFullyBaked ? "baked" : "mixed")}.");
            }
            catch (Exception ex)
            {
                Debug.LogWarning($"[BockenemMapBuilder] HDRP Volume setup skipped ({ex.Message}). You can assign bockenem_skybox.png manually to your HDRI Sky Volume.");
            }
        }

        private static void SetVolumeParam(object? component, string fieldName, object value)
        {
            if (component == null) return;
            FieldInfo? fi = component.GetType().GetField(fieldName, BindingFlags.Public | BindingFlags.Instance);
            object? param = fi?.GetValue(component);
            if (param == null)
            {
                Debug.LogWarning($"[BockenemMapBuilder] {component.GetType().Name}.{fieldName} not found.");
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
            Debug.LogWarning($"[BockenemMapBuilder] {t.Name}.{name} not found.");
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

        private static Material CreatePbrMaterial(string name, string texPrefix, Vector2 tiling, float metallic, float smoothness, Color? fallbackColor = null, bool clampWrap = false)
        {
            Material mat = CreateSimpleMaterial(name, fallbackColor ?? Color.white, metallic, smoothness);

            string albedoPath = $"{TexDir}/{texPrefix}_albedo.png";
            string normalPath = $"{TexDir}/{texPrefix}_normal.png";
            string maskPath = $"{TexDir}/{texPrefix}_hdrp_maskmap.png";

            ConfigureTextureImport(albedoPath, isNormal: false, isSrgb: true, clampWrap: clampWrap);
            ConfigureTextureImport(normalPath, isNormal: true, isSrgb: false, clampWrap: clampWrap);
            ConfigureTextureImport(maskPath, isNormal: false, isSrgb: false, clampWrap: clampWrap);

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
            MethodInfo? validate = hdMatType?.GetMethod("ValidateMaterial", BindingFlags.Public | BindingFlags.Static, null, new[] { typeof(Material) }, null);
            validate?.Invoke(null, new object[] { mat });
        }

        private static void ConfigureTextureImport(string assetPath, bool isNormal, bool isSrgb, bool clampWrap = false)
        {
            var ti = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (ti == null) return;
            ti.textureType = isNormal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            ti.sRGBTexture = isSrgb;
            ti.mipmapEnabled = true;
            ti.filterMode = FilterMode.Trilinear;
            ti.anisoLevel = 16;
            ti.wrapMode = clampWrap ? TextureWrapMode.Clamp : TextureWrapMode.Repeat;
            ti.maxTextureSize = 2048;
            ti.textureCompression = TextureImporterCompression.CompressedHQ;
            ti.SaveAndReimport();
        }

        private static void PlaceLuuke42GraffitiDecal(Vector3 pos, Quaternion rot, float width, float height, float alpha, string matName = "Mat_Luuke42_GraffitiDecal", string objName = "Luuke42_GraffitiDecal")
        {
            string texPath = $"{TexDir}/luuke42_graffiti.png";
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

            Material mat = CreateSimpleMaterial(matName, new Color(1f, 1f, 1f, alpha), 0.0f, 0.14f);
            if (mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", tex);
            if (mat.HasProperty("_BaseMap")) mat.SetTexture("_BaseMap", tex);
            if (mat.HasProperty("_MainTex")) mat.SetTexture("_MainTex", tex);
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
            quad.name = objName;
            UnityEngine.Object.DestroyImmediate(quad.GetComponent<Collider>());
            quad.transform.position = pos;
            quad.transform.rotation = rot;
            quad.transform.localScale = new Vector3(width, height, 1f);
            var mr = quad.GetComponent<MeshRenderer>();
            mr.sharedMaterial = mat;
            mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
        }
    }
}
