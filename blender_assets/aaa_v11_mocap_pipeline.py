import bpy
import bmesh
import math
import os
import glob
import json
import numpy as np
from mathutils import Vector, Matrix, Euler

BASE_DIR = "/Users/zhaojunming/CreativeProject/AI Game/blender_assets"
RB_RAW_DIR = os.path.join(BASE_DIR, "rocketbox_raw")
MOCAP_DIR = os.path.join(BASE_DIR, "mixamo_mocap")
BAKED_V11_DIR = os.path.join(BASE_DIR, "baked_v11")
EXPORT_GLB_DIR = "/Users/zhaojunming/CreativeProject/AI Game/public/models"

os.makedirs(BAKED_V11_DIR, exist_ok=True)
os.makedirs(EXPORT_GLB_DIR, exist_ok=True)

# Essential 38 Facial Morph Targets (15 Oculus Visemes + 23 Apple ARKit Poker-Tell & Expression Shapes)
KEEP_SHAPE_KEYS = {
    "Basis",
    # 15 Oculus Lip-Sync Visemes
    "AA_VI_00_Sil",
    "AA_VI_01_PP",
    "AA_VI_02_FF",
    "AA_VI_03_TH",
    "AA_VI_04_DD",
    "AA_VI_05_KK",
    "AA_VI_06_CH",
    "AA_VI_07_SS",
    "AA_VI_08_nn",
    "AA_VI_09_RR",
    "AA_VI_10_aa",
    "AA_VI_11_E",
    "AA_VI_12_I",
    "AA_VI_13_O",
    "AA_VI_14_U",
    # 23 Apple ARKit Blink, Gaze, Brow, Squint, Jaw & Mouth Expression Blendshapes
    "AK_01_BrowDownLeft",
    "AK_02_BrowDownRight",
    "AK_03_BrowInnerUp",
    "AK_04_BrowOuterUpLeft",
    "AK_05_BrowOuterUpRight",
    "AK_07_CheekSquintLeft",
    "AK_08_CheekSquintRight",
    "AK_09_EyeBlinkLeft",
    "AK_10_EyeBlinkRight",
    "AK_19_EyeSquintLeft",
    "AK_20_EyeSquintRight",
    "AK_21_EyeWideLeft",
    "AK_22_EyeWideRight",
    "AK_25_JawOpen",
    "AK_27_MouthClose",
    "AK_30_MouthFrownLeft",
    "AK_31_MouthFrownRight",
    "AK_32_MouthFunnel",
    "AK_36_MouthPressLeft",
    "AK_37_MouthPressRight",
    "AK_38_MouthPucker",
    "AK_44_MouthSmileLeft",
    "AK_45_MouthSmileRight",
    "AK_50_NoseSneerLeft",
    "AK_51_NoseSneerRight",
}

# Anatomical Child-Chain Bone Map: (Mixamo Bone, Mixamo Child, Rocketbox Bone, Rocketbox Child)
CHAIN_CHILD = [
    ("mixamorig:Hips", "mixamorig:Spine", "Bip01 Pelvis", "Bip01 Spine"),
    ("mixamorig:Spine", "mixamorig:Spine1", "Bip01 Spine", "Bip01 Spine1"),
    ("mixamorig:Spine1", "mixamorig:Spine2", "Bip01 Spine1", "Bip01 Spine2"),
    ("mixamorig:Spine2", "mixamorig:Neck", "Bip01 Spine2", "Bip01 Neck"),
    ("mixamorig:Neck", "mixamorig:Head", "Bip01 Neck", "Bip01 Head"),
    ("mixamorig:Head", "mixamorig:HeadTop_End", "Bip01 Head", None),
    ("mixamorig:LeftShoulder", "mixamorig:LeftArm", "Bip01 L Clavicle", "Bip01 L UpperArm"),
    ("mixamorig:LeftArm", "mixamorig:LeftForeArm", "Bip01 L UpperArm", "Bip01 L Forearm"),
    ("mixamorig:LeftForeArm", "mixamorig:LeftHand", "Bip01 L Forearm", "Bip01 L Hand"),
    ("mixamorig:LeftHand", "mixamorig:LeftHandMiddle1", "Bip01 L Hand", "Bip01 L Finger2"),
    ("mixamorig:RightShoulder", "mixamorig:RightArm", "Bip01 R Clavicle", "Bip01 R UpperArm"),
    ("mixamorig:RightArm", "mixamorig:RightForeArm", "Bip01 R UpperArm", "Bip01 R Forearm"),
    ("mixamorig:RightForeArm", "mixamorig:RightHand", "Bip01 R Forearm", "Bip01 R Hand"),
    ("mixamorig:RightHand", "mixamorig:RightHandMiddle1", "Bip01 R Hand", "Bip01 R Finger2"),
    ("mixamorig:LeftUpLeg", "mixamorig:LeftLeg", "Bip01 L Thigh", "Bip01 L Calf"),
    ("mixamorig:LeftLeg", "mixamorig:LeftFoot", "Bip01 L Calf", "Bip01 L Foot"),
    ("mixamorig:LeftFoot", "mixamorig:LeftToeBase", "Bip01 L Foot", "Bip01 L Toe0"),
    ("mixamorig:RightUpLeg", "mixamorig:RightLeg", "Bip01 R Thigh", "Bip01 R Calf"),
    ("mixamorig:RightLeg", "mixamorig:RightFoot", "Bip01 R Calf", "Bip01 R Foot"),
    ("mixamorig:RightFoot", "mixamorig:RightToeBase", "Bip01 R Foot", "Bip01 R Toe0"),
]
for _smx, _srb in [("Left", "L"), ("Right", "R")]:
    for _fi, _mname in enumerate(["Thumb", "Index", "Middle", "Ring", "Pinky"]):
        CHAIN_CHILD.append((f"mixamorig:{_smx}Hand{_mname}1", f"mixamorig:{_smx}Hand{_mname}2", f"Bip01 {_srb} Finger{_fi}", f"Bip01 {_srb} Finger{_fi}1"))
        CHAIN_CHILD.append((f"mixamorig:{_smx}Hand{_mname}2", f"mixamorig:{_smx}Hand{_mname}3", f"Bip01 {_srb} Finger{_fi}1", f"Bip01 {_srb} Finger{_fi}2"))
        CHAIN_CHILD.append((f"mixamorig:{_smx}Hand{_mname}3", f"mixamorig:{_smx}Hand{_mname}4", f"Bip01 {_srb} Finger{_fi}2", None))


