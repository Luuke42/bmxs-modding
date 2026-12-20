using MelonLoader;
using UnityEngine;

namespace LuukeFootTricksMod
{
    internal sealed class FootTricksConfig
    {
        private const string CategoryId = "LuukeFootTricksMod";

        private readonly MelonPreferences_Category _category;

        public readonly MelonPreferences_Entry<bool> Enabled;
        public readonly MelonPreferences_Entry<float> TriggerThreshold;
        public readonly MelonPreferences_Entry<float> BrakeStrength;
        public readonly MelonPreferences_Entry<float> EndoPitchStrength;
        public readonly MelonPreferences_Entry<float> MaxEndoPitchDeg;
        public readonly MelonPreferences_Entry<float> IkBlendSpeed;

        // Classic Footjam offsets (behind fork crown)
        public readonly MelonPreferences_Entry<float> TireOffsetUp;
        public readonly MelonPreferences_Entry<float> TireOffsetBack;

        // Frontjam offsets (in front of fork crown)
        public readonly MelonPreferences_Entry<float> FrontjamOffsetUp;
        public readonly MelonPreferences_Entry<float> FrontjamOffsetForward;

        // Cancan Jam offsets (over top tube to opposite side)
        public readonly MelonPreferences_Entry<float> CancanCrossOffset;
        public readonly MelonPreferences_Entry<float> CancanLiftHeight;

        // Footplant Takeoff physics & placement
        public readonly MelonPreferences_Entry<float> FootplantMinSpeed;
        public readonly MelonPreferences_Entry<float> FootplantPopImpulse;
        public readonly MelonPreferences_Entry<float> FootplantForwardBoost;
        public readonly MelonPreferences_Entry<float> FootplantSideOffset;
        public readonly MelonPreferences_Entry<float> FootplantCooldown;

        // Optional keyboard test keys (distinct keys for all 4 tricks, left & right)
        public readonly MelonPreferences_Entry<bool> KeyboardTestEnabled;
        public readonly MelonPreferences_Entry<string> KeyRightFootjam;
        public readonly MelonPreferences_Entry<string> KeyLeftFootjam;
        public readonly MelonPreferences_Entry<string> KeyRightCancanJam;
        public readonly MelonPreferences_Entry<string> KeyLeftCancanJam;
        public readonly MelonPreferences_Entry<string> KeyRightFrontjam;
        public readonly MelonPreferences_Entry<string> KeyLeftFrontjam;
        public readonly MelonPreferences_Entry<string> KeyRightFootplant;
        public readonly MelonPreferences_Entry<string> KeyLeftFootplant;

        // Console / Latest.log diagnostics only (never draws on screen)
        public readonly MelonPreferences_Entry<bool> DebugLogging;

