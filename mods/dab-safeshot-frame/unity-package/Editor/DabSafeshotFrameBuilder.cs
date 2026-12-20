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

namespace Luuke42.DabSafeshotFrame.Editor
{
    /// <summary>
    /// Stages, validates (ContentPackValidator: 0 Errors, 0 Warnings), builds Addressables,
    /// dual-installs byte-identically to BMX Streets Steam Local Custom & Documents Customization,
    /// and renders calibrated HDRP multi-angle studio, bright outdoor daylight (95,000 lux + sky IBL, EV 13.5),
    /// vanilla bike-fit, and macro closeup previews for the DAB Safeshot (BSD Sureshot) 21.0" Dark Blue Chromoly BMX Frame:
    ///   - BMX_Frame_DAB_Safeshot_Blue (Deep Dark Navy-Royal Blue / Dunkelblau satin powder-coat)
    /// </summary>
    public static class DabSafeshotFrameBuilder
    {
        private const string SourceRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/dab-safeshot-frame";
        private const string AssetRoot = "Assets/DabSafeshotFramePack";
        private const string FbxDir = AssetRoot + "/FBX";
        private const string TexDir = AssetRoot + "/Textures";
        private const string MatDir = AssetRoot + "/Materials";
        private const string PrefabDir = AssetRoot + "/Prefabs";
        private const string IconDir = AssetRoot + "/Icons";
        private const string CoverAssetPath = AssetRoot + "/DabSafeshotFramePack_cover_1920x1080.png";
        private const string PackAssetPath = "Assets/Content/DabSafeshotFramePack.asset";
        private const string ExportRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/dab-safeshot-frame/output";
        private const string SteamInstallDir = "C:/Program Files (x86)/Steam/steamapps/common/BMX Streets/BMX Streets_Data/StreamingAssets/Addressables/Customization/Local Custom/DabSafeshotFramePack";
        private const string DocsInstallDir = "C:/Users/roese/Documents/BMX Streets/Customization/DabSafeshotFramePack";
        private const string ReportPath = "C:/Users/roese/Documents/Modding/MashBoxMapsProject/LocalMapBuilds/dab_safeshot_build_report.txt";
        private const string VehicleTemplatePath = "Packages/com.mg.mashbox.sdk/Shaders/HDRP/Lit/Vehicle/Resources/MG_Vehicle_Template.mat";
        private const string ValidationRulesPath = "Packages/com.mg.mashbox.sdk/ContentTools/ContentValidationRules.asset";
        private const string VanillaBmxRoot = "Packages/com.mg.mashbox.sdk/Runtime/Vehicles/BMX";

        private const string PackName = "DabSafeshotFramePack";
        private const string ItemName = "BMX_Frame_DAB_Safeshot_Blue";
        private const string BaseFbxName = "BMX_Frame_DAB_Safeshot.fbx";
        private const int MaxUnityVerts = 18000;
        private const float MaxEstBundleMB = 3.00f;

        // Exact computed Unity Frame-Local Space anchors (HT vertical +Y centered at origin, 75.0 deg HTA / 71.0 deg STA)
        private static readonly Vector3 ForksAnchorPos = new Vector3(0.0000f, -0.0580f, 0.0000f);
        private static readonly Vector3 HeadsetAnchorPos = new Vector3(0.0000f, 0.0580f, 0.0000f);
        private static readonly Vector3 BBAnchorPos = new Vector3(0.0000f, -0.2086f, -0.4891f);
        private static readonly Vector3 SeatClampAnchorPos = new Vector3(0.0000f, 0.0617f, -0.5080f);
        private static readonly Vector3 SeatPostAnchorPos = new Vector3(0.0000f, 0.0617f, -0.5080f);
        private static readonly Vector3 RearWheelAnchorPos = new Vector3(0.0000f, -0.1500f, -0.8244f);

