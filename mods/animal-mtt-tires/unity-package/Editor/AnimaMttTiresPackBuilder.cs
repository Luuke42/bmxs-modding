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

namespace Luuke42.AnimaMttTires.Editor
{
    /// <summary>
    /// Stages, validates (ContentPackValidator: 0 Errors, 0 Warnings), builds Addressables,
    /// installs to BOTH BMX Streets customization folders (Steam Local Custom + Documents),
    /// and renders 3 HDRP verification shots for the Anima MTT 20x2.35" Blackwall BMX tire pack:
    ///   - BMX_Tire_Anima_MTT_Black (Deep matte vulcanized blackwall + chunky interlocking street/dirt
    ///                               tread + slim 3-panel white/crimson-red/black MTT sidewall hotpatch)
    /// Strict SDK rules: MG_Tire_Template.mat, _BaseMap bound, _PatternOverlayMap & _EmissiveColorMap
    /// bound to 4x4 transparent black RGBA, root MeshFilter+MeshRenderer (0 children),
    /// BM 256, SidewallMask 256, NM 512, MM 512, Sticker 512, <= 2000 verts, <= 2 MB/tire.
    /// </summary>
    public static class AnimaMttTiresPackBuilder
    {
        private const string SourceRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/animal-mtt-tires";
        private const string AssetRoot = "Assets/AnimaMttTiresPack";
        private const string FbxDir = AssetRoot + "/FBX";
        private const string TexDir = AssetRoot + "/Textures";
        private const string MatDir = AssetRoot + "/Materials";
        private const string PrefabDir = AssetRoot + "/Prefabs";
        private const string IconDir = AssetRoot + "/Icons";
        private const string CoverAssetPath = AssetRoot + "/AnimaMttTiresPack_cover_1920x1080.png";
        private const string PackAssetPath = "Assets/Content/AnimaMttTiresPack.asset";
        private const string ExportRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/animal-mtt-tires/output";
        private const string SteamInstallDir = "C:/Program Files (x86)/Steam/steamapps/common/BMX Streets/BMX Streets_Data/StreamingAssets/Addressables/Customization/Local Custom/AnimaMttTiresPack";
        private const string DocsInstallDir = "C:/Users/roese/Documents/BMX Streets/Customization/AnimaMttTiresPack";
        private const string ReportPath = "C:/Users/roese/Documents/Modding/MashBoxMapsProject/LocalMapBuilds/anima_mtt_tires_build_report.txt";
        private const string TireTemplatePath = "Packages/com.mg.mashbox.sdk/Shaders/HDRP/Lit/Tire/Resources/MG_Tire_Template.mat";
        private const string ValidationRulesPath = "Packages/com.mg.mashbox.sdk/ContentTools/ContentValidationRules.asset";

        private sealed class TireSpec
        {
            public string ItemName;
            public string MatName;
            public string Slug;
            public Color SidewallColor;
            public float SidewallSmooth;

            public TireSpec(string item, string mat, string slug, Color swCol, float swSmooth)
            {
                ItemName = item;
                MatName = mat;
                Slug = slug;
                SidewallColor = swCol;
                SidewallSmooth = swSmooth;
            }
        }

        private static readonly TireSpec[] Specs =
        {
            new TireSpec("BMX_Tire_Anima_MTT_Black", "AnimaMttTire_Black_Mat", "black", new Color(0.064f, 0.066f, 0.071f, 1f), 0.21f),
        };

