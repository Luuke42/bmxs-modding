using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Luuke42.BockenemSkatepark.Editor
{
    /// <summary>
    /// 1-click Unity 2022.3.5f1 Editor builder & BMX Streets Scene AssetBundle exporter.
    /// Verified format against working BMX Streets maps (UnityFS v8, 2022.3.5f1, LZMA Scene Bundle + matching .png):
    ///   Exports/Skatepark Bockenem        (no extension, Unity Scene AssetBundle)
    ///   Exports/Skatepark Bockenem.png    (matching widescreen RGBA thumbnail)
    ///
    /// Usage on your Unity 2022.3.5f1 PC:
    ///   1. Copy this folder + mods/bockenem-skatepark/output/ into your Unity project under Assets/BockenemSkatepark/
    ///   2. Menu: Tools -> BMX Streets -> 1. Setup Bockenem Scene
    ///   3. (Optional) Swap materials/spawn/grind tags if using a Volution BMX Streets template
    ///   4. Menu: Tools -> BMX Streets -> 2. Export BMX Streets Map Bundle
    ///   5. Copy both files from Exports/ into Documents\BMX Streets\Maps\
    /// </summary>
    public static class BockenemMapBuilder
    {
        private const string MapDisplayName = "Skatepark Bockenem";
        private const string AssetRoot = "Assets/BockenemSkatepark";
        private const string ScenePath = AssetRoot + "/SkateparkBockenem.unity";
        private const string MeshPath = AssetRoot + "/output/bockenem_skatepark.obj";
        private const string ThumbnailSrcPath = AssetRoot + "/output/Skatepark Bockenem.png";
        private const string ExportDir = "Exports/BockenemSkatepark";

        [MenuItem("Tools/BMX Streets/1. Setup Bockenem Scene")]
        public static void SetupBockenemScene()
        {
            if (!File.Exists(MeshPath))
            {
                EditorUtility.DisplayDialog(
                    "Bockenem Mesh Not Found",
                    $"Expected OBJ at:\n{MeshPath}\n\nCopy mods/bockenem-skatepark/output/ into {AssetRoot}/output/ first.",
                    "OK"
                );
                return;
            }

            // Ensure OBJ imports at 1:1 meter scale with readable mesh for MeshColliders
            var importer = AssetImporter.GetAtPath(MeshPath) as ModelImporter;
            if (importer != null)
            {
                importer.globalScale = 1.0f;
                importer.isReadable = true;
                importer.addCollider = false; // We add colliders selectively to rideable obstacles only
                importer.SaveAndReimport();
            }

            // Create clean new scene
            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.DefaultGameObjects, NewSceneMode.Single);

            // Configure sunlight
            Light sun = Object.FindObjectOfType<Light>();
            if (sun != null)
            {
                sun.transform.rotation = Quaternion.Euler(46f, -32f, 0f);
                sun.intensity = 1.25f;
            }

            // Instantiate Bockenem Skatepark root
            GameObject prefab = AssetDatabase.LoadAssetAtPath<GameObject>(MeshPath);
            GameObject park = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            park.name = "BockenemSkatepark_Root";
            park.transform.position = Vector3.zero;
            park.transform.rotation = Quaternion.identity;

            // Create reusable PBR materials (auto-detects HDRP/Lit -> URP/Lit -> Standard)
            Material matAsphalt = CreatePbrMaterial("Mat_Bockenem_Asphalt", "asphalt", new Color(0.36f, 0.37f, 0.39f), 0.0f, 0.18f);
            Material matConcrete = CreatePbrMaterial("Mat_Bockenem_Concrete", "concrete", new Color(0.82f, 0.80f, 0.76f), 0.0f, 0.35f);
            Material matSteel = CreateSimpleMaterial("Mat_Bockenem_GalvanizedSteel", new Color(0.62f, 0.65f, 0.69f), 0.82f, 0.58f);
            Material matGrass = CreateSimpleMaterial("Mat_Bockenem_Grass", new Color(0.33f, 0.52f, 0.26f), 0.0f, 0.10f);
            Material matTree = CreateSimpleMaterial("Mat_Bockenem_Foliage", new Color(0.18f, 0.34f, 0.17f), 0.0f, 0.12f);
            Material matTrunk = CreateSimpleMaterial("Mat_Bockenem_Trunk", new Color(0.32f, 0.24f, 0.18f), 0.0f, 0.15f);
            Material matRoof = CreateSimpleMaterial("Mat_Bockenem_RoofTile", new Color(0.66f, 0.28f, 0.19f), 0.0f, 0.28f);
            Material matKonfettiWood = CreateSimpleMaterial("Mat_Bockenem_KonfettiBrown", new Color(0.48f, 0.22f, 0.16f), 0.0f, 0.25f);
            Material matWhiteBase = CreateSimpleMaterial("Mat_Bockenem_WhitePlaster", new Color(0.91f, 0.90f, 0.88f), 0.0f, 0.20f);
            Material matWinFrame = CreateSimpleMaterial("Mat_Bockenem_GreenWindow", new Color(0.22f, 0.41f, 0.24f), 0.0f, 0.40f);
            Material matGlass = CreateSimpleMaterial("Mat_Bockenem_Glass", new Color(0.15f, 0.20f, 0.24f), 0.2f, 0.88f);
            Material matWheelie = CreateSimpleMaterial("Mat_Bockenem_WheelieBin", new Color(0.17f, 0.36f, 0.20f), 0.0f, 0.45f);
            Material matBrick = CreateSimpleMaterial("Mat_Bockenem_Brick", new Color(0.50f, 0.34f, 0.29f), 0.0f, 0.20f);

            int colliderCount = 0;
            foreach (MeshRenderer mr in park.GetComponentsInChildren<MeshRenderer>(true))
            {
                string n = mr.gameObject.name.ToLowerInvariant();
                bool isScenery = n.StartsWith("scenery_");

                if (n.Contains("asphalt")) mr.sharedMaterial = matAsphalt;
                else if (n.Contains("metal") || n.Contains("railing") || n.Contains("flatbar")) mr.sharedMaterial = matSteel;
                else if (n.Contains("grass")) mr.sharedMaterial = matGrass;
                else if (n.Contains("canopy") || n.Contains("hedge")) mr.sharedMaterial = matTree;
                else if (n.Contains("trunk")) mr.sharedMaterial = matTrunk;
                else if (n.Contains("roof")) mr.sharedMaterial = matRoof;
                else if (n.Contains("white_base")) mr.sharedMaterial = matWhiteBase;
                else if (n.Contains("window_frame")) mr.sharedMaterial = matWinFrame;
                else if (n.Contains("window_glass")) mr.sharedMaterial = matGlass;
                else if (n.Contains("wheelie_bin")) mr.sharedMaterial = matWheelie;
                else if (n.Contains("brick_border")) mr.sharedMaterial = matBrick;
                else if (n.Contains("konfetti_walls") || n.Contains("north_annex_walls")) mr.sharedMaterial = matKonfettiWood;
                else mr.sharedMaterial = matConcrete;

                // Attach MeshCollider to all rideable obstacles + ground/grass + walls (skip high foliage canopies)
                if (!isScenery || n.Contains("grass") || n.Contains("brick") || n.Contains("hedge") || n.Contains("walls") || n.Contains("white_base") || n.Contains("wheelie"))
                {
                    if (mr.gameObject.GetComponent<MeshCollider>() == null)
                    {
                        mr.gameObject.AddComponent<MeshCollider>();
                        colliderCount++;
                    }
                }
            }

            // Create Player Spawn point slightly above the asphalt (matching layout.json)
            var spawn = new GameObject("SpawnPoint");
            spawn.transform.position = new Vector3(-3.0f, 0.55f, -8.2f);
            spawn.transform.rotation = Quaternion.Euler(0f, 0f, 0f);

            // Save scene & assign AssetBundle name (lowercase no-extension scene bundle)
            Directory.CreateDirectory(Path.GetDirectoryName(ScenePath)!);
            EditorSceneManager.SaveScene(scene, ScenePath);
            AssetDatabase.Refresh();

            var sceneImporter = AssetImporter.GetAtPath(ScenePath);
            if (sceneImporter != null)
            {
                sceneImporter.assetBundleName = MapDisplayName;
                sceneImporter.SaveAndReimport();
            }

            Debug.Log($"[BockenemMapBuilder] Scene created at {ScenePath} ({colliderCount} MeshColliders). Ready to export!");
        }

        [MenuItem("Tools/BMX Streets/2. Export BMX Streets Map Bundle")]
        public static void ExportBmxStreetsMapBundle()
        {
            if (!File.Exists(ScenePath))
            {
                EditorUtility.DisplayDialog("Scene Missing", "Run '1. Setup Bockenem Scene' first.", "OK");
                return;
            }

            EditorSceneManager.SaveOpenScenes();
            Directory.CreateDirectory(ExportDir);

            // Exact build settings matching Chelmski spot (UnityFS v8, Unity 2022.3.5f1, LZMA Scene Bundle)
            var builds = new[]
            {
                new AssetBundleBuild
                {
                    assetBundleName = MapDisplayName,
                    assetNames = new[] { ScenePath }
                }
            };

            BuildPipeline.BuildAssetBundles(
                ExportDir,
                builds,
                BuildAssetBundleOptions.None,
                BuildTarget.StandaloneWindows64
            );

            // Unity writes lowercase bundle filename; rename to exact display case & clean up .manifest helper files
            string builtLower = Path.Combine(ExportDir, MapDisplayName.ToLowerInvariant());
            string finalBundle = Path.Combine(ExportDir, MapDisplayName);
            if (File.Exists(builtLower) && !string.Equals(builtLower, finalBundle, System.StringComparison.Ordinal))
            {
                if (File.Exists(finalBundle)) File.Delete(finalBundle);
                File.Move(builtLower, finalBundle);
            }

            // Copy matching .png thumbnail right beside the bundle
            string finalThumb = Path.Combine(ExportDir, MapDisplayName + ".png");
            if (File.Exists(ThumbnailSrcPath))
            {
                File.Copy(ThumbnailSrcPath, finalThumb, overwrite: true);
            }

            // Remove unused Unity manifest files so Exports/ contains ONLY the exact 2 map files
            foreach (string extra in Directory.GetFiles(ExportDir, "*.manifest"))
            {
                File.Delete(extra);
            }
            string rootManifest = Path.Combine(ExportDir, Path.GetFileName(ExportDir));
            if (File.Exists(rootManifest)) File.Delete(rootManifest);

            Debug.Log($"[BockenemMapBuilder] Exported BMX Streets map to:\n  {Path.GetFullPath(finalBundle)}\n  {Path.GetFullPath(finalThumb)}\nCopy both files to Documents\\BMX Streets\\Maps\\");
            EditorUtility.RevealInFinder(finalBundle);
        }

        private static Shader FindLitShader()
        {
            return Shader.Find("HDRP/Lit")
                ?? Shader.Find("Universal Render Pipeline/Lit")
                ?? Shader.Find("Standard");
        }

        private static Material CreateSimpleMaterial(string name, Color color, float metallic, float smoothness)
        {
            string matDir = AssetRoot + "/Materials";
            Directory.CreateDirectory(matDir);
            string matPath = $"{matDir}/{name}.mat";

            var mat = new Material(FindLitShader());
            if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", color);
            if (mat.HasProperty("_Color")) mat.SetColor("_Color", color);
            if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", metallic);
            if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", smoothness);
            if (mat.HasProperty("_Glossiness")) mat.SetFloat("_Glossiness", smoothness);

            AssetDatabase.CreateAsset(mat, matPath);
            return mat;
        }

        private static Material CreatePbrMaterial(string name, string texPrefix, Color tint, float metallic, float smoothness)
        {
            Material mat = CreateSimpleMaterial(name, tint, metallic, smoothness);

            Texture2D albedo = AssetDatabase.LoadAssetAtPath<Texture2D>($"{AssetRoot}/output/{texPrefix}_albedo.png");
            Texture2D normal = AssetDatabase.LoadAssetAtPath<Texture2D>($"{AssetRoot}/output/{texPrefix}_normal.png");
            Texture2D mask = AssetDatabase.LoadAssetAtPath<Texture2D>($"{AssetRoot}/output/{texPrefix}_hdrp_maskmap.png");

            ConfigureTextureImport($"{AssetRoot}/output/{texPrefix}_normal.png", isNormal: true, isSrgb: false);
            ConfigureTextureImport($"{AssetRoot}/output/{texPrefix}_hdrp_maskmap.png", isNormal: false, isSrgb: false);

            if (albedo != null)
            {
                if (mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", albedo);
                if (mat.HasProperty("_BaseMap")) mat.SetTexture("_BaseMap", albedo);
                if (mat.HasProperty("_MainTex")) mat.SetTexture("_MainTex", albedo);
                if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", Color.white);
            }
            if (normal != null)
            {
                if (mat.HasProperty("_NormalMap")) mat.SetTexture("_NormalMap", normal);
                if (mat.HasProperty("_BumpMap")) mat.SetTexture("_BumpMap", normal);
            }
            if (mask != null && mat.HasProperty("_MaskMap"))
            {
                mat.SetTexture("_MaskMap", mask);
            }

            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static void ConfigureTextureImport(string assetPath, bool isNormal, bool isSrgb)
        {
            var ti = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (ti == null) return;
            ti.textureType = isNormal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            ti.sRGBTexture = isSrgb;
            ti.SaveAndReimport();
        }
    }
}
