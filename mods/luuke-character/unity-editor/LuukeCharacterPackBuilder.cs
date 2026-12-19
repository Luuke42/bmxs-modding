#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using MashBoxSDK.Clothing;
using MashBoxSDK.ContentTools;
using UnityEditor;
using UnityEngine;

namespace Luuke42.Character.Editor
{
    /// <summary>
    /// Stages, validates (ContentPackValidator), builds (AddressablesPackBuilder), and installs
    /// the complete 'Luuke' BMX Streets Teil-Mod Character Pack (8 items + 8 RGBA shop icons):
    ///   - Human_Body_Luuke_Athletic_Unique
    ///   - Human_Bust_Luuke_Face_Unique
    ///   - Human_Eyewear_Luuke_Glasses_Black
    ///   - Human_Hat_TSG_Evolution_White
    ///   - Human_Hat_TSG_Evolution_Black
    ///   - Human_Shirt_Luuke_VNeck_White
    ///   - Human_Pants_Luuke_Jeans_Grey
    ///   - Human_Shoes_Luuke_LowTop_Black
    /// Every item uses EXACTLY 1 material with required shader MGShaders/HDRP/Lit/MG_Clothing.
    /// </summary>
    public static class LuukeCharacterPackBuilder
    {
        private const string SourceRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/luuke-character";
        private const string AssetRoot = "Assets/LuukeCharacter";
        private const string FbxDir = AssetRoot + "/FBX";
        private const string TexDir = AssetRoot + "/Textures";
        private const string MatDir = AssetRoot + "/Materials";
        private const string PrefabDir = AssetRoot + "/Prefabs";
        private const string IconDir = AssetRoot + "/Icons";
        private const string PackAssetPath = "Assets/Content/LuukeCharacter.asset";
        private const string ExportRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/luuke-character/output";
        private const string GameInstallDir = "C:/Program Files (x86)/Steam/steamapps/common/BMX Streets/BMX Streets_Data/StreamingAssets/Addressables/Customization/Local Custom/LuukeCharacter";
        private const string ClothingTemplatePath = "Packages/com.mg.mashbox.sdk/Shaders/HDRP/Lit/Clothing/Resources/MG_Clothing_Template.mat";

        private sealed class ItemSpec
        {
            public string Name;
            public string MatName;
            public string AlbFile;
            public int AlbMaxSize;
            public string NrmFile;
            public float Metallic;
            public float Smoothness;
            public ClothingClipType ClipType;
            public bool ReadWrite;

            public ItemSpec(
                string name,
                string matName,
                string albFile,
                int albMaxSize,
                string nrmFile,
                float metallic,
                float smoothness,
                ClothingClipType clipType,
                bool rw = false)
            {
                Name = name;
                MatName = matName;
                AlbFile = albFile;
                AlbMaxSize = albMaxSize;
                NrmFile = nrmFile;
                Metallic = metallic;
                Smoothness = smoothness;
                ClipType = clipType;
                ReadWrite = rw;
            }
        }

        private static readonly ItemSpec[] Items =
        {
            new ItemSpec("Human_Body_Luuke_Athletic_Unique", "Luuke_Body_Mat", "luuke_skin_albedo.png", 512, null, 0f, 0.38f, ClothingClipType.None, rw: true),
            new ItemSpec("Human_Bust_Luuke_Face_Unique", "Luuke_Bust_Mat", "luuke_bust_atlas.png", 1024, null, 0f, 0.40f, ClothingClipType.None, rw: true),
            new ItemSpec("Human_Eyewear_Luuke_Glasses_Black", "Luuke_Glasses_Mat", "luuke_glasses_atlas.png", 256, null, 0.78f, 0.68f, ClothingClipType.None),
            new ItemSpec("Human_Hat_TSG_Evolution_White", "Luuke_TSG_White_Mat", "luuke_tsg_white_atlas.png", 1024, null, 0f, 0.42f, ClothingClipType.None),
            new ItemSpec("Human_Hat_TSG_Evolution_Black", "Luuke_TSG_Black_Mat", "luuke_tsg_black_atlas.png", 1024, null, 0f, 0.44f, ClothingClipType.None),
            new ItemSpec("Human_Shirt_Luuke_VNeck_White", "Luuke_Shirt_Mat", "luuke_shirt_albedo.png", 512, "cotton_nrm.png", 0f, 0.16f, ClothingClipType.ShortSleeve),
            new ItemSpec("Human_Pants_Luuke_Jeans_Grey", "Luuke_Pants_Mat", "luuke_pants_atlas.png", 512, "denim_nrm.png", 0f, 0.18f, ClothingClipType.LongPants),
            new ItemSpec("Human_Shoes_Luuke_LowTop_Black", "Luuke_Shoes_Mat", "luuke_shoes_atlas.png", 512, "shoe_nrm.png", 0f, 0.20f, ClothingClipType.Shoes),
        };