        public FootTricksConfig()
        {
            _category = MelonPreferences.CreateCategory(CategoryId, "Foot Tricks Mod");

            Enabled = _category.CreateEntry(
                "Enabled",
                true,
                "Enable Foot Tricks Mod",
                "Master toggle for Frontjam, Cancan Jam, Footplant Takeoff, and Classic Footjam.");

            TriggerThreshold = _category.CreateEntry(
                "TriggerThreshold",
                0.35f,
                "Trigger Threshold",
                "Analog trigger pull required for R2 / L2 combos [0.10 - 0.95].");

            BrakeStrength = _category.CreateEntry(
                "BrakeStrength",
                28.0f,
                "Front Tire Jam Brake Strength",
                "Braking force applied during Footjam / Cancan Jam / Frontjam [5.0 - 80.0].");

            EndoPitchStrength = _category.CreateEntry(
                "EndoPitchStrength",
                1.0f,
                "Endo Pitch Control Strength",
                "Forward pitch / endo balance torque multiplier [0.0 - 2.5].");

            MaxEndoPitchDeg = _category.CreateEntry(
                "MaxEndoPitchDeg",
                48.0f,
                "Max Endo Pitch (Degrees)",
                "Maximum nose-down pitch angle before pitch assist stabilizes the endo [15.0 - 70.0].");

            IkBlendSpeed = _category.CreateEntry(
                "IkBlendSpeed",
                11.0f,
                "Foot IK Blend Speed",
                "Speed of smooth foot IK transitions between pedals and targets [2.0 - 30.0].");

            TireOffsetUp = _category.CreateEntry(
                "TireOffsetUp",
                0.055f,
                "Tire Crown Up Offset (m)",
                "Vertical offset above front tire radius for Classic Footjam behind fork crown [-0.05 - 0.20].");

            TireOffsetBack = _category.CreateEntry(
                "TireOffsetBack",
                0.02f,
                "Tire Crown Back Offset (m)",
                "Rearward offset behind fork crown along steered front wheel axis [-0.08 - 0.15].");

            FrontjamOffsetUp = _category.CreateEntry(
                "FrontjamOffsetUp",
                0.025f,
                "Frontjam Up Offset (m)",
                "Vertical offset above front tire radius for Frontjam in front of fork crown [-0.08 - 0.20].");

            FrontjamOffsetForward = _category.CreateEntry(
                "FrontjamOffsetForward",
                0.035f,
                "Frontjam Forward Offset (m)",
                "Additional forward offset in front of fork crown along steered front wheel axis [-0.08 - 0.20].");

            CancanCrossOffset = _category.CreateEntry(
                "CancanCrossOffset",
                0.085f,
                "Cancan Jam Cross-Frame Offset (m)",
                "Lateral distance onto the opposite side of the frame/front tire during Cancan Jam [0.02 - 0.22].");

            CancanLiftHeight = _category.CreateEntry(
                "CancanLiftHeight",
                0.30f,
                "Cancan Jam Top-Tube Clearance Height (m)",
                "Peak upward lift arc over the top tube during Cancan Jam transitions [0.10 - 0.55].");

            FootplantMinSpeed = _category.CreateEntry(
                "FootplantMinSpeed",
                1.8f,
                "Footplant Min Rolling Speed (m/s)",
                "Minimum grounded forward speed where R2+X / L2+X triggers Footplant Takeoff instead of Classic Footjam [0.3 - 10.0].");

            FootplantPopImpulse = _category.CreateEntry(
                "FootplantPopImpulse",
                5.8f,
                "Footplant Pop Velocity (m/s)",
                "Synchronized upward launch velocity applied to chassis and rider during Footplant Takeoff [2.0 - 12.0].");

            FootplantForwardBoost = _category.CreateEntry(
                "FootplantForwardBoost",
                0.85f,
                "Footplant Forward Boost (m/s)",
                "Forward push-off boost added along riding tangent on Footplant Takeoff [0.0 - 4.0].");

            FootplantSideOffset = _category.CreateEntry(
                "FootplantSideOffset",
                0.34f,
                "Footplant Side Offset (m)",
                "Lateral distance beside the bike where the active foot plants onto the surface [0.15 - 0.65].");

            FootplantCooldown = _category.CreateEntry(
                "FootplantCooldown",
                0.45f,
                "Footplant Cooldown (s)",
                "Minimum cooldown between consecutive Footplant Takeoffs [0.15 - 1.50].");

            KeyboardTestEnabled = _category.CreateEntry(
                "KeyboardTestEnabled",
                true,
                "Enable Keyboard Test Keys",
                "Allows testing all 4 Left & Right Foot Tricks on keyboard without a gamepad.");

            KeyRightFootjam = _category.CreateEntry(
                "KeyRightFootjam",
                "RightBracket",
                "Key: Right Classic Footjam",
                "Unity InputSystem Key name for Right Classic Footjam hold (default: RightBracket / ]).");

            KeyLeftFootjam = _category.CreateEntry(
                "KeyLeftFootjam",
                "LeftBracket",
                "Key: Left Classic Footjam",
                "Unity InputSystem Key name for Left Classic Footjam hold (default: LeftBracket / [).");

            KeyRightCancanJam = _category.CreateEntry(
                "KeyRightCancanJam",
                "Quote",
                "Key: Right Cancan Jam",
                "Unity InputSystem Key name for Right Cancan Jam hold (default: Quote / ').");

            KeyLeftCancanJam = _category.CreateEntry(
                "KeyLeftCancanJam",
                "Semicolon",
                "Key: Left Cancan Jam",
                "Unity InputSystem Key name for Left Cancan Jam hold (default: Semicolon / ;).");

            KeyRightFrontjam = _category.CreateEntry(
                "KeyRightFrontjam",
                "Period",
                "Key: Right Frontjam",
                "Unity InputSystem Key name for Right Frontjam hold (default: Period / .).");

            KeyLeftFrontjam = _category.CreateEntry(
                "KeyLeftFrontjam",
                "Comma",
                "Key: Left Frontjam",
                "Unity InputSystem Key name for Left Frontjam hold (default: Comma / ,).");

            KeyRightFootplant = _category.CreateEntry(
                "KeyRightFootplant",
                "Equals",
                "Key: Right Footplant Takeoff",
                "Unity InputSystem Key name for Right Footplant Takeoff trigger (default: Equals / =).");

            KeyLeftFootplant = _category.CreateEntry(
                "KeyLeftFootplant",
                "Minus",
                "Key: Left Footplant Takeoff",
                "Unity InputSystem Key name for Left Footplant Takeoff trigger (default: Minus / -).");

            DebugLogging = _category.CreateEntry(
                "DebugLogging",
                false,
                "Debug Logging",
                "Logs Foot Trick state transitions to MelonLoader console/Latest.log (never draws on screen).");

            _category.SaveToFile(false);
        }

