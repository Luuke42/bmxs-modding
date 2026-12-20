using System;
using System.Reflection;
using HarmonyLib;
using Il2CppMashBox.BMX_Physics_Development;
using Il2CppMashBox.BMX_Physics_Development.NewShit;
using Il2CppMashBox.Core.Runtime.InverseKinematics;
using Il2CppMashBox.Core.Runtime.Physics.Vehicle;
using Il2CppMashBoxBridge.Common.Interfaces;
using Il2CppMashBoxBridge.Common.Sys;
using MelonLoader;

namespace Luuke42.FootjamMod
{
    internal static class FootjamPatches
    {
        private static FootjamController _controller;

        public static int Apply(HarmonyLib.Harmony harmony, FootjamController controller, MelonLogger.Instance log)
        {
            _controller = controller;
            int bound = 0;

            VerifyCoreSymbols(log);

            if (TryPatch(
                harmony,
                typeof(UnityIKLimb),
                nameof(UnityIKLimb.UpdateIK),
                new[] { typeof(bool) },
                prefix: null,
                postfix: GetPatchMethod(nameof(UnityIKLimb_UpdateIK_Postfix)),
                log))
            {
                bound++;
            }

            if (TryPatch(
                harmony,
                typeof(VehicleAnimationInputHandler),
                nameof(VehicleAnimationInputHandler.FootJamWhip),
                Type.EmptyTypes,
                prefix: null,
                postfix: GetPatchMethod(nameof(VehicleAnimationInputHandler_FootJamWhip_Postfix)),
                log))
            {
                bound++;
            }

            if (TryPatch(
                harmony,
                typeof(VehicleAnimationInputHandler),
                nameof(VehicleAnimationInputHandler.FaceButtonCombo),
                new[] { typeof(FaceButtonComboID) },
                prefix: null,
                postfix: GetPatchMethod(nameof(VehicleAnimationInputHandler_FaceButtonCombo_Postfix)),
                log))
            {
                bound++;
            }

            if (TryPatch(
                harmony,
                typeof(VehicleController),
                nameof(VehicleController.Accelerate),
                new[] { typeof(float) },
                prefix: GetPatchMethod(nameof(VehicleController_Accelerate_Prefix)),
                postfix: null,
                log))
            {
                bound++;
            }

            if (TryPatch(
                harmony,
                typeof(VehicleController),
                nameof(VehicleController.SetFingerBrakeInputs),
                new[] { typeof(float), typeof(float) },
                prefix: GetPatchMethod(nameof(VehicleController_SetFingerBrakeInputs_Prefix)),
                postfix: null,
                log))
            {
                bound++;
            }

            log.Msg($"Harmony patches bound: {bound}/5");
            return bound;
        }

        private static void VerifyCoreSymbols(MelonLogger.Instance log)
        {
            int verified = 0;
            const int total = 7;

            if (typeof(VehicleController).GetProperty(nameof(VehicleController.LocalDriverVehicle), BindingFlags.Public | BindingFlags.Static) != null)
                verified++;
            if (typeof(WheelPhysics).GetMethod(nameof(WheelPhysics.LockUp), BindingFlags.Public | BindingFlags.Instance) != null)
                verified++;
            if (typeof(WheelPhysics).GetMethod(nameof(WheelPhysics.AddBrakeForceRealistic), BindingFlags.Public | BindingFlags.Instance) != null)
                verified++;
            if (typeof(UnityIKLimb).GetProperty(nameof(UnityIKLimb._goalPosition), BindingFlags.Public | BindingFlags.Instance) != null)
                verified++;
            if (typeof(VehicleAnimationInputHandler).GetProperty(nameof(VehicleAnimationInputHandler._timeAtFootJamTrigger), BindingFlags.Public | BindingFlags.Instance) != null)
                verified++;
            if (typeof(PlayerInputBehaviour).GetProperty(nameof(PlayerInputBehaviour.FrontBrakeInput), BindingFlags.Public | BindingFlags.Instance) != null)
                verified++;
            if (typeof(GameLoopService).GetProperty(nameof(GameLoopService.State), BindingFlags.Public | BindingFlags.Static) != null)
                verified++;

            log.Msg($"Verified live IL2CPP symbols: {verified}/{total}");
        }

        private static MethodInfo GetPatchMethod(string methodName)
        {
            return typeof(FootjamPatches).GetMethod(methodName, BindingFlags.NonPublic | BindingFlags.Static);
        }

        private static bool TryPatch(
            HarmonyLib.Harmony harmony,
            Type targetType,
            string methodName,
            Type[] paramTypes,
            MethodInfo prefix,
            MethodInfo postfix,
            MelonLogger.Instance log)
        {
            try
            {
                MethodInfo target = targetType.GetMethod(
                    methodName,
                    BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance | BindingFlags.Static,
                    binder: null,
                    types: paramTypes,
                    modifiers: null);

                if (target == null)
                {
                    log.Error($"Failed to resolve IL2CPP target method: {targetType.FullName}.{methodName}");
                    return false;
                }

                harmony.Patch(
                    target,
                    prefix != null ? new HarmonyMethod(prefix) : null,
                    postfix != null ? new HarmonyMethod(postfix) : null);

                log.Msg($"Bound patch: {targetType.Name}.{methodName}");
                return true;
            }
            catch (Exception ex)
            {
                log.Error($"Exception binding patch {targetType.Name}.{methodName}: {ex}");
                return false;
            }
        }

        private static void UnityIKLimb_UpdateIK_Postfix(UnityIKLimb __instance, bool disabled)
        {
            if (disabled || _controller == null)
            {
                return;
            }

            _controller.ApplyFootIKOverride(__instance);
        }

        private static void VehicleAnimationInputHandler_FootJamWhip_Postfix()
        {
            _controller?.NotifyNativeFootJamWhip();
        }

        private static void VehicleAnimationInputHandler_FaceButtonCombo_Postfix(FaceButtonComboID comboID)
        {
            if (comboID == FaceButtonComboID.JamWhip)
            {
                _controller?.NotifyNativeFootJamWhip();
            }
        }

        private static bool VehicleController_Accelerate_Prefix(VehicleController __instance)
        {
            if (_controller != null && _controller.ShouldSuppressLocalAccelerate(__instance))
            {
                return false;
            }
            return true;
        }

        private static void VehicleController_SetFingerBrakeInputs_Prefix(VehicleController __instance, ref float frontInput)
        {
            if (_controller != null && _controller.ShouldSuppressLocalFrontFingerBrake(__instance))
            {
                frontInput = 0f;
            }
        }
    }
}
