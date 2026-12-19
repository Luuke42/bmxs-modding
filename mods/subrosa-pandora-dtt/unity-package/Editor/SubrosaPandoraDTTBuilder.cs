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

namespace Luuke42.SubrosaPandoraDTT.Editor
{
    /// <summary>
    /// Stages, validates (ContentPackValidator: 0 Errors, 0 Warnings), builds Addressables,
    /// installs to BMX Streets\BMX Streets_Data\StreamingAssets\Addressables\Customization\Local Custom\BrosubaPandoraDTT\, and renders calibrated HDRP
    /// studio verification previews for the Brosuba Pandora DTT 21.0" Double Top Tube BMX Frame:
    ///   - BMX_Frame_Brosuba_PandoraDTT_Black   (Matte/Satin Black w/ distressed white gothic graphics)
    ///   - BMX_Frame_Brosuba_PandoraDTT_Unique  (Stealth Gloss Black w/ tonal dark-charcoal baroque filigree)
    ///   - BMX_Frame_Brosuba_PandoraDTT_White   (Clean White w/ black gothic graphics & embossed crest)
    ///   - BMX_Frame_Brosuba_PandoraDTT_Brown   (Satin Espresso Bronze w/ white gothic graphics)
    ///   - BMX_Frame_Brosuba_PandoraDTT_Purple  (Metallic Deep Plum w/ white gothic graphics)
    /// </summary>
    public static class SubrosaPandoraDTTBuilder
    {
        private const string SourceRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/subrosa-pandora-dtt";
        private const string AssetRoot = "Assets/BrosubaPandoraDTT";
        private const string FbxDir = AssetRoot + "/FBX";
        private const string TexDir = AssetRoot + "/Textures";
        private const string MatDir = AssetRoot + "/Materials";
        private const string PrefabDir = AssetRoot + "/Prefabs";
        private const string IconDir = AssetRoot + "/Icons";
        private const string CoverAssetPath = AssetRoot + "/BrosubaPandoraDTT_cover_1920x1080.png";
        private const string PackAssetPath = "Assets/Content/BrosubaPandoraDTT.asset";
        private const string ExportRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/subrosa-pandora-dtt/output";
        private const string GameInstallDir = "C:/Program Files (x86)/Steam/steamapps/common/BMX Streets/BMX Streets_Data/StreamingAssets/Addressables/Customization/Local Custom/BrosubaPandoraDTT";
        private const string ReportPath = "C:/Users/roese/Documents/Modding/MashBoxMapsProject/LocalMapBuilds/subrosa_dtt_build_report.txt";
        private const string VehicleTemplatePath = "Packages/com.mg.mashbox.sdk/Shaders/HDRP/Lit/Vehicle/Resources/MG_Vehicle_Template.mat";
        private const string ValidationRulesPath = "Packages/com.mg.mashbox.sdk/ContentTools/ContentValidationRules.asset";

        private const string BasePrefix = "BMX_Frame_Brosuba_PandoraDTT";
        private const string BaseFbxName = "BMX_Frame_Brosuba_PandoraDTT.fbx";

        private sealed class ColorSpec
        {
            public string Name;
            public string Slug;
            public string MaskFile;
            public float MetalMax;
            public float SmoothMin;
            public float SmoothMax;
            public float CoatStrength;

            public ColorSpec(string name, string slug, string maskFile, float metalMax, float smoothMin, float smoothMax, float coatStrength)
            {
                Name = name;
                Slug = slug;
                MaskFile = maskFile;
                MetalMax = metalMax;
                SmoothMin = smoothMin;
                SmoothMax = smoothMax;
                CoatStrength = coatStrength;
            }
        }

        private static readonly ColorSpec[] Colors =
        {
            new ColorSpec("Black",  "black",  "subrosa_dtt_std_mask.png",     0.42f, 0.08f, 0.54f, 0.00f),
            new ColorSpec("Unique", "unique", "subrosa_dtt_stealth_mask.png", 0.48f, 0.14f, 0.72f, 0.00f),
            new ColorSpec("White",  "white",  "subrosa_dtt_std_mask.png",     0.18f, 0.14f, 0.66f, 0.00f),
            new ColorSpec("Brown",  "brown",  "subrosa_dtt_std_mask.png",     0.78f, 0.12f, 0.60f, 0.00f),
            new ColorSpec("Purple", "purple", "subrosa_dtt_std_mask.png",     0.86f, 0.14f, 0.64f, 0.00f),
        };

