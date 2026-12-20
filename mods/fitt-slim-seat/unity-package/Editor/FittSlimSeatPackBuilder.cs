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

namespace Luuke42.FittSlimSeat.Editor
{
    /// <summary>
    /// Stages, validates (ContentPackValidator: 0 Errors, 0 Warnings), builds Addressables,
    /// installs to BOTH BMX Streets customization folders (Steam Local Custom + Documents),
    /// and renders HDRP verification & macro close-up shots for the Fitt Slim Pivotal BMX Seat Pack:
    ///   - BMX_Seat_Fitt_Slim_Black (ultra-slim 225 x 116 x 42 mm matte fine-weave Kevlar cover,
    ///     thin molded matte-black plastic lower bumper rim, antique-gold woven center patch across
    ///     recessed pivotal bolt slit, and tone-on-tone black-on-black embroidered 'Fittbikes' script
    ///     reading upright L->R on both flanks).
    /// Strict SDK rules: MG_Vehicle_Template.mat, mesh on root GO (0 children), 512/512/512 (0.665 MB <= 1.0 MB),
    /// 1 material, 1 renderer, <= 10,000 verts.
    /// </summary>
    public static class FittSlimSeatPackBuilder
    {
        private const string SourceRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/fitt-slim-seat";
        private const string AssetRoot = "Assets/FittSlimSeatPack";
        private const string FbxDir = AssetRoot + "/FBX";
        private const string TexDir = AssetRoot + "/Textures";
        private const string MatDir = AssetRoot + "/Materials";
        private const string PrefabDir = AssetRoot + "/Prefabs";
        private const string IconDir = AssetRoot + "/Icons";
        private const string CoverAssetPath = AssetRoot + "/FittSlimSeatPack_cover_1920x1080.png";
        private const string PackAssetPath = "Assets/Content/FittSlimSeatPack.asset";
        private const string ExportRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/fitt-slim-seat/output";
        private const string SteamInstallDir = "C:/Program Files (x86)/Steam/steamapps/common/BMX Streets/BMX Streets_Data/StreamingAssets/Addressables/Customization/Local Custom/FittSlimSeatPack";
        private const string DocsInstallDir = "C:/Users/roese/Documents/BMX Streets/Customization/FittSlimSeatPack";
        private const string ReportPath = "C:/Users/roese/Documents/Modding/MashBoxMapsProject/LocalMapBuilds/fitt_slim_seat_build_report.txt";
        private const string VehicleTemplatePath = "Packages/com.mg.mashbox.sdk/Shaders/HDRP/Lit/Vehicle/Resources/MG_Vehicle_Template.mat";
        private const string ValidationRulesPath = "Packages/com.mg.mashbox.sdk/ContentTools/ContentValidationRules.asset";

        private const string ItemName = "BMX_Seat_Fitt_Slim_Black";
        private const string MatName = "FittSlimSeat_Black_Mat";

