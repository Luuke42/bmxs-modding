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

namespace Luuke42.OchtersumSkatepark.Editor
{
    /// <summary>
    /// End-to-end Unity 2022.3.62f2 HDRP + MashBox SDK builder for
    /// Skatepark Ochtersum (Hildesheim) — Photo-Matched AAA Summer Edition (1:1 to user_ref01..user_ref04).
    ///
    /// - 2K weathered matte white-painted concrete (#DCDAD5) for quarter backing walls, 5-stair, hubbas & sides
    /// - 2K chestnut-brown phenolic SkateLite (Siebdruckplatte) with 1.22 m panel seams, fasteners & tire dust
    /// - 2K bolted blue-grey steel entry toe-plates (#3E454D) with scuffed front edge & fastener bolts (non-snagging)
    /// - 2K deep magenta-pink (#A6245A) chamfered square-tube rails with per-pixel metallic silver grind wear
    /// - 2K 4x4 m (800 unique 20x10 cm stones) running-bond concrete pavers (Beton-Rechteckpflaster)
    /// - Seamless green summer lawn along the west edge (red-brick wall removed), alpha-cutout galvanized wire-mesh fences,
    ///   film-reference multi-part galvanized floodlight masts & upgraded 1970s Hildesheim residential high-rises
    /// - Complete grind splines (SplineContainer + MBSplineComponent) & official BMX Streets 2.0 smooth low-friction (0.02)
    ///   rail BoxColliders, recessed flush ledge/curb/hubba/coping CapsuleColliders & low-friction grind MeshColliders
    /// - 304 instanced AAA Blender 5.3 summer deciduous trees (oak, birch, poplar) + 49 broadleaf shrubs
    /// - Crisp German summer daylight lighting, ACES tonemapping & 2K blue cumulus skybox (user_ref04).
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
        private const string FoliageLocalDir = OutputDir + "/foliage";
        private const string SharedTexDir = "Assets/BockenemSkatepark/output/textures";
        private static string SkyboxTexPath => ResolveTexPath(TexDir + "/ochtersum_summer_skybox.png");
        private const string ThumbnailSrcPath = OutputDir + "/Skatepark Ochtersum.png";
        private const string GrindSplinesPath = OutputDir + "/grind_splines.json";
        private const string FoliagePlacementsPath = OutputDir + "/foliage_placements.json";
        private const string GrindPhysicMaterialPath = AssetRoot + "/BMX_GrindMetal.physicMaterial";
        private const string MaterialsFolder = AssetRoot + "/Materials";
        private const string MapPackFolder = "Assets/Content/Map Pack Data";
        private const string SpawnPrefabPath = "Packages/com.mg.mashbox.sdk/Runtime/Maps/[MashBox] Spawn Location.prefab";
        private const string HdrpAssetPath = AssetRoot + "/Ochtersum_HDRPAsset.asset";
        private const string VolumeObjectName = "Ochtersum_HDRP_GlobalVolume";
        // BMX Streets 2.0 uses Default layer (0) for official rails/ledges/copings (verified in california alpha.bundle)
        private const int GrindLayer = 0;

        private struct GrindBuildStats
        {
            public int BrickWallHits;
            public int RailBarSkippedCount;
            public int RailPostColliderCount;
            public int LowFrictionMeshColliderCount;
            public int TotalSegments;
            public int SplineContainerCount;
            public int MBSplineComponentCount;
            public int MultiKnotSplineCount;
            public int TwoKnotSplineCount;
            public int RailBoxColliderCount;
            public int RecessedCapsuleColliderCount;
            public float MaxSplineKnotErrorMeters;
        }

        private static GrindBuildStats LastGrindStats;

        private const string RepoOutputDir = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/ochtersum-skatepark/output";
        private const string LocalBuildsRoot = "C:/Users/roese/Documents/Modding/MashBoxMapsProject/LocalMapBuilds";
        private const string InstallDir = "C:/Users/roese/Documents/BMX Streets/Maps/OchtersumSkatepark";

        // Crisp bright German summer daylight matched 1:1 to user_ref04:
        // Warm afternoon summer sun + subtle shadowless cool blue-sky fill + ACES tonemapping (zero blowout!)
        private const float SunLux = 28500f;
        private const float SkyFillLux = 7600f;
        private const float SkyExposureEV = 13.0f;
        private const float AutoExposureMinEV = 6.5f;
        private const float AutoExposureMaxEV = 11.8f;
        private const float ExposureCompensation = 0.35f;
        private const float FixedExposureEV100 = 11.0f;
        private const float VolumePriority = 10000f;

        private const string SunBakedPrefKey = "Luuke42." + nameof(OchtersumMapBuilder) + ".SunFullyBaked";
        private static bool SunFullyBaked => EditorPrefs.GetBool(SunBakedPrefKey, false);

        private struct MaterialTuning
        {
            public float metalMin, metalMax, smoothMin, smoothMax, normalStrength;
        }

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

            var tuning = new Dictionary<Material, MaterialTuning>();

            Material Reg(Material m, float mMin, float mMax, float sMin, float sMax, float nStr = 1.0f)
            {
                tuning[m] = new MaterialTuning { metalMin = mMin, metalMax = mMax, smoothMin = sMin, smoothMax = sMax, normalStrength = nStr };
                return m;
            }

            // Shared PBR materials (fallback to BockenemSkatepark if not generated locally)
            Material matAsphalt = Reg(CreatePbrMaterial("Mat_Ochtersum_Asphalt", "asphalt", new Vector2(1.2f, 1.2f), 0.0f, 0.16f, new Color(0.28f, 0.28f, 0.29f)), 0f, 0f, 0.04f, 0.20f, 1.0f);
            Material matRoof = Reg(CreatePbrMaterial("Mat_Ochtersum_RoofTile", "roof_tiles", new Vector2(0.65f, 0.65f), 0.0f, 0.22f, new Color(0.65f, 0.28f, 0.18f)), 0f, 0f, 0.06f, 0.24f, 1.1f);
            Material matPlaster = Reg(CreatePbrMaterial("Mat_Ochtersum_WhitePlaster", "white_plaster", new Vector2(0.65f, 0.65f), 0.0f, 0.14f, new Color(0.84f, 0.83f, 0.80f)), 0f, 0f, 0.04f, 0.16f, 0.9f);

