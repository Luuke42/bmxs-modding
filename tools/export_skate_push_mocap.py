#!/usr/bin/env python3
"""
Blender 5.x extractor: converts `skateboarding_mixamo.fbx` (Mixamo 65-bone rig)
into a character-neutral, height-normalized, loop-ready JSON mocap clip
(`play/assets/mocap_skate_push.json`) for Luuke42 Play (`skaterRig.js`).

Canonical output frame (Goofy stance — Right foot planted on front bolts, Left foot pushes):
  +Z = Board forward (nose)
  +Y = World up
  +X = Board left (right-handed Three.js)
Regular stance automatically mirrors X -> -X, yaw -> -yaw, roll -> -roll, L <-> R.
"""

import json
import math
import sys
from pathlib import Path
import bpy
import mathutils


DEFAULT_FBX = Path(
    r"C:\Users\roese\.t3\userdata\attachments\6b1d0da5-097b-4180-aeb6-d864ae06064b-db376b5e-12f8-4b2c-bd37-bdef7031d898-fbx.fbx"
)
REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_JSON = REPO_ROOT / "play" / "assets" / "mocap_skate_push.json"


def smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def angle_wrap(a: float) -> float:
    while a > math.pi:
        a -= 2.0 * math.pi
    while a < -math.pi:
        a += 2.0 * math.pi
    return a


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_angle(a: float, b: float, t: float) -> float:
    return a + angle_wrap(b - a) * t


def lerp_vec(a, b, t: float):
    return [lerp(a[i], b[i], t) for i in range(len(a))]


def norm_vec(v):
    l = math.sqrt(sum(c * c for c in v))
    if l < 1e-6:
        return [0.0, 0.0, 1.0]
    return [c / l for c in v]


