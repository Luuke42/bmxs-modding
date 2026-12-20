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

namespace LuukeFootTricksMod
{
    internal static class FootTricksPatches
    {
        public const int TotalPatchCount = 10;
        public const int TotalSymbolCount = 12;

        private static FootTricksController _controller;

        public static int Apply(HarmonyLib.Harmony harmony, FootTricksController controller, MelonLogger.Instance log)
        {
            _controller = controller;
            int bound = 0;

            VerifyCoreSymbols(log);

            // 1. Live Foot IK override (Classic Footjam, Cancan Jam, Frontjam, Footplant Takeoff)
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

            // 2. Yield cleanly to native FootJamWhip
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

            // 3. Yield cleanly when FaceButtonCombo triggers JamWhip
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

            // 4. Suppress stock X (buttonSouth) pedaling while a Foot Trick is active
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

            // 5. Suppress stock R2/L2 finger brakes so jams use jam braking and footplants preserve momentum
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

            // 6. Suppress stock brake input while any Foot Trick is actively engaged
            if (TryPatch(
                harmony,
                typeof(VehicleController),
                nameof(VehicleController.Brake),
                new[] { typeof(float) },
                prefix: GetPatchMethod(nameof(VehicleController_Brake_Prefix)),
                postfix: null,
                log))
            {
                bound++;
            }

            // 7. Guard stock Drift against R1/L1 combos during Cancan Jam, Frontjam, and Footplant
            if (TryPatch(
                harmony,
                typeof(VehicleController),
                nameof(VehicleController.Drift),
                new[] { typeof(bool) },
                prefix: GetPatchMethod(nameof(VehicleController_Drift_Prefix)),
                postfix: null,
                log))
            {
                bound++;
            }

            // 8. Guard stock Revert against R1/L1 combos during Cancan Jam, Frontjam, and Footplant
            if (TryPatch(
                harmony,
                typeof(VehicleController),
                nameof(VehicleController.Revert),
                new[] { typeof(bool) },
                prefix: GetPatchMethod(nameof(VehicleController_Revert_Prefix)),
                postfix: null,
                log))
            {
                bound++;
            }

            // 9. Guard stock bumper ExtraLean while holding R1/L1 for Cancan Jam or Frontjam
            if (TryPatch(
                harmony,
                typeof(VehicleController),
                nameof(VehicleController.ExtraLean),
                new[] { typeof(float) },
                prefix: GetPatchMethod(nameof(VehicleController_ExtraLean_Prefix)),
                postfix: null,
                log))
            {
                bound++;
            }

            // 10. Guard stock TrickSet mask (R1/L1/R2/L2 air grabs & trick modifiers) ONLY while a Foot Trick is active
            if (TryPatch(
                harmony,
                typeof(PlayerInputBehaviour),
                nameof(PlayerInputBehaviour.ReadTrickMask),
                Type.EmptyTypes,
                prefix: null,
                postfix: GetPatchMethod(nameof(PlayerInputBehaviour_ReadTrickMask_Postfix)),
                log))
            {
                bound++;
            }

            log.Msg($"Harmony patches bound: {bound}/{TotalPatchCount}");
            return bound;
        }

        private static void VerifyCoreSymbols(MelonLogger.Instance log)
        {
            int verified = 0;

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
            if (typeof(PlayerInputBehaviour).GetMethod(nameof(PlayerInputBehaviour.ReadTrickMask), BindingFlags.Public | BindingFlags.Instance) != null)
                verified++;
            if (typeof(VehicleController).GetMethod(nameof(VehicleController.OverrideNotGroundedForTime), BindingFlags.Public | BindingFlags.Instance) != null)
                verified++;
            if (typeof(VehicleBalancePID).GetMethod(nameof(VehicleBalancePID.MarkHoppedTime), BindingFlags.Public | BindingFlags.Instance) != null)
                verified++;
            if (typeof(VehicleController).GetMethod(nameof(VehicleController.Drift), BindingFlags.Public | BindingFlags.Instance) != null)
                verified++;
            if (typeof(VehicleController).GetMethod(nameof(VehicleController.Revert), BindingFlags.Public | BindingFlags.Instance) != null)
                verified++;
            if (typeof(GameLoopService).GetProperty(nameof(GameLoopService.State), BindingFlags.Public | BindingFlags.Static) != null)
                verified++;

            log.Msg($"Verified live IL2CPP symbols: {verified}/{TotalSymbolCount}");
        }

        private static MethodInfo GetPatchMethod(string methodName)
        {
            return typeof(FootTricksPatches).GetMethod(methodName, BindingFlags.NonPublic | BindingFlags.Static);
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

        private static void VehicleController_SetFingerBrakeInputs_Prefix(
            VehicleController __instance,
            ref float frontInput,
            ref float rearInput)
        {
            if (_controller == null)
            {
                return;
            }

            if (_controller.ShouldSuppressLocalFrontFingerBrake(__instance))
            {
                frontInput = 0f;
            }
            if (_controller.ShouldSuppressLocalRearFingerBrake(__instance))
            {
                rearInput = 0f;
            }
        }

        private static bool VehicleController_Brake_Prefix(VehicleController __instance)
        {
            if (_controller != null && _controller.ShouldSuppressLocalBrake(__instance))
            {
                return false;
            }
            return true;
        }

        private static void VehicleController_Drift_Prefix(VehicleController __instance, ref bool on)
        {
            if (on && _controller != null && _controller.ShouldSuppressLocalBumperActions(__instance))
            {
                on = false;
            }
        }

        private static void VehicleController_Revert_Prefix(VehicleController __instance, ref bool on)
        {
            if (on && _controller != null && _controller.ShouldSuppressLocalBumperActions(__instance))
            {
                on = false;
            }
        }

        private static void VehicleController_ExtraLean_Prefix(VehicleController __instance, ref float input)
        {
            if (Math.Abs(input) > 0.0001f && _controller != null && _controller.ShouldSuppressLocalExtraLean(__instance))
            {
                input = 0f;
            }
        }

        private static void PlayerInputBehaviour_ReadTrickMask_Postfix(PlayerInputBehaviour __instance, ref int __result)
        {
            if (__result != 0 && _controller != null && _controller.ShouldSuppressLocalTrickMask(__instance))
            {
                __result = 0;
            }
        }
    }
}
