using System;
using Il2CppMashBox.BMX_Physics_Development;
using Il2CppMashBox.BMX_Physics_Development.NewShit;
using Il2CppMashBox.Core.Runtime.InverseKinematics;
using Il2CppMashBox.Core.Runtime.Physics.Vehicle;
using Il2CppMashBoxBridge.Common.Interfaces;
using Il2CppMashBoxBridge.Common.Sys;
using MelonLoader;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.Controls;

namespace Luuke42.FootjamMod
{
    internal enum FootSide
    {
        None = 0,
        Right = 1,
        Left = 2
    }

    internal sealed class FootjamController
    {
        private const float NativeWhipYieldDuration = 1.15f;
        private const float DefaultWheelRadius = 0.255f;
        private const float TireRearCrownRatio = 0.42f;
        private const float TireLateralOffset = 0.032f;
        private const float TransitionArcLift = 0.065f;
        private const float TransitionArcSide = 0.045f;
        private const float JamToePitchDeg = 28.0f;
        private const float JamHeelYawDeg = 12.0f;
        private const float MaxNosePivotYawRadPerSec = 5.5f;

        private readonly FootjamConfig _config;
        private readonly MelonLogger.Instance _log;

        private FootSide _activeFoot = FootSide.None;
        private FootSide _lastLoggedFoot = FootSide.None;
        private float _rightBlend;
        private float _leftBlend;
        private float _jamIntensity;
        private float _nativeWhipYieldUntil = -10f;
        private Vector2 _stickInput;

        private VehicleController _cachedVehicle;
        private WheelPhysics _cachedFrontWheel;
        private Transform _cachedRiderRoot;
        private int _lastVehicleCacheFrame = -1;

        private BMXBalanaceBehaviour _patchedBalanceBehaviour;
        private bool _savedAllowNoseyPivot;
        private bool _savedBlockNoseyPivot;
        private Vector3 _appliedComShift;
        private bool _kneeHintSupported = true;

        private string _cachedRightKeyName;
        private string _cachedLeftKeyName;
        private Key _cachedRightKey = Key.RightBracket;
        private Key _cachedLeftKey = Key.LeftBracket;

        public FootjamController(FootjamConfig config, MelonLogger.Instance logger)
        {
            _config = config;
            _log = logger;
        }

        public bool IsFootjamActive => _activeFoot != FootSide.None;

        public bool IsAnyFootBlending => _rightBlend > 0.0005f || _leftBlend > 0.0005f;

        public void ResetState()
        {
            RestoreBalanceOverrides();
            _activeFoot = FootSide.None;
            _lastLoggedFoot = FootSide.None;
            _rightBlend = 0f;
            _leftBlend = 0f;
            _jamIntensity = 0f;
            _stickInput = Vector2.zero;
            _cachedVehicle = null;
            _cachedFrontWheel = null;
            _cachedRiderRoot = null;
            _lastVehicleCacheFrame = -1;
        }

        public void NotifyNativeFootJamWhip()
        {
            _nativeWhipYieldUntil = Time.time + NativeWhipYieldDuration;
            if (_activeFoot != FootSide.None)
            {
                if (_config.DebugLogging.Value)
                {
                    _log.Msg("[Footjam] Yielding to native FootJamWhip.");
                }
                _activeFoot = FootSide.None;
                RestoreBalanceOverrides();
            }
        }

        public bool ShouldSuppressLocalAccelerate(VehicleController vehicle)
        {
            if (_activeFoot == FootSide.None || vehicle == null)
            {
                return false;
            }
            return _cachedVehicle != null && vehicle.Pointer == _cachedVehicle.Pointer;
        }

        public bool ShouldSuppressLocalFrontFingerBrake(VehicleController vehicle)
        {
            if ((_activeFoot == FootSide.None && !IsAnyFootBlending) || vehicle == null)
            {
                return false;
            }
            return _cachedVehicle != null && vehicle.Pointer == _cachedVehicle.Pointer;
        }