CHARACTER_CAST_V11 = {
    "dealer": {
        "glb": "dealer.glb",
        "gender": "male",
        "pose_mode": "standing_dealer",
        "fbx": "Business_Male_04_facial.fbx",
        "tex_prefix": "m015",
        "bowtie_srgb": [0.05, 0.05, 0.07],
        "clips": [
            ("Idle", "Breathing_Idle.fbx", 1, 160, 2),
            ("Deal_1", "Cards.fbx", 1, 150, 2),
            ("Deal_2", "Cards_2.fbx", 1, 150, 2),
        ],
    },
    "viktor": {
        "glb": "vip_viktor.glb",
        "gender": "male",
        "pose_mode": "seated_vip",
        "fbx": "Business_Male_01_facial.fbx",
        "tex_prefix": "m005",
        "glasses": "wire_gold",
        "clips": [
            ("Idle", "Sitting_Idle_4.fbx", 1, 89, 2),
            ("Idle_Alt", "Sitting_Idle_3.fbx", 1, 129, 2),
            ("Talk", "Sitting_Talking_2.fbx", 40, 200, 2),
            ("Fold", "Sitting_Disapproval.fbx", 1, 115, 2),
            ("Disbelief", "Sitting_Disbelief.fbx", 1, 135, 2),
            ("Win", "Sitting_Clap.fbx", 1, 145, 2),
        ],
    },
    "chen": {
        "glb": "vip_chen.glb",
        "gender": "male",
        "pose_mode": "seated_vip",
        "fbx": "Business_Male_02_facial.fbx",
        "tex_prefix": "m008",
        "glasses": "exec_gold",
        "clips": [
            ("Idle", "Sitting_Idle_4.fbx", 1, 89, 2),
            ("Idle_Alt", "Sitting_Rubbing_Arm.fbx", 20, 165, 2),
            ("Talk", "Sitting_Talking.fbx", 60, 220, 2),
            ("Fold", "Sitting_Disapproval.fbx", 1, 115, 2),
            ("Disbelief", "Sitting_Disbelief.fbx", 1, 135, 2),
            ("Win", "Sitting_Victory.fbx", 1, 155, 2),
        ],
    },
    "lorenzo": {
        "glb": "vip_lorenzo.glb",
        "gender": "male",
        "pose_mode": "seated_vip",
        "fbx": "Business_Male_05_facial.fbx",
        "tex_prefix": "m016",
        "clips": [
            ("Idle", "Sitting_Idle_3.fbx", 1, 129, 2),
            ("Idle_Alt", "Sitting_Rubbing_Arm.fbx", 30, 175, 2),
            ("Talk", "Sitting_Talking.fbx", 120, 280, 2),
            ("Fold", "Sitting_Disapproval.fbx", 1, 115, 2),
            ("Disbelief", "Sitting_Disbelief.fbx", 1, 135, 2),
            ("Win", "Sitting_Victory.fbx", 1, 155, 2),
        ],
    },
    "arthur": {
        "glb": "vip_arthur.glb",
        "gender": "male",
        "pose_mode": "seated_vip",
        "fbx": "Male_Adult_03_facial.fbx",
        "tex_prefix": "m004",
        "bowtie_srgb": [0.46, 0.09, 0.14],
        "clips": [
            ("Idle", "Sitting_Idle_3.fbx", 1, 129, 2),
            ("Idle_Alt", "Seated_Idle.fbx", 1, 125, 2),
            ("Talk", "Sitting_Talking_2.fbx", 100, 260, 2),
            ("Fold", "Sitting_Disapproval.fbx", 1, 115, 2),
            ("Disbelief", "Sitting_Disbelief.fbx", 1, 135, 2),
            ("Win", "Sitting_Clap.fbx", 1, 145, 2),
        ],
    },
    "marcus": {
        "glb": "vip_marcus.glb",
        "gender": "male",
        "pose_mode": "seated_vip",
        "fbx": "Business_Male_03_facial.fbx",
        "tex_prefix": "m020",
        "clips": [
            ("Idle", "Sitting_Idle_4.fbx", 1, 89, 2),
            ("Idle_Alt", "Sitting_Idle_3.fbx", 1, 129, 2),
            ("Talk", "Sitting_Talking.fbx", 180, 340, 2),
            ("Fold", "Sitting_Disapproval.fbx", 1, 115, 2),
            ("Disbelief", "Sitting_Disbelief.fbx", 1, 135, 2),
            ("Win", "Sitting_Victory.fbx", 1, 155, 2),
        ],
    },
    "celeste": {
        "glb": "vip_celeste.glb",
        "gender": "female",
        "pose_mode": "seated_vip",
        "fbx": "Female_Adult_11_facial.fbx",
        "tex_prefix": "f011",
        "earrings": "pearl",
        "clips": [
            ("Idle", "Sitting_Idle_4.fbx", 1, 89, 2),
            ("Idle_Alt", "Seated_Idle.fbx", 1, 125, 2),
            ("Talk", "Sitting_Talking_2.fbx", 60, 220, 2),
            ("Fold", "Sitting_Disapproval.fbx", 1, 115, 2),
            ("Disbelief", "Sitting_Disbelief.fbx", 1, 135, 2),
            ("Win", "Sitting_Clap.fbx", 1, 145, 2),
        ],
    },
    "elena": {
        "glb": "vip_elena.glb",
        "gender": "female",
        "pose_mode": "seated_vip",
        "fbx": "Business_Female_04_facial.fbx",
        "tex_prefix": "f020",
        "earrings": "pearl",
        "clips": [
            ("Idle", "Sitting_Idle_4.fbx", 1, 89, 2),
            ("Idle_Alt", "Sitting_Idle_3.fbx", 1, 129, 2),
            ("Talk", "Sitting_Talking_2.fbx", 140, 300, 2),
            ("Fold", "Sitting_Disapproval.fbx", 1, 115, 2),
            ("Disbelief", "Sitting_Disbelief.fbx", 1, 135, 2),
            ("Win", "Sitting_Clap.fbx", 1, 145, 2),
        ],
    },
    "sophia": {
        "glb": "vip_sophia.glb",
        "gender": "female",
        "pose_mode": "seated_vip",
        "fbx": "Business_Female_03_facial.fbx",
        "tex_prefix": "f016",
        "earrings": "gold",
        "clips": [
            ("Idle", "Sitting_Idle_3.fbx", 1, 129, 2),
            ("Idle_Alt", "Sitting_Idle_4.fbx", 1, 89, 2),
            ("Talk", "Sitting_Talking.fbx", 220, 380, 2),
            ("Fold", "Sitting_Disapproval.fbx", 1, 115, 2),
            ("Disbelief", "Sitting_Disbelief.fbx", 1, 135, 2),
            ("Win", "Sitting_Victory.fbx", 1, 155, 2),
        ],
    },
}


