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
    /// Stages, renders full HDRP visual-verification sheets + 1920x1080 cover + 9 transparent
    /// 256x256 RGBA shop icons, validates (ContentPackValidator: 0 Errors, 0 Warnings), builds
    /// (AddressablesPackBuilder), and dual-installs the AAA 9-item 'LuukeCharacter' BMX Streets pack:
    ///   1. Human_Body_Luuke_Athletic_Unique   (SM_Body_01.fbx, neck-matched fair skin)
    ///   2. Human_Bust_Luuke_Face_Unique       (3D likeness morph of Matt_Bust.fbx, 2x full-UV0)
    ///   3. Human_Hat_Luuke_Hair_Tan           (Separate Human_Hat: sculpted sandy-blonde side-swept hair)
    ///   4. Human_Hat_TSG_Evolution_White      (Separate Human_Hat: 3D stadium vents, EPS, flush red straps)
    ///   5. Human_Hat_TSG_Evolution_Black      (Separate Human_Hat: stealth matte-black TSG variant)
    ///   6. Human_Eyewear_Luuke_Glasses_Black  (Sleek thin dark rectangular-panto optical frames)
    ///   7. Human_Shirt_Luuke_VNeck_White      (Tailored V-neck white tee + custom V-neck culling profile)
    ///   8. Human_Pants_Luuke_Jeans_Grey       (Slim ash-grey denim + 3D raised black belt & silver buckle)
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
            public bool RequireReadable;      // true for Human_Bust (SDK validator rule!)
            public bool DisableShadowCast;    // true for thin wire glasses (prevents cheek double-ring shadows)
            public bool HideInDefaultEquip;
            public ClothingClipType ClipType;
            public CharacterFeatureFlags DisableFeatures;

            public ItemSpec(
                string name, string matName, string sdkFbx,
                string alb, int albMax, string nrm, int nrmMax, string mask, int maskMax,
                bool hasMetal, bool isHeadgear, bool requireReadable, bool disableShadowCast,
                bool hideDefault, ClothingClipType clipType, CharacterFeatureFlags disableFeatures)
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
            }
        }

        private static readonly ItemSpec[] Items =
        {
            new ItemSpec("Human_Body_Luuke_Athletic_Unique",  "Luuke_Body_Mat",      SdkHumanDir + "/SM_Body_01.fbx", "luuke_body_alb.png",      512, "luuke_body_nrm.png",    256, "luuke_body_mask.png",    256, false, false, true,  false, false, ClothingClipType.None,      CharacterFeatureFlags.None),
            new ItemSpec("Human_Bust_Luuke_Face_Unique",      "Luuke_Bust_Mat",      null,                            "luuke_bust_alb.png",     1024, "luuke_bust_nrm.png",    512, "luuke_bust_mask.png",    512, false, false, true,  false, false, ClothingClipType.None,      CharacterFeatureFlags.None),
            new ItemSpec("Human_Hat_Luuke_Hair_Tan",          "Luuke_Hair_Mat",      null,                            "luuke_hair_alb.png",      512, "luuke_hair_nrm.png",    256, "luuke_hair_mask.png",    256, false, true,  false, false, true,  ClothingClipType.None,      CharacterFeatureFlags.Hair),
            new ItemSpec("Human_Hat_TSG_Evolution_White",     "Luuke_TSG_White_Mat", null,                            "luuke_tsg_white_alb.png",1024, "luuke_tsg_nrm.png",     256, "luuke_tsg_mask.png",     256, false, true,  false, false, false, ClothingClipType.None,      CharacterFeatureFlags.Hair),
            new ItemSpec("Human_Hat_TSG_Evolution_Black",     "Luuke_TSG_Black_Mat", null,                            "luuke_tsg_black_alb.png", 512, "luuke_tsg_nrm.png",     256, "luuke_tsg_mask.png",     256, false, true,  false, false, true,  ClothingClipType.None,      CharacterFeatureFlags.Hair),
            new ItemSpec("Human_Eyewear_Luuke_Glasses_Black", "Luuke_Glasses_Mat",   null,                            "luuke_glasses_alb.png",   128, "luuke_glasses_nrm.png", 128, "luuke_glasses_mask.png", 128, true,  true,  false, true,  false, ClothingClipType.None,      CharacterFeatureFlags.None),
            new ItemSpec("Human_Shirt_Luuke_VNeck_White",     "Luuke_Shirt_Mat",     null,                            "luuke_shirt_alb.png",     512, "luuke_shirt_nrm.png",   256, "luuke_shirt_mask.png",   256, false, false, false, false, false, ClothingClipType.Custom,    CharacterFeatureFlags.None),
            new ItemSpec("Human_Pants_Luuke_Jeans_Grey",      "Luuke_Pants_Mat",     null,                            "luuke_pants_alb.png",     512, "luuke_pants_nrm.png",   256, "luuke_pants_mask.png",   256, true,  false, false, false, false, ClothingClipType.LongPants, CharacterFeatureFlags.None),
            new ItemSpec("Human_Shoes_Luuke_LowTop_Black",    "Luuke_Shoes_Mat",     SdkHumanDir + "/Dak_Shoes.fbx",  "luuke_shoes_alb.png",     512, "luuke_shoes_nrm.png",   256, "luuke_shoes_mask.png",   256, false, false, false, false, false, ClothingClipType.Shoes,     CharacterFeatureFlags.None),
        };

        [MenuItem("Tools/Luuke42/Build Luuke Character Pack (AAA 9-Item Likeness)")]
        public static void BuildAndExportAll()
        {
            Debug.Log("[LuukePackBuilder] === Starting AAA 9-Item Luuke BMX Streets Build ===");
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

            // 4. Create MG_Clothing HDRP materials
            var templateMat = AssetDatabase.LoadAssetAtPath<Material>(ClothingTemplatePath);
            var clothingShader = Shader.Find("MGShaders/HDRP/Lit/MG_Clothing");
            if (templateMat == null && clothingShader == null)
                throw new InvalidOperationException("Neither MG_Clothing_Template.mat nor shader MGShaders/HDRP/Lit/MG_Clothing found!");

            var itemMats = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            foreach (var spec in Items)
                itemMats[spec.Name] = MakeClothingMat(spec, templateMat, clothingShader);
            AssetDatabase.SaveAssets();

            // 5. Configure FBX importers & create prefabs
            var prefabs = new List<GameObject>();
            var prefabMap = new Dictionary<string, GameObject>(StringComparer.OrdinalIgnoreCase);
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
                instance.transform.localPosition = Vector3.zero;
                instance.transform.localRotation = Quaternion.identity;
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

            // 6. Render HDRP Verification Gauntlet + Cover + 9 Transparent 256x256 Shop Icons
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
            pack.summary = "Luuke custom BMX Streets character pack (9 items + icons): sculpted likeness bust, separate sandy-blonde side-swept hair, Matte White & Black TSG Evolution helmets with 3D vents, slim rectangular glasses, white V-neck tee, ash-grey jeans with 3D leather belt & black/white skate shoes.";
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

            // Log detailed per-item telemetry
            LogPackTelemetry(prefabs, rules);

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

            // 10. Dual-install byte-for-byte identically to BOTH Steam & Documents custom folders!
            string builtFolder = Path.Combine(ExportRoot, "LuukeCharacter");
            if (!Directory.Exists(builtFolder))
                throw new DirectoryNotFoundException($"Expected Addressables build output missing: {builtFolder}");

            foreach (var dstDir in new[] { SteamInstallDir, DocsInstallDir })
            {
                if (Directory.Exists(dstDir)) Directory.Delete(dstDir, true);
                CopyDirectoryRecursive(builtFolder, dstDir);
                Debug.Log($"[LuukePackBuilder] Installed LuukeCharacter mod -> {dstDir}");
            }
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

                        // Keep upper front chest visible inside our deep V-neck opening!
                        float ax = Mathf.Abs(ctr.x);
                        float vneckY = 1.335f + 0.068f * Mathf.Pow(Mathf.Clamp01(ax / 0.115f), 1.35f);
                        bool inVNeckOpening = (ctr.z > 0.005f) && (ax < 0.118f) && (ctr.y > vneckY - 0.012f);
                        // Also keep waist/hip skin below our tailored hip-length shirt hem visible (jeans cover below 0.985)!
                        bool belowTailoredHem = ctr.y < 0.955f;
                        // Explicitly cull back-shoulder / upper-trapezius body tris covered by the shirt (ZERO back-shoulder poke-through!)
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

            profile.legacyClipType = 0; // Custom user-authored profile
            profile.masks = newMasks.ToArray();
            EditorUtility.SetDirty(profile);
            AssetDatabase.SaveAssets();
            Debug.Log($"[LuukePackBuilder] Built V-Neck Shirt Culling Profile: hidden={keptHidden}, unhidden(V-neck/hem)={unhiddenCount}");
            return profile;
        }

        private static void LogPackTelemetry(List<GameObject> prefabs, ContentValidationRules rules)
        {
            Debug.Log("[LuukePackBuilder] === Per-Item Validation Telemetry ===");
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
                Debug.Log($"  ITEM {go.name,-36} verts={vc,5} texMB={itemTexBytes / (1024f * 1024f):F2}MB [{string.Join(", ", texInfo)}] ({clipInfo})");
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

            var instances = new Dictionary<string, GameObject>(StringComparer.OrdinalIgnoreCase);
            foreach (var kv in prefabs)
            {
                var inst = (GameObject)PrefabUtility.InstantiatePrefab(kv.Value, previewScene);
                inst.transform.position = Vector3.zero;
                inst.transform.rotation = Quaternion.identity;
                inst.transform.localScale = Vector3.one;
                instances[kv.Key] = inst;
            }

            // Build master bone lookup from SM_Body_01 and rebind ALL skinned parts onto the single live skeleton
            // (mirrors exact BMX Streets runtime behavior, eliminating Dak_Shoes & Pants bind-pose offsets!)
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

            // Attach rigid headgear/eyewear to master mixamorig:Head bone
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

            // Apply official MashBox SDK ClothingCullingController (V-neck custom shirt + LongPants + Shoes)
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

            // GAUNTLET 1: Full-body 5-panel verify sheet (White TSG + Glasses + V-Neck + Ash-Grey Jeans + Belt + Shoes)
            SetEquipped("Human_Hat_TSG_Evolution_White", showGlasses: true);
            RenderSheet("hdrp_luuke_verify.png", 512, 640, new[]
            {
                (new Vector3(0.00f, 0.94f,  2.70f), new Vector3(0f, 0.89f, 0f), 40f),  // Front full body
                (new Vector3(1.60f, 1.04f,  2.10f), new Vector3(0f, 0.89f, 0f), 40f),  // 3/4 full body
                (new Vector3(0.12f, 1.56f,  0.64f), new Vector3(0f, 1.54f, 0.02f), 34f), // Head + Neck seam + V-neck
                (new Vector3(0.00f, 0.94f, -2.70f), new Vector3(0f, 0.89f, 0f), 40f),  // Back full body (shoulders, belt, ankles)
                (new Vector3(0.42f, 0.22f,  0.60f), new Vector3(0f, 0.08f, 0.06f), 36f), // Shoes & ankles close-up
            });

            // GAUNTLET 2: Helmetless Hair_Tan + Glasses close-up (Front, 3/4, Side Profile vs user_ref04!)
            SetEquipped("Human_Hat_Luuke_Hair_Tan", showGlasses: true);
            RenderSheet("hdrp_luuke_face_closeup_helmetless.png", 640, 640, new[]
            {
                (new Vector3( 0.00f, 1.62f, 0.62f), new Vector3(0f, 1.61f, 0.02f), 28f), // Front portrait
                (new Vector3( 0.34f, 1.64f, 0.52f), new Vector3(0f, 1.61f, 0.02f), 28f), // 3/4 right portrait
                (new Vector3(-0.60f, 1.62f, 0.14f), new Vector3(0f, 1.61f, 0.00f), 28f), // Side profile
            });

            // GAUNTLET 3: White TSG Evolution + Red Straps + Glasses close-up (Front, 3/4 Right logo/vents, Side Profile vs user_ref01!)
            SetEquipped("Human_Hat_TSG_Evolution_White", showGlasses: true);
            RenderSheet("hdrp_luuke_face_closeup_tsg.png", 640, 640, new[]
            {
                (new Vector3( 0.06f, 1.62f, 0.64f), new Vector3(0f, 1.61f, 0.02f), 29f), // Front selfie angle
                (new Vector3( 0.38f, 1.65f, 0.50f), new Vector3(0f, 1.61f, 0.02f), 29f), // 3/4 wearer's right (TSG logo + vents + red straps!)
                (new Vector3(-0.62f, 1.62f, 0.10f), new Vector3(0f, 1.61f, 0.00f), 29f), // Side strap & ear fit
            });

            // GAUNTLET 4: Matte Black TSG Evolution close-up (Front & 3/4)
            SetEquipped("Human_Hat_TSG_Evolution_Black", showGlasses: true);
            RenderSheet("hdrp_luuke_face_closeup_tsg_black.png", 640, 640, new[]
            {
                (new Vector3( 0.06f, 1.62f, 0.64f), new Vector3(0f, 1.61f, 0.02f), 29f),
                (new Vector3( 0.38f, 1.65f, 0.50f), new Vector3(0f, 1.61f, 0.02f), 29f),
            });

            // 1920x1080 Studio Mod.io Cover (Left half: Full Rider with White TSG; Right half: Helmetless Hair_Tan portrait + 3/4 TSG!)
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

            // Restore unculled Body mesh & unparent headgear from bodyInst's HeadBone before rendering
            // isolated 256x256 transparent shop icons (otherwise disabling bodyInst hides its headgear children!)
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
                // Frame headgear & bust with crisp hero 3/4 angle and comfortable margin so nothing clips icon borders!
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
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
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