        [MenuItem("Tools/Luuke42/Build Luuke Character Pack")]
        public static void BuildAndExportAll()
        {
            Debug.Log("[LuukePackBuilder] === Starting Luuke BMX Streets Teil-Mod Build ===");
            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");

            EnsureDir(FbxDir);
            EnsureDir(TexDir);
            EnsureDir(MatDir);
            EnsureDir(PrefabDir);
            EnsureDir(IconDir);
            EnsureDir("Assets/Content");
            Directory.CreateDirectory(ExportRoot);

            // Clean stale leftover materials & textures from prior multi-material draft
            var keepTex = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
            {
                "cotton_nrm.png",
                "denim_nrm.png",
                "shoe_nrm.png",
            };
            var keepMat = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var spec in Items)
            {
                keepTex.Add(spec.AlbFile);
                keepMat.Add(spec.MatName + ".mat");
            }
            CleanDirExcept(TexDir, keepTex);
            CleanDirExcept(MatDir, keepMat);

            // 1. Copy source FBXs, single-material textures, normals, and icons into Unity project
            CopyFileSet(Path.Combine(SourceRoot, "fbx"), FbxDir, "*.fbx");
            CopyFileSet(Path.Combine(SourceRoot, "icons"), IconDir, "*.png");
            foreach (var spec in Items)
            {
                var src = Path.Combine(SourceRoot, "textures", spec.AlbFile);
                var dst = Path.Combine(Path.GetFullPath(TexDir), spec.AlbFile);
                if (!File.Exists(src))
                    throw new FileNotFoundException($"Missing texture: {src}");
                File.Copy(src, dst, true);
            }
            foreach (var fn in new[] { "cotton_nrm.png", "denim_nrm.png", "shoe_nrm.png" })
            {
                var src = Path.Combine(SourceRoot, "extracted", fn);
                var dst = Path.Combine(Path.GetFullPath(TexDir), fn);
                if (File.Exists(src)) File.Copy(src, dst, true);
            }
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            // 2. Configure texture import settings (lean compressed sizes for <5MB SDK budget!)
            foreach (var spec in Items)
            {
                ConfigureTexture($"{TexDir}/{spec.AlbFile}", isNormal: false, maxSize: spec.AlbMaxSize);
            }
            ConfigureTexture(TexDir + "/cotton_nrm.png", isNormal: true, maxSize: 512);
            ConfigureTexture(TexDir + "/denim_nrm.png", isNormal: true, maxSize: 512);
            ConfigureTexture(TexDir + "/shoe_nrm.png", isNormal: true, maxSize: 512);

            foreach (var spec in Items)
            {
                var iconPath = $"{IconDir}/{spec.Name}_Icon.png";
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
            }

            // 3. Clone MG_Clothing_Template.mat (MGShaders/HDRP/Lit/MG_Clothing) — EXACTLY 1 material per item!
            var templateMat = AssetDatabase.LoadAssetAtPath<Material>(ClothingTemplatePath);
            var clothingShader = Shader.Find("MGShaders/HDRP/Lit/MG_Clothing");
            if (templateMat == null && clothingShader == null)
                throw new InvalidOperationException("Neither MG_Clothing_Template.mat nor shader MGShaders/HDRP/Lit/MG_Clothing found!");

            var itemMats = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            foreach (var spec in Items)
            {
                var nrmPath = string.IsNullOrEmpty(spec.NrmFile) ? null : $"{TexDir}/{spec.NrmFile}";
                var mat = MakeClothingMat(spec.MatName, templateMat, clothingShader, $"{TexDir}/{spec.AlbFile}", nrmPath, spec.Metallic, spec.Smoothness);
                itemMats[spec.Name] = mat;
            }
            AssetDatabase.SaveAssets();

