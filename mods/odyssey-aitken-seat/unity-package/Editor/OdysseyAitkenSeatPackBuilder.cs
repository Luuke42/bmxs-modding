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

namespace Luuke42.AitkenSeat.Editor
{
    /// <summary>
    /// Stages, validates (ContentPackValidator: 0 Errors, 0 Warnings), builds Addressables,
    /// installs to BMX Streets\BMX Streets_Data\StreamingAssets\Addressables\Customization\Local Custom\UlyssesLegendSeatPack\, and renders HDRP verification
    /// for the overhauled Blender 5.3 Ulysses Legend Mid Pivotal Seat Pack (3 items):
    ///   - BMX_Seat_Ulysses_LegendMid_Black   (top-only diamond waffle + diagonal LEGEND/ULYSSES + smooth Kevlar wrap)
    ///   - BMX_Seat_Ulysses_LegendMid_Brown   (classic saddle brown top-only quilted vinyl + smooth Kevlar wrap)
    ///   - BMX_Seat_Ulysses_LegendWolf_Black  (Nightwolf fur artwork + golden crescent eyes, woven canvas, NO quilt!)
    /// Strict SDK rules: MG_Vehicle_Template.mat, mesh on root GO, 512/512/256 <= 1.0 MB, 1 mat, 1 renderer.
    /// </summary>
    public static class OdysseyAitkenSeatPackBuilder
    {
        private const string SourceRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/odyssey-aitken-seat";
        private const string AssetRoot = "Assets/UlyssesLegendSeatPack";
        private const string FbxDir = AssetRoot + "/FBX";
        private const string TexDir = AssetRoot + "/Textures";
        private const string MatDir = AssetRoot + "/Materials";
        private const string PrefabDir = AssetRoot + "/Prefabs";
        private const string IconDir = AssetRoot + "/Icons";
        private const string CoverAssetPath = AssetRoot + "/UlyssesLegendSeatPack_cover_1920x1080.png";
        private const string PackAssetPath = "Assets/Content/UlyssesLegendSeatPack.asset";
        private const string ExportRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/odyssey-aitken-seat/output";
        private const string GameInstallDir = "C:/Program Files (x86)/Steam/steamapps/common/BMX Streets/BMX Streets_Data/StreamingAssets/Addressables/Customization/Local Custom/UlyssesLegendSeatPack";
        private const string ReportPath = "C:/Users/roese/Documents/Modding/MashBoxMapsProject/LocalMapBuilds/aitken_seat_build_report.txt";
        private const string VehicleTemplatePath = "Packages/com.mg.mashbox.sdk/Shaders/HDRP/Lit/Vehicle/Resources/MG_Vehicle_Template.mat";
        private const string ValidationRulesPath = "Packages/com.mg.mashbox.sdk/ContentTools/ContentValidationRules.asset";

        private sealed class SeatVariant
        {
            public string ItemName;
            public string MatName;
            public string AlbFile;
            public string NrmFile;
            public string MaskFile;
            public SeatVariant(string item, string mat, string alb, string nrm, string mask)
            {
                ItemName = item; MatName = mat; AlbFile = alb; NrmFile = nrm; MaskFile = mask;
            }
        }

        private static readonly SeatVariant[] Variants =
        {
            new SeatVariant("BMX_Seat_Ulysses_LegendMid_Black",  "LegendSeat_Black_Mat", "aitken_black_alb.png", "aitken_quilt_nrm.png", "aitken_mask.png"),
            new SeatVariant("BMX_Seat_Ulysses_LegendMid_Brown",  "LegendSeat_Brown_Mat", "aitken_brown_alb.png", "aitken_quilt_nrm.png", "aitken_mask.png"),
            new SeatVariant("BMX_Seat_Ulysses_LegendWolf_Black", "LegendSeat_Wolf_Mat",  "aitken_wolf_alb.png",  "aitken_wolf_nrm.png",  "aitken_wolf_mask.png"),
        };