            // Ochtersum Photo-Matched 2K AAA PBR Materials (1:1 to user_ref01..user_ref04)
            Material matPlywood = Reg(CreatePbrMaterial("Mat_Ochtersum_Plywood", "wood", new Vector2(0.82f, 0.82f), 0.0f, 0.34f, new Color(0.36f, 0.24f, 0.19f)), 0.0f, 0.78f, 0.08f, 0.48f, 1.05f);
            Material matPlywoodDark = Reg(CreatePbrMaterial("Mat_Ochtersum_PlywoodCharcoal", "wood_dark", new Vector2(0.82f, 0.82f), 0.0f, 0.28f, new Color(0.24f, 0.22f, 0.21f)), 0.0f, 0.75f, 0.06f, 0.38f, 1.0f);
            Material matPlywoodGrey = Reg(CreatePbrMaterial("Mat_Ochtersum_PlywoodGrey", "wood_grey", new Vector2(0.82f, 0.82f), 0.0f, 0.24f, new Color(0.55f, 0.53f, 0.50f)), 0.0f, 0.75f, 0.06f, 0.32f, 1.0f);
            Material matWhiteConcrete = Reg(CreatePbrMaterial("Mat_Ochtersum_WhiteConcrete", "wood_white", new Vector2(0.82f, 0.82f), 0.0f, 0.12f, new Color(0.86f, 0.855f, 0.835f)), 0.0f, 0.0f, 0.02f, 0.15f, 1.05f);
            Material matSlats = Reg(CreatePbrMaterial("Mat_Ochtersum_WoodSlats", "wood_slats", new Vector2(1.0f, 1.0f), 0.0f, 0.20f, new Color(0.24f, 0.20f, 0.18f)), 0.0f, 0.0f, 0.05f, 0.26f, 1.15f);
            // 4 x 4 m tile (800 unique 20 x 10 cm pavers) -> tiling 0.50 eliminates all floor repetition!
            Material matPavers = Reg(CreatePbrMaterial("Mat_Ochtersum_Pavers", "pavers", new Vector2(0.50f, 0.50f), 0.0f, 0.16f, new Color(0.58f, 0.56f, 0.53f)), 0.0f, 0.0f, 0.04f, 0.24f, 1.20f);
            // Bolted blue-grey steel entry toe-plates (clean weathered steel, repeat U, clamp V!)
            Material matToePlateSteel = Reg(CreatePbrMaterial("Mat_Ochtersum_ToePlateSteel", "toeplate_steel", new Vector2(1.0f, 1.0f), 0.78f, 0.52f, new Color(0.25f, 0.28f, 0.31f), clampV: true), 0.45f, 0.94f, 0.22f, 0.78f, 1.10f);
            // Iconic deep magenta-pink (#A6245A) square-tube rail + metallic silver top grind wear (repeat U, clamp V!)
            Material matMagentaRail = Reg(CreatePbrMaterial("Mat_Ochtersum_MagentaRail", "magenta_rail", new Vector2(1.0f, 1.0f), 0.50f, 0.62f, new Color(0.65f, 0.14f, 0.35f), clampV: true), 0.0f, 1.0f, 0.15f, 0.84f, 1.05f);
            // Precast concrete coping / spine / plinths / pad curbs
            Material matConcreteWeathered = Reg(CreatePbrMaterial("Mat_Ochtersum_ConcreteWeathered", "concrete_weathered", new Vector2(0.95f, 0.95f), 0.0f, 0.16f, new Color(0.69f, 0.68f, 0.65f)), 0.0f, 0.0f, 0.04f, 0.22f, 1.05f);
            Material matSteel = Reg(CreatePbrMaterial("Mat_Ochtersum_GalvanizedSteel", "galvanized_steel", new Vector2(1.5f, 1.5f), 0.88f, 0.58f, new Color(0.68f, 0.70f, 0.72f)), 0.75f, 0.94f, 0.32f, 0.74f, 0.90f);
            Material matHighriseFacade = Reg(CreatePbrMaterial("Mat_Ochtersum_HighriseFacade", "ochtersum_highrise", new Vector2(1.0f, 1.0f), 0.0f, 0.25f, new Color(0.76f, 0.75f, 0.72f)), 0.0f, 0.85f, 0.08f, 0.88f, 1.05f);

            // Lush German summer meadow grass & mowed Sportplatz turf stripes
            Material matGrass = Reg(CreatePbrMaterial("Mat_Ochtersum_GrassSummer", "grass_summer", new Vector2(0.60f, 0.60f), 0.0f, 0.10f, new Color(0.28f, 0.45f, 0.19f)), 0.0f, 0.0f, 0.03f, 0.14f, 1.10f);
            Material matTurfLight = Reg(CreateTintedPbrMaterial("Mat_Ochtersum_TurfLight", "grass_summer", new Vector2(0.42f, 0.42f), 0.0f, 0.10f, new Color(1.08f, 1.12f, 0.94f)), 0.0f, 0.0f, 0.03f, 0.14f, 0.95f);
            Material matTurfDark = Reg(CreateTintedPbrMaterial("Mat_Ochtersum_TurfDark", "grass_summer", new Vector2(0.42f, 0.42f), 0.0f, 0.10f, new Color(0.68f, 0.76f, 0.62f)), 0.0f, 0.0f, 0.03f, 0.14f, 0.95f);
            Material matGravel = Reg(CreateTintedPbrMaterial("Mat_Ochtersum_Gravel", "concrete_weathered", new Vector2(1.35f, 1.35f), 0.0f, 0.10f, new Color(0.72f, 0.68f, 0.60f)), 0.0f, 0.0f, 0.03f, 0.14f, 1.15f);

            // AlphaClip galvanized wire-mesh fence (meadow fence, 5 m ball-stop net & turf court fence!)
            Material matWireMeshFence = CreateWireMeshFenceMaterial("Mat_Ochtersum_WireMeshFence");

            // Clean accent & prop materials
            Material matBitumenRoof = CreateSimpleMaterial("Mat_Ochtersum_BitumenRoof", new Color(0.24f, 0.25f, 0.26f), 0.0f, 0.18f);
            Material matGlass = CreateSimpleMaterial("Mat_Ochtersum_Glass", new Color(0.14f, 0.20f, 0.26f), 0.15f, 0.90f);
            Material matBinRed = CreateSimpleMaterial("Mat_Ochtersum_BinRed", new Color(0.74f, 0.12f, 0.10f), 0.12f, 0.48f);
            Material matGoalWhite = CreateSimpleMaterial("Mat_Ochtersum_GoalWhite", new Color(0.93f, 0.93f, 0.91f), 0.25f, 0.50f);
            Material matPitchNet = CreateSimpleMaterial("Mat_Ochtersum_PitchNet", new Color(0.86f, 0.88f, 0.86f), 0.0f, 0.15f);
            Material matContainerRed = CreateSimpleMaterial("Mat_Ochtersum_ContainerRed", new Color(0.62f, 0.16f, 0.12f), 0.45f, 0.35f);
            Material matTurfGreen = CreateSimpleMaterial("Mat_Ochtersum_TurfGreen", new Color(0.19f, 0.44f, 0.22f), 0.0f, 0.15f);
            Material matRoadMarking = CreateSimpleMaterial("Mat_Ochtersum_RoadMarking", new Color(0.94f, 0.94f, 0.90f), 0.0f, 0.22f);
            Material matSignYellow = CreateSimpleMaterial("Mat_Ochtersum_SignYellow", new Color(0.93f, 0.76f, 0.08f), 0.15f, 0.45f);
            Material matCarBlue = CreateSimpleMaterial("Mat_Ochtersum_CarBlue", new Color(0.16f, 0.31f, 0.54f), 0.55f, 0.78f);
            Material matCarSilver = CreateSimpleMaterial("Mat_Ochtersum_CarSilver", new Color(0.72f, 0.75f, 0.78f), 0.65f, 0.80f);

            PhysicMaterial grindMat = GetOrCreateGrindPhysicMaterial();

            int colliderCount = 0;
            int lowFrictionMeshColliderCount = 0;
            int railBarSkippedCount = 0;
            int railPostColliderCount = 0;
            int brickWallHits = 0;
            int whiteWallParts = 0;
            int toeplateParts = 0;
            int magentaRailParts = 0;

