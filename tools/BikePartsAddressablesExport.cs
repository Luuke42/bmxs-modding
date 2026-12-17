#nullable enable
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.AddressableAssets;
using UnityEditor.AddressableAssets.Build;
using UnityEditor.AddressableAssets.Settings;
using UnityEditor.AddressableAssets.Settings.GroupSchemas;
using UnityEngine;
using UnityEngine.Rendering;

namespace Luuke42.Parts.Editor
{
    /// <summary>
    /// Builds BMX Streets Addressables customization bundles for:
    ///   - Stolen E-Train Frame v1 (20.75" Mint) & v2 (21.0" Mint)
    ///   - KHE MAC2+ 20"x2.30" Tires (Blackwall & Tanwall)
    /// Exact prefab hierarchy, anchors, scale, orientation & Addressables catalog format
    /// matching BMX Streets (verified against Vanilla BMX Frames / Tires & 27inch mod).
    /// </summary>
    public static class BikePartsAddressablesExport
    {
        private const string PartsRoot = "Assets/Luuke42Parts";
        private const string PrefabDir = PartsRoot + "/Prefabs";
        private const string MatDir = PartsRoot + "/Materials";
        private const string IconDir = PartsRoot + "/Icons";
        private const string ModId = "luuke42parts";
        private const string ExportDir = "Exports/Luuke42Parts";

        public static void BuildBikeParts()
        {
            Debug.Log("[BikePartsExport] === Building Stolen E-Train Frame & KHE MAC2+ Tires (Addressables) ===");
            if (PlayerSettings.colorSpace != ColorSpace.Linear)
            {
                PlayerSettings.colorSpace = ColorSpace.Linear;
                AssetDatabase.SaveAssets();
            }

            Directory.CreateDirectory(PrefabDir);
            Directory.CreateDirectory(MatDir);
            Directory.CreateDirectory(IconDir);

            Shader? hdrpLit = Shader.Find("HDRP/Lit");
            if (hdrpLit == null) throw new InvalidOperationException("HDRP/Lit shader not found!");

            var prefabsToRegister = new List<(string address, string assetPath)>();
            var iconsToRegister = new List<(string address, string assetPath)>();

            // 1. Build Stolen E-Train Frame v1 (20.75", CS 13.75", HA 74.5, SA 71, ST 8.5", BB height 11.75")
            string frameV1Addr = "BMX_Frame_Stolen_ETrain_Mint";
            string frameV1Path = BuildFramePrefab(
                frameV1Addr,
                PartsRoot + "/Frame/stolen_etrain_frame.obj",
                topTubeIn: 20.75f, chainstayIn: 13.75f, headAngleDeg: 74.5f, seatAngleDeg: 71.0f,
                seatTubeIn: 8.5f, bbHeightIn: 11.75f, headTubeLen: 0.120f, hdrpLit
            );
            prefabsToRegister.Add((frameV1Addr, frameV1Path));
            iconsToRegister.Add((frameV1Addr + "_Icon", CreateIconSprite(PartsRoot + "/Frame/frame_side_preview.png", frameV1Addr + "_Icon")));

            // 2. Build Stolen E-Train Frame v2 (21.0", CS 13.4", HA 74.75, SA 71, ST 9.0", BB height 11.5")
            string frameV2Addr = "BMX_Frame_Stolen_ETrainV2_Mint";
            string frameV2Path = BuildFramePrefab(
                frameV2Addr,
                PartsRoot + "/Frame/stolen_etrain_frame_v2.obj",
                topTubeIn: 21.0f, chainstayIn: 13.4f, headAngleDeg: 74.75f, seatAngleDeg: 71.0f,
                seatTubeIn: 9.0f, bbHeightIn: 11.5f, headTubeLen: 0.120f, hdrpLit
            );
            prefabsToRegister.Add((frameV2Addr, frameV2Path));
            iconsToRegister.Add((frameV2Addr + "_Icon", CreateIconSprite(PartsRoot + "/Frame/frame_side_preview_v2.png", frameV2Addr + "_Icon")));

            // 3. Build KHE MAC2+ Tires (Blackwall & Tanwall)
            string tireBlackAddr = "BMX_Tire_KHE_MAC2Plus_Blackwall";
            string tireBlackPath = BuildTirePrefab(
                tireBlackAddr,
                PartsRoot + "/Tires/khe_mac2_tire.obj",
                PartsRoot + "/Tires/khe_mac2_albedo_blackwall.png",
                hdrpLit
            );
            prefabsToRegister.Add((tireBlackAddr, tireBlackPath));
            iconsToRegister.Add((tireBlackAddr + "_Icon", CreateIconSprite(PartsRoot + "/Tires/khe_mac2_albedo_blackwall.png", tireBlackAddr + "_Icon")));

            string tireTanAddr = "BMX_Tire_KHE_MAC2Plus_Tanwall";
            string tireTanPath = BuildTirePrefab(
                tireTanAddr,
                PartsRoot + "/Tires/khe_mac2_tire.obj",
                PartsRoot + "/Tires/khe_mac2_albedo_tanwall.png",
                hdrpLit
            );
            prefabsToRegister.Add((tireTanAddr, tireTanPath));
            iconsToRegister.Add((tireTanAddr + "_Icon", CreateIconSprite(PartsRoot + "/Tires/khe_mac2_albedo_tanwall.png", tireTanAddr + "_Icon")));

            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();

            // 4. Configure Unity Addressables & build catalog + bundles
            BuildAddressablesCatalog(prefabsToRegister, iconsToRegister);
            Debug.Log("[BikePartsExport] === Bike Parts Addressables Export Complete! ===");
        }

