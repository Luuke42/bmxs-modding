#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using MashBoxSDK.Cloth;
using MashBoxSDK.Clothing;
using MashBoxSDK.ContentTools;
using MashBoxSDK.Culling;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace Luuke42.Flannel.Editor
{
    /// <summary>
    /// Stages, attaches genuine native MashBoxCloth + MashBoxClothProfile (with baked vertex-red
    /// flutter channel on independent mesh subassets and fitted ClothBoneCapsule body colliders),
    /// renders the mandatory HDRP visual + live MashBoxClothSession wind-billow gauntlet + 1920x1080
    /// cover + 8 transparent 256x256 RGBA shop icons, validates (ContentPackValidator: 0 Errors,
    /// 0 Warnings), builds Addressables bundles, verifies cloth serialization inside built bundles,
    /// and dual-installs the 8-item 'LuukeFlannelPack' BMX Streets customization pack:
    ///   Buttoned (Closed) Flannels:
    ///     1. Human_Shirt_Luuke_Flannel_Blue
    ///     2. Human_Shirt_Luuke_Flannel_Yellow
    ///     3. Human_Shirt_Luuke_Flannel_Red
    ///     4. Human_Shirt_Luuke_Flannel_Green
    ///   Open Flannels over Fitted Crew-Neck Undershirt (single merged 1-material mesh):
    ///     5. Human_Shirt_Luuke_FlannelOpen_Blue   (over crisp white tee)
    ///     6. Human_Shirt_Luuke_FlannelOpen_Yellow (over dark charcoal-grey tee)
    ///     7. Human_Shirt_Luuke_FlannelOpen_Red    (over dark charcoal-grey tee)
    ///     8. Human_Shirt_Luuke_FlannelOpen_Green  (over dark charcoal-grey tee)
    /// </summary>
    public static class LuukeFlannelPackBuilder
    {
        private const string PackName = "LuukeFlannelPack";
        private const string SdkHumanDir = "Packages/com.mg.mashbox.sdk/Runtime/Characters/Human";
        private const string SdkCullingDir = "Packages/com.mg.mashbox.sdk/ContentTools/AnimationStudio/Defaults/Culling";
        private const string ClothingTemplatePath = "Packages/com.mg.mashbox.sdk/Shaders/HDRP/Lit/Clothing/Resources/MG_Clothing_Template.mat";

        private const string SourceRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/luuke-flannel-shirts";
        private const string ExportRoot = SourceRoot + "/output";
        private const string SteamInstallDir = "C:/Program Files (x86)/Steam/steamapps/common/BMX Streets/BMX Streets_Data/StreamingAssets/Addressables/Customization/Local Custom/" + PackName;
        private const string DocsInstallDir = "C:/Users/roese/Documents/BMX Streets/Customization/" + PackName;

        private const string AssetRoot = "Assets/" + PackName;
        private const string FbxDir = AssetRoot + "/FBX";
        private const string TexDir = AssetRoot + "/Textures";
        private const string MatDir = AssetRoot + "/Materials";
        private const string ClothDir = AssetRoot + "/Cloth";
        private const string PrefabDir = AssetRoot + "/Prefabs";
        private const string IconDir = AssetRoot + "/Icons";
        private const string PackAssetPath = "Assets/Content/" + PackName + ".asset";

        private sealed class FlannelSpec
        {
            public string Name;
            public string MatName;
            public bool IsOpen;
            public string ColorKey;
            public string AlbFile;
            public string NrmFile;
            public string MaskFile;
            public ClothingClipType ClipType;

            public FlannelSpec(string name, string matName, bool isOpen, string colorKey, ClothingClipType clipType)
            {
                Name = name;
                MatName = matName;
                IsOpen = isOpen;
                ColorKey = colorKey;
                AlbFile = $"flannel_{colorKey}_alb.png";
                NrmFile = isOpen ? "flannel_open_nrm.png" : "flannel_closed_nrm.png";
                MaskFile = isOpen ? "flannel_open_mask.png" : "flannel_closed_mask.png";
                ClipType = clipType;
            }
        }

        private static readonly FlannelSpec[] Items =
        {
            new FlannelSpec("Human_Shirt_Luuke_Flannel_Blue",       "Luuke_Flannel_Blue_Mat",       false, "blue",   ClothingClipType.LongSleeve),
            new FlannelSpec("Human_Shirt_Luuke_Flannel_Yellow",     "Luuke_Flannel_Yellow_Mat",     false, "yellow", ClothingClipType.LongSleeve),
            new FlannelSpec("Human_Shirt_Luuke_Flannel_Red",        "Luuke_Flannel_Red_Mat",        false, "red",    ClothingClipType.LongSleeve),
            new FlannelSpec("Human_Shirt_Luuke_Flannel_Green",      "Luuke_Flannel_Green_Mat",      false, "green",  ClothingClipType.LongSleeve),
            new FlannelSpec("Human_Shirt_Luuke_FlannelOpen_Blue",   "Luuke_FlannelOpen_Blue_Mat",   true,  "blue",   ClothingClipType.OpenFlannel),
            new FlannelSpec("Human_Shirt_Luuke_FlannelOpen_Yellow", "Luuke_FlannelOpen_Yellow_Mat", true,  "yellow", ClothingClipType.OpenFlannel),
            new FlannelSpec("Human_Shirt_Luuke_FlannelOpen_Red",    "Luuke_FlannelOpen_Red_Mat",    true,  "red",    ClothingClipType.OpenFlannel),
            new FlannelSpec("Human_Shirt_Luuke_FlannelOpen_Green",  "Luuke_FlannelOpen_Green_Mat",  true,  "green",  ClothingClipType.OpenFlannel),
        };

        private sealed class ClothCutAssets
        {
            public string FbxPath;
            public GameObject SourceFbx;
            public MashBoxClothProfile Profile;
            public Mesh PaintedMesh;
            public int PinnedVerts;
            public int FreeVerts;
            public int FlutterVerts;
            public float MaxMotion;
            public float MaxFlutter;
        }

        [MenuItem("Tools/Luuke42/Build Luuke Flannel Shirts Pack (8 Items + Native Cloth)")]
        public static void BuildAndExportAll()
        {
            Debug.Log("[LuukeFlannelPackBuilder] === Starting AAA 8-Item LuukeFlannelPack Build (Native MashBoxCloth) ===");
            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");

            EnsureDir(FbxDir);
            EnsureDir(TexDir);
            EnsureDir(MatDir);
            EnsureDir(ClothDir);
            EnsureDir(PrefabDir);
            EnsureDir(IconDir);
            EnsureDir("Assets/Content");
            Directory.CreateDirectory(ExportRoot);
            Directory.CreateDirectory(Path.Combine(SourceRoot, "icons"));

            var keepFbx = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "FlannelClosed.fbx", "FlannelOpen.fbx" };
            var keepTex = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var keepMat = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var keepPrefabs = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var keepIcons = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var keepCloth = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
            {
                "FlannelClosed_ClothData.asset",
                "FlannelOpen_ClothData.asset",
            };

            foreach (var spec in Items)
            {
                keepTex.Add(spec.AlbFile);
                keepTex.Add(spec.NrmFile);
                keepTex.Add(spec.MaskFile);
                keepMat.Add(spec.MatName + ".mat");
                keepPrefabs.Add(spec.Name + ".prefab");
                keepIcons.Add(spec.Name + "_Icon.png");
            }

            CleanDirExcept(FbxDir, keepFbx);
            CleanDirExcept(TexDir, keepTex);
            CleanDirExcept(MatDir, keepMat);
            CleanDirExcept(ClothDir, keepCloth);
            CleanDirExcept(PrefabDir, keepPrefabs);
            CleanDirExcept(IconDir, keepIcons);

            // 1. Copy sculpted FBXs & woven flannel PBR maps from repo
            foreach (var fbxFn in keepFbx)
            {
                string src = Path.Combine(SourceRoot, "fbx", fbxFn);
                if (!File.Exists(src)) throw new FileNotFoundException($"Missing FBX: {src}");
                File.Copy(src, Path.Combine(Path.GetFullPath(FbxDir), fbxFn), true);
            }
            foreach (var texFn in keepTex)
            {
                string src = Path.Combine(SourceRoot, "textures", texFn);
                if (!File.Exists(src)) throw new FileNotFoundException($"Missing texture: {src}");
                File.Copy(src, Path.Combine(Path.GetFullPath(TexDir), texFn), true);
            }
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            // 2. Configure textures strictly for ContentPackValidator (compressed, mipmapped, non-readable)
            foreach (var texFn in keepTex)
            {
                string p = $"{TexDir}/{texFn}";
                if (texFn.EndsWith("_alb.png", StringComparison.OrdinalIgnoreCase))
                    ConfigureTexture(p, isNormal: false, isSrgb: true, maxSize: 1024);
                else if (texFn.EndsWith("_nrm.png", StringComparison.OrdinalIgnoreCase))
                    ConfigureTexture(p, isNormal: true, isSrgb: false, maxSize: 512);
                else if (texFn.EndsWith("_mask.png", StringComparison.OrdinalIgnoreCase))
                    ConfigureTexture(p, isNormal: false, isSrgb: false, maxSize: 256);
            }

            // 3. Configure FBX importers (Read/Write enabled for MashBoxCloth!)
            foreach (var fbxFn in keepFbx)
            {
                string fbxPath = $"{FbxDir}/{fbxFn}";
                var mi = AssetImporter.GetAtPath(fbxPath) as ModelImporter;
                if (mi == null) throw new InvalidOperationException($"Missing ModelImporter: {fbxPath}");
                mi.importAnimation = false;
                mi.animationType = ModelImporterAnimationType.Generic;
                mi.isReadable = true; // Required for MashBoxCloth CPU solver + subasset mesh bake!
                mi.materialImportMode = ModelImporterMaterialImportMode.None;
                mi.globalScale = 1f;
                mi.weldVertices = true;
                mi.meshCompression = ModelImporterMeshCompression.Off;
                mi.importNormals = ModelImporterNormals.Import;
                mi.importTangents = ModelImporterTangents.CalculateMikk;
                mi.SaveAndReimport();
            }

            // 4. Build shared MashBoxClothProfile + baked flutter Mesh subassets for both cuts
            var closedCloth = BuildClothCutAssets("FlannelClosed", isOpen: false);
            var openCloth = BuildClothCutAssets("FlannelOpen", isOpen: true);

            // 5. Create 8 MG_Clothing HDRP materials (double-sided enabled for billowing open lapels!)
            var templateMat = AssetDatabase.LoadAssetAtPath<Material>(ClothingTemplatePath);
            var clothingShader = Shader.Find("MGShaders/HDRP/Lit/MG_Clothing");
            if (templateMat == null && clothingShader == null)
                throw new InvalidOperationException("Neither MG_Clothing_Template.mat nor shader MGShaders/HDRP/Lit/MG_Clothing found!");

            var itemMats = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            foreach (var spec in Items)
                itemMats[spec.Name] = MakeFlannelMat(spec, templateMat, clothingShader);
            AssetDatabase.SaveAssets();

            // 6. Create all 8 prefabs with native MashBoxCloth + MashBoxClothProfile + ClothingClipSettings
            var prefabs = new List<GameObject>();
            var prefabMap = new Dictionary<string, GameObject>(StringComparer.OrdinalIgnoreCase);
            foreach (var spec in Items)
            {
                var cut = spec.IsOpen ? openCloth : closedCloth;
                var instance = (GameObject)PrefabUtility.InstantiatePrefab(cut.SourceFbx);
                instance.name = spec.Name;
                instance.transform.localPosition = Vector3.zero;
                instance.transform.localRotation = Quaternion.identity;
                instance.transform.localScale = Vector3.one;

                // Strip any Animator (ContentPackValidator forbids Animator on customization items)
                foreach (var anim in instance.GetComponentsInChildren<Animator>(true))
                    UnityEngine.Object.DestroyImmediate(anim);

                var smr = instance.GetComponentInChildren<SkinnedMeshRenderer>(true);
                if (smr == null)
                    throw new InvalidOperationException($"No SkinnedMeshRenderer inside {cut.FbxPath}");

                // Ensure strict identity localScale on SkinnedMeshRenderer GameObject
                smr.transform.localScale = Vector3.one;
                smr.sharedMesh = cut.PaintedMesh;
                smr.sharedMaterials = new[] { itemMats[spec.Name] };
                smr.updateWhenOffscreen = true;

                // Set shader flutter amplitude PropertyBlock (exact AnimationStudioCloth.Export.cs pattern!)
                var mpb = new MaterialPropertyBlock();
                smr.GetPropertyBlock(mpb);
                mpb.SetFloat("_MGFlutterAmplitude", cut.Profile.flutterAmplitude);
                smr.SetPropertyBlock(mpb);

                // Attach native MashBoxCloth component on garment renderer GameObject
                var cloth = smr.gameObject.GetComponent<MashBoxCloth>();
                if (cloth == null) cloth = smr.gameObject.AddComponent<MashBoxCloth>();
                cloth.garment = smr;
                cloth.profile = cut.Profile;
                cloth.collisionRoot = instance.transform;
                cloth.maximumDistance = 30f;

                // Attach official ClothingClipSettings on root
                var clip = instance.GetComponent<ClothingClipSettings>();
                if (clip == null) clip = instance.AddComponent<ClothingClipSettings>();
                clip.clipType = spec.ClipType;
                clip.disableFeatures = CharacterFeatureFlags.None;

                string prefabPath = $"{PrefabDir}/{spec.Name}.prefab";
                var saved = PrefabUtility.SaveAsPrefabAsset(instance, prefabPath);
                UnityEngine.Object.DestroyImmediate(instance);

                if (saved == null)
                    throw new InvalidOperationException($"Failed to save prefab: {prefabPath}");
                prefabs.Add(saved);
                prefabMap[spec.Name] = saved;
            }
            AssetDatabase.SaveAssets();

            // 7. Render Mandatory HDRP Visual + Live MashBoxClothSession Wind-Billow Gauntlet + Cover + 8 Icons
            RenderHdrpGauntletClothTestAndIcons(prefabMap, closedCloth, openCloth);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            var icons = new List<Texture2D>();
            foreach (var spec in Items)
            {
                string iconPath = $"{IconDir}/{spec.Name}_Icon.png";
                var imp = AssetImporter.GetAtPath(iconPath) as TextureImporter;
                if (imp != null)
                {
                    imp.textureType = TextureImporterType.Sprite;
                    imp.spriteImportMode = SpriteImportMode.Single;
                    imp.alphaIsTransparency = true;
                    imp.mipmapEnabled = false;
                    imp.maxTextureSize = 256;
                    imp.SaveAndReimport();
                }
                var iconTex = AssetDatabase.LoadAssetAtPath<Texture2D>(iconPath);
                if (iconTex != null) icons.Add(iconTex);
            }

            // 8. Create/Update ContentPackDefinition
            var pack = AssetDatabase.LoadAssetAtPath<ContentPackDefinition>(PackAssetPath);
            if (pack == null)
            {
                pack = ScriptableObject.CreateInstance<ContentPackDefinition>();
                AssetDatabase.CreateAsset(pack, PackAssetPath);
            }
            pack.PackGroup = PackName;
            pack.PublisingToGameName = "BMXS";
            pack.summary = "Checkered long-sleeve flannel shirts pack (8 items + icons) with native MashBoxCloth physics: buttoned & open-over-tee cuts across Blue, Yellow, Red & Green woven brushed twill plaids.";
            pack._items = prefabs;
            pack._icons = icons;
            pack.BuildToCustomFolder = false;
            EditorUtility.SetDirty(pack);
            AssetDatabase.SaveAssets();

            // 9. Validate strictly with ContentPackValidator (0 Errors, 0 Warnings required!)
            var rules = AssetDatabase.LoadAssetAtPath<ContentValidationRules>("Packages/com.mg.mashbox.sdk/ContentTools/ContentValidationRules.asset");
            var issues = ContentPackValidator.ValidatePack(pack, rules);
            int errCount = 0, warnCount = 0;
            foreach (var iss in issues)
            {
                if (iss.severity == ContentPackValidator.Severity.Error)
                {
                    errCount++;
                    Debug.LogError($"[LuukeFlannelValidator ERROR] {iss.message}");
                }
                else if (iss.severity == ContentPackValidator.Severity.Warning)
                {
                    warnCount++;
                    Debug.LogWarning($"[LuukeFlannelValidator WARN] {iss.message}");
                }
                else
                {
                    Debug.Log($"[LuukeFlannelValidator INFO] {iss.message}");
                }
            }

            LogPackTelemetry(prefabs, closedCloth, openCloth);

            if (errCount > 0 || warnCount > 0)
                throw new InvalidOperationException($"ContentPackValidator reported {errCount} error(s), {warnCount} warning(s). Aborting build.");
            Debug.Log($"[LuukeFlannelPackBuilder] ContentPackValidator PASSED with {errCount} Errors, {warnCount} Warnings!");

            // 10. Build Addressables Bundles
            var opts = new AddressablesPackBuilder.BuildOptions
            {
                disableOtherGroups = true,
                enableRemoteCatalog = true,
                writeManifestJson = true,
                setPlayerVersionOverride = true,
                forceLocalPaths = true,
                sessionRemoteBuildRootOverride = ExportRoot,
            };
            AddressablesPackBuilder.BuildPack(pack, opts);

            // 11. Verify MashBoxCloth + MashBoxClothProfile serialized cleanly inside built bundles!
            string builtFolder = Path.Combine(ExportRoot, PackName);
            if (!Directory.Exists(builtFolder))
                throw new DirectoryNotFoundException($"Expected Addressables build output missing: {builtFolder}");
            VerifyBuiltBundlesContainCloth(builtFolder);

            // 12. Dual-install byte-identically to BOTH Steam & Documents custom folders!
            foreach (var dstDir in new[] { SteamInstallDir, DocsInstallDir })
            {
                if (Directory.Exists(dstDir)) Directory.Delete(dstDir, true);
                CopyDirectoryRecursive(builtFolder, dstDir);
                Debug.Log($"[LuukeFlannelPackBuilder] Installed {PackName} -> {dstDir}");
            }

            Debug.Log("[LuukeFlannelPackBuilder] === BUILD, VALIDATION, CLOTH TEST & DUAL-INSTALL COMPLETE ===");
        }

        private static ClothCutAssets BuildClothCutAssets(string cutName, bool isOpen)
        {
            string fbxPath = $"{FbxDir}/{cutName}.fbx";
            string profilePath = $"{ClothDir}/{cutName}_ClothData.asset";

            var fbxGo = AssetDatabase.LoadAssetAtPath<GameObject>(fbxPath);
            if (fbxGo == null) throw new InvalidOperationException($"Failed to load FBX: {fbxPath}");

            var tempInst = (GameObject)PrefabUtility.InstantiatePrefab(fbxGo);
            tempInst.transform.position = Vector3.zero;
            tempInst.transform.rotation = Quaternion.identity;
            tempInst.transform.localScale = Vector3.one;

            try
            {
                var smr = tempInst.GetComponentInChildren<SkinnedMeshRenderer>(true);
                if (smr == null || smr.sharedMesh == null)
                    throw new InvalidOperationException($"No SkinnedMeshRenderer/mesh inside {fbxPath}");

                Mesh srcMesh = smr.sharedMesh;
                if (!srcMesh.isReadable)
                    throw new InvalidOperationException($"Mesh {srcMesh.name} in {fbxPath} is not readable!");

                // Delete any old cloth asset so subasset mesh is always freshly baked & clean
                if (AssetDatabase.LoadMainAssetAtPath(profilePath) != null)
                    AssetDatabase.DeleteAsset(profilePath);

                var profile = ScriptableObject.CreateInstance<MashBoxClothProfile>();
                profile.name = cutName + "_ClothData";
                profile.hideFlags = HideFlags.None;
                AssetDatabase.CreateAsset(profile, profilePath);

                // Create independent editable readable mesh subasset (exact AnimationStudioCloth.Export.cs pattern!)
                Mesh paintedMesh = UnityEngine.Object.Instantiate(srcMesh);
                paintedMesh.name = cutName + "_Mesh";
                paintedMesh.hideFlags = HideFlags.None;

                int vCount = paintedMesh.vertexCount;
                Color[] srcColors = srcMesh.colors;
                Vector3[] srcVerts = srcMesh.vertices;

                float maxMotion = isOpen ? 0.145f : 0.062f;
                profile.motion = new float[vCount];
                profile.flutter = new float[vCount];

                bool hasColors = srcColors != null && srcColors.Length == vCount;
                for (int i = 0; i < vCount; i++)
                {
                    if (hasColors)
                    {
                        float fl = Mathf.Clamp01(srcColors[i].r);
                        float mn = Mathf.Clamp01(srcColors[i].g);
                        float isFlannel = srcColors[i].b; // 0.0 on undershirt, 1.0 on flannel
                        if (isOpen && isFlannel < 0.25f)
                        {
                            profile.motion[i] = 0f;
                            profile.flutter[i] = 0f;
                        }
                        else
                        {
                            profile.motion[i] = mn * maxMotion;
                            profile.flutter[i] = fl;
                        }
                    }
                    else
                    {
                        // Safe geometric fallback if importer ever stripped colors
                        Vector3 wp = smr.transform.TransformPoint(srcVerts[i]);
                        float t = Mathf.Clamp01((1.14f - wp.y) / 0.34f);
                        profile.motion[i] = t * t * maxMotion;
                        profile.flutter[i] = t * t * (isOpen ? 0.70f : 0.45f);
                    }
                }

                // Synchronize UV/normal seam vertices so seams never tear apart during cloth simulation!
                int[] seams = MashBoxClothSeams.Build(paintedMesh);
                MashBoxClothSeams.Synchronize(profile.motion, seams);
                MashBoxClothSeams.Synchronize(profile.flutter, seams);

                // Tune native MashBoxCloth XPBD solver parameters for authentic brushed cotton flannel weight
                profile.bodyCollisions = true;
                profile.localBoneCollisions = false; // Check all 10 fitted torso/thigh/arm capsules so billowing lapels never clip!
                profile.backstop = !isOpen;          // On Closed single-layer torso, backstop guards chest/back; on Open, fitted twin torso+thigh capsules prevent clipping without restricting open lapel billow!
                profile.backstopDistance = 0.005f;
                profile.backstopRadius = 0.045f;
                profile.collisionFriction = 0.16f;
                profile.stretchCompliance = 0.000001f;
                profile.bendCompliance = isOpen ? 0.0028f : 0.0016f;
                profile.damping = isOpen ? 2.2f : 3.0f;
                profile.animationFollow = isOpen ? 0.36f : 0.58f;
                profile.animationInertia = isOpen ? 0.72f : 0.55f;
                profile.shapeRetention = isOpen ? 0.02f : 0.06f;
                profile.shapeDamping = 0.75f;
                profile.windResponse = isOpen ? 1.85f : 1.35f;
                profile.flutterAmplitude = isOpen ? 0.015f : 0.010f;
                profile.gravity = new Vector3(0f, -9.81f, 0f);
                profile.thickness = 0.009f;
                profile.ApplyFixedSettings();

                // Build 10 precision-fitted ClothBoneCapsule body colliders in exact skeleton bone-local space!
                profile.bodyCapsules = BuildFittedBodyCapsules(tempInst.transform, isOpen);

                // Bake vertex-red flutter channel onto independent mesh subasset & link sourceMesh
                profile.sourceMesh = paintedMesh;
                profile.ApplyFlutter(paintedMesh);
                AssetDatabase.AddObjectToAsset(paintedMesh, profile);
                EditorUtility.SetDirty(profile);
                AssetDatabase.SaveAssets();

                int pinned = 0, freeV = 0, flV = 0;
                float actualMaxM = 0f, actualMaxF = 0f;
                for (int i = 0; i < vCount; i++)
                {
                    if (profile.motion[i] <= 0.0001f) pinned++;
                    else freeV++;
                    if (profile.flutter[i] > 0.01f) flV++;
                    if (profile.motion[i] > actualMaxM) actualMaxM = profile.motion[i];
                    if (profile.flutter[i] > actualMaxF) actualMaxF = profile.flutter[i];
                }

                Debug.Log($"[LuukeFlannelPackBuilder] Cloth '{cutName}': verts={vCount}, pinned={pinned}, free={freeV}, flutterVerts={flV}, maxMotion={actualMaxM:F3}m, maxFlutter={actualMaxF:F2}, capsules={profile.bodyCapsules.Length}, hasSrcColors={hasColors}");
                if (freeV < 250 || pinned < 500)
                    throw new InvalidOperationException($"Cloth weight distribution invalid on {cutName}: pinned={pinned}, free={freeV}");

                return new ClothCutAssets
                {
                    FbxPath = fbxPath,
                    SourceFbx = fbxGo,
                    Profile = profile,
                    PaintedMesh = paintedMesh,
                    PinnedVerts = pinned,
                    FreeVerts = freeV,
                    FlutterVerts = flV,
                    MaxMotion = actualMaxM,
                    MaxFlutter = actualMaxF,
                };
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(tempInst);
            }
        }

        private static ClothBoneCapsule[] BuildFittedBodyCapsules(Transform root, bool isOpen)
        {
            Transform FindBone(string shortName)
            {
                foreach (var t in root.GetComponentsInChildren<Transform>(true))
                    if (t.name.Equals(shortName, StringComparison.OrdinalIgnoreCase) ||
                        t.name.EndsWith(":" + shortName, StringComparison.OrdinalIgnoreCase))
                        return t;
                return null;
            }

            var list = new List<ClothBoneCapsule>();
            void AddWorldCapsule(string boneA, Vector3 worldA, float radA, string boneB, Vector3 worldB, float radB)
            {
                var a = FindBone(boneA);
                var b = FindBone(boneB);
                if (!a || !b)
                {
                    Debug.LogWarning($"[LuukeFlannelPackBuilder] Missing collider bone: {boneA} / {boneB}");
                    return;
                }
                float scaleA = Mathf.Max(0.0001f, Mathf.Abs(a.lossyScale.x), Mathf.Abs(a.lossyScale.y), Mathf.Abs(a.lossyScale.z));
                float scaleB = Mathf.Max(0.0001f, Mathf.Abs(b.lossyScale.x), Mathf.Abs(b.lossyScale.y), Mathf.Abs(b.lossyScale.z));
                list.Add(new ClothBoneCapsule
                {
                    startBone = AnimationUtility.CalculateTransformPath(a, root),
                    endBone = AnimationUtility.CalculateTransformPath(b, root),
                    startOffset = a.InverseTransformPoint(worldA),
                    endOffset = b.InverseTransformPoint(worldB),
                    radius = radA / scaleA,
                    endRadius = radB / scaleB,
                });
            }

            // Extra clearance on Open flannel to keep open lapels outside the fitted undershirt too!
            float extra = isOpen ? 0.008f : 0.002f;

            // Twin elliptical-matched Left & Right Torso/Pelvis capsules (matches SM_Body_01 + Pants width +-0.165, depth +-0.118!)
            AddWorldCapsule("Hips", new Vector3( 0.056f, 0.855f, -0.004f), 0.116f + extra, "Spine2", new Vector3( 0.052f, 1.300f, -0.002f), 0.108f + extra);
            AddWorldCapsule("Hips", new Vector3(-0.056f, 0.855f, -0.004f), 0.116f + extra, "Spine2", new Vector3(-0.052f, 1.300f, -0.002f), 0.108f + extra);
            // Center pelvis/spine core
            AddWorldCapsule("Hips", new Vector3(0f, 0.880f, 0.002f), 0.120f + extra, "Spine1", new Vector3(0f, 1.180f, 0.004f), 0.114f + extra);
            // Upper chest to neck
            AddWorldCapsule("Spine2", new Vector3(0f, 1.310f, 0.002f), 0.106f + extra, "Neck", new Vector3(0f, 1.435f, 0.002f), 0.072f);

            // Upper thighs (keeps curved shirt-tail hem & open lapels cleanly outside pants/legs during BMX pedaling!)
            var lUp = FindBone("LeftUpLeg"); var lLow = FindBone("LeftLeg");
            if (lUp && lLow) AddWorldCapsule("LeftUpLeg", lUp.position, 0.098f + extra, "LeftLeg", Vector3.Lerp(lUp.position, lLow.position, 0.55f), 0.078f + extra);
            var rUp = FindBone("RightUpLeg"); var rLow = FindBone("RightLeg");
            if (rUp && rLow) AddWorldCapsule("RightUpLeg", rUp.position, 0.098f + extra, "RightLeg", Vector3.Lerp(rUp.position, rLow.position, 0.55f), 0.078f + extra);

            // Left & Right Arms (upper arm + forearm)
            var lArm = FindBone("LeftArm"); var lFore = FindBone("LeftForeArm"); var lHand = FindBone("LeftHand");
            if (lArm && lFore) AddWorldCapsule("LeftArm", lArm.position, 0.062f, "LeftForeArm", lFore.position, 0.050f);
            if (lFore && lHand) AddWorldCapsule("LeftForeArm", lFore.position, 0.048f, "LeftHand", lHand.position, 0.034f);

            var rArm = FindBone("RightArm"); var rFore = FindBone("RightForeArm"); var rHand = FindBone("RightHand");
            if (rArm && rFore) AddWorldCapsule("RightArm", rArm.position, 0.062f, "RightForeArm", rFore.position, 0.050f);
            if (rFore && rHand) AddWorldCapsule("RightForeArm", rFore.position, 0.048f, "RightHand", rHand.position, 0.034f);

            return list.ToArray();
        }

        private static Material MakeFlannelMat(FlannelSpec spec, Material templateMat, Shader fallbackShader)
        {
            string path = $"{MatDir}/{spec.MatName}.mat";
            if (AssetDatabase.LoadAssetAtPath<Material>(path) != null)
                AssetDatabase.DeleteAsset(path);

            var mat = templateMat != null
                ? new Material(templateMat) { name = spec.MatName }
                : new Material(fallbackShader) { name = spec.MatName };
            AssetDatabase.CreateAsset(mat, path);

            if (mat.HasProperty("_DetailMap")) mat.SetTexture("_DetailMap", null);
            if (mat.HasProperty("_StickerMap")) mat.SetTexture("_StickerMap", null);
            if (mat.HasProperty("_EmissiveColorMap")) mat.SetTexture("_EmissiveColorMap", null);

            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", Color.white);
            if (mat.HasProperty("_Color")) mat.SetColor("_Color", Color.white);
            if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", 0f);
            if (mat.HasProperty("_MetallicRemapMin")) mat.SetFloat("_MetallicRemapMin", 0f);
            if (mat.HasProperty("_MetallicRemapMax")) mat.SetFloat("_MetallicRemapMax", 0f);
            if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", 1f);
            if (mat.HasProperty("_SmoothnessRemapMin")) mat.SetFloat("_SmoothnessRemapMin", 0f);
            if (mat.HasProperty("_SmoothnessRemapMax")) mat.SetFloat("_SmoothnessRemapMax", 1f);
            if (mat.HasProperty("_NormalStrength")) mat.SetFloat("_NormalStrength", 1.0f);
            if (mat.HasProperty("_NormalScale")) mat.SetFloat("_NormalScale", 1.0f);
            if (mat.HasProperty("_DetailAlbedoScale")) mat.SetFloat("_DetailAlbedoScale", 0f);
            if (mat.HasProperty("_DetailNormalScale")) mat.SetFloat("_DetailNormalScale", 0f);
            if (mat.HasProperty("_DetailSmoothnessScale")) mat.SetFloat("_DetailSmoothnessScale", 0f);
            if (mat.HasProperty("_StickerBlend")) mat.SetFloat("_StickerBlend", 0f);
            if (mat.HasProperty("_StickerColor")) mat.SetColor("_StickerColor", new Color(1f, 1f, 1f, 0f));
            if (mat.HasProperty("_EmissiveIntensity")) mat.SetFloat("_EmissiveIntensity", 0f);
            if (mat.HasProperty("_EmissiveColor")) mat.SetColor("_EmissiveColor", Color.black);
            if (mat.HasProperty("_EmissiveColorLDR")) mat.SetColor("_EmissiveColorLDR", Color.black);
            if (mat.HasProperty("_TransmissionEnable")) mat.SetFloat("_TransmissionEnable", 0f);
            if (mat.HasProperty("_TransmissionMask")) mat.SetFloat("_TransmissionMask", 0f);
            if (mat.HasProperty("_SubsurfaceMask")) mat.SetFloat("_SubsurfaceMask", 0f);
            if (mat.HasProperty("_WhiteBoost")) mat.SetFloat("_WhiteBoost", 0f);

            // Preserve double-sided rendering with flipped backface normals (native MG_Clothing feature!)
            if (mat.HasProperty("_DoubleSidedEnable")) mat.SetFloat("_DoubleSidedEnable", 1f);
            if (mat.HasProperty("_DoubleSidedNormalMode")) mat.SetFloat("_DoubleSidedNormalMode", 1f);
            if (mat.HasProperty("_CullMode")) mat.SetFloat("_CullMode", 0f);
            if (mat.HasProperty("_CullModeForward")) mat.SetFloat("_CullModeForward", 0f);
            mat.EnableKeyword("_DOUBLESIDED_ON");

            var alb = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/{spec.AlbFile}");
            var nrm = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/{spec.NrmFile}");
            var msk = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/{spec.MaskFile}");
            if (alb != null)
            {
                if (mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", alb);
                if (mat.HasProperty("_MainTex")) mat.SetTexture("_MainTex", alb);
            }
            if (nrm != null && mat.HasProperty("_NormalMap"))
            {
                mat.SetTexture("_NormalMap", nrm);
                mat.EnableKeyword("_NORMALMAP");
                mat.EnableKeyword("_NORMALMAP_TANGENT_SPACE");
            }
            if (msk != null && mat.HasProperty("_MaskMap"))
            {
                mat.SetTexture("_MaskMap", msk);
                mat.EnableKeyword("_MASKMAP");
            }

            EditorUtility.SetDirty(mat);
            return mat;
        }

        // =========================================================================
        // MANDATORY HDRP VISUAL & LIVE CLOTH-PHYSICS VERIFICATION GAUNTLET
        // =========================================================================
        private static void RenderHdrpGauntletClothTestAndIcons(
            Dictionary<string, GameObject> prefabs,
            ClothCutAssets closedCloth,
            ClothCutAssets openCloth)
        {
            Scene previewScene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            SetupNeutralStudioLighting(previewScene);

            // Load official SDK character skeleton + body + bust + pants + shoes (exact runtime rig!)
            var skelAsset = AssetDatabase.LoadAssetAtPath<GameObject>($"{SdkHumanDir}/Skeleton.fbx");
            var bodyAsset = AssetDatabase.LoadAssetAtPath<GameObject>($"{SdkHumanDir}/SM_Body_01.fbx");
            var bustAsset = AssetDatabase.LoadAssetAtPath<GameObject>($"{SdkHumanDir}/Matt_Bust.fbx");
            var pantsAsset = AssetDatabase.LoadAssetAtPath<GameObject>($"{SdkHumanDir}/Human_Pants_Punch_WC.fbx");
            var shoesAsset = AssetDatabase.LoadAssetAtPath<GameObject>($"{SdkHumanDir}/Dak_Shoes.fbx");

            // Load clean neutral preview materials for SDK body/pants/shoes (if LuukeCharacter mats exist, reuse for crisp studio look, else neutral HDRP!)
            var bodyMat = AssetDatabase.LoadAssetAtPath<Material>("Assets/LuukeCharacter/Materials/Luuke_Body_Mat.mat") ?? MakeNeutralPreviewMat(new Color(0.80f, 0.64f, 0.53f));
            var bustMat = AssetDatabase.LoadAssetAtPath<Material>("Assets/LuukeCharacter/Materials/Luuke_Bust_Mat.mat") ?? MakeNeutralPreviewMat(new Color(0.80f, 0.64f, 0.53f));
            var pantsMat = AssetDatabase.LoadAssetAtPath<Material>("Assets/LuukeCharacter/Materials/Luuke_Pants_Mat.mat") ?? MakeNeutralPreviewMat(new Color(0.24f, 0.25f, 0.27f));
            var shoesMat = AssetDatabase.LoadAssetAtPath<Material>("Assets/LuukeCharacter/Materials/Luuke_Shoes_Mat.mat") ?? MakeNeutralPreviewMat(new Color(0.10f, 0.10f, 0.11f));

            var skelInst = (GameObject)PrefabUtility.InstantiatePrefab(skelAsset, previewScene);
            skelInst.name = "MasterSkeleton";
            skelInst.transform.position = Vector3.zero;
            skelInst.transform.rotation = Quaternion.identity;
            skelInst.transform.localScale = Vector3.one;
            // Hide helper Root_Node mesh inside Skeleton.fbx
            foreach (var r in skelInst.GetComponentsInChildren<Renderer>(true))
                r.enabled = false;

            var masterBones = new Dictionary<string, Transform>(StringComparer.OrdinalIgnoreCase);
            foreach (var t in skelInst.GetComponentsInChildren<Transform>(true))
            {
                if (!masterBones.ContainsKey(t.name))
                    masterBones[t.name] = t;
                string shortN = t.name.Substring(t.name.LastIndexOf(':') + 1);
                if (!masterBones.ContainsKey(shortN))
                    masterBones[shortN] = t;
            }

            // Record T-pose rest bone local rotations so we can test natural relaxed A-pose AND wind riding pose!
            var restRotations = new Dictionary<Transform, Quaternion>();
            foreach (var t in skelInst.GetComponentsInChildren<Transform>(true))
                restRotations[t] = t.localRotation;

            GameObject SpawnBound(GameObject asset, string name, Material overrideMat)
            {
                var inst = (GameObject)PrefabUtility.InstantiatePrefab(asset, previewScene);
                inst.name = name;
                inst.transform.position = Vector3.zero;
                inst.transform.rotation = Quaternion.identity;
                inst.transform.localScale = Vector3.one;
                RebindSkinnedMeshToSkeleton(inst, masterBones);
                var zeroFlutter = new MaterialPropertyBlock();
                zeroFlutter.SetFloat("_MGFlutterAmplitude", 0f);
                foreach (var r in inst.GetComponentsInChildren<Renderer>(true))
                {
                    if (overrideMat != null)
                        r.sharedMaterials = new[] { overrideMat };
                    // Ensure non-cloth preview body/bust/pants/shoes NEVER flutter during wind tests!
                    r.SetPropertyBlock(zeroFlutter);
                }
                return inst;
            }

            var bodyInst = SpawnBound(bodyAsset, "Preview_Body", bodyMat);
            var bustInst = SpawnBound(bustAsset, "Preview_Bust", bustMat);
            var pantsInst = SpawnBound(pantsAsset, "Preview_Pants", pantsMat);
            var shoesInst = SpawnBound(shoesAsset, "Preview_Shoes", shoesMat);

            // Spawn all 8 flannel shirt prefabs bound cleanly to the SAME master skeleton
            var shirtInstances = new Dictionary<string, GameObject>(StringComparer.OrdinalIgnoreCase);
            foreach (var spec in Items)
            {
                var inst = (GameObject)PrefabUtility.InstantiatePrefab(prefabs[spec.Name], previewScene);
                inst.name = spec.Name;
                inst.transform.position = Vector3.zero;
                inst.transform.rotation = Quaternion.identity;
                inst.transform.localScale = Vector3.one;
                RebindSkinnedMeshToSkeleton(inst, masterBones);
                inst.SetActive(false);
                shirtInstances[spec.Name] = inst;
            }

            // Configure official MashBox SDK ClothingCullingController (verifies exact runtime body culling!)
            var cullingCtrl = bodyInst.AddComponent<ClothingCullingController>();
            var reg = AssetDatabase.LoadAssetAtPath<ClothingCullingRegistry>($"{SdkCullingDir}/Default Clothing Culling.asset");
            var bodySmr = bodyInst.GetComponentInChildren<SkinnedMeshRenderer>(true);
            var bustSmr = bustInst.GetComponentInChildren<SkinnedMeshRenderer>(true);
            var targets = new[]
            {
                new ClothingCullingController.Target { renderer = bodySmr, region = CullingRegion.Body },
                new ClothingCullingController.Target { renderer = bustSmr, region = CullingRegion.Bust },
            };
            var cullGarments = new List<ClothingCullingController.Garment>();
            if (reg != null)
            {
                var lp = reg.Get((int)ClothingClipType.LongPants);
                if (lp != null) cullGarments.Add(new ClothingCullingController.Garment { owner = pantsInst, profile = lp });
                var sh = reg.Get((int)ClothingClipType.Shoes);
                if (sh != null) cullGarments.Add(new ClothingCullingController.Garment { owner = shoesInst, profile = sh });
                foreach (var spec in Items)
                {
                    var cp = reg.Get((int)spec.ClipType);
                    if (cp != null)
                        cullGarments.Add(new ClothingCullingController.Garment { owner = shirtInstances[spec.Name], profile = cp });
                }
            }
            cullingCtrl.Configure(targets, cullGarments.ToArray());

            // Natural relaxed BMX standing pose helper (arms comfortably lowered ~58 deg from T-pose so sleeves/cuffs/collar read naturally!)
            void ApplyRelaxedPose(bool ridingWindLean = false)
            {
                foreach (var kv in restRotations)
                    kv.Key.localRotation = kv.Value;

                void RotateBoneWorld(string name, Vector3 worldAxis, float deg)
                {
                    if (masterBones.TryGetValue(name, out var b))
                        b.rotation = Quaternion.AngleAxis(deg, worldAxis.normalized) * b.rotation;
                }

                if (!ridingWindLean)
                {
                    // Clean natural relaxed BMX standing A-pose (arms angled cleanly ~56 deg DOWNWARD at sides!)
                    RotateBoneWorld("mixamorig:LeftShoulder",  Vector3.forward,  6f);
                    RotateBoneWorld("mixamorig:RightShoulder", Vector3.forward, -6f);
                    RotateBoneWorld("mixamorig:LeftArm",       Vector3.forward,  54f);
                    RotateBoneWorld("mixamorig:RightArm",      Vector3.forward, -54f);
                    RotateBoneWorld("mixamorig:LeftForeArm",   Vector3.up,       10f);
                    RotateBoneWorld("mixamorig:RightForeArm",  Vector3.up,      -10f);
                }
                else
                {
                    // Dynamic BMX cruising lean (subtle forward torso lean + arms reaching naturally forward!)
                    RotateBoneWorld("mixamorig:Spine",         Vector3.right,   10f);
                    RotateBoneWorld("mixamorig:Spine1",        Vector3.right,    6f);
                    RotateBoneWorld("mixamorig:LeftArm",       Vector3.forward,  42f);
                    RotateBoneWorld("mixamorig:RightArm",      Vector3.forward, -42f);
                    RotateBoneWorld("mixamorig:LeftArm",       Vector3.up,       24f);
                    RotateBoneWorld("mixamorig:RightArm",      Vector3.up,      -24f);
                    RotateBoneWorld("mixamorig:LeftForeArm",   Vector3.up,       18f);
                    RotateBoneWorld("mixamorig:RightForeArm",  Vector3.up,      -18f);
                }
            }

            void ShowOnlyShirt(string shirtName)
            {
                foreach (var kv in shirtInstances)
                    kv.Value.SetActive(kv.Key.Equals(shirtName, StringComparison.OrdinalIgnoreCase));
                cullingCtrl.Refresh();
            }

            Color studioBg = new Color(0.22f, 0.24f, 0.27f, 1f);
            ApplyRelaxedPose(false);

            // =================================================================
            // GAUNTLET 1: Closed Flannel Lineup (4 colorways Front + Back)
            // =================================================================
            {
                string[] closedNames =
                {
                    "Human_Shirt_Luuke_Flannel_Blue",
                    "Human_Shirt_Luuke_Flannel_Yellow",
                    "Human_Shirt_Luuke_Flannel_Red",
                    "Human_Shirt_Luuke_Flannel_Green",
                };
                int pw = 480, ph = 560;
                var sheet = new Texture2D(pw * 4, ph * 2, TextureFormat.RGB24, false);
                for (int c = 0; c < 4; c++)
                {
                    ShowOnlyShirt(closedNames[c]);
                    var front = RenderCameraToTex(new Vector3(0.32f, 1.18f, 1.56f), new Vector3(0f, 1.13f, 0f), 36f, pw, ph, studioBg, false);
                    var back = RenderCameraToTex(new Vector3(-0.24f, 1.18f, -1.56f), new Vector3(0f, 1.13f, 0f), 36f, pw, ph, studioBg, false);
                    sheet.SetPixels(c * pw, ph, pw, ph, front.GetPixels()); // Top row: Front 3/4
                    sheet.SetPixels(c * pw, 0,  pw, ph, back.GetPixels());  // Bottom row: Back
                    UnityEngine.Object.DestroyImmediate(front);
                    UnityEngine.Object.DestroyImmediate(back);
                }
                sheet.Apply();
                string outPath = Path.Combine(ExportRoot, "hdrp_flannel_closed_lineup.png");
                File.WriteAllBytes(outPath, sheet.EncodeToPNG());
                UnityEngine.Object.DestroyImmediate(sheet);
                Debug.Log($"[LuukeFlannelPackBuilder] Rendered -> {outPath}");
            }

            // =================================================================
            // GAUNTLET 2: Open Flannel Lineup (4 colorways Front + 3/4 + Back)
            // =================================================================
            {
                string[] openNames =
                {
                    "Human_Shirt_Luuke_FlannelOpen_Blue",
                    "Human_Shirt_Luuke_FlannelOpen_Yellow",
                    "Human_Shirt_Luuke_FlannelOpen_Red",
                    "Human_Shirt_Luuke_FlannelOpen_Green",
                };
                int pw = 440, ph = 500;
                var sheet = new Texture2D(pw * 4, ph * 3, TextureFormat.RGB24, false);
                for (int c = 0; c < 4; c++)
                {
                    ShowOnlyShirt(openNames[c]);
                    var front = RenderCameraToTex(new Vector3(0.00f, 1.18f,  1.54f), new Vector3(0f, 1.13f, 0f), 36f, pw, ph, studioBg, false);
                    var hero  = RenderCameraToTex(new Vector3(0.76f, 1.19f,  1.34f), new Vector3(0f, 1.13f, 0f), 36f, pw, ph, studioBg, false);
                    var back  = RenderCameraToTex(new Vector3(-0.22f, 1.18f, -1.54f), new Vector3(0f, 1.13f, 0f), 36f, pw, ph, studioBg, false);
                    sheet.SetPixels(c * pw, ph * 2, pw, ph, front.GetPixels()); // Top: Front
                    sheet.SetPixels(c * pw, ph,     pw, ph, hero.GetPixels());  // Mid: 3/4
                    sheet.SetPixels(c * pw, 0,      pw, ph, back.GetPixels());  // Bot: Back
                    UnityEngine.Object.DestroyImmediate(front);
                    UnityEngine.Object.DestroyImmediate(hero);
                    UnityEngine.Object.DestroyImmediate(back);
                }
                sheet.Apply();
                string outPath = Path.Combine(ExportRoot, "hdrp_flannel_open_lineup.png");
                File.WriteAllBytes(outPath, sheet.EncodeToPNG());
                UnityEngine.Object.DestroyImmediate(sheet);
                Debug.Log($"[LuukeFlannelPackBuilder] Rendered -> {outPath}");
            }

            // =================================================================
            // GAUNTLET 3: Macro Detail Close-Up (4 panels!)
            // =================================================================
            {
                int pw = 640, ph = 640;
                var sheet = new Texture2D(pw * 4, ph, TextureFormat.RGB24, false);

                // Panel 0: Closed Blue collar, placket, 3D buttons, chest flap pockets & weave
                ShowOnlyShirt("Human_Shirt_Luuke_Flannel_Blue");
                var p0 = RenderCameraToTex(new Vector3(0.14f, 1.32f, 0.56f), new Vector3(0.01f, 1.30f, 0.04f), 30f, pw, ph, studioBg, false);

                // Panel 1: Open Yellow parted collar, charcoal crew-neck tee, open lapel inner facing & buttons
                ShowOnlyShirt("Human_Shirt_Luuke_FlannelOpen_Yellow");
                var p1 = RenderCameraToTex(new Vector3(-0.18f, 1.30f, 0.58f), new Vector3(0.00f, 1.28f, 0.04f), 31f, pw, ph, studioBg, false);

                // Panel 2: Wrist barrel cuff, cuff placket & 3D cuff button + forearm weave (in T-pose for crisp view!)
                foreach (var kv in restRotations) kv.Key.localRotation = kv.Value;
                ShowOnlyShirt("Human_Shirt_Luuke_Flannel_Blue");
                var p2 = RenderCameraToTex(new Vector3(-0.62f, 1.44f, -0.36f), new Vector3(-0.63f, 1.40f, 0.00f), 32f, pw, ph, studioBg, false);

                // Panel 3: Back shoulder yoke, center box pleat & curved hem over pants waistband!
                ApplyRelaxedPose(false);
                ShowOnlyShirt("Human_Shirt_Luuke_Flannel_Red");
                var p3 = RenderCameraToTex(new Vector3(-0.14f, 1.15f, -0.96f), new Vector3(0.00f, 1.14f, -0.02f), 36f, pw, ph, studioBg, false);

                sheet.SetPixels(0 * pw, 0, pw, ph, p0.GetPixels());
                sheet.SetPixels(1 * pw, 0, pw, ph, p1.GetPixels());
                sheet.SetPixels(2 * pw, 0, pw, ph, p2.GetPixels());
                sheet.SetPixels(3 * pw, 0, pw, ph, p3.GetPixels());
                sheet.Apply();
                string outPath = Path.Combine(ExportRoot, "hdrp_flannel_detail_closeup.png");
                File.WriteAllBytes(outPath, sheet.EncodeToPNG());
                UnityEngine.Object.DestroyImmediate(p0);
                UnityEngine.Object.DestroyImmediate(p1);
                UnityEngine.Object.DestroyImmediate(p2);
                UnityEngine.Object.DestroyImmediate(p3);
                UnityEngine.Object.DestroyImmediate(sheet);
                Debug.Log($"[LuukeFlannelPackBuilder] Rendered -> {outPath}");
            }

            // =================================================================
            // GAUNTLET 4: LIVE MashBoxClothSession WIND-BILLOW PHYSICS TEST!
            // Resting vs Wind-Billowing side-by-side for Open Yellow + Closed Blue
            // =================================================================
            {
                int pw = 512, ph = 600;
                // 4 panels wide x 2 rows:
                // Top Row:    Open Yellow  [Resting 3/4 | Wind-Billow 3/4 | Resting Side | Wind-Billow Side]
                // Bottom Row: Closed Blue  [Resting 3/4 | Wind-Billow 3/4 | Resting Side | Wind-Billow Side]
                var sheet = new Texture2D(pw * 4, ph * 2, TextureFormat.RGB24, false);

                void RunClothWindRow(string shirtName, int rowY)
                {
                    ApplyRelaxedPose(ridingWindLean: false);
                    ShowOnlyShirt(shirtName);
                    var go = shirtInstances[shirtName];
                    var smr = go.GetComponentInChildren<SkinnedMeshRenderer>(true);
                    var cloth = go.GetComponentInChildren<MashBoxCloth>(true);
                    if (cloth == null || cloth.profile == null)
                        throw new InvalidOperationException($"Missing MashBoxCloth/profile on {shirtName}");

                    // 1. Capture RESTING views (before wind)
                    var rest34 = RenderCameraToTex(new Vector3( 0.85f, 1.14f, 1.38f), new Vector3(0f, 1.08f, -0.02f), 36f, pw, ph, studioBg, false);
                    var restSd = RenderCameraToTex(new Vector3( 1.58f, 1.14f, 0.16f), new Vector3(0f, 1.08f, -0.04f), 36f, pw, ph, studioBg, false);

                    // 2. Instantiate LIVE MashBoxClothSession against MasterSkeleton colliders & step forward with BMX riding headwind!
                    using (var session = new MashBoxClothSession(smr, cloth.profile, skelInst.transform))
                    {
                        // Strong BMX headwind (-Z pushing open lapels & hem dramatically backward behind the rider + crosswind +X!)
                        Vector3 ridingWind = new Vector3(2.2f, 0.5f, -13.5f);
                        session.WindVelocity = ridingWind;
                        // Note: keep global shader wind subtle & non-cloth meshes have _MGFlutterAmplitude=0!
                        MashBoxWind.Set(new MashBoxWindSettings { velocity = ridingWind * 0.5f, gust = 0.20f, frequency = 1.0f });

                        float dt = 1f / 30f;
                        for (int step = 0; step < 50; step++)
                            session.Step(dt);

                        // Measure real physics displacement & sanity (zero NaN/Inf/explosion!)
                        int pCount = session.Solver.ParticleCount;
                        int cCount = session.Solver.ConstraintCount;
                        float maxDisp = 0f, sumDisp = 0f;
                        int movedParticles = 0;
                        for (int p = 0; p < pCount; p++)
                        {
                            Vector3 d = session.Solver.Displacement(p);
                            if (float.IsNaN(d.x) || float.IsNaN(d.y) || float.IsNaN(d.z) || float.IsInfinity(d.x))
                                throw new InvalidOperationException($"[ClothTest] NaN/Inf displacement detected on {shirtName} particle {p}!");
                            float m = d.magnitude;
                            if (m > 0.002f) { movedParticles++; sumDisp += m; }
                            if (m > maxDisp) maxDisp = m;
                        }
                        float meanMoved = movedParticles > 0 ? sumDisp / movedParticles : 0f;
                        Debug.Log($"[ClothWindTest] {shirtName}: particles={pCount}, constraints={cCount}, capsules={cloth.profile.bodyCapsules.Length}, movedParticles={movedParticles}, maxDisp={maxDisp * 100f:F2}cm, meanMovedDisp={meanMoved * 100f:F2}cm, solveMs={session.SolveMilliseconds:F2}ms");

                        if (maxDisp < 0.015f || movedParticles < 40)
                            throw new InvalidOperationException($"[ClothWindTest] {shirtName} did NOT visibly respond to wind! maxDisp={maxDisp:F4}m, moved={movedParticles}");
                        if (maxDisp > 0.25f)
                            throw new InvalidOperationException($"[ClothWindTest] {shirtName} exploded/stretched excessively! maxDisp={maxDisp:F4}m");

                        var wind34 = RenderCameraToTex(new Vector3( 0.85f, 1.14f, 1.38f), new Vector3(0f, 1.08f, -0.02f), 36f, pw, ph, studioBg, false);
                        var windSd = RenderCameraToTex(new Vector3( 1.58f, 1.14f, 0.16f), new Vector3(0f, 1.08f, -0.04f), 36f, pw, ph, studioBg, false);

                        sheet.SetPixels(0 * pw, rowY, pw, ph, rest34.GetPixels());
                        sheet.SetPixels(1 * pw, rowY, pw, ph, wind34.GetPixels());
                        sheet.SetPixels(2 * pw, rowY, pw, ph, restSd.GetPixels());
                        sheet.SetPixels(3 * pw, rowY, pw, ph, windSd.GetPixels());

                        UnityEngine.Object.DestroyImmediate(wind34);
                        UnityEngine.Object.DestroyImmediate(windSd);
                    }
                    MashBoxWind.Set(default);
                    UnityEngine.Object.DestroyImmediate(rest34);
                    UnityEngine.Object.DestroyImmediate(restSd);
                }

                RunClothWindRow("Human_Shirt_Luuke_FlannelOpen_Yellow", ph);
                RunClothWindRow("Human_Shirt_Luuke_Flannel_Blue", 0);
                sheet.Apply();
                string outPath = Path.Combine(ExportRoot, "hdrp_flannel_cloth_wind_test.png");
                File.WriteAllBytes(outPath, sheet.EncodeToPNG());
                UnityEngine.Object.DestroyImmediate(sheet);
                Debug.Log($"[LuukeFlannelPackBuilder] Rendered LIVE Cloth Wind Test -> {outPath}");
            }

            // =================================================================
            // 1920x1080 STUDIO MOD.IO COVER
            // =================================================================
            {
                ApplyRelaxedPose(false);
                var cover = new Texture2D(1920, 1080, TextureFormat.RGB24, false);
                Color covBg1 = new Color(0.15f, 0.17f, 0.20f, 1f);
                Color covBg2 = new Color(0.18f, 0.20f, 0.24f, 1f);

                // Left hero: Open Yellow over charcoal tee with lively gentle wind billow!
                ShowOnlyShirt("Human_Shirt_Luuke_FlannelOpen_Yellow");
                var yGo = shirtInstances["Human_Shirt_Luuke_FlannelOpen_Yellow"];
                var ySmr = yGo.GetComponentInChildren<SkinnedMeshRenderer>(true);
                var yCloth = yGo.GetComponentInChildren<MashBoxCloth>(true);
                Texture2D cLeft;
                using (var sess = new MashBoxClothSession(ySmr, yCloth.profile, skelInst.transform))
                {
                    sess.WindVelocity = new Vector3(1.5f, 0.2f, -7.5f);
                    for (int s = 0; s < 36; s++) sess.Step(1f / 30f);
                    cLeft = RenderCameraToTex(new Vector3(0.62f, 1.16f, 1.48f), new Vector3(0f, 1.11f, 0f), 36f, 640, 1080, covBg1, false);
                }

                // Center hero: Buttoned Blue plaid (matched to user_ref01!)
                ShowOnlyShirt("Human_Shirt_Luuke_Flannel_Blue");
                var cMid = RenderCameraToTex(new Vector3(-0.45f, 1.16f, 1.50f), new Vector3(0f, 1.11f, 0f), 36f, 640, 1080, covBg2, false);

                // Right top: Open Red; Right bottom: Buttoned Green
                ShowOnlyShirt("Human_Shirt_Luuke_FlannelOpen_Red");
                var cTopR = RenderCameraToTex(new Vector3(0.55f, 1.19f, 1.24f), new Vector3(0f, 1.16f, 0f), 34f, 640, 540, covBg1, false);
                ShowOnlyShirt("Human_Shirt_Luuke_Flannel_Green");
                var cBotR = RenderCameraToTex(new Vector3(-0.55f, 1.19f, 1.24f), new Vector3(0f, 1.16f, 0f), 34f, 640, 540, covBg2, false);

                cover.SetPixels(0,    0,   640, 1080, cLeft.GetPixels());
                cover.SetPixels(640,  0,   640, 1080, cMid.GetPixels());
                cover.SetPixels(1280, 540, 640, 540,  cTopR.GetPixels());
                cover.SetPixels(1280, 0,   640, 540,  cBotR.GetPixels());
                cover.Apply();

                string coverOut = Path.Combine(ExportRoot, $"{PackName}_cover_1920x1080.png");
                File.WriteAllBytes(coverOut, cover.EncodeToPNG());
                UnityEngine.Object.DestroyImmediate(cLeft);
                UnityEngine.Object.DestroyImmediate(cMid);
                UnityEngine.Object.DestroyImmediate(cTopR);
                UnityEngine.Object.DestroyImmediate(cBotR);
                UnityEngine.Object.DestroyImmediate(cover);
                Debug.Log($"[LuukeFlannelPackBuilder] Rendered 1920x1080 cover -> {coverOut}");
            }

            // =================================================================
            // 8 TRANSPARENT 256x256 RGBA SHOP ICONS (isolated garments in clean relaxed A-pose!)
            // =================================================================
            cullingCtrl.Restore();
            UnityEngine.Object.DestroyImmediate(cullingCtrl);
            bodyInst.SetActive(false);
            bustInst.SetActive(false);
            pantsInst.SetActive(false);
            shoesInst.SetActive(false);
            ApplyRelaxedPose(false);

            foreach (var spec in Items)
            {
                foreach (var kv in shirtInstances) kv.Value.SetActive(kv.Key == spec.Name);
                // Crisp hero 3/4 framing showing collar, chest pockets, sleeves, cuffs, and curved hem cleanly inside 256x256!
                Vector3 target = new Vector3(0f, 1.13f, 0f);
                Vector3 camPos = new Vector3(0.42f, 1.22f, 1.28f);
                var iconTex = RenderCameraToTex(camPos, target, 36f, 256, 256, new Color(0f, 0f, 0f, 0f), transparent: true);
                byte[] png = iconTex.EncodeToPNG();
                UnityEngine.Object.DestroyImmediate(iconTex);
                if (png.Length < 4000)
                    throw new InvalidOperationException($"[LuukeFlannelPackBuilder] Shop icon for '{spec.Name}' rendered blank ({png.Length} bytes)!");
                File.WriteAllBytes(Path.Combine(Path.GetFullPath(IconDir), $"{spec.Name}_Icon.png"), png);
                File.WriteAllBytes(Path.Combine(SourceRoot, "icons", $"{spec.Name}_Icon.png"), png);
            }
            Debug.Log($"[LuukeFlannelPackBuilder] Rendered {Items.Length} transparent 256x256 RGBA shop icons");
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        }

        private static void VerifyBuiltBundlesContainCloth(string builtFolder)
        {
            var bundleFiles = Directory.GetFiles(builtFolder, "*.bundle", SearchOption.AllDirectories)
                // Load monoscripts & shared bundles FIRST so Unity resolves MashBoxCloth / MashBoxClothProfile types!
                .OrderBy(p => p.IndexOf("monoscripts", StringComparison.OrdinalIgnoreCase) >= 0 ? 0 : 1)
                .ThenBy(p => p, StringComparer.OrdinalIgnoreCase)
                .ToArray();
            if (bundleFiles.Length == 0)
                throw new InvalidOperationException($"No .bundle files found in {builtFolder}");

            var loadedBundles = new List<(string path, AssetBundle bundle)>();
            int verifiedPrefabs = 0;
            var verifiedProfiles = new HashSet<MashBoxClothProfile>();
            try
            {
                foreach (var bf in bundleFiles)
                {
                    var ab = AssetBundle.LoadFromFile(bf);
                    if (ab != null)
                        loadedBundles.Add((bf, ab));
                }

                foreach (var (bf, ab) in loadedBundles)
                {
                    var all = ab.LoadAllAssets();
                    int bundlePrefabs = 0;
                    foreach (var obj in all)
                    {
                        if (obj is GameObject go)
                        {
                            var cloth = go.GetComponentInChildren<MashBoxCloth>(true);
                            if (cloth != null)
                            {
                                if (cloth.garment == null || cloth.profile == null)
                                    throw new InvalidOperationException($"Serialized prefab {go.name} in {Path.GetFileName(bf)} has null MashBoxCloth reference!");
                                var garmentMesh = MashBoxClothSession.GetMesh(cloth.garment);
                                if (!cloth.profile.Matches(garmentMesh))
                                    throw new InvalidOperationException($"Serialized prefab {go.name} profile does NOT match garment mesh!");
                                if (cloth.profile.motion == null || cloth.profile.motion.Length == 0 ||
                                    cloth.profile.bodyCapsules == null || cloth.profile.bodyCapsules.Length == 0)
                                    throw new InvalidOperationException($"Serialized profile on {go.name} is missing motion/bodyCapsules!");
                                verifiedPrefabs++;
                                bundlePrefabs++;
                                verifiedProfiles.Add(cloth.profile);
                            }
                        }
                        else if (obj is MashBoxClothProfile prof)
                        {
                            verifiedProfiles.Add(prof);
                        }
                    }
                    Debug.Log($"[LuukeFlannelPackBuilder] Bundle verified: {Path.GetFileName(bf)} ({new FileInfo(bf).Length:N0} bytes, {all.Length} root assets, {bundlePrefabs} cloth prefabs)");
                }
            }
            finally
            {
                foreach (var (_, ab) in loadedBundles)
                    ab.Unload(true);
            }

            Debug.Log($"[LuukeFlannelPackBuilder] Serialized Bundle Cloth Check PASSED: {verifiedPrefabs} cloth prefabs, {verifiedProfiles.Count} cloth profiles verified inside built bundles!");
            if (verifiedPrefabs != Items.Length)
                throw new InvalidOperationException($"Expected {Items.Length} cloth prefabs in built bundles, found {verifiedPrefabs}!");
            if (verifiedProfiles.Count < 2)
                throw new InvalidOperationException($"Expected at least 2 MashBoxClothProfile assets in built bundles, found {verifiedProfiles.Count}!");
        }

        private static void LogPackTelemetry(List<GameObject> prefabs, ClothCutAssets closedCloth, ClothCutAssets openCloth)
        {
            Debug.Log("[LuukeFlannelPackBuilder] === Per-Item Validation & Cloth Telemetry ===");
            long totalUniqueTexBytes = 0;
            var seenTex = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            int totalVerts = 0;
            foreach (var go in prefabs)
            {
                int vc = ContentValidationRules.CountVertices(go);
                if (vc <= 0)
                    throw new InvalidOperationException($"Prefab '{go.name}' has 0 vertices!");
                totalVerts += vc;
                long itemTexBytes = 0;
                var texInfo = new List<string>();
                foreach (var r in go.GetComponentsInChildren<Renderer>(true))
                {
                    foreach (var m in r.sharedMaterials)
                    {
                        if (m == null) continue;
                        foreach (var prop in new[] { "_BaseColorMap", "_NormalMap", "_MaskMap" })
                        {
                            var t = m.HasProperty(prop) ? m.GetTexture(prop) : null;
                            if (t == null) continue;
                            long bytes = ContentPackValidator.EstimateTextureSizeBytes(t);
                            itemTexBytes += bytes;
                            string p = AssetDatabase.GetAssetPath(t);
                            if (!string.IsNullOrEmpty(p) && seenTex.Add(p))
                                totalUniqueTexBytes += bytes;
                            texInfo.Add($"{prop.Replace("_", "")}={t.width}x{t.height}({bytes / 1024f:F0}KB)");
                        }
                    }
                }
                var clip = go.GetComponent<ClothingClipSettings>();
                var cloth = go.GetComponentInChildren<MashBoxCloth>(true);
                string clothInfo = cloth != null && cloth.profile != null
                    ? $"cloth=OK(caps={cloth.profile.bodyCapsules.Length},flAmp={cloth.profile.flutterAmplitude:F3})"
                    : "cloth=MISSING";
                Debug.Log($"  ITEM {go.name,-40} verts={vc,5} texMB={itemTexBytes / (1024f * 1024f):F2}MB [{string.Join(", ", texInfo)}] clip={clip?.clipType} {clothInfo}");
            }
            float totMB = totalUniqueTexBytes / (1024f * 1024f);
            Debug.Log($"  PACK TOTAL: items={prefabs.Count}, verts={totalVerts}, uniqueTexMB={totMB:F2}MB, estBundleMB={totMB * 0.8f:F2}MB / 3.00MB");
        }

        private static void RebindSkinnedMeshToSkeleton(GameObject garment, Dictionary<string, Transform> masterBones)
        {
            foreach (var smr in garment.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                var srcBones = smr.bones;
                var newBones = new Transform[srcBones.Length];
                for (int i = 0; i < srcBones.Length; i++)
                {
                    if (srcBones[i] != null)
                    {
                        if (masterBones.TryGetValue(srcBones[i].name, out var target))
                            newBones[i] = target;
                        else
                        {
                            string shortN = srcBones[i].name.Substring(srcBones[i].name.LastIndexOf(':') + 1);
                            newBones[i] = masterBones.TryGetValue(shortN, out var t2) ? t2 : srcBones[i];
                        }
                    }
                }
                smr.bones = newBones;
                if (smr.rootBone != null)
                {
                    if (masterBones.TryGetValue(smr.rootBone.name, out var nr))
                        smr.rootBone = nr;
                    else
                    {
                        string sn = smr.rootBone.name.Substring(smr.rootBone.name.LastIndexOf(':') + 1);
                        if (masterBones.TryGetValue(sn, out var nr2)) smr.rootBone = nr2;
                    }
                }
                smr.updateWhenOffscreen = true;
            }
        }

        private static Material MakeNeutralPreviewMat(Color color)
        {
            var shader = Shader.Find("HDRP/Lit") ?? Shader.Find("MGShaders/HDRP/Lit/MG_Clothing") ?? Shader.Find("Standard");
            var m = new Material(shader) { hideFlags = HideFlags.HideAndDontSave };
            if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", color);
            if (m.HasProperty("_Color")) m.SetColor("_Color", color);
            if (m.HasProperty("_Smoothness")) m.SetFloat("_Smoothness", 0.25f);
            return m;
        }

        private static void SetupNeutralStudioLighting(Scene scene)
        {
            void AddDir(string nm, Vector3 rot, float lux, Color col)
            {
                var go = new GameObject(nm);
                SceneManager.MoveGameObjectToScene(go, scene);
                go.transform.rotation = Quaternion.Euler(rot);
                var l = go.AddComponent<Light>();
                l.type = LightType.Directional;
                l.color = col;
                l.intensity = lux;
                l.shadows = nm == "StudioKey" ? LightShadows.Soft : LightShadows.None;
                l.shadowNormalBias = 0.85f;
                l.shadowBias = 0.04f;
                Type hd = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalLightData");
                if (hd != null)
                {
                    Component hdL = go.AddComponent(hd);
                    Type unitT = FindType("UnityEngine.Rendering.HighDefinition.LightUnit");
                    MethodInfo setInt = unitT != null ? hd.GetMethod("SetIntensity", new[] { typeof(float), unitT }) : null;
                    if (setInt != null && unitT != null) setInt.Invoke(hdL, new object[] { lux, Enum.Parse(unitT, "Lux") });
                    SetMember(hdL, "normalBias", 1.25f);
                    SetMember(hdL, "slopeBias", 0.65f);
                    SetMember(hdL, "shadowDimmer", 0.55f);
                }
            }
            AddDir("StudioKey",  new Vector3(24f, 152f, 0f),  8400f, new Color(1.00f, 0.97f, 0.94f));
            AddDir("StudioFill", new Vector3(16f, -140f, 0f), 3800f, new Color(0.89f, 0.94f, 1.00f));
            AddDir("StudioRim",  new Vector3(22f, 22f, 0f),   4200f, new Color(1.00f, 0.98f, 0.96f));

            Type volT = FindType("UnityEngine.Rendering.Volume");
            Type profT = FindType("UnityEngine.Rendering.VolumeProfile");
            Type expT = FindType("UnityEngine.Rendering.HighDefinition.Exposure");
            Type tmT = FindType("UnityEngine.Rendering.HighDefinition.Tonemapping");
            if (volT != null && profT != null)
            {
                var vg = new GameObject("StudioVolume");
                SceneManager.MoveGameObjectToScene(vg, scene);
                var vc = vg.AddComponent(volT);
                SetMember(vc, "isGlobal", true);
                SetMember(vc, "priority", 9999f);
                var prof = ScriptableObject.CreateInstance(profT);
                MethodInfo add = profT.GetMethod("Add", new[] { typeof(Type), typeof(bool) });
                if (expT != null && add != null)
                {
                    var exp = add.Invoke(prof, new object[] { expT, false });
                    SetVol(exp, "mode", "Fixed");
                    SetVol(exp, "fixedExposure", 11.4f);
                }
                if (tmT != null && add != null)
                {
                    var tm = add.Invoke(prof, new object[] { tmT, false });
                    SetVol(tm, "mode", "Neutral");
                }
                SetMember(vc, "sharedProfile", prof);
            }
        }

        private static Texture2D RenderCameraToTex(Vector3 pos, Vector3 lookAt, float fov, int w, int h, Color bg, bool transparent)
        {
            var go = new GameObject("TempStudioCam");
            go.transform.position = pos;
            go.transform.LookAt(lookAt);
            var cam = go.AddComponent<Camera>();
            cam.fieldOfView = fov;
            cam.nearClipPlane = 0.04f;
            cam.farClipPlane = 20f;
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = bg;
            Type hdCamT = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalCameraData");
            if (hdCamT != null)
            {
                var hdCam = go.AddComponent(hdCamT);
                SetMember(hdCam, "clearColorMode", Enum.Parse(FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalCameraData+ClearColorMode"), "Color"));
                SetMember(hdCam, "backgroundColorHDR", bg);
            }
            var rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            cam.targetTexture = rt;
            cam.Render();
            cam.Render();
            RenderTexture.active = rt;
            var tex = new Texture2D(w, h, transparent ? TextureFormat.RGBA32 : TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, w, h), 0, 0);
            tex.Apply();
            RenderTexture.active = null;
            cam.targetTexture = null;
            UnityEngine.Object.DestroyImmediate(rt);
            UnityEngine.Object.DestroyImmediate(go);
            return tex;
        }

        private static void ConfigureTexture(string assetPath, bool isNormal, bool isSrgb, int maxSize)
        {
            var imp = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (imp == null) return;
            imp.textureType = isNormal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            imp.sRGBTexture = isSrgb;
            imp.mipmapEnabled = true;
            imp.isReadable = false;
            imp.maxTextureSize = maxSize;
            imp.textureCompression = TextureImporterCompression.Compressed;
            imp.SaveAndReimport();
        }

        private static void SetVol(object comp, string field, object val)
        {
            if (comp == null) return;
            object p = comp.GetType().GetField(field, BindingFlags.Public | BindingFlags.Instance)?.GetValue(comp);
            if (p == null) return;
            p.GetType().GetProperty("overrideState")?.SetValue(p, true);
            var vp = p.GetType().GetProperty("value");
            if (vp == null) return;
            if (val is string s && vp.PropertyType.IsEnum) val = Enum.Parse(vp.PropertyType, s);
            vp.SetValue(p, val);
        }

        private static void SetMember(object target, string name, object value)
        {
            if (target == null) return;
            Type t = target.GetType();
            FieldInfo f = t.GetField(name, BindingFlags.Public | BindingFlags.Instance);
            if (f != null) { f.SetValue(target, value); return; }
            PropertyInfo p = t.GetProperty(name, BindingFlags.Public | BindingFlags.Instance);
            if (p != null && p.CanWrite) p.SetValue(target, value);
        }

        private static Type FindType(string fullName)
        {
            foreach (Assembly asm in AppDomain.CurrentDomain.GetAssemblies())
            {
                Type t = asm.GetType(fullName);
                if (t != null) return t;
            }
            return null;
        }

        private static void EnsureDir(string assetDir) => Directory.CreateDirectory(Path.GetFullPath(assetDir));

        private static void CleanDirExcept(string assetDir, HashSet<string> keepFiles)
        {
            string fullDir = Path.GetFullPath(assetDir);
            if (!Directory.Exists(fullDir)) return;
            foreach (var file in Directory.GetFiles(fullDir))
            {
                string fn = Path.GetFileName(file);
                if (fn.EndsWith(".meta", StringComparison.OrdinalIgnoreCase)) continue;
                if (!keepFiles.Contains(fn))
                {
                    AssetDatabase.DeleteAsset($"{assetDir}/{fn}");
                    if (File.Exists(file)) File.Delete(file);
                }
            }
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