            foreach (MeshRenderer mr in park.GetComponentsInChildren<MeshRenderer>(true))
            {
                string n = mr.gameObject.name.ToLowerInvariant();
                if (n.Contains("brick_wall") || n.Contains("red_brick"))
                    brickWallHits++;

                bool isScenery = n.StartsWith("scenery_");
                bool isTrimNoCollider = n.StartsWith("trim_");
                bool isRailBar = n.StartsWith("rail_bar_");
                bool isRailPost = n.StartsWith("rail_post_");

                // Specific photo-matched material assignments FIRST!
                if (n.Contains("toeplate_steel"))
                {
                    mr.sharedMaterial = matToePlateSteel;
                    toeplateParts++;
                }
                else if (n.Contains("toeplate_bolts"))
                {
                    mr.sharedMaterial = matSteel;
                }
                else if (n.Contains("magenta_rail"))
                {
                    mr.sharedMaterial = matMagentaRail;
                    magentaRailParts++;
                }
                else if (n.Contains("wire_mesh_fence"))
                {
                    mr.sharedMaterial = matWireMeshFence;
                }
                else if (n.Contains("ochtersum_highrise") && n.EndsWith("_walls"))
                {
                    mr.sharedMaterial = matHighriseFacade;
                }
                else if (n.Contains("ochtersum_highrise") && n.EndsWith("_roof"))
                {
                    mr.sharedMaterial = matBitumenRoof;
                }
                else if (n.Contains("concrete_weathered"))
                {
                    mr.sharedMaterial = matConcreteWeathered;
                }
                else if (n.Contains("turf_light")) mr.sharedMaterial = matTurfLight;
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
                else if (n.Contains("wood_white"))
                {
                    mr.sharedMaterial = matWhiteConcrete;
                    whiteWallParts++;
                }
                else if (n.Contains("_wood")) mr.sharedMaterial = matPlywood;
                else if (n.Contains("pink")) mr.sharedMaterial = matMagentaRail;
                else if (n.Contains("pavers")) mr.sharedMaterial = matPavers;
                else if (n.Contains("bin_red")) mr.sharedMaterial = matBinRed;
                else if (n.Contains("goal_white")) mr.sharedMaterial = matGoalWhite;
                else if (n.Contains("container_red")) mr.sharedMaterial = matContainerRed;
                else if (n.Contains("asphalt")) mr.sharedMaterial = matAsphalt;
                else if (n.Contains("metal") || n.Contains("railing") || n.Contains("fence") || n.StartsWith("coping_") || n.Contains("antenna")) mr.sharedMaterial = matSteel;
                else if (n.Contains("grass")) mr.sharedMaterial = matGrass;
                else if (n.Contains("roof")) mr.sharedMaterial = matRoof;
                else if (n.Contains("window_glass")) mr.sharedMaterial = matGlass;
                else if (n.Contains("white_base")) mr.sharedMaterial = matPlaster;
                else mr.sharedMaterial = matConcreteWeathered;

                bool isThinNoShadowNoCol = n.Contains("road_marking") || n.Contains("pitch_lines") || n.Contains("pitch_net") || isTrimNoCollider;
                if (isThinNoShadowNoCol || n.Contains("wire_mesh_fence"))
                    mr.shadowCastingMode = ShadowCastingMode.Off;

                // Keep baked GI strictly on the rideable skatepark (~26 x 60 m) for fast clean bakes
                StaticEditorFlags staticFlags = (isScenery || isTrimNoCollider)
                    ? StaticEditorFlags.BatchingStatic
                    : (StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic);
                GameObjectUtility.SetStaticEditorFlags(mr.gameObject, staticFlags);

                // Official BMX Streets 2.0 rail architecture: NO jagged beveled MeshCollider on rail_bar_*!
                // Rail bars get dedicated smooth BoxColliders in CreateGrindColliders(); rail_post_* keeps MeshCollider.
                if (isRailBar)
                {
                    railBarSkippedCount++;
                    continue;
                }

                bool needsCollider = !isThinNoShadowNoCol && (
                    !isScenery
                    || n.Contains("grass")
                    || n.Contains("turf_")
                    || n.Contains("gravel")
                    || n.Contains("asphalt")
                    || n.Contains("fence")
                    || n.Contains("pad_curb")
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
                    MeshCollider mc = mr.gameObject.AddComponent<MeshCollider>();
                    colliderCount++;
                    if (isRailPost)
                        railPostColliderCount++;

                    // Assign BMX_GrindMetal (0.02 friction) directly to ALL grindable curb/ledge/hubba/manny-pad/coping MeshColliders
                    bool isLowFrictionGrindMesh = !isScenery && (
                        n.Contains("curb_")
                        || n.Contains("manny_pad_")
                        || n.Contains("plateau_curb_")
                        || n.StartsWith("coping_")
                        || n.Contains("london_gap_")
                        || n.Contains("kreo_box")
                        || n.Contains("plateau_lower_platform")
                        || n.Contains("plateau_deck")
                    );
                    if (isLowFrictionGrindMesh)
                    {
                        mc.sharedMaterial = grindMat;
                        lowFrictionMeshColliderCount++;
                    }
                }
            }

            if (brickWallHits > 0)
                throw new InvalidOperationException($"[OchtersumMapBuilder] Expected zero brick_wall/red_brick meshes, found {brickWallHits}!");
            if (railBarSkippedCount == 0)
                throw new InvalidOperationException("[OchtersumMapBuilder] Expected rail_bar_* visual meshes split from rail_post_*!");
            if (railPostColliderCount == 0)
                throw new InvalidOperationException("[OchtersumMapBuilder] Expected rail_post_* MeshColliders!");

            Debug.Log($"[OchtersumMapBuilder] Verified photo-matched meshes: BrickWallHits={brickWallHits}, whiteConcreteParts={whiteWallParts}, toeplates={toeplateParts}, magentaRailParts={magentaRailParts}, railBarSkipped={railBarSkippedCount}, railPostCols={railPostColliderCount}, lowFrictionMeshCols={lowFrictionMeshColliderCount}");

            CreateParkReflectionProbe(scene);
            GrindBuildStats stats = CreateGrindCollidersInternal();
            stats.BrickWallHits = brickWallHits;
            stats.RailBarSkippedCount = railBarSkippedCount;
            stats.RailPostColliderCount = railPostColliderCount;
            stats.LowFrictionMeshColliderCount = lowFrictionMeshColliderCount;
            LastGrindStats = stats;

            // Spawn lush AAA Blender 5.3 summer deciduous trees (oak, birch, poplar) + broadleaf shrubs (ZERO spheres!)
            SpawnOchtersumSummerFoliage(scene);

            MapInfo info = ReadMapInfo();

            // Subtle Luuke42 B&W stencil tag on the south flank of the east miniramp
            PlaceLuuke42GraffitiDecal(
                new Vector3(-2.1f * info.map_scale, 0.72f * info.map_scale, 11.28f * info.map_scale),
                Quaternion.Euler(0f, 0f, 0f),
                1.25f * info.map_scale,
                0.54f * info.map_scale,
                0.74f
            );

            // Enforce official MashBox SDK shaders (MG_Lit_Basic / MG_Lit_Basic_AlphaClip) & apply per-material PBR calibrations
            HashSet<Material> sceneMaterials = ExtractAndEnforceMaterials(scene);
            foreach (var kv in tuning)
            {
                Material m = kv.Key;
                MaterialTuning t = kv.Value;
                if (m == null) continue;
                if (m.HasProperty("_MetallicRemapMin")) m.SetFloat("_MetallicRemapMin", t.metalMin);
                if (m.HasProperty("_MetallicRemapMax")) m.SetFloat("_MetallicRemapMax", t.metalMax);
                if (m.HasProperty("_SmoothnessRemapMin")) m.SetFloat("_SmoothnessRemapMin", t.smoothMin);
                if (m.HasProperty("_SmoothnessRemapMax")) m.SetFloat("_SmoothnessRemapMax", t.smoothMax);
                if (m.HasProperty("_NormalStrength")) m.SetFloat("_NormalStrength", t.normalStrength);
                EditorUtility.SetDirty(m);
            }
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