        [MenuItem("Tools/Luuke42/Build Fitt Slim Seat Pack")]
        public static void BuildAndExportAll()
        {
            var report = new StringBuilder();
            report.AppendLine("=== Fitt Slim Pivotal BMX Seat Pack Build Report ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");
            Debug.Log("[FittSlimSeatBuilder] === Starting Fitt Slim Seat Pack Build ===");

            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");

            foreach (var d in new[] { FbxDir, TexDir, MatDir, PrefabDir, IconDir })
                CleanAssetFolder(d);
            EnsureDir("Assets/Content");
            Directory.CreateDirectory(ExportRoot);
            Directory.CreateDirectory(Path.GetDirectoryName(ReportPath));

            // 1. Copy FBX, PBR textures (512/512/512), 1 transparent shop icon, and 1920x1080 cover
            CopyFileSet(Path.Combine(SourceRoot, "fbx"), FbxDir, "BMX_Seat_Fitt_Slim_Black*.fbx");
            CopyFileSet(Path.Combine(SourceRoot, "icons"), IconDir, "BMX_Seat_Fitt_Slim_Black_Icon.png");
            CopyFileSet(Path.Combine(SourceRoot, "textures"), TexDir, "fitt_slim_*.png");

            var coverSrc = Path.Combine(SourceRoot, "output", "FittSlimSeatPack_cover_1920x1080.png");
            if (!File.Exists(coverSrc))
                throw new FileNotFoundException($"Missing cover: {coverSrc}");
            File.Copy(coverSrc, Path.GetFullPath(CoverAssetPath), true);

            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            // 2. Configure TextureImporters strictly within BMX_Seat 1.0 MB per-item budget (512/512/512 = 0.665 MB)
            ConfigureTexture($"{TexDir}/fitt_slim_alb.png",  isNormal: false, srgb: true,  maxSize: 512);
            ConfigureTexture($"{TexDir}/fitt_slim_nrm.png",  isNormal: true,  srgb: false, maxSize: 512);
            ConfigureTexture($"{TexDir}/fitt_slim_mask.png", isNormal: false, srgb: false, maxSize: 512);

            var iconPath = $"{IconDir}/{ItemName}_Icon.png";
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

            // 3. Configure FBX ModelImporter & log exact Unity mesh bounds
            string fbxPath = $"{FbxDir}/{ItemName}.fbx";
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
            string boundsLine = $"  {ItemName}: verts={mesh.vertexCount} tris={mesh.triangles.Length / 3} bounds=min({b.min.x:F4},{b.min.y:F4},{b.min.z:F4}) max({b.max.x:F4},{b.max.y:F4},{b.max.z:F4}) size=({b.size.x * 1000f:F1}x{b.size.y * 1000f:F1}x{b.size.z * 1000f:F1} mm)";
            Debug.Log("[FittSlimSeatBuilder]" + boundsLine);
            report.AppendLine(boundsLine);

            // 4. Create MG_Vehicle material & root-mesh Prefab (0 children)
            var templateMat = AssetDatabase.LoadAssetAtPath<Material>(VehicleTemplatePath);
            var vehicleShader = Shader.Find("MGShaders/HDRP/Lit/MG_Vehicle");
            if (templateMat == null && vehicleShader == null)
                throw new InvalidOperationException("Neither MG_Vehicle_Template.mat nor shader MGShaders/HDRP/Lit/MG_Vehicle found!");

            var mat = MakeMat(
                MatName,
                templateMat,
                vehicleShader,
                $"{TexDir}/fitt_slim_alb.png",
                $"{TexDir}/fitt_slim_nrm.png",
                $"{TexDir}/fitt_slim_mask.png");

            var root = new GameObject(ItemName);
            root.transform.localPosition = Vector3.zero;
            root.transform.localRotation = Quaternion.identity;
            root.transform.localScale = Vector3.one;
            root.AddComponent<MeshFilter>().sharedMesh = mesh;
            root.AddComponent<MeshRenderer>().sharedMaterials = new[] { mat };

            string prefabPath = $"{PrefabDir}/{ItemName}.prefab";
            var savedPrefab = PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
            UnityEngine.Object.DestroyImmediate(root);

            var iconTex = AssetDatabase.LoadAssetAtPath<Texture2D>(iconPath);
            var prefabs = new List<GameObject> { savedPrefab };
            var icons = new List<Texture2D>();
            if (iconTex != null) icons.Add(iconTex);
            AssetDatabase.SaveAssets();

            report.AppendLine($"Items: {prefabs.Count} ({ItemName})");
            report.AppendLine($"Icons: {icons.Count} ({(iconTex != null ? iconTex.name : "NONE")})");

            // 5. Create/update ContentPackDefinition
            var pack = AssetDatabase.LoadAssetAtPath<ContentPackDefinition>(PackAssetPath);
            if (pack == null)
            {
                pack = ScriptableObject.CreateInstance<ContentPackDefinition>();
                AssetDatabase.CreateAsset(pack, PackAssetPath);
            }
            pack.PackGroup = "FittSlimSeat";
            pack.PublisingToGameName = "BMXS";
            pack.SetPublishTargetGame("BMXS");
            pack.summary = "Fitt Slim Pivotal BMX Seat (Black): ultra-slim low-profile silhouette, deep matte fine-weave Kevlar cover, molded matte-black plastic lower rim, antique-gold woven emblem patch across recessed pivotal bolt slit, and tone-on-tone black-on-black embroidered Fittbikes script on both flanks.";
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
                    Debug.LogError("[FittSlimValidator ERROR] " + iss.message);
                }
                else if (iss.severity == ContentPackValidator.Severity.Warning)
                {
                    warnCount++;
                    Debug.LogWarning("[FittSlimValidator WARNING] " + iss.message);
                }
                else
                {
                    Debug.Log("[FittSlimValidator INFO] " + iss.message);
                }
            }
            report.AppendLine($"Summary: Errors={errCount}, Warnings={warnCount}, Total={issues.Count}");
            if (errCount > 0 || warnCount > 0)
            {
                File.WriteAllText(ReportPath, report.ToString());
                throw new InvalidOperationException($"ContentPackValidator failed: Errors={errCount}, Warnings={warnCount}. See {ReportPath}");
            }
            Debug.Log("[FittSlimSeatBuilder] ContentPackValidator PASSED with 0 Errors, 0 Warnings!");

            // 7. Build Addressables pack BEFORE NewScene()
            var oldBuilt = Path.Combine(ExportRoot, "FittSlimSeatPack");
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

