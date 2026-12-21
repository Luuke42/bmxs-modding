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

namespace Luuke42.PaddedSkinny.Editor
{
    /// <summary>
    /// Stages, attaches genuine native UnityEngine.Cloth (NvCloth, ClassID 183) physics with
    /// anatomically calibrated ClothSkinningCoefficient (firm over knee/shin pads, natural on
    /// behind-knee/lower-calf/stacked ankle cuffs, pinned waist/hips/crotch) to all 3 padded
    /// skinny jeans colorways, renders HDRP studio verification sheet (Front/Side/Back + 94 deg
    /// bent-knee BMX pose) + Cloth weight heatmap + 1920x1080 cover + 3 transparent 256x256 RGBA
    /// shop icons, validates (ContentPackValidator: 0 Errors, 0 Warnings), builds Addressables
    /// bundles, verifies UnityEngine.Cloth serialization inside built bundles (ZERO MashBoxCloth /
    /// ZERO MissingScripts), and dual-installs byte-identically:
    ///   1. Human_Pants_Luuke_PaddedSkinny_Black
    ///   2. Human_Pants_Luuke_PaddedSkinny_Blue
    ///   3. Human_Pants_Luuke_PaddedSkinny_Grey
    /// </summary>
    public static class LuukePaddedSkinnyPackBuilder
    {
        private const string PackName = "LuukePaddedSkinnyPack";
        private const string SdkHumanDir = "Packages/com.mg.mashbox.sdk/Runtime/Characters/Human";
        private const string SdkCullingDir = "Packages/com.mg.mashbox.sdk/ContentTools/AnimationStudio/Defaults/Culling";
        private const string ClothingTemplatePath = "Packages/com.mg.mashbox.sdk/Shaders/HDRP/Lit/Clothing/Resources/MG_Clothing_Template.mat";

        private const string SourceRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/luuke-padded-skinny";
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

        private sealed class PantsSpec
        {
            public string Name;
            public string MatName;
            public string ColorKey;
            public string AlbFile;
            public string NrmFile;
            public string MaskFile;

            public PantsSpec(string name, string matName, string colorKey)
            {
                Name = name;
                MatName = matName;
                ColorKey = colorKey;
                AlbFile = $"padded_skinny_{colorKey}_alb.png";
                NrmFile = "padded_skinny_nrm.png";
                MaskFile = "padded_skinny_mask.png";
            }
        }

        private static readonly PantsSpec[] Items =
        {
            new PantsSpec("Human_Pants_Luuke_PaddedSkinny_Black", "Luuke_PaddedSkinny_Black_Mat", "black"),
            new PantsSpec("Human_Pants_Luuke_PaddedSkinny_Blue",  "Luuke_PaddedSkinny_Blue_Mat",  "blue"),
            new PantsSpec("Human_Pants_Luuke_PaddedSkinny_Grey",  "Luuke_PaddedSkinny_Grey_Mat",  "grey"),
        };

        private sealed class ClothTelemetry
        {
            public string ItemName;
            public int SrcVerts;
            public int ClothVerts;
            public int PinnedVerts;
            public int PadZoneVerts;
            public int LooseZoneVerts;
            public int FreeVerts;
            public float MaxDist;
            public float PadZoneMeanDist;
            public float MinBackstop;
            public float MaxBackstop;
            public Vector3 BoundsMin;
            public Vector3 BoundsMax;
            public string SpaceName;
            public float SpaceMeanErr;
        }

        [MenuItem("Tools/Luuke42/Build Luuke Padded Skinny Pack (3 Items + Native UnityEngine.Cloth)")]
        public static void BuildAndExportAll()
        {
            Debug.Log("[LuukePaddedSkinnyPackBuilder] === Starting AAA 3-Item LuukePaddedSkinnyPack Build (Native UnityEngine.Cloth / NvCloth) ===");
            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");

            EnsureDir(FbxDir);
            EnsureDir(TexDir);
            EnsureDir(MatDir);
            EnsureDir(PrefabDir);
            EnsureDir(IconDir);
            EnsureDir("Assets/Content");
            Directory.CreateDirectory(ExportRoot);
            Directory.CreateDirectory(Path.Combine(SourceRoot, "icons"));

            var keepFbx = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "PaddedSkinnyJeans.fbx" };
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

            // 1. Copy sculpted FBX & denim PBR maps from repo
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