        public void TickUpdate()
        {
            float dt = Time.deltaTime;
            if (dt <= 0f)
            {
                return;
            }

            if (!_config.IsEnabled || !TryResolveRidingContext(out VehicleController vc, out WheelPhysics frontWheel))
            {
                _activeFoot = FootSide.None;
                _jamIntensity = 0f;
                _stickInput = Vector2.zero;
                RestoreBalanceOverrides();
                DecayBlends(dt);
                LogStateChangeIfNeeded();
                return;
            }

            ReadFootjamInput(out FootSide requestedFoot, out float intensity, out Vector2 stick);
            _stickInput = stick;

            // Keep current side while held; switch only if current side is released
            if (requestedFoot == FootSide.None)
            {
                _activeFoot = FootSide.None;
                _jamIntensity = 0f;
            }
            else if (_activeFoot == FootSide.None)
            {
                _activeFoot = requestedFoot;
                _jamIntensity = intensity;
            }
            else
            {
                _jamIntensity = intensity;
            }

            float blendStep = _config.GetIkBlendSpeed() * dt;
            float targetRight = _activeFoot == FootSide.Right ? 1f : 0f;
            float targetLeft = _activeFoot == FootSide.Left ? 1f : 0f;

            _rightBlend = Mathf.MoveTowards(_rightBlend, targetRight, blendStep);
            _leftBlend = Mathf.MoveTowards(_leftBlend, targetLeft, blendStep);

            if (_activeFoot == FootSide.None && !IsAnyFootBlending)
            {
                RestoreBalanceOverrides();
            }

            // Touch locals so context stays warm
            _cachedVehicle = vc;
            _cachedFrontWheel = frontWheel;

            LogStateChangeIfNeeded();
        }

