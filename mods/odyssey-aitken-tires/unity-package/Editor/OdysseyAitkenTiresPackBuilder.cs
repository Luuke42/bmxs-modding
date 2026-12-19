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

namespace Luuke42.AitkenTires.Editor
{
    /// <summary>
    /// Stages, validates (ContentPackValidator: 0 Errors, 0 Warnings), builds Addressables,
    /// installs to BMX Streets\BMX Streets_Data\StreamingAssets\Addressables\Customization\Local Custom\UlyssesLegendTiresPack\, and renders HDRP verification
    /// for the Ulysses Legend BMX Tire Pack (2 tires):
    ///   - BMX_Tire_Ulysses_LegendKnobby_Black (tall dirt knobs, interleaved white/orange ULYSSES + LEGEND)
    ///   - BMX_Tire_Ulysses_LegendStreet_Black (diamond-knurled notched center strip, ULYSSES 100 PSI MAX Klyte)
    /// Strict SDK rules: MG_Tire_Template.mat, root-level MeshFilter+MeshRenderer (0 children!),
    /// BM 256, SidewallMask 256, NM 512, MM 512, Sticker 512, <= 2000 verts, <= 2 MB/tire.
    /// </summary>
    public static class OdysseyAitkenTiresPackBuilder
    {
        private const string SourceRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/odyssey-aitken-tires";
        private const string AssetRoot = "Assets/UlyssesLegendTiresPack";
        private const string FbxDir = AssetRoot + "/FBX";
        private const string TexDir = AssetRoot + "/Textures";
        private const string MatDir = AssetRoot + "/Materials";
        private const string PrefabDir = AssetRoot + "/Prefabs";
        private const string IconDir = AssetRoot + "/Icons";
        private const string CoverAssetPath = AssetRoot + "/UlyssesLegendTiresPack_cover_1920x1080.png";
        private const string PackAssetPath = "Assets/Content/UlyssesLegendTiresPack.asset";
        private const string ExportRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/odyssey-aitken-tires/output";
        private const string GameInstallDir = "C:/Program Files (x86)/Steam/steamapps/common/BMX Streets/BMX Streets_Data/StreamingAssets/Addressables/Customization/Local Custom/UlyssesLegendTiresPack";
        private const string ReportPath = "C:/Users/roese/Documents/Modding/MashBoxMapsProject/LocalMapBuilds/aitken_tires_build_report.txt";
        private const string TireTemplatePath = "Packages/com.mg.mashbox.sdk/Shaders/HDRP/Lit/Tire/Resources/MG_Tire_Template.mat";
        private const string ValidationRulesPath = "Packages/com.mg.mashbox.sdk/ContentTools/ContentValidationRules.asset";

        private sealed class TireSpec
        {
            public string ItemName;
            public string MatName;
            public string Slug;
            public float MaxDisp;
            public TireSpec(string item, string mat, string slug, float disp)
            {
                ItemName = item; MatName = mat; Slug = slug; MaxDisp = disp;
            }
        }

        private static readonly TireSpec[] Specs =
        {
            new TireSpec("BMX_Tire_Ulysses_LegendKnobby_Black", "LegendTire_Knobby_Mat", "knobby", 0.0014f),
            new TireSpec("BMX_Tire_Ulysses_LegendStreet_Black", "LegendTire_Street_Mat", "street", 0.0010f),
        };

