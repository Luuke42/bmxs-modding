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

namespace Luuke42.FixieParts.Editor
{
    /// <summary>
    /// Stages, validates (ContentPackValidator: 0 Errors, 0 Warnings), builds Addressables,
    /// installs to BMX Streets\BMX Streets_Data\StreamingAssets\Addressables\Customization\Local Custom\FixiePartsPack\,
    /// and renders HDRP verification previews for the clean decal-free 700c / 28" Fixie Track Parts Pack (24 items + 24 icons):
    ///   - BMX_Frame_Fixie_Track_{Black,White,Blue}     (700c pursuit aero frame, mesh on child "Mesh")
    ///   - BMX_Forks_Fixie_Aero_{Black,White,Blue}      (700c bladed aero track fork, 28mm rake, 256px <= 0.5 MB)
    ///   - BMX_Stem_Fixie_Track_{Black,White,Blue}      (75mm CNC horizontal ahead stem)
    ///   - BMX_Bars_Fixie_Riser_{Black,White,Blue}      (580mm tapered 31.8->22.2mm low-rise bar)
    ///   - BMX_Rim_Fixie_Aero_{Black,White,Blue,Chrome} (700c / ETRTO 622 45mm deep-V aero rim, Valve_Anchor)
    ///   - BMX_Spokes_Fixie_Aero_{Black,Chrome,White}   (32H 3-cross track spokes, vanilla BMX hub flanges)
    ///   - BMX_Nipples_Fixie_Aero_{Black,Chrome,White}  (32 alloy nipples, <= 500 verts, 64px <= 0.5 MB)
    ///   - BMX_Tire_Fixie_Slick_{Black,Tan}             (700x32c urban slick, MG_Tire w/ _BaseMap bound)
    /// </summary>
    public static class FixiePartsPackBuilder
    {
        private const string SourceRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/fixie-parts-pack";
        private const string AssetRoot = "Assets/FixiePartsPack";
        private const string FbxDir = AssetRoot + "/FBX";
        private const string TexDir = AssetRoot + "/Textures";
        private const string MatDir = AssetRoot + "/Materials";
        private const string PrefabDir = AssetRoot + "/Prefabs";
        private const string IconDir = AssetRoot + "/Icons";
        private const string CoverAssetPath = AssetRoot + "/FixiePartsPack_cover_1920x1080.png";
        private const string PackAssetPath = "Assets/Content/FixiePartsPack.asset";
        private const string ExportRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/fixie-parts-pack/output";
        private const string GameInstallDir = "C:/Program Files (x86)/Steam/steamapps/common/BMX Streets/BMX Streets_Data/StreamingAssets/Addressables/Customization/Local Custom/FixiePartsPack";
        private const string ReportPath = "C:/Users/roese/Documents/Modding/MashBoxMapsProject/LocalMapBuilds/fixie_parts_build_report.txt";
        private const string VehicleTemplatePath = "Packages/com.mg.mashbox.sdk/Shaders/HDRP/Lit/Vehicle/Resources/MG_Vehicle_Template.mat";
        private const string TireTemplatePath = "Packages/com.mg.mashbox.sdk/Shaders/HDRP/Lit/Tire/Resources/MG_Tire_Template.mat";
        private const string ValidationRulesPath = "Packages/com.mg.mashbox.sdk/ContentTools/ContentValidationRules.asset";

        private sealed class PartTypeSpec
        {
            public string Prefix;
            public string BaseFbx;
            public string TexPrefix;
            public int AlbMaxSize;
            public int NrmMaxSize;
            public int MaskMaxSize;
            public bool MeshOnChild;
            public bool IsTire;
            public ColorSpec[] Colors;

            public PartTypeSpec(string prefix, string baseFbx, string texPrefix, int albMax, int nrmMax, int maskMax, bool meshOnChild, bool isTire, ColorSpec[] colors)
            {
                Prefix = prefix;
                BaseFbx = baseFbx;
                TexPrefix = texPrefix;
                AlbMaxSize = albMax;
                NrmMaxSize = nrmMax;
                MaskMaxSize = maskMax;
                MeshOnChild = meshOnChild;
                IsTire = isTire;
                Colors = colors;
            }
        }

        private sealed class ColorSpec
        {
            public string Name;
            public string Slug;
            public float CoatStrength;
            public Color SidewallColor;
            public float SidewallSmooth;

            public ColorSpec(string name, string slug, float coatStrength, Color sidewallColor = default, float sidewallSmooth = 0.18f)
            {
                Name = name;
                Slug = slug;
                CoatStrength = coatStrength;
                SidewallColor = sidewallColor;
                SidewallSmooth = sidewallSmooth;
            }
        }

        private static readonly ColorSpec[] FrameColors =
        {
            new ColorSpec("Black", "black", 0.72f),
            new ColorSpec("White", "white", 0.82f),
            new ColorSpec("Blue",  "blue",  0.80f),
        };