def ensure_collection(name):
    col = bpy.data.collections.get(name)
    if col:
        for obj in list(col.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
    else:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def load_tga_np(path):
    """Loads a TGA image via Blender into a top-to-bottom (H, W, 4) float32 sRGB array in [0, 1]."""
    tmp = bpy.data.images.load(path, check_existing=False)
    w, h = tmp.size[0], tmp.size[1]
    arr = np.empty(w * h * 4, dtype=np.float32)
    tmp.pixels.foreach_get(arr)
    bpy.data.images.remove(tmp)
    # Blender pixels are bottom-to-top (row 0 = v=0 bottom, row H-1 = v=1 top)
    return arr.reshape(h, w, 4)


def save_np_image(name, arr_bottom_to_top, is_data=False):
    """Saves (H, W, 4) bottom-to-top float32 array as a PNG in BAKED_V11_DIR and returns packed bpy.types.Image."""
    h, w, _ = arr_bottom_to_top.shape
    out_path = os.path.join(BAKED_V11_DIR, f"{name}.png")
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True, is_data=is_data)
    img.colorspace_settings.name = 'Non-Color' if is_data else 'sRGB'
    img.pixels.foreach_set(np.clip(arr_bottom_to_top, 0.0, 1.0).astype(np.float32).ravel())
    img.filepath_raw = out_path
    img.file_format = 'PNG'
    img.save()
    img.pack()
    return img


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0 + 1e-8), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def grade_character_textures(cid, spec):
    """
    Converts raw Rocketbox 2K TGAs into physically calibrated glTF OpenGL PBR maps:
      1. Flips DirectX (-Y green) normal maps -> OpenGL (+Y green) normal maps.
      2. Converts specular reflectance maps -> calibrated physical roughness maps.
      3. Applies surgical UV-aware haute couture color grading per persona while keeping skin 100% untouched.
      4. De-fringes hair/lash opacity maps so zero white specular halos appear at alpha edges.
    """
    tdir = os.path.join(RB_RAW_DIR, cid, "Textures")
    tp = spec["tex_prefix"]

    # --- 1. BODY ALBEDO, NORMAL & ROUGHNESS ---
    b_col = load_tga_np(os.path.join(tdir, f"{tp}_body_color.tga"))
    b_nrm = load_tga_np(os.path.join(tdir, f"{tp}_body_normal.tga"))
    b_spc = load_tga_np(os.path.join(tdir, f"{tp}_body_specular.tga"))

    H, W, _ = b_col.shape
    v_grid, u_grid = np.mgrid[0:H, 0:W].astype(np.float32)
    uv_v = v_grid / max(1.0, H - 1.0)  # 0 = bottom, 1 = top (matches UV v!)
    uv_u = u_grid / max(1.0, W - 1.0)  # 0 = left, 1 = right (matches UV u!)

    rgb = b_col[..., :3].copy()
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    cmax = np.max(rgb, axis=-1)
    cmin = np.min(rgb, axis=-1)
    sat = (cmax - cmin) / (cmax + 1e-6)

    # Universal warm skin protector mask so hands, wrists, calves & V-neck skin NEVER shift color!
    is_warm_skin = (
        (rgb[..., 0] > 0.36)
        & (rgb[..., 0] > rgb[..., 1] * 1.12)
        & (rgb[..., 1] > rgb[..., 2] * 1.06)
        & ((rgb[..., 0] - rgb[..., 2]) > 0.11)
        & (sat < 0.56)
    )

    if cid == "dealer":
        # Monte Carlo Salon Privé House Croupier: Seamless Midnight-Obsidian Silk Shirt & Tailored Burgundy-Noir Waistcoat (zero sleeve-to-chest UV jump!)
        hand_uv = (uv_v < 0.17) & (np.abs(uv_u - 0.5) > 0.23)
        garment_mask = (~hand_uv) & (~is_warm_skin)
        vest_center = (uv_v > 0.17) & (np.abs(uv_u - 0.5) < 0.235)
        noir_shirt = np.stack([
            lum * 0.40 + 0.014,
            lum * 0.39 + 0.014,
            lum * 0.44 + 0.018,
        ], axis=-1)
        burgundy_vest = np.stack([
            np.clip(lum * 0.56 + 0.032, 0.0, 0.45),
            lum * 0.30 + 0.010,
            lum * 0.36 + 0.014,
        ], axis=-1)
        rgb = np.where((garment_mask & (~vest_center))[..., None], noir_shirt, rgb)
        rgb = np.where((garment_mask & vest_center)[..., None], burgundy_vest, rgb)

    elif cid == "viktor":
        # Shift red silk tie at bottom-center (v < 0.18) to Zurich Champagne Gold (#C8A252)
        tie_mask = (uv_v < 0.18) & (rgb[..., 0] > rgb[..., 1] * 1.55) & (rgb[..., 0] > 0.15)
        tie_lum = np.clip(rgb[..., 0] * 0.92, 0.0, 1.0)
        gold_tie = np.stack([tie_lum * 0.96, tie_lum * 0.78, tie_lum * 0.38], axis=-1)
        rgb = np.where(tie_mask[..., None], gold_tie, rgb)
        # Subtle cool midnight-navy undertone on dark suit wool
        suit_mask = (~is_warm_skin) & (~tie_mask) & (lum < 0.25) & (uv_v > 0.16)
        navy_suit = np.stack([rgb[..., 0] * 0.92, rgb[..., 1] * 0.98, np.clip(rgb[..., 2] * 1.24 + 0.012, 0, 1)], axis=-1)
        rgb = np.where(suit_mask[..., None], navy_suit, rgb)

    elif cid == "lorenzo":
        # Shift purple shirt/tie islands to Burnished Italian Gold & warm plaid suit to Milanese Oxblood-Charcoal
        hand_uv = (uv_v < 0.17) & (np.abs(uv_u - 0.5) > 0.23)
        purple_mask = (~hand_uv) & (rgb[..., 2] > rgb[..., 1] * 1.18) & (rgb[..., 0] > rgb[..., 1] * 1.10)
        p_lum = (0.35 * rgb[..., 0] + 0.25 * rgb[..., 1] + 0.40 * rgb[..., 2])
        gold_silk = np.stack([np.clip(p_lum * 1.28, 0, 0.95), np.clip(p_lum * 0.96, 0, 0.85), np.clip(p_lum * 0.42, 0, 0.5)], axis=-1)
        rgb = np.where(purple_mask[..., None], gold_silk, rgb)

        plaid_mask = (~hand_uv) & (~is_warm_skin) & (~purple_mask) & (uv_v > 0.17)
        oxblood_plaid = np.stack([np.clip(rgb[..., 0] * 1.28 + 0.022, 0, 1), rgb[..., 1] * 0.84, rgb[..., 2] * 0.88], axis=-1)
        rgb = np.where(plaid_mask[..., None], oxblood_plaid, rgb)

    elif cid == "marcus":
        # Shift bottom-center teal tie -> Warm Texas Amber-Gold & warm charcoal suit -> Espresso-Walnut Wool
        hand_uv = (uv_v < 0.17) & (np.abs(uv_u - 0.5) > 0.23)
        teal_mask = (uv_v < 0.17) & (np.abs(uv_u - 0.5) < 0.22) & (rgb[..., 2] > rgb[..., 0] * 1.05)
        t_lum = lum * 1.18
        amber_tie = np.stack([np.clip(t_lum * 1.18, 0, 0.95), np.clip(t_lum * 0.88, 0, 0.82), np.clip(t_lum * 0.38, 0, 0.45)], axis=-1)
        rgb = np.where(teal_mask[..., None], amber_tie, rgb)

        suit_mask = (~hand_uv) & (~is_warm_skin) & (~teal_mask) & (sat < 0.16) & (lum < 0.32) & (uv_v > 0.16)
        walnut_suit = np.stack([np.clip(rgb[..., 0] * 1.26 + 0.016, 0, 1), np.clip(rgb[..., 1] * 1.04 + 0.006, 0, 1), rgb[..., 2] * 0.82], axis=-1)
        rgb = np.where(suit_mask[..., None], walnut_suit, rgb)

    elif cid == "celeste":
        # Shift entire brown pleated evening gown (bodice + sleeves + skirt) -> Deep Monte Carlo Emerald Couture Velvet (#113D2F)!
        w_skin = smoothstep(0.32, 0.42, rgb[..., 0]) * smoothstep(0.10, 0.17, rgb[..., 0] - rgb[..., 2])
        emerald_dress = np.stack([
            lum * 0.32 + 0.008,
            np.clip(lum * 1.18 + 0.026, 0.0, 0.85),
            np.clip(lum * 0.88 + 0.018, 0.0, 0.70),
        ], axis=-1)
        w_dress = (1.0 - w_skin) * smoothstep(0.01, 0.03, lum)
        rgb = rgb * (1.0 - w_dress[..., None]) + emerald_dress * w_dress[..., None]

    elif cid == "elena":
        # Shift dark pinstripe couture blazer suit -> Midnight Sapphire (#161B38) smoothly without UV box seams
        w_skin = smoothstep(0.34, 0.44, rgb[..., 0]) * smoothstep(0.10, 0.17, rgb[..., 0] - rgb[..., 2])
        w_suit = (1.0 - w_skin) * smoothstep(0.46, 0.34, lum) * smoothstep(0.24, 0.14, sat)
        sapphire_suit = np.stack([
            rgb[..., 0] * 0.80,
            rgb[..., 1] * 0.90,
            np.clip(rgb[..., 2] * 1.52 + 0.030, 0.0, 0.92),
        ], axis=-1)
        rgb = rgb * (1.0 - w_suit[..., None]) + sapphire_suit * w_suit[..., None]

    elif cid == "sophia":
        # Shift taupe bespoke jacket & skirt suit -> Haute Couture Bordeaux Wine (#581625) cleanly!
        # Skin on hands/calves has R > 0.56 & R-B > 0.20; tiny center V-neck skin oval sits at (u=0.50, v=0.52)
        vneck_oval = np.exp(-(((uv_u - 0.50) / 0.052) ** 2 + ((uv_v - 0.52) / 0.070) ** 2))
        w_skin = np.maximum(vneck_oval, smoothstep(0.54, 0.64, rgb[..., 0]) * smoothstep(0.18, 0.24, rgb[..., 0] - rgb[..., 2]))
        w_suit = (1.0 - w_skin) * smoothstep(0.03, 0.08, lum)
        bordeaux_suit = np.stack([
            np.clip(lum * 1.15 + 0.038, 0.0, 0.86),
            lum * 0.27 + 0.006,
            lum * 0.39 + 0.012,
        ], axis=-1)
        rgb = rgb * (1.0 - w_suit[..., None]) + bordeaux_suit * w_suit[..., None]

    b_col_out = np.concatenate([rgb, np.ones((H, W, 1), dtype=np.float32)], axis=-1)
    img_b_col = save_np_image(f"v11_{cid}_body_col", b_col_out, is_data=False)

    # Flip DirectX normal Green channel -> OpenGL (+Y)
    b_nrm_gl = b_nrm.copy()
    b_nrm_gl[..., 1] = 1.0 - b_nrm_gl[..., 1]
    b_nrm_gl[..., 3] = 1.0
    img_b_nrm = save_np_image(f"v11_{cid}_body_nrm", b_nrm_gl, is_data=True)

    # Physical Roughness from Specular map (wool/velvet ~0.58-0.74, silk tie/leather shoes ~0.24-0.35)
    spc_lum = 0.299 * b_spc[..., 0] + 0.587 * b_spc[..., 1] + 0.114 * b_spc[..., 2]
    b_rgh_val = np.clip(0.80 - 0.54 * spc_lum, 0.22, 0.86)
    b_rgh = np.stack([b_rgh_val, b_rgh_val, b_rgh_val, np.ones_like(b_rgh_val)], axis=-1)
    img_b_rgh = save_np_image(f"v11_{cid}_body_rgh", b_rgh, is_data=True)

    # --- 2. HEAD ALBEDO, NORMAL & ROUGHNESS ---
    h_col = load_tga_np(os.path.join(tdir, f"{tp}_head_color.tga"))
    h_nrm = load_tga_np(os.path.join(tdir, f"{tp}_head_normal.tga"))
    h_spc = load_tga_np(os.path.join(tdir, f"{tp}_head_specular.tga"))

    hrgb = h_col[..., :3].copy()
    hlum = 0.299 * hrgb[..., 0] + 0.587 * hrgb[..., 1] + 0.114 * hrgb[..., 2]
    hcmax = np.max(hrgb, axis=-1)
    hcmin = np.min(hrgb, axis=-1)
    hsat = (hcmax - hcmin) / (hcmax + 1e-6)

    if cid == "elena":
        # Smoothly grade Elena's dark brown hair island on head_color -> Cool Champagne Platinum Blonde
        # Protect warm facial skin, lips, and iris/sclera!
        Hh, Wh, _ = h_col.shape
        vh, uh = np.mgrid[0:Hh, 0:Wh].astype(np.float32)
        uv_vh = vh / max(1.0, Hh - 1.0)
        uv_uh = uh / max(1.0, Wh - 1.0)
        # Hair cap sits outside central face oval & has low red-skin warmth / dark brown value
        is_face_skin = (hrgb[..., 0] > 0.34) & ((hrgb[..., 0] - hrgb[..., 2]) > 0.10)
        is_dark_hair = (~is_face_skin) & (hlum < 0.26) & (uv_vh > 0.18)
        champagne = np.stack([
            np.clip(hlum * 2.95 + 0.24, 0.0, 0.92),
            np.clip(hlum * 2.65 + 0.20, 0.0, 0.85),
            np.clip(hlum * 2.05 + 0.13, 0.0, 0.70),
        ], axis=-1)
        w_hair = smoothstep(0.28, 0.16, hlum) * (~is_face_skin).astype(np.float32) * smoothstep(0.16, 0.24, uv_vh)
        hrgb = hrgb * (1.0 - w_hair[..., None] * 0.86) + champagne * (w_hair[..., None] * 0.86)

    h_col_out = np.concatenate([hrgb, np.ones((h_col.shape[0], h_col.shape[1], 1), dtype=np.float32)], axis=-1)
    img_h_col = save_np_image(f"v11_{cid}_head_col", h_col_out, is_data=False)

    h_nrm_gl = h_nrm.copy()
    h_nrm_gl[..., 1] = 1.0 - h_nrm_gl[..., 1]
    h_nrm_gl[..., 3] = 1.0
    img_h_nrm = save_np_image(f"v11_{cid}_head_nrm", h_nrm_gl, is_data=True)

    hspc_lum = 0.299 * h_spc[..., 0] + 0.587 * h_spc[..., 1] + 0.114 * h_spc[..., 2]
    # Dermatological skin roughness (~0.34 oily T-zone/lips .. 0.54 cheeks/neck)
    h_rgh_val = np.clip(0.64 - 0.44 * hspc_lum, 0.24, 0.68)
    h_rgh = np.stack([h_rgh_val, h_rgh_val, h_rgh_val, np.ones_like(h_rgh_val)], axis=-1)
    img_h_rgh = save_np_image(f"v11_{cid}_head_rgh", h_rgh, is_data=True)

    # --- 3. OPACITY / FEATHERED HAIR & EYELASHES ---
    op_path = os.path.join(tdir, f"{tp}_opacity_color.tga")
    img_op = None
    if os.path.exists(op_path):
        op_arr = load_tga_np(op_path)
        op_rgb = op_arr[..., :3].copy()
        op_a = op_arr[..., 3].copy()
        if cid == "elena":
            op_lum = 0.299 * op_rgb[..., 0] + 0.587 * op_rgb[..., 1] + 0.114 * op_rgb[..., 2]
            op_rgb = np.stack([
                np.clip(op_lum * 2.5 + 0.22, 0.0, 0.90),
                np.clip(op_lum * 2.2 + 0.18, 0.0, 0.82),
                np.clip(op_lum * 1.7 + 0.12, 0.0, 0.68),
            ], axis=-1)
        # Clean edge color bleeding on low-alpha pixels
        valid = op_a > 0.15
        mean_col = op_rgb[valid].mean(axis=0) if np.any(valid) else np.array([0.12, 0.10, 0.09], dtype=np.float32)
        op_rgb = np.where((op_a < 0.08)[..., None], mean_col[None, None, :], op_rgb)
        op_out = np.concatenate([op_rgb, op_a[..., None]], axis=-1)
        img_op = save_np_image(f"v11_{cid}_opacity", op_out, is_data=False)

    return {
        "body_col": img_b_col,
        "body_nrm": img_b_nrm,
        "body_rgh": img_b_rgh,
        "head_col": img_h_col,
        "head_nrm": img_h_nrm,
        "head_rgh": img_h_rgh,
        "opacity": img_op,
    }


