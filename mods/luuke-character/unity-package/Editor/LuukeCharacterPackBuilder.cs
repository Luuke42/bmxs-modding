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

namespace Luuke42.Character.Editor
{
    /// <summary>
    /// Stages, attaches genuine native UnityEngine.Cloth (NvCloth, ClassID 183) physics to the
    /// V-neck shirt & grey denim jeans, renders full HDRP visual-verification sheets + cloth weight
    /// heatmap + 1920x1080 cover + 9 transparent 256x256 RGBA shop icons, validates
    /// (ContentPackValidator: 0 Errors, 0 Warnings), builds (AddressablesPackBuilder), verifies
    /// serialized Cloth inside built bundles, and dual-installs the AAA 9-item 'LuukeCharacter' pack:
    ///   1. Human_Body_Luuke_Athletic_Unique   (SM_Body_01.fbx, neck-matched fair skin)
    ///   2. Human_Bust_Luuke_Face_Unique       (3D likeness morph of Matt_Bust.fbx, 2x full-UV0)
    ///   3. Human_Hat_Luuke_Hair_Tan           (Separate Human_Hat: sculpted sandy-blonde side-swept hair)
    ///   4. Human_Hat_TSG_Evolution_White      (Separate Human_Hat: 3D stadium vents, EPS, flush red straps)
    ///   5. Human_Hat_TSG_Evolution_Black      (Separate Human_Hat: stealth matte-black TSG variant)
    ///   6. Human_Eyewear_Luuke_Glasses_Black  (Sleek thin dark rectangular-panto optical frames)
    ///   7. Human_Shirt_Luuke_VNeck_White      (Tailored V-neck white tee + custom V-neck culling + native NvCloth)
    ///   8. Human_Pants_Luuke_Jeans_Grey       (Slim ash-grey denim + 3D raised black belt/buckle + native NvCloth)
    ///   9. Human_Shoes_Luuke_LowTop_Black     (Clean matte-black suede skate shoes + crisp white midsole/heel)
    /// </summary>
    public static class LuukeCharacterPackBuilder
    {
        private const string SdkHumanDir = "Packages/com.mg.mashbox.sdk/Runtime/Characters/Human";
        private const string SdkCullingDir = "Packages/com.mg.mashbox.sdk/ContentTools/AnimationStudio/Defaults/Culling";
        private const string SourceRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/luuke-character";
        private const string AssetRoot = "Assets/LuukeCharacter";
        private const string FbxDir = AssetRoot + "/FBX";
        private const string TexDir = AssetRoot + "/Textures";
        private const string MatDir = AssetRoot + "/Materials";
        private const string PrefabDir = AssetRoot + "/Prefabs";
        private const string IconDir = AssetRoot + "/Icons";
        private const string ShirtCullingAssetPath = AssetRoot + "/Luuke_VNeck_Shirt_Culling.asset";
        private const string PackAssetPath = "Assets/Content/LuukeCharacter.asset";
        private const string ExportRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/luuke-character/output";
        private const string SteamInstallDir = "C:/Program Files (x86)/Steam/steamapps/common/BMX Streets/BMX Streets_Data/StreamingAssets/Addressables/Customization/Local Custom/LuukeCharacter";
        private const string DocsInstallDir = "C:/Users/roese/Documents/BMX Streets/Customization/LuukeCharacter";
        private const string ClothingTemplatePath = "Packages/com.mg.mashbox.sdk/Shaders/HDRP/Lit/Clothing/Resources/MG_Clothing_Template.mat";

        private enum ClothRole
        {
            None,
            TShirt,
            Pants,
        }

        private sealed class ItemSpec
        {
            public string Name;
            public string MatName;
            public string SdkFbx;             // null -> use local FbxDir/<Name>.fbx
            public string AlbFile;
            public int AlbMax;
            public string NrmFile;
            public int NrmMax;
            public string MaskFile;
            public int MaskMax;
            public bool HasMetal;
            public bool IsHeadgear;           // rigid head-local mesh (parented to mixamorig:Head)
            public bool RequireReadable;      // true for Human_Bust/Body & native Cloth garments!
            public bool DisableShadowCast;    // true for thin wire glasses (prevents cheek double-ring shadows)
            public bool HideInDefaultEquip;
            public ClothingClipType ClipType;
            public CharacterFeatureFlags DisableFeatures;
            public ClothRole Cloth;

            public ItemSpec(
                string name, string matName, string sdkFbx,
                string alb, int albMax, string nrm, int nrmMax, string mask, int maskMax,
                bool hasMetal, bool isHeadgear, bool requireReadable, bool disableShadowCast,
                bool hideDefault, ClothingClipType clipType, CharacterFeatureFlags disableFeatures,
                ClothRole cloth = ClothRole.None)
            {
                Name = name;
                MatName = matName;
                SdkFbx = sdkFbx;
                AlbFile = alb;
                AlbMax = albMax;
                NrmFile = nrm;
                NrmMax = nrmMax;
                MaskFile = mask;
                MaskMax = maskMax;
                HasMetal = hasMetal;
                IsHeadgear = isHeadgear;
                RequireReadable = requireReadable;
                DisableShadowCast = disableShadowCast;
                HideInDefaultEquip = hideDefault;
                ClipType = clipType;
                DisableFeatures = disableFeatures;
                Cloth = cloth;
            }
        }

        private sealed class ClothTelemetry
        {
            public string ItemName;
            public int SrcVerts;
            public int ClothVerts;
            public int PinnedVerts;
            public int FreeVerts;
            public float MaxDist;
            public float MinBackstop;
            public float MaxBackstop;
        }

