"""
Convert and split the two user-provided CC-BY-4.0 BMX models into clean,
articulated, lightweight glTF (.glb) assets aligned to BIKE_SPECS.BMX:

  1. play/assets/bmx_pivotal_seat.glb  -- Sculpted Fat Pivotal BMX Seat + post
     Derived from "Bike" by wanderer (CC-BY-4.0)
  2. play/assets/bmx_streetpro.glb     -- Articulated Street Pro 20" BMX parts
     Derived from "BMX" by leandrodelsanto (CC-BY-4.0)
  3. play/assets/bmx_wanderer.glb      -- Articulated Wanderer Street BMX parts
     Derived from "Bike" by wanderer (CC-BY-4.0)

Target coordinate system (Three.js / glTF Y-up, +Z forward):
  In Blender Z-up BEFORE glTF export (export_yup=True maps Blender (x, y, z) -> glTF (x, z, -y)):
    - glTF +X = Blender +X (left of bike)
    - glTF +Y = Blender +Z (up)
    - glTF +Z = Blender -Y (forward!)
  BIKE_SPECS.BMX anchors (glTF Y-up):
    - wheelRadius = 0.262 m (tire bottom flush at Y = 0.000 m)
    - rearZ       = -0.3550 m  -> Blender Y = +0.3550 m
    - frontZ      = +0.5840 m  -> Blender Y = -0.5840 m
    - htOrigin    = (0, 0.5730, 0.4380) -> Blender (0, -0.4380, 0.5730)
    - bbPos       = (0, 0.3240, -0.0153) -> Blender (0, +0.0153, 0.3240)
    - seatClamp   = (0, 0.5350, -0.1089) -> Blender (0, +0.1089, 0.5350)
"""

import os
import math
import bpy
import bmesh
import mathutils

REPO_ROOT = r"C:\Users\roese\Documents\Modding\bmxs-modding"
OUT_DIR = os.path.join(REPO_ROOT, "play", "assets")
PREVIEW_DIR = r"C:\Users\roese\.t3\userdata\providers\antigravity\ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32\antigravity-acp\brain\ac99dd1e-a3e3-424b-a031-05dd0d973826\scratch\bmx_exports_preview"

WANDERER_SRC = r"C:\Users\roese\.t3\userdata\attachments\6b1d0da5-097b-4180-aeb6-d864ae06064b-40da205d-de04-4d0a-888e-0c078eaa3785-glb.glb"
LEANDRO_SRC = r"C:\Users\roese\.t3\userdata\attachments\6b1d0da5-097b-4180-aeb6-d864ae06064b-d4f852c0-253a-4110-b857-5a83886e728f-glb.glb"

os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(PREVIEW_DIR, exist_ok=True)