        private static string BuildFramePrefab(
            string prefabName,
            string objPath,
            float topTubeIn,
            float chainstayIn,
            float headAngleDeg,
            float seatAngleDeg,
            float seatTubeIn,
            float bbHeightIn,
            float headTubeLen,
            Shader hdrpLit)
        {
            ConfigureModelImport(objPath);

            // Create HDRP/Lit Mint Paint + Cutout Dark + Clamp Bolt Steel materials
            Material matPaint = CreatePartPbrMaterial(
                "Mat_Stolen_ETrain_Mint",
                PartsRoot + "/Frame/frame_albedo.png",
                PartsRoot + "/Frame/frame_normal.png",
                PartsRoot + "/Frame/frame_hdrp_maskmap.png",
                0.08f, 0.72f, hdrpLit
            );
            Material matDark = CreateSolidPartMaterial("Mat_Stolen_ETrain_CutoutDark", new Color(0.05f, 0.05f, 0.06f), 0.1f, 0.25f, hdrpLit);
            Material matBolt = CreateSolidPartMaterial("Mat_Stolen_ETrain_ClampBolt", new Color(0.75f, 0.77f, 0.79f), 0.90f, 0.72f, hdrpLit);

            // Compute exact head tube center & anchor points in source OBJ space (origin = BB center, +Y up, +Z forward)
            const float IN = 0.0254f;
            float haRad = headAngleDeg * Mathf.Deg2Rad;
            float saRad = seatAngleDeg * Mathf.Deg2Rad;
            float stLen = seatTubeIn * IN;
            float ttEff = topTubeIn * IN;
            float csLen = chainstayIn * IN;
            float bbRise = bbHeightIn * IN - 0.262f;

            Vector3 bbPosSrc = Vector3.zero;
            Vector3 stTopSrc = new Vector3(0f, stLen * Mathf.Sin(saRad), -stLen * Mathf.Cos(saRad));
            float htTopY = stTopSrc.y + 0.035f;
            float stAxisZAtHtTop = -htTopY / Mathf.Tan(saRad);
            Vector3 htTopSrc = new Vector3(0f, htTopY, stAxisZAtHtTop + ttEff);
            // Head tube axis going DOWN from htTop along head angle: (+cos(ha), -sin(ha)) in (Z, Y)
            Vector3 htAxisUpSrc = new Vector3(0f, Mathf.Sin(haRad), -Mathf.Cos(haRad)).normalized;
            Vector3 htCenterSrc = htTopSrc - htAxisUpSrc * (headTubeLen * 0.5f);
            Vector3 htBotSrc = htTopSrc - htAxisUpSrc * headTubeLen;
            Vector3 rearAxleSrc = new Vector3(0f, -bbRise, -Mathf.Sqrt(Mathf.Max(0.01f, csLen * csLen - bbRise * bbRise)));

            // Rotation that aligns Head Tube axis (+Y in BMX Streets frame local space!)
            // Source HT leans toward -Z by (90 - headAngleDeg); rotating by +(90 - headAngleDeg) around X brings it to (0, +1, 0)
            float tiltDeg = 90f - headAngleDeg;
            Quaternion toFrameSpace = Quaternion.Euler(tiltDeg, 0f, 0f);
            Vector3 MapPt(Vector3 pSrc) => toFrameSpace * (pSrc - htCenterSrc);

            // Build root GameObject matching vanilla BMX_Frame_67_Performance hierarchy!
            var root = new GameObject(prefabName);

            // Instantiate frame mesh child positioned & rotated so Head Tube is vertical along +Y at (0,0,0)
            GameObject modelAsset = AssetDatabase.LoadAssetAtPath<GameObject>(objPath);
            GameObject meshHolder = new GameObject("Mesh");
            meshHolder.transform.SetParent(root.transform, false);

            GameObject modelInst = (GameObject)PrefabUtility.InstantiatePrefab(modelAsset);
            modelInst.name = "FrameGeometry";
            modelInst.transform.SetParent(meshHolder.transform, false);
            modelInst.transform.localRotation = toFrameSpace;
            modelInst.transform.localPosition = toFrameSpace * (-htCenterSrc);
            modelInst.transform.localScale = Vector3.one;

            foreach (MeshRenderer mr in modelInst.GetComponentsInChildren<MeshRenderer>(true))
            {
                string n = mr.gameObject.name.ToLowerInvariant();
                if (n.Contains("cutout_dark")) mr.sharedMaterial = matDark;
                else if (n.Contains("bolt")) mr.sharedMaterial = matBolt;
                else mr.sharedMaterial = matPaint;
            }

            // Create all 10 exact BMX Streets Frame Anchor children (verified against BMX_Frame_67_Performance & Destruction_Ghost)
            CreateAnchor(root.transform, "Headset_Anchor", MapPt(htTopSrc), Quaternion.identity);
            CreateAnchor(root.transform, "Forks_Anchor", MapPt(htBotSrc), Quaternion.identity);
            CreateAnchor(root.transform, "BB_Anchor", MapPt(bbPosSrc), Quaternion.Euler(tiltDeg, 0f, 0f));

            // Seat tube leans back by (headAngleDeg - seatAngleDeg) relative to vertical Head Tube
            Quaternion seatRot = Quaternion.Euler(headAngleDeg - seatAngleDeg, 0f, 0f);
            Vector3 seatClampPos = MapPt(stTopSrc);
            CreateAnchor(root.transform, "SeatClamp_Anchor", seatClampPos, seatRot);
            CreateAnchor(root.transform, "SeatPost_Anchor", seatClampPos, seatRot);

            // Rear wheel anchor + Peg & HubGuard sub-anchors (exact vanilla offsets ±0.057m / ±0.0517m)
            Transform rearWheel = CreateAnchor(root.transform, "RearWheel_Anchor", MapPt(rearAxleSrc), Quaternion.Euler(tiltDeg, 0f, 0f));
            CreateAnchor(rearWheel, "Rear_Left_Peg_Anchor", new Vector3(-0.057f, 0f, 0f), Quaternion.identity);
            CreateAnchor(rearWheel, "Rear_Right_Peg_Anchor", new Vector3(0.057f, 0f, 0f), Quaternion.identity);
            CreateAnchor(rearWheel, "Rear_Left_HubGuard_Anchor", new Vector3(-0.0517f, 0f, 0f), Quaternion.identity);
            CreateAnchor(rearWheel, "Rear_Right_HubGuard_Anchor", new Vector3(0.0517f, 0f, 0f), Quaternion.identity);

            Debug.Log($"[BikePartsExport] Built Frame '{prefabName}': BB={MapPt(bbPosSrc)}, SeatClamp={seatClampPos}, RearWheel={MapPt(rearAxleSrc)}, Headset={MapPt(htTopSrc)}, Forks={MapPt(htBotSrc)}");

            string prefabPath = $"{PrefabDir}/{prefabName}.prefab";
            PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
            UnityEngine.Object.DestroyImmediate(root);
            return prefabPath;
        }

