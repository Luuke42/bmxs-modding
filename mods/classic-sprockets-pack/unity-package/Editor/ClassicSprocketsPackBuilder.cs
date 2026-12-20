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

namespace Luuke42.ClassicSprocketsPack.Editor
{
    /// <summary>
    /// Stages, validates (ContentPackValidator: 0 Errors, 0 Warnings), builds Addressables,
    /// dual-installs byte-identically to BOTH BMX Streets customization folders (Steam Local Custom + Documents),
    /// and renders Unity HDRP verification lineup + 4-panel macro close-up shots for ClassicSprocketsPack:
    ///   - BMX_Sprocket_Fend_Omicron_Black / Silver
    ///   - BMX_Sprocket_Hero_Baseline_Black / Silver
    ///   - BMX_Sprocket_Snafo_Ola_Black / Silver
    ///   - BMX_Sprocket_Unite_Rotary_Black / Silver
    /// Strict MashBox SDK rules (BMX_Sprocket):
    ///   - MG_Vehicle shader, mesh on root GO (0 children), 1 renderer, 1 material
    ///   - <= 5,000 Unity verts per prefab, <= 512 px textures (MaxSize=512 per slot)
    ///   - Pack budget: uniqueTexMB ~ 2.66 MB (<= 4.00 MB), estBundleMB ~ 2.13 MB (<= 3.00 MB)
    ///   - Anti-shimmer metallic tuning: _ClearCoatEnabled=0, _EnableGeometricSpecularAA=1
    /// </summary>
    public static class ClassicSprocketsPackBuilder
    {
        private const string SourceRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/classic-sprockets-pack";
        private const string AssetRoot = "Assets/ClassicSprocketsPack";
        private const string FbxDir = AssetRoot + "/FBX";
        private const string TexDir = AssetRoot + "/Textures";
        private const string MatDir = AssetRoot + "/Materials";
        private const string PrefabDir = AssetRoot + "/Prefabs";
        private const string IconDir = AssetRoot + "/Icons";
        private const string CoverAssetPath = AssetRoot + "/ClassicSprocketsPack_cover_1920x1080.png";
        private const string PackAssetPath = "Assets/Content/ClassicSprocketsPack.asset";
        private const string ExportRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/classic-sprockets-pack/output";
        private const string SteamInstallDir = "C:/Program Files (x86)/Steam/steamapps/common/BMX Streets/BMX Streets_Data/StreamingAssets/Addressables/Customization/Local Custom/ClassicSprocketsPack";
        private const string DocsInstallDir = "C:/Users/roese/Documents/BMX Streets/Customization/ClassicSprocketsPack";
        private const string ReportPath = "C:/Users/roese/Documents/Modding/MashBoxMapsProject/LocalMapBuilds/classic_sprockets_build_report.txt";
        private const string VehicleTemplatePath = "Packages/com.mg.mashbox.sdk/Shaders/HDRP/Lit/Vehicle/Resources/MG_Vehicle_Template.mat";
        private const string ValidationRulesPath = "Packages/com.mg.mashbox.sdk/ContentTools/ContentValidationRules.asset";
        private const string VanillaBbPath = "Packages/com.mg.mashbox.sdk/Runtime/Vehicles/BMX/BMX_BB_Vanilla_Bean.fbx";
        private const string VanillaCrankPath = "Packages/com.mg.mashbox.sdk/Runtime/Vehicles/BMX/BMX_CrankArm_Vanilla_Bean.fbx";

        private sealed class DesignSpec
        {
            public string Key;
            public string Prefix;
            public string Display;
            public DesignSpec(string key, string prefix, string display)
            {
                Key = key;
                Prefix = prefix;
                Display = display;
            }
        }

        private static readonly DesignSpec[] Designs =
        {
            new DesignSpec("fend_omicron",  "BMX_Sprocket_Fend_Omicron",  "Fend Omicron"),
            new DesignSpec("hero_baseline", "BMX_Sprocket_Hero_Baseline", "Hero Baseline"),
            new DesignSpec("snafo_ola",     "BMX_Sprocket_Snafo_Ola",     "Snafo Ola"),
            new DesignSpec("unite_rotary",  "BMX_Sprocket_Unite_Rotary",  "Unite Rotary"),
        };