        private static readonly ItemSpec[] Items =
        {
            new ItemSpec("Human_Body_Luuke_Athletic_Unique",  "Luuke_Body_Mat",      SdkHumanDir + "/SM_Body_01.fbx", "luuke_body_alb.png",      512, "luuke_body_nrm.png",    256, "luuke_body_mask.png",    256, false, false, true,  false, false, ClothingClipType.None,      CharacterFeatureFlags.None, ClothRole.None),
            new ItemSpec("Human_Bust_Luuke_Face_Unique",      "Luuke_Bust_Mat",      null,                            "luuke_bust_alb.png",     1024, "luuke_bust_nrm.png",    512, "luuke_bust_mask.png",    512, false, false, true,  false, false, ClothingClipType.None,      CharacterFeatureFlags.None, ClothRole.None),
            new ItemSpec("Human_Hat_Luuke_Hair_Tan",          "Luuke_Hair_Mat",      null,                            "luuke_hair_alb.png",      512, "luuke_hair_nrm.png",    256, "luuke_hair_mask.png",    256, false, true,  false, false, true,  ClothingClipType.None,      CharacterFeatureFlags.Hair, ClothRole.None),
            new ItemSpec("Human_Hat_TSG_Evolution_White",     "Luuke_TSG_White_Mat", null,                            "luuke_tsg_white_alb.png",1024, "luuke_tsg_nrm.png",     256, "luuke_tsg_mask.png",     256, false, true,  false, false, false, ClothingClipType.None,      CharacterFeatureFlags.Hair, ClothRole.None),
            new ItemSpec("Human_Hat_TSG_Evolution_Black",     "Luuke_TSG_Black_Mat", null,                            "luuke_tsg_black_alb.png", 512, "luuke_tsg_nrm.png",     256, "luuke_tsg_mask.png",     256, false, true,  false, false, true,  ClothingClipType.None,      CharacterFeatureFlags.Hair, ClothRole.None),
            new ItemSpec("Human_Eyewear_Luuke_Glasses_Black", "Luuke_Glasses_Mat",   null,                            "luuke_glasses_alb.png",   128, "luuke_glasses_nrm.png", 128, "luuke_glasses_mask.png", 128, true,  true,  false, true,  false, ClothingClipType.None,      CharacterFeatureFlags.None, ClothRole.None),
            new ItemSpec("Human_Shirt_Luuke_VNeck_White",     "Luuke_Shirt_Mat",     null,                            "luuke_shirt_alb.png",     512, "luuke_shirt_nrm.png",   256, "luuke_shirt_mask.png",   256, false, false, true,  false, false, ClothingClipType.Custom,    CharacterFeatureFlags.None, ClothRole.TShirt),
            new ItemSpec("Human_Pants_Luuke_Jeans_Grey",      "Luuke_Pants_Mat",     null,                            "luuke_pants_alb.png",     512, "luuke_pants_nrm.png",   256, "luuke_pants_mask.png",   256, true,  false, true,  false, false, ClothingClipType.LongPants, CharacterFeatureFlags.None, ClothRole.Pants),
            new ItemSpec("Human_Shoes_Luuke_LowTop_Black",    "Luuke_Shoes_Mat",     SdkHumanDir + "/Dak_Shoes.fbx",  "luuke_shoes_alb.png",     512, "luuke_shoes_nrm.png",   256, "luuke_shoes_mask.png",   256, false, false, false, false, false, ClothingClipType.Shoes,     CharacterFeatureFlags.None, ClothRole.None),
        };

        [MenuItem("Tools/Luuke42/Build Luuke Character Pack (AAA 9-Item Likeness + Native Cloth)")]
        public static void BuildAndExportAll()
        {
            Debug.Log("[LuukePackBuilder] === Starting AAA 9-Item Luuke BMX Streets Build (Native UnityEngine.Cloth on Shirt & Pants) ===");
            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");

            EnsureDir(FbxDir);
            EnsureDir(TexDir);
            EnsureDir(MatDir);
            EnsureDir(PrefabDir);
            EnsureDir(IconDir);
            EnsureDir("Assets/Content");
            Directory.CreateDirectory(ExportRoot);
            Directory.CreateDirectory(Path.Combine(SourceRoot, "icons"));

            var keepTex = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var keepMat = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var keepFbx = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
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
                if (spec.SdkFbx == null) keepFbx.Add(spec.Name + ".fbx");
            }
            CleanDirExcept(TexDir, keepTex);
            CleanDirExcept(MatDir, keepMat);
            CleanDirExcept(FbxDir, keepFbx);
            CleanDirExcept(PrefabDir, keepPrefabs);
            CleanDirExcept(IconDir, keepIcons);

            // 1. Copy local FBXs & all PBR maps from repo
            foreach (var spec in Items)
            {
                if (spec.SdkFbx == null)
                {
                    string srcFbx = Path.Combine(SourceRoot, "fbx", spec.Name + ".fbx");
                    if (!File.Exists(srcFbx)) throw new FileNotFoundException($"Missing custom FBX: {srcFbx}");
                    File.Copy(srcFbx, Path.Combine(Path.GetFullPath(FbxDir), spec.Name + ".fbx"), true);
                }
                foreach (var fn in new[] { spec.AlbFile, spec.NrmFile, spec.MaskFile })
                {
                    string src = Path.Combine(SourceRoot, "textures", fn);
                    if (!File.Exists(src)) throw new FileNotFoundException($"Missing texture: {src}");
                    File.Copy(src, Path.Combine(Path.GetFullPath(TexDir), fn), true);
                }
            }
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            // 2. Configure textures (strictly compressed, mipmapped, non-readable, exact size caps)
            var configuredTex = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var spec in Items)
            {
                if (configuredTex.Add(spec.AlbFile))
                    ConfigureTexture($"{TexDir}/{spec.AlbFile}", isNormal: false, isSrgb: true, maxSize: spec.AlbMax);
                if (configuredTex.Add(spec.NrmFile))
                    ConfigureTexture($"{TexDir}/{spec.NrmFile}", isNormal: true, isSrgb: false, maxSize: spec.NrmMax);
                if (configuredTex.Add(spec.MaskFile))
                    ConfigureTexture($"{TexDir}/{spec.MaskFile}", isNormal: false, isSrgb: false, maxSize: spec.MaskMax);
            }

            // 3. Build custom V-Neck Shirt Culling Profile (keeps V-neck upper chest & below-hem waist visible!)
            var customShirtCulling = CreateOrUpdateVNeckCullingProfile();

            // 4. Create MG_Clothing HDRP materials (double-sided enabled on Cloth shirt & pants!)
            var templateMat = AssetDatabase.LoadAssetAtPath<Material>(ClothingTemplatePath);
            var clothingShader = Shader.Find("MGShaders/HDRP/Lit/MG_Clothing");
            if (templateMat == null && clothingShader == null)
                throw new InvalidOperationException("Neither MG_Clothing_Template.mat nor shader MGShaders/HDRP/Lit/MG_Clothing found!");

            var itemMats = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            foreach (var spec in Items)
                itemMats[spec.Name] = MakeClothingMat(spec, templateMat, clothingShader);
            AssetDatabase.SaveAssets();

            // 5. Configure FBX importers & create prefabs (+ native UnityEngine.Cloth on shirt & pants)
            var prefabs = new List<GameObject>();
            var prefabMap = new Dictionary<string, GameObject>(StringComparer.OrdinalIgnoreCase);
            var clothTelemetry = new Dictionary<string, ClothTelemetry>(StringComparer.OrdinalIgnoreCase);