        private static string BuildTirePrefab(string prefabName, string objPath, string albedoPath, Shader hdrpLit)
        {
            ConfigureModelImport(objPath);

            Material matTire = CreatePartPbrMaterial(
                "Mat_" + prefabName,
                albedoPath,
                PartsRoot + "/Tires/khe_mac2_normal.png",
                PartsRoot + "/Tires/khe_mac2_hdrp_maskmap.png",
                0.0f, 0.24f, hdrpLit
            );

            GameObject modelAsset = AssetDatabase.LoadAssetAtPath<GameObject>(objPath);
            var root = new GameObject(prefabName);

            // Measure tire OBJ mesh bounds so we guarantee X = axle (narrowest axis) and Y/Z = wheel plane, centered at (0,0,0),
            // scaled to match vanilla BMX Streets 20" tire outer radius (0.2686m -> smooth fit on vanilla 20" rim!)
            MeshFilter? srcMf = modelAsset.GetComponentInChildren<MeshFilter>(true);
            if (srcMf == null || srcMf.sharedMesh == null)
            {
                throw new InvalidOperationException($"No mesh found inside {objPath}");
            }

            Bounds b = srcMf.sharedMesh.bounds;
            Vector3 ext = b.extents;
            Quaternion orient = Quaternion.identity;
            float radius = Mathf.Max(ext.y, ext.z);
            if (ext.z < ext.x && ext.z < ext.y)
            {
                // Narrow axis is Z -> rotate 90 deg around Y so narrow axis becomes X!
                orient = Quaternion.Euler(0f, 90f, 0f);
                radius = Mathf.Max(ext.x, ext.y);
            }
            else if (ext.y < ext.x && ext.y < ext.z)
            {
                // Narrow axis is Y -> rotate 90 deg around Z so narrow axis becomes X!
                orient = Quaternion.Euler(0f, 0f, 90f);
                radius = Mathf.Max(ext.x, ext.z);
            }

            const float vanilla20TireRadius = 0.268658f;
            float scale = radius > 0.05f ? (vanilla20TireRadius / radius) : 1.0f;

            // Attach mesh cleanly on root (or child if rotated/scaled) matching BMX_Tire_Guembo_Inch27_Null
            var meshGo = new GameObject("Mesh");
            meshGo.transform.SetParent(root.transform, false);
            meshGo.transform.localRotation = orient;
            meshGo.transform.localScale = Vector3.one * scale;
            meshGo.transform.localPosition = -(orient * b.center) * scale;

            var mf = meshGo.AddComponent<MeshFilter>();
            mf.sharedMesh = srcMf.sharedMesh;
            var mr = meshGo.AddComponent<MeshRenderer>();
            mr.sharedMaterial = matTire;

            Debug.Log($"[BikePartsExport] Built Tire '{prefabName}': srcExt={ext}, orient={orient.eulerAngles}, scale={scale:F4}");

            string prefabPath = $"{PrefabDir}/{prefabName}.prefab";
            PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
            UnityEngine.Object.DestroyImmediate(root);
            return prefabPath;
        }

