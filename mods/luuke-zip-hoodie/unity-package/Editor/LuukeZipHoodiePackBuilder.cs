#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using MashBoxSDK.Clothing;
using MashBoxSDK.ContentTools;
using MashBoxSDK.Culling;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace Luuke42.ZipHoodie.Editor
{
    /// <summary>
    /// Stages, attaches genuine native UnityEngine.Cloth (NvCloth, ClassID 183) physics with
    /// anatomically calibrated ClothSkinningCoefficient (maxDistance + per-vertex backstop) to
    /// all 6 oversized zip-up hoodies, renders HDRP studio lineup + Cloth weight heatmap +
    /// 1920x1080 cover + 6 transparent 256x256 RGBA shop icons, validates (ContentPackValidator:
    /// 0 Errors, 0 Warnings), builds Addressables bundles, verifies UnityEngine.Cloth serialization
    /// inside built bundles (ZERO MashBoxCloth / ZERO MissingScripts), and dual-installs byte-identically:
    ///   Closed Zip-Up Hoodies (ZipHoodieClosed.fbx, LongSleeve):
    ///     1. Human_Shirt_Luuke_ZipHoodie_Black
    ///     2. Human_Shirt_Luuke_ZipHoodie_Grey
    ///     3. Human_Shirt_Luuke_ZipHoodie_Green
    ///   Open Zip-Up Hoodies over Crew-Neck Tee (ZipHoodieOpen.fbx, OpenFlannel):
    ///     4. Human_Shirt_Luuke_ZipHoodieOpen_Black
    ///     5. Human_Shirt_Luuke_ZipHoodieOpen_Grey
    ///     6. Human_Shirt_Luuke_ZipHoodieOpen_Green
    /// </summary>
    public static class LuukeZipHoodiePackBuilder
    {
        private const string PackName = "LuukeZipHoodiePack";
        private const string SdkHumanDir = "Packages/com.mg.mashbox.sdk/Runtime/Characters/Human";
        private const string SdkCullingDir = "Packages/com.mg.mashbox.sdk/ContentTools/AnimationStudio/Defaults/Culling";
        private const string ClothingTemplatePath = "Packages/com.mg.mashbox.sdk/Shaders/HDRP/Lit/Clothing/Resources/MG_Clothing_Template.mat";

        private const string SourceRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/luuke-zip-hoodie";
        private const string ExportRoot = SourceRoot + "/output";
        private const string SteamInstallDir = "C:/Program Files (x86)/Steam/steamapps/common/BMX Streets/BMX Streets_Data/StreamingAssets/Addressables/Customization/Local Custom/" + PackName;
        private const string DocsInstallDir = "C:/Users/roese/Documents/BMX Streets/Customization/" + PackName;

        private const string AssetRoot = "Assets/" + PackName;
        private const string FbxDir = AssetRoot + "/FBX";
        private const string TexDir = AssetRoot + "/Textures";
        private const string MatDir = AssetRoot + "/Materials";
        private const string PrefabDir = AssetRoot + "/Prefabs";
        private const string IconDir = AssetRoot + "/Icons";
        private const string PackAssetPath = "Assets/Content/" + PackName + ".asset";

        private sealed class HoodieSpec
        {
            public string Name;
            public string MatName;
            public bool IsOpen;
            public string ColorKey;
            public string AlbFile;
            public string NrmFile;
            public string MaskFile;
            public int AlbMaxSize;
            public ClothingClipType ClipType;

            public HoodieSpec(string name, string matName, bool isOpen, string colorKey, int albMaxSize, ClothingClipType clipType)
            {
                Name = name;
                MatName = matName;
                IsOpen = isOpen;
                ColorKey = colorKey;
                string cut = isOpen ? "open" : "closed";
                AlbFile = $"hoodie_{cut}_{colorKey}_alb.png";
                NrmFile = $"hoodie_{cut}_nrm.png";
                MaskFile = $"hoodie_{cut}_mask.png";
                AlbMaxSize = albMaxSize;
                ClipType = clipType;
            }
        }

        // Grey (speckled heather marl) & Green at 1024; matte carbon Black at 512 keeps total pack estBundleMB ~2.79MB <= 3.00MB!
        private static readonly HoodieSpec[] Items =
        {
            new HoodieSpec("Human_Shirt_Luuke_ZipHoodie_Black",     "Luuke_ZipHoodie_Black_Mat",     false, "black",  512, ClothingClipType.LongSleeve),
            new HoodieSpec("Human_Shirt_Luuke_ZipHoodie_Grey",      "Luuke_ZipHoodie_Grey_Mat",      false, "grey",  1024, ClothingClipType.LongSleeve),
            new HoodieSpec("Human_Shirt_Luuke_ZipHoodie_Green",     "Luuke_ZipHoodie_Green_Mat",     false, "green", 1024, ClothingClipType.LongSleeve),
            new HoodieSpec("Human_Shirt_Luuke_ZipHoodieOpen_Black", "Luuke_ZipHoodieOpen_Black_Mat", true,  "black",  512, ClothingClipType.OpenFlannel),
            new HoodieSpec("Human_Shirt_Luuke_ZipHoodieOpen_Grey",  "Luuke_ZipHoodieOpen_Grey_Mat",  true,  "grey",  1024, ClothingClipType.OpenFlannel),
            new HoodieSpec("Human_Shirt_Luuke_ZipHoodieOpen_Green", "Luuke_ZipHoodieOpen_Green_Mat", true,  "green", 1024, ClothingClipType.OpenFlannel),
        };

        private sealed class ClothTelemetry
        {
            public string ItemName;
            public int SrcVerts;
            public int ClothVerts;
            public int PinnedVerts;
            public int FreeVerts;
            public int DrawstringVerts;
            public int HoodFreeVerts;
            public int SleeveFreeVerts;
            public int UndershirtFreeVerts;
            public float MaxDist;
            public float MinBackstop;
            public float MaxBackstop;
            public Vector3 BoundsMin;
            public Vector3 BoundsMax;
            public string SpaceName;
            public float SpaceMeanErr;
        }

        [MenuItem("Tools/Luuke42/Build Luuke Zip Hoodie Pack (6 Items + Native UnityEngine.Cloth)")]
        public static void BuildAndExportAll()
        {
            Debug.Log("[LuukeZipHoodiePackBuilder] === Starting AAA 6-Item LuukeZipHoodiePack Build (Native UnityEngine.Cloth / NvCloth) ===");
            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");

            EnsureDir(FbxDir);
            EnsureDir(TexDir);
            EnsureDir(MatDir);
            EnsureDir(PrefabDir);
            EnsureDir(IconDir);
            EnsureDir("Assets/Content");
            Directory.CreateDirectory(ExportRoot);
            Directory.CreateDirectory(Path.Combine(SourceRoot, "icons"));

            var keepFbx = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "ZipHoodieClosed.fbx", "ZipHoodieOpen.fbx" };
            var keepTex = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var keepMat = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var keepPrefabs = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var keepIcons = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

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
            CleanDirExcept(PrefabDir, keepPrefabs);
            CleanDirExcept(IconDir, keepIcons);

            // 1. Copy sculpted FBXs & heavyweight fleece PBR maps from repo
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
            var configured = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var spec in Items)
            {
                if (configured.Add(spec.AlbFile))
                    ConfigureTexture($"{TexDir}/{spec.AlbFile}", isNormal: false, isSrgb: true, maxSize: spec.AlbMaxSize);
                if (configured.Add(spec.NrmFile))
                    ConfigureTexture($"{TexDir}/{spec.NrmFile}", isNormal: true, isSrgb: false, maxSize: 512);
                if (configured.Add(spec.MaskFile))
                    ConfigureTexture($"{TexDir}/{spec.MaskFile}", isNormal: false, isSrgb: false, maxSize: 256);
            }

            // 3. Configure FBX importers (Read/Write enabled for native UnityEngine.Cloth!)
            foreach (var fbxFn in keepFbx)
            {
                string fbxPath = $"{FbxDir}/{fbxFn}";
                var mi = AssetImporter.GetAtPath(fbxPath) as ModelImporter;
                if (mi == null) throw new InvalidOperationException($"Missing ModelImporter: {fbxPath}");
                mi.importAnimation = false;
                mi.animationType = ModelImporterAnimationType.Generic;
                mi.isReadable = true;
                mi.materialImportMode = ModelImporterMaterialImportMode.None;
                mi.globalScale = 1f;
                mi.weldVertices = true;
                mi.meshCompression = ModelImporterMeshCompression.Off;
                mi.importNormals = ModelImporterNormals.Import;
                mi.importTangents = ModelImporterTangents.CalculateMikk;
                mi.SaveAndReimport();
            }

            var closedFbx = AssetDatabase.LoadAssetAtPath<GameObject>($"{FbxDir}/ZipHoodieClosed.fbx");
            var openFbx = AssetDatabase.LoadAssetAtPath<GameObject>($"{FbxDir}/ZipHoodieOpen.fbx");
            if (closedFbx == null || openFbx == null)
                throw new InvalidOperationException("Failed to load ZipHoodieClosed.fbx / ZipHoodieOpen.fbx!");

            // 4. Create 6 MG_Clothing HDRP materials (metallic hardware preserved + double-sided enabled!)
            var templateMat = AssetDatabase.LoadAssetAtPath<Material>(ClothingTemplatePath);
            var clothingShader = Shader.Find("MGShaders/HDRP/Lit/MG_Clothing");
            if (templateMat == null && clothingShader == null)
                throw new InvalidOperationException("Neither MG_Clothing_Template.mat nor shader MGShaders/HDRP/Lit/MG_Clothing found!");

            var itemMats = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            foreach (var spec in Items)
                itemMats[spec.Name] = MakeHoodieMat(spec, templateMat, clothingShader);
            AssetDatabase.SaveAssets();

            // 5. Create all 6 prefabs with genuine native UnityEngine.Cloth (NvCloth, ClassID 183) + ClothingClipSettings
            var prefabs = new List<GameObject>();
            var prefabMap = new Dictionary<string, GameObject>(StringComparer.OrdinalIgnoreCase);
            var clothTelemetry = new Dictionary<string, ClothTelemetry>(StringComparer.OrdinalIgnoreCase);

            foreach (var spec in Items)
            {
                var srcFbx = spec.IsOpen ? openFbx : closedFbx;
                var instance = (GameObject)PrefabUtility.InstantiatePrefab(srcFbx);
                instance.name = spec.Name;
                instance.transform.position = Vector3.zero;
                instance.transform.rotation = Quaternion.identity;
                instance.transform.localScale = Vector3.one;

                foreach (var anim in instance.GetComponentsInChildren<Animator>(true))
                    UnityEngine.Object.DestroyImmediate(anim);

                var smr = instance.GetComponentInChildren<SkinnedMeshRenderer>(true);
                if (smr == null || smr.sharedMesh == null)
                    throw new InvalidOperationException($"No SkinnedMeshRenderer/mesh inside {srcFbx.name}");

                smr.transform.localScale = Vector3.one;
                smr.sharedMaterials = new[] { itemMats[spec.Name] };
                smr.updateWhenOffscreen = true;
                smr.SetPropertyBlock(null);

                // Attach genuine native UnityEngine.Cloth (NvCloth, ClassID 183) with ZERO prefab bone colliders!
                clothTelemetry[spec.Name] = AttachNativeHoodieCloth(smr, spec.Name, spec.IsOpen);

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

            // 6. Render HDRP Studio Lineup + Cloth Weight Heatmap + 1920x1080 Cover + 6 Transparent 256x256 Shop Icons
            RenderHdrpVerifyHeatmapsAndIcons(prefabMap);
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

            // 7. Create/Update ContentPackDefinition
            var pack = AssetDatabase.LoadAssetAtPath<ContentPackDefinition>(PackAssetPath);
            if (pack == null)
            {
                pack = ScriptableObject.CreateInstance<ContentPackDefinition>();
                AssetDatabase.CreateAsset(pack, PackAssetPath);
            }
            pack.PackGroup = PackName;
            pack.PublisingToGameName = "BMXS";
            pack.summary = "Oversized BMX zip-up hoodies pack (6 items + icons) with native UnityEngine.Cloth (NvCloth) physics: closed & open-over-tee cuts across Black, Heather Grey & Forest Green heavyweight fleece with 3D metal zippers, grommets, braided drawstrings & aglets.";
            pack._items = prefabs;
            pack._icons = icons;
            pack.BuildToCustomFolder = false;
            EditorUtility.SetDirty(pack);
            AssetDatabase.SaveAssets();

            // 8. Validate strictly with ContentPackValidator (0 Errors, 0 Warnings required!)
            var rules = AssetDatabase.LoadAssetAtPath<ContentValidationRules>("Packages/com.mg.mashbox.sdk/ContentTools/ContentValidationRules.asset");
            var issues = ContentPackValidator.ValidatePack(pack, rules);
            int errCount = 0, warnCount = 0;
            foreach (var iss in issues)
            {
                if (iss.severity == ContentPackValidator.Severity.Error)
                {
                    errCount++;
                    Debug.LogError($"[LuukeZipHoodieValidator ERROR] {iss.message}");
                }
                else if (iss.severity == ContentPackValidator.Severity.Warning)
                {
                    warnCount++;
                    Debug.LogWarning($"[LuukeZipHoodieValidator WARN] {iss.message}");
                }
                else
                {
                    Debug.Log($"[LuukeZipHoodieValidator INFO] {iss.message}");
                }
            }

            LogPackTelemetry(prefabs, clothTelemetry);

            if (errCount > 0 || warnCount > 0)
                throw new InvalidOperationException($"ContentPackValidator reported {errCount} error(s), {warnCount} warning(s). Aborting build.");
            Debug.Log($"[LuukeZipHoodiePackBuilder] ContentPackValidator PASSED with {errCount} Errors, {warnCount} Warnings!");

            // 9. Build Addressables Bundles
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

            // 10. Verify native UnityEngine.Cloth serialized cleanly inside built bundles (ZERO MashBoxCloth / ZERO MissingScripts!)
            string builtFolder = Path.Combine(ExportRoot, PackName);
            if (!Directory.Exists(builtFolder))
                throw new DirectoryNotFoundException($"Expected Addressables build output missing: {builtFolder}");
            VerifyBuiltBundlesContainCloth(builtFolder);

            // 11. Dual-install byte-identically to BOTH Steam & Documents custom folders!
            foreach (var dstDir in new[] { SteamInstallDir, DocsInstallDir })
            {
                if (Directory.Exists(dstDir)) Directory.Delete(dstDir, true);
                CopyDirectoryRecursive(builtFolder, dstDir);
                Debug.Log($"[LuukeZipHoodiePackBuilder] Installed {PackName} -> {dstDir}");
            }

            Debug.Log("[LuukeZipHoodiePackBuilder] === BUILD, VALIDATION, NATIVE CLOTH VERIFICATION & DUAL-INSTALL COMPLETE ===");
        }

        // =========================================================================
        // NATIVE UNITYENGINE.CLOTH (NvCloth, ClassID 183) CONFIGURATION
        // =========================================================================
        private static ClothTelemetry AttachNativeHoodieCloth(SkinnedMeshRenderer smr, string itemName, bool isOpen)
        {
            Mesh srcMesh = smr.sharedMesh;
            if (srcMesh == null || !srcMesh.isReadable)
                throw new InvalidOperationException($"Mesh on {itemName} is null or not readable!");

            var existingCloth = smr.gameObject.GetComponent<UnityEngine.Cloth>();
            if (existingCloth != null)
                UnityEngine.Object.DestroyImmediate(existingCloth);

            var cloth = smr.gameObject.AddComponent<UnityEngine.Cloth>();
            Vector3[] clothVerts = cloth.vertices;
            if (clothVerts == null || clothVerts.Length == 0)
                throw new InvalidOperationException($"UnityEngine.Cloth on {itemName} returned 0 cloth vertices!");

            ResolveClothRootPositions(
                smr, clothVerts, itemName,
                out Vector3[] bakedRootVerts,
                out Vector3[] clothRootVerts,
                out Vector3 bMin,
                out Vector3 bMax,
                out string spaceName,
                out float spaceErr);

            Color[] srcColors = srcMesh.colors;
            bool hasColors = srcColors != null && srcColors.Length == bakedRootVerts.Length;
            if (!hasColors)
                Debug.LogWarning($"[LuukeZipHoodiePackBuilder] {itemName} has no linear vertex colors; using spatial fallback.");

            var coeffs = new ClothSkinningCoefficient[clothVerts.Length];
            int pinned = 0, freeV = 0;
            int drawV = 0, hoodV = 0, sleeveV = 0, teeV = 0;
            float actualMaxDist = 0f;
            float minBackstop = float.MaxValue;
            float maxBackstop = 0f;

            for (int i = 0; i < clothVerts.Length; i++)
            {
                Vector3 wp = clothRootVerts[i];
                float absX = Mathf.Abs(wp.x);
                Color avgCol = hasColors ? SampleNearestVertexColor(wp, bakedRootVerts, srcColors) : Color.black;
                float g = hasColors ? Mathf.Clamp01(avgCol.g) : 0f;
                bool isUndershirt = isOpen && hasColors && avgCol.b < 0.25f;

                float maxDist = 0f;
                float backstop = float.MaxValue;

                if (isUndershirt)
                {
                    // Open hoodie inner undershirt: pinned upper chest/collar/shoulders (0f),
                    // gentle bottom hem motion (0.014..0.026 m), backstop 0.002 m!
                    if (wp.y < 1.04f && g > 0.015f)
                    {
                        float s = Mathf.Clamp01(g / 0.34f);
                        maxDist = Mathf.Lerp(0.014f, 0.026f, s) * Mathf.Clamp01(s / 0.22f);
                        backstop = 0.002f;
                        if (maxDist >= 0.001f) teeV++;
                    }
                }
                else
                {
                    // 1) Ribbed wrist cuffs (absX >= 0.625f) strictly pinned!
                    if (absX >= 0.625f)
                    {
                        maxDist = 0f;
                    }
                    // 2) Baggy forearm sleeves (0.32 <= absX < 0.625, wp.y >= 1.18): 0.014..0.032 m!
                    else if (absX >= 0.32f && wp.y >= 1.18f)
                    {
                        if (g > 0.015f)
                        {
                            float s = Mathf.Clamp01(g / 0.46f);
                            maxDist = Mathf.Lerp(0.014f, 0.032f, s) * Mathf.Clamp01(s / 0.20f);
                            backstop = 0.004f;
                            if (maxDist >= 0.001f) sleeveV++;
                        }
                    }
                    // 3) Outer draped hood pouch & hood rim behind neck/back (wp.z < -0.06, wp.y >= 1.21, absX < 0.20): 0.014..0.032 m!
                    else if (wp.z < -0.06f && wp.y >= 1.21f && absX < 0.20f)
                    {
                        if (g > 0.02f)
                        {
                            float s = Mathf.Clamp01(g / 0.54f);
                            maxDist = Mathf.Lerp(0.014f, 0.032f, s) * Mathf.Clamp01(s / 0.18f);
                            backstop = 0.004f;
                            if (maxDist >= 0.001f) hoodV++;
                        }
                    }
                    // 4) Hanging 3D braided drawstrings ('Baendel') + metallic aglets on front upper chest:
                    //    lively 0.055..0.085 m swing anchored cleanly at grommet root (g == 0)!
                    else if (wp.z > 0.08f && wp.y >= 1.18f && absX < 0.17f && g > 0.05f && (!isOpen || g >= 0.22f || wp.y >= 1.28f))
                    {
                        float s = Mathf.Clamp01((g - 0.10f) / 0.90f);
                        maxDist = Mathf.Lerp(0.022f, 0.085f, Mathf.Pow(s, 0.80f));
                        backstop = 0.004f;
                        if (maxDist >= 0.001f) drawV++;
                    }
                    // 5) Oversized torso, pockets, zipper & ribbed bottom hem:
                    else if (absX < 0.34f && wp.y < (isOpen ? 1.30f : 1.19f))
                    {
                        if (g > 0.015f)
                        {
                            if (!isOpen)
                            {
                                // Closed hoodie: oversized torso & ribbed bottom hem (0.025..0.072 m, backstop 0.003..0.008 m)
                                float s = Mathf.Clamp01(g / 0.84f);
                                maxDist = Mathf.Lerp(0.025f, 0.072f, s) * Mathf.Clamp01(s / 0.16f);
                                backstop = Mathf.Lerp(0.003f, 0.008f, s);
                            }
                            else
                            {
                                // Open hoodie: outer open front panels/flaps & tails (0.055..0.118 m, backstop 0.004..0.010 m)
                                float s = Mathf.Clamp01(g);
                                maxDist = Mathf.Lerp(0.028f, 0.118f, s) * Mathf.Clamp01(s / 0.14f);
                                backstop = Mathf.Lerp(0.004f, 0.010f, s);
                            }
                        }
                    }
                }

                if (maxDist < 0.001f)
                {
                    coeffs[i].maxDistance = 0f;
                    coeffs[i].collisionSphereDistance = float.MaxValue;
                    pinned++;
                }
                else
                {
                    coeffs[i].maxDistance = maxDist;
                    coeffs[i].collisionSphereDistance = backstop;
                    freeV++;
                    if (maxDist > actualMaxDist) actualMaxDist = maxDist;
                    if (backstop < minBackstop) minBackstop = backstop;
                    if (backstop > maxBackstop) maxBackstop = backstop;
                }
            }

            cloth.coefficients = coeffs;
            ApplyBmxClothSolverSettings(cloth, bendingStiffness: isOpen ? 0.36f : 0.42f, damping: 0.10f);

            var verifyCoeffs = cloth.coefficients;
            if (verifyCoeffs == null || verifyCoeffs.Length != clothVerts.Length)
                throw new InvalidOperationException($"Cloth coefficient length mismatch on {itemName}: {verifyCoeffs?.Length ?? 0} vs {clothVerts.Length}");
            if (freeV < 500 || pinned < 300)
                throw new InvalidOperationException($"Cloth weight distribution invalid on {itemName}: pinned={pinned}, free={freeV}");

            Debug.Log(
                $"[LuukeZipHoodiePackBuilder] Native Cloth '{itemName}': srcVerts={srcMesh.vertexCount}, clothVerts={clothVerts.Length}, " +
                $"pinned={pinned}, free={freeV} (drawstrings={drawV}, hood={hoodV}, sleeves={sleeveV}, tee={teeV}), " +
                $"maxDist={actualMaxDist:F4}m, backstop=[{minBackstop:F4}..{maxBackstop:F4}]m, " +
                $"space={spaceName}(err={spaceErr:F5}m), wpBounds=X[{bMin.x:F3}..{bMax.x:F3}] Y[{bMin.y:F3}..{bMax.y:F3}] Z[{bMin.z:F3}..{bMax.z:F3}]");

            return new ClothTelemetry
            {
                ItemName = itemName,
                SrcVerts = srcMesh.vertexCount,
                ClothVerts = clothVerts.Length,
                PinnedVerts = pinned,
                FreeVerts = freeV,
                DrawstringVerts = drawV,
                HoodFreeVerts = hoodV,
                SleeveFreeVerts = sleeveV,
                UndershirtFreeVerts = teeV,
                MaxDist = actualMaxDist,
                MinBackstop = minBackstop,
                MaxBackstop = maxBackstop,
                BoundsMin = bMin,
                BoundsMax = bMax,
                SpaceName = spaceName,
                SpaceMeanErr = spaceErr,
            };
        }

        private static void ApplyBmxClothSolverSettings(UnityEngine.Cloth cloth, float bendingStiffness, float damping)
        {
            cloth.enabled = true;
            cloth.useGravity = true;
            cloth.enableContinuousCollision = true;
            cloth.useVirtualParticles = 1.0f;
            cloth.clothSolverFrequency = 120f;
            cloth.stretchingStiffness = 0.92f;
            cloth.bendingStiffness = bendingStiffness;
            cloth.damping = damping;
            cloth.worldVelocityScale = 0.55f;
            cloth.worldAccelerationScale = 0.40f;
            cloth.externalAcceleration = new Vector3(0f, 0f, -0.6f);
            cloth.randomAcceleration = new Vector3(1.8f, 0.8f, 2.0f);
            cloth.friction = 0.35f;
            cloth.sleepThreshold = 0.005f;
        }

        private static void ResolveClothRootPositions(
            SkinnedMeshRenderer smr,
            Vector3[] clothVerts,
            string label,
            out Vector3[] bakedRootVerts,
            out Vector3[] clothRootVerts,
            out Vector3 boundsMin,
            out Vector3 boundsMax,
            out string chosenSpace,
            out float chosenMeanErr)
        {
            var baked = new Mesh();
            smr.BakeMesh(baked);
            Vector3[] bv = baked.vertices;
            UnityEngine.Object.DestroyImmediate(baked);

            bakedRootVerts = new Vector3[bv.Length];
            for (int j = 0; j < bv.Length; j++)
                bakedRootVerts[j] = smr.transform.TransformPoint(bv[j]);

            var candidates = new List<(string name, Matrix4x4 mat)>
            {
                ("smr.localToWorld", smr.transform.localToWorldMatrix),
                ("identity", Matrix4x4.identity),
            };
            if (smr.rootBone != null)
            {
                candidates.Add(("rootBone.TRS_Unscaled", Matrix4x4.TRS(smr.rootBone.position, smr.rootBone.rotation, Vector3.one)));
                candidates.Add(("rootBone.localToWorld", smr.rootBone.localToWorldMatrix));
            }

            int sampleCount = Mathf.Min(64, clothVerts.Length);
            int step = Mathf.Max(1, clothVerts.Length / sampleCount);

            chosenSpace = "smr.localToWorld";
            Matrix4x4 chosenMat = smr.transform.localToWorldMatrix;
            chosenMeanErr = float.MaxValue;

            var diag = new List<string>();
            foreach (var cand in candidates)
            {
                float sumErr = 0f;
                int n = 0;
                for (int i = 0; i < clothVerts.Length; i += step)
                {
                    Vector3 p = cand.mat.MultiplyPoint3x4(clothVerts[i]);
                    float minSq = float.MaxValue;
                    for (int j = 0; j < bakedRootVerts.Length; j++)
                    {
                        float sq = (p - bakedRootVerts[j]).sqrMagnitude;
                        if (sq < minSq) minSq = sq;
                    }
                    sumErr += Mathf.Sqrt(minSq);
                    n++;
                }
                float meanErr = n > 0 ? sumErr / n : float.MaxValue;
                diag.Add($"{cand.name}={meanErr:F5}m");
                if (meanErr < chosenMeanErr)
                {
                    chosenMeanErr = meanErr;
                    chosenSpace = cand.name;
                    chosenMat = cand.mat;
                }
            }

            Debug.Log($"[ClothSpaceCheck] {label}: smrLocalRot={smr.transform.localRotation.eulerAngles:F1}, rootBone={smr.rootBone?.name ?? "null"} -> {string.Join(", ", diag)} => CHOSEN={chosenSpace}");
            if (chosenMeanErr > 0.008f)
                throw new InvalidOperationException($"[ClothSpaceCheck] Failed to align cloth.vertices to baked mesh on {label}! Best error={chosenMeanErr:F4}m ({string.Join(", ", diag)})");

            clothRootVerts = new Vector3[clothVerts.Length];
            boundsMin = new Vector3(float.MaxValue, float.MaxValue, float.MaxValue);
            boundsMax = new Vector3(float.MinValue, float.MinValue, float.MinValue);
            for (int i = 0; i < clothVerts.Length; i++)
            {
                Vector3 wp = chosenMat.MultiplyPoint3x4(clothVerts[i]);
                clothRootVerts[i] = wp;
                boundsMin = Vector3.Min(boundsMin, wp);
                boundsMax = Vector3.Max(boundsMax, wp);
            }
        }

        private static Color SampleNearestVertexColor(Vector3 wp, Vector3[] bakedRootVerts, Color[] srcColors)
        {
            float bestSq = float.MaxValue;
            int bestIdx = 0;
            for (int j = 0; j < bakedRootVerts.Length; j++)
            {
                float sq = (wp - bakedRootVerts[j]).sqrMagnitude;
                if (sq < bestSq)
                {
                    bestSq = sq;
                    bestIdx = j;
                }
            }

            const float seamSq = 0.0005f * 0.0005f;
            float tolSq = bestSq + seamSq;
            Color acc = Color.clear;
            int cnt = 0;
            for (int j = 0; j < bakedRootVerts.Length; j++)
            {
                float sq = (wp - bakedRootVerts[j]).sqrMagnitude;
                if (sq <= tolSq)
                {
                    acc += srcColors[j];
                    cnt++;
                }
            }
            return cnt > 0 ? acc / cnt : srcColors[bestIdx];
        }

        // =========================================================================
        // MATERIALS (MG_Clothing, metallic remap 0..1 for zipper/grommets/aglets, double-sided!)
        // =========================================================================
        private static Material MakeHoodieMat(HoodieSpec spec, Material templateMat, Shader fallbackShader)
        {
            string path = $"{MatDir}/{spec.MatName}.mat";
            if (AssetDatabase.LoadAssetAtPath<Material>(path) != null)
                AssetDatabase.DeleteAsset(path);

            var mat = templateMat != null
                ? new Material(templateMat) { name = spec.MatName }
                : new Material(fallbackShader) { name = spec.MatName };
            AssetDatabase.CreateAsset(mat, path);

            // Clear all leaked template maps!
            if (mat.HasProperty("_DetailMap")) mat.SetTexture("_DetailMap", null);
            if (mat.HasProperty("_StickerMap")) mat.SetTexture("_StickerMap", null);
            if (mat.HasProperty("_EmissiveColorMap")) mat.SetTexture("_EmissiveColorMap", null);

            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", Color.white);
            if (mat.HasProperty("_Color")) mat.SetColor("_Color", Color.white);
            if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", 0f);
            if (mat.HasProperty("_MetallicRemapMin")) mat.SetFloat("_MetallicRemapMin", 0f);
            if (mat.HasProperty("_MetallicRemapMax")) mat.SetFloat("_MetallicRemapMax", 1f);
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

            // Double-sided rendering for open flaps, hood lining & billowing bottom rib hem!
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
        // HDRP STUDIO VERIFICATION SHEET, CLOTH WEIGHT HEATMAP, COVER & 6 ICONS
        // =========================================================================
        private static void RenderHdrpVerifyHeatmapsAndIcons(Dictionary<string, GameObject> prefabs)
        {
            Scene previewScene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            SetupNeutralStudioLighting(previewScene);

            var skelAsset = AssetDatabase.LoadAssetAtPath<GameObject>($"{SdkHumanDir}/Skeleton.fbx");
            var bodyAsset = AssetDatabase.LoadAssetAtPath<GameObject>($"{SdkHumanDir}/SM_Body_01.fbx");
            var bustAsset = AssetDatabase.LoadAssetAtPath<GameObject>($"{SdkHumanDir}/Matt_Bust.fbx");
            var pantsAsset = AssetDatabase.LoadAssetAtPath<GameObject>($"{SdkHumanDir}/Human_Pants_Punch_WC.fbx");
            var shoesAsset = AssetDatabase.LoadAssetAtPath<GameObject>($"{SdkHumanDir}/Dak_Shoes.fbx");

            var bodyMat = AssetDatabase.LoadAssetAtPath<Material>("Assets/LuukeCharacter/Materials/Luuke_Body_Mat.mat") ?? MakeNeutralPreviewMat(new Color(0.80f, 0.64f, 0.53f));
            var bustMat = AssetDatabase.LoadAssetAtPath<Material>("Assets/LuukeCharacter/Materials/Luuke_Bust_Mat.mat") ?? MakeNeutralPreviewMat(new Color(0.80f, 0.64f, 0.53f));
            var pantsMat = AssetDatabase.LoadAssetAtPath<Material>("Assets/LuukeCharacter/Materials/Luuke_Pants_Mat.mat") ?? MakeNeutralPreviewMat(new Color(0.24f, 0.25f, 0.27f));
            var shoesMat = AssetDatabase.LoadAssetAtPath<Material>("Assets/LuukeCharacter/Materials/Luuke_Shoes_Mat.mat") ?? MakeNeutralPreviewMat(new Color(0.10f, 0.10f, 0.11f));

            var skelInst = (GameObject)PrefabUtility.InstantiatePrefab(skelAsset, previewScene);
            skelInst.name = "MasterSkeleton";
            skelInst.transform.position = Vector3.zero;
            skelInst.transform.rotation = Quaternion.identity;
            skelInst.transform.localScale = Vector3.one;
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
                foreach (var r in inst.GetComponentsInChildren<Renderer>(true))
                {
                    if (overrideMat != null)
                        r.sharedMaterials = new[] { overrideMat };
                }
                return inst;
            }

            var bodyInst = SpawnBound(bodyAsset, "Preview_Body", bodyMat);
            var bustInst = SpawnBound(bustAsset, "Preview_Bust", bustMat);
            var pantsInst = SpawnBound(pantsAsset, "Preview_Pants", pantsMat);
            var shoesInst = SpawnBound(shoesAsset, "Preview_Shoes", shoesMat);

            // Build ground-truth Cloth heatmaps directly from saved prefab UnityEngine.Cloth coefficients!
            var closedHeatmapMesh = BuildClothHeatmapMeshFromPrefab(prefabs["Human_Shirt_Luuke_ZipHoodie_Grey"], refMaxDist: 0.085f);
            var openHeatmapMesh = BuildClothHeatmapMeshFromPrefab(prefabs["Human_Shirt_Luuke_ZipHoodieOpen_Black"], refMaxDist: 0.118f);
            var heatmapTex = CreateHeatmapGradientTexture();
            var heatmapMat = MakeHeatmapMaterial(heatmapTex);
            var darkNeutralMat = MakeNeutralPreviewMat(new Color(0.20f, 0.21f, 0.23f));

            var hoodieInstances = new Dictionary<string, GameObject>(StringComparer.OrdinalIgnoreCase);
            foreach (var spec in Items)
            {
                var inst = (GameObject)PrefabUtility.InstantiatePrefab(prefabs[spec.Name], previewScene);
                inst.name = spec.Name;
                inst.transform.position = Vector3.zero;
                inst.transform.rotation = Quaternion.identity;
                inst.transform.localScale = Vector3.one;
                foreach (var c in inst.GetComponentsInChildren<UnityEngine.Cloth>(true))
                    c.enabled = false;
                RebindSkinnedMeshToSkeleton(inst, masterBones);
                inst.SetActive(false);
                hoodieInstances[spec.Name] = inst;
            }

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
                        cullGarments.Add(new ClothingCullingController.Garment { owner = hoodieInstances[spec.Name], profile = cp });
                }
            }
            cullingCtrl.Configure(targets, cullGarments.ToArray());

            void ApplyPose(bool relaxed)
            {
                foreach (var kv in restRotations)
                    kv.Key.localRotation = kv.Value;

                if (relaxed)
                {
                    void RotateBoneWorld(string name, Vector3 worldAxis, float deg)
                    {
                        if (masterBones.TryGetValue(name, out var b))
                            b.rotation = Quaternion.AngleAxis(deg, worldAxis.normalized) * b.rotation;
                    }
                    RotateBoneWorld("mixamorig:LeftShoulder",  Vector3.forward,  6f);
                    RotateBoneWorld("mixamorig:RightShoulder", Vector3.forward, -6f);
                    RotateBoneWorld("mixamorig:LeftArm",       Vector3.forward,  52f);
                    RotateBoneWorld("mixamorig:RightArm",      Vector3.forward, -52f);
                    RotateBoneWorld("mixamorig:LeftForeArm",   Vector3.up,       10f);
                    RotateBoneWorld("mixamorig:RightForeArm",  Vector3.up,      -10f);
                }
            }

            void ShowOnlyHoodie(string name)
            {
                foreach (var kv in hoodieInstances)
                    kv.Value.SetActive(kv.Key.Equals(name, StringComparison.OrdinalIgnoreCase));
                cullingCtrl.Refresh();
            }

            Color studioBg = new Color(0.22f, 0.24f, 0.27f, 1f);
            ApplyPose(relaxed: true);

            // =================================================================
            // VERIFY SHEET: 4 cols x 3 rows (hdrp_zip_hoodie_verify.png)
            // Row 2 (top):    Closed Black (Front/Back) | Closed Grey (Front/Back)
            // Row 1 (middle): Closed Green (Front/Back) | Open Black (Front/3/4)
            // Row 0 (bottom): Open Grey (Front/3/4)     | Open Green (Front) + Macro Zipper/Grommet/Drawstring Close-Up!
            // =================================================================
            {
                int pw = 480, ph = 540;
                var sheet = new Texture2D(pw * 4, ph * 3, TextureFormat.RGB24, false);

                void BlitPanel(int col, int rowFromBottom, Texture2D tex)
                {
                    sheet.SetPixels(col * pw, rowFromBottom * ph, pw, ph, tex.GetPixels());
                    UnityEngine.Object.DestroyImmediate(tex);
                }

                // Top Row (row=2): Closed Black Front/Back + Closed Grey Front/Back
                ShowOnlyHoodie("Human_Shirt_Luuke_ZipHoodie_Black");
                BlitPanel(0, 2, RenderCameraToTex(new Vector3(0.20f, 1.19f,  1.58f), new Vector3(0f, 1.13f, 0f), 36f, pw, ph, studioBg, false));
                BlitPanel(1, 2, RenderCameraToTex(new Vector3(-0.22f, 1.19f, -1.58f), new Vector3(0f, 1.13f, 0f), 36f, pw, ph, studioBg, false));
                ShowOnlyHoodie("Human_Shirt_Luuke_ZipHoodie_Grey");
                BlitPanel(2, 2, RenderCameraToTex(new Vector3(0.20f, 1.19f,  1.58f), new Vector3(0f, 1.13f, 0f), 36f, pw, ph, studioBg, false));
                BlitPanel(3, 2, RenderCameraToTex(new Vector3(-0.22f, 1.19f, -1.58f), new Vector3(0f, 1.13f, 0f), 36f, pw, ph, studioBg, false));

                // Middle Row (row=1): Closed Green Front/Back + Open Black Front/3/4
                ShowOnlyHoodie("Human_Shirt_Luuke_ZipHoodie_Green");
                BlitPanel(0, 1, RenderCameraToTex(new Vector3(0.20f, 1.19f,  1.58f), new Vector3(0f, 1.13f, 0f), 36f, pw, ph, studioBg, false));
                BlitPanel(1, 1, RenderCameraToTex(new Vector3(-0.22f, 1.19f, -1.58f), new Vector3(0f, 1.13f, 0f), 36f, pw, ph, studioBg, false));
                ShowOnlyHoodie("Human_Shirt_Luuke_ZipHoodieOpen_Black");
                BlitPanel(2, 1, RenderCameraToTex(new Vector3(0.00f, 1.19f,  1.58f), new Vector3(0f, 1.13f, 0f), 36f, pw, ph, studioBg, false));
                BlitPanel(3, 1, RenderCameraToTex(new Vector3(0.76f, 1.20f,  1.36f), new Vector3(0f, 1.13f, 0f), 36f, pw, ph, studioBg, false));

                // Bottom Row (row=0): Open Grey Front/3/4 + Open Green 3/4 + Macro Hardware Close-Up (Zipper/Grommets/Drawstrings/Aglets)
                ShowOnlyHoodie("Human_Shirt_Luuke_ZipHoodieOpen_Grey");
                BlitPanel(0, 0, RenderCameraToTex(new Vector3(0.00f, 1.19f,  1.58f), new Vector3(0f, 1.13f, 0f), 36f, pw, ph, studioBg, false));
                BlitPanel(1, 0, RenderCameraToTex(new Vector3(0.76f, 1.20f,  1.36f), new Vector3(0f, 1.13f, 0f), 36f, pw, ph, studioBg, false));
                ShowOnlyHoodie("Human_Shirt_Luuke_ZipHoodieOpen_Green");
                BlitPanel(2, 0, RenderCameraToTex(new Vector3(0.62f, 1.20f,  1.44f), new Vector3(0f, 1.13f, 0f), 36f, pw, ph, studioBg, false));
                ShowOnlyHoodie("Human_Shirt_Luuke_ZipHoodie_Grey");
                BlitPanel(3, 0, RenderCameraToTex(new Vector3(0.10f, 1.32f,  0.58f), new Vector3(0.00f, 1.28f, 0.08f), 30f, pw, ph, studioBg, false));

                sheet.Apply();
                string outPath = Path.Combine(ExportRoot, "hdrp_zip_hoodie_verify.png");
                File.WriteAllBytes(outPath, sheet.EncodeToPNG());
                UnityEngine.Object.DestroyImmediate(sheet);
                Debug.Log($"[LuukeZipHoodiePackBuilder] Rendered -> {outPath}");
            }

            // =================================================================
            // NATIVE UNITYENGINE.CLOTH WEIGHT HEATMAP SHEET (hdrp_zip_hoodie_cloth_heatmap.png)
            // Top Row:    Closed ZipHoodie [Front | 3/4 | Back (Hood) | T-Pose Sleeves & Ribbed Cuffs]
            // Bottom Row: Open ZipHoodie   [Front | 3/4 | Back (Hood) | Chest Close-Up (Drawstrings + Inner Tee + Open Flaps)]
            // =================================================================
            {
                int pw = 512, ph = 560, legendH = 20;
                var sheet = new Texture2D(pw * 4, ph * 2 + legendH, TextureFormat.RGB24, false);
                Color hmBg = new Color(0.11f, 0.12f, 0.14f, 1f);

                var origPantsMats = pantsInst.GetComponentInChildren<Renderer>(true).sharedMaterials;
                pantsInst.GetComponentInChildren<Renderer>(true).sharedMaterials = new[] { darkNeutralMat };

                void RenderHeatmapRow(string itemName, Mesh hmMesh, int rowY, bool isOpenRow)
                {
                    ShowOnlyHoodie(itemName);
                    var smr = hoodieInstances[itemName].GetComponentInChildren<SkinnedMeshRenderer>(true);
                    var origMesh = smr.sharedMesh;
                    var origMats = smr.sharedMaterials;
                    smr.sharedMesh = hmMesh;
                    smr.sharedMaterials = new[] { heatmapMat };

                    ApplyPose(relaxed: true);
                    var p0 = RenderCameraToTex(new Vector3(0.00f, 1.18f,  1.56f), new Vector3(0f, 1.12f, 0f), 36f, pw, ph, hmBg, false);
                    var p1 = RenderCameraToTex(new Vector3(0.86f, 1.18f,  1.28f), new Vector3(0f, 1.12f, 0f), 36f, pw, ph, hmBg, false);
                    var p2 = RenderCameraToTex(new Vector3(0.00f, 1.18f, -1.56f), new Vector3(0f, 1.12f, 0f), 36f, pw, ph, hmBg, false);

                    Texture2D p3;
                    if (!isOpenRow)
                    {
                        ApplyPose(relaxed: false);
                        p3 = RenderCameraToTex(new Vector3(0.00f, 1.24f, 2.08f), new Vector3(0f, 1.20f, 0f), 40f, pw, ph, hmBg, false);
                    }
                    else
                    {
                        p3 = RenderCameraToTex(new Vector3(0.22f, 1.18f, 0.96f), new Vector3(0f, 1.14f, 0.04f), 34f, pw, ph, hmBg, false);
                    }

                    sheet.SetPixels(0 * pw, rowY, pw, ph, p0.GetPixels());
                    sheet.SetPixels(1 * pw, rowY, pw, ph, p1.GetPixels());
                    sheet.SetPixels(2 * pw, rowY, pw, ph, p2.GetPixels());
                    sheet.SetPixels(3 * pw, rowY, pw, ph, p3.GetPixels());

                    UnityEngine.Object.DestroyImmediate(p0);
                    UnityEngine.Object.DestroyImmediate(p1);
                    UnityEngine.Object.DestroyImmediate(p2);
                    UnityEngine.Object.DestroyImmediate(p3);

                    smr.sharedMesh = origMesh;
                    smr.sharedMaterials = origMats;
                }

                RenderHeatmapRow("Human_Shirt_Luuke_ZipHoodie_Grey", closedHeatmapMesh, legendH + ph, isOpenRow: false);
                RenderHeatmapRow("Human_Shirt_Luuke_ZipHoodieOpen_Black", openHeatmapMesh, legendH, isOpenRow: true);
                DrawHeatmapLegendStrip(sheet, legendH);
                sheet.Apply();

                pantsInst.GetComponentInChildren<Renderer>(true).sharedMaterials = origPantsMats;
                string hmOut = Path.Combine(ExportRoot, "hdrp_zip_hoodie_cloth_heatmap.png");
                File.WriteAllBytes(hmOut, sheet.EncodeToPNG());
                UnityEngine.Object.DestroyImmediate(sheet);
                Debug.Log($"[LuukeZipHoodiePackBuilder] Rendered Cloth Weight Heatmap -> {hmOut}");
            }

            // =================================================================
            // 1920x1080 STUDIO MOD.IO COVER
            // =================================================================
            {
                ApplyPose(relaxed: true);
                var cover = new Texture2D(1920, 1080, TextureFormat.RGB24, false);
                Color covBg1 = new Color(0.15f, 0.17f, 0.20f, 1f);
                Color covBg2 = new Color(0.18f, 0.20f, 0.24f, 1f);

                ShowOnlyHoodie("Human_Shirt_Luuke_ZipHoodieOpen_Black");
                var cLeft = RenderCameraToTex(new Vector3(0.62f, 1.17f, 1.50f), new Vector3(0f, 1.11f, 0f), 36f, 640, 1080, covBg1, false);

                ShowOnlyHoodie("Human_Shirt_Luuke_ZipHoodie_Grey");
                var cMid = RenderCameraToTex(new Vector3(-0.45f, 1.17f, 1.52f), new Vector3(0f, 1.11f, 0f), 36f, 640, 1080, covBg2, false);

                ShowOnlyHoodie("Human_Shirt_Luuke_ZipHoodieOpen_Green");
                var cTopR = RenderCameraToTex(new Vector3(0.55f, 1.20f, 1.26f), new Vector3(0f, 1.16f, 0f), 34f, 640, 540, covBg1, false);
                ShowOnlyHoodie("Human_Shirt_Luuke_ZipHoodie_Black");
                var cBotR = RenderCameraToTex(new Vector3(-0.48f, 1.20f, -1.32f), new Vector3(0f, 1.17f, 0f), 34f, 640, 540, covBg2, false);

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
                Debug.Log($"[LuukeZipHoodiePackBuilder] Rendered 1920x1080 cover -> {coverOut}");
            }

            // =================================================================
            // 6 TRANSPARENT 256x256 RGBA SHOP ICONS
            // =================================================================
            cullingCtrl.Restore();
            UnityEngine.Object.DestroyImmediate(cullingCtrl);
            bodyInst.SetActive(false);
            bustInst.SetActive(false);
            pantsInst.SetActive(false);
            shoesInst.SetActive(false);
            ApplyPose(relaxed: true);

            foreach (var spec in Items)
            {
                foreach (var kv in hoodieInstances) kv.Value.SetActive(kv.Key == spec.Name);
                Vector3 target = new Vector3(0f, 1.13f, 0f);
                Vector3 camPos = new Vector3(0.42f, 1.22f, 1.32f);
                var iconTex = RenderCameraToTex(camPos, target, 36f, 256, 256, new Color(0f, 0f, 0f, 0f), transparent: true);
                byte[] png = iconTex.EncodeToPNG();
                UnityEngine.Object.DestroyImmediate(iconTex);
                if (png.Length < 4000)
                    throw new InvalidOperationException($"[LuukeZipHoodiePackBuilder] Shop icon for '{spec.Name}' rendered blank ({png.Length} bytes)!");
                File.WriteAllBytes(Path.Combine(Path.GetFullPath(IconDir), $"{spec.Name}_Icon.png"), png);
                File.WriteAllBytes(Path.Combine(SourceRoot, "icons", $"{spec.Name}_Icon.png"), png);
            }
            Debug.Log($"[LuukeZipHoodiePackBuilder] Rendered {Items.Length} transparent 256x256 RGBA shop icons");

            UnityEngine.Object.DestroyImmediate(closedHeatmapMesh);
            UnityEngine.Object.DestroyImmediate(openHeatmapMesh);
            UnityEngine.Object.DestroyImmediate(heatmapMat);
            UnityEngine.Object.DestroyImmediate(heatmapTex);
            UnityEngine.Object.DestroyImmediate(darkNeutralMat);
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        }

        private static Mesh BuildClothHeatmapMeshFromPrefab(GameObject prefab, float refMaxDist)
        {
            var inst = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            inst.transform.position = Vector3.zero;
            inst.transform.rotation = Quaternion.identity;
            inst.transform.localScale = Vector3.one;
            try
            {
                var smr = inst.GetComponentInChildren<SkinnedMeshRenderer>(true);
                var cloth = inst.GetComponentInChildren<UnityEngine.Cloth>(true);
                if (smr == null || smr.sharedMesh == null || cloth == null)
                    throw new InvalidOperationException($"Missing SMR/Cloth on {prefab.name} for heatmap!");

                Vector3[] clothVerts = cloth.vertices;
                ClothSkinningCoefficient[] coeffs = cloth.coefficients;
                if (clothVerts.Length == 0 || coeffs.Length != clothVerts.Length)
                    throw new InvalidOperationException($"Invalid cloth vertices/coeffs on {prefab.name}: verts={clothVerts.Length}, coeffs={coeffs.Length}");

                ResolveClothRootPositions(
                    smr, clothVerts, prefab.name + "_Heatmap",
                    out Vector3[] bakedRootVerts,
                    out Vector3[] clothRootVerts,
                    out _, out _, out _, out _);

                Mesh hm = UnityEngine.Object.Instantiate(smr.sharedMesh);
                hm.hideFlags = HideFlags.HideAndDontSave;
                var uvs = new Vector2[bakedRootVerts.Length];
                for (int j = 0; j < bakedRootVerts.Length; j++)
                {
                    Vector3 p = bakedRootVerts[j];
                    float bestSq = float.MaxValue;
                    int bestIdx = 0;
                    for (int k = 0; k < clothRootVerts.Length; k++)
                    {
                        float sq = (p - clothRootVerts[k]).sqrMagnitude;
                        if (sq < bestSq)
                        {
                            bestSq = sq;
                            bestIdx = k;
                        }
                    }
                    float d = coeffs[bestIdx].maxDistance;
                    float u = d <= 0.0001f
                        ? 0.004f
                        : Mathf.Lerp(0.08f, 0.996f, Mathf.Clamp01(d / Mathf.Max(0.001f, refMaxDist)));
                    uvs[j] = new Vector2(u, 0.5f);
                }
                hm.uv = uvs;
                return hm;
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(inst);
            }
        }

        private static Texture2D CreateHeatmapGradientTexture()
        {
            var tex = new Texture2D(256, 4, TextureFormat.RGB24, false, false);
            tex.wrapMode = TextureWrapMode.Clamp;
            tex.filterMode = FilterMode.Bilinear;
            tex.hideFlags = HideFlags.HideAndDontSave;
            for (int x = 0; x < 256; x++)
            {
                Color c = EvaluateHeatmapColor(x / 255f);
                for (int y = 0; y < 4; y++)
                    tex.SetPixel(x, y, c);
            }
            tex.Apply();
            return tex;
        }

        private static Color EvaluateHeatmapColor(float u)
        {
            if (u < 0.045f) return new Color(0.10f, 0.24f, 0.80f);
            float t = Mathf.Clamp01((u - 0.06f) / 0.94f);
            if (t < 0.30f) return Color.Lerp(new Color(0.00f, 0.85f, 1.00f), new Color(0.12f, 0.92f, 0.32f), t / 0.30f);
            if (t < 0.62f) return Color.Lerp(new Color(0.12f, 0.92f, 0.32f), new Color(1.00f, 0.92f, 0.06f), (t - 0.30f) / 0.32f);
            if (t < 0.82f) return Color.Lerp(new Color(1.00f, 0.92f, 0.06f), new Color(1.00f, 0.48f, 0.02f), (t - 0.62f) / 0.20f);
            return Color.Lerp(new Color(1.00f, 0.48f, 0.02f), new Color(0.96f, 0.08f, 0.08f), (t - 0.82f) / 0.18f);
        }

        private static void DrawHeatmapLegendStrip(Texture2D sheet, int legendH)
        {
            int w = sheet.width;
            for (int x = 0; x < w; x++)
            {
                float u = x / (float)(w - 1);
                Color c = EvaluateHeatmapColor(u);
                for (int y = 0; y < legendH; y++)
                    sheet.SetPixel(x, y, y >= legendH - 2 ? new Color(0.05f, 0.05f, 0.06f) : c);
            }
        }

        private static Material MakeHeatmapMaterial(Texture2D gradTex)
        {
            var shader = Shader.Find("MGShaders/HDRP/Lit/MG_Clothing") ?? Shader.Find("HDRP/Lit") ?? Shader.Find("Standard");
            var m = new Material(shader) { hideFlags = HideFlags.HideAndDontSave };
            if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", Color.white);
            if (m.HasProperty("_Color")) m.SetColor("_Color", Color.white);
            if (m.HasProperty("_BaseColorMap")) m.SetTexture("_BaseColorMap", gradTex);
            if (m.HasProperty("_MainTex")) m.SetTexture("_MainTex", gradTex);
            if (m.HasProperty("_Metallic")) m.SetFloat("_Metallic", 0f);
            if (m.HasProperty("_MetallicRemapMin")) m.SetFloat("_MetallicRemapMin", 0f);
            if (m.HasProperty("_MetallicRemapMax")) m.SetFloat("_MetallicRemapMax", 0f);
            if (m.HasProperty("_Smoothness")) m.SetFloat("_Smoothness", 0.18f);
            if (m.HasProperty("_SmoothnessRemapMin")) m.SetFloat("_SmoothnessRemapMin", 0.18f);
            if (m.HasProperty("_SmoothnessRemapMax")) m.SetFloat("_SmoothnessRemapMax", 0.18f);
            if (m.HasProperty("_DoubleSidedEnable")) m.SetFloat("_DoubleSidedEnable", 1f);
            if (m.HasProperty("_DoubleSidedNormalMode")) m.SetFloat("_DoubleSidedNormalMode", 1f);
            if (m.HasProperty("_CullMode")) m.SetFloat("_CullMode", 0f);
            if (m.HasProperty("_CullModeForward")) m.SetFloat("_CullModeForward", 0f);
            m.EnableKeyword("_DOUBLESIDED_ON");
            return m;
        }

        // =========================================================================
        // POST-BUILD BUNDLE VERIFICATION (Native UnityEngine.Cloth + ZERO MashBoxCloth)
        // =========================================================================
        private static void VerifyBuiltBundlesContainCloth(string builtFolder)
        {
            var bundleFiles = Directory.GetFiles(builtFolder, "*.bundle", SearchOption.AllDirectories)
                .OrderBy(p => p.IndexOf("monoscripts", StringComparison.OrdinalIgnoreCase) >= 0 ? 0 : 1)
                .ThenBy(p => p, StringComparer.OrdinalIgnoreCase)
                .ToArray();
            if (bundleFiles.Length == 0)
                throw new InvalidOperationException($"No .bundle files found in {builtFolder}");

            var expectedMap = Items.ToDictionary(i => i.Name, i => i, StringComparer.OrdinalIgnoreCase);
            var verifiedItems = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var loadedBundles = new List<(string path, AssetBundle bundle)>();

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
                    int bundleClothPrefabs = 0;
                    foreach (var obj in all)
                    {
                        if (obj == null) continue;
                        string typeName = obj.GetType().FullName ?? obj.GetType().Name;
                        if (typeName.IndexOf("MashBoxCloth", StringComparison.OrdinalIgnoreCase) >= 0)
                            throw new InvalidOperationException($"FORBIDDEN MashBoxCloth asset '{obj.name}' ({typeName}) in {Path.GetFileName(bf)}!");

                        if (obj is GameObject go)
                        {
                            foreach (var comp in go.GetComponentsInChildren<Component>(true))
                            {
                                if (comp == null)
                                    throw new InvalidOperationException($"MissingScript found on '{go.name}' in {Path.GetFileName(bf)}!");
                                string ctn = comp.GetType().FullName ?? comp.GetType().Name;
                                if (ctn.IndexOf("MashBoxCloth", StringComparison.OrdinalIgnoreCase) >= 0)
                                    throw new InvalidOperationException($"FORBIDDEN MashBoxCloth component ({ctn}) on '{go.name}' in {Path.GetFileName(bf)}!");
                            }

                            if (expectedMap.TryGetValue(go.name, out var spec))
                            {
                                var assetCloth = go.GetComponentInChildren<UnityEngine.Cloth>(true);
                                if (assetCloth == null || !assetCloth.enabled)
                                    throw new InvalidOperationException($"Built bundle prefab '{go.name}' missing/disabled UnityEngine.Cloth!");

                                var inst = UnityEngine.Object.Instantiate(go);
                                try
                                {
                                    var instCloth = inst.GetComponentInChildren<UnityEngine.Cloth>(true);
                                    var verts = instCloth.vertices;
                                    var coeffs = instCloth.coefficients;
                                    if (verts == null || verts.Length == 0 || coeffs == null || coeffs.Length != verts.Length)
                                        throw new InvalidOperationException($"Bundle '{go.name}' invalid Cloth arrays: verts={verts?.Length ?? 0}, coeffs={coeffs?.Length ?? 0}");

                                    int pinned = 0, freeV = 0;
                                    float maxDist = 0f, minBackstop = float.MaxValue;
                                    for (int i = 0; i < coeffs.Length; i++)
                                    {
                                        if (coeffs[i].maxDistance <= 0.0001f) pinned++;
                                        else
                                        {
                                            freeV++;
                                            if (coeffs[i].maxDistance > maxDist) maxDist = coeffs[i].maxDistance;
                                            if (coeffs[i].collisionSphereDistance < minBackstop) minBackstop = coeffs[i].collisionSphereDistance;
                                        }
                                    }

                                    float minExpected = spec.IsOpen ? 0.095f : 0.060f;
                                    float maxExpected = spec.IsOpen ? 0.125f : 0.092f;
                                    if (freeV < 500 || pinned < 300 || maxDist < minExpected || maxDist > maxExpected)
                                        throw new InvalidOperationException($"Bundle '{go.name}' Cloth metrics out of range: verts={verts.Length}, pinned={pinned}, free={freeV}, maxDist={maxDist:F4}m");

                                    Debug.Log($"[BundleClothVerify] OK {go.name,-40} clothVerts={verts.Length,5} pinned={pinned,5} free={freeV,5} maxDist={maxDist:F4}m minBackstop={minBackstop:F4}m");
                                    verifiedItems.Add(go.name);
                                    bundleClothPrefabs++;
                                }
                                finally
                                {
                                    UnityEngine.Object.DestroyImmediate(inst);
                                }
                            }
                        }
                    }
                    Debug.Log($"[LuukeZipHoodiePackBuilder] Bundle verified: {Path.GetFileName(bf)} ({new FileInfo(bf).Length:N0} bytes, {all.Length} root assets, {bundleClothPrefabs} native Cloth prefabs)");
                }
            }
            finally
            {
                foreach (var (_, ab) in loadedBundles)
                    ab.Unload(true);
            }

            if (verifiedItems.Count != Items.Length)
                throw new InvalidOperationException($"Expected {Items.Length} native UnityEngine.Cloth prefabs in built bundles, verified {verifiedItems.Count}!");
            Debug.Log($"[LuukeZipHoodiePackBuilder] Serialized Bundle Native Cloth Check PASSED: {verifiedItems.Count}/{Items.Length} prefabs verified, ZERO MashBoxCloth!");
        }

        private static void LogPackTelemetry(List<GameObject> prefabs, Dictionary<string, ClothTelemetry> clothTel)
        {
            Debug.Log("[LuukeZipHoodiePackBuilder] === Per-Item Validation & Native Cloth Telemetry ===");
            long totalUniqueTexBytes = 0;
            var seenTex = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            int totalVerts = 0;
            foreach (var go in prefabs)
            {
                int vc = ContentValidationRules.CountVertices(go);
                if (vc <= 0) throw new InvalidOperationException($"Prefab '{go.name}' has 0 vertices!");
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
                string clothInfo = clothTel.TryGetValue(go.name, out var tInfo)
                    ? $"NvCloth(verts={tInfo.ClothVerts},pinned={tInfo.PinnedVerts},free={tInfo.FreeVerts},maxDist={tInfo.MaxDist:F4}m,bs=[{tInfo.MinBackstop:F4}..{tInfo.MaxBackstop:F4}]m,err={tInfo.SpaceMeanErr:F5}m)"
                    : "NvCloth=MISSING";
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
