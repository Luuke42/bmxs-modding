using System;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Luuke42.HarzrollBMXHalle.Editor
{
    /// <summary>
    /// 1-click Unity 2022.3.5f1 HDRP Editor builder & BMX Streets Scene AssetBundle exporter
    /// for Harzroll BMX Halle (Halberstadt) -- enclosed indoor BMX & skate hall.
    ///
    /// Indoor-specific HDRP pipeline:
    ///   - Completely self-contained 1024px PBR textures (birch plywood, floor, brick, frosted Profilglas window,
    ///     corrugated steel, white suspended ceiling, weathered orange backboard, foam pit cubes, steel coping)
    ///   - Emissive glowing ceiling lamps (18 fixtures) + emissive frosted daylight north window band
    ///   - 18 indoor HDRP ceiling point lights (6 Mixed for realtime bike shadows + 12 Baked) + 5 window daylight fills
    ///   - Warm neutral indoor HDRI ambient cubemap (zero outdoor blue cast!) & indoor Automatic exposure [4.0..9.5 EV]
    ///   - Non-colliding 3D foam pit cubes over a recessed landing floor so riders sink visually into the foampit
    ///   - Exact UnityFS 2022.3.5f1 LZMA Scene AssetBundle export ("Harzroll BMX Halle" + "Harzroll BMX Halle.png")
    /// </summary>
    public static class HarzrollMapBuilder
    {
        private const string MapDisplayName = "Harzroll BMX Halle";
        private const string AssetRoot = "Assets/HarzrollBMXHalle";
        private const string ScenePath = AssetRoot + "/HarzrollBMXHalle.unity";
        private const string MeshPath = AssetRoot + "/output/harzroll_bmx_halle.obj";
        private const string TexDir = AssetRoot + "/output/textures";
        private const string IndoorEnvTexPath = TexDir + "/harzroll_indoor_env.png";
        private const string ThumbnailSrcPath = AssetRoot + "/output/Harzroll BMX Halle.png";
        private const string ExportDir = "Exports/HarzrollBMXHalle";
        private const string GrindSplinesPath = AssetRoot + "/output/grind_splines.json";
        private const string GrindLayerName = "Grind";

        // Indoor HDRP exposure & lighting constants (calibrated for indoor lumens, ~250..600 lux floor)
        private const float CeilingHeroLumens = 7800f;
        private const float CeilingFillLumens = 6400f;
        private const float WindowDaylightLumens = 6200f;
        private const float IndoorAmbientEV = 7.8f;
        private const float AutoExposureMinEV = 4.0f;
        private const float AutoExposureMaxEV = 9.5f;
        private const float ExposureCompensation = 0.5f;
        private const float FixedExposureEV100 = 7.2f;
        private const float VolumePriority = 10000f;

        [MenuItem("Tools/BMX Streets/Harzroll Halle/1. Setup Harzroll Halle Scene")]
        public static void SetupHarzrollScene()
        {
            if (!File.Exists(MeshPath))
            {
                EditorUtility.DisplayDialog(
                    "Harzroll Mesh Not Found",
                    $"Expected OBJ at:\n{MeshPath}\n\nCopy mods/harzroll-bmx-halle/output/ into {AssetRoot}/output/ first.",
                    "OK"
                );
                return;
            }

            // Ensure OBJ imports at 1:1 meter scale with our smoothed normals, readable mesh & Lightmap UVs (UV2)
            var importer = AssetImporter.GetAtPath(MeshPath) as ModelImporter;
            if (importer != null)
            {
                importer.globalScale = 1.0f;
                importer.isReadable = true;
                importer.addCollider = false;
                importer.importNormals = ModelImporterNormals.Import;
                importer.generateSecondaryUV = true;
                importer.secondaryUVPackMargin = 4.0f;
                importer.SaveAndReimport();
            }

            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.DefaultGameObjects, NewSceneMode.Single);
            MapInfo info = ReadMapInfo();

            // Indoor lighting: disable outdoor sun, spawn warm ceiling light grid + cool frosted window fills
            ConfigureIndoorLights(info);
            ConfigureLightingSettings();
            SetupIndoorEnvironmentAndVolume();

            GameObject prefab = AssetDatabase.LoadAssetAtPath<GameObject>(MeshPath);
            GameObject park = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            park.name = "HarzrollBMXHalle_Root";
            park.transform.position = Vector3.zero;
            park.transform.rotation = Quaternion.identity;

            // Self-contained crisp indoor PBR materials (UVs are meters x 0.5 -> tiling t covers 2 / t meters)
            Material matBirch = CreatePbrMaterial("Mat_Harzroll_BirchPlywood", "birch_plywood", new Vector2(0.85f, 0.85f), 0.0f, 0.36f, new Color(0.80f, 0.75f, 0.67f));
            Material matFloor = CreatePbrMaterial("Mat_Harzroll_PlywoodFloor", "plywood_floor", new Vector2(0.85f, 0.85f), 0.0f, 0.32f, new Color(0.73f, 0.70f, 0.64f));
            Material matRawWood = CreatePbrMaterial("Mat_Harzroll_RawWoodSide", "raw_wood_side", new Vector2(0.95f, 0.95f), 0.0f, 0.22f, new Color(0.53f, 0.44f, 0.34f));
            Material matBrick = CreatePbrMaterial("Mat_Harzroll_BrickWall", "brick_wall", new Vector2(0.85f, 0.85f), 0.0f, 0.14f, new Color(0.52f, 0.40f, 0.30f));
            Material matSteelWall = CreatePbrMaterial("Mat_Harzroll_CorrugatedSteel", "corrugated_steel", new Vector2(0.85f, 0.85f), 0.65f, 0.42f, new Color(0.24f, 0.26f, 0.28f));
            Material matCeiling = CreatePbrMaterial("Mat_Harzroll_CeilingWhite", "ceiling_white", new Vector2(0.65f, 0.65f), 0.0f, 0.12f, new Color(0.86f, 0.85f, 0.83f));
            Material matOrangeWall = CreatePbrMaterial("Mat_Harzroll_OrangeBackboard", "orange_wall_panel", new Vector2(0.85f, 0.85f), 0.0f, 0.26f, new Color(0.71f, 0.34f, 0.12f));
            Material matFoam = CreatePbrMaterial("Mat_Harzroll_FoamCubes", "foam_cubes", new Vector2(1.25f, 1.25f), 0.0f, 0.08f, new Color(0.78f, 0.78f, 0.76f));
            Material matCoping = CreatePbrMaterial("Mat_Harzroll_CopingSteel", "coping_steel", new Vector2(1.4f, 1.4f), 0.86f, 0.64f, new Color(0.64f, 0.66f, 0.68f));

            // Luminous frosted Profilglas daylight window wall (emissive cool-white glow matching Photo 2)
            Material matWindow = CreatePbrMaterial("Mat_Harzroll_FrostedWindow", "frosted_window", new Vector2(0.65f, 0.65f), 0.0f, 0.72f, new Color(0.84f, 0.89f, 0.93f));
            ApplyEmissive(matWindow, new Color(0.85f, 0.92f, 0.98f), 22.0f, useBaseColorMapAsEmissive: true);

            // Recessed glowing warm-white ceiling lamp discs
            Material matLamp = CreateSimpleMaterial("Mat_Harzroll_CeilingLamp", new Color(1.0f, 0.96f, 0.88f), 0.0f, 0.2f);
            ApplyEmissive(matLamp, new Color(1.0f, 0.93f, 0.80f), 140.0f, useBaseColorMapAsEmissive: false);

            int colliderCount = 0;
            foreach (MeshRenderer mr in park.GetComponentsInChildren<MeshRenderer>(true))
            {
                string n = mr.gameObject.name.ToLowerInvariant();
                bool isScenery = n.StartsWith("scenery_");

                if (n.Contains("emissive_lamp")) mr.sharedMaterial = matLamp;
                else if (n.Contains("frosted_window")) mr.sharedMaterial = matWindow;
                else if (n.Contains("orange_wall_panel")) mr.sharedMaterial = matOrangeWall;
                else if (n.Contains("plywood_floor")) mr.sharedMaterial = matFloor;
                else if (n.Contains("birch_plywood")) mr.sharedMaterial = matBirch;
                else if (n.Contains("raw_wood_side")) mr.sharedMaterial = matRawWood;
                else if (n.Contains("brick_wall")) mr.sharedMaterial = matBrick;
                else if (n.Contains("corrugated_steel")) mr.sharedMaterial = matSteelWall;
                else if (n.Contains("ceiling_white")) mr.sharedMaterial = matCeiling;
                else if (n.Contains("foam_cubes")) mr.sharedMaterial = matFoam;
                else if (n.Contains("coping_steel") || n.Contains("rail_")) mr.sharedMaterial = matCoping;
                else mr.sharedMaterial = matBirch;

                // Keep solid hall enclosure walls/roof TwoSided shadows so outdoor game sun never leaks inside
                if (n.StartsWith("hall_"))
                {
                    mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.TwoSided;
                }

                GameObjectUtility.SetStaticEditorFlags(
                    mr.gameObject,
                    StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic
                );

                // MeshColliders on all rideable surfaces & hall enclosure -- SKIP scenery_foampit_cubes so riders sink into foam!
                if (!isScenery)
                {
                    if (mr.gameObject.GetComponent<MeshCollider>() == null)
                    {
                        mr.gameObject.AddComponent<MeshCollider>();
                        colliderCount++;
                    }
                }
            }

            CreateIndoorLightProbes(info.map_scale);
            CreateIndoorReflectionProbe(info.map_scale);
            CreateGrindColliders();

            // Subtle Luuke42 B&W stencil tag on the south brick wall beside the entrance
            PlaceLuuke42GraffitiDecal(
                new Vector3(-4.8f * info.map_scale, 1.55f * info.map_scale, -7.23f * info.map_scale),
                Quaternion.Euler(0f, 180f, 0f),
                1.35f * info.map_scale,
                0.58f * info.map_scale,
                0.76f
            );

            var spawn = new GameObject("SpawnPoint");
            spawn.transform.position = new Vector3(info.spawn_point.x, Mathf.Max(0.55f, info.spawn_point.y + 0.45f), info.spawn_point.z);
            spawn.transform.rotation = Quaternion.Euler(0f, info.spawn_point.yaw_deg, 0f);

            Directory.CreateDirectory(Path.GetDirectoryName(ScenePath)!);
            EditorSceneManager.SaveScene(scene, ScenePath);
            AssetDatabase.Refresh();

            var sceneImporter = AssetImporter.GetAtPath(ScenePath);
            if (sceneImporter != null)
            {
                sceneImporter.assetBundleName = MapDisplayName;
                sceneImporter.SaveAndReimport();
            }

            Debug.Log($"[HarzrollMapBuilder] Indoor hall scene created at {ScenePath} ({colliderCount} MeshColliders, 18 ceiling lamps + window fills, HDRP indoor exposure). Ready to bake & export!");
        }

        [MenuItem("Tools/BMX Streets/Harzroll Halle/Build All (Setup + Bake + Export)")]
        public static void BuildAll()
        {
            SetupHarzrollScene();
            if (!File.Exists(ScenePath))
            {
                Debug.LogError("[HarzrollMapBuilder] BuildAll: scene was not created, aborting.");
                return;
            }
            Debug.Log("[HarzrollMapBuilder] BuildAll: baking indoor lighting (synchronous)...");
            bool baked = Lightmapping.Bake();
            Debug.Log($"[HarzrollMapBuilder] BuildAll: bake {(baked ? "finished" : "FAILED (exporting without lightmaps)")}.");
            EditorSceneManager.SaveOpenScenes();
            ExportBmxStreetsMapBundle();
        }

        [MenuItem("Tools/BMX Streets/Harzroll Halle/2. Bake Indoor Lighting (Mixed GI + AO)")]
        public static void BakeHallLighting()
        {
            if (!File.Exists(ScenePath))
            {
                EditorUtility.DisplayDialog("Scene Missing", "Run '1. Setup Harzroll Halle Scene' first.", "OK");
                return;
            }
            EditorSceneManager.SaveOpenScenes();
            Lightmapping.BakeAsync();
        }

        [MenuItem("Tools/BMX Streets/Harzroll Halle/3. Export BMX Streets Map Bundle")]
        public static void ExportBmxStreetsMapBundle()
        {
            if (!File.Exists(ScenePath))
            {
                EditorUtility.DisplayDialog("Scene Missing", "Run '1. Setup Harzroll Halle Scene' first.", "OK");
                return;
            }

            EditorSceneManager.SaveOpenScenes();
            Directory.CreateDirectory(ExportDir);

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

            string builtLower = Path.Combine(ExportDir, MapDisplayName.ToLowerInvariant());
            string finalBundle = Path.Combine(ExportDir, MapDisplayName);
            if (File.Exists(builtLower) && !string.Equals(builtLower, finalBundle, StringComparison.Ordinal))
            {
                if (File.Exists(finalBundle)) File.Delete(finalBundle);
                File.Move(builtLower, finalBundle);
            }

            string finalThumb = Path.Combine(ExportDir, MapDisplayName + ".png");
            if (File.Exists(ThumbnailSrcPath))
            {
                File.Copy(ThumbnailSrcPath, finalThumb, overwrite: true);
            }

            foreach (string extra in Directory.GetFiles(ExportDir, "*.manifest")) File.Delete(extra);
            string rootManifest = Path.Combine(ExportDir, Path.GetFileName(ExportDir));
            if (File.Exists(rootManifest)) File.Delete(rootManifest);

            Debug.Log($"[HarzrollMapBuilder] Exported BMX Streets indoor map to:\n  {Path.GetFullPath(finalBundle)}\n  {Path.GetFullPath(finalThumb)}\nCopy both files to Documents\\BMX Streets\\Maps\\");
            EditorUtility.RevealInFinder(finalBundle);
        }

        [Serializable]
        private class GrindSpline
        {
            public string id = "";
            public string type = "";
            public float[] p0 = Array.Empty<float>();
            public float[] p1 = Array.Empty<float>();
        }

        [Serializable]
        private class SpawnInfo
        {
            public float x = 0f;
            public float y = 0f;
            public float z = 0f;
            public float yaw_deg = -90f;
        }

        [Serializable]
        private class MapInfo
        {
            public float map_scale = 1.15f;
            public SpawnInfo spawn_point = new SpawnInfo();
            public GrindSpline[] grind_splines = Array.Empty<GrindSpline>();
        }

        private static MapInfo ReadMapInfo()
        {
            if (!File.Exists(GrindSplinesPath)) return new MapInfo();
            MapInfo info = JsonUtility.FromJson<MapInfo>(File.ReadAllText(GrindSplinesPath)) ?? new MapInfo();
            if (info.map_scale <= 0f) info.map_scale = 1.15f;
            return info;
        }

        [MenuItem("Tools/BMX Streets/Harzroll Halle/Rebuild Grind Colliders (current scene)")]
        public static void CreateGrindColliders()
        {
            if (!File.Exists(GrindSplinesPath))
            {
                Debug.LogWarning($"[HarzrollMapBuilder] {GrindSplinesPath} not found, no grind colliders created.");
                return;
            }

            GameObject? old = GameObject.Find("Harzroll_GrindEdges");
            if (old != null) UnityEngine.Object.DestroyImmediate(old);

            MapInfo data = ReadMapInfo();
            var root = new GameObject("Harzroll_GrindEdges");
            int layer = LayerMask.NameToLayer(GrindLayerName);
            if (layer < 0) layer = LayerMask.NameToLayer("Grindable");
            if (layer < 0)
                Debug.LogWarning($"[HarzrollMapBuilder] Layer '{GrindLayerName}' / 'Grindable' does not exist, grind colliders stay on 'Default'.");

            int count = 0;
            int splineCompCount = 0;
            foreach (GrindSpline s in data.grind_splines)
            {
                if (s.p0.Length < 3 || s.p1.Length < 3) continue;
                Vector3 a = new Vector3(s.p0[0], s.p0[1], s.p0[2]);
                Vector3 b = new Vector3(s.p1[0], s.p1[1], s.p1[2]);
                Vector3 dir = b - a;
                float len = dir.magnitude;
                if (len < 0.05f) continue;

                float radius = s.type == "rail" ? 0.035f : 0.025f;
                var go = new GameObject("Grind_" + s.id);
                go.transform.SetParent(root.transform, false);
                go.transform.position = (a + b) * 0.5f;
                go.transform.rotation = Quaternion.FromToRotation(Vector3.up, dir / len);
                if (layer >= 0) go.layer = layer;
                TryAssignGrindTag(go, s.type);
                GameObjectUtility.SetStaticEditorFlags(go, StaticEditorFlags.BatchingStatic);

                var cap = go.AddComponent<CapsuleCollider>();
                cap.direction = 1;
                cap.radius = radius;
                cap.height = len + 2f * radius;

                if (TryAttachGrindSplineComponent(go, a, b)) splineCompCount++;
                count++;
            }
            EditorSceneManager.MarkSceneDirty(SceneManager.GetActiveScene());
            Debug.Log($"[HarzrollMapBuilder] Created {count} grind edge colliders ({splineCompCount} with Unity/Dreamteck spline components).");
        }

        private static void TryAssignGrindTag(GameObject go, string splineType)
        {
            string wanted = (splineType == "rail" || splineType == "coping" || splineType == "angle") ? "Grind_Metal" : "Grind_Concrete";
            foreach (string tag in UnityEditorInternal.InternalEditorUtility.tags)
            {
                if (string.Equals(tag, wanted, StringComparison.OrdinalIgnoreCase) || string.Equals(tag, "Grind", StringComparison.OrdinalIgnoreCase))
                {
                    go.tag = tag;
                    return;
                }
            }
        }

        private static bool TryAttachGrindSplineComponent(GameObject go, Vector3 worldA, Vector3 worldB)
        {
            Type? splineContainerType = FindType("UnityEngine.Splines.SplineContainer");
            Type? bezierKnotType = FindType("UnityEngine.Splines.BezierKnot");
            Type? float3Type = FindType("Unity.Mathematics.float3");
            if (splineContainerType != null && bezierKnotType != null && float3Type != null)
            {
                try
                {
                    Component container = go.AddComponent(splineContainerType);
                    object? spline = splineContainerType.GetProperty("Spline")?.GetValue(container);
                    if (spline != null)
                    {
                        Vector3 la = go.transform.InverseTransformPoint(worldA);
                        Vector3 lb = go.transform.InverseTransformPoint(worldB);
                        object f3a = Activator.CreateInstance(float3Type, la.x, la.y, la.z)!;
                        object f3b = Activator.CreateInstance(float3Type, lb.x, lb.y, lb.z)!;
                        object ka = Activator.CreateInstance(bezierKnotType, f3a)!;
                        object kb = Activator.CreateInstance(bezierKnotType, f3b)!;
                        MethodInfo? addKnot = spline.GetType().GetMethod("Add", new[] { bezierKnotType });
                        if (addKnot != null)
                        {
                            addKnot.Invoke(spline, new[] { ka });
                            addKnot.Invoke(spline, new[] { kb });
                            return true;
                        }
                    }
                }
                catch { }
            }
            Type? dtComputer = FindType("Dreamteck.Splines.SplineComputer");
            Type? dtPoint = FindType("Dreamteck.Splines.SplinePoint");
            if (dtComputer != null && dtPoint != null)
            {
                try
                {
                    Component comp = go.AddComponent(dtComputer);
                    Array pts = Array.CreateInstance(dtPoint, 2);
                    pts.SetValue(Activator.CreateInstance(dtPoint, worldA), 0);
                    pts.SetValue(Activator.CreateInstance(dtPoint, worldB), 1);
                    MethodInfo? setPts = dtComputer.GetMethod("SetPoints", new[] { pts.GetType(), typeof(int) })
                        ?? dtComputer.GetMethod("SetPoints", new[] { pts.GetType() });
                    if (setPts != null)
                    {
                        var args = setPts.GetParameters().Length == 2 ? new object[] { pts, 0 } : new object[] { pts };
                        setPts.Invoke(comp, args);
                        return true;
                    }
                }
                catch { }
            }
            return false;
        }

        private static bool IsHdrpProject() => Shader.Find("HDRP/Lit") != null;

        private static void ConfigureIndoorLights(MapInfo info)
        {
            // Remove default outdoor directional light so no exterior sun breaks indoor brick shadows
            foreach (Light existing in UnityEngine.Object.FindObjectsOfType<Light>())
            {
                if (existing.type == LightType.Directional)
                {
                    UnityEngine.Object.DestroyImmediate(existing.gameObject);
                }
            }

            GameObject? oldRig = GameObject.Find("Harzroll_IndoorLights");
            if (oldRig != null) UnityEngine.Object.DestroyImmediate(oldRig);

            var rig = new GameObject("Harzroll_IndoorLights");
            float s = info.map_scale;
            float lampY = 5.42f * s;
            float[] xs = { -11.5f, -6.8f, -2.1f, 2.6f, 7.3f, 11.8f };
            float[] zs = { -4.0f, 0.0f, 4.0f };

            // 18 warm-white indoor ceiling lights (center row Mixed for realtime bike/rider shadows, side rows Baked GI)
            Color warmLamp = new Color(1.0f, 0.93f, 0.83f);
            int idx = 0;
            for (int r = 0; r < zs.Length; r++)
            {
                bool isCenterRow = (r == 1);
                for (int c = 0; c < xs.Length; c++)
                {
                    // Use Mixed realtime shadows on 4 alternating center lights to stay fast & crisp in HDRP
                    bool realtimeShadow = isCenterRow && (c == 1 || c == 2 || c == 3 || c == 4);
                    CreateIndoorPointLight(
                        rig.transform,
                        $"CeilingLight_{idx:00}",
                        new Vector3(xs[c] * s, lampY, zs[r] * s),
                        warmLamp,
                        isCenterRow ? CeilingHeroLumens : CeilingFillLumens,
                        range: 17.0f * s,
                        bakeType: realtimeShadow ? LightmapBakeType.Mixed : LightmapBakeType.Baked,
                        castShadows: true
                    );
                    idx++;
                }
            }

            // 5 cool-neutral daylight fill lights along the frosted north Profilglas window wall (matches Photo 2!)
            Color coolWindow = new Color(0.88f, 0.94f, 1.0f);
            float[] wxs = { -10.5f, -5.2f, 0.0f, 5.2f, 10.5f };
            for (int i = 0; i < wxs.Length; i++)
            {
                CreateIndoorPointLight(
                    rig.transform,
                    $"NorthWindowFill_{i:00}",
                    new Vector3(wxs[i] * s, 4.35f * s, 6.45f * s),
                    coolWindow,
                    WindowDaylightLumens,
                    range: 15.0f * s,
                    bakeType: LightmapBakeType.Baked,
                    castShadows: false
                );
            }
        }

        private static void CreateIndoorPointLight(
            Transform parent,
            string name,
            Vector3 pos,
            Color color,
            float lumens,
            float range,
            LightmapBakeType bakeType,
            bool castShadows)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.position = pos;

            Light lt = go.AddComponent<Light>();
            lt.type = LightType.Point;
            lt.color = color;
            lt.range = range;
            lt.lightmapBakeType = bakeType;
            lt.shadows = castShadows ? LightShadows.Soft : LightShadows.None;
            lt.shadowStrength = 0.80f;
            lt.shadowBias = 0.03f;
            lt.shadowNormalBias = 0.35f;

            if (IsHdrpProject())
            {
                Type? hdLightType = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalLightData");
                Type? lightUnitType = FindType("UnityEngine.Rendering.HighDefinition.LightUnit");
                if (hdLightType != null)
                {
                    Component hd = go.GetComponent(hdLightType) ?? go.AddComponent(hdLightType);
                    MethodInfo? setIntensity = lightUnitType != null
                        ? hdLightType.GetMethod("SetIntensity", new[] { typeof(float), lightUnitType })
                        : null;
                    if (setIntensity != null && lightUnitType != null)
                    {
                        setIntensity.Invoke(hd, new object[] { lumens, Enum.Parse(lightUnitType, "Lumen") });
                    }
                    else
                    {
                        lt.intensity = lumens;
                    }
                    SetMember(hd, "intensity", lumens);
                    if (castShadows) SetMember(hd, "shadowResolution", 512);
                    EditorUtility.SetDirty(hd);
                }
                else
                {
                    lt.intensity = lumens;
                }
            }
            else
            {
                lt.intensity = 1.6f;
            }
        }

        private static void ConfigureLightingSettings()
        {
            var ls = new LightingSettings
            {
                name = "HarzrollIndoorLightingSettings",
                bakedGI = true,
                realtimeGI = false,
                mixedBakeMode = MixedLightingMode.IndirectOnly,
                lightmapper = LightingSettings.Lightmapper.ProgressiveGPU,
                directSampleCount = 32,
                indirectSampleCount = 256,
                environmentSampleCount = 128,
                maxBounces = 4,
                ao = true,
                aoMaxDistance = 1.6f,
                aoExponentDirect = 0.8f,
                aoExponentIndirect = 1.2f,
                lightmapResolution = 22f,
                lightmapMaxSize = 2048,
                lightmapCompression = LightmapCompression.HighQuality,
                filteringMode = LightingSettings.FilterMode.Auto,
            };

            string path = AssetRoot + "/HarzrollIndoorLightingSettings.lighting";
            Directory.CreateDirectory(AssetRoot);
            if (AssetDatabase.LoadAssetAtPath<LightingSettings>(path) != null)
                AssetDatabase.DeleteAsset(path);
            AssetDatabase.CreateAsset(ls, path);
            Lightmapping.lightingSettings = ls;
        }

        private static void CreateIndoorLightProbes(float s)
        {
            var probeGo = new GameObject("Harzroll_LightProbeGroup");
            var group = probeGo.AddComponent<LightProbeGroup>();
            var positions = new System.Collections.Generic.List<Vector3>();

            for (float x = -13.5f; x <= 13.5f; x += 3.0f)
            {
                for (float z = -6.0f; z <= 6.0f; z += 3.0f)
                {
                    positions.Add(new Vector3(x * s, 0.55f * s, z * s));
                    positions.Add(new Vector3(x * s, 2.35f * s, z * s));
                    positions.Add(new Vector3(x * s, 4.25f * s, z * s));
                }
            }
            group.probePositions = positions.ToArray();
        }

        private static void CreateIndoorReflectionProbe(float s)
        {
            var rpGo = new GameObject("Harzroll_IndoorReflectionProbe");
            rpGo.transform.position = new Vector3(0f, 2.8f * s, 0f);
            var rp = rpGo.AddComponent<ReflectionProbe>();
            rp.mode = UnityEngine.Rendering.ReflectionProbeMode.Baked;
            rp.size = new Vector3(31.0f * s, 6.2f * s, 15.5f * s);
            rp.boxProjection = true;
            rp.resolution = 256;
            rp.hdr = true;
            rp.intensity = 1.0f;
            rp.farClipPlane = 80f;
        }

        private static void SetupIndoorEnvironmentAndVolume()
        {
            if (File.Exists(IndoorEnvTexPath))
            {
                var ti = AssetImporter.GetAtPath(IndoorEnvTexPath) as TextureImporter;
                if (ti != null)
                {
                    ti.textureType = TextureImporterType.Default;
                    ti.textureShape = TextureImporterShape.TextureCube;
                    ti.generateCubemap = TextureImporterGenerateCubemap.Cylindrical;
                    ti.sRGBTexture = true;
                    ti.maxTextureSize = 1024;
                    ti.mipmapEnabled = true;
                    ti.SaveAndReimport();
                }
            }

            TryCreateHdrpIndoorVolume();
        }

        private static void TryCreateHdrpIndoorVolume()
        {
            try
            {
                Type? volumeType = FindType("UnityEngine.Rendering.Volume");
                Type? profileType = FindType("UnityEngine.Rendering.VolumeProfile");
                Type? visEnvType = FindType("UnityEngine.Rendering.HighDefinition.VisualEnvironment");
                Type? hdriSkyType = FindType("UnityEngine.Rendering.HighDefinition.HDRISky");
                Type? fogType = FindType("UnityEngine.Rendering.HighDefinition.Fog");
                Type? exposureType = FindType("UnityEngine.Rendering.HighDefinition.Exposure");

                if (volumeType == null || profileType == null || visEnvType == null || hdriSkyType == null)
                    return;

                var volGo = new GameObject("Harzroll_Indoor_HDRP_Volume");
                Component volComp = volGo.AddComponent(volumeType);
                SetMember(volComp, "isGlobal", true);
                SetMember(volComp, "priority", VolumePriority);

                string profilePath = AssetRoot + "/HarzrollIndoorProfile.asset";
                Directory.CreateDirectory(AssetRoot);
                if (AssetDatabase.LoadAssetAtPath<ScriptableObject>(profilePath) != null)
                    AssetDatabase.DeleteAsset(profilePath);

                ScriptableObject profile = ScriptableObject.CreateInstance(profileType);
                AssetDatabase.CreateAsset(profile, profilePath);

                MethodInfo? addMethod = profileType.GetMethod("Add", new[] { typeof(Type), typeof(bool) });
                if (addMethod == null) throw new MissingMethodException("VolumeProfile.Add(Type, bool)");

                object AddOverride(Type t)
                {
                    var comp = (ScriptableObject)addMethod.Invoke(profile, new object[] { t, false })!;
                    comp.hideFlags = HideFlags.HideInInspector | HideFlags.HideInHierarchy;
                    AssetDatabase.AddObjectToAsset(comp, profile);
                    return comp;
                }

                object visEnv = AddOverride(visEnvType);
                SetVolumeParam(visEnv, "skyType", 1);
                SetVolumeParam(visEnv, "skyAmbientMode", "Dynamic");

                object hdriSky = AddOverride(hdriSkyType);
                Cubemap? envCube = AssetDatabase.LoadAssetAtPath<Cubemap>(IndoorEnvTexPath);
                if (envCube != null) SetVolumeParam(hdriSky, "hdriSky", envCube);
                SetVolumeParam(hdriSky, "skyIntensityMode", "Exposure");
                SetVolumeParam(hdriSky, "exposure", IndoorAmbientEV);
                SetVolumeParam(hdriSky, "multiplier", 1.0f);

                // Disable exterior distance fog inside the 35m hall
                if (fogType != null)
                {
                    object fog = AddOverride(fogType);
                    SetVolumeParam(fog, "enabled", false);
                    SetVolumeParam(fog, "enableVolumetricFog", false);
                }

                // Indoor clamped Automatic exposure [4.0..9.5 EV] keeps the hall bright & warm without blowing out
                if (exposureType != null)
                {
                    object exp = AddOverride(exposureType);
                    SetVolumeParam(exp, "mode", "Automatic");
                    SetVolumeParam(exp, "limitMin", AutoExposureMinEV);
                    SetVolumeParam(exp, "limitMax", AutoExposureMaxEV);
                    SetVolumeParam(exp, "compensation", ExposureCompensation);
                    SetVolumeParam(exp, "fixedExposure", FixedExposureEV100);
                }

                Type? colorAdjType = FindType("UnityEngine.Rendering.HighDefinition.ColorAdjustments");
                if (colorAdjType != null)
                {
                    object ca = AddOverride(colorAdjType);
                    SetVolumeParam(ca, "postExposure", 0.0f);
                    SetVolumeParam(ca, "contrast", 0.0f);
                    SetVolumeParam(ca, "saturation", 0.0f);
                    SetVolumeParam(ca, "hueShift", 0.0f);
                    SetVolumeParam(ca, "colorFilter", Color.white);
                }
                Type? whiteBalanceType = FindType("UnityEngine.Rendering.HighDefinition.WhiteBalance");
                if (whiteBalanceType != null)
                {
                    object wb = AddOverride(whiteBalanceType);
                    SetVolumeParam(wb, "temperature", 4.0f);
                    SetVolumeParam(wb, "tint", 0.0f);
                }
                Type? vignetteType = FindType("UnityEngine.Rendering.HighDefinition.Vignette");
                if (vignetteType != null)
                {
                    object vg = AddOverride(vignetteType);
                    SetVolumeParam(vg, "intensity", 0.0f);
                }
                Type? tonemappingType = FindType("UnityEngine.Rendering.HighDefinition.Tonemapping");
                if (tonemappingType != null)
                {
                    object tm = AddOverride(tonemappingType);
                    SetVolumeParam(tm, "mode", "Neutral");
                }
                Type? indirectType = FindType("UnityEngine.Rendering.HighDefinition.IndirectLightingController");
                if (indirectType != null)
                {
                    object ic = AddOverride(indirectType);
                    SetVolumeParam(ic, "indirectDiffuseLightingMultiplier", 1.35f);
                    SetVolumeParam(ic, "reflectionLightingMultiplier", 1.0f);
                }

                SetMember(volComp, "sharedProfile", profile);
                EditorUtility.SetDirty(profile);
                EditorUtility.SetDirty(volComp);

                Type? staticSkyType = FindType("UnityEngine.Rendering.HighDefinition.StaticLightingSky");
                if (staticSkyType != null)
                {
                    Component staticSky = volGo.AddComponent(staticSkyType);
                    SetMember(staticSky, "profile", profile);
                    SetMember(staticSky, "staticLightingSkyUniqueID", 1);
                    EditorUtility.SetDirty(staticSky);
                }

                AssetDatabase.SaveAssets();
            }
            catch (Exception ex)
            {
                Debug.LogWarning($"[HarzrollMapBuilder] HDRP Indoor Volume setup skipped ({ex.Message}).");
            }
        }

        private static void SetVolumeParam(object? component, string fieldName, object value)
        {
            if (component == null) return;
            FieldInfo? fi = component.GetType().GetField(fieldName, BindingFlags.Public | BindingFlags.Instance);
            object? param = fi?.GetValue(component);
            if (param == null) return;
            param.GetType().GetProperty("overrideState")?.SetValue(param, true);
            PropertyInfo? valueProp = param.GetType().GetProperty("value");
            if (valueProp == null) return;
            if (value is string s && valueProp.PropertyType.IsEnum)
                value = Enum.Parse(valueProp.PropertyType, s);
            valueProp.SetValue(param, value);
        }

        private static void SetMember(object target, string name, object value)
        {
            Type t = target.GetType();
            FieldInfo? f = t.GetField(name, BindingFlags.Public | BindingFlags.Instance);
            if (f != null) { f.SetValue(target, value); return; }
            PropertyInfo? p = t.GetProperty(name, BindingFlags.Public | BindingFlags.Instance);
            if (p != null && p.CanWrite) { p.SetValue(target, value); return; }
        }

        private static Type? FindType(string fullName)
        {
            foreach (Assembly asm in AppDomain.CurrentDomain.GetAssemblies())
            {
                Type? t = asm.GetType(fullName);
                if (t != null) return t;
            }
            return null;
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

        private static void ApplyEmissive(Material mat, Color emissiveTint, float intensity, bool useBaseColorMapAsEmissive)
        {
            if (mat.HasProperty("_UseEmissiveIntensity")) mat.SetFloat("_UseEmissiveIntensity", 1f);
            if (mat.HasProperty("_EmissiveIntensity")) mat.SetFloat("_EmissiveIntensity", intensity);
            if (mat.HasProperty("_EmissiveColorLDR")) mat.SetColor("_EmissiveColorLDR", emissiveTint);
            if (mat.HasProperty("_EmissiveColor")) mat.SetColor("_EmissiveColor", emissiveTint * intensity);
            if (mat.HasProperty("_EmissionColor")) mat.SetColor("_EmissionColor", emissiveTint * (intensity * 0.05f));
            if (useBaseColorMapAsEmissive && mat.HasProperty("_EmissiveColorMap") && mat.HasProperty("_BaseColorMap"))
            {
                Texture? baseTex = mat.GetTexture("_BaseColorMap");
                if (baseTex != null)
                {
                    mat.SetTexture("_EmissiveColorMap", baseTex);
                    mat.SetTextureScale("_EmissiveColorMap", mat.GetTextureScale("_BaseColorMap"));
                }
            }
            mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.BakedEmissive;
            mat.EnableKeyword("_EMISSION");
            ValidateHdrpMaterial(mat);
            EditorUtility.SetDirty(mat);
        }

        private static Material CreatePbrMaterial(string name, string texPrefix, Vector2 tiling, float metallic, float smoothness, Color? fallbackColor = null)
        {
            Material mat = CreateSimpleMaterial(name, fallbackColor ?? Color.white, metallic, smoothness);

            string albedoPath = $"{TexDir}/{texPrefix}_albedo.png";
            string normalPath = $"{TexDir}/{texPrefix}_normal.png";
            string maskPath = $"{TexDir}/{texPrefix}_hdrp_maskmap.png";

            ConfigureTextureImport(albedoPath, isNormal: false, isSrgb: true);
            ConfigureTextureImport(normalPath, isNormal: true, isSrgb: false);
            ConfigureTextureImport(maskPath, isNormal: false, isSrgb: false);

            Texture2D albedo = AssetDatabase.LoadAssetAtPath<Texture2D>(albedoPath);
            Texture2D normal = AssetDatabase.LoadAssetAtPath<Texture2D>(normalPath);
            Texture2D mask = AssetDatabase.LoadAssetAtPath<Texture2D>(maskPath);

            if (albedo != null)
            {
                if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", Color.white);
                if (mat.HasProperty("_Color")) mat.SetColor("_Color", Color.white);
                if (mat.HasProperty("_BaseColorMap")) { mat.SetTexture("_BaseColorMap", albedo); mat.SetTextureScale("_BaseColorMap", tiling); }
                if (mat.HasProperty("_BaseMap")) { mat.SetTexture("_BaseMap", albedo); mat.SetTextureScale("_BaseMap", tiling); }
                if (mat.HasProperty("_MainTex")) { mat.SetTexture("_MainTex", albedo); mat.SetTextureScale("_MainTex", tiling); }
            }
            if (normal != null)
            {
                if (mat.HasProperty("_NormalMap")) { mat.SetTexture("_NormalMap", normal); mat.SetTextureScale("_NormalMap", tiling); }
                if (mat.HasProperty("_BumpMap")) { mat.SetTexture("_BumpMap", normal); mat.SetTextureScale("_BumpMap", tiling); }
                if (mat.HasProperty("_NormalScale")) mat.SetFloat("_NormalScale", 1.0f);
                mat.EnableKeyword("_NORMALMAP");
                mat.EnableKeyword("_NORMALMAP_TANGENT_SPACE");
            }
            if (mask != null && mat.HasProperty("_MaskMap"))
            {
                mat.SetTexture("_MaskMap", mask);
                mat.SetTextureScale("_MaskMap", tiling);
                mat.EnableKeyword("_MASKMAP");
            }

            ValidateHdrpMaterial(mat);
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static void ValidateHdrpMaterial(Material mat)
        {
            Type? hdMatType = FindType("UnityEditor.Rendering.HighDefinition.HDMaterial");
            MethodInfo? validate = hdMatType?.GetMethod("ValidateMaterial", BindingFlags.Public | BindingFlags.Static, null, new[] { typeof(Material) }, null);
            validate?.Invoke(null, new object[] { mat });
        }

        private static void ConfigureTextureImport(string assetPath, bool isNormal, bool isSrgb)
        {
            var ti = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (ti == null) return;
            ti.textureType = isNormal ? TextureImporterType.NormalMap : TextureImporterType.Default;
            ti.sRGBTexture = isSrgb;
            ti.mipmapEnabled = true;
            ti.filterMode = FilterMode.Trilinear;
            ti.anisoLevel = 16;
            ti.maxTextureSize = 2048;
            ti.textureCompression = TextureImporterCompression.CompressedHQ;
            ti.SaveAndReimport();
        }

        private static void PlaceLuuke42GraffitiDecal(Vector3 pos, Quaternion rot, float width, float height, float alpha)
        {
            string texPath = $"{TexDir}/luuke42_graffiti.png";
            if (!File.Exists(texPath)) return;
            var ti = AssetImporter.GetAtPath(texPath) as TextureImporter;
            if (ti != null)
            {
                ti.textureType = TextureImporterType.Default;
                ti.sRGBTexture = true;
                ti.alphaIsTransparency = true;
                ti.mipmapEnabled = true;
                ti.filterMode = FilterMode.Trilinear;
                ti.anisoLevel = 16;
                ti.wrapMode = TextureWrapMode.Clamp;
                ti.SaveAndReimport();
            }
            Texture2D tex = AssetDatabase.LoadAssetAtPath<Texture2D>(texPath);
            if (tex == null) return;

            Material mat = CreateSimpleMaterial("Mat_Luuke42_GraffitiDecal", new Color(1f, 1f, 1f, alpha), 0.0f, 0.14f);
            if (mat.HasProperty("_BaseColorMap")) mat.SetTexture("_BaseColorMap", tex);
            if (mat.HasProperty("_BaseMap")) mat.SetTexture("_BaseMap", tex);
            if (mat.HasProperty("_MainTex")) mat.SetTexture("_MainTex", tex);
            if (mat.HasProperty("_SurfaceType")) mat.SetFloat("_SurfaceType", 1f);
            if (mat.HasProperty("_BlendMode")) mat.SetFloat("_BlendMode", 0f);
            if (mat.HasProperty("_SrcBlend")) mat.SetFloat("_SrcBlend", (float)UnityEngine.Rendering.BlendMode.SrcAlpha);
            if (mat.HasProperty("_DstBlend")) mat.SetFloat("_DstBlend", (float)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
            if (mat.HasProperty("_ZWrite")) mat.SetFloat("_ZWrite", 0f);
            if (mat.HasProperty("_TransparentZWrite")) mat.SetFloat("_TransparentZWrite", 0f);
            mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            mat.renderQueue = 3000;
            ValidateHdrpMaterial(mat);
            EditorUtility.SetDirty(mat);

            GameObject quad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            quad.name = "Luuke42_GraffitiDecal";
            UnityEngine.Object.DestroyImmediate(quad.GetComponent<Collider>());
            quad.transform.position = pos;
            quad.transform.rotation = rot;
            quad.transform.localScale = new Vector3(width, height, 1f);
            var mr = quad.GetComponent<MeshRenderer>();
            mr.sharedMaterial = mat;
            mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
        }
    }
}