        private static Transform CreateAnchor(Transform parent, string name, Vector3 localPos, Quaternion localRot)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localRotation = localRot;
            go.transform.localScale = Vector3.one;
            return go.transform;
        }

        private static string CreateIconSprite(string srcPngPath, string iconName)
        {
            string dstPath = $"{IconDir}/{iconName}.png";
            File.Copy(srcPngPath, dstPath, true);
            AssetDatabase.ImportAsset(dstPath, ImportAssetOptions.ForceUpdate);

            var ti = AssetImporter.GetAtPath(dstPath) as TextureImporter;
            if (ti != null)
            {
                ti.textureType = TextureImporterType.Sprite;
                ti.spriteImportMode = SpriteImportMode.Single;
                ti.maxTextureSize = 512;
                ti.sRGBTexture = true;
                ti.alphaIsTransparency = true;
                ti.SaveAndReimport();
            }
            return dstPath;
        }

        private static void ConfigureModelImport(string objPath)
        {
            var mi = AssetImporter.GetAtPath(objPath) as ModelImporter;
            if (mi == null) return;
            mi.globalScale = 1.0f;
            mi.isReadable = true;
            mi.addCollider = false;
            mi.SaveAndReimport();
        }

        private static Material CreateSolidPartMaterial(string name, Color color, float metallic, float smoothness, Shader shader)
        {
            string matPath = $"{MatDir}/{name}.mat";
            if (AssetDatabase.LoadAssetAtPath<Material>(matPath) != null) AssetDatabase.DeleteAsset(matPath);
            var mat = new Material(shader);
            mat.SetColor("_BaseColor", color);
            mat.SetFloat("_Metallic", metallic);
            mat.SetFloat("_Smoothness", smoothness);
            AssetDatabase.CreateAsset(mat, matPath);
            return mat;
        }