def build_pbr_node_mat(name, col_img, nrm_img=None, rgh_img=None, roughness=0.5, metallic=0.0, normal_str=0.65, coat=0.0, coat_rough=0.1, alpha_cut=None):
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.06 if alpha_cut else 0.46
    if coat > 0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = coat_rough

    ti_c = nt.nodes.new("ShaderNodeTexImage")
    ti_c.image = col_img
    nt.links.new(ti_c.outputs["Color"], bsdf.inputs["Base Color"])

    if alpha_cut is not None:
        mat.use_backface_culling = False
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = 'DITHERED'
        if hasattr(mat, "alpha_threshold"):
            mat.alpha_threshold = alpha_cut
        # Use GreaterThan or smooth alpha clip for glTF MASK/BLEND compatibility
        nt.links.new(ti_c.outputs["Alpha"], bsdf.inputs["Alpha"])

    if rgh_img is not None:
        ti_r = nt.nodes.new("ShaderNodeTexImage")
        ti_r.image = rgh_img
        nt.links.new(ti_r.outputs["Color"], bsdf.inputs["Roughness"])

    if nrm_img is not None:
        ti_n = nt.nodes.new("ShaderNodeTexImage")
        ti_n.image = nrm_img
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = normal_str
        nt.links.new(ti_n.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def build_solid_pbr_mat(name, srgb, roughness=0.25, metallic=0.0, alpha=1.0):
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    if alpha < 0.999 and hasattr(mat, "surface_render_method"):
        mat.surface_render_method = 'BLENDED'
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    bsdf.inputs["Base Color"].default_value = (lin[0], lin[1], lin[2], 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if alpha < 0.999:
        bsdf.inputs["Alpha"].default_value = alpha
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def split_materials_and_prune_shapekeys(cid, spec, mesh_obj, tex_dict):
    """
    1. Prunes 176 redundant shape keys down to the essential 38 (15 Oculus Visemes + 23 Apple ARKit).
    2. Splits eyeball polygons (weighted to Bip01 LEye/REye) into `<cid>_EyeMat` (mirror-wet clearcoat, zero skin SSS!).
    3. Splits exposed hand/skin polygons on body into `<cid>_BodySkinMat` and garment polygons into `<cid>_SuitMat` / `<cid>_GownMat`.
    """
    me = mesh_obj.data
    # 1. Prune shape keys cleanly
    if me.shape_keys and me.shape_keys.key_blocks:
        to_remove = [kb.name for kb in me.shape_keys.key_blocks if kb.name not in KEEP_SHAPE_KEYS]
        for kname in to_remove:
            kb = me.shape_keys.key_blocks.get(kname)
            if kb:
                mesh_obj.shape_key_remove(kb)
        for kb in me.shape_keys.key_blocks:
            kb.value = 0.0

    # Identify original head, body, opacity material indices
    orig_mats = [m.name.lower() if m else "" for m in me.materials]
    idx_body_orig = next((i for i, n in enumerate(orig_mats) if "body" in n), 0)
    idx_head_orig = next((i for i, n in enumerate(orig_mats) if "head" in n), 1)
    idx_opac_orig = next((i for i, n in enumerate(orig_mats) if "opacity" in n), -1)

    is_female_gown = (cid == "celeste")
    garment_tag = "GownMat" if is_female_gown else "SuitMat"

    mat_garment = build_pbr_node_mat(
        f"{cid}_{garment_tag}",
        tex_dict["body_col"],
        tex_dict["body_nrm"],
        tex_dict["body_rgh"],
        normal_str=0.82,
    )
    mat_bodyskin = build_pbr_node_mat(
        f"{cid}_BodySkinMat",
        tex_dict["body_col"],
        tex_dict["body_nrm"],
        tex_dict["body_rgh"],
        normal_str=0.45,
        coat=0.10,
        coat_rough=0.38,
    )
    mat_headskin = build_pbr_node_mat(
        f"{cid}_HeadSkinMat",
        tex_dict["head_col"],
        tex_dict["head_nrm"],
        tex_dict["head_rgh"],
        normal_str=0.52,
        coat=0.14,
        coat_rough=0.35,
    )
    mat_eye = build_pbr_node_mat(
        f"{cid}_EyeMat",
        tex_dict["head_col"],
        None,
        None,
        roughness=0.03,
        coat=1.0,
        coat_rough=0.015,
    )
    mat_hair = None
    if tex_dict["opacity"] is not None:
        mat_hair = build_pbr_node_mat(
            f"{cid}_HairMat",
            tex_dict["opacity"],
            None,
            None,
            roughness=0.68,
            alpha_cut=0.22,
        )

    # Vertex group lookup for eyeballs & hands
    vg_map = {vg.name: vg.index for vg in mesh_obj.vertex_groups}
    eye_vgs = {vg_map[n] for n in ("Bip01 LEye", "Bip01 REye") if n in vg_map}
    hand_vgs = {
        vg_map[n]
        for n in vg_map
        if any(k in n for k in ("Hand", "Finger"))
    }

    eye_verts = set()
    hand_verts = set()
    for v in me.vertices:
        ew = 0.0
        hw = 0.0
        for g in v.groups:
            if g.group in eye_vgs:
                ew += g.weight
            if g.group in hand_vgs:
                hw += g.weight
        if ew > 0.35:
            eye_verts.add(v.index)
        if hw > 0.45:
            hand_verts.add(v.index)

    # Slot table: 0=Garment, 1=BodySkin, 2=HeadSkin, 3=Eye, (4=Hair if present)
    new_poly_mats = []
    for p in me.polygons:
        om = p.material_index
        if om == idx_opac_orig and mat_hair is not None:
            new_poly_mats.append(4)
        elif om == idx_head_orig:
            if all(vi in eye_verts for vi in p.vertices):
                new_poly_mats.append(3)
            else:
                new_poly_mats.append(2)
        else:
            if all(vi in hand_verts for vi in p.vertices):
                new_poly_mats.append(1)
            else:
                new_poly_mats.append(0)

    me.materials.clear()
    me.materials.append(mat_garment)
    me.materials.append(mat_bodyskin)
    me.materials.append(mat_headskin)
    me.materials.append(mat_eye)
    if mat_hair is not None:
        me.materials.append(mat_hair)

    me.polygons.foreach_set("material_index", new_poly_mats)
    for p in me.polygons:
        p.use_smooth = True
    me.update()


def attach_bespoke_accessories(cid, spec, arm_obj, mesh_obj, col):
    """
    Attaches lightweight, precision-fitted 3D luxury accessories bound cleanly to the character's Bip01 skeleton:
      - 24K Gold Wireframe / Executive Spectacles (`viktor`, `chen`) -> weighted 100% to `Bip01 Head`
      - Sculpted Silk Butterfly Bowtie (`dealer`, `arthur`) -> weighted 100% to `Bip01 Neck` / `Bip01 Spine2`
      - Pearl / 24K Gold Drop Earrings (`celeste`, `elena`, `sophia`) -> weighted 100% to `Bip01 Head`
    """
    acc_objs = []
    gold_mat = build_solid_pbr_mat(f"{cid}_Gold24KMat", [0.94, 0.77, 0.36], roughness=0.16, metallic=1.0)

    leye_w = arm_obj.matrix_world @ arm_obj.data.bones["Bip01 LEye"].head_local
    reye_w = arm_obj.matrix_world @ arm_obj.data.bones["Bip01 REye"].head_local
    eye_z = 0.5 * (leye_w.z + reye_w.z)
    eye_x = 0.5 * (abs(leye_w.x) + abs(reye_w.x))
    eye_y = 0.5 * (leye_w.y + reye_w.y)

    # Measure actual front nose bridge & ear surface on mesh_obj
    mw = mesh_obj.matrix_world
    head_verts = [mw @ v.co for v in mesh_obj.data.vertices if abs((mw @ v.co).z - eye_z) < 0.045]
    front_y_at_eye = min((p.y for p in head_verts if abs(p.x) < 0.045), default=eye_y - 0.025)

    # 1. 24K Gold Spectacles
    if spec.get("glasses"):
        bm = bmesh.new()
        lens_mat = build_solid_pbr_mat(f"{cid}_SpecLensMat", [0.85, 0.90, 0.94], roughness=0.04, metallic=0.05, alpha=0.18)
        rim_y = front_y_at_eye - 0.0045
        rx = 0.0205
        rz = 0.0135 if spec["glasses"] == "exec_gold" else 0.0145

        for side in (-1.0, 1.0):
            cx = side * (eye_x + 0.0012)
            cz = eye_z + 0.0022
            n_seg = 28
            ring_pts = [
                Vector((cx + math.cos(2 * math.pi * i / n_seg) * rx, rim_y + 0.0015 * (math.cos(2 * math.pi * i / n_seg) ** 2), cz + math.sin(2 * math.pi * i / n_seg) * rz))
                for i in range(n_seg)
            ]
            # Wireframe tube around lens
            loops = []
            for i in range(n_seg):
                p = ring_pts[i]
                tan = (ring_pts[(i + 1) % n_seg] - ring_pts[(i - 1) % n_seg]).normalized()
                n1 = Vector((0, 1, 0))
                n2 = tan.cross(n1).normalized()
                n1 = n2.cross(tan).normalized()
                r_tube = 0.0011 if (spec["glasses"] != "exec_gold" or math.sin(2 * math.pi * i / n_seg) > -0.1) else 0.00055
                loops.append([bm.verts.new(p + (n1 * math.cos(k * math.pi / 3) + n2 * math.sin(k * math.pi / 3)) * r_tube) for k in range(6)])
            for i in range(n_seg):
                ni = (i + 1) % n_seg
                for k in range(6):
                    nk = (k + 1) % 6
                    f = bm.faces.new((loops[i][k], loops[ni][k], loops[ni][nk], loops[i][nk]))
                    f.material_index = 0

            # Subtle tinted glass lens
            fl = bm.faces.new([bm.verts.new(p + Vector((0, 0.0004, 0))) for p in ring_pts])
            fl.material_index = 1

            # Temple arm back to ear
            hinge = Vector((side * (eye_x + 0.0015 + rx), rim_y + 0.0015, cz + 0.002))
            ear_p = Vector((side * 0.076, eye_y + 0.075, eye_z + 0.005))
            ear_end = Vector((side * 0.073, eye_y + 0.102, eye_z - 0.010))
            t_pts = [hinge, hinge.lerp(ear_p, 0.5), ear_p, ear_end]
            t_loops = []
            for pi, p in enumerate(t_pts):
                tan = (t_pts[min(len(t_pts) - 1, pi + 1)] - t_pts[max(0, pi - 1)]).normalized()
                n1 = Vector((1, 0, 0))
                n2 = tan.cross(n1).normalized()
                n1 = n2.cross(tan).normalized()
                t_loops.append([bm.verts.new(p + (n1 * math.cos(k * math.pi / 2) + n2 * math.sin(k * math.pi / 2)) * 0.00095) for k in range(4)])
            for pi in range(len(t_loops) - 1):
                for k in range(4):
                    nk = (k + 1) % 4
                    f = bm.faces.new((t_loops[pi][k], t_loops[pi + 1][k], t_loops[pi + 1][nk], t_loops[pi][nk]))
                    f.material_index = 0

        # Nasal bridge arch
        bx_max = eye_x + 0.0012 - rx
        b_pts = [
            Vector((-bx_max + 2 * bx_max * (i / 6.0), rim_y - 0.0022 * math.sin(math.pi * i / 6.0), eye_z + 0.0045 + 0.0025 * math.sin(math.pi * i / 6.0)))
            for i in range(7)
        ]
        b_loops = [[bm.verts.new(p + (Vector((0, 1, 0)) * math.cos(k * math.pi / 2) + Vector((0, 0, 1)) * math.sin(k * math.pi / 2)) * 0.00095) for k in range(4)] for p in b_pts]
        for pi in range(len(b_loops) - 1):
            for k in range(4):
                nk = (k + 1) % 4
                f = bm.faces.new((b_loops[pi][k], b_loops[pi + 1][k], b_loops[pi + 1][nk], b_loops[pi][nk]))
                f.material_index = 0

        me_g = bpy.data.meshes.new(f"{cid}_SpectaclesMesh")
        bm.normal_update()
        bm.to_mesh(me_g)
        bm.free()
        for p in me_g.polygons:
            p.use_smooth = True
        me_g.materials.append(gold_mat)
        me_g.materials.append(lens_mat)
        g_obj = bpy.data.objects.new(f"{cid}_Spectacles", me_g)
        col.objects.link(g_obj)
        vg = g_obj.vertex_groups.new(name="Bip01 Head")
        vg.add(list(range(len(me_g.vertices))), 1.0, 'REPLACE')
        g_obj.parent = arm_obj
        g_obj.matrix_parent_inverse = arm_obj.matrix_world.inverted()
        am = g_obj.modifiers.new("Armature", 'ARMATURE')
        am.object = arm_obj
        acc_objs.append(g_obj)

    # 2. Silk Butterfly Bowtie at Top Collar Button (`dealer`, `arthur`)
    if spec.get("bowtie_srgb"):
        neck_w = arm_obj.matrix_world @ arm_obj.data.bones["Bip01 Neck"].head_local
        bz = neck_w.z - 0.033
        collar_verts = [mw @ v.co for v in mesh_obj.data.vertices if abs((mw @ v.co).z - bz) < 0.020 and abs((mw @ v.co).x) < 0.035]
        by = min((p.y for p in collar_verts), default=-0.088) - 0.0075

        bm_bt = bmesh.new()
        nx, nz = 21, 7
        grid = []
        for ix in range(nx):
            u = -1.0 + 2.0 * (ix / (nx - 1.0))
            au = abs(u)
            t_s = min(1.0, max(0.0, (au - 0.08) / 0.72))
            half_h = 0.0075 + 0.0145 * (t_s * t_s * (3 - 2 * t_s))
            wing_y = -0.0038 * math.exp(-(au / 0.18) ** 2) + 0.0030 * (au ** 1.5)
            col_v = []
            for iz in range(nz):
                v = -1.0 + 2.0 * (iz / (nz - 1.0))
                pleat = -0.0016 * math.cos(v * math.pi) * t_s
                col_v.append(bm_bt.verts.new(Vector((u * 0.046, by + wing_y + pleat + 0.002 * v * v, bz + v * half_h))))
            grid.append(col_v)
        for ix in range(nx - 1):
            for iz in range(nz - 1):
                bm_bt.faces.new((grid[ix][iz], grid[ix + 1][iz], grid[ix + 1][iz + 1], grid[ix][iz + 1]))

        bt_mat = build_solid_pbr_mat(f"{cid}_BowtieMat", spec["bowtie_srgb"], roughness=0.28)
        me_bt = bpy.data.meshes.new(f"{cid}_BowtieMesh")
        bm_bt.normal_update()
        bm_bt.to_mesh(me_bt)
        bm_bt.free()
        for p in me_bt.polygons:
            p.use_smooth = True
        me_bt.materials.append(bt_mat)
        bt_obj = bpy.data.objects.new(f"{cid}_Bowtie", me_bt)
        col.objects.link(bt_obj)
        sol = bt_obj.modifiers.new("Solid", 'SOLIDIFY')
        sol.thickness = 0.0048
        bpy.context.view_layer.objects.active = bt_obj
        for o in bpy.context.selected_objects:
            o.select_set(False)
        bt_obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=sol.name)

        vg1 = bt_obj.vertex_groups.new(name="Bip01 Spine2")
        vg2 = bt_obj.vertex_groups.new(name="Bip01 Neck")
        all_vi = list(range(len(bt_obj.data.vertices)))
        vg1.add(all_vi, 0.65, 'REPLACE')
        vg2.add(all_vi, 0.35, 'REPLACE')
        bt_obj.parent = arm_obj
        bt_obj.matrix_parent_inverse = arm_obj.matrix_world.inverted()
        am = bt_obj.modifiers.new("Armature", 'ARMATURE')
        am.object = arm_obj
        acc_objs.append(bt_obj)

    # 3. Pearl / 24K Gold Drop Earrings (`celeste`, `elena`, `sophia`)
    if spec.get("earrings"):
        bm_e = bmesh.new()
        pearl_mat = build_solid_pbr_mat(f"{cid}_PearlMat", [0.96, 0.94, 0.90], roughness=0.15)
        is_pearl = (spec["earrings"] == "pearl")
        for side in (-1.0, 1.0):
            # Locate actual earlobe vertex around x ~ side*0.072, z ~ eye_z - 0.032
            ear_cands = [
                mw @ v.co
                for v in mesh_obj.data.vertices
                if (side * (mw @ v.co).x > 0.058) and abs((mw @ v.co).z - (eye_z - 0.028)) < 0.022
            ]
            if ear_cands:
                lobe = min(ear_cands, key=lambda p: p.z + abs(p.y - (eye_y + 0.072)) * 0.5)
            else:
                lobe = Vector((side * 0.072, eye_y + 0.072, eye_z - 0.032))
            r1 = bmesh.ops.create_uvsphere(bm_e, u_segments=10, v_segments=8, radius=0.0028, matrix=Matrix.Translation(lobe + Vector((side * 0.002, 0, -0.002))))
            for v in r1["verts"]:
                for f in v.link_faces:
                    f.material_index = 0
            r2 = bmesh.ops.create_uvsphere(bm_e, u_segments=12, v_segments=10, radius=0.0044, matrix=Matrix.Translation(lobe + Vector((side * 0.0025, 0, -0.010))))
            for v in r2["verts"]:
                for f in v.link_faces:
                    f.material_index = 1 if is_pearl else 0

        me_e = bpy.data.meshes.new(f"{cid}_EarringsMesh")
        bm_e.normal_update()
        bm_e.to_mesh(me_e)
        bm_e.free()
        for p in me_e.polygons:
            p.use_smooth = True
        me_e.materials.append(gold_mat)
        me_e.materials.append(pearl_mat)
        e_obj = bpy.data.objects.new(f"{cid}_Earrings", me_e)
        col.objects.link(e_obj)
        vg = e_obj.vertex_groups.new(name="Bip01 Head")
        vg.add(list(range(len(me_e.vertices))), 1.0, 'REPLACE')
        e_obj.parent = arm_obj
        e_obj.matrix_parent_inverse = arm_obj.matrix_world.inverted()
        am = e_obj.modifiers.new("Armature", 'ARMATURE')
        am.object = arm_obj
        acc_objs.append(e_obj)

    return acc_objs


def calc_chain_frame(arm_obj, bname, child_name, fwd_vec):
    b = arm_obj.data.bones[bname]
    hw = arm_obj.matrix_world @ b.head_local
    if child_name and child_name in arm_obj.data.bones:
        tw = arm_obj.matrix_world @ arm_obj.data.bones[child_name].head_local
    elif bname.endswith("Head"):
        tw = hw + Vector((0, 0, 0.20))
    else:
        pw = arm_obj.matrix_world @ b.parent.head_local if b.parent else (hw - Vector((0, 0, 0.05)))
        tw = hw + (hw - pw)
    e1 = (tw - hw)
    if e1.length < 1e-6:
        e1 = Vector((0, 0, 1))
    e1.normalize()
    f_ref = Vector((0, 0, 1)) if abs(e1.dot(fwd_vec)) > 0.78 else fwd_vec
    e2 = f_ref - e1 * f_ref.dot(e1)
    if e2.length < 1e-6:
        e2 = Vector((1, 0, 0)) - e1 * e1.x
    e2.normalize()
    e3 = e1.cross(e2).normalized()
    A = Matrix(((e1.x, e2.x, e3.x), (e1.y, e2.y, e3.y), (e1.z, e2.z, e3.z)))
    R0 = (arm_obj.matrix_world @ b.matrix_local).to_3x3().normalized()
    return R0, A


def bake_mocap_nla_tracks(cid, spec, dst_arm, mesh_obj):
    """
    Imports each Mixamo optical mocap clip, retargets every limb + 5-finger phalanx onto Rocketbox Bip01,
    calibrates exact VIP Armchair cushion height (z=0.528m), carpet sole contact (z=0.000m), and ScrollArm clearance,
    and pushes each baked Action cleanly onto an NLA track on `dst_arm`!
    """
    if not dst_arm.animation_data:
        dst_arm.animation_data_create()
    # Clear any old NLA tracks or active action
    for tr in list(dst_arm.animation_data.nla_tracks):
        dst_arm.animation_data.nla_tracks.remove(tr)
    dst_arm.animation_data.action = None

    is_seated = (spec["pose_mode"] == "seated_vip")
    is_female = (spec["gender"] == "female")

    dst_mw_inv = dst_arm.matrix_world.inverted()
    dst_mw3_inv = dst_arm.matrix_world.to_3x3().normalized().inverted()
    dst_fwd_v = Vector((0.0, -1.0, 0.0))

    baked_names = []

    for clip_name, fbx_file, f_start, f_end, f_step in spec["clips"]:
        fbx_path = os.path.join(MOCAP_DIR, fbx_file)
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=fbx_path)
        src_objs = [o for o in bpy.data.objects if o not in before]
        src_arm = next(o for o in src_objs if o.type == 'ARMATURE')

        # Align src_arm facing direction at mid-frame strictly toward -Y (table center)
        f_mid = int((f_start + f_end) * 0.5)
        bpy.context.scene.frame_set(f_mid)
        bpy.context.view_layer.update()

        if is_seated:
            hip_p = (src_arm.matrix_world @ src_arm.pose.bones["mixamorig:LeftUpLeg"].matrix).translation
            knee_p = (src_arm.matrix_world @ src_arm.pose.bones["mixamorig:LeftLeg"].matrix).translation
            d_xy = Vector((knee_p.x - hip_p.x, knee_p.y - hip_p.y, 0.0))
        else:
            ft_p = (src_arm.matrix_world @ src_arm.pose.bones["mixamorig:LeftFoot"].matrix).translation
            to_p = (src_arm.matrix_world @ src_arm.pose.bones["mixamorig:LeftToeBase"].matrix).translation
            d_xy = Vector((to_p.x - ft_p.x, to_p.y - ft_p.y, 0.0))

        yaw_fix = math.atan2(d_xy.x, -d_xy.y)
        src_arm.rotation_euler = (src_arm.rotation_euler.x, src_arm.rotation_euler.y, src_arm.rotation_euler.z + yaw_fix)
        bpy.context.view_layer.update()

        src_toe_v = (src_arm.matrix_world @ src_arm.data.bones["mixamorig:LeftToeBase"].head_local) - (src_arm.matrix_world @ src_arm.data.bones["mixamorig:LeftFoot"].head_local)
        src_fwd_v = Vector((src_toe_v.x, src_toe_v.y, 0.0)).normalized()

        retarget_const = {}
        for s_b, s_c, d_b, d_c in CHAIN_CHILD:
            if s_b in src_arm.data.bones and d_b in dst_arm.data.bones:
                Rs0, As = calc_chain_frame(src_arm, s_b, s_c, src_fwd_v)
                Rd0, Ad = calc_chain_frame(dst_arm, d_b, d_c, dst_fwd_v)
                retarget_const[(s_b, d_b)] = Rs0.transposed() @ As @ Ad.transposed() @ Rd0

        # Measure reference hip translation at f_start so subtle breathing hip sway is preserved without drifting off chair!
        bpy.context.scene.frame_set(f_start)
        bpy.context.view_layer.update()
        hip_ref_w = (src_arm.matrix_world @ src_arm.pose.bones["mixamorig:Hips"].matrix).translation.copy()

        act_full_name = f"{cid}_{clip_name}"
        old_act = bpy.data.actions.get(act_full_name)
        if old_act:
            bpy.data.actions.remove(old_act)
        new_act = bpy.data.actions.new(name=act_full_name)
        dst_arm.animation_data.action = new_act

        for pb in dst_arm.pose.bones:
            pb.rotation_mode = 'QUATERNION'
            pb.matrix_basis.identity()
        bpy.context.view_layer.update()

        # Calibrate exact vertical z_offset on first frame
        z_sole_shift = None
        out_frame = 1

        # Optional downward thigh pitch adjustment (-5 deg around world X) so seated shoes rest solidly on carpet while glutes sit at z=0.535m!
        R_thigh_drop = Euler((math.radians(-6.5 if not is_female else -4.5), 0.0, 0.0), 'XYZ').to_matrix() if is_seated else Matrix.Identity(3)
        # Subtle outward upper-arm clearance (+3.5 deg) so elbows/forearms rest cleanly above/inside ScrollArm leather armrests
        R_arm_clear_L = Euler((math.radians(3.0), math.radians(-3.5), 0.0), 'XYZ').to_matrix() if is_seated else Matrix.Identity(3)
        R_arm_clear_R = Euler((math.radians(3.0), math.radians(3.5), 0.0), 'XYZ').to_matrix() if is_seated else Matrix.Identity(3)
        # Seated_Idle.fbx has the actor looking down at lap; negative X world pitch (-13.5 deg per Neck & Head) lifts gaze commandingly across the poker table!
        R_head_gaze_lift = Euler((math.radians(-13.5), 0.0, 0.0), 'XYZ').to_matrix() if (is_seated and fbx_file == "Seated_Idle.fbx") else Matrix.Identity(3)

        keyed_bones = ["Bip01 Pelvis"] + [d_b for _, _, d_b, _ in CHAIN_CHILD if d_b in dst_arm.pose.bones and d_b != "Bip01 Pelvis"]

        for f_src in range(f_start, f_end + 1, f_step):
            bpy.context.scene.frame_set(f_src)
            bpy.context.view_layer.update()

            for s_b, _, d_b, _ in CHAIN_CHILD:
                if (s_b, d_b) not in retarget_const:
                    continue
                spb = src_arm.pose.bones[s_b]
                dpb = dst_arm.pose.bones[d_b]
                Rs_f = (src_arm.matrix_world @ spb.matrix).to_3x3().normalized()
                Rd_w = Rs_f @ retarget_const[(s_b, d_b)]

                if is_seated:
                    if d_b in ("Bip01 L Thigh", "Bip01 R Thigh"):
                        Rd_w = R_thigh_drop @ Rd_w
                    elif d_b in ("Bip01 Neck", "Bip01 Head") and fbx_file == "Seated_Idle.fbx":
                        Rd_w = R_head_gaze_lift @ Rd_w
                    elif d_b == "Bip01 L UpperArm" and clip_name.startswith("Idle"):
                        Rd_w = R_arm_clear_L @ Rd_w
                    elif d_b == "Bip01 R UpperArm" and clip_name.startswith("Idle"):
                        Rd_w = R_arm_clear_R @ Rd_w

                Rd_arm = dst_mw3_inv @ Rd_w
                loc = dpb.matrix.translation.copy()
                nm = Rd_arm.to_4x4()
                nm.translation = loc
                dpb.matrix = nm
                bpy.context.view_layer.update()

            # Position Pelvis cleanly on SeatCushion (seated) or standing floor (dealer) with natural mocap micro-sway!
            hip_cur_w = (src_arm.matrix_world @ src_arm.pose.bones["mixamorig:Hips"].matrix).translation
            hip_delta = (hip_cur_w - hip_ref_w) * 0.45

            pelvis_pb = dst_arm.pose.bones["Bip01 Pelvis"]
            pelvis_w = dst_arm.matrix_world @ pelvis_pb.matrix

            if z_sole_shift is None:
                if is_seated:
                    # Target glutes resting right on SeatCushion (z=0.5225m -> pelvis bone center z=0.542m for male, 0.532m for female)
                    base_pz = 0.536 if is_female else 0.546
                    pelvis_w.translation = Vector((0.0, 0.025, base_pz))
                    pelvis_pb.matrix = dst_mw_inv @ pelvis_w
                    bpy.context.view_layer.update()
                    deps = bpy.context.evaluated_depsgraph_get()
                    em = mesh_obj.evaluated_get(deps).to_mesh()
                    mw = mesh_obj.matrix_world
                    z_min = min((mw @ v.co).z for v in em.vertices)
                    mesh_obj.evaluated_get(deps).to_mesh_clear()
                    # Ensure shoes never sink below z=0.000
                    z_sole_shift = max(base_pz, base_pz + (0.001 - z_min) if z_min < 0.0 else base_pz - min(0.022, z_min * 0.5))
                else:
                    pelvis_w.translation = Vector((0.0, 0.0, pelvis_w.translation.z))
                    pelvis_pb.matrix = dst_mw_inv @ pelvis_w
                    bpy.context.view_layer.update()
                    deps = bpy.context.evaluated_depsgraph_get()
                    em = mesh_obj.evaluated_get(deps).to_mesh()
                    mw = mesh_obj.matrix_world
                    z_min = min((mw @ v.co).z for v in em.vertices)
                    mesh_obj.evaluated_get(deps).to_mesh_clear()
                    z_sole_shift = pelvis_w.translation.z + (0.001 - z_min)

            base_y = 0.025 if is_seated else 0.0
            pelvis_w.translation = Vector((
                max(-0.025, min(0.025, hip_delta.x)),
                base_y + max(-0.020, min(0.020, hip_delta.y)),
                z_sole_shift + max(-0.015, min(0.018, hip_delta.z)),
            ))
            pelvis_pb.matrix = dst_mw_inv @ pelvis_w
            bpy.context.view_layer.update()

            # Insert keyframes at compact 24fps timeline (out_frame = 1, 2, 3...)
            for bn in keyed_bones:
                pb = dst_arm.pose.bones[bn]
                pb.keyframe_insert(data_path="rotation_quaternion", frame=out_frame)
                if bn == "Bip01 Pelvis":
                    pb.keyframe_insert(data_path="location", frame=out_frame)
            out_frame += 1

        # Push baked action onto its own NLA track named strictly `clip_name` (e.g. "Idle", "Talk", "Fold", "Win"!)
        track = dst_arm.animation_data.nla_tracks.new()
        track.name = clip_name
        strip = track.strips.new(clip_name, 1, new_act)
        strip.name = clip_name
        track.mute = False
        baked_names.append((clip_name, out_frame - 1))

        # Remove temporary Mixamo armature & action
        if src_arm.animation_data and src_arm.animation_data.action:
            bpy.data.actions.remove(src_arm.animation_data.action)
        for o in src_objs:
            bpy.data.objects.remove(o, do_unlink=True)

    # Set active pose to Frame 1 of Idle so static preview / bind rest looks natural!
    dst_arm.animation_data.action = None
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    return baked_names


