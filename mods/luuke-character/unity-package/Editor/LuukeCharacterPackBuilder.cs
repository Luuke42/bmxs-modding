#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using MashBoxSDK.Clothing;
using MashBoxSDK.ContentTools;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Luuke42.Character.Editor
{
    /// <summary>
    /// Stages, renders HDRP verification sheets + 256x256 RGBA shop icons, validates
    /// (ContentPackValidator: 0 Errors, 0 Warnings), builds (AddressablesPackBuilder),
    /// and installs the AAA 'LuukeCharacter' BMX Streets pack on official MashBox SDK Human meshes:
    ///   - Human_Body_Luuke_Athletic_Unique   (SM_Body_01.fbx)
    ///   - Human_Bust_Luuke_Face_Unique       (Matt_Bust.fbx)
    ///   - Human_Eyewear_Luuke_Glasses_Black  (Blender 5.3 millimeter-fitted optical glasses)
    ///   - Human_Hat_TSG_Evolution_White      (Blender 5.3 TSG helmet + recessed 3D vents + red straps)
    ///   - Human_Hat_TSG_Evolution_Black      (Blender 5.3 TSG helmet + recessed 3D vents + black straps)
    ///   - Human_Shirt_Luuke_VNeck_White      (Culling_Shirt.fbx)
    ///   - Human_Pants_Luuke_Jeans_Grey       (Human_Pants_Punch_WC.fbx)
    ///   - Human_Shoes_Luuke_LowTop_Black     (Dak_Shoes.fbx)
    /// </summary>
    public static class LuukeCharacterPackBuilder
    {
        private const string SdkHumanDir = "Packages/com.mg.mashbox.sdk/Runtime/Characters/Human";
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
            public string SdkFbx;
            public string AlbFile;
            public int AlbMax;
            public string NrmFile;
            public int NrmMax;
            public string MaskFile;
            public int MaskMax;
            public bool HasMetal;
            public bool IsHeadgear;
            public bool HideInDefaultEquip;
            public ClothingClipType ClipType;

            public ItemSpec(string name, string matName, string sdkFbx, string alb, int albMax, string nrm, int nrmMax, string mask, int maskMax, bool hasMetal, bool isHeadgear, bool hideDefault, ClothingClipType clipType)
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
                HideInDefaultEquip = hideDefault;
                ClipType = clipType;
            }
        }

        private static readonly ItemSpec[] Items =
        {
            new ItemSpec("Human_Body_Luuke_Athletic_Unique",  "Luuke_Body_Mat",      SdkHumanDir + "/SM_Body_01.fbx",           "luuke_body_alb.png",       512, "luuke_body_nrm.png",    256, "luuke_body_mask.png",    256, false, false, false, ClothingClipType.None),
            new ItemSpec("Human_Bust_Luuke_Face_Unique",      "Luuke_Bust_Mat",      SdkHumanDir + "/Matt_Bust.fbx",            "luuke_bust_alb.png",      1024, "luuke_bust_nrm.png",    256, "luuke_bust_mask.png",    256, false, false, false, ClothingClipType.None),
            new ItemSpec("Human_Eyewear_Luuke_Glasses_Black", "Luuke_Glasses_Mat",   null,                                      "luuke_glasses_alb.png",    128, "luuke_glasses_nrm.png", 128, "luuke_glasses_mask.png", 128, true,  true,  false, ClothingClipType.None),
            new ItemSpec("Human_Hat_TSG_Evolution_White",     "Luuke_TSG_White_Mat", null,                                      "luuke_tsg_white_alb.png",  512, "luuke_tsg_nrm.png",     256, "luuke_tsg_mask.png",     256, false, true,  false, ClothingClipType.None),
            new ItemSpec("Human_Hat_TSG_Evolution_Black",     "Luuke_TSG_Black_Mat", null,                                      "luuke_tsg_black_alb.png",  512, "luuke_tsg_nrm.png",     256, "luuke_tsg_mask.png",     256, false, true,  true,  ClothingClipType.None),
            new ItemSpec("Human_Shirt_Luuke_VNeck_White",     "Luuke_Shirt_Mat",     SdkHumanDir + "/Culling_Shirt.fbx",        "luuke_shirt_alb.png",      512, "luuke_shirt_nrm.png",   256, "luuke_shirt_mask.png",   256, false, false, false, ClothingClipType.ShortSleeve),
            new ItemSpec("Human_Pants_Luuke_Jeans_Grey",      "Luuke_Pants_Mat",     SdkHumanDir + "/Human_Pants_Punch_WC.fbx", "luuke_pants_alb.png",      512, "luuke_pants_nrm.png",   256, "luuke_pants_mask.png",   256, true,  false, false, ClothingClipType.LongPants),
            new ItemSpec("Human_Shoes_Luuke_LowTop_Black",    "Luuke_Shoes_Mat",     SdkHumanDir + "/Dak_Shoes.fbx",            "luuke_shoes_alb.png",      512, "luuke_shoes_nrm.png",   256, "luuke_shoes_mask.png",   256, false, false, false, ClothingClipType.Shoes),
        };

        [MenuItem("Tools/Luuke42/Build Luuke Character Pack (AAA SDK Meshes)")]
        public static void BuildAndExportAll()
        {
            Debug.Log("[LuukePackBuilder] === Starting AAA Luuke BMX Streets Build (Official SDK Meshes) ===");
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
            foreach (var spec in Items)
            {
                keepTex.Add(spec.AlbFile);
                keepTex.Add(spec.NrmFile);
                keepTex.Add(spec.MaskFile);
                keepMat.Add(spec.MatName + ".mat");
                if (spec.SdkFbx == null) keepFbx.Add(spec.Name + ".fbx");
            }
            CleanDirExcept(TexDir, keepTex);
            CleanDirExcept(MatDir, keepMat);
            CleanDirExcept(FbxDir, keepFbx);

            foreach (var spec in Items)
            {
                if (spec.SdkFbx == null)
                {
                    string srcFbx = Path.Combine(SourceRoot, "fbx", spec.Name + ".fbx");
                    if (!File.Exists(srcFbx)) throw new FileNotFoundException($"Missing headgear FBX: {srcFbx}");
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

            foreach (var spec in Items)
            {
                ConfigureTexture($"{TexDir}/{spec.AlbFile}", isNormal: false, isSrgb: true, maxSize: spec.AlbMax);
                ConfigureTexture($"{TexDir}/{spec.NrmFile}", isNormal: true, isSrgb: false, maxSize: spec.NrmMax);
                ConfigureTexture($"{TexDir}/{spec.MaskFile}", isNormal: false, isSrgb: false, maxSize: spec.MaskMax);
            }

            var templateMat = AssetDatabase.LoadAssetAtPath<Material>(ClothingTemplatePath);
            var clothingShader = Shader.Find("MGShaders/HDRP/Lit/MG_Clothing");
            if (templateMat == null && clothingShader == null)
                throw new InvalidOperationException("Neither MG_Clothing_Template.mat nor shader MGShaders/HDRP/Lit/MG_Clothing found!");

            var itemMats = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            foreach (var spec in Items)
                itemMats[spec.Name] = MakeClothingMat(spec, templateMat, clothingShader);
            AssetDatabase.SaveAssets();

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
                    mi.animationType = ModelImporterAnimationType.None;
                    mi.isReadable = false;
                    mi.materialImportMode = ModelImporterMaterialImportMode.None;
                    mi.globalScale = 1f;
                    mi.importNormals = ModelImporterNormals.Import;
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
                    rend.sharedMaterials = new[] { singleMat };

                if (spec.ClipType != ClothingClipType.None)
                {
                    var clip = instance.GetComponent<ClothingClipSettings>();
                    if (clip == null) clip = instance.AddComponent<ClothingClipSettings>();
                    clip.clipType = spec.ClipType;
                }

                string prefabPath = $"{PrefabDir}/{spec.Name}.prefab";
                var saved = PrefabUtility.SaveAsPrefabAsset(instance, prefabPath);
                UnityEngine.Object.DestroyImmediate(instance);
                prefabs.Add(saved);
                prefabMap[spec.Name] = saved;
            }
            AssetDatabase.SaveAssets();

            RenderStudioVerificationAndIcons(prefabMap, "hdrp_luuke_verify.png");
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

            var pack = AssetDatabase.LoadAssetAtPath<ContentPackDefinition>(PackAssetPath);
            if (pack == null)
            {
                pack = ScriptableObject.CreateInstance<ContentPackDefinition>();
                AssetDatabase.CreateAsset(pack, PackAssetPath);
            }
            pack.PackGroup = "LuukeCharacter";
            pack.PublisingToGameName = "BMXS";
            pack.summary = "Luuke custom BMX Streets character pack on official studio Human meshes: athletic body, likeness bust, slim beveled rectangular glasses, Matte White + Matte Black TSG Evolution helmets with recessed 3D vents, white cotton tee, washed grey denim with black leather belt, and black/white cupsole skate shoes.";
            pack._items = prefabs;
            pack._icons = icons;
            pack.BuildToCustomFolder = false;
            EditorUtility.SetDirty(pack);
            AssetDatabase.SaveAssets();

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
            if (errCount > 0)
                throw new InvalidOperationException($"ContentPackValidator reported {errCount} error(s), {warnCount} warning(s). Aborting build.");
            Debug.Log($"[LuukePackBuilder] ContentPackValidator PASSED with {errCount} Errors, {warnCount} Warnings!");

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

            string builtFolder = Path.Combine(ExportRoot, "LuukeCharacter");
            if (Directory.Exists(builtFolder))
            {
                if (Directory.Exists(GameInstallDir)) Directory.Delete(GameInstallDir, true);
                CopyDirectoryRecursive(builtFolder, GameInstallDir);
                Debug.Log($"[LuukePackBuilder] Installed LuukeCharacter mod -> {GameInstallDir}");
            }
            else
            {
                throw new DirectoryNotFoundException($"Expected Addressables build output missing: {builtFolder}");
            }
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

        private static void RenderStudioVerificationAndIcons(Dictionary<string, GameObject> prefabs, string sheetFileName)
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

            Transform headBone = FindHeadBone(instances["Human_Bust_Luuke_Face_Unique"]);
            if (headBone != null)
            {
                Debug.Log($"[LuukePackBuilder] HeadBone={headBone.name} pos={headBone.position:F4} rot={headBone.rotation.eulerAngles:F2} lossyScale={headBone.lossyScale:F4}");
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
            else
            {
                foreach (var spec in Items)
                    if (spec.IsHeadgear) instances[spec.Name].transform.position = new Vector3(0f, 1.53628f, 0.00271f);
            }

            // Hide alternate black helmet during assembled hero verification sheet
            foreach (var spec in Items)
                instances[spec.Name].SetActive(!spec.HideInDefaultEquip);

            int pw = 512, ph = 640;
            var sheet = new Texture2D(pw * 5, ph, TextureFormat.RGB24, false);
            var views = new (Vector3 pos, Vector3 tgt, float fov)[]
            {
                (new Vector3(0.00f, 0.94f, 2.75f), new Vector3(0f, 0.89f, 0f), 40f),
                (new Vector3(1.65f, 1.06f, 2.15f), new Vector3(0f, 0.89f, 0f), 40f),
                (new Vector3(0.14f, 1.64f, 0.68f), new Vector3(0f, 1.63f, 0.02f), 32f),
                (new Vector3(0.00f, 0.94f, -2.75f),new Vector3(0f, 0.89f, 0f), 40f),
                (new Vector3(0.46f, 0.24f, 0.64f), new Vector3(0f, 0.07f, 0.08f), 36f)
            };
            for (int i = 0; i < views.Length; i++)
            {
                var panel = RenderCameraToTex(views[i].pos, views[i].tgt, views[i].fov, pw, ph, new Color(0.24f, 0.25f, 0.28f, 1f), transparent: false);
                sheet.SetPixels(i * pw, 0, pw, ph, panel.GetPixels());
                UnityEngine.Object.DestroyImmediate(panel);
            }
            sheet.Apply();
            string outSheet = Path.Combine(ExportRoot, sheetFileName);
            File.WriteAllBytes(outSheet, sheet.EncodeToPNG());
            UnityEngine.Object.DestroyImmediate(sheet);
            Debug.Log($"[LuukePackBuilder] Rendered HDRP verification sheet -> {outSheet}");

            foreach (var spec in Items)
            {
                foreach (var kv in instances) kv.Value.SetActive(kv.Key == spec.Name);
                Bounds b = ComputeBounds(instances[spec.Name]);
                Vector3 c = b.center;
                float r = Mathf.Max(b.extents.x, Mathf.Max(b.extents.y, b.extents.z), 0.06f);
                Vector3 camPos = c + new Vector3(r * 0.85f, r * 0.35f, r * 2.55f);
                var iconTex = RenderCameraToTex(camPos, c, 34f, 256, 256, new Color(0f, 0f, 0f, 0f), transparent: true);
                byte[] png = iconTex.EncodeToPNG();
                UnityEngine.Object.DestroyImmediate(iconTex);
                File.WriteAllBytes(Path.Combine(Path.GetFullPath(IconDir), $"{spec.Name}_Icon.png"), png);
                File.WriteAllBytes(Path.Combine(SourceRoot, "icons", $"{spec.Name}_Icon.png"), png);
            }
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
                Type hd = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalLightData");
                if (hd != null)
                {
                    Component hdL = go.AddComponent(hd);
                    Type unitT = FindType("UnityEngine.Rendering.HighDefinition.LightUnit");
                    MethodInfo setInt = unitT != null ? hd.GetMethod("SetIntensity", new[] { typeof(float), unitT }) : null;
                    if (setInt != null && unitT != null) setInt.Invoke(hdL, new object[] { lux, Enum.Parse(unitT, "Lux") });
                }
            }
            AddDir("StudioKey",  new Vector3(26f, 152f, 0f),  8000f, new Color(1.00f, 0.97f, 0.93f));
            AddDir("StudioFill", new Vector3(16f, -142f, 0f), 3200f, new Color(0.86f, 0.92f, 1.00f));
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