        public void TickFixedUpdate()
        {
            float activeBlend = _activeFoot == FootSide.Right
                ? _rightBlend
                : (_activeFoot == FootSide.Left ? _leftBlend : Mathf.Max(_rightBlend, _leftBlend));

            if (!_config.IsEnabled ||
                (_activeFoot == FootSide.None && activeBlend <= 0.15f) ||
                !TryResolveRidingContext(out VehicleController vc, out WheelPhysics frontWheel))
            {
                RestoreBalanceOverrides();
                return;
            }

            Rigidbody chassis = vc.ChassisBody;
            if (chassis == null)
            {
                RestoreBalanceOverrides();
                return;
            }

            Rigidbody seatBody = vc.DriverSeatBody;
            float smoothBlend = SmoothStep01(activeBlend);
            float intensity = _activeFoot != FootSide.None ? Mathf.Clamp(_jamIntensity, 0.35f, 1.0f) : 0f;
            float engage = smoothBlend * intensity;

            // 1. Lock front wheel angular velocity once shoe contacts tread
            if (activeBlend > 0.30f && _activeFoot != FootSide.None)
            {
                frontWheel.LockUp();
            }

            if (engage <= 0.01f)
            {
                RestoreBalanceOverrides();
                return;
            }

            bool frontGrounded = frontWheel.HasPhysicalContact || vc.FrontWheelGrounded();
            bool backGrounded = vc.BackWheelGrounded();

            if (!frontGrounded)
            {
                RestoreBalanceOverrides();
                return;
            }

            // 2. Apply progressive front-tire jam braking matching BMX Streets FingerBrake physics
            float brakeForce = _config.GetBrakeStrength() * engage;
            float yForceOffset = backGrounded ? (-0.28f * engage) : (-0.52f * engage);
            frontWheel.AddBrakeForceRealistic(brakeForce, yForceOffset);

            // Low-speed coping / flatground stall grip damping so quarterpipe footjam stalls lock crisply
            Vector3 surfaceUp = vc.Normal.sqrMagnitude > 0.01f ? vc.Normal.normalized : Vector3.up;
            Vector3 planarVel = Vector3.ProjectOnPlane(chassis.velocity, surfaceUp);
            float planarSpeed = planarVel.magnitude;
            if (planarSpeed > 0.02f && planarSpeed < 1.25f)
            {
                float stallFactor = Mathf.InverseLerp(1.25f, 0.05f, planarSpeed);
                Vector3 dampAccel = -planarVel * (5.5f * stallFactor * engage);
                chassis.AddForce(dampAccel, ForceMode.Acceleration);
                if (seatBody != null)
                {
                    seatBody.AddForce(dampAccel * 0.85f, ForceMode.Acceleration);
                }
            }

            // 3. Controllable forward endo pitch & balance (PD-regulated with hard MaxEndoPitchDeg cap)
            float endoStrength = _config.GetEndoPitchStrength();
            if (endoStrength > 0.001f)
            {
                Vector3 flatForward = Vector3.ProjectOnPlane(chassis.transform.forward, surfaceUp);
                if (flatForward.sqrMagnitude > 0.001f)
                {
                    flatForward.Normalize();
                    // Positive angle = nose pitched DOWN (endo)
                    float noseDownPitchDeg = Vector3.SignedAngle(flatForward, chassis.transform.forward, chassis.transform.right);
                    float maxPitchDeg = _config.GetMaxEndoPitchDeg();
                    float forwardSpeed = Mathf.Max(0f, vc.ForwardSpeed);

                    float stickY = Mathf.Clamp(_stickInput.y, -1f, 1f);
                    float targetPitchDeg = Mathf.Clamp(
                        15.0f + Mathf.Clamp(forwardSpeed * 3.2f, 0f, 18.0f) + (stickY * 22.0f),
                        4.0f,
                        maxPitchDeg);

                    float pitchErrDeg = targetPitchDeg - noseDownPitchDeg;
                    float pitchRateDeg = Vector3.Dot(chassis.angularVelocity, chassis.transform.right) * Mathf.Rad2Deg;

                    float pitchTorque = ((pitchErrDeg * 0.42f) - (pitchRateDeg * 0.09f)) * endoStrength * engage;
                    if (noseDownPitchDeg >= maxPitchDeg && pitchTorque > 0f)
                    {
                        pitchTorque = -Mathf.Clamp((noseDownPitchDeg - maxPitchDeg) * 0.9f, 0f, 16f);
                    }
                    pitchTorque = Mathf.Clamp(pitchTorque, -26.0f, 26.0f);

                    Vector3 localPitchVec = Vector3.right * pitchTorque;
                    chassis.AddRelativeTorque(localPitchVec, ForceMode.Acceleration);
                    if (seatBody != null)
                    {
                        seatBody.AddRelativeTorque(localPitchVec, ForceMode.Acceleration);
                    }
                }
            }

            // 4. Subtle rider forward center-of-mass shift during footjam endo
            ApplyComShift(vc, Vector3.forward * (0.14f * engage));

            // 5. Controllable nose-pivot yaw when rear wheel lifts into footjam endo / coping stall
            if (!backGrounded)
            {
                EnsureNoseyPivotAllowed(vc._balanaceBehaviour);

                float stickX = Mathf.Clamp(_stickInput.x, -1f, 1f);
                if (Mathf.Abs(stickX) > 0.06f)
                {
                    float currentYaw = Vector3.Dot(chassis.angularVelocity, surfaceUp);
                    bool underCap = (stickX > 0f && currentYaw < MaxNosePivotYawRadPerSec) ||
                                    (stickX < 0f && currentYaw > -MaxNosePivotYawRadPerSec);
                    if (underCap)
                    {
                        Vector3 yawTorque = surfaceUp * (stickX * 14.0f * engage);
                        chassis.AddTorque(yawTorque, ForceMode.Acceleration);
                        if (seatBody != null)
                        {
                            seatBody.AddTorque(yawTorque, ForceMode.Acceleration);
                        }
                    }
                }
            }
            else
            {
                RestoreNoseyPivotFlagOnly();
            }
        }