            // 4. Configure FBX ModelImporters & create all 8 validated Prefabs
            var prefabs = new List<GameObject>();
            var icons = new List<Texture2D>();
            foreach (var spec in Items)
            {
                var fbxPath = $"{FbxDir}/{spec.Name}.fbx";
                var mi = AssetImporter.GetAtPath(fbxPath) as ModelImporter;
                if (mi == null)
                    throw new FileNotFoundException($"Missing FBX in Unity project: {fbxPath}");

                mi.importAnimation = false;
                mi.animationType = ModelImporterAnimationType.None;
                mi.isReadable = spec.ReadWrite;
                mi.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
                mi.globalScale = 1f;
                mi.SaveAndReimport();

                var srcGo = AssetDatabase.LoadAssetAtPath<GameObject>(fbxPath);
                if (srcGo == null)
                    throw new InvalidOperationException($"Failed to load FBX asset: {fbxPath}");

                var instance = (GameObject)PrefabUtility.InstantiatePrefab(srcGo);
                instance.name = spec.Name;
                instance.transform.localPosition = Vector3.zero;
                instance.transform.localRotation = Quaternion.identity;
                instance.transform.localScale = Vector3.one;

                // Strip any Animator component (forbidden by ContentPackValidator!)
                foreach (var anim in instance.GetComponentsInChildren<Animator>(true))
                    UnityEngine.Object.DestroyImmediate(anim);

                // Assign EXACTLY 1 MG_Clothing material per item Renderer
                var singleMat = itemMats[spec.Name];
                foreach (var rend in instance.GetComponentsInChildren<Renderer>(true))
                {
                    rend.sharedMaterials = new[] { singleMat };
                }

                // Add ClothingClipSettings for clothing parts
                if (spec.ClipType != ClothingClipType.None)
                {
                    var clip = instance.GetComponent<ClothingClipSettings>() ?? instance.AddComponent<ClothingClipSettings>();
                    clip.clipType = spec.ClipType;
                }

                var prefabPath = $"{PrefabDir}/{spec.Name}.prefab";
                var saved = PrefabUtility.SaveAsPrefabAsset(instance, prefabPath);
                UnityEngine.Object.DestroyImmediate(instance);
                prefabs.Add(saved);

                var iconTex = AssetDatabase.LoadAssetAtPath<Texture2D>($"{IconDir}/{spec.Name}_Icon.png");
                if (iconTex != null) icons.Add(iconTex);
            }

            // 5. Create/update ContentPackDefinition & run ContentPackValidator
            var pack = AssetDatabase.LoadAssetAtPath<ContentPackDefinition>(PackAssetPath);
            if (pack == null)
            {
                pack = ScriptableObject.CreateInstance<ContentPackDefinition>();
                AssetDatabase.CreateAsset(pack, PackAssetPath);
            }
            pack.PackGroup = "LuukeCharacter";
            pack.PublisingToGameName = "BMXS";
            pack.summary = "Luuke custom BMX Streets character pack: athletic body, likeness bust, rectangular glasses, white V-neck, light-grey jeans with black leather belt, black skate shoes, and Matte White + Matte Black TSG Evolution helmets.";
            pack._items = prefabs;
            pack._icons = icons;
            pack.BuildToCustomFolder = false;
            EditorUtility.SetDirty(pack);
            AssetDatabase.SaveAssets();

            var rules = AssetDatabase.LoadAssetAtPath<ContentValidationRules>("Packages/com.mg.mashbox.sdk/ContentTools/ContentValidationRules.asset");
            var issues = ContentPackValidator.ValidatePack(pack, rules);
            int errCount = 0;
            foreach (var iss in issues)
            {
                if (iss.severity == ContentPackValidator.Severity.Error)
                {
                    errCount++;
                    Debug.LogError($"[LuukePackValidator ERROR] {iss.message}");
                }
                else
                {
                    Debug.Log($"[LuukePackValidator {iss.severity}] {iss.message}");
                }
            }
            if (errCount > 0)
            {
                throw new InvalidOperationException($"ContentPackValidator reported {errCount} error(s). Aborting build.");
            }
            Debug.Log($"[LuukePackBuilder] ContentPackValidator PASSED with 0 errors ({issues.Count} info/warn).");