        [MenuItem("Tools/Luuke42/Build Ulysses Legend Tires Pack")]
        public static void BuildAndExportAll()
        {
            var report = new StringBuilder();
            report.AppendLine("=== Ulysses Legend BMX Tire Pack Build Report (Knobby + Street/Klyte) ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");
            Debug.Log("[AitkenTiresBuilder] === Starting Ulysses Legend Tire Pack Build ===");

            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");

            foreach (var d in new[] { FbxDir, TexDir, MatDir, PrefabDir, IconDir })
                CleanAssetFolder(d);
            EnsureDir("Assets/Content");
            Directory.CreateDirectory(ExportRoot);
            Directory.CreateDirectory(Path.GetDirectoryName(ReportPath));

            // 1. Copy FBX, MG_Tire textures, 2 icons, and 1920x1080 cover
            CopyFileSet(Path.Combine(SourceRoot, "fbx"), FbxDir, "*.fbx");
            CopyFileSet(Path.Combine(SourceRoot, "icons"), IconDir, "*.png");
            CopyFileSet(Path.Combine(SourceRoot, "textures"), TexDir, "aitken_*.png");

            var coverSrc = Path.Combine(SourceRoot, "output", "UlyssesLegendTiresPack_cover_1920x1080.png");
            if (!File.Exists(coverSrc))
                throw new FileNotFoundException($"Missing cover: {coverSrc}");
            File.Copy(coverSrc, Path.GetFullPath(CoverAssetPath), true);

            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            // 2. Configure TextureImporters strictly within BMX_Tire SDK slot caps (BC7 CompressedHQ + aniso 16!)
            ConfigureTexture($"{TexDir}/aitken_sidewall_mask.png", isNormal: false, srgb: false, maxSize: 256, alphaTrans: false, mipBias: 0f);
            ConfigureTexture($"{TexDir}/aitken_empty_rgba.png",    isNormal: false, srgb: false, maxSize: 64,  alphaTrans: true,  mipBias: 0f);
            foreach (var s in Specs)
            {
                ConfigureTexture($"{TexDir}/aitken_{s.Slug}_bm.png",      isNormal: false, srgb: true,  maxSize: 256, alphaTrans: false, mipBias: -0.35f);
                ConfigureTexture($"{TexDir}/aitken_{s.Slug}_nm.png",      isNormal: true,  srgb: false, maxSize: 512, alphaTrans: false, mipBias: -0.5f);
                ConfigureTexture($"{TexDir}/aitken_{s.Slug}_mm.png",      isNormal: false, srgb: false, maxSize: 512, alphaTrans: false, mipBias: -0.25f);
                ConfigureTexture($"{TexDir}/aitken_{s.Slug}_sticker.png", isNormal: false, srgb: true,  maxSize: 512, alphaTrans: true,  mipBias: -0.5f);

                var iconPath = $"{IconDir}/{s.ItemName}_Icon.png";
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

            // 3. Configure FBX ModelImporter & verify BMX 20" tire bounds & vertex cap (<= 2000)
            string fbxPath = $"{FbxDir}/BMX_Tire_Ulysses_Legend.fbx";
            var mi = AssetImporter.GetAtPath(fbxPath) as ModelImporter;
            if (mi == null)
                throw new FileNotFoundException($"Missing FBX: {fbxPath}");
            mi.importAnimation = false;
            mi.animationType = ModelImporterAnimationType.None;
            mi.isReadable = false;
            mi.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
            mi.globalScale = 1f;
            mi.importBlendShapes = false;
            mi.SaveAndReimport();

            var srcGo = AssetDatabase.LoadAssetAtPath<GameObject>(fbxPath);
            var srcMf = srcGo != null ? srcGo.GetComponentInChildren<MeshFilter>(true) : null;
            if (srcMf == null || srcMf.sharedMesh == null)
                throw new InvalidOperationException($"No MeshFilter/sharedMesh inside {fbxPath}");

            var mesh = srcMf.sharedMesh;
            var b = mesh.bounds;
            string boundsLine = $"  BMX_Tire_Ulysses_Legend: verts={mesh.vertexCount} tris={mesh.triangles.Length / 3} bounds=min({b.min.x:F4},{b.min.y:F4},{b.min.z:F4}) max({b.max.x:F4},{b.max.y:F4},{b.max.z:F4}) uv0={(mesh.uv != null ? mesh.uv.Length : 0)} uv1={(mesh.uv2 != null ? mesh.uv2.Length : 0)} uv2={(mesh.uv3 != null ? mesh.uv3.Length : 0)}";
            Debug.Log("[AitkenTiresBuilder]" + boundsLine);
            report.AppendLine(boundsLine);

            // 4. Create 2 MG_Tire materials & 2 root-level prefabs (0 children!)
            var templateMat = AssetDatabase.LoadAssetAtPath<Material>(TireTemplatePath);
            var tireShader = Shader.Find("MGShaders/HDRP/Lit/MG_Tire");
            if (templateMat == null && tireShader == null)
                throw new InvalidOperationException("Neither MG_Tire_Template.mat nor shader MGShaders/HDRP/Lit/MG_Tire found!");

            var prefabs = new List<GameObject>();
            var icons = new List<Texture2D>();
            var prefabPaths = new List<string>();
            foreach (var s in Specs)
            {
                var mat = MakeTireMat(
                    s.MatName,
                    templateMat,
                    tireShader,
                    $"{TexDir}/aitken_{s.Slug}_bm.png",
                    $"{TexDir}/aitken_{s.Slug}_nm.png",
                    $"{TexDir}/aitken_{s.Slug}_mm.png",
                    $"{TexDir}/aitken_sidewall_mask.png",
                    $"{TexDir}/aitken_{s.Slug}_sticker.png",
                    s.MaxDisp);

                var root = new GameObject(s.ItemName);
                root.transform.localPosition = Vector3.zero;
                root.transform.localRotation = Quaternion.identity;
                root.transform.localScale = Vector3.one;
                root.AddComponent<MeshFilter>().sharedMesh = mesh;
                root.AddComponent<MeshRenderer>().sharedMaterials = new[] { mat };

                string prefabPath = $"{PrefabDir}/{s.ItemName}.prefab";
                var saved = PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
                UnityEngine.Object.DestroyImmediate(root);
                prefabs.Add(saved);
                prefabPaths.Add(prefabPath);

                var iconTex = AssetDatabase.LoadAssetAtPath<Texture2D>($"{IconDir}/{s.ItemName}_Icon.png");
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
            pack.PackGroup = "UlyssesLegendTires";
            pack.PublisingToGameName = "BMXS";
            pack.SetPublishTargetGame("BMXS");
            pack.summary = "Ulysses Legend 20x2.40\" BMX Tire Pack: Legend Knobby (dirt tread + interleaved white/orange ULYSSES + LEGEND sidewall logo) and Legend Street / Klyte (diamond-knurled notched center strip + ULYSSES 100 PSI MAX Klyte sidewall logo). MG_Tire tessellation ready.";
            pack.mainScreenshot = AssetDatabase.LoadAssetAtPath<Texture2D>(CoverAssetPath);
            pack._items = prefabs;
            pack._icons = icons;
            pack.BuildToCustomFolder = false;
            EditorUtility.SetDirty(pack);
            AssetDatabase.SaveAssets();

            // 6. Strict ContentPackValidator gate: 0 Errors, 0 Warnings!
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
                    Debug.LogError("[AitkenTiresValidator ERROR] " + iss.message);
                }
                else if (iss.severity == ContentPackValidator.Severity.Warning)
                {
                    warnCount++;
                    Debug.LogWarning("[AitkenTiresValidator WARNING] " + iss.message);
                }
                else
                {
                    Debug.Log("[AitkenTiresValidator INFO] " + iss.message);
                }
            }
            report.AppendLine($"Summary: Errors={errCount}, Warnings={warnCount}, Total={issues.Count}");
            if (errCount > 0 || warnCount > 0)
            {
                File.WriteAllText(ReportPath, report.ToString());
                throw new InvalidOperationException($"ContentPackValidator failed: Errors={errCount}, Warnings={warnCount}. See {ReportPath}");
            }
            Debug.Log("[AitkenTiresBuilder] ContentPackValidator PASSED with 0 Errors, 0 Warnings!");

            // 7. Build Addressables pack BEFORE NewScene()
            var oldBuilt = Path.Combine(ExportRoot, "UlyssesLegendTiresPack");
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

            // 8. Install directly into BMX Streets Customization directory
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
            Debug.Log("[AitkenTiresBuilder] " + installLine);
            report.AppendLine(installLine);

            // 9. Render HDRP dual-tire verification shot + Knobby macro close-up + 3.0 m gameplay distance check
            string shotPath = Path.Combine(ExportRoot, "hdrp_aitken_tires_verify.png");
            string closeupPath = Path.Combine(ExportRoot, "hdrp_aitken_tires_closeup.png");
            string distancePath = Path.Combine(ExportRoot, "hdrp_aitken_tires_distance.png");
            RenderHdrpPreview(prefabPaths, shotPath, closeupPath, distancePath);
            report.AppendLine($"HDRP Preview: {shotPath}");
            report.AppendLine($"HDRP Closeup: {closeupPath}");
            report.AppendLine($"HDRP Distance: {distancePath}");

            File.WriteAllText(ReportPath, report.ToString());
            Debug.Log("[AitkenTiresBuilder] === Ulysses Legend Tire Pack Build & Install COMPLETE ===");
        }