        private static readonly ColorSpec[] StemBarColors =
        {
            new ColorSpec("Black", "black", 0.40f),
            new ColorSpec("White", "white", 0.45f),
            new ColorSpec("Blue",  "blue",  0.44f),
        };

        private static readonly ColorSpec[] RimColors =
        {
            new ColorSpec("Black",  "black",  0.70f),
            new ColorSpec("White",  "white",  0.82f),
            new ColorSpec("Blue",   "blue",   0.78f),
            new ColorSpec("Chrome", "chrome", 0.55f),
        };

        private static readonly ColorSpec[] SpokeColors =
        {
            new ColorSpec("Black",  "black",  0.35f),
            new ColorSpec("Chrome", "chrome", 0.35f),
            new ColorSpec("White",  "white",  0.40f),
        };

        private static readonly ColorSpec[] NippleColors =
        {
            new ColorSpec("Black",  "black",  0.45f),
            new ColorSpec("Chrome", "chrome", 0.45f),
            new ColorSpec("White",  "white",  0.50f),
        };

        private static readonly ColorSpec[] TireColors =
        {
            new ColorSpec("Black", "black", 0f, new Color(0.068f, 0.070f, 0.075f, 1f), 0.18f),
            new ColorSpec("Tan",   "tan",   0f, new Color(0.710f, 0.580f, 0.430f, 1f), 0.15f),
        };

        private static readonly PartTypeSpec[] PartTypes =
        {
            new PartTypeSpec("BMX_Frame_Fixie_Track",  "BMX_Frame_Fixie_Track.fbx",  "fixie_frame",   512, 256, 256, meshOnChild: true,  isTire: false, FrameColors),
            new PartTypeSpec("BMX_Forks_Fixie_Aero",   "BMX_Forks_Fixie_Aero.fbx",   "fixie_fork",    256, 128, 128, meshOnChild: false, isTire: false, FrameColors),
            new PartTypeSpec("BMX_Stem_Fixie_Track",   "BMX_Stem_Fixie_Track.fbx",   "fixie_stem",    256, 128, 128, meshOnChild: false, isTire: false, StemBarColors),
            new PartTypeSpec("BMX_Bars_Fixie_Riser",   "BMX_Bars_Fixie_Riser.fbx",   "fixie_bars",    256, 128, 128, meshOnChild: false, isTire: false, StemBarColors),
            new PartTypeSpec("BMX_Rim_Fixie_Aero",     "BMX_Rim_Fixie_Aero.fbx",     "fixie_rim",     512, 256, 256, meshOnChild: false, isTire: false, RimColors),
            new PartTypeSpec("BMX_Spokes_Fixie_Aero",  "BMX_Spokes_Fixie_Aero.fbx",  "fixie_spokes",  128, 128, 128, meshOnChild: false, isTire: false, SpokeColors),
            new PartTypeSpec("BMX_Nipples_Fixie_Aero", "BMX_Nipples_Fixie_Aero.fbx", "fixie_nipples",  64,  64,  64, meshOnChild: false, isTire: false, NippleColors),
            new PartTypeSpec("BMX_Tire_Fixie_Slick",   "BMX_Tire_Fixie_Slick.fbx",   "fixie_tire",    256, 512, 512, meshOnChild: false, isTire: true,  TireColors),
        };

