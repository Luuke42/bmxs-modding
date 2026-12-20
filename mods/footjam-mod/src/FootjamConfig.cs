using System;
using MelonLoader;
using UnityEngine;

namespace Luuke42.FootjamMod
{
    internal enum FaceButtonMode
    {
        South,
        West
    }

    internal sealed class FootjamConfig
    {
        private const string CategoryId = "LuukeFootjamMod";

        private readonly MelonPreferences_Category _category;

        public readonly MelonPreferences_Entry<bool> Enabled;
        public readonly MelonPreferences_Entry<string> ButtonMode;
        public readonly MelonPreferences_Entry<float> TriggerThreshold;
        public readonly MelonPreferences_Entry<float> BrakeStrength;
        public readonly MelonPreferences_Entry<float> EndoPitchStrength;
        public readonly MelonPreferences_Entry<float> MaxEndoPitchDeg;
        public readonly MelonPreferences_Entry<float> IkBlendSpeed;
        public readonly MelonPreferences_Entry<float> TireOffsetUp;
        public readonly MelonPreferences_Entry<float> TireOffsetBack;
        public readonly MelonPreferences_Entry<bool> KeyboardTestEnabled;
        public readonly MelonPreferences_Entry<string> KeyboardRightKey;
        public readonly MelonPreferences_Entry<string> KeyboardLeftKey;
        public readonly MelonPreferences_Entry<bool> DebugLogging;

        public FootjamConfig()
        {
            _category = MelonPreferences.CreateCategory(CategoryId, "Luuke Footjam Mod");

            Enabled = _category.CreateEntry(
                "Enabled",
                true,
                "Enable Footjam Mod",
                "Master toggle for standalone Left/Right Footjam.");

            ButtonMode = _category.CreateEntry(
                "ButtonMode",
                "South",
                "Face Button Mode (South / West)",
                "South = PlayStation Cross (X) / Xbox A; West = PlayStation Square / Xbox X.");

            TriggerThreshold = _category.CreateEntry(
                "TriggerThreshold",
                0.35f,
                "Trigger Threshold",
                "Analog trigger pull required for R2 (Right Footjam) / L2 (Left Footjam) [0.10 - 0.95].");

            BrakeStrength = _category.CreateEntry(
                "BrakeStrength",
                28.0f,
                "Front Tire Jam Brake Strength",
                "Braking force applied when jamming foot into the front tire behind the fork crown [5.0 - 80.0].");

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
                "Speed of smooth foot IK transition between pedal and front tire crown [2.0 - 30.0].");

            TireOffsetUp = _category.CreateEntry(
                "TireOffsetUp",
                0.055f,
                "Tire Crown Up Offset (m)",
                "Vertical offset above front tire radius so shoe sole meets tread cleanly without clipping [-0.05 - 0.20].");

            TireOffsetBack = _category.CreateEntry(
                "TireOffsetBack",
                0.02f,
                "Tire Crown Back Offset (m)",
                "Rearward offset behind fork crown along steered front wheel axis [-0.08 - 0.15].");

            KeyboardTestEnabled = _category.CreateEntry(
                "KeyboardTestEnabled",
                true,
                "Enable Keyboard Test Keys",
                "Allows testing Right/Left Footjam on keyboard without a gamepad.");

            KeyboardRightKey = _category.CreateEntry(
                "KeyboardRightKey",
                "RightBracket",
                "Keyboard Right Footjam Key",
                "Unity InputSystem Key name for Right Footjam test hold (default: RightBracket / ]).");

            KeyboardLeftKey = _category.CreateEntry(
                "KeyboardLeftKey",
                "LeftBracket",
                "Keyboard Left Footjam Key",
                "Unity InputSystem Key name for Left Footjam test hold (default: LeftBracket / [).");

            DebugLogging = _category.CreateEntry(
                "DebugLogging",
                false,
                "Debug Logging",
                "Logs Footjam state transitions to MelonLoader console/Latest.log (never draws on screen).");

            _category.SaveToFile(false);
        }

        public bool IsEnabled => Enabled.Value;

        public FaceButtonMode GetButtonMode()
        {
            string raw = ButtonMode.Value;
            if (!string.IsNullOrEmpty(raw) &&
                raw.Trim().Equals("West", StringComparison.OrdinalIgnoreCase))
            {
                return FaceButtonMode.West;
            }
            return FaceButtonMode.South;
        }

        public float GetTriggerThreshold() => Mathf.Clamp(TriggerThreshold.Value, 0.10f, 0.95f);
        public float GetBrakeStrength() => Mathf.Clamp(BrakeStrength.Value, 5.0f, 80.0f);
        public float GetEndoPitchStrength() => Mathf.Clamp(EndoPitchStrength.Value, 0.0f, 2.5f);
        public float GetMaxEndoPitchDeg() => Mathf.Clamp(MaxEndoPitchDeg.Value, 15.0f, 70.0f);
        public float GetIkBlendSpeed() => Mathf.Clamp(IkBlendSpeed.Value, 2.0f, 30.0f);
        public float GetTireOffsetUp() => Mathf.Clamp(TireOffsetUp.Value, -0.05f, 0.20f);
        public float GetTireOffsetBack() => Mathf.Clamp(TireOffsetBack.Value, -0.08f, 0.15f);
    }
}
