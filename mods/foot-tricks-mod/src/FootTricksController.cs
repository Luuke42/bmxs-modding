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

namespace LuukeFootTricksMod
{
    internal enum FootSide
    {
        None = 0,
        Right = 1,
        Left = 2
    }

    internal enum FootTrickType
    {
        None = 0,
        ClassicFootjam = 1,
        CancanJam = 2,
        Frontjam = 3,
        Footplant = 4
    }

    internal enum FootplantPhase
    {
        None = 0,
        Planting = 1,
        FollowThrough = 2,
        Retracting = 3
    }

    internal sealed class FootTricksController
    {
        private const float NativeWhipYieldDuration = 1.15f;
        private const float BumperExitGraceDuration = 0.16f;
        private const float DefaultWheelRadius = 0.255f;

        // Classic Footjam constants (verified baseline)
        private const float TireRearCrownRatio = 0.42f;
        private const float TireLateralOffset = 0.032f;
        private const float ClassicArcLift = 0.065f;
        private const float ClassicArcSide = 0.045f;
        private const float ClassicToePitchDeg = 28.0f;
        private const float ClassicHeelYawDeg = 12.0f;

        // Frontjam constants (in front of fork crown, clearing fork blades & bars)
        private const float FrontjamForwardRatio = 0.52f;
        private const float FrontjamLateralOffset = 0.055f;
        private const float FrontjamArcLift = 0.125f;
        private const float FrontjamArcSide = 0.245f;
        private const float FrontjamToePitchDeg = 34.0f;
        private const float FrontjamHeelYawDeg = 20.0f;

        // Cancan Jam constants (over top tube to opposite side of frame/front tire)
        private const float CancanRearCrownRatio = 0.44f;
        private const float CancanExtraUp = 0.015f;
        private const float CancanToePitchDeg = 26.0f;
        private const float CancanHeelYawDeg = 22.0f;
        private const float CancanAnkleRollDeg = 10.0f;

        // Footplant constants
        private const float FootplantAnkleHeight = 0.088f;
        private const float FootplantMidAirReach = 0.90f;
        private const float FootplantFollowThroughDuration = 0.12f;
        private const float FootplantMaxHorizontalStride = 0.68f;
        private const float FootplantMaxLegReachFromPedal = 0.92f;
        private const float FootplantToeFlareDeg = 14.0f;
        private const float FootplantPushOffToePitchDeg = 24.0f;

        private const float MaxNosePivotYawRadPerSec = 5.5f;
        private const float PoseSwitchSpeed = 10.5f;

        private readonly FootTricksConfig _config;
        private readonly MelonLogger.Instance _log;

        private FootSide _activeFoot = FootSide.None;
        private FootTrickType _activeTrick = FootTrickType.None;
        private FootSide _lastLoggedFoot = FootSide.None;
        private FootTrickType _lastLoggedTrick = FootTrickType.None;

        // Per-foot smooth blend & sticky pose trick (for clean arc retraction back to pedal)
        private float _rightBlend;
        private float _leftBlend;
        private FootTrickType _rightPoseTrick = FootTrickType.None;
        private FootTrickType _leftPoseTrick = FootTrickType.None;
        private FootTrickType _rightPrevPoseTrick = FootTrickType.None;
        private FootTrickType _leftPrevPoseTrick = FootTrickType.None;
        private float _rightPoseSwitchT = 1f;
        private float _leftPoseSwitchT = 1f;

        private float _jamIntensity;
        private Vector2 _stickInput;
        private float _nativeWhipYieldUntil = -10f;
        private float _bumperExitGraceUntil = -10f;

        // Combo edge tracking & Footplant state machine
        private bool _prevR2X;
        private bool _prevL2X;
        private bool _prevKbRightFootplant;
        private bool _prevKbLeftFootplant;
        private bool _footplantHoldLatched;
        private FootSide _footplantLatchedFoot = FootSide.None;
        private float _nextFootplantAllowedTime = -10f;

        private FootplantPhase _footplantPhase = FootplantPhase.None;
        private FootSide _footplantFoot = FootSide.None;
        private float _footplantPhaseTimer;
        private float _footplantPlantDuration = 0.11f;
        private bool _footplantPopPending;
        private Vector3 _footplantContactPoint;
        private Vector3 _footplantContactNormal = Vector3.up;
        private Vector3 _footplantLaunchOffsetFromPedal;

        // Live vehicle/rider context cache
        private VehicleController _cachedVehicle;
        private WheelPhysics _cachedFrontWheel;
        private Transform _cachedRiderRoot;
        private PlayerInputBehaviour _cachedLocalInput;
        private int _lastVehicleCacheFrame = -1;

        // Balance override state (cleanly restored whenever idle)
        private BMXBalanaceBehaviour _patchedBalanceBehaviour;
        private bool _savedAllowNoseyPivot;
        private bool _savedBlockNoseyPivot;
        private Vector3 _appliedComShift;
        private bool _kneeHintSupported = true;

        // Cached keyboard test bindings
        private readonly KeyBindingCache _kbRightFootjam = new KeyBindingCache(Key.RightBracket);
        private readonly KeyBindingCache _kbLeftFootjam = new KeyBindingCache(Key.LeftBracket);
        private readonly KeyBindingCache _kbRightCancan = new KeyBindingCache(Key.Quote);
        private readonly KeyBindingCache _kbLeftCancan = new KeyBindingCache(Key.Semicolon);
        private readonly KeyBindingCache _kbRightFrontjam = new KeyBindingCache(Key.Period);
        private readonly KeyBindingCache _kbLeftFrontjam = new KeyBindingCache(Key.Comma);
        private readonly KeyBindingCache _kbRightFootplant = new KeyBindingCache(Key.Equals);
        private readonly KeyBindingCache _kbLeftFootplant = new KeyBindingCache(Key.Minus);

        public FootTricksController(FootTricksConfig config, MelonLogger.Instance logger)
        {
            _config = config;
            _log = logger;
        }

        public bool IsAnyFootTrickActive =>
            _activeTrick != FootTrickType.None || _footplantPhase != FootplantPhase.None;

        public bool IsAnyFootBlending =>
            _rightBlend > 0.0005f || _leftBlend > 0.0005f;

        public void ResetState()
        {
            RestoreBalanceOverrides();
            _activeFoot = FootSide.None;
            _activeTrick = FootTrickType.None;
            _lastLoggedFoot = FootSide.None;
            _lastLoggedTrick = FootTrickType.None;

            _rightBlend = 0f;
            _leftBlend = 0f;
            _rightPoseTrick = FootTrickType.None;
            _leftPoseTrick = FootTrickType.None;
            _rightPrevPoseTrick = FootTrickType.None;
            _leftPrevPoseTrick = FootTrickType.None;
            _rightPoseSwitchT = 1f;
            _leftPoseSwitchT = 1f;

            _jamIntensity = 0f;
            _stickInput = Vector2.zero;

            _prevR2X = false;
            _prevL2X = false;
            _prevKbRightFootplant = false;
            _prevKbLeftFootplant = false;
            _footplantHoldLatched = false;
            _footplantLatchedFoot = FootSide.None;
            _footplantPhase = FootplantPhase.None;
            _footplantFoot = FootSide.None;
            _footplantPhaseTimer = 0f;
            _footplantPopPending = false;

            _cachedVehicle = null;
            _cachedFrontWheel = null;
            _cachedRiderRoot = null;
            _cachedLocalInput = null;
            _lastVehicleCacheFrame = -1;
        }

        public void NotifyNativeFootJamWhip()
        {
            _nativeWhipYieldUntil = Time.time + NativeWhipYieldDuration;
            if (IsAnyFootTrickActive)
            {
                if (_config.DebugLogging.Value)
                {
                    _log.Msg("[FootTricks] Yielding to native FootJamWhip.");
                }
                AbortActiveTricks();
            }
        }

        public bool ShouldSuppressLocalAccelerate(VehicleController vehicle)
        {
            if (!IsAnyFootTrickActive || vehicle == null)
            {
                return false;
            }
            return IsCachedLocalVehicle(vehicle);
        }