        [MenuItem("Tools/Luuke42/Build Anima MTT Tires Pack")]
        public static void BuildAndExportAll()
        {
            var report = new StringBuilder();
            report.AppendLine("=== Anima MTT 20x2.35\" Blackwall BMX Tire Pack Build Report ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");
            Debug.Log("[AnimaMttBuilder] === Starting Anima MTT Blackwall Tire Pack Build ===");

            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");

            foreach (var d in new[] { FbxDir, TexDir, MatDir, PrefabDir, IconDir })
                CleanAssetFolder(d);
            EnsureDir("Assets/Content");
            Directory.CreateDirectory(ExportRoot);
            Directory.CreateDirectory(Path.GetDirectoryName(ReportPath));

            // 1. Copy base FBX, PBR textures, 1 Blackwall icon, and cover
            CopyFileSet(Path.Combine(SourceRoot, "fbx"), FbxDir, "BMX_Tire_Anima_MTT*.fbx");
            CopyFileSet(Path.Combine(SourceRoot, "icons"), IconDir, "BMX_Tire_Anima_MTT_Black_Icon.png");
            CopyFileSet(Path.Combine(SourceRoot, "textures"), TexDir, "anima_mtt_*.png");

            var coverSrc = Path.Combine(SourceRoot, "output", "AnimaMttTiresPack_cover_1920x1080.png");
            if (!File.Exists(coverSrc))
                throw new FileNotFoundException($"Missing cover screenshot: {coverSrc}");
            File.Copy(coverSrc, Path.GetFullPath(CoverAssetPath), true);

            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            // 2. Configure TextureImporters strictly within MG_Tire SDK caps
            ConfigureTexture($"{TexDir}/anima_mtt_bm.png", isNormal: false, srgb: true, maxSize: 256, alphaTrans: false);
            ConfigureTexture($"{TexDir}/anima_mtt_sidewall_mask.png", isNormal: false, srgb: false, maxSize: 256, alphaTrans: false);
            ConfigureTexture($"{TexDir}/anima_mtt_nm.png", isNormal: true, srgb: false, maxSize: 512, alphaTrans: false);
            ConfigureTexture($"{TexDir}/anima_mtt_mm.png", isNormal: false, srgb: false, maxSize: 512, alphaTrans: false);
            ConfigureTexture($"{TexDir}/anima_mtt_empty_rgba.png", isNormal: false, srgb: true, maxSize: 32, alphaTrans: true);
            foreach (var s in Specs)
            {
                ConfigureTexture($"{TexDir}/anima_mtt_{s.Slug}_sticker.png", isNormal: false, srgb: true, maxSize: 512, alphaTrans: true, mipBias: -0.5f);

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

            // 3. Configure FBX ModelImporter & verify exact vertex count & bounds
            var fbxPath = $"{FbxDir}/BMX_Tire_Anima_MTT.fbx";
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
            string meshLine = $"  BMX_Tire_Anima_MTT: verts={mesh.vertexCount} tris={mesh.triangles.Length / 3} bounds=min({b.min.x:F4},{b.min.y:F4},{b.min.z:F4}) max({b.max.x:F4},{b.max.y:F4},{b.max.z:F4})";
            Debug.Log("[AnimaMttBuilder]" + meshLine);
            report.AppendLine(meshLine);

            // 4. Create MG_Tire Blackwall material & root-level Prefab (0 children!)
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
                    $"{TexDir}/anima_mtt_bm.png",
                    $"{TexDir}/anima_mtt_nm.png",
                    $"{TexDir}/anima_mtt_mm.png",
                    $"{TexDir}/anima_mtt_sidewall_mask.png",
                    $"{TexDir}/anima_mtt_{s.Slug}_sticker.png",
                    s.SidewallColor,
                    s.SidewallSmooth);

                var root = new GameObject(s.ItemName);
                root.transform.localPosition = Vector3.zero;
                root.transform.localRotation = Quaternion.identity;
                root.transform.localScale = Vector3.one;
                root.AddComponent<MeshFilter>().sharedMesh = mesh;
                root.AddComponent<MeshRenderer>().sharedMaterials = new[] { mat };

                var prefabPath = $"{PrefabDir}/{s.ItemName}.prefab";
                var saved = PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
                UnityEngine.Object.DestroyImmediate(root);
                prefabs.Add(saved);
                prefabPaths.Add(prefabPath);

                var iconTex = AssetDatabase.LoadAssetAtPath<Texture2D>($"{IconDir}/{s.ItemName}_Icon.png");
                if (iconTex != null) icons.Add(iconTex);
            }
            AssetDatabase.SaveAssets();