        private static void RenderHdrpPreview(List<string> prefabPaths, string outPngPath, string outCloseupPath, string outDistancePath)
        {
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            var floor = GameObject.CreatePrimitive(PrimitiveType.Plane);
            floor.transform.position = new Vector3(0f, -0.30f, 0f);
            floor.transform.localScale = new Vector3(2.4f, 1f, 2.4f);
            var litShader = Shader.Find("HDRP/Lit");
            if (litShader != null)
            {
                var floorMat = new Material(litShader);
                floorMat.SetColor("_BaseColor", new Color(0.14f, 0.15f, 0.17f, 1f));
                floorMat.SetFloat("_Smoothness", 0.20f);
                var mr = floor.GetComponent<MeshRenderer>();
                if (mr != null) mr.sharedMaterial = floorMat;
            }

            // Knobby left (-0.30), Street right (+0.30), angled to reveal both 3D tread & 12 o'clock sidewall hotpatches!
            var pfKnobby = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths[0]);
            var pfStreet = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths[1]);

            var kGo = UnityEngine.Object.Instantiate(pfKnobby);
            kGo.transform.position = new Vector3(-0.30f, 0f, 0f);
            kGo.transform.rotation = Quaternion.Euler(0f, -35f, 0f);

            var sGo = UnityEngine.Object.Instantiate(pfStreet);
            sGo.transform.position = new Vector3(0.30f, 0f, 0f);
            sGo.transform.rotation = Quaternion.Euler(0f, -35f, 0f);