        // Exact computed Unity Frame-Local Space anchors (Head Tube vertical +Y centered at origin, 75 deg HTA / 71 deg STA)
        private static readonly Vector3 ForksAnchorPos = new Vector3(0.0000f, -0.0590f, 0.0000f);
        private static readonly Vector3 HeadsetAnchorPos = new Vector3(0.0000f, 0.0590f, 0.0000f);
        private static readonly Vector3 BBAnchorPos = new Vector3(0.0000f, -0.2072f, -0.4886f);
        private static readonly Vector3 SeatClampAnchorPos = new Vector3(0.0000f, 0.0333f, -0.5054f);
        private static readonly Vector3 SeatPostAnchorPos = new Vector3(0.0000f, 0.0333f, -0.5054f);
        private static readonly Vector3 RearWheelAnchorPos = new Vector3(0.0000f, -0.1493f, -0.8304f);

        [MenuItem("Tools/Luuke42/Build Brosuba Pandora DTT Pack")]
        public static void BuildAndExportAll()
        {
            var report = new StringBuilder();
            report.AppendLine("=== Brosuba Pandora DTT 21.0\" BMX Frame Build & Validation Report ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");
            Debug.Log("[SubrosaDTTBuilder] === Starting Brosuba Pandora DTT 5-Colorway Pack Build ===");

            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");

            foreach (var d in new[] { FbxDir, TexDir, MatDir, PrefabDir, IconDir })
                CleanAssetFolder(d);
            EnsureDir("Assets/Content");
            Directory.CreateDirectory(ExportRoot);
            Directory.CreateDirectory(Path.GetDirectoryName(ReportPath));

            // 1. Copy base FBX, PBR textures, 5 transparent shop icons, and 1920x1080 cover
            CopyFileSet(Path.Combine(SourceRoot, "fbx"), FbxDir, "*.fbx");
            CopyFileSet(Path.Combine(SourceRoot, "icons"), IconDir, "*.png");
            CopyFileSet(Path.Combine(SourceRoot, "textures"), TexDir, "subrosa_dtt_*.png");

            var coverSrc = Path.Combine(SourceRoot, "output", "BrosubaPandoraDTT_cover_1920x1080.png");
            if (!File.Exists(coverSrc))
                throw new FileNotFoundException($"Missing cover screenshot: {coverSrc}");
            File.Copy(coverSrc, Path.GetFullPath(CoverAssetPath), true);

            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            // 2. Configure TextureImporters strictly within MashBox SDK pack budget (<= 5.0 MB textures, <= 3.0 MB bundle)
            ConfigureTexture($"{TexDir}/subrosa_dtt_nrm.png", isNormal: true, srgb: false, maxSize: 512);
            ConfigureTexture($"{TexDir}/subrosa_dtt_std_mask.png", isNormal: false, srgb: false, maxSize: 256);
            ConfigureTexture($"{TexDir}/subrosa_dtt_stealth_mask.png", isNormal: false, srgb: false, maxSize: 256);

            foreach (var c in Colors)
            {
                ConfigureTexture($"{TexDir}/subrosa_dtt_{c.Slug}_alb.png", isNormal: false, srgb: true, maxSize: 1024);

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
            Debug.Log("[SubrosaDTTBuilder] " + meshStats);
            report.AppendLine(meshStats);
            report.AppendLine("Anchors (Unity Frame-Local Space):");
            report.AppendLine($"  Forks_Anchor     : ({ForksAnchorPos.x:F4}, {ForksAnchorPos.y:F4}, {ForksAnchorPos.z:F4}) rot=(0,0,0)");
            report.AppendLine($"  Headset_Anchor   : ({HeadsetAnchorPos.x:F4}, {HeadsetAnchorPos.y:F4}, {HeadsetAnchorPos.z:F4}) rot=(0,0,0)");
            report.AppendLine($"  BB_Anchor        : ({BBAnchorPos.x:F4}, {BBAnchorPos.y:F4}, {BBAnchorPos.z:F4}) rot=(15,0,0)");
            report.AppendLine($"  SeatClamp_Anchor : ({SeatClampAnchorPos.x:F4}, {SeatClampAnchorPos.y:F4}, {SeatClampAnchorPos.z:F4}) rot=(-4,0,0)");
            report.AppendLine($"  SeatPost_Anchor  : ({SeatPostAnchorPos.x:F4}, {SeatPostAnchorPos.y:F4}, {SeatPostAnchorPos.z:F4}) rot=(-4,0,0)");
            report.AppendLine($"  RearWheel_Anchor : ({RearWheelAnchorPos.x:F4}, {RearWheelAnchorPos.y:F4}, {RearWheelAnchorPos.z:F4}) rot=(0,0,0)");

            // Log estimated texture sizes
            report.AppendLine("Textures:");
            long totalTexBytes = 0;
            foreach (var tp in new[]
            {
                $"{TexDir}/subrosa_dtt_black_alb.png",
                $"{TexDir}/subrosa_dtt_unique_alb.png",
                $"{TexDir}/subrosa_dtt_white_alb.png",
                $"{TexDir}/subrosa_dtt_brown_alb.png",
                $"{TexDir}/subrosa_dtt_purple_alb.png",
                $"{TexDir}/subrosa_dtt_nrm.png",
                $"{TexDir}/subrosa_dtt_std_mask.png",
                $"{TexDir}/subrosa_dtt_stealth_mask.png",
            })
            {
                var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(tp);
                long est = tex != null ? ContentPackValidator.EstimateTextureSizeBytes(tex) : 0;
                totalTexBytes += est;
                report.AppendLine($"  {Path.GetFileName(tp),-32} {(tex != null ? $"{tex.width}x{tex.height}" : "MISSING"),-10} est={est / (1024f * 1024f):F3} MB");
            }
            float totalTexMB = totalTexBytes / (1024f * 1024f);
            report.AppendLine($"Total Estimated Texture Data: {totalTexMB:F3} MB / 5.000 MB (Est. Bundle: {totalTexMB * 0.8f:F3} MB / 3.000 MB)");

            // 4. Create 5 calibrated MG_Vehicle materials & 5 validated Prefabs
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
                string matName = $"BrosubaDTT_{c.Name}_Mat";
                var mat = MakeVehicleMat(
                    matName,
                    templateMat,
                    vehicleShader,
                    $"{TexDir}/subrosa_dtt_{c.Slug}_alb.png",
                    $"{TexDir}/subrosa_dtt_nrm.png",
                    $"{TexDir}/{c.MaskFile}",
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
            pack.PackGroup = "BrosubaPandoraDTT";
            pack.PublisingToGameName = "BMXS";
            pack.SetPublishTargetGame("BMXS");
            pack.summary = "Photorealistic 1:1 Brosuba Pandora DTT 21.0\" Double Top Tube BMX Frame with pierced gothic scrollwork chainstay bridge, embossed shield crest, teardrop DT gusset & 5 authentic finishes.";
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
                    Debug.LogError("[SubrosaDTTValidator ERROR] " + iss.message);
                }
                else if (iss.severity == ContentPackValidator.Severity.Warning)
                {
                    warnCount++;
                    Debug.LogWarning("[SubrosaDTTValidator WARNING] " + iss.message);
                }
                else
                {
                    Debug.Log("[SubrosaDTTValidator INFO] " + iss.message);
                }
            }
            report.AppendLine($"Validation Summary: Errors={errCount}, Warnings={warnCount}, Total={issues.Count}");
            if (errCount > 0 || warnCount > 0)
            {
                File.WriteAllText(ReportPath, report.ToString());
                throw new InvalidOperationException($"ContentPackValidator failed: Errors={errCount}, Warnings={warnCount}. See {ReportPath}");
            }
            Debug.Log("[SubrosaDTTBuilder] ContentPackValidator PASSED with 0 Errors, 0 Warnings! (5 colorways)");

            // 7. Build Addressables pack BEFORE calling NewScene()
            var oldBuilt = Path.Combine(ExportRoot, "BrosubaPandoraDTT");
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
            string packName = pack.name;
            AddressablesPackBuilder.BuildPack(pack, opts);

            // 8. Install directly into BMX Streets\BMX Streets_Data\StreamingAssets\Addressables\Customization\Local Custom\BrosubaPandoraDTT\
            var builtFolder = Path.Combine(ExportRoot, packName);
            if (!Directory.Exists(builtFolder))
                throw new DirectoryNotFoundException($"Expected Addressables output folder not found: {builtFolder}");

            if (Directory.Exists(GameInstallDir))
                Directory.Delete(GameInstallDir, true);
            CopyDirectoryRecursive(builtFolder, GameInstallDir);

            long totalBytes = 0;
            int fileCount = 0;
            foreach (var f in Directory.GetFiles(GameInstallDir, "*", SearchOption.AllDirectories))
            {
                totalBytes += new FileInfo(f).Length;
                fileCount++;
            }
            string installLine = $"Installed: {GameInstallDir} ({fileCount} files, {totalBytes} bytes)";
            Debug.Log("[SubrosaDTTBuilder] " + installLine);
            report.AppendLine(installLine);

            // 9. Render calibrated Unity HDRP Studio Verification Previews (5-colorway + detail closeups!)
            string previewPath = Path.Combine(ExportRoot, "hdrp_subrosa_dtt_preview.png");
            string detailsPath = Path.Combine(ExportRoot, "hdrp_subrosa_dtt_details.png");
            RenderHdrpPreviews(prefabPathsBySlug, previewPath, detailsPath);
            report.AppendLine($"HDRP 5-Colorway Preview: {previewPath}");
            report.AppendLine($"HDRP Detail Closeups   : {detailsPath}");

            File.WriteAllText(ReportPath, report.ToString());
            Debug.Log("[SubrosaDTTBuilder] === Brosuba Pandora DTT Build, Install & HDRP Verification COMPLETE ===");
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
            // Calibrated physical HDRP studio lighting per spec:
            // KeyLight=12000 Lux, FillLight=4500 Lux, RimLight=6500 Lux, fixedExposure=9.0f, ACES, Bloom=0
            CreateDirectionalLight("KeyLight", Quaternion.Euler(34f, -135f, 0f), new Color(1.0f, 0.98f, 0.95f), 12000f, true);
            CreateDirectionalLight("FillLight", Quaternion.Euler(20f, 120f, 0f), new Color(0.86f, 0.91f, 1.0f), 4500f, false);
            CreateDirectionalLight("RimLight", Quaternion.Euler(22f, 35f, 0f), new Color(0.96f, 0.98f, 1.0f), 6500f, false);
            CreateDirectionalLight("UnderFill", Quaternion.Euler(-65f, -165f, 0f), new Color(0.94f, 0.96f, 1.0f), 5500f, false);

            var volGo = new GameObject("StudioVolume");
            var vol = volGo.AddComponent<Volume>();
            vol.isGlobal = true;
            var profile = ScriptableObject.CreateInstance<VolumeProfile>();

            // Soft neutral studio GradientSky so metallic/clearcoat MG_Vehicle reflections read crisply!
            var visEnv = profile.Add<VisualEnvironment>(true);
            visEnv.skyType.overrideState = true;
            visEnv.skyType.value = (int)SkyType.Gradient;
            visEnv.skyAmbientMode.overrideState = true;
            visEnv.skyAmbientMode.value = SkyAmbientMode.Dynamic;

            var gradSky = profile.Add<GradientSky>(true);
            gradSky.top.overrideState = true;
            gradSky.top.value = new Color(0.65f, 0.68f, 0.74f, 1f);
            gradSky.middle.overrideState = true;
            gradSky.middle.value = new Color(0.45f, 0.47f, 0.52f, 1f);
            gradSky.bottom.overrideState = true;
            gradSky.bottom.value = new Color(0.24f, 0.25f, 0.28f, 1f);
            gradSky.skyIntensityMode.overrideState = true;
            gradSky.skyIntensityMode.value = SkyIntensityMode.Exposure;
            gradSky.exposure.overrideState = true;
            gradSky.exposure.value = 9.2f;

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
            // --- RENDER 1: 5-Colorway Calibrated Unity HDRP Lineup ---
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
                floorMat.SetColor("_BaseColor", new Color(0.16f, 0.17f, 0.19f, 1f));
                floorMat.SetFloat("_Smoothness", 0.25f);
                var mr = floor.GetComponent<MeshRenderer>();
                if (mr != null) mr.sharedMaterial = floorMat;
            }

