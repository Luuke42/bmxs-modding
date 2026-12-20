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

namespace Luuke42.WtcFiveStarSprocket.Editor
{
    /// <summary>
    /// Stages, validates (ContentPackValidator: 0 Errors, 0 Warnings), builds Addressables,
    /// installs to BOTH BMX Streets customization folders (Steam Local Custom + Documents),
    /// and renders HDRP verification & macro close-up shots for the WTC Five Star 25T CNC BMX Sprocket Pack:
    ///   - BMX_Sprocket_WTC_FiveStar_Turquoise (signature anodized metallic teal #148496)
    ///   - BMX_Sprocket_WTC_FiveStar_Black     (anodized satin jet-black #1D1F22)
    ///   - BMX_Sprocket_WTC_FiveStar_Silver    (raw CNC 6061-T6 aluminum #C8CDD2)
    /// Strict SDK rules (BMX_Sprocket):
    ///   - MG_Vehicle shader, mesh on root GO (0 children), 1 renderer, 1 material
    ///   - <= 5,000 Unity vertices per prefab, 512/512/512 textures (<= 2.0 MB/item)
    ///   - Anti-shimmer metallic tuning: _ClearCoatEnabled=0, _EnableGeometricSpecularAA=1
    /// </summary>
    public static class WtcFiveStarSprocketBuilder
    {
        private const string SourceRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/wtc-fivestar-sprocket";
        private const string AssetRoot = "Assets/MeThePersonFiveStarSprocketPack";
        private const string FbxDir = AssetRoot + "/FBX";
        private const string TexDir = AssetRoot + "/Textures";
        private const string MatDir = AssetRoot + "/Materials";
        private const string PrefabDir = AssetRoot + "/Prefabs";
        private const string IconDir = AssetRoot + "/Icons";
        private const string CoverAssetPath = AssetRoot + "/MeThePersonFiveStarSprocketPack_cover_1920x1080.png";
        private const string PackAssetPath = "Assets/Content/MeThePersonFiveStarSprocketPack.asset";
        private const string ExportRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/wtc-fivestar-sprocket/output";
        private const string SteamInstallDir = "C:/Program Files (x86)/Steam/steamapps/common/BMX Streets/BMX Streets_Data/StreamingAssets/Addressables/Customization/Local Custom/MeThePersonFiveStarSprocketPack";
        private const string DocsInstallDir = "C:/Users/roese/Documents/BMX Streets/Customization/MeThePersonFiveStarSprocketPack";
        private const string ReportPath = "C:/Users/roese/Documents/Modding/MashBoxMapsProject/LocalMapBuilds/wtc_fivestar_build_report.txt";
        private const string VehicleTemplatePath = "Packages/com.mg.mashbox.sdk/Shaders/HDRP/Lit/Vehicle/Resources/MG_Vehicle_Template.mat";
        private const string ValidationRulesPath = "Packages/com.mg.mashbox.sdk/ContentTools/ContentValidationRules.asset";

        private struct VariantSpec
        {
            public string ItemName;
            public string Slug;
            public string MatName;
        }

        private static readonly VariantSpec[] Variants =
        {
            new VariantSpec { ItemName = "BMX_Sprocket_Me The Person_Five Star_Turquoise", Slug = "turquoise", MatName = "WtcFiveStar_Turquoise_Mat" },
            new VariantSpec { ItemName = "BMX_Sprocket_Me The Person_Five Star_Black",     Slug = "black",     MatName = "WtcFiveStar_Black_Mat" },
            new VariantSpec { ItemName = "BMX_Sprocket_Me The Person_Five Star_Silver",    Slug = "silver",    MatName = "WtcFiveStar_Silver_Mat" },
        };

