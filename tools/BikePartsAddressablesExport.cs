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
        private const string MeshDir = PartsRoot + "/Meshes";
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
            Directory.CreateDirectory(MeshDir);
            Directory.CreateDirectory(MatDir);
            Directory.CreateDirectory(IconDir);

            Shader? hdrpLit = Shader.Find("HDRP/Lit");
            if (hdrpLit == null) throw new InvalidOperationException("HDRP/Lit shader not found!");

            var prefabsToRegister = new List<(string address, string assetPath)>();
            var iconsToRegister = new List<(string address, string assetPath)>();

            // 1. Build Stolen E-Train Frame v1 (20.75", CS 13.85", HA 74.5, SA 71, ST 8.5", BB height 11.75")
            string frameV1Addr = "BMX_Frame_Stolen_ETrain_Mint";
            string frameV1Path = BuildFramePrefab(
                frameV1Addr,
                PartsRoot + "/Frame/stolen_etrain_frame.obj",
                topTubeIn: 20.75f, chainstayIn: 13.85f, headAngleDeg: 74.5f, seatAngleDeg: 71.0f,
                seatTubeIn: 8.5f, bbHeightIn: 11.75f, headTubeLen: 0.118f, htTopAboveStTop: 0.140f, hdrpLit
            );
            prefabsToRegister.Add((frameV1Addr, frameV1Path));
            iconsToRegister.Add((frameV1Addr + "_Icon", CreateIconSprite(PartsRoot + "/Frame/frame_icon_v1.png", frameV1Addr + "_Icon")));

            // 2. Build Stolen E-Train Frame v2 (21.0", CS 13.75", HA 74.75, SA 71, ST 9.0", BB height 11.5")
            string frameV2Addr = "BMX_Frame_Stolen_ETrainV2_Mint";
            string frameV2Path = BuildFramePrefab(
                frameV2Addr,
                PartsRoot + "/Frame/stolen_etrain_frame_v2.obj",
                topTubeIn: 21.0f, chainstayIn: 13.75f, headAngleDeg: 74.75f, seatAngleDeg: 71.0f,
                seatTubeIn: 9.0f, bbHeightIn: 11.5f, headTubeLen: 0.118f, htTopAboveStTop: 0.130f, hdrpLit
            );
            prefabsToRegister.Add((frameV2Addr, frameV2Path));
            iconsToRegister.Add((frameV2Addr + "_Icon", CreateIconSprite(PartsRoot + "/Frame/frame_icon_v2.png", frameV2Addr + "_Icon")));

            // 3. Build KHE MAC2+ Tires (Blackwall & Tanwall)
            string tireBlackAddr = "BMX_Tire_KHE_MAC2Plus_Blackwall";
            string tireBlackPath = BuildTirePrefab(
                tireBlackAddr,
                PartsRoot + "/Tires/khe_mac2_tire.obj",
                PartsRoot + "/Tires/khe_mac2_albedo_blackwall.png",
                hdrpLit
            );
            prefabsToRegister.Add((tireBlackAddr, tireBlackPath));
            iconsToRegister.Add((tireBlackAddr + "_Icon", CreateIconSprite(PartsRoot + "/Tires/khe_mac2_icon_blackwall.png", tireBlackAddr + "_Icon")));

            string tireTanAddr = "BMX_Tire_KHE_MAC2Plus_Tanwall";
            string tireTanPath = BuildTirePrefab(
                tireTanAddr,
                PartsRoot + "/Tires/khe_mac2_tire.obj",
                PartsRoot + "/Tires/khe_mac2_albedo_tanwall.png",
                hdrpLit
            );
            prefabsToRegister.Add((tireTanAddr, tireTanPath));
            iconsToRegister.Add((tireTanAddr + "_Icon", CreateIconSprite(PartsRoot + "/Tires/khe_mac2_icon_tanwall.png", tireTanAddr + "_Icon")));

            // 4. Build Odyssey Aitken Pivotal Seats (Black & Brown)
            string seatBlackAddr = "BMX_Seat_Odyssey_Aitken_Black";
            string seatBlackPath = BuildSeatPrefab(
                seatBlackAddr,
                PartsRoot + "/Seat/odyssey_aitken_pivotal_seat.obj",
                PartsRoot + "/Seat/aitken_albedo_black.png",
                hdrpLit
            );
            prefabsToRegister.Add((seatBlackAddr, seatBlackPath));
            iconsToRegister.Add((seatBlackAddr + "_Icon", CreateIconSprite(PartsRoot + "/Seat/aitken_icon_black.png", seatBlackAddr + "_Icon")));

            string seatBrownAddr = "BMX_Seat_Odyssey_Aitken_Brown";
            string seatBrownPath = BuildSeatPrefab(
                seatBrownAddr,
                PartsRoot + "/Seat/odyssey_aitken_pivotal_seat.obj",
                PartsRoot + "/Seat/aitken_albedo_brown.png",
                hdrpLit
            );
            prefabsToRegister.Add((seatBrownAddr, seatBrownPath));
            iconsToRegister.Add((seatBrownAddr + "_Icon", CreateIconSprite(PartsRoot + "/Seat/aitken_icon_brown.png", seatBrownAddr + "_Icon")));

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
            float htTopAboveStTop,
            Shader hdrpLit)
        {
            ConfigureModelImport(objPath);

            // Unique material assets per frame variant so V2 NEVER overwrites/deletes V1's material GUIDs!
            Material matPaint = CreatePartPbrMaterial(
                "Mat_" + prefabName + "_Mint",
                PartsRoot + "/Frame/frame_albedo.png",
                PartsRoot + "/Frame/frame_normal.png",
                PartsRoot + "/Frame/frame_hdrp_maskmap.png",
                0.08f, 0.72f, hdrpLit, Color.white
            );
            Material matDark = CreateSolidPartMaterial("Mat_" + prefabName + "_CutoutDark", new Color(0.04f, 0.04f, 0.05f), 0.1f, 0.25f, hdrpLit);
            Material matBolt = CreateSolidPartMaterial("Mat_" + prefabName + "_ClampBolt", new Color(0.75f, 0.77f, 0.79f), 0.90f, 0.72f, hdrpLit);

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
            float htTopY = stTopSrc.y + htTopAboveStTop;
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

            // Create all 10 exact BMX Streets Frame Anchor children (verified against heavensgate & vanilla BMX Frames)
            CreateAnchor(root.transform, "Headset_Anchor", MapPt(htTopSrc), Quaternion.identity);
            CreateAnchor(root.transform, "Forks_Anchor", MapPt(htBotSrc), Quaternion.identity);
            CreateAnchor(root.transform, "BB_Anchor", MapPt(bbPosSrc), Quaternion.identity);

            // Seat tube leans back by -(headAngleDeg - seatAngleDeg) in Unity X (verified: heavensgate rot.x = -0.033)
            Quaternion seatRot = Quaternion.Euler(-(headAngleDeg - seatAngleDeg), 0f, 0f);
            Vector3 seatClampPos = MapPt(stTopSrc);
            CreateAnchor(root.transform, "SeatClamp_Anchor", seatClampPos, seatRot);
            CreateAnchor(root.transform, "SeatPost_Anchor", seatClampPos, seatRot);

            // Rear wheel anchor + Peg & HubGuard sub-anchors (exact heavensgate offsets & ±90 deg Y outward rotations!)
            Transform rearWheel = CreateAnchor(root.transform, "RearWheel_Anchor", MapPt(rearAxleSrc), Quaternion.identity);
            CreateAnchor(rearWheel, "Rear_Left_Peg_Anchor", new Vector3(-0.0565f, 0f, 0f), Quaternion.Euler(0f, -90f, 0f));
            CreateAnchor(rearWheel, "Rear_Right_Peg_Anchor", new Vector3(0.0570f, 0f, 0f), Quaternion.Euler(0f, 90f, 0f));
            CreateAnchor(rearWheel, "Rear_Left_HubGuard_Anchor", new Vector3(-0.0517f, 0f, 0f), Quaternion.Euler(0f, -90f, 0f));
            CreateAnchor(rearWheel, "Rear_Right_HubGuard_Anchor", new Vector3(0.0517f, 0f, 0f), Quaternion.Euler(0f, 90f, 0f));

            Debug.Log($"[BikePartsExport] Built Frame '{prefabName}': BB={MapPt(bbPosSrc)}, SeatClamp={seatClampPos}, RearWheel={MapPt(rearAxleSrc)}, Headset={MapPt(htTopSrc)}, Forks={MapPt(htBotSrc)}");

            string prefabPath = $"{PrefabDir}/{prefabName}.prefab";
            PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
            UnityEngine.Object.DestroyImmediate(root);
            return prefabPath;
        }

        private static Mesh GetOrCreateBakedTireMesh(string objPath, string meshAssetName)
        {
            string meshAssetPath = $"{MeshDir}/{meshAssetName}.asset";
            Mesh? existing = AssetDatabase.LoadAssetAtPath<Mesh>(meshAssetPath);

            GameObject modelAsset = AssetDatabase.LoadAssetAtPath<GameObject>(objPath);
            MeshFilter? srcMf = modelAsset.GetComponentInChildren<MeshFilter>(true);
            if (srcMf == null || srcMf.sharedMesh == null)
            {
                throw new InvalidOperationException($"No mesh found inside {objPath}");
            }

            Mesh src = srcMf.sharedMesh;
            Bounds b = src.bounds;
            Vector3 ext = b.extents;
            Quaternion orient = Quaternion.identity;
            float radius = Mathf.Max(ext.y, ext.z);
            if (ext.z < ext.x && ext.z < ext.y)
            {
                orient = Quaternion.Euler(0f, 90f, 0f);
                radius = Mathf.Max(ext.x, ext.y);
            }
            else if (ext.y < ext.x && ext.y < ext.z)
            {
                orient = Quaternion.Euler(0f, 0f, 90f);
                radius = Mathf.Max(ext.x, ext.z);
            }

            // Match working BMX Streets 20" tires (aaalek Maxxis = 0.2633m, vanilla = 0.2687m)
            const float target20TireRadius = 0.2645f;
            float scale = radius > 0.05f ? (target20TireRadius / radius) : 1.0f;

            Mesh baked = existing != null ? existing : new Mesh { name = meshAssetName };
            baked.Clear();
            baked.name = meshAssetName;
            Vector3[] verts = src.vertices;
            for (int i = 0; i < verts.Length; i++)
            {
                verts[i] = orient * (verts[i] - b.center) * scale;
            }
            baked.vertices = verts;

            Vector3[] normals = src.normals;
            if (normals != null && normals.Length == verts.Length)
            {
                for (int i = 0; i < normals.Length; i++)
                    normals[i] = (orient * normals[i]).normalized;
                baked.normals = normals;
            }

            Vector4[] tangents = src.tangents;
            if (tangents != null && tangents.Length == verts.Length)
            {
                for (int i = 0; i < tangents.Length; i++)
                {
                    Vector3 t = (orient * new Vector3(tangents[i].x, tangents[i].y, tangents[i].z)).normalized;
                    tangents[i] = new Vector4(t.x, t.y, t.z, tangents[i].w);
                }
                baked.tangents = tangents;
            }

            if (src.uv != null && src.uv.Length == verts.Length) baked.uv = src.uv;
            if (src.uv2 != null && src.uv2.Length == verts.Length) baked.uv2 = src.uv2;

            baked.subMeshCount = src.subMeshCount;
            for (int sm = 0; sm < src.subMeshCount; sm++)
            {
                baked.SetTriangles(src.GetTriangles(sm), sm);
            }
            if (normals == null || normals.Length != verts.Length) baked.RecalculateNormals();
            if (tangents == null || tangents.Length != verts.Length) baked.RecalculateTangents();
            baked.RecalculateBounds();

            if (existing == null)
            {
                AssetDatabase.CreateAsset(baked, meshAssetPath);
            }
            else
            {
                EditorUtility.SetDirty(baked);
            }
            Debug.Log($"[BikePartsExport] Baked Tire Mesh '{meshAssetName}': verts={verts.Length}, ext={baked.bounds.extents}, scale={scale:F4}");
            return AssetDatabase.LoadAssetAtPath<Mesh>(meshAssetPath);
        }

        private static string BuildTirePrefab(string prefabName, string objPath, string albedoPath, Shader hdrpLit)
        {
            ConfigureModelImport(objPath);

            bool isTanwall = prefabName.IndexOf("Tanwall", StringComparison.OrdinalIgnoreCase) >= 0;
            // Tint _BaseColor slightly dark so even if BMX Streets tire code reads _BaseColor directly, it never renders pure white!
            Color baseTint = isTanwall ? new Color(0.82f, 0.76f, 0.68f) : new Color(0.68f, 0.68f, 0.70f);
            Material matTire = CreatePartPbrMaterial(
                "Mat_" + prefabName,
                albedoPath,
                PartsRoot + "/Tires/khe_mac2_normal.png",
                PartsRoot + "/Tires/khe_mac2_hdrp_maskmap.png",
                0.0f, 0.22f, hdrpLit, baseTint
            );

            // CRITICAL for BMX Streets tires (verified against vanilla BMX_Tire_No Brand_Default,
            // aaalek Maxxis, and 27inch): MeshFilter & MeshRenderer MUST sit DIRECTLY on the root
            // GameObject with identity Transform (pos=0, rot=identity, scale=1) and ZERO child objects!
            Mesh bakedMesh = GetOrCreateBakedTireMesh(objPath, "BMX_Tire_KHE_MAC2Plus");

            var root = new GameObject(prefabName);
            root.transform.localPosition = Vector3.zero;
            root.transform.localRotation = Quaternion.identity;
            root.transform.localScale = Vector3.one;

            var mf = root.AddComponent<MeshFilter>();
            mf.sharedMesh = bakedMesh;
            var mr = root.AddComponent<MeshRenderer>();
            mr.sharedMaterial = matTire;

            Debug.Log($"[BikePartsExport] Built Root-Level Tire Prefab '{prefabName}' (0 children, mesh ext={bakedMesh.bounds.extents})");

            string prefabPath = $"{PrefabDir}/{prefabName}.prefab";
            PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
            UnityEngine.Object.DestroyImmediate(root);
            return prefabPath;
        }

        private static Mesh GetOrCreateBakedSeatMesh(string objPath, string meshAssetName)
        {
            string meshAssetPath = $"{MeshDir}/{meshAssetName}.asset";
            Mesh? existing = AssetDatabase.LoadAssetAtPath<Mesh>(meshAssetPath);

            GameObject modelAsset = AssetDatabase.LoadAssetAtPath<GameObject>(objPath);
            MeshFilter[] srcMfs = modelAsset.GetComponentsInChildren<MeshFilter>(true);
            if (srcMfs.Length == 0)
            {
                throw new InvalidOperationException($"No meshes found inside {objPath}");
            }

            var combines = new List<CombineInstance>();
            foreach (MeshFilter mf in srcMfs)
            {
                if (mf.sharedMesh == null) continue;
                combines.Add(new CombineInstance
                {
                    mesh = mf.sharedMesh,
                    transform = modelAsset.transform.worldToLocalMatrix * mf.transform.localToWorldMatrix
                });
            }

            Mesh baked = existing != null ? existing : new Mesh { name = meshAssetName };
            baked.Clear();
            baked.name = meshAssetName;
            baked.CombineMeshes(combines.ToArray(), mergeSubMeshes: true, useMatrices: true);
            baked.RecalculateBounds();

            if (existing == null)
            {
                AssetDatabase.CreateAsset(baked, meshAssetPath);
            }
            else
            {
                EditorUtility.SetDirty(baked);
            }
            Debug.Log($"[BikePartsExport] Baked Seat Mesh '{meshAssetName}': verts={baked.vertexCount}, center={baked.bounds.center}, ext={baked.bounds.extents}");
            return AssetDatabase.LoadAssetAtPath<Mesh>(meshAssetPath);
        }

        private static string BuildSeatPrefab(string prefabName, string objPath, string albedoPath, Shader hdrpLit)
        {
            ConfigureModelImport(objPath);

            Material matSeat = CreatePartPbrMaterial(
                "Mat_" + prefabName,
                albedoPath,
                PartsRoot + "/Seat/aitken_normal.png",
                PartsRoot + "/Seat/aitken_hdrp_maskmap.png",
                0.0f, 0.34f, hdrpLit
            );

            // Exact vanilla BMX_Seat structure (verified against vanillabmxseats_assets_bmx_seat_nobrand_fatleather):
            // MeshFilter & MeshRenderer directly on root GameObject, 0 children, identity Transform!
            Mesh bakedMesh = GetOrCreateBakedSeatMesh(objPath, "BMX_Seat_Odyssey_Aitken");

            var root = new GameObject(prefabName);
            root.transform.localPosition = Vector3.zero;
            root.transform.localRotation = Quaternion.identity;
            root.transform.localScale = Vector3.one;

            var mf = root.AddComponent<MeshFilter>();
            mf.sharedMesh = bakedMesh;
            var mr = root.AddComponent<MeshRenderer>();
            mr.sharedMaterial = matSeat;

            Debug.Log($"[BikePartsExport] Built Root-Level Seat Prefab '{prefabName}' (0 children, mesh ext={bakedMesh.bounds.extents})");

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
                ti.maxTextureSize = 128;
                ti.sRGBTexture = true;
                ti.alphaSource = TextureImporterAlphaSource.FromInput;
                ti.alphaIsTransparency = true;
                ti.mipmapEnabled = false;
                ti.textureCompression = TextureImporterCompression.Compressed;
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
            if (mat.HasProperty("_Color")) mat.SetColor("_Color", color);
            mat.SetFloat("_Metallic", metallic);
            mat.SetFloat("_Smoothness", smoothness);
            ValidateHdrpMaterial(mat);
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
            Shader shader,
            Color? baseTint = null)
        {
            ConfigureTex(albedoPath, isNormal: false, isSrgb: true);
            ConfigureTex(normalPath, isNormal: true, isSrgb: false);
            ConfigureTex(maskPath, isNormal: false, isSrgb: false);

            Material mat = CreateSolidPartMaterial(name, baseTint ?? Color.white, metallic, smoothness, shader);
            Texture2D? albedo = AssetDatabase.LoadAssetAtPath<Texture2D>(albedoPath);
            Texture2D? normal = AssetDatabase.LoadAssetAtPath<Texture2D>(normalPath);
            Texture2D? mask = AssetDatabase.LoadAssetAtPath<Texture2D>(maskPath);

            if (albedo != null)
            {
                mat.SetTexture("_BaseColorMap", albedo);
                if (mat.HasProperty("_MainTex")) mat.SetTexture("_MainTex", albedo);
            }
            if (normal != null) { mat.SetTexture("_NormalMap", normal); mat.EnableKeyword("_NORMALMAP"); mat.EnableKeyword("_NORMALMAP_TANGENT_SPACE"); }
            if (mask != null) { mat.SetTexture("_MaskMap", mask); mat.EnableKeyword("_MASKMAP"); }

            ValidateHdrpMaterial(mat);
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static void ValidateHdrpMaterial(Material mat)
        {
            foreach (var asm in AppDomain.CurrentDomain.GetAssemblies())
            {
                Type? hdMatType = asm.GetType("UnityEditor.Rendering.HighDefinition.HDMaterial");
                if (hdMatType != null)
                {
                    hdMatType.GetMethod("ValidateMaterial", System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Static, null, new[] { typeof(Material) }, null)?.Invoke(null, new object[] { mat });
                    return;
                }
            }
        }

        private static void ConfigureTex(string path, bool isNormal, bool isSrgb)
        {
            var ti = AssetImporter.GetAtPath(path) as TextureImporter;
            if (ti == null) return;
            ti.textureType = isNormal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            ti.sRGBTexture = isSrgb;
            ti.maxTextureSize = 1024;
            ti.textureCompression = TextureImporterCompression.Compressed;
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