        public void ApplyFootIKOverride(UnityIKLimb limb)
        {
            if (limb == null || !IsAnyFootBlending)
            {
                return;
            }

            AvatarIKGoal goal = limb._Type;
            if (goal != AvatarIKGoal.RightFoot && goal != AvatarIKGoal.LeftFoot)
            {
                return;
            }

            bool isRightFoot = goal == AvatarIKGoal.RightFoot;
            float rawBlend = isRightFoot ? _rightBlend : _leftBlend;
            if (rawBlend <= 0.0005f)
            {
                return;
            }

            Animator animator = limb._animator;
            if (animator == null)
            {
                return;
            }

            VehicleController vc = _cachedVehicle;
            WheelPhysics frontWheel = _cachedFrontWheel;
            if (vc == null || frontWheel == null || vc.ChassisBody == null)
            {
                return;
            }

            if (!IsLocalRiderLimb(limb, vc))
            {
                return;
            }

            // Compute live non-spinning steered front-wheel & fork coordinate frame
            if (!TryComputeTireCrownTarget(
                    vc,
                    frontWheel,
                    isRightFoot,
                    limb._goalRotation,
                    out Vector3 tireCrownPos,
                    out Quaternion tireCrownRot,
                    out Vector3 bikeUp,
                    out Vector3 forkForward,
                    out Vector3 forkRight))
            {
                return;
            }

            float t = SmoothStep01(rawBlend);
            float sideSign = isRightFoot ? 1f : -1f;

            Vector3 pedalPos = limb._goalPosition;
            Quaternion pedalRot = limb._goalRotation;

            // Smooth arc clearance over crank / downtube during transition
            float arcSin = Mathf.Sin(t * Mathf.PI);
            Vector3 arcOffset = (bikeUp * (arcSin * TransitionArcLift)) +
                                (forkRight * (sideSign * arcSin * TransitionArcSide));

            Vector3 blendedPos = Vector3.Lerp(pedalPos, tireCrownPos, t) + arcOffset;
            Quaternion blendedRot = Quaternion.Slerp(pedalRot, tireCrownRot, t);

            float posWeight = Mathf.Max(limb._finalPositionWeight, t);
            float rotWeight = Mathf.Max(limb._RotationWeight, t);

            animator.SetIKPositionWeight(goal, posWeight);
            animator.SetIKRotationWeight(goal, rotWeight);
            animator.SetIKPosition(goal, blendedPos);
            animator.SetIKRotation(goal, blendedRot);

            // Subtle outward-forward knee pole hint so shin/knee clears top tube cleanly
            if (_kneeHintSupported)
            {
                try
                {
                    AvatarIKHint kneeHint = isRightFoot ? AvatarIKHint.RightKnee : AvatarIKHint.LeftKnee;
                    Vector3 kneeTarget = tireCrownPos + (bikeUp * 0.24f) - (forkForward * 0.14f) + (forkRight * (sideSign * 0.17f));
                    animator.SetIKHintPositionWeight(kneeHint, t * 0.65f);
                    animator.SetIKHintPosition(kneeHint, kneeTarget);
                }
                catch
                {
                    _kneeHintSupported = false;
                }
            }
        }

        private bool TryResolveRidingContext(out VehicleController vc, out WheelPhysics frontWheel)
        {
            vc = null;
            frontWheel = null;

            if (Time.time < _nativeWhipYieldUntil)
            {
                return false;
            }

            if (Time.timeScale <= 0.05f)
            {
                return false;
            }

            if (GameLoopService.State != GameState.Gameplay)
            {
                return false;
            }

            if (MenuService.CurrentMenuStackSize > 0 || MenuService.CurrentGameplayMenuStackSize > 0)
            {
                return false;
            }

            if (PlayerInputBehaviour.TryGetLocalInputBehaviour(out PlayerInputBehaviour localInput) &&
                localInput != null &&
                localInput.IsLivePlaybackActive)
            {
                return false;
            }

            int frame = Time.frameCount;
            if (_lastVehicleCacheFrame == frame && _cachedVehicle != null && _cachedFrontWheel != null)
            {
                vc = _cachedVehicle;
                frontWheel = _cachedFrontWheel;
                return ValidateActiveRider(vc);
            }

            VehicleController localVehicle = VehicleController.LocalDriverVehicle;
            if (localVehicle == null || !localVehicle.isActiveAndEnabled)
            {
                _cachedVehicle = null;
                _cachedFrontWheel = null;
                _cachedRiderRoot = null;
                return false;
            }

            if (!ValidateActiveRider(localVehicle))
            {
                _cachedVehicle = null;
                _cachedFrontWheel = null;
                _cachedRiderRoot = null;
                return false;
            }

            WheelPhysics resolvedFront = ResolveFrontWheel(localVehicle);
            if (resolvedFront == null)
            {
                return false;
            }

            _cachedVehicle = localVehicle;
            _cachedFrontWheel = resolvedFront;
            _cachedRiderRoot = localVehicle._characterManager != null ? localVehicle._characterManager.Root : null;
            _lastVehicleCacheFrame = frame;

            vc = localVehicle;
            frontWheel = resolvedFront;
            return true;
        }

