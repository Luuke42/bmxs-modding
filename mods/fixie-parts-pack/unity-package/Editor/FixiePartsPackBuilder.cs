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
    /// installs to BMX Streets\BMX Streets_Data\StreamingAssets\Addressables\Customization\Local Custom\FixiePartsPack\, and renders an HDRP 3-colorway
    /// verification preview for the clean decal-free Fixie Track Parts Pack (12 items + 12 icons):
    ///   - BMX_Frame_Fixie_Track_{Black,White,Blue}  (mesh on child "Mesh")
    ///   - BMX_Forks_Fixie_Aero_{Black,White,Blue}   (mesh on root GO, 256px <= 0.5 MB)
    ///   - BMX_Stem_Fixie_Track_{Black,White,Blue}   (mesh on root GO)
    ///   - BMX_Bars_Fixie_Riser_{Black,White,Blue}   (mesh on root GO)
    /// ZERO decals, ZERO stripes, ZERO logos — solid anodized/painted finishes with raw silver hardware.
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
            public float CoatScale;

            public PartTypeSpec(string prefix, string baseFbx, string texPrefix, int albMax, int nrmMax, int maskMax, bool meshOnChild, float coatScale)
            {
                Prefix = prefix;
                BaseFbx = baseFbx;
                TexPrefix = texPrefix;
                AlbMaxSize = albMax;
                NrmMaxSize = nrmMax;
                MaskMaxSize = maskMax;
                MeshOnChild = meshOnChild;
                CoatScale = coatScale;
            }
        }

        private sealed class ColorSpec
        {
            public string Name;
            public string Slug;
            public float CoatStrength;

            public ColorSpec(string name, string slug, float coatStrength)
            {
                Name = name;
                Slug = slug;
                CoatStrength = coatStrength;
            }
        }

        private static readonly PartTypeSpec[] PartTypes =
        {
            new PartTypeSpec("BMX_Frame_Fixie_Track", "BMX_Frame_Fixie_Track.fbx", "fixie_frame", 512, 256, 256, meshOnChild: true,  coatScale: 1.0f),
            new PartTypeSpec("BMX_Forks_Fixie_Aero",  "BMX_Forks_Fixie_Aero.fbx",  "fixie_fork",  256, 128, 128, meshOnChild: false, coatScale: 1.0f),
            new PartTypeSpec("BMX_Stem_Fixie_Track",  "BMX_Stem_Fixie_Track.fbx",  "fixie_stem",  256, 128, 128, meshOnChild: false, coatScale: 0.55f),
            new PartTypeSpec("BMX_Bars_Fixie_Riser",  "BMX_Bars_Fixie_Riser.fbx",  "fixie_bars",  256, 128, 128, meshOnChild: false, coatScale: 0.55f),
        };

        private static readonly ColorSpec[] Colors =
        {
            new ColorSpec("Black", "black", 0.72f),
            new ColorSpec("White", "white", 0.82f),
            new ColorSpec("Blue",  "blue",  0.80f),
        };

        [MenuItem("Tools/Luuke42/Build Fixie Parts Pack")]
        public static void BuildAndExportAll()
        {
            var report = new StringBuilder();
            report.AppendLine("=== Clean Decal-Free Fixie Track Parts Pack Build Report (Black / White / Blue) ===");
            report.AppendLine($"Timestamp: {DateTime.Now:yyyy-MM-dd HH:mm:ss}");
            Debug.Log("[FixiePackBuilder] === Starting 12-Item Decal-Free Fixie Parts Pack Build ===");

            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");

            // Wipe stale Assets/FixiePartsPack files (e.g., old Luuke42 decal versions) cleanly
            foreach (var d in new[] { FbxDir, TexDir, MatDir, PrefabDir, IconDir })
                CleanAssetFolder(d);
            EnsureDir("Assets/Content");
            Directory.CreateDirectory(ExportRoot);
            Directory.CreateDirectory(Path.GetDirectoryName(ReportPath));

            // 1. Copy 4 base FBXs, PBR maps, 12 shop icons, and 1920x1080 3-colorway cover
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
                ConfigureTexture($"{TexDir}/{pt.TexPrefix}_nrm.png", isNormal: true, srgb: false, maxSize: pt.NrmMaxSize);
                foreach (var c in Colors)
                {
                    ConfigureTexture($"{TexDir}/{pt.TexPrefix}_{c.Slug}_alb.png", isNormal: false, srgb: true, maxSize: pt.AlbMaxSize);
                    ConfigureTexture($"{TexDir}/{pt.TexPrefix}_{c.Slug}_mask.png", isNormal: false, srgb: false, maxSize: pt.MaskMaxSize);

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

            // 3. Configure 4 base FBX ModelImporters & verify exact Unity Z bounds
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
                string boundsLine = $"  {pt.Prefix}: verts={mesh.vertexCount} tris={mesh.triangles.Length / 3} bounds=min({b.min.x:F4},{b.min.y:F4},{b.min.z:F4}) max({b.max.x:F4},{b.max.y:F4},{b.max.z:F4})";
                Debug.Log("[FixiePackBuilder]" + boundsLine);
                report.AppendLine(boundsLine);
                meshes[pt.Prefix] = mesh;
            }

            // 4. Create 12 MG_Vehicle materials & 12 validated Prefabs
            var templateMat = AssetDatabase.LoadAssetAtPath<Material>(VehicleTemplatePath);
            var vehicleShader = Shader.Find("MGShaders/HDRP/Lit/MG_Vehicle");
            if (templateMat == null && vehicleShader == null)
                throw new InvalidOperationException("Neither MG_Vehicle_Template.mat nor shader MGShaders/HDRP/Lit/MG_Vehicle found!");

            var prefabs = new List<GameObject>();
            var icons = new List<Texture2D>();
            var prefabPathsByKey = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);

            foreach (var c in Colors)
            {
                foreach (var pt in PartTypes)
                {
                    string itemName = $"{pt.Prefix}_{c.Name}";
                    string matName = $"Fixie_{pt.TexPrefix}_{c.Slug}_Mat";
                    var mat = MakeVehicleMat(
                        matName,
                        templateMat,
                        vehicleShader,
                        $"{TexDir}/{pt.TexPrefix}_{c.Slug}_alb.png",
                        $"{TexDir}/{pt.TexPrefix}_nrm.png",
                        $"{TexDir}/{pt.TexPrefix}_{c.Slug}_mask.png",
                        c.CoatStrength * pt.CoatScale);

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

            // 5. Create/update ContentPackDefinition ready for 1-click Publish to BMXS Mod.io
            var pack = AssetDatabase.LoadAssetAtPath<ContentPackDefinition>(PackAssetPath);
            if (pack == null)
            {
                pack = ScriptableObject.CreateInstance<ContentPackDefinition>();
                AssetDatabase.CreateAsset(pack, PackAssetPath);
            }
            pack.PackGroup = "FixieParts";
            pack.PublisingToGameName = "BMXS";
            pack.SetPublishTargetGame("BMXS");
            pack.summary = "Clean decal-free Fixie Track Parts Pack: pursuit aero frame, bladed carbon fork, 75mm CNC stem, and 580mm tapered low-rise bar in Black, White, and Dark Blue (12 parts + icons).";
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
                string line = $"  [{iss.severity}] {iss.message}";
                report.AppendLine(line);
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
            Debug.Log("[FixiePackBuilder] ContentPackValidator PASSED with 0 Errors, 0 Warnings! (12 items)");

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

            // 9. Render HDRP 3-colorway assembly verification preview
            string hdrpShotPath = Path.Combine(ExportRoot, "hdrp_fixie_assembled.png");
            RenderHdrpTrioPreview(prefabPathsByKey, hdrpShotPath);
            report.AppendLine($"HDRP Assembly Preview: {hdrpShotPath}");

            File.WriteAllText(ReportPath, report.ToString());
            Debug.Log("[FixiePackBuilder] === 12-Item Fixie Parts Pack Build & Install COMPLETE ===");
        }

        private static void AddAnchorsForPart(string prefix, Transform root)
        {
            if (prefix == "BMX_Frame_Fixie_Track")
            {
                AddChild(root, "Forks_Anchor", new Vector3(0f, -0.0573f, 0f), Quaternion.identity);
                AddChild(root, "Headset_Anchor", new Vector3(0f, 0.0820f, 0f), Quaternion.identity);
                AddChild(root, "BB_Anchor", new Vector3(0f, -0.1769f, -0.4947f), Quaternion.Euler(14.78f, 0f, 0f));
                AddChild(root, "SeatClamp_Anchor", new Vector3(0f, 0.1780f, -0.5175f), Quaternion.Euler(-3.82f, 0f, 0f));
                AddChild(root, "SeatPost_Anchor", new Vector3(0f, 0.1780f, -0.5175f), Quaternion.Euler(-3.82f, 0f, 0f));
                var rw = AddChild(root, "RearWheel_Anchor", new Vector3(0f, -0.1361f, -0.8469f), Quaternion.identity);
                AddChild(rw, "Rear_Left_Peg_Anchor", new Vector3(-0.0565f, 0.0004f, 0.0081f), Quaternion.LookRotation(Vector3.left, Vector3.up));
                AddChild(rw, "Rear_Right_Peg_Anchor", new Vector3(0.0570f, 0.0004f, 0.0081f), Quaternion.LookRotation(Vector3.right, Vector3.up));
                AddChild(rw, "Rear_Left_HubGuard_Anchor", new Vector3(-0.0517f, 0.0004f, 0.0081f), Quaternion.LookRotation(Vector3.left, Vector3.up));
                AddChild(rw, "Rear_Right_HubGuard_Anchor", new Vector3(0.0517f, 0.0004f, 0.0081f), Quaternion.LookRotation(Vector3.right, Vector3.up));
            }
            else if (prefix == "BMX_Forks_Fixie_Aero")
            {
                var fw = AddChild(root, "FrontWheel_Anchor", new Vector3(0f, -0.3166f, 0.0140f), Quaternion.LookRotation(Vector3.forward, Vector3.up));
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

        private static void RenderHdrpTrioPreview(Dictionary<string, string> prefabPaths, string outPngPath)
        {
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            var floor = GameObject.CreatePrimitive(PrimitiveType.Plane);
            floor.name = "StudioFloor";
            floor.transform.position = new Vector3(0f, -0.48f, -0.35f);
            floor.transform.localScale = new Vector3(3.2f, 1f, 3.2f);
            var litShader = Shader.Find("HDRP/Lit");
            if (litShader != null)
            {
                var floorMat = new Material(litShader);
                floorMat.SetColor("_BaseColor", new Color(0.14f, 0.15f, 0.17f, 1f));
                floorMat.SetFloat("_Smoothness", 0.22f);
                var mr = floor.GetComponent<MeshRenderer>();
                if (mr != null) mr.sharedMaterial = floorMat;
            }

            // Assemble White (left), Black (center), and Dark Blue (right) side-by-side
            var placements = new[]
            {
                ("white", -0.58f),
                ("black",  0.00f),
                ("blue",   0.58f),
            };
            foreach (var (slug, xOff) in placements)
            {
                var pfFrame = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths[$"fixie_frame_{slug}"]);
                var pfForks = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths[$"fixie_fork_{slug}"]);
                var pfStem = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths[$"fixie_stem_{slug}"]);
                var pfBars = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPaths[$"fixie_bars_{slug}"]);

                var frameGo = UnityEngine.Object.Instantiate(pfFrame);
                frameGo.transform.position = new Vector3(xOff, 0f, 0f);
                frameGo.transform.rotation = Quaternion.Euler(-15.44f, 0f, 0f);

                var forksGo = UnityEngine.Object.Instantiate(pfForks, frameGo.transform.Find("Forks_Anchor"), false);
                forksGo.transform.localPosition = Vector3.zero;
                forksGo.transform.localRotation = Quaternion.identity;

                var stemGo = UnityEngine.Object.Instantiate(pfStem, frameGo.transform.Find("Headset_Anchor"), false);
                stemGo.transform.localPosition = new Vector3(0f, 0.015f, 0f);
                stemGo.transform.localRotation = Quaternion.identity;

                var barsGo = UnityEngine.Object.Instantiate(pfBars, stemGo.transform.Find("Bars_Anchor"), false);
                barsGo.transform.localPosition = Vector3.zero;
                barsGo.transform.localRotation = Quaternion.identity;
            }

            // Balanced physical HDRP studio lighting (EV100 10.6 -> crisp readability across Black, White & Dark Blue!)
            CreateDirectionalLight("KeyLight", Quaternion.Euler(35f, -145f, 0f), new Color(1.0f, 0.97f, 0.94f), 12000f, true);
            CreateDirectionalLight("FillLight", Quaternion.Euler(22f, 115f, 0f), new Color(0.80f, 0.88f, 1.0f), 4200f, false);
            CreateDirectionalLight("RimLight", Quaternion.Euler(20f, 25f, 0f), new Color(0.95f, 0.97f, 1.0f), 6500f, false);

            var volGo = new GameObject("StudioVolume");
            var vol = volGo.AddComponent<Volume>();
            vol.isGlobal = true;
            var profile = ScriptableObject.CreateInstance<VolumeProfile>();
            var exposure = profile.Add<Exposure>(true);
            exposure.mode.overrideState = true;
            exposure.mode.value = ExposureMode.Fixed;
            exposure.fixedExposure.overrideState = true;
            exposure.fixedExposure.value = 10.6f;
            var tone = profile.Add<Tonemapping>(true);
            tone.mode.overrideState = true;
            tone.mode.value = TonemappingMode.ACES;
            var bloom = profile.Add<Bloom>(true);
            bloom.intensity.overrideState = true;
            bloom.intensity.value = 0f;
            vol.sharedProfile = profile;

            var camGo = new GameObject("PreviewCam");
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = 35f;
            cam.nearClipPlane = 0.05f;
            cam.farClipPlane = 20f;
            camGo.transform.position = new Vector3(1.95f, 0.36f, 1.05f);
            camGo.transform.LookAt(new Vector3(0f, -0.05f, -0.35f), Vector3.up);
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
            Debug.Log($"[FixiePackBuilder] Rendered HDRP 3-colorway assembly verification -> {outPngPath}");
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