        [MenuItem("Tools/Luuke42/Build DAB Safeshot Frame Pack")]
        public static void BuildAndExportAll()
        {
            var report = new StringBuilder();
            report.AppendLine("=== DAB Safeshot (BSD Sureshot) Blue 21.0\" BMX Frame Build & Validation Report ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");
            Debug.Log("[DabSafeshotBuilder] === Starting DabSafeshotFramePack Build ===");

            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");

            foreach (var d in new[] { FbxDir, TexDir, MatDir, PrefabDir, IconDir })
                CleanAssetFolder(d);
            EnsureDir("Assets/Content");
            Directory.CreateDirectory(ExportRoot);
            Directory.CreateDirectory(Path.GetDirectoryName(ReportPath));

            // 1. Copy base FBX, PBR textures, 512x512 transparent shop icon, and 1920x1080 cover
            CopyFileSet(Path.Combine(SourceRoot, "fbx"), FbxDir, "*.fbx");
            CopyFileSet(Path.Combine(SourceRoot, "icons"), IconDir, "BMX_Frame_DAB_Safeshot_Blue_Icon.png");
            CopyFileSet(Path.Combine(SourceRoot, "textures"), TexDir, "dab_safeshot_*.png");

            var coverSrc = Path.Combine(SourceRoot, "output", "DabSafeshotFramePack_cover_1920x1080.png");
            if (!File.Exists(coverSrc))
                throw new FileNotFoundException($"Missing cover screenshot: {coverSrc}");
            File.Copy(coverSrc, Path.GetFullPath(CoverAssetPath), true);

            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            // 2. Configure TextureImporters strictly within MashBox SDK budget (<= 4.0 MB item, estBundleMB <= 3.00 MB)
            ConfigureTexture($"{TexDir}/dab_safeshot_blue_alb.png", isNormal: false, srgb: true, maxSize: 1024);
            ConfigureTexture($"{TexDir}/dab_safeshot_nrm.png", isNormal: true, srgb: false, maxSize: 1024);
            ConfigureTexture($"{TexDir}/dab_safeshot_mask.png", isNormal: false, srgb: false, maxSize: 512);

            var iconPath = $"{IconDir}/{ItemName}_Icon.png";
            var iconImp = AssetImporter.GetAtPath(iconPath) as TextureImporter;
            if (iconImp != null)
            {
                iconImp.textureType = TextureImporterType.Sprite;
                iconImp.spriteImportMode = SpriteImportMode.Single;
                iconImp.alphaIsTransparency = true;
                iconImp.mipmapEnabled = false;
                iconImp.maxTextureSize = 512;
                iconImp.textureCompression = TextureImporterCompression.Compressed;
                iconImp.SaveAndReimport();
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

            // 3. Configure FBX ModelImporter & verify imported Unity mesh vertex budget + bounds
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
            string meshStats = $"Mesh: {ItemName} | verts={mesh.vertexCount} (limit {MaxUnityVerts}) | tris={mesh.triangles.Length / 3} | bounds=min({b.min.x:F4},{b.min.y:F4},{b.min.z:F4}) max({b.max.x:F4},{b.max.y:F4},{b.max.z:F4})";
            Debug.Log("[DabSafeshotBuilder] " + meshStats);
            report.AppendLine(meshStats);
            if (mesh.vertexCount > MaxUnityVerts)
                throw new InvalidOperationException($"Mesh vertex count {mesh.vertexCount} exceeds strict budget {MaxUnityVerts}!");

            report.AppendLine("Anchors (Unity Frame-Local Space):");
            report.AppendLine($"  Forks_Anchor     : ({ForksAnchorPos.x:F4}, {ForksAnchorPos.y:F4}, {ForksAnchorPos.z:F4}) rot=(0,0,0)");
            report.AppendLine($"  Headset_Anchor   : ({HeadsetAnchorPos.x:F4}, {HeadsetAnchorPos.y:F4}, {HeadsetAnchorPos.z:F4}) rot=(0,0,0)");
            report.AppendLine($"  BB_Anchor        : ({BBAnchorPos.x:F4}, {BBAnchorPos.y:F4}, {BBAnchorPos.z:F4}) rot=(15.0,0,0)");
            report.AppendLine($"  SeatClamp_Anchor : ({SeatClampAnchorPos.x:F4}, {SeatClampAnchorPos.y:F4}, {SeatClampAnchorPos.z:F4}) rot=(-4.0,0,0)");
            report.AppendLine($"  SeatPost_Anchor  : ({SeatPostAnchorPos.x:F4}, {SeatPostAnchorPos.y:F4}, {SeatPostAnchorPos.z:F4}) rot=(-4.0,0,0)");
            report.AppendLine($"  RearWheel_Anchor : ({RearWheelAnchorPos.x:F4}, {RearWheelAnchorPos.y:F4}, {RearWheelAnchorPos.z:F4}) rot=(0,0,0)");

            // Log estimated texture sizes & bundle budget
            report.AppendLine("Textures:");
            long totalTexBytes = 0;
            foreach (var tp in new[]
            {
                $"{TexDir}/dab_safeshot_blue_alb.png",
                $"{TexDir}/dab_safeshot_nrm.png",
                $"{TexDir}/dab_safeshot_mask.png",
            })
            {
                var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(tp);
                long est = tex != null ? ContentPackValidator.EstimateTextureSizeBytes(tex) : 0;
                totalTexBytes += est;
                report.AppendLine($"  {Path.GetFileName(tp),-32} {(tex != null ? $"{tex.width}x{tex.height}" : "MISSING"),-10} est={est / (1024f * 1024f):F3} MB");
            }
            float totalTexMB = totalTexBytes / (1024f * 1024f);
            float estBundleMB = totalTexMB * 0.8f;
            report.AppendLine($"Total Estimated Texture Data: {totalTexMB:F3} MB / 4.000 MB | Est. Bundle: {estBundleMB:F3} MB / {MaxEstBundleMB:F2} MB");
            if (estBundleMB > MaxEstBundleMB)
                throw new InvalidOperationException($"Estimated bundle size {estBundleMB:F3} MB exceeds budget {MaxEstBundleMB:F2} MB!");

            // 4. Create anti-shimmer deep dark blue (dunkelblau) MG_Vehicle material & validated Prefab
            var templateMat = AssetDatabase.LoadAssetAtPath<Material>(VehicleTemplatePath);
            var vehicleShader = Shader.Find("MGShaders/HDRP/Lit/MG_Vehicle");
            if (templateMat == null && vehicleShader == null)
                throw new InvalidOperationException("Neither MG_Vehicle_Template.mat nor shader MGShaders/HDRP/Lit/MG_Vehicle found!");

            var mat = MakeVehicleMat(
                "DAB_Safeshot_Blue_Mat",
                templateMat,
                vehicleShader,
                $"{TexDir}/dab_safeshot_blue_alb.png",
                $"{TexDir}/dab_safeshot_nrm.png",
                $"{TexDir}/dab_safeshot_mask.png");

            // Root GO has NO MeshFilter/MeshRenderer and NO Animator; mesh sits on child "Mesh"
            var root = new GameObject(ItemName);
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

            var prefabPath = $"{PrefabDir}/{ItemName}.prefab";
            var savedPrefab = PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
            UnityEngine.Object.DestroyImmediate(root);

            var prefabs = new List<GameObject> { savedPrefab };
            var icons = new List<Texture2D>();
            var iconTex = AssetDatabase.LoadAssetAtPath<Texture2D>(iconPath);
            if (iconTex != null) icons.Add(iconTex);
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
            pack.summary = "Photorealistic 1:1 DAB Safeshot (BSD Sureshot) 21.0\" Chromoly BMX Frame in deep dark royal blue (dunkelblau) powder-coat with CNC hourglass headtube, embossed DAB gusset & badge, integrated seat clamp, brakeless stays & investment-cast dropouts.";
            pack.mainScreenshot = AssetDatabase.LoadAssetAtPath<Texture2D>(CoverAssetPath);
            pack._items = prefabs;
            pack._icons = icons;
            pack.BuildToCustomFolder = false;
            EditorUtility.SetDirty(pack);
            AssetDatabase.SaveAssets();

            // 6. Strict SDK validation: assert Errors=0, Warnings=0!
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
                    Debug.LogError("[DabSafeshotValidator ERROR] " + iss.message);
                }
                else if (iss.severity == ContentPackValidator.Severity.Warning)
                {
                    warnCount++;
                    Debug.LogWarning("[DabSafeshotValidator WARNING] " + iss.message);
                }
                else
                {
                    Debug.Log("[DabSafeshotValidator INFO] " + iss.message);
                }
            }
            report.AppendLine($"Validation Summary: Errors={errCount}, Warnings={warnCount}, Total={issues.Count}");
            if (errCount > 0 || warnCount > 0)
            {
                File.WriteAllText(ReportPath, report.ToString());
                throw new InvalidOperationException($"ContentPackValidator failed: Errors={errCount}, Warnings={warnCount}. See {ReportPath}");
            }
            Debug.Log("[DabSafeshotBuilder] ContentPackValidator PASSED with Errors=0, Warnings=0!");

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