        private static bool ValidateActiveRider(VehicleController vc)
        {
            if (vc == null || vc.ChassisBody == null)
            {
                return false;
            }

            ICharacterManager cm = vc._characterManager;
            if (cm == null)
            {
                return false;
            }

            if (!cm.IsLocalPlayer || !cm.IsDrivingVehicle || !cm.IsAlive)
            {
                return false;
            }

            // Yield during active peg grinds when front tire is off the ground
            if (vc.IsGrinding && !vc.FrontWheelGrounded())
            {
                return false;
            }

            return true;
        }

        private static WheelPhysics ResolveFrontWheel(VehicleController vc)
        {
            var frontList = vc._frontWheels;
            if (frontList != null && frontList.Count > 0)
            {
                for (int i = 0; i < frontList.Count; i++)
                {
                    WheelPhysics wp = frontList[i];
                    if (wp != null)
                    {
                        return wp;
                    }
                }
            }

            var allWheels = vc._wheels;
            if (allWheels != null && allWheels.Count > 0)
            {
                for (int i = 0; i < allWheels.Count; i++)
                {
                    WheelPhysics wp = allWheels[i];
                    if (wp != null && !wp.IsRearAxle)
                    {
                        return wp;
                    }
                }
            }

            return null;
        }

        private void ReadFootjamInput(out FootSide requestedFoot, out float intensity, out Vector2 stick)
        {
            requestedFoot = FootSide.None;
            intensity = 0f;
            stick = Vector2.zero;

            Gamepad pad = Gamepad.current;
            if (pad != null)
            {
                stick = pad.leftStick.ReadValue();
                float threshold = _config.GetTriggerThreshold();

                ButtonControl faceButton = _config.GetButtonMode() == FaceButtonMode.West
                    ? pad.buttonWest
                    : pad.buttonSouth;

                bool facePressed = faceButton != null && faceButton.isPressed;
                if (facePressed)
                {
                    float r2 = pad.rightTrigger != null ? pad.rightTrigger.ReadValue() : 0f;
                    float l2 = pad.leftTrigger != null ? pad.leftTrigger.ReadValue() : 0f;

                    bool rightHeld = r2 >= threshold;
                    bool leftHeld = l2 >= threshold;

                    if (_activeFoot == FootSide.Right && rightHeld)
                    {
                        requestedFoot = FootSide.Right;
                        intensity = ComputeTriggerIntensity(r2, threshold);
                        return;
                    }
                    if (_activeFoot == FootSide.Left && leftHeld)
                    {
                        requestedFoot = FootSide.Left;
                        intensity = ComputeTriggerIntensity(l2, threshold);
                        return;
                    }
                    if (rightHeld)
                    {
                        requestedFoot = FootSide.Right;
                        intensity = ComputeTriggerIntensity(r2, threshold);
                        return;
                    }
                    if (leftHeld)
                    {
                        requestedFoot = FootSide.Left;
                        intensity = ComputeTriggerIntensity(l2, threshold);
                        return;
                    }
                }
            }

            if (_config.KeyboardTestEnabled.Value)
            {
                Keyboard kb = Keyboard.current;
                if (kb != null)
                {
                    RefreshKeyboardBindings();

                    bool rightKeyDown = IsKeyPressed(kb, _cachedRightKey);
                    bool leftKeyDown = IsKeyPressed(kb, _cachedLeftKey);

                    if (_activeFoot == FootSide.Right && rightKeyDown)
                    {
                        requestedFoot = FootSide.Right;
                        intensity = 1.0f;
                    }
                    else if (_activeFoot == FootSide.Left && leftKeyDown)
                    {
                        requestedFoot = FootSide.Left;
                        intensity = 1.0f;
                    }
                    else if (rightKeyDown)
                    {
                        requestedFoot = FootSide.Right;
                        intensity = 1.0f;
                    }
                    else if (leftKeyDown)
                    {
                        requestedFoot = FootSide.Left;
                        intensity = 1.0f;
                    }

                    if (requestedFoot != FootSide.None && stick.sqrMagnitude < 0.001f)
                    {
                        float kx = (kb.dKey.isPressed ? 1f : 0f) - (kb.aKey.isPressed ? 1f : 0f);
                        float ky = (kb.wKey.isPressed ? 1f : 0f) - (kb.sKey.isPressed ? 1f : 0f);
                        stick = new Vector2(kx, ky);
                    }
                }
            }
        }