            foreach (var spec in Items)
            {
                string fbxPath = spec.SdkFbx != null ? spec.SdkFbx : $"{FbxDir}/{spec.Name}.fbx";
                if (spec.SdkFbx == null)
                {
                    var mi = AssetImporter.GetAtPath(fbxPath) as ModelImporter;
                    if (mi == null) throw new FileNotFoundException($"Missing ModelImporter: {fbxPath}");
                    mi.importAnimation = false;
                    mi.animationType = spec.IsHeadgear ? ModelImporterAnimationType.None : ModelImporterAnimationType.Generic;
                    mi.isReadable = spec.RequireReadable;
                    mi.materialImportMode = ModelImporterMaterialImportMode.None;
                    mi.globalScale = 1f;
                    mi.weldVertices = true;
                    mi.meshCompression = ModelImporterMeshCompression.Off;
                    mi.importNormals = ModelImporterNormals.Import;
                    mi.importTangents = ModelImporterTangents.CalculateMikk;
                    mi.SaveAndReimport();
                }

                var srcGo = AssetDatabase.LoadAssetAtPath<GameObject>(fbxPath);
                if (srcGo == null) throw new InvalidOperationException($"Failed to load FBX: {fbxPath}");

                var instance = (GameObject)PrefabUtility.InstantiatePrefab(srcGo);
                instance.name = spec.Name;
                instance.transform.position = Vector3.zero;
                instance.transform.rotation = Quaternion.identity;
                instance.transform.localScale = Vector3.one;

                foreach (var anim in instance.GetComponentsInChildren<Animator>(true))
                    UnityEngine.Object.DestroyImmediate(anim);

                var singleMat = itemMats[spec.Name];
                var rends = instance.GetComponentsInChildren<Renderer>(true);
                if (rends.Length == 0)
                    throw new InvalidOperationException($"No Renderer inside {fbxPath}");
                foreach (var rend in rends)
                {
                    rend.sharedMaterials = new[] { singleMat };
                    if (spec.DisableShadowCast)
                        rend.shadowCastingMode = ShadowCastingMode.Off;
                }

                // Attach genuine native UnityEngine.Cloth (NvCloth) on V-neck Shirt & Jeans!
                if (spec.Cloth != ClothRole.None)
                {
                    var smr = instance.GetComponentInChildren<SkinnedMeshRenderer>(true);
                    if (smr == null || smr.sharedMesh == null)
                        throw new InvalidOperationException($"Cloth item {spec.Name} is missing SkinnedMeshRenderer/mesh!");
                    smr.transform.localScale = Vector3.one;
                    smr.updateWhenOffscreen = true;
                    clothTelemetry[spec.Name] = AttachNativeCloth(smr, spec.Name, spec.Cloth);
                }

                if (spec.ClipType != ClothingClipType.None || spec.DisableFeatures != CharacterFeatureFlags.None)
                {
                    var clip = instance.GetComponent<ClothingClipSettings>();
                    if (clip == null) clip = instance.AddComponent<ClothingClipSettings>();
                    clip.clipType = spec.ClipType;
                    clip.disableFeatures = spec.DisableFeatures;
                }

                if (spec.ClipType == ClothingClipType.Custom && customShirtCulling != null)
                {
                    var cull = instance.GetComponent<ClothingCullingSettings>();
                    if (cull == null) cull = instance.AddComponent<ClothingCullingSettings>();
                    cull.profile = customShirtCulling;
                }

                string prefabPath = $"{PrefabDir}/{spec.Name}.prefab";
                var saved = PrefabUtility.SaveAsPrefabAsset(instance, prefabPath);
                UnityEngine.Object.DestroyImmediate(instance);
                prefabs.Add(saved);
                prefabMap[spec.Name] = saved;
            }
            AssetDatabase.SaveAssets();

            // 6. Render HDRP Verification Gauntlet + Cloth Weight Heatmap + Cover + 9 Transparent 256x256 Shop Icons
            RenderStudioGauntletAndIcons(prefabMap, customShirtCulling);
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