            report.AppendLine($"Items: {prefabs.Count} ({string.Join(", ", prefabs.ConvertAll(p => p.name))})");
            report.AppendLine($"Icons: {icons.Count} ({string.Join(", ", icons.ConvertAll(ic => ic.name))})");

            // 5. Create/update ContentPackDefinition
            var pack = AssetDatabase.LoadAssetAtPath<ContentPackDefinition>(PackAssetPath);
            if (pack == null)
            {
                pack = ScriptableObject.CreateInstance<ContentPackDefinition>();
                AssetDatabase.CreateAsset(pack, PackAssetPath);
            }
            pack.PackGroup = "AnimaMttTires";
            pack.PublisingToGameName = "BMXS";
            pack.SetPublishTargetGame("BMXS");
            pack.summary = "Anima MTT 20x2.35\" Blackwall BMX Street & Dirt Tire: chunky interlocking geometric C-bracket tread, center rolling spine, deep matte vulcanized black rubber & 3-panel white/crimson/black MTT sidewall hotpatch. MG_Tire ready.";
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
                    Debug.LogError("[AnimaMttValidator ERROR] " + iss.message);
                }
                else if (iss.severity == ContentPackValidator.Severity.Warning)
                {
                    warnCount++;
                    Debug.LogWarning("[AnimaMttValidator WARNING] " + iss.message);
                }
                else
                {
                    Debug.Log("[AnimaMttValidator INFO] " + iss.message);
                }
            }
            report.AppendLine($"Summary: Errors={errCount}, Warnings={warnCount}, Total={issues.Count}");
            if (errCount > 0 || warnCount > 0)
            {
                File.WriteAllText(ReportPath, report.ToString());
                throw new InvalidOperationException($"ContentPackValidator failed: Errors={errCount}, Warnings={warnCount}. See {ReportPath}");
            }
            Debug.Log("[AnimaMttBuilder] ContentPackValidator PASSED with 0 Errors, 0 Warnings!");

            // 7. Build Addressables pack BEFORE NewScene()
            var oldBuilt = Path.Combine(ExportRoot, "AnimaMttTiresPack");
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

            // 8. Install to BOTH Steam Local Custom & Documents Customization directories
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
                Debug.Log("[AnimaMttBuilder] " + installLine);
                report.AppendLine(installLine);
            }

            // 9. Render 3 HDRP garage-matched verification PNGs (Blackwall ONLY!)
            string shotPath = Path.Combine(ExportRoot, "hdrp_anima_mtt_tires_verify.png");
            string closeupPath = Path.Combine(ExportRoot, "hdrp_anima_mtt_tires_closeup.png");
            string distancePath = Path.Combine(ExportRoot, "hdrp_anima_mtt_tires_distance.png");
            RenderHdrpPreview(prefabPaths, shotPath, closeupPath, distancePath);
            report.AppendLine($"HDRP Preview: {shotPath}");
            report.AppendLine($"HDRP Closeup: {closeupPath}");
            report.AppendLine($"HDRP Distance: {distancePath}");

            File.WriteAllText(ReportPath, report.ToString());
            Debug.Log("[AnimaMttBuilder] === Anima MTT Blackwall Tire Pack Build & Dual Install COMPLETE ===");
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
                floorMat.SetColor("_BaseColor", new Color(0.16f, 0.17f, 0.19f, 1f));
                floorMat.SetFloat("_Smoothness", 0.22f);
                var mr = floor.GetComponent<MeshRenderer>();
                if (mr != null) mr.sharedMaterial = floorMat;
            }

            // Two Blackwall tires: Hero side-profile + 3-panel hotpatch on left, angled chunky tread showcase on right
            var pfBlack = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths[0]);

            var heroSide = UnityEngine.Object.Instantiate(pfBlack);
            heroSide.transform.position = new Vector3(-0.24f, 0f, 0f);
            heroSide.transform.rotation = Quaternion.Euler(0f, -66f, 0f);

            var heroTread = UnityEngine.Object.Instantiate(pfBlack);
            heroTread.transform.position = new Vector3(0.28f, 0f, -0.08f);
            heroTread.transform.rotation = Quaternion.Euler(0f, 16f, 0f);

            CreateDirLight("Key", Quaternion.Euler(40f, -140f, 0f), new Color(1.0f, 0.98f, 0.95f), 16000f, true);
            CreateDirLight("Fill", Quaternion.Euler(26f, 115f, 0f), new Color(0.86f, 0.91f, 1.0f), 6500f, false);
            CreateDirLight("Rim", Quaternion.Euler(24f, 25f, 0f), new Color(1.0f, 0.98f, 0.96f), 9000f, false);

            var volGo = new GameObject("StudioVolume");
            var vol = volGo.AddComponent<Volume>();
            vol.isGlobal = true;
            var profile = ScriptableObject.CreateInstance<VolumeProfile>();
            var exposure = profile.Add<Exposure>(true);
            exposure.mode.overrideState = true;
            exposure.mode.value = ExposureMode.Fixed;
            exposure.fixedExposure.overrideState = true;
            exposure.fixedExposure.value = 8.4f;
            var tone = profile.Add<Tonemapping>(true);
            tone.mode.overrideState = true;
            tone.mode.value = TonemappingMode.ACES;
            var bloom = profile.Add<Bloom>(true);
            bloom.intensity.overrideState = true;
            bloom.intensity.value = 0f;
            vol.sharedProfile = profile;

            var camGo = new GameObject("PreviewCam");
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = 30f;
            cam.nearClipPlane = 0.02f;
            cam.farClipPlane = 15f;
            camGo.transform.position = new Vector3(0.18f, 0.26f, 1.08f);
            camGo.transform.LookAt(new Vector3(0.02f, 0.04f, 0.0f), Vector3.up);
            var hdCam = camGo.AddComponent<HDAdditionalCameraData>();
            hdCam.clearColorMode = HDAdditionalCameraData.ClearColorMode.Color;
            hdCam.backgroundColorHDR = new Color(0.20f, 0.21f, 0.24f, 1f);

            var rt = new RenderTexture(1920, 1080, 24, RenderTextureFormat.ARGB32);
            rt.Create();
            RenderToFile(cam, rt, outPngPath);

            // ~0.4 m Macro close-up onto heroSide chunky interlocking tread shoulder + 3-panel MTT hotpatch + bead rib
            heroTread.SetActive(false);
            heroSide.transform.position = Vector3.zero;
            heroSide.transform.rotation = Quaternion.Euler(0f, -64f, 0f);
            camGo.transform.position = new Vector3(0.19f, 0.29f, 0.34f);
            camGo.transform.LookAt(new Vector3(0.0f, 0.21f, 0.0f), Vector3.up);
            cam.fieldOfView = 26f;
            RenderToFile(cam, rt, outCloseupPath);

            // 3.0 m gameplay distance check (side + angled tread silhouettes — smooth dent-free verification)
            heroTread.SetActive(true);
            heroSide.transform.position = new Vector3(-0.26f, 0f, 0f);
            heroSide.transform.rotation = Quaternion.Euler(0f, -68f, 0f);
            heroTread.transform.position = new Vector3(0.26f, 0f, 0f);
            heroTread.transform.rotation = Quaternion.Euler(0f, 20f, 0f);
            camGo.transform.position = new Vector3(0.0f, 0.35f, 3.0f);
            camGo.transform.LookAt(new Vector3(0.0f, 0.0f, 0.0f), Vector3.up);
            cam.fieldOfView = 24f;
            RenderToFile(cam, rt, outDistancePath);

            rt.Release();
            UnityEngine.Object.DestroyImmediate(rt);
        }

        private static void RenderToFile(Camera cam, RenderTexture rt, string path)
        {
            cam.targetTexture = rt;
            cam.Render();
            cam.Render();
            RenderTexture.active = rt;
            var tex = new Texture2D(rt.width, rt.height, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, rt.width, rt.height), 0, 0);
            tex.Apply();
            File.WriteAllBytes(path, tex.EncodeToPNG());
            RenderTexture.active = null;
            cam.targetTexture = null;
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

        private static Material MakeTireMat(string name, Material templateMat, Shader fallback, string bmPath, string nmPath, string mmPath, string swPath, string stickerPath, Color swColor, float swSmooth)
        {
            var path = $"{MatDir}/{name}.mat";
            if (AssetDatabase.LoadAssetAtPath<Material>(path) != null)
                AssetDatabase.DeleteAsset(path);
            var mat = templateMat != null ? new Material(templateMat) { name = name } : new Material(fallback) { name = name };
            AssetDatabase.CreateAsset(mat, path);

            foreach (var unused in new[] { "_MudBaseMap", "_MudNormalMap", "_DetailMap", "_CoatMaskMap", "_HeightMap" })
            {
                if (mat.HasProperty(unused)) mat.SetTexture(unused, null);
            }

            // Bind 4x4 transparent black RGBA (never null, which defaults to white alpha=1)
            var tEmpty = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/anima_mtt_empty_rgba.png");
            if (tEmpty != null)
            {
                if (mat.HasProperty("_PatternOverlayMap")) mat.SetTexture("_PatternOverlayMap", tEmpty);
                if (mat.HasProperty("_EmissiveColorMap")) mat.SetTexture("_EmissiveColorMap", tEmpty);
            }
            if (mat.HasProperty("_PatternOverlayColor")) mat.SetColor("_PatternOverlayColor", new Color(0f, 0f, 0f, 0f));

            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", new Color(0.86f, 0.86f, 0.89f, 1f));
            if (mat.HasProperty("_WhiteBoost")) mat.SetFloat("_WhiteBoost", 0.0f);
            if (mat.HasProperty("_SidewallColor")) mat.SetColor("_SidewallColor", swColor);
            if (mat.HasProperty("_SidewallMaskBlend")) mat.SetFloat("_SidewallMaskBlend", 1.0f);
            if (mat.HasProperty("_SidewallMetallic")) mat.SetFloat("_SidewallMetallic", 0.0f);
            if (mat.HasProperty("_SidewallSmoothness")) mat.SetFloat("_SidewallSmoothness", swSmooth);
            if (mat.HasProperty("_TreadWear")) mat.SetFloat("_TreadWear", 0.0f);
            if (mat.HasProperty("_TreadTiling")) mat.SetFloat("_TreadTiling", 1.0f);
            if (mat.HasProperty("_AOBaseMapBlendMultiplier")) mat.SetFloat("_AOBaseMapBlendMultiplier", 0.78f);
            if (mat.HasProperty("_AOBaseMapBlendContrast")) mat.SetFloat("_AOBaseMapBlendContrast", 1.08f);
            if (mat.HasProperty("_MudBuildup")) mat.SetFloat("_MudBuildup", 0.0f);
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
            if (mat.HasProperty("_UseTessellation")) mat.SetFloat("_UseTessellation", 0.0f);
            if (mat.HasProperty("_TessellationHeight")) mat.SetFloat("_TessellationHeight", 0.0f);
            if (mat.HasProperty("_TessellationMaxDisplacement")) mat.SetFloat("_TessellationMaxDisplacement", 0.0f);

            // CRITICAL: MG_Tire.shadergraph reads _BaseMap (defaults to white!) — always bind explicitly!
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