        private static readonly (string Name, string Slug)[] Colorways =
        {
            ("Black",  "black"),
            ("Silver", "silver"),
        };

        [MenuItem("Tools/Luuke42/Build Classic 25T CNC Sprockets Pack")]
        public static void BuildAndExportAll()
        {
            var report = new StringBuilder();
            report.AppendLine("=== Classic 25T CNC Sprockets Pack (ClassicSprocketsPack) Build Report ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");
            Debug.Log("[ClassicSprocketsBuilder] === Starting ClassicSprocketsPack Build (8 Items) ===");

            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");

            foreach (var d in new[] { FbxDir, TexDir, MatDir, PrefabDir, IconDir })
                CleanAssetFolder(d);
            EnsureDir("Assets/Content");
            Directory.CreateDirectory(ExportRoot);
            Directory.CreateDirectory(Path.GetDirectoryName(ReportPath));

            // 1. Copy 4 clean shared design FBXs, 512/256 CNC PBR textures, 8 x 512px RGBA shop icons, and 1920x1080 cover
            CopyFileSet(Path.Combine(SourceRoot, "fbx"), FbxDir, "BMX_Sprocket_*.fbx");
            CopyFileSet(Path.Combine(SourceRoot, "icons"), IconDir, "BMX_Sprocket_*_Icon.png");
            CopyFileSet(Path.Combine(SourceRoot, "textures"), TexDir, "classic_*.png");

            var coverSrc = Path.Combine(SourceRoot, "output", "ClassicSprocketsPack_cover_1920x1080.png");
            if (!File.Exists(coverSrc))
                throw new FileNotFoundException($"Missing cover: {coverSrc}");
            File.Copy(coverSrc, Path.GetFullPath(CoverAssetPath), true);

            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            // 2. Configure TextureImporters strictly within BMX_Sprocket SDK limits (<= 512 px!)
            foreach (var d in Designs)
            {
                ConfigureTexture($"{TexDir}/classic_{d.Key}_nrm.png", isNormal: true, srgb: false, maxSize: 512);
                foreach (var c in Colorways)
                {
                    ConfigureTexture($"{TexDir}/classic_{d.Key}_{c.Slug}_alb.png",  isNormal: false, srgb: true,  maxSize: 512);
                    ConfigureTexture($"{TexDir}/classic_{d.Key}_{c.Slug}_mask.png", isNormal: false, srgb: false, maxSize: 256);

                    var iconPath = $"{IconDir}/{d.Prefix}_{c.Name}_Icon.png";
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

            // 3. Configure FBXs, build anti-shimmer MG_Vehicle materials & root-mesh Prefabs (0 children!)
            var templateMat = AssetDatabase.LoadAssetAtPath<Material>(VehicleTemplatePath);
            var vehicleShader = Shader.Find("MGShaders/HDRP/Lit/MG_Vehicle");
            if (templateMat == null && vehicleShader == null)
                throw new InvalidOperationException("Neither MG_Vehicle_Template.mat nor shader MGShaders/HDRP/Lit/MG_Vehicle found!");

            var prefabs = new List<GameObject>();
            var icons = new List<Texture2D>();
            var prefabPaths = new Dictionary<string, string>();

            report.AppendLine("Meshes & Bounds:");
            foreach (var d in Designs)
            {
                string fbxPath = $"{FbxDir}/{d.Prefix}.fbx";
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
                string boundsLine = $"  {d.Prefix}: verts={mesh.vertexCount} tris={mesh.triangles.Length / 3} bounds=min({b.min.x:F4},{b.min.y:F4},{b.min.z:F4}) max({b.max.x:F4},{b.max.y:F4},{b.max.z:F4}) size=({b.size.x * 1000f:F2}x{b.size.y * 1000f:F2}x{b.size.z * 1000f:F2} mm)";
                Debug.Log("[ClassicSprocketsBuilder]" + boundsLine);
                report.AppendLine(boundsLine);

                foreach (var c in Colorways)
                {
                    string itemName = $"{d.Prefix}_{c.Name}";
                    string matName = $"ClassicSprocket_{d.Key}_{c.Slug}_Mat";
                    var mat = MakeMat(
                        matName,
                        templateMat,
                        vehicleShader,
                        $"{TexDir}/classic_{d.Key}_{c.Slug}_alb.png",
                        $"{TexDir}/classic_{d.Key}_nrm.png",
                        $"{TexDir}/classic_{d.Key}_{c.Slug}_mask.png");

                    var root = new GameObject(itemName);
                    root.transform.localPosition = Vector3.zero;
                    root.transform.localRotation = Quaternion.identity;
                    root.transform.localScale = Vector3.one;
                    root.AddComponent<MeshFilter>().sharedMesh = mesh;
                    root.AddComponent<MeshRenderer>().sharedMaterials = new[] { mat };

                    string prefabPath = $"{PrefabDir}/{itemName}.prefab";
                    var savedPrefab = PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
                    UnityEngine.Object.DestroyImmediate(root);

                    prefabs.Add(savedPrefab);
                    prefabPaths[$"{d.Key}_{c.Slug}"] = prefabPath;

                    var iconTex = AssetDatabase.LoadAssetAtPath<Texture2D>($"{IconDir}/{itemName}_Icon.png");
                    if (iconTex == null)
                        throw new FileNotFoundException($"Missing icon texture: {IconDir}/{itemName}_Icon.png");
                    icons.Add(iconTex);
                }
            }
            AssetDatabase.SaveAssets();

            report.AppendLine($"Items: {prefabs.Count}");
            report.AppendLine($"Icons: {icons.Count}");

            // Compute exact pack texture memory metrics (matching ContentPackValidator's EstimateTextureSizeBytes!)
            var seenTexPaths = new HashSet<string>();
            long uniqueTexBytes = 0;
            foreach (var pf in prefabs)
            {
                foreach (var r in pf.GetComponentsInChildren<Renderer>(true))
                {
                    foreach (var mat in r.sharedMaterials)
                    {
                        if (mat == null) continue;
                        int propCount = ShaderUtil.GetPropertyCount(mat.shader);
                        for (int i = 0; i < propCount; i++)
                        {
                            if (ShaderUtil.GetPropertyType(mat.shader, i) != ShaderUtil.ShaderPropertyType.TexEnv) continue;
                            var tex = mat.GetTexture(ShaderUtil.GetPropertyName(mat.shader, i));
                            if (tex == null) continue;
                            string tp = AssetDatabase.GetAssetPath(tex);
                            if (!string.IsNullOrEmpty(tp) && !tp.StartsWith("Packages/com.mg.mashbox.sdk") && seenTexPaths.Add(tp))
                                uniqueTexBytes += ContentPackValidator.EstimateTextureSizeBytes(tex);
                        }
                    }
                }
            }
            float uniqueTexMB = uniqueTexBytes / (1024f * 1024f);
            float estBundleMB = uniqueTexMB * 0.8f;
            string budgetLine = $"Texture Budget: uniqueTexCount={seenTexPaths.Count}, uniqueTexMB={uniqueTexMB:F3} MB (<= 4.00 MB), estBundleMB={estBundleMB:F3} MB (<= 3.00 MB)";
            Debug.Log("[ClassicSprocketsBuilder] " + budgetLine);
            report.AppendLine(budgetLine);

            // 4. Create/update ContentPackDefinition
            var pack = AssetDatabase.LoadAssetAtPath<ContentPackDefinition>(PackAssetPath);
            if (pack == null)
            {
                pack = ScriptableObject.CreateInstance<ContentPackDefinition>();
                AssetDatabase.CreateAsset(pack, PackAssetPath);
            }
            pack.PackGroup = "ClassicSprocketsPack";
            pack.PublisingToGameName = "BMXS";
            pack.SetPublishTargetGame("BMXS");
            pack.summary = "4 Classic 25T CNC 6061-T6 BMX Sprockets Pack (8 items: Black & Silver): Fend Omicron, Hero Baseline (with raw silver CNC tooth tips on Black), Snafo Ola, and Unite Rotary. Exact stock BMX Streets chainline & 19mm spindle adapter fit.";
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
                    Debug.LogError("[ClassicSprocketsValidator ERROR] " + iss.message);
                }
                else if (iss.severity == ContentPackValidator.Severity.Warning)
                {
                    warnCount++;
                    Debug.LogWarning("[ClassicSprocketsValidator WARNING] " + iss.message);
                }
                else
                {
                    Debug.Log("[ClassicSprocketsValidator INFO] " + iss.message);
                }
            }
            report.AppendLine($"Summary: Errors={errCount}, Warnings={warnCount}, Total={issues.Count}");
            if (errCount > 0 || warnCount > 0)
            {
                File.WriteAllText(ReportPath, report.ToString());
                throw new InvalidOperationException($"ContentPackValidator failed: Errors={errCount}, Warnings={warnCount}. See {ReportPath}");
            }
            Debug.Log("[ClassicSprocketsBuilder] ContentPackValidator PASSED with Errors=0, Warnings=0!");

            // 6. Build Addressables pack BEFORE NewScene()
            var oldBuilt = Path.Combine(ExportRoot, "ClassicSprocketsPack");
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

            // 7. Dual-install cleanly & byte-identically to BOTH real BMX Streets folders (NEVER touch other mods!)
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
                Debug.Log("[ClassicSprocketsBuilder] " + installLine);
                report.AppendLine(installLine);
            }

