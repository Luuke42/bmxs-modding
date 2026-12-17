#nullable enable
using System;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace Luuke42.BatchExport.Editor
{
    public static class AllMapsBatchExport
    {
        public static void BuildBockenemBlenderV2()
        {
            Debug.Log("[AllMapsBatchExport] === Building Bockenem Blender v2 (Full HDRP Shaders + DustyBasin-Matched Lighting) ===");
            EnsureLinearAndHdrp();
            Luuke42.BockenemSkatepark.Editor.BockenemMapBuilder.SetupBockenemScene();

            Scene scene = SceneManager.GetActiveScene();
            if (!scene.IsValid()) throw new InvalidOperationException("Scene invalid for BockenemBlenderV2.");

            StripSceneCamerasAndAudioListeners();
            Lightmapping.ClearLightingDataAsset();
            Lightmapping.Clear();

            // Remove unbaked LightProbeGroups (prevents BMX Streets Player.log warning & black probe fallback)
            foreach (LightProbeGroup lpg in UnityEngine.Object.FindObjectsOfType<LightProbeGroup>(true))
            {
                UnityEngine.Object.DestroyImmediate(lpg.gameObject);
            }
            // Replace any old ReflectionProbes with a clean Realtime-OnAwake probe matching Dusty Basin
            foreach (ReflectionProbe rp in UnityEngine.Object.FindObjectsOfType<ReflectionProbe>(true))
            {
                UnityEngine.Object.DestroyImmediate(rp.gameObject);
            }
            var rpGo = new GameObject("Bockenem_ReflectionProbe");
            rpGo.transform.position = new Vector3(0f, 4.5f, 0f);
            var probe = rpGo.AddComponent<ReflectionProbe>();
            probe.mode = ReflectionProbeMode.Realtime;
            probe.refreshMode = ReflectionProbeRefreshMode.OnAwake;
            probe.resolution = 128;
            probe.size = new Vector3(85f, 28f, 85f);
            probe.hdr = true;
            probe.intensity = 1.0f;
            Type? hdReflType = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalReflectionData");
            if (hdReflType != null) rpGo.AddComponent(hdReflType);

            // Place authentic Butterfly + "BMX" graffiti decal flush on the West wall of North Quarterpipe
            PlaceButterflyGraffitiOnNorthQuarter();
            // Place authentic small orange "populär" manufacturer logo on the inner side wall of the Hubba (Photos 1 & 3!)
            PlacePopulaerHubbaLogo();

            // Clean low-friction grind colliders on all rails & copings
            FixAllGrindColliders("BockenemBlender");

            const string blenderScenePath = "Assets/BockenemSkatepark/BockenemBlender.unity";
            const string profilePath = "Assets/BockenemSkatepark/BockenemBlender_HDRP_DaylightProfile.asset";
            // Elevated sunny German afternoon sun (~38 deg altitude from West-Southwest, flooding pad & roof!)
            Vector3 sunForward = new Vector3(0.68f, -0.61f, 0.41f).normalized;
            ApplyPhotorealisticDaylightLighting("BockenemBlender", sunForward, profilePath);

            // Render 4 HDRP preview cameras matching user's exact reference photos!
            RenderPreviewScreenshot("diag_v3_hubba_photo1.png", new Vector3(3.0f, 1.35f, -5.6f), new Vector3(5.2f, 1.05f, 1.5f), 50f);
            RenderPreviewScreenshot("diag_v3_pyra_photo3.png", new Vector3(-5.2f, 1.85f, -6.5f), new Vector3(5.8f, 2.2f, 3.0f), 54f);
            RenderPreviewScreenshot("diag_v3_south_photo2.png", new Vector3(2.8f, 2.2f, 9.5f), new Vector3(2.5f, 1.4f, -12.0f), 54f);
            RenderPreviewScreenshot("diag_v3_pyra_hero.png", new Vector3(-2.6f, 2.25f, -7.2f), new Vector3(2.4f, 1.35f, 10.2f), 52f);

            SaveAndExportBundle("BockenemBlender", scene, blenderScenePath, "diag_v3_pyra_hero.png", "Exports/BockenemBlender", "bockenem blender");
        }

        private static void PlacePopulaerHubbaLogo()
        {
            const string texPath = "Assets/BockenemSkatepark/output/textures/populaer_hubba_logo.png";
            if (!File.Exists(texPath)) return;

            MeshRenderer? hubbaMr = null;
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
            Texture2D? tex = AssetDatabase.LoadAssetAtPath<Texture2D>(texPath);
            if (tex == null) return;

            Shader? hdrpLit = Shader.Find("HDRP/Lit");
            if (hdrpLit == null) return;
            var mat = new Material(hdrpLit);
            mat.name = "Mat_Bockenem_PopulaerLogo";
            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", new Color(1f, 1f, 1f, 0.90f));
            if (mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", tex);
            if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", 0.14f);
            if (mat.HasProperty("_SurfaceType")) mat.SetFloat("_SurfaceType", 1f);
            if (mat.HasProperty("_BlendMode")) mat.SetFloat("_BlendMode", 0f);
            if (mat.HasProperty("_SrcBlend")) mat.SetFloat("_SrcBlend", (float)UnityEngine.Rendering.BlendMode.SrcAlpha);
            if (mat.HasProperty("_DstBlend")) mat.SetFloat("_DstBlend", (float)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
            if (mat.HasProperty("_ZWrite")) mat.SetFloat("_ZWrite", 0f);
            if (mat.HasProperty("_TransparentZWrite")) mat.SetFloat("_TransparentZWrite", 0f);
            mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            mat.renderQueue = 3000;
            Type? hdMatType = FindType("UnityEditor.Rendering.HighDefinition.HDMaterial");
            hdMatType?.GetMethod("ValidateMaterial", BindingFlags.Public | BindingFlags.Static, null, new[] { typeof(Material) }, null)?.Invoke(null, new object[] { mat });
            AssetDatabase.DeleteAsset("Assets/BockenemSkatepark/Mat_Bockenem_PopulaerLogo.mat");
            AssetDatabase.CreateAsset(mat, "Assets/BockenemSkatepark/Mat_Bockenem_PopulaerLogo.mat");

            Bounds b = hubbaMr.bounds;
            GameObject quad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            quad.name = "Bockenem_PopulaerHubbaLogo";
            UnityEngine.Object.DestroyImmediate(quad.GetComponent<Collider>());
            // Flush on the West-facing (-X) concrete side of the Hubba facing the Pyra deck (Photos 1 & 3!)
            quad.transform.position = new Vector3(b.min.x - 0.008f, b.max.y - 0.21f, b.center.z + 0.15f);
            quad.transform.rotation = Quaternion.Euler(0f, 90f, 0f);
            quad.transform.localScale = new Vector3(0.56f, 0.26f, 1f);
            var mrq = quad.GetComponent<MeshRenderer>();
            mrq.sharedMaterial = mat;
            mrq.shadowCastingMode = ShadowCastingMode.Off;
        }

        private static void PlaceButterflyGraffitiOnNorthQuarter()
        {
            const string texPath = "Assets/BockenemSkatepark/output/textures/bockenem_butterfly_graffiti.png";
            if (!File.Exists(texPath)) return;

            MeshRenderer? targetMr = null;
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
            Texture2D? tex = AssetDatabase.LoadAssetAtPath<Texture2D>(texPath);
            if (tex == null) return;

            Shader? hdrpLit = Shader.Find("HDRP/Lit");
            if (hdrpLit == null) return;
            var mat = new Material(hdrpLit);
            mat.name = "Mat_Bockenem_ButterflyGraffiti";
            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", new Color(0.12f, 0.12f, 0.12f, 0.96f));
            if (mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", tex);
            if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", 0.14f);
            if (mat.HasProperty("_SurfaceType")) mat.SetFloat("_SurfaceType", 1f);
            if (mat.HasProperty("_BlendMode")) mat.SetFloat("_BlendMode", 0f);
            if (mat.HasProperty("_SrcBlend")) mat.SetFloat("_SrcBlend", (float)UnityEngine.Rendering.BlendMode.SrcAlpha);
            if (mat.HasProperty("_DstBlend")) mat.SetFloat("_DstBlend", (float)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
            if (mat.HasProperty("_ZWrite")) mat.SetFloat("_ZWrite", 0f);
            if (mat.HasProperty("_TransparentZWrite")) mat.SetFloat("_TransparentZWrite", 0f);
            mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            mat.renderQueue = 3000;
            Type? hdMatType = FindType("UnityEditor.Rendering.HighDefinition.HDMaterial");
            hdMatType?.GetMethod("ValidateMaterial", BindingFlags.Public | BindingFlags.Static, null, new[] { typeof(Material) }, null)?.Invoke(null, new object[] { mat });
            AssetDatabase.CreateAsset(mat, "Assets/BockenemSkatepark/Mat_Bockenem_ButterflyGraffiti.mat");

            Bounds b = targetMr.bounds;
            // Inspect actual West-face vertices (x <= b.min.x + 0.08) so the graffiti NEVER floats into thin air!
            float flatZMin = b.max.z;
            float flatZMax = b.min.z;
            float wallHeight = b.size.y;
            MeshFilter? mf = targetMr.GetComponent<MeshFilter>();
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
            // Place butterfly strictly inside the tall flat vertical deck section (flatZMin..flatZMax),
            // and let the lower-height "BMX" half sit cleanly on the lower ramp concrete wall!
            float quadW = Mathf.Clamp((flatZMax - flatZMin) * 1.15f, 1.35f, 2.25f);
            float quadH = Mathf.Clamp(wallHeight * 0.62f, 0.85f, 1.18f);
            float quadCenterZ = flatZMax - quadW * 0.50f - 0.12f;
            float quadCenterY = b.min.y + 0.24f + quadH * 0.5f;

            GameObject quad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            quad.name = "Bockenem_ButterflyBMX_Graffiti";
            UnityEngine.Object.DestroyImmediate(quad.GetComponent<Collider>());
            // Flush 6mm proud of the concrete West side wall (rotation Y=90 faces -X with left=+Z, right=-Z)
            quad.transform.position = new Vector3(b.min.x - 0.008f, quadCenterY, quadCenterZ);
            quad.transform.rotation = Quaternion.Euler(0f, 90f, 0f);
            quad.transform.localScale = new Vector3(quadW, quadH, 1f);
            var mrq = quad.GetComponent<MeshRenderer>();
            mrq.sharedMaterial = mat;
            mrq.shadowCastingMode = ShadowCastingMode.Off;
            Debug.Log($"[AllMapsBatchExport] Placed Butterfly+BMX graffiti flush on concrete wall at {quad.transform.position} (scale={quadW:F2}x{quadH:F2}, flatZ=[{flatZMin:F2}..{flatZMax:F2}]).");
        }

        public static void ExportBockenemBlenderCopy()
        {
            Debug.Log("[AllMapsBatchExport] === Exporting HQ Scene as 'Bockenem Blender' ===");
            EnsureLinearAndHdrp();
            Scene scene = EditorSceneManager.OpenScene("Assets/BockenemSkatepark/SkateparkBockenem.unity", OpenSceneMode.Single);
            if (!scene.IsValid()) throw new InvalidOperationException("Could not open SkateparkBockenem.unity");

            const string blenderScenePath = "Assets/BockenemSkatepark/BockenemBlender.unity";
            const string thumbPath = "diag_hq_bockenem_photo.png";
            SaveAndExportBundle("BockenemBlender", scene, blenderScenePath, thumbPath, "Exports/BockenemBlender", "bockenem blender");
        }

        public static void BuildBockenemHQ()
        {
            Debug.Log("[AllMapsBatchExport] === Building Blender-Upgraded HQ Bockenem Skatepark ===");
            EnsureLinearAndHdrp();
            BuildOutdoorMap(
                "BockenemSkatepark",
                () => Luuke42.BockenemSkatepark.Editor.BockenemMapBuilder.SetupBockenemScene(),
                "Assets/BockenemSkatepark/SkateparkBockenem.unity",
                "Assets/BockenemSkatepark/output/Skatepark Bockenem.png",
                "Exports/BockenemSkatepark",
                "skatepark bockenem",
                new Vector3(0.76f, -0.50f, 0.42f).normalized
            );
        }

        public static void BuildThreeOverhauledParks()
        {
            Debug.Log("[AllMapsBatchExport] === Building 3 Overhauled Parks (Harzroll 1.28x, Ochtersum, Silberhoehe) ===");
            EnsureLinearAndHdrp();

            // Clamp park-specific textures to 1024px HQ compressed so all 3 bundles stay well under GitHub's 100 MB limit!
            ClampFolderTexturesTo1024("Assets/OchtersumSkatepark/output/textures");
            ClampFolderTexturesTo1024("Assets/SilberhoeheSkatepark/output/textures");
            ClampFolderTexturesTo1024("Assets/HarzrollBMXHalle/output/textures");
            ClampFolderTexturesTo1024("Assets/BockenemSkatepark/output/foliage");

            // 1. Silberhoehe Skatepark (Rundown AI graffiti ramps + cracked slabs + clean grind colliders)
            BuildOutdoorMap(
                "SilberhoeheSkatepark",
                () => Luuke42.SilberhoeheSkatepark.Editor.SilberhoeheMapBuilder.SetupSilberhoeheScene(),
                "Assets/SilberhoeheSkatepark/SkateparkSilberhoehe.unity",
                "diag_silberhoehe.png",
                "Exports/SilberhoeheSkatepark",
                "skatepark silberhoehe",
                new Vector3(0.65f, -0.60f, 0.46f).normalized
            );

            // 2. Ochtersum Skatepark (Rundown rotted wood w/ holes + 15x7cm rectangular pink rail + butter-smooth grinds)
            BuildOutdoorMap(
                "OchtersumSkatepark",
                () => Luuke42.OchtersumSkatepark.Editor.OchtersumMapBuilder.SetupOchtersumScene(),
                "Assets/OchtersumSkatepark/SkateparkOchtersum.unity",
                "diag_ochtersum.png",
                "Exports/OchtersumSkatepark",
                "skatepark ochtersum",
                new Vector3(0.64f, -0.60f, 0.48f).normalized
            );

            // 3. Harzroll BMX Halle (1.28x scale, flatter jumpbox, +2.6m ceiling, 45-deg birch, AI graffiti mural)
            BuildIndoorHarzrollMap();

            // Refresh 1920x1080 Mod.io gallery previews for all 3 updated parks!
            RenderModIoGalleryForThree();
            Debug.Log("[AllMapsBatchExport] === All 3 Overhauled Parks Built + Mod.io Galleries Refreshed! ===");
        }

        private static void ClampFolderTexturesTo1024(string folder)
        {
            if (!Directory.Exists(folder)) return;
            foreach (string file in Directory.GetFiles(folder, "*.png"))
            {
                string assetPath = file.Replace('\\', '/');
                var ti = AssetImporter.GetAtPath(assetPath) as TextureImporter;
                if (ti != null && ti.maxTextureSize > 1024)
                {
                    ti.maxTextureSize = 1024;
                    ti.textureCompression = TextureImporterCompression.CompressedHQ;
                    ti.SaveAndReimport();
                }
            }
        }

        private static void FixAllGrindColliders(string label)
        {
            string pmPath = "Assets/BockenemSkatepark/BMX_GrindMetal.physicMaterial";
            PhysicMaterial? grindMat = AssetDatabase.LoadAssetAtPath<PhysicMaterial>(pmPath);
            if (grindMat == null)
            {
                grindMat = new PhysicMaterial("BMX_GrindMetal")
                {
                    dynamicFriction = 0.025f,
                    staticFriction = 0.025f,
                    bounciness = 0.0f,
                    frictionCombine = PhysicMaterialCombine.Minimum,
                    bounceCombine = PhysicMaterialCombine.Minimum
                };
                AssetDatabase.CreateAsset(grindMat, pmPath);
            }

            // 1. Apply slippery grind PhysicMaterial to every Grind_* spline collider & remove double-collider fighting
            int grindCount = 0;
            foreach (CapsuleCollider cap in UnityEngine.Object.FindObjectsOfType<CapsuleCollider>(true))
            {
                string n = cap.gameObject.name.ToLowerInvariant();
                if (!n.StartsWith("grind_")) continue;

                // For Ochtersum's new 15cm x 7cm rectangular flat-top pink rails, replace thin round CapsuleCollider
                // with an exact flush 15.5cm x 7.5cm BoxCollider so pegs lock on & slide like Dusty Basin!
                if (label == "OchtersumSkatepark" && (n.Contains("funbox_rail_top") || n.Contains("funbox_down_rail") || n.Contains("stair_rail")))
                {
                    float len = cap.height;
                    GameObject go = cap.gameObject;
                    UnityEngine.Object.DestroyImmediate(cap);
                    var box = go.AddComponent<BoxCollider>();
                    // Local Y is along the rail length (CapsuleCollider direction=1)
                    box.size = new Vector3(0.155f, len, 0.075f);
                    box.center = Vector3.zero;
                    box.sharedMaterial = grindMat;
                    grindCount++;
                    continue;
                }

                cap.sharedMaterial = grindMat;
                cap.radius = n.Contains("rail") || n.Contains("flatbar") ? 0.042f : 0.030f;
                grindCount++;
            }

            // 2. Remove overlapping MeshColliders on visual rail_* / coping_* meshes so pegs never snag on double colliders!
            int strippedMeshCols = 0;
            foreach (MeshCollider mc in UnityEngine.Object.FindObjectsOfType<MeshCollider>(true))
            {
                string n = mc.gameObject.name.ToLowerInvariant();
                if (n.StartsWith("rail_") || n.Contains("pink_metal") || n.StartsWith("coping_"))
                {
                    // Keep MeshCollider on Ochtersum pink rails ONLY? No — our flush BoxCollider replaces it cleanly (zero snag!)
                    UnityEngine.Object.DestroyImmediate(mc);
                    strippedMeshCols++;
                }
            }

            Debug.Log($"[AllMapsBatchExport] [{label}] Grind Physics Pass: {grindCount} clean low-friction grind colliders, removed {strippedMeshCols} overlapping rail/coping MeshColliders.");
        }

        private static void RenderModIoGalleryForThree()
        {
            string outRoot = @"c:\Users\roese\Documents\Modding\ModIO_Previews";
            void ShootSet(string scenePath, string folderName, (string file, Vector3 pos, Vector3 lookAt, float fov)[] shots)
            {
                string dir = Path.Combine(outRoot, folderName);
                Directory.CreateDirectory(dir);
                Scene s = EditorSceneManager.OpenScene(scenePath, OpenSceneMode.Single);
                if (!s.IsValid()) return;
                foreach (var sh in shots)
                    RenderPreviewScreenshot(Path.Combine(dir, sh.file), sh.pos, sh.lookAt, sh.fov, 1920, 1080);
            }

            ShootSet("Assets/SilberhoeheSkatepark/SkateparkSilberhoehe.unity", "SilberhoeheSkatepark", new[]
            {
                ("01_hero_overview.png",           new Vector3(-11.5f, 2.65f, -11.5f), new Vector3(3.5f, 1.35f, 4.5f),  52f),
                ("02_wide_aerial.png",             new Vector3(-19.0f, 7.5f, -18.0f),  new Vector3(2.0f, 1.0f, 2.0f),   54f),
                ("03_brick_quarter_closeup.png",   new Vector3(-6.5f, 2.1f, -3.5f),    new Vector3(-1.5f, 1.5f, 8.5f),  50f),
                ("04_green_pyra_reverse.png",      new Vector3(13.0f, 3.0f, 11.5f),    new Vector3(-3.0f, 1.2f, -4.5f), 54f),
                ("05_east_street_angle.png",       new Vector3(14.5f, 2.4f, -9.5f),    new Vector3(-4.0f, 1.3f, 4.5f),  52f),
            });

            ShootSet("Assets/OchtersumSkatepark/SkateparkOchtersum.unity", "OchtersumSkatepark", new[]
            {
                ("01_hero_funbox_miniramp.png",    new Vector3(-9.5f, 2.55f, -11.0f),  new Vector3(-1.0f, 1.55f, 4.5f), 52f),
                ("02_wide_overview.png",           new Vector3(-17.5f, 6.8f, -16.5f),  new Vector3(1.0f, 1.2f, 2.5f),   54f),
                ("03_miniramp_closeup.png",        new Vector3(-2.0f, 2.6f, -3.5f),    new Vector3(-9.5f, 1.8f, 6.5f),  52f),
                ("04_pink_rail_and_ledges.png",    new Vector3(5.2f, 2.0f, -6.2f),     new Vector3(0.0f, 0.9f, -1.5f),  50f),
                ("05_reverse_park_line.png",       new Vector3(12.0f, 3.2f, 12.5f),    new Vector3(-3.0f, 1.2f, -4.0f), 54f),
            });

            // Harzroll scaled 1.28x + higher 10.9m ceiling!
            ShootSet("Assets/HarzrollBMXHalle/HarzrollBMXHalle.unity", "HarzrollBMXHalle", new[]
            {
                ("01_hero_main_line.png",          new Vector3(-13.8f, 3.2f, -6.2f),   new Vector3(4.5f, 1.8f, 1.0f),   56f),
                ("02_wide_hall_overview.png",      new Vector3(-18.5f, 6.2f, -8.2f),   new Vector3(5.5f, 1.8f, 1.5f),   58f),
                ("03_jumpbox_and_spine.png",       new Vector3(-10.5f, 4.0f, 7.0f),    new Vector3(6.5f, 1.6f, -2.0f),  56f),
                ("04_reverse_from_quarters.png",   new Vector3(16.5f, 4.2f, 6.2f),     new Vector3(-8.0f, 1.9f, -1.2f), 58f),
                ("05_street_and_rail_line.png",    new Vector3(12.5f, 2.6f, -7.2f),    new Vector3(-7.5f, 1.5f, 0.8f),  54f),
            });
        }

        public static void RenderModIoGallery()
        {
            Debug.Log("[AllMapsBatchExport] === Rendering 1920x1080 Mod.io Gallery Screenshots (5 per Park = 30 total) ===");
            EnsureLinearAndHdrp();

            string outRoot = @"c:\Users\roese\Documents\Modding\ModIO_Previews";
            Directory.CreateDirectory(outRoot);

            void ShootSet(string scenePath, string folderName, (string file, Vector3 pos, Vector3 lookAt, float fov)[] shots)
            {
                string dir = Path.Combine(outRoot, folderName);
                Directory.CreateDirectory(dir);
                Scene s = EditorSceneManager.OpenScene(scenePath, OpenSceneMode.Single);
                if (!s.IsValid()) return;
                foreach (var sh in shots)
                {
                    string outPath = Path.Combine(dir, sh.file);
                    RenderPreviewScreenshot(outPath, sh.pos, sh.lookAt, sh.fov, 1920, 1080);
                    Debug.Log($"[AllMapsBatchExport] ModIO {folderName}/{sh.file}");
                }
            }

            // 1. Bockenem Blender (5 shots)
            ShootSet("Assets/BockenemSkatepark/BockenemBlender.unity", "BockenemBlender", new[]
            {
                ("01_hero_pyra_to_quarter.png",    new Vector3(-2.6f, 2.25f, -7.2f),  new Vector3(2.4f, 1.35f, 10.2f),  52f),
                ("02_wide_overview.png",           new Vector3(-15.0f, 5.2f, -3.5f),  new Vector3(5.5f, 1.8f, 2.0f),    54f),
                ("03_quarter_graffiti_kicker.png", new Vector3(-5.8f, 1.75f, 4.8f),   new Vector3(4.5f, 1.9f, 12.6f),   50f),
                ("04_west_street_line_hedge.png",  new Vector3(5.5f, 2.5f, -4.0f),    new Vector3(-15.5f, 1.8f, 2.5f),  52f),
                ("05_north_to_south_line.png",     new Vector3(-4.5f, 2.6f, 12.0f),   new Vector3(2.8f, 1.3f, -10.5f),  54f),
            });

            // 2. Silberhoehe Skatepark (5 shots)
            ShootSet("Assets/SilberhoeheSkatepark/SkateparkSilberhoehe.unity", "SilberhoeheSkatepark", new[]
            {
                ("01_hero_overview.png",           new Vector3(-11.5f, 2.65f, -11.5f), new Vector3(3.5f, 1.35f, 4.5f),  52f),
                ("02_wide_aerial.png",             new Vector3(-19.0f, 7.5f, -18.0f),  new Vector3(2.0f, 1.0f, 2.0f),   54f),
                ("03_brick_quarter_closeup.png",   new Vector3(-6.5f, 2.1f, -3.5f),    new Vector3(-1.5f, 1.5f, 8.5f),  50f),
                ("04_green_pyra_reverse.png",      new Vector3(13.0f, 3.0f, 11.5f),    new Vector3(-3.0f, 1.2f, -4.5f), 54f),
                ("05_east_street_angle.png",       new Vector3(14.5f, 2.4f, -9.5f),    new Vector3(-4.0f, 1.3f, 4.5f),  52f),
            });

            // 3. Ochtersum Skatepark (5 shots)
            ShootSet("Assets/OchtersumSkatepark/SkateparkOchtersum.unity", "OchtersumSkatepark", new[]
            {
                ("01_hero_funbox_miniramp.png",    new Vector3(-9.5f, 2.55f, -11.0f),  new Vector3(-1.0f, 1.55f, 4.5f), 52f),
                ("02_wide_overview.png",           new Vector3(-17.5f, 6.8f, -16.5f),  new Vector3(1.0f, 1.2f, 2.5f),   54f),
                ("03_miniramp_closeup.png",        new Vector3(-2.0f, 2.6f, -3.5f),    new Vector3(-9.5f, 1.8f, 6.5f),  52f),
                ("04_pink_rail_and_ledges.png",    new Vector3(8.5f, 2.1f, -8.0f),     new Vector3(-2.5f, 1.1f, 1.5f),  50f),
                ("05_reverse_park_line.png",       new Vector3(12.0f, 3.2f, 12.5f),    new Vector3(-3.0f, 1.2f, -4.0f), 54f),
            });

            // 4. Troyes Bowl 2014 (5 shots)
            ShootSet("Assets/TroyesBowl2014/TroyesBowl2014.unity", "TroyesBowl2014", new[]
            {
                ("01_hero_bowl_wallride.png",      new Vector3(11.5f, 3.8f, -10.5f),   new Vector3(-2.0f, 0.9f, 3.5f),  54f),
                ("02_wide_aerial_overview.png",    new Vector3(18.0f, 9.5f, -17.0f),   new Vector3(0.0f, 0.5f, 1.0f),   54f),
                ("03_deep_bowl_pockets.png",       new Vector3(-7.5f, 2.9f, 9.5f),     new Vector3(5.0f, 0.7f, -4.5f),  52f),
                ("04_stairs_hubbas_plaza.png",     new Vector3(-10.5f, 3.6f, -9.5f),   new Vector3(4.5f, 0.8f, 4.0f),   52f),
                ("05_chapelle_street_line.png",    new Vector3(13.5f, 3.2f, 11.0f),    new Vector3(-4.0f, 1.0f, -5.0f), 54f),
            });

            // 5. Garden Miniramp (5 shots)
            ShootSet("Assets/GardenMiniramp/GardenMiniramp.unity", "GardenMiniramp", new[]
            {
                ("01_hero_miniramp_full.png",      new Vector3(-8.0f, 3.0f, -7.0f),    new Vector3(0.0f, 1.3f, 0.0f),   54f),
                ("02_coping_low_angle.png",        new Vector3(-6.2f, 2.15f, -5.4f),   new Vector3(2.5f, 1.45f, 2.5f),  50f),
                ("03_wide_backyard_overview.png",  new Vector3(-13.0f, 6.2f, -11.5f),  new Vector3(0.5f, 1.2f, 0.5f),   54f),
                ("04_reverse_angle_trees.png",     new Vector3(8.2f, 3.1f, 7.2f),      new Vector3(-1.5f, 1.5f, -1.5f), 54f),
                ("05_side_deck_and_steps.png",     new Vector3(-9.5f, 2.4f, 6.5f),     new Vector3(1.5f, 1.4f, -1.0f),  52f),
            });

            // 6. Harzroll BMX Halle (5 shots)
            ShootSet("Assets/HarzrollBMXHalle/HarzrollBMXHalle.unity", "HarzrollBMXHalle", new[]
            {
                ("01_hero_main_line.png",          new Vector3(-10.6f, 2.35f, -4.8f),  new Vector3(3.8f, 1.55f, 0.8f),  56f),
                ("02_wide_hall_overview.png",      new Vector3(-14.5f, 4.4f, -6.4f),   new Vector3(4.5f, 1.4f, 1.2f),   58f),
                ("03_jumpbox_and_spine.png",       new Vector3(-7.5f, 3.35f, 5.6f),    new Vector3(5.5f, 1.35f, -1.5f), 56f),
                ("04_reverse_from_quarters.png",   new Vector3(13.0f, 3.3f, 4.8f),     new Vector3(-6.5f, 1.5f, -1.0f), 58f),
                ("05_street_and_rail_line.png",    new Vector3(9.5f, 2.0f, -5.6f),     new Vector3(-6.0f, 1.3f, 0.5f),  54f),
            });

            Debug.Log("[AllMapsBatchExport] === All 30 Mod.io Gallery Screenshots Rendered! ===");
        }

        public static void RenderHeroThumbnails()
        {
            Debug.Log("[AllMapsBatchExport] === Rendering Hero Thumbnails for All 6 Parks ===");
            EnsureLinearAndHdrp();

            void Shoot(string scenePath, string outPng, Vector3 pos, Vector3 lookAt, float fov = 52f)
            {
                Scene s = EditorSceneManager.OpenScene(scenePath, OpenSceneMode.Single);
                if (!s.IsValid()) return;
                RenderPreviewScreenshot(outPng, pos, lookAt, fov);
                Debug.Log($"[AllMapsBatchExport] Rendered {outPng} from {pos} -> {lookAt} (FOV {fov})");
            }

            // 1. Bockenem Blender: over the center Pyramid/Funbox looking straight toward the North Quarterpipe + Konfetti!
            Scene sb = EditorSceneManager.OpenScene("Assets/BockenemSkatepark/BockenemBlender.unity", OpenSceneMode.Single);
            if (sb.IsValid())
            {
                RenderPreviewScreenshot("thumb_bockenem_pyra1.png", new Vector3(-2.6f, 2.25f, -7.2f), new Vector3(2.4f, 1.35f, 10.2f), 52f);
                RenderPreviewScreenshot("thumb_bockenem_pyra2.png", new Vector3(-4.8f, 2.30f, -5.8f), new Vector3(3.2f, 1.45f, 10.8f), 54f);
            }

            // 2. Silberhoehe: low dynamic angle over green pyramid/banks toward brick-deck quarterpipe & 3D trees
            Shoot("Assets/SilberhoeheSkatepark/SkateparkSilberhoehe.unity", "thumb_silberhoehe.png",
                  new Vector3(-11.5f, 2.65f, -11.5f), new Vector3(3.5f, 1.35f, 4.5f), 52f);

            // 3. Ochtersum: dynamic angle across funbox & pink rail toward big wooden miniramp & 3D trees
            Shoot("Assets/OchtersumSkatepark/SkateparkOchtersum.unity", "thumb_ochtersum.png",
                  new Vector3(-9.5f, 2.55f, -11.0f), new Vector3(-1.0f, 1.55f, 4.5f), 52f);

            // 4. Troyes Bowl 2014: shoot 2 angles across sculpted bowl pockets, coping, waterfall, hubbas & 3D trees
            Scene st = EditorSceneManager.OpenScene("Assets/TroyesBowl2014/TroyesBowl2014.unity", OpenSceneMode.Single);
            if (st.IsValid())
            {
                RenderPreviewScreenshot("thumb_troyes1.png", new Vector3(-10.5f, 3.6f, -9.5f), new Vector3(4.5f, 0.8f, 4.0f), 54f);
                RenderPreviewScreenshot("thumb_troyes2.png", new Vector3(11.5f, 3.8f, -10.5f), new Vector3(-2.0f, 0.9f, 3.5f), 54f);
            }

            // 5. Garden Miniramp: golden-hour backyard framing across full miniramp, gleaming coping & lush trees
            Shoot("Assets/GardenMiniramp/GardenMiniramp.unity", "thumb_garden.png",
                  new Vector3(-9.2f, 2.75f, -7.8f), new Vector3(0.2f, 1.35f, 0.5f), 52f);

            // 6. Harzroll BMX Halle: rider-height indoor angle across birch jumpbox, ramps, brick walls & ceiling lights
            Shoot("Assets/HarzrollBMXHalle/HarzrollBMXHalle.unity", "thumb_harzroll.png",
                  new Vector3(-10.6f, 2.35f, -4.8f), new Vector3(3.8f, 1.55f, 0.8f), 56f);

            Debug.Log("[AllMapsBatchExport] === All Hero Thumbnails Rendered! ===");
        }

        public static void BuildTroyesOnly()
        {
            EnsureLinearAndHdrp();
            BuildOutdoorMap(
                "TroyesBowl2014",
                () => Luuke42.TroyesBowl2014.Editor.TroyesBowl2014Builder.SetupTroyesBowlScene(),
                "Assets/TroyesBowl2014/TroyesBowl2014.unity",
                "diag_troyes.png",
                "Exports/TroyesBowl2014",
                "troyes bowl 2014",
                new Vector3(0.60f, -0.62f, 0.50f).normalized
            );
        }

        public static void BuildRemainingThreeForGitHub()
        {
            Debug.Log("[AllMapsBatchExport] === Rebuilding BockenemBlender, TroyesBowl2014 & GardenMiniramp (<100MB + Grind Physics) ===");
            EnsureLinearAndHdrp();
            ClampFolderTexturesTo1024("Assets/BockenemSkatepark/output");
            ClampFolderTexturesTo1024("Assets/TroyesBowl2014/output");
            ClampFolderTexturesTo1024("Assets/GardenMiniramp/output");

            BuildBockenemBlenderV2();

            BuildOutdoorMap(
                "TroyesBowl2014",
                () => Luuke42.TroyesBowl2014.Editor.TroyesBowl2014Builder.SetupTroyesBowlScene(),
                "Assets/TroyesBowl2014/TroyesBowl2014.unity",
                "diag_troyes.png",
                "Exports/TroyesBowl2014",
                "troyes bowl 2014",
                new Vector3(0.60f, -0.62f, 0.50f).normalized
            );

            BuildOutdoorMap(
                "GardenMiniramp",
                () => Luuke42.GardenMiniramp.Editor.GardenMinirampBuilder.SetupGardenMinirampScene(),
                "Assets/GardenMiniramp/GardenMiniramp.unity",
                "diag_garden.png",
                "Exports/GardenMiniramp",
                "garden miniramp",
                new Vector3(0.62f, -0.60f, 0.50f).normalized
            );

            Debug.Log("[AllMapsBatchExport] === Remaining 3 Parks Built Successfully (<100MB)! ===");
        }

        public static void BuildAllPhotorealisticParks()
        {
            Debug.Log("[AllMapsBatchExport] === Building ALL 6 Photorealistic Parks (Blender 5.3 2K PBR + Full HDRP Lighting) ===");
            EnsureLinearAndHdrp();

            // 1. Fixed Bockenem Blender (flush Butterfly+BMX graffiti, NO added neighbor houses!)
            BuildBockenemBlenderV2();

            // 2-5. All 4 other Outdoor Parks (2K PBR + Smooth Transitions + Real 3D Sketchfab Trees + Full HDRP Lighting)
            BuildOutdoorMap(
                "SilberhoeheSkatepark",
                () => Luuke42.SilberhoeheSkatepark.Editor.SilberhoeheMapBuilder.SetupSilberhoeheScene(),
                "Assets/SilberhoeheSkatepark/SkateparkSilberhoehe.unity",
                "diag_silberhoehe.png",
                "Exports/SilberhoeheSkatepark",
                "skatepark silberhoehe",
                new Vector3(0.65f, -0.60f, 0.46f).normalized
            );

            BuildOutdoorMap(
                "OchtersumSkatepark",
                () => Luuke42.OchtersumSkatepark.Editor.OchtersumMapBuilder.SetupOchtersumScene(),
                "Assets/OchtersumSkatepark/SkateparkOchtersum.unity",
                "diag_ochtersum.png",
                "Exports/OchtersumSkatepark",
                "skatepark ochtersum",
                new Vector3(0.64f, -0.60f, 0.48f).normalized
            );

            BuildOutdoorMap(
                "TroyesBowl2014",
                () => Luuke42.TroyesBowl2014.Editor.TroyesBowl2014Builder.SetupTroyesBowlScene(),
                "Assets/TroyesBowl2014/TroyesBowl2014.unity",
                "diag_troyes.png",
                "Exports/TroyesBowl2014",
                "troyes bowl 2014",
                new Vector3(0.60f, -0.62f, 0.50f).normalized
            );

            BuildOutdoorMap(
                "GardenMiniramp",
                () => Luuke42.GardenMiniramp.Editor.GardenMinirampBuilder.SetupGardenMinirampScene(),
                "Assets/GardenMiniramp/GardenMiniramp.unity",
                "diag_garden.png",
                "Exports/GardenMiniramp",
                "garden miniramp",
                new Vector3(0.62f, -0.60f, 0.50f).normalized
            );

            // 6. Indoor BMX Hall (Harzroll BMX Halle - 2K birch/brick/steel PBR + Indoor HDRP Lighting)
            BuildIndoorHarzrollMap();

            Debug.Log("[AllMapsBatchExport] === ALL 6 PHOTOREALISTIC PARKS BUILT SUCCESSFULLY! ===");
        }

        public static void BuildAllSixMaps()
        {
            Debug.Log("[AllMapsBatchExport] === Starting Batch Build for All 6 Maps (Linear HDRP) ===");
            EnsureLinearAndHdrp();

            Shader? hdrpLit = Shader.Find("HDRP/Lit");
            if (hdrpLit == null) throw new InvalidOperationException("HDRP/Lit shader not found!");

            // 5 Outdoor Skateparks (Linear HDRP PhysicallyBasedSky + 100k Lux Realtime Sun)
            BuildOutdoorMap(
                "BockenemSkatepark",
                () => Luuke42.BockenemSkatepark.Editor.BockenemMapBuilder.SetupBockenemScene(),
                "Assets/BockenemSkatepark/SkateparkBockenem.unity",
                "Assets/BockenemSkatepark/output/Skatepark Bockenem.png",
                "Exports/BockenemSkatepark",
                "skatepark bockenem",
                new Vector3(0.76f, -0.50f, 0.42f).normalized
            );

            BuildOutdoorMap(
                "SilberhoeheSkatepark",
                () => Luuke42.SilberhoeheSkatepark.Editor.SilberhoeheMapBuilder.SetupSilberhoeheScene(),
                "Assets/SilberhoeheSkatepark/SkateparkSilberhoehe.unity",
                "Assets/SilberhoeheSkatepark/output/Skatepark Silberhoehe.png",
                "Exports/SilberhoeheSkatepark",
                "skatepark silberhoehe",
                new Vector3(0.65f, -0.55f, 0.52f).normalized
            );

            BuildOutdoorMap(
                "OchtersumSkatepark",
                () => Luuke42.OchtersumSkatepark.Editor.OchtersumMapBuilder.SetupOchtersumScene(),
                "Assets/OchtersumSkatepark/SkateparkOchtersum.unity",
                "Assets/OchtersumSkatepark/output/Skatepark Ochtersum.png",
                "Exports/OchtersumSkatepark",
                "skatepark ochtersum",
                new Vector3(0.62f, -0.56f, 0.55f).normalized
            );

            BuildOutdoorMap(
                "TroyesBowl2014",
                () => Luuke42.TroyesBowl2014.Editor.TroyesBowl2014Builder.SetupTroyesBowlScene(),
                "Assets/TroyesBowl2014/TroyesBowl2014.unity",
                "Assets/TroyesBowl2014/output/Troyes Bowl 2014.png",
                "Exports/TroyesBowl2014",
                "troyes bowl 2014",
                new Vector3(0.60f, -0.58f, 0.55f).normalized
            );

            BuildOutdoorMap(
                "GardenMiniramp",
                () => Luuke42.GardenMiniramp.Editor.GardenMinirampBuilder.SetupGardenMinirampScene(),
                "Assets/GardenMiniramp/GardenMiniramp.unity",
                "Assets/GardenMiniramp/output/Garden Miniramp.png",
                "Exports/GardenMiniramp",
                "garden miniramp",
                new Vector3(0.62f, -0.56f, 0.55f).normalized
            );

            // 1 Indoor BMX Hall (Harzroll BMX Halle - keeps indoor ceiling lights & frosted daylight window!)
            BuildIndoorHarzrollMap();

            Debug.Log("[AllMapsBatchExport] === All 6 Maps Built Successfully! ===");
        }

        private static void BuildOutdoorMap(
            string label,
            Action setupAction,
            string scenePath,
            string thumbnailSrcPath,
            string exportDir,
            string bundleBaseName,
            Vector3 sunForward)
        {
            Debug.Log($"[AllMapsBatchExport] --- Building Outdoor Map: {label} ---");
            setupAction();

            Scene scene = SceneManager.GetActiveScene();
            if (!scene.IsValid()) throw new InvalidOperationException($"Scene invalid for {label}.");

            StripSceneCamerasAndAudioListeners();
            Lightmapping.ClearLightingDataAsset();
            Lightmapping.Clear();

            // Remove unbaked LightProbeGroups (prevents BMX Streets Player.log warning & black probe fallback)
            foreach (LightProbeGroup lpg in UnityEngine.Object.FindObjectsOfType<LightProbeGroup>(true))
            {
                UnityEngine.Object.DestroyImmediate(lpg.gameObject);
            }
            foreach (ReflectionProbe rp in UnityEngine.Object.FindObjectsOfType<ReflectionProbe>(true))
            {
                UnityEngine.Object.DestroyImmediate(rp.gameObject);
            }
            var rpGo = new GameObject(label + "_ReflectionProbe");
            rpGo.transform.position = new Vector3(0f, 5.0f, 0f);
            var probe = rpGo.AddComponent<ReflectionProbe>();
            probe.mode = ReflectionProbeMode.Realtime;
            probe.refreshMode = ReflectionProbeRefreshMode.OnAwake;
            probe.resolution = 128;
            probe.size = new Vector3(110f, 32f, 110f);
            probe.hdr = true;
            probe.intensity = 1.0f;
            Type? hdReflType = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalReflectionData");
            if (hdReflType != null) rpGo.AddComponent(hdReflType);

            // Replace blocky procedural placeholder trees with real 3D CC-BY-4.0 Sketchfab trees!
            if (label != "GardenMiniramp" && label != "BockenemSkatepark")
            {
                ReplaceProceduralTreesWithSketchfab(label);
            }

            // Ensure butter-smooth grind colliders (flush BoxColliders on rectangular rails, low-friction PhysicMaterial, zero double-collider snags)
            FixAllGrindColliders(label);

            string profilePath = Path.Combine(Path.GetDirectoryName(scenePath)!, label + "_HDRP_DaylightProfile.asset").Replace('\\', '/');
            ApplyPhotorealisticDaylightLighting(label, sunForward, profilePath);

            if (label == "BockenemSkatepark")
            {
                RenderPreviewScreenshot("diag_hq_bockenem_wide.png", new Vector3(-15f, 3.8f, 0f), new Vector3(5f, 2.2f, 1.0f));
                RenderPreviewScreenshot("diag_hq_bockenem_photo.png", new Vector3(-7.0f, 1.8f, 3.0f), new Vector3(6.5f, 2.5f, 11.5f));
                RenderPreviewScreenshot("diag_hq_bockenem_west.png", new Vector3(4.0f, 2.5f, -3.0f), new Vector3(-14.0f, 2.0f, 3.0f));
            }
            else if (label == "SilberhoeheSkatepark")
            {
                RenderPreviewScreenshot("diag_silberhoehe.png", new Vector3(-16f, 4.5f, -15f), new Vector3(2f, 1.4f, 2f));
            }
            else if (label == "OchtersumSkatepark")
            {
                RenderPreviewScreenshot("diag_ochtersum.png", new Vector3(-14f, 4.2f, -14f), new Vector3(2f, 1.4f, 2f));
            }
            else if (label == "TroyesBowl2014")
            {
                RenderPreviewScreenshot("diag_troyes.png", new Vector3(-14f, 5.2f, -12f), new Vector3(2f, 1.0f, 2f));
            }
            else if (label == "GardenMiniramp")
            {
                RenderPreviewScreenshot("diag_garden.png", new Vector3(-8f, 3.0f, -7f), new Vector3(0f, 1.3f, 0f));
            }

            SaveAndExportBundle(label, scene, scenePath, thumbnailSrcPath, exportDir, bundleBaseName);
        }

        private static void ReplaceProceduralTreesWithSketchfab(string label)
        {
            const string foliageDir = "Assets/BockenemSkatepark/output/foliage";
            GameObject? poplarPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(foliageDir + "/poplar_tree.obj");
            GameObject? sprucePrefab = AssetDatabase.LoadAssetAtPath<GameObject>(foliageDir + "/spruce_tree.obj");
            if (poplarPrefab == null || sprucePrefab == null) return;

            Material? poplarBark = AssetDatabase.LoadAssetAtPath<Material>("Assets/BockenemSkatepark/Materials/Mat_Sketchfab_PoplarBark.mat");
            Material? poplarBranch = AssetDatabase.LoadAssetAtPath<Material>("Assets/BockenemSkatepark/Materials/Mat_Sketchfab_PoplarBranch.mat");
            Material? spruceBark = AssetDatabase.LoadAssetAtPath<Material>("Assets/BockenemSkatepark/Materials/Mat_Sketchfab_SpruceBark.mat");
            Material? spruceBranch = AssetDatabase.LoadAssetAtPath<Material>("Assets/BockenemSkatepark/Materials/Mat_Sketchfab_SpruceBranch.mat");
            if (poplarBark == null || poplarBranch == null || spruceBark == null || spruceBranch == null) return;

            var treePositions = new System.Collections.Generic.List<(Vector3 pos, float height)>();
            int hiddenCanopies = 0;
            foreach (MeshRenderer mr in UnityEngine.Object.FindObjectsOfType<MeshRenderer>(true))
            {
                string n = mr.gameObject.name.ToLowerInvariant();
                if (!n.StartsWith("scenery_")) continue;
                bool isTrunk = n.Contains("tree") && n.Contains("trunk");
                bool isCanopy = (n.Contains("tree") || n.Contains("spruce") || n.Contains("poplar")) && (n.Contains("canopy") || n.Contains("foliage") || n.Contains("crown"));
                if (isTrunk)
                {
                    Bounds b = mr.bounds;
                    treePositions.Add((new Vector3(b.center.x, b.min.y, b.center.z), Mathf.Clamp(b.size.y * 2.4f, 7.5f, 15.0f)));
                    mr.gameObject.SetActive(false);
                }
                else if (isCanopy)
                {
                    mr.gameObject.SetActive(false);
                    hiddenCanopies++;
                }
            }
            if (treePositions.Count == 0) return;

            var root = new GameObject(label + "_SketchfabTrees");
            var rng = new System.Random(label.GetHashCode());
            // Cap to 85 nearest/varied trees so bundle stays lean and GPU frame rate stays silky
            int step = Math.Max(1, treePositions.Count / 85);
            int spawned = 0;
            for (int i = 0; i < treePositions.Count; i += step)
            {
                var (pos, targetH) = treePositions[i];
                bool useSpruce = (i % 3 == 0);
                GameObject prefab = useSpruce ? sprucePrefab : poplarPrefab;
                Material bMat = useSpruce ? spruceBark : poplarBark;
                Material lMat = useSpruce ? spruceBranch : poplarBranch;

                GameObject inst = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
                inst.name = (useSpruce ? "Spruce_" : "Poplar_") + spawned;
                inst.transform.SetParent(root.transform, false);
                inst.transform.position = pos;
                inst.transform.rotation = Quaternion.Euler(0f, (float)(rng.NextDouble() * 360.0), 0f);
                // Normalize height from prefab bounds
                Bounds pb = new Bounds(pos, Vector3.zero);
                bool first = true;
                foreach (MeshRenderer r in inst.GetComponentsInChildren<MeshRenderer>(true))
                {
                    string rn = r.gameObject.name.ToLowerInvariant();
                    r.sharedMaterial = (rn.Contains("trunk") || rn.Contains("bark") || rn.Contains("stem")) ? bMat : lMat;
                    if (first) { pb = r.bounds; first = false; } else pb.Encapsulate(r.bounds);
                }
                if (pb.size.y > 0.1f)
                {
                    float s = targetH / pb.size.y;
                    inst.transform.localScale = Vector3.one * s;
                }
                spawned++;
            }
            Debug.Log($"[AllMapsBatchExport] [{label}] Replaced {treePositions.Count} procedural trees ({hiddenCanopies} canopies) with {spawned} real 3D Sketchfab trees.");
        }

        private static void BuildIndoorHarzrollMap()
        {
            const string label = "HarzrollBMXHalle";
            const string scenePath = "Assets/HarzrollBMXHalle/HarzrollBMXHalle.unity";
            const string thumbPath = "Assets/HarzrollBMXHalle/output/Harzroll BMX Halle.png";
            const string exportDir = "Exports/HarzrollBMXHalle";
            const string bundleBaseName = "harzroll bmx halle";

            Debug.Log($"[AllMapsBatchExport] --- Building Indoor Map: {label} ---");
            Luuke42.HarzrollBMXHalle.Editor.HarzrollMapBuilder.SetupHarzrollScene();

            Scene scene = SceneManager.GetActiveScene();
            if (!scene.IsValid()) throw new InvalidOperationException($"Scene invalid for {label}.");

            StripSceneCamerasAndAudioListeners();
            Lightmapping.ClearLightingDataAsset();
            Lightmapping.Clear();

            foreach (LightProbeGroup lpg in UnityEngine.Object.FindObjectsOfType<LightProbeGroup>(true))
            {
                UnityEngine.Object.DestroyImmediate(lpg.gameObject);
            }
            foreach (ReflectionProbe rp in UnityEngine.Object.FindObjectsOfType<ReflectionProbe>(true))
            {
                UnityEngine.Object.DestroyImmediate(rp.gameObject);
            }
            // Add indoor Realtime ReflectionProbe sized for the 1.28x scaled & higher-ceiling Harzroll hall
            var rpGo = new GameObject("Harzroll_IndoorReflectionProbe");
            rpGo.transform.position = new Vector3(0f, 4.8f, 0f);
            var probe = rpGo.AddComponent<ReflectionProbe>();
            probe.mode = ReflectionProbeMode.Realtime;
            probe.refreshMode = ReflectionProbeRefreshMode.OnAwake;
            probe.resolution = 128;
            probe.size = new Vector3(54f, 14f, 30f);
            probe.hdr = true;
            probe.intensity = 1.0f;
            Type? hdReflType = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalReflectionData");
            if (hdReflType != null) rpGo.AddComponent(hdReflType);

            // Clean low-friction grind colliders on Harzroll rails/copings
            FixAllGrindColliders(label);

            // Align ceiling PointLights directly under the scaled & raised ceiling lamp meshes!
            var lampPositions = new System.Collections.Generic.List<Vector3>();
            foreach (MeshRenderer mr in UnityEngine.Object.FindObjectsOfType<MeshRenderer>(true))
            {
                if (mr.gameObject.name.ToLowerInvariant().Contains("ceiling_lamp"))
                {
                    Bounds b = mr.bounds;
                    lampPositions.Add(new Vector3(b.center.x, b.min.y - 0.25f, b.center.z));
                }
            }

            // Convert all indoor ceiling/window point lights to Realtime & reposition cleanly for the taller hall
            int lightCount = 0;
            int ceilingIdx = 0;
            foreach (Light l in UnityEngine.Object.FindObjectsOfType<Light>(true))
            {
                if (l.type == LightType.Directional)
                {
                    l.enabled = false;
                    l.gameObject.SetActive(false);
                    continue;
                }
                l.lightmapBakeType = LightmapBakeType.Realtime;
                l.range = Mathf.Max(l.range * 1.45f, 22f);
                if (l.gameObject.name.ToLowerInvariant().Contains("ceiling") || l.transform.position.y > 4.5f)
                {
                    if (ceilingIdx < lampPositions.Count)
                    {
                        l.transform.position = lampPositions[ceilingIdx];
                        ceilingIdx++;
                    }
                    else
                    {
                        l.transform.position = new Vector3(l.transform.position.x * 1.28f, l.transform.position.y * 1.28f + 2.5f, l.transform.position.z * 1.28f);
                    }
                    l.intensity *= 1.55f;
                }
                else
                {
                    // Window fill lights scaled to the 1.28x hall & raised window band
                    l.transform.position = new Vector3(l.transform.position.x * 1.28f, l.transform.position.y * 1.28f + 1.4f, l.transform.position.z * 1.28f);
                    l.intensity *= 1.35f;
                }
                lightCount++;
                EditorUtility.SetDirty(l);
            }
            Debug.Log($"[AllMapsBatchExport] [{label}] Switched {lightCount} indoor lights to Realtime ({ceilingIdx} snapped to raised ceiling lamps).");

            // Tune Harzroll Indoor Volume for Linear HDRP (disable leaking clouds + enable GI, Bloom, ACES, SSAO)
            Type? volumeType = FindType("UnityEngine.Rendering.Volume");
            Type? visEnvType = FindType("UnityEngine.Rendering.HighDefinition.VisualEnvironment");
            Type? volCloudsType = FindType("UnityEngine.Rendering.HighDefinition.VolumetricClouds");
            Type? cloudLayerType = FindType("UnityEngine.Rendering.HighDefinition.CloudLayer");
            Type? giType = FindType("UnityEngine.Rendering.HighDefinition.GlobalIllumination");
            Type? exposureType = FindType("UnityEngine.Rendering.HighDefinition.Exposure");
            Type? tonemapType = FindType("UnityEngine.Rendering.HighDefinition.Tonemapping");
            Type? aoType = FindType("UnityEngine.Rendering.HighDefinition.ScreenSpaceAmbientOcclusion");
            Type? indType = FindType("UnityEngine.Rendering.HighDefinition.IndirectLightingController");
            Type? colorAdjType = FindType("UnityEngine.Rendering.HighDefinition.ColorAdjustments");
            Type? bloomType = FindType("UnityEngine.Rendering.HighDefinition.Bloom");
            if (volumeType != null)
            {
                foreach (UnityEngine.Object vObj in UnityEngine.Object.FindObjectsOfType(volumeType, true))
                {
                    var comp = (Component)vObj;
                    SetMember(comp, "priority", 100f);
                    var profile = volumeType.GetField("sharedProfile")?.GetValue(comp) as ScriptableObject;
                    if (profile == null) continue;
                    Type profType = profile.GetType();
                    MethodInfo? addMethod = profType.GetMethod("Add", new[] { typeof(Type), typeof(bool) });

                    object? GetOrAdd(Type? t)
                    {
                        if (t == null || addMethod == null) return null;
                        var componentsField = profType.GetField("components");
                        var list = componentsField?.GetValue(profile) as System.Collections.IList;
                        if (list != null)
                        {
                            foreach (var item in list)
                            {
                                if (item != null && item.GetType() == t) return item;
                            }
                        }
                        var created = (ScriptableObject)addMethod.Invoke(profile, new object[] { t, false })!;
                        created.hideFlags = HideFlags.HideInInspector | HideFlags.HideInHierarchy;
                        AssetDatabase.AddObjectToAsset(created, profile);
                        return created;
                    }

                    object? ve = GetOrAdd(visEnvType);
                    if (ve != null) SetVolumeParam(ve, "cloudType", 0);
                    object? vc = GetOrAdd(volCloudsType);
                    if (vc != null) { SetVolumeParam(vc, "enable", false); SetVolumeParam(vc, "shadows", false); }
                    object? cl = GetOrAdd(cloudLayerType);
                    if (cl != null) { SetVolumeParam(cl, "opacity", 0.0f); SetVolumeParam(cl, "shadowMultiplier", 0.0f); }
                    object? gi = GetOrAdd(giType);
                    if (gi != null) SetVolumeParam(gi, "enable", true);

                    object? exp = GetOrAdd(exposureType);
                    if (exp != null)
                    {
                        SetVolumeParam(exp, "mode", "Fixed");
                        SetVolumeParam(exp, "fixedExposure", 7.65f);
                        SetVolumeParam(exp, "compensation", 0.0f);
                    }
                    object? tm = GetOrAdd(tonemapType);
                    if (tm != null) SetVolumeParam(tm, "mode", "ACES");
                    object? ca = GetOrAdd(colorAdjType);
                    if (ca != null)
                    {
                        SetVolumeParam(ca, "postExposure", 0.0f);
                        SetVolumeParam(ca, "contrast", 6.0f);
                        SetVolumeParam(ca, "saturation", 4.0f);
                    }
                    object? bl = GetOrAdd(bloomType);
                    if (bl != null) { SetVolumeParam(bl, "intensity", 0.14f); SetVolumeParam(bl, "threshold", 1.15f); }
                    object? ao = GetOrAdd(aoType);
                    if (ao != null)
                    {
                        SetVolumeParam(ao, "intensity", 0.48f);
                        SetVolumeParam(ao, "radius", 1.4f);
                    }
                    object? ic = GetOrAdd(indType);
                    if (ic != null)
                    {
                        SetVolumeParam(ic, "indirectDiffuseLightingMultiplier", 1.35f);
                        SetVolumeParam(ic, "reflectionLightingMultiplier", 1.0f);
                    }
                    EditorUtility.SetDirty(profile);
                    EditorUtility.SetDirty(comp);
                }
            }

            RenderPreviewScreenshot("diag_harzroll.png", new Vector3(-13.8f, 3.2f, -6.2f), new Vector3(4.5f, 1.8f, 1.0f), 56f);
            SaveAndExportBundle(label, scene, scenePath, "diag_harzroll.png", exportDir, bundleBaseName);
        }

        private static void StripSceneCamerasAndAudioListeners()
        {
            foreach (Camera cam in UnityEngine.Object.FindObjectsOfType<Camera>(true))
            {
                UnityEngine.Object.DestroyImmediate(cam.gameObject);
            }
            foreach (AudioListener al in UnityEngine.Object.FindObjectsOfType<AudioListener>(true))
            {
                UnityEngine.Object.DestroyImmediate(al);
            }
        }

        private static void SaveAndExportBundle(
            string label,
            Scene scene,
            string scenePath,
            string thumbnailSrcPath,
            string exportDir,
            string bundleBaseName)
        {
            EditorSceneManager.SaveScene(scene, scenePath);
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();

            if (Directory.Exists(exportDir)) Directory.Delete(exportDir, true);
            Directory.CreateDirectory(exportDir);

            var builds = new[]
            {
                new AssetBundleBuild
                {
                    assetBundleName = bundleBaseName,
                    assetNames = new[] { scenePath }
                }
            };

            AssetBundleManifest manifest = BuildPipeline.BuildAssetBundles(
                exportDir,
                builds,
                BuildAssetBundleOptions.ChunkBasedCompression,
                BuildTarget.StandaloneWindows64
            );

            if (manifest == null) throw new InvalidOperationException($"BuildAssetBundles returned null for {label}!");

            string builtBundle = Path.Combine(exportDir, bundleBaseName);
            string targetBundle = Path.Combine(exportDir, bundleBaseName + ".bundle");
            if (File.Exists(targetBundle)) File.Delete(targetBundle);
            File.Move(builtBundle, targetBundle);

            string targetThumb = Path.Combine(exportDir, bundleBaseName + ".png");
            if (File.Exists(thumbnailSrcPath)) File.Copy(thumbnailSrcPath, targetThumb, true);

            string rootBundle = Path.Combine(exportDir, Path.GetFileName(exportDir));
            if (File.Exists(rootBundle)) File.Delete(rootBundle);
            if (File.Exists(rootBundle + ".manifest")) File.Delete(rootBundle + ".manifest");

            Debug.Log($"[AllMapsBatchExport] [{label}] Export Complete: {Path.GetFullPath(targetBundle)} ({new FileInfo(targetBundle).Length} bytes)");
        }

        private static void ApplyPhotorealisticDaylightLighting(string label, Vector3 sunForward, string profilePath)
        {
            Light? sun = null;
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
            sun.color = new Color(1.0f, 0.985f, 0.94f, 1.0f);
            sun.useColorTemperature = true;
            sun.colorTemperature = 5800f;
            sun.shadows = LightShadows.Soft;
            sun.intensity = 100000f;
            RenderSettings.sun = sun;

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
                    setIntensityWithUnit.Invoke(hdLight, new object[] { 100000f, luxEnum });
                }
                SetMember(hdLight, "interactsWithSky", true);
                // Match Dusty Basin shadow setup via SerializedObject (works reliably on HDRP ScalableSettingValue structs!)
                var soLight = new SerializedObject(hdLight);
                SerializedProperty? pUseOvr = soLight.FindProperty("m_ShadowResolution.m_UseOverride");
                SerializedProperty? pLevel = soLight.FindProperty("m_ShadowResolution.m_Level");
                SerializedProperty? pOvrVal = soLight.FindProperty("m_ShadowResolution.m_Override");
                if (pUseOvr != null) pUseOvr.boolValue = false;
                if (pLevel != null) pLevel.intValue = 3;
                if (pOvrVal != null) pOvrVal.intValue = 2048;
                SerializedProperty? pCsUse = soLight.FindProperty("m_UseContactShadow.m_UseOverride");
                SerializedProperty? pCsVal = soLight.FindProperty("m_UseContactShadow.m_Override");
                if (pCsUse != null) pCsUse.boolValue = true;
                if (pCsVal != null) pCsVal.boolValue = true;
                soLight.ApplyModifiedPropertiesWithoutUndo();
                EditorUtility.SetDirty(hdLight);
            }
            EditorUtility.SetDirty(sun);

            Type? volumeType = FindType("UnityEngine.Rendering.Volume");
            if (volumeType != null)
            {
                foreach (UnityEngine.Object oldV in UnityEngine.Object.FindObjectsOfType(volumeType, true))
                {
                    UnityEngine.Object.DestroyImmediate(((Component)oldV).gameObject);
                }
            }
            Type? staticSkyType = FindType("UnityEngine.Rendering.HighDefinition.StaticLightingSky");
            if (staticSkyType != null)
            {
                foreach (UnityEngine.Object oldS in UnityEngine.Object.FindObjectsOfType(staticSkyType, true))
                {
                    UnityEngine.Object.DestroyImmediate(((Component)oldS).gameObject);
                }
            }

            Type? profileType = FindType("UnityEngine.Rendering.VolumeProfile");
            Type? visEnvType = FindType("UnityEngine.Rendering.HighDefinition.VisualEnvironment");
            Type? pbsSkyType = FindType("UnityEngine.Rendering.HighDefinition.PhysicallyBasedSky");
            Type? cloudLayerType = FindType("UnityEngine.Rendering.HighDefinition.CloudLayer");
            Type? volCloudsType = FindType("UnityEngine.Rendering.HighDefinition.VolumetricClouds");
            Type? giType = FindType("UnityEngine.Rendering.HighDefinition.GlobalIllumination");
            Type? shadowSettingsType = FindType("UnityEngine.Rendering.HighDefinition.HDShadowSettings");
            Type? fogType = FindType("UnityEngine.Rendering.HighDefinition.Fog");
            Type? exposureType = FindType("UnityEngine.Rendering.HighDefinition.Exposure");
            Type? tonemapType = FindType("UnityEngine.Rendering.HighDefinition.Tonemapping");
            Type? colorAdjType = FindType("UnityEngine.Rendering.HighDefinition.ColorAdjustments");
            Type? wbType = FindType("UnityEngine.Rendering.HighDefinition.WhiteBalance");
            Type? vigType = FindType("UnityEngine.Rendering.HighDefinition.Vignette");
            Type? bloomType = FindType("UnityEngine.Rendering.HighDefinition.Bloom");
            Type? smhType = FindType("UnityEngine.Rendering.HighDefinition.ShadowsMidtonesHighlights");
            Type? aoType = FindType("UnityEngine.Rendering.HighDefinition.ScreenSpaceAmbientOcclusion");
            Type? indType = FindType("UnityEngine.Rendering.HighDefinition.IndirectLightingController");

            var volGo = new GameObject("Global Volume");
            Component volComp = volGo.AddComponent(volumeType!);
            SetMember(volComp, "isGlobal", true);
            SetMember(volComp, "priority", 100f);
            SetMember(volComp, "weight", 1.0f);

            AssetDatabase.DeleteAsset(profilePath);
            ScriptableObject profile = ScriptableObject.CreateInstance(profileType!);
            AssetDatabase.CreateAsset(profile, profilePath);

            MethodInfo addMethod = profileType!.GetMethod("Add", new[] { typeof(Type), typeof(bool) })!;
            object AddClean(Type t)
            {
                var comp = (ScriptableObject)addMethod.Invoke(profile, new object[] { t, false })!;
                comp.hideFlags = HideFlags.HideInInspector | HideFlags.HideInHierarchy;
                AssetDatabase.AddObjectToAsset(comp, profile);
                return comp;
            }

            // Clear sunlit sky & explicitly disable leaking BMX Streets CloudLayer / VolumetricClouds!
            object visEnv = AddClean(visEnvType!);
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

            object pbs = AddClean(pbsSkyType!);
            SetVolumeParam(pbs, "groundTint", new Color(0.42f, 0.40f, 0.36f, 1.0f));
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

            object fog = AddClean(fogType!);
            SetVolumeParam(fog, "enabled", false);

            // Balanced sunlit Fixed Exposure (clean natural whites & rich midtones without blowing out!)
            object exp = AddClean(exposureType!);
            SetVolumeParam(exp, "mode", "Fixed");
            SetVolumeParam(exp, "fixedExposure", 12.68f);
            SetVolumeParam(exp, "compensation", 0.0f);

            object tm = AddClean(tonemapType!);
            SetVolumeParam(tm, "mode", "ACES");

            object ca = AddClean(colorAdjType!);
            SetVolumeParam(ca, "postExposure", 0.0f);
            SetVolumeParam(ca, "contrast", 6.0f);
            SetVolumeParam(ca, "saturation", 0.0f);
            SetVolumeParam(ca, "hueShift", 0.0f);
            SetVolumeParam(ca, "colorFilter", Color.white);

            object wb = AddClean(wbType!);
            SetVolumeParam(wb, "temperature", 4.0f);
            SetVolumeParam(wb, "tint", 0.5f);

            object vg = AddClean(vigType!);
            SetVolumeParam(vg, "intensity", 0.0f);

            if (bloomType != null)
            {
                object bl = AddClean(bloomType);
                SetVolumeParam(bl, "intensity", 0.12f);
                SetVolumeParam(bl, "threshold", 1.15f);
            }

            if (smhType != null)
            {
                object smh = AddClean(smhType);
                SetVolumeParam(smh, "shadows", new Vector4(1.02f, 1.00f, 0.97f, 0.18f));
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

            // Bind StaticLightingSky via SerializedObject just like Dusty Basin & Bay Creek
            if (staticSkyType != null)
            {
                var skyGo = new GameObject("StaticLightingSky");
                Component skyComp = skyGo.AddComponent(staticSkyType);
                var soSky = new SerializedObject(skyComp);
                SerializedProperty? pProf = soSky.FindProperty("m_Profile");
                SerializedProperty? pSkyId = soSky.FindProperty("m_StaticLightingSkyUniqueID");
                SerializedProperty? pCloudId = soSky.FindProperty("m_StaticLightingCloudsUniqueID");
                SerializedProperty? pVolCloud = soSky.FindProperty("m_StaticLightingVolumetricClouds");
                if (pProf != null) pProf.objectReferenceValue = profile;
                if (pSkyId != null) pSkyId.intValue = 4;
                if (pCloudId != null) pCloudId.intValue = 0;
                if (pVolCloud != null) pVolCloud.boolValue = false;
                soSky.ApplyModifiedPropertiesWithoutUndo();
                EditorUtility.SetDirty(skyComp);
            }
            AssetDatabase.SaveAssets();
        }

        private static void RenderPreviewScreenshot(string filename, Vector3 pos, Vector3 lookAt, float fov = 55f, int width = 1280, int height = 720)
        {
            var camGo = new GameObject("TempPreviewCam");
            camGo.transform.position = pos;
            camGo.transform.LookAt(lookAt);
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = fov;
            cam.farClipPlane = 500f;
            Type? hdCamType = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalCameraData");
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

        private static void EnsureLinearAndHdrp()
        {
            if (PlayerSettings.colorSpace != ColorSpace.Linear)
            {
                PlayerSettings.colorSpace = ColorSpace.Linear;
                AssetDatabase.SaveAssets();
            }

            Type? hdrpAssetType = FindType("UnityEngine.Rendering.HighDefinition.HDRenderPipelineAsset");
            if (hdrpAssetType == null) return;

            string assetPath = "Assets/BockenemSkatepark/Bockenem_HDRPAsset.asset";
            RenderPipelineAsset? rpAsset = AssetDatabase.LoadAssetAtPath<RenderPipelineAsset>(assetPath);
            if (rpAsset == null)
            {
                rpAsset = (RenderPipelineAsset)ScriptableObject.CreateInstance(hdrpAssetType);
                Directory.CreateDirectory("Assets/BockenemSkatepark");
                AssetDatabase.CreateAsset(rpAsset, assetPath);
                AssetDatabase.SaveAssets();
            }

            GraphicsSettings.defaultRenderPipeline = rpAsset;
            QualitySettings.renderPipeline = rpAsset;
            AssetDatabase.SaveAssets();
        }

        private static void SetVolumeParam(object? component, string fieldName, object value)
        {
            if (component == null) return;
            FieldInfo? fi = component.GetType().GetField(fieldName, BindingFlags.Public | BindingFlags.Instance);
            object? param = fi?.GetValue(component);
            if (param == null) return;
            param.GetType().GetProperty("overrideState")?.SetValue(param, true);
            PropertyInfo? valueProp = param.GetType().GetProperty("value");
            if (valueProp == null) return;
            if (value is string s && valueProp.PropertyType.IsEnum)
                value = Enum.Parse(valueProp.PropertyType, s);
            valueProp.SetValue(param, value);
        }

        private static void SetMember(object target, string name, object value)
        {
            Type t = target.GetType();
            FieldInfo? f = t.GetField(name, BindingFlags.Public | BindingFlags.Instance);
            if (f != null) { f.SetValue(target, value); return; }
            PropertyInfo? p = t.GetProperty(name, BindingFlags.Public | BindingFlags.Instance);
            if (p != null && p.CanWrite) { p.SetValue(target, value); return; }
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
    }
}