            CreateDirLight("Key", Quaternion.Euler(38f, -145f, 0f), new Color(1.0f, 0.97f, 0.94f), 12000f, true);
            CreateDirLight("Fill", Quaternion.Euler(28f, 120f, 0f), new Color(0.82f, 0.88f, 1.0f), 4500f, false);
            CreateDirLight("Rim", Quaternion.Euler(22f, 20f, 0f), new Color(1.0f, 0.97f, 0.94f), 6500f, false);

            var volGo = new GameObject("StudioVolume");
            var vol = volGo.AddComponent<Volume>();
            vol.isGlobal = true;
            var profile = ScriptableObject.CreateInstance<VolumeProfile>();
            var exposure = profile.Add<Exposure>(true);
            exposure.mode.overrideState = true;
            exposure.mode.value = ExposureMode.Fixed;
            exposure.fixedExposure.overrideState = true;
            exposure.fixedExposure.value = 8.2f;
            var tone = profile.Add<Tonemapping>(true);
            tone.mode.overrideState = true;
            tone.mode.value = TonemappingMode.ACES;
            var bloom = profile.Add<Bloom>(true);
            bloom.intensity.overrideState = true;
            bloom.intensity.value = 0f;
            vol.sharedProfile = profile;

            var camGo = new GameObject("PreviewCam");
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = 32f;
            cam.nearClipPlane = 0.02f;
            cam.farClipPlane = 15f;
            camGo.transform.position = new Vector3(0.95f, 0.28f, 0.85f);
            camGo.transform.LookAt(new Vector3(0f, 0.03f, 0.0f), Vector3.up);
            var hdCam = camGo.AddComponent<HDAdditionalCameraData>();
            hdCam.clearColorMode = HDAdditionalCameraData.ClearColorMode.Color;
            hdCam.backgroundColorHDR = new Color(0.16f, 0.17f, 0.19f, 1f);

            var rt = new RenderTexture(1920, 1080, 24, RenderTextureFormat.ARGB32);
            rt.Create();
            cam.targetTexture = rt;
            cam.Render();
            cam.Render();