        [MenuItem("Tools/Luuke42/Build Me The Person Five Star 25T Sprocket Pack")]
        public static void BuildAndExportAll()
        {
            var report = new StringBuilder();
            report.AppendLine("=== Me The Person Five Star 25T CNC BMX Sprocket Pack Build Report ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");
            Debug.Log("[WtcFiveStarBuilder] === Starting Me The Person Five Star 25T Sprocket Pack Build ===");

            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");

            foreach (var d in new[] { FbxDir, TexDir, MatDir, PrefabDir, IconDir })
                CleanAssetFolder(d);
            EnsureDir("Assets/Content");
            Directory.CreateDirectory(ExportRoot);
            Directory.CreateDirectory(Path.GetDirectoryName(ReportPath));

            // 1. Copy FBXs, 512px CNC PBR textures, 3 transparent 256px shop icons, and 1920x1080 cover
            CopyFileSet(Path.Combine(SourceRoot, "fbx"), FbxDir, "BMX_Sprocket_Me The Person_Five Star_*.fbx");
            CopyFileSet(Path.Combine(SourceRoot, "icons"), IconDir, "BMX_Sprocket_Me The Person_Five Star_*_Icon.png");
            CopyFileSet(Path.Combine(SourceRoot, "textures"), TexDir, "wtc_fivestar_*.png");

            var coverSrc = Path.Combine(SourceRoot, "output", "MeThePersonFiveStarSprocketPack_cover_1920x1080.png");
            if (!File.Exists(coverSrc))
                throw new FileNotFoundException($"Missing cover: {coverSrc}");
            File.Copy(coverSrc, Path.GetFullPath(CoverAssetPath), true);

            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            // 2. Configure TextureImporters strictly within BMX_Sprocket 512px / 2.0 MB per-item limits
            ConfigureTexture($"{TexDir}/wtc_fivestar_nrm.png", isNormal: true, srgb: false, maxSize: 512);
            foreach (var v in Variants)
            {
                ConfigureTexture($"{TexDir}/wtc_fivestar_{v.Slug}_alb.png",  isNormal: false, srgb: true,  maxSize: 512);
                ConfigureTexture($"{TexDir}/wtc_fivestar_{v.Slug}_mask.png", isNormal: false, srgb: false, maxSize: 512);

                var iconPath = $"{IconDir}/{v.ItemName}_Icon.png";
                var iconImp = AssetImporter.GetAtPath(iconPath) as TextureImporter;
                if (iconImp != null)
                {
                    iconImp.textureType = TextureImporterType.Sprite;
                    iconImp.spriteImportMode = SpriteImportMode.Single;
                    iconImp.alphaIsTransparency = true;
                    iconImp.mipmapEnabled = false;
                    iconImp.maxTextureSize = 256;
                    iconImp.textureCompression = TextureImporterCompression.Compressed;
                    iconImp.SaveAndReimport();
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

            // 3. Configure FBXs, build MG_Vehicle materials & root-mesh Prefabs (0 children)
            var templateMat = AssetDatabase.LoadAssetAtPath<Material>(VehicleTemplatePath);
            var vehicleShader = Shader.Find("MGShaders/HDRP/Lit/MG_Vehicle");
            if (templateMat == null && vehicleShader == null)
                throw new InvalidOperationException("Neither MG_Vehicle_Template.mat nor shader MGShaders/HDRP/Lit/MG_Vehicle found!");

            var prefabs = new List<GameObject>();
            var icons = new List<Texture2D>();
            var prefabPaths = new Dictionary<string, string>();

            foreach (var v in Variants)
            {
                string fbxPath = $"{FbxDir}/{v.ItemName}.fbx";
                var mi = AssetImporter.GetAtPath(fbxPath) as ModelImporter;
                if (mi == null)
                    throw new FileNotFoundException($"Missing FBX: {fbxPath}");
                mi.importAnimation = false;
                mi.animationType = ModelImporterAnimationType.None;
                mi.isReadable = false;
                mi.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
                mi.globalScale = 1f;
                mi.useFileScale = true;
                mi.importBlendShapes = false;
                mi.importNormals = ModelImporterNormals.Import;
                mi.SaveAndReimport();

                var srcGo = AssetDatabase.LoadAssetAtPath<GameObject>(fbxPath);
                var srcMf = srcGo != null ? srcGo.GetComponentInChildren<MeshFilter>(true) : null;
                if (srcMf == null || srcMf.sharedMesh == null)
                    throw new InvalidOperationException($"No MeshFilter/sharedMesh inside {fbxPath}");

                var mesh = srcMf.sharedMesh;
                var b = mesh.bounds;
                string boundsLine = $"  {v.ItemName}: verts={mesh.vertexCount} tris={mesh.triangles.Length / 3} bounds=min({b.min.x:F4},{b.min.y:F4},{b.min.z:F4}) max({b.max.x:F4},{b.max.y:F4},{b.max.z:F4}) size=({b.size.x * 1000f:F2}x{b.size.y * 1000f:F2}x{b.size.z * 1000f:F2} mm)";
                Debug.Log("[WtcFiveStarBuilder]" + boundsLine);
                report.AppendLine(boundsLine);

                var mat = MakeMat(
                    v.MatName,
                    templateMat,
                    vehicleShader,
                    $"{TexDir}/wtc_fivestar_{v.Slug}_alb.png",
                    $"{TexDir}/wtc_fivestar_nrm.png",
                    $"{TexDir}/wtc_fivestar_{v.Slug}_mask.png");

                var root = new GameObject(v.ItemName);
                root.transform.localPosition = Vector3.zero;
                root.transform.localRotation = Quaternion.identity;
                root.transform.localScale = Vector3.one;
                root.AddComponent<MeshFilter>().sharedMesh = mesh;
                root.AddComponent<MeshRenderer>().sharedMaterials = new[] { mat };

                string prefabPath = $"{PrefabDir}/{v.ItemName}.prefab";
                var savedPrefab = PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
                UnityEngine.Object.DestroyImmediate(root);

                prefabs.Add(savedPrefab);
                prefabPaths[v.Slug] = prefabPath;

                var iconTex = AssetDatabase.LoadAssetAtPath<Texture2D>($"{IconDir}/{v.ItemName}_Icon.png");
                if (iconTex != null) icons.Add(iconTex);
            }
            AssetDatabase.SaveAssets();

            report.AppendLine($"Items: {prefabs.Count}");
            report.AppendLine($"Icons: {icons.Count}");

            // 4. Create/update ContentPackDefinition
            var pack = AssetDatabase.LoadAssetAtPath<ContentPackDefinition>(PackAssetPath);
            if (pack == null)
            {
                pack = ScriptableObject.CreateInstance<ContentPackDefinition>();
                AssetDatabase.CreateAsset(pack, PackAssetPath);
            }
            pack.PackGroup = "MeThePersonFiveStarSprocket";
            pack.PublisingToGameName = "BMXS";
            pack.SetPublishTargetGame("BMXS");
            pack.summary = "Me The Person Five Star 25T CNC 6061-T6 BMX Sprocket Pack: precision 25-tooth 1/8\" chainring with iconic 5-star converging twin-strut CNC cutouts, 45-degree chamfered pockets, machined horseshoe crankarm drive-bolt boss, 23.8 mm center spindle bore with inset 19 mm adapter collar, and crisp laser-etched rim graphics in 3 anodized/CNC finishes (Turquoise, Black, Raw Silver).";
            pack.mainScreenshot = AssetDatabase.LoadAssetAtPath<Texture2D>(CoverAssetPath);
            pack._items = prefabs;
            pack._icons = icons;
            pack.BuildToCustomFolder = false;
            EditorUtility.SetDirty(pack);
            AssetDatabase.SaveAssets();

            // 5. Strict ContentPackValidator gate: Errors=0, Warnings=0!
            var rules = AssetDatabase.LoadAssetAtPath<ContentValidationRules>(ValidationRulesPath);
            var issues = ContentPackValidator.ValidatePack(pack, rules);
            int errCount = 0;
            int warnCount = 0;
            report.AppendLine("Validation Issues:");
            foreach (var iss in issues)
            {
                report.AppendLine($"  [{iss.severity}] {iss.message}");
                if (iss.severity == ContentPackValidator.Severity.Error)
                {
                    errCount++;
                    Debug.LogError("[WtcFiveStarValidator ERROR] " + iss.message);
                }
                else if (iss.severity == ContentPackValidator.Severity.Warning)
                {
                    warnCount++;
                    Debug.LogWarning("[WtcFiveStarValidator WARNING] " + iss.message);
                }
                else
                {
                    Debug.Log("[WtcFiveStarValidator INFO] " + iss.message);
                }
            }
            report.AppendLine($"Summary: Errors={errCount}, Warnings={warnCount}, Total={issues.Count}");
            if (errCount > 0 || warnCount > 0)
            {
                File.WriteAllText(ReportPath, report.ToString());
                throw new InvalidOperationException($"ContentPackValidator failed: Errors={errCount}, Warnings={warnCount}. See {ReportPath}");
            }
            Debug.Log("[WtcFiveStarBuilder] ContentPackValidator PASSED with Errors=0, Warnings=0!");

            // 6. Build Addressables pack BEFORE NewScene()
            var oldBuilt = Path.Combine(ExportRoot, "MeThePersonFiveStarSprocketPack");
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

            // 7. Dual-install cleanly to Steam Local Custom + Documents Customization (NEVER touch other packs!)
            var builtFolder = Path.Combine(ExportRoot, packName);
            if (!Directory.Exists(builtFolder))
                throw new DirectoryNotFoundException($"Expected Addressables output folder not found: {builtFolder}");

            foreach (var dst in new[] { SteamInstallDir, DocsInstallDir })
            {
                if (Directory.Exists(dst))
                    Directory.Delete(dst, true);
                CopyDirectoryRecursive(builtFolder, dst);
                long totalBytes = 0;
                int fileCount = 0;
                foreach (var f in Directory.GetFiles(dst, "*", SearchOption.AllDirectories))
                {
                    totalBytes += new FileInfo(f).Length;
                    fileCount++;
                }
                string installLine = $"Installed: {dst} ({fileCount} files, {totalBytes} bytes)";
                Debug.Log("[WtcFiveStarBuilder] " + installLine);
                report.AppendLine(installLine);
            }

            // 8. Render HDRP verification + macro close-up shots with metallic studio sky reflections
            string previewPath = Path.Combine(ExportRoot, "hdrp_wtc_fivestar_preview.png");
            string closeupPath = Path.Combine(ExportRoot, "hdrp_wtc_fivestar_closeup.png");
            RenderHdrpPreviews(prefabPaths, previewPath, closeupPath);
            report.AppendLine($"HDRP Preview: {previewPath}");
            report.AppendLine($"HDRP Closeup: {closeupPath}");

            File.WriteAllText(ReportPath, report.ToString());
            Debug.Log("[WtcFiveStarBuilder] === WTC Five Star 25T Sprocket Pack Build & Dual Install COMPLETE ===");
        }

        private static void RenderHdrpPreviews(Dictionary<string, string> prefabPaths, string previewPngPath, string closeupPngPath)
        {
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            // Dark anodized-product studio floor
            var floor = GameObject.CreatePrimitive(PrimitiveType.Plane);
            floor.transform.position = new Vector3(0f, -0.056f, 0f);
            floor.transform.localScale = new Vector3(1.5f, 1f, 1.5f);
            var litShader = Shader.Find("HDRP/Lit");
            if (litShader != null)
            {
                var floorMat = new Material(litShader);
                floorMat.SetColor("_BaseColor", new Color(0.065f, 0.075f, 0.088f, 1f));
                floorMat.SetFloat("_Smoothness", 0.25f);
                var mr = floor.GetComponent<MeshRenderer>();
                if (mr != null) mr.sharedMaterial = floorMat;
            }

            // Studio directional lights positioned to graze the 45-deg CNC chamfers and lathe rings
            CreateDirLight("Key",  Quaternion.Euler(36f, -142f, 0f), new Color(1.0f, 0.98f, 0.95f), 16000f, true);
            CreateDirLight("Fill", Quaternion.Euler(22f,  132f, 0f), new Color(0.86f, 0.94f, 1.0f),  8500f, false);
            CreateDirLight("Rim",  Quaternion.Euler(28f,   18f, 0f), new Color(0.95f, 0.98f, 1.0f), 11000f, false);

            // Global HDRP Volume with GradientSky so metallic anodized aluminum reflects a clean bright studio dome!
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
            gradSky.top.value = new Color(0.92f, 0.96f, 1.0f, 1f);
            gradSky.middle.overrideState = true;
            gradSky.middle.value = new Color(0.56f, 0.62f, 0.68f, 1f);
            gradSky.bottom.overrideState = true;
            gradSky.bottom.value = new Color(0.14f, 0.16f, 0.19f, 1f);
            gradSky.gradientDiffusion.overrideState = true;
            gradSky.gradientDiffusion.value = 1.2f;
            gradSky.exposure.overrideState = true;
            gradSky.exposure.value = 10.6f;

            var exposure = profile.Add<Exposure>(true);
            exposure.mode.overrideState = true;
            exposure.mode.value = ExposureMode.Fixed;
            exposure.fixedExposure.overrideState = true;
            exposure.fixedExposure.value = 9.3f;

            var tone = profile.Add<Tonemapping>(true);
            tone.mode.overrideState = true;
            tone.mode.value = TonemappingMode.ACES;

            var bloom = profile.Add<Bloom>(true);
            bloom.intensity.overrideState = true;
            bloom.intensity.value = 0f;

            vol.sharedProfile = profile;

            var camGo = new GameObject("PreviewCam");
            var cam = camGo.AddComponent<Camera>();
            cam.nearClipPlane = 0.01f;
            cam.farClipPlane = 10f;
            var hdCam = camGo.AddComponent<HDAdditionalCameraData>();
            hdCam.clearColorMode = HDAdditionalCameraData.ClearColorMode.Color;
            hdCam.backgroundColorHDR = new Color(0.055f, 0.065f, 0.078f, 1f);

            // Helper rotation: bring sprocket's outboard (-X) face to face camera (-Z),
            // with 12 o'clock (+Z_local) pointing UP (+Y_world) and 3 o'clock (+Y_local) pointing RIGHT (+X_world)!
            // Verify:
            //   Step 1: Quaternion.Euler(-90, 0, 0) maps local +Z -> +Y (up!), local +Y -> -Z, local -X -> -X
            //   Step 2: Rotate -90 deg around World Y: maps local -X -> -Z (facing camera!), local +Z -> +Y (up!), local +Y -> +X (right!)
            //   Verify by transforming basis vectors with qUpright = Euler(0, -90, 0) * Euler(-90, 0, 0):
            //     local (0,0,1) [12 o'clock] -> Euler(-90,0,0) = (0,1,0) -> Euler(0,-90,0) = (0,+1,0) UP!
            //     local (0,1,0) [3 o'clock]  -> Euler(-90,0,0) = (0,0,-1) -> Euler(0,-90,0) = (+1,0,0) RIGHT!
            //     local (-1,0,0) [front -X]  -> Euler(-90,0,0) = (-1,0,0) -> Euler(0,-90,0) = (0,0,-1) TOWARD CAMERA!
            Quaternion qUpright = Quaternion.Euler(0f, -90f, 0f) * Quaternion.Euler(-90f, 0f, 0f);

            var pfTurq = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths["turquoise"]);
            var pfBlk  = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths["black"]);
            var pfSilv = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths["silver"]);