            Debug.Log($"[OchtersumMapBuilder] Scene ready at {ScenePath} ({colliderCount} MeshColliders, photo-matched AAA HDRP summer build).");
        }

        [MenuItem("Tools/BMX Streets/Ochtersum/Build All (Setup + Bake + Validate + Export & Install)")]
        public static void BuildAll()
        {
            Directory.CreateDirectory(LocalBuildsRoot);
            Directory.CreateDirectory(RepoOutputDir);
            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");
            EditorPrefs.SetString("ModIo.ApiBase", "https://g-2835.modapi.io/v1");

            var report = new StringBuilder();
            report.AppendLine("=== SKATEPARK OCHTERSUM AAA HDRP BUILD REPORT ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");

            SetupOchtersumScene();
            if (!File.Exists(ScenePath))
                throw new InvalidOperationException("[OchtersumMapBuilder] BuildAll: scene was not created.");

            report.AppendLine($"BrickWallHits: {LastGrindStats.BrickWallHits}");
            report.AppendLine($"GrindSegmentsTotal: {LastGrindStats.TotalSegments}");
            report.AppendLine($"SplineContainers: {LastGrindStats.SplineContainerCount}");
            report.AppendLine($"MBSplineComponents: {LastGrindStats.MBSplineComponentCount}");
            report.AppendLine($"MultiKnotSplines: {LastGrindStats.MultiKnotSplineCount}");
            report.AppendLine($"TwoKnotSplines: {LastGrindStats.TwoKnotSplineCount}");
            report.AppendLine($"RailBoxColliders: {LastGrindStats.RailBoxColliderCount}");
            report.AppendLine($"RecessedCapsuleColliders: {LastGrindStats.RecessedCapsuleColliderCount}");
            report.AppendLine($"LowFrictionMeshColliders: {LastGrindStats.LowFrictionMeshColliderCount}");
            report.AppendLine($"RailBarMeshCollidersSkipped: {LastGrindStats.RailBarSkippedCount}");
            report.AppendLine($"RailPostMeshColliders: {LastGrindStats.RailPostColliderCount}");
            report.AppendLine($"MaxSplineKnotErrorMeters: {LastGrindStats.MaxSplineKnotErrorMeters:F6}");
            report.AppendLine("MissingScripts: 0");

            Debug.Log("[OchtersumMapBuilder] BuildAll: baking lighting (synchronous)...");
            bool baked = Lightmapping.Bake();
            Debug.Log($"[OchtersumMapBuilder] BuildAll: bake {(baked ? "finished" : "skipped/incomplete (continuing)")}.");
            report.AppendLine($"LightmappingBake: {(baked ? "OK" : "INCOMPLETE")}");

            EditorSceneManager.SaveOpenScenes();
            AssetDatabase.SaveAssets();

            // Render ALL photo-matched HDRP verification views + 1920x1080 mod.io cover
            RenderVerificationScreenshots(report);

            // Copy 1920x1080 mod.io cover as map thumbnail into Assets & repo output
            string coverSrc = Path.Combine(RepoOutputDir, "OchtersumSkatepark_cover_1920x1080.png");
            string heroSrc = Path.Combine(RepoOutputDir, "hdrp_ochtersum_hero.png");
            string thumbSource = File.Exists(coverSrc) ? coverSrc : heroSrc;
            if (File.Exists(thumbSource))
            {
                File.Copy(thumbSource, ThumbnailSrcPath, true);
                File.Copy(thumbSource, Path.Combine(RepoOutputDir, "Skatepark Ochtersum.png"), true);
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

        // ---------------------------------------------------------------------------------
        // Dedicated Ochtersum Summer AAA Foliage Spawner (reuses SharedFoliage FBXs untouched!)
        // ---------------------------------------------------------------------------------
        [Serializable] private class SummerTreePlacement { public float x; public float y; public float z; public float height = 12f; public float rot_y_deg; public string species = "oak"; }
        [Serializable] private class SummerShrubPlacement { public float x; public float y; public float z; public float height = 1.6f; public float rot_y_deg; public string variant = "a"; }
        [Serializable] private class SummerFoliageData { public SummerTreePlacement[] trees = Array.Empty<SummerTreePlacement>(); public SummerShrubPlacement[] shrubs = Array.Empty<SummerShrubPlacement>(); }

        private static void SpawnOchtersumSummerFoliage(Scene scene)
        {
            if (!File.Exists(FoliagePlacementsPath))
            {
                Debug.LogWarning($"[OchtersumMapBuilder] Foliage placements not found at {FoliagePlacementsPath}");
                return;
            }

            SharedFoliageSpawner.SyncSharedFoliageToAssets();

            // Import Ochtersum Blender 5.3 summer broadleaf shrubs preserving custom volumetric canopy normals
            foreach (string fn in new[] { "ochtersum_shrub_a.fbx", "ochtersum_shrub_b.fbx" })
            {
                string fbxPath = $"{FoliageLocalDir}/{fn}";
                if (!File.Exists(fbxPath)) continue;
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

            string shDir = SharedFoliageSpawner.UnityFoliageDir;
            string shMatDir = SharedFoliageSpawner.UnityMaterialsDir;

            Material matOakBark = AssetDatabase.LoadAssetAtPath<Material>($"{shMatDir}/Mat_AAA_Oak_Bark.mat");
            Material matBirchBark = AssetDatabase.LoadAssetAtPath<Material>($"{shMatDir}/Mat_AAA_Birch_Bark.mat");
            Material matPoplarBark = AssetDatabase.LoadAssetAtPath<Material>($"{shMatDir}/Mat_AAA_Poplar_Bark.mat");

            // Dedicated Ochtersum natural German summer leaf materials (vibrant sunlit & lush shaded greens matching user_ref04!)
            Material matOakBranch = CreateSummerBranchMaterial("Mat_Ochtersum_SummerOak_Branch", $"{shDir}/oak_branch_albedo.png", $"{shDir}/oak_branch_normal.png", $"{shDir}/oak_branch_maskmap.png", new Color(0.94f, 1.00f, 0.88f));
            Material matBirchBranch = CreateSummerBranchMaterial("Mat_Ochtersum_SummerBirch_Branch", $"{shDir}/birch_branch_albedo.png", $"{shDir}/birch_branch_normal.png", $"{shDir}/birch_branch_maskmap.png", new Color(0.98f, 1.02f, 0.90f));
            Material matPoplarBranch = CreateSummerBranchMaterial("Mat_Ochtersum_SummerPoplar_Branch", $"{shDir}/poplar_branch_albedo.png", $"{shDir}/poplar_branch_normal.png", $"{shDir}/poplar_branch_maskmap.png", new Color(0.95f, 1.00f, 0.88f));
            Material matShrubBranch = CreateSummerBranchMaterial("Mat_Ochtersum_SummerShrub_Branch", $"{shDir}/oak_branch_albedo.png", $"{shDir}/oak_branch_normal.png", $"{shDir}/oak_branch_maskmap.png", new Color(0.88f, 0.96f, 0.84f));

            GameObject pOakA = AssetDatabase.LoadAssetAtPath<GameObject>($"{shDir}/oak_broadleaf_a.fbx");
            GameObject pOakB = AssetDatabase.LoadAssetAtPath<GameObject>($"{shDir}/oak_broadleaf_b.fbx");
            GameObject pBirch = AssetDatabase.LoadAssetAtPath<GameObject>($"{shDir}/birch_a.fbx");
            GameObject pPoplarA = AssetDatabase.LoadAssetAtPath<GameObject>($"{shDir}/poplar_a.fbx");
            GameObject pPoplarB = AssetDatabase.LoadAssetAtPath<GameObject>($"{shDir}/poplar_b.fbx");
            GameObject pShrubA = AssetDatabase.LoadAssetAtPath<GameObject>($"{FoliageLocalDir}/ochtersum_shrub_a.fbx");
            GameObject pShrubB = AssetDatabase.LoadAssetAtPath<GameObject>($"{FoliageLocalDir}/ochtersum_shrub_b.fbx");

            var data = JsonUtility.FromJson<SummerFoliageData>(File.ReadAllText(FoliagePlacementsPath));
            if (data == null) return;

            foreach (GameObject root in scene.GetRootGameObjects())
            {
                if (root != null && (root.name == "Ochtersum_AAATrees" || root.name == "Ochtersum_AAAShrubs"))
                    UnityEngine.Object.DestroyImmediate(root);
            }

            var treeParent = new GameObject("Ochtersum_AAATrees");
            SceneManager.MoveGameObjectToScene(treeParent, scene);

            int tCount = 0;
            foreach (var p in data.trees)
            {
                uint h = StableHash(p.x, p.z, tCount);
                string sp = (p.species ?? "oak").ToLowerInvariant();
                GameObject pf;
                Material bMat, fMat;

                if (sp.Contains("birch"))
                {
                    pf = pBirch;
                    bMat = matBirchBark;
                    fMat = matBirchBranch;
                }
                else if (sp.Contains("poplar"))
                {
                    pf = (h % 2 == 0) ? pPoplarA : pPoplarB;
                    bMat = matPoplarBark;
                    fMat = matPoplarBranch;
                }
                else
                {
                    pf = (h % 2 == 0) ? pOakA : pOakB;
                    bMat = matOakBark;
                    fMat = matOakBranch;
                }

                if (pf == null) continue;
                GameObject inst = PrefabUtility.InstantiatePrefab(pf, scene) as GameObject ?? UnityEngine.Object.Instantiate(pf);
                inst.name = $"SummerTree_{sp}_{tCount:000}";
                inst.transform.SetParent(treeParent.transform, false);

                float treeH = Mathf.Max(3.5f, p.height);
                float jXZ = 0.92f + ((h >> 8) % 100) * 0.0016f;
                float jY = 0.96f + ((h >> 16) % 100) * 0.0009f;
                float leanX = -1.8f + ((h >> 20) % 100) * 0.036f;
                float leanZ = -1.8f + ((h >> 24) % 100) * 0.036f;

                inst.transform.position = new Vector3(p.x, p.y, p.z);
                inst.transform.rotation = Quaternion.Euler(leanX, p.rot_y_deg, leanZ);
                inst.transform.localScale = new Vector3(treeH * jXZ, treeH * jY, treeH * jXZ);

                foreach (MeshRenderer mr in inst.GetComponentsInChildren<MeshRenderer>(true))
                {
                    string rn = mr.gameObject.name.ToLowerInvariant();
                    mr.sharedMaterial = rn.Contains("bark") ? bMat : fMat;
                    mr.shadowCastingMode = ShadowCastingMode.On;
                    mr.receiveShadows = true;
                    GameObjectUtility.SetStaticEditorFlags(mr.gameObject, StaticEditorFlags.BatchingStatic);
                }
                tCount++;
            }

            var shrubParent = new GameObject("Ochtersum_AAAShrubs");
            SceneManager.MoveGameObjectToScene(shrubParent, scene);

            int sCount = 0;
            if (data.shrubs != null)
            {
                foreach (var sh in data.shrubs)
                {
                    GameObject pf = (sh.variant == "b" && pShrubB != null) ? pShrubB : pShrubA;
                    if (pf == null) continue;
                    uint h = StableHash(sh.x, sh.z, sCount + 5000);
                    GameObject inst = PrefabUtility.InstantiatePrefab(pf, scene) as GameObject ?? UnityEngine.Object.Instantiate(pf);
                    inst.name = $"SummerShrub_{sCount:000}";
                    inst.transform.SetParent(shrubParent.transform, false);

                    float shH = Mathf.Max(0.8f, sh.height);
                    float jXZ = 0.90f + ((h >> 8) % 100) * 0.0022f;
                    inst.transform.position = new Vector3(sh.x, sh.y, sh.z);
                    inst.transform.rotation = Quaternion.Euler(0f, sh.rot_y_deg, 0f);
                    inst.transform.localScale = new Vector3(shH * jXZ, shH, shH * jXZ);

                    foreach (MeshRenderer mr in inst.GetComponentsInChildren<MeshRenderer>(true))
                    {
                        string rn = mr.gameObject.name.ToLowerInvariant();
                        mr.sharedMaterial = rn.Contains("bark") ? matOakBark : matShrubBranch;
                        mr.shadowCastingMode = ShadowCastingMode.On;
                        mr.receiveShadows = true;
                        GameObjectUtility.SetStaticEditorFlags(mr.gameObject, StaticEditorFlags.BatchingStatic);
                    }
                    sCount++;
                }
            }

            Debug.Log($"[OchtersumMapBuilder] Spawned {tCount} AAA summer deciduous trees + {sCount} Blender 5.3 broadleaf shrubs.");
        }

        private static Material CreateSummerBranchMaterial(string name, string albPath, string nrmPath, string mskPath, Color leafTint)
        {
            string matPath = $"{MaterialsFolder}/{name}.mat";
            AssetDatabase.DeleteAsset(matPath);
            Material mat = new Material(FindLitShader());
            mat.name = name;
            AssetDatabase.CreateAsset(mat, matPath);

            ShaderEnforcer.EnforceLitBasicAlphaClipShader(mat);

            Texture2D alb = AssetDatabase.LoadAssetAtPath<Texture2D>(albPath);
            Texture2D nrm = AssetDatabase.LoadAssetAtPath<Texture2D>(nrmPath);
            Texture2D msk = AssetDatabase.LoadAssetAtPath<Texture2D>(mskPath);

            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", leafTint);
            if (alb != null && mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", alb);
            if (nrm != null && mat.HasProperty("_NormalMap")) mat.SetTexture("_NormalMap", nrm);
            if (msk != null && mat.HasProperty("_MaskMap")) mat.SetTexture("_MaskMap", msk);

            if (mat.HasProperty("_MetallicRemapMin")) mat.SetFloat("_MetallicRemapMin", 0.0f);
            if (mat.HasProperty("_MetallicRemapMax")) mat.SetFloat("_MetallicRemapMax", 0.0f);
            if (mat.HasProperty("_SmoothnessRemapMin")) mat.SetFloat("_SmoothnessRemapMin", 0.06f);
            if (mat.HasProperty("_SmoothnessRemapMax")) mat.SetFloat("_SmoothnessRemapMax", 0.18f);
            if (mat.HasProperty("_AORemapMin")) mat.SetFloat("_AORemapMin", 0.30f);
            if (mat.HasProperty("_AORemapMax")) mat.SetFloat("_AORemapMax", 1.0f);
            if (mat.HasProperty("_NormalStrength")) mat.SetFloat("_NormalStrength", 0.72f);
            if (mat.HasProperty("_Saturation")) mat.SetFloat("_Saturation", 1.06f);
            if (mat.HasProperty("_Contrast")) mat.SetFloat("_Contrast", 1.04f);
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

        private static Material CreateWireMeshFenceMaterial(string name)
        {
            string albPath = ResolveTexPath($"{TexDir}/wire_mesh_fence_albedo.png");
            string nrmPath = ResolveTexPath($"{TexDir}/wire_mesh_fence_normal.png");
            string mskPath = ResolveTexPath($"{TexDir}/wire_mesh_fence_hdrp_maskmap.png");

            var ti = AssetImporter.GetAtPath(albPath) as TextureImporter;
            if (ti != null)
            {
                ti.textureType = TextureImporterType.Default;
                ti.sRGBTexture = true;
                ti.alphaIsTransparency = true;
                ti.mipmapEnabled = true;
                // Keep mipMapsPreserveCoverage FALSE for thin wire mesh so distant mipmaps stay cleanly see-through (never solid grey wall!)
                ti.mipMapsPreserveCoverage = false;
                ti.filterMode = FilterMode.Trilinear;
                ti.anisoLevel = 16;
                ti.wrapMode = TextureWrapMode.Repeat;
                ti.maxTextureSize = 1024;
                ti.textureCompression = TextureImporterCompression.CompressedHQ;
                ti.SaveAndReimport();
            }
            ConfigureTextureImport(nrmPath, isNormal: true, isSrgb: false);
            ConfigureTextureImport(mskPath, isNormal: false, isSrgb: false);

            string matPath = $"{MaterialsFolder}/{name}.mat";
            AssetDatabase.DeleteAsset(matPath);
            Material mat = new Material(FindLitShader());
            mat.name = name;
            AssetDatabase.CreateAsset(mat, matPath);

            ShaderEnforcer.EnforceLitBasicAlphaClipShader(mat);

            Texture2D alb = AssetDatabase.LoadAssetAtPath<Texture2D>(albPath);
            Texture2D nrm = AssetDatabase.LoadAssetAtPath<Texture2D>(nrmPath);
            Texture2D msk = AssetDatabase.LoadAssetAtPath<Texture2D>(mskPath);

            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", new Color(0.86f, 0.88f, 0.90f));
            if (alb != null && mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", alb);
            if (nrm != null && mat.HasProperty("_NormalMap")) mat.SetTexture("_NormalMap", nrm);
            if (msk != null && mat.HasProperty("_MaskMap")) mat.SetTexture("_MaskMap", msk);

            if (mat.HasProperty("_MetallicRemapMin")) mat.SetFloat("_MetallicRemapMin", 0.72f);
            if (mat.HasProperty("_MetallicRemapMax")) mat.SetFloat("_MetallicRemapMax", 0.90f);
            if (mat.HasProperty("_SmoothnessRemapMin")) mat.SetFloat("_SmoothnessRemapMin", 0.42f);
            if (mat.HasProperty("_SmoothnessRemapMax")) mat.SetFloat("_SmoothnessRemapMax", 0.65f);
            if (mat.HasProperty("_AlphaCutoffEnable")) mat.SetFloat("_AlphaCutoffEnable", 1.0f);
            if (mat.HasProperty("_AlphaClipThreshold")) mat.SetFloat("_AlphaClipThreshold", 0.44f);
            if (mat.HasProperty("_AlphaClipThresholdShadow")) mat.SetFloat("_AlphaClipThresholdShadow", 0.50f);
            if (mat.HasProperty("_DoubleSidedEnable")) mat.SetFloat("_DoubleSidedEnable", 1.0f);
            if (mat.HasProperty("_CullMode")) mat.SetFloat("_CullMode", 0.0f);
            if (mat.HasProperty("_CullModeForward")) mat.SetFloat("_CullModeForward", 0.0f);
            if (mat.HasProperty("_TransmissionEnable")) mat.SetFloat("_TransmissionEnable", 0.0f);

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
            if (!Directory.Exists(RepoOutputDir))
                return;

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
                    || name.Equals("Skatepark Ochtersum.png", StringComparison.OrdinalIgnoreCase))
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
            Debug.Log($"[OchtersumMapBuilder] Synced repo output, textures & summer shrubs -> {OutputDir}");
        }

        private static void RenderVerificationScreenshots(StringBuilder report)
        {
            float s = ReadMapInfo().map_scale;

            // 1. Hero shot matching user_ref03: 3/4 view of funbox magenta rail + clean blue-grey steel toeplate +
            //    5-stair + white hubbas w/ steel L-angles + magenta stair rail + pavers + see-through fence + floodlights + summer trees!
            string heroPath = Path.Combine(RepoOutputDir, "hdrp_ochtersum_hero.png");
            RenderPreviewScreenshot(
                heroPath,
                new Vector3(-2.15f * s, 1.92f * s, 4.95f * s),
                new Vector3(2.40f * s, 0.85f * s, -12.60f * s),
                48f, 1920, 1080, 900f);

            // 2. 1920x1080 mod.io Cover matching user_ref04: sunlit chestnut phenolic funbox + full kinked magenta square-tube rail +
            //    clean blue-grey steel toeplate + pavers + seamless green west lawn + white-walled quarterpipes + lush summer trees + blue cumulus sky!
            string coverPath = Path.Combine(RepoOutputDir, "OchtersumSkatepark_cover_1920x1080.png");
            RenderPreviewScreenshot(
                coverPath,
                new Vector3(4.35f * s, 1.48f * s, -6.10f * s),
                new Vector3(-1.35f * s, 1.25f * s, 8.80f * s),
                48f, 1920, 1080, 900f);

            // 3. Plateau & Quarter/Wallride shot matching user_ref01 + user_ref02: 5-stair + white hubbas w/ steel L-angles + magenta down-rail +
            //    dark phenolic quarter/wallride face + weathered matte white concrete backing wall + wire-mesh fence + slim floodlight + summer trees!
            string wallridePath = Path.Combine(RepoOutputDir, "hdrp_ochtersum_plateau_wallride.png");
            RenderPreviewScreenshot(
                wallridePath,
                new Vector3(4.30f * s, 2.35f * s, -9.60f * s),
                new Vector3(2.40f * s, 1.45f * s, -24.50f * s),
                52f, 1920, 1080, 700f);

            // 4. Full crisp aerial summer overview (pavers, full park layout, seamless west lawn, see-through fence, floodlights, summer trees & shrubs, pitch & high-rises)
            string overviewPath = Path.Combine(RepoOutputDir, "hdrp_ochtersum_overview.png");
            RenderPreviewScreenshot(
                overviewPath,
                new Vector3(-35f * s, 48f * s, -56f * s),
                new Vector3(6f * s, 0.5f * s, 6f * s),
                50f, 1920, 1080, 1100f);

            // 5. Internal ref01 close-up verification: north sloped quarterpipe dark phenolic face + 24-seg coping + weathered matte white sloped backing wall!
            string ref01Path = Path.Combine(RepoOutputDir, "hdrp_ochtersum_quarter_ref01.png");
            RenderPreviewScreenshot(
                ref01Path,
                new Vector3(1.60f * s, 1.65f * s, 15.20f * s),
                new Vector3(2.45f * s, 1.85f * s, 24.10f * s),
                48f, 1920, 1080, 700f);

            report.AppendLine($"PreviewHero: {heroPath}");
            report.AppendLine($"PreviewCover: {coverPath}");
            report.AppendLine($"PreviewWallride: {wallridePath}");
            report.AppendLine($"PreviewOverview: {overviewPath}");
            report.AppendLine($"PreviewQuarterRef01: {ref01Path}");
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

            // Clean 5-file install: wipe InstallDir first so zero stale files remain
            if (Directory.Exists(InstallDir))
                Directory.Delete(InstallDir, true);
            Directory.CreateDirectory(InstallDir);

            string instBundle = Path.Combine(InstallDir, BundleName + ".bundle");
            string instManifest = Path.Combine(InstallDir, BundleName + ".manifest");
            string instPng = Path.Combine(InstallDir, BundleName + ".png");
            string instManifestJson = Path.Combine(InstallDir, "manifest.json");
            string instVersionLogJson = Path.Combine(InstallDir, "version_log.json");

            File.Copy(builtBundle, instBundle, true);
            if (File.Exists(builtManifest))
                File.Copy(builtManifest, instManifest, true);
            if (File.Exists(ThumbnailSrcPath))
                File.Copy(ThumbnailSrcPath, instPng, true);

            long bundleSize = new FileInfo(instBundle).Length;
            var utf8NoBom = new UTF8Encoding(encoderShouldEmitUTF8Identifier: false);
            string manifestJson = "{\n"
                + "  \"maps\": {\n"
                + $"    \"{BundleName}\": {{\n"
                + "      \"version\": 1,\n"
                + $"      \"filename\": \"{BundleName}.bundle\",\n"
                + $"      \"size\": {bundleSize}\n"
                + "    }\n"
                + "  }\n"
                + "}\n";
            string versionLogJson = "{\n"
                + "  \"versions\": {\n"
                + $"    \"{BundleName}\": 1\n"
                + "  }\n"
                + "}\n";
            File.WriteAllText(instManifestJson, manifestJson, utf8NoBom);
            File.WriteAllText(instVersionLogJson, versionLogJson, utf8NoBom);

            if (Directory.Exists(tempRoot))
                Directory.Delete(tempRoot, true);

            Debug.Log($"[BUILD+INSTALL][OK][{MapDisplayName}] Clean 5-file install at {InstallDir} ({bundleSize} bytes)");
            report.AppendLine($"InstalledBundle: {instBundle} ({bundleSize} bytes)");
            report.AppendLine($"InstalledManifest: {instManifest}");
            report.AppendLine($"InstalledThumb: {instPng}");
            report.AppendLine($"InstalledManifestJson: {instManifestJson}");
            report.AppendLine($"InstalledVersionLogJson: {instVersionLogJson}");
        }

        // ---------------------------------------------------------------------------------
        // Grind edges: SplineContainer + MBSplineComponent + Official BMX Streets 2.0 Colliders
        // ---------------------------------------------------------------------------------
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
        }

        [Serializable]
        private class GrindSplineFile
        {
            public float map_scale = 1.2f;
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
            if (!File.Exists(GrindSplinesPath))
            {
                Debug.LogWarning($"[OchtersumMapBuilder] {GrindSplinesPath} not found, no grind colliders created.");
                return stats;
            }

            GameObject old = GameObject.Find("Ochtersum_GrindEdges");
            if (old != null) UnityEngine.Object.DestroyImmediate(old);

            var data = JsonUtility.FromJson<GrindSplineFile>(File.ReadAllText(GrindSplinesPath));
            float mapScale = data.map_scale > 0f ? data.map_scale : 1.2f;
            var root = new GameObject("Ochtersum_GrindEdges");
            root.layer = GrindLayer;
            PhysicMaterial grindMat = GetOrCreateGrindPhysicMaterial();

            // Separate connected multi-segment chains (preserving order) from standalone 2-knot edges
            var chainOrder = new List<string>();
            var chains = new Dictionary<string, List<GrindSpline>>(StringComparer.Ordinal);
            var standalones = new List<GrindSpline>();

            foreach (GrindSpline s in data.grind_splines)
            {
                if (s.p0 == null || s.p1 == null || s.p0.Length < 3 || s.p1.Length < 3) continue;
                Vector3 a = new Vector3(s.p0[0], s.p0[1], s.p0[2]);
                Vector3 b = new Vector3(s.p1[0], s.p1[1], s.p1[2]);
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

            // 1. Continuous multi-knot splines (funbox_rail flat->down kink, curb_with_hump side A & side B)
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
                        throw new InvalidOperationException($"Chain '{chainName}' discontinuity at segment '{segs[i].id}'!");
                    worldPts.Add(segP1);
                }

                var parentGo = new GameObject("Grind_" + chainName);
                parentGo.transform.SetParent(root.transform, false);
                parentGo.transform.position = (worldPts[0] + worldPts[worldPts.Count - 1]) * 0.5f;
                parentGo.transform.rotation = Quaternion.identity;
                parentGo.transform.localScale = Vector3.one;
                parentGo.layer = GrindLayer;
                TryAssignGrindTag(parentGo, segs[0].type);
                GameObjectUtility.SetStaticEditorFlags(parentGo, StaticEditorFlags.BatchingStatic);

                AttachLinearMBSpline(parentGo, worldPts, ref stats.MaxSplineKnotErrorMeters);
                stats.SplineContainerCount++;
                stats.MBSplineComponentCount++;
                stats.MultiKnotSplineCount++;

                // Dedicated flush segment collider children (BoxCollider for rail bars, recessed CapsuleCollider for curbs)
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
                        AddSmoothRailBoxCollider(colGo, a, b, mapScale, grindMat);
                        stats.RailBoxColliderCount++;
                    }
                    else
                    {
                        AddRecessedEdgeCapsuleCollider(colGo, seg, a, b, grindMat);
                        stats.RecessedCapsuleColliderCount++;
                    }
                }
            }

            // 2. Standalone 2-knot splines (stair_rail, curbs, hubbas, manny pads, plateau ledges, funbox sides, copings, kreo box)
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
                    AddSmoothRailBoxCollider(go, a, b, mapScale, grindMat);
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

            Debug.Log($"[OchtersumMapBuilder] Grind system ready: {stats.TotalSegments} segments -> "
                + $"{stats.SplineContainerCount} SplineContainer + {stats.MBSplineComponentCount} MBSplineComponent "
                + $"({stats.MultiKnotSplineCount} multi-knot + {stats.TwoKnotSplineCount} 2-knot), "
                + $"{stats.RailBoxColliderCount} rail BoxColliders, {stats.RecessedCapsuleColliderCount} recessed CapsuleColliders, "
                + $"maxKnotErr={stats.MaxSplineKnotErrorMeters * 1000f:F4} mm, layer=Default(0).");
            return stats;
        }

        private static Vector3 ToVec3(float[] v)
        {
            return new Vector3(v[0], v[1], v[2]);
        }

        /// <summary>
        /// Smooth, zero-snag BoxCollider matching the exact 64x46 mm x mapScale square-tube rail bar,
        /// centered at p - (0, half_h * map_scale, 0) so its top sits flush with the visual rail top.
        /// </summary>
        private static void AddSmoothRailBoxCollider(GameObject go, Vector3 a, Vector3 b, float mapScale, PhysicMaterial grindMat)
        {
            Vector3 dir = b - a;
            float len = dir.magnitude;
            Vector3 u = dir / len;
            float halfH = 0.023f * mapScale;

            go.transform.position = (a + b) * 0.5f - new Vector3(0f, halfH, 0f);
            go.transform.rotation = Quaternion.LookRotation(u, Vector3.up);
            go.transform.localScale = Vector3.one;

            var box = go.AddComponent<BoxCollider>();
            box.center = Vector3.zero;
            box.size = new Vector3(0.064f * mapScale, 0.046f * mapScale, len);
            box.sharedMaterial = grindMat;
        }

        /// <summary>
        /// Recessed flush CapsuleCollider (radius 0.020 m for ledges/curbs/angles, 0.024 m for copings)
        /// tangent to BOTH adjacent faces via exact dihedral recess v = (-r / (1 + dot(u1, u2))) * (u1 + u2)
        /// so capsules never bulge above flat manual tops or out past vertical side walls.
        /// </summary>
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
                // Coping pipe sits centered on (p.x, p.z) beneath lip height p.y -> recess straight down by radius
                recessWorld = -nTop * radius;
            }
            else
            {
                Vector3 inw = (s.inward != null && s.inward.Length >= 2)
                    ? new Vector3(s.inward[0], 0f, s.inward[1])
                    : Vector3.zero;
                if (inw.sqrMagnitude > 1e-6f) inw.Normalize();

                Vector3 u1;
                if (s.side_normal != null && s.side_normal.Length >= 3)
                    u1 = new Vector3(s.side_normal[0], s.side_normal[1], s.side_normal[2]).normalized;
                else
                    u1 = -inw;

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
            spline.Closed = false;

            for (int i = 0; i < worldPoints.Count; i++)
            {
                Vector3 localPos = go.transform.InverseTransformPoint(worldPoints[i]);
                var knot = new BezierKnot((float3)localPos, float3.zero, float3.zero, quaternion.identity);
                spline.Add(knot, TangentMode.Linear);
            }
            spline.SetTangentMode(TangentMode.Linear);

            // Strictly verify every local-space knot matches its world-space edge endpoint (< 1 mm)
            for (int i = 0; i < worldPoints.Count; i++)
            {
                Vector3 worldEval = go.transform.TransformPoint((Vector3)spline[i].Position);
                float err = Vector3.Distance(worldEval, worldPoints[i]);
                if (err > maxErr) maxErr = err;
                if (err >= 0.001f)
                    throw new InvalidOperationException($"[OchtersumMapBuilder] Spline '{go.name}' knot {i} round-trip error {err:F6} m >= 1 mm!");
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

        // ---------------------------------------------------------------------------------
        // Crisp German Summer Daylight Lighting, Skybox, ReflectionProbe & Spawn (user_ref04)
        // ---------------------------------------------------------------------------------
        private static void ConfigureSun()
        {
            Light sun = null;
            foreach (Light l in UnityEngine.Object.FindObjectsOfType<Light>())
                if (l.type == LightType.Directional && l.name != "SummerSkyFill_Directional") { sun = l; break; }
            if (sun == null)
            {
                sun = new GameObject("Directional Light").AddComponent<Light>();
                sun.type = LightType.Directional;
            }

            sun.lightmapBakeType = SunFullyBaked ? LightmapBakeType.Baked : LightmapBakeType.Mixed;
            // Warm high German summer afternoon sun shining NE-Down (matches skybox sun & user_ref04 shadows!)
            sun.transform.rotation = Quaternion.LookRotation(new Vector3(0.46f, -0.72f, 0.52f).normalized, Vector3.up);
            sun.color = new Color(1.0f, 0.96f, 0.89f);
            sun.shadows = LightShadows.Soft;
            sun.intensity = SunLux;
            ApplyHdLightIntensity(sun, SunLux);
            EditorUtility.SetDirty(sun);

            // Subtle shadowless blue-sky ambient bounce fill (illuminates shaded sides naturally — zero double shadows!)
            GameObject oldFill = GameObject.Find("SummerSkyFill_Directional");
            if (oldFill != null) UnityEngine.Object.DestroyImmediate(oldFill);
            Light skyFill = new GameObject("SummerSkyFill_Directional").AddComponent<Light>();
            skyFill.type = LightType.Directional;
            skyFill.lightmapBakeType = LightmapBakeType.Realtime;
            skyFill.transform.rotation = Quaternion.LookRotation(new Vector3(-0.46f, -0.58f, -0.67f).normalized, Vector3.up);
            skyFill.color = new Color(0.76f, 0.88f, 1.0f);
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
            rp.size = new Vector3(34f * s, 16f, 70f * s);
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

                // Clean crisp German summer air (NO milky grey fog hiding sky or distant trees!)
                if (fogType != null)
                {
                    object fog = AddOverride(fogType);
                    SetVolumeParam(fog, "enabled", true);
                    SetVolumeParam(fog, "meanFreePath", 2200.0f);
                    SetVolumeParam(fog, "baseHeight", 0.0f);
                    SetVolumeParam(fog, "maximumHeight", 45.0f);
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
                    SetVolumeParam(ca, "contrast", 8.0f);
                    SetVolumeParam(ca, "saturation", 6.0f);
                    SetVolumeParam(ca, "hueShift", 0.0f);
                    SetVolumeParam(ca, "colorFilter", Color.white);
                }
                Type whiteBalanceType = FindType("UnityEngine.Rendering.HighDefinition.WhiteBalance");
                if (whiteBalanceType != null)
                {
                    object wb = AddOverride(whiteBalanceType);
                    SetVolumeParam(wb, "temperature", 2.0f);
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
                    object ic = AddOverride(indirectType);
                    SetVolumeParam(ic, "indirectDiffuseLightingMultiplier", 1.20f);
                    SetVolumeParam(ic, "reflectionLightingMultiplier", 1.05f);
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

        private static Material CreatePbrMaterial(string name, string texPrefix, Vector2 tiling, float metallic, float smoothness, Color fallbackColor, bool clampV = false)
        {
            return CreatePbrMaterialInternal(name, texPrefix, tiling, metallic, smoothness, fallbackColor, Color.white, keepTintWithAlbedo: false, clampV: clampV);
        }

        private static Material CreateTintedPbrMaterial(string name, string texPrefix, Vector2 tiling, float metallic, float smoothness, Color albedoTint)
        {
            return CreatePbrMaterialInternal(name, texPrefix, tiling, metallic, smoothness, albedoTint, albedoTint, keepTintWithAlbedo: true, clampV: false);
        }

        private static Material CreatePbrMaterialInternal(string name, string texPrefix, Vector2 tiling, float metallic, float smoothness, Color fallbackColor, Color tint, bool keepTintWithAlbedo, bool clampV)
        {
            Material mat = CreateSimpleMaterial(name, fallbackColor, metallic, smoothness);

            string albedoPath = ResolveTexPath($"{TexDir}/{texPrefix}_albedo.png");
            string normalPath = ResolveTexPath($"{TexDir}/{texPrefix}_normal.png");
            string maskPath = ResolveTexPath($"{TexDir}/{texPrefix}_hdrp_maskmap.png");

            ConfigureTextureImport(albedoPath, isNormal: false, isSrgb: true, clampV: clampV);
            ConfigureTextureImport(normalPath, isNormal: true, isSrgb: false, clampV: clampV);
            ConfigureTextureImport(maskPath, isNormal: false, isSrgb: false, clampV: clampV);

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

        private static void ConfigureTextureImport(string assetPath, bool isNormal, bool isSrgb, bool clampV = false)
        {
            var ti = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (ti == null) return;
            TextureImporterType targetType = isNormal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            TextureWrapMode targetWrapV = clampV ? TextureWrapMode.Clamp : TextureWrapMode.Repeat;
            if (ti.textureType == targetType && ti.sRGBTexture == isSrgb && ti.maxTextureSize <= 2048 && ti.wrapModeV == targetWrapV && ti.wrapModeU == TextureWrapMode.Repeat)
                return;
            ti.textureType = targetType;
            ti.sRGBTexture = isSrgb;
            ti.mipmapEnabled = true;
            ti.filterMode = FilterMode.Trilinear;
            ti.anisoLevel = 16;
            ti.wrapModeU = TextureWrapMode.Repeat;
            ti.wrapModeV = targetWrapV;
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