        [MenuItem("Tools/Luuke42/Build Fixie Parts Pack")]
        public static void BuildAndExportAll()
        {
            var report = new StringBuilder();
            report.AppendLine("=== Clean Decal-Free 700c / 28\" Fixie Track Parts Pack Build Report (24 Items) ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");
            Debug.Log("[FixiePackBuilder] === Starting 24-Item 700c Fixie Parts Pack Build ===");

            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");

            foreach (var d in new[] { FbxDir, TexDir, MatDir, PrefabDir, IconDir })
                CleanAssetFolder(d);
            EnsureDir("Assets/Content");
            Directory.CreateDirectory(ExportRoot);
            Directory.CreateDirectory(Path.GetDirectoryName(ReportPath));

            // 1. Copy 8 base FBXs, PBR maps, 24 shop icons, and 1920x1080 3-bike cover
            CopyFileSet(Path.Combine(SourceRoot, "fbx"), FbxDir, "*.fbx");
            CopyFileSet(Path.Combine(SourceRoot, "icons"), IconDir, "*.png");
            CopyFileSet(Path.Combine(SourceRoot, "textures"), TexDir, "fixie_*.png");

            var coverSrc = Path.Combine(SourceRoot, "output", "FixiePartsPack_cover_1920x1080.png");
            if (!File.Exists(coverSrc))
                throw new FileNotFoundException($"Missing cover screenshot: {coverSrc}");
            File.Copy(coverSrc, Path.GetFullPath(CoverAssetPath), true);

            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            // 2. Configure TextureImporters strictly within SDK per-item budgets
            foreach (var pt in PartTypes)
            {
                if (pt.IsTire)
                {
                    ConfigureTexture($"{TexDir}/fixie_tire_slick_bm.png", isNormal: false, srgb: true, maxSize: 256, alphaTrans: false);
                    ConfigureTexture($"{TexDir}/fixie_tire_slick_nm.png", isNormal: true, srgb: false, maxSize: 512, alphaTrans: false);
                    ConfigureTexture($"{TexDir}/fixie_tire_slick_mm.png", isNormal: false, srgb: false, maxSize: 512, alphaTrans: false);
                    ConfigureTexture($"{TexDir}/fixie_tire_sidewall_mask.png", isNormal: false, srgb: false, maxSize: 256, alphaTrans: false);
                    ConfigureTexture($"{TexDir}/fixie_tire_empty_rgba.png", isNormal: false, srgb: true, maxSize: 32, alphaTrans: true);
                }
                else
                {
                    ConfigureTexture($"{TexDir}/{pt.TexPrefix}_nrm.png", isNormal: true, srgb: false, maxSize: pt.NrmMaxSize, alphaTrans: false);
                    foreach (var c in pt.Colors)
                    {
                        ConfigureTexture($"{TexDir}/{pt.TexPrefix}_{c.Slug}_alb.png", isNormal: false, srgb: true, maxSize: pt.AlbMaxSize, alphaTrans: false);
                        ConfigureTexture($"{TexDir}/{pt.TexPrefix}_{c.Slug}_mask.png", isNormal: false, srgb: false, maxSize: pt.MaskMaxSize, alphaTrans: false);
                    }
                }

                foreach (var c in pt.Colors)
                {
                    var iconPath = $"{IconDir}/{pt.Prefix}_{c.Name}_Icon.png";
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

            // 3. Configure 8 base FBX ModelImporters & verify exact Unity bounds & vertex counts
            var meshes = new Dictionary<string, Mesh>(StringComparer.OrdinalIgnoreCase);
            foreach (var pt in PartTypes)
            {
                var fbxPath = $"{FbxDir}/{pt.BaseFbx}";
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
                if (srcGo == null)
                    throw new InvalidOperationException($"Failed to load FBX asset: {fbxPath}");
                var srcMf = srcGo.GetComponentInChildren<MeshFilter>(true);
                if (srcMf == null || srcMf.sharedMesh == null)
                    throw new InvalidOperationException($"No MeshFilter/sharedMesh inside {fbxPath}");

                var mesh = srcMf.sharedMesh;
                var b = mesh.bounds;
                string boundsLine = $"  {pt.Prefix,-24}: verts={mesh.vertexCount,4} tris={mesh.triangles.Length / 3,4} bounds=min({b.min.x:F4},{b.min.y:F4},{b.min.z:F4}) max({b.max.x:F4},{b.max.y:F4},{b.max.z:F4})";
                Debug.Log("[FixiePackBuilder]" + boundsLine);
                report.AppendLine(boundsLine);
                meshes[pt.Prefix] = mesh;
            }

            // 4. Create 24 Materials (MG_Vehicle + MG_Tire) & 24 validated Prefabs
            var vehicleTemplate = AssetDatabase.LoadAssetAtPath<Material>(VehicleTemplatePath);
            var vehicleShader = Shader.Find("MGShaders/HDRP/Lit/MG_Vehicle");
            if (vehicleTemplate == null && vehicleShader == null)
                throw new InvalidOperationException("Neither MG_Vehicle_Template.mat nor shader MGShaders/HDRP/Lit/MG_Vehicle found!");

            var tireTemplate = AssetDatabase.LoadAssetAtPath<Material>(TireTemplatePath);
            var tireShader = Shader.Find("MGShaders/HDRP/Lit/MG_Tire");
            if (tireTemplate == null && tireShader == null)
                throw new InvalidOperationException("Neither MG_Tire_Template.mat nor shader MGShaders/HDRP/Lit/MG_Tire found!");

            var prefabs = new List<GameObject>();
            var icons = new List<Texture2D>();
            var prefabPathsByKey = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);

            foreach (var pt in PartTypes)
            {
                foreach (var c in pt.Colors)
                {
                    string itemName = $"{pt.Prefix}_{c.Name}";
                    string matName = $"Fixie_{pt.TexPrefix}_{c.Slug}_Mat";
                    Material mat;
                    if (pt.IsTire)
                    {
                        mat = MakeTireMat(matName, tireTemplate, tireShader, c.SidewallColor, c.SidewallSmooth);
                    }
                    else
                    {
                        mat = MakeVehicleMat(
                            matName,
                            vehicleTemplate,
                            vehicleShader,
                            $"{TexDir}/{pt.TexPrefix}_{c.Slug}_alb.png",
                            $"{TexDir}/{pt.TexPrefix}_nrm.png",
                            $"{TexDir}/{pt.TexPrefix}_{c.Slug}_mask.png",
                            c.CoatStrength);
                    }

                    var root = new GameObject(itemName);
                    root.transform.localPosition = Vector3.zero;
                    root.transform.localRotation = Quaternion.identity;
                    root.transform.localScale = Vector3.one;

                    var mesh = meshes[pt.Prefix];
                    if (pt.MeshOnChild)
                    {
                        var meshChild = new GameObject("Mesh");
                        meshChild.transform.SetParent(root.transform, false);
                        meshChild.transform.localPosition = Vector3.zero;
                        meshChild.transform.localRotation = Quaternion.identity;
                        meshChild.transform.localScale = Vector3.one;
                        meshChild.AddComponent<MeshFilter>().sharedMesh = mesh;
                        meshChild.AddComponent<MeshRenderer>().sharedMaterials = new[] { mat };
                    }
                    else
                    {
                        root.AddComponent<MeshFilter>().sharedMesh = mesh;
                        root.AddComponent<MeshRenderer>().sharedMaterials = new[] { mat };
                    }

                    AddAnchorsForPart(pt.Prefix, root.transform);

                    var prefabPath = $"{PrefabDir}/{itemName}.prefab";
                    var saved = PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
                    UnityEngine.Object.DestroyImmediate(root);
                    prefabs.Add(saved);
                    prefabPathsByKey[$"{pt.TexPrefix}_{c.Slug}"] = prefabPath;

                    var iconTex = AssetDatabase.LoadAssetAtPath<Texture2D>($"{IconDir}/{itemName}_Icon.png");
                    if (iconTex != null) icons.Add(iconTex);
                }
            }
            AssetDatabase.SaveAssets();

            // 5. Create/update ContentPackDefinition
            var pack = AssetDatabase.LoadAssetAtPath<ContentPackDefinition>(PackAssetPath);
            if (pack == null)
            {
                pack = ScriptableObject.CreateInstance<ContentPackDefinition>();
                AssetDatabase.CreateAsset(pack, PackAssetPath);
            }
            pack.PackGroup = "FixieParts";
            pack.PublisingToGameName = "BMXS";
            pack.SetPublishTargetGame("BMXS");
            pack.summary = "Clean decal-free 700c / 28\" Fixie Track Pack: pursuit aero frame, bladed fork, 75mm CNC stem, 580mm bar, 45mm deep-V rims, 32H 3-cross spokes, nipples & 700x32c slick/tanwall tires (24 parts + icons).";
            pack.mainScreenshot = AssetDatabase.LoadAssetAtPath<Texture2D>(CoverAssetPath);
            pack._items = prefabs;
            pack._icons = icons;
            pack.BuildToCustomFolder = false;
            EditorUtility.SetDirty(pack);
            AssetDatabase.SaveAssets();

            // 6. Strict validation: 0 Errors, 0 Warnings!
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
                    Debug.LogError("[FixiePackValidator ERROR] " + iss.message);
                }
                else if (iss.severity == ContentPackValidator.Severity.Warning)
                {
                    warnCount++;
                    Debug.LogWarning("[FixiePackValidator WARNING] " + iss.message);
                }
                else
                {
                    Debug.Log("[FixiePackValidator INFO] " + iss.message);
                }
            }
            report.AppendLine($"Summary: Errors={errCount}, Warnings={warnCount}, Total={issues.Count}");
            if (errCount > 0 || warnCount > 0)
            {
                File.WriteAllText(ReportPath, report.ToString());
                throw new InvalidOperationException($"ContentPackValidator failed: Errors={errCount}, Warnings={warnCount}. See {ReportPath}");
            }
            Debug.Log("[FixiePackBuilder] ContentPackValidator PASSED with 0 Errors, 0 Warnings! (24 items)");