            // Shot 1: 3-Colorway HDRP Verification Lineup (Left: Black, Center: Turquoise Hero, Right: Raw Silver)
            var instBlk = UnityEngine.Object.Instantiate(pfBlk);
            instBlk.transform.position = new Vector3(-0.118f, 0.0f, 0.014f);
            instBlk.transform.rotation = Quaternion.Euler(-6f, 20f, 0f) * qUpright;

            var instTurq = UnityEngine.Object.Instantiate(pfTurq);
            instTurq.transform.position = new Vector3(0.0f, 0.002f, -0.006f);
            instTurq.transform.rotation = Quaternion.Euler(-6f, 6f, 0f) * qUpright;

            var instSilv = UnityEngine.Object.Instantiate(pfSilv);
            instSilv.transform.position = new Vector3(0.118f, 0.0f, 0.014f);
            instSilv.transform.rotation = Quaternion.Euler(-6f, -20f, 0f) * qUpright;

            cam.fieldOfView = 26f;
            camGo.transform.position = new Vector3(0.0f, 0.036f, -0.44f);
            camGo.transform.LookAt(new Vector3(0.0f, 0.0f, 0.0f), Vector3.up);
            CaptureCamera(cam, 1920, 1080, previewPngPath);

            UnityEngine.Object.DestroyImmediate(instBlk);
            UnityEngine.Object.DestroyImmediate(instTurq);
            UnityEngine.Object.DestroyImmediate(instSilv);