        private void RefreshKeyboardBindings()
        {
            string rName = _config.KeyboardRightKey.Value ?? string.Empty;
            if (!string.Equals(rName, _cachedRightKeyName, StringComparison.Ordinal))
            {
                _cachedRightKeyName = rName;
                if (!Enum.TryParse(rName.Trim(), true, out _cachedRightKey))
                {
                    _cachedRightKey = Key.None;
                }
            }

            string lName = _config.KeyboardLeftKey.Value ?? string.Empty;
            if (!string.Equals(lName, _cachedLeftKeyName, StringComparison.Ordinal))
            {
                _cachedLeftKeyName = lName;
                if (!Enum.TryParse(lName.Trim(), true, out _cachedLeftKey))
                {
                    _cachedLeftKey = Key.None;
                }
            }
        }

        private static bool IsKeyPressed(Keyboard kb, Key key)
        {
            if (key == Key.None)
            {
                return false;
            }
            KeyControl ctrl = kb[key];
            return ctrl != null && ctrl.isPressed;
        }

        private static float ComputeTriggerIntensity(float triggerValue, float threshold)
        {
            float normalized = Mathf.InverseLerp(threshold * 0.5f, 1.0f, triggerValue);
            return Mathf.Clamp(normalized, 0.35f, 1.0f);
        }

        private bool IsLocalRiderLimb(UnityIKLimb limb, VehicleController vc)
        {
            Transform riderRoot = _cachedRiderRoot;
            if (riderRoot == null && vc._characterManager != null)
            {
                riderRoot = vc._characterManager.Root;
                _cachedRiderRoot = riderRoot;
            }

            if (riderRoot == null)
            {
                return true;
            }

            Transform limbTransform = limb.transform;
            if (limbTransform == null)
            {
                return false;
            }

            if (limbTransform == riderRoot || limbTransform.IsChildOf(riderRoot))
            {
                return true;
            }

            Transform animTransform = limb._animator != null ? limb._animator.transform : null;
            return animTransform != null && (animTransform == riderRoot || animTransform.IsChildOf(riderRoot));
        }

        private bool TryComputeTireCrownTarget(
            VehicleController vc,
            WheelPhysics frontWheel,
            bool isRightFoot,
            Quaternion pedalRestRot,
            out Vector3 targetPos,
            out Quaternion targetRot,
            out Vector3 bikeUp,
            out Vector3 forkForward,
            out Vector3 forkRight)
        {
            targetPos = Vector3.zero;
            targetRot = pedalRestRot;

            Transform chassisTrans = vc.ChassisBody.transform;
            bikeUp = chassisTrans.up.normalized;
            Vector3 bikeForward = chassisTrans.forward.normalized;

            Transform centerTrans = frontWheel._visualWheelCenter != null
                ? frontWheel._visualWheelCenter
                : (frontWheel._wheelBaseTrans != null ? frontWheel._wheelBaseTrans : frontWheel.transform);

            if (centerTrans == null)
            {
                forkForward = bikeForward;
                forkRight = chassisTrans.right.normalized;
                return false;
            }

            Vector3 wheelCenter = centerTrans.position;
            float wheelRadius = frontWheel.WheelRadius > 0.10f ? frontWheel.WheelRadius : DefaultWheelRadius;

            // Resolve steered fork basis without inheriting wheel spin rotation
            float steerAngleDeg = 0f;
            MGSteerableWheel steerable = vc._mgSteerableWheel;
            Transform nonSpinningFork = null;

            if (steerable != null)
            {
                steerAngleDeg = Mathf.Abs(steerable._finalJointSteerAngle) > 0.001f
                    ? steerable._finalJointSteerAngle
                    : steerable._steerAngle;

                if (steerable._animatedFollowJoint != null &&
                    Vector3.Dot(steerable._animatedFollowJoint.up, bikeUp) > 0.45f)
                {
                    nonSpinningFork = steerable._animatedFollowJoint;
                }
            }

            if (nonSpinningFork == null &&
                frontWheel._wheelBaseTrans != null &&
                Vector3.Dot(frontWheel._wheelBaseTrans.up, bikeUp) > 0.45f)
            {
                nonSpinningFork = frontWheel._wheelBaseTrans;
            }

            if (nonSpinningFork != null)
            {
                Vector3 projForward = Vector3.ProjectOnPlane(nonSpinningFork.forward, bikeUp);
                if (projForward.sqrMagnitude > 0.001f)
                {
                    forkForward = projForward.normalized;
                    steerAngleDeg = Vector3.SignedAngle(bikeForward, forkForward, bikeUp);
                }
                else
                {
                    forkForward = (Quaternion.AngleAxis(steerAngleDeg, bikeUp) * bikeForward).normalized;
                }
            }
            else
            {
                forkForward = (Quaternion.AngleAxis(steerAngleDeg, bikeUp) * bikeForward).normalized;
            }

            forkRight = Vector3.Cross(bikeUp, forkForward);
            if (forkRight.sqrMagnitude < 0.0001f)
            {
                forkRight = chassisTrans.right;
            }
            forkRight.Normalize();
            Vector3 forkUp = Vector3.Cross(forkForward, forkRight).normalized;

            float sideSign = isRightFoot ? 1f : -1f;
            float upDist = wheelRadius + _config.GetTireOffsetUp();
            float backDist = (wheelRadius * TireRearCrownRatio) + _config.GetTireOffsetBack();

            targetPos = wheelCenter
                        + (forkUp * upDist)
                        - (forkForward * backDist)
                        + (forkRight * (sideSign * TireLateralOffset));

            // Build shoe orientation relative to rig-calibrated pedal rest pose so bone axes always match
            Quaternion steerDelta = Quaternion.AngleAxis(steerAngleDeg, bikeUp);
            Quaternion heelYaw = Quaternion.AngleAxis(sideSign * -JamHeelYawDeg, forkUp);
            Quaternion toePitch = Quaternion.AngleAxis(JamToePitchDeg, forkRight);
            targetRot = toePitch * heelYaw * steerDelta * pedalRestRot;

            return true;
        }