        private static Material CreatePartPbrMaterial(
            string name,
            string albedoPath,
            string normalPath,
            string maskPath,
            float metallic,
            float smoothness,
            Shader shader)
        {
            ConfigureTex(albedoPath, isNormal: false, isSrgb: true);
            ConfigureTex(normalPath, isNormal: true, isSrgb: false);
            ConfigureTex(maskPath, isNormal: false, isSrgb: false);

            Material mat = CreateSolidPartMaterial(name, Color.white, metallic, smoothness, shader);
            Texture2D? albedo = AssetDatabase.LoadAssetAtPath<Texture2D>(albedoPath);
            Texture2D? normal = AssetDatabase.LoadAssetAtPath<Texture2D>(normalPath);
            Texture2D? mask = AssetDatabase.LoadAssetAtPath<Texture2D>(maskPath);

            if (albedo != null) mat.SetTexture("_BaseColorMap", albedo);
            if (normal != null) { mat.SetTexture("_NormalMap", normal); mat.EnableKeyword("_NORMALMAP"); mat.EnableKeyword("_NORMALMAP_TANGENT_SPACE"); }
            if (mask != null) { mat.SetTexture("_MaskMap", mask); mat.EnableKeyword("_MASKMAP"); }

            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static void ConfigureTex(string path, bool isNormal, bool isSrgb)
        {
            var ti = AssetImporter.GetAtPath(path) as TextureImporter;
            if (ti == null) return;
            ti.textureType = isNormal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            ti.sRGBTexture = isSrgb;
            ti.maxTextureSize = 2048;
            ti.SaveAndReimport();
        }

        private static void BuildAddressablesCatalog(
            List<(string address, string assetPath)> prefabs,
            List<(string address, string assetPath)> icons)
        {
            AddressableAssetSettings? settings = AddressableAssetSettingsDefaultObject.Settings;
            if (settings == null)
            {
                settings = AddressableAssetSettings.Create(
                    AddressableAssetSettingsDefaultObject.kDefaultConfigFolder,
                    AddressableAssetSettingsDefaultObject.kDefaultConfigAssetName,
                    true, true
                );
                AddressableAssetSettingsDefaultObject.Settings = settings;
            }

            if (Directory.Exists(ExportDir)) Directory.Delete(ExportDir, true);
            Directory.CreateDirectory(ExportDir);

            // Configure profile BuildPath & LoadPath matching BMX Streets Customization format
            string profileId = settings.activeProfileId;
            settings.profileSettings.SetValue(profileId, AddressableAssetSettings.kRemoteBuildPath, ExportDir);
            settings.profileSettings.SetValue(profileId, AddressableAssetSettings.kRemoteLoadPath,
                "{Application.streamingAssetsPath}\\Addressables\\Customization\\Local Custom\\" + ModId);

            settings.BuildRemoteCatalog = true;
            settings.RemoteCatalogBuildPath.SetVariableByName(settings, AddressableAssetSettings.kRemoteBuildPath);
            settings.RemoteCatalogLoadPath.SetVariableByName(settings, AddressableAssetSettings.kRemoteLoadPath);
            settings.OverridePlayerVersion = ModId;
            settings.ContiguousBundles = true;

            // Remove previous Luuke42 groups if re-running
            for (int i = settings.groups.Count - 1; i >= 0; i--)
            {
                var g = settings.groups[i];
                if (g != null && (g.Name.StartsWith(ModId + "_", StringComparison.OrdinalIgnoreCase) || g.Name == ModId))
                {
                    settings.RemoveGroup(g);
                }
            }

            // Create 1 group for the parts (PackSeparately -> 1 bundle per part like 27inch!)
            AddressableAssetGroup partsGroup = settings.CreateGroup(
                ModId, false, false, true, null,
                typeof(BundledAssetGroupSchema), typeof(ContentUpdateGroupSchema)
            );
            var partsSchema = partsGroup.GetSchema<BundledAssetGroupSchema>();
            partsSchema.BuildPath.SetVariableByName(settings, AddressableAssetSettings.kRemoteBuildPath);
            partsSchema.LoadPath.SetVariableByName(settings, AddressableAssetSettings.kRemoteLoadPath);
            partsSchema.BundleMode = BundledAssetGroupSchema.BundlePackingMode.PackSeparately;
            partsSchema.BundleNaming = BundledAssetGroupSchema.BundleNamingStyle.NoHash;
            partsSchema.Compression = BundledAssetGroupSchema.BundleCompressionMode.LZ4;
            partsSchema.IncludeInBuild = true;

            foreach (var (address, assetPath) in prefabs)
            {
                string guid = AssetDatabase.AssetPathToGUID(assetPath);
                var entry = settings.CreateOrMoveEntry(guid, partsGroup, false, false);
                entry.address = address;
            }

            // Create 1 group for icons (PackTogether -> luuke42parts_icons_assets_all.bundle like 27inch!)
            AddressableAssetGroup iconsGroup = settings.CreateGroup(
                ModId + "_icons", false, false, true, null,
                typeof(BundledAssetGroupSchema), typeof(ContentUpdateGroupSchema)
            );
            var iconsSchema = iconsGroup.GetSchema<BundledAssetGroupSchema>();
            iconsSchema.BuildPath.SetVariableByName(settings, AddressableAssetSettings.kRemoteBuildPath);
            iconsSchema.LoadPath.SetVariableByName(settings, AddressableAssetSettings.kRemoteLoadPath);
            iconsSchema.BundleMode = BundledAssetGroupSchema.BundlePackingMode.PackTogether;
            iconsSchema.BundleNaming = BundledAssetGroupSchema.BundleNamingStyle.NoHash;
            iconsSchema.Compression = BundledAssetGroupSchema.BundleCompressionMode.LZ4;
            iconsSchema.IncludeInBuild = true;

            foreach (var (address, assetPath) in icons)
            {
                string guid = AssetDatabase.AssetPathToGUID(assetPath);
                var entry = settings.CreateOrMoveEntry(guid, iconsGroup, false, false);
                entry.address = address;
            }

            // Disable Default Local Group from emitting unrelated clutter into our build
            if (settings.DefaultGroup != null && settings.DefaultGroup != partsGroup)
            {
                var defSchema = settings.DefaultGroup.GetSchema<BundledAssetGroupSchema>();
                if (defSchema != null) defSchema.IncludeInBuild = false;
            }

            EditorUtility.SetDirty(settings);
            AssetDatabase.SaveAssets();

            AddressableAssetSettings.BuildPlayerContent(out AddressablesPlayerBuildResult result);
            if (!string.IsNullOrEmpty(result.Error))
            {
                throw new InvalidOperationException($"Addressables Build failed: {result.Error}");
            }

            Debug.Log($"[BikePartsExport] Addressables build succeeded in {result.Duration:F1}s -> {Path.GetFullPath(ExportDir)}");
            foreach (string f in Directory.GetFiles(ExportDir))
            {
                Debug.Log($"[BikePartsExport]   {Path.GetFileName(f)} ({new FileInfo(f).Length} bytes)");
            }
        }
    }
}