            // 8. Render Unity HDRP verification lineup (all 8 items + crank/chainline fit check) + 4-panel macro closeups!
            string previewPath = Path.Combine(ExportRoot, "hdrp_classic_sprockets_preview.png");
            string closeupPath = Path.Combine(ExportRoot, "hdrp_classic_sprockets_closeup.png");
            RenderHdrpPreviews(prefabPaths, previewPath, closeupPath);
            report.AppendLine($"HDRP Preview: {previewPath}");
            report.AppendLine($"HDRP Closeup: {closeupPath}");

            File.WriteAllText(ReportPath, report.ToString());
            Debug.Log("[ClassicSprocketsBuilder] === ClassicSprocketsPack Build & Dual Install COMPLETE ===");
        }

        private static void RenderHdrpPreviews(Dictionary<string, string> prefabPaths, string previewPngPath, string closeupPngPath)
        {
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            // Studio directional lights positioned to graze the 45-deg CNC chamfers, lathe rings & engraved logos
            CreateDirLight("Key",  Quaternion.Euler(34f, -142f, 0f), new Color(1.0f, 0.98f, 0.95f), 19500f, true);
            CreateDirLight("Fill", Quaternion.Euler(22f,  132f, 0f), new Color(0.86f, 0.94f, 1.0f), 13000f, false);
            CreateDirLight("Rim",  Quaternion.Euler(26f,   18f, 0f), new Color(0.95f, 0.98f, 1.0f), 13500f, false);

            // Global HDRP Volume with bright metallic GradientSky dome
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
            gradSky.top.value = new Color(0.94f, 0.97f, 1.0f, 1f);
            gradSky.middle.overrideState = true;
            gradSky.middle.value = new Color(0.58f, 0.64f, 0.70f, 1f);
            gradSky.bottom.overrideState = true;
            gradSky.bottom.value = new Color(0.15f, 0.17f, 0.21f, 1f);
            gradSky.gradientDiffusion.overrideState = true;
            gradSky.gradientDiffusion.value = 1.2f;
            gradSky.exposure.overrideState = true;
            gradSky.exposure.value = 11.0f;

            var exposure = profile.Add<Exposure>(true);
            exposure.mode.overrideState = true;
            exposure.mode.value = ExposureMode.Fixed;
            exposure.fixedExposure.overrideState = true;
            exposure.fixedExposure.value = 9.25f;

            var tone = profile.Add<Tonemapping>(true);
            tone.mode.overrideState = true;
            tone.mode.value = TonemappingMode.ACES;

            var bloom = profile.Add<Bloom>(true);
            bloom.intensity.overrideState = true;
            bloom.intensity.value = 0f;

            vol.sharedProfile = profile;

            var camGo = new GameObject("PreviewCam");
            var cam = camGo.AddComponent<Camera>();
            cam.nearClipPlane = 0.005f;
            cam.farClipPlane = 10f;
            var hdCam = camGo.AddComponent<HDAdditionalCameraData>();
            hdCam.clearColorMode = HDAdditionalCameraData.ClearColorMode.Color;
            hdCam.backgroundColorHDR = new Color(0.055f, 0.064f, 0.076f, 1f);

            // Upright orientation: outboard (-X_local) faces camera (-Z_world), 12 o'clock (+Z_local) -> +Y_world, 3 o'clock (+Y_local) -> +X_world
            Quaternion qUpright = Quaternion.Euler(0f, -90f, 0f) * Quaternion.Euler(-90f, 0f, 0f);

            // --- SHOT 1: hdrp_classic_sprockets_preview.png (1920x1080) ---
            // Left 1360x1080: All 8 sprockets (Top row: 4 Black; Bottom row: 4 Silver)
            // Right 560x1080: Top 560x540 (mounted BB + CrankArm 3/4 fit) + Bottom 560x540 (top-down chainline clearance check)
            var lineupObjs = new List<GameObject>();
            float[] xs = { -0.174f, -0.058f, +0.058f, +0.174f };
            float[] yaws = { 12f, 5f, -5f, -12f };
            for (int col = 0; col < Designs.Length; col++)
            {
                var d = Designs[col];
                var pfBlk = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths[$"{d.Key}_black"]);
                var pfSlv = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths[$"{d.Key}_silver"]);