            // 7. Create/update ContentPackDefinition
            var pack = AssetDatabase.LoadAssetAtPath<ContentPackDefinition>(PackAssetPath);
            if (pack == null)
            {
                pack = ScriptableObject.CreateInstance<ContentPackDefinition>();
                AssetDatabase.CreateAsset(pack, PackAssetPath);
            }
            pack.PackGroup = "LuukeCharacter";
            pack.PublisingToGameName = "BMXS";
            pack.summary = "Luuke custom BMX Streets character pack (9 items + icons) with native UnityEngine.Cloth (NvCloth) shirt & jeans physics: sculpted likeness bust, separate sandy-blonde hair, White & Black TSG Evolution helmets, slim glasses, white V-neck tee, ash-grey jeans with 3D belt & skate shoes.";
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
                    Debug.LogError($"[LuukePackValidator ERROR] {iss.message}");
                }
                else if (iss.severity == ContentPackValidator.Severity.Warning)
                {
                    warnCount++;
                    Debug.LogWarning($"[LuukePackValidator WARN] {iss.message}");
                }
                else
                {
                    Debug.Log($"[LuukePackValidator INFO] {iss.message}");
                }
            }

            LogPackTelemetry(prefabs, clothTelemetry);

            if (errCount > 0 || warnCount > 0)
                throw new InvalidOperationException($"ContentPackValidator reported {errCount} error(s), {warnCount} warning(s). Aborting build.");
            Debug.Log($"[LuukePackBuilder] ContentPackValidator PASSED with {errCount} Errors, {warnCount} Warnings!");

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

            // 10. Post-build AssetBundle verification for native UnityEngine.Cloth on shirt & pants!
            string builtFolder = Path.Combine(ExportRoot, "LuukeCharacter");
            if (!Directory.Exists(builtFolder))
                throw new DirectoryNotFoundException($"Expected Addressables build output missing: {builtFolder}");
            VerifyBuiltBundlesContainCloth(builtFolder);

            // 11. Dual-install byte-for-byte identically to BOTH Steam & Documents custom folders!
            foreach (var dstDir in new[] { SteamInstallDir, DocsInstallDir })
            {
                if (Directory.Exists(dstDir)) Directory.Delete(dstDir, true);
                CopyDirectoryRecursive(builtFolder, dstDir);
                Debug.Log($"[LuukePackBuilder] Installed LuukeCharacter mod -> {dstDir}");
            }
            Debug.Log("[LuukePackBuilder] === BUILD, VALIDATION, NATIVE CLOTH VERIFICATION & DUAL-INSTALL COMPLETE ===");
        }

        // =========================================================================
        // NATIVE UNITYENGINE.CLOTH (NvCloth, ClassID 183) FOR SHIRT & PANTS
        // =========================================================================
        private static ClothTelemetry AttachNativeCloth(SkinnedMeshRenderer smr, string itemName, ClothRole role)
        {
            Mesh srcMesh = smr.sharedMesh;
            if (srcMesh == null || !srcMesh.isReadable)
                throw new InvalidOperationException($"Mesh on {itemName} is null or not readable!");

            var existing = smr.gameObject.GetComponent<UnityEngine.Cloth>();
            if (existing != null) UnityEngine.Object.DestroyImmediate(existing);

            var cloth = smr.gameObject.AddComponent<UnityEngine.Cloth>();
            Vector3[] clothVerts = cloth.vertices;
            if (clothVerts == null || clothVerts.Length == 0)
                throw new InvalidOperationException($"UnityEngine.Cloth on {itemName} returned 0 cloth vertices!");

            ResolveClothRootPositions(
                smr, clothVerts, itemName,
                out _,
                out Vector3[] clothRootVerts,
                out Vector3 bMin,
                out Vector3 bMax,
                out string spaceName,
                out float spaceErr);

            float minY = bMin.y;
            float maxY = bMax.y;
            float midY = 0.5f * (minY + maxY);
            float maxAbsX = Mathf.Max(Mathf.Abs(bMin.x), Mathf.Abs(bMax.x));

            var coeffs = new ClothSkinningCoefficient[clothVerts.Length];
            int pinned = 0, freeV = 0;
            float actualMaxDist = 0f;
            float minBackstop = float.MaxValue;
            float maxBackstop = 0f;

            for (int i = 0; i < clothVerts.Length; i++)
            {
                Vector3 wp = clothRootVerts[i];
                float absX = Mathf.Abs(wp.x);
                float maxDist = 0f;
                float backstop = float.MaxValue;

                if (role == ClothRole.TShirt)
                {
                    // T-Shirt dynamic bounds weighting:
                    // Pin collar/V-neck rim, shoulders, upper chest/back & armpit seams (wp.y >= maxY - 0.22f or absX > 0.21f && wp.y > midY)
                    // Smooth quadratic ramp down torso (0.014 .. 0.062m at bottom hem) + slight short-sleeve cuff flutter (0.010 .. 0.022m)
                    float pinY = maxY - 0.22f;
                    float sleeveFreeStartX = Mathf.Max(0.25f, maxAbsX - 0.090f);

                    if (wp.y < pinY && !(absX > 0.21f && wp.y > midY))
                    {
                        float ty = Mathf.Clamp01((pinY - wp.y) / Mathf.Max(0.05f, pinY - minY));
                        float armpitBlend = (wp.y > midY) ? (1f - SmoothStep(0.16f, 0.21f, absX)) : 1f;
                        float q = ty * (0.25f + 0.75f * ty);
                        float d = 0.062f * q * armpitBlend;
                        if (d >= 0.0015f)
                        {
                            maxDist = d;
                            backstop = Mathf.Lerp(0.003f, 0.006f, ty);
                        }
                    }
                    else if (maxAbsX > 0.29f && absX > sleeveFreeStartX)
                    {
                        float ts = Mathf.Clamp01((absX - sleeveFreeStartX) / Mathf.Max(0.02f, maxAbsX - sleeveFreeStartX));
                        float d = 0.022f * ts * ts;
                        if (d >= 0.0015f)
                        {
                            maxDist = d;
                            backstop = 0.003f;
                        }
                    }
                }
                else if (role == ClothRole.Pants)
                {
                    // Pants dynamic bounds weighting:
                    // Pin waistband, 3D belt/buckle, upper hips & crotch/seat (wp.y >= maxY - 0.19f and inner crotch absX < 0.065f && wp.y > maxY - 0.28f)
                    // Smooth leg ramp: mid-thigh (0.012..0.022m) -> knee/calf (0.022..0.034m) -> lower leg & ankle cuffs (0.032..0.050m)
                    float pinY = maxY - 0.19f;
                    float crotchPinY = maxY - 0.28f;

                    bool isPinned = (wp.y >= pinY) || (absX < 0.065f && wp.y > crotchPinY);
                    if (!isPinned)
                    {
                        float t = Mathf.Clamp01((pinY - wp.y) / Mathf.Max(0.10f, pinY - minY));
                        float crotchBlend = (wp.y > maxY - 0.35f) ? SmoothStep(0.060f, 0.115f, absX) : 1f;
                        float crotchVert = SmoothStep(maxY - 0.27f, maxY - 0.35f, wp.y);
                        float mask = Mathf.Lerp(crotchBlend, 1f, crotchVert);

                        float legCurve = Mathf.Pow(t, 0.85f) * SmoothStep(0.0f, 0.12f, t);
                        float d = 0.050f * legCurve * mask;
                        if (d >= 0.0015f)
                        {
                            maxDist = d;
                            backstop = Mathf.Lerp(0.002f, 0.006f, t);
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
            ApplyBmxClothSolverSettings(
                cloth,
                bendingStiffness: role == ClothRole.Pants ? 0.50f : 0.42f,
                damping: role == ClothRole.Pants ? 0.13f : 0.10f);

            var check = cloth.coefficients;
            if (check == null || check.Length != clothVerts.Length)
                throw new InvalidOperationException($"Cloth coefficient readback mismatch on {itemName}");
            if (freeV < 150 || pinned < 100)
                throw new InvalidOperationException($"Cloth weight distribution invalid on {itemName}: pinned={pinned}, free={freeV}");

            Debug.Log(
                $"[LuukePackBuilder] Native Cloth '{itemName}' ({role}): srcVerts={srcMesh.vertexCount}, clothVerts={clothVerts.Length}, " +
                $"pinned={pinned}, free={freeV}, maxDist={actualMaxDist:F4}m, backstop=[{minBackstop:F4}..{maxBackstop:F4}]m, " +
                $"space={spaceName}(err={spaceErr:F5}m), wpBounds=X[{bMin.x:F3}..{bMax.x:F3}] Y[{bMin.y:F3}..{bMax.y:F3}] Z[{bMin.z:F3}..{bMax.z:F3}], maxAbsX={maxAbsX:F3}");

            return new ClothTelemetry
            {
                ItemName = itemName,
                SrcVerts = srcMesh.vertexCount,
                ClothVerts = clothVerts.Length,
                PinnedVerts = pinned,
                FreeVerts = freeV,
                MaxDist = actualMaxDist,
                MinBackstop = minBackstop,
                MaxBackstop = maxBackstop,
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

        private static float SmoothStep(float edge0, float edge1, float x)
        {
            float t = Mathf.Clamp01((x - edge0) / Mathf.Max(1e-5f, edge1 - edge0));
            return t * t * (3f - 2f * t);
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

        private static void VerifyBuiltBundlesContainCloth(string builtFolder)
        {
            var bundleFiles = Directory.GetFiles(builtFolder, "*.bundle", SearchOption.AllDirectories)
                .OrderBy(p => p.IndexOf("monoscripts", StringComparison.OrdinalIgnoreCase) >= 0 ? 0 : 1)
                .ThenBy(p => p, StringComparer.OrdinalIgnoreCase)
                .ToArray();
            if (bundleFiles.Length == 0)
                throw new InvalidOperationException($"No .bundle files found in {builtFolder}");

            var expectedCloth = Items.Where(i => i.Cloth != ClothRole.None).ToDictionary(i => i.Name, i => i, StringComparer.OrdinalIgnoreCase);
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

                            if (expectedCloth.TryGetValue(go.name, out var spec))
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

                                    float minExp = spec.Cloth == ClothRole.Pants ? 0.042f : 0.052f;
                                    float maxExp = spec.Cloth == ClothRole.Pants ? 0.058f : 0.070f;
                                    if (freeV < 150 || pinned < 100 || maxDist < minExp || maxDist > maxExp)
                                        throw new InvalidOperationException($"Bundle '{go.name}' Cloth metrics out of range: verts={verts.Length}, pinned={pinned}, free={freeV}, maxDist={maxDist:F4}m");

                                    Debug.Log($"[BundleClothVerify] OK {go.name,-40} clothVerts={verts.Length,5} pinned={pinned,5} free={freeV,5} maxDist={maxDist:F4}m minBackstop={minBackstop:F4}m");
                                    verifiedItems.Add(go.name);
                                }
                                finally
                                {
                                    UnityEngine.Object.DestroyImmediate(inst);
                                }
                            }
                        }
                    }
                }
            }
            finally
            {
                foreach (var (_, ab) in loadedBundles)
                    ab.Unload(true);
            }

            if (verifiedItems.Count != expectedCloth.Count)
                throw new InvalidOperationException($"Expected {expectedCloth.Count} native Cloth prefabs in LuukeCharacter bundles, verified {verifiedItems.Count}!");
            Debug.Log($"[LuukePackBuilder] Serialized Bundle Native Cloth Check PASSED: {verifiedItems.Count}/{expectedCloth.Count} garments verified, ZERO MashBoxCloth!");
        }

        private static ClothingCullingProfile CreateOrUpdateVNeckCullingProfile()
        {
            var basePreset = AssetDatabase.LoadAssetAtPath<ClothingCullingProfile>($"{SdkCullingDir}/Short Sleeve.asset");
            if (basePreset == null)
            {
                Debug.LogWarning("[LuukePackBuilder] Could not find SDK Short Sleeve.asset culling preset!");
                return null;
            }

            var profile = AssetDatabase.LoadAssetAtPath<ClothingCullingProfile>(ShirtCullingAssetPath);
            if (profile == null)
            {
                profile = ScriptableObject.CreateInstance<ClothingCullingProfile>();
                AssetDatabase.CreateAsset(profile, ShirtCullingAssetPath);
            }

            var newMasks = new List<CullingMask>();
            int keptHidden = 0, unhiddenCount = 0;
            foreach (var srcMask in basePreset.masks)
            {
                if (srcMask == null) continue;
                var copy = srcMask.Copy();
                if (copy.surface != null && copy.surface.region == CullingRegion.Body && copy.hidden != null)
                {
                    var verts = copy.surface.vertices;
                    var tris = copy.surface.triangles;
                    int triCount = copy.surface.TriangleCount;
                    for (int t = 0; t < triCount && t < copy.hidden.Length; t++)
                    {
                        Vector3 a = verts[tris[t * 3]];
                        Vector3 b = verts[tris[t * 3 + 1]];
                        Vector3 c = verts[tris[t * 3 + 2]];
                        Vector3 ctr = (a + b + c) / 3f;

                        float ax = Mathf.Abs(ctr.x);
                        float vneckY = 1.335f + 0.068f * Mathf.Pow(Mathf.Clamp01(ax / 0.115f), 1.35f);
                        bool inVNeckOpening = (ctr.z > 0.005f) && (ax < 0.118f) && (ctr.y > vneckY - 0.012f);
                        bool belowTailoredHem = ctr.y < 0.955f;
                        bool coveredBackShoulder = (ctr.z <= 0.020f) && (ctr.y >= 0.960f) && (ctr.y <= 1.452f) && (ax >= 0.065f) && (ax <= 0.285f);

                        if (inVNeckOpening || belowTailoredHem)
                        {
                            if (copy.hidden[t] != 0) unhiddenCount++;
                            copy.hidden[t] = 0;
                        }
                        else if (copy.hidden[t] != 0 || coveredBackShoulder)
                        {
                            copy.hidden[t] = 1;
                            keptHidden++;
                        }
                    }
                }
                newMasks.Add(copy);
            }

            profile.legacyClipType = 0;
            profile.masks = newMasks.ToArray();
            EditorUtility.SetDirty(profile);
            AssetDatabase.SaveAssets();
            Debug.Log($"[LuukePackBuilder] Built V-Neck Shirt Culling Profile: hidden={keptHidden}, unhidden(V-neck/hem)={unhiddenCount}");
            return profile;
        }

        private static void LogPackTelemetry(List<GameObject> prefabs, Dictionary<string, ClothTelemetry> clothTel)
        {
            Debug.Log("[LuukePackBuilder] === Per-Item Validation & Native Cloth Telemetry ===");
            long totalUniqueTexBytes = 0;
            var seenTex = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            int totalVerts = 0;
            foreach (var go in prefabs)
            {
                int vc = ContentValidationRules.CountVertices(go);
                if (vc <= 0)
                    throw new InvalidOperationException($"[LuukePackBuilder] Prefab '{go.name}' has 0 vertices! FBX failed to import.");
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
                string clipInfo = clip != null ? $"clip={clip.clipType},disable={clip.disableFeatures}" : "clip=None";
                string clothInfo = clothTel.TryGetValue(go.name, out var ct)
                    ? $" NvCloth(verts={ct.ClothVerts},pinned={ct.PinnedVerts},free={ct.FreeVerts},maxDist={ct.MaxDist:F4}m,minBS={ct.MinBackstop:F4}m)"
                    : "";
                Debug.Log($"  ITEM {go.name,-36} verts={vc,5} texMB={itemTexBytes / (1024f * 1024f):F2}MB [{string.Join(", ", texInfo)}] ({clipInfo}){clothInfo}");
            }
            float totMB = totalUniqueTexBytes / (1024f * 1024f);
            Debug.Log($"  PACK TOTAL: items={prefabs.Count}, verts={totalVerts}, uniqueTexMB={totMB:F2}MB, estBundleMB={totMB * 0.8f:F2}MB / 3.00MB");
        }

        private static Material MakeClothingMat(ItemSpec spec, Material templateMat, Shader fallbackShader)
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
            if (mat.HasProperty("_MetallicRemapMax")) mat.SetFloat("_MetallicRemapMax", spec.HasMetal ? 1f : 0f);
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

            // Double-sided rendering on all Cloth garments so billowing hems/cuffs never look hollow from underneath!
            if (spec.Cloth != ClothRole.None)
            {
                if (mat.HasProperty("_DoubleSidedEnable")) mat.SetFloat("_DoubleSidedEnable", 1f);
                if (mat.HasProperty("_DoubleSidedNormalMode")) mat.SetFloat("_DoubleSidedNormalMode", 1f);
                if (mat.HasProperty("_CullMode")) mat.SetFloat("_CullMode", 0f);
                if (mat.HasProperty("_CullModeForward")) mat.SetFloat("_CullModeForward", 0f);
                mat.EnableKeyword("_DOUBLESIDED_ON");
            }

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

        private static void RebindSkinnedMeshToSkeleton(GameObject garment, Dictionary<string, Transform> masterBones)
        {
            foreach (var smr in garment.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                var srcBones = smr.bones;
                var newBones = new Transform[srcBones.Length];
                int matched = 0;
                for (int i = 0; i < srcBones.Length; i++)
                {
                    if (srcBones[i] != null && masterBones.TryGetValue(srcBones[i].name, out var target))
                    {
                        newBones[i] = target;
                        matched++;
                    }
                    else
                    {
                        newBones[i] = srcBones[i];
                    }
                }
                smr.bones = newBones;
                if (smr.rootBone != null && masterBones.TryGetValue(smr.rootBone.name, out var newRoot))
                    smr.rootBone = newRoot;
                smr.updateWhenOffscreen = true;
                Debug.Log($"[LuukePackBuilder] Rebound {garment.name}: {matched}/{srcBones.Length} bones matched to master SM_Body_01 rig");
            }
        }

        private static void RenderStudioGauntletAndIcons(Dictionary<string, GameObject> prefabs, ClothingCullingProfile customShirtCulling)
        {
            Scene previewScene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            SetupNeutralStudioLighting(previewScene);

            // Pre-build ground-truth cloth heatmap meshes from the saved prefabs BEFORE spawning scene instances
            var shirtHeatmapMesh = BuildClothHeatmapMeshFromPrefab(prefabs["Human_Shirt_Luuke_VNeck_White"], refMaxDist: 0.062f);
            var pantsHeatmapMesh = BuildClothHeatmapMeshFromPrefab(prefabs["Human_Pants_Luuke_Jeans_Grey"], refMaxDist: 0.050f);
            var heatmapTex = CreateHeatmapGradientTexture();
            var heatmapMat = MakeHeatmapMaterial(heatmapTex);
            var darkNeutralMat = MakeNeutralPreviewMat(new Color(0.20f, 0.21f, 0.23f));

            var instances = new Dictionary<string, GameObject>(StringComparer.OrdinalIgnoreCase);
            foreach (var kv in prefabs)
            {
                var inst = (GameObject)PrefabUtility.InstantiatePrefab(kv.Value, previewScene);
                inst.transform.position = Vector3.zero;
                inst.transform.rotation = Quaternion.identity;
                inst.transform.localScale = Vector3.one;
                foreach (var c in inst.GetComponentsInChildren<UnityEngine.Cloth>(true))
                    c.enabled = false; // Disable only on EditMode preview-scene copies!
                instances[kv.Key] = inst;
            }

            var bodyInst = instances["Human_Body_Luuke_Athletic_Unique"];
            var masterBones = new Dictionary<string, Transform>(StringComparer.OrdinalIgnoreCase);
            foreach (var t in bodyInst.GetComponentsInChildren<Transform>(true))
                if (!masterBones.ContainsKey(t.name))
                    masterBones[t.name] = t;

            foreach (var spec in Items)
            {
                if (spec.Name == "Human_Body_Luuke_Athletic_Unique" || spec.IsHeadgear) continue;
                RebindSkinnedMeshToSkeleton(instances[spec.Name], masterBones);
            }

            Transform headBone = FindHeadBone(bodyInst) ?? FindHeadBone(instances["Human_Bust_Luuke_Face_Unique"]);
            if (headBone != null)
            {
                Debug.Log($"[LuukePackBuilder] Master HeadBone={headBone.name} pos={headBone.position:F4} rot={headBone.rotation.eulerAngles:F2}");
                foreach (var spec in Items)
                {
                    if (!spec.IsHeadgear) continue;
                    var hg = instances[spec.Name];
                    hg.transform.SetParent(headBone, false);
                    hg.transform.localPosition = Vector3.zero;
                    hg.transform.localRotation = Quaternion.identity;
                    hg.transform.localScale = Vector3.one;
                }
            }

            var cullingCtrl = bodyInst.AddComponent<ClothingCullingController>();
            var reg = AssetDatabase.LoadAssetAtPath<ClothingCullingRegistry>($"{SdkCullingDir}/Default Clothing Culling.asset");
            var bodySmr = bodyInst.GetComponentInChildren<SkinnedMeshRenderer>(true);
            var bustSmr = instances["Human_Bust_Luuke_Face_Unique"].GetComponentInChildren<SkinnedMeshRenderer>(true);
            var targets = new[]
            {
                new ClothingCullingController.Target { renderer = bodySmr, region = CullingRegion.Body },
                new ClothingCullingController.Target { renderer = bustSmr, region = CullingRegion.Bust },
            };
            var garments = new List<ClothingCullingController.Garment>();
            if (customShirtCulling != null)
                garments.Add(new ClothingCullingController.Garment { owner = instances["Human_Shirt_Luuke_VNeck_White"], profile = customShirtCulling });
            if (reg != null)
            {
                var lp = reg.Get((int)ClothingClipType.LongPants);
                if (lp != null) garments.Add(new ClothingCullingController.Garment { owner = instances["Human_Pants_Luuke_Jeans_Grey"], profile = lp });
                var sh = reg.Get((int)ClothingClipType.Shoes);
                if (sh != null) garments.Add(new ClothingCullingController.Garment { owner = instances["Human_Shoes_Luuke_LowTop_Black"], profile = sh });
            }
            cullingCtrl.Configure(targets, garments.ToArray());

            Color studioBg = new Color(0.24f, 0.25f, 0.28f, 1f);

            void SetEquipped(string hatName, bool showGlasses = true)
            {
                foreach (var spec in Items)
                {
                    bool active = !spec.IsHeadgear;
                    if (spec.Name == hatName) active = true;
                    if (spec.Name == "Human_Eyewear_Luuke_Glasses_Black") active = showGlasses;
                    instances[spec.Name].SetActive(active);
                }
                cullingCtrl.Refresh();
            }

            void RenderSheet(string fileName, int pw, int ph, (Vector3 pos, Vector3 tgt, float fov)[] views)
            {
                var sheet = new Texture2D(pw * views.Length, ph, TextureFormat.RGB24, false);
                for (int i = 0; i < views.Length; i++)
                {
                    var panel = RenderCameraToTex(views[i].pos, views[i].tgt, views[i].fov, pw, ph, studioBg, transparent: false);
                    sheet.SetPixels(i * pw, 0, pw, ph, panel.GetPixels());
                    UnityEngine.Object.DestroyImmediate(panel);
                }
                sheet.Apply();
                string outPath = Path.Combine(ExportRoot, fileName);
                File.WriteAllBytes(outPath, sheet.EncodeToPNG());
                UnityEngine.Object.DestroyImmediate(sheet);
                Debug.Log($"[LuukePackBuilder] Rendered HDRP sheet -> {outPath}");
            }

            // GAUNTLET 1: Full-body 5-panel verify sheet
            SetEquipped("Human_Hat_TSG_Evolution_White", showGlasses: true);
            RenderSheet("hdrp_luuke_verify.png", 512, 640, new[]
            {
                (new Vector3(0.00f, 0.94f,  2.70f), new Vector3(0f, 0.89f, 0f), 40f),
                (new Vector3(1.60f, 1.04f,  2.10f), new Vector3(0f, 0.89f, 0f), 40f),
                (new Vector3(0.12f, 1.56f,  0.64f), new Vector3(0f, 1.54f, 0.02f), 34f),
                (new Vector3(0.00f, 0.94f, -2.70f), new Vector3(0f, 0.89f, 0f), 40f),
                (new Vector3(0.42f, 0.22f,  0.60f), new Vector3(0f, 0.08f, 0.06f), 36f),
            });

            // GAUNTLET 2: Helmetless Hair_Tan + Glasses close-up
            SetEquipped("Human_Hat_Luuke_Hair_Tan", showGlasses: true);
            RenderSheet("hdrp_luuke_face_closeup_helmetless.png", 640, 640, new[]
            {
                (new Vector3( 0.00f, 1.62f, 0.62f), new Vector3(0f, 1.61f, 0.02f), 28f),
                (new Vector3( 0.34f, 1.64f, 0.52f), new Vector3(0f, 1.61f, 0.02f), 28f),
                (new Vector3(-0.60f, 1.62f, 0.14f), new Vector3(0f, 1.61f, 0.00f), 28f),
            });

            // GAUNTLET 3: White TSG Evolution + Glasses close-up
            SetEquipped("Human_Hat_TSG_Evolution_White", showGlasses: true);
            RenderSheet("hdrp_luuke_face_closeup_tsg.png", 640, 640, new[]
            {
                (new Vector3( 0.06f, 1.62f, 0.64f), new Vector3(0f, 1.61f, 0.02f), 29f),
                (new Vector3( 0.38f, 1.65f, 0.50f), new Vector3(0f, 1.61f, 0.02f), 29f),
                (new Vector3(-0.62f, 1.62f, 0.10f), new Vector3(0f, 1.61f, 0.00f), 29f),
            });

            // GAUNTLET 4: Matte Black TSG Evolution close-up
            SetEquipped("Human_Hat_TSG_Evolution_Black", showGlasses: true);
            RenderSheet("hdrp_luuke_face_closeup_tsg_black.png", 640, 640, new[]
            {
                (new Vector3( 0.06f, 1.62f, 0.64f), new Vector3(0f, 1.61f, 0.02f), 29f),
                (new Vector3( 0.38f, 1.65f, 0.50f), new Vector3(0f, 1.61f, 0.02f), 29f),
            });

            // GAUNTLET 5: NATIVE CLOTH WEIGHT HEATMAP SHEET (V-Neck Shirt + Grey Jeans!)
            // Top Row:    Luuke V-Neck White [Front | 3/4 | Back]
            // Bottom Row: Luuke Jeans Grey   [Front | 3/4 | Back]
            {
                SetEquipped("Human_Hat_Luuke_Hair_Tan", showGlasses: false);
                int pw = 512, ph = 560, legendH = 20;
                var sheet = new Texture2D(pw * 3, ph * 2 + legendH, TextureFormat.RGB24, false);
                Color hmBg = new Color(0.11f, 0.12f, 0.14f, 1f);

                var shirtSmr = instances["Human_Shirt_Luuke_VNeck_White"].GetComponentInChildren<SkinnedMeshRenderer>(true);
                var pantsSmr = instances["Human_Pants_Luuke_Jeans_Grey"].GetComponentInChildren<SkinnedMeshRenderer>(true);
                var origShirtMesh = shirtSmr.sharedMesh;
                var origShirtMats = shirtSmr.sharedMaterials;
                var origPantsMesh = pantsSmr.sharedMesh;
                var origPantsMats = pantsSmr.sharedMaterials;

                // Top Row: V-Neck Shirt heatmap (neutralize pants so shirt pops)
                shirtSmr.sharedMesh = shirtHeatmapMesh;
                shirtSmr.sharedMaterials = new[] { heatmapMat };
                pantsSmr.sharedMaterials = new[] { darkNeutralMat };
                {
                    var p0 = RenderCameraToTex(new Vector3(0.00f, 1.20f,  1.48f), new Vector3(0f, 1.18f, 0f), 36f, pw, ph, hmBg, false);
                    var p1 = RenderCameraToTex(new Vector3(0.84f, 1.22f,  1.24f), new Vector3(0f, 1.18f, 0f), 36f, pw, ph, hmBg, false);
                    var p2 = RenderCameraToTex(new Vector3(0.00f, 1.20f, -1.48f), new Vector3(0f, 1.18f, 0f), 36f, pw, ph, hmBg, false);
                    sheet.SetPixels(0 * pw, legendH + ph, pw, ph, p0.GetPixels());
                    sheet.SetPixels(1 * pw, legendH + ph, pw, ph, p1.GetPixels());
                    sheet.SetPixels(2 * pw, legendH + ph, pw, ph, p2.GetPixels());
                    UnityEngine.Object.DestroyImmediate(p0);
                    UnityEngine.Object.DestroyImmediate(p1);
                    UnityEngine.Object.DestroyImmediate(p2);
                }

                // Bottom Row: Grey Jeans heatmap (hide shirt temporarily so waistband, 3D belt & upper hips are 100% visible!)
                shirtSmr.sharedMesh = origShirtMesh;
                shirtSmr.sharedMaterials = origShirtMats;
                instances["Human_Shirt_Luuke_VNeck_White"].SetActive(false);
                cullingCtrl.Refresh();
                pantsSmr.sharedMesh = pantsHeatmapMesh;
                pantsSmr.sharedMaterials = new[] { heatmapMat };
                {
                    var p0 = RenderCameraToTex(new Vector3(0.00f, 0.56f,  1.88f), new Vector3(0f, 0.54f, 0f), 36f, pw, ph, hmBg, false);
                    var p1 = RenderCameraToTex(new Vector3(1.10f, 0.58f,  1.52f), new Vector3(0f, 0.54f, 0f), 36f, pw, ph, hmBg, false);
                    var p2 = RenderCameraToTex(new Vector3(0.00f, 0.56f, -1.88f), new Vector3(0f, 0.54f, 0f), 36f, pw, ph, hmBg, false);
                    sheet.SetPixels(0 * pw, legendH, pw, ph, p0.GetPixels());
                    sheet.SetPixels(1 * pw, legendH, pw, ph, p1.GetPixels());
                    sheet.SetPixels(2 * pw, legendH, pw, ph, p2.GetPixels());
                    UnityEngine.Object.DestroyImmediate(p0);
                    UnityEngine.Object.DestroyImmediate(p1);
                    UnityEngine.Object.DestroyImmediate(p2);
                }

                DrawHeatmapLegendStrip(sheet, legendH);
                sheet.Apply();

                // Restore original meshes/materials & re-enable shirt
                instances["Human_Shirt_Luuke_VNeck_White"].SetActive(true);
                shirtSmr.sharedMesh = origShirtMesh;
                shirtSmr.sharedMaterials = origShirtMats;
                pantsSmr.sharedMesh = origPantsMesh;
                pantsSmr.sharedMaterials = origPantsMats;
                cullingCtrl.Refresh();

                string hmOut = Path.Combine(ExportRoot, "hdrp_luuke_cloth_heatmap.png");
                File.WriteAllBytes(hmOut, sheet.EncodeToPNG());
                UnityEngine.Object.DestroyImmediate(sheet);
                Debug.Log($"[LuukePackBuilder] Rendered Cloth Weight Heatmap -> {hmOut}");
            }

            // 1920x1080 Studio Mod.io Cover
            var cover = new Texture2D(1920, 1080, TextureFormat.RGB24, false);
            SetEquipped("Human_Hat_TSG_Evolution_White", showGlasses: true);
            var cLeft = RenderCameraToTex(new Vector3(0.75f, 0.98f, 2.38f), new Vector3(0f, 0.92f, 0f), 38f, 960, 1080, new Color(0.16f, 0.18f, 0.21f, 1f), transparent: false);
            var cTopR = RenderCameraToTex(new Vector3(0.32f, 1.65f, 0.58f), new Vector3(0f, 1.61f, 0.02f), 30f, 960, 540, new Color(0.19f, 0.21f, 0.24f, 1f), transparent: false);
            SetEquipped("Human_Hat_Luuke_Hair_Tan", showGlasses: true);
            var cBotR = RenderCameraToTex(new Vector3(-0.22f, 1.63f, 0.60f), new Vector3(0f, 1.61f, 0.02f), 30f, 960, 540, new Color(0.21f, 0.23f, 0.26f, 1f), transparent: false);
            cover.SetPixels(0, 0, 960, 1080, cLeft.GetPixels());
            cover.SetPixels(960, 540, 960, 540, cTopR.GetPixels());
            cover.SetPixels(960, 0, 960, 540, cBotR.GetPixels());
            cover.Apply();
            string coverOut = Path.Combine(ExportRoot, "LuukeCharacter_cover_1920x1080.png");
            File.WriteAllBytes(coverOut, cover.EncodeToPNG());
            UnityEngine.Object.DestroyImmediate(cLeft);
            UnityEngine.Object.DestroyImmediate(cTopR);
            UnityEngine.Object.DestroyImmediate(cBotR);
            UnityEngine.Object.DestroyImmediate(cover);
            Debug.Log($"[LuukePackBuilder] Rendered 1920x1080 cover -> {coverOut}");

            // Restore unculled Body mesh & unparent headgear before rendering isolated 256x256 RGBA shop icons
            cullingCtrl.Restore();
            UnityEngine.Object.DestroyImmediate(cullingCtrl);
            foreach (var spec in Items)
            {
                if (spec.IsHeadgear)
                {
                    instances[spec.Name].transform.SetParent(null, true);
                    SceneManager.MoveGameObjectToScene(instances[spec.Name], previewScene);
                }
            }

            foreach (var spec in Items)
            {
                foreach (var kv in instances) kv.Value.SetActive(kv.Key == spec.Name);
                Bounds b = ComputeBounds(instances[spec.Name]);
                Vector3 c = b.center;
                float r = Mathf.Max(b.extents.x, Mathf.Max(b.extents.y, b.extents.z), 0.06f);
                Vector3 camPos = spec.IsHeadgear
                    ? c + new Vector3(r * 1.25f, r * 0.30f, r * 3.15f)
                    : c + new Vector3(r * 0.85f, r * 0.30f, r * 3.05f);
                var iconTex = RenderCameraToTex(camPos, c, 34f, 256, 256, new Color(0f, 0f, 0f, 0f), transparent: true);
                byte[] png = iconTex.EncodeToPNG();
                UnityEngine.Object.DestroyImmediate(iconTex);
                if (png.Length < 4000)
                    throw new InvalidOperationException($"[LuukePackBuilder] Shop icon for '{spec.Name}' rendered blank ({png.Length} bytes)!");
                File.WriteAllBytes(Path.Combine(Path.GetFullPath(IconDir), $"{spec.Name}_Icon.png"), png);
                File.WriteAllBytes(Path.Combine(SourceRoot, "icons", $"{spec.Name}_Icon.png"), png);
            }
            Debug.Log($"[LuukePackBuilder] Rendered {Items.Length} transparent 256x256 RGBA shop icons");

            UnityEngine.Object.DestroyImmediate(shirtHeatmapMesh);
            UnityEngine.Object.DestroyImmediate(pantsHeatmapMesh);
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
            AddDir("StudioKey",  new Vector3(24f, 154f, 0f),  8200f, new Color(1.00f, 0.97f, 0.93f));
            AddDir("StudioFill", new Vector3(16f, -142f, 0f), 3400f, new Color(0.88f, 0.93f, 1.00f));
            AddDir("StudioRim",  new Vector3(22f, 22f, 0f),   3800f, new Color(1.00f, 0.98f, 0.96f));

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
            cam.nearClipPlane = 0.05f;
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

        private static Transform FindHeadBone(GameObject root)
        {
            foreach (var t in root.GetComponentsInChildren<Transform>(true))
                if (t.name.Equals("mixamorig:Head", StringComparison.OrdinalIgnoreCase) || t.name.Equals("Head", StringComparison.OrdinalIgnoreCase))
                    return t;
            return null;
        }

        private static Bounds ComputeBounds(GameObject go)
        {
            var rends = go.GetComponentsInChildren<Renderer>(true);
            bool has = false;
            var b = new Bounds(go.transform.position, Vector3.one * 0.1f);
            foreach (var r in rends)
            {
                if (!has) { b = r.bounds; has = true; }
                else b.Encapsulate(r.bounds);
            }
            return b;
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
