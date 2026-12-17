#nullable enable
using System;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace Luuke42.BatchExport.Editor
{
    public static class AllMapsBatchExport
    {
        public static void BuildAllSixMaps()
        {
            Debug.Log("[AllMapsBatchExport] === Starting Batch Build for All 6 Maps (Linear HDRP) ===");
            EnsureLinearAndHdrp();

            Shader? hdrpLit = Shader.Find("HDRP/Lit");
            if (hdrpLit == null) throw new InvalidOperationException("HDRP/Lit shader not found!");

            // 5 Outdoor Skateparks (Linear HDRP PhysicallyBasedSky + 100k Lux Realtime Sun)
            BuildOutdoorMap(
                "BockenemSkatepark",
                () => Luuke42.BockenemSkatepark.Editor.BockenemMapBuilder.SetupBockenemScene(),
                "Assets/BockenemSkatepark/SkateparkBockenem.unity",
                "Assets/BockenemSkatepark/output/Skatepark Bockenem.png",
                "Exports/BockenemSkatepark",
                "skatepark bockenem",
                new Vector3(0.76f, -0.50f, 0.42f).normalized
            );

            BuildOutdoorMap(
                "SilberhoeheSkatepark",
                () => Luuke42.SilberhoeheSkatepark.Editor.SilberhoeheMapBuilder.SetupSilberhoeheScene(),
                "Assets/SilberhoeheSkatepark/SkateparkSilberhoehe.unity",
                "Assets/SilberhoeheSkatepark/output/Skatepark Silberhoehe.png",
                "Exports/SilberhoeheSkatepark",
                "skatepark silberhoehe",
                new Vector3(0.65f, -0.55f, 0.52f).normalized
            );

            BuildOutdoorMap(
                "OchtersumSkatepark",
                () => Luuke42.OchtersumSkatepark.Editor.OchtersumMapBuilder.SetupOchtersumScene(),
                "Assets/OchtersumSkatepark/SkateparkOchtersum.unity",
                "Assets/OchtersumSkatepark/output/Skatepark Ochtersum.png",
                "Exports/OchtersumSkatepark",
                "skatepark ochtersum",
                new Vector3(0.62f, -0.56f, 0.55f).normalized
            );

            BuildOutdoorMap(
                "TroyesBowl2014",
                () => Luuke42.TroyesBowl2014.Editor.TroyesBowl2014Builder.SetupTroyesBowlScene(),
                "Assets/TroyesBowl2014/TroyesBowl2014.unity",
                "Assets/TroyesBowl2014/output/Troyes Bowl 2014.png",
                "Exports/TroyesBowl2014",
                "troyes bowl 2014",
                new Vector3(0.60f, -0.58f, 0.55f).normalized
            );

            BuildOutdoorMap(
                "GardenMiniramp",
                () => Luuke42.GardenMiniramp.Editor.GardenMinirampBuilder.SetupGardenMinirampScene(),
                "Assets/GardenMiniramp/GardenMiniramp.unity",
                "Assets/GardenMiniramp/output/Garden Miniramp.png",
                "Exports/GardenMiniramp",
                "garden miniramp",
                new Vector3(0.62f, -0.56f, 0.55f).normalized
            );

            // 1 Indoor BMX Hall (Harzroll BMX Halle - keeps indoor ceiling lights & frosted daylight window!)
            BuildIndoorHarzrollMap();

            Debug.Log("[AllMapsBatchExport] === All 6 Maps Built Successfully! ===");
        }

        private static void BuildOutdoorMap(
            string label,
            Action setupAction,
            string scenePath,
            string thumbnailSrcPath,
            string exportDir,
            string bundleBaseName,
            Vector3 sunForward)
        {
            Debug.Log($"[AllMapsBatchExport] --- Building Outdoor Map: {label} ---");
            setupAction();

            Scene scene = SceneManager.GetActiveScene();
            if (!scene.IsValid()) throw new InvalidOperationException($"Scene invalid for {label}.");

            StripSceneCamerasAndAudioListeners();
            Lightmapping.ClearLightingDataAsset();
            Lightmapping.Clear();

            foreach (ReflectionProbe rp in UnityEngine.Object.FindObjectsOfType<ReflectionProbe>(true))
            {
                UnityEngine.Object.DestroyImmediate(rp.gameObject);
            }

            string profilePath = Path.Combine(Path.GetDirectoryName(scenePath)!, label + "_HDRP_DaylightProfile.asset").Replace('\\', '/');
            ApplyPhotorealisticDaylightLighting(label, sunForward, profilePath);

            if (label == "GardenMiniramp")
            {
                RenderPreviewScreenshot("diag_garden_miniramp.png", new Vector3(-8f, 3.2f, -7f), new Vector3(0f, 1.3f, 0f));
            }

            SaveAndExportBundle(label, scene, scenePath, thumbnailSrcPath, exportDir, bundleBaseName);
        }

        private static void BuildIndoorHarzrollMap()
        {
            const string label = "HarzrollBMXHalle";
            const string scenePath = "Assets/HarzrollBMXHalle/HarzrollBMXHalle.unity";
            const string thumbPath = "Assets/HarzrollBMXHalle/output/Harzroll BMX Halle.png";
            const string exportDir = "Exports/HarzrollBMXHalle";
            const string bundleBaseName = "harzroll bmx halle";

            Debug.Log($"[AllMapsBatchExport] --- Building Indoor Map: {label} ---");
            Luuke42.HarzrollBMXHalle.Editor.HarzrollMapBuilder.SetupHarzrollScene();

            Scene scene = SceneManager.GetActiveScene();
            if (!scene.IsValid()) throw new InvalidOperationException($"Scene invalid for {label}.");

            StripSceneCamerasAndAudioListeners();
            Lightmapping.ClearLightingDataAsset();
            Lightmapping.Clear();

            foreach (ReflectionProbe rp in UnityEngine.Object.FindObjectsOfType<ReflectionProbe>(true))
            {
                UnityEngine.Object.DestroyImmediate(rp.gameObject);
            }

            // Convert all indoor ceiling/window point lights to Realtime so they illuminate immediately without lightmap bake
            int lightCount = 0;
            foreach (Light l in UnityEngine.Object.FindObjectsOfType<Light>(true))
            {
                if (l.type == LightType.Directional)
                {
                    // Keep directional light disabled inside enclosed hall
                    l.enabled = false;
                    l.gameObject.SetActive(false);
                    continue;
                }
                l.lightmapBakeType = LightmapBakeType.Realtime;
                lightCount++;
                EditorUtility.SetDirty(l);
            }
            Debug.Log($"[AllMapsBatchExport] [{label}] Switched {lightCount} indoor ceiling/window lights to Realtime.");

            // Tune Harzroll Indoor Volume for Linear HDRP (bright, clean indoor daylight+lamp balance)
            Type? volumeType = FindType("UnityEngine.Rendering.Volume");
            Type? exposureType = FindType("UnityEngine.Rendering.HighDefinition.Exposure");
            Type? tonemapType = FindType("UnityEngine.Rendering.HighDefinition.Tonemapping");
            Type? aoType = FindType("UnityEngine.Rendering.HighDefinition.ScreenSpaceAmbientOcclusion");
            Type? indType = FindType("UnityEngine.Rendering.HighDefinition.IndirectLightingController");
            if (volumeType != null)
            {
                foreach (UnityEngine.Object vObj in UnityEngine.Object.FindObjectsOfType(volumeType, true))
                {
                    var comp = (Component)vObj;
                    var profile = volumeType.GetField("sharedProfile")?.GetValue(comp) as ScriptableObject;
                    if (profile == null) continue;
                    Type profType = profile.GetType();
                    MethodInfo? tryGet = profType.GetMethod("TryGet", new[] { typeof(Type), typeof(UnityEngine.Rendering.VolumeComponent).MakeByRefType() });
                    MethodInfo? addMethod = profType.GetMethod("Add", new[] { typeof(Type), typeof(bool) });

                    object? GetOrAdd(Type? t)
                    {
                        if (t == null || addMethod == null) return null;
                        var componentsField = profType.GetField("components");
                        var list = componentsField?.GetValue(profile) as System.Collections.IList;
                        if (list != null)
                        {
                            foreach (var item in list)
                            {
                                if (item != null && item.GetType() == t) return item;
                            }
                        }
                        var created = (ScriptableObject)addMethod.Invoke(profile, new object[] { t, false })!;
                        created.hideFlags = HideFlags.HideInInspector | HideFlags.HideInHierarchy;
                        AssetDatabase.AddObjectToAsset(created, profile);
                        return created;
                    }

                    object? exp = GetOrAdd(exposureType);
                    if (exp != null)
                    {
                        SetVolumeParam(exp, "mode", "Fixed");
                        SetVolumeParam(exp, "fixedExposure", 7.4f);
                        SetVolumeParam(exp, "compensation", 0.0f);
                    }
                    object? tm = GetOrAdd(tonemapType);
                    if (tm != null) SetVolumeParam(tm, "mode", "ACES");
                    object? ao = GetOrAdd(aoType);
                    if (ao != null)
                    {
                        SetVolumeParam(ao, "intensity", 0.45f);
                        SetVolumeParam(ao, "radius", 1.4f);
                    }
                    object? ic = GetOrAdd(indType);
                    if (ic != null)
                    {
                        SetVolumeParam(ic, "indirectDiffuseLightingMultiplier", 1.5f);
                        SetVolumeParam(ic, "reflectionLightingMultiplier", 1.0f);
                    }
                    EditorUtility.SetDirty(profile);
                }
            }

            RenderPreviewScreenshot("diag_harzroll_indoor.png", new Vector3(-11f, 3.2f, -4.5f), new Vector3(4f, 1.5f, 1f));
            SaveAndExportBundle(label, scene, scenePath, thumbPath, exportDir, bundleBaseName);
        }

        private static void StripSceneCamerasAndAudioListeners()
        {
            foreach (Camera cam in UnityEngine.Object.FindObjectsOfType<Camera>(true))
            {
                UnityEngine.Object.DestroyImmediate(cam.gameObject);
            }
            foreach (AudioListener al in UnityEngine.Object.FindObjectsOfType<AudioListener>(true))
            {
                UnityEngine.Object.DestroyImmediate(al);
            }
        }

        private static void SaveAndExportBundle(
            string label,
            Scene scene,
            string scenePath,
            string thumbnailSrcPath,
            string exportDir,
            string bundleBaseName)
        {
            EditorSceneManager.SaveScene(scene, scenePath);
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();

            if (Directory.Exists(exportDir)) Directory.Delete(exportDir, true);
            Directory.CreateDirectory(exportDir);

            var builds = new[]
            {
                new AssetBundleBuild
                {
                    assetBundleName = bundleBaseName,
                    assetNames = new[] { scenePath }
                }
            };

            AssetBundleManifest manifest = BuildPipeline.BuildAssetBundles(
                exportDir,
                builds,
                BuildAssetBundleOptions.ChunkBasedCompression,
                BuildTarget.StandaloneWindows64
            );

            if (manifest == null) throw new InvalidOperationException($"BuildAssetBundles returned null for {label}!");

            string builtBundle = Path.Combine(exportDir, bundleBaseName);
            string targetBundle = Path.Combine(exportDir, bundleBaseName + ".bundle");
            if (File.Exists(targetBundle)) File.Delete(targetBundle);
            File.Move(builtBundle, targetBundle);

            string targetThumb = Path.Combine(exportDir, bundleBaseName + ".png");
            if (File.Exists(thumbnailSrcPath)) File.Copy(thumbnailSrcPath, targetThumb, true);

            string rootBundle = Path.Combine(exportDir, Path.GetFileName(exportDir));
            if (File.Exists(rootBundle)) File.Delete(rootBundle);
            if (File.Exists(rootBundle + ".manifest")) File.Delete(rootBundle + ".manifest");

            Debug.Log($"[AllMapsBatchExport] [{label}] Export Complete: {Path.GetFullPath(targetBundle)} ({new FileInfo(targetBundle).Length} bytes)");
        }

        private static void ApplyPhotorealisticDaylightLighting(string label, Vector3 sunForward, string profilePath)
        {
            Light? sun = null;
            foreach (Light l in UnityEngine.Object.FindObjectsOfType<Light>(true))
            {
                if (l.type == LightType.Directional) { sun = l; break; }
            }
            if (sun == null)
            {
                sun = new GameObject("Directional Light").AddComponent<Light>();
                sun.type = LightType.Directional;
            }
            sun.lightmapBakeType = LightmapBakeType.Realtime;
            sun.transform.rotation = Quaternion.LookRotation(sunForward.normalized, Vector3.up);
            sun.color = Color.white;
            sun.useColorTemperature = true;
            sun.colorTemperature = 6100f;
            sun.shadows = LightShadows.Soft;
            sun.intensity = 100000f;

            Type? hdLightType = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalLightData");
            if (hdLightType != null)
            {
                Component hdLight = sun.GetComponent(hdLightType) ?? sun.gameObject.AddComponent(hdLightType);
                Type? lightUnitType = FindType("UnityEngine.Rendering.HighDefinition.LightUnit");
                MethodInfo? setIntensityWithUnit = lightUnitType != null
                    ? hdLightType.GetMethod("SetIntensity", new[] { typeof(float), lightUnitType })
                    : null;
                if (setIntensityWithUnit != null && lightUnitType != null)
                {
                    object luxEnum = Enum.Parse(lightUnitType, "Lux");
                    setIntensityWithUnit.Invoke(hdLight, new object[] { 100000f, luxEnum });
                }
                SetMember(hdLight, "interactsWithSky", true);
                EditorUtility.SetDirty(hdLight);
            }
            EditorUtility.SetDirty(sun);

            Type? volumeType = FindType("UnityEngine.Rendering.Volume");
            if (volumeType != null)
            {
                foreach (UnityEngine.Object oldV in UnityEngine.Object.FindObjectsOfType(volumeType, true))
                {
                    UnityEngine.Object.DestroyImmediate(((Component)oldV).gameObject);
                }
            }

            Type? profileType = FindType("UnityEngine.Rendering.VolumeProfile");
            Type? visEnvType = FindType("UnityEngine.Rendering.HighDefinition.VisualEnvironment");
            Type? pbsSkyType = FindType("UnityEngine.Rendering.HighDefinition.PhysicallyBasedSky");
            Type? fogType = FindType("UnityEngine.Rendering.HighDefinition.Fog");
            Type? exposureType = FindType("UnityEngine.Rendering.HighDefinition.Exposure");
            Type? tonemapType = FindType("UnityEngine.Rendering.HighDefinition.Tonemapping");
            Type? colorAdjType = FindType("UnityEngine.Rendering.HighDefinition.ColorAdjustments");
            Type? wbType = FindType("UnityEngine.Rendering.HighDefinition.WhiteBalance");
            Type? vigType = FindType("UnityEngine.Rendering.HighDefinition.Vignette");
            Type? smhType = FindType("UnityEngine.Rendering.HighDefinition.ShadowsMidtonesHighlights");
            Type? aoType = FindType("UnityEngine.Rendering.HighDefinition.ScreenSpaceAmbientOcclusion");
            Type? indType = FindType("UnityEngine.Rendering.HighDefinition.IndirectLightingController");

            var volGo = new GameObject(label + "_HDRP_GlobalVolume");
            Component volComp = volGo.AddComponent(volumeType!);
            SetMember(volComp, "isGlobal", true);
            SetMember(volComp, "priority", 10000f);
            SetMember(volComp, "weight", 1.0f);

            AssetDatabase.DeleteAsset(profilePath);
            ScriptableObject profile = ScriptableObject.CreateInstance(profileType!);
            AssetDatabase.CreateAsset(profile, profilePath);

            MethodInfo addMethod = profileType!.GetMethod("Add", new[] { typeof(Type), typeof(bool) })!;
            object AddClean(Type t)
            {
                var comp = (ScriptableObject)addMethod.Invoke(profile, new object[] { t, false })!;
                comp.hideFlags = HideFlags.HideInInspector | HideFlags.HideInHierarchy;
                AssetDatabase.AddObjectToAsset(comp, profile);
                return comp;
            }

            object visEnv = AddClean(visEnvType!);
            SetVolumeParam(visEnv, "skyType", 4);
            SetVolumeParam(visEnv, "skyAmbientMode", 1);

            object pbs = AddClean(pbsSkyType!);
            SetVolumeParam(pbs, "groundTint", new Color(0.24f, 0.28f, 0.21f, 1.0f));
            SetVolumeParam(pbs, "exposure", 0.4f);

            object fog = AddClean(fogType!);
            SetVolumeParam(fog, "enabled", false);

            object exp = AddClean(exposureType!);
            SetVolumeParam(exp, "mode", "Fixed");
            SetVolumeParam(exp, "fixedExposure", 12.85f);
            SetVolumeParam(exp, "compensation", 0.0f);

            object tm = AddClean(tonemapType!);
            SetVolumeParam(tm, "mode", "ACES");

            object ca = AddClean(colorAdjType!);
            SetVolumeParam(ca, "postExposure", 0.0f);
            SetVolumeParam(ca, "contrast", 5.0f);
            SetVolumeParam(ca, "saturation", -4.0f);
            SetVolumeParam(ca, "hueShift", 0.0f);
            SetVolumeParam(ca, "colorFilter", Color.white);

            object wb = AddClean(wbType!);
            SetVolumeParam(wb, "temperature", 0.0f);
            SetVolumeParam(wb, "tint", 0.0f);

            object vg = AddClean(vigType!);
            SetVolumeParam(vg, "intensity", 0.0f);

            if (smhType != null)
            {
                object smh = AddClean(smhType);
                SetVolumeParam(smh, "shadows", new Vector4(0.97f, 0.99f, 1.03f, 0.16f));
                SetVolumeParam(smh, "midtones", new Vector4(1f, 1f, 1f, 0f));
                SetVolumeParam(smh, "highlights", new Vector4(1f, 1f, 1f, 0f));
            }

            if (aoType != null)
            {
                object ao = AddClean(aoType);
                SetVolumeParam(ao, "intensity", 0.45f);
                SetVolumeParam(ao, "radius", 1.6f);
            }

            if (indType != null)
            {
                object ic = AddClean(indType);
                SetVolumeParam(ic, "indirectDiffuseLightingMultiplier", 1.85f);
                SetVolumeParam(ic, "reflectionLightingMultiplier", 1.0f);
            }

            SetMember(volComp, "sharedProfile", profile);
            EditorUtility.SetDirty(profile);
            EditorUtility.SetDirty(volComp);
            AssetDatabase.SaveAssets();
        }

        private static void RenderPreviewScreenshot(string filename, Vector3 pos, Vector3 lookAt)
        {
            var camGo = new GameObject("TempPreviewCam");
            camGo.transform.position = pos;
            camGo.transform.LookAt(lookAt);
            var cam = camGo.AddComponent<Camera>();
            cam.fieldOfView = 55f;
            cam.farClipPlane = 500f;
            Type? hdCamType = FindType("UnityEngine.Rendering.HighDefinition.HDAdditionalCameraData");
            if (hdCamType != null) camGo.AddComponent(hdCamType);

            var rt = new RenderTexture(1280, 720, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            cam.targetTexture = rt;
            cam.Render();
            cam.Render();
            RenderTexture.active = rt;
            var outTex = new Texture2D(1280, 720, TextureFormat.RGB24, false);
            outTex.ReadPixels(new Rect(0, 0, 1280, 720), 0, 0);
            outTex.Apply();
            File.WriteAllBytes(filename, outTex.EncodeToPNG());
            RenderTexture.active = null;
            cam.targetTexture = null;
            UnityEngine.Object.DestroyImmediate(rt);
            UnityEngine.Object.DestroyImmediate(outTex);
            UnityEngine.Object.DestroyImmediate(camGo);
        }

        private static void EnsureLinearAndHdrp()
        {
            if (PlayerSettings.colorSpace != ColorSpace.Linear)
            {
                PlayerSettings.colorSpace = ColorSpace.Linear;
                AssetDatabase.SaveAssets();
            }

            Type? hdrpAssetType = FindType("UnityEngine.Rendering.HighDefinition.HDRenderPipelineAsset");
            if (hdrpAssetType == null) return;

            string assetPath = "Assets/BockenemSkatepark/Bockenem_HDRPAsset.asset";
            RenderPipelineAsset? rpAsset = AssetDatabase.LoadAssetAtPath<RenderPipelineAsset>(assetPath);
            if (rpAsset == null)
            {
                rpAsset = (RenderPipelineAsset)ScriptableObject.CreateInstance(hdrpAssetType);
                Directory.CreateDirectory("Assets/BockenemSkatepark");
                AssetDatabase.CreateAsset(rpAsset, assetPath);
                AssetDatabase.SaveAssets();
            }

            GraphicsSettings.defaultRenderPipeline = rpAsset;
            QualitySettings.renderPipeline = rpAsset;
            AssetDatabase.SaveAssets();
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
    }
}