        public bool IsEnabled => Enabled.Value;

        public float GetTriggerThreshold() => Mathf.Clamp(TriggerThreshold.Value, 0.10f, 0.95f);
        public float GetBrakeStrength() => Mathf.Clamp(BrakeStrength.Value, 5.0f, 80.0f);
        public float GetEndoPitchStrength() => Mathf.Clamp(EndoPitchStrength.Value, 0.0f, 2.5f);
        public float GetMaxEndoPitchDeg() => Mathf.Clamp(MaxEndoPitchDeg.Value, 15.0f, 70.0f);
        public float GetIkBlendSpeed() => Mathf.Clamp(IkBlendSpeed.Value, 2.0f, 30.0f);

        public float GetTireOffsetUp() => Mathf.Clamp(TireOffsetUp.Value, -0.05f, 0.20f);
        public float GetTireOffsetBack() => Mathf.Clamp(TireOffsetBack.Value, -0.08f, 0.15f);

        public float GetFrontjamOffsetUp() => Mathf.Clamp(FrontjamOffsetUp.Value, -0.08f, 0.20f);
        public float GetFrontjamOffsetForward() => Mathf.Clamp(FrontjamOffsetForward.Value, -0.08f, 0.20f);

        public float GetCancanCrossOffset() => Mathf.Clamp(CancanCrossOffset.Value, 0.02f, 0.22f);
        public float GetCancanLiftHeight() => Mathf.Clamp(CancanLiftHeight.Value, 0.10f, 0.55f);

        public float GetFootplantMinSpeed() => Mathf.Clamp(FootplantMinSpeed.Value, 0.3f, 10.0f);
        public float GetFootplantPopImpulse() => Mathf.Clamp(FootplantPopImpulse.Value, 2.0f, 12.0f);
        public float GetFootplantForwardBoost() => Mathf.Clamp(FootplantForwardBoost.Value, 0.0f, 4.0f);
        public float GetFootplantSideOffset() => Mathf.Clamp(FootplantSideOffset.Value, 0.15f, 0.65f);
        public float GetFootplantCooldown() => Mathf.Clamp(FootplantCooldown.Value, 0.15f, 1.50f);
    }
}
