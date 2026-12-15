using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.SceneManagement;

public static class MyWorldBuild {
    const string ScenePath = "Assets/Scenes/MyWorld.unity";

    public static void Prepare() {
        Directory.CreateDirectory("Assets/Scenes");
        Directory.CreateDirectory("Assets/Settings");
        var urp = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>("Assets/Settings/MyWorldURP.asset");
        if (!urp) {
            var renderer = ScriptableObject.CreateInstance<UniversalRendererData>();
            AssetDatabase.CreateAsset(renderer, "Assets/Settings/MyWorldRenderer.asset");
            urp = UniversalRenderPipelineAsset.Create(renderer);
            urp.msaaSampleCount = 4;
            urp.shadowDistance = 115;
            urp.shadowCascadeCount = 3;
            urp.supportsHDR = true;
            AssetDatabase.CreateAsset(urp, "Assets/Settings/MyWorldURP.asset");
        }
        GraphicsSettings.defaultRenderPipeline = urp;
        QualitySettings.renderPipeline = urp;
        PlayerSettings.colorSpace = ColorSpace.Linear;
        Directory.CreateDirectory("Assets/Resources/MyWorld");
        if (!AssetDatabase.LoadAssetAtPath<Material>("Assets/Resources/MyWorld/RuntimeLit.mat")) {
            var lit = Shader.Find("Universal Render Pipeline/Lit");
            if (!lit) throw new System.Exception("URP Lit shader missing");
            var material = new Material(lit);
            AssetDatabase.CreateAsset(material, "Assets/Resources/MyWorld/RuntimeLit.mat");
        }
        PlayerSettings.companyName = "MyWorld";
        PlayerSettings.productName = "MyWorld";
        PlayerSettings.defaultScreenWidth = 1440;
        PlayerSettings.defaultScreenHeight = 900;
        PlayerSettings.fullScreenMode = FullScreenMode.Windowed;

        var scene = AssetDatabase.LoadAssetAtPath<SceneAsset>(ScenePath)
            ? EditorSceneManager.OpenScene(ScenePath)
            : EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        var root = GameObject.Find("MyWorld");
        if (!root) root = new GameObject("MyWorld");
        var entry = typeof(MyWorldBuild).Assembly.GetType("MyWorld.MyWorldEntry");
        if (entry == null) foreach (var a in System.AppDomain.CurrentDomain.GetAssemblies()) {
            entry = a.GetType("MyWorld.MyWorldEntry"); if (entry != null) break;
        }
        if (entry != null && !root.GetComponent(entry)) root.AddComponent(entry);

        var sun = GameObject.Find("Afternoon Sun");
        if (!sun) {
            sun = new GameObject("Afternoon Sun");
            var light = sun.AddComponent<Light>();
            light.type = LightType.Directional;
            light.color = new Color(1f, 0.94f, 0.84f);
            light.intensity = 1.15f;
            light.shadows = LightShadows.Soft;
            sun.transform.rotation = Quaternion.Euler(38f, -48f, 0f);
        }
        var sky = AssetDatabase.LoadAssetAtPath<Material>("Assets/Settings/IslandSky.asset");
        if (!sky) {
            var s = Shader.Find("MyWorld/Island Sky");
            if (s) {
                sky = new Material(s);
                AssetDatabase.CreateAsset(sky, "Assets/Settings/IslandSky.asset");
            }
        }
        RenderSettings.skybox = sky;
        RenderSettings.sun = sun.GetComponent<Light>();
        RenderSettings.ambientMode = AmbientMode.Trilight;
        RenderSettings.ambientSkyColor = new Color(.61f,.72f,.81f);
        RenderSettings.ambientEquatorColor = new Color(.48f,.51f,.54f);
        RenderSettings.ambientGroundColor = new Color(.20f,.22f,.17f);
        RenderSettings.fog = true;
        RenderSettings.fogMode = FogMode.ExponentialSquared;
        RenderSettings.fogColor = new Color(.64f,.74f,.79f);
        RenderSettings.fogDensity = .00043f;
        EditorSceneManager.MarkSceneDirty(scene);
        EditorSceneManager.SaveScene(scene, ScenePath);
        EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(ScenePath, true) };
        AssetDatabase.SaveAssets();
        Debug.Log("MYWORLD PREPARE PASS");
    }

    public static void Build() {
        Prepare();
        var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions {
            scenes = new[] { ScenePath },
            target = BuildTarget.StandaloneOSX,
            locationPathName = "Build/MyWorld.app",
            options = BuildOptions.None,
        });
        if (report.summary.result != UnityEditor.Build.Reporting.BuildResult.Succeeded)
            throw new System.Exception("MYWORLD BUILD FAILED " + report.summary.result);
        Debug.Log("MYWORLD BUILD PASS " + report.summary.totalSize);
    }
}