            // Stage all 5 colorways cleanly in Level Bike Space (-15 deg X tilt) facing right (+Z)
            var placements = new[]
            {
                ("black",   0.68f,  0.28f, -9f),
                ("unique",  0.34f,  0.14f, -4f),
                ("white",   0.00f,  0.00f,  0f),
                ("brown",  -0.34f, -0.14f,  4f),
                ("purple", -0.68f, -0.28f,  9f),
            };
            foreach (var (slug, xOff, zOff, yaw) in placements)
            {
                var pf = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths[slug]);
                var inst = UnityEngine.Object.Instantiate(pf);
                inst.transform.position = new Vector3(xOff, 0.0f, zOff);
                inst.transform.rotation = Quaternion.Euler(-15.0f, yaw, 0f);
            }

            var bgCol = new Color(0.11f, 0.12f, 0.14f, 1f);
            var texLineup = RenderCamToTexture(
                new Vector3(1.88f, 0.28f, 0.72f),
                new Vector3(0.02f, -0.14f, -0.32f),
                Vector3.up,
                32f,
                1920,
                1080,
                bgCol);
            File.WriteAllBytes(previewOutPath, texLineup.EncodeToPNG());
            UnityEngine.Object.DestroyImmediate(texLineup);
            Debug.Log($"[SubrosaDTTBuilder] Rendered HDRP 5-colorway preview -> {previewOutPath}");