            // 8. Dual-install byte-identically to Steam Local Custom & Documents Customization (NEVER touch other packs!)
            var builtFolder = Path.Combine(ExportRoot, builtPackName);
            if (!Directory.Exists(builtFolder))
                throw new DirectoryNotFoundException($"Expected Addressables output folder not found: {builtFolder}");

            foreach (var installTarget in new[] { SteamInstallDir, DocsInstallDir })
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
                Debug.Log("[DabSafeshotBuilder] " + installLine);
                report.AppendLine(installLine);
            }

            // 9. Render calibrated Unity HDRP Multi-Angle + Bike-Fit Preview & 4-Panel Macro Detail Sheet
            string previewPath = Path.Combine(ExportRoot, "hdrp_dab_safeshot_preview.png");
            string detailsPath = Path.Combine(ExportRoot, "hdrp_dab_safeshot_details.png");
            RenderHdrpPreviews(prefabPath, previewPath, detailsPath);
            report.AppendLine($"HDRP Studio & Bike-Fit Preview: {previewPath}");
            report.AppendLine($"HDRP 4-Panel Macro Details    : {detailsPath}");

            File.WriteAllText(ReportPath, report.ToString());
            Debug.Log("[DabSafeshotBuilder] === DabSafeshotFramePack Build, Dual-Install & HDRP Verification COMPLETE ===");
        }

        private static void AddFrameAnchors(Transform root)
        {
            AddChild(root, "Forks_Anchor", ForksAnchorPos, Quaternion.identity);
            AddChild(root, "Headset_Anchor", HeadsetAnchorPos, Quaternion.identity);
            AddChild(root, "BB_Anchor", BBAnchorPos, Quaternion.Euler(15.0f, 0f, 0f));
            AddChild(root, "SeatClamp_Anchor", SeatClampAnchorPos, Quaternion.Euler(-4.0f, 0f, 0f));
            AddChild(root, "SeatPost_Anchor", SeatPostAnchorPos, Quaternion.Euler(-4.0f, 0f, 0f));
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
            CreateDirectionalLight("FillLight", Quaternion.Euler(22f, 125f, 0f), new Color(0.88f, 0.93f, 1.0f), 4600f, false);
            CreateDirectionalLight("RimLight", Quaternion.Euler(20f, 32f, 0f), new Color(0.96f, 0.98f, 1.0f), 6500f, false);
            CreateDirectionalLight("UnderFill", Quaternion.Euler(-60f, -160f, 0f), new Color(0.94f, 0.96f, 1.0f), 5000f, false);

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
            gradSky.top.value = new Color(0.58f, 0.62f, 0.68f, 1f);
            gradSky.middle.overrideState = true;
            gradSky.middle.value = new Color(0.42f, 0.45f, 0.50f, 1f);
            gradSky.bottom.overrideState = true;
            gradSky.bottom.value = new Color(0.22f, 0.24f, 0.28f, 1f);
            gradSky.skyIntensityMode.overrideState = true;
            gradSky.skyIntensityMode.value = SkyIntensityMode.Exposure;
            gradSky.exposure.overrideState = true;
            gradSky.exposure.value = 11.0f;

            var exposure = profile.Add<Exposure>(true);
            exposure.mode.overrideState = true;
            exposure.mode.value = ExposureMode.Fixed;
            exposure.fixedExposure.overrideState = true;
            exposure.fixedExposure.value = 11.5f;

            var tone = profile.Add<Tonemapping>(true);
            tone.mode.overrideState = true;
            tone.mode.value = TonemappingMode.ACES;

            var bloom = profile.Add<Bloom>(true);
            bloom.intensity.overrideState = true;
            bloom.intensity.value = 0f;

            vol.sharedProfile = profile;
        }

        private static Light SetupHdrpOutdoorDaylightLighting(float sunYawDeg)
        {
            var sun = CreateDirectionalLight("OutdoorSun", Quaternion.Euler(46f, sunYawDeg, 0f), new Color(1.0f, 0.97f, 0.92f), 95000f, true);
            RenderSettings.sun = sun;

            var volGo = new GameObject("OutdoorDaylightVolume");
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
            gradSky.top.value = new Color(0.20f, 0.48f, 0.94f, 1f);
            gradSky.middle.overrideState = true;
            gradSky.middle.value = new Color(0.62f, 0.80f, 0.98f, 1f);
            gradSky.bottom.overrideState = true;
            gradSky.bottom.value = new Color(0.38f, 0.37f, 0.35f, 1f);
            gradSky.skyIntensityMode.overrideState = true;
            gradSky.skyIntensityMode.value = SkyIntensityMode.Exposure;
            gradSky.exposure.overrideState = true;
            gradSky.exposure.value = 13.5f;

            var exposure = profile.Add<Exposure>(true);
            exposure.mode.overrideState = true;
            exposure.mode.value = ExposureMode.Fixed;
            exposure.fixedExposure.overrideState = true;
            exposure.fixedExposure.value = 13.5f;

            var tone = profile.Add<Tonemapping>(true);
            tone.mode.overrideState = true;
            tone.mode.value = TonemappingMode.ACES;

            var bloom = profile.Add<Bloom>(true);
            bloom.intensity.overrideState = true;
            bloom.intensity.value = 0f;

            vol.sharedProfile = profile;
            return sun;
        }

        private static Texture2D RenderCamToTexture(Vector3 pos, Vector3 target, Vector3 up, float fov, int width, int height, Color bg, bool useSkyBg = false)
        {
            var camGo = new GameObject("HdrpPreviewCam");
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = fov;
            cam.nearClipPlane = 0.01f;
            cam.farClipPlane = 30f;
            camGo.transform.position = pos;
            camGo.transform.LookAt(target, up);
            var hdCam = camGo.AddComponent<HDAdditionalCameraData>();
            if (useSkyBg)
            {
                hdCam.clearColorMode = HDAdditionalCameraData.ClearColorMode.Sky;
            }
            else
            {
                hdCam.clearColorMode = HDAdditionalCameraData.ClearColorMode.Color;
                hdCam.backgroundColorHDR = bg;
            }

            var rt = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32);
            rt.Create();
            cam.targetTexture = rt;
            cam.Render();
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

        private static void AttachAllVanillaParts(GameObject frameInst, Material blackPartsMat, Material tireRubberMat)
        {
            var forksAnchor = frameInst.transform.Find("Forks_Anchor");
            var headsetAnchor = frameInst.transform.Find("Headset_Anchor");
            var bbAnchor = frameInst.transform.Find("BB_Anchor");
            var seatPostAnchor = frameInst.transform.Find("SeatPost_Anchor");
            var rwAnchor = frameInst.transform.Find("RearWheel_Anchor");

            var forksGo = AttachVanillaPart("BMX_Forks_Vanilla_Bean.fbx", forksAnchor, blackPartsMat);
            var headsetGo = AttachVanillaPart("BMX_Headset_Vanilla_Bean.fbx", headsetAnchor, blackPartsMat);
            var stemAnchor = FindDeepChild(headsetGo != null ? headsetGo.transform : null, "Stem_Anchor");
            var stemGo = AttachVanillaPart("BMX_Stem_Vanilla_Bean.fbx", stemAnchor, blackPartsMat);
            var barsAnchor = FindDeepChild(stemGo != null ? stemGo.transform : null, "Bars_Anchor");
            AttachVanillaPart("BMX_Bars_Vanilla_Bean.fbx", barsAnchor, blackPartsMat);

            var bbGo = AttachVanillaPart("BMX_BB_Vanilla_Bean.fbx", bbAnchor, blackPartsMat);
            var spAnchor = FindDeepChild(bbGo != null ? bbGo.transform : null, "Sprocket_Anchor");
            AttachVanillaPart("BMX_Sprocket_Vanilla_Bean.fbx", spAnchor, blackPartsMat);
            var lCrankAnchor = FindDeepChild(bbGo != null ? bbGo.transform : null, "Left_CrankArm_Anchor");
            var rCrankAnchor = FindDeepChild(bbGo != null ? bbGo.transform : null, "Right_CrankArm_Anchor");
            var lCrank = AttachVanillaPart("BMX_CrankArm_Vanilla_Bean.fbx", lCrankAnchor, blackPartsMat);
            AttachVanillaPart("BMX_CrankArm_Vanilla_Bean.fbx", rCrankAnchor, blackPartsMat);
            if (lCrank != null) lCrank.transform.localRotation = Quaternion.Euler(180f, 0f, 0f);

            var postGo = AttachVanillaPart("BMX_Seat Post_Vanilla_Bean.fbx", seatPostAnchor, blackPartsMat);
            var seatAnchor = FindDeepChild(postGo != null ? postGo.transform : null, "Seat_Anchor");
            AttachVanillaPart("BMX_Seat_Vanilla_Bean.fbx", seatAnchor, tireRubberMat);

            var fwAnchor = FindDeepChild(forksGo != null ? forksGo.transform : null, "FrontWheel_Anchor");
            foreach (var wheelAnchor in new[] { fwAnchor, rwAnchor })
            {
                if (wheelAnchor == null) continue;
                AttachVanillaPart("Bmx_Tire_Vanilla_Bean.fbx", wheelAnchor, tireRubberMat);
                AttachVanillaPart("BMX_Rim_Vanilla_Bean.fbx", wheelAnchor, blackPartsMat);
                AttachVanillaPart("BMX_Spokes_Vanilla_Bean.fbx", wheelAnchor, blackPartsMat);
            }
            AttachVanillaPart("BMX_Front Hub_Vanilla_Bean.fbx", fwAnchor, blackPartsMat);
            AttachVanillaPart("BMX_Rear Hub_Vanilla_Bean.fbx", rwAnchor, blackPartsMat);
        }

        private static GameObject AttachVanillaPart(string fbxFileName, Transform anchor, Material matOverride)
        {
            if (anchor == null) return null;
            var src = AssetDatabase.LoadAssetAtPath<GameObject>($"{VanillaBmxRoot}/{fbxFileName}");
            if (src == null) return null;
            var inst = UnityEngine.Object.Instantiate(src, anchor, false);
            inst.transform.localPosition = Vector3.zero;
            inst.transform.localRotation = Quaternion.identity;
            inst.transform.localScale = Vector3.one;
            if (matOverride != null)
            {
                foreach (var mr in inst.GetComponentsInChildren<MeshRenderer>(true))
                {
                    var mats = new Material[mr.sharedMaterials.Length];
                    for (int i = 0; i < mats.Length; i++) mats[i] = matOverride;
                    mr.sharedMaterials = mats;
                }
            }
            return inst;
        }

        private static Transform FindDeepChild(Transform root, string name)
        {
            if (root == null) return null;
            foreach (Transform t in root.GetComponentsInChildren<Transform>(true))
            {
                if (string.Equals(t.name, name, StringComparison.OrdinalIgnoreCase))
                    return t;
            }
            return null;
        }

        private static void RenderHdrpPreviews(string prefabPath, string previewOutPath, string detailsOutPath)
        {
            var bgCol = new Color(0.09f, 0.10f, 0.12f, 1f);
            var litShader = Shader.Find("HDRP/Lit");
            var pfBlue = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPath);

            // =========================================================================
            // SHEET 1: 4-Panel Studio + Bright Outdoor Daylight HDRP Verification Sheet
            //   Top-Left     : Left-Side Studio Profile (Garage/Shop dark blue check)
            //   Top-Right    : Bright Outdoor Daylight HDRP 3/4 Hero (95,000 lux sun + bright sky IBL, EV 13.5)
            //   Bottom-Left  : Bright Outdoor Daylight HDRP Full Assembled Vanilla Bike-Fit (95,000 lux + EV 13.5)
            //   Bottom-Right : Studio Rear 3/4 Vanilla 2.4" Tire, Dropout & Stay Clearance Check
            // =========================================================================
            // --- Scene 1A: Calibrated Studio Lighting (Top-Left Profile + Bottom-Right Rear Clearance) ---
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            SetupHdrpStudioLighting();

            var frameInst = UnityEngine.Object.Instantiate(pfBlue);
            frameInst.transform.position = Vector3.zero;
            frameInst.transform.rotation = Quaternion.Euler(-15.0f, 0f, 0f);

            Vector3 htW = frameInst.transform.position;
            Vector3 bbW = frameInst.transform.TransformPoint(BBAnchorPos);
            Vector3 rwW = frameInst.transform.TransformPoint(RearWheelAnchorPos);
            Vector3 midFrame = new Vector3(0f, 0.5f * (htW.y + bbW.y) + 0.02f, 0.5f * (htW.z + rwW.z));

            // Top-Left (960x540): Left-Side Studio Profile
            var texSide = RenderCamToTexture(
                new Vector3(-1.35f, midFrame.y + 0.01f, midFrame.z),
                midFrame,
                Vector3.up,
                30f,
                960,
                540,
                bgCol);
            Color[] pxSide = texSide.GetPixels();
            UnityEngine.Object.DestroyImmediate(texSide);

            // Attach Stock Vanilla BMX Streets Parts for Rear 2.4" Tire Clearance Check
            Material studioBlackMat = CreateLitColorMat(litShader, new Color(0.055f, 0.058f, 0.065f, 1f), 0.35f, 0.45f);
            Material studioTireMat = CreateLitColorMat(litShader, new Color(0.065f, 0.068f, 0.072f, 1f), 0.02f, 0.22f);
            AttachAllVanillaParts(frameInst, studioBlackMat, studioTireMat);

            // Bottom-Right (960x540): Rear 3/4 Tire Clearance & Dropout Anchor Alignment Check
            Vector3 rearMid = Vector3.Lerp(bbW, rwW, 0.52f);
            var texTireFit = RenderCamToTexture(
                new Vector3(0.42f, rearMid.y + 0.34f, rearMid.z - 0.44f),
                new Vector3(0f, rearMid.y + 0.02f, rearMid.z - 0.02f),
                Vector3.up,
                38f,
                960,
                540,
                bgCol);
            Color[] pxTireFit = texTireFit.GetPixels();
            UnityEngine.Object.DestroyImmediate(texTireFit);

            // --- Scene 1B: Bright Outdoor Daylight HDRP (95,000 lux sun + bright blue sky IBL, EV 13.5) ---
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var outdoorSun = SetupHdrpOutdoorDaylightLighting(-135f);

            var outdoorFrame = UnityEngine.Object.Instantiate(pfBlue);
            outdoorFrame.transform.position = Vector3.zero;
            outdoorFrame.transform.rotation = Quaternion.Euler(-15.0f, 0f, 0f);

            // Top-Right (960x540): Bright Outdoor Daylight Drive-Side 3/4 Hero (direct 95k lux sun + sky IBL)
            var texOutdoorHero = RenderCamToTexture(
                new Vector3(0.96f, midFrame.y + 0.22f, midFrame.z + 0.68f),
                midFrame,
                Vector3.up,
                32f,
                960,
                540,
                bgCol,
                useSkyBg: true);
            Color[] pxOutdoorHero = texOutdoorHero.GetPixels();
            UnityEngine.Object.DestroyImmediate(texOutdoorHero);

            // Rotate sun onto the left side (+135 deg yaw) + add concrete ground + full vanilla bike for live gameplay daylight check!
            outdoorSun.transform.rotation = Quaternion.Euler(46f, 135f, 0f);
            Material outBlackMat = CreateLitColorMat(litShader, new Color(0.055f, 0.058f, 0.065f, 1f), 0.35f, 0.45f);
            Material outTireMat = CreateLitColorMat(litShader, new Color(0.065f, 0.068f, 0.072f, 1f), 0.02f, 0.22f);
            Material concreteMat = CreateLitColorMat(litShader, new Color(0.46f, 0.45f, 0.43f, 1f), 0.0f, 0.16f);
            AttachAllVanillaParts(outdoorFrame, outBlackMat, outTireMat);

            var groundGo = GameObject.CreatePrimitive(PrimitiveType.Plane);
            groundGo.name = "OutdoorConcreteGround";
            groundGo.transform.position = new Vector3(0f, rwW.y - 0.2687f, midFrame.z);
            groundGo.transform.localScale = new Vector3(4f, 1f, 4f);
            if (concreteMat != null)
            {
                var gmr = groundGo.GetComponent<MeshRenderer>();
                if (gmr != null) gmr.sharedMaterial = concreteMat;
            }

            // Bottom-Left (960x540): Bright Outdoor Daylight Full Assembled Vanilla Bike-Fit (Left Side)
            Vector3 bikeCenter = new Vector3(0f, bbW.y + 0.14f, midFrame.z + 0.04f);
            var texOutdoorBikeFit = RenderCamToTexture(
                new Vector3(-2.10f, bikeCenter.y + 0.06f, bikeCenter.z),
                bikeCenter,
                Vector3.up,
                34f,
                960,
                540,
                bgCol,
                useSkyBg: true);
            Color[] pxOutdoorBikeFit = texOutdoorBikeFit.GetPixels();
            UnityEngine.Object.DestroyImmediate(texOutdoorBikeFit);

            // Composite 2x2 1920x1080 HDRP Studio + Bright Outdoor Daylight Verification Sheet (SetPixels origin is BOTTOM-LEFT!)
            var compPrev = new Texture2D(1920, 1080, TextureFormat.RGB24, false);
            compPrev.SetPixels(0,   540, 960, 540, pxSide);            // Top-Left: Studio Left Profile
            compPrev.SetPixels(960, 540, 960, 540, pxOutdoorHero);     // Top-Right: Bright Outdoor 95k lux 3/4 Hero
            compPrev.SetPixels(0,   0,   960, 540, pxOutdoorBikeFit);  // Bottom-Left: Bright Outdoor 95k lux Full Bike-Fit
            compPrev.SetPixels(960, 0,   960, 540, pxTireFit);         // Bottom-Right: Studio Rear 2.4" Tire Clearance
            compPrev.Apply();
            File.WriteAllBytes(previewOutPath, compPrev.EncodeToPNG());
            UnityEngine.Object.DestroyImmediate(compPrev);
            Debug.Log($"[DabSafeshotBuilder] Rendered HDRP studio + bright outdoor daylight preview -> {previewOutPath}");

            // =========================================================================
            // SHEET 2: 4-Panel Calibrated Unity HDRP Macro Detail Closeups (1920x1080)
            //   Top-Left     : CNC Hourglass Headtube, Embossed 'DAB' Badge, Gussets & TIG Welds
            //   Top-Right    : Mid BB Shell (Raw Machined Lips), DT Gusset 'DAB' Stamp & CS Bridge
            //   Bottom-Left  : Investment-Cast Dropouts, Socket Welds, Tensioner Boss & Axle Wear
            //   Bottom-Right : Integrated Seat Clamp (Rear Pinch Slot & M6 Bolt) + Curved SS Bridge
            // =========================================================================
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            SetupHdrpStudioLighting();

            var hero = UnityEngine.Object.Instantiate(pfBlue);
            hero.transform.position = Vector3.zero;
            hero.transform.rotation = Quaternion.identity;

            // Top-Left (960x540): CNC Hourglass HT + Embossed 'DAB' Badge + TT/DT Gussets & Outward TIG Welds
            var texHt = RenderCamToTexture(
                new Vector3(-0.155f, -0.012f, 0.220f),
                new Vector3(0.0f, -0.012f, -0.025f),
                Vector3.up,
                32f,
                960,
                540,
                bgCol);

            // Switch to Level Bike Space (-15 deg around X) for the remaining 3 macro closeups
            hero.transform.rotation = Quaternion.Euler(-15.0f, 0f, 0f);
            Vector3 bbW2 = hero.transform.TransformPoint(BBAnchorPos);
            Vector3 rwW2 = hero.transform.TransformPoint(RearWheelAnchorPos);
            Vector3 stW2 = hero.transform.TransformPoint(SeatClampAnchorPos);

            // Top-Right (960x540): Mid BB Shell (raw machined bearing lip) + Curved Chainstay Bridge + TIG Welds
            Vector3 bbBrMid = Vector3.Lerp(bbW2, rwW2, 0.14f);
            var texBb = RenderCamToTexture(
                new Vector3(0.245f, bbBrMid.y - 0.085f, bbBrMid.z + 0.115f),
                new Vector3(0.0f, bbBrMid.y - 0.005f, bbBrMid.z - 0.015f),
                Vector3.up,
                34f,
                960,
                540,
                bgCol);

            // Bottom-Left (960x540): Investment-Cast Dropouts + Integrated Chain Tensioner Boss + Axle Wear
            Vector3 dropTarget = new Vector3(0.056f, rwW2.y + 0.004f, rwW2.z + 0.004f);
            var texDrop = RenderCamToTexture(
                new Vector3(0.215f, rwW2.y + 0.036f, rwW2.z - 0.095f),
                dropTarget,
                Vector3.up,
                30f,
                960,
                540,
                bgCol);

            // Bottom-Right (960x540): Integrated Seat Clamp (Rear Pinch Slot & M6 Bolt) + Curved Seatstay Bridge
            var texClamp = RenderCamToTexture(
                new Vector3(0.225f, stW2.y + 0.048f, stW2.z - 0.145f),
                new Vector3(0.0f, stW2.y - 0.036f, stW2.z - 0.025f),
                Vector3.up,
                32f,
                960,
                540,
                bgCol);

            var compDet = new Texture2D(1920, 1080, TextureFormat.RGB24, false);
            compDet.SetPixels(0,   540, 960, 540, texHt.GetPixels());     // Top-Left: HT + DAB Badge + Gussets
            compDet.SetPixels(960, 540, 960, 540, texBb.GetPixels());     // Top-Right: Mid BB + CS Bridge + Welds
            compDet.SetPixels(0,   0,   960, 540, texDrop.GetPixels());   // Bottom-Left: Invest-Cast Dropouts
            compDet.SetPixels(960, 0,   960, 540, texClamp.GetPixels());  // Bottom-Right: Integrated Seat Clamp + SS Bridge
            compDet.Apply();
            File.WriteAllBytes(detailsOutPath, compDet.EncodeToPNG());

            UnityEngine.Object.DestroyImmediate(texHt);
            UnityEngine.Object.DestroyImmediate(texBb);
            UnityEngine.Object.DestroyImmediate(texDrop);
            UnityEngine.Object.DestroyImmediate(texClamp);
            UnityEngine.Object.DestroyImmediate(compDet);
            Debug.Log($"[DabSafeshotBuilder] Rendered 4-panel HDRP macro details -> {detailsOutPath}");
        }

        private static Material CreateLitColorMat(Shader litShader, Color col, float metallic, float smoothness)
        {
            if (litShader == null) return null;
            var m = new Material(litShader);
            m.SetColor("_BaseColor", col);
            m.SetFloat("_Metallic", metallic);
            m.SetFloat("_Smoothness", smoothness);
            return m;
        }

        private static Light CreateDirectionalLight(string name, Quaternion rot, Color color, float intensity, bool shadows)
        {
            var go = new GameObject(name);
            go.transform.rotation = rot;
            var l = go.AddComponent<Light>();
            l.type = LightType.Directional;
            l.color = color;
            l.shadows = shadows ? LightShadows.Soft : LightShadows.None;
            var hd = go.AddComponent<HDAdditionalLightData>();
            hd.SetIntensity(intensity, LightUnit.Lux);
            hd.EnableShadows(shadows);
            return l;
        }

        private static Material MakeVehicleMat(string name, Material templateMat, Shader fallbackShader, string albPath, string nrmPath, string maskPath)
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
            if (mat.HasProperty("_MetallicRemapMax")) mat.SetFloat("_MetallicRemapMax", 0.94f);
            // Calibrated satin powder-coat: MaskMap A=0.65 -> effective smoothness ~0.536 (0.50..0.58 anti-shimmer sweet spot!)
            if (mat.HasProperty("_SmoothnessRemapMin")) mat.SetFloat("_SmoothnessRemapMin", 0.12f);
            if (mat.HasProperty("_SmoothnessRemapMax")) mat.SetFloat("_SmoothnessRemapMax", 0.76f);
            if (mat.HasProperty("_AORemapMin")) mat.SetFloat("_AORemapMin", 0f);
            if (mat.HasProperty("_AORemapMax")) mat.SetFloat("_AORemapMax", 1f);
            if (mat.HasProperty("_NormalStrength")) mat.SetFloat("_NormalStrength", 0.85f);
            if (mat.HasProperty("_DetailAlbedoScale")) mat.SetFloat("_DetailAlbedoScale", 0f);
            if (mat.HasProperty("_DetailNormalScale")) mat.SetFloat("_DetailNormalScale", 0f);
            if (mat.HasProperty("_DetailSmoothnessScale")) mat.SetFloat("_DetailSmoothnessScale", 0f);
            // Anti-shimmer HDRP setup: NO dual-lobe clearcoat sparkle + Geometric Specular AA enabled!
            if (mat.HasProperty("_ClearCoatEnabled")) mat.SetFloat("_ClearCoatEnabled", 0f);
            if (mat.HasProperty("_CoatMaskStrength")) mat.SetFloat("_CoatMaskStrength", 0f);
            mat.DisableKeyword("_MATERIAL_FEATURE_CLEAR_COAT");
            if (mat.HasProperty("_EnableGeometricSpecularAA")) mat.SetFloat("_EnableGeometricSpecularAA", 1f);
            if (mat.HasProperty("_SpecularAAScreenSpaceVariance")) mat.SetFloat("_SpecularAAScreenSpaceVariance", 0.34f);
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