            // 6. Build Addressables pack!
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

            // 7. Mirror output folder straight into BMX Streets Customization directory!
            var builtFolder = Path.Combine(ExportRoot, "LuukeCharacter");
            if (Directory.Exists(builtFolder))
            {
                if (Directory.Exists(GameInstallDir))
                    Directory.Delete(GameInstallDir, true);
                CopyDirectoryRecursive(builtFolder, GameInstallDir);
                Debug.Log($"[LuukePackBuilder] Installed LuukeCharacter mod -> {GameInstallDir}");
            }
            else
            {
                Debug.LogWarning($"[LuukePackBuilder] Expected output folder not found yet: {builtFolder} (may need second run after ENABLE_JSON_CATALOG recompile).");
            }
        }

        private static void EnsureDir(string assetDir)
        {
            Directory.CreateDirectory(Path.GetFullPath(assetDir));
        }

        private static void CleanDirExcept(string assetDir, HashSet<string> keepFiles)
        {
            var fullDir = Path.GetFullPath(assetDir);
            if (!Directory.Exists(fullDir)) return;
            foreach (var file in Directory.GetFiles(fullDir))
            {
                var fn = Path.GetFileName(file);
                if (fn.EndsWith(".meta", StringComparison.OrdinalIgnoreCase)) continue;
                if (!keepFiles.Contains(fn))
                {
                    AssetDatabase.DeleteAsset($"{assetDir}/{fn}");
                    if (File.Exists(file)) File.Delete(file);
                }
            }
        }

        private static void CopyFileSet(string srcDir, string dstAssetDir, string pattern)
        {
            if (!Directory.Exists(srcDir)) return;
            var dstFull = Path.GetFullPath(dstAssetDir);
            Directory.CreateDirectory(dstFull);
            foreach (var src in Directory.GetFiles(srcDir, pattern))
            {
                File.Copy(src, Path.Combine(dstFull, Path.GetFileName(src)), true);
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

        private static void ConfigureTexture(string assetPath, bool isNormal, int maxSize)
        {
            var imp = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (imp == null) return;
            imp.textureType = isNormal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            imp.maxTextureSize = maxSize;
            imp.textureCompression = TextureImporterCompression.Compressed;
            imp.SaveAndReimport();
        }

        private static Material MakeClothingMat(string name, Material templateMat, Shader fallbackShader, string albPath, string nrmPath, float metallic, float smoothness)
        {
            var path = $"{MatDir}/{name}.mat";
            if (AssetDatabase.LoadAssetAtPath<Material>(path) != null)
            {
                AssetDatabase.DeleteAsset(path);
            }

            var mat = templateMat != null
                ? new Material(templateMat) { name = name }
                : new Material(fallbackShader) { name = name };
            AssetDatabase.CreateAsset(mat, path);

            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", Color.white);
            if (mat.HasProperty("_Color")) mat.SetColor("_Color", Color.white);
            if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", metallic);
            if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", smoothness);
            if (mat.HasProperty("_SmoothnessRemapMin")) mat.SetFloat("_SmoothnessRemapMin", 0f);
            if (mat.HasProperty("_SmoothnessRemapMax")) mat.SetFloat("_SmoothnessRemapMax", smoothness);

            if (!string.IsNullOrEmpty(albPath))
            {
                var t = AssetDatabase.LoadAssetAtPath<Texture2D>(albPath);
                if (t != null)
                {
                    if (mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", t);
                    if (mat.HasProperty("_MainTex")) mat.SetTexture("_MainTex", t);
                }
            }
            if (!string.IsNullOrEmpty(nrmPath) && mat.HasProperty("_NormalMap"))
            {
                var tn = AssetDatabase.LoadAssetAtPath<Texture2D>(nrmPath);
                if (tn != null)
                {
                    mat.SetTexture("_NormalMap", tn);
                    mat.EnableKeyword("_NORMALMAP");
                }
            }
            EditorUtility.SetDirty(mat);
            return mat;
        }
    }
}
#endif
