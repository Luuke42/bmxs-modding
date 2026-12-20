using System.Reflection;
using System.Runtime.Versioning;
using MelonLoader;
using Luuke42.FootjamMod;

[assembly: AssemblyTitle("LuukeFootjamMod")]
[assembly: AssemblyDescription("Standalone Left/Right Footjam with live foot IK and front-tire jam braking/endo physics for BMX Streets.")]
[assembly: AssemblyCompany("Luuke42")]
[assembly: AssemblyProduct("LuukeFootjamMod")]
[assembly: AssemblyVersion("1.0.0.0")]
[assembly: AssemblyFileVersion("1.0.0.0")]
[assembly: TargetFramework(".NETCoreApp,Version=v6.0", FrameworkDisplayName = ".NET 6.0")]
[assembly: MelonInfo(typeof(FootjamMod), "LuukeFootjamMod", "1.0.0", "Luuke42")]
[assembly: MelonGame("Mash Games", "BMX Streets")]

namespace Luuke42.FootjamMod
{
    public sealed class FootjamMod : MelonMod
    {
        private FootjamConfig _config;
        private FootjamController _controller;

        public override void OnInitializeMelon()
        {
            _config = new FootjamConfig();
            _controller = new FootjamController(_config, LoggerInstance);

            int bound = FootjamPatches.Apply(HarmonyInstance, _controller, LoggerInstance);
            LoggerInstance.Msg(
                $"LuukeFootjamMod v1.0.0 ready (Enabled={_config.IsEnabled}, ButtonMode={_config.GetButtonMode()}, Patches={bound}/5).");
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