        [MenuItem("Tools/Luuke42/Build Ulysses Legend Seat Pack")]
        public static void BuildAndExportAll()
        {
            var report = new StringBuilder();
            report.AppendLine("=== Ulysses Legend Pivotal Seat Pack Build Report (Black / Brown / Nightwolf) ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");
            Debug.Log("[AitkenSeatBuilder] === Starting 3-Seat Ulysses Legend Pack Build ===");

            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");

            foreach (var d in new[] { FbxDir, TexDir, MatDir, PrefabDir, IconDir })
                CleanAssetFolder(d);
            EnsureDir("Assets/Content");
            Directory.CreateDirectory(ExportRoot);
            Directory.CreateDirectory(Path.GetDirectoryName(ReportPath));

            // 1. Copy FBX, SDK-budget textures (512/512/256), 3 shop icons, and 1920x1080 cover
            CopyFileSet(Path.Combine(SourceRoot, "fbx"), FbxDir, "*.fbx");
            CopyFileSet(Path.Combine(SourceRoot, "icons"), IconDir, "*.png");
            CopyFileSet(Path.Combine(SourceRoot, "textures"), TexDir, "aitken_*.png");

            var coverSrc = Path.Combine(SourceRoot, "output", "UlyssesLegendSeatPack_cover_1920x1080.png");
            if (!File.Exists(coverSrc))
                throw new FileNotFoundException($"Missing cover: {coverSrc}");
            File.Copy(coverSrc, Path.GetFullPath(CoverAssetPath), true);

            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            // 2. Configure TextureImporters strictly within BMX_Seat 1 MB per-item budget
            ConfigureTexture($"{TexDir}/aitken_black_alb.png",  isNormal: false, srgb: true,  maxSize: 512);
            ConfigureTexture($"{TexDir}/aitken_brown_alb.png",  isNormal: false, srgb: true,  maxSize: 512);
            ConfigureTexture($"{TexDir}/aitken_wolf_alb.png",   isNormal: false, srgb: true,  maxSize: 512);
            ConfigureTexture($"{TexDir}/aitken_quilt_nrm.png",  isNormal: true,  srgb: false, maxSize: 512);
            ConfigureTexture($"{TexDir}/aitken_wolf_nrm.png",   isNormal: true,  srgb: false, maxSize: 512);
            ConfigureTexture($"{TexDir}/aitken_mask.png",       isNormal: false, srgb: false, maxSize: 256);
            ConfigureTexture($"{TexDir}/aitken_wolf_mask.png",  isNormal: false, srgb: false, maxSize: 256);

            foreach (var v in Variants)
            {
                var iconPath = $"{IconDir}/{v.ItemName}_Icon.png";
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

            // 3. Configure FBX ModelImporter & verify Vanilla seat bounds
            string fbxPath = $"{FbxDir}/BMX_Seat_Ulysses_LegendMid.fbx";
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
            mi.SaveAndReimport();

            var srcGo = AssetDatabase.LoadAssetAtPath<GameObject>(fbxPath);
            var srcMf = srcGo != null ? srcGo.GetComponentInChildren<MeshFilter>(true) : null;
            if (srcMf == null || srcMf.sharedMesh == null)
                throw new InvalidOperationException($"No MeshFilter/sharedMesh inside {fbxPath}");

            var mesh = srcMf.sharedMesh;
            var b = mesh.bounds;
            string boundsLine = $"  BMX_Seat_Ulysses_LegendMid: verts={mesh.vertexCount} tris={mesh.triangles.Length / 3} bounds=min({b.min.x:F4},{b.min.y:F4},{b.min.z:F4}) max({b.max.x:F4},{b.max.y:F4},{b.max.z:F4})";
            Debug.Log("[AitkenSeatBuilder]" + boundsLine);
            report.AppendLine(boundsLine);

            // 4. Create 3 MG_Vehicle materials & 3 root-mesh Prefabs
            var templateMat = AssetDatabase.LoadAssetAtPath<Material>(VehicleTemplatePath);
            var vehicleShader = Shader.Find("MGShaders/HDRP/Lit/MG_Vehicle");
            if (templateMat == null && vehicleShader == null)
                throw new InvalidOperationException("Neither MG_Vehicle_Template.mat nor shader MGShaders/HDRP/Lit/MG_Vehicle found!");

            var prefabs = new List<GameObject>();
            var icons = new List<Texture2D>();
            var prefabPaths = new List<string>();
            foreach (var v in Variants)
            {
                var mat = MakeMat(
                    v.MatName,
                    templateMat,
                    vehicleShader,
                    $"{TexDir}/{v.AlbFile}",
                    $"{TexDir}/{v.NrmFile}",
                    $"{TexDir}/{v.MaskFile}");

                var root = new GameObject(v.ItemName);
                root.transform.localPosition = Vector3.zero;
                root.transform.localRotation = Quaternion.identity;
                root.transform.localScale = Vector3.one;
                root.AddComponent<MeshFilter>().sharedMesh = mesh;
                root.AddComponent<MeshRenderer>().sharedMaterials = new[] { mat };

                string prefabPath = $"{PrefabDir}/{v.ItemName}.prefab";
                var saved = PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
                UnityEngine.Object.DestroyImmediate(root);
                prefabs.Add(saved);
                prefabPaths.Add(prefabPath);

                var iconTex = AssetDatabase.LoadAssetAtPath<Texture2D>($"{IconDir}/{v.ItemName}_Icon.png");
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
            pack.PackGroup = "UlyssesLegendSeat";
            pack.PublisingToGameName = "BMXS";
            pack.SetPublishTargetGame("BMXS");
            pack.summary = "Ulysses Legend Mid Pivotal BMX Seat Pack (Black, Brown & Nightwolf): plush semicircular rear silhouette, top-only diamond waffle-quilt vinyl with diagonal LEGEND/ULYSSES emboss, smooth matte Kevlar wraparound skirts, plus Nightwolf wolf-fur ballistic edition with golden crescent eyes.";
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
                    Debug.LogError("[AitkenSeatValidator ERROR] " + iss.message);
                }
                else if (iss.severity == ContentPackValidator.Severity.Warning)
                {
                    warnCount++;
                    Debug.LogWarning("[AitkenSeatValidator WARNING] " + iss.message);
                }
                else
                {
                    Debug.Log("[AitkenSeatValidator INFO] " + iss.message);
                }
            }
            report.AppendLine($"Summary: Errors={errCount}, Warnings={warnCount}, Total={issues.Count}");
            if (errCount > 0 || warnCount > 0)
            {
                File.WriteAllText(ReportPath, report.ToString());
                throw new InvalidOperationException($"ContentPackValidator failed: Errors={errCount}, Warnings={warnCount}. See {ReportPath}");
            }
            Debug.Log("[AitkenSeatBuilder] ContentPackValidator PASSED with 0 Errors, 0 Warnings! (3 seats)");

            // 7. Build Addressables pack BEFORE NewScene()
            var oldBuilt = Path.Combine(ExportRoot, "UlyssesLegendSeatPack");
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
            Debug.Log("[AitkenSeatBuilder] " + installLine);
            report.AppendLine(installLine);

            // 9. Render HDRP 3-seat verification shot (Black, Nightwolf, Brown)
            string shotPath = Path.Combine(ExportRoot, "hdrp_aitken_seat_verify.png");
            RenderHdrpPreview(prefabPaths, shotPath);
            report.AppendLine($"HDRP Preview: {shotPath}");

            File.WriteAllText(ReportPath, report.ToString());
            Debug.Log("[AitkenSeatBuilder] === 3-Seat Ulysses Legend Seat Pack Build & Install COMPLETE ===");
        }