        private void EnsureNoseyPivotAllowed(BMXBalanaceBehaviour balance)
        {
            if (balance == null)
            {
                return;
            }

            if (_patchedBalanceBehaviour == null || _patchedBalanceBehaviour.Pointer != balance.Pointer)
            {
                RestoreNoseyPivotFlagOnly();
                _patchedBalanceBehaviour = balance;
                _savedAllowNoseyPivot = balance._allowNoseyPivot;
                _savedBlockNoseyPivot = balance.BlockNoseyPivot;
            }

            balance._allowNoseyPivot = true;
            balance.BlockNoseyPivot = false;
        }

        private void RestoreNoseyPivotFlagOnly()
        {
            if (_patchedBalanceBehaviour != null)
            {
                try
                {
                    _patchedBalanceBehaviour._allowNoseyPivot = _savedAllowNoseyPivot;
                    _patchedBalanceBehaviour.BlockNoseyPivot = _savedBlockNoseyPivot;
                }
                catch
                {
                    // Vehicle may already be destroyed on scene unload
                }
                _patchedBalanceBehaviour = null;
            }
        }

        private void ApplyComShift(VehicleController vc, Vector3 desiredShift)
        {
            Vector3 delta = desiredShift - _appliedComShift;
            if (delta.sqrMagnitude > 0.000001f)
            {
                vc.AdditiveDiverCM += delta;
                _appliedComShift = desiredShift;
            }
        }

        private void RestoreBalanceOverrides()
        {
            RestoreNoseyPivotFlagOnly();

            if (_appliedComShift.sqrMagnitude > 0.000001f)
            {
                if (_cachedVehicle != null)
                {
                    try
                    {
                        _cachedVehicle.AdditiveDiverCM -= _appliedComShift;
                    }
                    catch
                    {
                        // Ignore if vehicle destroyed
                    }
                }
                _appliedComShift = Vector3.zero;
            }
        }

        private void DecayBlends(float dt)
        {
            float step = _config.GetIkBlendSpeed() * dt;
            _rightBlend = Mathf.MoveTowards(_rightBlend, 0f, step);
            _leftBlend = Mathf.MoveTowards(_leftBlend, 0f, step);
        }

        private static float SmoothStep01(float x)
        {
            x = Mathf.Clamp01(x);
            return x * x * (3f - (2f * x));
        }

        private void LogStateChangeIfNeeded()
        {
            if (!_config.DebugLogging.Value || _activeFoot == _lastLoggedFoot)
            {
                return;
            }

            _lastLoggedFoot = _activeFoot;
            _log.Msg($"[Footjam] ActiveFoot={_activeFoot} intensity={_jamIntensity:F2}");
        }
    }
}