            // Shot 2: Tight Macro Close-Up of Anodized Turquoise 25T (45-deg CNC chamfers, drive-bolt boss, 19mm collar & laser etch!)
            var instMacro = UnityEngine.Object.Instantiate(pfTurq);
            instMacro.transform.position = Vector3.zero;
            instMacro.transform.rotation = Quaternion.Euler(-12f, -24f, 0f) * qUpright;

            cam.fieldOfView = 24f;
            camGo.transform.position = new Vector3(0.0f, 0.018f, -0.255f);
            camGo.transform.LookAt(new Vector3(0.0f, -0.002f, 0.0f), Vector3.up);
            CaptureCamera(cam, 1920, 1080, closeupPngPath);

            UnityEngine.Object.DestroyImmediate(instMacro);
        }

        private static void CaptureCamera(Camera cam, int w, int h, string outPngPath)
        {
            var rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32);
            rt.Create();
            cam.targetTexture = rt;
            // Render multiple frames so HDRP dynamic sky reflection & TAA/specular pipeline settle cleanly
            for (int i = 0; i < 4; i++)
                cam.Render();

            RenderTexture.active = rt;
            var tex = new Texture2D(w, h, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, w, h), 0, 0);
            tex.Apply();
            File.WriteAllBytes(outPngPath, tex.EncodeToPNG());
            RenderTexture.active = null;
            cam.targetTexture = null;
            rt.Release();
            UnityEngine.Object.DestroyImmediate(rt);
            UnityEngine.Object.DestroyImmediate(tex);
        }

        private static void CreateDirLight(string name, Quaternion rot, Color col, float lux, bool shadows)
        {
            var go = new GameObject(name);
            go.transform.rotation = rot;
            var l = go.AddComponent<Light>();
            l.type = LightType.Directional;
            l.color = col;
            l.intensity = lux;
            l.shadows = shadows ? LightShadows.Soft : LightShadows.None;
            var hd = go.AddComponent<HDAdditionalLightData>();
            hd.intensity = lux;
            hd.lightUnit = LightUnit.Lux;
            hd.EnableShadows(shadows);
        }

        private static Material MakeMat(string name, Material templateMat, Shader fallback, string albPath, string nrmPath, string maskPath)
        {
            var path = $"{MatDir}/{name}.mat";
            if (AssetDatabase.LoadAssetAtPath<Material>(path) != null)
                AssetDatabase.DeleteAsset(path);
            var mat = templateMat != null ? new Material(templateMat) { name = name } : new Material(fallback) { name = name };
            AssetDatabase.CreateAsset(mat, path);

            foreach (var unused in new[] { "_CoatMaskMap", "_DetailColorMap", "_DetailMap", "_EmissiveColorMap", "_StickerMap" })
            {
                if (mat.HasProperty(unused)) mat.SetTexture(unused, null);
            }
            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", Color.white);
            if (mat.HasProperty("_MetallicRemapMin")) mat.SetFloat("_MetallicRemapMin", 0f);
            if (mat.HasProperty("_MetallicRemapMax")) mat.SetFloat("_MetallicRemapMax", 1f);
            if (mat.HasProperty("_SmoothnessRemapMin")) mat.SetFloat("_SmoothnessRemapMin", 0f);
            if (mat.HasProperty("_SmoothnessRemapMax")) mat.SetFloat("_SmoothnessRemapMax", 1f);
            if (mat.HasProperty("_AORemapMin")) mat.SetFloat("_AORemapMin", 0f);
            if (mat.HasProperty("_AORemapMax")) mat.SetFloat("_AORemapMax", 1f);
            if (mat.HasProperty("_NormalStrength")) mat.SetFloat("_NormalStrength", 0.65f);
            if (mat.HasProperty("_DetailAlbedoScale")) mat.SetFloat("_DetailAlbedoScale", 0f);
            if (mat.HasProperty("_DetailNormalScale")) mat.SetFloat("_DetailNormalScale", 0f);
            if (mat.HasProperty("_DetailSmoothnessScale")) mat.SetFloat("_DetailSmoothnessScale", 0f);
            if (mat.HasProperty("_ClearCoatEnabled")) mat.SetFloat("_ClearCoatEnabled", 0f);
            if (mat.HasProperty("_CoatMaskStrength")) mat.SetFloat("_CoatMaskStrength", 0f);
            if (mat.HasProperty("_EnableGeometricSpecularAA")) mat.SetFloat("_EnableGeometricSpecularAA", 1f);
            if (mat.HasProperty("_SpecularAAScreenSpaceVariance")) mat.SetFloat("_SpecularAAScreenSpaceVariance", 0.15f);
            if (mat.HasProperty("_SpecularAAThreshold")) mat.SetFloat("_SpecularAAThreshold", 0.25f);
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
            imp.mipmapEnabled = true;
            imp.isReadable = false;
            imp.maxTextureSize = maxSize;
            imp.textureCompression = TextureImporterCompression.Compressed;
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