def build_and_export_v11_character(cid, render_preview_dir=None):
    spec = CHARACTER_CAST_V11[cid]
    col = ensure_collection(f"ExportV11_{cid}")
    col.hide_viewport = False
    col.hide_render = False

    bpy.context.scene.render.fps = 24

    # 1. Import Rocketbox Facial FBX
    fbx_path = os.path.join(RB_RAW_DIR, cid, spec["fbx"])
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=fbx_path)
    added = [o for o in bpy.data.objects if o not in before]
    for o in added:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)

    arm_obj = next(o for o in added if o.type == 'ARMATURE')
    mesh_obj = next(o for o in added if o.type == 'MESH')
    arm_obj.name = f"{cid}_Armature"
    mesh_obj.name = f"{cid}_Mesh"

    # 2. Grade 2K PBR Textures + Flip DirectX Normals + Build Physical Roughness
    tex_dict = grade_character_textures(cid, spec)

    # 3. Prune 176 -> 38 Shape Keys & Split EyeMat / HeadSkinMat / BodySkinMat / SuitMat / HairMat
    split_materials_and_prune_shapekeys(cid, spec, mesh_obj, tex_dict)

    # 4. Attach Bespoke 24K Spectacles, Silk Butterfly Bowties & Pearl/Gold Drop Earrings
    acc_objs = attach_bespoke_accessories(cid, spec, arm_obj, mesh_obj, col)

    # 5. Retarget & Bake Real Mixamo Optical Mocap Clips onto NLA Tracks
    baked_clips = bake_mocap_nla_tracks(cid, spec, arm_obj, mesh_obj)

    # 6. Export Optimized WebP + Multi-NLA + 38-MorphTarget .glb!
    glb_path = os.path.join(EXPORT_GLB_DIR, spec["glb"])
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in col.objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj

    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        use_selection=True,
        export_format='GLB',
        export_yup=True,
        export_apply=False,
        export_image_format='WEBP',
        export_image_quality=88,
        export_skins=True,
        export_all_influences=False,
        export_morph=True,
        export_morph_normal=True,
        export_morph_tangent=False,
        export_animations=True,
        export_animation_mode='NLA_TRACKS',
        export_nla_strips=True,
        export_optimize_animation_size=True,
        export_texcoords=True,
        export_normals=True,
        export_materials='EXPORT',
    )

    preview_path = None
    if render_preview_dir:
        os.makedirs(render_preview_dir, exist_ok=True)
        # Mute secondary NLA tracks during preview still render so character stands/sits in pure Idle pose!
        if arm_obj.animation_data:
            for tr in arm_obj.animation_data.nla_tracks:
                tr.mute = (tr.name != "Idle")
        bpy.context.scene.frame_set(12)
        bpy.context.view_layer.update()

        for c in bpy.data.collections:
            if c != col:
                c.hide_render = True
        col.hide_render = False
        cam = bpy.context.scene.camera
        if cam:
            cam.data.lens = 72
            if spec["pose_mode"] == "standing_dealer":
                cam.location = Vector((0.24, -1.08, 1.62))
                look_t = Vector((0.0, 0.0, 1.50))
            else:
                cam.location = Vector((0.26, -1.05, 1.24))
                look_t = Vector((0.0, 0.02, 1.13))
            d = look_t - cam.location
            cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
            preview_path = os.path.join(render_preview_dir, f"v11_portrait_{cid}.png")
            bpy.context.scene.render.filepath = preview_path
            bpy.ops.render.render(write_still=True)

    size_mb = round(os.path.getsize(glb_path) / (1024 * 1024), 2)
    return {
        "id": cid,
        "glb": glb_path,
        "size_mb": size_mb,
        "clips": baked_clips,
        "accessories": [a.name for a in acc_objs],
        "shape_keys": len(mesh_obj.data.shape_keys.key_blocks) if mesh_obj.data.shape_keys else 0,
        "preview": preview_path,
    }