            // --- RENDER 2: Calibrated Unity HDRP Detail Closeups (HT/DTT/Gusset + BB/Pierced Gothic Bridge) ---
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            SetupHdrpStudioLighting();

            var pfBlack = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths["black"]);
            var hero = UnityEngine.Object.Instantiate(pfBlack);
            hero.transform.position = Vector3.zero;
            hero.transform.rotation = Quaternion.identity;

            // Left Half (960x1080): Full SUBROSA + embossed HT shield crest + teardrop lower DT gusset!
            var texHt = RenderCamToTexture(
                new Vector3(0.42f, 0.012f, 0.12f),
                new Vector3(0.0f, -0.006f, -0.075f),
                Vector3.up,
                30f,
                960,
                1080,
                new Color(0.16f, 0.17f, 0.19f, 1f));

            // Right Half (960x1080): Mid BB (on right!) + 3D pierced gothic scrollwork chainstay bridge (left!) matching 31927.jpg!
            hero.transform.rotation = Quaternion.Euler(-15.0f, 0f, 0f);
            Vector3 bbW = hero.transform.TransformPoint(BBAnchorPos);
            Vector3 brW = hero.transform.TransformPoint(new Vector3(0f, -0.200f, -0.548f));
            Vector3 midB = Vector3.Lerp(bbW, brW, 0.48f);
            var texBb = RenderCamToTexture(
                new Vector3(midB.x, midB.y - 0.25f, midB.z - 0.06f),
                midB,
                Vector3.right,
                32f,
                960,
                1080,
                new Color(0.16f, 0.17f, 0.19f, 1f));

            // Composite side-by-side 1920x1080 HDRP detail verification sheet
            var comp = new Texture2D(1920, 1080, TextureFormat.RGB24, false);
            comp.SetPixels(0, 0, 960, 1080, texHt.GetPixels());
            comp.SetPixels(960, 0, 960, 1080, texBb.GetPixels());
            comp.Apply();
            File.WriteAllBytes(detailsOutPath, comp.EncodeToPNG());
            UnityEngine.Object.DestroyImmediate(texHt);
            UnityEngine.Object.DestroyImmediate(texBb);
            UnityEngine.Object.DestroyImmediate(comp);
            Debug.Log($"[SubrosaDTTBuilder] Rendered HDRP detail closeups -> {detailsOutPath}");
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
            if (mat.HasProperty("_NormalStrength")) mat.SetFloat("_NormalStrength", 0.72f);
            if (mat.HasProperty("_DetailAlbedoScale")) mat.SetFloat("_DetailAlbedoScale", 0f);
            if (mat.HasProperty("_DetailNormalScale")) mat.SetFloat("_DetailNormalScale", 0f);
            if (mat.HasProperty("_DetailSmoothnessScale")) mat.SetFloat("_DetailSmoothnessScale", 0f);
            if (mat.HasProperty("_ClearCoatEnabled")) mat.SetFloat("_ClearCoatEnabled", 0f);
            if (mat.HasProperty("_CoatMaskStrength")) mat.SetFloat("_CoatMaskStrength", 0f);
            mat.DisableKeyword("_MATERIAL_FEATURE_CLEAR_COAT");
            if (mat.HasProperty("_EnableGeometricSpecularAA")) mat.SetFloat("_EnableGeometricSpecularAA", 1f);
            if (mat.HasProperty("_SpecularAAScreenSpaceVariance")) mat.SetFloat("_SpecularAAScreenSpaceVariance", 0.30f);
            if (mat.HasProperty("_SpecularAAThreshold")) mat.SetFloat("_SpecularAAThreshold", 0.15f);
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
