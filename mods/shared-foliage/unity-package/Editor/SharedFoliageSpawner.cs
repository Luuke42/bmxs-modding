#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using MashBoxSDK.Shaders;
using UnityEditor;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Luuke42.SharedFoliage.Editor
{
    /// <summary>
    /// Shared HDRP + MashBox SDK foliage library sync & instancing spawner.
    /// Syncs AAA Blender 5.3 trees (7 hero FBX variants across spruce, poplar, oak, birch)
    /// and 2K PBR textures from bmxs-modding/mods/shared-foliage/output/ into Assets/SharedFoliage/,
    /// configures mip-coverage-preserving AlphaClip textures & custom volumetric split normals,
    /// enforces MG_Lit_Basic / MG_Lit_Basic_AlphaClip (with _TransmissionEnable = 0 & matte smoothness),
    /// and instances trees cleanly from any map's foliage_placements.json.
    /// </summary>
    public static class SharedFoliageSpawner
    {
        public const string RepoSharedFoliageDir = "C:/Users/roese/Documents/Modding/bmxs-modding/mods/shared-foliage/output";
        public const string UnityFoliageDir = "Assets/SharedFoliage";
        public const string UnityMaterialsDir = UnityFoliageDir + "/Materials";

        private static readonly string[] SpeciesList = { "spruce", "poplar", "oak", "birch" };

        private static readonly string[] VariantFiles =
        {
            "spruce_a.fbx",
            "spruce_b.fbx",
            "poplar_a.fbx",
            "poplar_b.fbx",
            "oak_broadleaf_a.fbx",
            "oak_broadleaf_b.fbx",
            "birch_a.fbx"
        };

        [Serializable]
        public class TreePlacement
        {
            public float x;
            public float y;
            public float z;
            public float height = 12f;
            public float rot_y_deg;
            public string species;
        }

        [Serializable]
        public class FoliagePlacementData
        {
            public TreePlacement[] spruce_trees = Array.Empty<TreePlacement>();
            public TreePlacement[] poplar_trees = Array.Empty<TreePlacement>();
            public TreePlacement[] oak_trees = Array.Empty<TreePlacement>();
            public TreePlacement[] birch_trees = Array.Empty<TreePlacement>();
            public TreePlacement[] trees = Array.Empty<TreePlacement>();
        }

        [MenuItem("Tools/Luuke42/Sync Shared AAA Foliage Library")]
        public static void SyncSharedFoliageToAssets()
        {
            if (!Directory.Exists(RepoSharedFoliageDir))
                throw new DirectoryNotFoundException($"Shared foliage output not found at: {RepoSharedFoliageDir}");

            EnsureFolderExists(UnityFoliageDir);
            EnsureFolderExists(UnityMaterialsDir);

            int copied = 0;
            foreach (string fn in VariantFiles)
            {
                string src = Path.Combine(RepoSharedFoliageDir, fn);
                if (!File.Exists(src))
                    throw new FileNotFoundException($"Missing shared tree FBX: {src}");
                string dst = Path.Combine(UnityFoliageDir, fn);
                if (CopyIfNewerOrDifferent(src, dst)) copied++;
            }

            foreach (string sp in SpeciesList)
            {
                foreach (string suffix in new[]
                {
                    "_branch_albedo.png",
                    "_branch_normal.png",
                    "_branch_maskmap.png",
                    "_bark_albedo.png",
                    "_bark_normal.png",
                    "_bark_hdrp_maskmap.png"
                })
                {
                    string fn = sp + suffix;
                    string src = Path.Combine(RepoSharedFoliageDir, fn);
                    if (!File.Exists(src))
                        throw new FileNotFoundException($"Missing shared tree texture: {src}");
                    string dst = Path.Combine(UnityFoliageDir, fn);
                    if (CopyIfNewerOrDifferent(src, dst)) copied++;
                }
            }

            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            // Configure FBX importers to preserve custom volumetric canopy normals!
            foreach (string fn in VariantFiles)
            {
                string path = $"{UnityFoliageDir}/{fn}";
                var mi = AssetImporter.GetAtPath(path) as ModelImporter;
                if (mi != null)
                {
                    mi.globalScale = 1.0f;
                    mi.isReadable = false;
                    mi.addCollider = false;
                    mi.importNormals = ModelImporterNormals.Import;
                    mi.importTangents = ModelImporterTangents.CalculateMikk;
                    mi.generateSecondaryUV = false;
                    mi.materialImportMode = ModelImporterMaterialImportMode.None;
                    mi.SaveAndReimport();
                }

                GameObject prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                if (prefab != null)
                {
                    Bounds b = ComputePrefabBounds(prefab);
                    Debug.Log($"[SharedFoliageSpawner] Imported {fn}: boundsSize={b.size:F3}, minY={b.min.y:F3}, maxY={b.max.y:F3}");
                }
            }

            // Configure texture importers + create/update standalone MG_Lit_Basic / MG_Lit_Basic_AlphaClip materials
            foreach (string sp in SpeciesList)
            {
                ConfigureBranchAlbedoImport($"{UnityFoliageDir}/{sp}_branch_albedo.png");
                ConfigureNormalImport($"{UnityFoliageDir}/{sp}_branch_normal.png");
                ConfigureLinearMaskImport($"{UnityFoliageDir}/{sp}_branch_maskmap.png");

                ConfigureAlbedoImport($"{UnityFoliageDir}/{sp}_bark_albedo.png");
                ConfigureNormalImport($"{UnityFoliageDir}/{sp}_bark_normal.png");
                ConfigureLinearMaskImport($"{UnityFoliageDir}/{sp}_bark_hdrp_maskmap.png");

                CreateOrUpdateBarkMaterial(sp);
                CreateOrUpdateBranchMaterial(sp);
            }

            AssetDatabase.SaveAssets();
            Debug.Log($"[SharedFoliageSpawner] Sync complete ({copied} file(s) updated) -> {UnityFoliageDir}");
        }

        public static void SpawnMapFoliage(
            Scene scene,
            string jsonAssetPath,
            string parentName,
            bool mixBroadleafIntoPoplars = false,
            float heightScale = 1.0f)
        {
            if (!File.Exists(jsonAssetPath))
            {
                Debug.LogWarning($"[SharedFoliageSpawner] No placement JSON found at: {jsonAssetPath}");
                return;
            }

            SyncSharedFoliageToAssets();

            var data = JsonUtility.FromJson<FoliagePlacementData>(File.ReadAllText(jsonAssetPath));
            if (data == null)
            {
                Debug.LogWarning($"[SharedFoliageSpawner] Failed to parse JSON: {jsonAssetPath}");
                return;
            }

            // Destroy any existing parent with the same name to stay idempotent
            foreach (GameObject root in scene.GetRootGameObjects())
            {
                if (root != null && string.Equals(root.name, parentName, StringComparison.Ordinal))
                    UnityEngine.Object.DestroyImmediate(root);
            }

            var parent = new GameObject(parentName);
            SceneManager.MoveGameObjectToScene(parent, scene);

            // Cache prefabs & materials
            var prefabs = new Dictionary<string, GameObject>(StringComparer.Ordinal);
            foreach (string fn in VariantFiles)
            {
                string key = Path.GetFileNameWithoutExtension(fn);
                GameObject go = AssetDatabase.LoadAssetAtPath<GameObject>($"{UnityFoliageDir}/{fn}");
                if (go == null)
                    throw new InvalidOperationException($"Failed to load tree prefab: {UnityFoliageDir}/{fn}");
                prefabs[key] = go;
            }

            var barkMats = new Dictionary<string, Material>(StringComparer.Ordinal);
            var branchMats = new Dictionary<string, Material>(StringComparer.Ordinal);
            foreach (string sp in SpeciesList)
            {
                barkMats[sp] = AssetDatabase.LoadAssetAtPath<Material>($"{UnityMaterialsDir}/Mat_AAA_{Cap(sp)}_Bark.mat");
                branchMats[sp] = AssetDatabase.LoadAssetAtPath<Material>($"{UnityMaterialsDir}/Mat_AAA_{Cap(sp)}_Branch.mat");
            }

            int countSpruce = 0, countPoplar = 0, countOak = 0, countBirch = 0;

            void PlaceOne(TreePlacement p, string forcedSpecies, int idx)
            {
                if (p == null) return;
                uint h = StableHash(p.x, p.z, idx);
                string sp = !string.IsNullOrWhiteSpace(forcedSpecies) ? forcedSpecies : NormalizeSpecies(p.species);

                // Optionally diversify monotonous poplar rows in Bockenem / Garden with European oaks & birches
                if (mixBroadleafIntoPoplars && string.Equals(sp, "poplar", StringComparison.Ordinal))
                {
                    uint r = h % 100;
                    if (r < 22) sp = "oak";
                    else if (r < 34) sp = "birch";
                }

                string variantKey;
                if (string.Equals(sp, "spruce", StringComparison.Ordinal))
                {
                    variantKey = (h % 2 == 0) ? "spruce_a" : "spruce_b";
                    countSpruce++;
                }
                else if (string.Equals(sp, "poplar", StringComparison.Ordinal))
                {
                    variantKey = (h % 2 == 0) ? "poplar_a" : "poplar_b";
                    countPoplar++;
                }
                else if (string.Equals(sp, "birch", StringComparison.Ordinal))
                {
                    variantKey = "birch_a";
                    countBirch++;
                }
                else
                {
                    sp = "oak";
                    variantKey = (h % 2 == 0) ? "oak_broadleaf_a" : "oak_broadleaf_b";
                    countOak++;
                }

                GameObject prefab = prefabs[variantKey];
                GameObject inst = PrefabUtility.InstantiatePrefab(prefab, scene) as GameObject;
                if (inst == null)
                    inst = UnityEngine.Object.Instantiate(prefab);

                inst.name = $"{variantKey}_{idx:000}";
                inst.transform.SetParent(parent.transform, false);

                float treeH = Mathf.Max(2.5f, p.height * heightScale);
                float jitterXZ = 0.92f + ((h >> 8) % 100) * 0.0016f;   // 0.92 .. 1.08
                float jitterY = 0.96f + ((h >> 16) % 100) * 0.0009f;   // 0.96 .. 1.05
                float leanX = -2.0f + ((h >> 20) % 100) * 0.04f;       // -2.0 .. +2.0 deg
                float leanZ = -2.0f + ((h >> 24) % 100) * 0.04f;       // -2.0 .. +2.0 deg

                inst.transform.position = new Vector3(p.x, p.y, p.z);
                inst.transform.rotation = Quaternion.Euler(leanX, p.rot_y_deg, leanZ);
                inst.transform.localScale = new Vector3(treeH * jitterXZ, treeH * jitterY, treeH * jitterXZ);

                Material bMat = barkMats[sp];
                Material fMat = branchMats[sp];
                foreach (MeshRenderer mr in inst.GetComponentsInChildren<MeshRenderer>(true))
                {
                    string n = mr.gameObject.name.ToLowerInvariant();
                    mr.sharedMaterial = n.Contains("bark") ? bMat : fMat;
                    mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.On;
                    mr.receiveShadows = true;
                    // BatchingStatic only (NO ContributeGI) so lightmaps bake quickly while casting crisp realtime shadows!
                    GameObjectUtility.SetStaticEditorFlags(mr.gameObject, StaticEditorFlags.BatchingStatic);
                }
            }

            int idxGlobal = 0;
            if (data.spruce_trees != null)
                foreach (var p in data.spruce_trees) PlaceOne(p, "spruce", idxGlobal++);
            if (data.poplar_trees != null)
                foreach (var p in data.poplar_trees) PlaceOne(p, "poplar", idxGlobal++);
            if (data.oak_trees != null)
                foreach (var p in data.oak_trees) PlaceOne(p, "oak", idxGlobal++);
            if (data.birch_trees != null)
                foreach (var p in data.birch_trees) PlaceOne(p, "birch", idxGlobal++);
            if (data.trees != null)
                foreach (var p in data.trees) PlaceOne(p, null, idxGlobal++);

            Debug.Log($"[SharedFoliageSpawner] Spawned {idxGlobal} AAA trees in '{parentName}': spruce={countSpruce}, poplar={countPoplar}, oak={countOak}, birch={countBirch}");
        }

        public static void ConfigureBranchAlbedoImport(string path)
        {
            var ti = AssetImporter.GetAtPath(path) as TextureImporter;
            if (ti == null) return;
            ti.textureType = TextureImporterType.Default;
            ti.sRGBTexture = true;
            ti.alphaIsTransparency = true;
            ti.mipmapEnabled = true;
            ti.mipMapsPreserveCoverage = true;
            ti.alphaTestReferenceValue = 0.38f;
            ti.filterMode = FilterMode.Trilinear;
            ti.anisoLevel = 8;
            ti.wrapMode = TextureWrapMode.Clamp;
            ti.maxTextureSize = 2048;
            ti.textureCompression = TextureImporterCompression.CompressedHQ;
            ti.SaveAndReimport();
        }

        private static void ConfigureAlbedoImport(string path)
        {
            var ti = AssetImporter.GetAtPath(path) as TextureImporter;
            if (ti == null) return;
            ti.textureType = TextureImporterType.Default;
            ti.sRGBTexture = true;
            ti.alphaIsTransparency = false;
            ti.mipmapEnabled = true;
            ti.filterMode = FilterMode.Trilinear;
            ti.anisoLevel = 8;
            ti.wrapMode = TextureWrapMode.Repeat;
            ti.maxTextureSize = 2048;
            ti.textureCompression = TextureImporterCompression.CompressedHQ;
            ti.SaveAndReimport();
        }

        private static void ConfigureNormalImport(string path)
        {
            var ti = AssetImporter.GetAtPath(path) as TextureImporter;
            if (ti == null) return;
            ti.textureType = TextureImporterType.NormalMap;
            ti.sRGBTexture = false;
            ti.mipmapEnabled = true;
            ti.filterMode = FilterMode.Trilinear;
            ti.anisoLevel = 8;
            ti.maxTextureSize = 2048;
            ti.textureCompression = TextureImporterCompression.CompressedHQ;
            ti.SaveAndReimport();
        }

        private static void ConfigureLinearMaskImport(string path)
        {
            var ti = AssetImporter.GetAtPath(path) as TextureImporter;
            if (ti == null) return;
            ti.textureType = TextureImporterType.Default;
            ti.sRGBTexture = false;
            ti.mipmapEnabled = true;
            ti.filterMode = FilterMode.Trilinear;
            ti.anisoLevel = 8;
            ti.maxTextureSize = 2048;
            ti.textureCompression = TextureImporterCompression.CompressedHQ;
            ti.SaveAndReimport();
        }

        private static Material CreateOrUpdateBarkMaterial(string sp)
        {
            string matPath = $"{UnityMaterialsDir}/Mat_AAA_{Cap(sp)}_Bark.mat";
            Material mat = AssetDatabase.LoadAssetAtPath<Material>(matPath);
            if (mat == null)
            {
                Shader sh = Shader.Find("HDRP/Lit");
                if (sh == null) sh = Shader.Find("Standard");
                mat = new Material(sh);
                mat.name = $"Mat_AAA_{Cap(sp)}_Bark";
                AssetDatabase.CreateAsset(mat, matPath);
            }

            ShaderEnforcer.EnforceLitBasicShader(mat);

            Texture2D alb = AssetDatabase.LoadAssetAtPath<Texture2D>($"{UnityFoliageDir}/{sp}_bark_albedo.png");
            Texture2D nrm = AssetDatabase.LoadAssetAtPath<Texture2D>($"{UnityFoliageDir}/{sp}_bark_normal.png");
            Texture2D msk = AssetDatabase.LoadAssetAtPath<Texture2D>($"{UnityFoliageDir}/{sp}_bark_hdrp_maskmap.png");

            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", Color.white);
            if (alb != null && mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", alb);
            if (nrm != null && mat.HasProperty("_NormalMap")) mat.SetTexture("_NormalMap", nrm);
            if (msk != null && mat.HasProperty("_MaskMap")) mat.SetTexture("_MaskMap", msk);

            if (mat.HasProperty("_MetallicRemapMin")) mat.SetFloat("_MetallicRemapMin", 0.0f);
            if (mat.HasProperty("_MetallicRemapMax")) mat.SetFloat("_MetallicRemapMax", 0.0f);
            if (mat.HasProperty("_SmoothnessRemapMin")) mat.SetFloat("_SmoothnessRemapMin", 0.05f);
            if (mat.HasProperty("_SmoothnessRemapMax")) mat.SetFloat("_SmoothnessRemapMax", 0.16f);
            if (mat.HasProperty("_AORemapMin")) mat.SetFloat("_AORemapMin", 0.35f);
            if (mat.HasProperty("_AORemapMax")) mat.SetFloat("_AORemapMax", 1.0f);
            if (mat.HasProperty("_NormalStrength")) mat.SetFloat("_NormalStrength", 1.15f);
            if (mat.HasProperty("_TexWorldScale")) mat.SetFloat("_TexWorldScale", 1.0f);
            if (mat.HasProperty("_Saturation")) mat.SetFloat("_Saturation", 1.0f);
            if (mat.HasProperty("_Contrast")) mat.SetFloat("_Contrast", 1.0f);
            if (mat.HasProperty("_Darken")) mat.SetFloat("_Darken", 0.0f);
            if (mat.HasProperty("_WhiteBoost")) mat.SetFloat("_WhiteBoost", 0.0f);

            mat.enableInstancing = true;
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static Material CreateOrUpdateBranchMaterial(string sp)
        {
            string matPath = $"{UnityMaterialsDir}/Mat_AAA_{Cap(sp)}_Branch.mat";
            Material mat = AssetDatabase.LoadAssetAtPath<Material>(matPath);
            if (mat == null)
            {
                Shader sh = Shader.Find("HDRP/Lit");
                if (sh == null) sh = Shader.Find("Standard");
                mat = new Material(sh);
                mat.name = $"Mat_AAA_{Cap(sp)}_Branch";
                AssetDatabase.CreateAsset(mat, matPath);
            }

            ShaderEnforcer.EnforceLitBasicAlphaClipShader(mat);

            Texture2D alb = AssetDatabase.LoadAssetAtPath<Texture2D>($"{UnityFoliageDir}/{sp}_branch_albedo.png");
            Texture2D nrm = AssetDatabase.LoadAssetAtPath<Texture2D>($"{UnityFoliageDir}/{sp}_branch_normal.png");
            Texture2D msk = AssetDatabase.LoadAssetAtPath<Texture2D>($"{UnityFoliageDir}/{sp}_branch_maskmap.png");

            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", Color.white);
            if (alb != null && mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", alb);
            if (nrm != null && mat.HasProperty("_NormalMap")) mat.SetTexture("_NormalMap", nrm);
            if (msk != null && mat.HasProperty("_MaskMap")) mat.SetTexture("_MaskMap", msk);

            if (mat.HasProperty("_MetallicRemapMin")) mat.SetFloat("_MetallicRemapMin", 0.0f);
            if (mat.HasProperty("_MetallicRemapMax")) mat.SetFloat("_MetallicRemapMax", 0.0f);
            if (mat.HasProperty("_SmoothnessRemapMin")) mat.SetFloat("_SmoothnessRemapMin", 0.06f);
            if (mat.HasProperty("_SmoothnessRemapMax")) mat.SetFloat("_SmoothnessRemapMax", 0.16f);
            if (mat.HasProperty("_AORemapMin")) mat.SetFloat("_AORemapMin", 0.30f);
            if (mat.HasProperty("_AORemapMax")) mat.SetFloat("_AORemapMax", 1.0f);
            if (mat.HasProperty("_NormalStrength")) mat.SetFloat("_NormalStrength", 0.70f);
            if (mat.HasProperty("_Saturation")) mat.SetFloat("_Saturation", 1.08f);
            if (mat.HasProperty("_Contrast")) mat.SetFloat("_Contrast", 1.02f);
            if (mat.HasProperty("_Darken")) mat.SetFloat("_Darken", 0.0f);
            if (mat.HasProperty("_WhiteBoost")) mat.SetFloat("_WhiteBoost", 0.0f);

            // Clean double-sided AlphaClip with unflipped custom volumetric normals & NO white transmission blowout!
            if (mat.HasProperty("_AlphaCutoffEnable")) mat.SetFloat("_AlphaCutoffEnable", 1.0f);
            if (mat.HasProperty("_AlphaClipThreshold")) mat.SetFloat("_AlphaClipThreshold", 0.36f);
            if (mat.HasProperty("_AlphaClipThresholdShadow")) mat.SetFloat("_AlphaClipThresholdShadow", 0.40f);
            if (mat.HasProperty("_DoubleSidedEnable")) mat.SetFloat("_DoubleSidedEnable", 1.0f);
            if (mat.HasProperty("_CullMode")) mat.SetFloat("_CullMode", 0.0f);
            if (mat.HasProperty("_CullModeForward")) mat.SetFloat("_CullModeForward", 0.0f);
            if (mat.HasProperty("_DoubleSidedNormalMode")) mat.SetFloat("_DoubleSidedNormalMode", 2.0f);
            if (mat.HasProperty("_TransmissionEnable")) mat.SetFloat("_TransmissionEnable", 0.0f);
            if (mat.HasProperty("_EmissiveIntensity")) mat.SetFloat("_EmissiveIntensity", 0.0f);
            if (mat.HasProperty("_EmissiveColor")) mat.SetColor("_EmissiveColor", Color.black);

            mat.doubleSidedGI = true;
            mat.enableInstancing = true;
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static string NormalizeSpecies(string s)
        {
            if (string.IsNullOrWhiteSpace(s)) return "oak";
            string l = s.ToLowerInvariant();
            if (l.Contains("spruce") || l.Contains("pine") || l.Contains("fichte")) return "spruce";
            if (l.Contains("poplar") || l.Contains("pappel")) return "poplar";
            if (l.Contains("birch") || l.Contains("birke")) return "birch";
            return "oak";
        }

        private static uint StableHash(float x, float z, int idx)
        {
            unchecked
            {
                uint h = (uint)idx * 2654435761u;
                h ^= (uint)Mathf.RoundToInt(x * 13.7f) * 2246822519u;
                h ^= (uint)Mathf.RoundToInt(z * 17.3f) * 3266489917u;
                h ^= h >> 15;
                h *= 2246822519u;
                h ^= h >> 13;
                return h;
            }
        }

        private static Bounds ComputePrefabBounds(GameObject prefab)
        {
            var mfs = prefab.GetComponentsInChildren<MeshFilter>(true);
            bool has = false;
            Bounds b = new Bounds(Vector3.zero, Vector3.zero);
            foreach (var mf in mfs)
            {
                if (mf.sharedMesh == null) continue;
                Bounds mb = mf.sharedMesh.bounds;
                if (!has) { b = mb; has = true; }
                else b.Encapsulate(mb);
            }
            return b;
        }

        private static bool CopyIfNewerOrDifferent(string src, string dst)
        {
            if (File.Exists(dst))
            {
                var si = new FileInfo(src);
                var di = new FileInfo(dst);
                if (si.Length == di.Length && si.LastWriteTimeUtc <= di.LastWriteTimeUtc)
                    return false;
            }
            File.Copy(src, dst, true);
            return true;
        }

        private static string Cap(string s)
        {
            if (string.IsNullOrEmpty(s)) return s;
            return char.ToUpperInvariant(s[0]) + s.Substring(1);
        }

        private static void EnsureFolderExists(string folderPath)
        {
            string norm = folderPath.Replace('\\', '/').TrimEnd('/');
            if (AssetDatabase.IsValidFolder(norm)) return;
            string parent = Path.GetDirectoryName(norm)?.Replace('\\', '/');
            string leaf = Path.GetFileName(norm);
            if (!string.IsNullOrEmpty(parent) && !AssetDatabase.IsValidFolder(parent))
                EnsureFolderExists(parent);
            AssetDatabase.CreateFolder(parent, leaf);
        }
    }
}
#endif