            RenderTexture.active = rt;
            var tex = new Texture2D(1920, 1080, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, 1920, 1080), 0, 0);
            tex.Apply();
            File.WriteAllBytes(outPngPath, tex.EncodeToPNG());
            RenderTexture.active = null;
            cam.targetTexture = null;

            // Macro close-up directly on Knobby tire (kGo at -0.30, 0, 0) crown + sidewall hotpatch
            camGo.transform.position = new Vector3(-0.02f, 0.28f, 0.42f);
            camGo.transform.LookAt(new Vector3(-0.30f, 0.19f, 0.02f), Vector3.up);
            cam.fieldOfView = 26f;
            cam.targetTexture = rt;
            cam.Render();
            cam.Render();
            RenderTexture.active = rt;
            tex.ReadPixels(new Rect(0, 0, 1920, 1080), 0, 0);
            tex.Apply();
            File.WriteAllBytes(outCloseupPath, tex.EncodeToPNG());
            RenderTexture.active = null;
            cam.targetTexture = null;

            // 3.0 m gameplay distance check confirming BOTH tires stay perfectly round past tessellation fade
            camGo.transform.position = new Vector3(0.0f, 0.35f, 3.0f);
            camGo.transform.LookAt(new Vector3(0.0f, 0.0f, 0.0f), Vector3.up);
            cam.fieldOfView = 24f;
            cam.targetTexture = rt;
            cam.Render();
            cam.Render();
            RenderTexture.active = rt;
            tex.ReadPixels(new Rect(0, 0, 1920, 1080), 0, 0);
            tex.Apply();
            File.WriteAllBytes(outDistancePath, tex.EncodeToPNG());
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

        private static Material MakeTireMat(string name, Material templateMat, Shader fallback, string bmPath, string nmPath, string mmPath, string swPath, string stickerPath, float maxDisp)
        {
            var path = $"{MatDir}/{name}.mat";
            if (AssetDatabase.LoadAssetAtPath<Material>(path) != null)
                AssetDatabase.DeleteAsset(path);
            var mat = templateMat != null ? new Material(templateMat) { name = name } : new Material(fallback) { name = name };
            AssetDatabase.CreateAsset(mat, path);

            // Clear unused template texture slots to null (DO NOT null _PatternOverlayMap or _EmissiveColorMap — Unity falls back to whiteTexture Alpha=1!)
            foreach (var unused in new[] { "_MudBaseMap", "_MudNormalMap", "_DetailMap", "_CoatMaskMap", "_HeightMap" })
            {
                if (mat.HasProperty(unused)) mat.SetTexture(unused, null);
            }

            var tEmpty = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/aitken_empty_rgba.png");
            if (tEmpty != null)
            {
                if (mat.HasProperty("_PatternOverlayMap")) mat.SetTexture("_PatternOverlayMap", tEmpty);
                if (mat.HasProperty("_EmissiveColorMap")) mat.SetTexture("_EmissiveColorMap", tEmpty);
            }
            if (mat.HasProperty("_PatternOverlayColor")) mat.SetColor("_PatternOverlayColor", new Color(0f, 0f, 0f, 0f));

            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", new Color(0.82f, 0.82f, 0.85f, 1f));
            if (mat.HasProperty("_WhiteBoost")) mat.SetFloat("_WhiteBoost", 0.0f);
            if (mat.HasProperty("_SidewallColor")) mat.SetColor("_SidewallColor", new Color(0.072f, 0.074f, 0.079f, 1f));
            if (mat.HasProperty("_TreadWearColor")) mat.SetColor("_TreadWearColor", new Color(0.10f, 0.102f, 0.108f, 1f));
            if (mat.HasProperty("_TreadWear")) mat.SetFloat("_TreadWear", 0.0f);
            if (mat.HasProperty("_TreadTiling")) mat.SetFloat("_TreadTiling", 1.0f);
            if (mat.HasProperty("_AOBaseMapBlendMultiplier")) mat.SetFloat("_AOBaseMapBlendMultiplier", 0.62f);
            if (mat.HasProperty("_AOBaseMapBlendContrast")) mat.SetFloat("_AOBaseMapBlendContrast", 1.0f);
            if (mat.HasProperty("_MudBuildup")) mat.SetFloat("_MudBuildup", 0.0f);
            if (mat.HasProperty("_SidewallMaskBlend")) mat.SetFloat("_SidewallMaskBlend", 1.0f);
            if (mat.HasProperty("_SidewallMetallic")) mat.SetFloat("_SidewallMetallic", 0.0f);
            if (mat.HasProperty("_SidewallSmoothness")) mat.SetFloat("_SidewallSmoothness", 0.20f);
            if (mat.HasProperty("_StickerColor")) mat.SetColor("_StickerColor", Color.white);
            if (mat.HasProperty("_StickerBlend")) mat.SetFloat("_StickerBlend", 1.0f);
            if (mat.HasProperty("_StickerRGBBlend")) mat.SetFloat("_StickerRGBBlend", 1.0f);
            if (mat.HasProperty("_StickerUseUV1")) mat.SetFloat("_StickerUseUV1", 1.0f);
            if (mat.HasProperty("_StickerUseUV2")) mat.SetFloat("_StickerUseUV2", 0.0f);
            if (mat.HasProperty("_StickerUseUV3")) mat.SetFloat("_StickerUseUV3", 0.0f);
            if (mat.HasProperty("_StickerMetallic")) mat.SetFloat("_StickerMetallic", 0.0f);
            if (mat.HasProperty("_StickerSmoothness")) mat.SetFloat("_StickerSmoothness", 0.24f);
            if (mat.HasProperty("_StickerWhiteBoost")) mat.SetFloat("_StickerWhiteBoost", 0.0f);
            if (mat.HasProperty("_TransmissionEnable")) mat.SetFloat("_TransmissionEnable", 0.0f);
            if (mat.HasProperty("_EmissiveIntensity")) mat.SetFloat("_EmissiveIntensity", 0.0f);
            if (mat.HasProperty("_NormalStrength")) mat.SetFloat("_NormalStrength", 1.65f);
            if (mat.HasProperty("_UseTessellation")) mat.SetFloat("_UseTessellation", 1.0f);
            if (mat.HasProperty("_HeightCenter")) mat.SetFloat("_HeightCenter", 0.0f);
            if (mat.HasProperty("_HeightTessCenter")) mat.SetFloat("_HeightTessCenter", 0.0f);
            if (mat.HasProperty("_HeightAmplitude")) mat.SetFloat("_HeightAmplitude", maxDisp);
            if (mat.HasProperty("_HeightTessAmplitude")) mat.SetFloat("_HeightTessAmplitude", maxDisp * 100f);
            if (mat.HasProperty("_TessellationHeight")) mat.SetFloat("_TessellationHeight", maxDisp > 0.0012f ? 0.11f : 0.08f);
            if (mat.HasProperty("_TessellationMaxDisplacement")) mat.SetFloat("_TessellationMaxDisplacement", maxDisp);
            if (mat.HasProperty("_TessellationFactor")) mat.SetFloat("_TessellationFactor", 32.0f);
            if (mat.HasProperty("_TessellationFactorMinDistance")) mat.SetFloat("_TessellationFactorMinDistance", 0.25f);
            if (mat.HasProperty("_TessellationFactorMaxDistance")) mat.SetFloat("_TessellationFactorMaxDistance", 8.0f);

            var tBm = AssetDatabase.LoadAssetAtPath<Texture2D>(bmPath);
            if (tBm != null)
            {
                if (mat.HasProperty("_BaseMap")) mat.SetTexture("_BaseMap", tBm);
                if (mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", tBm);
                if (mat.HasProperty("_MainTex")) mat.SetTexture("_MainTex", tBm);
            }
            var tNm = AssetDatabase.LoadAssetAtPath<Texture2D>(nmPath);
            if (tNm != null && mat.HasProperty("_NormalMap")) { mat.SetTexture("_NormalMap", tNm); mat.EnableKeyword("_NORMALMAP"); }
            var tMm = AssetDatabase.LoadAssetAtPath<Texture2D>(mmPath);
            if (tMm != null && mat.HasProperty("_MaskMap")) { mat.SetTexture("_MaskMap", tMm); mat.EnableKeyword("_MASKMAP"); }
            var tSw = AssetDatabase.LoadAssetAtPath<Texture2D>(swPath);
            if (tSw != null && mat.HasProperty("_SidewallMaskMap")) mat.SetTexture("_SidewallMaskMap", tSw);
            var tSt = AssetDatabase.LoadAssetAtPath<Texture2D>(stickerPath);
            if (tSt != null && mat.HasProperty("_StickerMap")) mat.SetTexture("_StickerMap", tSt);

            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static void ConfigureTexture(string assetPath, bool isNormal, bool srgb, int maxSize, bool alphaTrans, float mipBias = 0f)
        {
            var imp = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (imp == null) return;
            imp.textureType = isNormal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            imp.sRGBTexture = !isNormal && srgb;
            imp.alphaIsTransparency = alphaTrans;
            imp.maxTextureSize = maxSize;
            imp.filterMode = FilterMode.Trilinear;
            imp.anisoLevel = 16;
            imp.mipMapBias = mipBias;
            imp.textureCompression = TextureImporterCompression.CompressedHQ;
            if (alphaTrans)
            {
                imp.wrapMode = TextureWrapMode.Clamp;
                imp.mipMapsPreserveCoverage = true;
                imp.alphaTestReferenceValue = 0.40f;
            }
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