                var ib = UnityEngine.Object.Instantiate(pfBlk);
                ib.transform.position = new Vector3(xs[col], +0.068f, 0f);
                ib.transform.rotation = Quaternion.Euler(-7f, yaws[col], 0f) * qUpright;
                lineupObjs.Add(ib);

                var islv = UnityEngine.Object.Instantiate(pfSlv);
                islv.transform.position = new Vector3(xs[col], -0.068f, 0f);
                islv.transform.rotation = Quaternion.Euler(-7f, yaws[col], 0f) * qUpright;
                lineupObjs.Add(islv);
            }

            cam.fieldOfView = 26f;
            camGo.transform.position = new Vector3(0.0f, 0.015f, -0.84f);
            camGo.transform.LookAt(new Vector3(0.0f, 0.0f, 0.0f), Vector3.up);
            var texLineup = CaptureCameraToTex(cam, 1360, 1080);

            foreach (var o in lineupObjs) UnityEngine.Object.DestroyImmediate(o);
            lineupObjs.Clear();

            // Crank & Chainline Fit Verification rig using real SDK Vanilla BB + CrankArm!
            var rigRoot = new GameObject("FitRig");
            var bbAsset = AssetDatabase.LoadAssetAtPath<GameObject>(VanillaBbPath);
            var crankAsset = AssetDatabase.LoadAssetAtPath<GameObject>(VanillaCrankPath);
            var litShader = Shader.Find("HDRP/Lit");
            Material crankMat = null;
            Material bbMat = null;
            if (litShader != null)
            {
                crankMat = new Material(litShader);
                crankMat.SetColor("_BaseColor", new Color(0.22f, 0.24f, 0.27f, 1f));
                crankMat.SetFloat("_Metallic", 0.85f);
                crankMat.SetFloat("_Smoothness", 0.55f);
                bbMat = new Material(litShader);
                bbMat.SetColor("_BaseColor", new Color(0.50f, 0.54f, 0.58f, 1f));
                bbMat.SetFloat("_Metallic", 0.90f);
                bbMat.SetFloat("_Smoothness", 0.65f);
            }

            Vector3 sprocketWorldCenter = Vector3.zero;
            if (bbAsset != null)
            {
                var bbInst = UnityEngine.Object.Instantiate(bbAsset, rigRoot.transform);
                bbInst.transform.localPosition = Vector3.zero;
                bbInst.transform.localRotation = Quaternion.identity;
                if (bbMat != null)
                    foreach (var mr in bbInst.GetComponentsInChildren<MeshRenderer>(true)) mr.sharedMaterial = bbMat;

                var spAnchor = bbInst.transform.Find("Sprocket_Anchor");
                var lcAnchor = bbInst.transform.Find("Left_CrankArm_Anchor");
                var rcAnchor = bbInst.transform.Find("Right_CrankArm_Anchor");

                var pfHero = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths["hero_baseline_black"]);
                var spInst = UnityEngine.Object.Instantiate(pfHero, spAnchor != null ? spAnchor : bbInst.transform);
                spInst.transform.localPosition = Vector3.zero;
                spInst.transform.localRotation = Quaternion.identity;
                sprocketWorldCenter = spInst.transform.position;

                if (crankAsset != null)
                {
                    if (lcAnchor != null)
                    {
                        var lc = UnityEngine.Object.Instantiate(crankAsset, lcAnchor);
                        lc.transform.localPosition = Vector3.zero;
                        lc.transform.localRotation = Quaternion.identity;
                        if (crankMat != null)
                            foreach (var mr in lc.GetComponentsInChildren<MeshRenderer>(true)) mr.sharedMaterial = crankMat;
                    }
                    if (rcAnchor != null)
                    {
                        var rc = UnityEngine.Object.Instantiate(crankAsset, rcAnchor);
                        rc.transform.localPosition = Vector3.zero;
                        rc.transform.localRotation = Quaternion.identity;
                        if (crankMat != null)
                            foreach (var mr in rc.GetComponentsInChildren<MeshRenderer>(true)) mr.sharedMaterial = crankMat;
                    }
                }
            }
            else
            {
                var pfHero = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths["hero_baseline_black"]);
                var spInst = UnityEngine.Object.Instantiate(pfHero, rigRoot.transform);
                spInst.transform.localPosition = Vector3.zero;
                spInst.transform.localRotation = Quaternion.identity;
            }

            // Fit view A (Top-Right 560x540): 3/4 Outboard Drive-Side Mounted Crank + BB + Sprocket
            hdCam.backgroundColorHDR = new Color(0.080f, 0.092f, 0.108f, 1f);
            cam.fieldOfView = 28f;
            camGo.transform.position = sprocketWorldCenter + new Vector3(-0.22f, 0.06f, 0.14f);
            camGo.transform.LookAt(sprocketWorldCenter + new Vector3(0.0f, 0.0f, -0.02f), Vector3.up);
            var texFit34 = CaptureCameraToTex(cam, 560, 540);

            // Fit view B (Bottom-Right 560x540): Top-Down Edge-On Chainline Clearance Check (BB shell vs 6.35mm Sprocket vs CrankArm!)
            cam.fieldOfView = 24f;
            camGo.transform.position = sprocketWorldCenter + new Vector3(-0.01f, 0.25f, 0.02f);
            camGo.transform.LookAt(sprocketWorldCenter + new Vector3(-0.005f, 0.0f, 0.0f), Vector3.forward);
            var texFitTop = CaptureCameraToTex(cam, 560, 540);

            UnityEngine.Object.DestroyImmediate(rigRoot);

            // Stitch Preview Composite (1920 x 1080)
            var previewComposite = new Texture2D(1920, 1080, TextureFormat.RGB24, false);
            previewComposite.SetPixels(0, 0, 1360, 1080, texLineup.GetPixels());
            previewComposite.SetPixels(1360, 540, 560, 540, texFit34.GetPixels());
            previewComposite.SetPixels(1360, 0, 560, 540, texFitTop.GetPixels());
            // Crisp divider lines between lineup & fit panels
            Color divCol = new Color(0.24f, 0.29f, 0.36f, 1f);
            for (int y = 0; y < 1080; y++)
            {
                previewComposite.SetPixel(1359, y, divCol);
                previewComposite.SetPixel(1360, y, divCol);
            }
            for (int x = 1360; x < 1920; x++)
            {
                previewComposite.SetPixel(x, 539, divCol);
                previewComposite.SetPixel(x, 540, divCol);
            }
            previewComposite.Apply();
            File.WriteAllBytes(previewPngPath, previewComposite.EncodeToPNG());
            UnityEngine.Object.DestroyImmediate(texLineup);
            UnityEngine.Object.DestroyImmediate(texFit34);
            UnityEngine.Object.DestroyImmediate(texFitTop);
            UnityEngine.Object.DestroyImmediate(previewComposite);

            // --- SHOT 2: hdrp_classic_sprockets_closeup.png (1920x1080 = 2x2 960x540 Macro Closeups!) ---
            // Verifies cutouts, 45-deg chamfers, raw silver tooth tips (Hero Baseline) & laser-etch legibility across ALL 4 designs!
            hdCam.backgroundColorHDR = new Color(0.048f, 0.056f, 0.068f, 1f);
            var closeupComposite = new Texture2D(1920, 1080, TextureFormat.RGB24, false);
            var macroSpecs = new (string key, int px, int py, float pitch, float yaw)[]
            {
                ("fend_omicron_black",  0,   540, -10f, -18f), // Top-Left: Fend Omicron Black
                ("hero_baseline_black", 960, 540, -10f, -18f), // Top-Right: Hero Baseline Black (raw silver tips + >> + BASELINE!)
                ("snafo_ola_black",     0,   0,   -10f, -18f), // Bottom-Left: Snafo Ola Black (SNAFO + 25 + rim shelf!)
                ("unite_rotary_black",  960, 0,   -12f, -20f), // Bottom-Right: Unite Rotary Black (tri-rotor + UNITE ROTARY 25T!)
            };

            cam.fieldOfView = 23f;
            foreach (var ms in macroSpecs)
            {
                var pf = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths[ms.key]);
                var inst = UnityEngine.Object.Instantiate(pf);
                inst.transform.position = Vector3.zero;
                inst.transform.rotation = Quaternion.Euler(ms.pitch, ms.yaw, 0f) * qUpright;

                camGo.transform.position = new Vector3(0.0f, 0.012f, -0.270f);
                camGo.transform.LookAt(new Vector3(0.0f, 0.0f, 0.0f), Vector3.up);
                var panelTex = CaptureCameraToTex(cam, 960, 540);
                closeupComposite.SetPixels(ms.px, ms.py, 960, 540, panelTex.GetPixels());
                UnityEngine.Object.DestroyImmediate(panelTex);
                UnityEngine.Object.DestroyImmediate(inst);
            }

            // Subtle 2px crosshair divider
            for (int y = 0; y < 1080; y++)
            {
                closeupComposite.SetPixel(959, y, divCol);
                closeupComposite.SetPixel(960, y, divCol);
            }
            for (int x = 0; x < 1920; x++)
            {
                closeupComposite.SetPixel(x, 539, divCol);
                closeupComposite.SetPixel(x, 540, divCol);
            }
            closeupComposite.Apply();
            File.WriteAllBytes(closeupPngPath, closeupComposite.EncodeToPNG());
            UnityEngine.Object.DestroyImmediate(closeupComposite);
        }

        private static Texture2D CaptureCameraToTex(Camera cam, int w, int h)
        {
            var rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32);
            rt.Create();
            cam.targetTexture = rt;
            for (int i = 0; i < 4; i++)
                cam.Render();

            RenderTexture.active = rt;
            var tex = new Texture2D(w, h, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, w, h), 0, 0);
            tex.Apply();
            RenderTexture.active = null;
            cam.targetTexture = null;
            rt.Release();
            UnityEngine.Object.DestroyImmediate(rt);
            return tex;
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