            // 7. Build Addressables pack BEFORE NewScene()
            var oldBuilt = Path.Combine(ExportRoot, "FixiePartsPack");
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
            Debug.Log("[FixiePackBuilder] " + installLine);
            report.AppendLine(installLine);

            // 9. Render HDRP complete 700c 3-bike studio preview + wheel/clearance closeup
            string hdrpShotPath = Path.Combine(ExportRoot, "hdrp_fixie_assembled.png");
            string hdrpCloseupPath = Path.Combine(ExportRoot, "hdrp_fixie_wheel_closeup.png");
            RenderHdrpTrioPreview(prefabPathsByKey, hdrpShotPath, hdrpCloseupPath);
            report.AppendLine($"HDRP Assembly Preview: {hdrpShotPath}");
            report.AppendLine($"HDRP Wheel Closeup: {hdrpCloseupPath}");

            File.WriteAllText(ReportPath, report.ToString());
            Debug.Log("[FixiePackBuilder] === 24-Item 700c Fixie Parts Pack Build & Install COMPLETE ===");
        }

        private static void AddAnchorsForPart(string prefix, Transform root)
        {
            if (prefix == "BMX_Frame_Fixie_Track")
            {
                AddChild(root, "Forks_Anchor", new Vector3(0f, -0.0620f, 0f), Quaternion.identity);
                AddChild(root, "Headset_Anchor", new Vector3(0f, 0.0780f, 0f), Quaternion.identity);
                AddChild(root, "BB_Anchor", new Vector3(0f, -0.3211f, -0.5618f), Quaternion.Euler(14.78f, 0f, 0f));
                AddChild(root, "SeatClamp_Anchor", new Vector3(0f, 0.2269f, -0.5618f), Quaternion.Euler(-3.82f, 0f, 0f));
                AddChild(root, "SeatPost_Anchor", new Vector3(0f, 0.2269f, -0.5618f), Quaternion.Euler(-3.82f, 0f, 0f));
                var rw = AddChild(root, "RearWheel_Anchor", new Vector3(0f, -0.1721f, -0.9308f), Quaternion.identity);
                AddChild(rw, "Rear_Left_Peg_Anchor", new Vector3(-0.0565f, 0.0004f, 0.0081f), Quaternion.LookRotation(Vector3.left, Vector3.up));
                AddChild(rw, "Rear_Right_Peg_Anchor", new Vector3(0.0570f, 0.0004f, 0.0081f), Quaternion.LookRotation(Vector3.right, Vector3.up));
                AddChild(rw, "Rear_Left_HubGuard_Anchor", new Vector3(-0.0517f, 0.0004f, 0.0081f), Quaternion.LookRotation(Vector3.left, Vector3.up));
                AddChild(rw, "Rear_Right_HubGuard_Anchor", new Vector3(0.0517f, 0.0004f, 0.0081f), Quaternion.LookRotation(Vector3.right, Vector3.up));
            }
            else if (prefix == "BMX_Forks_Fixie_Aero")
            {
                var fw = AddChild(root, "FrontWheel_Anchor", new Vector3(0f, -0.3760f, 0.0280f), Quaternion.LookRotation(Vector3.forward, Vector3.up));
                AddChild(fw, "Front_Left_Peg_Anchor", new Vector3(-0.0587f, 0f, 0f), Quaternion.LookRotation(Vector3.left, Vector3.up));
                AddChild(fw, "Front_Right_Peg_Anchor", new Vector3(0.0586f, 0f, 0f), Quaternion.LookRotation(Vector3.right, Vector3.up));
                AddChild(fw, "Front_Left_HubGuard_Anchor", new Vector3(-0.0528f, 0f, 0f), Quaternion.LookRotation(Vector3.left, Vector3.up));
                AddChild(fw, "Front_Right_HubGuard_Anchor", new Vector3(0.0530f, 0f, 0f), Quaternion.LookRotation(Vector3.right, Vector3.up));
            }
            else if (prefix == "BMX_Stem_Fixie_Track")
            {
                AddChild(root, "StemCap_Anchor", new Vector3(0f, 0.0360f, 0f), Quaternion.identity);
                AddChild(root, "Bars_Anchor", new Vector3(0f, 0.0220f, 0.0750f), Quaternion.identity);
                AddChild(root, "StemBolt_Anchor_1", new Vector3(-0.0135f, 0.0340f, 0.0880f), Quaternion.Euler(15f, 0f, 0f));
                AddChild(root, "StemBolt_Anchor_2", new Vector3(0.0135f, 0.0340f, 0.0880f), Quaternion.Euler(15f, 0f, 0f));
                AddChild(root, "StemBolt_Anchor_3", new Vector3(-0.0135f, 0.0100f, 0.0880f), Quaternion.Euler(20f, 0f, 0f));
                AddChild(root, "StemBolt_Anchor_4", new Vector3(0.0135f, 0.0100f, 0.0880f), Quaternion.Euler(20f, 0f, 0f));
                AddChild(root, "StemBolt_Anchor_5", new Vector3(0.0135f, 0.0100f, -0.0175f), Quaternion.Euler(90f, 0f, -90f));
                AddChild(root, "StemBolt_Anchor_6", new Vector3(-0.0135f, 0.0260f, -0.0175f), Quaternion.Euler(90f, 0f, 90f));
            }
            else if (prefix == "BMX_Bars_Fixie_Riser")
            {
                AddChild(root, "Left_Grip_Anchor", new Vector3(-0.290f, 0.058f, -0.022f), Quaternion.Euler(2.0f, -84.0f, 0f));
                AddChild(root, "Left_BarEnd_Anchor", new Vector3(-0.290f, 0.058f, -0.022f), Quaternion.Euler(2.0f, -84.0f, 0f));
                AddChild(root, "Right_Grip_Anchor", new Vector3(0.290f, 0.058f, -0.022f), Quaternion.Euler(2.0f, 84.0f, 0f));
                AddChild(root, "Right_BarEnd_Anchor", new Vector3(0.290f, 0.058f, -0.022f), Quaternion.Euler(2.0f, 84.0f, 0f));
            }
            else if (prefix == "BMX_Rim_Fixie_Aero")
            {
                AddChild(root, "Valve_Anchor", new Vector3(0f, -0.2630f, 0f), Quaternion.identity);
            }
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

        private static void RenderHdrpTrioPreview(Dictionary<string, string> prefabPaths, string outTrioPath, string outCloseupPath)
        {
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            var litShader = Shader.Find("HDRP/Lit");
            var hubBlackMat = litShader != null ? new Material(litShader) : null;
            var hubChromeMat = litShader != null ? new Material(litShader) : null;
            if (hubBlackMat != null)
            {
                hubBlackMat.SetColor("_BaseColor", new Color(0.08f, 0.084f, 0.095f, 1f));
                hubBlackMat.SetFloat("_Metallic", 0.90f);
                hubBlackMat.SetFloat("_Smoothness", 0.65f);
            }
            if (hubChromeMat != null)
            {
                hubChromeMat.SetColor("_BaseColor", new Color(0.84f, 0.86f, 0.89f, 1f));
                hubChromeMat.SetFloat("_Metallic", 0.98f);
                hubChromeMat.SetFloat("_Smoothness", 0.88f);
            }

            // Assemble 3 complete 700c Fixie bikes side-by-side:
            //   Left (-0.72):  White frame + White rims + Chrome spokes/nipples + Black slick tires
            //   Center (0.00): Black frame + Black rims + Black spokes/nipples + Tanwall slick tires (Hero!)
            //   Right (+0.72): Blue frame  + Chrome rims + Chrome spokes/nipples + Black slick tires
            var builds = new[]
            {
                (frame: "white", rim: "white",  spokes: "chrome", tire: "black", xOff: -0.72f, hubMat: hubChromeMat),
                (frame: "black", rim: "black",  spokes: "black",  tire: "tan",   xOff:  0.00f, hubMat: hubBlackMat),
                (frame: "blue",  rim: "chrome", spokes: "chrome", tire: "black", xOff:  0.72f, hubMat: hubChromeMat),
            };

            float floorY = -0.80f;
            Vector3 heroFrontWheelPos = Vector3.zero;
            foreach (var b in builds)
            {
                var frameGo = UnityEngine.Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths[$"fixie_frame_{b.frame}"]));
                frameGo.transform.position = new Vector3(b.xOff, 0f, 0f);
                frameGo.transform.rotation = Quaternion.Euler(-15.5f, 0f, 0f);

                var forksAnchor = frameGo.transform.Find("Forks_Anchor");
                var forksGo = UnityEngine.Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths[$"fixie_fork_{b.frame}"]), forksAnchor, false);
                forksGo.transform.localPosition = Vector3.zero;
                forksGo.transform.localRotation = Quaternion.identity;

                var stemGo = UnityEngine.Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths[$"fixie_stem_{b.frame}"]), frameGo.transform.Find("Headset_Anchor"), false);
                stemGo.transform.localPosition = new Vector3(0f, 0.015f, 0f);
                stemGo.transform.localRotation = Quaternion.identity;

                var barsGo = UnityEngine.Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths[$"fixie_bars_{b.frame}"]), stemGo.transform.Find("Bars_Anchor"), false);
                barsGo.transform.localPosition = Vector3.zero;
                barsGo.transform.localRotation = Quaternion.identity;

                var rwAnchor = frameGo.transform.Find("RearWheel_Anchor");
                var fwAnchor = forksGo.transform.Find("FrontWheel_Anchor");
                MountWheel(rwAnchor, prefabPaths, b.rim, b.spokes, b.tire, b.hubMat);
                MountWheel(fwAnchor, prefabPaths, b.rim, b.spokes, b.tire, b.hubMat);

                floorY = fwAnchor.position.y - 0.3390f;
                if (b.frame == "black")
                    heroFrontWheelPos = fwAnchor.position;
            }

            var floor = GameObject.CreatePrimitive(PrimitiveType.Plane);
            floor.name = "StudioFloor";
            floor.transform.position = new Vector3(0f, floorY, -0.45f);
            floor.transform.localScale = new Vector3(3.6f, 1f, 3.6f);
            if (litShader != null)
            {
                var floorMat = new Material(litShader);
                floorMat.SetColor("_BaseColor", new Color(0.15f, 0.16f, 0.18f, 1f));
                floorMat.SetFloat("_Smoothness", 0.24f);
                floor.GetComponent<MeshRenderer>().sharedMaterial = floorMat;
            }

            // Balanced bright physical HDRP studio lighting (EV100 9.6 -> crisp matte black tires + chrome highlights!)
            CreateDirectionalLight("KeyLight", Quaternion.Euler(35f, -145f, 0f), new Color(1.0f, 0.97f, 0.94f), 11000f, true);
            CreateDirectionalLight("FillLight", Quaternion.Euler(22f, 115f, 0f), new Color(0.84f, 0.90f, 1.0f), 4600f, false);
            CreateDirectionalLight("RimLight", Quaternion.Euler(18f, 25f, 0f), new Color(0.95f, 0.97f, 1.0f), 6200f, false);

            var volGo = new GameObject("StudioVolume");
            var vol = volGo.AddComponent<Volume>();
            vol.isGlobal = true;
            var profile = ScriptableObject.CreateInstance<VolumeProfile>();
            var exposure = profile.Add<Exposure>(true);
            exposure.mode.overrideState = true;
            exposure.mode.value = ExposureMode.Fixed;
            exposure.fixedExposure.overrideState = true;
            exposure.fixedExposure.value = 9.8f;
            var tone = profile.Add<Tonemapping>(true);
            tone.mode.overrideState = true;
            tone.mode.value = TonemappingMode.ACES;
            var bloom = profile.Add<Bloom>(true);
            bloom.intensity.overrideState = true;
            bloom.intensity.value = 0f;
            vol.sharedProfile = profile;

            RenderCameraShot(new Vector3(2.45f, floorY + 0.72f, 1.35f), new Vector3(0f, floorY + 0.42f, -0.42f), 34f, 1920, 1080, outTrioPath);
            RenderCameraShot(new Vector3(1.15f, heroFrontWheelPos.y + 0.16f, heroFrontWheelPos.z + 0.34f), new Vector3(0.0f, heroFrontWheelPos.y + 0.08f, heroFrontWheelPos.z - 0.14f), 36f, 1920, 1080, outCloseupPath);

            Debug.Log($"[FixiePackBuilder] Rendered HDRP trio -> {outTrioPath} & closeup -> {outCloseupPath}");
        }

        private static void MountWheel(Transform anchor, Dictionary<string, string> prefabPaths, string rimSlug, string spokeSlug, string tireSlug, Material hubMat)
        {
            foreach (var key in new[] { $"fixie_rim_{rimSlug}", $"fixie_spokes_{spokeSlug}", $"fixie_nipples_{spokeSlug}", $"fixie_tire_{tireSlug}" })
            {
                var go = UnityEngine.Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths[key]), anchor, false);
                go.transform.localPosition = Vector3.zero;
                go.transform.localRotation = Quaternion.identity;
            }
            // Temporary preview hub cylinder so spokes meet a real hub shell visually
            var hub = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            hub.transform.SetParent(anchor, false);
            hub.transform.localPosition = Vector3.zero;
            hub.transform.localRotation = Quaternion.Euler(0f, 0f, 90f);
            hub.transform.localScale = new Vector3(0.048f, 0.046f, 0.048f);
            if (hubMat != null) hub.GetComponent<MeshRenderer>().sharedMaterial = hubMat;
            var col = hub.GetComponent<Collider>();
            if (col != null) UnityEngine.Object.DestroyImmediate(col);
        }

        private static void RenderCameraShot(Vector3 pos, Vector3 lookAt, float fov, int w, int h, string outPngPath)
        {
            var camGo = new GameObject("PreviewCam");
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = fov;
            cam.nearClipPlane = 0.04f;
            cam.farClipPlane = 25f;
            camGo.transform.position = pos;
            camGo.transform.LookAt(lookAt, Vector3.up);
            var hdCam = camGo.AddComponent<HDAdditionalCameraData>();
            hdCam.clearColorMode = HDAdditionalCameraData.ClearColorMode.Color;
            hdCam.backgroundColorHDR = new Color(0.09f, 0.10f, 0.12f, 1f);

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
            UnityEngine.Object.DestroyImmediate(camGo);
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

        private static Material MakeVehicleMat(string name, Material templateMat, Shader fallbackShader, string albPath, string nrmPath, string maskPath, float coatStrength)
        {
            var path = $"{MatDir}/{name}.mat";
            if (AssetDatabase.LoadAssetAtPath<Material>(path) != null)
                AssetDatabase.DeleteAsset(path);

            var mat = templateMat != null ? new Material(templateMat) { name = name } : new Material(fallbackShader) { name = name };
            AssetDatabase.CreateAsset(mat, path);

            foreach (var unusedSlot in new[] { "_CoatMaskMap", "_DetailColorMap", "_DetailMap", "_EmissiveColorMap", "_StickerMap" })
            {
                if (mat.HasProperty(unusedSlot)) mat.SetTexture(unusedSlot, null);
            }

            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", Color.white);
            if (mat.HasProperty("_MetallicRemapMin")) mat.SetFloat("_MetallicRemapMin", 0f);
            if (mat.HasProperty("_MetallicRemapMax")) mat.SetFloat("_MetallicRemapMax", 1f);
            if (mat.HasProperty("_SmoothnessRemapMin")) mat.SetFloat("_SmoothnessRemapMin", 0f);
            if (mat.HasProperty("_SmoothnessRemapMax")) mat.SetFloat("_SmoothnessRemapMax", 1f);
            if (mat.HasProperty("_AORemapMin")) mat.SetFloat("_AORemapMin", 0f);
            if (mat.HasProperty("_AORemapMax")) mat.SetFloat("_AORemapMax", 1f);
            if (mat.HasProperty("_NormalStrength")) mat.SetFloat("_NormalStrength", 1f);
            if (mat.HasProperty("_DetailAlbedoScale")) mat.SetFloat("_DetailAlbedoScale", 0f);
            if (mat.HasProperty("_DetailNormalScale")) mat.SetFloat("_DetailNormalScale", 0f);
            if (mat.HasProperty("_DetailSmoothnessScale")) mat.SetFloat("_DetailSmoothnessScale", 0f);
            if (mat.HasProperty("_ClearCoatEnabled")) mat.SetFloat("_ClearCoatEnabled", 1f);
            if (mat.HasProperty("_CoatMaskStrength")) mat.SetFloat("_CoatMaskStrength", coatStrength);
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

        private static Material MakeTireMat(string name, Material templateMat, Shader fallbackShader, Color sidewallColor, float sidewallSmooth)
        {
            var path = $"{MatDir}/{name}.mat";
            if (AssetDatabase.LoadAssetAtPath<Material>(path) != null)
                AssetDatabase.DeleteAsset(path);

            var mat = templateMat != null ? new Material(templateMat) { name = name } : new Material(fallbackShader) { name = name };
            AssetDatabase.CreateAsset(mat, path);

            var tEmpty = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/fixie_tire_empty_rgba.png");
            if (tEmpty != null)
            {
                if (mat.HasProperty("_PatternOverlayMap")) mat.SetTexture("_PatternOverlayMap", tEmpty);
                if (mat.HasProperty("_EmissiveColorMap")) mat.SetTexture("_EmissiveColorMap", tEmpty);
                if (mat.HasProperty("_StickerMap")) mat.SetTexture("_StickerMap", tEmpty);
            }
            if (mat.HasProperty("_PatternOverlayColor")) mat.SetColor("_PatternOverlayColor", new Color(0f, 0f, 0f, 0f));

            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", new Color(0.85f, 0.85f, 0.88f, 1f));
            if (mat.HasProperty("_WhiteBoost")) mat.SetFloat("_WhiteBoost", 0.0f);
            if (mat.HasProperty("_SidewallColor")) mat.SetColor("_SidewallColor", sidewallColor);
            if (mat.HasProperty("_SidewallMaskBlend")) mat.SetFloat("_SidewallMaskBlend", 1.0f);
            if (mat.HasProperty("_SidewallMetallic")) mat.SetFloat("_SidewallMetallic", 0.0f);
            if (mat.HasProperty("_SidewallSmoothness")) mat.SetFloat("_SidewallSmoothness", sidewallSmooth);
            if (mat.HasProperty("_TreadWear")) mat.SetFloat("_TreadWear", 0.0f);
            if (mat.HasProperty("_TreadTiling")) mat.SetFloat("_TreadTiling", 1.0f);
            if (mat.HasProperty("_AOBaseMapBlendMultiplier")) mat.SetFloat("_AOBaseMapBlendMultiplier", 0.65f);
            if (mat.HasProperty("_AOBaseMapBlendContrast")) mat.SetFloat("_AOBaseMapBlendContrast", 1.0f);
            if (mat.HasProperty("_MudBuildup")) mat.SetFloat("_MudBuildup", 0.0f);
            if (mat.HasProperty("_StickerBlend")) mat.SetFloat("_StickerBlend", 0.0f);
            if (mat.HasProperty("_TransmissionEnable")) mat.SetFloat("_TransmissionEnable", 0.0f);
            if (mat.HasProperty("_EmissiveIntensity")) mat.SetFloat("_EmissiveIntensity", 0.0f);
            if (mat.HasProperty("_NormalStrength")) mat.SetFloat("_NormalStrength", 1.25f);
            if (mat.HasProperty("_UseTessellation")) mat.SetFloat("_UseTessellation", 0.0f);
            if (mat.HasProperty("_TessellationHeight")) mat.SetFloat("_TessellationHeight", 0.0f);
            if (mat.HasProperty("_TessellationMaxDisplacement")) mat.SetFloat("_TessellationMaxDisplacement", 0.0f);

            // CRITICAL: MG_Tire.shadergraph reads _BaseMap (defaults to white!) — always bind explicitly!
            var tBm = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/fixie_tire_slick_bm.png");
            if (tBm != null)
            {
                if (mat.HasProperty("_BaseMap")) mat.SetTexture("_BaseMap", tBm);
                if (mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", tBm);
                if (mat.HasProperty("_MainTex")) mat.SetTexture("_MainTex", tBm);
            }
            var tNm = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/fixie_tire_slick_nm.png");
            if (tNm != null && mat.HasProperty("_NormalMap")) { mat.SetTexture("_NormalMap", tNm); mat.EnableKeyword("_NORMALMAP"); }
            var tMm = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/fixie_tire_slick_mm.png");
            if (tMm != null && mat.HasProperty("_MaskMap")) { mat.SetTexture("_MaskMap", tMm); mat.EnableKeyword("_MASKMAP"); }
            var tSw = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/fixie_tire_sidewall_mask.png");
            if (tSw != null && mat.HasProperty("_SidewallMaskMap")) mat.SetTexture("_SidewallMaskMap", tSw);

            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static void ConfigureTexture(string assetPath, bool isNormal, bool srgb, int maxSize, bool alphaTrans)
        {
            var imp = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (imp == null) return;
            imp.textureType = isNormal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            imp.sRGBTexture = !isNormal && srgb;
            imp.alphaIsTransparency = alphaTrans;
            imp.maxTextureSize = maxSize;
            imp.filterMode = FilterMode.Trilinear;
            imp.anisoLevel = 16;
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
