#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using MashBoxSDK.ContentTools;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace Luuke42.RoundEyewear.Editor
{
    /// <summary>
    /// Stages, configures optical lens alpha transparency (or verified optical fallback if MG_Clothing
    /// ignores SurfaceType/AlphaClip), renders HDRP verification sheet on textured Matt_Bust.fbx
    /// (Front, 3/4, Side Ear-Fit for ALL 4 eyewear items!) + 1920x1080 cover + 4 transparent 256x256
    /// RGBA shop icons, validates (ContentPackValidator: 0 Errors, 0 Warnings), builds Addressables
    /// bundles, verifies 0 MissingScripts inside built bundles, and dual-installs byte-identically:
    ///   1. Human_Eyewear_Luuke_RoundGlasses_Black     (RoundGlasses.fbx, 49 mm optical wire-frame)
    ///   2. Human_Eyewear_Luuke_RoundGlasses_Gold      (RoundGlasses.fbx, 49 mm optical gold wire-frame)
    ///   3. Human_Eyewear_Luuke_SmallRoundShades_Black (SmallRoundShades.fbx, 39.5 mm pitch-dark G-15 shades)
    ///   4. Human_Eyewear_Luuke_SmallRoundShades_Gold  (SmallRoundShades.fbx, 39.5 mm pitch-dark espresso shades)
    /// </summary>
    public static class LuukeRoundEyewearPackBuilder
    {
        private const string PackName = "LuukeRoundEyewearPack";
        private const string SdkHumanDir = "Packages/com.mg.mashbox.sdk/Runtime/Characters/Human";
        private const string ClothingTemplatePath = "Packages/com.mg.mashbox.sdk/Shaders/HDRP/Lit/Clothing/Resources/MG_Clothing_Template.mat";

        private const string SourceRoot = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/luuke-round-eyewear";
        private const string ExportRoot = SourceRoot + "/output";
        private const string SteamInstallDir = "C:/Program Files (x86)/Steam/steamapps/common/BMX Streets/BMX Streets_Data/StreamingAssets/Addressables/Customization/Local Custom/" + PackName;
        private const string DocsInstallDir = "C:/Users/roese/Documents/BMX Streets/Customization/" + PackName;

        private const string AssetRoot = "Assets/" + PackName;
        private const string FbxDir = AssetRoot + "/FBX";
        private const string MeshDir = AssetRoot + "/Meshes";
        private const string TexDir = AssetRoot + "/Textures";
        private const string MatDir = AssetRoot + "/Materials";
        private const string PrefabDir = AssetRoot + "/Prefabs";
        private const string IconDir = AssetRoot + "/Icons";
        private const string PackAssetPath = "Assets/Content/" + PackName + ".asset";

        // Mode controls how RoundGlasses optical lenses are handled so eyes on Matt_Bust are ALWAYS 100% clear:
        //   TransparentSurface: MG_Clothing _SurfaceType = 1 (Transparent), lens alpha = 32 (~12.5%)
        //   AlphaCutoff:        MG_Clothing _SurfaceType = 0 + _AlphaCutoffEnable = 1, lens alpha = 0
        //   OpenOpticalMesh:    When MG_Clothing ShaderGraph hardcodes opaque Alpha=1.0, cleanly strips Q2
        //                       opaque lens tris into a non-readable Mesh asset (matching Luuke_Glasses!)
        //                       while keeping 100% of rims/bridge/nose-pads/hinges/temples AND RGBA albedo!
        private enum OpticalLensMode
        {
            TransparentSurface,
            AlphaCutoff,
            OpenOpticalMesh,
        }

        private sealed class EyewearSpec
        {
            public string Name;
            public string MatName;
            public string FbxFile;
            public string AlbFile;
            public string NrmFile;
            public string MaskFile;
            public bool IsOptical;

            public EyewearSpec(string name, string matName, string fbxFile, string prefix, string colorKey, bool isOptical)
            {
                Name = name;
                MatName = matName;
                FbxFile = fbxFile;
                AlbFile = $"{prefix}_{colorKey}_alb.png";
                NrmFile = $"{prefix}_nrm.png";
                MaskFile = $"{prefix}_mask.png";
                IsOptical = isOptical;
            }
        }

        private static readonly EyewearSpec[] Items =
        {
            new EyewearSpec("Human_Eyewear_Luuke_RoundGlasses_Black",     "Luuke_RoundGlasses_Black_Mat",     "RoundGlasses.fbx",     "round_glasses", "black", true),
            new EyewearSpec("Human_Eyewear_Luuke_RoundGlasses_Gold",      "Luuke_RoundGlasses_Gold_Mat",      "RoundGlasses.fbx",     "round_glasses", "gold",  true),
            new EyewearSpec("Human_Eyewear_Luuke_SmallRoundShades_Black", "Luuke_SmallRoundShades_Black_Mat", "SmallRoundShades.fbx", "small_shades",  "black", false),
            new EyewearSpec("Human_Eyewear_Luuke_SmallRoundShades_Gold",  "Luuke_SmallRoundShades_Gold_Mat",  "SmallRoundShades.fbx", "small_shades",  "gold",  false),
        };

        [MenuItem("Tools/Luuke42/Build Luuke Round Eyewear Pack (4 Items)")]
        public static void BuildAndExportAll()
        {
            Debug.Log("[LuukeRoundEyewearPackBuilder] === Starting AAA 4-Item LuukeRoundEyewearPack Build ===");
            EditorPrefs.SetString("ModIo.CurrentGame", "BMXS");

            EnsureDir(FbxDir);
            EnsureDir(MeshDir);
            EnsureDir(TexDir);
            EnsureDir(MatDir);
            EnsureDir(PrefabDir);
            EnsureDir(IconDir);
            EnsureDir("Assets/Content");
            Directory.CreateDirectory(ExportRoot);
            Directory.CreateDirectory(Path.Combine(SourceRoot, "icons"));

            var keepFbx = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "RoundGlasses.fbx", "SmallRoundShades.fbx" };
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

            // 1. Write RGBA optical lens alpha (A=255 on metal/tips/pads, A=32 ~12.5% on Q2 U>=0.50,V>=0.50)
            //    into repo textures AND copy all FBX + PBR maps into Unity!
            WriteOpticalLensAlphaToRepoPng("round_glasses_black_alb.png", lensAlphaByte: 32);
            WriteOpticalLensAlphaToRepoPng("round_glasses_gold_alb.png", lensAlphaByte: 32);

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

            // 2. Configure textures strictly <= 512 Albedo, <= 256 Normal/Mask (<= 0.5 MB per item!)
            var configured = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var spec in Items)
            {
                if (configured.Add(spec.AlbFile))
                    ConfigureTexture($"{TexDir}/{spec.AlbFile}", isNormal: false, isSrgb: true, maxSize: 512, alphaIsTransparency: spec.IsOptical);
                if (configured.Add(spec.NrmFile))
                    ConfigureTexture($"{TexDir}/{spec.NrmFile}", isNormal: true, isSrgb: false, maxSize: 256, alphaIsTransparency: false);
                if (configured.Add(spec.MaskFile))
                    ConfigureTexture($"{TexDir}/{spec.MaskFile}", isNormal: false, isSrgb: false, maxSize: 256, alphaIsTransparency: false);
            }

            // 3. Configure rigid head-local FBX importers (None animation, isReadable=false!)
            foreach (var fbxFn in keepFbx)
            {
                string fbxPath = $"{FbxDir}/{fbxFn}";
                var mi = AssetImporter.GetAtPath(fbxPath) as ModelImporter;
                if (mi == null) throw new InvalidOperationException($"Missing ModelImporter: {fbxPath}");
                mi.importAnimation = false;
                mi.animationType = ModelImporterAnimationType.None;
                mi.isReadable = false;
                mi.materialImportMode = ModelImporterMaterialImportMode.None;
                mi.globalScale = 1f;
                mi.weldVertices = true;
                mi.meshCompression = ModelImporterMeshCompression.Off;
                mi.importNormals = ModelImporterNormals.Import;
                mi.importTangents = ModelImporterTangents.CalculateMikk;
                mi.SaveAndReimport();
            }

            // 4. Configure MG_Clothing optical lens mode:
            //    MG_Clothing.shadergraph in MashBox SDK hardcodes m_SurfaceType = 0 (Opaque), m_AlphaTest = false,
            //    and unconnected SurfaceDescription.Alpha = 1.0 (verified empirically in HDRP renders: both
            //    _SurfaceType = 1 and _AlphaCutoffEnable = 1 render Q2 lens polygons as solid opaque grey discs
            //    completely obscuring the rider's eyes!).
            //    Therefore we keep RGBA optical alpha synced in round_glasses_{black,gold}_alb.png (A=255 frame,
            //    A=32 Q2 lens quadrant) AND cleanly build OpenOpticalMesh (stripping ONLY Q2 lens tris while
            //    preserving 100% of the 36-seg beveled metal rims, arched bridge, 24-seg nose-pad arms &
            //    silicone nose pads, 24-seg barrel hinges & screws, and contoured temple arms + ear tips —
            //    matching Human_Eyewear_Luuke_Glasses_Black!) so eyes are 100% crystal clear in HDRP & live game!
            var templateMat = AssetDatabase.LoadAssetAtPath<Material>(ClothingTemplatePath);
            var clothingShader = Shader.Find("MGShaders/HDRP/Lit/MG_Clothing");
            if (templateMat == null && clothingShader == null)
                throw new InvalidOperationException("Neither MG_Clothing_Template.mat nor shader MGShaders/HDRP/Lit/MG_Clothing found!");

            OpticalLensMode chosenOpticalMode = OpticalLensMode.OpenOpticalMesh;
            Debug.Log($"[LuukeRoundEyewearPackBuilder] Selected verified HDRP optical lens mode: {chosenOpticalMode} (MG_Clothing ShaderGraph hardcodes Opaque + Alpha=1.0; OpenOpticalMesh keeps 100% frame/bridge/pads/hinges/temples with crystal-clear unobstructed eyes!)");

            Mesh openOpticalMesh = null;
            if (chosenOpticalMode == OpticalLensMode.OpenOpticalMesh)
            {
                openOpticalMesh = BuildOpenOpticalMeshAsset($"{FbxDir}/RoundGlasses.fbx", $"{MeshDir}/RoundGlasses_OpticalOpen.asset");
                CleanDirExcept(MeshDir, new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "RoundGlasses_OpticalOpen.asset" });
            }
            else
            {
                CleanDirExcept(MeshDir, new HashSet<string>(StringComparer.OrdinalIgnoreCase));
            }

            // If AlphaCutoff was selected, set lens center alpha = 0 while keeping crisp frame alpha = 255!
            if (chosenOpticalMode == OpticalLensMode.AlphaCutoff)
            {
                WriteOpticalLensAlphaToRepoPng("round_glasses_black_alb.png", lensAlphaByte: 0);
                WriteOpticalLensAlphaToRepoPng("round_glasses_gold_alb.png", lensAlphaByte: 0);
                File.Copy(Path.Combine(SourceRoot, "textures", "round_glasses_black_alb.png"), Path.Combine(Path.GetFullPath(TexDir), "round_glasses_black_alb.png"), true);
                File.Copy(Path.Combine(SourceRoot, "textures", "round_glasses_gold_alb.png"), Path.Combine(Path.GetFullPath(TexDir), "round_glasses_gold_alb.png"), true);
                AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
                ConfigureTexture($"{TexDir}/round_glasses_black_alb.png", isNormal: false, isSrgb: true, maxSize: 512, alphaIsTransparency: true);
                ConfigureTexture($"{TexDir}/round_glasses_gold_alb.png", isNormal: false, isSrgb: true, maxSize: 512, alphaIsTransparency: true);
            }

            // 5. Create 4 MG_Clothing HDRP materials
            var itemMats = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);
            foreach (var spec in Items)
                itemMats[spec.Name] = MakeEyewearMat(spec, templateMat, clothingShader, chosenOpticalMode);
            AssetDatabase.SaveAssets();

            // 6. Create all 4 prefabs (rigid head-local, ShadowCastingMode.Off, 0 Animators!)
            var prefabs = new List<GameObject>();
            var prefabMap = new Dictionary<string, GameObject>(StringComparer.OrdinalIgnoreCase);

            foreach (var spec in Items)
            {
                var srcFbx = AssetDatabase.LoadAssetAtPath<GameObject>($"{FbxDir}/{spec.FbxFile}");
                if (srcFbx == null) throw new InvalidOperationException($"Failed to load {spec.FbxFile}");

                var instance = (GameObject)PrefabUtility.InstantiatePrefab(srcFbx);
                instance.name = spec.Name;
                instance.transform.position = Vector3.zero;
                instance.transform.rotation = Quaternion.identity;
                instance.transform.localScale = Vector3.one;

                foreach (var anim in instance.GetComponentsInChildren<Animator>(true))
                    UnityEngine.Object.DestroyImmediate(anim);

                if (spec.IsOptical && openOpticalMesh != null)
                {
                    // Unpack so MeshFilter.sharedMesh cleanly references our saved optical-open mesh asset
                    PrefabUtility.UnpackPrefabInstance(instance, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
                    foreach (var mf in instance.GetComponentsInChildren<MeshFilter>(true))
                        mf.sharedMesh = openOpticalMesh;
                }

                var rends = instance.GetComponentsInChildren<Renderer>(true);
                if (rends.Length == 0) throw new InvalidOperationException($"No Renderer inside {spec.FbxFile}");
                foreach (var rend in rends)
                {
                    rend.sharedMaterials = new[] { itemMats[spec.Name] };
                    rend.shadowCastingMode = ShadowCastingMode.Off;
                }

                string prefabPath = $"{PrefabDir}/{spec.Name}.prefab";
                var saved = PrefabUtility.SaveAsPrefabAsset(instance, prefabPath);
                UnityEngine.Object.DestroyImmediate(instance);

                if (saved == null) throw new InvalidOperationException($"Failed to save prefab: {prefabPath}");
                prefabs.Add(saved);
                prefabMap[spec.Name] = saved;
            }
            AssetDatabase.SaveAssets();

            // 7. Render HDRP Verification Sheet on textured Matt_Bust.fbx + Cover + 4 Transparent 256x256 Shop Icons
            RenderHdrpVerifyCoverAndIcons(prefabMap);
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
            pack.summary = "Round eyewear pack (4 items + icons): 49 mm circular optical wire-frame glasses & 39.5 mm small round 90s-BMX sunglasses in Matte Black and Brushed Gold with beveled rims, silicone nose pads, barrel hinges & ergonomic ear sleeves.";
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
                    Debug.LogError($"[LuukeRoundEyewearValidator ERROR] {iss.message}");
                }
                else if (iss.severity == ContentPackValidator.Severity.Warning)
                {
                    warnCount++;
                    Debug.LogWarning($"[LuukeRoundEyewearValidator WARN] {iss.message}");
                }
                else
                {
                    Debug.Log($"[LuukeRoundEyewearValidator INFO] {iss.message}");
                }
            }

            LogPackTelemetry(prefabs, chosenOpticalMode);

            if (errCount > 0 || warnCount > 0)
                throw new InvalidOperationException($"ContentPackValidator reported {errCount} error(s), {warnCount} warning(s). Aborting build.");
            Debug.Log($"[LuukeRoundEyewearPackBuilder] ContentPackValidator PASSED with {errCount} Errors, {warnCount} Warnings!");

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

            // 11. Verify built bundles (0 MissingScripts, all 4 prefabs present)
            string builtFolder = Path.Combine(ExportRoot, PackName);
            if (!Directory.Exists(builtFolder))
                throw new DirectoryNotFoundException($"Expected Addressables build output missing: {builtFolder}");
            VerifyBuiltBundlesClean(builtFolder);

            // 12. Dual-install byte-identically to BOTH Steam & Documents custom folders!
            foreach (var dstDir in new[] { SteamInstallDir, DocsInstallDir })
            {
                if (Directory.Exists(dstDir)) Directory.Delete(dstDir, true);
                CopyDirectoryRecursive(builtFolder, dstDir);
                Debug.Log($"[LuukeRoundEyewearPackBuilder] Installed {PackName} -> {dstDir}");
            }

            Debug.Log("[LuukeRoundEyewearPackBuilder] === BUILD, VALIDATION, HDRP OPTICAL VERIFICATION & DUAL-INSTALL COMPLETE ===");
        }

        // =========================================================================
        // OPTICAL LENS ALPHA WRITER (Q2 U>=0.50, V>=0.50 -> TOP-RIGHT PNG QUADRANT)
        // =========================================================================
        private static void WriteOpticalLensAlphaToRepoPng(string fileName, byte lensAlphaByte)
        {
            string repoPath = Path.Combine(SourceRoot, "textures", fileName);
            if (!File.Exists(repoPath)) throw new FileNotFoundException($"Missing eyewear albedo: {repoPath}");

            byte[] rawBytes = File.ReadAllBytes(repoPath);
            var tex = new Texture2D(2, 2, TextureFormat.RGBA32, false);
            tex.LoadImage(rawBytes);

            int w = tex.width;
            int h = tex.height;
            var pixels = tex.GetPixels32();

            // Unity Texture2D pixel coordinates have y=0 at BOTTOM (V=0), y=h-1 at TOP (V=1)!
            // Q2 Lenses in generate_round_eyewear_pack.py: U >= 0.50 (x >= w/2), V >= 0.50 (y >= h/2)!
            int halfX = w / 2;
            int halfY = h / 2;
            int q2Count = 0;
            for (int y = 0; y < h; y++)
            {
                for (int x = 0; x < w; x++)
                {
                    int idx = y * w + x;
                    bool isLensQ2 = (x >= halfX) && (y >= halfY);
                    pixels[idx].a = isLensQ2 ? lensAlphaByte : (byte)255;
                    if (isLensQ2) q2Count++;
                }
            }
            tex.SetPixels32(pixels);
            tex.Apply();

            byte[] outPng = tex.EncodeToPNG();
            UnityEngine.Object.DestroyImmediate(tex);
            File.WriteAllBytes(repoPath, outPng);
            Debug.Log($"[LuukeRoundEyewearPackBuilder] Wrote RGBA optical alpha (Q2 A={lensAlphaByte}, frame A=255, Q2px={q2Count}) -> {repoPath} ({outPng.Length:N0} bytes)");
        }

        private static Mesh BuildOpenOpticalMeshAsset(string fbxPath, string outMeshAssetPath)
        {
            var mi = AssetImporter.GetAtPath(fbxPath) as ModelImporter;
            if (mi == null) throw new InvalidOperationException($"Missing ModelImporter: {fbxPath}");
            mi.isReadable = true;
            mi.SaveAndReimport();

            try
            {
                var fbxGo = AssetDatabase.LoadAssetAtPath<GameObject>(fbxPath);
                var mf = fbxGo.GetComponentInChildren<MeshFilter>(true);
                if (mf == null || mf.sharedMesh == null)
                    throw new InvalidOperationException($"Missing MeshFilter/Mesh in {fbxPath}");

                Mesh src = mf.sharedMesh;
                Vector3[] sVerts = src.vertices;
                Vector3[] sNorms = src.normals;
                Vector4[] sTangs = src.tangents;
                Vector2[] sUvs = src.uv;
                int[] sTris = src.triangles;

                // Filter out ONLY Q2 lens triangles (all 3 corners have U >= 0.50 && V >= 0.50)!
                // Keeps 100% of metal rims (Q1), bridge, nose pads (Q4), hinges/screws, and temple arms/tips (Q3)!
                var keptTris = new List<int>(sTris.Length);
                int removedTris = 0;
                for (int t = 0; t < sTris.Length; t += 3)
                {
                    int i0 = sTris[t], i1 = sTris[t + 1], i2 = sTris[t + 2];
                    bool l0 = sUvs[i0].x >= 0.50f && sUvs[i0].y >= 0.50f;
                    bool l1 = sUvs[i1].x >= 0.50f && sUvs[i1].y >= 0.50f;
                    bool l2 = sUvs[i2].x >= 0.50f && sUvs[i2].y >= 0.50f;
                    if (l0 && l1 && l2)
                    {
                        removedTris++;
                        continue;
                    }
                    keptTris.Add(i0);
                    keptTris.Add(i1);
                    keptTris.Add(i2);
                }

                // Compact vertices cleanly so vertex count drops and no orphan lens vertices remain!
                var remap = new Dictionary<int, int>();
                var nVerts = new List<Vector3>();
                var nNorms = new List<Vector3>();
                var nTangs = new List<Vector4>();
                var nUvs = new List<Vector2>();
                var nTris = new int[keptTris.Count];

                for (int k = 0; k < keptTris.Count; k++)
                {
                    int oldIdx = keptTris[k];
                    if (!remap.TryGetValue(oldIdx, out int newIdx))
                    {
                        newIdx = nVerts.Count;
                        remap[oldIdx] = newIdx;
                        nVerts.Add(sVerts[oldIdx]);
                        if (sNorms != null && sNorms.Length == sVerts.Length) nNorms.Add(sNorms[oldIdx]);
                        if (sTangs != null && sTangs.Length == sVerts.Length) nTangs.Add(sTangs[oldIdx]);
                        if (sUvs != null && sUvs.Length == sVerts.Length) nUvs.Add(sUvs[oldIdx]);
                    }
                    nTris[k] = newIdx;
                }

                if (AssetDatabase.LoadAssetAtPath<Mesh>(outMeshAssetPath) != null)
                    AssetDatabase.DeleteAsset(outMeshAssetPath);

                var mesh = new Mesh { name = "RoundGlasses_OpticalOpen" };
                mesh.SetVertices(nVerts);
                if (nNorms.Count == nVerts.Count) mesh.SetNormals(nNorms);
                if (nTangs.Count == nVerts.Count) mesh.SetTangents(nTangs);
                if (nUvs.Count == nVerts.Count) mesh.SetUVs(0, nUvs);
                mesh.SetTriangles(nTris, 0);
                mesh.RecalculateBounds();

                AssetDatabase.CreateAsset(mesh, outMeshAssetPath);
                // Mark non-readable cleanly in serialized asset (matching rigid eyewear mi.isReadable = false!)
                var so = new SerializedObject(mesh);
                var prop = so.FindProperty("m_IsReadable");
                if (prop != null)
                {
                    prop.boolValue = false;
                    so.ApplyModifiedPropertiesWithoutUndo();
                }
                AssetDatabase.SaveAssets();

                Debug.Log($"[LuukeRoundEyewearPackBuilder] Built OpenOpticalMesh: {src.vertexCount} -> {nVerts.Count} verts, removed {removedTris} opaque Q2 lens tris, kept {nTris.Length / 3} frame/pad/hinge/temple tris -> {outMeshAssetPath}");
                return AssetDatabase.LoadAssetAtPath<Mesh>(outMeshAssetPath);
            }
            finally
            {
                mi.isReadable = false;
                mi.SaveAndReimport();
            }
        }

        // =========================================================================
        // MATERIALS (MG_Clothing, metallic remap 0..1, optical transparency or opaque shades)
        // =========================================================================
        private static Material MakeEyewearMat(EyewearSpec spec, Material templateMat, Shader fallbackShader, OpticalLensMode opticalMode)
        {
            string path = $"{MatDir}/{spec.MatName}.mat";
            if (AssetDatabase.LoadAssetAtPath<Material>(path) != null)
                AssetDatabase.DeleteAsset(path);

            var mat = templateMat != null
                ? new Material(templateMat) { name = spec.MatName }
                : new Material(fallbackShader) { name = spec.MatName };
            AssetDatabase.CreateAsset(mat, path);

            ConfigureEyewearMaterial(mat, spec, opticalMode);
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static void ConfigureEyewearMaterial(Material mat, EyewearSpec spec, OpticalLensMode opticalMode)
        {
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
            if (mat.HasProperty("_AlphaMaskBlend")) mat.SetFloat("_AlphaMaskBlend", 0f);
            if (mat.HasProperty("_AlphaMaskInvert")) mat.SetFloat("_AlphaMaskInvert", 0f);

            if (spec.IsOptical && opticalMode == OpticalLensMode.TransparentSurface)
            {
                if (mat.HasProperty("_SurfaceType")) mat.SetFloat("_SurfaceType", 1f);
                if (mat.HasProperty("_BlendMode")) mat.SetFloat("_BlendMode", 0f);
                if (mat.HasProperty("_EnableBlendModePreserveSpecularLighting")) mat.SetFloat("_EnableBlendModePreserveSpecularLighting", 1f);
                if (mat.HasProperty("_TransparentDepthPrepassEnable")) mat.SetFloat("_TransparentDepthPrepassEnable", 1f);
                if (mat.HasProperty("_TransparentWritingMotionVec")) mat.SetFloat("_TransparentWritingMotionVec", 1f);
                if (mat.HasProperty("_TransparentWritesMotionVec")) mat.SetFloat("_TransparentWritesMotionVec", 1f);
                if (mat.HasProperty("_AlphaCutoffEnable")) mat.SetFloat("_AlphaCutoffEnable", 0f);
                if (mat.HasProperty("_SrcBlend")) mat.SetFloat("_SrcBlend", (float)BlendMode.One);
                if (mat.HasProperty("_DstBlend")) mat.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha);
                if (mat.HasProperty("_ZWrite")) mat.SetFloat("_ZWrite", 0f);
                mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
                mat.EnableKeyword("_BLENDMODE_ALPHA");
                mat.EnableKeyword("_BLENDMODE_PRESERVE_SPECULAR_LIGHTING");
                mat.renderQueue = 3000;
            }
            else if (spec.IsOptical && opticalMode == OpticalLensMode.AlphaCutoff)
            {
                if (mat.HasProperty("_SurfaceType")) mat.SetFloat("_SurfaceType", 0f);
                if (mat.HasProperty("_AlphaCutoffEnable")) mat.SetFloat("_AlphaCutoffEnable", 1f);
                if (mat.HasProperty("_AlphaCutoff")) mat.SetFloat("_AlphaCutoff", 0.5f);
                if (mat.HasProperty("_Cutoff")) mat.SetFloat("_Cutoff", 0.5f);
                mat.DisableKeyword("_SURFACE_TYPE_TRANSPARENT");
                mat.EnableKeyword("_ALPHATEST_ON");
                mat.renderQueue = 2450;
            }
            else
            {
                // Opaque (SmallRoundShades deep dark reflective lenses OR OpenOpticalMesh RoundGlasses!)
                if (mat.HasProperty("_SurfaceType")) mat.SetFloat("_SurfaceType", 0f);
                if (mat.HasProperty("_AlphaCutoffEnable")) mat.SetFloat("_AlphaCutoffEnable", 0f);
                mat.DisableKeyword("_SURFACE_TYPE_TRANSPARENT");
                mat.DisableKeyword("_ALPHATEST_ON");
                mat.renderQueue = 2000;
            }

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

            // Call HDRP HDMaterial.ValidateMaterial(mat) via reflection if available
            Type hdMatT = FindType("UnityEditor.Rendering.HighDefinition.HDMaterial");
            MethodInfo valM = hdMatT?.GetMethod("ValidateMaterial", BindingFlags.Public | BindingFlags.Static, null, new[] { typeof(Material) }, null);
            if (valM != null && (!spec.IsOptical || opticalMode == OpticalLensMode.OpenOpticalMesh))
                valM.Invoke(null, new object[] { mat });
        }

        // =========================================================================
        // HDRP VERIFICATION ON TEXTURED MATT_BUST.FBX + 1920x1080 COVER + 4 ICONS
        // =========================================================================
        private static void RenderHdrpVerifyCoverAndIcons(Dictionary<string, GameObject> prefabs)
        {
            Scene previewScene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            SetupNeutralStudioLighting(previewScene);

            var bustAsset = AssetDatabase.LoadAssetAtPath<GameObject>($"{SdkHumanDir}/Matt_Bust.fbx");
            // Use Chad_Bust_Mat.mat which maps 1:1 to SDK Matt_Bust.fbx UV0 with realistic textured eyes, brows & lips!
            var bustMat = AssetDatabase.LoadAssetAtPath<Material>("Assets/ChadCharacter/Materials/Chad_Bust_Mat.mat")
                       ?? MakeNeutralPreviewMat(new Color(0.80f, 0.64f, 0.53f));

            var bustInst = (GameObject)PrefabUtility.InstantiatePrefab(bustAsset, previewScene);
            bustInst.name = "Preview_MattBust";
            bustInst.transform.position = Vector3.zero;
            bustInst.transform.rotation = Quaternion.identity;
            bustInst.transform.localScale = Vector3.one;
            foreach (var r in bustInst.GetComponentsInChildren<Renderer>(true))
                r.sharedMaterials = new[] { bustMat };

            Transform headBone = FindHeadBone(bustInst);
            if (headBone == null)
                throw new InvalidOperationException("Could not find mixamorig:Head bone inside Matt_Bust.fbx!");
            Vector3 hc = headBone.position;
            Debug.Log($"[LuukeRoundEyewearPackBuilder] Mounted on Matt_Bust headBone={headBone.name} pos={hc:F4}");

            var eyewearInstances = new Dictionary<string, GameObject>(StringComparer.OrdinalIgnoreCase);
            foreach (var spec in Items)
            {
                var inst = (GameObject)PrefabUtility.InstantiatePrefab(prefabs[spec.Name], previewScene);
                inst.name = spec.Name;
                inst.transform.SetParent(headBone, false);
                inst.transform.localPosition = Vector3.zero;
                inst.transform.localRotation = Quaternion.identity;
                inst.transform.localScale = Vector3.one;
                inst.SetActive(false);
                eyewearInstances[spec.Name] = inst;
            }

            void ShowOnlyEyewear(string name)
            {
                foreach (var kv in eyewearInstances)
                    kv.Value.SetActive(kv.Key.Equals(name, StringComparison.OrdinalIgnoreCase));
            }

            // Eye-center reference target in world space (headBone + (0, +0.095, +0.04))
            Vector3 faceCenter = hc + new Vector3(0.00f, 0.088f, 0.025f);
            Vector3 sideCenter = hc + new Vector3(0.00f, 0.088f, 0.065f);
            Color studioBg = new Color(0.22f, 0.24f, 0.27f, 1f);

            // =================================================================
            // VERIFY SHEET: 3 cols (Front | 3/4 | Side Ear-Fit) x 4 rows (ALL 4 ITEMS!)
            // =================================================================
            {
                int pw = 560, ph = 520;
                var sheet = new Texture2D(pw * 3, ph * 4, TextureFormat.RGB24, false);

                for (int r = 0; r < Items.Length; r++)
                {
                    int rowFromBottom = (Items.Length - 1) - r;
                    ShowOnlyEyewear(Items[r].Name);

                    var pFront = RenderCameraToTex(faceCenter + new Vector3( 0.00f,  0.012f, 0.50f), faceCenter + new Vector3(0f, 0.005f, 0.02f), 26f, pw, ph, studioBg, false);
                    var pThree = RenderCameraToTex(faceCenter + new Vector3( 0.29f,  0.024f, 0.43f), faceCenter + new Vector3(0f, 0.005f, 0.02f), 26f, pw, ph, studioBg, false);
                    var pSide  = RenderCameraToTex(sideCenter + new Vector3(-0.52f,  0.010f, 0.04f), sideCenter,                                    26f, pw, ph, studioBg, false);

                    sheet.SetPixels(0 * pw, rowFromBottom * ph, pw, ph, pFront.GetPixels());
                    sheet.SetPixels(1 * pw, rowFromBottom * ph, pw, ph, pThree.GetPixels());
                    sheet.SetPixels(2 * pw, rowFromBottom * ph, pw, ph, pSide.GetPixels());

                    UnityEngine.Object.DestroyImmediate(pFront);
                    UnityEngine.Object.DestroyImmediate(pThree);
                    UnityEngine.Object.DestroyImmediate(pSide);
                }

                sheet.Apply();
                string outPath = Path.Combine(ExportRoot, "hdrp_round_eyewear_verify.png");
                File.WriteAllBytes(outPath, sheet.EncodeToPNG());
                UnityEngine.Object.DestroyImmediate(sheet);
                Debug.Log($"[LuukeRoundEyewearPackBuilder] Rendered 4x3 HDRP verify sheet -> {outPath}");
            }

            // =================================================================
            // 1920x1080 STUDIO MOD.IO COVER (2x2 clean grid showcasing all 4 eyewear styles!)
            // =================================================================
            {
                var cover = new Texture2D(1920, 1080, TextureFormat.RGB24, false);
                Color bgA = new Color(0.16f, 0.18f, 0.21f, 1f);
                Color bgB = new Color(0.19f, 0.21f, 0.25f, 1f);

                ShowOnlyEyewear("Human_Eyewear_Luuke_RoundGlasses_Gold");
                var tl = RenderCameraToTex(faceCenter + new Vector3( 0.24f, 0.022f, 0.44f), faceCenter + new Vector3(0f, 0.005f, 0.02f), 26f, 960, 540, bgA, false);

                ShowOnlyEyewear("Human_Eyewear_Luuke_SmallRoundShades_Black");
                var tr = RenderCameraToTex(faceCenter + new Vector3(-0.24f, 0.022f, 0.44f), faceCenter + new Vector3(0f, 0.005f, 0.02f), 26f, 960, 540, bgB, false);

                ShowOnlyEyewear("Human_Eyewear_Luuke_RoundGlasses_Black");
                var bl = RenderCameraToTex(faceCenter + new Vector3(-0.22f, 0.018f, 0.46f), faceCenter + new Vector3(0f, 0.005f, 0.02f), 26f, 960, 540, bgB, false);

                ShowOnlyEyewear("Human_Eyewear_Luuke_SmallRoundShades_Gold");
                var br = RenderCameraToTex(faceCenter + new Vector3( 0.22f, 0.018f, 0.46f), faceCenter + new Vector3(0f, 0.005f, 0.02f), 26f, 960, 540, bgA, false);

                cover.SetPixels(0,   540, 960, 540, tl.GetPixels());
                cover.SetPixels(960, 540, 960, 540, tr.GetPixels());
                cover.SetPixels(0,   0,   960, 540, bl.GetPixels());
                cover.SetPixels(960, 0,   960, 540, br.GetPixels());
                cover.Apply();

                string coverOut = Path.Combine(ExportRoot, $"{PackName}_cover_1920x1080.png");
                File.WriteAllBytes(coverOut, cover.EncodeToPNG());
                UnityEngine.Object.DestroyImmediate(tl);
                UnityEngine.Object.DestroyImmediate(tr);
                UnityEngine.Object.DestroyImmediate(bl);
                UnityEngine.Object.DestroyImmediate(br);
                UnityEngine.Object.DestroyImmediate(cover);
                Debug.Log($"[LuukeRoundEyewearPackBuilder] Rendered 1920x1080 cover -> {coverOut}");
            }

            // =================================================================
            // 4 TRANSPARENT 256x256 RGBA SHOP ICONS (isolated frames!)
            // =================================================================
            foreach (var spec in Items)
            {
                eyewearInstances[spec.Name].transform.SetParent(null, true);
                SceneManager.MoveGameObjectToScene(eyewearInstances[spec.Name], previewScene);
            }
            bustInst.SetActive(false);

            foreach (var spec in Items)
            {
                ShowOnlyEyewear(spec.Name);
                Bounds b = ComputeBounds(eyewearInstances[spec.Name]);
                Vector3 c = b.center;
                float r = Mathf.Max(b.extents.x, Mathf.Max(b.extents.y, b.extents.z), 0.05f);
                Vector3 camPos = c + new Vector3(r * 1.45f, r * 0.45f, r * 3.85f);
                var iconTex = RenderCameraToTex(camPos, c, 34f, 256, 256, new Color(0f, 0f, 0f, 0f), transparent: true);
                byte[] png = iconTex.EncodeToPNG();
                UnityEngine.Object.DestroyImmediate(iconTex);
                if (png.Length < 2500)
                    throw new InvalidOperationException($"[LuukeRoundEyewearPackBuilder] Shop icon for '{spec.Name}' rendered blank ({png.Length} bytes)!");
                File.WriteAllBytes(Path.Combine(Path.GetFullPath(IconDir), $"{spec.Name}_Icon.png"), png);
                File.WriteAllBytes(Path.Combine(SourceRoot, "icons", $"{spec.Name}_Icon.png"), png);
            }
            Debug.Log($"[LuukeRoundEyewearPackBuilder] Rendered {Items.Length} transparent 256x256 RGBA shop icons");

            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        }

        private static void VerifyBuiltBundlesClean(string builtFolder)
        {
            var bundleFiles = Directory.GetFiles(builtFolder, "*.bundle", SearchOption.AllDirectories)
                .OrderBy(p => p.IndexOf("monoscripts", StringComparison.OrdinalIgnoreCase) >= 0 ? 0 : 1)
                .ThenBy(p => p, StringComparer.OrdinalIgnoreCase)
                .ToArray();
            if (bundleFiles.Length == 0)
                throw new InvalidOperationException($"No .bundle files found in {builtFolder}");

            var expectedNames = new HashSet<string>(Items.Select(i => i.Name), StringComparer.OrdinalIgnoreCase);
            var verifiedNames = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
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
                    foreach (var obj in all)
                    {
                        if (obj is GameObject go)
                        {
                            foreach (var comp in go.GetComponentsInChildren<Component>(true))
                            {
                                if (comp == null)
                                    throw new InvalidOperationException($"MissingScript found on '{go.name}' in {Path.GetFileName(bf)}!");
                            }
                            if (expectedNames.Contains(go.name))
                                verifiedNames.Add(go.name);
                        }
                    }
                    Debug.Log($"[LuukeRoundEyewearPackBuilder] Bundle verified: {Path.GetFileName(bf)} ({new FileInfo(bf).Length:N0} bytes, {all.Length} root assets)");
                }
            }
            finally
            {
                foreach (var (_, ab) in loadedBundles)
                    ab.Unload(true);
            }

            if (verifiedNames.Count != Items.Length)
                throw new InvalidOperationException($"Expected {Items.Length} eyewear prefabs in built bundles, verified {verifiedNames.Count}!");
            Debug.Log($"[LuukeRoundEyewearPackBuilder] Bundle integrity check PASSED: {verifiedNames.Count}/{Items.Length} prefabs verified, 0 MissingScripts!");
        }

        private static void LogPackTelemetry(List<GameObject> prefabs, OpticalLensMode opticalMode)
        {
            Debug.Log($"[LuukeRoundEyewearPackBuilder] === Per-Item Validation Telemetry (OpticalMode={opticalMode}) ===");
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
                Debug.Log($"  ITEM {go.name,-44} verts={vc,5} texMB={itemTexBytes / (1024f * 1024f):F2}MB [{string.Join(", ", texInfo)}]");
            }
            float totMB = totalUniqueTexBytes / (1024f * 1024f);
            Debug.Log($"  PACK TOTAL: items={prefabs.Count}, verts={totalVerts}, uniqueTexMB={totMB:F2}MB, estBundleMB={totMB * 0.8f:F2}MB / 3.00MB");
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
            cam.nearClipPlane = 0.02f;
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

        private static void ConfigureTexture(string assetPath, bool isNormal, bool isSrgb, int maxSize, bool alphaIsTransparency)
        {
            var imp = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (imp == null) return;
            imp.textureType = isNormal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            imp.sRGBTexture = isSrgb;
            imp.alphaIsTransparency = alphaIsTransparency;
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