            // 8. Dual-install cleanly to Steam Local Custom + Documents Customization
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
                Debug.Log("[FittSlimSeatBuilder] " + installLine);
                report.AppendLine(installLine);
            }

            // 9. Render HDRP verification + macro close-up shots
            string verifyPath = Path.Combine(ExportRoot, "hdrp_fitt_slim_seat_verify.png");
            string closeupPath = Path.Combine(ExportRoot, "hdrp_fitt_slim_seat_closeup.png");
            RenderHdrpPreviews(prefabPath, verifyPath, closeupPath);
            report.AppendLine($"HDRP Verify: {verifyPath}");
            report.AppendLine($"HDRP Closeup: {closeupPath}");

            File.WriteAllText(ReportPath, report.ToString());
            Debug.Log("[FittSlimSeatBuilder] === Fitt Slim Seat Pack Build & Dual Install COMPLETE ===");
        }

        private static void RenderHdrpPreviews(string prefabPath, string verifyPngPath, string closeupPngPath)
        {
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            var floor = GameObject.CreatePrimitive(PrimitiveType.Plane);
            floor.transform.position = new Vector3(0f, -0.055f, 0f);
            floor.transform.localScale = new Vector3(1.5f, 1f, 1.5f);
            var litShader = Shader.Find("HDRP/Lit");
            if (litShader != null)
            {
                var floorMat = new Material(litShader);
                floorMat.SetColor("_BaseColor", new Color(0.11f, 0.12f, 0.14f, 1f));
                floorMat.SetFloat("_Smoothness", 0.16f);
                var mr = floor.GetComponent<MeshRenderer>();
                if (mr != null) mr.sharedMaterial = floorMat;
            }

            var pf = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPath);

            // Studio lights crafted for grazing embroidery sheen + gentle antique-gold thread highlight
            CreateDirLight("Key",   Quaternion.Euler(46f, -135f, 0f), new Color(1.0f, 0.97f, 0.93f), 11500f, true);
            CreateDirLight("Graze", Quaternion.Euler(20f,  118f, 0f), new Color(0.88f, 0.93f, 1.0f),  6800f, false);
            CreateDirLight("Rim",   Quaternion.Euler(24f,   16f, 0f), new Color(1.0f, 0.96f, 0.91f),  6200f, false);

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
            cam.nearClipPlane = 0.01f;
            cam.farClipPlane = 10f;
            var hdCam = camGo.AddComponent<HDAdditionalCameraData>();
            hdCam.clearColorMode = HDAdditionalCameraData.ClearColorMode.Color;
            hdCam.backgroundColorHDR = new Color(0.07f, 0.08f, 0.095f, 1f);

            // Shot 1: 2-angle HDRP Verification (Left: mounted nose-up profile cf. ref02; Right: 3/4 top-left view!)
            var instProfile = UnityEngine.Object.Instantiate(pf);
            instProfile.transform.position = new Vector3(-0.105f, 0.0f, 0.0f);
            instProfile.transform.rotation = Quaternion.Euler(-11f, 82f, 0f); // right-side mounted profile (nose right-up!)

            var instTop34 = UnityEngine.Object.Instantiate(pf);
            instTop34.transform.position = new Vector3(0.110f, 0.0f, 0.0f);
            instTop34.transform.rotation = Quaternion.Euler(0f, -34f, 0f); // left-side 3/4 + top gold patch!

            cam.fieldOfView = 28f;
            camGo.transform.position = new Vector3(0.0f, 0.25f, -0.52f);
            camGo.transform.LookAt(new Vector3(0.0f, -0.005f, 0.0f), Vector3.up);
            CaptureCamera(cam, 1920, 1080, verifyPngPath);

            UnityEngine.Object.DestroyImmediate(instProfile);
            UnityEngine.Object.DestroyImmediate(instTop34);

            // Shot 2: Tight Macro Close-Up matching user_ref01 (rear-right grazing view: gold patch + script + plastic rim!)
            var instMacro = UnityEngine.Object.Instantiate(pf);
            instMacro.transform.position = Vector3.zero;
            instMacro.transform.rotation = Quaternion.identity;

            cam.fieldOfView = 24f;
            camGo.transform.position = new Vector3(0.155f, 0.125f, -0.175f);
            camGo.transform.LookAt(new Vector3(0.014f, -0.004f, -0.022f), Vector3.up);
            CaptureCamera(cam, 1920, 1080, closeupPngPath);

            UnityEngine.Object.DestroyImmediate(instMacro);
        }

        private static void CaptureCamera(Camera cam, int w, int h, string outPngPath)
        {
            var rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32);
            rt.Create();
            cam.targetTexture = rt;
            cam.Render();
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
            if (mat.HasProperty("_NormalStrength")) mat.SetFloat("_NormalStrength", 1.25f);
            if (mat.HasProperty("_DetailAlbedoScale")) mat.SetFloat("_DetailAlbedoScale", 0f);
            if (mat.HasProperty("_DetailNormalScale")) mat.SetFloat("_DetailNormalScale", 0f);
            if (mat.HasProperty("_DetailSmoothnessScale")) mat.SetFloat("_DetailSmoothnessScale", 0f);
            if (mat.HasProperty("_ClearCoatEnabled")) mat.SetFloat("_ClearCoatEnabled", 0f);
            if (mat.HasProperty("_CoatMaskStrength")) mat.SetFloat("_CoatMaskStrength", 0.0f);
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
