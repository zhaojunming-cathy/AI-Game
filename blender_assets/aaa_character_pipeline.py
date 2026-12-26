import bpy
import bmesh
import math
import os
import json
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

OUT_TEX_DIR = "/Users/zhaojunming/CreativeProject/AI Game/blender_assets/baked_v4"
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


def save_rgba_png(name, rgba_float_srgb, is_data=False):
    h, w, _ = rgba_float_srgb.shape
    path = os.path.join(OUT_TEX_DIR, f"{name}.png")
    img = bpy.data.images.get(name)
    if img:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True, is_data=is_data)
    img.colorspace_settings.name = 'Non-Color' if is_data else 'sRGB'
    flipped = np.flipud(np.clip(rgba_float_srgb, 0.0, 1.0)).astype(np.float32)
    img.pixels.foreach_set(flipped.ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    img.pack()
    return img


def get_or_build_shared_maps():
    skin_norm = bpy.data.images.get("v4_skin_pore_norm")
    fabric_norm = bpy.data.images.get("v4_twill_norm")
    hair_norm = bpy.data.images.get("v4_hair_norm")

    H, W = 1024, 512
    v, u = np.mgrid[0:H, 0:W].astype(np.float32)
    v /= (H - 1.0)
    u /= (W - 1.0)
    uv_v = 1.0 - v
    uv_u = u
    rng = np.random.default_rng(42)

    if skin_norm is None:
        N = 512
        yy, xx = np.mgrid[0:N, 0:N].astype(np.float32) / N
        h = np.zeros((N, N), dtype=np.float32)
        for freq, amp in [(24, 0.35), (52, 0.45), (108, 0.30)]:
            ph1 = rng.uniform(0, 2 * np.pi)
            ph2 = rng.uniform(0, 2 * np.pi)
            grid = np.sin(2 * np.pi * freq * xx + ph1) * np.sin(2 * np.pi * freq * yy + ph2)
            h -= amp * np.power(np.maximum(0.0, grid), 3.0)
        grain = rng.normal(0.0, 0.18, (N, N)).astype(np.float32)
        grain = 0.25 * (grain + np.roll(grain, 1, 0) + np.roll(grain, 1, 1) + np.roll(grain, -1, 0))
        h += grain
        dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 1.35
        dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 1.35
        nz = np.ones_like(h)
        norm = np.sqrt(dx * dx + dy * dy + nz * nz)
        nmap = np.stack([0.5 - 0.5 * dx / norm, 0.5 + 0.5 * dy / norm, 0.5 + 0.5 * nz / norm, np.ones_like(h)], axis=-1)
        skin_norm = save_rgba_png("v4_skin_pore_norm", nmap, is_data=True)

    if fabric_norm is None:
        N = 512
        yy, xx = np.mgrid[0:N, 0:N].astype(np.float32) / N
        twill = 0.45 * np.sin(2 * np.pi * (96 * xx + 96 * yy)) + 0.25 * np.sin(2 * np.pi * 192 * xx) * np.sin(2 * np.pi * 192 * yy)
        tdx = (np.roll(twill, -1, axis=1) - np.roll(twill, 1, axis=1)) * 0.9
        tdy = (np.roll(twill, -1, axis=0) - np.roll(twill, 1, axis=0)) * 0.9
        tnorm = np.sqrt(tdx * tdx + tdy * tdy + 1.0)
        tmap = np.stack([0.5 - 0.5 * tdx / tnorm, 0.5 + 0.5 * tdy / tnorm, 0.5 + 0.5 / tnorm, np.ones_like(twill)], axis=-1)
        fabric_norm = save_rgba_png("v4_twill_norm", tmap, is_data=True)

    rng_h = np.random.default_rng(77)
    strand_field = np.zeros((H, W), dtype=np.float32)
    strand_shade = np.zeros((H, W), dtype=np.float32)
    strand_height = np.zeros((H, W), dtype=np.float32)
    for si in range(52):
        u0 = 0.08 + 0.84 * (si + 0.5 + rng_h.uniform(-0.28, 0.28)) / 52.0
        clump_center = 0.5 + 0.30 * np.round((u0 - 0.5) * 3.0) / 1.5
        clump_amt = 0.22 * (uv_v ** 1.6)
        wave = rng_h.uniform(0.004, 0.013) * np.sin(uv_v * rng_h.uniform(5.0, 10.0) + rng_h.uniform(0, 6.28))
        uc = u0 * (1.0 - clump_amt) + clump_center * clump_amt + wave
        width = rng_h.uniform(0.0075, 0.0145) * (1.0 - 0.52 * (uv_v ** 1.7))
        max_len = rng_h.uniform(0.76, 0.99)
        dist = np.abs(uv_u - uc) / (width + 1e-6)
        profile = np.clip(1.0 - dist * dist, 0.0, 1.0)
        tip_fade = smoothstep_np(max_len, max_len - 0.16, uv_v)
        root_fade = smoothstep_np(0.0, 0.08, uv_v)
        a_s = profile * tip_fade * root_fade
        mask_better = a_s > strand_field
        strand_shade = np.where(mask_better, rng_h.uniform(0.70, 1.30), strand_shade)
        strand_height = np.maximum(strand_height, a_s * np.sqrt(np.maximum(0.0, 1.0 - np.minimum(1.0, dist * dist))))
        strand_field = np.maximum(strand_field, a_s)

    edge_fade = smoothstep_np(0.02, 0.16, uv_u) * smoothstep_np(0.98, 0.84, uv_u)
    alpha = np.clip(strand_field * edge_fade * 1.32, 0.0, 1.0)

    if hair_norm is None:
        hdx = (np.roll(strand_height, -1, axis=1) - np.roll(strand_height, 1, axis=1)) * 2.4
        hdy = (np.roll(strand_height, -1, axis=0) - np.roll(strand_height, 1, axis=0)) * 0.6
        hn = np.sqrt(hdx * hdx + hdy * hdy + 1.0)
        hnorm_rgba = np.stack([0.5 - 0.5 * hdx / hn, 0.5 + 0.5 * hdy / hn, 0.5 + 0.5 / hn, np.ones_like(alpha)], axis=-1)
        hair_norm = save_rgba_png("v4_hair_norm", hnorm_rgba, is_data=True)

    return skin_norm, fabric_norm, hair_norm, alpha, strand_shade, uv_v


def make_hair_albedo_img(name, root_srgb, mid_srgb, tip_srgb, hair_alpha, hair_shade, hair_uv_v):
    existing = bpy.data.images.get(name)
    if existing is not None:
        return existing
    root = np.asarray(root_srgb, dtype=np.float32)
    mid = np.asarray(mid_srgb, dtype=np.float32)
    tip = np.asarray(tip_srgb, dtype=np.float32)
    t1 = np.clip(hair_uv_v * 1.6, 0.0, 1.0)[..., None]
    t2 = np.clip((hair_uv_v - 0.45) * 1.8, 0.0, 1.0)[..., None]
    col = root * (1.0 - t1) + mid * t1
    col = col * (1.0 - t2) + tip * t2
    sheen = 1.0 + 0.16 * np.exp(-((hair_uv_v - 0.38) / 0.14) ** 2)
    col = np.clip(col * (hair_shade[..., None] * sheen[..., None]), 0.0, 1.0)
    rgba = np.concatenate([col, hair_alpha[..., None]], axis=-1)
    return save_rgba_png(name, rgba, is_data=False)


def make_eye_texture(name, iris_inner_srgb, iris_outer_srgb):
    existing = bpy.data.images.get(name)
    if existing is not None:
        return existing
    N = 1024
    row, col = np.mgrid[0:N, 0:N].astype(np.float32)
    uv_u = col / (N - 1.0)
    uv_v = 1.0 - row / (N - 1.0)

    cu, cv = 0.7476, 0.2512
    du = uv_u - cu
    dv = uv_v - cv
    r = np.sqrt(du * du + dv * dv)
    theta = np.arctan2(dv, du)

    r_iris = 0.106
    r_pupil = 0.035

    sclera = np.ones((N, N, 3), dtype=np.float32) * np.array([0.93, 0.90, 0.88], dtype=np.float32)
    vein = np.sin(theta * 19.0 + r * 38.0) * np.cos(theta * 11.0 - r * 24.0)
    vein_mask = np.clip((vein - 0.72) * 3.5, 0.0, 1.0) * smoothstep_np(r_iris + 0.02, r_iris + 0.13, r) * smoothstep_np(0.38, 0.18, r)
    sclera = sclera * (1.0 - 0.16 * vein_mask[..., None]) + np.array([0.78, 0.35, 0.32], dtype=np.float32) * (0.16 * vein_mask[..., None])
    lid_ao = 1.0 - 0.26 * smoothstep_np(0.02, 0.12, dv)
    sclera *= lid_ao[..., None]

    rn = np.clip((r - r_pupil) / (r_iris - r_pupil + 1e-6), 0.0, 1.0)
    fibers = (
        0.50
        + 0.26 * np.sin(theta * 64.0 + np.sin(rn * 9.0) * 1.4)
        + 0.15 * np.cos(theta * 132.0 - rn * 6.0)
        + 0.09 * np.sin(theta * 29.0)
    )
    collarette = np.exp(-((rn - 0.34) / 0.13) ** 2)
    inner = np.asarray(iris_inner_srgb, dtype=np.float32)
    outer = np.asarray(iris_outer_srgb, dtype=np.float32)
    iris_col = outer * smoothstep_np(0.15, 0.85, rn)[..., None] + inner * (1.0 - smoothstep_np(0.15, 0.75, rn))[..., None]
    iris_col = iris_col * (0.72 + 0.56 * fibers[..., None]) + inner * (0.28 * collarette[..., None])
    limbal = smoothstep_np(0.74, 0.99, rn)
    iris_col *= (1.0 - 0.68 * limbal[..., None])
    iris_col *= (1.0 - 0.22 * smoothstep_np(0.0, 0.09, dv))[..., None]

    in_iris = smoothstep_np(r_iris + 0.005, r_iris - 0.006, r)[..., None]
    in_pupil = smoothstep_np(r_pupil + 0.004, r_pupil - 0.004, r)[..., None]

    rgb = sclera * (1.0 - in_iris) + iris_col * in_iris
    rgb = rgb * (1.0 - in_pupil) + np.array([0.02, 0.02, 0.025], dtype=np.float32) * in_pupil

    c1 = np.exp(-(((du + 0.028) / 0.013) ** 2 + ((dv - 0.032) / 0.011) ** 2))
    c2 = 0.45 * np.exp(-(((du - 0.026) / 0.008) ** 2 + ((dv + 0.024) / 0.007) ** 2))
    catch = np.clip(c1 + c2, 0.0, 1.0)[..., None]
    rgb = np.clip(rgb * (1.0 - catch) + catch, 0.0, 1.0)

    rgba = np.concatenate([rgb, np.ones((N, N, 1), dtype=np.float32)], axis=-1)
    return save_rgba_png(name, rgba, is_data=False)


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


def make_hair_mat(name, alb_img, norm_img, roughness=0.36, specular=0.55):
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

    ti_alb = nt.nodes.new("ShaderNodeTexImage")
    ti_alb.image = alb_img
    ti_nrm = nt.nodes.new("ShaderNodeTexImage")
    ti_nrm.image = norm_img
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.55

    nt.links.new(ti_alb.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(ti_alb.outputs["Alpha"], bsdf.inputs["Alpha"])
    nt.links.new(ti_nrm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def apply_all_mods(obj):
    bpy.context.view_layer.objects.active = obj
    for o in bpy.context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    for m in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def smooth_boundary_loops(bm, iterations=12, factor=0.55):
    """Turns any stepped polygon-deletion border into a silky-smooth tailored hem curve."""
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
        new_pos = {}
        for v, (n1, n2) in b_neighbors.items():
            mid = 0.5 * (n1.co + n2.co)
            new_pos[v] = v.co.lerp(mid, factor)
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


def duplicate_clean_human(gender, col, prefix):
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

    eyes = []
    for side, src_e, off in [("L", src_eye_l, off_l), ("R", src_eye_l, off_r)]:
        e = src_e.copy()
        e.data = src_e.data.copy()
        e.name = f"{prefix}_Eye_{side}"
        e.location = off.copy()
        e.rotation_euler = (0.0, 0.0, 0.0)
        e.scale = (1.0, 1.0, 0.0 + 1.0)
        e.hide_viewport = False
        e.hide_render = False
        col.objects.link(e)
        bpy.context.view_layer.objects.active = e
        for mod in list(e.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)
        bm = bmesh.new()
        bm.from_mesh(e.data)
        bm.verts.ensure_lookup_table()
        if len(bm.verts) > 650:
            visited = set()
            comps = []
            for v in bm.verts:
                if v.index in visited:
                    continue
                comp = []
                stack = [v]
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
            bm.to_mesh(e.data)
            e.data.update()
        bm.free()
        for p in e.data.polygons:
            p.use_smooth = True
        eyes.append(e)

    for p in body.data.polygons:
        p.use_smooth = True

    return body, eyes[0], eyes[1]


def apply_facial_morphs(body, eye_l, eye_r, gender, morph):
    """Applies subtle, realistic craniofacial & build individuality BEFORE clothing/hair/lash fitting."""
    if not morph:
        return
    me = body.data
    co = np.zeros(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)

    ez = 1.6771 if gender == "male" else 1.5344
    jaw_z = ez - 0.090
    cheek_z = ez - 0.032

    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    ax = np.abs(x)

    # Jaw width morph
    jw = morph.get("jaw_width", 0.0)
    if abs(jw) > 1e-5:
        w_jaw = np.exp(-((z - jaw_z) / 0.045) ** 2) * smoothstep_np(-0.02, -0.10, y)
        co[:, 0] += np.sign(x) * jw * w_jaw * smoothstep_np(0.005, 0.045, ax)

    # Cheekbone prominence
    cb = morph.get("cheekbone", 0.0)
    if abs(cb) > 1e-5:
        w_cb = np.exp(-(((ax - 0.052) / 0.025) ** 2 + ((z - cheek_z) / 0.028) ** 2)) * smoothstep_np(-0.03, -0.10, y)
        co[:, 0] += np.sign(x) * cb * w_cb
        co[:, 1] -= cb * 0.45 * w_cb

    # Chin projection / length
    ch = morph.get("chin_proj", 0.0)
    if abs(ch) > 1e-5:
        w_ch = np.exp(-(((ax) / 0.026) ** 2 + ((z - (ez - 0.108)) / 0.024) ** 2)) * smoothstep_np(-0.08, -0.13, y)
        co[:, 1] -= ch * w_ch

    # Nose bridge height
    nb = morph.get("nose_bridge", 0.0)
    if abs(nb) > 1e-5:
        w_nb = np.exp(-(((ax) / 0.014) ** 2 + ((z - (ez - 0.018)) / 0.022) ** 2)) * smoothstep_np(-0.11, -0.145, y)
        co[:, 1] -= nb * w_nb

    # Shoulder / Torso build
    sb = morph.get("build", 0.0)
    if abs(sb) > 1e-5:
        w_body = smoothstep_np(ez - 0.15, ez - 0.25, z) * smoothstep_np(0.40, 0.65, z)
        co[:, 0] *= (1.0 + sb * 0.06 * w_body)
        co[:, 1] *= (1.0 + sb * 0.08 * w_body)

    me.vertices.foreach_set("co", co.ravel())
    me.update()


def setup_dedicated_2k_head_and_bake(body, gender, prefix, palette, skin_norm, reuse_baked=False):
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
    me.polygons.foreach_set("material_index", poly_mat)

    co = np.zeros(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    ax = np.abs(x)

    base_lin = srgb_to_lin(palette["skin_srgb"])
    vcol = np.tile(base_lin, (len(me.vertices), 1))

    if gender == "male":
        ez, ey, ex = 1.6771, -0.1156, 0.0305
        lip_z = 1.6105
        nose_z, nose_y = 1.6480, -0.1611
        hairline_z0 = 1.732
    else:
        ez, ey, ex = 1.5344, -0.1199, 0.0329
        lip_z = 1.4665
        nose_z, nose_y = 1.5013, -0.1674
        hairline_z0 = 1.584

    front_mask = smoothstep_np(-0.04, -0.105, y)

    fh = smoothstep_np(ez + 0.015, ez + 0.065, z) * front_mask
    vcol = vcol * (1.0 - 0.12 * fh[:, None]) + (base_lin * np.array([1.06, 1.01, 0.92])) * (0.12 * fh[:, None])

    cheek_d = np.sqrt(((ax - (ex + 0.018)) / 0.028) ** 2 + ((z - (ez - 0.034)) / 0.026) ** 2 + ((y - (ey - 0.006)) / 0.035) ** 2)
    cheek_w = (1.0 - smoothstep_np(0.15, 1.0, cheek_d)) * palette.get("blush", 0.28)
    nose_d = np.sqrt((ax / 0.017) ** 2 + ((z - nose_z) / 0.018) ** 2 + ((y - nose_y) / 0.024) ** 2)
    nose_w = (1.0 - smoothstep_np(0.1, 1.0, nose_d)) * 0.22
    ear_d = np.sqrt(((ax - 0.088) / 0.024) ** 2 + ((z - (ez - 0.015)) / 0.036) ** 2 + ((y + 0.012) / 0.030) ** 2)
    ear_w = (1.0 - smoothstep_np(0.2, 1.0, ear_d)) * 0.24
    blush_lin = srgb_to_lin(palette.get("blush_srgb", [0.74, 0.34, 0.30]))
    warm_tot = np.clip(cheek_w + nose_w + ear_w, 0.0, 0.55)[:, None]
    vcol = vcol * (1.0 - warm_tot) + blush_lin * warm_tot

    eye_d = np.sqrt(((ax - ex) / 0.021) ** 2 + ((z - ez) / 0.0135) ** 2 + ((y - (ey - 0.014)) / 0.024) ** 2)
    socket_w = (1.0 - smoothstep_np(0.30, 1.05, eye_d)) * palette.get("eyeshadow", 0.30) * front_mask
    socket_lin = srgb_to_lin(palette.get("eyeshadow_srgb", [0.38, 0.23, 0.20]))
    vcol = vcol * (1.0 - socket_w[:, None]) + socket_lin * socket_w[:, None]

    lash_d = np.sqrt(((ax - ex) / 0.0155) ** 2 + ((z - (ez + 0.0015)) / 0.0058) ** 2)
    lash_rim = smoothstep_np(1.22, 0.88, lash_d) * smoothstep_np(0.45, 0.72, lash_d) * smoothstep_np(ey - 0.002, ey - 0.015, y)
    lash_lin = srgb_to_lin([0.09, 0.06, 0.055])
    vcol = vcol * (1.0 - 0.75 * lash_rim[:, None]) + lash_lin * (0.75 * lash_rim[:, None])

    brow_arch_z = (ez + 0.0205) + 0.0042 * np.sin(np.clip((ax - 0.013) / 0.038, 0.0, 1.0) * math.pi * 0.82)
    brow_x_mask = smoothstep_np(0.011, 0.017, ax) * smoothstep_np(0.053, 0.043, ax)
    brow_z_thick = 0.0046 * (1.0 - 0.48 * np.clip((ax - 0.014) / 0.038, 0.0, 1.0))
    brow_z_mask = 1.0 - smoothstep_np(brow_z_thick * 0.35, brow_z_thick * 1.25, np.abs(z - brow_arch_z))
    brow_y_mask = smoothstep_np(-0.108, -0.128, y)
    brow_w = brow_x_mask * brow_z_mask * brow_y_mask * 0.72
    brow_lin = srgb_to_lin(palette["brow_srgb"])
    vcol = vcol * (1.0 - brow_w[:, None]) + brow_lin * brow_w[:, None]

    mw = 0.0252 if gender == "male" else 0.0232
    nx_lip = np.clip(ax / mw, 0.0, 1.3)
    cupid = 0.0022 * np.exp(-((ax - 0.0052) / 0.0038) ** 2) - 0.0012 * np.exp(-(ax / 0.0028) ** 2)
    upper_border = lip_z + (0.0092 if gender == "male" else 0.0096) * np.maximum(0.0, 1.0 - nx_lip ** 1.75) + cupid
    lower_border = lip_z - (0.0102 if gender == "male" else 0.0108) * np.maximum(0.0, 1.0 - nx_lip ** 1.95)
    in_lip_z = smoothstep_np(lower_border - 0.0022, lower_border + 0.0018, z) * smoothstep_np(upper_border + 0.0020, upper_border - 0.0016, z)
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
        lip_w = np.maximum(lip_w, v_lip_fs * 0.92)

    lip_upper_lin = srgb_to_lin([c * 0.84 for c in palette["lip_srgb"]])
    lip_lower_lin = srgb_to_lin(palette["lip_srgb"])
    is_upper = smoothstep_np(lip_z - 0.001, lip_z + 0.002, z)[:, None]
    lip_col = lip_lower_lin * (1.0 - is_upper) + lip_upper_lin * is_upper
    pillow = np.exp(-((ax / 0.011) ** 2 + ((z - (lip_z - 0.0052)) / 0.0028) ** 2)) * in_lip_y
    lip_col = lip_col + srgb_to_lin([0.22, 0.14, 0.13]) * (pillow[:, None] * (0.45 if gender == "female" else 0.22))
    seam = np.exp(-((z - lip_z) / 0.0013) ** 2) * in_lip_x * in_lip_y
    lip_col = lip_col * (1.0 - 0.52 * seam[:, None])

    lip_strength = palette.get("lip_strength", 0.82)
    vcol = vcol * (1.0 - lip_strength * lip_w[:, None]) + lip_col * (lip_strength * lip_w[:, None])

    stubble_amt = palette.get("stubble", 0.0)
    if gender == "male" and stubble_amt > 0.01:
        jaw_zone = smoothstep_np(1.635, 1.608, z) * smoothstep_np(1.532, 1.558, z) * smoothstep_np(-0.045, -0.092, y)
        must_zone = smoothstep_np(1.633, 1.624, z) * smoothstep_np(1.609, 1.615, z) * smoothstep_np(0.030, 0.018, ax) * smoothstep_np(-0.122, -0.136, y)
        not_lips = 1.0 - np.clip(lip_w * 1.25, 0.0, 1.0)
        stub_w = np.clip(np.maximum(jaw_zone, must_zone * 1.15) * not_lips, 0.0, 1.0) * stubble_amt
        stub_lin = srgb_to_lin(palette.get("stubble_srgb", [0.16, 0.13, 0.12]))
        vcol = vcol * (1.0 - stub_w[:, None]) + stub_lin * stub_w[:, None]

    hl_curve = hairline_z0 + (0.010 if gender == "male" else 0.005) * np.cos(np.clip(ax / 0.036, 0.0, 1.0) * math.pi)
    in_scalp_front = smoothstep_np(hl_curve - 0.004, hl_curve + 0.020, z)
    in_scalp_back = smoothstep_np(-0.088, -0.028, y) * smoothstep_np(ez - 0.03, ez + 0.025, z)
    scalp_shadow = np.clip(np.maximum(in_scalp_front, in_scalp_back), 0.0, 1.0) * 0.45
    scalp_tint_lin = srgb_to_lin(palette.get("scalp_srgb", palette["brow_srgb"]))
    vcol = vcol * (1.0 - scalp_shadow[:, None]) + scalp_tint_lin * scalp_shadow[:, None]

    ca = me.color_attributes.get("SkinCol")
    if ca:
        me.color_attributes.remove(ca)
    ca = me.color_attributes.new(name="SkinCol", type='FLOAT_COLOR', domain='POINT')
    rgba_flat = np.ones((len(me.vertices), 4), dtype=np.float32)
    rgba_flat[:, :3] = np.clip(vcol, 0.0, 1.0)
    ca.data.foreach_set("color", rgba_flat.ravel())

    head_mat_name = f"{prefix}_HeadSkinMat"
    old_hm = bpy.data.materials.get(head_mat_name)
    if old_hm:
        bpy.data.materials.remove(old_hm)
    head_mat = bpy.data.materials.new(name=head_mat_name)
    head_mat.use_nodes = True

    # Temporary placeholder materials during Cycles bake so ONLY slot 0 has an active Image Texture node,
    # AND set me.materials BEFORE foreach_set("material_index", poly_mat) because materials.clear() resets material_index!
    body_mat = bpy.data.materials.get(f"{prefix}_BodySkinMat")
    if body_mat:
        bpy.data.materials.remove(body_mat)
    body_mat = bpy.data.materials.new(name=f"{prefix}_BodySkinMat")
    body_mat.use_nodes = True

    oral_mat = make_pbr_mat(f"{prefix}_OralMat", [0.16, 0.04, 0.04], roughness=0.55)

    me.materials.clear()
    me.materials.append(head_mat)
    me.materials.append(body_mat)
    me.materials.append(oral_mat)
    me.polygons.foreach_set("material_index", poly_mat)

    nt = head_mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    attr_node = nt.nodes.new("ShaderNodeAttribute")
    attr_node.attribute_name = "SkinCol"

    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise_fine = nt.nodes.new("ShaderNodeTexNoise")
    noise_fine.inputs["Scale"].default_value = 340.0 if gender == "male" else 420.0
    noise_fine.inputs["Detail"].default_value = 5.0

    mix_micro = nt.nodes.new("ShaderNodeMix")
    mix_micro.data_type = 'RGBA'
    mix_micro.blend_type = 'MULTIPLY'
    mix_micro.inputs["Factor"].default_value = 0.09 if gender == "male" else 0.055

    ao_node = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_node.samples = 16
    ao_node.inputs["Distance"].default_value = 0.045

    ao_ramp = nt.nodes.new("ShaderNodeValToRGB")
    ao_ramp.color_ramp.elements[0].position = 0.12
    ao_ramp.color_ramp.elements[0].color = (0.34, 0.16, 0.13, 1.0)
    ao_ramp.color_ramp.elements[1].position = 0.92
    ao_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = 'RGBA'
    mix_ao.blend_type = 'MULTIPLY'
    mix_ao.inputs["Factor"].default_value = 0.72

    nt.links.new(tc.outputs["Object"], noise_fine.inputs["Vector"])
    nt.links.new(attr_node.outputs["Color"], mix_micro.inputs[6])
    nt.links.new(noise_fine.outputs["Color"], mix_micro.inputs[7])
    nt.links.new(mix_micro.outputs[2], mix_ao.inputs[6])
    nt.links.new(ao_node.outputs["AO"], ao_ramp.inputs["Fac"])
    nt.links.new(ao_ramp.outputs["Color"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

    img_name = f"{prefix}_head_1k"
    existing_bake_path = os.path.join(OUT_TEX_DIR, f"{img_name}.png")
    if reuse_baked and os.path.exists(existing_bake_path):
        bake_img = bpy.data.images.get(img_name)
        if bake_img is None:
            bake_img = bpy.data.images.load(existing_bake_path)
            bake_img.name = img_name
        bake_img.colorspace_settings.name = 'sRGB'
        bake_img.pack()
    else:
        bake_img = bpy.data.images.get(img_name)
        if bake_img:
            bpy.data.images.remove(bake_img)
        bake_img = bpy.data.images.new(name=img_name, width=1024, height=1024, alpha=False)
        bake_img.colorspace_settings.name = 'sRGB'

        ti = nt.nodes.new("ShaderNodeTexImage")
        ti.image = bake_img
        for n in nt.nodes:
            n.select = False
        ti.select = True
        nt.nodes.active = ti

        prev_engine = bpy.context.scene.render.engine
        bpy.context.scene.render.engine = 'CYCLES'
        bpy.context.scene.cycles.samples = 12
        bpy.context.scene.cycles.device = 'CPU'
        for o in bpy.context.selected_objects:
            o.select_set(False)
        body.select_set(True)
        bpy.context.view_layer.objects.active = body
        bpy.ops.object.bake(type='EMIT', margin=8, use_clear=True)
        bpy.context.scene.render.engine = prev_engine

        bake_img.filepath_raw = existing_bake_path
        bake_img.file_format = 'PNG'
        bake_img.save()
        bake_img.pack()

    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.42 if gender == "female" else 0.45
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.52

    ti_alb = nt.nodes.new("ShaderNodeTexImage")
    ti_alb.image = bake_img

    tc2 = nt.nodes.new("ShaderNodeTexCoord")
    mp2 = nt.nodes.new("ShaderNodeMapping")
    mp2.inputs["Scale"].default_value = (16.0, 16.0, 1.0)
    ti_nrm = nt.nodes.new("ShaderNodeTexImage")
    ti_nrm.image = skin_norm
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.16 if gender == "male" else 0.11

    nt.links.new(ti_alb.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tc2.outputs["UV"], mp2.inputs["Vector"])
    nt.links.new(mp2.outputs["Vector"], ti_nrm.inputs["Vector"])
    nt.links.new(ti_nrm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    ca_rem = me.color_attributes.get("SkinCol")
    if ca_rem:
        me.color_attributes.remove(ca_rem)

    # Now configure BodySkinMat cleanly with skin_norm AFTER baking so skin_norm is never overwritten!
    bnt = body_mat.node_tree
    bnt.nodes.clear()
    bout = bnt.nodes.new("ShaderNodeOutputMaterial")
    bbsdf = bnt.nodes.new("ShaderNodeBsdfPrincipled")
    blin = srgb_to_lin(palette["skin_srgb"])
    bbsdf.inputs["Base Color"].default_value = (float(blin[0]), float(blin[1]), float(blin[2]), 1.0)
    bbsdf.inputs["Roughness"].default_value = 0.48
    btc = bnt.nodes.new("ShaderNodeTexCoord")
    bmp = bnt.nodes.new("ShaderNodeMapping")
    bmp.inputs["Scale"].default_value = (18.0, 18.0, 1.0)
    bti = bnt.nodes.new("ShaderNodeTexImage")
    bti.image = skin_norm
    bnm = bnt.nodes.new("ShaderNodeNormalMap")
    bnm.inputs["Strength"].default_value = 0.14
    bnt.links.new(btc.outputs["UV"], bmp.inputs["Vector"])
    bnt.links.new(bmp.outputs["Vector"], bti.inputs["Vector"])
    bnt.links.new(bti.outputs["Color"], bnm.inputs["Color"])
    bnt.links.new(bnm.outputs["Normal"], bbsdf.inputs["Normal"])
    bnt.links.new(bbsdf.outputs["BSDF"], bout.inputs["Surface"])

    return head_mat, body_mat


def add_3d_lashes_and_brows(body, bvh, gender, col, prefix, brow_mat):
    ez = 1.6771 if gender == "male" else 1.5344
    ey = -0.1156 if gender == "male" else -0.1199
    ex = 0.0305 if gender == "male" else 0.0329

    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")

    for side in (-1.0, 1.0):
        n_pts = 12
        roots, mids, tips = [], [], []
        for i in range(n_pts):
            u = -0.92 + 1.84 * (i / (n_pts - 1.0))
            px = side * (ex + u * 0.0132)
            pz = ez + 0.0054 * math.cos(u * 1.18) + (0.0005 if gender == "female" else 0.0002)
            hit, norm, _, _ = bvh.ray_cast(Vector((px, ey - 0.055, pz)), Vector((0.0, 1.0, 0.0)), 0.10)
            if hit is None:
                hit, norm, _, _ = bvh.find_nearest(Vector((px, ey - 0.014, pz)))
            root = hit + Vector((0.0, 0.0004, 0.0))
            lash_len = (0.0044 if gender == "female" else 0.0033) * (0.58 + 0.52 * math.sin((i / (n_pts - 1.0)) * math.pi))
            dir_mid = Vector((side * (0.10 + 0.28 * max(0.0, u)), -0.95, 0.12)).normalized()
            dir_tip = Vector((side * (0.16 + 0.36 * max(0.0, u)), -0.82, 0.46 if gender == "female" else 0.28)).normalized()
            mid = root + dir_mid * (lash_len * 0.52)
            tip = mid + dir_tip * (lash_len * 0.52)
            roots.append(bm.verts.new(root))
            mids.append(bm.verts.new(mid))
            tips.append(bm.verts.new(tip))

        for i in range(n_pts - 1):
            u0 = 0.10 + 0.80 * (i / (n_pts - 1.0))
            u1 = 0.10 + 0.80 * ((i + 1) / (n_pts - 1.0))
            for (va0, va1, vb1, vb0, v0, v1) in [
                (roots[i], roots[i + 1], mids[i + 1], mids[i], 0.05, 0.52),
                (mids[i], mids[i + 1], tips[i + 1], tips[i], 0.52, 0.98),
            ]:
                try:
                    f = bm.faces.new((va0, va1, vb1, vb0))
                    for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                        lp[uv_lay].uv = uv
                except ValueError:
                    pass

    for side in (-1.0, 1.0):
        n_cards = 18
        for ci in range(n_cards):
            t = ci / (n_cards - 1.0)
            ax = 0.0132 + t * 0.0375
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

            c_len = (0.0085 if gender == "male" else 0.0072) * (0.75 + 0.35 * math.sin(t * math.pi))
            c_hw = (0.0032 if gender == "male" else 0.0024) * (1.05 - 0.48 * (t ** 1.4))

            p0 = hit + norm * 0.0003 - tangent * (c_len * 0.35)
            p1 = hit + norm * 0.0007 + tangent * (c_len * 0.15)
            p2 = hit + norm * 0.0005 + tangent * (c_len * 0.65)

            v0l = bm.verts.new(p0 - bitan * c_hw)
            v0r = bm.verts.new(p0 + bitan * c_hw)
            v1l = bm.verts.new(p1 - bitan * (c_hw * 0.9))
            v1r = bm.verts.new(p1 + bitan * (c_hw * 0.9))
            v2l = bm.verts.new(p2 - bitan * (c_hw * 0.45))
            v2r = bm.verts.new(p2 + bitan * (c_hw * 0.45))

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


def add_ribbon_to_bm(bm, uv_lay, pts, normals, half_widths, camber=0.0018):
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
        vm = bm.verts.new(p + nrm * camber * (1.0 - 0.5 * (i / max(1, n - 1))))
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


def push_outside_head(pt, bvh, ez, clearance=0.0025):
    near_p, near_n, _, _ = bvh.find_nearest(pt)
    if near_p is not None:
        out_dir = near_p - Vector((0.0, -0.02, ez))
        if near_n.dot(out_dir) < 0:
            near_n = -near_n
        signed_d = (pt - near_p).dot(near_n)
        if signed_d < clearance:
            pt = near_p + near_n * clearance
    return pt, near_n


def build_volumetric_hair_v4(body, bvh, gender, style, col, prefix, hair_mat, scalp_srgb, seed=107):
    ez = 1.6771 if gender == "male" else 1.5344
    top_z = 1.798 if gender == "male" else 1.641
    head_center = Vector((0.0, -0.020, ez + 0.025))

    bm_cap = bmesh.new()
    bm_cap.from_mesh(body.data)
    hl_front_z = (ez + 0.064) if gender == "male" else (ez + 0.056)
    del_faces = []
    for f in bm_cap.faces:
        c = f.calc_center_median()
        ax = abs(c.x)
        in_front_forehead = (c.y < -0.055) and (c.z < hl_front_z + 0.010 * (ax / 0.07) ** 2)
        in_side_ear_face = (c.y < -0.018) and (c.z < ez + 0.042)
        below_nape = c.z < (ez - 0.055)
        if in_front_forehead or in_side_ear_face or below_nape:
            del_faces.append(f)
    bmesh.ops.delete(bm_cap, geom=del_faces, context='FACES')
    for v in bm_cap.verts:
        v.co += v.normal * 0.0028
    scalp_mat = make_pbr_mat(f"{prefix}_ScalpMat", [c * 0.85 for c in scalp_srgb], roughness=0.92)
    scalp_obj = link_mesh_obj(f"{prefix}_ScalpUnder", bm_cap, col, scalp_mat)
    bm_cap.free()

    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    rng = np.random.default_rng(seed)

    part_x = -0.036 if style in ("sleek_side_part", "swept_wavy") else (-0.012 if style == "parisian_bob" else 0.0)

    def spawn_strand(root_query, target_end, lift_mm, hw_base, n_segs=7, curl_in=0.0, snap_end=True, end_clearance=0.0055):
        rp, rn, _, _ = bvh.find_nearest(root_query)
        if rp is None:
            return
        if rn.dot(rp - head_center) < 0:
            rn = -rn
        p0 = rp - rn * 0.0005

        if snap_end:
            ep, en, _, _ = bvh.find_nearest(target_end)
            if ep is not None:
                if en.dot(ep - head_center) < 0:
                    en = -en
                target_end = ep + en * end_clearance

        flow_vec = target_end - p0
        p1 = p0 + rn * lift_mm + Vector((0.0, 0.0, lift_mm * 0.45)) + flow_vec * 0.24
        p2 = p0 + rn * (lift_mm * 0.55) + flow_vec * 0.66
        p3 = target_end

        pts, nrms, hws = [], [], []
        for si in range(n_segs):
            s = si / (n_segs - 1.0)
            ms = 1.0 - s
            pt = (ms ** 3) * p0 + 3 * (ms ** 2) * s * p1 + 3 * ms * (s ** 2) * p2 + (s ** 3) * p3
            if s > 0.01:
                clear = 0.0024 + lift_mm * 0.38 * math.sin(s * math.pi) - curl_in * (s ** 2)
                pt, n_out = push_outside_head(pt, bvh, ez, max(0.0016, clear))
            else:
                n_out = rn
            pts.append(pt)
            nrms.append(n_out)
            taper = (0.90 + 0.18 * math.sin(s * math.pi)) * (1.0 - 0.50 * (s ** 2.1))
            hws.append(hw_base * taper)

        add_ribbon_to_bm(bm, uv_lay, pts, nrms, hws, camber=0.0020)

    if gender == "male":
        # A. Frontal hairline & Crown sweep (snapped cleanly to crown surface so zero sticking-out horns!)
        for layer_idx, (lift_b, hw_b, count) in enumerate([(0.007, 0.014, 28), (0.012, 0.0115, 32), (0.016, 0.009, 24)]):
            for i in range(count):
                u = -1.0 + 2.0 * (i / max(1, count - 1)) + rng.uniform(-0.035, 0.035)
                rx = u * 0.068
                rz = (ez + 0.054) + 0.007 * math.cos(u * math.pi * 1.1) + layer_idx * 0.004 + rng.uniform(-0.002, 0.007)
                ry = -0.145 + 0.046 * (u * u) + rng.uniform(-0.004, 0.018)
                if style == "slicked_back":
                    ex_end = rx * 0.85
                else:
                    side_dir = 1.0 if rx >= part_x else -1.0
                    # Clamp ex_end strictly within skull width +-0.078!
                    ex_end = float(np.clip(rx + side_dir * rng.uniform(0.018, 0.038) * (1.0 if rx >= part_x else 0.40), -0.076, 0.076))
                ey_end = ry + rng.uniform(0.115, 0.165)
                ez_end = top_z - rng.uniform(0.004, 0.035)
                spawn_strand(Vector((rx, ry, rz)), Vector((ex_end, ey_end, ez_end)), lift_b + (0.003 if style == "swept_wavy" else 0.0), hw_b, n_segs=7, snap_end=True, end_clearance=0.0065 + layer_idx * 0.002)

        # B. Side temples & over-ear classic tapered gentleman sweep (84 ribbons covering 100% of side scalp!)
        for side in (-1.0, 1.0):
            for layer_idx, (lift_s, hw_s, n_s) in enumerate([(0.0045, 0.013, 22), (0.008, 0.010, 20)]):
                for i in range(n_s):
                    t = i / max(1, n_s - 1)
                    ry = -0.110 + t * 0.145 + rng.uniform(-0.005, 0.005)
                    rz = (ez + 0.022) + 0.052 * math.sin(t * 1.25 + 0.25) + rng.uniform(-0.006, 0.014)
                    rx = side * 0.095
                    end_y = ry + rng.uniform(0.068, 0.098)
                    end_z = rz - rng.uniform(0.018, 0.042)
                    end_x = side * 0.086
                    spawn_strand(Vector((rx, ry, rz)), Vector((end_x, end_y, end_z)), lift_s, hw_s, n_segs=6, snap_end=True, end_clearance=0.005 + layer_idx * 0.002)

        # C. Back Crown & Tapered Nape
        for i in range(82):
            ang = rng.uniform(-1.32, 1.32)
            z_band = rng.uniform(ez - 0.025, top_z - 0.004)
            rq = Vector((math.sin(ang) * 0.10, math.cos(ang) * 0.11, z_band))
            end_z = max(ez - 0.072, z_band - rng.uniform(0.065, 0.105))
            end_q = Vector((math.sin(ang) * 0.082, math.cos(ang) * 0.095 + 0.015, end_z))
            spawn_strand(rq, end_q, rng.uniform(0.0045, 0.0095), rng.uniform(0.010, 0.014), n_segs=6, snap_end=True, end_clearance=0.0055)

    else:
        # Elegant Parisian Couture Updo ("french_chignon") or Sleek Jaw-Length Bob ("parisian_bob")
        # Front curtain locks sweep LATERALLY from the part parallel along the forehead hairline to the temples (zero perpendicular ribbon root tabs!)
        for side in (-1.0, 1.0):
            for layer_idx, (lift_f, hw_f, n_f) in enumerate([(0.0055, 0.0130, 26), (0.0095, 0.0108, 26), (0.0130, 0.0082, 18)]):
                for i in range(n_f):
                    t = i / max(1, n_f - 1)
                    # Roots cluster along the crown part line (x near part_x, y from front hairline -0.132 back to crown +0.02)
                    rx = part_x + side * (0.002 + 0.018 * (t ** 1.4))
                    ry = -0.132 + t * 0.145 + rng.uniform(-0.005, 0.008)
                    rz = (ez + 0.056) + 0.048 * math.sin(min(1.0, t * 1.15) * math.pi * 0.65) + layer_idx * 0.002

                    if style == "parisian_bob":
                        end_x = side * (0.084 + 0.006 * math.sin(t * 2.0))
                        end_y = -0.092 + t * 0.125 + rng.uniform(-0.006, 0.010)
                        end_z = ez - rng.uniform(0.082, 0.102)
                        spawn_strand(Vector((rx, ry, rz)), Vector((end_x, end_y, end_z)), lift_f + 0.005, hw_f, n_segs=8, curl_in=0.003, snap_end=False)
                    else:
                        # Sweeps laterally across temple above eyebrow/ear and curves back into low French chignon!
                        via_temple_y = -0.045 + t * 0.135
                        end_x = side * rng.uniform(0.048, 0.078)
                        end_y = max(0.045, via_temple_y + 0.085)
                        end_z = ez - rng.uniform(0.010, 0.042)
                        spawn_strand(Vector((rx, ry, rz)), Vector((end_x, end_y, end_z)), lift_f + 0.003, hw_f, n_segs=8, snap_end=True, end_clearance=0.0065 + layer_idx * 0.002)

            # Dedicated Side-Temple & Over-Ear Sweep (eliminates bare white temples above ears 100%!)
            for i in range(26):
                t = i / 25.0
                rq = Vector((side * (0.045 + 0.040 * min(1.0, t * 1.5)), -0.118 + t * 0.125, ez + 0.036 - 0.016 * t))
                if style == "parisian_bob":
                    eq = Vector((side * 0.084, -0.075 + t * 0.115, ez - 0.092 + rng.uniform(-0.006, 0.006)))
                    spawn_strand(rq, eq, 0.006, 0.0125, n_segs=7, snap_end=False)
                else:
                    eq = Vector((side * 0.044, 0.094, ez - 0.022 + rng.uniform(-0.015, 0.015)))
                    spawn_strand(rq, eq, 0.006, 0.0125, n_segs=7, snap_end=True, end_clearance=0.006)

        for i in range(90):
            ang = rng.uniform(-1.48, 1.48)
            z_band = rng.uniform(ez + 0.002, top_z)
            rq = Vector((math.sin(ang) * 0.095, math.cos(ang) * 0.105, z_band))
            if style == "parisian_bob":
                end_q = Vector((math.sin(ang) * 0.086, math.cos(ang) * 0.096, ez - rng.uniform(0.085, 0.104)))
                spawn_strand(rq, end_q, rng.uniform(0.006, 0.011), rng.uniform(0.010, 0.014), n_segs=7, snap_end=False)
            else:
                end_q = Vector((math.sin(ang) * 0.034, 0.098, ez - 0.024 + rng.uniform(-0.018, 0.018)))
                spawn_strand(rq, end_q, rng.uniform(0.006, 0.011), rng.uniform(0.010, 0.014), n_segs=7, snap_end=True, end_clearance=0.006)

        if style != "parisian_bob":
            bun_c = Vector((0.0, 0.096, ez - 0.022))
            for bi in range(38):
                phi0 = (bi / 38.0) * 2.0 * math.pi
                phi1 = phi0 + rng.uniform(1.6, 2.4)
                r_bun = rng.uniform(0.032, 0.044)
                pts_b, nrms_b, hws_b = [], [], []
                for si in range(6):
                    s = si / 5.0
                    ph = phi0 + (phi1 - phi0) * s
                    swirl_y = 0.018 * math.sin(ph * 1.5 + bi)
                    pt = bun_c + Vector((math.cos(ph) * r_bun, 0.016 + abs(swirl_y), math.sin(ph) * r_bun * 0.88))
                    n_b = (pt - bun_c).normalized()
                    pts_b.append(pt)
                    nrms_b.append(n_b)
                    hws_b.append(0.011 * (1.0 - 0.35 * s))
                add_ribbon_to_bm(bm, uv_lay, pts_b, nrms_b, hws_b, camber=0.0022)

    hair_obj = link_mesh_obj(f"{prefix}_HairGroom", bm, col, hair_mat)
    bm.free()
    return hair_obj, scalp_obj


def add_sculpted_beard_cards(bvh, col, prefix, hair_mat, fullness=1.0, seed=333):
    """Adds short, dense 3D tapered beard & mustache micro-cards hugging jawline, chin & upper lip."""
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    rng = np.random.default_rng(seed)

    # 1. Mustache cards along upper lip (z = 1.616..1.627, |x| <= 0.026)
    for side in (-1.0, 1.0):
        for i in range(14):
            t = i / 13.0
            mx = side * (0.002 + t * 0.024)
            mz = 1.624 - 0.005 * (t ** 1.4) + rng.uniform(-0.0015, 0.0015)
            hit, nrm, _, _ = bvh.ray_cast(Vector((mx, -0.22, mz)), Vector((0.0, 1.0, 0.0)), 0.14)
            if not hit:
                continue
            if nrm.y > 0:
                nrm = -nrm
            tan = Vector((side * (0.25 + 0.45 * t), -0.15, -0.92)).normalized()
            tan = (tan - nrm * tan.dot(nrm)).normalized()
            bitan = nrm.cross(tan).normalized()
            clen = 0.0095 * fullness * (1.0 - 0.25 * t)
            chw = 0.0030
            p0 = hit + nrm * 0.0004
            p1 = hit + nrm * 0.0012 + tan * (clen * 0.5)
            p2 = hit + nrm * 0.0008 + tan * clen
            v0l, v0r = bm.verts.new(p0 - bitan * chw), bm.verts.new(p0 + bitan * chw)
            v1l, v1r = bm.verts.new(p1 - bitan * (chw * 0.85)), bm.verts.new(p1 + bitan * (chw * 0.85))
            v2l, v2r = bm.verts.new(p2 - bitan * (chw * 0.4)), bm.verts.new(p2 + bitan * (chw * 0.4))
            for (a, b, c, d, v0, v1) in [(v0l, v0r, v1r, v1l, 0.05, 0.52), (v1l, v1r, v2r, v2l, 0.52, 0.98)]:
                f = bm.faces.new((a, b, c, d))
                for lp, uv in zip(f.loops, [(0.12, v0), (0.88, v0), (0.88, v1), (0.12, v1)]):
                    lp[uv_lay].uv = uv

    # 2. Chin & Jawline short tailored beard cards (110 micro-cards)
    for i in range(115):
        ang = rng.uniform(-1.25, 1.25)
        zb = rng.uniform(1.552, 1.602)
        # Exclude lower lip center vermilion!
        qx = math.sin(ang) * 0.085
        qy = -math.cos(ang) * 0.145 - 0.02
        if abs(qx) < 0.024 and zb > 1.594:
            continue
        if abs(qx) > 0.035 and zb > 1.605:
            pass
        ray_o = Vector((qx * 1.4, qy * 1.4, zb))
        ray_d = (Vector((0.0, -0.06, zb)) - ray_o).normalized()
        hit, nrm, _, _ = bvh.ray_cast(ray_o, ray_d, 0.20)
        if not hit or hit.y > -0.045:
            continue
        if nrm.dot(ray_d) > 0:
            nrm = -nrm
        tan = Vector((-hit.x * 0.25, -0.25, -0.92)).normalized()
        tan = (tan - nrm * tan.dot(nrm)).normalized()
        bitan = nrm.cross(tan).normalized()
        clen = rng.uniform(0.0105, 0.0155) * fullness
        chw = rng.uniform(0.0065, 0.0092)
        p0 = hit + nrm * 0.0004
        p1 = hit + nrm * 0.0018 + tan * (clen * 0.52)
        p2 = hit + nrm * 0.0012 + tan * clen
        v0l, v0r = bm.verts.new(p0 - bitan * chw), bm.verts.new(p0 + bitan * chw)
        v1l, v1r = bm.verts.new(p1 - bitan * (chw * 0.85)), bm.verts.new(p1 + bitan * (chw * 0.85))
        v2l, v2r = bm.verts.new(p2 - bitan * (chw * 0.42)), bm.verts.new(p2 + bitan * (chw * 0.42))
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


def add_luxury_spectacles(bvh, col, prefix):
    """24K Gold Wireframe Spectacles with nose bridge, nose pads & temple arms (Viktor & Chen)."""
    gold_mat = make_pbr_mat(f"{prefix}_SpecGoldMat", [0.95, 0.78, 0.36], roughness=0.16, metallic=1.0)
    lens_mat = make_pbr_mat(f"{prefix}_SpecLensMat", [0.12, 0.16, 0.20], roughness=0.05, metallic=0.05, alpha=0.22)

    ez, ey, ex = 1.6771, -0.1156, 0.0315
    rim_y = ey - 0.0255

    bm = bmesh.new()
    # Left & Right octagonal/oval luxury rims + subtle tinted lenses
    n_seg = 24
    rx, rz = 0.0215, 0.0155
    tube_r = 0.0011

    for side in (-1.0, 1.0):
        cx = side * (ex + 0.0015)
        cz = ez - 0.0015
        ring_centers = []
        for i in range(n_seg):
            a = (i / float(n_seg)) * 2.0 * math.pi
            # Slightly flattened top brow-bar rectangle-oval silhouette
            pz = cz + rz * math.sin(a) * (0.88 if math.sin(a) > 0 else 1.02)
            px = cx + rx * math.cos(a)
            ring_centers.append(Vector((px, rim_y, pz)))

        # Tube sweep along ring_centers
        loops_v = []
        for i in range(n_seg):
            p = ring_centers[i]
            tan = (ring_centers[(i + 1) % n_seg] - ring_centers[(i - 1) % n_seg]).normalized()
            n1 = Vector((0, 1, 0))
            n2 = tan.cross(n1).normalized()
            lv = [bm.verts.new(p + (n1 * math.cos(k * math.pi / 3.0) + n2 * math.sin(k * math.pi / 3.0)) * tube_r) for k in range(6)]
            loops_v.append(lv)
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            for k in range(6):
                nk = (k + 1) % 6
                f = bm.faces.new((loops_v[i][k], loops_v[ni][k], loops_v[ni][nk], loops_v[i][nk]))
                f.material_index = 0

        # Thin lens disc
        lens_verts = [bm.verts.new(p + Vector((0, 0.0003, 0))) for p in ring_centers]
        fl = bm.faces.new(lens_verts)
        fl.material_index = 1

        # Temple arm extending from outer hinge back over ear!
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

    # Arched gold nose bridge connecting left and right rims
    br_pts = [Vector((-0.0115 + 0.023 * (i / 6.0), rim_y - 0.0025 * math.sin((i / 6.0) * math.pi), ez + 0.0035 + 0.003 * math.sin((i / 6.0) * math.pi))) for i in range(7)]
    br_loops = []
    for pi, p in enumerate(br_pts):
        n1 = Vector((0, 1, 0))
        n2 = Vector((0, 0, 1))
        br_loops.append([bm.verts.new(p + (n1 * math.cos(k * math.pi / 2.0) + n2 * math.sin(k * math.pi / 2.0)) * 0.0010) for k in range(4)])
    for pi in range(len(br_loops) - 1):
        for k in range(4):
            nk = (k + 1) % 4
            f = bm.faces.new((br_loops[pi][k], br_loops[pi + 1][k], br_loops[pi + 1][nk], br_loops[pi][nk]))
            f.material_index = 0

    spec_obj = link_mesh_obj(f"{prefix}_Spectacles", bm, col, gold_mat)
    spec_obj.data.materials.append(lens_mat)
    bm.free()
    return spec_obj


def build_tailored_menswear_v4(body, col, prefix, style_cfg, fabric_norm, include_lower=False):
    shirt_mat = make_pbr_mat(f"{prefix}_ShirtMat", style_cfg.get("shirt_srgb", [0.95, 0.94, 0.92]), roughness=0.58, normal_img=fabric_norm, normal_scale=28.0, normal_strength=0.10)
    suit_mat = make_pbr_mat(f"{prefix}_SuitMat", style_cfg["suit_srgb"], roughness=style_cfg.get("suit_rough", 0.68), normal_img=fabric_norm, normal_scale=22.0, normal_strength=0.22, sheen=0.25)
    lapel_mat = make_pbr_mat(f"{prefix}_LapelMat", style_cfg.get("lapel_srgb", [0.06, 0.06, 0.07]), roughness=0.26, sheen=0.15)
    tie_mat = make_pbr_mat(f"{prefix}_TieMat", style_cfg["tie_srgb"], roughness=0.30, normal_img=fabric_norm, normal_scale=32.0, normal_strength=0.12)

    # Dress Shirt Torso + Authentic French Wrist Cuffs (around wrist x=+-0.38..0.41, z=0.96..1.01)
    bm_sh = bmesh.new()
    bm_sh.from_mesh(body.data)
    del_sh = []
    for f in bm_sh.faces:
        c = f.calc_center_median()
        ax = abs(c.x)
        in_chest_bib = (1.04 <= c.z <= 1.512 and ax <= 0.24)
        in_wrist_cuff = (0.952 <= c.z <= 1.025 and 0.365 <= ax <= 0.418)
        if not (in_chest_bib or in_wrist_cuff):
            del_sh.append(f)
    bmesh.ops.delete(bm_sh, geom=del_sh, context='FACES')
    g_all = list(bm_sh.verts) + list(bm_sh.edges) + list(bm_sh.faces)
    bmesh.ops.bisect_plane(bm_sh, geom=g_all, plane_co=Vector((0, 0, 1.498)), plane_no=Vector((0, 0, 1)), clear_outer=True)
    for v in bm_sh.verts:
        v.co += v.normal * 0.0040
    smooth_boundary_loops(bm_sh, iterations=12, factor=0.55)
    shirt_obj = link_mesh_obj(f"{prefix}_Shirt", bm_sh, col, shirt_mat)
    bm_sh.free()
    sw = shirt_obj.modifiers.new("Smooth", 'CORRECTIVE_SMOOTH')
    sw.iterations = 6
    sol_sh = shirt_obj.modifiers.new("Solid", 'SOLIDIFY')
    sol_sh.thickness = 0.0022
    apply_all_mods(shirt_obj)

    shirt_bvh = build_bvh_from_obj(shirt_obj)
    body_bvh = build_bvh_from_obj(body)

    # 2. 360° Turndown Spread Dress-Shirt Collar
    bm_col = bmesh.new()
    n_ang = 38
    band_bot, band_top, leaf_bot = [], [], []
    is_bowtie = (style_cfg.get("neckwear", "tie") == "bowtie")
    for i in range(n_ang + 1):
        u = i / float(n_ang)
        th = (-math.pi + 0.11) + u * (2.0 * math.pi - 0.22)
        dx = math.sin(th)
        dy = math.cos(th)
        z_band_b = 1.492 + 0.012 * (0.5 + 0.5 * dy)
        z_band_t = z_band_b + 0.036

        axis_b = Vector((0.0, -0.046, z_band_b))
        axis_t = Vector((0.0, -0.048, z_band_t))
        ray_dir = Vector((-dx, -dy, 0.0)).normalized()
        hit_b, _, _, _ = body_bvh.ray_cast(axis_b - ray_dir * 0.16, ray_dir, 0.15)
        hit_t, _, _, _ = body_bvh.ray_cast(axis_t - ray_dir * 0.16, ray_dir, 0.15)
        p_b = (hit_b if hit_b else (axis_b - ray_dir * 0.062)) - ray_dir * 0.0038
        p_t = (hit_t if hit_t else (axis_t - ray_dir * 0.060)) - ray_dir * 0.0044

        frontness = max(0.0, -dy)
        wing_peak = math.exp(-((abs(th) - (math.pi - 0.42)) / 0.26) ** 2)
        # Authentic Tuxedo Wing-Collar has compact tucked collar points behind the butterfly bowtie!
        if is_bowtie:
            drop = 0.022 + 0.008 * wing_peak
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

    # 3. Silk Necktie OR Silk Butterfly Bowtie
    neckwear_objs = []
    if style_cfg.get("neckwear", "tie") == "bowtie":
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
                px = u * 0.052
                pz = bz + v * half_h
                py = by + wing_y_off + pleat + 0.0025 * (v * v)
                col_v.append(bm_bt.verts.new(Vector((px, py, pz))))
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
            row_v = [
                bm_tie.verts.new(Vector((-kw, ky_back, kz))),
                bm_tie.verts.new(Vector((-kw * 0.72, ky_front, kz))),
                bm_tie.verts.new(Vector((0.0, ky_front - 0.0018, kz))),
                bm_tie.verts.new(Vector((kw * 0.72, ky_front, kz))),
                bm_tie.verts.new(Vector((kw, ky_back, kz))),
            ]
            knot_rows.append(row_v)
        for ir in range(6):
            for ic in range(4):
                bm_tie.faces.new((knot_rows[ir][ic], knot_rows[ir][ic + 1], knot_rows[ir + 1][ic + 1], knot_rows[ir + 1][ic]))
        bm_tie.faces.new(knot_rows[0])

        blade_rows = []
        n_br = 22
        for ir in range(n_br):
            t = ir / (n_br - 1.0)
            bz = 1.466 - t * 0.285
            if t < 0.88:
                hw = 0.0105 + 0.0235 * (t / 0.88) ** 0.85
            else:
                hw = max(0.0015, 0.0340 * (1.0 - (t - 0.88) / 0.12))
            row_v = []
            for uc in (-1.0, -0.5, 0.0, 0.5, 1.0):
                px = uc * hw
                sh_h, _, _, _ = shirt_bvh.ray_cast(Vector((px, -0.35, bz)), Vector((0.0, 1.0, 0.0)), 0.35)
                base_y = sh_h.y if sh_h else -0.145
                camber = 0.0024 * (1.0 - uc * uc)
                py = base_y - 0.0042 - camber
                row_v.append(bm_tie.verts.new(Vector((px, py, bz))))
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

    # 4. Savile Row Suit / Tuxedo Jacket (sleeves extend cleanly down to wrist cuff z=0.985, |x|=0.402!)
    bm_jk = bmesh.new()
    bm_jk.from_mesh(body.data)
    del_jk = []
    for f in bm_jk.faces:
        c = f.calc_center_median()
        is_hand = (abs(c.x) > 0.385 and c.z < 0.985)
        neck_r = math.hypot(c.x, c.y + 0.046)
        is_head_or_neck = (c.z > 1.535) or (c.z > 1.482 and neck_r < 0.068)
        if c.z < 0.85 or is_head_or_neck or is_hand:
            del_jk.append(f)
    bmesh.ops.delete(bm_jk, geom=del_jk, context='FACES')

    for v in bm_jk.verts:
        sleeve_t = float(smoothstep_np(0.18, 0.39, abs(v.co.x)))
        neck_prox = float(smoothstep_np(0.12, 0.068, math.hypot(v.co.x, v.co.y + 0.046)) * smoothstep_np(1.45, 1.50, v.co.z))
        off = 0.0125 * (1.0 - 0.42 * sleeve_t) * (1.0 - 0.48 * neck_prox)
        v.co += v.normal * off
        sp = math.exp(-(((abs(v.co.x) - 0.195) / 0.045) ** 2 + ((v.co.z - 1.445) / 0.040) ** 2))
        v.co.z += 0.0055 * sp

    # Relax naked muscle/abs/navel AND deltoid-bicep grooves so suit drapes like structured Savile Row wool!
    smooth_all = [v for v in bm_jk.verts if v.co.z < 1.44]
    for _ in range(20):
        bmesh.ops.smooth_vert(bm_jk, verts=smooth_all, factor=0.55, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    for v in smooth_all:
        v.co += v.normal * 0.0042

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

    jacket_obj = link_mesh_obj(f"{prefix}_Jacket", bm_jk, col, suit_mat)
    bm_jk.free()
    cs_jk = jacket_obj.modifiers.new("Smooth", 'CORRECTIVE_SMOOTH')
    cs_jk.iterations = 5
    sol_jk = jacket_obj.modifiers.new("Solid", 'SOLIDIFY')
    sol_jk.thickness = 0.0038
    sol_jk.offset = 1.0
    sub_jk = jacket_obj.modifiers.new("Sub", 'SUBSURF')
    sub_jk.levels = 1
    apply_all_mods(jacket_obj)

    jk_bvh = build_bvh_from_obj(jacket_obj)

    # 5. 3D Folded Satin Peak Lapels (terminating cleanly at z=1.462 below shirt collar wings, snapped via find_nearest so zero fallback kinks!)
    bm_lp = bmesh.new()
    for side in (-1.0, 1.0):
        n_lr = 18
        inner_v, outer_v = [], []
        for ir in range(n_lr):
            t = ir / (n_lr - 1.0)
            lz = z_btn + 0.006 + t * (1.460 - z_btn - 0.006)
            x_in = side * (slope * (lz - z_btn) + 0.002)
            if t <= 0.84:
                w_lap = 0.006 + 0.044 * math.sin((t / 0.84) * math.pi * 0.56)
            else:
                u_g = (t - 0.84) / 0.16
                w_lap = 0.047 * (1.0 - 0.58 * u_g)
            x_out = x_in + side * w_lap

            h_in, _, _, _ = jk_bvh.ray_cast(Vector((x_in, -0.38, lz)), Vector((0.0, 1.0, 0.0)), 0.36)
            if h_in is None:
                h_in, _, _, _ = jk_bvh.find_nearest(Vector((x_in, -0.13, lz)))
            h_out, _, _, _ = jk_bvh.ray_cast(Vector((x_out, -0.38, lz)), Vector((0.0, 1.0, 0.0)), 0.36)
            if h_out is None:
                h_out, _, _, _ = jk_bvh.find_nearest(Vector((x_out, -0.12, lz)))
            y_in = h_in.y - 0.0026
            y_out = h_out.y - 0.0036
            inner_v.append(bm_lp.verts.new(Vector((x_in, y_in, lz))))
            outer_v.append(bm_lp.verts.new(Vector((x_out, y_out, lz))))
        for ir in range(n_lr - 1):
            if side > 0:
                bm_lp.faces.new((inner_v[ir], outer_v[ir], outer_v[ir + 1], inner_v[ir + 1]))
            else:
                bm_lp.faces.new((outer_v[ir], inner_v[ir], inner_v[ir + 1], outer_v[ir + 1]))

    # Continuous 3D Rolled Back-Neck Suit Collar wrapping strictly BEHIND the white shirt collar wings!
    n_nc = 20
    nc_in, nc_out = [], []
    for i in range(n_nc + 1):
        u = i / float(n_nc)
        # Strictly behind neck sides (-pi + 1.25 .. +pi - 1.25 -> y > -0.062) so zero black tabs ever touch front white collar wings!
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
    pverts = [bm_ps.verts.new(Vector((ps_cx + dx, ps_y + abs(dx) * 0.15, ps_cz + dz))) for dx, dz in ps_pts]
    bm_ps.faces.new(pverts)
    ps_mat = make_pbr_mat(f"{prefix}_PocketSqMat", style_cfg.get("pocketsq_srgb", [0.96, 0.95, 0.92]), roughness=0.35)
    ps_obj = link_mesh_obj(f"{prefix}_PocketSquare", bm_ps, col, ps_mat)
    bm_ps.free()
    sol_ps = ps_obj.modifiers.new("Solid", 'SOLIDIFY')
    sol_ps.thickness = 0.0018
    apply_all_mods(ps_obj)

    out_objs = [shirt_obj, collar_obj, jacket_obj, lapel_obj, ps_obj] + neckwear_objs

    if include_lower:
        # Tailored Wool Trousers (strictly |x| < 0.215 so A-pose hands at |x|>0.38 are NEVER included!)
        trouser_mat = make_pbr_mat(f"{prefix}_TrouserMat", style_cfg.get("trouser_srgb", style_cfg["suit_srgb"]), roughness=0.70, normal_img=fabric_norm, normal_scale=22.0, normal_strength=0.20)
        bm_tr = bmesh.new()
        bm_tr.from_mesh(body.data)
        del_tr = [f for f in bm_tr.faces if (f.calc_center_median().z > 0.95 or f.calc_center_median().z < 0.078 or abs(f.calc_center_median().x) > 0.215)]
        bmesh.ops.delete(bm_tr, geom=del_tr, context='FACES')
        for v in bm_tr.verts:
            ank = float(smoothstep_np(0.48, 0.08, v.co.z))
            v.co += v.normal * (0.0090 + 0.0105 * ank)
        for _ in range(14):
            bmesh.ops.smooth_vert(bm_tr, verts=list(bm_tr.verts), factor=0.50, use_axis_x=True, use_axis_y=True, use_axis_z=False)
        for v in bm_tr.verts:
            v.co += v.normal * 0.0025
        g_all = list(bm_tr.verts) + list(bm_tr.edges) + list(bm_tr.faces)
        bmesh.ops.bisect_plane(bm_tr, geom=g_all, plane_co=Vector((0, 0, 0.082)), plane_no=Vector((0, 0, -1)), clear_outer=True)
        smooth_boundary_loops(bm_tr, iterations=10, factor=0.5)
        tr_obj = link_mesh_obj(f"{prefix}_Trousers", bm_tr, col, trouser_mat)
        bm_tr.free()
        sol_tr = tr_obj.modifiers.new("Solid", 'SOLIDIFY')
        sol_tr.thickness = 0.003
        apply_all_mods(tr_obj)

        shoe_mat = make_pbr_mat(f"{prefix}_OxfordShoeMat", [0.05, 0.04, 0.04], roughness=0.20)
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
        out_objs.extend([tr_obj, shoe_obj])

    return out_objs


def build_couture_womenswear_v4(body, col, prefix, style_cfg, fabric_norm):
    gown_mat = make_pbr_mat(f"{prefix}_GownMat", style_cfg["gown_srgb"], roughness=style_cfg.get("gown_rough", 0.56), normal_img=fabric_norm, normal_scale=26.0, normal_strength=0.18, sheen=0.48)
    pearl_mat = make_pbr_mat(f"{prefix}_PearlMat", [0.97, 0.94, 0.89], roughness=0.16)
    gold_mat = make_pbr_mat(f"{prefix}_Gold24KMat", [0.95, 0.78, 0.36], roughness=0.16, metallic=1.0)

    # 1. Form-Fitted Couture Bodice (z = 0.86 .. 1.37, strictly |x| < 0.175 so bare arms/hands stay 100% uncovered!)
    bm_gw = bmesh.new()
    bm_gw.from_mesh(body.data)
    del_gw = [f for f in bm_gw.faces if (f.calc_center_median().z > 1.385 or f.calc_center_median().z < 0.855 or abs(f.calc_center_median().x) > 0.168)]
    bmesh.ops.delete(bm_gw, geom=del_gw, context='FACES')

    for v in bm_gw.verts:
        v.co += v.normal * 0.0055

    # Relax navel/belly hollow slightly for smooth couture silk/velvet bodice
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

    # 2. Continuous Flowing A-Line Couture Evening Skirt (z = 0.895 down to z = 0.085, bridging gracefully over both legs!)
    body_bvh = build_bvh_from_obj(body)
    bm_sk = bmesh.new()
    n_rings, n_seg = 24, 36
    rings = []
    for ir in range(n_rings):
        t = ir / (n_rings - 1.0) # 0 = high hip z=0.895, 1 = ankle gown hem z=0.085
        zr = 0.895 - t * 0.810
        # Waist/hip matches exact body cross-section at top, flaring smoothly into elegant pleated column evening skirt!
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
                # Start ray at radius 0.205m (strictly inside A-pose wrists at |x|=0.35m!) so skirt NEVER hits wrists!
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

    # Couture High-Heeled Evening Pumps on feet (z < 0.09)
    heel_mat = make_pbr_mat(f"{prefix}_EveningPumpMat", style_cfg["gown_srgb"], roughness=0.25)
    bm_hl = bmesh.new()
    bm_hl.from_mesh(body.data)
    del_hl = [f for f in bm_hl.faces if f.calc_center_median().z > 0.075]
    bmesh.ops.delete(bm_hl, geom=del_hl, context='FACES')
    for v in bm_hl.verts:
        v.co += v.normal * 0.0045
    pump_obj = link_mesh_obj(f"{prefix}_EveningPumps", bm_hl, col, heel_mat)
    bm_hl.free()
    cs_p = pump_obj.modifiers.new("Smooth", 'CORRECTIVE_SMOOTH')
    cs_p.iterations = 14
    apply_all_mods(pump_obj)

    body_bvh = build_bvh_from_obj(body)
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

    return [bodice_obj, skirt_obj, pump_obj, jewel_obj]


from mathutils import Euler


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


def create_humanoid_armature(gender, col, prefix):
    arm_data = bpy.data.armatures.new(f"{prefix}_ArmData")
    arm_obj = bpy.data.objects.new(f"{prefix}_Armature", arm_data)
    col.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones

    if gender == "male":
        j = {
            "pelvis_h": (0.0, -0.010, 0.905),
            "spine_h": (0.0, -0.012, 0.995),
            "chest_h": (0.0, -0.018, 1.210),
            "neck_h": (0.0, -0.028, 1.485),
            "head_h": (0.0, -0.036, 1.568),
            "head_t": (0.0, -0.036, 1.795),
            "clav_h": (0.035, -0.020, 1.445),
            "shld": (0.185, 0.015, 1.415),
            "elbow": (0.326, 0.010, 1.192),
            "wrist": (0.406, -0.056, 0.968),
            "hand_t": (0.434, -0.100, 0.805),
            "hip": (0.104, -0.012, 0.900),
            "knee": (0.116, -0.004, 0.515),
            "ankle": (0.132, 0.014, 0.105),
            "toe": (0.152, -0.165, 0.018),
        }
    else:
        j = {
            "pelvis_h": (0.0, -0.012, 0.835),
            "spine_h": (0.0, -0.015, 0.925),
            "chest_h": (0.0, -0.022, 1.115),
            "neck_h": (0.0, -0.028, 1.355),
            "head_h": (0.0, -0.038, 1.432),
            "head_t": (0.0, -0.038, 1.638),
            "clav_h": (0.032, -0.020, 1.325),
            "shld": (0.162, 0.012, 1.292),
            "elbow": (0.248, 0.014, 1.058),
            "wrist": (0.348, -0.042, 0.858),
            "hand_t": (0.408, -0.096, 0.710),
            "hip": (0.096, -0.012, 0.830),
            "knee": (0.110, 0.004, 0.452),
            "ankle": (0.126, 0.032, 0.080),
            "toe": (0.150, -0.115, 0.016),
        }

    def add_b(name, h, t, parent=None, connect=False):
        b = eb.new(name)
        b.head = Vector(h)
        b.tail = Vector(t)
        if parent:
            b.parent = parent
            b.use_connect = connect
        return b

    b_pelvis = add_b("Pelvis", j["pelvis_h"], j["spine_h"])
    b_spine = add_b("Spine", j["spine_h"], j["chest_h"], b_pelvis, True)
    b_chest = add_b("Chest", j["chest_h"], j["neck_h"], b_spine, True)
    b_neck = add_b("Neck", j["neck_h"], j["head_h"], b_chest, True)
    b_head = add_b("Head", j["head_h"], j["head_t"], b_neck, True)

    for tag, sx in [("L", 1.0), ("R", -1.0)]:
        def m(pt):
            return (pt[0] * sx, pt[1], pt[2])
        bc = add_b(f"Clavicle.{tag}", m(j["clav_h"]), m(j["shld"]), b_chest, False)
        bu = add_b(f"UpperArm.{tag}", m(j["shld"]), m(j["elbow"]), bc, True)
        bf = add_b(f"Forearm.{tag}", m(j["elbow"]), m(j["wrist"]), bu, True)
        add_b(f"Hand.{tag}", m(j["wrist"]), m(j["hand_t"]), bf, True)

        bt = add_b(f"Thigh.{tag}", m(j["hip"]), m(j["knee"]), b_pelvis, False)
        bs = add_b(f"Shin.{tag}", m(j["knee"]), m(j["ankle"]), bt, True)
        add_b(f"Foot.{tag}", m(j["ankle"]), m(j["toe"]), bs, True)

    bpy.ops.object.mode_set(mode='OBJECT')
    return arm_obj


def cull_hidden_body_skin(body, gender):
    """Removes unseen covered torso/pelvis/leg polygons while keeping generous overlap inside collars, sleeves, and necklines."""
    bm = bmesh.new()
    bm.from_mesh(body.data)
    del_f = []
    for f in bm.faces:
        c = f.calc_center_median()
        ax = abs(c.x)
        if gender == "male":
            # Keep Head & Neck (z > 1.44) and Hands & Lower Wrists (ax > 0.365 and z < 1.03)
            keep_head = (c.z > 1.435)
            keep_hand = (ax > 0.365 and c.z < 1.03)
            if not (keep_head or keep_hand):
                del_f.append(f)
        else:
            # Couture sleeveless V-neck gown: keep Head, Neck, V-Neck decolletage, Shoulders, Full Arms & Hands!
            # Cull covered bust cups (z < 1.28 and outside front V-neck wedge, |x| < 0.135) & covered waist/hips/legs so skin NEVER pokes through bodice!
            in_front_v_decolletage = (c.z > 1.165 and c.y < -0.02 and ax < 0.072 * max(0.0, (c.z - 1.155) / 0.21) + 0.018)
            in_head_neck_shoulders = (c.z > 1.325) or (ax > 0.125 and c.z > 0.66)
            if not (in_head_neck_shoulders or in_front_v_decolletage):
                del_f.append(f)
    bmesh.ops.delete(bm, geom=del_f, context='FACES')
    bm.to_mesh(body.data)
    body.data.update()
    bm.free()


def assign_analytical_humanoid_weights(obj, arm_obj, gender, is_skirt=False, no_arms=False):
    """
    100% deterministic C1-blended point-to-bone-segment skinning in NumPy.
    Never fails on oral cavities/sub-islands, evaluates the exact same smooth 3D spatial weight field
    on both Body and Garments (0% clothing poke-through), and prevents cross-limb weight bleed via anatomical gating.
    """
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

    # Strict ribcage/arm separator: lateral ribs reach |x|=0.205 at z=1.10..1.30, whereas arms have |x|>0.225 (below shoulder) or z>1.31 (at deltoid)!
    rib_max_x = 0.222 if gender == "male" else 0.188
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

        if bn in ("Clavicle.L", "UpperArm.L", "Forearm.L", "Hand.L"):
            if is_skirt or no_arms:
                gate = np.zeros_like(x)
            else:
                in_upper_shld = smoothstep_np(0.135, 0.195, x) * smoothstep_np(shoulder_z - 0.04, shoulder_z + 0.05, z)
                in_free_arm = smoothstep_np(rib_max_x - 0.005, rib_max_x + 0.040, x)
                # Forearm & Hand must NEVER pull on shoulder/ribcage vertices (x < 0.25)!
                if bn in ("Forearm.L", "Hand.L"):
                    gate = smoothstep_np(rib_max_x + 0.015, rib_max_x + 0.065, x)
                else:
                    gate = np.maximum(in_upper_shld, in_free_arm)
            sigma = 0.042 if "Hand" in bn else 0.052
        elif bn in ("Clavicle.R", "UpperArm.R", "Forearm.R", "Hand.R"):
            if is_skirt or no_arms:
                gate = np.zeros_like(x)
            else:
                in_upper_shld = smoothstep_np(-0.135, -0.195, x) * smoothstep_np(shoulder_z - 0.04, shoulder_z + 0.05, z)
                in_free_arm = smoothstep_np(rib_max_x - 0.005, rib_max_x + 0.040, ax) * smoothstep_np(0.0, -0.05, x)
                if bn in ("Forearm.R", "Hand.R"):
                    gate = smoothstep_np(rib_max_x + 0.015, rib_max_x + 0.065, ax) * smoothstep_np(0.0, -0.05, x)
                else:
                    gate = np.maximum(in_upper_shld, in_free_arm)
            sigma = 0.042 if "Hand" in bn else 0.052
        elif bn in ("Thigh.L", "Shin.L", "Foot.L"):
            if is_skirt or no_arms:
                gate = smoothstep_np(-0.12, 0.14, x) * smoothstep_np(hip_z + 0.06, hip_z - 0.06, z)
                sigma = 0.085 if is_skirt else 0.058
            else:
                gate = smoothstep_np(-0.022, 0.052, x) * smoothstep_np(hip_z + 0.07, hip_z - 0.06, z) * smoothstep_np(rib_max_x + 0.02, rib_max_x - 0.02, ax)
                sigma = 0.058
        elif bn in ("Thigh.R", "Shin.R", "Foot.R"):
            if is_skirt or no_arms:
                gate = smoothstep_np(0.12, -0.14, x) * smoothstep_np(hip_z + 0.06, hip_z - 0.06, z)
                sigma = 0.085 if is_skirt else 0.058
            else:
                gate = smoothstep_np(0.022, -0.052, x) * smoothstep_np(hip_z + 0.07, hip_z - 0.06, z) * smoothstep_np(rib_max_x + 0.02, rib_max_x - 0.02, ax)
                sigma = 0.058
        elif bn == "Head":
            if is_skirt:
                gate = np.zeros_like(x)
            else:
                neck_top = (1.535 if gender == "male" else 1.405)
                gate = smoothstep_np(neck_top - 0.045, neck_top + 0.035, z) * smoothstep_np(0.22, 0.14, ax)
            sigma = 0.055
        elif bn == "Neck":
            if is_skirt:
                gate = np.zeros_like(x)
            else:
                neck_mid = (1.495 if gender == "male" else 1.365)
                gate = smoothstep_np(neck_mid - 0.065, neck_mid - 0.005, z) * smoothstep_np(neck_mid + 0.095, neck_mid + 0.030, z) * smoothstep_np(0.22, 0.13, ax)
            sigma = 0.052
        else:
            # Pelvis, Spine, Chest own 100% of the ribcage & waist out to rib_max_x!
            arm_cut = 1.0 if (is_skirt or no_arms) else (1.0 - smoothstep_np(rib_max_x - 0.005, rib_max_x + 0.055, ax))
            leg_cut = smoothstep_np(hip_z - 0.14, hip_z - 0.01, z)
            gate = arm_cut * leg_cut
            sigma = 0.085 if is_skirt else 0.078

        weights[:, bi] = gate * np.power(d2 + sigma * sigma, -2.3)

    w_sum = np.sum(weights, axis=1, keepdims=True)
    # Fallback to Pelvis if any isolated vertex had zero gate
    zero_mask = (w_sum[:, 0] < 1e-12)
    if np.any(zero_mask):
        weights[zero_mask, 0] = 1.0
        w_sum = np.sum(weights, axis=1, keepdims=True)
    weights /= w_sum

    # Keep top 4 bone influences per vertex and assign fast
    top4_idx = np.argsort(weights, axis=1)[:, -4:]
    top4_w = np.take_along_axis(weights, top4_idx, axis=1)
    top4_w /= (np.sum(top4_w, axis=1, keepdims=True) + 1e-12)

    for bi, bn in enumerate(b_names):
        vg = vgroups[bn]
        mask_b = (top4_idx == bi)
        v_indices, slot_indices = np.where(mask_b)
        if len(v_indices) == 0:
            continue
        vals = top4_w[v_indices, slot_indices]
        for vi, vw in zip(v_indices.tolist(), vals.tolist()):
            if vw > 0.002:
                vg.add([vi], vw, 'REPLACE')

    am = obj.modifiers.new("Armature", 'ARMATURE')
    am.object = arm_obj


def skin_pose_and_build_r3f_rig(
    gender,
    col,
    prefix,
    body,
    rigid_head_objs,
    garment_objs,
    pose_mode="seated_vip",
    pose_cfg=None,
):
    pose_cfg = pose_cfg or {}
    arm_obj = create_humanoid_armature(gender, col, prefix)

    # 1. Cull hidden covered skin polygons FIRST (fast!), then evaluate identical 3D analytical bone field on Body & Garments!
    cull_hidden_body_skin(body, gender)
    assign_analytical_humanoid_weights(body, arm_obj, gender, is_skirt=False, no_arms=False)
    # Note: CoutureBodice MUST keep no_arms=False so its shoulder straps & bust move smoothly in unison with Clavicle/UpperArm!
    lower_or_neck_only_keys = ("CoutureSkirt", "Trousers", "OxfordShoes", "EveningPumps", "ShirtCollar", "SilkTie", "Bowtie", "PocketSquare", "Jewelry")
    for gobj in garment_objs:
        is_sk = ("CoutureSkirt" in gobj.name)
        no_a = any(k in gobj.name for k in lower_or_neck_only_keys)
        assign_analytical_humanoid_weights(gobj, arm_obj, gender, is_skirt=is_sk, no_arms=no_a)

    # 4. Pose Armature in Pose Mode
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='POSE')
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = 'XYZ'

    if pose_mode == "standing_dealer":
        # Upright Monte Carlo House Croupier poised behind chip rack, palms relaxed downward over dealing tray
        rotate_pbone_world(arm_obj, "Spine", rx_deg=-2.5)
        rotate_pbone_world(arm_obj, "Chest", rx_deg=-2.0)
        for tag, sx in [("L", 1.0), ("R", -1.0)]:
            rotate_pbone_world(arm_obj, f"UpperArm.{tag}", rx_deg=-10.0, ry_deg=sx * 24.0)
            rotate_pbone_world(arm_obj, f"Forearm.{tag}", rx_deg=-40.0, ry_deg=-sx * 52.0, rz_deg=-sx * 15.0)
            rotate_pbone_world(arm_obj, f"Hand.{tag}", rx_deg=-8.0, ry_deg=-sx * 16.0)
            rotate_pbone_world(arm_obj, f"Thigh.{tag}", ry_deg=-sx * 2.5)
            rotate_pbone_world(arm_obj, f"Foot.{tag}", ry_deg=sx * 2.5)
    else:
        # Seated VIP posture calibrated to vip_armchair.glb (cushion_top_z = 0.5225, armrests x=+-0.285, z=0.728)
        dz_pelvis = -0.325 if gender == "male" else -0.275
        dy_pelvis = 0.045
        translate_pbone_world(arm_obj, "Pelvis", dx=0.0, dy=dy_pelvis, dz=dz_pelvis)

        spine_lean = pose_cfg.get("spine_lean_deg", -3.0)
        head_tilt = pose_cfg.get("head_tilt_deg", 0.0)
        knee_spread = pose_cfg.get("knee_spread_deg", 7.5 if gender == "male" else 2.5)
        arm_inward_l = pose_cfg.get("arm_in_l", 7.0 if gender == "male" else 11.0)
        arm_inward_r = pose_cfg.get("arm_in_r", 9.0 if gender == "male" else 13.0)

        rotate_pbone_world(arm_obj, "Pelvis", rx_deg=4.0)
        rotate_pbone_world(arm_obj, "Spine", rx_deg=spine_lean * 0.5)
        rotate_pbone_world(arm_obj, "Chest", rx_deg=spine_lean * 0.5)
        rotate_pbone_world(arm_obj, "Head", rz_deg=head_tilt)

        for tag, sx in [("L", 1.0), ("R", -1.0)]:
            rotate_pbone_world(arm_obj, f"Thigh.{tag}", rx_deg=-86.0, rz_deg=sx * knee_spread)
            rotate_pbone_world(arm_obj, f"Shin.{tag}", rx_deg=83.0)
            rotate_pbone_world(arm_obj, f"Foot.{tag}", rx_deg=-1.0)

            # Forearms & palms rest touching the rolled leather Chesterfield armrests (z = 0.73m)!
            adduct = (18.5 if gender == "male" else 16.5)
            inw = arm_inward_l if tag == "L" else arm_inward_r
            rotate_pbone_world(arm_obj, f"UpperArm.{tag}", rx_deg=-13.0, ry_deg=sx * adduct)
            rotate_pbone_world(arm_obj, f"Forearm.{tag}", rx_deg=-42.0, ry_deg=-sx * 56.0, rz_deg=-sx * inw)
            rotate_pbone_world(arm_obj, f"Hand.{tag}", rx_deg=-4.0, ry_deg=-sx * 18.0)

    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()

    # Record posed joint world coordinates for R3F Pivots & rigid head transform!
    pb_spine = arm_obj.pose.bones["Spine"]
    pb_neck = arm_obj.pose.bones["Neck"]
    pb_head = arm_obj.pose.bones["Head"]

    waist_world = (arm_obj.matrix_world @ pb_spine.head).copy()
    neck_world = (arm_obj.matrix_world @ pb_neck.head).copy()
    head_delta = arm_obj.matrix_world @ pb_head.matrix @ pb_head.bone.matrix_local.inverted()

    # Transform rigid head objects (Eyes, Brows/Lashes, Hair, Scalp, Beard, Spectacles) by head_delta!
    for robj in rigid_head_objs:
        robj.matrix_world = head_delta @ robj.matrix_world

    # Bake Armature deformation into Body & Garments and remove Armature!
    body.parent = None
    body.matrix_world = Matrix.Identity(4)
    for m in list(body.modifiers):
        if m.type == 'ARMATURE':
            bpy.context.view_layer.objects.active = body
            for o in bpy.context.selected_objects:
                o.select_set(False)
            body.select_set(True)
            bpy.ops.object.modifier_apply(modifier=m.name)
    body.vertex_groups.clear()

    for gobj in garment_objs:
        for m in list(gobj.modifiers):
            if m.type == 'ARMATURE':
                bpy.context.view_layer.objects.active = gobj
                for o in bpy.context.selected_objects:
                    o.select_set(False)
                gobj.select_set(True)
                bpy.ops.object.modifier_apply(modifier=m.name)
        gobj.vertex_groups.clear()

    bpy.data.objects.remove(arm_obj, do_unlink=True)

    # Slight stature scaling for female (1.64m -> 1.72m couture stature) & snap shoe soles cleanly to z = 0.0!
    scale_f = pose_cfg.get("stature_scale", 1.048 if gender == "female" else 1.0)
    all_char_meshes = [body] + rigid_head_objs + garment_objs

    if abs(scale_f - 1.0) > 1e-4:
        S = Matrix.Scale(scale_f, 4)
        waist_world = S @ waist_world
        neck_world = S @ neck_world
        for mo in all_char_meshes:
            mo.matrix_world = S @ mo.matrix_world

    # Apply transforms on all meshes so vertices are in clean CharacterRoot world space, then snap feet min_z to 0.0!
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for mo in all_char_meshes:
        mo.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Measure shoe sole min_z ONLY from Shoes/Pumps so flowing evening gown hems never lift the character off the chair!
    shoe_objs = [mo for mo in all_char_meshes if ("Shoes" in mo.name or "Pumps" in mo.name)]
    ref_objs = shoe_objs if shoe_objs else all_char_meshes
    min_z = 999.0
    for mo in ref_objs:
        if len(mo.data.vertices) > 0:
            co = np.zeros(len(mo.data.vertices) * 3, dtype=np.float32)
            mo.data.vertices.foreach_get("co", co)
            min_z = min(min_z, float(co[2::3].min()))
    z_shift = -min_z if min_z < 50.0 else 0.0
    if abs(z_shift) > 1e-4:
        T = Matrix.Translation((0.0, 0.0, z_shift))
        waist_world.z += z_shift
        neck_world.z += z_shift
        for mo in all_char_meshes:
            mo.data.transform(T)
            mo.data.update()

    # Clamp any flowing CoutureSkirt bottom hem neatly to floor rug z >= 0.012
    for mo in all_char_meshes:
        if "CoutureSkirt" in mo.name and len(mo.data.vertices) > 0:
            co = np.zeros(len(mo.data.vertices) * 3, dtype=np.float32)
            mo.data.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            co[:, 2] = np.maximum(0.012, co[:, 2])
            mo.data.vertices.foreach_set("co", co.ravel())
            mo.data.update()

    # Separate Head+Neck polygons (material_index in (0, 2)) from Body into Head_Skin so Head_Pivot yaws cleanly!
    bm_full = bmesh.new()
    bm_full.from_mesh(body.data)
    bm_head = bm_full.copy()

    # In bm_head keep Head & Neck above neck_world.z - 0.018
    del_in_head = [f for f in bm_head.faces if not (f.material_index in (0, 2) and f.calc_center_median().z > neck_world.z - 0.018)]
    bmesh.ops.delete(bm_head, geom=del_in_head, context='FACES')

    # In bm_full keep slight 2cm overlap up to neck_world.z + 0.014 so neck rotation never opens a gap!
    del_in_body = [f for f in bm_full.faces if f.calc_center_median().z > neck_world.z + 0.014]
    bmesh.ops.delete(bm_full, geom=del_in_body, context='FACES')

    bm_full.to_mesh(body.data)
    body.data.update()
    bm_full.free()

    head_skin_obj = link_mesh_obj(f"{prefix}_HeadSkin", bm_head, col)
    for m in body.data.materials:
        head_skin_obj.data.materials.append(m)
    bm_head.free()

    # Build R3F Animation Hierarchy: CharacterRoot -> UpperBody_Pivot -> Head_Pivot
    root_empty = bpy.data.objects.new(f"{prefix}_Root", None)
    col.objects.link(root_empty)
    root_empty.location = (0.0, 0.0, 0.0)

    upper_piv = bpy.data.objects.new(f"UpperBody_Pivot_{prefix}", None)
    col.objects.link(upper_piv)
    upper_piv.parent = root_empty
    upper_piv.location = waist_world

    head_piv = bpy.data.objects.new(f"Head_Pivot_{prefix}", None)
    col.objects.link(head_piv)
    head_piv.parent = upper_piv
    head_piv.location = neck_world - waist_world

    bpy.context.view_layer.update()

    def parent_keep_world(child, parent_obj):
        mw = child.matrix_world.copy()
        child.parent = parent_obj
        child.matrix_parent_inverse = parent_obj.matrix_world.inverted()
        child.matrix_world = mw

    lower_keywords = ("Trousers", "OxfordShoes", "EveningPumps", "CoutureSkirt")
    for gobj in garment_objs:
        # Optimize heavy garment polycounts cleanly for WebGL 60fps & compact ~2.2MB GLBs
        if len(gobj.data.polygons) > 7500:
            dec = gobj.modifiers.new("OptDec", 'DECIMATE')
            dec.ratio = 0.38
            apply_all_mods(gobj)
        if any(k in gobj.name for k in lower_keywords):
            parent_keep_world(gobj, root_empty)
        else:
            parent_keep_world(gobj, upper_piv)

    if len(head_skin_obj.data.polygons) > 12000:
        dec_h = head_skin_obj.modifiers.new("OptHead", 'DECIMATE')
        dec_h.ratio = 0.55
        apply_all_mods(head_skin_obj)

    parent_keep_world(body, upper_piv)
    for hobj in [head_skin_obj] + rigid_head_objs:
        parent_keep_world(hobj, head_piv)

    bpy.context.view_layer.update()
    return root_empty, upper_piv, head_piv


def export_character_glb(col, glb_path):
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
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials='EXPORT',
    )


CHARACTER_SPECS = [
    {
        "id": "dealer",
        "glb": "dealer.glb",
        "gender": "male",
        "pose_mode": "standing_dealer",
        "morph": {"jaw_width": 0.001, "cheekbone": 0.002, "chin_proj": 0.002, "build": -0.05},
        "palette": {
            "skin_srgb": [0.80, 0.62, 0.52],
            "blush_srgb": [0.74, 0.36, 0.32],
            "blush": 0.24,
            "eyeshadow_srgb": [0.38, 0.24, 0.21],
            "eyeshadow": 0.24,
            "brow_srgb": [0.09, 0.07, 0.06],
            "lip_srgb": [0.64, 0.34, 0.33],
            "lip_strength": 0.76,
            "stubble": 0.12,
        },
        "eye_key": "eye_steel_blue",
        "eye_inner": [0.42, 0.58, 0.72],
        "eye_outer": [0.14, 0.24, 0.36],
        "hair_key": "hair_obsidian",
        "hair_colors": ([0.04, 0.04, 0.05], [0.09, 0.09, 0.10], [0.14, 0.14, 0.16]),
        "hair_style": "slicked_back",
        "outfit": {
            "shirt_srgb": [0.96, 0.96, 0.95],
            "suit_srgb": [0.025, 0.025, 0.032],
            "trouser_srgb": [0.022, 0.022, 0.028],
            "suit_rough": 0.62,
            "lapel_srgb": [0.28, 0.05, 0.09],
            "tie_srgb": [0.03, 0.03, 0.04],
            "neckwear": "bowtie",
            "pocketsq_srgb": [0.58, 0.10, 0.16],
        },
        "pose_cfg": {"stature_scale": 0.995},
    },
    {
        "id": "viktor",
        "glb": "vip_viktor.glb",
        "gender": "male",
        "pose_mode": "seated_vip",
        "morph": {"jaw_width": -0.002, "cheekbone": 0.0035, "chin_proj": 0.0025, "nose_bridge": 0.002, "build": -0.04},
        "palette": {
            "skin_srgb": [0.82, 0.65, 0.55],
            "blush_srgb": [0.74, 0.38, 0.35],
            "blush": 0.22,
            "eyeshadow_srgb": [0.38, 0.25, 0.23],
            "eyeshadow": 0.26,
            "brow_srgb": [0.13, 0.10, 0.08],
            "lip_srgb": [0.64, 0.36, 0.35],
            "lip_strength": 0.75,
            "stubble": 0.08,
        },
        "eye_key": "eye_icy_blue",
        "eye_inner": [0.48, 0.66, 0.78],
        "eye_outer": [0.16, 0.28, 0.40],
        "hair_key": "hair_dark_ash",
        "hair_colors": ([0.08, 0.07, 0.06], [0.16, 0.14, 0.12], [0.22, 0.19, 0.17]),
        "hair_style": "sleek_side_part",
        "glasses": True,
        "outfit": {
            "shirt_srgb": [0.95, 0.96, 0.97],
            "suit_srgb": [0.09, 0.12, 0.18],
            "suit_rough": 0.66,
            "lapel_srgb": [0.05, 0.07, 0.11],
            "tie_srgb": [0.74, 0.60, 0.32],
            "neckwear": "tie",
            "pocketsq_srgb": [0.94, 0.95, 0.96],
        },
        "pose_cfg": {"spine_lean_deg": -3.5, "knee_spread_deg": 6.5},
    },
    {
        "id": "lorenzo",
        "glb": "vip_lorenzo.glb",
        "gender": "male",
        "pose_mode": "seated_vip",
        "morph": {"jaw_width": 0.0025, "cheekbone": 0.003, "chin_proj": 0.003, "nose_bridge": 0.0025, "build": 0.04},
        "palette": {
            "skin_srgb": [0.76, 0.57, 0.46],
            "blush_srgb": [0.72, 0.33, 0.28],
            "blush": 0.26,
            "eyeshadow_srgb": [0.35, 0.21, 0.18],
            "eyeshadow": 0.30,
            "brow_srgb": [0.09, 0.07, 0.06],
            "lip_srgb": [0.63, 0.33, 0.31],
            "lip_strength": 0.78,
            "stubble": 0.46,
            "stubble_srgb": [0.13, 0.10, 0.09],
        },
        "eye_key": "eye_amber_hazel",
        "eye_inner": [0.74, 0.48, 0.17],
        "eye_outer": [0.28, 0.18, 0.07],
        "hair_key": "hair_espresso",
        "hair_colors": ([0.06, 0.04, 0.04], [0.13, 0.09, 0.08], [0.19, 0.14, 0.11]),
        "hair_style": "swept_wavy",
        "outfit": {
            "shirt_srgb": [0.12, 0.12, 0.14],
            "suit_srgb": [0.27, 0.06, 0.10],
            "trouser_srgb": [0.08, 0.07, 0.08],
            "suit_rough": 0.60,
            "lapel_srgb": [0.06, 0.06, 0.07],
            "tie_srgb": [0.82, 0.62, 0.22],
            "neckwear": "tie",
            "pocketsq_srgb": [0.86, 0.66, 0.24],
        },
        "pose_cfg": {"spine_lean_deg": -4.5, "head_tilt_deg": 2.0, "knee_spread_deg": 9.0},
    },
    {
        "id": "arthur",
        "glb": "vip_arthur.glb",
        "gender": "male",
        "pose_mode": "seated_vip",
        "morph": {"jaw_width": 0.0035, "cheekbone": 0.0015, "chin_proj": 0.002, "build": 0.08},
        "palette": {
            "skin_srgb": [0.83, 0.65, 0.56],
            "blush_srgb": [0.76, 0.37, 0.34],
            "blush": 0.32,
            "eyeshadow_srgb": [0.40, 0.26, 0.24],
            "eyeshadow": 0.28,
            "brow_srgb": [0.62, 0.64, 0.67],
            "scalp_srgb": [0.55, 0.57, 0.60],
            "lip_srgb": [0.63, 0.36, 0.36],
            "lip_strength": 0.74,
            "stubble": 0.62,
            "stubble_srgb": [0.70, 0.72, 0.75],
        },
        "eye_key": "eye_royal_grey",
        "eye_inner": [0.52, 0.60, 0.68],
        "eye_outer": [0.22, 0.28, 0.36],
        "hair_key": "hair_silver_aristocrat",
        "hair_colors": ([0.52, 0.54, 0.58], [0.76, 0.78, 0.81], [0.88, 0.89, 0.92]),
        "hair_style": "swept_wavy",
        "beard": 0.95,
        "outfit": {
            "shirt_srgb": [0.96, 0.95, 0.93],
            "suit_srgb": [0.11, 0.14, 0.20],
            "suit_rough": 0.68,
            "lapel_srgb": [0.06, 0.08, 0.11],
            "tie_srgb": [0.52, 0.10, 0.15],
            "neckwear": "bowtie",
            "pocketsq_srgb": [0.95, 0.94, 0.92],
        },
        "pose_cfg": {"spine_lean_deg": -1.5, "knee_spread_deg": 6.5},
    },
    {
        "id": "celeste",
        "glb": "vip_celeste.glb",
        "gender": "female",
        "pose_mode": "seated_vip",
        "morph": {"cheekbone": 0.0025, "chin_proj": 0.0015},
        "palette": {
            "skin_srgb": [0.83, 0.66, 0.57],
            "blush_srgb": [0.80, 0.40, 0.38],
            "blush": 0.34,
            "eyeshadow_srgb": [0.40, 0.24, 0.23],
            "eyeshadow": 0.34,
            "brow_srgb": [0.18, 0.11, 0.08],
            "lip_srgb": [0.68, 0.22, 0.24],
            "lip_strength": 0.88,
        },
        "eye_key": "eye_emerald",
        "eye_inner": [0.34, 0.66, 0.44],
        "eye_outer": [0.10, 0.30, 0.20],
        "hair_key": "hair_chestnut",
        "hair_colors": ([0.15, 0.08, 0.05], [0.28, 0.16, 0.10], [0.38, 0.22, 0.14]),
        "hair_style": "french_chignon",
        "outfit": {
            "gown_srgb": [0.06, 0.26, 0.18],
            "gown_rough": 0.54,
        },
        "pose_cfg": {"spine_lean_deg": -3.0, "head_tilt_deg": -1.8, "knee_spread_deg": 2.2},
    },
    {
        "id": "chen",
        "glb": "vip_chen.glb",
        "gender": "male",
        "pose_mode": "seated_vip",
        "morph": {"jaw_width": 0.003, "cheekbone": 0.004, "nose_bridge": -0.0015, "build": 0.09},
        "palette": {
            "skin_srgb": [0.79, 0.62, 0.49],
            "blush_srgb": [0.74, 0.38, 0.31],
            "blush": 0.22,
            "eyeshadow_srgb": [0.38, 0.25, 0.20],
            "eyeshadow": 0.22,
            "brow_srgb": [0.07, 0.06, 0.06],
            "lip_srgb": [0.62, 0.35, 0.33],
            "lip_strength": 0.74,
            "stubble": 0.05,
        },
        "eye_key": "eye_dark_espresso",
        "eye_inner": [0.34, 0.20, 0.11],
        "eye_outer": [0.12, 0.07, 0.04],
        "hair_key": "hair_jet_black",
        "hair_colors": ([0.03, 0.03, 0.04], [0.07, 0.07, 0.09], [0.12, 0.12, 0.14]),
        "hair_style": "sleek_side_part",
        "glasses": True,
        "outfit": {
            "shirt_srgb": [0.96, 0.94, 0.90],
            "suit_srgb": [0.13, 0.11, 0.15],
            "suit_rough": 0.64,
            "lapel_srgb": [0.07, 0.06, 0.08],
            "tie_srgb": [0.84, 0.66, 0.22],
            "neckwear": "tie",
            "pocketsq_srgb": [0.85, 0.67, 0.24],
        },
        "pose_cfg": {"spine_lean_deg": -2.0, "knee_spread_deg": 8.5},
    },
    {
        "id": "elena",
        "glb": "vip_elena.glb",
        "gender": "female",
        "pose_mode": "seated_vip",
        "morph": {"cheekbone": 0.004, "jaw_width": -0.0015, "nose_bridge": 0.0015},
        "palette": {
            "skin_srgb": [0.87, 0.72, 0.64],
            "blush_srgb": [0.82, 0.44, 0.44],
            "blush": 0.30,
            "eyeshadow_srgb": [0.36, 0.24, 0.28],
            "eyeshadow": 0.36,
            "brow_srgb": [0.34, 0.26, 0.20],
            "scalp_srgb": [0.68, 0.56, 0.38],
            "lip_srgb": [0.66, 0.20, 0.26],
            "lip_strength": 0.88,
        },
        "eye_key": "eye_sapphire",
        "eye_inner": [0.38, 0.62, 0.86],
        "eye_outer": [0.12, 0.24, 0.48],
        "hair_key": "hair_platinum_champagne",
        "hair_colors": ([0.62, 0.50, 0.34], [0.84, 0.73, 0.54], [0.93, 0.86, 0.70]),
        "hair_style": "parisian_bob",
        "outfit": {
            "gown_srgb": [0.09, 0.08, 0.24],
            "gown_rough": 0.46,
        },
        "pose_cfg": {"spine_lean_deg": -2.5, "head_tilt_deg": 1.5, "knee_spread_deg": 2.0},
    },
    {
        "id": "marcus",
        "glb": "vip_marcus.glb",
        "gender": "male",
        "pose_mode": "seated_vip",
        "morph": {"jaw_width": 0.0045, "chin_proj": 0.003, "cheekbone": 0.002, "build": 0.12},
        "palette": {
            "skin_srgb": [0.74, 0.54, 0.43],
            "blush_srgb": [0.70, 0.33, 0.27],
            "blush": 0.26,
            "eyeshadow_srgb": [0.34, 0.20, 0.17],
            "eyeshadow": 0.26,
            "brow_srgb": [0.19, 0.12, 0.08],
            "lip_srgb": [0.60, 0.33, 0.30],
            "lip_strength": 0.74,
            "stubble": 0.85,
            "stubble_srgb": [0.16, 0.10, 0.07],
        },
        "eye_key": "eye_hazel_green",
        "eye_inner": [0.56, 0.54, 0.26],
        "eye_outer": [0.22, 0.26, 0.12],
        "hair_key": "hair_warm_walnut",
        "hair_colors": ([0.15, 0.09, 0.06], [0.26, 0.17, 0.11], [0.34, 0.23, 0.15]),
        "hair_style": "swept_wavy",
        "beard": 1.05,
        "outfit": {
            "shirt_srgb": [0.95, 0.92, 0.86],
            "suit_srgb": [0.20, 0.14, 0.10],
            "suit_rough": 0.68,
            "lapel_srgb": [0.10, 0.07, 0.05],
            "tie_srgb": [0.78, 0.56, 0.18],
            "neckwear": "bowtie",
            "pocketsq_srgb": [0.84, 0.64, 0.24],
        },
        "pose_cfg": {"spine_lean_deg": -3.5, "knee_spread_deg": 9.5},
    },
    {
        "id": "sophia",
        "glb": "vip_sophia.glb",
        "gender": "female",
        "pose_mode": "seated_vip",
        "morph": {"cheekbone": 0.003, "jaw_width": -0.001, "nose_bridge": -0.001},
        "palette": {
            "skin_srgb": [0.84, 0.68, 0.57],
            "blush_srgb": [0.80, 0.39, 0.37],
            "blush": 0.32,
            "eyeshadow_srgb": [0.38, 0.22, 0.22],
            "eyeshadow": 0.32,
            "brow_srgb": [0.08, 0.06, 0.06],
            "lip_srgb": [0.66, 0.18, 0.22],
            "lip_strength": 0.90,
        },
        "eye_key": "eye_deep_brown",
        "eye_inner": [0.36, 0.21, 0.12],
        "eye_outer": [0.12, 0.07, 0.04],
        "hair_key": "hair_jet_black",
        "hair_colors": ([0.03, 0.03, 0.04], [0.07, 0.07, 0.09], [0.12, 0.12, 0.14]),
        "hair_style": "french_chignon",
        "outfit": {
            "gown_srgb": [0.32, 0.07, 0.12],
            "gown_rough": 0.48,
        },
        "pose_cfg": {"spine_lean_deg": -3.5, "head_tilt_deg": 1.2, "knee_spread_deg": 2.2},
    },
]


def build_and_export_character(spec, export_dir="/Users/zhaojunming/CreativeProject/AI Game/public/models", reuse_baked=False):
    cid = spec["id"]
    prefix = f"Char_{cid}"
    gender = spec["gender"]
    col = ensure_collection(f"Export_{cid}")
    col.hide_viewport = False
    col.hide_render = False

    skin_norm, fabric_norm, hair_norm, h_alpha, h_shade, h_uv_v = get_or_build_shared_maps()

    # 1. Duplicate CC0 Realistic Human Base Mesh & Apply Individual Craniofacial Morphs
    body, eyel, eyer = duplicate_clean_human(gender, col, prefix)
    apply_facial_morphs(body, eyel, eyer, gender, spec.get("morph"))

    # 2. Bake Dedicated 2K/1K Face+Neck PBR Complexion + Raytraced AO
    setup_dedicated_2k_head_and_bake(body, gender, prefix, spec["palette"], skin_norm, reuse_baked=reuse_baked)

    # 3. Photorealistic Fibrous Iris + Catchlight Eyes
    eye_img = make_eye_texture(spec["eye_key"], spec["eye_inner"], spec["eye_outer"])
    eye_mat = make_pbr_mat(f"{prefix}_EyeMat", [1, 1, 1], roughness=0.05)
    ti_e = eye_mat.node_tree.nodes.new("ShaderNodeTexImage")
    ti_e.image = eye_img
    eye_mat.node_tree.links.new(ti_e.outputs["Color"], eye_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    eyel.data.materials.clear()
    eyel.data.materials.append(eye_mat)
    eyer.data.materials.clear()
    eyer.data.materials.append(eye_mat)

    # 4. 3D Upper Eyelashes, 3D Eyebrows, Volumetric Multi-Layer Hair Groom (+ Beard / Spectacles)
    r_c, m_c, t_c = spec["hair_colors"]
    hair_alb = make_hair_albedo_img(spec["hair_key"], r_c, m_c, t_c, h_alpha, h_shade, h_uv_v)
    hair_mat = make_hair_mat(f"{prefix}_HairMat", hair_alb, hair_norm, roughness=0.34, specular=0.54)

    # Brow/lash uses darker ash/brown keratin for blonde/silver personas so eyelashes remain expressive!
    brow_c = spec["palette"]["brow_srgb"]
    brow_alb = make_hair_albedo_img(
        f"{ prefix }_brow_alb",
        [c * 0.75 for c in brow_c],
        brow_c,
        [min(1.0, c * 1.15) for c in brow_c],
        h_alpha,
        h_shade,
        h_uv_v,
    )
    brow_mat = make_hair_mat(f"{prefix}_BrowMat", brow_alb, hair_norm, roughness=0.72, specular=0.18)

    bvh = build_bvh_from_obj(body)
    lashes = add_3d_lashes_and_brows(body, bvh, gender, col, prefix, brow_mat)
    scalp_tint = spec["palette"].get("scalp_srgb", r_c)
    hair_obj, scalp_obj = build_volumetric_hair_v4(
        body,
        bvh,
        gender,
        spec["hair_style"],
        col,
        prefix,
        hair_mat,
        scalp_tint,
        seed=abs(hash(cid)) % 10000,
    )
    rigid_head_objs = [eyel, eyer, lashes, hair_obj, scalp_obj]

    if gender == "male" and spec.get("beard"):
        beard_obj = add_sculpted_beard_cards(bvh, col, prefix, hair_mat, fullness=spec["beard"], seed=(abs(hash(cid)) + 31) % 10000)
        rigid_head_objs.append(beard_obj)

    if spec.get("glasses"):
        spec_obj = add_luxury_spectacles(bvh, col, prefix)
        rigid_head_objs.append(spec_obj)

    # 5. Bespoke Savile Row Menswear (incl. Trousers & Oxford Shoes!) or Haute Couture Evening Gown
    if gender == "male":
        garment_objs = build_tailored_menswear_v4(body, col, prefix, spec["outfit"], fabric_norm, include_lower=True)
    else:
        garment_objs = build_couture_womenswear_v4(body, col, prefix, spec["outfit"], fabric_norm)

    # 6. Humanoid Rigging, Weight Transfer, Seated/Standing Pose, R3F Pivot Hierarchy & GLB Export
    root_e, upper_p, head_p = skin_pose_and_build_r3f_rig(
        gender=gender,
        col=col,
        prefix=prefix,
        body=body,
        rigid_head_objs=rigid_head_objs,
        garment_objs=garment_objs,
        pose_mode=spec["pose_mode"],
        pose_cfg=spec.get("pose_cfg"),
    )

    glb_path = os.path.join(export_dir, spec["glb"])
    export_character_glb(col, glb_path)
    size_mb = round(os.path.getsize(glb_path) / (1024 * 1024), 2)
    return {
        "id": cid,
        "glb": glb_path,
        "size_mb": size_mb,
        "upper_pivot_z": round(float(upper_p.location.z), 4),
        "head_pivot_world_z": round(float((upper_p.location + head_p.location).z), 4),
    }