        private static void RenderHdrpPreview(List<string> prefabPaths, string outPngPath)
        {
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            var floor = GameObject.CreatePrimitive(PrimitiveType.Plane);
            floor.transform.position = new Vector3(0f, -0.04f, 0f);
            floor.transform.localScale = new Vector3(1.2f, 1f, 1.2f);
            var litShader = Shader.Find("HDRP/Lit");
            if (litShader != null)
            {
                var floorMat = new Material(litShader);
                floorMat.SetColor("_BaseColor", new Color(0.14f, 0.15f, 0.17f, 1f));
                floorMat.SetFloat("_Smoothness", 0.20f);
                var mr = floor.GetComponent<MeshRenderer>();
                if (mr != null) mr.sharedMaterial = floorMat;
            }

            float[] xPos = { -0.165f, 0.165f, 0.0f };
            float[] yRot = { 16f, -16f, 0f };
            for (int i = 0; i < prefabPaths.Count && i < 3; i++)
            {
                var pf = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths[i]);
                var inst = UnityEngine.Object.Instantiate(pf);
                inst.transform.position = new Vector3(xPos[i], 0f, 0f);
                inst.transform.rotation = Quaternion.Euler(0f, yRot[i], 0f);
            }

            CreateDirLight("Key", Quaternion.Euler(48f, -140f, 0f), new Color(1.0f, 0.97f, 0.94f), 12000f, true);
            CreateDirLight("Fill", Quaternion.Euler(30f, 110f, 0f), new Color(0.82f, 0.88f, 1.0f), 4500f, false);
            CreateDirLight("Rim", Quaternion.Euler(22f, 18f, 0f), new Color(1.0f, 0.96f, 0.92f), 6500f, false);

            var volGo = new GameObject("StudioVolume");
            var vol = volGo.AddComponent<Volume>();
            vol.isGlobal = true;
            var profile = ScriptableObject.CreateInstance<VolumeProfile>();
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

            var camGo = new GameObject("PreviewCam");
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = 30f;
            cam.nearClipPlane = 0.02f;
            cam.farClipPlane = 10f;
            camGo.transform.position = new Vector3(0.18f, 0.50f, -0.44f);
            camGo.transform.LookAt(new Vector3(0f, 0.01f, 0.005f), Vector3.up);
            var hdCam = camGo.AddComponent<HDAdditionalCameraData>();
            hdCam.clearColorMode = HDAdditionalCameraData.ClearColorMode.Color;
            hdCam.backgroundColorHDR = new Color(0.08f, 0.09f, 0.11f, 1f);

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
            if (mat.HasProperty("_NormalStrength")) mat.SetFloat("_NormalStrength", 1.15f);
            if (mat.HasProperty("_DetailAlbedoScale")) mat.SetFloat("_DetailAlbedoScale", 0f);
            if (mat.HasProperty("_DetailNormalScale")) mat.SetFloat("_DetailNormalScale", 0f);
            if (mat.HasProperty("_DetailSmoothnessScale")) mat.SetFloat("_DetailSmoothnessScale", 0f);
            if (mat.HasProperty("_ClearCoatEnabled")) mat.SetFloat("_ClearCoatEnabled", 0f);
            if (mat.HasProperty("_CoatMaskStrength")) mat.SetFloat("_CoatMaskStrength", 0.04f);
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