# BIKE_SPECS.BMX target coordinates in Blender Z-up (front = -Y, up = +Z)
TARGET_WHEEL_R = 0.262
TARGET_REAR_Y = 0.3550
TARGET_FRONT_Y = -0.5840
TARGET_WHEELBASE = TARGET_REAR_Y - TARGET_FRONT_Y  # 0.9390 m
TARGET_HT_Y = -0.4380
TARGET_HT_Z = 0.5730
TARGET_BB_Y = 0.0153
TARGET_BB_Z = 0.3240
TARGET_SEAT_Y = 0.1089
TARGET_SEAT_Z = 0.5350


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, rgba, metallic=0.1, roughness=0.45):
    m = bpy.data.materials.new(name=name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return m


def extract_islands(obj):
    """Return list of (bm_island_vert_indices, bbox_min, bbox_max, center, mat_name) from obj in world coords."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    mat_name = obj.data.materials[0].name if obj.data.materials and obj.data.materials[0] else ""

    visited = set()
    islands = []
    for v in bm.verts:
        if v.index in visited:
            continue
        stack = [v]
        visited.add(v.index)
        v_indices = []
        xs, ys, zs = [], [], []
        while stack:
            cur = stack.pop()
            v_indices.append(cur.index)
            co = cur.co
            xs.append(co.x)
            ys.append(co.y)
            zs.append(co.z)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in visited:
                    visited.add(ov.index)
                    stack.append(ov)
        mn = mathutils.Vector((min(xs), min(ys), min(zs)))
        mx = mathutils.Vector((max(xs), max(ys), max(zs)))
        ctr = (mn + mx) * 0.5
        islands.append((v_indices, mn, mx, ctr, mat_name))
    return bm, islands


def build_mesh_from_buckets(buckets, mat_map, decimate_map):
    """Create Blender mesh objects from {bucket_name: [(verts, faces), ...]}."""
    created = {}
    for bname, chunks in buckets.items():
        if not chunks:
            continue
        bm_out = bmesh.new()
        for verts, faces in chunks:
            vmap = {}
            for vi, co in verts:
                vmap[vi] = bm_out.verts.new(co)
            for f_vs in faces:
                try:
                    bm_out.faces.new([vmap[vi] for vi in f_vs])
                except ValueError:
                    pass
        if len(bm_out.verts) == 0:
            bm_out.free()
            continue
        bmesh.ops.remove_doubles(bm_out, verts=bm_out.verts, dist=0.0004)
        mesh = bpy.data.meshes.new(bname)
        bm_out.to_mesh(mesh)
        bm_out.free()
        for p in mesh.polygons:
            p.use_smooth = True
        obj = bpy.data.objects.new(bname, mesh)
        bpy.context.collection.objects.link(obj)
        if bname in mat_map:
            obj.data.materials.append(mat_map[bname])

        # Decimate heavy parts cleanly to keep GLBs fast & crisp (~1.0-1.5 MB)
        target_faces = decimate_map.get(bname, 0)
        if target_faces > 0 and len(obj.data.polygons) > target_faces:
            ratio = max(0.08, min(0.95, target_faces / float(len(obj.data.polygons))))
            mod = obj.modifiers.new(name="Decimate", type='DECIMATE')
            mod.ratio = ratio
            mod.use_collapse_triangulate = True
            bpy.context.view_layer.objects.active = obj
            obj.select_set(True)
            bpy.ops.object.modifier_apply(modifier=mod.name)
            obj.select_set(False)
            for p in obj.data.polygons:
                p.use_smooth = True

        created[bname] = obj
    return created


def collect_island_geom(bm, v_indices_set, transform_fn):
    verts = []
    for vi in v_indices_set:
        verts.append((vi, transform_fn(bm.verts[vi].co)))
    faces = []
    for f in bm.faces:
        if all(v.index in v_indices_set for v in f.verts):
            faces.append([v.index for v in f.verts])
    return verts, faces


def export_glb(objects, filepath):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(
        filepath=filepath,
        export_format='GLB',
        use_selection=True,
        export_yup=True,
        export_normals=True,
        export_texcoords=True,
        export_materials='EXPORT',
        export_apply=True,
    )
    size_kb = os.path.getsize(filepath) / 1024.0
    total_v = sum(len(o.data.vertices) for o in objects if o.type == 'MESH')
    total_f = sum(len(o.data.polygons) for o in objects if o.type == 'MESH')
    print(f"EXPORTED {os.path.basename(filepath):26s} | {size_kb:7.1f} KB | {total_v:6d} verts | {total_f:6d} tris | parts={[o.name for o in objects]}")


def render_preview(objects, img_path, cam_pos=(1.9, -0.7, 0.85), target=(0.0, -0.1, 0.45)):
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 960
    scene.render.resolution_y = 640
    scene.render.filepath = img_path

    # Clean studio lighting
    world = bpy.data.worlds.new("PreviewWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.14, 0.16, 0.20, 1.0)
        bg.inputs[1].default_value = 1.1
    scene.world = world

    light_data = bpy.data.lights.new(name="KeyLight", type='SUN')
    light_data.energy = 3.2
    light_obj = bpy.data.objects.new(name="KeyLight", object_data=light_data)
    light_obj.rotation_euler = (math.radians(50), math.radians(15), math.radians(35))
    bpy.context.collection.objects.link(light_obj)

    fill_data = bpy.data.lights.new(name="FillLight", type='AREA')
    fill_data.energy = 120.0
    fill_data.size = 3.0
    fill_obj = bpy.data.objects.new(name="FillLight", object_data=fill_data)
    fill_obj.location = (-2.0, -1.5, 1.8)
    bpy.context.collection.objects.link(fill_obj)

    cam_data = bpy.data.cameras.new(name="Cam")
    cam_data.lens = 50
    cam_obj = bpy.data.objects.new(name="Cam", object_data=cam_data)
    cam_obj.location = cam_pos
    direction = mathutils.Vector(target) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    bpy.ops.render.render(write_still=True)


# =============================================================================
# 1. EXPORT SCULPTED FAT PIVOTAL SEAT (play/assets/bmx_pivotal_seat.glb)
# =============================================================================
def build_pivotal_seat():
    print("\n--- Building play/assets/bmx_pivotal_seat.glb ---")
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=WANDERER_SRC)
    bpy.context.view_layer.update()

    saddle_obj = bpy.data.objects.get("Object_6")
    if saddle_obj is None:
        raise RuntimeError("Object_6 (saddle) not found in bike.glb!")

    bm = bmesh.new()
    bm.from_mesh(saddle_obj.data)
    bm.transform(saddle_obj.matrix_world)

    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    min_z = min(zs)
    sx_src = max(xs) - min(xs)
    sy_src = max(ys) - min(ys)
    sz_src = max(zs) - min(zs)

    # Real Fat Pivotal BMX Saddle dimensions:
    # width = 0.136 m (X), length = 0.228 m (Y), thickness = 0.070 m (Z)
    # In bike.glb front is -Y, so saddle nose already points toward -Y (+Z in glTF).
    scale_x = 0.136 / sx_src
    scale_y = 0.228 / sy_src
    scale_z = 0.070 / sz_src

    for v in bm.verts:
        v.co.x = (v.co.x - cx) * scale_x
        v.co.y = (v.co.y - cy) * scale_y
        v.co.z = (v.co.z - min_z) * scale_z + 0.008

    # Find exact surface Z near center (|x|<0.025, |y|<0.025) so pivotal patch & post sit 100% flush
    mid_zs = [v.co.z for v in bm.verts if abs(v.co.x) < 0.028 and abs(v.co.y) < 0.028]
    top_center_z = max(mid_zs) if mid_zs else 0.056
    bot_center_z = min(mid_zs) if mid_zs else 0.020

    reset_scene()
    mesh = bpy.data.meshes.new("BMX_PivotalSeat")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True

    seat_obj = bpy.data.objects.new("BMX_PivotalSeat", mesh)
    bpy.context.collection.objects.link(seat_obj)

    mat_cover = make_mat("PivotalCover", (0.12, 0.11, 0.11, 1.0), metallic=0.04, roughness=0.72)
    seat_obj.data.materials.append(mat_cover)

    # Sculpted Pivotal Seatpost seated deeply INSIDE saddle shell (zero gap!) + machined pivotal cradle
    post_bot = -0.048
    post_top = bot_center_z + 0.018
    post_len = post_top - post_bot
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.0127, depth=post_len, location=(0, 0.006, 0.5 * (post_bot + post_top)))
    post_obj = bpy.context.active_object
    post_obj.name = "BMX_PivotalPost"
    post_obj.rotation_euler = (math.radians(-14), 0, 0)
    for p in post_obj.data.polygons:
        p.use_smooth = True
    mat_post = make_mat("PivotalPost", (0.14, 0.14, 0.16, 1.0), metallic=0.72, roughness=0.34)
    post_obj.data.materials.append(mat_post)

    out_path = os.path.join(OUT_DIR, "bmx_pivotal_seat.glb")
    export_glb([seat_obj, post_obj], out_path)
    render_preview(
        [seat_obj, post_obj],
        os.path.join(PREVIEW_DIR, "pivotal_seat_preview.png"),
        cam_pos=(0.32, -0.24, 0.18),
        target=(0.0, 0.0, 0.03),
    )


# =============================================================================
# 2. EXPORT STREET PRO 20" BMX (from leandrodelsanto bmx.glb)
# =============================================================================
def build_streetpro():
    print("\n--- Building play/assets/bmx_streetpro.glb ---")
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=LEANDRO_SRC)
    bpy.context.view_layer.update()

    # Exact source geometry metrics (from inspection):
    # Front wheel center: Y = -0.360, Z = 0.212, R = 0.207
    # Rear wheel center:  Y = +0.366, Z = 0.212, R = 0.207
    # Scale uniform so wheel radius -> 0.262 m: s = 0.262 / 0.207 = 1.2657
    # Then scale Y slightly (1.022) so rear axle lands at +0.3550 and front axle at -0.5840!
    src_fw_y, src_fw_z = -0.360, 0.212
    src_rw_y, src_rw_z = 0.366, 0.212
    src_r = 0.207
    s_xz = TARGET_WHEEL_R / src_r  # 1.2657
    src_wb = src_rw_y - src_fw_y   # 0.726
    s_y = TARGET_WHEELBASE / src_wb  # 1.2934 (only 2.1% stretch vs s_xz - wheels remain round if wheel parts use s_xz!)

    def xf_frame(co):
        x = co.x * s_xz
        y = TARGET_REAR_Y + (co.y - src_rw_y) * s_y
        z = (co.z - (src_rw_z - src_r)) * s_xz
        return mathutils.Vector((x, y, z))

    def xf_front_wheel(co):
        # Centered cleanly at (0, 0, 0) = front axle, perfectly circular with s_xz!
        x = co.x * s_xz
        y = (co.y - src_fw_y) * s_xz
        z = (co.z - src_fw_z) * s_xz
        return mathutils.Vector((x, y, z))

    def xf_rear_wheel(co):
        # Centered cleanly at (0, 0, 0) = rear axle, perfectly circular with s_xz!
        x = co.x * s_xz
        y = (co.y - src_rw_y) * s_xz
        z = (co.z - src_rw_z) * s_xz
        return mathutils.Vector((x, y, z))

    def xf_fork_bars(co):
        # Map headtube & front end smoothly so front axle hits exact TARGET_FRONT_Y and Z=TARGET_WHEEL_R
        x = co.x * s_xz
        y = TARGET_FRONT_Y + (co.y - src_fw_y) * s_xz
        z = (co.z - (src_fw_z - src_r)) * s_xz
        return mathutils.Vector((x, y, z))

    buckets = {
        "SP_Frame": [],
        "SP_Fork": [],
        "SP_Stem": [],
        "SP_Bars": [],
        "SP_Grips": [],
        "SP_Seat": [],
        "SP_FrontWheel": [],
        "SP_RearWheel": [],
    }

    for obj in list(bpy.data.objects):
        if obj.type != 'MESH':
            continue
        bm, islands = extract_islands(obj)
        for v_idx, mn, mx, ctr, mname in islands:
            if len(v_idx) < 8:
                continue
            vset = set(v_idx)
            # Object_4 is pure QUADRO (frame)
            if obj.name == "Object_4":
                buckets["SP_Frame"].append(collect_island_geom(bm, vset, xf_frame))
                continue

            # Classify Object_5 / Object_6 islands spatially in source coords
            # 1. Handlebar grips (outermost X at bar height Z > 0.66)
            if ctr.z > 0.66 and abs(ctr.x) > 0.145:
                buckets["SP_Grips"].append(collect_island_geom(bm, vset, xf_fork_bars))
            # 2. Handlebars (Z > 0.545, Y < -0.15)
            elif ctr.z > 0.545 and ctr.y < -0.14:
                buckets["SP_Bars"].append(collect_island_geom(bm, vset, xf_fork_bars))
            # 3. Stem & headset top (Z in 0.505..0.585, Y in -0.31..-0.18, |X| < 0.06)
            elif 0.505 <= ctr.z <= 0.585 and -0.31 <= ctr.y <= -0.18 and abs(ctr.x) < 0.065:
                buckets["SP_Stem"].append(collect_island_geom(bm, vset, xf_fork_bars))
            # 4. Seat & seatpost (Y in 0.07..0.28, Z > 0.39)
            elif 0.07 <= ctr.y <= 0.28 and ctr.z > 0.39:
                buckets["SP_Seat"].append(collect_island_geom(bm, vset, xf_frame))
            # 5. Front fork blades & crown (Y < -0.22, Z > 0.22, connects headtube to front axle; exclude wheel spokes/tire)
            elif ctr.y < -0.22 and mx.z > 0.37 and mn.z > 0.17 and (mx.y - mn.y) < 0.16 and (mx.z - mn.z) < 0.34:
                buckets["SP_Fork"].append(collect_island_geom(bm, vset, xf_fork_bars))
            # 6. Front wheel (near front axle (-0.360, 0.212), strictly within tire/hub width |X| < 0.046)
            elif math.hypot(ctr.y - src_fw_y, ctr.z - src_fw_z) < 0.220 and abs(ctr.x) < 0.046 and mx.z < 0.435:
                buckets["SP_FrontWheel"].append(collect_island_geom(bm, vset, xf_front_wheel))
            # 7. Rear wheel (near rear axle (+0.366, 0.212), exclude crank arm at |X| > 0.046 or Y < 0.145)
            elif math.hypot(ctr.y - src_rw_y, ctr.z - src_rw_z) < 0.220 and abs(ctr.x) < 0.046 and mn.y > 0.145 and mx.z < 0.435:
                buckets["SP_RearWheel"].append(collect_island_geom(bm, vset, xf_rear_wheel))
            # 8. Skip cranks/pedals/chain/sprocket (bmxBike.js drives articulated rotating cranks + pedals!)
        bm.free()

    reset_scene()
    mat_map = {
        "SP_Frame": make_mat("SP_Frame", (0.14, 0.45, 0.85, 1.0), metallic=0.55, roughness=0.28),
        "SP_Fork": make_mat("SP_Fork", (0.10, 0.10, 0.12, 1.0), metallic=0.65, roughness=0.32),
        "SP_Stem": make_mat("SP_Stem", (0.85, 0.55, 0.10, 1.0), metallic=0.80, roughness=0.25),
        "SP_Bars": make_mat("SP_Bars", (0.10, 0.10, 0.12, 1.0), metallic=0.60, roughness=0.32),
        "SP_Grips": make_mat("SP_Grips", (0.08, 0.08, 0.09, 1.0), metallic=0.02, roughness=0.88),
        "SP_Seat": make_mat("SP_Seat", (0.12, 0.11, 0.11, 1.0), metallic=0.05, roughness=0.75),
        "SP_FrontWheel": make_mat("SP_FrontWheel", (0.11, 0.11, 0.13, 1.0), metallic=0.10, roughness=0.74),
        "SP_RearWheel": make_mat("SP_RearWheel", (0.11, 0.11, 0.13, 1.0), metallic=0.10, roughness=0.74),
    }
    decimate_map = {
        "SP_Frame": 7000,
        "SP_Fork": 3500,
        "SP_Stem": 1800,
        "SP_Bars": 3500,
        "SP_Grips": 2000,
        "SP_Seat": 2500,
        "SP_FrontWheel": 9000,
        "SP_RearWheel": 9000,
    }
    created = build_mesh_from_buckets(buckets, mat_map, decimate_map)

    # Shift SP_Seat origin so it sits cleanly in seatHolder local space,
    # Wait: keep SP_Seat in bike space OR center it? Keeping SP_FrontWheel & SP_RearWheel centered at (0,0,0)
    # and all frame/fork/bars/seat parts in bike space makes mounting trivial (wheels mount into fw/rw groups,
    # frame mounts into chassis.inner, fork/stem/bars/grips mount into barGrp)!
    objs = list(created.values())
    out_path = os.path.join(OUT_DIR, "bmx_streetpro.glb")
    export_glb(objs, out_path)

    # Temporarily place wheels at their axle positions for the preview render!
    if "SP_FrontWheel" in created:
        created["SP_FrontWheel"].location = (0, TARGET_FRONT_Y, TARGET_WHEEL_R)
    if "SP_RearWheel" in created:
        created["SP_RearWheel"].location = (0, TARGET_REAR_Y, TARGET_WHEEL_R)
    render_preview(
        objs,
        os.path.join(PREVIEW_DIR, "streetpro_preview.png"),
        cam_pos=(1.95, -0.55, 0.72),
        target=(0.0, -0.10, 0.44),
    )


# =============================================================================
# 3. EXPORT WANDERER STREET BMX (from wanderer bike.glb)
# =============================================================================
def build_wanderer():
    print("\n--- Building play/assets/bmx_wanderer.glb ---")
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=WANDERER_SRC)
    bpy.context.view_layer.update()

    # Exact source metrics from bike.glb inspection:
    # Front wheel: Y in (-2.329, -0.903) -> center Y = -1.616, Z = 0.718, R = 0.714
    # Rear wheel:  Y in ( 0.066,  1.491) -> center Y = +0.778, Z = 0.736, R = 0.714
    src_fw_y, src_fw_z = -1.616, 0.718
    src_rw_y, src_rw_z = 0.778, 0.736
    src_r = 0.714
    s_xz = TARGET_WHEEL_R / src_r        # 0.36695
    src_wb = src_rw_y - src_fw_y         # 2.394
    s_y = TARGET_WHEELBASE / src_wb      # 0.39223

    def xf_frame(co):
        x = co.x * s_xz
        y = TARGET_REAR_Y + (co.y - src_rw_y) * s_y
        z = (co.z - (src_rw_z - src_r)) * s_xz
        return mathutils.Vector((x, y, z))

    def xf_fork_bars(co):
        x = co.x * s_xz
        y = TARGET_FRONT_Y + (co.y - src_fw_y) * s_xz
        z = (co.z - (src_fw_z - src_r)) * s_xz
        return mathutils.Vector((x, y, z))

    def xf_front_wheel(co):
        x = co.x * s_xz
        y = (co.y - src_fw_y) * s_xz
        z = (co.z - src_fw_z) * s_xz
        return mathutils.Vector((x, y, z))

    def xf_rear_wheel(co):
        x = co.x * s_xz
        y = (co.y - src_rw_y) * s_xz
        z = (co.z - src_rw_z) * s_xz
        return mathutils.Vector((x, y, z))

    buckets = {
        "WN_Frame": [],
        "WN_Fork": [],
        "WN_Stem": [],
        "WN_Bars": [],
        "WN_Grips": [],
        "WN_Seat": [],
        "WN_FrontWheel": [],
        "WN_RearWheel": [],
    }

    for obj in list(bpy.data.objects):
        if obj.type != 'MESH':
            continue
        # Skip Object_2 (59k chain links) & Object_3 (sprocket) -> bmxBike.js drives articulated drivetrain!
        if obj.name in ("Object_2", "Object_3"):
            continue
        bm, islands = extract_islands(obj)
        for v_idx, mn, mx, ctr, mname in islands:
            if len(v_idx) < 8:
                continue
            vset = set(v_idx)
            if obj.name == "Object_6":
                buckets["WN_Seat"].append(collect_island_geom(bm, vset, xf_frame))
                continue

            if obj.name == "Object_5":
                # Main frame + fork blades (fork blades have min Y < -1.35 and max Z < 1.52)
                if mn.y < -1.35 and mx.z < 1.52 and ctr.y < -1.33:
                    buckets["WN_Fork"].append(collect_island_geom(bm, vset, xf_fork_bars))
                else:
                    buckets["WN_Frame"].append(collect_island_geom(bm, vset, xf_frame))
                continue

            if obj.name == "Object_7":
                # Tires + grips
                if ctr.z > 2.2:
                    buckets["WN_Grips"].append(collect_island_geom(bm, vset, xf_fork_bars))
                elif ctr.y < -0.5:
                    buckets["WN_FrontWheel"].append(collect_island_geom(bm, vset, xf_front_wheel))
                else:
                    buckets["WN_RearWheel"].append(collect_island_geom(bm, vset, xf_rear_wheel))
                continue

            if obj.name == "Object_4":
                # Bars, Stem, Rims/Spokes/Hubs, Cranks/Pedals
                if ctr.z > 1.92:
                    buckets["WN_Bars"].append(collect_island_geom(bm, vset, xf_fork_bars))
                elif ctr.z > 1.68 and ctr.y < -0.95:
                    buckets["WN_Stem"].append(collect_island_geom(bm, vset, xf_fork_bars))
                elif ctr.y < -0.85 and ctr.z < 1.45 and abs(ctr.x) < 0.14:
                    buckets["WN_FrontWheel"].append(collect_island_geom(bm, vset, xf_front_wheel))
                elif ctr.y > 0.12 and ctr.z < 1.48 and abs(ctr.x) < 0.14 and mn.y > 0.02:
                    buckets["WN_RearWheel"].append(collect_island_geom(bm, vset, xf_rear_wheel))
                elif ctr.z > 1.35 and ctr.y > -0.25 and ctr.y < 0.45:
                    buckets["WN_Seat"].append(collect_island_geom(bm, vset, xf_frame))
                # Skip cranks & pedals (abs(ctr.x) > 0.16 around Y=-0.6..0.5, Z=0.72..0.85)
        bm.free()

    reset_scene()
    mat_map = {
        "WN_Frame": make_mat("WN_Frame", (0.78, 0.16, 0.14, 1.0), metallic=0.55, roughness=0.28),
        "WN_Fork": make_mat("WN_Fork", (0.10, 0.10, 0.12, 1.0), metallic=0.65, roughness=0.32),
        "WN_Stem": make_mat("WN_Stem", (0.85, 0.55, 0.10, 1.0), metallic=0.80, roughness=0.25),
        "WN_Bars": make_mat("WN_Bars", (0.10, 0.10, 0.12, 1.0), metallic=0.60, roughness=0.32),
        "WN_Grips": make_mat("WN_Grips", (0.08, 0.08, 0.09, 1.0), metallic=0.02, roughness=0.88),
        "WN_Seat": make_mat("WN_Seat", (0.12, 0.11, 0.11, 1.0), metallic=0.05, roughness=0.75),
        "WN_FrontWheel": make_mat("WN_FrontWheel", (0.11, 0.11, 0.13, 1.0), metallic=0.10, roughness=0.74),
        "WN_RearWheel": make_mat("WN_RearWheel", (0.11, 0.11, 0.13, 1.0), metallic=0.10, roughness=0.74),
    }
    decimate_map = {
        "WN_Frame": 7000,
        "WN_Fork": 3000,
        "WN_Stem": 1500,
        "WN_Bars": 3000,
        "WN_Grips": 2000,
        "WN_Seat": 1600,
        "WN_FrontWheel": 9000,
        "WN_RearWheel": 9000,
    }
    created = build_mesh_from_buckets(buckets, mat_map, decimate_map)
    objs = list(created.values())
    out_path = os.path.join(OUT_DIR, "bmx_wanderer.glb")
    export_glb(objs, out_path)

    if "WN_FrontWheel" in created:
        created["WN_FrontWheel"].location = (0, TARGET_FRONT_Y, TARGET_WHEEL_R)
    if "WN_RearWheel" in created:
        created["WN_RearWheel"].location = (0, TARGET_REAR_Y, TARGET_WHEEL_R)
    render_preview(
        objs,
        os.path.join(PREVIEW_DIR, "wanderer_preview.png"),
        cam_pos=(1.95, -0.55, 0.72),
        target=(0.0, -0.10, 0.44),
    )


if __name__ == "__main__":
    build_pivotal_seat()
    build_streetpro()
    build_wanderer()
    print("\nALL CC-BY BMX ASSETS EXPORTED SUCCESSFULLY!")
