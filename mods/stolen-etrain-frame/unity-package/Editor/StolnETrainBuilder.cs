#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using MashBoxSDK.ContentTools;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace Luuke42.StolnETrain.Editor
{
    /// <summary>
    /// Stages, validates (ContentPackValidator: 0 Errors, 0 Warnings), builds Addressables,
    /// dual-installs to BMX Streets Steam Local Custom & Documents Customization folders, and
    /// renders calibrated HDRP studio & closeup verification previews for the Stoln E-Train 20.75"
    /// Chromoly Street BMX Frame:
    ///   - BMX_Frame_Stoln_ETrain_Turquoise (Gloss Tiffany / Mint Cyan automotive clearcoat; SDK color token 'Turquoise')
    ///   - BMX_Frame_Stoln_ETrain_White     (Gloss Pure Automotive White clearcoat)
    /// </summary>
    public static class StolnETrainBuilder
    {
        private const string SourceRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/stolen-etrain-frame";
        private const string AssetRoot = "Assets/StolnETrainFramePack";
        private const string FbxDir = AssetRoot + "/FBX";
        private const string TexDir = AssetRoot + "/Textures";
        private const string MatDir = AssetRoot + "/Materials";
        private const string PrefabDir = AssetRoot + "/Prefabs";
        private const string IconDir = AssetRoot + "/Icons";
        private const string CoverAssetPath = AssetRoot + "/StolnETrainFramePack_cover_1920x1080.png";
        private const string PackAssetPath = "Assets/Content/StolnETrainFramePack.asset";
        private const string ExportRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/stolen-etrain-frame/output";
        private const string GameInstallDir = "C:/Program Files (x86)/Steam/steamapps/common/BMX Streets/BMX Streets_Data/StreamingAssets/Addressables/Customization/Local Custom/StolnETrainFramePack";
        private const string DocsInstallDir = "C:/Users/roese/Documents/BMX Streets/Customization/StolnETrainFramePack";
        private const string ReportPath = "C:/Users/roese/Documents/Modding/MashBoxMapsProject/LocalMapBuilds/stoln_etrain_build_report.txt";
        private const string VehicleTemplatePath = "Packages/com.mg.mashbox.sdk/Shaders/HDRP/Lit/Vehicle/Resources/MG_Vehicle_Template.mat";
        private const string ValidationRulesPath = "Packages/com.mg.mashbox.sdk/ContentTools/ContentValidationRules.asset";

        private const string PackName = "StolnETrainFramePack";
        private const string BasePrefix = "BMX_Frame_Stoln_ETrain";
        private const string BaseFbxName = "BMX_Frame_Stoln_ETrain.fbx";

        private sealed class ColorSpec
        {
            public string Name;
            public string Slug;
            public float MetalMax;
            public float SmoothMin;
            public float SmoothMax;

            public ColorSpec(string name, string slug, float metalMax, float smoothMin, float smoothMax)
            {
                Name = name;
                Slug = slug;
                MetalMax = metalMax;
                SmoothMin = smoothMin;
                SmoothMax = smoothMax;
            }
        }

        // Calibrated Gloss Automotive Clearcoat finishes (Brosuba Pandora DTT anti-shimmer smoothness spec!)
        // MaskMap R encodes exact metallic per material zone (0.05 gloss paint, 0.88 dark M6 bolt, 0.96 raw BB lip).
        // MaskMap A encodes exact smoothness per zone (0.98 gloss enamel, 0.42 shadowed cut wall, 0.12 dark steerer).
        private static readonly ColorSpec[] Colors =
        {
            new ColorSpec("Turquoise", "cyan",  0.96f, 0.14f, 0.78f),
            new ColorSpec("White",     "white", 0.96f, 0.14f, 0.76f),
        };

        // Exact computed Unity Frame-Local Space anchors (HT vertical +Y centered at origin, 74.5 deg HTA / 71.0 deg STA)
        private static readonly Vector3 ForksAnchorPos = new Vector3(0.0000f, -0.0585f, 0.0000f);
        private static readonly Vector3 HeadsetAnchorPos = new Vector3(0.0000f, 0.0585f, 0.0000f);
        private static readonly Vector3 BBAnchorPos = new Vector3(0.0000f, -0.1997f, -0.4852f);
        private static readonly Vector3 SeatClampAnchorPos = new Vector3(0.0000f, 0.0458f, -0.5003f);
        private static readonly Vector3 SeatPostAnchorPos = new Vector3(0.0000f, 0.0458f, -0.5003f);
        private static readonly Vector3 RearWheelAnchorPos = new Vector3(0.0000f, -0.1420f, -0.8297f);

        [MenuItem("Tools/Luuke42/Build Stoln E-Train Frame Pack")]
        public static void BuildAndExportAll()
        {
            var report = new StringBuilder();
            report.AppendLine("=== Stoln E-Train 20.75\" Chromoly BMX Street Frame Build & Validation Report ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");
            Debug.Log("[StolnETrainBuilder] === Starting StolnETrainFramePack 2-Colorway Pack Build ===");

            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");

            foreach (var d in new[] { FbxDir, TexDir, MatDir, PrefabDir, IconDir })
                CleanAssetFolder(d);
            EnsureDir("Assets/Content");
            Directory.CreateDirectory(ExportRoot);
            Directory.CreateDirectory(Path.GetDirectoryName(ReportPath));

            // 1. Copy base FBX, PBR textures, 2 transparent shop icons, and 1920x1080 cover
            CopyFileSet(Path.Combine(SourceRoot, "fbx"), FbxDir, "*.fbx");
            CopyFileSet(Path.Combine(SourceRoot, "icons"), IconDir, "BMX_Frame_Stoln_ETrain_*_Icon.png");
            CopyFileSet(Path.Combine(SourceRoot, "textures"), TexDir, "stoln_etrain_*.png");

            var coverSrc = Path.Combine(SourceRoot, "output", "StolnETrainFramePack_cover_1920x1080.png");
            if (!File.Exists(coverSrc))
                throw new FileNotFoundException($"Missing cover screenshot: {coverSrc}");
            File.Copy(coverSrc, Path.GetFullPath(CoverAssetPath), true);

            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            // 2. Configure TextureImporters strictly within MashBox SDK pack budget (<= 5.0 MB textures, <= 3.0 MB bundle)
            ConfigureTexture($"{TexDir}/stoln_etrain_nrm.png", isNormal: true, srgb: false, maxSize: 512);
            ConfigureTexture($"{TexDir}/stoln_etrain_mask.png", isNormal: false, srgb: false, maxSize: 256);

            foreach (var c in Colors)
            {
                ConfigureTexture($"{TexDir}/stoln_etrain_{c.Slug}_alb.png", isNormal: false, srgb: true, maxSize: 1024);

                var iconPath = $"{IconDir}/{BasePrefix}_{c.Name}_Icon.png";
                var imp = AssetImporter.GetAtPath(iconPath) as TextureImporter;
                if (imp != null)
                {
                    imp.textureType = TextureImporterType.Sprite;
                    imp.spriteImportMode = SpriteImportMode.Single;
                    imp.alphaIsTransparency = true;
                    imp.mipmapEnabled = false;
                    imp.maxTextureSize = 256;
                    imp.textureCompression = TextureImporterCompression.Compressed;
                    imp.SaveAndReimport();
                }
            }

            var coverImp = AssetImporter.GetAtPath(CoverAssetPath) as TextureImporter;
            if (coverImp != null)
            {
                coverImp.textureType = TextureImporterType.Default;
                coverImp.sRGBTexture = true;
                coverImp.mipmapEnabled = false;
                coverImp.maxTextureSize = 2048;
                coverImp.textureCompression = TextureImporterCompression.CompressedHQ;
                coverImp.SaveAndReimport();
            }

            // 3. Configure FBX ModelImporter & record exact imported Unity mesh stats + bounds
            var fbxPath = $"{FbxDir}/{BaseFbxName}";
            var mi = AssetImporter.GetAtPath(fbxPath) as ModelImporter;
            if (mi == null)
                throw new FileNotFoundException($"Missing FBX: {fbxPath}");

            mi.importAnimation = false;
            mi.animationType = ModelImporterAnimationType.None;
            mi.isReadable = false;
            mi.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
            mi.globalScale = 1f;
            mi.importBlendShapes = false;
            mi.importNormals = ModelImporterNormals.Import;
            mi.importTangents = ModelImporterTangents.CalculateMikk;
            mi.SaveAndReimport();

            var srcGo = AssetDatabase.LoadAssetAtPath<GameObject>(fbxPath);
            if (srcGo == null)
                throw new InvalidOperationException($"Failed to load FBX asset: {fbxPath}");
            var srcMf = srcGo.GetComponentInChildren<MeshFilter>(true);
            if (srcMf == null || srcMf.sharedMesh == null)
                throw new InvalidOperationException($"No MeshFilter/sharedMesh inside {fbxPath}");

            var mesh = srcMf.sharedMesh;
            var b = mesh.bounds;
            string meshStats = $"Mesh: {BasePrefix} | verts={mesh.vertexCount} | tris={mesh.triangles.Length / 3} | bounds=min({b.min.x:F4},{b.min.y:F4},{b.min.z:F4}) max({b.max.x:F4},{b.max.y:F4},{b.max.z:F4})";
            Debug.Log("[StolnETrainBuilder] " + meshStats);
            report.AppendLine(meshStats);
            report.AppendLine("Anchors (Unity Frame-Local Space):");
            report.AppendLine($"  Forks_Anchor     : ({ForksAnchorPos.x:F4}, {ForksAnchorPos.y:F4}, {ForksAnchorPos.z:F4}) rot=(0,0,0)");
            report.AppendLine($"  Headset_Anchor   : ({HeadsetAnchorPos.x:F4}, {HeadsetAnchorPos.y:F4}, {HeadsetAnchorPos.z:F4}) rot=(0,0,0)");
            report.AppendLine($"  BB_Anchor        : ({BBAnchorPos.x:F4}, {BBAnchorPos.y:F4}, {BBAnchorPos.z:F4}) rot=(15.5,0,0)");
            report.AppendLine($"  SeatClamp_Anchor : ({SeatClampAnchorPos.x:F4}, {SeatClampAnchorPos.y:F4}, {SeatClampAnchorPos.z:F4}) rot=(-3.5,0,0)");
            report.AppendLine($"  SeatPost_Anchor  : ({SeatPostAnchorPos.x:F4}, {SeatPostAnchorPos.y:F4}, {SeatPostAnchorPos.z:F4}) rot=(-3.5,0,0)");
            report.AppendLine($"  RearWheel_Anchor : ({RearWheelAnchorPos.x:F4}, {RearWheelAnchorPos.y:F4}, {RearWheelAnchorPos.z:F4}) rot=(0,0,0)");

            // Log estimated texture sizes
            report.AppendLine("Textures:");
            long totalTexBytes = 0;
            foreach (var tp in new[]
            {
                $"{TexDir}/stoln_etrain_cyan_alb.png",
                $"{TexDir}/stoln_etrain_white_alb.png",
                $"{TexDir}/stoln_etrain_nrm.png",
                $"{TexDir}/stoln_etrain_mask.png",
            })
            {
                var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(tp);
                long est = tex != null ? ContentPackValidator.EstimateTextureSizeBytes(tex) : 0;
                totalTexBytes += est;
                report.AppendLine($"  {Path.GetFileName(tp),-32} {(tex != null ? $"{tex.width}x{tex.height}" : "MISSING"),-10} est={est / (1024f * 1024f):F3} MB");
            }
            float totalTexMB = totalTexBytes / (1024f * 1024f);
            report.AppendLine($"Total Estimated Texture Data: {totalTexMB:F3} MB / 5.000 MB (Est. Bundle: {totalTexMB * 0.8f:F3} MB / 3.000 MB)");

            // 4. Create 2 calibrated anti-shimmer MG_Vehicle materials & 2 validated Prefabs
            var templateMat = AssetDatabase.LoadAssetAtPath<Material>(VehicleTemplatePath);
            var vehicleShader = Shader.Find("MGShaders/HDRP/Lit/MG_Vehicle");
            if (templateMat == null && vehicleShader == null)
                throw new InvalidOperationException("Neither MG_Vehicle_Template.mat nor shader MGShaders/HDRP/Lit/MG_Vehicle found!");

            var prefabs = new List<GameObject>();
            var icons = new List<Texture2D>();
            var prefabPathsBySlug = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);

            foreach (var c in Colors)
            {
                string itemName = $"{BasePrefix}_{c.Name}";
                string matName = $"StolnETrain_{c.Name}_Mat";
                var mat = MakeVehicleMat(
                    matName,
                    templateMat,
                    vehicleShader,
                    $"{TexDir}/stoln_etrain_{c.Slug}_alb.png",
                    $"{TexDir}/stoln_etrain_nrm.png",
                    $"{TexDir}/stoln_etrain_mask.png",
                    c);

                // Root GO has NO MeshFilter/MeshRenderer and NO Animator; mesh sits on child "Mesh"
                var root = new GameObject(itemName);
                root.transform.localPosition = Vector3.zero;
                root.transform.localRotation = Quaternion.identity;
                root.transform.localScale = Vector3.one;

                var meshChild = new GameObject("Mesh");
                meshChild.transform.SetParent(root.transform, false);
                meshChild.transform.localPosition = Vector3.zero;
                meshChild.transform.localRotation = Quaternion.identity;
                meshChild.transform.localScale = Vector3.one;
                meshChild.AddComponent<MeshFilter>().sharedMesh = mesh;
                meshChild.AddComponent<MeshRenderer>().sharedMaterials = new[] { mat };

                AddFrameAnchors(root.transform);

                var prefabPath = $"{PrefabDir}/{itemName}.prefab";
                var saved = PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
                UnityEngine.Object.DestroyImmediate(root);
                prefabs.Add(saved);
                prefabPathsBySlug[c.Slug] = prefabPath;

                var iconTex = AssetDatabase.LoadAssetAtPath<Texture2D>($"{IconDir}/{itemName}_Icon.png");
                if (iconTex != null) icons.Add(iconTex);
            }
            AssetDatabase.SaveAssets();

            // 5. Create/update ContentPackDefinition
            var pack = AssetDatabase.LoadAssetAtPath<ContentPackDefinition>(PackAssetPath);
            if (pack == null)
            {
                pack = ScriptableObject.CreateInstance<ContentPackDefinition>();
                AssetDatabase.CreateAsset(pack, PackAssetPath);
            }
            pack.PackGroup = PackName;
            pack.PublisingToGameName = "BMXS";
            pack.SetPublishTargetGame("BMXS");
            pack.summary = "Photorealistic 1:1 Stoln E-Train 20.75\" Chromoly Street BMX Frame with 3D cut-through serif 'S' headtube, side gyro holes, forward-facing integrated seat clamp, TIG welds & 2 glossy clearcoat finishes (Cyan & White).";
            pack.mainScreenshot = AssetDatabase.LoadAssetAtPath<Texture2D>(CoverAssetPath);
            pack._items = prefabs;
            pack._icons = icons;
            pack.BuildToCustomFolder = false;
            EditorUtility.SetDirty(pack);
            AssetDatabase.SaveAssets();

            // 6. Strict SDK validation: assert 0 Errors, 0 Warnings!
            var rules = AssetDatabase.LoadAssetAtPath<ContentValidationRules>(ValidationRulesPath);
            var issues = ContentPackValidator.ValidatePack(pack, rules);
            int errCount = 0;
            int warnCount = 0;
            report.AppendLine("Validation Issues:");
            foreach (var iss in issues)
            {
                string line = $"  [{iss.severity}] {iss.message}";
                report.AppendLine(line);
                if (iss.severity == ContentPackValidator.Severity.Error)
                {
                    errCount++;
                    Debug.LogError("[StolnETrainValidator ERROR] " + iss.message);
                }
                else if (iss.severity == ContentPackValidator.Severity.Warning)
                {
                    warnCount++;
                    Debug.LogWarning("[StolnETrainValidator WARNING] " + iss.message);
                }
                else
                {
                    Debug.Log("[StolnETrainValidator INFO] " + iss.message);
                }
            }
            report.AppendLine($"Validation Summary: Errors={errCount}, Warnings={warnCount}, Total={issues.Count}");
            if (errCount > 0 || warnCount > 0)
            {
                File.WriteAllText(ReportPath, report.ToString());
                throw new InvalidOperationException($"ContentPackValidator failed: Errors={errCount}, Warnings={warnCount}. See {ReportPath}");
            }
            Debug.Log("[StolnETrainBuilder] ContentPackValidator PASSED with 0 Errors, 0 Warnings! (2 colorways)");

            // 7. Build Addressables pack BEFORE calling NewScene()
            var oldBuilt = Path.Combine(ExportRoot, PackName);
            if (Directory.Exists(oldBuilt))
                Directory.Delete(oldBuilt, true);

            var opts = new AddressablesPackBuilder.BuildOptions
            {
                disableOtherGroups = true,
                enableRemoteCatalog = true,
                writeManifestJson = true,
                setPlayerVersionOverride = true,
                forceLocalPaths = true,
                sessionRemoteBuildRootOverride = ExportRoot,
            };
            string builtPackName = pack.name;
            AddressablesPackBuilder.BuildPack(pack, opts);

            // 8. Dual-install cleanly into Steam Local Custom & Documents Customization (NEVER touch other packs!)
            var builtFolder = Path.Combine(ExportRoot, builtPackName);
            if (!Directory.Exists(builtFolder))
                throw new DirectoryNotFoundException($"Expected Addressables output folder not found: {builtFolder}");

            foreach (var installTarget in new[] { GameInstallDir, DocsInstallDir })
            {
                if (Directory.Exists(installTarget))
                    Directory.Delete(installTarget, true);
                CopyDirectoryRecursive(builtFolder, installTarget);

                long totalBytes = 0;
                int fileCount = 0;
                foreach (var f in Directory.GetFiles(installTarget, "*", SearchOption.AllDirectories))
                {
                    totalBytes += new FileInfo(f).Length;
                    fileCount++;
                }
                string installLine = $"Installed: {installTarget} ({fileCount} files, {totalBytes} bytes)";
                Debug.Log("[StolnETrainBuilder] " + installLine);
                report.AppendLine(installLine);
            }

            // 9. Render calibrated Unity HDRP Studio & 4-Panel Detail Verification Previews
            string previewPath = Path.Combine(ExportRoot, "hdrp_stoln_etrain_preview.png");
            string detailsPath = Path.Combine(ExportRoot, "hdrp_stoln_etrain_details.png");
            RenderHdrpPreviews(prefabPathsBySlug, previewPath, detailsPath);
            report.AppendLine($"HDRP Dual-Colorway Preview: {previewPath}");
            report.AppendLine($"HDRP 4-Panel Detail Sheet : {detailsPath}");

            File.WriteAllText(ReportPath, report.ToString());
            Debug.Log("[StolnETrainBuilder] === StolnETrainFramePack Build, Dual-Install & HDRP Verification COMPLETE ===");
        }

        private static void AddFrameAnchors(Transform root)
        {
            AddChild(root, "Forks_Anchor", ForksAnchorPos, Quaternion.identity);
            AddChild(root, "Headset_Anchor", HeadsetAnchorPos, Quaternion.identity);
            AddChild(root, "BB_Anchor", BBAnchorPos, Quaternion.Euler(15.5f, 0f, 0f));
            AddChild(root, "SeatClamp_Anchor", SeatClampAnchorPos, Quaternion.Euler(-3.5f, 0f, 0f));
            AddChild(root, "SeatPost_Anchor", SeatPostAnchorPos, Quaternion.Euler(-3.5f, 0f, 0f));
            var rw = AddChild(root, "RearWheel_Anchor", RearWheelAnchorPos, Quaternion.identity);
            AddChild(rw, "Rear_Left_Peg_Anchor", new Vector3(-0.0565f, 0f, 0f), Quaternion.LookRotation(Vector3.left, Vector3.up));
            AddChild(rw, "Rear_Right_Peg_Anchor", new Vector3(0.0570f, 0f, 0f), Quaternion.LookRotation(Vector3.right, Vector3.up));
            AddChild(rw, "Rear_Left_HubGuard_Anchor", new Vector3(-0.0517f, 0f, 0f), Quaternion.LookRotation(Vector3.left, Vector3.up));
            AddChild(rw, "Rear_Right_HubGuard_Anchor", new Vector3(0.0517f, 0f, 0f), Quaternion.LookRotation(Vector3.right, Vector3.up));
        }

        private static Transform AddChild(Transform parent, string name, Vector3 localPos, Quaternion localRot)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localRotation = localRot;
            go.transform.localScale = Vector3.one;
            return go.transform;
        }

        private static void SetupHdrpStudioLighting()
        {
            CreateDirectionalLight("KeyLight", Quaternion.Euler(34f, -135f, 0f), new Color(1.0f, 0.99f, 0.96f), 12000f, true);
            CreateDirectionalLight("FillLight", Quaternion.Euler(22f, 125f, 0f), new Color(0.88f, 0.93f, 1.0f), 4500f, false);
            CreateDirectionalLight("RimLight", Quaternion.Euler(20f, 32f, 0f), new Color(0.96f, 0.98f, 1.0f), 6500f, false);
            CreateDirectionalLight("UnderFill", Quaternion.Euler(-60f, -160f, 0f), new Color(0.94f, 0.96f, 1.0f), 4800f, false);

            var volGo = new GameObject("StudioVolume");
            var vol = volGo.AddComponent<Volume>();
            vol.isGlobal = true;
            var profile = ScriptableObject.CreateInstance<VolumeProfile>();

            var visEnv = profile.Add<VisualEnvironment>(true);
            visEnv.skyType.overrideState = true;
            visEnv.skyType.value = (int)SkyType.Gradient;
            visEnv.skyAmbientMode.overrideState = true;
            visEnv.skyAmbientMode.value = SkyAmbientMode.Dynamic;

            var gradSky = profile.Add<GradientSky>(true);
            gradSky.top.overrideState = true;
            gradSky.top.value = new Color(0.84f, 0.87f, 0.91f, 1f);
            gradSky.middle.overrideState = true;
            gradSky.middle.value = new Color(0.64f, 0.67f, 0.72f, 1f);
            gradSky.bottom.overrideState = true;
            gradSky.bottom.value = new Color(0.36f, 0.38f, 0.42f, 1f);
            gradSky.skyIntensityMode.overrideState = true;
            gradSky.skyIntensityMode.value = SkyIntensityMode.Exposure;
            gradSky.exposure.overrideState = true;
            gradSky.exposure.value = 9.5f;

            var exposure = profile.Add<Exposure>(true);
            exposure.mode.overrideState = true;
            exposure.mode.value = ExposureMode.Fixed;
            exposure.fixedExposure.overrideState = true;
            exposure.fixedExposure.value = 9.0f;

            var tone = profile.Add<Tonemapping>(true);
            tone.mode.overrideState = true;
            tone.mode.value = TonemappingMode.ACES;

            var bloom = profile.Add<Bloom>(true);
            bloom.intensity.overrideState = true;
            bloom.intensity.value = 0f;

            vol.sharedProfile = profile;
        }

        private static Texture2D RenderCamToTexture(Vector3 pos, Vector3 target, Vector3 up, float fov, int width, int height, Color bg)
        {
            var camGo = new GameObject("HdrpPreviewCam");
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = fov;
            cam.nearClipPlane = 0.01f;
            cam.farClipPlane = 20f;
            camGo.transform.position = pos;
            camGo.transform.LookAt(target, up);
            var hdCam = camGo.AddComponent<HDAdditionalCameraData>();
            hdCam.clearColorMode = HDAdditionalCameraData.ClearColorMode.Color;
            hdCam.backgroundColorHDR = bg;

            var rt = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32);
            rt.Create();
            cam.targetTexture = rt;
            cam.Render();
            cam.Render();

            RenderTexture.active = rt;
            var tex = new Texture2D(width, height, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, width, height), 0, 0);
            tex.Apply();

            RenderTexture.active = null;
            cam.targetTexture = null;
            rt.Release();
            UnityEngine.Object.DestroyImmediate(rt);
            UnityEngine.Object.DestroyImmediate(camGo);
            return tex;
        }

        private static void RenderHdrpPreviews(Dictionary<string, string> prefabPaths, string previewOutPath, string detailsOutPath)
        {
            var bgCol = new Color(0.09f, 0.10f, 0.12f, 1f);

            // --- RENDER 1: Dual Gloss Colorway Calibrated Unity HDRP Showcase (Cyan & White) ---
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            SetupHdrpStudioLighting();

            var floor = GameObject.CreatePrimitive(PrimitiveType.Plane);
            floor.name = "StudioFloor";
            floor.transform.position = new Vector3(0f, -0.37f, -0.35f);
            floor.transform.localScale = new Vector3(4.0f, 1f, 4.0f);
            var litShader = Shader.Find("HDRP/Lit");
            if (litShader != null)
            {
                var floorMat = new Material(litShader);
                floorMat.SetColor("_BaseColor", new Color(0.13f, 0.14f, 0.16f, 1f));
                floorMat.SetFloat("_Smoothness", 0.30f);
                var mr = floor.GetComponent<MeshRenderer>();
                if (mr != null) mr.sharedMaterial = floorMat;
            }

            // Stage White foreground-right + Cyan staggered cleanly left-behind in Level Bike Space (-15.5 deg X)
            var placements = new[]
            {
                ("white",  0.30f,  0.16f, -15f),
                ("cyan",  -0.30f, -0.16f,  12f),
            };
            foreach (var (slug, xOff, zOff, yaw) in placements)
            {
                var pf = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths[slug]);
                var inst = UnityEngine.Object.Instantiate(pf);
                inst.transform.position = new Vector3(xOff, 0.0f, zOff);
                inst.transform.rotation = Quaternion.Euler(-15.5f, yaw, 0f);
            }

            var texLineup = RenderCamToTexture(
                new Vector3(1.28f, 0.30f, 1.32f),
                new Vector3(0.00f, -0.12f, -0.26f),
                Vector3.up,
                31f,
                1920,
                1080,
                bgCol);
            File.WriteAllBytes(previewOutPath, texLineup.EncodeToPNG());
            UnityEngine.Object.DestroyImmediate(texLineup);
            Debug.Log($"[StolnETrainBuilder] Rendered HDRP dual-colorway preview -> {previewOutPath}");

            // --- RENDER 2: 4-Panel Calibrated Unity HDRP Detail Closeups (1920x1080 = 2x2 grid of 960x540) ---
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            SetupHdrpStudioLighting();

            var pfWhite = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths["white"]);
            var heroW = UnityEngine.Object.Instantiate(pfWhite);
            heroW.transform.position = Vector3.zero;
            heroW.transform.rotation = Quaternion.identity;

            // Top-Left (960x540): Headtube Front 3/4 — Bold Serif "S" Cut-Through + 3 Cable Guides (user_ref06!)
            var texS = RenderCamToTexture(
                new Vector3(-0.065f, 0.004f, 0.255f),
                new Vector3(-0.010f, -0.002f, -0.020f),
                Vector3.up,
                32f,
                960,
                540,
                bgCol);

            // Top-Right (960x540): Headtube Side — 2 Vertical Gyro Holes + Wrap-Around TT/DT Gussets (user_ref05!)
            heroW.transform.rotation = Quaternion.Euler(-15.5f, 0f, 0f);
            var texGyro = RenderCamToTexture(
                new Vector3(0.305f, 0.006f, 0.075f),
                new Vector3(0.0f, -0.006f, -0.036f),
                Vector3.up,
                32f,
                960,
                540,
                bgCol);

            // Bottom-Left (960x540): Forward-Facing Integrated Seat Clamp + Bridge + Clean Seatstay Top & Underside Boss (user_ref08!)
            Vector3 stW = heroW.transform.TransformPoint(SeatClampAnchorPos);
            var texClamp = RenderCamToTexture(
                new Vector3(0.385f, stW.y + 0.030f, stW.z + 0.032f),
                new Vector3(0.0f, stW.y - 0.056f, stW.z - 0.042f),
                Vector3.up,
                35f,
                960,
                540,
                bgCol);

            UnityEngine.Object.DestroyImmediate(heroW);

            // Bottom-Right (960x540): Gloss Tiffany Cyan — Spanish BB + Smooth S-Bend Stays + Underside U-Brake Bosses + 14mm Dropouts!
            var pfCyan = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths["cyan"]);
            var heroC = UnityEngine.Object.Instantiate(pfCyan);
            heroC.transform.position = Vector3.zero;
            heroC.transform.rotation = Quaternion.Euler(-15.5f, 0f, 0f);
            Vector3 bbW = heroC.transform.TransformPoint(BBAnchorPos);
            Vector3 rwW = heroC.transform.TransformPoint(RearWheelAnchorPos);
            Vector3 rearMid = Vector3.Lerp(bbW, rwW, 0.50f);
            var texCyanRear = RenderCamToTexture(
                new Vector3(0.51f, rearMid.y + 0.13f, rearMid.z - 0.17f),
                new Vector3(0.0f, rearMid.y + 0.03f, rearMid.z + 0.01f),
                Vector3.up,
                37f,
                960,
                540,
                bgCol);

            // Unity Texture2D.SetPixels origin (0,0) is BOTTOM-LEFT!
            var comp = new Texture2D(1920, 1080, TextureFormat.RGB24, false);
            comp.SetPixels(0,   540, 960, 540, texS.GetPixels());         // Top-Left: Front "S" + Cable Guides
            comp.SetPixels(960, 540, 960, 540, texGyro.GetPixels());      // Top-Right: Side Gyro Holes + Gussets
            comp.SetPixels(0,   0,   960, 540, texClamp.GetPixels());     // Bottom-Left: Forward Seat Clamp + Bridge
            comp.SetPixels(960, 0,   960, 540, texCyanRear.GetPixels());  // Bottom-Right: Cyan Rear Triangle & BB
            comp.Apply();
            File.WriteAllBytes(detailsOutPath, comp.EncodeToPNG());

            UnityEngine.Object.DestroyImmediate(texS);
            UnityEngine.Object.DestroyImmediate(texGyro);
            UnityEngine.Object.DestroyImmediate(texClamp);
            UnityEngine.Object.DestroyImmediate(texCyanRear);
            UnityEngine.Object.DestroyImmediate(comp);
            Debug.Log($"[StolnETrainBuilder] Rendered 4-panel HDRP detail closeups -> {detailsOutPath}");
        }

        private static void CreateDirectionalLight(string name, Quaternion rot, Color color, float intensity, bool shadows)
        {
            var go = new GameObject(name);
            go.transform.rotation = rot;
            var l = go.AddComponent<Light>();
            l.type = LightType.Directional;
            l.color = color;
            l.intensity = intensity;
            l.shadows = shadows ? LightShadows.Soft : LightShadows.None;
            var hd = go.AddComponent<HDAdditionalLightData>();
            hd.intensity = intensity;
            hd.lightUnit = LightUnit.Lux;
            hd.EnableShadows(shadows);
        }

        private static Material MakeVehicleMat(string name, Material templateMat, Shader fallbackShader, string albPath, string nrmPath, string maskPath, ColorSpec c)
        {
            var path = $"{MatDir}/{name}.mat";
            if (AssetDatabase.LoadAssetAtPath<Material>(path) != null)
                AssetDatabase.DeleteAsset(path);

            Material mat;
            if (templateMat != null)
                mat = new Material(templateMat) { name = name };
            else
                mat = new Material(fallbackShader) { name = name };
            AssetDatabase.CreateAsset(mat, path);

            // Clear ALL unused template texture slots so validator never counts hidden template maps!
            foreach (var unusedSlot in new[] { "_CoatMaskMap", "_DetailColorMap", "_DetailMap", "_EmissiveColorMap", "_StickerMap" })
            {
                if (mat.HasProperty(unusedSlot)) mat.SetTexture(unusedSlot, null);
            }

            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", Color.white);
            if (mat.HasProperty("_MetallicRemapMin")) mat.SetFloat("_MetallicRemapMin", 0f);
            if (mat.HasProperty("_MetallicRemapMax")) mat.SetFloat("_MetallicRemapMax", c.MetalMax);
            if (mat.HasProperty("_SmoothnessRemapMin")) mat.SetFloat("_SmoothnessRemapMin", c.SmoothMin);
            if (mat.HasProperty("_SmoothnessRemapMax")) mat.SetFloat("_SmoothnessRemapMax", c.SmoothMax);
            if (mat.HasProperty("_AORemapMin")) mat.SetFloat("_AORemapMin", 0f);
            if (mat.HasProperty("_AORemapMax")) mat.SetFloat("_AORemapMax", 1f);
            if (mat.HasProperty("_NormalStrength")) mat.SetFloat("_NormalStrength", 0.62f);
            if (mat.HasProperty("_DetailAlbedoScale")) mat.SetFloat("_DetailAlbedoScale", 0f);
            if (mat.HasProperty("_DetailNormalScale")) mat.SetFloat("_DetailNormalScale", 0f);
            if (mat.HasProperty("_DetailSmoothnessScale")) mat.SetFloat("_DetailSmoothnessScale", 0f);
            // Brosuba Pandora DTT anti-shimmer smooth clearcoat fix: disable dual-lobe clearcoat sparkle + enable Geometric Specular AA!
            if (mat.HasProperty("_ClearCoatEnabled")) mat.SetFloat("_ClearCoatEnabled", 0f);
            if (mat.HasProperty("_CoatMaskStrength")) mat.SetFloat("_CoatMaskStrength", 0f);
            mat.DisableKeyword("_MATERIAL_FEATURE_CLEAR_COAT");
            if (mat.HasProperty("_EnableGeometricSpecularAA")) mat.SetFloat("_EnableGeometricSpecularAA", 1f);
            if (mat.HasProperty("_SpecularAAScreenSpaceVariance")) mat.SetFloat("_SpecularAAScreenSpaceVariance", 0.32f);
            if (mat.HasProperty("_SpecularAAThreshold")) mat.SetFloat("_SpecularAAThreshold", 0.16f);
            if (mat.HasProperty("_StickerBlend")) mat.SetFloat("_StickerBlend", 0f);
            if (mat.HasProperty("_OilSlickStrength")) mat.SetFloat("_OilSlickStrength", 0f);

            var ta = AssetDatabase.LoadAssetAtPath<Texture2D>(albPath);
            if (ta != null && mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", ta);
            var tn = AssetDatabase.LoadAssetAtPath<Texture2D>(nrmPath);
            if (tn != null && mat.HasProperty("_NormalMap")) { mat.SetTexture("_NormalMap", tn); mat.EnableKeyword("_NORMALMAP"); }
            var tm = AssetDatabase.LoadAssetAtPath<Texture2D>(maskPath);
            if (tm != null && mat.HasProperty("_MaskMap")) { mat.SetTexture("_MaskMap", tm); mat.EnableKeyword("_MASKMAP"); }

            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static void ConfigureTexture(string assetPath, bool isNormal, bool srgb, int maxSize)
        {
            var imp = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (imp == null) return;
            imp.textureType = isNormal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            imp.sRGBTexture = !isNormal && srgb;
            imp.maxTextureSize = maxSize;
            imp.mipmapEnabled = true;
            imp.filterMode = FilterMode.Trilinear;
            imp.anisoLevel = 16;
            imp.mipMapBias = 0.0f;
            imp.textureCompression = TextureImporterCompression.CompressedHQ;
            imp.SaveAndReimport();
        }

        private static void CleanAssetFolder(string assetDir)
        {
            var full = Path.GetFullPath(assetDir);
            if (Directory.Exists(full))
            {
                foreach (var f in Directory.GetFiles(full))
                {
                    if (!f.EndsWith(".meta", StringComparison.OrdinalIgnoreCase))
                        File.Delete(f);
                }
            }
            Directory.CreateDirectory(full);
        }

        private static void EnsureDir(string assetDir) => Directory.CreateDirectory(Path.GetFullPath(assetDir));

        private static void CopyFileSet(string srcDir, string dstAssetDir, string pattern)
        {
            if (!Directory.Exists(srcDir)) return;
            var dstFull = Path.GetFullPath(dstAssetDir);
            Directory.CreateDirectory(dstFull);
            foreach (var src in Directory.GetFiles(srcDir, pattern))
                File.Copy(src, Path.Combine(dstFull, Path.GetFileName(src)), true);
        }

        private static void CopyDirectoryRecursive(string srcDir, string dstDir)
        {
            Directory.CreateDirectory(dstDir);
            foreach (var f in Directory.GetFiles(srcDir))
                File.Copy(f, Path.Combine(dstDir, Path.GetFileName(f)), true);
            foreach (var sub in Directory.GetDirectories(srcDir))
                CopyDirectoryRecursive(sub, Path.Combine(dstDir, Path.GetFileName(sub)));
        }
    }
}
#endif