            // 2. Configure textures strictly for ContentPackValidator (Albedo 1024, Normal 512, Mask 256)
            var configured = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var spec in Items)
            {
                if (configured.Add(spec.AlbFile))
                    ConfigureTexture($"{TexDir}/{spec.AlbFile}", isNormal: false, isSrgb: true, maxSize: 1024);
                if (configured.Add(spec.NrmFile))
                    ConfigureTexture($"{TexDir}/{spec.NrmFile}", isNormal: true, isSrgb: false, maxSize: 512);
                if (configured.Add(spec.MaskFile))
                    ConfigureTexture($"{TexDir}/{spec.MaskFile}", isNormal: false, isSrgb: false, maxSize: 256);
            }

            // 3. Configure FBX importer (Read/Write enabled for native UnityEngine.Cloth!)
            string fbxPath = $"{FbxDir}/PaddedSkinnyJeans.fbx";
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

            var pantsFbx = AssetDatabase.LoadAssetAtPath<GameObject>(fbxPath);
            if (pantsFbx == null) throw new InvalidOperationException("Failed to load PaddedSkinnyJeans.fbx!");

            // 4. Create 3 MG_Clothing HDRP materials (_MetallicRemapMax = 1 for rivets/button, double-sided!)
            var templateMat = AssetDatabase.LoadAssetAtPath<Material>(ClothingTemplatePath);
            var clothingShader = Shader.Find("MGShaders/HDRP/Lit/MG_Clothing");
            if (templateMat == null && clothingShader == null)
                throw new InvalidOperationException("Neither MG_Clothing_Template.mat nor shader MGShaders/HDRP/Lit/MG_Clothing found!");

            var itemMats = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            foreach (var spec in Items)
                itemMats[spec.Name] = MakePantsMat(spec, templateMat, clothingShader);
            AssetDatabase.SaveAssets();

            // 5. Create all 3 prefabs with genuine native UnityEngine.Cloth (NvCloth, ClassID 183) + ClothingClipSettings
            var prefabs = new List<GameObject>();
            var prefabMap = new Dictionary<string, GameObject>(StringComparer.OrdinalIgnoreCase);
            var clothTelemetry = new Dictionary<string, ClothTelemetry>(StringComparer.OrdinalIgnoreCase);

            foreach (var spec in Items)
            {
                var instance = (GameObject)PrefabUtility.InstantiatePrefab(pantsFbx);
                instance.name = spec.Name;
                instance.transform.position = Vector3.zero;
                instance.transform.rotation = Quaternion.identity;
                instance.transform.localScale = Vector3.one;

                foreach (var anim in instance.GetComponentsInChildren<Animator>(true))
                    UnityEngine.Object.DestroyImmediate(anim);

                var smr = instance.GetComponentInChildren<SkinnedMeshRenderer>(true);
                if (smr == null || smr.sharedMesh == null)
                    throw new InvalidOperationException($"No SkinnedMeshRenderer/mesh inside {pantsFbx.name}");

                smr.transform.localScale = Vector3.one;
                smr.sharedMaterials = new[] { itemMats[spec.Name] };
                smr.updateWhenOffscreen = true;
                smr.SetPropertyBlock(null);

                clothTelemetry[spec.Name] = AttachNativePantsCloth(smr, spec.Name);

                var clip = instance.GetComponent<ClothingClipSettings>();
                if (clip == null) clip = instance.AddComponent<ClothingClipSettings>();
                clip.clipType = ClothingClipType.LongPants;
                clip.disableFeatures = CharacterFeatureFlags.None;

                string prefabPath = $"{PrefabDir}/{spec.Name}.prefab";
                var saved = PrefabUtility.SaveAsPrefabAsset(instance, prefabPath);
                UnityEngine.Object.DestroyImmediate(instance);

                if (saved == null) throw new InvalidOperationException($"Failed to save prefab: {prefabPath}");
                prefabs.Add(saved);
                prefabMap[spec.Name] = saved;
            }
            AssetDatabase.SaveAssets();

