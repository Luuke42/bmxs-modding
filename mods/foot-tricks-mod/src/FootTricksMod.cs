using System.Reflection;
using System.Runtime.Versioning;
using MelonLoader;
using LuukeFootTricksMod;

[assembly: AssemblyTitle("LuukeFootTricksMod")]
[assembly: AssemblyDescription("Foot Tricks Mod for BMX Streets: Left & Right Frontjam, Cancan Jam, Footplant Takeoff, and Classic Footjam with live foot IK and realistic physics.")]
[assembly: AssemblyCompany("Luuke42")]
[assembly: AssemblyProduct("Foot Tricks Mod")]
[assembly: AssemblyVersion("2.0.0.0")]
[assembly: AssemblyFileVersion("2.0.0.0")]
[assembly: TargetFramework(".NETCoreApp,Version=v6.0", FrameworkDisplayName = ".NET 6.0")]
[assembly: MelonInfo(typeof(FootTricksMod), "Foot Tricks Mod", "2.0.0", "Luuke42")]
[assembly: MelonGame("Mash Games", "BMX Streets")]

namespace LuukeFootTricksMod
{
    public sealed class FootTricksMod : MelonMod
    {
        private FootTricksConfig _config;
        private FootTricksController _controller;

        public override void OnInitializeMelon()
        {
            _config = new FootTricksConfig();
            _controller = new FootTricksController(_config, LoggerInstance);

            int bound = FootTricksPatches.Apply(HarmonyInstance, _controller, LoggerInstance);
            LoggerInstance.Msg(
                $"LuukeFootTricksMod (Foot Tricks Mod) v2.0.0 ready (Enabled={_config.IsEnabled}, Patches={bound}/{FootTricksPatches.TotalPatchCount}, ZeroHUD=true).");
        }

        public override void OnUpdate()
        {
            _controller?.TickUpdate();
        }

        public override void OnFixedUpdate()
        {
            _controller?.TickFixedUpdate();
        }

        public override void OnSceneWasUnloaded(int buildIndex, string sceneName)
        {
            _controller?.ResetState();
        }

        public override void OnDeinitializeMelon()
        {
            _controller?.ResetState();
        }
    }
}