        public bool ShouldSuppressLocalFrontFingerBrake(VehicleController vehicle)
        {
            if ((!IsAnyFootTrickActive && !IsAnyFootBlending) || vehicle == null)
            {
                return false;
            }
            return IsCachedLocalVehicle(vehicle);
        }

        public bool ShouldSuppressLocalRearFingerBrake(VehicleController vehicle)
        {
            if ((!IsAnyFootTrickActive && !IsAnyFootBlending) || vehicle == null)
            {
                return false;
            }
            if (!IsCachedLocalVehicle(vehicle))
            {
                return false;
            }

            // Suppress rear brake on Footplant Takeoff (preserve forward speed) and Left-foot tricks (L2 is stock rear brake)
            if (_footplantPhase != FootplantPhase.None || _activeTrick == FootTrickType.Footplant)
            {
                return true;
            }
            if (_activeFoot == FootSide.Left || _leftBlend > 0.05f)
            {
                return true;
            }
            return false;
        }

        public bool ShouldSuppressLocalBrake(VehicleController vehicle)
        {
            if (!IsAnyFootTrickActive || vehicle == null)
            {
                return false;
            }
            return IsCachedLocalVehicle(vehicle);
        }

        public bool ShouldSuppressLocalBumperActions(VehicleController vehicle)
        {
            if (vehicle == null || !IsCachedLocalVehicle(vehicle))
            {
                return false;
            }
            if (_activeTrick == FootTrickType.CancanJam ||
                _activeTrick == FootTrickType.Frontjam ||
                _activeTrick == FootTrickType.Footplant ||
                _footplantPhase != FootplantPhase.None)
            {
                return true;
            }
            return Time.time < _bumperExitGraceUntil;
        }

        public bool ShouldSuppressLocalExtraLean(VehicleController vehicle)
        {
            if (vehicle == null || !IsCachedLocalVehicle(vehicle))
            {
                return false;
            }
            return _activeTrick == FootTrickType.CancanJam ||
                   _activeTrick == FootTrickType.Frontjam ||
                   Time.time < _bumperExitGraceUntil;
        }

        public bool ShouldSuppressLocalTrickMask(PlayerInputBehaviour input)
        {
            if (!IsAnyFootTrickActive || input == null)
            {
                return false;
            }
            if (_cachedLocalInput != null && input.Pointer == _cachedLocalInput.Pointer)
            {
                return true;
            }
            return input.IsLocallyControlledPlayer();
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
                AbortActiveTricks();
                _prevR2X = false;
                _prevL2X = false;
                _prevKbRightFootplant = false;
                _prevKbLeftFootplant = false;
                _footplantHoldLatched = false;
                _footplantLatchedFoot = FootSide.None;
                DecayBlends(dt);
                LogStateChangeIfNeeded();
                return;
            }

            bool frontGrounded = frontWheel.HasPhysicalContact || vc.FrontWheelGrounded();
            bool backGrounded = vc.BackWheelGrounded();
            bool anyGrounded = frontGrounded || backGrounded;
            float forwardSpeed = vc.ForwardSpeed;

            ReadFootTricksInput(
                vc,
                anyGrounded,
                forwardSpeed,
                out FootTrickType requestedTrick,
                out FootSide requestedFoot,
                out float intensity,
                out Vector2 stick,
                out bool footplantTriggered,
                out FootSide footplantSide,
                out Vector3 footplantPoint,
                out Vector3 footplantNormal);

            _stickInput = stick;

            // Advance active Footplant Takeoff state machine
            if (_footplantPhase != FootplantPhase.None)
            {
                // Allow creative takeover into Frontjam or Cancan Jam once retracting in mid-air
                if (_footplantPhase == FootplantPhase.Retracting &&
                    (requestedTrick == FootTrickType.Frontjam || requestedTrick == FootTrickType.CancanJam) &&
                    requestedFoot != FootSide.None)
                {
                    ClearFootplantStateOnly();
                    AssignActiveTrick(requestedTrick, requestedFoot, intensity);
                }
                else
                {
                    UpdateFootplantTimeline(dt);
                }
            }
            else if (footplantTriggered && footplantSide != FootSide.None)
            {
                BeginFootplant(footplantSide, footplantPoint, footplantNormal, forwardSpeed);
            }
            else
            {
                // Continuous jam tricks (Frontjam, Cancan Jam, Classic Footjam)
                if (requestedTrick == FootTrickType.None || requestedFoot == FootSide.None)
                {
                    _activeTrick = FootTrickType.None;
                    _activeFoot = FootSide.None;
                    _jamIntensity = 0f;
                }
                else
                {
                    // Keep active foot side steady if already jamming on one foot and both sides pressed
                    FootSide chosenFoot = _activeFoot != FootSide.None && _activeFoot != requestedFoot && _activeTrick == requestedTrick
                        ? _activeFoot
                        : requestedFoot;

                    AssignActiveTrick(requestedTrick, chosenFoot, intensity);
                }
            }

            if (_activeTrick == FootTrickType.CancanJam || _activeTrick == FootTrickType.Frontjam)
            {
                _bumperExitGraceUntil = Time.time + BumperExitGraceDuration;
            }

            // Prevent stock QuickHop from firing on X (buttonSouth) while any Foot Trick is engaged
            if (IsAnyFootTrickActive && _cachedLocalInput != null)
            {
                try
                {
                    if (_cachedLocalInput._quickHopPressed)
                    {
                        _cachedLocalInput._quickHopPressed = false;
                    }
                }
                catch
                {
                    // Safe fallback if local input instance transitions
                }
            }

            UpdateFootBlends(dt);

            if (!IsAnyFootTrickActive && !IsAnyFootBlending)
            {
                RestoreBalanceOverrides();
            }

            _cachedVehicle = vc;
            _cachedFrontWheel = frontWheel;

            LogStateChangeIfNeeded();
        }

