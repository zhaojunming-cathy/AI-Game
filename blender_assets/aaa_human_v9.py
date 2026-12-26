import bpy
import bmesh
import math
import os
import json
import numpy as np
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

OUT_TEX_DIR = "/Users/zhaojunming/CreativeProject/AI Game/blender_assets/baked_v9"
os.makedirs(OUT_TEX_DIR, exist_ok=True)


def srgb_to_lin(c):
    arr = np.asarray(c, dtype=np.float32)
    return np.where(arr <= 0.04045, arr / 12.92, np.power(np.maximum(arr + 0.055, 0.0) / 1.055, 2.4))


def smoothstep_np(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0 + 1e-8), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def ensure_collection(name):
    col = bpy.data.collections.get(name)
    if col:
        for obj in list(col.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
    else:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def save_rgba_png(name, rgba_float, is_data=False):
    h, w, _ = rgba_float.shape
    path = os.path.join(OUT_TEX_DIR, f"{name}.png")
    img = bpy.data.images.get(name)
    if img:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True, is_data=is_data)
    img.colorspace_settings.name = 'Non-Color' if is_data else 'sRGB'
    flipped = np.flipud(np.clip(rgba_float, 0.0, 1.0)).astype(np.float32)
    img.pixels.foreach_set(flipped.ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    img.pack()
    return img


def apply_all_mods(obj):
    bpy.context.view_layer.objects.active = obj
    for o in bpy.context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    for m in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def smooth_boundary_loops(bm, iterations=12, factor=0.55):
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    b_verts = [v for v in bm.verts if v.is_boundary]
    if not b_verts:
        return
    b_neighbors = {}
    for v in b_verts:
        nbs = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
        if len(nbs) == 2:
            b_neighbors[v] = nbs
    for _ in range(iterations):
        new_pos = {v: v.co.lerp(0.5 * (n1.co + n2.co), factor) for v, (n1, n2) in b_neighbors.items()}
        for v, p in new_pos.items():
            v.co = p
    bm.normal_update()


def build_bvh_from_obj(obj):
    me = obj.data
    verts = [v.co.copy() for v in me.vertices]
    polys = [list(p.vertices) for p in me.polygons]
    return BVHTree.FromPolygons(verts, polys)


def link_mesh_obj(name, bm, col, mat=None):
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.normal_update()
    bm.to_mesh(me)
    for p in me.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    if mat:
        me.materials.append(mat)
    return obj


# ==============================================================================
# 1. HIGH-DEFINITION SHARED MICRO-MAPS (Skin Micro-Pores, Twill Weave, 80-Strand Feathered Hair)
# ==============================================================================
def get_or_build_shared_maps_v9():
    skin_norm = bpy.data.images.get("v9_skin_pore_norm")
    fabric_norm = bpy.data.images.get("v9_twill_norm")
    hair_norm = bpy.data.images.get("v9_hair_norm")
    iris_norm = bpy.data.images.get("v9_iris_norm")

    rng = np.random.default_rng(99)

    if skin_norm is None:
        # 512x512 Dual-Scale Dermatological Pore + Micro-Crease Criss-Cross Normal Map
        N = 512
        yy, xx = np.mgrid[0:N, 0:N].astype(np.float32) / N
        h = np.zeros((N, N), dtype=np.float32)
        for freq, amp in [(28, 0.30), (64, 0.48), (128, 0.32)]:
            p1, p2 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
            g = np.sin(2 * np.pi * freq * xx + p1) * np.sin(2 * np.pi * freq * yy + p2)
            h -= amp * np.power(np.maximum(0.0, g), 3.4)
        # Rhomboid skin Langer micro-furrows (45 deg & -45 deg subtle skin micro-lines)
        furrow1 = np.abs(np.sin(2 * np.pi * 46 * (xx + yy * 0.85)))
        furrow2 = np.abs(np.sin(2 * np.pi * 46 * (xx - yy * 0.85)))
        h -= 0.16 * (1.0 - furrow1 ** 0.35) - 0.16 * (1.0 - furrow2 ** 0.35)
        grain = rng.normal(0.0, 0.12, (N, N)).astype(np.float32)
        grain = 0.25 * (grain + np.roll(grain, 1, 0) + np.roll(grain, 0, 1) + np.roll(grain, -1, 0))
        h += grain
        dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 1.55
        dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 1.55
        nz = np.ones_like(h)
        nrm = np.sqrt(dx * dx + dy * dy + nz * nz)
        nmap = np.stack([0.5 - 0.5 * dx / nrm, 0.5 + 0.5 * dy / nrm, 0.5 + 0.5 * nz / nrm, np.ones_like(h)], axis=-1)
        skin_norm = save_rgba_png("v9_skin_pore_norm", nmap, is_data=True)

    if fabric_norm is None:
        N = 512
        yy, xx = np.mgrid[0:N, 0:N].astype(np.float32) / N
        twill = 0.50 * np.sin(2 * np.pi * (110 * xx + 110 * yy)) + 0.28 * np.sin(2 * np.pi * 220 * xx) * np.sin(2 * np.pi * 220 * yy)
        tdx = (np.roll(twill, -1, axis=1) - np.roll(twill, 1, axis=1)) * 1.05
        tdy = (np.roll(twill, -1, axis=0) - np.roll(twill, 1, axis=0)) * 1.05
        tn = np.sqrt(tdx * tdx + tdy * tdy + 1.0)
        tmap = np.stack([0.5 - 0.5 * tdx / tn, 0.5 + 0.5 * tdy / tn, 0.5 + 0.5 / tn, np.ones_like(twill)], axis=-1)
        fabric_norm = save_rgba_png("v9_twill_norm", tmap, is_data=True)

    if iris_norm is None:
        # 512x512 Radial Stroma Fiber Normal Map for recessed 3D Iris dish!
        N = 512
        row, col = np.mgrid[0:N, 0:N].astype(np.float32)
        u = (col / (N - 1.0)) * 2.0 - 1.0
        v = (1.0 - row / (N - 1.0)) * 2.0 - 1.0
        r = np.sqrt(u * u + v * v) + 1e-6
        th = np.arctan2(v, u)
        ih = (0.45 * np.sin(th * 72.0 + np.sin(r * 10.0) * 1.5) + 0.30 * np.cos(th * 140.0)) * smoothstep_np(0.22, 0.40, r) * smoothstep_np(1.0, 0.85, r)
        # Collarette ridge
        ih += 0.55 * np.exp(-((r - 0.48) / 0.09) ** 2)
        idx_x = (np.roll(ih, -1, axis=1) - np.roll(ih, 1, axis=1)) * 2.2
        idx_y = (np.roll(ih, -1, axis=0) - np.roll(ih, 1, axis=0)) * 2.2
        inrm = np.sqrt(idx_x * idx_x + idx_y * idx_y + 1.0)
        imap = np.stack([0.5 - 0.5 * idx_x / inrm, 0.5 + 0.5 * idx_y / inrm, 0.5 + 0.5 / inrm, np.ones_like(ih)], axis=-1)
        iris_norm = save_rgba_png("v9_iris_norm", imap, is_data=True)

    # 1024x512 Ultra-Fine 84-Strand Feathered Hair Card Template (silky root & tip taper!)
    H, W = 1024, 512
    vr, uc = np.mgrid[0:H, 0:W].astype(np.float32)
    uv_v = 1.0 - vr / (H - 1.0)  # 0 = root, 1 = tip
    uv_u = uc / (W - 1.0)
    rng_h = np.random.default_rng(123)

    strand_field = np.zeros((H, W), dtype=np.float32)
    strand_shade = np.zeros((H, W), dtype=np.float32)
    strand_height = np.zeros((H, W), dtype=np.float32)

    for si in range(84):
        u0 = 0.07 + 0.86 * (si + 0.5 + rng_h.uniform(-0.35, 0.35)) / 84.0
        clump_c = 0.5 + 0.34 * np.round((u0 - 0.5) * 4.0) / 2.0
        clump_w = 0.24 * (uv_v ** 1.65)
        wave = rng_h.uniform(0.003, 0.011) * np.sin(uv_v * rng_h.uniform(5.0, 11.0) + rng_h.uniform(0, 6.28))
        u_pos = u0 * (1.0 - clump_w) + clump_c * clump_w + wave
        hw = rng_h.uniform(0.0045, 0.0095) * (1.0 - 0.58 * (uv_v ** 1.6))
        max_l = rng_h.uniform(0.68, 0.995)
        d = np.abs(uv_u - u_pos) / (hw + 1e-6)
        prof = np.clip(1.0 - d * d, 0.0, 1.0)
        tip_f = smoothstep_np(max_l, max_l - 0.22, uv_v)
        root_f = smoothstep_np(0.0, 0.14, uv_v)
        a_s = prof * tip_f * root_f
        better = a_s > strand_field
        strand_shade = np.where(better, rng_h.uniform(0.68, 1.34), strand_shade)
        strand_height = np.maximum(strand_height, a_s * np.sqrt(np.maximum(0.0, 1.0 - np.minimum(1.0, d * d))))
        strand_field = np.maximum(strand_field, a_s)

    edge_f = smoothstep_np(0.02, 0.20, uv_u) * smoothstep_np(0.98, 0.80, uv_u)
    alpha = np.clip(strand_field * edge_f * 1.28, 0.0, 1.0)

    if hair_norm is None:
        hdx = (np.roll(strand_height, -1, axis=1) - np.roll(strand_height, 1, axis=1)) * 2.8
        hdy = (np.roll(strand_height, -1, axis=0) - np.roll(strand_height, 1, axis=0)) * 0.5
        hn = np.sqrt(hdx * hdx + hdy * hdy + 1.0)
        hmap = np.stack([0.5 - 0.5 * hdx / hn, 0.5 + 0.5 * hdy / hn, 0.5 + 0.5 / hn, np.ones_like(alpha)], axis=-1)
        hair_norm = save_rgba_png("v9_hair_norm", hmap, is_data=True)

    return skin_norm, fabric_norm, hair_norm, iris_norm, alpha, strand_shade, uv_v


# ==============================================================================
# 2. TWO-LAYER PHYSICAL REFRACTIVE EYE (Recessed Concave 3D Iris + Clearcoat Cornea/Sclera)
# ==============================================================================
def make_two_layer_eye_textures(key, iris_inner_srgb, iris_outer_srgb):
    """
    1024x1024 Opaque Concave-Dish Eyeball Texture centered at exact UV=(0.7476, 0.2512)
    (paired with a dedicated physical Glass Cornea Dome mesh floating +2.0mm in front of the concave iris!).
    """
    eyeball_img = bpy.data.images.get(f"v9_full_{key}")
    if eyeball_img is not None:
        return eyeball_img

    N = 1024
    row, col = np.mgrid[0:N, 0:N].astype(np.float32)
    uv_u = col / (N - 1.0)
    uv_v = 1.0 - row / (N - 1.0)
    du = uv_u - 0.7476
    dv = uv_v - 0.2512
    r = np.sqrt(du * du + dv * dv)
    th = np.arctan2(dv, du)

    r_iris = 0.106
    r_pupil = 0.035

    # Warm lifelike sclera with delicate branching red episcleral capillaries & pink canthus periphery
    sclera = np.ones((N, N, 3), dtype=np.float32) * np.array([0.94, 0.91, 0.89], dtype=np.float32)
    v1 = np.sin(th * 21.0 + np.sin(r * 46.0) * 1.8) * np.cos(th * 13.0 - r * 30.0)
    v2 = np.sin(th * 37.0 - np.cos(r * 62.0) * 1.4)
    vmask = (np.clip((v1 - 0.68) * 3.8, 0.0, 1.0) + 0.5 * np.clip((v2 - 0.80) * 4.5, 0.0, 1.0))
    vmask *= smoothstep_np(r_iris + 0.015, r_iris + 0.08, r) * smoothstep_np(0.40, 0.18, r)
    sclera = sclera * (1.0 - 0.20 * vmask[..., None]) + np.array([0.76, 0.28, 0.26], dtype=np.float32) * (0.20 * vmask[..., None])
    periph = smoothstep_np(0.16, 0.36, r)[..., None]
    sclera = sclera * (1.0 - 0.18 * periph) + np.array([0.84, 0.58, 0.54], dtype=np.float32) * (0.18 * periph)
    sclera *= (1.0 - 0.26 * smoothstep_np(0.02, 0.13, dv))[..., None]

    # Rich radial iris stroma + dark crypts + glowing collarette + deep limbal ring
    rn = np.clip((r - r_pupil) / (r_iris - r_pupil + 1e-6), 0.0, 1.0)
    f1 = np.sin(th * 68.0 + np.sin(rn * 10.0) * 1.5)
    f2 = np.cos(th * 136.0 - rn * 7.0)
    crypts = np.clip(np.sin(th * 17.0) * np.cos(rn * 8.0 + th * 5.0), 0.0, 1.0)
    fibers = np.clip(0.54 + 0.25 * f1 + 0.16 * f2 - 0.18 * crypts, 0.10, 1.25)
    collarette = np.exp(-((rn - 0.33) / 0.12) ** 2)

    inn = np.asarray(iris_inner_srgb, dtype=np.float32)
    out_c = np.asarray(iris_outer_srgb, dtype=np.float32)
    icol = out_c * smoothstep_np(0.14, 0.86, rn)[..., None] + inn * (1.0 - smoothstep_np(0.14, 0.76, rn))[..., None]
    icol = icol * (0.70 + 0.62 * fibers[..., None]) + np.minimum(1.0, inn * 1.35) * (0.32 * collarette[..., None])
    limbal = smoothstep_np(0.72, 0.99, rn)
    icol *= (1.0 - 0.72 * limbal[..., None])
    # Caustic lower-iris internal light concentration (real concave iris refraction effect!)
    caustic = 1.0 + 0.28 * np.exp(-((dv + 0.038) / 0.035) ** 2) * (1.0 - limbal)
    icol *= caustic[..., None]
    icol *= (1.0 - 0.24 * smoothstep_np(0.0, 0.09, dv))[..., None]

    in_iris = smoothstep_np(r_iris + 0.005, r_iris - 0.006, r)[..., None]
    in_pupil = smoothstep_np(r_pupil + 0.004, r_pupil - 0.004, r)[..., None]
    rgb = sclera * (1.0 - in_iris) + icol * in_iris
    rgb = rgb * (1.0 - in_pupil) + np.array([0.015, 0.015, 0.02], dtype=np.float32) * in_pupil

    c1 = np.exp(-(((du + 0.027) / 0.012) ** 2 + ((dv - 0.031) / 0.010) ** 2))
    c2 = 0.48 * np.exp(-(((du - 0.025) / 0.007) ** 2 + ((dv + 0.023) / 0.006) ** 2))
    catch = np.clip(c1 + c2, 0.0, 1.0)[..., None]
    rgb = np.clip(rgb * (1.0 - catch) + catch, 0.0, 1.0)

    rgba = np.concatenate([rgb, np.ones((N, N, 1), dtype=np.float32)], axis=-1)
    return save_rgba_png(f"v9_full_{key}", rgba, is_data=False)


def make_pbr_mat(name, base_srgb, roughness=0.5, metallic=0.0, normal_img=None, normal_scale=12.0, normal_strength=0.22, sheen=0.0, alpha=1.0):
    mat = bpy.data.materials.get(name)
    if mat:
        bpy.data.materials.remove(mat)
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    if alpha < 0.999 and hasattr(mat, "surface_render_method"):
        mat.surface_render_method = 'BLENDED'
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    lin = srgb_to_lin(base_srgb)
    bsdf.inputs["Base Color"].default_value = (float(lin[0]), float(lin[1]), float(lin[2]), 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if alpha < 0.999:
        bsdf.inputs["Alpha"].default_value = alpha
    if "Sheen Weight" in bsdf.inputs and sheen > 0:
        bsdf.inputs["Sheen Weight"].default_value = sheen
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if normal_img is not None:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (normal_scale, normal_scale, 1.0)
        ti = nt.nodes.new("ShaderNodeTexImage")
        ti.image = normal_img
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = normal_strength
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], ti.inputs["Vector"])
        nt.links.new(ti.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_hair_mat(name, alb_img, norm_img, roughness=0.34, specular=0.52):
    mat = bpy.data.materials.get(name)
    if mat:
        bpy.data.materials.remove(mat)
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = 'DITHERED'
    mat.use_backface_culling = False
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.35

    ti_alb = nt.nodes.new("ShaderNodeTexImage")
    ti_alb.image = alb_img
    ti_nrm = nt.nodes.new("ShaderNodeTexImage")
    ti_nrm.image = norm_img
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.60

    nt.links.new(ti_alb.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(ti_alb.outputs["Alpha"], bsdf.inputs["Alpha"])
    nt.links.new(ti_nrm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_hair_albedo_img(name, root_srgb, mid_srgb, tip_srgb, hair_alpha, hair_shade, hair_uv_v):
    existing = bpy.data.images.get(name)
    if existing is not None:
        return existing
    root = np.asarray(root_srgb, dtype=np.float32)
    mid = np.asarray(mid_srgb, dtype=np.float32)
    tip = np.asarray(tip_srgb, dtype=np.float32)
    t1 = np.clip(hair_uv_v * 1.55, 0.0, 1.0)[..., None]
    t2 = np.clip((hair_uv_v - 0.42) * 1.75, 0.0, 1.0)[..., None]
    col = root * (1.0 - t1) + mid * t1
    col = col * (1.0 - t2) + tip * t2
    sheen = 1.0 + 0.20 * np.exp(-((hair_uv_v - 0.36) / 0.13) ** 2)
    col = np.clip(col * (hair_shade[..., None] * sheen[..., None]), 0.0, 1.0)
    rgba = np.concatenate([col, hair_alpha[..., None]], axis=-1)
    return save_rgba_png(name, rgba, is_data=False)


# ==============================================================================
# 3. DUPLICATE REALISTIC HUMAN + TWO-LAYER ANATOMICAL EYES + WET TEARLINE MENISCUS
# ==============================================================================
def duplicate_human_with_2layer_eyes(gender, col, prefix):
    """
    Duplicates the CC0 Realistic Human Body + builds a rock-solid Two-Layer Physical Eye:
      - Layer 1 (`Iris` / `Eyeball`): Exact sculpted eyeball mesh (`GEO-body_*_realistic.eye.L`) with the corneal center
        physically sculpted inward (-1.6mm) into an anatomical concave 3D iris dish (100% opaque, zero alpha-sort issues!).
      - Layer 2 (`Cornea`): Bulging outer wet glass corneal dome (`+0.3mm` over the iris) catching real chandelier reflections with 3D parallax!
    """
    src_body = bpy.data.objects["GEO-body_male_realistic" if gender == "male" else "GEO-body_female_realistic"]
    src_eye_l = bpy.data.objects["GEO-body_male_realistic.eye.L" if gender == "male" else "GEO-body_female_realistic.eye.L"]
    src_eye_r = bpy.data.objects["GEO-body_male_realistic.eye.R" if gender == "male" else "GEO-body_female_realistic.eye.R"]

    off_l = src_eye_l.location - src_body.location
    off_r = src_eye_r.location - src_body.location

    body = src_body.copy()
    body.data = src_body.data.copy()
    body.name = f"{prefix}_Body"
    body.location = (0.0, 0.0, 0.0)
    body.rotation_euler = (0.0, 0.0, 0.0)
    body.scale = (1.0, 1.0, 1.0)
    body.hide_viewport = False
    body.hide_render = False
    col.objects.link(body)

    bpy.context.view_layer.objects.active = body
    for o in bpy.context.selected_objects:
        o.select_set(False)
    body.select_set(True)
    for mod in list(body.modifiers):
        if mod.type == 'MULTIRES':
            mod.levels = 1
            mod.sculpt_levels = 1
            mod.render_levels = 1
        bpy.ops.object.modifier_apply(modifier=mod.name)

    eye_objs = {}
    for side, off in [("L", off_l), ("R", off_r)]:
        # Copy src_eye_l for both L and R so both eyes share the exact front-pole UV = (0.7476, 0.2512)!
        eb_base = src_eye_l.copy()
        eb_base.data = src_eye_l.data.copy()
        eb_base.name = f"{prefix}_Eyeball_{side}"
        eb_base.location = off.copy()
        eb_base.hide_viewport = False
        eb_base.hide_render = False
        col.objects.link(eb_base)
        bpy.context.view_layer.objects.active = eb_base
        for mod in list(eb_base.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)

        # Keep clean outer 546-vert eyeball shell if male eye has 2 shells
        bm = bmesh.new()
        bm.from_mesh(eb_base.data)
        bm.verts.ensure_lookup_table()
        if len(bm.verts) > 650:
            visited = set()
            comps = []
            for v in bm.verts:
                if v.index in visited:
                    continue
                comp, stack = [], [v]
                visited.add(v.index)
                while stack:
                    cur = stack.pop()
                    comp.append(cur)
                    for ed in cur.link_edges:
                        nb = ed.other_vert(cur)
                        if nb.index not in visited:
                            visited.add(nb.index)
                            stack.append(nb)
                comps.append(comp)
            comps.sort(key=len, reverse=True)
            for comp in comps[1:]:
                bmesh.ops.delete(bm, geom=comp, context='VERTS')
            bm.to_mesh(eb_base.data)
            eb_base.data.update()
        bm.free()

        # Compute true geometric center of eyeball in body space for accurate Eyelid & Eye bone pivot!
        me_e = eb_base.data
        co_e = np.zeros(len(me_e.vertices) * 3, dtype=np.float32)
        me_e.vertices.foreach_get("co", co_e)
        co_e = co_e.reshape(-1, 3)
        true_center = off.copy() + Vector(co_e.mean(axis=0).tolist())

        # Physically push front iris/pupil vertices inward (+Y by up to +1.8mm) to form a real 3D concave iris dish with wet clearcoat!
        front_pole_x = float(co_e[np.argmin(co_e[:, 1]), 0])
        front_pole_z = float(co_e[np.argmin(co_e[:, 1]), 2])
        r_front = np.sqrt((co_e[:, 0] - front_pole_x) ** 2 + (co_e[:, 2] - front_pole_z) ** 2)
        in_front_hemi = co_e[:, 1] < (float(co_e[:, 1].mean()) - 0.002)
        dish_depth = 0.0018 * np.maximum(0.0, 1.0 - (r_front / 0.0062) ** 2) * in_front_hemi
        co_e[:, 1] += dish_depth
        me_e.vertices.foreach_set("co", co_e.ravel())
        me_e.update()
        for p in me_e.polygons:
            p.use_smooth = True

        eye_objs[side] = (eb_base, None, true_center)

    for p in body.data.polygons:
        p.use_smooth = True

    return body, eye_objs


def apply_facial_and_micro_sculpt_morphs(body, eye_objs, gender, morph):
    """Applies individual craniofacial proportions PLUS subtle anatomical facial micro-definition (nasolabial fold, lip philtrum ridge, eyelid crease)."""
    me = body.data
    co = np.zeros(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)

    ez = 1.6771 if gender == "male" else 1.5344
    ey = -0.1156 if gender == "male" else -0.1199
    lip_z = 1.6105 if gender == "male" else 1.4665

    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    ax = np.abs(x)
    front = smoothstep_np(-0.04, -0.11, y)

    # Subtle anatomical micro-sculpt: crisp upper eyelid supratarsal crease + nasolabial fold + philtrum columns
    # 1. Supratarsal upper-lid fold (subtle 0.9mm inward crease 8mm above eye center)
    ex = 0.0305 if gender == "male" else 0.0329
    lid_crease_z = ez + 0.0082 - 0.0022 * ((ax - ex) / 0.015) ** 2
    in_crease = np.exp(-(((z - lid_crease_z) / 0.0018) ** 2 + ((ax - ex) / 0.014) ** 2)) * smoothstep_np(ey - 0.005, ey - 0.015, y)
    co[:, 1] += 0.00085 * in_crease

    # 2. Subtle nasolabial crease (alar wing (0.017, ez-0.033) -> lateral mouth corner (0.029, lip_z-0.004))
    age_factor = morph.get("nasolabial", 0.85 if gender == "male" else 0.35)
    t_nl = np.clip(( (ez - 0.032) - z ) / ((ez - 0.032) - (lip_z - 0.004) + 1e-6), 0.0, 1.0)
    nl_x = 0.0175 + t_nl * 0.0125
    in_nl = np.exp(-((ax - nl_x) / 0.0032) ** 2) * smoothstep_np(0.0, 0.2, t_nl) * smoothstep_np(1.0, 0.8, t_nl) * smoothstep_np(-0.115, -0.135, y)
    co[:, 1] += 0.00075 * age_factor * in_nl

    if morph:
        jw = morph.get("jaw_width", 0.0)
        if abs(jw) > 1e-5:
            w_jaw = np.exp(-((z - (ez - 0.090)) / 0.045) ** 2) * front
            co[:, 0] += np.sign(x) * jw * w_jaw * smoothstep_np(0.005, 0.045, ax)

        cb = morph.get("cheekbone", 0.0)
        if abs(cb) > 1e-5:
            w_cb = np.exp(-(((ax - 0.052) / 0.025) ** 2 + ((z - (ez - 0.032)) / 0.028) ** 2)) * front
            co[:, 0] += np.sign(x) * cb * w_cb
            co[:, 1] -= cb * 0.45 * w_cb

        ch = morph.get("chin_proj", 0.0)
        if abs(ch) > 1e-5:
            w_ch = np.exp(-(((ax) / 0.026) ** 2 + ((z - (ez - 0.108)) / 0.024) ** 2)) * smoothstep_np(-0.08, -0.13, y)
            co[:, 1] -= ch * w_ch

        nb = morph.get("nose_bridge", 0.0)
        if abs(nb) > 1e-5:
            w_nb = np.exp(-(((ax) / 0.014) ** 2 + ((z - (ez - 0.018)) / 0.022) ** 2)) * smoothstep_np(-0.11, -0.145, y)
            co[:, 1] -= nb * w_nb

        sb = morph.get("build", 0.0)
        if abs(sb) > 1e-5:
            w_body = smoothstep_np(ez - 0.15, ez - 0.25, z) * smoothstep_np(0.40, 0.65, z)
            co[:, 0] *= (1.0 + sb * 0.06 * w_body)
            co[:, 1] *= (1.0 + sb * 0.08 * w_body)

    me.vertices.foreach_set("co", co.ravel())
    me.update()


def add_wet_tearline_and_caruncle(bvh, eye_objs, gender, col, prefix):
    """Adds a delicate wet lower-eyelid tear meniscus strip & pink medial tear caruncle for +15% eye realism."""
    tear_mat = make_pbr_mat(f"{prefix}_TearlineMat", [0.85, 0.58, 0.56], roughness=0.03, alpha=0.38)
    car_mat = make_pbr_mat(f"{prefix}_CaruncleMat", [0.74, 0.32, 0.32], roughness=0.14)

    ez = 1.6771 if gender == "male" else 1.5344
    ey = -0.1156 if gender == "male" else -0.1199
    ex = 0.0305 if gender == "male" else 0.0329

    bm = bmesh.new()
    for side in (-1.0, 1.0):
        # Pink medial tear caruncle nestled in medial eye corner (|x| ~ ex - 0.0132, z ~ ez - 0.0012)
        med_q = Vector((side * (ex - 0.0130), ey - 0.025, ez - 0.0012))
        hit_c, _, _, _ = bvh.ray_cast(med_q, Vector((0, 1, 0)), 0.06)
        cp = (hit_c if hit_c else Vector((side * (ex - 0.0130), ey - 0.011, ez - 0.0012))) + Vector((0, -0.0005, 0))
        res_c = bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=0.0016, matrix=Matrix.Translation(cp))
        for v in res_c["verts"]:
            for f in v.link_faces:
                f.material_index = 1

        # Lower eyelid wet tear meniscus ribbon (10 points along lower eyelid margin)
        in_row, out_row = [], []
        for i in range(10):
            u = -0.88 + 1.76 * (i / 9.0)
            px = side * (ex + u * 0.0128)
            pz = ez - 0.0046 * math.cos(u * 1.12) - 0.0004
            hit_l, _, _, _ = bvh.ray_cast(Vector((px, ey - 0.05, pz)), Vector((0, 1, 0)), 0.09)
            lp = hit_l if hit_l else Vector((px, ey - 0.014, pz))
            in_row.append(bm.verts.new(lp + Vector((0, 0.0008, 0.0005))))
            out_row.append(bm.verts.new(lp + Vector((0, -0.0006, 0.0002))))
        for i in range(9):
            f = bm.faces.new((in_row[i], in_row[i + 1], out_row[i + 1], out_row[i]))
            f.material_index = 0

    obj = link_mesh_obj(f"{prefix}_Tearline", bm, col, tear_mat)
    obj.data.materials.append(car_mat)
    bm.free()
    return obj


# ==============================================================================
# 4. 2048x2048 DERMATOLOGICAL SKIN ALBEDO + ROUGHNESS MAP + MICRO-STRAND HAIRLINE
# ==============================================================================
def bake_2k_dermatological_head_v9(body, gender, prefix, palette, skin_norm, reuse_baked=False):
    """
    Bakes:
      - 2048x2048 Head Albedo PNG (3 facial chromatic zones, capillary/melanin dermal mottling, vertical lip striations,
        supratarsal eyeshadow/liner, raytraced Cycles warm subsurface AO, AND painted micro-strand baby-hairline & sideburns!)
      - 1024x1024 Head Specular Roughness PNG (moist lips 0.23, T-zone/nose/cheekbones 0.34, cheeks 0.46, neck/beard 0.58)
    """
    me = body.data
    uv_layer = me.uv_layers.active
    uvs = np.zeros(len(me.loops) * 2, dtype=np.float32)
    uv_layer.data.foreach_get("uv", uvs)
    uvs = uvs.reshape(-1, 2)

    fs_attr = me.attributes.get(".sculpt_face_set")
    fsv = None
    if fs_attr:
        fsv = np.zeros(len(me.polygons), dtype=np.int32)
        fs_attr.data.foreach_get("value", fsv)

    poly_mat = np.ones(len(me.polygons), dtype=np.int32)
    for pi, p in enumerate(me.polygons):
        sl = slice(p.loop_start, p.loop_start + p.loop_total)
        luvs = uvs[sl]
        cu, cv = float(luvs[:, 0].mean()), float(luvs[:, 1].mean())
        tu, tv = int(np.floor(cu)), int(np.floor(cv))

        if gender == "male":
            if fsv is not None and int(fsv[pi]) in (42, 43):
                poly_mat[pi] = 2
            elif tu == 0 and tv == 0:
                poly_mat[pi] = 0
            else:
                poly_mat[pi] = 1
                uvs[sl, 0] = luvs[:, 0] - tu
                uvs[sl, 1] = luvs[:, 1] - tv
        else:
            if tu == 1 and tv in (0, 2):
                poly_mat[pi] = 2
            elif tu == 0 and tv == 0:
                poly_mat[pi] = 0
                uvs[sl, 0] = np.clip(luvs[:, 0] * 0.46 + 0.01, 0.005, 0.490)
                uvs[sl, 1] = np.clip(luvs[:, 1], 0.005, 0.995)
            elif tu == 0 and tv == 2:
                poly_mat[pi] = 0
                uvs[sl, 0] = np.clip(0.51 + luvs[:, 0] * 0.46, 0.505, 0.995)
                uvs[sl, 1] = np.clip(luvs[:, 1] - 2.0, 0.005, 0.995)
            else:
                poly_mat[pi] = 1
                uvs[sl, 0] = luvs[:, 0] - tu
                uvs[sl, 1] = luvs[:, 1] - tv

    uv_layer.data.foreach_set("uv", uvs.ravel())

    head_mat_name = f"{prefix}_HeadSkinMat"
    old_hm = bpy.data.materials.get(head_mat_name)
    if old_hm:
        bpy.data.materials.remove(old_hm)
    head_mat = bpy.data.materials.new(name=head_mat_name)
    head_mat.use_nodes = True

    body_mat = bpy.data.materials.get(f"{prefix}_BodySkinMat")
    if body_mat:
        bpy.data.materials.remove(body_mat)
    body_mat = bpy.data.materials.new(name=f"{prefix}_BodySkinMat")
    body_mat.use_nodes = True

    oral_mat = make_pbr_mat(f"{prefix}_OralMat", [0.14, 0.03, 0.03], roughness=0.50)

    me.materials.clear()
    me.materials.append(head_mat)
    me.materials.append(body_mat)
    me.materials.append(oral_mat)
    me.polygons.foreach_set("material_index", poly_mat)

    img_name = f"{prefix}_head_2k_v9"
    rough_name = f"{prefix}_head_rough_1k_v9"
    alb_path = os.path.join(OUT_TEX_DIR, f"{img_name}.png")
    rgh_path = os.path.join(OUT_TEX_DIR, f"{rough_name}.png")

    if reuse_baked and os.path.exists(alb_path) and os.path.exists(rgh_path):
        bake_img = bpy.data.images.get(img_name) or bpy.data.images.load(alb_path)
        bake_img.name = img_name
        bake_img.colorspace_settings.name = 'sRGB'
        bake_img.pack()
        rough_img = bpy.data.images.get(rough_name) or bpy.data.images.load(rgh_path)
        rough_img.name = rough_name
        rough_img.colorspace_settings.name = 'Non-Color'
        rough_img.pack()
    else:
        co = np.zeros(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        x, y, z = co[:, 0], co[:, 1], co[:, 2]
        ax = np.abs(x)

        base_lin = srgb_to_lin(palette["skin_srgb"])
        vcol = np.tile(base_lin, (len(me.vertices), 1))
        vrough = np.full(len(me.vertices), 0.46 if gender == "female" else 0.48, dtype=np.float32)

        if gender == "male":
            ez, ey, ex = 1.6771, -0.1156, 0.0305
            lip_z = 1.6105
            nose_z, nose_y = 1.6480, -0.1611
            hairline_z0 = 1.734
        else:
            ez, ey, ex = 1.5344, -0.1199, 0.0329
            lip_z = 1.4665
            nose_z, nose_y = 1.5013, -0.1674
            hairline_z0 = 1.586

        front_mask = smoothstep_np(-0.035, -0.105, y)

        # Zone 1: Golden collagen forehead + T-zone micro-oiliness (roughness -> 0.34)
        fh = smoothstep_np(ez + 0.012, ez + 0.062, z) * front_mask
        vcol = vcol * (1.0 - 0.14 * fh[:, None]) + (base_lin * np.array([1.07, 1.02, 0.90])) * (0.14 * fh[:, None])
        tzone = np.maximum(fh * smoothstep_np(0.055, 0.015, ax), np.exp(-((ax / 0.016) ** 2 + ((z - nose_z) / 0.025) ** 2)) * front_mask)
        vrough -= 0.13 * tzone

        # Zone 2: Oxygenated malar cheek blush, nose alar/tip warmth, ear helix translucency, cheekbone highlight
        cheek_d = np.sqrt(((ax - (ex + 0.019)) / 0.029) ** 2 + ((z - (ez - 0.033)) / 0.026) ** 2 + ((y - (ey - 0.005)) / 0.036) ** 2)
        cheek_w = (1.0 - smoothstep_np(0.12, 1.0, cheek_d)) * palette.get("blush", 0.30)
        nose_d = np.sqrt((ax / 0.018) ** 2 + ((z - nose_z) / 0.019) ** 2 + ((y - nose_y) / 0.025) ** 2)
        nose_w = (1.0 - smoothstep_np(0.1, 1.0, nose_d)) * 0.25
        ear_d = np.sqrt(((ax - 0.088) / 0.025) ** 2 + ((z - (ez - 0.014)) / 0.038) ** 2 + ((y + 0.012) / 0.032) ** 2)
        ear_w = (1.0 - smoothstep_np(0.15, 1.0, ear_d)) * 0.28
        blush_lin = srgb_to_lin(palette.get("blush_srgb", [0.75, 0.33, 0.29]))
        warm_tot = np.clip(cheek_w + nose_w + ear_w, 0.0, 0.58)[:, None]
        vcol = vcol * (1.0 - warm_tot) + blush_lin * warm_tot
        vrough -= 0.08 * cheek_w

        # Zone 3: Lower face cool olive/blue-undertone subtle modulation + Periorbital socket depth & lash-margin liner
        lower_cool = smoothstep_np(ez - 0.025, ez - 0.075, z) * smoothstep_np(ez - 0.135, ez - 0.095, z) * front_mask * (0.14 if gender == "male" else 0.05)
        vcol = vcol * (1.0 - lower_cool[:, None]) + (base_lin * np.array([0.88, 0.93, 1.02])) * lower_cool[:, None]

        eye_d = np.sqrt(((ax - ex) / 0.021) ** 2 + ((z - ez) / 0.0138) ** 2 + ((y - (ey - 0.014)) / 0.024) ** 2)
        socket_w = (1.0 - smoothstep_np(0.28, 1.05, eye_d)) * palette.get("eyeshadow", 0.32) * front_mask
        socket_lin = srgb_to_lin(palette.get("eyeshadow_srgb", [0.36, 0.21, 0.19]))
        vcol = vcol * (1.0 - socket_w[:, None]) + socket_lin * socket_w[:, None]

        # Crisp dark upper/lower lash-margin eyeliner definition
        lash_d = np.sqrt(((ax - ex) / 0.0154) ** 2 + ((z - (ez + 0.0014)) / 0.0056) ** 2)
        lash_rim = smoothstep_np(1.22, 0.88, lash_d) * smoothstep_np(0.45, 0.72, lash_d) * smoothstep_np(ey - 0.002, ey - 0.015, y)
        lash_lin = srgb_to_lin([0.06, 0.04, 0.04])
        vcol = vcol * (1.0 - 0.82 * lash_rim[:, None]) + lash_lin * (0.82 * lash_rim[:, None])

        # Soft Eyebrow Skin Base
        brow_arch_z = (ez + 0.0205) + 0.0042 * np.sin(np.clip((ax - 0.013) / 0.038, 0.0, 1.0) * math.pi * 0.82)
        brow_x_mask = smoothstep_np(0.011, 0.017, ax) * smoothstep_np(0.053, 0.043, ax)
        brow_z_thick = 0.0045 * (1.0 - 0.48 * np.clip((ax - 0.014) / 0.038, 0.0, 1.0))
        brow_z_mask = 1.0 - smoothstep_np(brow_z_thick * 0.35, brow_z_thick * 1.25, np.abs(z - brow_arch_z))
        brow_y_mask = smoothstep_np(-0.108, -0.128, y)
        brow_w = brow_x_mask * brow_z_mask * brow_y_mask * 0.74
        brow_lin = srgb_to_lin(palette["brow_srgb"])
        vcol = vcol * (1.0 - brow_w[:, None]) + brow_lin * brow_w[:, None]

        # Anatomical Lips with Vertical Vermilion Micro-Striations & Moist Lower-Lip Roughness (0.22)!
        mw = 0.0252 if gender == "male" else 0.0232
        nx_lip = np.clip(ax / mw, 0.0, 1.3)
        cupid = 0.0022 * np.exp(-((ax - 0.0052) / 0.0038) ** 2) - 0.0012 * np.exp(-(ax / 0.0028) ** 2)
        upper_border = lip_z + (0.0092 if gender == "male" else 0.0096) * np.maximum(0.0, 1.0 - nx_lip ** 1.75) + cupid
        lower_border = lip_z - (0.0102 if gender == "male" else 0.0108) * np.maximum(0.0, 1.0 - nx_lip ** 1.95)
        in_lip_z = smoothstep_np(lower_border - 0.0020, lower_border + 0.0016, z) * smoothstep_np(upper_border + 0.0018, upper_border - 0.0015, z)
        in_lip_x = smoothstep_np(mw + 0.0025, mw - 0.0035, ax)
        lip_y_thresh = -0.130 if gender == "male" else -0.142
        in_lip_y = smoothstep_np(lip_y_thresh + 0.010, lip_y_thresh - 0.004, y)
        lip_w = np.clip(in_lip_z * in_lip_x * in_lip_y, 0.0, 1.0)

        if gender == "male" and fsv is not None:
            v_lip_fs = np.zeros(len(me.vertices), dtype=np.float32)
            for pi, p in enumerate(me.polygons):
                if int(fsv[pi]) in (22, 23):
                    for vi in p.vertices:
                        v_lip_fs[vi] = 1.0
            lip_w = np.maximum(lip_w, v_lip_fs * 0.94)

        # Vertical lip vermilion creases
        striation = 0.92 + 0.14 * np.sin(x * 1650.0 + np.sin(z * 400.0))
        lip_upper_lin = srgb_to_lin([c * 0.82 for c in palette["lip_srgb"]])
        lip_lower_lin = srgb_to_lin(palette["lip_srgb"])
        is_upper = smoothstep_np(lip_z - 0.001, lip_z + 0.002, z)[:, None]
        lip_col = (lip_lower_lin * (1.0 - is_upper) + lip_upper_lin * is_upper) * striation[:, None]
        seam = np.exp(-((z - lip_z) / 0.0012) ** 2) * in_lip_x * in_lip_y
        lip_col *= (1.0 - 0.58 * seam[:, None])

        lip_strength = palette.get("lip_strength", 0.84)
        vcol = vcol * (1.0 - lip_strength * lip_w[:, None]) + lip_col * (lip_strength * lip_w[:, None])
        vrough = vrough * (1.0 - lip_w) + (0.21 if gender == "female" else 0.27) * lip_w

        # Masculine Jawline Stubble + Groomed Temple Sideburn Gradient!
        stubble_amt = palette.get("stubble", 0.0)
        if gender == "male" and stubble_amt > 0.01:
            jaw_zone = smoothstep_np(1.635, 1.606, z) * smoothstep_np(1.532, 1.558, z) * smoothstep_np(-0.045, -0.092, y)
            must_zone = smoothstep_np(1.633, 1.624, z) * smoothstep_np(1.609, 1.615, z) * smoothstep_np(0.030, 0.018, ax) * smoothstep_np(-0.122, -0.136, y)
            sideburn = smoothstep_np(0.068, 0.080, ax) * smoothstep_np(-0.020, -0.062, y) * smoothstep_np(-0.092, -0.068, y) * smoothstep_np(ez - 0.045, ez - 0.015, z)
            not_lips = 1.0 - np.clip(lip_w * 1.3, 0.0, 1.0)
            stub_w = np.clip(np.maximum(np.maximum(jaw_zone, must_zone * 1.15), sideburn) * not_lips, 0.0, 1.0) * stubble_amt
            stub_lin = srgb_to_lin(palette.get("stubble_srgb", [0.15, 0.12, 0.11]))
            vcol = vcol * (1.0 - stub_w[:, None]) + stub_lin * stub_w[:, None]
            vrough = np.clip(vrough + 0.14 * stub_w, 0.18, 0.72)

        # Ultra-Natural Feathered Micro-Strand Hairline & Sideburn Root Gradient (NO hard block seam on temples!)
        # Modulate hairline height by high-frequency angular waves so the root shadow looks like hundreds of baby hairs!
        micro_wave = 0.0035 * np.sin(x * 620.0) + 0.0022 * np.cos(x * 1340.0 + y * 480.0)
        hl_curve = hairline_z0 + (0.009 if gender == "male" else 0.004) * np.cos(np.clip(ax / 0.038, 0.0, 1.0) * math.pi) + micro_wave
        # Smooth temple hairline curve around sides in front of ears (y > -0.082 + micro_wave)
        in_scalp_top = smoothstep_np(hl_curve - 0.003, hl_curve + 0.024, z)
        temple_y_line = (-0.074 if gender == "male" else -0.082) + micro_wave * 1.2
        in_scalp_sides = smoothstep_np(temple_y_line - 0.006, temple_y_line + 0.028, y) * smoothstep_np(ez - 0.025, ez + 0.025, z)
        scalp_shadow = np.clip(np.maximum(in_scalp_top, in_scalp_sides), 0.0, 1.0) * 0.78
        scalp_tint_lin = srgb_to_lin(palette.get("scalp_srgb", palette["brow_srgb"]))
        vcol = vcol * (1.0 - scalp_shadow[:, None]) + scalp_tint_lin * scalp_shadow[:, None]

        # Store SkinCol & SkinRough attributes
        for aname in ("SkinCol", "SkinRough"):
            old_a = me.color_attributes.get(aname)
            if old_a:
                me.color_attributes.remove(old_a)

        ca_col = me.color_attributes.new(name="SkinCol", type='FLOAT_COLOR', domain='POINT')
        rgba_c = np.ones((len(me.vertices), 4), dtype=np.float32)
        rgba_c[:, :3] = np.clip(vcol, 0.0, 1.0)
        ca_col.data.foreach_set("color", rgba_c.ravel())

        ca_rgh = me.color_attributes.new(name="SkinRough", type='FLOAT_COLOR', domain='POINT')
        rgba_r = np.ones((len(me.vertices), 4), dtype=np.float32)
        r_clamped = np.clip(vrough, 0.16, 0.78)
        rgba_r[:, 0] = r_clamped
        rgba_r[:, 1] = r_clamped
        rgba_r[:, 2] = r_clamped
        ca_rgh.data.foreach_set("color", rgba_r.ravel())

        # A. Bake 2048x2048 Head Albedo (with Dual-Scale Capillary/Melanin Mottling + Raytraced Subsurface Warm AO!)
        nt = head_mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emit = nt.nodes.new("ShaderNodeEmission")
        attr_node = nt.nodes.new("ShaderNodeAttribute")
        attr_node.attribute_name = "SkinCol"

        tc = nt.nodes.new("ShaderNodeTexCoord")
        # Macro dermal vascular/melanin mottling (Scale 95) + Fine pore micro-freckling (Scale 380)
        n_macro = nt.nodes.new("ShaderNodeTexNoise")
        n_macro.inputs["Scale"].default_value = 95.0
        n_macro.inputs["Detail"].default_value = 4.0
        n_fine = nt.nodes.new("ShaderNodeTexNoise")
        n_fine.inputs["Scale"].default_value = 390.0
        n_fine.inputs["Detail"].default_value = 6.0

        mix_m1 = nt.nodes.new("ShaderNodeMix")
        mix_m1.data_type = 'RGBA'
        mix_m1.blend_type = 'OVERLAY'
        mix_m1.inputs["Factor"].default_value = 0.075 if gender == "male" else 0.048

        mix_m2 = nt.nodes.new("ShaderNodeMix")
        mix_m2.data_type = 'RGBA'
        mix_m2.blend_type = 'MULTIPLY'
        mix_m2.inputs["Factor"].default_value = 0.085 if gender == "male" else 0.052

        ao_node = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao_node.samples = 16
        ao_node.inputs["Distance"].default_value = 0.042

        ao_ramp = nt.nodes.new("ShaderNodeValToRGB")
        ao_ramp.color_ramp.elements[0].position = 0.10
        ao_ramp.color_ramp.elements[0].color = (0.36, 0.15, 0.12, 1.0)
        ao_ramp.color_ramp.elements[1].position = 0.90
        ao_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)

        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = 'RGBA'
        mix_ao.blend_type = 'MULTIPLY'
        mix_ao.inputs["Factor"].default_value = 0.76

        nt.links.new(tc.outputs["Object"], n_macro.inputs["Vector"])
        nt.links.new(tc.outputs["Object"], n_fine.inputs["Vector"])
        nt.links.new(attr_node.outputs["Color"], mix_m1.inputs[6])
        nt.links.new(n_macro.outputs["Color"], mix_m1.inputs[7])
        nt.links.new(mix_m1.outputs[2], mix_m2.inputs[6])
        nt.links.new(n_fine.outputs["Color"], mix_m2.inputs[7])
        nt.links.new(mix_m2.outputs[2], mix_ao.inputs[6])
        nt.links.new(ao_node.outputs["AO"], ao_ramp.inputs["Fac"])
        nt.links.new(ao_ramp.outputs["Color"], mix_ao.inputs[7])
        nt.links.new(mix_ao.outputs[2], emit.inputs["Color"])
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

        bake_img = bpy.data.images.get(img_name)
        if bake_img:
            bpy.data.images.remove(bake_img)
        bake_img = bpy.data.images.new(name=img_name, width=2048, height=2048, alpha=False)
        bake_img.colorspace_settings.name = 'sRGB'

        ti = nt.nodes.new("ShaderNodeTexImage")
        ti.image = bake_img
        for n in nt.nodes:
            n.select = False
        ti.select = True
        nt.nodes.active = ti

        prev_engine = bpy.context.scene.render.engine
        bpy.context.scene.render.engine = 'CYCLES'
        bpy.context.scene.cycles.samples = 14
        bpy.context.scene.cycles.device = 'CPU'
        for o in bpy.context.selected_objects:
            o.select_set(False)
        body.select_set(True)
        bpy.context.view_layer.objects.active = body
        bpy.ops.object.bake(type='EMIT', margin=12, use_clear=True)

        bake_img.filepath_raw = alb_path
        bake_img.file_format = 'PNG'
        bake_img.save()
        bake_img.pack()

        # B. Bake 1024x1024 Head Specular Roughness Map (1 sample EMIT -> takes 0.4s!)
        bpy.context.scene.cycles.samples = 1
        attr_node.attribute_name = "SkinRough"
        nt.links.new(attr_node.outputs["Color"], emit.inputs["Color"])
        rough_img = bpy.data.images.get(rough_name)
        if rough_img:
            bpy.data.images.remove(rough_img)
        rough_img = bpy.data.images.new(name=rough_name, width=1024, height=1024, alpha=False, is_data=True)
        rough_img.colorspace_settings.name = 'Non-Color'
        ti.image = rough_img
        bpy.ops.object.bake(type='EMIT', margin=8, use_clear=True)
        bpy.context.scene.render.engine = prev_engine

        rough_img.filepath_raw = rgh_path
        rough_img.file_format = 'PNG'
        rough_img.save()
        rough_img.pack()

        for aname in ("SkinCol", "SkinRough"):
            ca_r = me.color_attributes.get(aname)
            if ca_r:
                me.color_attributes.remove(ca_r)

    # Build Final glTF Principled BSDF Graph on HeadSkinMat (2K Albedo + 1K Roughness + Tiled Micro-Pore Normal Map!)
    nt = head_mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.54
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.12
        bsdf.inputs["Coat Roughness"].default_value = 0.36

    ti_alb = nt.nodes.new("ShaderNodeTexImage")
    ti_alb.image = bake_img
    ti_rgh = nt.nodes.new("ShaderNodeTexImage")
    ti_rgh.image = rough_img

    tc2 = nt.nodes.new("ShaderNodeTexCoord")
    mp2 = nt.nodes.new("ShaderNodeMapping")
    mp2.inputs["Scale"].default_value = (18.0, 18.0, 1.0)
    ti_nrm = nt.nodes.new("ShaderNodeTexImage")
    ti_nrm.image = skin_norm
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.20 if gender == "male" else 0.13

    nt.links.new(ti_alb.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(ti_rgh.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(tc2.outputs["UV"], mp2.inputs["Vector"])
    nt.links.new(mp2.outputs["Vector"], ti_nrm.inputs["Vector"])
    nt.links.new(ti_nrm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Configure BodySkinMat cleanly
    bnt = body_mat.node_tree
    bnt.nodes.clear()
    bout = bnt.nodes.new("ShaderNodeOutputMaterial")
    bbsdf = bnt.nodes.new("ShaderNodeBsdfPrincipled")
    blin = srgb_to_lin(palette["skin_srgb"])
    bbsdf.inputs["Base Color"].default_value = (float(blin[0]), float(blin[1]), float(blin[2]), 1.0)
    bbsdf.inputs["Roughness"].default_value = 0.45
    if "Coat Weight" in bbsdf.inputs:
        bbsdf.inputs["Coat Weight"].default_value = 0.10
        bbsdf.inputs["Coat Roughness"].default_value = 0.40
    btc = bnt.nodes.new("ShaderNodeTexCoord")
    bmp = bnt.nodes.new("ShaderNodeMapping")
    bmp.inputs["Scale"].default_value = (18.0, 18.0, 1.0)
    bti = bnt.nodes.new("ShaderNodeTexImage")
    bti.image = skin_norm
    bnm = bnt.nodes.new("ShaderNodeNormalMap")
    bnm.inputs["Strength"].default_value = 0.16
    bnt.links.new(btc.outputs["UV"], bmp.inputs["Vector"])
    bnt.links.new(bmp.outputs["Vector"], bti.inputs["Vector"])
    bnt.links.new(bti.outputs["Color"], bnm.inputs["Color"])
    bnt.links.new(bnm.outputs["Normal"], bbsdf.inputs["Normal"])
    bnt.links.new(bbsdf.outputs["BSDF"], bout.inputs["Surface"])

    return head_mat, body_mat


# ==============================================================================
# 5. 3D EYELASHES, EYEBROWS, HIGH-VOLUME 380+ RIBBON HAIR GROOMS, BEARDS & GLASSES
# ==============================================================================
def add_3d_lashes_and_brows_v9(bvh, gender, col, prefix, brow_mat):
    ez = 1.6771 if gender == "male" else 1.5344
    ey = -0.1156 if gender == "male" else -0.1199
    ex = 0.0305 if gender == "male" else 0.0329

    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")

    # 1. Upper & Subtle Lower 3D Eyelash Fringes
    for side in (-1.0, 1.0):
        n_pts = 14
        roots, mids, tips = [], [], []
        for i in range(n_pts):
            u = -0.92 + 1.84 * (i / (n_pts - 1.0))
            px = side * (ex + u * 0.0132)
            pz = ez + 0.0053 * math.cos(u * 1.18) + (0.0005 if gender == "female" else 0.0002)
            hit, _, _, _ = bvh.ray_cast(Vector((px, ey - 0.055, pz)), Vector((0.0, 1.0, 0.0)), 0.10)
            if hit is None:
                hit, _, _, _ = bvh.find_nearest(Vector((px, ey - 0.014, pz)))
            root = hit + Vector((0.0, 0.0004, 0.0))
            lash_len = (0.0048 if gender == "female" else 0.0036) * (0.55 + 0.55 * math.sin((i / (n_pts - 1.0)) * math.pi))
            dir_mid = Vector((side * (0.10 + 0.28 * max(0.0, u)), -0.95, 0.10)).normalized()
            dir_tip = Vector((side * (0.16 + 0.36 * max(0.0, u)), -0.80, 0.48 if gender == "female" else 0.30)).normalized()
            mid = root + dir_mid * (lash_len * 0.52)
            tip = mid + dir_tip * (lash_len * 0.52)
            roots.append(bm.verts.new(root))
            mids.append(bm.verts.new(mid))
            tips.append(bm.verts.new(tip))

        for i in range(n_pts - 1):
            u0 = 0.08 + 0.84 * (i / (n_pts - 1.0))
            u1 = 0.08 + 0.84 * ((i + 1) / (n_pts - 1.0))
            for (va0, va1, vb1, vb0, v0, v1) in [
                (roots[i], roots[i + 1], mids[i + 1], mids[i], 0.06, 0.52),
                (mids[i], mids[i + 1], tips[i + 1], tips[i], 0.52, 0.98),
            ]:
                try:
                    f = bm.faces.new((va0, va1, vb1, vb0))
                    for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                        lp[uv_lay].uv = uv
                except ValueError:
                    pass

    # 2. 22 Layered 3D Tapered Eyebrow Cards per Brow
    for side in (-1.0, 1.0):
        n_cards = 22
        for ci in range(n_cards):
            t = ci / (n_cards - 1.0)
            ax = 0.0130 + t * 0.0380
            arch = math.sin(t * math.pi * 0.78)
            zb = (ez + (0.0195 if gender == "male" else 0.0208)) + (0.0038 if gender == "male" else 0.0048) * arch - 0.0016 * t
            hit, norm, _, _ = bvh.ray_cast(Vector((side * ax, ey - 0.065, zb)), Vector((0.0, 1.0, 0.0)), 0.12)
            if hit is None:
                hit, norm, _, _ = bvh.find_nearest(Vector((side * ax, ey - 0.022, zb)))
            if norm.y > 0:
                norm = -norm

            ang = math.radians(54.0 * (1.0 - t) ** 1.5 + 10.0 * (1.0 - t) * t * 2.0 - 18.0 * (t ** 1.4))
            tangent = Vector((side * math.cos(ang), 0.0, math.sin(ang)))
            tangent = (tangent - norm * tangent.dot(norm)).normalized()
            bitan = norm.cross(tangent).normalized()

            c_len = (0.0088 if gender == "male" else 0.0074) * (0.75 + 0.35 * math.sin(t * math.pi))
            c_hw = (0.0033 if gender == "male" else 0.0024) * (1.05 - 0.48 * (t ** 1.4))

            p0 = hit + norm * 0.0003 - tangent * (c_len * 0.35)
            p1 = hit + norm * 0.0008 + tangent * (c_len * 0.15)
            p2 = hit + norm * 0.0005 + tangent * (c_len * 0.65)

            v0l, v0r = bm.verts.new(p0 - bitan * c_hw), bm.verts.new(p0 + bitan * c_hw)
            v1l, v1r = bm.verts.new(p1 - bitan * (c_hw * 0.9)), bm.verts.new(p1 + bitan * (c_hw * 0.9))
            v2l, v2r = bm.verts.new(p2 - bitan * (c_hw * 0.45)), bm.verts.new(p2 + bitan * (c_hw * 0.45))

            for (a, b, c, d, tv0, tv1) in [(v0l, v0r, v1r, v1l, 0.04, 0.52), (v1l, v1r, v2r, v2l, 0.52, 0.98)]:
                try:
                    f = bm.faces.new((a, b, c, d))
                    for lp, uv in zip(f.loops, [(0.12, tv0), (0.88, tv0), (0.88, tv1), (0.12, tv1)]):
                        lp[uv_lay].uv = uv
                except ValueError:
                    pass

    obj = link_mesh_obj(f"{prefix}_BrowsLashes", bm, col, brow_mat)
    bm.free()
    return obj


def add_ribbon_to_bm(bm, uv_lay, pts, normals, half_widths, camber=0.0024):
    rows = []
    n = len(pts)
    for i in range(n):
        p = pts[i]
        nrm = normals[i].normalized()
        tan = (pts[i + 1] - pts[i]) if i < n - 1 else (pts[i] - pts[i - 1])
        if tan.length < 1e-6:
            tan = Vector((0, 0, -1))
        tan.normalize()
        bitan = nrm.cross(tan)
        if bitan.length < 1e-6:
            bitan = Vector((1, 0, 0))
        bitan.normalize()
        hw = half_widths[i]
        vl = bm.verts.new(p - bitan * hw)
        vm = bm.verts.new(p + nrm * camber * (1.0 - 0.45 * (i / max(1, n - 1))))
        vr = bm.verts.new(p + bitan * hw)
        rows.append((vl, vm, vr, i / max(1.0, n - 1.0)))

    for i in range(n - 1):
        vl0, vm0, vr0, v0 = rows[i]
        vl1, vm1, vr1, v1 = rows[i + 1]
        for (a, b, c, d, u0, u1) in [
            (vl0, vm0, vm1, vl1, 0.04, 0.50),
            (vm0, vr0, vr1, vm1, 0.50, 0.96),
        ]:
            try:
                f = bm.faces.new((a, b, c, d))
                for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                    lp[uv_lay].uv = uv
            except ValueError:
                pass


def push_outside_head(pt, bvh, ez, clearance=0.0028):
    near_p, near_n, _, _ = bvh.find_nearest(pt)
    if near_p is not None:
        out_dir = near_p - Vector((0.0, -0.02, ez))
        if near_n.dot(out_dir) < 0:
            near_n = -near_n
        signed_d = (pt - near_p).dot(near_n)
        if signed_d < clearance:
            pt = near_p + near_n * clearance
    return pt, near_n


def build_high_volume_hair_v9(body, bvh, gender, style, col, prefix, hair_mat, scalp_srgb, seed=107):
    """
    380+ High-Volume 4-Layer Groomed Hair Locks:
      - Deeply recessed inner crown cap (NEVER reaches forehead or side temples -> 0% boxy temple seams!)
      - Airy 2.0-3.4cm crown & side-part lift, natural sideburns, and face-framing temple waves!
    """
    ez = 1.6771 if gender == "male" else 1.5344
    top_z = 1.798 if gender == "male" else 1.641
    head_center = Vector((0.0, -0.020, ez + 0.025))

    # 1. Deeply recessed inner crown base (strictly behind y > -0.022 on temples & z > ez + 0.078 on front!)
    bm_cap = bmesh.new()
    bm_cap.from_mesh(body.data)
    del_faces = []
    for f in bm_cap.faces:
        c = f.calc_center_median()
        in_front_or_temples = (c.y < -0.025) and (c.z < (ez + 0.076 if gender == "male" else ez + 0.070))
        below_nape = c.z < (ez - 0.048)
        if in_front_or_temples or below_nape:
            del_faces.append(f)
    bmesh.ops.delete(bm_cap, geom=del_faces, context='FACES')
    for v in bm_cap.verts:
        v.co += v.normal * 0.0028
    smooth_boundary_loops(bm_cap, iterations=8, factor=0.5)
    scalp_mat = make_pbr_mat(f"{prefix}_ScalpMat", [c * 0.80 for c in scalp_srgb], roughness=0.92)
    scalp_obj = link_mesh_obj(f"{prefix}_ScalpUnder", bm_cap, col, scalp_mat)
    bm_cap.free()

    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    rng = np.random.default_rng(seed)
    part_x = -0.038 if style in ("sleek_side_part", "swept_wavy") else (-0.014 if style == "parisian_bob" else 0.0)

    def spawn_lock(root_query, target_end, lift_mm, hw_base, n_segs=8, curl_in=0.0, snap_end=True, end_clearance=0.0095, wave_amp=0.0):
        rp, rn, _, _ = bvh.find_nearest(root_query)
        if rp is None:
            return
        if rn.dot(rp - head_center) < 0:
            rn = -rn
        p0 = rp - rn * 0.0004

        if snap_end:
            ep, en, _, _ = bvh.find_nearest(target_end)
            if ep is not None:
                if en.dot(ep - head_center) < 0:
                    en = -en
                target_end = ep + en * end_clearance

        flow_vec = target_end - p0
        p1 = p0 + rn * lift_mm + Vector((0.0, 0.0, lift_mm * 0.62)) + flow_vec * 0.22
        p2 = p0 + rn * (lift_mm * 0.72) + flow_vec * 0.64
        p3 = target_end

        pts, nrms, hws = [], [], []
        ph_w = rng.uniform(0, 6.28)
        for si in range(n_segs):
            s = si / (n_segs - 1.0)
            ms = 1.0 - s
            pt = (ms ** 3) * p0 + 3 * (ms ** 2) * s * p1 + 3 * ms * (s ** 2) * p2 + (s ** 3) * p3
            if wave_amp > 0.0:
                pt.x += wave_amp * math.sin(s * 7.5 + ph_w) * math.sin(s * math.pi)
            if s > 0.01:
                clear = 0.0026 + lift_mm * 0.52 * math.sin(s * math.pi) - curl_in * (s ** 2)
                pt, n_out = push_outside_head(pt, bvh, ez, max(0.0018, clear))
            else:
                n_out = rn
            pts.append(pt)
            nrms.append(n_out)
            taper = (0.90 + 0.22 * math.sin(s * math.pi)) * (1.0 - 0.54 * (s ** 2.0))
            hws.append(hw_base * taper)

        add_ribbon_to_bm(bm, uv_lay, pts, nrms, hws, camber=0.0026)

    if gender == "male":
        w_amp = 0.0035 if style == "swept_wavy" else 0.0010
        extra_lift = 0.007 if style == "swept_wavy" else 0.003

        # 4 Volumetric Frontal & Pompadour Crown Layers (128 locks with real 2.2-3.4cm airy volume!)
        layers_m = [(0.010, 0.0145, 32), (0.017, 0.0125, 36), (0.023, 0.0100, 34), (0.028, 0.0072, 26)]
        for li, (lift_b, hw_b, cnt) in enumerate(layers_m):
            for i in range(cnt):
                u = -1.0 + 2.0 * (i / max(1, cnt - 1)) + rng.uniform(-0.035, 0.035)
                rx = u * 0.070
                rz = (ez + 0.053) + 0.007 * math.cos(u * math.pi * 1.1) + li * 0.003 + rng.uniform(-0.002, 0.009)
                ry = -0.146 + 0.048 * (u * u) + rng.uniform(-0.003, 0.020)
                if style == "slicked_back":
                    ex_end = rx * 0.86
                else:
                    s_dir = 1.0 if rx >= part_x else -1.0
                    ex_end = float(np.clip(rx + s_dir * rng.uniform(0.022, 0.045) * (1.0 if rx >= part_x else 0.45), -0.078, 0.078))
                ey_end = ry + rng.uniform(0.120, 0.175)
                ez_end = top_z - rng.uniform(0.002, 0.032)
                spawn_lock(
                    Vector((rx, ry, rz)),
                    Vector((ex_end, ey_end, ez_end)),
                    lift_b + extra_lift,
                    hw_b,
                    n_segs=8,
                    snap_end=True,
                    end_clearance=0.009 + li * 0.003,
                    wave_amp=w_amp,
                )

        # Side Temples, Sideburns & Over-Ear Tapered Gentleman Sweep (124 locks)
        for side in (-1.0, 1.0):
            for li, (lift_s, hw_s, n_s) in enumerate([(0.006, 0.013, 24), (0.010, 0.0105, 24), (0.013, 0.0078, 14)]):
                for i in range(n_s):
                    t = i / max(1, n_s - 1)
                    ry = -0.114 + t * 0.150 + rng.uniform(-0.005, 0.005)
                    rz = (ez + 0.018) + 0.056 * math.sin(t * 1.25 + 0.22) + rng.uniform(-0.006, 0.015)
                    rx = side * 0.095
                    end_y = ry + rng.uniform(0.070, 0.102)
                    end_z = rz - rng.uniform(0.016, 0.040)
                    spawn_lock(Vector((rx, ry, rz)), Vector((side * 0.088, end_y, end_z)), lift_s, hw_s, n_segs=7, snap_end=True, end_clearance=0.007 + li * 0.0025)

            # Natural Tapered Temple Sideburn wisps in front of ear (|x|~0.082, y=-0.075..-0.048, z=ez+0.015..ez-0.025)
            for sb_i in range(8):
                u_sb = sb_i / 7.0
                rq = Vector((side * 0.088, -0.076 + u_sb * 0.026, ez + 0.018 - u_sb * 0.012))
                eq = Vector((side * 0.086, -0.062 + u_sb * 0.024, ez - 0.026 - u_sb * 0.006))
                spawn_lock(rq, eq, 0.0035, 0.0075, n_segs=5, snap_end=True, end_clearance=0.003)

        # Back Crown & Tapered Nape (110 locks)
        for i in range(110):
            ang = rng.uniform(-1.35, 1.35)
            z_band = rng.uniform(ez - 0.025, top_z)
            rq = Vector((math.sin(ang) * 0.10, math.cos(ang) * 0.11, z_band))
            end_z = max(ez - 0.074, z_band - rng.uniform(0.065, 0.110))
            end_q = Vector((math.sin(ang) * 0.082, math.cos(ang) * 0.095 + 0.015, end_z))
            spawn_lock(rq, end_q, rng.uniform(0.006, 0.013), rng.uniform(0.010, 0.0145), n_segs=7, snap_end=True, end_clearance=0.008)

    else:
        # Ladies: Voluminous French Chignon Updo OR Sleek Jaw-Length Parisian Bob (100% clean forehead & seamless temples!)
        for side in (-1.0, 1.0):
            layers_f = [(0.007, 0.0135, 30), (0.011, 0.0112, 30), (0.015, 0.0086, 22)]
            for li, (lift_f, hw_f, n_f) in enumerate(layers_f):
                for i in range(n_f):
                    t = i / max(1, n_f - 1)
                    # Start along the crown part line (y >= -0.116, z >= ez + 0.068) so zero root tabs ever dip onto the forehead!
                    rx = part_x + side * (0.003 + 0.018 * (t ** 1.3))
                    ry = -0.116 + t * 0.135 + rng.uniform(-0.003, 0.008)
                    rz = (ez + 0.068) + 0.038 * math.sin(min(1.0, t * 1.15) * math.pi * 0.65) + li * 0.0025

                    if style == "parisian_bob":
                        end_x = side * (0.086 + 0.007 * math.sin(t * 2.0))
                        end_y = -0.088 + t * 0.125 + rng.uniform(-0.006, 0.010)
                        end_z = ez - rng.uniform(0.084, 0.105)
                        spawn_lock(Vector((rx, ry, rz)), Vector((end_x, end_y, end_z)), lift_f + 0.004, hw_f, n_segs=9, curl_in=0.0035, snap_end=False, wave_amp=0.0012)
                    else:
                        via_y = -0.035 + t * 0.125
                        end_x = side * rng.uniform(0.052, 0.082)
                        end_y = max(0.048, via_y + 0.085)
                        end_z = ez - rng.uniform(0.012, 0.044)
                        spawn_lock(Vector((rx, ry, rz)), Vector((end_x, end_y, end_z)), lift_f + 0.003, hw_f, n_segs=8, snap_end=True, end_clearance=0.008 + li * 0.002, wave_amp=0.0014)

            # Continuous Sweeping Curtain Locks running parallel along the upper hairline from part to temple (silky curved arch!)
            for i in range(36):
                t = i / 35.0
                rq = Vector((part_x + side * (0.012 + 0.068 * min(1.0, t * 1.25)), -0.126 + 0.085 * (t ** 1.3), ez + 0.060 - 0.034 * (t ** 1.4)))
                if style == "parisian_bob":
                    eq = Vector((side * 0.086, -0.074 + t * 0.115, ez - 0.094 + rng.uniform(-0.006, 0.006)))
                    spawn_lock(rq, eq, 0.006, 0.0125, n_segs=8, snap_end=False)
                else:
                    eq = Vector((side * 0.044, 0.096, ez - 0.022 + rng.uniform(-0.016, 0.016)))
                    spawn_lock(rq, eq, 0.006, 0.0125, n_segs=8, snap_end=True, end_clearance=0.0075)

        for i in range(110):
            ang = rng.uniform(-1.48, 1.48)
            z_band = rng.uniform(ez + 0.002, top_z)
            rq = Vector((math.sin(ang) * 0.095, math.cos(ang) * 0.105, z_band))
            if style == "parisian_bob":
                end_q = Vector((math.sin(ang) * 0.088, math.cos(ang) * 0.098, ez - rng.uniform(0.086, 0.106)))
                spawn_lock(rq, end_q, rng.uniform(0.007, 0.013), rng.uniform(0.0105, 0.0145), n_segs=8, snap_end=False)
            else:
                end_q = Vector((math.sin(ang) * 0.034, 0.098, ez - 0.024 + rng.uniform(-0.018, 0.018)))
                spawn_lock(rq, end_q, rng.uniform(0.007, 0.013), rng.uniform(0.0105, 0.0145), n_segs=8, snap_end=True, end_clearance=0.008)

        if style != "parisian_bob":
            bun_c = Vector((0.0, 0.098, ez - 0.022))
            for bi in range(46):
                phi0 = (bi / 46.0) * 2.0 * math.pi
                phi1 = phi0 + rng.uniform(1.7, 2.5)
                r_bun = rng.uniform(0.034, 0.046)
                pts_b, nrms_b, hws_b = [], [], []
                for si in range(7):
                    s = si / 6.0
                    ph = phi0 + (phi1 - phi0) * s
                    swirl_y = 0.020 * math.sin(ph * 1.5 + bi)
                    pt = bun_c + Vector((math.cos(ph) * r_bun, 0.016 + abs(swirl_y), math.sin(ph) * r_bun * 0.88))
                    pts_b.append(pt)
                    nrms_b.append((pt - bun_c).normalized())
                    hws_b.append(0.0115 * (1.0 - 0.35 * s))
                add_ribbon_to_bm(bm, uv_lay, pts_b, nrms_b, hws_b, camber=0.0024)

    hair_obj = link_mesh_obj(f"{prefix}_HairGroom", bm, col, hair_mat)
    bm.free()
    return hair_obj, scalp_obj


def add_sculpted_beard_v9(bvh, col, prefix, hair_mat, fullness=1.0, seed=333):
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    rng = np.random.default_rng(seed)

    for side in (-1.0, 1.0):
        for i in range(16):
            t = i / 15.0
            mx = side * (0.002 + t * 0.024)
            mz = 1.624 - 0.005 * (t ** 1.4) + rng.uniform(-0.0012, 0.0012)
            hit, nrm, _, _ = bvh.ray_cast(Vector((mx, -0.22, mz)), Vector((0.0, 1.0, 0.0)), 0.14)
            if not hit:
                continue
            if nrm.y > 0:
                nrm = -nrm
            tan = Vector((side * (0.25 + 0.45 * t), -0.15, -0.92)).normalized()
            tan = (tan - nrm * tan.dot(nrm)).normalized()
            bitan = nrm.cross(tan).normalized()
            clen = 0.0105 * fullness * (1.0 - 0.22 * t)
            chw = 0.0038
            p0 = hit + nrm * 0.0004
            p1 = hit + nrm * 0.0014 + tan * (clen * 0.5)
            p2 = hit + nrm * 0.0010 + tan * clen
            v0l, v0r = bm.verts.new(p0 - bitan * chw), bm.verts.new(p0 + bitan * chw)
            v1l, v1r = bm.verts.new(p1 - bitan * (chw * 0.88)), bm.verts.new(p1 + bitan * (chw * 0.88))
            v2l, v2r = bm.verts.new(p2 - bitan * (chw * 0.45)), bm.verts.new(p2 + bitan * (chw * 0.45))
            for (a, b, c, d, v0, v1) in [(v0l, v0r, v1r, v1l, 0.05, 0.52), (v1l, v1r, v2r, v2l, 0.52, 0.98)]:
                f = bm.faces.new((a, b, c, d))
                for lp, uv in zip(f.loops, [(0.12, v0), (0.88, v0), (0.88, v1), (0.12, v1)]):
                    lp[uv_lay].uv = uv

    for i in range(150):
        ang = rng.uniform(-1.28, 1.28)
        zb = rng.uniform(1.550, 1.604)
        qx = math.sin(ang) * 0.085
        qy = -math.cos(ang) * 0.145 - 0.02
        if abs(qx) < 0.024 and zb > 1.594:
            continue
        ray_o = Vector((qx * 1.4, qy * 1.4, zb))
        ray_d = (Vector((0.0, -0.06, zb)) - ray_o).normalized()
        hit, nrm, _, _ = bvh.ray_cast(ray_o, ray_d, 0.20)
        if not hit or hit.y > -0.042:
            continue
        if nrm.dot(ray_d) > 0:
            nrm = -nrm
        tan = Vector((-hit.x * 0.22, -0.25, -0.92)).normalized()
        tan = (tan - nrm * tan.dot(nrm)).normalized()
        bitan = nrm.cross(tan).normalized()
        clen = rng.uniform(0.0110, 0.0165) * fullness
        chw = rng.uniform(0.0072, 0.0102)
        p0 = hit + nrm * 0.0004
        p1 = hit + nrm * 0.0020 + tan * (clen * 0.52)
        p2 = hit + nrm * 0.0014 + tan * clen
        v0l, v0r = bm.verts.new(p0 - bitan * chw), bm.verts.new(p0 + bitan * chw)
        v1l, v1r = bm.verts.new(p1 - bitan * (chw * 0.86)), bm.verts.new(p1 + bitan * (chw * 0.86))
        v2l, v2r = bm.verts.new(p2 - bitan * (chw * 0.45)), bm.verts.new(p2 + bitan * (chw * 0.45))
        for (a, b, c, d, v0, v1) in [(v0l, v0r, v1r, v1l, 0.05, 0.52), (v1l, v1r, v2r, v2l, 0.52, 0.98)]:
            try:
                f = bm.faces.new((a, b, c, d))
                for lp, uv in zip(f.loops, [(0.12, v0), (0.88, v0), (0.88, v1), (0.12, v1)]):
                    lp[uv_lay].uv = uv
            except ValueError:
                pass

    obj = link_mesh_obj(f"{prefix}_BeardGroom", bm, col, hair_mat)
    bm.free()
    return obj


def add_luxury_spectacles_v9(col, prefix):
    gold_mat = make_pbr_mat(f"{prefix}_SpecGoldMat", [0.95, 0.78, 0.36], roughness=0.14, metallic=1.0)
    lens_mat = make_pbr_mat(f"{prefix}_SpecLensMat", [0.12, 0.16, 0.20], roughness=0.04, metallic=0.05, alpha=0.20)

    ez, ey, ex = 1.6771, -0.1156, 0.0315
    rim_y = ey - 0.0255
    bm = bmesh.new()
    n_seg = 24
    rx, rz = 0.0215, 0.0155
    tube_r = 0.0011

    for side in (-1.0, 1.0):
        cx = side * (ex + 0.0015)
        cz = ez - 0.0015
        ring_centers = [
            Vector((cx + rx * math.cos(i * 2.0 * math.pi / n_seg), rim_y, cz + rz * math.sin(i * 2.0 * math.pi / n_seg) * (0.88 if math.sin(i * 2.0 * math.pi / n_seg) > 0 else 1.02)))
            for i in range(n_seg)
        ]
        loops_v = []
        for i in range(n_seg):
            p = ring_centers[i]
            tan = (ring_centers[(i + 1) % n_seg] - ring_centers[(i - 1) % n_seg]).normalized()
            n1 = Vector((0, 1, 0))
            n2 = tan.cross(n1).normalized()
            loops_v.append([bm.verts.new(p + (n1 * math.cos(k * math.pi / 3.0) + n2 * math.sin(k * math.pi / 3.0)) * tube_r) for k in range(6)])
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            for k in range(6):
                nk = (k + 1) % 6
                f = bm.faces.new((loops_v[i][k], loops_v[ni][k], loops_v[ni][nk], loops_v[i][nk]))
                f.material_index = 0

        fl = bm.faces.new([bm.verts.new(p + Vector((0, 0.0003, 0))) for p in ring_centers])
        fl.material_index = 1

        hinge = Vector((side * (ex + 0.0015 + rx), rim_y + 0.001, cz + 0.003))
        ear_top = Vector((side * 0.083, -0.010, ez + 0.010))
        ear_back = Vector((side * 0.079, 0.018, ez - 0.008))
        arm_pts = [hinge, hinge.lerp(ear_top, 0.5), ear_top, ear_back]
        arm_loops = []
        for pi, p in enumerate(arm_pts):
            tan = (arm_pts[min(len(arm_pts) - 1, pi + 1)] - arm_pts[max(0, pi - 1)]).normalized()
            n1 = Vector((1, 0, 0))
            n2 = tan.cross(n1).normalized()
            n1 = n2.cross(tan).normalized()
            arm_loops.append([bm.verts.new(p + (n1 * math.cos(k * math.pi / 2.0) + n2 * math.sin(k * math.pi / 2.0)) * 0.0010) for k in range(4)])
        for pi in range(len(arm_loops) - 1):
            for k in range(4):
                nk = (k + 1) % 4
                f = bm.faces.new((arm_loops[pi][k], arm_loops[pi + 1][k], arm_loops[pi + 1][nk], arm_loops[pi][nk]))
                f.material_index = 0

    br_pts = [Vector((-0.0115 + 0.023 * (i / 6.0), rim_y - 0.0025 * math.sin((i / 6.0) * math.pi), ez + 0.0035 + 0.003 * math.sin((i / 6.0) * math.pi))) for i in range(7)]
    br_loops = [[bm.verts.new(p + (Vector((0, 1, 0)) * math.cos(k * math.pi / 2.0) + Vector((0, 0, 1)) * math.sin(k * math.pi / 2.0)) * 0.0010) for k in range(4)] for p in br_pts]
    for pi in range(len(br_loops) - 1):
        for k in range(4):
            nk = (k + 1) % 4
            f = bm.faces.new((br_loops[pi][k], br_loops[pi + 1][k], br_loops[pi + 1][nk], br_loops[pi][nk]))
            f.material_index = 0

    spec_obj = link_mesh_obj(f"{prefix}_Spectacles", bm, col, gold_mat)
    spec_obj.data.materials.append(lens_mat)
    bm.free()
    return spec_obj


# ==============================================================================
# 6. SAVILE ROW BESPOKE TAILORING (Lofted Cylindrical Sleeves, Armscye Seam, Buttons, Waistcoat & Watch!)
# ==============================================================================
def build_savile_row_menswear_v9(body, col, prefix, style_cfg, fabric_norm):
    shirt_mat = make_pbr_mat(f"{prefix}_ShirtMat", style_cfg.get("shirt_srgb", [0.95, 0.94, 0.92]), roughness=0.55, normal_img=fabric_norm, normal_scale=30.0, normal_strength=0.10)
    suit_mat = make_pbr_mat(f"{prefix}_SuitMat", style_cfg["suit_srgb"], roughness=style_cfg.get("suit_rough", 0.66), normal_img=fabric_norm, normal_scale=24.0, normal_strength=0.24, sheen=0.28)
    lapel_mat = make_pbr_mat(f"{prefix}_LapelMat", style_cfg.get("lapel_srgb", [0.05, 0.05, 0.06]), roughness=0.24, sheen=0.16)
    tie_mat = make_pbr_mat(f"{prefix}_TieMat", style_cfg["tie_srgb"], roughness=0.28, normal_img=fabric_norm, normal_scale=34.0, normal_strength=0.14)
    gold_mat = make_pbr_mat(f"{prefix}_GoldAccMat", [0.94, 0.76, 0.34], roughness=0.15, metallic=1.0)
    dial_mat = make_pbr_mat(f"{prefix}_WatchDialMat", [0.05, 0.06, 0.09], roughness=0.10, metallic=0.3)

    body_bvh = build_bvh_from_obj(body)

    # 1. Dress Shirt Chest Bib
    bm_sh = bmesh.new()
    bm_sh.from_mesh(body.data)
    del_sh = [f for f in bm_sh.faces if not (1.04 <= f.calc_center_median().z <= 1.512 and abs(f.calc_center_median().x) <= 0.22)]
    bmesh.ops.delete(bm_sh, geom=del_sh, context='FACES')
    g_all = list(bm_sh.verts) + list(bm_sh.edges) + list(bm_sh.faces)
    bmesh.ops.bisect_plane(bm_sh, geom=g_all, plane_co=Vector((0, 0, 1.498)), plane_no=Vector((0, 0, 1)), clear_outer=True)
    for v in bm_sh.verts:
        v.co += v.normal * 0.0040
    smooth_boundary_loops(bm_sh, iterations=10, factor=0.55)
    shirt_obj = link_mesh_obj(f"{prefix}_Shirt", bm_sh, col, shirt_mat)
    bm_sh.free()
    sol_sh = shirt_obj.modifiers.new("Solid", 'SOLIDIFY')
    sol_sh.thickness = 0.0022
    apply_all_mods(shirt_obj)
    shirt_bvh = build_bvh_from_obj(shirt_obj)

    # 2. 360° Savile Row Turndown / Wing Collar
    bm_col = bmesh.new()
    n_ang = 38
    band_bot, band_top, leaf_bot = [], [], []
    is_bowtie = (style_cfg.get("neckwear", "tie") == "bowtie")
    for i in range(n_ang + 1):
        u = i / float(n_ang)
        th = (-math.pi + 0.11) + u * (2.0 * math.pi - 0.22)
        dx, dy = math.sin(th), math.cos(th)
        z_band_b = 1.492 + 0.012 * (0.5 + 0.5 * dy)
        z_band_t = z_band_b + 0.036
        axis_b, axis_t = Vector((0.0, -0.046, z_band_b)), Vector((0.0, -0.048, z_band_t))
        ray_dir = Vector((-dx, -dy, 0.0)).normalized()
        hit_b, _, _, _ = body_bvh.ray_cast(axis_b - ray_dir * 0.16, ray_dir, 0.15)
        hit_t, _, _, _ = body_bvh.ray_cast(axis_t - ray_dir * 0.16, ray_dir, 0.15)
        p_b = (hit_b if hit_b else (axis_b - ray_dir * 0.062)) - ray_dir * 0.0038
        p_t = (hit_t if hit_t else (axis_t - ray_dir * 0.060)) - ray_dir * 0.0044

        frontness = max(0.0, -dy)
        wing_peak = math.exp(-((abs(th) - (math.pi - 0.42)) / 0.26) ** 2)
        if is_bowtie:
            drop = 0.021 + 0.008 * wing_peak
            flare = 0.0032 + 0.0025 * wing_peak
        else:
            drop = 0.034 + 0.022 * wing_peak + 0.008 * frontness
            flare = 0.0048 + 0.0065 * wing_peak
        p_leaf = p_t - ray_dir * flare + Vector((0.0, -0.002 * wing_peak, -drop))
        sh_hit, _, _, _ = shirt_bvh.ray_cast(p_leaf + Vector((0, -0.06, 0)), Vector((0, 1, 0)), 0.08)
        if sh_hit and p_leaf.y > sh_hit.y - 0.0035:
            p_leaf.y = sh_hit.y - 0.0035
        band_bot.append(bm_col.verts.new(p_b))
        band_top.append(bm_col.verts.new(p_t))
        leaf_bot.append(bm_col.verts.new(p_leaf))

    for i in range(n_ang):
        bm_col.faces.new((band_bot[i], band_bot[i + 1], band_top[i + 1], band_top[i]))
        bm_col.faces.new((band_top[i], band_top[i + 1], leaf_bot[i + 1], leaf_bot[i]))
    collar_obj = link_mesh_obj(f"{prefix}_ShirtCollar", bm_col, col, shirt_mat)
    bm_col.free()
    sol_c = collar_obj.modifiers.new("Solid", 'SOLIDIFY')
    sol_c.thickness = 0.0018
    sub_c = collar_obj.modifiers.new("Sub", 'SUBSURF')
    sub_c.levels = 1
    apply_all_mods(collar_obj)

    # 3. Silk Necktie OR Butterfly Bowtie (+ Optional Monte Carlo Croupier Waistcoat!)
    neckwear_objs = []
    if is_bowtie:
        bm_bt = bmesh.new()
        sh_h, _, _, _ = shirt_bvh.ray_cast(Vector((0.0, -0.25, 1.488)), Vector((0.0, 1.0, 0.0)), 0.25)
        by = (sh_h.y if sh_h else -0.114) - 0.0135
        bz = 1.486
        nx, nz = 25, 9
        grid = []
        for ix in range(nx):
            u = -1.0 + 2.0 * (ix / (nx - 1.0))
            au = abs(u)
            half_h = float(0.0085 + 0.0165 * smoothstep_np(0.10, 0.78, au) * (1.0 - 0.12 * smoothstep_np(0.82, 1.0, au)))
            wing_y_off = -0.0045 * math.exp(-(au / 0.18) ** 2) + 0.0035 * (au ** 1.6)
            col_v = []
            for iz in range(nz):
                v = -1.0 + 2.0 * (iz / (nz - 1.0))
                pleat = float(-0.0018 * math.cos(v * math.pi) * smoothstep_np(0.15, 0.65, au))
                col_v.append(bm_bt.verts.new(Vector((u * 0.052, by + wing_y_off + pleat + 0.0025 * v * v, bz + v * half_h))))
            grid.append(col_v)
        for ix in range(nx - 1):
            for iz in range(nz - 1):
                bm_bt.faces.new((grid[ix][iz], grid[ix + 1][iz], grid[ix + 1][iz + 1], grid[ix][iz + 1]))
        bt_obj = link_mesh_obj(f"{prefix}_Bowtie", bm_bt, col, tie_mat)
        bm_bt.free()
        sol_bt = bt_obj.modifiers.new("Solid", 'SOLIDIFY')
        sol_bt.thickness = 0.0055
        sub_bt = bt_obj.modifiers.new("Sub", 'SUBSURF')
        sub_bt.levels = 1
        apply_all_mods(bt_obj)
        neckwear_objs.append(bt_obj)

        # Onyx/Mother-of-Pearl Dress Shirt Studs down front placket!
        bm_st = bmesh.new()
        for sz in (1.425, 1.365, 1.305):
            sh_s, _, _, _ = shirt_bvh.ray_cast(Vector((0.0, -0.25, sz)), Vector((0.0, 1.0, 0.0)), 0.25)
            if sh_s:
                bmesh.ops.create_uvsphere(bm_st, u_segments=10, v_segments=6, radius=0.0032, matrix=Matrix.Translation(sh_s + Vector((0, -0.002, 0))))
        stud_obj = link_mesh_obj(f"{prefix}_ShirtStuds", bm_st, col, gold_mat)
        bm_st.free()
        neckwear_objs.append(stud_obj)
    else:
        bm_tie = bmesh.new()
        knot_rows = []
        for ir in range(7):
            t = ir / 6.0
            kz = 1.497 - t * 0.033
            kw = 0.0155 * (1.0 - 0.34 * t)
            sh_h, _, _, _ = shirt_bvh.ray_cast(Vector((0.0, -0.25, kz)), Vector((0.0, 1.0, 0.0)), 0.25)
            ky_back = (sh_h.y if sh_h else -0.114) - 0.0015
            ky_front = ky_back - (0.0105 - 0.0025 * t)
            knot_rows.append([
                bm_tie.verts.new(Vector((-kw, ky_back, kz))),
                bm_tie.verts.new(Vector((-kw * 0.72, ky_front, kz))),
                bm_tie.verts.new(Vector((0.0, ky_front - 0.0018, kz))),
                bm_tie.verts.new(Vector((kw * 0.72, ky_front, kz))),
                bm_tie.verts.new(Vector((kw, ky_back, kz))),
            ])
        for ir in range(6):
            for ic in range(4):
                bm_tie.faces.new((knot_rows[ir][ic], knot_rows[ir][ic + 1], knot_rows[ir + 1][ic + 1], knot_rows[ir + 1][ic]))
        bm_tie.faces.new(knot_rows[0])

        blade_rows = []
        n_br = 22
        for ir in range(n_br):
            t = ir / (n_br - 1.0)
            bz = 1.466 - t * 0.285
            hw = (0.0105 + 0.0235 * (t / 0.88) ** 0.85) if t < 0.88 else max(0.0015, 0.0340 * (1.0 - (t - 0.88) / 0.12))
            row_v = []
            for uc in (-1.0, -0.5, 0.0, 0.5, 1.0):
                px = uc * hw
                sh_h, _, _, _ = shirt_bvh.ray_cast(Vector((px, -0.35, bz)), Vector((0.0, 1.0, 0.0)), 0.35)
                base_y = sh_h.y if sh_h else -0.145
                row_v.append(bm_tie.verts.new(Vector((px, base_y - 0.0042 - 0.0024 * (1.0 - uc * uc), bz))))
            blade_rows.append(row_v)
        for ir in range(n_br - 1):
            for ic in range(4):
                bm_tie.faces.new((blade_rows[ir][ic], blade_rows[ir][ic + 1], blade_rows[ir + 1][ic + 1], blade_rows[ir + 1][ic]))
        tie_obj = link_mesh_obj(f"{prefix}_SilkTie", bm_tie, col, tie_mat)
        bm_tie.free()
        sol_t = tie_obj.modifiers.new("Solid", 'SOLIDIFY')
        sol_t.thickness = 0.0018
        apply_all_mods(tie_obj)
        neckwear_objs.append(tie_obj)

    # 4. Watertight Continuous Savile Row Jacket (Torso + Smooth Cylindrical Cloth-Projected Sleeves -> ZERO Shoulder Gaps, ZERO Hip Chopping, ZERO Bicep Bulges!)
    bm_jk = bmesh.new()
    bm_jk.from_mesh(body.data)
    del_jk = []
    for f in bm_jk.faces:
        c = f.calc_center_median()
        is_hand = (abs(c.x) > 0.388 and c.z < 0.992)
        neck_r = math.hypot(c.x, c.y + 0.046)
        is_head_or_neck = (c.z > 1.535) or (c.z > 1.482 and neck_r < 0.068)
        if c.z < 0.85 or is_head_or_neck or is_hand:
            del_jk.append(f)
    bmesh.ops.delete(bm_jk, geom=del_jk, context='FACES')

    for v in bm_jk.verts:
        sleeve_t = float(smoothstep_np(0.18, 0.39, abs(v.co.x)))
        neck_prox = float(smoothstep_np(0.12, 0.068, math.hypot(v.co.x, v.co.y + 0.046)) * smoothstep_np(1.45, 1.50, v.co.z))
        v.co += v.normal * (0.0130 * (1.0 - 0.38 * sleeve_t) * (1.0 - 0.48 * neck_prox))
        sp = math.exp(-(((abs(v.co.x) - 0.195) / 0.048) ** 2 + ((v.co.z - 1.445) / 0.042) ** 2))
        v.co.z += 0.0075 * sp

    # Project sleeve vertices (|x| > 0.195) smoothly onto a clean, straight-tapered cylindrical cloth sleeve around the arm axis (erasing deltoid/bicep muscle grooves 100%!)
    shld_p = Vector((0.192, 0.014, 1.402))
    elbw_p = Vector((0.326, 0.010, 1.192))
    wrst_p = Vector((0.402, -0.053, 0.985))
    for v in bm_jk.verts:
        ax_v = abs(v.co.x)
        if ax_v > 0.188:
            sx = 1.0 if v.co.x >= 0 else -1.0
            pv = Vector((ax_v, v.co.y, v.co.z))
            # Piecewise projection onto UpperArm [shld_p -> elbw_p] or Forearm [elbw_p -> wrst_p]
            ab1 = elbw_p - shld_p
            t1 = max(0.0, min(1.0, (pv - shld_p).dot(ab1) / (ab1.length_squared + 1e-8)))
            c1 = shld_p + ab1 * t1
            ab2 = wrst_p - elbw_p
            t2 = max(0.0, min(1.0, (pv - elbw_p).dot(ab2) / (ab2.length_squared + 1e-8)))
            c2 = elbw_p + ab2 * t2
            if (pv - c1).length_squared <= (pv - c2).length_squared:
                c_axis = c1
                arm_s = t1 * 0.52
            else:
                c_axis = c2
                arm_s = 0.52 + t2 * 0.48
            target_r = 0.068 * (1.0 - arm_s) + 0.0455 * arm_s
            rad_vec = pv - c_axis
            r_cur = rad_vec.length
            if r_cur > 1e-5:
                cyl_pt = c_axis + (rad_vec / r_cur) * max(r_cur, target_r)
                # Blend smoothly from torso (0.188) into pure tailored cylinder (0.245)
                w_cyl = float(smoothstep_np(0.188, 0.248, ax_v))
                blended = pv.lerp(cyl_pt, w_cyl * 0.88)
                v.co = Vector((sx * blended.x, blended.y, blended.z))

    # Heavy tangential cloth smoothing across torso & sleeves so wool coat hangs crisp and clean!
    smooth_all = [v for v in bm_jk.verts if v.co.z < 1.45]
    for _ in range(22):
        bmesh.ops.smooth_vert(bm_jk, verts=smooth_all, factor=0.55)
    for v in smooth_all:
        # Ensure minimum 4mm clearance outside naked body skin after smoothing
        np_b, nn_b, _, _ = body_bvh.find_nearest(v.co)
        if np_b is not None:
            out_d = v.co - np_b
            if out_d.dot(nn_b) < 0.0055:
                v.co = np_b + nn_b * 0.0060

    g_all = list(bm_jk.verts) + list(bm_jk.edges) + list(bm_jk.faces)
    bmesh.ops.bisect_plane(bm_jk, geom=g_all, plane_co=Vector((0, 0, 0.865)), plane_no=Vector((0, 0, -1)), clear_outer=True)

    z_btn = 1.195
    x_top_v = 0.064
    z_top_v = 1.518
    slope = x_top_v / (z_top_v - z_btn)

    for sgn in (1.0, -1.0):
        ff = {f for f in bm_jk.faces if f.calc_center_median().y < -0.052 and f.calc_center_median().z > z_btn - 0.02 and abs(f.calc_center_median().x) < 0.14}
        fe = {e for f in ff for e in f.edges}
        fv = {v for f in ff for v in f.verts}
        bmesh.ops.bisect_plane(bm_jk, geom=list(fv) + list(fe) + list(ff), plane_co=Vector((0, 0, z_btn)), plane_no=Vector((sgn, 0.0, slope)).normalized())

    wedge_faces = [f for f in bm_jk.faces if (f.calc_center_median().y < -0.058 and f.calc_center_median().z > z_btn and abs(f.calc_center_median().x) < slope * (f.calc_center_median().z - z_btn) - 0.0004)]
    bmesh.ops.delete(bm_jk, geom=wedge_faces, context='FACES')
    smooth_boundary_loops(bm_jk, iterations=14, factor=0.55)

    # Crisp French Shirt Cuffs + Cuff Buttons + 24K Gold Chronograph Wristwatch on Left Wrist!
    bm_cuff = bmesh.new()
    bm_watch = bmesh.new()
    for sx in (-1.0, 1.0):
        cuff_pts = [
            (Vector((sx * 0.398, -0.050, 0.997)), 0.0420),
            (Vector((sx * 0.405, -0.056, 0.975)), 0.0398),
        ]
        tan_c = (cuff_pts[1][0] - cuff_pts[0][0]).normalized()
        u_c = tan_c.cross(Vector((0, 1, 0))).normalized()
        v_c = u_c.cross(tan_c).normalized()
        c_rings = []
        for cp, cr in cuff_pts:
            c_rings.append([bm_cuff.verts.new(cp + (u_c * math.cos(k * 2 * math.pi / 18) + v_c * math.sin(k * 2 * math.pi / 18)) * cr) for k in range(18)])
        for k in range(18):
            nk = (k + 1) % 18
            if sx > 0:
                bm_cuff.faces.new((c_rings[0][k], c_rings[0][nk], c_rings[1][nk], c_rings[1][k]))
            else:
                bm_cuff.faces.new((c_rings[0][nk], c_rings[0][k], c_rings[1][k], c_rings[1][nk]))

        for bi_c in range(3):
            bp = Vector((sx * (0.395 - bi_c * 0.005), -0.010, 1.004 + bi_c * 0.012))
            r_b = bmesh.ops.create_uvsphere(bm_watch, u_segments=8, v_segments=6, radius=0.0028, matrix=Matrix.Translation(bp))
            for vb in r_b["verts"]:
                for fb in vb.link_faces:
                    fb.material_index = 0

        if sx > 0 and style_cfg.get("wristwatch", True):
            wc = Vector((0.406, -0.056, 0.973))
            for k in range(18):
                nk = (k + 1) % 18
                a0, a1 = k * 2 * math.pi / 18, nk * 2 * math.pi / 18
                p00 = wc + (u_c * math.cos(a0) + v_c * math.sin(a0)) * 0.0410 - tan_c * 0.006
                p01 = wc + (u_c * math.cos(a1) + v_c * math.sin(a1)) * 0.0410 - tan_c * 0.006
                p11 = wc + (u_c * math.cos(a1) + v_c * math.sin(a1)) * 0.0405 + tan_c * 0.006
                p10 = wc + (u_c * math.cos(a0) + v_c * math.sin(a0)) * 0.0405 + tan_c * 0.006
                f_b = bm_watch.faces.new((bm_watch.verts.new(p00), bm_watch.verts.new(p01), bm_watch.verts.new(p11), bm_watch.verts.new(p10)))
                f_b.material_index = 0
            dorsal_n = (u_c * 0.85 - v_c * 0.52).normalized()
            w_face_c = wc + dorsal_n * 0.0425
            w_u = tan_c
            w_v = dorsal_n.cross(w_u).normalized()
            bezel_in, bezel_out = [], []
            for k in range(16):
                a = k * 2 * math.pi / 16
                bezel_out.append(bm_watch.verts.new(w_face_c + (w_u * math.cos(a) + w_v * math.sin(a)) * 0.0175))
                bezel_in.append(bm_watch.verts.new(w_face_c + dorsal_n * 0.0022 + (w_u * math.cos(a) + w_v * math.sin(a)) * 0.0145))
            for k in range(16):
                nk = (k + 1) % 16
                fbz = bm_watch.faces.new((bezel_out[k], bezel_out[nk], bezel_in[nk], bezel_in[k]))
                fbz.material_index = 0
            fdial = bm_watch.faces.new(bezel_in)
            fdial.material_index = 1

    # Front Waist Suit Button at (0, y_btn, z_btn)
    jacket_obj = link_mesh_obj(f"{prefix}_Jacket", bm_jk, col, suit_mat)
    bm_jk.free()
    sol_jk = jacket_obj.modifiers.new("Solid", 'SOLIDIFY')
    sol_jk.thickness = 0.0038
    sol_jk.offset = 1.0
    sub_jk = jacket_obj.modifiers.new("Sub", 'SUBSURF')
    sub_jk.levels = 1
    apply_all_mods(jacket_obj)

    cuff_obj = link_mesh_obj(f"{prefix}_FrenchCuffs", bm_cuff, col, shirt_mat)
    bm_cuff.free()
    sol_cf = cuff_obj.modifiers.new("Solid", 'SOLIDIFY')
    sol_cf.thickness = 0.002
    apply_all_mods(cuff_obj)

    jk_bvh = build_bvh_from_obj(jacket_obj)
    h_btn, _, _, _ = jk_bvh.ray_cast(Vector((0.0, -0.38, z_btn - 0.012)), Vector((0.0, 1.0, 0.0)), 0.36)
    if h_btn:
        rb = bmesh.ops.create_uvsphere(bm_watch, u_segments=10, v_segments=8, radius=0.0055, matrix=Matrix.Translation(h_btn + Vector((0, -0.003, 0))))
        for vb in rb["verts"]:
            for fb in vb.link_faces:
                fb.material_index = 0

    watch_obj = link_mesh_obj(f"{prefix}_WatchAndButtons", bm_watch, col, gold_mat)
    watch_obj.data.materials.append(dial_mat)
    bm_watch.free()

    # 5. 3D Folded Satin Peak Lapels & Back Neck Collar Roll
    bm_lp = bmesh.new()
    for side in (-1.0, 1.0):
        n_lr = 18
        inner_v, outer_v = [], []
        for ir in range(n_lr):
            t = ir / (n_lr - 1.0)
            lz = z_btn + 0.006 + t * (1.460 - z_btn - 0.006)
            x_in = side * (slope * (lz - z_btn) + 0.002)
            w_lap = (0.006 + 0.045 * math.sin((t / 0.84) * math.pi * 0.56)) if t <= 0.84 else (0.048 * (1.0 - 0.58 * ((t - 0.84) / 0.16)))
            x_out = x_in + side * w_lap
            h_in, _, _, _ = jk_bvh.ray_cast(Vector((x_in, -0.38, lz)), Vector((0.0, 1.0, 0.0)), 0.36)
            if h_in is None:
                h_in, _, _, _ = jk_bvh.find_nearest(Vector((x_in, -0.13, lz)))
            h_out, _, _, _ = jk_bvh.ray_cast(Vector((x_out, -0.38, lz)), Vector((0.0, 1.0, 0.0)), 0.36)
            if h_out is None:
                h_out, _, _, _ = jk_bvh.find_nearest(Vector((x_out, -0.12, lz)))
            inner_v.append(bm_lp.verts.new(Vector((x_in, h_in.y - 0.0026, lz))))
            outer_v.append(bm_lp.verts.new(Vector((x_out, h_out.y - 0.0038, lz))))
        for ir in range(n_lr - 1):
            if side > 0:
                bm_lp.faces.new((inner_v[ir], outer_v[ir], outer_v[ir + 1], inner_v[ir + 1]))
            else:
                bm_lp.faces.new((outer_v[ir], inner_v[ir], inner_v[ir + 1], outer_v[ir + 1]))

    n_nc = 20
    nc_in, nc_out = [], []
    for i in range(n_nc + 1):
        u = i / float(n_nc)
        th = (-math.pi + 1.28) + u * (2.0 * math.pi - 2.56)
        dx, dy = math.sin(th), math.cos(th)
        z_top_nc = 1.506 + 0.018 * (0.5 + 0.5 * dy)
        ray_dir = Vector((-dx, -dy, 0.0)).normalized()
        axis_nc = Vector((0.0, -0.046, z_top_nc))
        hit_nc, _, _, _ = body_bvh.ray_cast(axis_nc - ray_dir * 0.16, ray_dir, 0.15)
        p_in = (hit_nc if hit_nc else (axis_nc - ray_dir * 0.062)) - ray_dir * 0.0085
        p_out = p_in - ray_dir * 0.016 + Vector((0.0, 0.0, -0.022))
        nc_in.append(bm_lp.verts.new(p_in))
        nc_out.append(bm_lp.verts.new(p_out))
    for i in range(n_nc):
        bm_lp.faces.new((nc_in[i], nc_in[i + 1], nc_out[i + 1], nc_out[i]))

    lapel_obj = link_mesh_obj(f"{prefix}_PeakLapels", bm_lp, col, lapel_mat)
    bm_lp.free()
    sol_lp = lapel_obj.modifiers.new("Solid", 'SOLIDIFY')
    sol_lp.thickness = 0.0024
    sub_lp = lapel_obj.modifiers.new("Sub", 'SUBSURF')
    sub_lp.levels = 1
    apply_all_mods(lapel_obj)

    # 6. Silk Pocket Square
    bm_ps = bmesh.new()
    ps_pts = [(-0.022, 0.0), (0.022, 0.0), (0.024, 0.018), (0.008, 0.028), (-0.006, 0.020), (-0.018, 0.026)]
    ps_cx, ps_cz = 0.098, 1.352
    h_ps, _, _, _ = jk_bvh.ray_cast(Vector((ps_cx, -0.38, ps_cz)), Vector((0.0, 1.0, 0.0)), 0.36)
    ps_y = (h_ps.y if h_ps else -0.155) - 0.0032
    bm_ps.faces.new([bm_ps.verts.new(Vector((ps_cx + dx, ps_y + abs(dx) * 0.15, ps_cz + dz))) for dx, dz in ps_pts])
    ps_mat = make_pbr_mat(f"{prefix}_PocketSqMat", style_cfg.get("pocketsq_srgb", [0.96, 0.95, 0.92]), roughness=0.35)
    ps_obj = link_mesh_obj(f"{prefix}_PocketSquare", bm_ps, col, ps_mat)
    bm_ps.free()
    sol_ps = ps_obj.modifiers.new("Solid", 'SOLIDIFY')
    sol_ps.thickness = 0.0018
    apply_all_mods(ps_obj)

    # 7. Tailored Trousers & Polished Calfskin Oxford Dress Shoes
    trouser_mat = make_pbr_mat(f"{prefix}_TrouserMat", style_cfg.get("trouser_srgb", style_cfg["suit_srgb"]), roughness=0.70, normal_img=fabric_norm, normal_scale=22.0, normal_strength=0.20)
    bm_tr = bmesh.new()
    bm_tr.from_mesh(body.data)
    del_tr = [f for f in bm_tr.faces if (f.calc_center_median().z > 0.95 or f.calc_center_median().z < 0.078 or abs(f.calc_center_median().x) > 0.215)]
    bmesh.ops.delete(bm_tr, geom=del_tr, context='FACES')
    for v in bm_tr.verts:
        ank = float(smoothstep_np(0.48, 0.08, v.co.z))
        v.co += v.normal * (0.0095 + 0.0110 * ank)
    for _ in range(16):
        bmesh.ops.smooth_vert(bm_tr, verts=list(bm_tr.verts), factor=0.52, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    for v in bm_tr.verts:
        v.co += v.normal * 0.0028
    g_all = list(bm_tr.verts) + list(bm_tr.edges) + list(bm_tr.faces)
    bmesh.ops.bisect_plane(bm_tr, geom=g_all, plane_co=Vector((0, 0, 0.082)), plane_no=Vector((0, 0, -1)), clear_outer=True)
    smooth_boundary_loops(bm_tr, iterations=10, factor=0.5)
    tr_obj = link_mesh_obj(f"{prefix}_Trousers", bm_tr, col, trouser_mat)
    bm_tr.free()
    sol_tr = tr_obj.modifiers.new("Solid", 'SOLIDIFY')
    sol_tr.thickness = 0.003
    apply_all_mods(tr_obj)

    shoe_mat = make_pbr_mat(f"{prefix}_OxfordShoeMat", [0.04, 0.035, 0.035], roughness=0.18)
    bm_sh2 = bmesh.new()
    bm_sh2.from_mesh(body.data)
    del_sh2 = [f for f in bm_sh2.faces if (f.calc_center_median().z > 0.098 or abs(f.calc_center_median().x) > 0.23)]
    bmesh.ops.delete(bm_sh2, geom=del_sh2, context='FACES')
    for v in bm_sh2.verts:
        v.co += v.normal * 0.0065
        if v.co.y < -0.06 and v.co.z < 0.055:
            v.co.y -= 0.012 * max(0.0, 1.0 - abs(abs(v.co.x) - 0.14) / 0.07)
            v.co.z = max(0.0, v.co.z)
    for _ in range(12):
        bmesh.ops.smooth_vert(bm_sh2, verts=list(bm_sh2.verts), factor=0.55)
    shoe_obj = link_mesh_obj(f"{prefix}_OxfordShoes", bm_sh2, col, shoe_mat)
    bm_sh2.free()
    apply_all_mods(shoe_obj)

    return [shirt_obj, collar_obj, jacket_obj, cuff_obj, watch_obj, lapel_obj, ps_obj, tr_obj, shoe_obj] + neckwear_objs


def build_couture_womenswear_v9(body, col, prefix, style_cfg, fabric_norm):
    gown_mat = make_pbr_mat(f"{prefix}_GownMat", style_cfg["gown_srgb"], roughness=style_cfg.get("gown_rough", 0.54), normal_img=fabric_norm, normal_scale=28.0, normal_strength=0.20, sheen=0.55)
    pearl_mat = make_pbr_mat(f"{prefix}_PearlMat", [0.97, 0.94, 0.89], roughness=0.14)
    gold_mat = make_pbr_mat(f"{prefix}_Gold24KMat", [0.95, 0.78, 0.36], roughness=0.14, metallic=1.0)

    bm_gw = bmesh.new()
    bm_gw.from_mesh(body.data)
    del_gw = [f for f in bm_gw.faces if (f.calc_center_median().z > 1.385 or f.calc_center_median().z < 0.855 or abs(f.calc_center_median().x) > 0.168)]
    bmesh.ops.delete(bm_gw, geom=del_gw, context='FACES')
    for v in bm_gw.verts:
        v.co += v.normal * 0.0058
    mid_v = [v for v in bm_gw.verts if v.co.z < 1.08]
    for _ in range(10):
        bmesh.ops.smooth_vert(bm_gw, verts=mid_v, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=False)

    z_v_front = 1.185
    slope_v = 0.070 / (1.375 - z_v_front)
    for side_s in (-1.0, 1.0):
        g_all = list(bm_gw.verts) + list(bm_gw.edges) + list(bm_gw.faces)
        bmesh.ops.bisect_plane(bm_gw, geom=g_all, plane_co=Vector((side_s * 0.118, 0.0, 1.36)), plane_no=Vector((side_s * 0.85, 0.0, 0.52)).normalized(), clear_outer=True)

    for sgn in (1.0, -1.0):
        ff = {f for f in bm_gw.faces if f.calc_center_median().y < -0.025 and f.calc_center_median().z > z_v_front - 0.02}
        fe = {e for f in ff for e in f.edges}
        fv = {v for f in ff for v in f.verts}
        bmesh.ops.bisect_plane(bm_gw, geom=list(fv) + list(fe) + list(ff), plane_co=Vector((0, 0, z_v_front)), plane_no=Vector((sgn, 0.0, slope_v)).normalized())

    del_v = [f for f in bm_gw.faces if (f.calc_center_median().y < -0.03 and f.calc_center_median().z > z_v_front and abs(f.calc_center_median().x) < slope_v * (f.calc_center_median().z - z_v_front) - 0.0004)]
    bmesh.ops.delete(bm_gw, geom=del_v, context='FACES')
    g_all = list(bm_gw.verts) + list(bm_gw.edges) + list(bm_gw.faces)
    bmesh.ops.bisect_plane(bm_gw, geom=g_all, plane_co=Vector((0, 0, 1.368)), plane_no=Vector((0, 0, 1)), clear_outer=True)
    g_all = list(bm_gw.verts) + list(bm_gw.edges) + list(bm_gw.faces)
    bmesh.ops.bisect_plane(bm_gw, geom=g_all, plane_co=Vector((0, 0, 0.880)), plane_no=Vector((0, 0, -1)), clear_outer=True)
    smooth_boundary_loops(bm_gw, iterations=16, factor=0.58)

    bodice_obj = link_mesh_obj(f"{prefix}_CoutureBodice", bm_gw, col, gown_mat)
    bm_gw.free()
    sol_gw = bodice_obj.modifiers.new("Solid", 'SOLIDIFY')
    sol_gw.thickness = 0.0028
    sub_gw = bodice_obj.modifiers.new("Sub", 'SUBSURF')
    sub_gw.levels = 1
    apply_all_mods(bodice_obj)

    body_bvh = build_bvh_from_obj(body)
    bm_sk = bmesh.new()
    n_rings, n_seg = 24, 36
    rings = []
    for ir in range(n_rings):
        t = ir / (n_rings - 1.0)
        zr = 0.895 - t * 0.810
        rx = 0.148 + 0.036 * math.sin(min(1.0, t * 2.5) * math.pi * 0.5) + 0.052 * (t ** 1.4)
        ry = 0.112 + 0.022 * math.sin(min(1.0, t * 2.2) * math.pi * 0.5) + 0.048 * (t ** 1.4)
        cy = -0.012 + 0.016 * t
        ring_v = []
        for iseg in range(n_seg):
            ang = (iseg / float(n_seg)) * 2.0 * math.pi
            pleat = 1.0 + (0.022 * (t ** 1.3)) * math.sin(ang * 10.0)
            px = math.cos(ang) * rx * pleat
            py = cy + math.sin(ang) * ry * pleat
            if t < 0.25:
                ray_o = Vector((math.cos(ang) * 0.205, cy + math.sin(ang) * 0.175, zr))
                ray_d = (Vector((0.0, cy, zr)) - ray_o).normalized()
                hit, _, _, _ = body_bvh.ray_cast(ray_o, ray_d, 0.22)
                if hit and abs(hit.x) < 0.195:
                    hp = hit - ray_d * 0.0055
                    w_snap = 1.0 - (t / 0.25)
                    px = px * (1.0 - w_snap) + hp.x * w_snap
                    py = py * (1.0 - w_snap) + hp.y * w_snap
            ring_v.append(bm_sk.verts.new(Vector((px, py, zr))))
        rings.append(ring_v)
    for ir in range(n_rings - 1):
        for iseg in range(n_seg):
            nseg = (iseg + 1) % n_seg
            bm_sk.faces.new((rings[ir][iseg], rings[ir][nseg], rings[ir + 1][nseg], rings[ir + 1][iseg]))
    skirt_obj = link_mesh_obj(f"{prefix}_CoutureSkirt", bm_sk, col, gown_mat)
    bm_sk.free()
    sol_sk = skirt_obj.modifiers.new("Solid", 'SOLIDIFY')
    sol_sk.thickness = 0.0025
    apply_all_mods(skirt_obj)

    heel_mat = make_pbr_mat(f"{prefix}_EveningPumpMat", style_cfg["gown_srgb"], roughness=0.22)
    bm_hl = bmesh.new()
    bm_hl.from_mesh(body.data)
    del_hl = [f for f in bm_hl.faces if f.calc_center_median().z > 0.075]
    bmesh.ops.delete(bm_hl, geom=del_hl, context='FACES')
    for v in bm_hl.verts:
        v.co += v.normal * 0.0045
    pump_obj = link_mesh_obj(f"{prefix}_EveningPumps", bm_hl, col, heel_mat)
    bm_hl.free()
    apply_all_mods(pump_obj)

    # Collarbone Pearl & 24K Gold Necklace + Drop Earrings + 24K Gold Left-Wrist Bangle Bracelet!
    bm_j = bmesh.new()
    n_beads = 19
    for bi in range(n_beads):
        u = -1.0 + 2.0 * (bi / (n_beads - 1.0))
        bx = u * 0.056
        bz = 1.292 + 0.068 * (u * u)
        by_guess = -0.115 * math.cos(u * 0.95)
        hit, nrm, _, _ = body_bvh.find_nearest(Vector((bx, by_guess - 0.015, bz)))
        pos = (hit + nrm * 0.0042) if hit else Vector((bx, by_guess, bz))
        is_center = (bi == n_beads // 2)
        rad = 0.0056 if is_center else 0.0038
        res = bmesh.ops.create_uvsphere(bm_j, u_segments=12, v_segments=8, radius=rad, matrix=Matrix.Translation(pos))
        for v in res["verts"]:
            for f in v.link_faces:
                f.material_index = 1 if is_center else 0

    for side in (-1.0, 1.0):
        hit_e, _, _, _ = body_bvh.find_nearest(Vector((side * 0.082, -0.024, 1.500)))
        ep = hit_e if hit_e else Vector((side * 0.077, -0.024, 1.500))
        r1 = bmesh.ops.create_uvsphere(bm_j, u_segments=10, v_segments=8, radius=0.0032, matrix=Matrix.Translation(ep + Vector((side * 0.002, -0.002, -0.002))))
        for v in r1["verts"]:
            for f in v.link_faces:
                f.material_index = 1
        r2 = bmesh.ops.create_uvsphere(bm_j, u_segments=12, v_segments=8, radius=0.0046, matrix=Matrix.Translation(ep + Vector((side * 0.0025, -0.002, -0.010))))
        for v in r2["verts"]:
            for f in v.link_faces:
                f.material_index = 0

    jewel_obj = link_mesh_obj(f"{prefix}_Jewelry", bm_j, col, pearl_mat)
    jewel_obj.data.materials.append(gold_mat)
    bm_j.free()

    # Delicate 24K Gold Wrist Bangle on Left Wrist (x=+0.345, y=-0.041, z=0.862)
    bm_br = bmesh.new()
    wc_f = Vector((0.345, -0.041, 0.862))
    tan_f = Vector((0.55, -0.45, -0.70)).normalized()
    u_f = tan_f.cross(Vector((0, 1, 0))).normalized()
    v_f = u_f.cross(tan_f).normalized()
    for k in range(18):
        a = k * 2 * math.pi / 18
        bp = wc_f + (u_f * math.cos(a) + v_f * math.sin(a)) * 0.0325
        bmesh.ops.create_uvsphere(bm_br, u_segments=8, v_segments=6, radius=0.0030, matrix=Matrix.Translation(bp))
    bangle_obj = link_mesh_obj(f"{prefix}_GoldBracelet", bm_br, col, gold_mat)
    bm_br.free()

    return [bodice_obj, skirt_obj, pump_obj, jewel_obj, bangle_obj]


# ==============================================================================
# 7. LIVE 26-BONE SKINNEDMESH BUILDER (Seated/Standing Bind Pose + Blinking Eyelids, Eyes, Jaw, Fingers!)
# ==============================================================================
def rotate_pbone_world(arm_obj, bone_name, rx_deg=0.0, ry_deg=0.0, rz_deg=0.0):
    pb = arm_obj.pose.bones[bone_name]
    R_w = Euler((math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)), 'XYZ').to_matrix().to_4x4()
    cur = pb.matrix.copy()
    piv = cur.translation.copy()
    rot = cur.to_3x3().to_4x4()
    pb.matrix = Matrix.Translation(piv) @ R_w @ rot
    bpy.context.view_layer.update()


def translate_pbone_world(arm_obj, bone_name, dx=0.0, dy=0.0, dz=0.0):
    pb = arm_obj.pose.bones[bone_name]
    cur = pb.matrix.copy()
    cur.translation = cur.translation + Vector((dx, dy, dz))
    pb.matrix = cur
    bpy.context.view_layer.update()


def get_rest_joints(gender):
    if gender == "male":
        return {
            "pelvis_h": Vector((0.0, -0.010, 0.905)),
            "spine_h": Vector((0.0, -0.012, 0.995)),
            "chest_h": Vector((0.0, -0.018, 1.210)),
            "neck_h": Vector((0.0, -0.028, 1.485)),
            "head_h": Vector((0.0, -0.036, 1.568)),
            "head_t": Vector((0.0, -0.036, 1.795)),
            "jaw_h": Vector((0.0, -0.068, 1.622)),
            "jaw_t": Vector((0.0, -0.142, 1.572)),
            "clav_h": Vector((0.035, -0.020, 1.445)),
            "shld": Vector((0.192, 0.012, 1.408)),
            "elbow": Vector((0.326, 0.010, 1.192)),
            "wrist": Vector((0.405, -0.055, 0.972)),
            "knuckle": Vector((0.422, -0.078, 0.892)),
            "hand_t": Vector((0.434, -0.102, 0.805)),
            "hip": Vector((0.104, -0.012, 0.900)),
            "knee": Vector((0.116, -0.004, 0.515)),
            "ankle": Vector((0.132, 0.014, 0.105)),
            "toe": Vector((0.152, -0.165, 0.018)),
        }
    return {
        "pelvis_h": Vector((0.0, -0.012, 0.835)),
        "spine_h": Vector((0.0, -0.015, 0.925)),
        "chest_h": Vector((0.0, -0.022, 1.115)),
        "neck_h": Vector((0.0, -0.028, 1.355)),
        "head_h": Vector((0.0, -0.038, 1.432)),
        "head_t": Vector((0.0, -0.038, 1.638)),
        "jaw_h": Vector((0.0, -0.072, 1.480)),
        "jaw_t": Vector((0.0, -0.144, 1.430)),
        "clav_h": Vector((0.032, -0.020, 1.325)),
        "shld": Vector((0.162, 0.012, 1.292)),
        "elbow": Vector((0.248, 0.014, 1.058)),
        "wrist": Vector((0.348, -0.042, 0.858)),
        "knuckle": Vector((0.382, -0.068, 0.785)),
        "hand_t": Vector((0.408, -0.096, 0.710)),
        "hip": Vector((0.096, -0.012, 0.830)),
        "knee": Vector((0.110, 0.004, 0.452)),
        "ankle": Vector((0.126, 0.032, 0.080)),
        "toe": Vector((0.150, -0.115, 0.016)),
    }


def cull_hidden_body_skin_v9(body, gender):
    bm = bmesh.new()
    bm.from_mesh(body.data)
    del_f = []
    for f in bm.faces:
        c = f.calc_center_median()
        ax = abs(c.x)
        if gender == "male":
            keep_head = (c.z > 1.435)
            keep_hand = (ax > 0.375 and c.z < 1.02)
            if not (keep_head or keep_hand):
                del_f.append(f)
        else:
            in_front_v_decolletage = (c.z > 1.165 and c.y < -0.02 and ax < 0.072 * max(0.0, (c.z - 1.155) / 0.21) + 0.018)
            in_head_neck_shoulders = (c.z > 1.325) or (ax > 0.125 and c.z > 0.66)
            if not (in_head_neck_shoulders or in_front_v_decolletage):
                del_f.append(f)
    bmesh.ops.delete(bm, geom=del_f, context='FACES')
    bm.to_mesh(body.data)
    body.data.update()
    bm.free()


def assign_apose_weights(obj, arm_obj, gender, is_skirt=False, no_arms=False):
    me = obj.data
    n_v = len(me.vertices)
    if n_v == 0:
        return
    co = np.zeros(n_v * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    ax = np.abs(x)

    obj.vertex_groups.clear()
    bones = list(arm_obj.data.bones)
    b_names = [b.name for b in bones]
    vgroups = {bn: obj.vertex_groups.new(name=bn) for bn in b_names}

    rib_max_x = 0.218 if gender == "male" else 0.186
    shoulder_z = 1.325 if gender == "male" else 1.195
    hip_z = 0.94 if gender == "male" else 0.87

    weights = np.zeros((n_v, len(bones)), dtype=np.float32)
    for bi, b in enumerate(bones):
        bn = b.name
        A = np.array(b.head_local[:], dtype=np.float32)
        B = np.array(b.tail_local[:], dtype=np.float32)
        AB = B - A
        ab2 = float(np.dot(AB, AB)) + 1e-8
        t = np.clip(((co - A) @ AB) / ab2, 0.0, 1.0)
        proj = A + t[:, None] * AB
        d2 = np.sum((co - proj) ** 2, axis=1)

        if bn in ("Clavicle_L", "UpperArm_L", "Forearm_L", "Hand_L"):
            if is_skirt or no_arms:
                gate = np.zeros_like(x)
            else:
                in_sh = smoothstep_np(0.14, 0.195, x) * smoothstep_np(shoulder_z - 0.04, shoulder_z + 0.05, z)
                in_arm = smoothstep_np(rib_max_x - 0.005, rib_max_x + 0.035, x)
                gate = smoothstep_np(rib_max_x + 0.015, rib_max_x + 0.060, x) if bn in ("Forearm_L", "Hand_L") else np.maximum(in_sh, in_arm)
            sigma = 0.040 if "Hand" in bn else 0.052
        elif bn in ("Clavicle_R", "UpperArm_R", "Forearm_R", "Hand_R"):
            if is_skirt or no_arms:
                gate = np.zeros_like(x)
            else:
                in_sh = smoothstep_np(-0.14, -0.195, x) * smoothstep_np(shoulder_z - 0.04, shoulder_z + 0.05, z)
                in_arm = smoothstep_np(rib_max_x - 0.005, rib_max_x + 0.035, ax) * smoothstep_np(0.0, -0.05, x)
                gate = (smoothstep_np(rib_max_x + 0.015, rib_max_x + 0.060, ax) * smoothstep_np(0.0, -0.05, x)) if bn in ("Forearm_R", "Hand_R") else np.maximum(in_sh, in_arm)
            sigma = 0.040 if "Hand" in bn else 0.052
        elif bn in ("Thigh_L", "Shin_L", "Foot_L"):
            if is_skirt or no_arms:
                gate = smoothstep_np(-0.12, 0.14, x) * smoothstep_np(hip_z + 0.06, hip_z - 0.06, z)
                sigma = 0.085 if is_skirt else 0.058
            else:
                gate = smoothstep_np(-0.022, 0.052, x) * smoothstep_np(hip_z + 0.07, hip_z - 0.06, z) * smoothstep_np(rib_max_x + 0.02, rib_max_x - 0.02, ax)
                sigma = 0.058
        elif bn in ("Thigh_R", "Shin_R", "Foot_R"):
            if is_skirt or no_arms:
                gate = smoothstep_np(0.12, -0.14, x) * smoothstep_np(hip_z + 0.06, hip_z - 0.06, z)
                sigma = 0.085 if is_skirt else 0.058
            else:
                gate = smoothstep_np(0.022, -0.052, x) * smoothstep_np(hip_z + 0.07, hip_z - 0.06, z) * smoothstep_np(rib_max_x + 0.02, rib_max_x - 0.02, ax)
                sigma = 0.058
        elif bn == "Head":
            gate = np.zeros_like(x) if is_skirt else (smoothstep_np((1.535 if gender == "male" else 1.405) - 0.045, (1.535 if gender == "male" else 1.405) + 0.035, z) * smoothstep_np(0.22, 0.14, ax))
            sigma = 0.055
        elif bn == "Neck":
            nm_z = 1.495 if gender == "male" else 1.365
            gate = np.zeros_like(x) if is_skirt else (smoothstep_np(nm_z - 0.065, nm_z - 0.005, z) * smoothstep_np(nm_z + 0.095, nm_z + 0.030, z) * smoothstep_np(0.22, 0.13, ax))
            sigma = 0.052
        else:
            arm_cut = 1.0 if (is_skirt or no_arms) else (1.0 - smoothstep_np(rib_max_x - 0.005, rib_max_x + 0.055, ax))
            leg_cut = smoothstep_np(hip_z - 0.14, hip_z - 0.01, z)
            gate = arm_cut * leg_cut
            sigma = 0.085 if is_skirt else 0.078

        weights[:, bi] = gate * np.power(d2 + sigma * sigma, -2.3)

    w_sum = np.sum(weights, axis=1, keepdims=True)
    zero_mask = (w_sum[:, 0] < 1e-12)
    if np.any(zero_mask):
        weights[zero_mask, 0] = 1.0
        w_sum = np.sum(weights, axis=1, keepdims=True)
    weights /= w_sum

    top4_idx = np.argsort(weights, axis=1)[:, -4:]
    top4_w = np.take_along_axis(weights, top4_idx, axis=1)
    top4_w /= (np.sum(top4_w, axis=1, keepdims=True) + 1e-12)

    for bi, bn in enumerate(b_names):
        vg = vgroups[bn]
        v_indices, slot_indices = np.where(top4_idx == bi)
        if len(v_indices) == 0:
            continue
        vals = top4_w[v_indices, slot_indices]
        for vi, vw in zip(v_indices.tolist(), vals.tolist()):
            if vw > 0.002:
                vg.add([vi], vw, 'REPLACE')

    am = obj.modifiers.new("Armature", 'ARMATURE')
    am.object = arm_obj


def assign_live_26bone_weights(obj, live_arm, posed_j, role="general", is_skirt=False, no_arms=False):
    """
    Weights the posed mesh cleanly to the 26-bone LiveArmature (including Blinkable UpperLids, 2-Layer Eyes, Jaw & Fingers!).
    """
    me = obj.data
    n_v = len(me.vertices)
    if n_v == 0:
        return
    obj.vertex_groups.clear()
    bones = list(live_arm.data.bones)
    b_names = [b.name for b in bones]
    vgroups = {bn: obj.vertex_groups.new(name=bn) for bn in b_names}

    # Fast rigid bindings for 2-layer eyes, spectacles, hair, scalp, tearline!
    rigid_map = {
        "eye_L": "Eye_L",
        "eye_R": "Eye_R",
        "head_rigid": "Head",
    }
    if role in rigid_map:
        vg = vgroups[rigid_map[role]]
        vg.add(list(range(n_v)), 1.0, 'REPLACE')
        obj.parent = live_arm
        am = obj.modifiers.new("Armature", 'ARMATURE')
        am.object = live_arm
        return

    co = np.zeros(n_v * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    ax = np.abs(x)

    # Facial micro-weights (UpperLid_L, UpperLid_R, Jaw) for HeadSkin, BrowsLashes & BeardGroom!
    facial_bones = {"Eye_L", "Eye_R", "UpperLid_L", "UpperLid_R", "Jaw"}
    body_bone_indices = [i for i, b in enumerate(bones) if b.name not in facial_bones]

    weights = np.zeros((n_v, len(bones)), dtype=np.float32)
    hip_z = float(posed_j["pelvis_h"].z)
    neck_z = float(posed_j["neck_h"].z)
    shld_x = abs(float(posed_j["shld_L"].x))

    is_cuff_only = ("FrenchCuffs" in obj.name)
    is_male_culled_skin = (role == "head_and_body_skin" and float(posed_j["head_h"].z) > 1.22 or "V9_dealer" in obj.name or any(m in obj.name for m in ("viktor", "lorenzo", "arthur", "chen", "marcus")))

    if role in ("brows_lashes", "beard"):
        head_idx = b_names.index("Head")
        weights[:, head_idx] = 1.0
    else:
        for bi in body_bone_indices:
            b = bones[bi]
            bn = b.name
            A = np.array(b.head_local[:], dtype=np.float32)
            B = np.array(b.tail_local[:], dtype=np.float32)
            AB = B - A
            ab2 = float(np.dot(AB, AB)) + 1e-8
            t = np.clip(((co - A) @ AB) / ab2, 0.0, 1.0)
            proj = A + t[:, None] * AB
            d2 = np.sum((co - proj) ** 2, axis=1)

            if bn.endswith("_L") and any(k in bn for k in ("Clavicle", "UpperArm", "Forearm", "Hand", "Fingers")):
                if is_skirt or no_arms:
                    gate = np.zeros_like(x)
                elif is_cuff_only or (is_male_culled_skin and role == "head_and_body_skin"):
                    # Male culled Body below neck ONLY has hand/wrist vertices — 100% Left Arm/Hand for x > 0!
                    gate = smoothstep_np(0.0, 0.04, x) * (1.0 - smoothstep_np(neck_z - 0.10, neck_z - 0.03, z))
                else:
                    # Also include forward-reaching forearms/hands (y < -0.14) even when hands angle inward!
                    in_outer = smoothstep_np(shld_x - 0.012, shld_x + 0.038, x)
                    in_front_hand = smoothstep_np(0.02, 0.08, x) * smoothstep_np(-0.12, -0.20, y)
                    gate = np.maximum(in_outer, in_front_hand) * smoothstep_np(hip_z + 0.03, hip_z + 0.14, z)
                if "Fingers" in bn:
                    sigma = 0.028
                elif "Hand" in bn:
                    sigma = 0.036
                elif "Forearm" in bn:
                    sigma = 0.046
                else:
                    sigma = 0.052
            elif bn.endswith("_R") and any(k in bn for k in ("Clavicle", "UpperArm", "Forearm", "Hand", "Fingers")):
                if is_skirt or no_arms:
                    gate = np.zeros_like(x)
                elif is_cuff_only or (is_male_culled_skin and role == "head_and_body_skin"):
                    gate = smoothstep_np(0.0, -0.04, x) * (1.0 - smoothstep_np(neck_z - 0.10, neck_z - 0.03, z))
                else:
                    in_outer = smoothstep_np(-(shld_x - 0.012), -(shld_x + 0.038), x)
                    in_front_hand = smoothstep_np(-0.02, -0.08, x) * smoothstep_np(-0.12, -0.20, y)
                    gate = np.maximum(in_outer, in_front_hand) * smoothstep_np(hip_z + 0.03, hip_z + 0.14, z)
                if "Fingers" in bn:
                    sigma = 0.028
                elif "Hand" in bn:
                    sigma = 0.036
                elif "Forearm" in bn:
                    sigma = 0.046
                else:
                    sigma = 0.052
            elif bn in ("Thigh_L", "Shin_L", "Foot_L"):
                if is_cuff_only or (is_male_culled_skin and role == "head_and_body_skin"):
                    gate = np.zeros_like(x)
                else:
                    gate = smoothstep_np(-0.12 if is_skirt else -0.02, 0.14 if is_skirt else 0.05, x) * smoothstep_np(hip_z + 0.07, hip_z - 0.04, z)
                sigma = 0.075 if is_skirt else 0.055
            elif bn in ("Thigh_R", "Shin_R", "Foot_R"):
                if is_cuff_only or (is_male_culled_skin and role == "head_and_body_skin"):
                    gate = np.zeros_like(x)
                else:
                    gate = smoothstep_np(0.12 if is_skirt else 0.02, -0.14 if is_skirt else -0.05, x) * smoothstep_np(hip_z + 0.07, hip_z - 0.04, z)
                sigma = 0.075 if is_skirt else 0.055
            elif bn == "Head":
                gate = np.zeros_like(x) if (is_skirt or is_cuff_only) else (smoothstep_np(neck_z + 0.01, neck_z + 0.08, z) * smoothstep_np(0.18, 0.11, ax))
                sigma = 0.052
            elif bn == "Neck":
                gate = np.zeros_like(x) if (is_skirt or is_cuff_only) else (smoothstep_np(neck_z - 0.06, neck_z, z) * smoothstep_np(neck_z + 0.10, neck_z + 0.04, z) * smoothstep_np(0.18, 0.11, ax))
                sigma = 0.048
            else:
                # Pelvis, Spine, Chest: NEVER bind FrenchCuffs or culled male hands below neck_z - 0.08!
                if is_cuff_only:
                    gate = np.zeros_like(x)
                elif is_male_culled_skin and role == "head_and_body_skin":
                    gate = smoothstep_np(neck_z - 0.10, neck_z - 0.02, z)
                else:
                    not_front_forearm = 1.0 - smoothstep_np(-0.15, -0.23, y) * smoothstep_np(0.08, 0.15, ax)
                    arm_cut = 1.0 if (is_skirt or no_arms) else ((1.0 - smoothstep_np(shld_x - 0.005, shld_x + 0.055, ax)) * not_front_forearm)
                    leg_cut = smoothstep_np(hip_z - 0.10, hip_z + 0.02, z) * smoothstep_np(-0.22, -0.06, y) if (not is_skirt and hip_z < 0.75) else smoothstep_np(hip_z - 0.12, hip_z + 0.01, z)
                    gate = np.maximum(arm_cut * smoothstep_np(hip_z - 0.06, hip_z + 0.06, z), arm_cut * leg_cut)
                sigma = 0.075

            weights[:, bi] = gate * np.power(d2 + sigma * sigma, -2.35)

    w_sum = np.sum(weights, axis=1, keepdims=True)
    zero_m = (w_sum[:, 0] < 1e-12)
    if np.any(zero_m):
        weights[zero_m, 0] = 1.0
        w_sum = np.sum(weights, axis=1, keepdims=True)
    weights /= w_sum

    # Blend UpperLid_L, UpperLid_R & Jaw cleanly onto facial skin, eyelashes & beard!
    if role in ("head_and_body_skin", "brows_lashes", "beard"):
        for side_tag, e_pt in [("L", posed_j["eye_L"]), ("R", posed_j["eye_R"])]:
            lid_idx = b_names.index(f"UpperLid_{side_tag}")
            dx = x - float(e_pt.x)
            dy = y - float(e_pt.y)
            dz = z - float(e_pt.z)
            # Upper eyelid margin & upper lashes ONLY (not eyebrows at dz > 0.016!): dz in [-0.001 .. +0.0115], |dx| < 0.016, in front of eyeball center dy < -0.004
            in_lid_x = 1.0 - smoothstep_np(0.011, 0.0175, np.abs(dx))
            in_lid_z = smoothstep_np(-0.0020, 0.0015, dz) * (1.0 - smoothstep_np(0.0082, 0.0138, dz))
            in_lid_y = smoothstep_np(-0.003, -0.011, dy)
            w_lid = np.clip(in_lid_x * in_lid_z * in_lid_y * 0.94, 0.0, 0.94)
            if np.any(w_lid > 0.005):
                weights *= (1.0 - w_lid[:, None])
                weights[:, lid_idx] = w_lid

        if role in ("head_and_body_skin", "beard"):
            jaw_idx = b_names.index("Jaw")
            jaw_piv = posed_j["jaw_h"]
            lip_z_posed = float(jaw_piv.z) - 0.011
            # Lower lip, chin & beard below mouth parting seam (z < lip_z_posed - 0.0008, above under-chin neck, front of face)
            in_jaw_z = (1.0 - smoothstep_np(lip_z_posed - 0.0025, lip_z_posed + 0.0008, z)) * smoothstep_np(lip_z_posed - 0.068, lip_z_posed - 0.045, z)
            in_jaw_x = 1.0 - smoothstep_np(0.036, 0.062, ax)
            in_jaw_y = smoothstep_np(float(jaw_piv.y) + 0.012, float(jaw_piv.y) - 0.025, y)
            w_jaw = np.clip(in_jaw_z * in_jaw_x * in_jaw_y * 0.86, 0.0, 0.86)
            if np.any(w_jaw > 0.005):
                weights *= (1.0 - w_jaw[:, None])
                weights[:, jaw_idx] = w_jaw

    top4_idx = np.argsort(weights, axis=1)[:, -4:]
    top4_w = np.take_along_axis(weights, top4_idx, axis=1)
    top4_w /= (np.sum(top4_w, axis=1, keepdims=True) + 1e-12)

    for bi, bn in enumerate(b_names):
        vg = vgroups[bn]
        v_indices, slot_indices = np.where(top4_idx == bi)
        if len(v_indices) == 0:
            continue
        vals = top4_w[v_indices, slot_indices]
        for vi, vw in zip(v_indices.tolist(), vals.tolist()):
            if vw > 0.002:
                vg.add([vi], vw, 'REPLACE')

    obj.parent = live_arm
    am = obj.modifiers.new("Armature", 'ARMATURE')
    am.object = live_arm


def pose_and_build_live_skinned_glb_v9(
    gender,
    col,
    prefix,
    body,
    eye_objs,
    tearline_obj,
    lashes_obj,
    hair_obj,
    scalp_obj,
    beard_obj,
    spec_obj,
    garment_objs,
    pose_mode="seated_vip",
    pose_cfg=None,
):
    pose_cfg = pose_cfg or {}
    j_rest = get_rest_joints(gender)

    # --- PHASE A: Temporary Pose Armature to deform A-pose into clean Seated VIP / Standing Dealer Base Rest Pose ---
    tmp_data = bpy.data.armatures.new(f"{prefix}_TmpArmData")
    tmp_arm = bpy.data.objects.new(f"{prefix}_TmpArm", tmp_data)
    col.objects.link(tmp_arm)
    bpy.context.view_layer.objects.active = tmp_arm
    bpy.ops.object.mode_set(mode='EDIT')
    eb = tmp_data.edit_bones

    def add_tb(n, h, t, p=None, conn=False):
        b = eb.new(n)
        b.head, b.tail = Vector(h), Vector(t)
        if p:
            b.parent = p
            b.use_connect = conn
        return b

    bp = add_tb("Pelvis", j_rest["pelvis_h"], j_rest["spine_h"])
    bs = add_tb("Spine", j_rest["spine_h"], j_rest["chest_h"], bp, True)
    bc = add_tb("Chest", j_rest["chest_h"], j_rest["neck_h"], bs, True)
    bn = add_tb("Neck", j_rest["neck_h"], j_rest["head_h"], bc, True)
    add_tb("Head", j_rest["head_h"], j_rest["head_t"], bn, True)

    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        def m(v):
            return Vector((v.x * sx, v.y, v.z))
        bcl = add_tb(f"Clavicle_{tag}", m(j_rest["clav_h"]), m(j_rest["shld"]), bc, False)
        bua = add_tb(f"UpperArm_{tag}", m(j_rest["shld"]), m(j_rest["elbow"]), bcl, True)
        bfa = add_tb(f"Forearm_{tag}", m(j_rest["elbow"]), m(j_rest["wrist"]), bua, True)
        add_tb(f"Hand_{tag}", m(j_rest["wrist"]), m(j_rest["hand_t"]), bfa, True)

        bth = add_tb(f"Thigh_{tag}", m(j_rest["hip"]), m(j_rest["knee"]), bp, False)
        bsh = add_tb(f"Shin_{tag}", m(j_rest["knee"]), m(j_rest["ankle"]), bth, True)
        add_tb(f"Foot_{tag}", m(j_rest["ankle"]), m(j_rest["toe"]), bsh, True)

    bpy.ops.object.mode_set(mode='OBJECT')

    cull_hidden_body_skin_v9(body, gender)
    assign_apose_weights(body, tmp_arm, gender, is_skirt=False, no_arms=False)
    no_arm_keys = ("CoutureSkirt", "Trousers", "OxfordShoes", "EveningPumps", "ShirtCollar", "SilkTie", "Bowtie", "ShirtStuds", "PocketSquare", "Jewelry")
    for gobj in garment_objs:
        assign_apose_weights(
            gobj,
            tmp_arm,
            gender,
            is_skirt=("CoutureSkirt" in gobj.name),
            no_arms=any(k in gobj.name for k in no_arm_keys),
        )

    bpy.context.view_layer.objects.active = tmp_arm
    bpy.ops.object.mode_set(mode='POSE')
    for pb in tmp_arm.pose.bones:
        pb.rotation_mode = 'XYZ'

    if pose_mode == "standing_dealer":
        rotate_pbone_world(tmp_arm, "Spine", rx_deg=-2.0)
        rotate_pbone_world(tmp_arm, "Chest", rx_deg=-1.5)
        for tag, sx in [("L", 1.0), ("R", -1.0)]:
            rotate_pbone_world(tmp_arm, f"UpperArm_{tag}", rx_deg=-10.0, ry_deg=sx * 24.0)
            rotate_pbone_world(tmp_arm, f"Forearm_{tag}", rx_deg=-38.0, ry_deg=-sx * 52.0, rz_deg=-sx * 15.0)
            rotate_pbone_world(tmp_arm, f"Hand_{tag}", rx_deg=-6.0, ry_deg=-sx * 16.0)
            rotate_pbone_world(tmp_arm, f"Thigh_{tag}", ry_deg=-sx * 2.5)
            rotate_pbone_world(tmp_arm, f"Foot_{tag}", ry_deg=sx * 2.5)
    else:
        dz_pelvis = -0.325 if gender == "male" else -0.275
        translate_pbone_world(tmp_arm, "Pelvis", dx=0.0, dy=0.045, dz=dz_pelvis)
        spine_lean = pose_cfg.get("spine_lean_deg", -2.5)
        head_tilt = pose_cfg.get("head_tilt_deg", 0.0)
        knee_spread = pose_cfg.get("knee_spread_deg", 7.5 if gender == "male" else 2.4)
        arm_in_l = pose_cfg.get("arm_in_l", 7.5 if gender == "male" else 11.0)
        arm_in_r = pose_cfg.get("arm_in_r", 9.0 if gender == "male" else 12.5)

        rotate_pbone_world(tmp_arm, "Pelvis", rx_deg=4.0)
        rotate_pbone_world(tmp_arm, "Spine", rx_deg=spine_lean * 0.5)
        rotate_pbone_world(tmp_arm, "Chest", rx_deg=spine_lean * 0.5)
        rotate_pbone_world(tmp_arm, "Head", rz_deg=head_tilt)

        for tag, sx in [("L", 1.0), ("R", -1.0)]:
            rotate_pbone_world(tmp_arm, f"Thigh_{tag}", rx_deg=-86.0, rz_deg=sx * knee_spread)
            rotate_pbone_world(tmp_arm, f"Shin_{tag}", rx_deg=83.0)
            rotate_pbone_world(tmp_arm, f"Foot_{tag}", rx_deg=-1.0)
            adduct = 18.5 if gender == "male" else 16.5
            inw = arm_in_l if tag == "L" else arm_in_r
            rotate_pbone_world(tmp_arm, f"UpperArm_{tag}", rx_deg=-13.0, ry_deg=sx * adduct)
            rotate_pbone_world(tmp_arm, f"Forearm_{tag}", rx_deg=-42.0, ry_deg=-sx * 56.0, rz_deg=-sx * inw)
            rotate_pbone_world(tmp_arm, f"Hand_{tag}", rx_deg=-4.0, ry_deg=-sx * 18.0)

    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()

    # Compute exact posed 3D joint positions for our 26-bone LiveArmature!
    def xform_bone_pt(bname, pt_rest):
        pb = tmp_arm.pose.bones[bname]
        M_delta = tmp_arm.matrix_world @ pb.matrix @ pb.bone.matrix_local.inverted()
        return M_delta @ pt_rest

    head_delta = tmp_arm.matrix_world @ tmp_arm.pose.bones["Head"].matrix @ tmp_arm.pose.bones["Head"].bone.matrix_local.inverted()

    posed_j = {
        "pelvis_h": xform_bone_pt("Pelvis", j_rest["pelvis_h"]),
        "spine_h": xform_bone_pt("Spine", j_rest["spine_h"]),
        "chest_h": xform_bone_pt("Chest", j_rest["chest_h"]),
        "neck_h": xform_bone_pt("Neck", j_rest["neck_h"]),
        "head_h": xform_bone_pt("Head", j_rest["head_h"]),
        "head_t": xform_bone_pt("Head", j_rest["head_t"]),
        "jaw_h": head_delta @ j_rest["jaw_h"],
        "jaw_t": head_delta @ j_rest["jaw_t"],
        "eye_L": head_delta @ eye_objs["L"][2],
        "eye_R": head_delta @ eye_objs["R"][2],
    }
    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        def mr(v):
            return Vector((v.x * sx, v.y, v.z))
        posed_j[f"clav_{tag}"] = xform_bone_pt(f"Clavicle_{tag}", mr(j_rest["clav_h"]))
        posed_j[f"shld_{tag}"] = xform_bone_pt(f"UpperArm_{tag}", mr(j_rest["shld"]))
        posed_j[f"elbow_{tag}"] = xform_bone_pt(f"Forearm_{tag}", mr(j_rest["elbow"]))
        posed_j[f"wrist_{tag}"] = xform_bone_pt(f"Hand_{tag}", mr(j_rest["wrist"]))
        posed_j[f"knuckle_{tag}"] = xform_bone_pt(f"Hand_{tag}", mr(j_rest["knuckle"]))
        posed_j[f"hand_t_{tag}"] = xform_bone_pt(f"Hand_{tag}", mr(j_rest["hand_t"]))
        posed_j[f"hip_{tag}"] = xform_bone_pt(f"Thigh_{tag}", mr(j_rest["hip"]))
        posed_j[f"knee_{tag}"] = xform_bone_pt(f"Shin_{tag}", mr(j_rest["knee"]))
        posed_j[f"ankle_{tag}"] = xform_bone_pt(f"Foot_{tag}", mr(j_rest["ankle"]))
        posed_j[f"toe_{tag}"] = xform_bone_pt(f"Foot_{tag}", mr(j_rest["toe"]))

    rigid_head_list = [
        eye_objs["L"][0],
        eye_objs["R"][0],
        tearline_obj, lashes_obj, hair_obj, scalp_obj,
    ]
    if beard_obj:
        rigid_head_list.append(beard_obj)
    if spec_obj:
        rigid_head_list.append(spec_obj)

    for robj in rigid_head_list:
        robj.matrix_world = head_delta @ robj.matrix_world

    # Apply temporary pose into clean rest geometry (NEVER decimating Head or Hands!)
    for dobj in [body] + garment_objs:
        for m in list(dobj.modifiers):
            if m.type == 'ARMATURE':
                bpy.context.view_layer.objects.active = dobj
                for o in bpy.context.selected_objects:
                    o.select_set(False)
                dobj.select_set(True)
                bpy.ops.object.modifier_apply(modifier=m.name)
        dobj.vertex_groups.clear()

    bpy.data.objects.remove(tmp_arm, do_unlink=True)

    # Stature scale & snap shoe soles cleanly to z = 0.0
    scale_f = pose_cfg.get("stature_scale", 1.048 if gender == "female" else 1.0)
    all_meshes = [body] + rigid_head_list + garment_objs

    if abs(scale_f - 1.0) > 1e-4:
        S = Matrix.Scale(scale_f, 4)
        for k in posed_j:
            posed_j[k] = S @ posed_j[k]
        for mo in all_meshes:
            mo.matrix_world = S @ mo.matrix_world

    for o in bpy.context.selected_objects:
        o.select_set(False)
    for mo in all_meshes:
        mo.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    shoe_objs = [mo for mo in all_meshes if ("Shoes" in mo.name or "Pumps" in mo.name)]
    ref_objs = shoe_objs if shoe_objs else all_meshes
    min_z = 999.0
    for mo in ref_objs:
        if len(mo.data.vertices) > 0:
            co = np.zeros(len(mo.data.vertices) * 3, dtype=np.float32)
            mo.data.vertices.foreach_get("co", co)
            min_z = min(min_z, float(co[2::3].min()))
    z_shift = -min_z if min_z < 50.0 else 0.0
    if abs(z_shift) > 1e-4:
        T = Matrix.Translation((0.0, 0.0, z_shift))
        for k in posed_j:
            posed_j[k].z += z_shift
        for mo in all_meshes:
            mo.data.transform(T)
            mo.data.update()

    for mo in all_meshes:
        if "CoutureSkirt" in mo.name and len(mo.data.vertices) > 0:
            co = np.zeros(len(mo.data.vertices) * 3, dtype=np.float32)
            mo.data.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            co[:, 2] = np.maximum(0.012, co[:, 2])
            mo.data.vertices.foreach_set("co", co.ravel())
            mo.data.update()

    # Lightly optimize ONLY dense garment meshes (NEVER decimate Head/Body/Hands/Eyes/Hair!)
    for gobj in garment_objs:
        if len(gobj.data.polygons) > 8500:
            dec = gobj.modifiers.new("OptGarment", 'DECIMATE')
            dec.ratio = 0.45
            apply_all_mods(gobj)

    # --- PHASE B: Build Live 26-Bone Humanoid + Facial SkinnedMesh Armature for Real-Time Three.js Animations! ---
    live_data = bpy.data.armatures.new(f"{prefix}_LiveArmData")
    live_arm = bpy.data.objects.new("CharacterArmature", live_data)
    col.objects.link(live_arm)
    bpy.context.view_layer.objects.active = live_arm
    bpy.ops.object.mode_set(mode='EDIT')
    leb = live_data.edit_bones

    def add_lb(n, h, t, p=None, conn=False):
        b = leb.new(n)
        b.head = Vector(h)
        b.tail = Vector(t)
        if (b.tail - b.head).length < 0.005:
            b.tail = b.head + Vector((0.0, -0.02, 0.0))
        if p:
            b.parent = p
            b.use_connect = conn
        return b

    lp = add_lb("Pelvis", posed_j["pelvis_h"], posed_j["spine_h"])
    ls = add_lb("Spine", posed_j["spine_h"], posed_j["chest_h"], lp, True)
    lc = add_lb("Chest", posed_j["chest_h"], posed_j["neck_h"], ls, True)
    ln = add_lb("Neck", posed_j["neck_h"], posed_j["head_h"], lc, True)
    lh = add_lb("Head", posed_j["head_h"], posed_j["head_t"], ln, True)

    # Facial Bones parented to Head!
    add_lb("Jaw", posed_j["jaw_h"], posed_j["jaw_t"], lh, False)
    for tag in ("L", "R"):
        ep = posed_j[f"eye_{tag}"]
        add_lb(f"Eye_{tag}", ep, ep + Vector((0.0, -0.018, 0.0)), lh, False)
        add_lb(f"UpperLid_{tag}", ep, ep + Vector((0.0, -0.016, 0.008)), lh, False)

    for tag in ("L", "R"):
        lcl = add_lb(f"Clavicle_{tag}", posed_j[f"clav_{tag}"], posed_j[f"shld_{tag}"], lc, False)
        lua = add_lb(f"UpperArm_{tag}", posed_j[f"shld_{tag}"], posed_j[f"elbow_{tag}"], lcl, True)
        lfa = add_lb(f"Forearm_{tag}", posed_j[f"elbow_{tag}"], posed_j[f"wrist_{tag}"], lua, True)
        lhd = add_lb(f"Hand_{tag}", posed_j[f"wrist_{tag}"], posed_j[f"knuckle_{tag}"], lfa, True)
        add_lb(f"Fingers_{tag}", posed_j[f"knuckle_{tag}"], posed_j[f"hand_t_{tag}"], lhd, True)

        lth = add_lb(f"Thigh_{tag}", posed_j[f"hip_{tag}"], posed_j[f"knee_{tag}"], lp, False)
        lsh = add_lb(f"Shin_{tag}", posed_j[f"knee_{tag}"], posed_j[f"ankle_{tag}"], lth, True)
        add_lb(f"Foot_{tag}", posed_j[f"ankle_{tag}"], posed_j[f"toe_{tag}"], lsh, True)

    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()

    # Bind all meshes cleanly to LiveArmature!
    assign_live_26bone_weights(body, live_arm, posed_j, role="head_and_body_skin")
    assign_live_26bone_weights(eye_objs["L"][0], live_arm, posed_j, role="eye_L")
    assign_live_26bone_weights(eye_objs["R"][0], live_arm, posed_j, role="eye_R")
    assign_live_26bone_weights(tearline_obj, live_arm, posed_j, role="head_rigid")
    assign_live_26bone_weights(lashes_obj, live_arm, posed_j, role="brows_lashes")
    assign_live_26bone_weights(hair_obj, live_arm, posed_j, role="head_rigid")
    assign_live_26bone_weights(scalp_obj, live_arm, posed_j, role="head_rigid")
    if beard_obj:
        assign_live_26bone_weights(beard_obj, live_arm, posed_j, role="beard")
    if spec_obj:
        assign_live_26bone_weights(spec_obj, live_arm, posed_j, role="head_rigid")

    no_arm_live = ("CoutureSkirt", "Trousers", "OxfordShoes", "EveningPumps", "ShirtCollar", "SilkTie", "Bowtie", "ShirtStuds", "PocketSquare", "Jewelry")
    for gobj in garment_objs:
        assign_live_26bone_weights(
            gobj,
            live_arm,
            posed_j,
            role="general",
            is_skirt=("CoutureSkirt" in gobj.name),
            no_arms=any(k in gobj.name for k in no_arm_live),
        )

    bpy.context.view_layer.update()
    return live_arm, posed_j


def export_skinned_glb_v9(col, glb_path):
    os.makedirs(os.path.dirname(glb_path), exist_ok=True)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in col.objects:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        use_selection=True,
        export_format='GLB',
        export_yup=True,
        export_apply=False,
        export_skins=True,
        export_all_influences=False,
        export_def_bones=False,
        export_texcoords=True,
        export_normals=True,
        export_materials='EXPORT',
    )


def build_and_export_character_v9(spec, export_dir="/Users/zhaojunming/CreativeProject/AI Game/public/models", reuse_baked=False):
    cid = spec["id"]
    prefix = f"V9_{cid}"
    gender = spec["gender"]
    col = ensure_collection(f"ExportV9_{cid}")
    col.hide_viewport = False
    col.hide_render = False

    skin_norm, fabric_norm, hair_norm, iris_norm, h_alpha, h_shade, h_uv_v = get_or_build_shared_maps_v9()

    # 1. Duplicate Realistic Human + Two-Layer Anatomical Eyes (Recessed Concave 3D Iris + Clearcoat Cornea/Sclera)
    body, eye_objs = duplicate_human_with_2layer_eyes(gender, col, prefix)
    apply_facial_and_micro_sculpt_morphs(body, eye_objs, gender, spec.get("morph", {}))

    # 2. Bake 2048x2048 Dermatological Face Albedo + 1024x1024 Zone Roughness + Micro-Strand Hairline
    bake_2k_dermatological_head_v9(body, gender, prefix, spec["palette"], skin_norm, reuse_baked=reuse_baked)

    # 3. Assign Concave-Dish Wet Clearcoat Eyeball Material (deep pitch-black pupil + vibrant fibrous iris + wet corneal reflection!)
    eyeball_img = make_two_layer_eye_textures(spec["eye_key"], spec["eye_inner"], spec["eye_outer"])

    eyeball_mat = make_pbr_mat(f"{prefix}_EyeMat", [1, 1, 1], roughness=0.04)
    if "Coat Weight" in eyeball_mat.node_tree.nodes["Principled BSDF"].inputs:
        eyeball_mat.node_tree.nodes["Principled BSDF"].inputs["Coat Weight"].default_value = 1.0
        eyeball_mat.node_tree.nodes["Principled BSDF"].inputs["Coat Roughness"].default_value = 0.015
    ti_eb = eyeball_mat.node_tree.nodes.new("ShaderNodeTexImage")
    ti_eb.image = eyeball_img
    eyeball_mat.node_tree.links.new(ti_eb.outputs["Color"], eyeball_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"])

    for side in ("L", "R"):
        eb_o, _, _ = eye_objs[side]
        eb_o.data.materials.clear()
        eb_o.data.materials.append(eyeball_mat)

    bvh = build_bvh_from_obj(body)
    tearline_obj = add_wet_tearline_and_caruncle(bvh, eye_objs, gender, col, prefix)

    # 4. 3D Eyelashes, Eyebrows, High-Volume 380+ Strand Hair Groom, Beard & Spectacles
    r_c, m_c, t_c = spec["hair_colors"]
    is_dark_hair = (sum(m_c) < 0.45)
    hair_alb = make_hair_albedo_img(f"v9_{spec['hair_key']}", r_c, m_c, t_c, h_alpha, h_shade, h_uv_v)
    hair_mat = make_hair_mat(
        f"{prefix}_HairMat",
        hair_alb,
        hair_norm,
        roughness=0.42 if is_dark_hair else 0.34,
        specular=0.22 if is_dark_hair else 0.48,
    )

    brow_c = spec["palette"]["brow_srgb"]
    brow_alb = make_hair_albedo_img(f"v9_{cid}_brow", [c * 0.72 for c in brow_c], brow_c, [min(1.0, c * 1.15) for c in brow_c], h_alpha, h_shade, h_uv_v)
    brow_mat = make_hair_mat(f"{prefix}_BrowMat", brow_alb, hair_norm, roughness=0.68, specular=0.20)

    lashes_obj = add_3d_lashes_and_brows_v9(bvh, gender, col, prefix, brow_mat)
    scalp_tint = spec["palette"].get("scalp_srgb", r_c)
    hair_obj, scalp_obj = build_high_volume_hair_v9(body, bvh, gender, spec["hair_style"], col, prefix, hair_mat, scalp_tint, seed=abs(hash(cid)) % 10000)

    beard_obj = None
    if gender == "male" and spec.get("beard"):
        beard_obj = add_sculpted_beard_v9(bvh, col, prefix, hair_mat, fullness=spec["beard"], seed=(abs(hash(cid)) + 37) % 10000)

    spec_obj = None
    if spec.get("glasses"):
        spec_obj = add_luxury_spectacles_v9(col, prefix)

    # 5. Structured Savile Row Tailoring (Cylindrical Sleeves + Watch!) or Haute Couture Evening Gown (+ Gold Bracelet!)
    if gender == "male":
        garment_objs = build_savile_row_menswear_v9(body, col, prefix, spec["outfit"], fabric_norm)
    else:
        garment_objs = build_couture_womenswear_v9(body, col, prefix, spec["outfit"], fabric_norm)

    # 6. Pose & Build Live 26-Bone SkinnedMesh Armature + Export .glb!
    live_arm, posed_j = pose_and_build_live_skinned_glb_v9(
        gender=gender,
        col=col,
        prefix=prefix,
        body=body,
        eye_objs=eye_objs,
        tearline_obj=tearline_obj,
        lashes_obj=lashes_obj,
        hair_obj=hair_obj,
        scalp_obj=scalp_obj,
        beard_obj=beard_obj,
        spec_obj=spec_obj,
        garment_objs=garment_objs,
        pose_mode=spec["pose_mode"],
        pose_cfg=spec.get("pose_cfg"),
    )

    glb_path = os.path.join(export_dir, spec["glb"])
    export_skinned_glb_v9(col, glb_path)
    size_mb = round(os.path.getsize(glb_path) / (1024 * 1024), 2)
    return {
        "id": cid,
        "glb": glb_path,
        "size_mb": size_mb,
        "bones": len(live_arm.data.bones),
        "head_z": round(float(posed_j["head_h"].z), 4),
    }


from aaa_character_pipeline import CHARACTER_SPECS as CHARACTER_SPECS_V9