            // 6. Render HDRP Verification Sheet (Standing + 94 deg Bent-Knee) + Cloth Heatmap + Cover + 3 Shop Icons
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
            pack.summary = "Padded BMX skinny jeans pack (3 items + icons) with native UnityEngine.Cloth (NvCloth) physics: sculpted 3D knee/shin pads underneath snug 5-pocket stretch denim across Charcoal Black, Indigo Blue & Washed Ash Grey.";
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
                    Debug.LogError($"[LuukePaddedSkinnyValidator ERROR] {iss.message}");
                }
                else if (iss.severity == ContentPackValidator.Severity.Warning)
                {
                    warnCount++;
                    Debug.LogWarning($"[LuukePaddedSkinnyValidator WARN] {iss.message}");
                }
                else
                {
                    Debug.Log($"[LuukePaddedSkinnyValidator INFO] {iss.message}");
                }
            }

            LogPackTelemetry(prefabs, clothTelemetry);

            if (errCount > 0 || warnCount > 0)
                throw new InvalidOperationException($"ContentPackValidator reported {errCount} error(s), {warnCount} warning(s). Aborting build.");
            Debug.Log($"[LuukePaddedSkinnyPackBuilder] ContentPackValidator PASSED with {errCount} Errors, {warnCount} Warnings!");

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

            // 10. Verify native UnityEngine.Cloth serialized cleanly inside built bundles
            string builtFolder = Path.Combine(ExportRoot, PackName);
            if (!Directory.Exists(builtFolder))
                throw new DirectoryNotFoundException($"Expected Addressables build output missing: {builtFolder}");
            VerifyBuiltBundlesContainCloth(builtFolder);

            // 11. Dual-install byte-identically to BOTH Steam & Documents custom folders!
            foreach (var dstDir in new[] { SteamInstallDir, DocsInstallDir })
            {
                if (Directory.Exists(dstDir)) Directory.Delete(dstDir, true);
                CopyDirectoryRecursive(builtFolder, dstDir);
                Debug.Log($"[LuukePaddedSkinnyPackBuilder] Installed {PackName} -> {dstDir}");
            }

            Debug.Log("[LuukePaddedSkinnyPackBuilder] === BUILD, VALIDATION, NATIVE CLOTH VERIFICATION & DUAL-INSTALL COMPLETE ===");
        }

        // =========================================================================
        // NATIVE UNITYENGINE.CLOTH (NvCloth, ClassID 183) FOR PADDED SKINNY JEANS
        // =========================================================================
        private static ClothTelemetry AttachNativePantsCloth(SkinnedMeshRenderer smr, string itemName)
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
                Debug.LogWarning($"[LuukePaddedSkinnyPackBuilder] {itemName} has no linear vertex colors; using spatial fallback.");

            var coeffs = new ClothSkinningCoefficient[clothVerts.Length];
            int pinned = 0, freeV = 0, padZone = 0, looseZone = 0;
            float padDistSum = 0f;
            float actualMaxDist = 0f;
            float minBackstop = float.MaxValue;
            float maxBackstop = 0f;

            for (int i = 0; i < clothVerts.Length; i++)
            {
                Vector3 wp = clothRootVerts[i];
                Color avgCol = hasColors ? SampleNearestVertexColor(wp, bakedRootVerts, srcColors) : Color.black;
                float g = hasColors ? Mathf.Clamp01(avgCol.g) : 0f;

                float maxDist = 0f;
                float backstop = float.MaxValue;

                // Waistband, belt loops, waist button, hips, seat & crotch strictly pinned (g <= 0.02 or wp.y >= 0.74)!
                if (wp.y < 0.74f && g > 0.02f)
                {
                    // Col.g = 0.15..0.32 (firm knee/shin pad zones) -> 0.0098..0.0180 m
                    // Col.g = 0.45..0.80 (behind-knee/lower-calf/stacked ankles) -> 0.0246..0.0440 m
                    // Tight backstop 0.002..0.005 m!
                    float t = Mathf.Clamp01(g / 0.80f);
                    float feather = Mathf.Clamp01(g / 0.10f);
                    maxDist = Mathf.Lerp(0.004f, 0.044f, Mathf.Pow(t, 1.15f)) * feather;
                    backstop = Mathf.Lerp(0.002f, 0.005f, t);

                    if (g >= 0.14f && g <= 0.34f)
                    {
                        padZone++;
                        padDistSum += maxDist;
                    }
                    else if (g >= 0.42f)
                    {
                        looseZone++;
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
            ApplyBmxClothSolverSettings(cloth, bendingStiffness: 0.52f, damping: 0.13f);

            var check = cloth.coefficients;
            if (check == null || check.Length != clothVerts.Length)
                throw new InvalidOperationException($"Cloth coefficient mismatch on {itemName}");
            if (freeV < 400 || pinned < 400)
                throw new InvalidOperationException($"Cloth weight distribution invalid on {itemName}: pinned={pinned}, free={freeV}");

            float padMean = padZone > 0 ? padDistSum / padZone : 0f;
            Debug.Log(
                $"[LuukePaddedSkinnyPackBuilder] Native Cloth '{itemName}': srcVerts={srcMesh.vertexCount}, clothVerts={clothVerts.Length}, " +
                $"pinned={pinned}, free={freeV} (padFirm={padZone} mean={padMean:F4}m, looseCalfAnkle={looseZone}), " +
                $"maxDist={actualMaxDist:F4}m, backstop=[{minBackstop:F4}..{maxBackstop:F4}]m, " +
                $"space={spaceName}(err={spaceErr:F5}m), wpBounds=X[{bMin.x:F3}..{bMax.x:F3}] Y[{bMin.y:F3}..{bMax.y:F3}] Z[{bMin.z:F3}..{bMax.z:F3}]");

            return new ClothTelemetry
            {
                ItemName = itemName,
                SrcVerts = srcMesh.vertexCount,
                ClothVerts = clothVerts.Length,
                PinnedVerts = pinned,
                PadZoneVerts = padZone,
                LooseZoneVerts = looseZone,
                FreeVerts = freeV,
                MaxDist = actualMaxDist,
                PadZoneMeanDist = padMean,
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
                throw new InvalidOperationException($"[ClothSpaceCheck] Failed to align cloth.vertices on {label}! Best error={chosenMeanErr:F4}m ({string.Join(", ", diag)})");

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
        // MATERIALS (MG_Clothing, metallic remap 0..1 for rivets/button, double-sided!)
        // =========================================================================
        private static Material MakePantsMat(PantsSpec spec, Material templateMat, Shader fallbackShader)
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
        // HDRP VERIFICATION SHEET (STANDING + 94 DEG BENT KNEE), HEATMAP, COVER & ICONS
        // =========================================================================
        private static void RenderHdrpVerifyHeatmapsAndIcons(Dictionary<string, GameObject> prefabs)
        {
            Scene previewScene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            SetupNeutralStudioLighting(previewScene);

            var bodyAsset = AssetDatabase.LoadAssetAtPath<GameObject>($"{SdkHumanDir}/SM_Body_01.fbx");
            var shoesAsset = AssetDatabase.LoadAssetAtPath<GameObject>($"{SdkHumanDir}/Dak_Shoes.fbx");

            var bodyMat = AssetDatabase.LoadAssetAtPath<Material>("Assets/LuukeCharacter/Materials/Luuke_Body_Mat.mat") ?? MakeNeutralPreviewMat(new Color(0.80f, 0.64f, 0.53f));
            var shoesMat = AssetDatabase.LoadAssetAtPath<Material>("Assets/LuukeCharacter/Materials/Luuke_Shoes_Mat.mat") ?? MakeNeutralPreviewMat(new Color(0.11f, 0.11f, 0.12f));

            // Use SM_Body_01.fbx directly as master skeleton (matching LuukeCharacterPackBuilder!) so 100% of body bones move in lockstep in 94 deg bent-knee pose!
            var bodyInst = (GameObject)PrefabUtility.InstantiatePrefab(bodyAsset, previewScene);
            bodyInst.name = "Preview_Body_Master";
            bodyInst.transform.position = Vector3.zero;
            bodyInst.transform.rotation = Quaternion.identity;
            bodyInst.transform.localScale = Vector3.one;
            foreach (var r in bodyInst.GetComponentsInChildren<Renderer>(true))
                r.sharedMaterials = new[] { bodyMat };

            var masterBones = new Dictionary<string, Transform>(StringComparer.OrdinalIgnoreCase);
            foreach (var t in bodyInst.GetComponentsInChildren<Transform>(true))
            {
                if (!masterBones.ContainsKey(t.name))
                    masterBones[t.name] = t;
                string shortN = t.name.Substring(t.name.LastIndexOf(':') + 1);
                if (!masterBones.ContainsKey(shortN))
                    masterBones[shortN] = t;
            }

            var restRotations = new Dictionary<Transform, Quaternion>();
            var restPositions = new Dictionary<Transform, Vector3>();
            foreach (var t in bodyInst.GetComponentsInChildren<Transform>(true))
            {
                restRotations[t] = t.localRotation;
                restPositions[t] = t.localPosition;
            }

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

            var shoesInst = SpawnBound(shoesAsset, "Preview_Shoes", shoesMat);

            var pantsHeatmapMesh = BuildClothHeatmapMeshFromPrefab(prefabs["Human_Pants_Luuke_PaddedSkinny_Black"], refMaxDist: 0.044f);
            var heatmapTex = CreateHeatmapGradientTexture();
            var heatmapMat = MakeHeatmapMaterial(heatmapTex);

            var pantsInstances = new Dictionary<string, GameObject>(StringComparer.OrdinalIgnoreCase);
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
                pantsInstances[spec.Name] = inst;
            }

            var cullingCtrl = bodyInst.AddComponent<ClothingCullingController>();
            var reg = AssetDatabase.LoadAssetAtPath<ClothingCullingRegistry>($"{SdkCullingDir}/Default Clothing Culling.asset");
            var bodySmr = bodyInst.GetComponentInChildren<SkinnedMeshRenderer>(true);
            var targets = new[]
            {
                new ClothingCullingController.Target { renderer = bodySmr, region = CullingRegion.Body },
            };
            var cullGarments = new List<ClothingCullingController.Garment>();
            if (reg != null)
            {
                var sh = reg.Get((int)ClothingClipType.Shoes);
                if (sh != null) cullGarments.Add(new ClothingCullingController.Garment { owner = shoesInst, profile = sh });
                var sk = reg.Get((int)ClothingClipType.TallSocks);
                if (sk != null) cullGarments.Add(new ClothingCullingController.Garment { owner = shoesInst, profile = sk });
                var ak = reg.Get((int)ClothingClipType.AnkleSocks);
                if (ak != null) cullGarments.Add(new ClothingCullingController.Garment { owner = shoesInst, profile = ak });
                var lp = reg.Get((int)ClothingClipType.LongPants);
                if (lp != null)
                {
                    foreach (var spec in Items)
                        cullGarments.Add(new ClothingCullingController.Garment { owner = pantsInstances[spec.Name], profile = lp });
                }
            }
            cullingCtrl.Configure(targets, cullGarments.ToArray());

            // Strip any stray unculled lower-leg/heel preview triangles (y < 0.75) on the EditMode body copy so
            // bent-knee renders stay 100% clean (never modifies the exported pants prefabs!).
            void StripLowerBodyPreviewTriangles()
            {
                var m = bodySmr.sharedMesh;
                if (m == null || !m.isReadable) return;
                var vs = m.vertices;
                for (int sm = 0; sm < m.subMeshCount; sm++)
                {
                    var tris = m.GetTriangles(sm);
                    var kept = new List<int>(tris.Length);
                    for (int i = 0; i < tris.Length; i += 3)
                    {
                        float cy = (vs[tris[i]].y + vs[tris[i + 1]].y + vs[tris[i + 2]].y) / 3f;
                        if (cy >= 0.78f)
                        {
                            kept.Add(tris[i]);
                            kept.Add(tris[i + 1]);
                            kept.Add(tris[i + 2]);
                        }
                    }
                    m.SetTriangles(kept, sm, false);
                }
            }

            void ApplyPose(bool bentKnee94)
            {
                foreach (var kv in restRotations)
                    kv.Key.localRotation = kv.Value;
                foreach (var kv in restPositions)
                    kv.Key.localPosition = kv.Value;

                void RotateBoneWorld(string name, Vector3 worldAxis, float deg)
                {
                    if (masterBones.TryGetValue(name, out var b))
                        b.rotation = Quaternion.AngleAxis(deg, worldAxis.normalized) * b.rotation;
                }

                // Relax arms gently out of frame
                RotateBoneWorld("mixamorig:LeftArm",  Vector3.forward,  46f);
                RotateBoneWorld("mixamorig:RightArm", Vector3.forward, -46f);

                if (bentKnee94)
                {
                    // Dynamic BMX 94-deg bent-knee crouch pose (character faces +Z, right is +X):
                    // Rotate thighs forward (-X axis rotates -Y toward +Z -> -60 deg around Vector3.right!)
                    // Rotate knees backward (+94 deg around Vector3.right -> authentic 94 deg knee flexion!)
                    RotateBoneWorld("mixamorig:Spine",       Vector3.right,  22f);
                    RotateBoneWorld("mixamorig:LeftUpLeg",   Vector3.right, -62f);
                    RotateBoneWorld("mixamorig:RightUpLeg",  Vector3.right, -54f);
                    RotateBoneWorld("mixamorig:LeftLeg",     Vector3.right,  94f);
                    RotateBoneWorld("mixamorig:RightLeg",    Vector3.right,  94f);
                    RotateBoneWorld("mixamorig:LeftFoot",    Vector3.right, -28f);
                    RotateBoneWorld("mixamorig:RightFoot",   Vector3.right, -34f);
                }
            }

            void ShowOnlyPants(string name)
            {
                foreach (var kv in pantsInstances)
                    kv.Value.SetActive(kv.Key.Equals(name, StringComparison.OrdinalIgnoreCase));
                cullingCtrl.Refresh();
                StripLowerBodyPreviewTriangles();
            }

            Color studioBg = new Color(0.22f, 0.24f, 0.27f, 1f);

            // =================================================================
            // VERIFY SHEET: 4 cols x 3 rows (hdrp_padded_skinny_verify.png)
            // Row 2 (top):    Black [Front | Side | Back | 94 deg Bent-Knee BMX Pose]
            // Row 1 (middle): Blue  [Front | Side | Back | Macro 3D Knee/Shin Pad + Ankle Stack]
            // Row 0 (bottom): Grey  [Front | Side | Back | Macro 5-Pocket Waistband/Rivets/Button]
            // =================================================================
            {
                int pw = 480, ph = 560;
                var sheet = new Texture2D(pw * 4, ph * 3, TextureFormat.RGB24, false);

                void BlitPanel(int col, int rowFromBottom, Texture2D tex)
                {
                    sheet.SetPixels(col * pw, rowFromBottom * ph, pw, ph, tex.GetPixels());
                    UnityEngine.Object.DestroyImmediate(tex);
                }

                string[] order =
                {
                    "Human_Pants_Luuke_PaddedSkinny_Black",
                    "Human_Pants_Luuke_PaddedSkinny_Blue",
                    "Human_Pants_Luuke_PaddedSkinny_Grey",
                };

                ApplyPose(bentKnee94: false);
                for (int r = 0; r < 3; r++)
                {
                    int rowY = 2 - r;
                    ShowOnlyPants(order[r]);
                    BlitPanel(0, rowY, RenderCameraToTex(new Vector3(0.00f, 0.56f,  1.86f), new Vector3(0f, 0.52f, 0f), 36f, pw, ph, studioBg, false));
                    BlitPanel(1, rowY, RenderCameraToTex(new Vector3(1.62f, 0.56f,  0.62f), new Vector3(0f, 0.52f, 0f), 36f, pw, ph, studioBg, false));
                    BlitPanel(2, rowY, RenderCameraToTex(new Vector3(0.00f, 0.56f, -1.86f), new Vector3(0f, 0.52f, 0f), 36f, pw, ph, studioBg, false));
                }

                // Col 3 Row 2: 94 deg Bent-Knee BMX Pose (Black)
                ApplyPose(bentKnee94: true);
                ShowOnlyPants("Human_Pants_Luuke_PaddedSkinny_Black");
                BlitPanel(3, 2, RenderCameraToTex(new Vector3(1.48f, 0.72f, 0.65f), new Vector3(0f, 0.62f, 0.14f), 38f, pw, ph, studioBg, false));

                // Col 3 Row 1: Macro Knee/Shin Pad + Skinny Ankle Stack over Dak_Shoes (Blue)
                ApplyPose(bentKnee94: false);
                ShowOnlyPants("Human_Pants_Luuke_PaddedSkinny_Blue");
                BlitPanel(3, 1, RenderCameraToTex(new Vector3(0.76f, 0.36f, 0.78f), new Vector3(0.02f, 0.32f, 0.02f), 34f, pw, ph, studioBg, false));

                // Col 3 Row 0: Macro 5-Pocket Waistband / Belt Loops / Fly / Metal Button & Rivets (Grey)
                ShowOnlyPants("Human_Pants_Luuke_PaddedSkinny_Grey");
                BlitPanel(3, 0, RenderCameraToTex(new Vector3(0.18f, 0.92f, 0.66f), new Vector3(0.00f, 0.88f, 0.04f), 32f, pw, ph, studioBg, false));

                sheet.Apply();
                string outPath = Path.Combine(ExportRoot, "hdrp_padded_skinny_verify.png");
                File.WriteAllBytes(outPath, sheet.EncodeToPNG());
                UnityEngine.Object.DestroyImmediate(sheet);
                Debug.Log($"[LuukePaddedSkinnyPackBuilder] Rendered -> {outPath}");
            }

            // =================================================================
            // NATIVE UNITYENGINE.CLOTH WEIGHT HEATMAP (hdrp_padded_skinny_cloth_heatmap.png)
            // [Front | 3/4 | Side (Knee/Shin Pad Firm Zone) | Back (Behind-Knee + Calf + Ankle)] + Legend Strip
            // =================================================================
            {
                ApplyPose(bentKnee94: false);
                int pw = 512, ph = 580, legendH = 20;
                var sheet = new Texture2D(pw * 4, ph + legendH, TextureFormat.RGB24, false);
                Color hmBg = new Color(0.11f, 0.12f, 0.14f, 1f);

                string hmItem = "Human_Pants_Luuke_PaddedSkinny_Black";
                ShowOnlyPants(hmItem);
                var smr = pantsInstances[hmItem].GetComponentInChildren<SkinnedMeshRenderer>(true);
                var origMesh = smr.sharedMesh;
                var origMats = smr.sharedMaterials;
                smr.sharedMesh = pantsHeatmapMesh;
                smr.sharedMaterials = new[] { heatmapMat };

                var p0 = RenderCameraToTex(new Vector3(0.00f, 0.56f,  1.86f), new Vector3(0f, 0.52f, 0f), 36f, pw, ph, hmBg, false);
                var p1 = RenderCameraToTex(new Vector3(1.12f, 0.56f,  1.46f), new Vector3(0f, 0.52f, 0f), 36f, pw, ph, hmBg, false);
                var p2 = RenderCameraToTex(new Vector3(1.76f, 0.56f,  0.30f), new Vector3(0f, 0.52f, 0f), 36f, pw, ph, hmBg, false);
                var p3 = RenderCameraToTex(new Vector3(0.00f, 0.56f, -1.86f), new Vector3(0f, 0.52f, 0f), 36f, pw, ph, hmBg, false);

                sheet.SetPixels(0 * pw, legendH, pw, ph, p0.GetPixels());
                sheet.SetPixels(1 * pw, legendH, pw, ph, p1.GetPixels());
                sheet.SetPixels(2 * pw, legendH, pw, ph, p2.GetPixels());
                sheet.SetPixels(3 * pw, legendH, pw, ph, p3.GetPixels());
                DrawHeatmapLegendStrip(sheet, legendH);
                sheet.Apply();

                UnityEngine.Object.DestroyImmediate(p0);
                UnityEngine.Object.DestroyImmediate(p1);
                UnityEngine.Object.DestroyImmediate(p2);
                UnityEngine.Object.DestroyImmediate(p3);
                smr.sharedMesh = origMesh;
                smr.sharedMaterials = origMats;

                string hmOut = Path.Combine(ExportRoot, "hdrp_padded_skinny_cloth_heatmap.png");
                File.WriteAllBytes(hmOut, sheet.EncodeToPNG());
                UnityEngine.Object.DestroyImmediate(sheet);
                Debug.Log($"[LuukePaddedSkinnyPackBuilder] Rendered Cloth Weight Heatmap -> {hmOut}");
            }

            // =================================================================
            // 1920x1080 STUDIO MOD.IO COVER
            // =================================================================
            {
                var cover = new Texture2D(1920, 1080, TextureFormat.RGB24, false);
                Color covBg1 = new Color(0.15f, 0.17f, 0.20f, 1f);
                Color covBg2 = new Color(0.18f, 0.20f, 0.24f, 1f);

                ApplyPose(bentKnee94: false);
                ShowOnlyPants("Human_Pants_Luuke_PaddedSkinny_Black");
                var cLeft = RenderCameraToTex(new Vector3(0.92f, 0.56f, 1.56f), new Vector3(0f, 0.51f, 0f), 36f, 640, 1080, covBg1, false);

                ShowOnlyPants("Human_Pants_Luuke_PaddedSkinny_Blue");
                var cMid = RenderCameraToTex(new Vector3(-0.74f, 0.56f, 1.62f), new Vector3(0f, 0.51f, 0f), 36f, 640, 1080, covBg2, false);

                ShowOnlyPants("Human_Pants_Luuke_PaddedSkinny_Grey");
                var cTopR = RenderCameraToTex(new Vector3(0.68f, 0.42f, 0.92f), new Vector3(0f, 0.38f, 0.02f), 34f, 640, 540, covBg1, false);

                ApplyPose(bentKnee94: true);
                ShowOnlyPants("Human_Pants_Luuke_PaddedSkinny_Black");
                var cBotR = RenderCameraToTex(new Vector3(1.38f, 0.72f, 0.62f), new Vector3(0f, 0.62f, 0.14f), 38f, 640, 540, covBg2, false);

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
                Debug.Log($"[LuukePaddedSkinnyPackBuilder] Rendered 1920x1080 cover -> {coverOut}");
            }

            // =================================================================
            // 3 TRANSPARENT 256x256 RGBA SHOP ICONS
            // =================================================================
            cullingCtrl.Restore();
            UnityEngine.Object.DestroyImmediate(cullingCtrl);
            bodyInst.SetActive(false);
            shoesInst.SetActive(false);
            ApplyPose(bentKnee94: false);

            foreach (var spec in Items)
            {
                foreach (var kv in pantsInstances) kv.Value.SetActive(kv.Key == spec.Name);
                Vector3 target = new Vector3(0f, 0.53f, 0f);
                Vector3 camPos = new Vector3(0.56f, 0.62f, 1.56f);
                var iconTex = RenderCameraToTex(camPos, target, 35f, 256, 256, new Color(0f, 0f, 0f, 0f), transparent: true);
                byte[] png = iconTex.EncodeToPNG();
                UnityEngine.Object.DestroyImmediate(iconTex);
                if (png.Length < 4000)
                    throw new InvalidOperationException($"[LuukePaddedSkinnyPackBuilder] Shop icon for '{spec.Name}' rendered blank ({png.Length} bytes)!");
                File.WriteAllBytes(Path.Combine(Path.GetFullPath(IconDir), $"{spec.Name}_Icon.png"), png);
                File.WriteAllBytes(Path.Combine(SourceRoot, "icons", $"{spec.Name}_Icon.png"), png);
            }
            Debug.Log($"[LuukePaddedSkinnyPackBuilder] Rendered {Items.Length} transparent 256x256 RGBA shop icons");

            UnityEngine.Object.DestroyImmediate(pantsHeatmapMesh);
            UnityEngine.Object.DestroyImmediate(heatmapMat);
            UnityEngine.Object.DestroyImmediate(heatmapTex);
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
                    if (ab != null) loadedBundles.Add((bf, ab));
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

                            if (expectedMap.ContainsKey(go.name))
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

                                    if (freeV < 400 || pinned < 400 || maxDist < 0.036f || maxDist > 0.048f)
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
                    Debug.Log($"[LuukePaddedSkinnyPackBuilder] Bundle verified: {Path.GetFileName(bf)} ({new FileInfo(bf).Length:N0} bytes, {all.Length} root assets, {bundleClothPrefabs} native Cloth prefabs)");
                }
            }
            finally
            {
                foreach (var (_, ab) in loadedBundles)
                    ab.Unload(true);
            }

            if (verifiedItems.Count != Items.Length)
                throw new InvalidOperationException($"Expected {Items.Length} native UnityEngine.Cloth prefabs in built bundles, verified {verifiedItems.Count}!");
            Debug.Log($"[LuukePaddedSkinnyPackBuilder] Serialized Bundle Native Cloth Check PASSED: {verifiedItems.Count}/{Items.Length} prefabs verified, ZERO MashBoxCloth!");
        }

        private static void LogPackTelemetry(List<GameObject> prefabs, Dictionary<string, ClothTelemetry> clothTel)
        {
            Debug.Log("[LuukePaddedSkinnyPackBuilder] === Per-Item Validation & Native Cloth Telemetry ===");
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
                    ? $"NvCloth(verts={tInfo.ClothVerts},pinned={tInfo.PinnedVerts},free={tInfo.FreeVerts},maxDist={tInfo.MaxDist:F4}m,padMean={tInfo.PadZoneMeanDist:F4}m,bs=[{tInfo.MinBackstop:F4}..{tInfo.MaxBackstop:F4}]m,err={tInfo.SpaceMeanErr:F5}m)"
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