        public void TickFixedUpdate()
        {
            if (!_config.IsEnabled || !TryResolveRidingContext(out VehicleController vc, out WheelPhysics frontWheel))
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

            // 1. Footplant Takeoff physics (synchronized pop impulse for chassis + seat + wheels)
            if (_footplantPhase != FootplantPhase.None)
            {
                RestoreBalanceOverrides();

                if (_footplantPhase == FootplantPhase.Planting && _footplantPopPending)
                {
                    _footplantPhaseTimer += Time.fixedDeltaTime;

                    Vector3 toContact = _footplantContactPoint - chassis.position;
                    Vector3 flatToContact = Vector3.ProjectOnPlane(toContact, _footplantContactNormal);
                    bool strideLimitReached = flatToContact.magnitude >= FootplantMaxHorizontalStride;

                    if (_footplantPhaseTimer >= _footplantPlantDuration || strideLimitReached)
                    {
                        ExecuteFootplantPop(vc, frontWheel);
                        _footplantPopPending = false;
                        _footplantPhase = FootplantPhase.FollowThrough;
                        _footplantPhaseTimer = 0f;
                    }
                }

                return;
            }

            // 2. Front-tire Jam physics (Classic Footjam, Cancan Jam, Frontjam)
            bool isJamTrick = _activeTrick == FootTrickType.ClassicFootjam ||
                              _activeTrick == FootTrickType.CancanJam ||
                              _activeTrick == FootTrickType.Frontjam;

            float activeBlend = _activeFoot == FootSide.Right
                ? _rightBlend
                : (_activeFoot == FootSide.Left ? _leftBlend : Mathf.Max(_rightBlend, _leftBlend));

            if (!isJamTrick && activeBlend <= 0.15f)
            {
                RestoreBalanceOverrides();
                return;
            }

            Rigidbody seatBody = vc.DriverSeatBody;
            float smoothBlend = SmoothStep01(activeBlend);
            float intensity = isJamTrick ? Mathf.Clamp(_jamIntensity, 0.35f, 1.0f) : 0f;
            float engage = smoothBlend * intensity;

            // Lock front wheel angular velocity once shoe contacts tread
            if (activeBlend > 0.28f && isJamTrick)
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

            // Per-trick physics tuning
            float brakeMult = 1.0f;
            float yOffsetGrounded = -0.28f;
            float yOffsetEndo = -0.52f;
            float comForward = 0.14f;
            float extraTargetPitchDeg = 0.0f;
            float pitchGainMult = 1.0f;
            float yawAuthority = 14.0f;

            if (_activeTrick == FootTrickType.Frontjam)
            {
                // Frontjam places body weight further forward over the bars for aggressive endo & nose pivot
                brakeMult = 1.18f;
                yOffsetGrounded = -0.34f;
                yOffsetEndo = -0.58f;
                comForward = 0.21f;
                extraTargetPitchDeg = 7.0f;
                pitchGainMult = 1.15f;
                yawAuthority = 15.5f;
            }
            else if (_activeTrick == FootTrickType.CancanJam)
            {
                brakeMult = 0.96f;
                yOffsetGrounded = -0.28f;
                yOffsetEndo = -0.50f;
                comForward = 0.13f;
                extraTargetPitchDeg = 1.5f;
                pitchGainMult = 1.0f;
                yawAuthority = 14.0f;
            }

            // Progressive front-tire jam braking
            float brakeForce = _config.GetBrakeStrength() * brakeMult * engage;
            float yForceOffset = (backGrounded ? yOffsetGrounded : yOffsetEndo) * engage;
            frontWheel.AddBrakeForceRealistic(brakeForce, yForceOffset);

            // Low-speed coping / flatground stall damping so quarterpipe stalls lock crisply
            Vector3 surfaceUp = vc.Normal.sqrMagnitude > 0.01f ? vc.Normal.normalized : Vector3.up;
            Vector3 planarVel = Vector3.ProjectOnPlane(chassis.velocity, surfaceUp);
            float planarSpeed = planarVel.magnitude;
            if (planarSpeed > 0.02f && planarSpeed < 1.30f)
            {
                float stallFactor = Mathf.InverseLerp(1.30f, 0.05f, planarSpeed);
                Vector3 dampAccel = -planarVel * (5.6f * stallFactor * engage);
                chassis.AddForce(dampAccel, ForceMode.Acceleration);
                if (seatBody != null)
                {
                    seatBody.AddForce(dampAccel * 0.85f, ForceMode.Acceleration);
                }
            }

            // PD-regulated forward endo pitch & balance with hard MaxEndoPitchDeg cap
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
                        15.0f + extraTargetPitchDeg + Mathf.Clamp(forwardSpeed * 3.2f, 0f, 18.0f) + (stickY * 22.0f),
                        4.0f,
                        maxPitchDeg);

                    float pitchErrDeg = targetPitchDeg - noseDownPitchDeg;
                    float pitchRateDeg = Vector3.Dot(chassis.angularVelocity, chassis.transform.right) * Mathf.Rad2Deg;

                    float pitchTorque = ((pitchErrDeg * 0.42f * pitchGainMult) - (pitchRateDeg * 0.09f)) * endoStrength * engage;
                    if (noseDownPitchDeg >= maxPitchDeg && pitchTorque > 0f)
                    {
                        pitchTorque = -Mathf.Clamp((noseDownPitchDeg - maxPitchDeg) * 0.9f, 0f, 16f);
                    }
                    pitchTorque = Mathf.Clamp(pitchTorque, -28.0f, 28.0f);