def main():
    fbx_path = DEFAULT_FBX
    if "--" in sys.argv:
        extra = sys.argv[sys.argv.index("--") + 1 :]
        if extra:
            fbx_path = Path(extra[0])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    mw = arm.matrix_world

    def head_pos(bone_short: str) -> mathutils.Vector:
        return mw @ arm.pose.bones["mixamorig:" + bone_short].head

    def tail_pos(bone_short: str) -> mathutils.Vector:
        return mw @ arm.pose.bones["mixamorig:" + bone_short].tail

    # 1. Measure performer reference dimensions & board forward axis at cruise frame F015
    bpy.context.scene.frame_set(15)
    bpy.context.view_layer.update()
    rf0 = head_pos("RightFoot")
    lf0 = head_pos("LeftFoot")
    hips0 = head_pos("Hips")
    l_up0 = head_pos("LeftUpLeg")
    l_kn0 = head_pos("LeftLeg")
    l_ft0 = head_pos("LeftFoot")
    l_sh0 = head_pos("LeftArm")
    l_el0 = head_pos("LeftForeArm")
    l_ha0 = head_pos("LeftHand")

    leg_len = (l_up0 - l_kn0).length + (l_kn0 - l_ft0).length
    arm_len = (l_sh0 - l_el0).length + (l_el0 - l_ha0).length
    hip_stand_y = hips0.z
    foot_rest_z = (rf0.z + lf0.z) * 0.5

    fwd_xy = mathutils.Vector((rf0.x - lf0.x, rf0.y - lf0.y, 0.0)).normalized()
    left_xy = mathutils.Vector((-fwd_xy.y, fwd_xy.x, 0.0))  # Z-up: up x fwd = left

    print(
        f"[MOCAP] leg_len={leg_len:.3f}m arm_len={arm_len:.3f}m hip_stand_y={hip_stand_y:.3f}m foot_rest_z={foot_rest_z:.3f}m"
    )

    def to_board_vec(v_world: mathutils.Vector, origin_xy: mathutils.Vector) -> mathutils.Vector:
        """Convert Blender Z-up world vector into Three.js Y-up board-local (X=left, Y=up, Z=fwd)."""
        d = v_world - origin_xy
        return mathutils.Vector((d.x * left_xy.x + d.y * left_xy.y, v_world.z, d.x * fwd_xy.x + d.y * fwd_xy.y))

    def to_board_dir(d_world: mathutils.Vector) -> mathutils.Vector:
        return mathutils.Vector(
            (d_world.x * left_xy.x + d_world.y * left_xy.y, d_world.z, d_world.x * fwd_xy.x + d_world.y * fwd_xy.y)
        )

    def sample_frame(frame_idx: int) -> dict:
        bpy.context.scene.frame_set(frame_idx)
        bpy.context.view_layer.update()

        rf = head_pos("RightFoot")
        rf_toe = head_pos("RightToeBase")
        lf = head_pos("LeftFoot")
        lf_toe = head_pos("LeftToeBase")
        hips = head_pos("Hips")
        sp2 = head_pos("Spine2")
        neck = head_pos("Neck")
        head = head_pos("Head")
        head_top = tail_pos("Head")

        l_hip = head_pos("LeftUpLeg")
        r_hip = head_pos("RightUpLeg")
        l_knee = head_pos("LeftLeg")
        r_knee = head_pos("RightLeg")
        l_sh = head_pos("LeftArm")
        r_sh = head_pos("RightArm")
        l_el = head_pos("LeftForeArm")
        r_el = head_pos("RightForeArm")
        l_ha = head_pos("LeftHand")
        r_ha = head_pos("RightHand")

        # Anchor horizontally on planted RightFoot placed at front bolts (0, 0, +0.175)
        origin_xy = mathutils.Vector((rf.x, rf.y, 0.0))

        def pt(p):
            v = to_board_vec(p, origin_xy)
            v.z += 0.175
            return v

        b_hips = pt(hips)
        b_sp2 = pt(sp2)
        b_neck = pt(neck)
        b_head = pt(head)
        b_head_top = pt(head_top)
        b_lf = pt(lf)
        b_lf_toe = pt(lf_toe)
        b_rf = pt(rf)
        b_rf_toe = pt(rf_toe)
        b_l_hip = pt(l_hip)
        b_r_hip = pt(r_hip)
        b_l_knee = pt(l_knee)
        b_r_knee = pt(r_knee)
        b_l_sh = pt(l_sh)
        b_r_sh = pt(r_sh)
        b_l_el = pt(l_el)
        b_r_el = pt(r_el)
        b_l_ha = pt(l_ha)
        b_r_ha = pt(r_ha)

        # Hips orientation from LeftUpLeg -> RightUpLeg (hip right axis)
        # In Three.js: +X is left, +Z is forward. LeftHip - RightHip points along local +X.
        hip_left_v = (b_l_hip - b_r_hip)
        hip_left_xz = mathutils.Vector((hip_left_v.x, 0.0, hip_left_v.z)).normalized()
        # Local +Z (chest forward) = local_left x up = (lx,0,lz) x (0,1,0)? Wait:
        # In Three.js right-handed: +Y x +Z = +X -> +Z = +X x +Y = (lx,0,lz) x (0,1,0) = (-lz, 0, lx)
        hip_fwd_x = -hip_left_xz.z
        hip_fwd_z = hip_left_xz.x
        hip_yaw = math.atan2(hip_fwd_x, hip_fwd_z)

        # Shoulders orientation from LeftArm -> RightArm
        sh_left_v = (b_l_sh - b_r_sh)
        sh_left_xz = mathutils.Vector((sh_left_v.x, 0.0, sh_left_v.z)).normalized()
        sh_fwd_x = -sh_left_xz.z
        sh_fwd_z = sh_left_xz.x
        sh_yaw = math.atan2(sh_fwd_x, sh_fwd_z)
        spine_twist = angle_wrap(sh_yaw - hip_yaw)

        # Torso lean (pitch forward along hip forward, roll laterally along hip left)
        torso_vec = (b_neck - b_hips)
        torso_len = max(0.25, torso_vec.length)
        torso_fwd_comp = (torso_vec.x * hip_fwd_x + torso_vec.z * hip_fwd_z) / torso_len
        torso_left_comp = (torso_vec.x * hip_left_xz.x + torso_vec.z * hip_left_xz.z) / torso_len
        torso_pitch = math.asin(max(-0.85, min(0.85, torso_fwd_comp)))
        # Roll: positive = leaning toward local -X (right) matching addLocalBoneEuler Z convention
        torso_roll = -math.asin(max(-0.65, min(0.65, torso_left_comp)))

        # Head facing & pitch from Mixamo head bone matrix
        head_bone = arm.pose.bones["mixamorig:Head"]
        head_mat = mw @ head_bone.matrix
        # Mixamo Head local +Z is face forward, +Y is head up
        head_fwd_w = (head_mat.to_3x3() @ mathutils.Vector((0.0, 0.0, 1.0))).normalized()
        head_fwd_b = to_board_dir(head_fwd_w).normalized()
        head_yaw_world = math.atan2(head_fwd_b.x, head_fwd_b.z)
        head_yaw_rel = angle_wrap(head_yaw_world - sh_yaw)
        head_pitch_world = -math.asin(max(-0.8, min(0.8, head_fwd_b.y)))

        # Foot yaw & ankle pitch
        rf_dir = (b_rf_toe - b_rf)
        plant_foot_yaw = math.atan2(rf_dir.x, rf_dir.z)

        lf_dir = (b_lf_toe - b_lf)
        push_foot_yaw = math.atan2(lf_dir.x, lf_dir.z)
        lf_horiz = max(0.03, math.hypot(lf_dir.x, lf_dir.z))
        # Positive anklePitch = toes tilted UP (dorsiflexion), negative = toes pointed DOWN (plantarflexion)
        push_ankle_pitch = math.atan2(lf_dir.y, lf_horiz) + 0.18  # +0.18 compensates ankle->toe downward rest slope

        # Knee pole directions (perpendicular from hip->foot line toward actual knee)
        def pole_dir(root_p, mid_p, end_p):
            axis = (end_p - root_p)
            al = max(1e-4, axis.length)
            axis_n = axis / al
            proj = root_p + axis_n * (mid_p - root_p).dot(axis_n)
            d = mid_p - proj
            if d.length < 1e-4:
                return [0.0, 0.1, 1.0]
            dn = d.normalized()
            return [round(dn.x, 4), round(dn.y, 4), round(dn.z, 4)]

        knee_l = pole_dir(b_l_hip, b_l_knee, b_lf)
        knee_r = pole_dir(b_r_hip, b_r_knee, b_rf)
        elbow_l = pole_dir(b_l_sh, b_l_el, b_l_ha)
        elbow_r = pole_dir(b_r_sh, b_r_el, b_r_ha)

        # Shoulder-relative hand offsets normalized by performer arm_len
        hl_rel = (b_l_ha - b_l_sh) / arm_len
        hr_rel = (b_r_ha - b_r_sh) / arm_len

        return {
            "f": frame_idx,
            "hip": [b_hips.x / leg_len, (hip_stand_y - b_hips.y) / leg_len, b_hips.z / leg_len],
            "hipYaw": hip_yaw,
            "spineTwist": spine_twist,
            "torsoPitch": torso_pitch,
            "torsoRoll": torso_roll,
            "headYawRel": head_yaw_rel,
            "headPitchWorld": head_pitch_world,
            "plantFootYaw": plant_foot_yaw,
            "pushFoot": [b_lf.x / leg_len, max(0.0, (b_lf.y - foot_rest_z)) / leg_len, b_lf.z / leg_len],
            "pushFootYaw": push_foot_yaw,
            "pushAnklePitch": max(-0.55, min(0.45, push_ankle_pitch)),
            "kneeL": knee_l,
            "kneeR": knee_r,
            "handL": [hl_rel.x, hl_rel.y, hl_rel.z],
            "handR": [hr_rel.x, hr_rel.y, hr_rel.z],
            "elbowL": elbow_l,
            "elbowR": elbow_r,
        }

    # Build ONE clean, continuous single-stroke push cycle from Cycle 2:
    # Part A (step off board -> swing forward -> asphalt contact -> drive back): F151 .. F180 (30 frames)
    # Part B (seamless 5-frame crossfade F178..F182 -> F201..F205, then step-back onto tail F206..F217)
    part_a = [sample_frame(f) for f in range(151, 183)]  # 32 frames: idx 0..31 (F151..F182)
    part_b = [sample_frame(f) for f in range(201, 218)]  # 17 frames: idx 0..16 (F201..F217)

    def blend_samples(a, b, t):
        out = {}
        for k in ("hip", "pushFoot", "handL", "handR"):
            out[k] = lerp_vec(a[k], b[k], t)
        for k in ("kneeL", "kneeR", "elbowL", "elbowR"):
            out[k] = norm_vec(lerp_vec(a[k], b[k], t))
        for k in ("hipYaw", "spineTwist", "plantFootYaw", "pushFootYaw", "headYawRel"):
            out[k] = lerp_angle(a[k], b[k], t)
        for k in ("torsoPitch", "torsoRoll", "headPitchWorld", "pushAnklePitch"):
            out[k] = lerp(a[k], b[k], t)
        return out

    # Stitch: part_a[0..26] (27 frames) + 5 crossfaded frames (part_a[27..31] <-> part_b[0..4]) + part_b[5..16] (12 frames)
    # Total = 44 frames!
    raw_frames = []
    for i in range(27):
        raw_frames.append(part_a[i])
    for i in range(5):
        t = smoothstep((i + 1) / 6.0)
        raw_frames.append(blend_samples(part_a[27 + i], part_b[i], t))
    for i in range(5, len(part_b)):
        raw_frames.append(part_b[i])

    # Normalize pushFoot Y so it smoothly transitions from deck level (at start/end)
    # down to actual asphalt level (below deck by 0.080m) during the ground drive stroke!
    n = len(raw_frames)
    min_push_y = min(fr["pushFoot"][1] for fr in raw_frames[14:30])

    cleaned = []
    for idx, fr in enumerate(raw_frames):
        u = idx / (n - 1)
        # During u in [0.22..0.72], foot is beside the board (off deck); at u=0 and u=1 it's on the deck!
        off_board = smoothstep(min(1.0, u / 0.16)) * (1.0 - smoothstep(max(0.0, (u - 0.80) / 0.20)))
        # Real asphalt height relative to deck: when off_board=1, raw floor maps to -deckHeight (0.0m ground)
        # Wait: store pushFootY as height ABOVE ASPHALT (in normalized leg_len units, where deck = 0.080 / leg_len)
        deck_norm = 0.080 / leg_len
        raw_above_floor = max(0.0, fr["pushFoot"][1] - min_push_y * 0.85)
        # When on board (off_board -> 0), height is deck_norm + raw_above_floor; when pushing beside board (off_board -> 1), lowest point touches 0.0!
        y_asphalt = (1.0 - off_board) * deck_norm + raw_above_floor
        # Slight extra knee-bend hip drop during asphalt strike (since ground is 8cm lower than the skateboard deck!)
        ground_reach_drop = off_board * max(0.0, 1.0 - y_asphalt / 0.14) * (0.045 / leg_len)

        pf = [
            round(fr["pushFoot"][0], 4),
            round(y_asphalt, 4),
            round(fr["pushFoot"][2], 4),
        ]
        hp = [
            round(fr["hip"][0], 4),
            round(fr["hip"][1] + ground_reach_drop, 4),
            round(fr["hip"][2], 4),
        ]
        cleaned.append(
            {
                "u": round(u, 4),
                "hip": hp,
                "hipYaw": round(fr["hipYaw"], 4),
                "spineTwist": round(fr["spineTwist"], 4),
                "torsoPitch": round(fr["torsoPitch"], 4),
                "torsoRoll": round(fr["torsoRoll"], 4),
                "headYawRel": round(fr["headYawRel"], 4),
                "headPitchWorld": round(fr["headPitchWorld"], 4),
                "plantFootYaw": round(fr["plantFootYaw"], 4),
                "pushFoot": pf,
                "pushFootYaw": round(fr["pushFootYaw"], 4),
                "pushAnklePitch": round(fr["pushAnklePitch"], 4),
                "kneeL": [round(x, 3) for x in fr["kneeL"]],
                "kneeR": [round(x, 3) for x in fr["kneeR"]],
                "handL": [round(x, 4) for x in fr["handL"]],
                "handR": [round(x, 4) for x in fr["handR"]],
                "elbowL": [round(x, 3) for x in fr["elbowL"]],
                "elbowR": [round(x, 3) for x in fr["elbowR"]],
            }
        )

    payload = {
        "source": "skateboarding_mixamo.fbx (Mixamo 65-bone mocap, Goofy canonical)",
        "credit": "Mocai — Skateboarding (https://mocai.ai/motions/skateboarding)",
        "stance": "goofy",
        "fps": 30,
        "refLegLen": round(leg_len, 4),
        "refArmLen": round(arm_len, 4),
        "frames": cleaned,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    print(f"[OK] Wrote {OUT_JSON} ({OUT_JSON.stat().st_size} bytes, {len(cleaned)} frames)")
    for k in (0, 8, 16, 22, 28, 34, 43):
        c = cleaned[k]
        print(
            f"  u={c['u']:.2f} hip={c['hip']} yaw={c['hipYaw']:+.2f} twist={c['spineTwist']:+.2f} "
            f"pitch={c['torsoPitch']:+.2f} pushF={c['pushFoot']} handL={c['handL']} handR={c['handR']}"
        )


if __name__ == "__main__":
    main()