                    Vector3 localPitchVec = Vector3.right * pitchTorque;
                    chassis.AddRelativeTorque(localPitchVec, ForceMode.Acceleration);
                    if (seatBody != null)
                    {
                        seatBody.AddRelativeTorque(localPitchVec, ForceMode.Acceleration);
                    }
                }
            }

            // Rider forward center-of-mass shift during jam endo
            ApplyComShift(vc, Vector3.forward * (comForward * engage));

            // Controllable nose-pivot yaw when rear wheel lifts into endo / coping stall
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
                        Vector3 yawTorque = surfaceUp * (stickX * yawAuthority * engage);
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

            FootTrickType poseTrick = isRightFoot ? _rightPoseTrick : _leftPoseTrick;
            if (poseTrick == FootTrickType.None)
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

            Vector3 pedalPos = limb._goalPosition;
            Quaternion pedalRot = limb._goalRotation;
            float t = SmoothStep01(rawBlend);

            if (!TryComputePoseForTrick(
                    poseTrick,
                    vc,
                    frontWheel,
                    isRightFoot,
                    pedalPos,
                    pedalRot,
                    t,
                    out Vector3 finalPos,
                    out Quaternion finalRot,
                    out Vector3 kneeHintPos,
                    out float kneeHintWeight))
            {
                return;
            }

            // Smooth cross-fade when switching directly between two tricks on the SAME foot (e.g. Cancan <-> Frontjam)
            float switchT = isRightFoot ? _rightPoseSwitchT : _leftPoseSwitchT;
            FootTrickType prevTrick = isRightFoot ? _rightPrevPoseTrick : _leftPrevPoseTrick;
            if (switchT < 0.999f && prevTrick != FootTrickType.None && prevTrick != poseTrick)
            {
                if (TryComputePoseForTrick(
                        prevTrick,
                        vc,
                        frontWheel,
                        isRightFoot,
                        pedalPos,
                        pedalRot,
                        t,
                        out Vector3 prevPos,
                        out Quaternion prevRot,
                        out Vector3 prevKneePos,
                        out float prevKneeWeight))
                {
                    float s = SmoothStep01(switchT);
                    float vaultLift = Mathf.Sin(s * Mathf.PI) * 0.13f;
                    Vector3 bikeUp = vc.ChassisBody.transform.up.normalized;
                    finalPos = Vector3.Lerp(prevPos, finalPos, s) + (bikeUp * vaultLift);
                    finalRot = Quaternion.Slerp(prevRot, finalRot, s);
                    kneeHintPos = Vector3.Lerp(prevKneePos, kneeHintPos, s) + (bikeUp * (vaultLift * 0.8f));
                    kneeHintWeight = Mathf.Lerp(prevKneeWeight, kneeHintWeight, s);
                }
            }

            float posWeight = Mathf.Max(limb._finalPositionWeight, t);
            float rotWeight = Mathf.Max(limb._RotationWeight, t);

            animator.SetIKPositionWeight(goal, posWeight);
            animator.SetIKRotationWeight(goal, rotWeight);
            animator.SetIKPosition(goal, finalPos);
            animator.SetIKRotation(goal, finalRot);

            if (_kneeHintSupported && kneeHintWeight > 0.001f)
            {
                try
                {
                    AvatarIKHint kneeHint = isRightFoot ? AvatarIKHint.RightKnee : AvatarIKHint.LeftKnee;
                    animator.SetIKHintPositionWeight(kneeHint, kneeHintWeight);
                    animator.SetIKHintPosition(kneeHint, kneeHintPos);
                }
                catch
                {
                    _kneeHintSupported = false;
                }
            }
        }

        private bool TryComputePoseForTrick(
            FootTrickType trick,
            VehicleController vc,
            WheelPhysics frontWheel,
            bool isRightFoot,
            Vector3 pedalPos,
            Quaternion pedalRot,
            float t,
            out Vector3 blendedPos,
            out Quaternion blendedRot,
            out Vector3 kneeTarget,
            out float kneeWeight)
        {
            blendedPos = pedalPos;
            blendedRot = pedalRot;
            kneeTarget = pedalPos;
            kneeWeight = 0f;

            if (trick == FootTrickType.Footplant)
            {
                return TryComputeFootplantPose(
                    vc,
                    isRightFoot,
                    pedalPos,
                    pedalRot,
                    t,
                    out blendedPos,
                    out blendedRot,
                    out kneeTarget,
                    out kneeWeight);
            }

            if (!TryResolveSteeredForkFrame(
                    vc,
                    frontWheel,
                    out Vector3 wheelCenter,
                    out float wheelRadius,
                    out float steerAngleDeg,
                    out Vector3 bikeUp,
                    out Vector3 bikeForward,
                    out Vector3 bikeRight,
                    out Vector3 forkUp,
                    out Vector3 forkForward,
                    out Vector3 forkRight))
            {
                return false;
            }

            float sideSign = isRightFoot ? 1f : -1f;
            float arcSin = Mathf.Sin(t * Mathf.PI);
            Quaternion steerDelta = Quaternion.AngleAxis(steerAngleDeg, bikeUp);

            if (trick == FootTrickType.Frontjam)
            {
                // Frontjam: active foot reaches forward IN FRONT of the fork crown onto front/top-front tread
                float upDist = wheelRadius + _config.GetFrontjamOffsetUp();
                float fwdDist = (wheelRadius * FrontjamForwardRatio) + _config.GetFrontjamOffsetForward();

                Vector3 targetPos = wheelCenter
                                    + (forkUp * upDist)
                                    + (forkForward * fwdDist)
                                    + (forkRight * (sideSign * FrontjamLateralOffset));

                Quaternion heelYaw = Quaternion.AngleAxis(sideSign * -FrontjamHeelYawDeg, forkUp);
                Quaternion toePitch = Quaternion.AngleAxis(FrontjamToePitchDeg, forkRight);
                Quaternion targetRot = toePitch * heelYaw * steerDelta * pedalRot;

                // Swing wide outward & upward around fork leg / bar end so leg never clips fork blades or bars
                Vector3 arcOffset = (bikeUp * (arcSin * FrontjamArcLift)) +
                                    (forkRight * (sideSign * arcSin * FrontjamArcSide));

                blendedPos = Vector3.Lerp(pedalPos, targetPos, t) + arcOffset;
                blendedRot = Quaternion.Slerp(pedalRot, targetRot, t);

                // Knee pole routed cleanly forward-outward beside fork leg / outside handlebars
                kneeTarget = wheelCenter
                             + (bikeUp * 0.44f)
                             + (forkForward * 0.04f)
                             + (forkRight * (sideSign * 0.34f));
                kneeWeight = t * 0.86f;
                return true;
            }

            if (trick == FootTrickType.CancanJam)
            {
                // Cancan Jam: active foot swings OVER the top tube to the OPPOSITE side of the frame
                // and jams onto the front tire behind the fork crown from that opposite side
                float oppositeSign = -sideSign;
                float crossOffset = _config.GetCancanCrossOffset();
                float liftHeight = _config.GetCancanLiftHeight();

                float upDist = wheelRadius + _config.GetTireOffsetUp() + CancanExtraUp;
                float backDist = (wheelRadius * CancanRearCrownRatio) + _config.GetTireOffsetBack();

                // Blend frame-side cross-over with steered tire-side so shoe tracks steering while staying on opposite side
                Vector3 crossDir = (bikeRight + forkRight * 0.5f).normalized;
                if (crossDir.sqrMagnitude < 0.01f)
                {
                    crossDir = bikeRight;
                }

                Vector3 targetPos = wheelCenter
                                    + (forkUp * upDist)
                                    - (forkForward * backDist)
                                    + (crossDir * (oppositeSign * crossOffset));

                // Shoe approaches from opposite side: toe angled back toward tire centerline + slight sole roll onto tread
                Quaternion heelYaw = Quaternion.AngleAxis(sideSign * CancanHeelYawDeg, forkUp);
                Quaternion toePitch = Quaternion.AngleAxis(CancanToePitchDeg, forkRight);
                Quaternion ankleRoll = Quaternion.AngleAxis(oppositeSign * CancanAnkleRollDeg, forkForward);
                Quaternion targetRot = ankleRoll * toePitch * heelYaw * steerDelta * pedalRot;

                // High top-tube clearance transition arc (sin(t*pi) lift over top tube)
                Vector3 arcOffset = (bikeUp * (arcSin * liftHeight))
                                    + (bikeRight * (oppositeSign * arcSin * 0.06f));

                blendedPos = Vector3.Lerp(pedalPos, targetPos, t) + arcOffset;
                blendedRot = Quaternion.Slerp(pedalRot, targetRot, t);

                // Dedicated knee pole high & across the top tube so thigh/shin NEVER clip top tube or downtube
                kneeTarget = targetPos
                             + (bikeUp * (0.28f + (liftHeight * 0.45f)))
                             - (bikeForward * 0.24f)
                             + (bikeRight * (oppositeSign * (0.14f + (crossOffset * 0.50f))));
                kneeWeight = Mathf.Clamp01(t * 0.92f + (arcSin * 0.35f));
                return true;
            }

            // Classic Footjam (behind fork crown on active side — verified baseline)
            {
                float upDist = wheelRadius + _config.GetTireOffsetUp();
                float backDist = (wheelRadius * TireRearCrownRatio) + _config.GetTireOffsetBack();

                Vector3 targetPos = wheelCenter
                                    + (forkUp * upDist)
                                    - (forkForward * backDist)
                                    + (forkRight * (sideSign * TireLateralOffset));

                Quaternion heelYaw = Quaternion.AngleAxis(sideSign * -ClassicHeelYawDeg, forkUp);
                Quaternion toePitch = Quaternion.AngleAxis(ClassicToePitchDeg, forkRight);
                Quaternion targetRot = toePitch * heelYaw * steerDelta * pedalRot;

                Vector3 arcOffset = (bikeUp * (arcSin * ClassicArcLift)) +
                                    (forkRight * (sideSign * arcSin * ClassicArcSide));

                blendedPos = Vector3.Lerp(pedalPos, targetPos, t) + arcOffset;
                blendedRot = Quaternion.Slerp(pedalRot, targetRot, t);

                kneeTarget = targetPos + (bikeUp * 0.24f) - (forkForward * 0.14f) + (forkRight * (sideSign * 0.17f));
                kneeWeight = t * 0.65f;
                return true;
            }
        }

        private bool TryComputeFootplantPose(
            VehicleController vc,
            bool isRightFoot,
            Vector3 pedalPos,
            Quaternion pedalRot,
            float t,
            out Vector3 blendedPos,
            out Quaternion blendedRot,
            out Vector3 kneeTarget,
            out float kneeWeight)
        {
            Transform chassisTrans = vc.ChassisBody.transform;
            Vector3 bikeUp = chassisTrans.up.normalized;
            Vector3 bikeForward = chassisTrans.forward.normalized;
            Vector3 bikeRight = chassisTrans.right.normalized;
            float sideSign = isRightFoot ? 1f : -1f;

            Vector3 surfNormal = _footplantContactNormal.sqrMagnitude > 0.01f
                ? _footplantContactNormal.normalized
                : Vector3.up;

            // Surface-locked ankle position with reach clamp so leg never over-stretches at high speed
            Vector3 rawSurfaceAnkle = _footplantContactPoint + (surfNormal * FootplantAnkleHeight);
            Vector3 deltaFromPedal = rawSurfaceAnkle - pedalPos;
            float distFromPedal = deltaFromPedal.magnitude;
            if (distFromPedal > FootplantMaxLegReachFromPedal)
            {
                rawSurfaceAnkle = pedalPos + (deltaFromPedal * (FootplantMaxLegReachFromPedal / distFromPedal));
            }

            // Align shoe sole cleanly to locked ground/ramp surface normal
            Quaternion alignToSurface = Quaternion.FromToRotation(bikeUp, surfNormal);
            Quaternion toeFlare = Quaternion.AngleAxis(sideSign * FootplantToeFlareDeg, surfNormal);
            Quaternion surfaceFootRot = toeFlare * alignToSurface * pedalRot;

            if (_footplantPhase == FootplantPhase.Planting)
            {
                // Snap foot cleanly outward onto surface contact point
                float arcSin = Mathf.Sin(t * Mathf.PI);
                Vector3 outwardArc = bikeRight * (sideSign * arcSin * 0.08f);
                blendedPos = Vector3.Lerp(pedalPos, rawSurfaceAnkle, t) + outwardArc;
                blendedRot = Quaternion.Slerp(pedalRot, surfaceFootRot, t);

                // Cache relative offset for smooth liftoff follow-through
                _footplantLaunchOffsetFromPedal = chassisTrans.InverseTransformVector(rawSurfaceAnkle - pedalPos);
            }
            else if (_footplantPhase == FootplantPhase.FollowThrough)
            {
                // Foot trails off surface during liftoff with crisp plantar-flexed push-off
                float followT = Mathf.Clamp01(_footplantPhaseTimer / FootplantFollowThroughDuration);
                float smoothFollow = SmoothStep01(followT);

                Vector3 followOffset = Vector3.Lerp(
                    chassisTrans.TransformVector(_footplantLaunchOffsetFromPedal),
                    (bikeRight * (sideSign * (_config.GetFootplantSideOffset() * 0.85f))) - (bikeUp * 0.24f) - (bikeForward * 0.10f),
                    smoothFollow);

                Vector3 followPos = Vector3.Lerp(rawSurfaceAnkle, pedalPos + followOffset, smoothFollow * 0.72f);
                Vector3 clampDelta = followPos - pedalPos;
                if (clampDelta.magnitude > FootplantMaxLegReachFromPedal * 0.92f)
                {
                    followPos = pedalPos + (clampDelta.normalized * (FootplantMaxLegReachFromPedal * 0.92f));
                }

                Quaternion pushOffPitch = Quaternion.AngleAxis(FootplantPushOffToePitchDeg * smoothFollow, bikeRight);
                blendedPos = followPos;
                blendedRot = pushOffPitch * surfaceFootRot;
            }
            else
            {
                // Retracting smoothly back onto the pedal in mid-air
                Vector3 retractStartPos = pedalPos
                                          + (bikeRight * (sideSign * (_config.GetFootplantSideOffset() * 0.80f)))
                                          - (bikeUp * 0.18f)
                                          - (bikeForward * 0.08f);
                float arcSin = Mathf.Sin(t * Mathf.PI);
                Vector3 pedalClearanceArc = (bikeRight * (sideSign * arcSin * 0.07f)) + (bikeUp * (arcSin * 0.05f));

                Quaternion pushOffPitch = Quaternion.AngleAxis(FootplantPushOffToePitchDeg * t, bikeRight);
                blendedPos = Vector3.Lerp(pedalPos, retractStartPos, t) + pedalClearanceArc;
                blendedRot = Quaternion.Slerp(pedalRot, pushOffPitch * surfaceFootRot, t);
            }

            // Natural outward-forward knee pole for BMX fastplant stance
            kneeTarget = blendedPos
                         + (bikeUp * 0.34f)
                         + (bikeForward * 0.14f)
                         + (bikeRight * (sideSign * 0.24f));
            kneeWeight = t * 0.82f;
            return true;
        }

        private void BeginFootplant(FootSide side, Vector3 contactPoint, Vector3 contactNormal, float forwardSpeed)
        {
            RestoreBalanceOverrides();

            _footplantFoot = side;
            _activeFoot = side;
            _activeTrick = FootTrickType.Footplant;
            _footplantPhase = FootplantPhase.Planting;
            _footplantPhaseTimer = 0f;
            _footplantPopPending = true;
            _footplantContactPoint = contactPoint;
            _footplantContactNormal = contactNormal.sqrMagnitude > 0.01f ? contactNormal.normalized : Vector3.up;
            _footplantPlantDuration = Mathf.Clamp(0.118f - (Mathf.Max(0f, forwardSpeed) * 0.0035f), 0.075f, 0.120f);
            _footplantLaunchOffsetFromPedal = Vector3.zero;

            _footplantHoldLatched = true;
            _footplantLatchedFoot = side;
            _nextFootplantAllowedTime = Time.time + _config.GetFootplantCooldown();

            SetPoseTrickForFoot(side, FootTrickType.Footplant);
            _jamIntensity = 1.0f;

            if (_config.DebugLogging.Value)
            {
                _log.Msg($"[FootTricks] Footplant Takeoff started ({side}, speed={forwardSpeed:F2} m/s, plantDur={_footplantPlantDuration:F3}s).");
            }
        }

        private void UpdateFootplantTimeline(float dt)
        {
            if (_footplantPhase == FootplantPhase.FollowThrough)
            {
                _footplantPhaseTimer += dt;
                if (_footplantPhaseTimer >= FootplantFollowThroughDuration)
                {
                    _footplantPhase = FootplantPhase.Retracting;
                    _footplantPhaseTimer = 0f;
                }
            }
            else if (_footplantPhase == FootplantPhase.Retracting)
            {
                float footBlend = _footplantFoot == FootSide.Right ? _rightBlend : _leftBlend;
                if (footBlend <= 0.001f)
                {
                    ClearFootplantStateOnly();
                    _activeTrick = FootTrickType.None;
                    _activeFoot = FootSide.None;
                    _jamIntensity = 0f;
                }
            }
        }

        private void ExecuteFootplantPop(VehicleController vc, WheelPhysics frontWheel)
        {
            Rigidbody chassis = vc.ChassisBody;
            if (chassis == null)
            {
                return;
            }

            Transform chassisTrans = chassis.transform;
            Vector3 surfNormal = _footplantContactNormal.sqrMagnitude > 0.01f
                ? _footplantContactNormal.normalized
                : Vector3.up;

            // Blend world up (65%) + surface normal (35%) so flatground pops clean up and ramps pop naturally off the bank
            Vector3 launchUp = ((Vector3.up * 0.65f) + (surfNormal * 0.35f)).normalized;

            Vector3 forwardTangent = Vector3.ProjectOnPlane(chassisTrans.forward, surfNormal);
            if (forwardTangent.sqrMagnitude < 0.001f)
            {
                forwardTangent = chassisTrans.forward;
            }
            forwardTangent.Normalize();

            // Cancel downward velocity cleanly on mid-air bank/flatground footplants so takeoff rebounds crisply
            float currentUpSpeed = Vector3.Dot(chassis.velocity, launchUp);
            float downCancel = currentUpSpeed < 0f ? Mathf.Min(-currentUpSpeed * 0.95f, 7.5f) : 0f;

            float popSpeed = _config.GetFootplantPopImpulse();
            float fwdBoost = _config.GetFootplantForwardBoost();

            // Prevent excessive vertical stacking if already climbing a steep lip
            float effectivePop = currentUpSpeed > 1.5f
                ? Mathf.Max(popSpeed * 0.65f, popSpeed - (currentUpSpeed * 0.35f))
                : popSpeed;

            Vector3 velocityDelta = (launchUp * (downCancel + effectivePop)) + (forwardTangent * fwdBoost);

            // Apply IDENTICAL VelocityChange synchronously to chassis, driver seat, and wheels
            // so rider-to-bike joint experiences zero shock and never triggers a false bail
            chassis.AddForce(velocityDelta, ForceMode.VelocityChange);

            Rigidbody seatBody = vc.DriverSeatBody;
            if (seatBody != null && seatBody.Pointer != chassis.Pointer)
            {
                seatBody.AddForce(velocityDelta, ForceMode.VelocityChange);
            }

            var wheels = vc._wheels;
            if (wheels != null)
            {
                for (int i = 0; i < wheels.Count; i++)
                {
                    WheelPhysics wp = wheels[i];
                    if (wp == null)
                    {
                        continue;
                    }
                    Rigidbody wheelRb = wp.Rigidbody;
                    if (wheelRb != null &&
                        wheelRb.Pointer != chassis.Pointer &&
                        (seatBody == null || wheelRb.Pointer != seatBody.Pointer))
                    {
                        wheelRb.AddForce(velocityDelta, ForceMode.VelocityChange);
                    }
                }
            }
            else if (frontWheel != null && frontWheel.Rigidbody != null && frontWheel.Rigidbody.Pointer != chassis.Pointer)
            {
                frontWheel.Rigidbody.AddForce(velocityDelta, ForceMode.VelocityChange);
            }

            // Subtle authentic fastplant nose-lift (-X local) and gentle lean away from planted foot (+sideSign * Z local)
            float sideSign = _footplantFoot == FootSide.Right ? 1f : -1f;
            Vector3 launchAngularImpulse = new Vector3(-2.6f, 0f, sideSign * 1.15f);
            chassis.AddRelativeTorque(launchAngularImpulse, ForceMode.VelocityChange);
            if (seatBody != null && seatBody.Pointer != chassis.Pointer)
            {
                seatBody.AddRelativeTorque(launchAngularImpulse * 0.85f, ForceMode.VelocityChange);
            }

            // Inform BMX Streets vehicle/balance systems that a hop occurred so air balance engages cleanly
            try
            {
                vc._vehicleBalancePid?.MarkHoppedTime();
                vc.OverrideNotGroundedForTime(0.14f);
                vc.InvalidateGroundedCache();
                vc._timeAtLastJump = Time.time;
                vc._timeAtBeginJump = Time.time;
            }
            catch
            {
                // Ignore if optional vehicle internals are absent on custom vehicles
            }

            if (_config.DebugLogging.Value)
            {
                _log.Msg($"[FootTricks] Footplant pop executed ({_footplantFoot}, dV={velocityDelta.magnitude:F2} m/s).");
            }
        }

        private bool TryProbeFootplantSurface(
            VehicleController vc,
            FootSide side,
            bool anyGrounded,
            out Vector3 contactPoint,
            out Vector3 contactNormal)
        {
            contactPoint = Vector3.zero;
            contactNormal = Vector3.up;

            if (vc == null || vc.ChassisBody == null)
            {
                return false;
            }

            Transform chassisTrans = vc.ChassisBody.transform;
            Vector3 bikeUp = chassisTrans.up.normalized;
            Vector3 bikeForward = chassisTrans.forward.normalized;
            Vector3 bikeRight = chassisTrans.right.normalized;
            float sideSign = side == FootSide.Right ? 1f : -1f;
            float sideOffset = _config.GetFootplantSideOffset();

            // Probe downward/outward on the active side while filtering out bike & rider colliders
            const float startUp = 0.36f;
            float maxDist = anyGrounded ? 1.55f : (startUp + FootplantMidAirReach);
            Vector3 rayOrigin = chassisTrans.position
                                + (bikeUp * startUp)
                                + (bikeRight * (sideSign * sideOffset))
                                + (bikeForward * 0.06f);
            Vector3 rayDir = Vector3.Lerp(Vector3.down, -bikeUp, 0.55f).normalized;

            if (RaycastWorldSurface(vc, rayOrigin, rayDir, maxDist, out RaycastHit bestHit))
            {
                // For mid-air footplant, strictly verify distance below bottom-bracket/pedal plane <= 0.90m
                if (!anyGrounded && (bestHit.distance - startUp) > FootplantMidAirReach)
                {
                    return false;
                }
                contactPoint = bestHit.point;
                contactNormal = bestHit.normal.normalized;
                return true;
            }

            // Secondary closer ray in case the rider is right next to a ledge/bank edge while grounded
            if (anyGrounded)
            {
                Vector3 closerOrigin = chassisTrans.position
                                       + (bikeUp * startUp)
                                       + (bikeRight * (sideSign * (sideOffset * 0.52f)))
                                       + (bikeForward * 0.04f);
                if (RaycastWorldSurface(vc, closerOrigin, rayDir, maxDist, out RaycastHit closerHit))
                {
                    contactPoint = closerHit.point;
                    contactNormal = closerHit.normal.normalized;
                    return true;
                }

                // Final grounded fallback using vehicle wheel surface normal & contact height
                WheelPhysics refWheel = _cachedFrontWheel;
                if (refWheel != null && (refWheel.HasPhysicalContact || refWheel.HasHit))
                {
                    Vector3 n = refWheel.Normal.sqrMagnitude > 0.01f ? refWheel.Normal.normalized : Vector3.up;
                    Vector3 sideTangent = Vector3.ProjectOnPlane(bikeRight * sideSign, n);
                    if (sideTangent.sqrMagnitude < 0.001f)
                    {
                        sideTangent = bikeRight * sideSign;
                    }
                    sideTangent.Normalize();
                    Vector3 basePt = refWheel.Point.sqrMagnitude > 0.001f
                        ? refWheel.Point
                        : (chassisTrans.position - (bikeUp * 0.32f));
                    contactPoint = basePt + (sideTangent * sideOffset) - (bikeForward * 0.25f);
                    contactNormal = n;
                    return true;
                }
            }

            return false;
        }

        private bool RaycastWorldSurface(
            VehicleController vc,
            Vector3 origin,
            Vector3 direction,
            float maxDistance,
            out RaycastHit closestHit)
        {
            closestHit = default;
            var hits = Physics.RaycastAll(origin, direction, maxDistance, ~0, QueryTriggerInteraction.Ignore);
            if (hits == null || hits.Length == 0)
            {
                return false;
            }

            bool found = false;
            float bestDist = float.MaxValue;
            Transform vehicleRoot = vc.transform != null ? vc.transform.root : null;
            Transform riderRoot = _cachedRiderRoot;

            for (int i = 0; i < hits.Length; i++)
            {
                RaycastHit h = hits[i];
                Collider col = h.collider;
                if (col == null || col.isTrigger)
                {
                    continue;
                }

                Transform colTrans = col.transform;
                if (colTrans != null)
                {
                    if (vehicleRoot != null && (colTrans == vehicleRoot || colTrans.IsChildOf(vehicleRoot)))
                    {
                        continue;
                    }
                    if (riderRoot != null && (colTrans == riderRoot || colTrans.IsChildOf(riderRoot)))
                    {
                        continue;
                    }
                }

                // Require a rideable / plantable surface (flatground, banks, quarterpipe transitions, ledges)
                if (Vector3.Dot(h.normal, Vector3.up) < 0.25f)
                {
                    continue;
                }

                if (h.distance < bestDist)
                {
                    bestDist = h.distance;
                    closestHit = h;
                    found = true;
                }
            }

            return found;
        }

        private void ReadFootTricksInput(
            VehicleController vc,
            bool anyGrounded,
            float forwardSpeed,
            out FootTrickType requestedTrick,
            out FootSide requestedFoot,
            out float intensity,
            out Vector2 stick,
            out bool footplantTriggered,
            out FootSide footplantSide,
            out Vector3 footplantPoint,
            out Vector3 footplantNormal)
        {
            requestedTrick = FootTrickType.None;
            requestedFoot = FootSide.None;
            intensity = 0f;
            stick = Vector2.zero;
            footplantTriggered = false;
            footplantSide = FootSide.None;
            footplantPoint = Vector3.zero;
            footplantNormal = Vector3.up;

            bool r1Held = false;
            bool l1Held = false;
            bool r2Held = false;
            bool l2Held = false;
            bool xHeld = false;
            float r2Val = 0f;
            float l2Val = 0f;
            float threshold = _config.GetTriggerThreshold();

            Gamepad pad = Gamepad.current;
            if (pad != null)
            {
                stick = pad.leftStick.ReadValue();
                xHeld = pad.buttonSouth != null && pad.buttonSouth.isPressed;
                r1Held = pad.rightShoulder != null && pad.rightShoulder.isPressed;
                l1Held = pad.leftShoulder != null && pad.leftShoulder.isPressed;
                r2Val = pad.rightTrigger != null ? pad.rightTrigger.ReadValue() : 0f;
                l2Val = pad.leftTrigger != null ? pad.leftTrigger.ReadValue() : 0f;
                r2Held = r2Val >= threshold;
                l2Held = l2Val >= threshold;
            }

            // Track clean edge presses for R2+X / L2+X (only when shoulder is NOT pressed)
            bool r2xNow = xHeld && r2Held && !r1Held;
            bool l2xNow = xHeld && l2Held && !l1Held;
            bool r2xJustPressed = r2xNow && !_prevR2X;
            bool l2xJustPressed = l2xNow && !_prevL2X;
            _prevR2X = r2xNow;
            _prevL2X = l2xNow;

            // Release Footplant hold-latch once the latched trigger+X combo is released
            if (_footplantHoldLatched)
            {
                bool latchedStillHeld = (_footplantLatchedFoot == FootSide.Right && r2xNow) ||
                                        (_footplantLatchedFoot == FootSide.Left && l2xNow);
                if (!latchedStillHeld)
                {
                    _footplantHoldLatched = false;
                    _footplantLatchedFoot = FootSide.None;
                }
            }

            // =========================================================================
            // STRICT PRIORITY ORDER (Most buttons first so combos NEVER conflict!)
            // 1. Frontjam: R1+R2+X (Right) / L1+L2+X (Left)
            // 2. Cancan Jam: R1+X (Right) / L1+X (Left)
            // 3. Footplant Takeoff: fresh R2+X (Right) / L2+X (Left) rolling or within 0.90m air reach
            // 4. Classic Footjam: R2+X (Right) / L2+X (Left) slow/stopped/coping/high air
            // =========================================================================

            if (xHeld)
            {
                // PRIORITY 1: FRONTJAM (3 buttons)
                bool rightFrontjam = r1Held && r2Held;
                bool leftFrontjam = l1Held && l2Held;
                if (rightFrontjam || leftFrontjam)
                {
                    if (_activeFoot == FootSide.Left && leftFrontjam)
                    {
                        requestedTrick = FootTrickType.Frontjam;
                        requestedFoot = FootSide.Left;
                        intensity = ComputeTriggerIntensity(l2Val, threshold);
                        return;
                    }
                    if (rightFrontjam)
                    {
                        requestedTrick = FootTrickType.Frontjam;
                        requestedFoot = FootSide.Right;
                        intensity = ComputeTriggerIntensity(r2Val, threshold);
                        return;
                    }
                    requestedTrick = FootTrickType.Frontjam;
                    requestedFoot = FootSide.Left;
                    intensity = ComputeTriggerIntensity(l2Val, threshold);
                    return;
                }

                // PRIORITY 2: CANCAN JAM (2 buttons: R1+X / L1+X)
                if (r1Held || l1Held)
                {
                    if (_activeFoot == FootSide.Left && l1Held)
                    {
                        requestedTrick = FootTrickType.CancanJam;
                        requestedFoot = FootSide.Left;
                        intensity = 1.0f;
                        return;
                    }
                    if (r1Held)
                    {
                        requestedTrick = FootTrickType.CancanJam;
                        requestedFoot = FootSide.Right;
                        intensity = 1.0f;
                        return;
                    }
                    requestedTrick = FootTrickType.CancanJam;
                    requestedFoot = FootSide.Left;
                    intensity = 1.0f;
                    return;
                }

                // PRIORITY 3: FOOTPLANT TAKEOFF (fresh R2+X / L2+X while rolling & grounded OR mid-air within 0.90m)
                if (_footplantPhase == FootplantPhase.None &&
                    Time.time >= _nextFootplantAllowedTime &&
                    Time.time >= _bumperExitGraceUntil &&
                    (r2xJustPressed || l2xJustPressed))
                {
                    FootSide candidateSide = r2xJustPressed ? FootSide.Right : FootSide.Left;
                    bool rollingGrounded = anyGrounded && forwardSpeed >= _config.GetFootplantMinSpeed();
                    bool airborneEligible = !anyGrounded;

                    if (rollingGrounded || airborneEligible)
                    {
                        if (TryProbeFootplantSurface(vc, candidateSide, anyGrounded, out Vector3 hitPt, out Vector3 hitNrm))
                        {
                            footplantTriggered = true;
                            footplantSide = candidateSide;
                            footplantPoint = hitPt;
                            footplantNormal = hitNrm;
                            return;
                        }
                    }
                }

                // PRIORITY 4: CLASSIC FOOTJAM (R2+X / L2+X when slow/stopped, coping stall, or high airborne)
                if (r2xNow || l2xNow)
                {
                    bool rightBlockedByLatch = _footplantHoldLatched && _footplantLatchedFoot == FootSide.Right;
                    bool leftBlockedByLatch = _footplantHoldLatched && _footplantLatchedFoot == FootSide.Left;

                    bool rightClassic = r2xNow && !rightBlockedByLatch;
                    bool leftClassic = l2xNow && !leftBlockedByLatch;

                    if (_activeFoot == FootSide.Left && leftClassic)
                    {
                        requestedTrick = FootTrickType.ClassicFootjam;
                        requestedFoot = FootSide.Left;
                        intensity = ComputeTriggerIntensity(l2Val, threshold);
                        return;
                    }
                    if (rightClassic)
                    {
                        requestedTrick = FootTrickType.ClassicFootjam;
                        requestedFoot = FootSide.Right;
                        intensity = ComputeTriggerIntensity(r2Val, threshold);
                        return;
                    }
                    if (leftClassic)
                    {
                        requestedTrick = FootTrickType.ClassicFootjam;
                        requestedFoot = FootSide.Left;
                        intensity = ComputeTriggerIntensity(l2Val, threshold);
                        return;
                    }
                }
            }

            // Optional Keyboard Test Keys (distinct bindings for all 4 tricks Left & Right)
            if (_config.KeyboardTestEnabled.Value)
            {
                Keyboard kb = Keyboard.current;
                if (kb != null)
                {
                    bool rFront = _kbRightFrontjam.IsPressed(kb, _config.KeyRightFrontjam.Value);
                    bool lFront = _kbLeftFrontjam.IsPressed(kb, _config.KeyLeftFrontjam.Value);
                    bool rCancan = _kbRightCancan.IsPressed(kb, _config.KeyRightCancanJam.Value);
                    bool lCancan = _kbLeftCancan.IsPressed(kb, _config.KeyLeftCancanJam.Value);
                    bool rPlant = _kbRightFootplant.IsPressed(kb, _config.KeyRightFootplant.Value);
                    bool lPlant = _kbLeftFootplant.IsPressed(kb, _config.KeyLeftFootplant.Value);
                    bool rClassic = _kbRightFootjam.IsPressed(kb, _config.KeyRightFootjam.Value);
                    bool lClassic = _kbLeftFootjam.IsPressed(kb, _config.KeyLeftFootjam.Value);

                    bool rPlantFresh = rPlant && !_prevKbRightFootplant;
                    bool lPlantFresh = lPlant && !_prevKbLeftFootplant;
                    _prevKbRightFootplant = rPlant;
                    _prevKbLeftFootplant = lPlant;

                    if (rFront || lFront)
                    {
                        requestedTrick = FootTrickType.Frontjam;
                        requestedFoot = rFront ? FootSide.Right : FootSide.Left;
                        intensity = 1.0f;
                    }
                    else if (rCancan || lCancan)
                    {
                        requestedTrick = FootTrickType.CancanJam;
                        requestedFoot = rCancan ? FootSide.Right : FootSide.Left;
                        intensity = 1.0f;
                    }
                    else if ((rPlantFresh || lPlantFresh) &&
                             _footplantPhase == FootplantPhase.None &&
                             Time.time >= _nextFootplantAllowedTime)
                    {
                        FootSide side = rPlantFresh ? FootSide.Right : FootSide.Left;
                        if (TryProbeFootplantSurface(vc, side, anyGrounded, out Vector3 hitPt, out Vector3 hitNrm))
                        {
                            footplantTriggered = true;
                            footplantSide = side;
                            footplantPoint = hitPt;
                            footplantNormal = hitNrm;
                        }
                    }
                    else if (rClassic || lClassic)
                    {
                        requestedTrick = FootTrickType.ClassicFootjam;
                        requestedFoot = rClassic ? FootSide.Right : FootSide.Left;
                        intensity = 1.0f;
                    }

                    if ((requestedTrick != FootTrickType.None || footplantTriggered) && stick.sqrMagnitude < 0.001f)
                    {
                        float kx = (kb.dKey.isPressed ? 1f : 0f) - (kb.aKey.isPressed ? 1f : 0f);
                        float ky = (kb.wKey.isPressed ? 1f : 0f) - (kb.sKey.isPressed ? 1f : 0f);
                        stick = new Vector2(kx, ky);
                    }
                }
            }
            else
            {
                _prevKbRightFootplant = false;
                _prevKbLeftFootplant = false;
            }
        }

        private void AssignActiveTrick(FootTrickType trick, FootSide foot, float intensity)
        {
            _activeTrick = trick;
            _activeFoot = foot;
            _jamIntensity = intensity;
            SetPoseTrickForFoot(foot, trick);
        }

        private void SetPoseTrickForFoot(FootSide foot, FootTrickType newTrick)
        {
            if (foot == FootSide.Right)
            {
                if (_rightPoseTrick != newTrick)
                {
                    if (_rightBlend > 0.15f && _rightPoseTrick != FootTrickType.None)
                    {
                        _rightPrevPoseTrick = _rightPoseTrick;
                        _rightPoseSwitchT = 0f;
                    }
                    else
                    {
                        _rightPrevPoseTrick = FootTrickType.None;
                        _rightPoseSwitchT = 1f;
                    }
                    _rightPoseTrick = newTrick;
                }
            }
            else if (foot == FootSide.Left)
            {
                if (_leftPoseTrick != newTrick)
                {
                    if (_leftBlend > 0.15f && _leftPoseTrick != FootTrickType.None)
                    {
                        _leftPrevPoseTrick = _leftPoseTrick;
                        _leftPoseSwitchT = 0f;
                    }
                    else
                    {
                        _leftPrevPoseTrick = FootTrickType.None;
                        _leftPoseSwitchT = 1f;
                    }
                    _leftPoseTrick = newTrick;
                }
            }
        }

        private void UpdateFootBlends(float dt)
        {
            float baseSpeed = _config.GetIkBlendSpeed();

            float rightTarget = 0f;
            float leftTarget = 0f;
            float rightSpeed = baseSpeed;
            float leftSpeed = baseSpeed;

            if (_footplantPhase == FootplantPhase.Planting || _footplantPhase == FootplantPhase.FollowThrough)
            {
                if (_footplantFoot == FootSide.Right)
                {
                    rightTarget = 1f;
                    rightSpeed = baseSpeed * 2.3f;
                }
                else if (_footplantFoot == FootSide.Left)
                {
                    leftTarget = 1f;
                    leftSpeed = baseSpeed * 2.3f;
                }
            }
            else if (_footplantPhase == FootplantPhase.Retracting)
            {
                rightSpeed = baseSpeed * 1.15f;
                leftSpeed = baseSpeed * 1.15f;
            }
            else
            {
                rightTarget = _activeFoot == FootSide.Right ? 1f : 0f;
                leftTarget = _activeFoot == FootSide.Left ? 1f : 0f;
            }

            _rightBlend = Mathf.MoveTowards(_rightBlend, rightTarget, rightSpeed * dt);
            _leftBlend = Mathf.MoveTowards(_leftBlend, leftTarget, leftSpeed * dt);

            if (_rightPoseSwitchT < 1f)
            {
                _rightPoseSwitchT = Mathf.MoveTowards(_rightPoseSwitchT, 1f, PoseSwitchSpeed * dt);
            }
            if (_leftPoseSwitchT < 1f)
            {
                _leftPoseSwitchT = Mathf.MoveTowards(_leftPoseSwitchT, 1f, PoseSwitchSpeed * dt);
            }

            if (_rightBlend <= 0.0005f)
            {
                _rightBlend = 0f;
                if (_activeFoot != FootSide.Right && _footplantFoot != FootSide.Right)
                {
                    _rightPoseTrick = FootTrickType.None;
                    _rightPrevPoseTrick = FootTrickType.None;
                    _rightPoseSwitchT = 1f;
                }
            }

            if (_leftBlend <= 0.0005f)
            {
                _leftBlend = 0f;
                if (_activeFoot != FootSide.Left && _footplantFoot != FootSide.Left)
                {
                    _leftPoseTrick = FootTrickType.None;
                    _leftPrevPoseTrick = FootTrickType.None;
                    _leftPoseSwitchT = 1f;
                }
            }
        }

        private void DecayBlends(float dt)
        {
            float step = _config.GetIkBlendSpeed() * dt;
            _rightBlend = Mathf.MoveTowards(_rightBlend, 0f, step);
            _leftBlend = Mathf.MoveTowards(_leftBlend, 0f, step);
            if (_rightBlend <= 0.0005f)
            {
                _rightBlend = 0f;
                _rightPoseTrick = FootTrickType.None;
                _rightPrevPoseTrick = FootTrickType.None;
            }
            if (_leftBlend <= 0.0005f)
            {
                _leftBlend = 0f;
                _leftPoseTrick = FootTrickType.None;
                _leftPrevPoseTrick = FootTrickType.None;
            }
        }

        private void AbortActiveTricks()
        {
            ClearFootplantStateOnly();
            _activeTrick = FootTrickType.None;
            _activeFoot = FootSide.None;
            _jamIntensity = 0f;
            _stickInput = Vector2.zero;
            RestoreBalanceOverrides();
        }

        private void ClearFootplantStateOnly()
        {
            _footplantPhase = FootplantPhase.None;
            _footplantFoot = FootSide.None;
            _footplantPhaseTimer = 0f;
            _footplantPopPending = false;
        }

        private bool IsCachedLocalVehicle(VehicleController vehicle)
        {
            return _cachedVehicle != null && vehicle.Pointer == _cachedVehicle.Pointer;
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

            PlayerInputBehaviour localInput = null;
            if (PlayerInputBehaviour.TryGetLocalInputBehaviour(out localInput) && localInput != null)
            {
                _cachedLocalInput = localInput;
                if (localInput.IsLivePlaybackActive)
                {
                    return false;
                }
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

        private bool TryResolveSteeredForkFrame(
            VehicleController vc,
            WheelPhysics frontWheel,
            out Vector3 wheelCenter,
            out float wheelRadius,
            out float steerAngleDeg,
            out Vector3 bikeUp,
            out Vector3 bikeForward,
            out Vector3 bikeRight,
            out Vector3 forkUp,
            out Vector3 forkForward,
            out Vector3 forkRight)
        {
            Transform chassisTrans = vc.ChassisBody.transform;
            bikeUp = chassisTrans.up.normalized;
            bikeForward = chassisTrans.forward.normalized;
            bikeRight = chassisTrans.right.normalized;
            steerAngleDeg = 0f;

            Transform centerTrans = frontWheel._visualWheelCenter != null
                ? frontWheel._visualWheelCenter
                : (frontWheel._wheelBaseTrans != null ? frontWheel._wheelBaseTrans : frontWheel.transform);

            if (centerTrans == null)
            {
                wheelCenter = Vector3.zero;
                wheelRadius = DefaultWheelRadius;
                forkForward = bikeForward;
                forkRight = bikeRight;
                forkUp = bikeUp;
                return false;
            }

            wheelCenter = centerTrans.position;
            wheelRadius = frontWheel.WheelRadius > 0.10f ? frontWheel.WheelRadius : DefaultWheelRadius;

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
                forkRight = bikeRight;
            }
            forkRight.Normalize();
            forkUp = Vector3.Cross(forkForward, forkRight).normalized;
            return true;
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

        private static float ComputeTriggerIntensity(float triggerValue, float threshold)
        {
            float normalized = Mathf.InverseLerp(threshold * 0.5f, 1.0f, triggerValue);
            return Mathf.Clamp(normalized, 0.35f, 1.0f);
        }

        private static float SmoothStep01(float x)
        {
            x = Mathf.Clamp01(x);
            return x * x * (3f - (2f * x));
        }

        private void LogStateChangeIfNeeded()
        {
            if (!_config.DebugLogging.Value)
            {
                return;
            }
            if (_activeFoot == _lastLoggedFoot && _activeTrick == _lastLoggedTrick)
            {
                return;
            }

            _lastLoggedFoot = _activeFoot;
            _lastLoggedTrick = _activeTrick;
            _log.Msg($"[FootTricks] Trick={_activeTrick} Foot={_activeFoot} intensity={_jamIntensity:F2}");
        }

        private sealed class KeyBindingCache
        {
            private string _cachedName;
            private Key _cachedKey;

            public KeyBindingCache(Key defaultKey)
            {
                _cachedKey = defaultKey;
            }

            public bool IsPressed(Keyboard kb, string configuredName)
            {
                string name = configuredName ?? string.Empty;
                if (!string.Equals(name, _cachedName, StringComparison.Ordinal))
                {
                    _cachedName = name;
                    if (!Enum.TryParse(name.Trim(), true, out _cachedKey))
                    {
                        _cachedKey = Key.None;
                    }
                }

                if (_cachedKey == Key.None)
                {
                    return false;
                }

                KeyControl ctrl = kb[_cachedKey];
                return ctrl != null && ctrl.isPressed;
            }
        }
    }
}
