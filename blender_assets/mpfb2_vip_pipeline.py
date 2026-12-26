"""
MPFB2 Photorealistic 8-VIP Character Generation, 38-Blendshape & Mixamo Optical Mocap Pipeline
for MONTE CARLO ROYAL HOLD'EM.

IMPORTANT: Per explicit user instruction ("荷官不替换。"), `dealer.glb` is STRICTLY EXCLUDED
and NEVER overwritten. Only the 8 Seated VIP AI Opponents (`vip_*.glb`) are built and exported.
"""

import bpy
import bmesh
import math
import os
import json
import numpy as np
from mathutils import Vector, Matrix, Euler

from bl_ext.blender_org.mpfb.services import (
    AssetService,
    ClothesService,
    FaceService,
    HumanService,
    LocationService,
    ObjectService,
    TargetService,
)

BASE_DIR = "/Users/zhaojunming/CreativeProject/AI Game/blender_assets"
MOCAP_DIR = os.path.join(BASE_DIR, "mixamo_mocap")
BAKED_MPFB_DIR = os.path.join(BASE_DIR, "baked_mpfb2")
EXPORT_GLB_DIR = "/Users/zhaojunming/CreativeProject/AI Game/public/models"

os.makedirs(BAKED_MPFB_DIR, exist_ok=True)
os.makedirs(EXPORT_GLB_DIR, exist_ok=True)

# Map MPFB2 visemes02 + faceunits01 target names -> Exact 38 Blendshape Names expected by Characters.tsx & voiceEngine.ts
MPFB_TO_ENGINE_SHAPES = {
    # 15 Oculus / Meta Lip-Sync Visemes
    "viseme_sil": "AA_VI_00_Sil",
    "viseme_PP": "AA_VI_01_PP",
    "viseme_FF": "AA_VI_02_FF",
    "viseme_TH": "AA_VI_03_TH",
    "viseme_DD": "AA_VI_04_DD",
    "viseme_kk": "AA_VI_05_KK",
    "viseme_CH": "AA_VI_06_CH",
    "viseme_SS": "AA_VI_07_SS",
    "viseme_nn": "AA_VI_08_nn",
    "viseme_RR": "AA_VI_09_RR",
    "viseme_aa": "AA_VI_10_aa",
    "viseme_E": "AA_VI_11_E",
    "viseme_I": "AA_VI_12_I",
    "viseme_O": "AA_VI_13_O",
    "viseme_U": "AA_VI_14_U",
    # 25 Apple ARKit Facial Micro-Expression & Blink Blendshapes
    "browDownLeft": "AK_01_BrowDownLeft",
    "browDownRight": "AK_02_BrowDownRight",
    "browInnerUp": "AK_03_BrowInnerUp",
    "browOuterUpLeft": "AK_04_BrowOuterUpLeft",
    "browOuterUpRight": "AK_05_BrowOuterUpRight",
    "cheekSquintLeft": "AK_07_CheekSquintLeft",
    "cheekSquintRight": "AK_08_CheekSquintRight",
    "eyeBlinkLeft": "AK_09_EyeBlinkLeft",
    "eyeBlinkRight": "AK_10_EyeBlinkRight",
    "eyeSquintLeft": "AK_19_EyeSquintLeft",
    "eyeSquintRight": "AK_20_EyeSquintRight",
    "eyeWideLeft": "AK_21_EyeWideLeft",
    "eyeWideRight": "AK_22_EyeWideRight",
    "jawOpen": "AK_25_JawOpen",
    "mouthClose": "AK_27_MouthClose",
    "mouthFrownLeft": "AK_30_MouthFrownLeft",
    "mouthFrownRight": "AK_31_MouthFrownRight",
    "mouthFunnel": "AK_32_MouthFunnel",
    "mouthPressLeft": "AK_36_MouthPressLeft",
    "mouthPressRight": "AK_37_MouthPressRight",
    "mouthPucker": "AK_38_MouthPucker",
    "mouthSmileLeft": "AK_44_MouthSmileLeft",
    "mouthSmileRight": "AK_45_MouthSmileRight",
    "noseSneerLeft": "AK_50_NoseSneerLeft",
    "noseSneerRight": "AK_51_NoseSneerRight",
}

KEEP_ENGINE_SHAPE_NAMES = {"Basis"} | set(MPFB_TO_ENGINE_SHAPES.values())

# Exact bone rename map: MPFB2 `mixamo` rig -> `Bip01 ...` expected by Characters.tsx
MIXAMO_TO_BIP01 = {
    "mixamorig:Hips": "Bip01 Pelvis",
    "mixamorig:Spine": "Bip01 Spine",
    "mixamorig:Spine1": "Bip01 Spine1",
    "mixamorig:Spine2": "Bip01 Spine2",
    "mixamorig:Neck": "Bip01 Neck",
    "mixamorig:Head": "Bip01 Head",
    "mixamorig:LeftShoulder": "Bip01 L Clavicle",
    "mixamorig:LeftArm": "Bip01 L UpperArm",
    "mixamorig:LeftForeArm": "Bip01 L Forearm",
    "mixamorig:LeftHand": "Bip01 L Hand",
    "mixamorig:RightShoulder": "Bip01 R Clavicle",
    "mixamorig:RightArm": "Bip01 R UpperArm",
    "mixamorig:RightForeArm": "Bip01 R Forearm",
    "mixamorig:RightHand": "Bip01 R Hand",
    "mixamorig:LeftUpLeg": "Bip01 L Thigh",
    "mixamorig:LeftLeg": "Bip01 L Calf",
    "mixamorig:LeftFoot": "Bip01 L Foot",
    "mixamorig:LeftToeBase": "Bip01 L Toe0",
    "mixamorig:RightUpLeg": "Bip01 R Thigh",
    "mixamorig:RightLeg": "Bip01 R Calf",
    "mixamorig:RightFoot": "Bip01 R Foot",
    "mixamorig:RightToeBase": "Bip01 R Toe0",
}
for _smx, _srb in [("Left", "L"), ("Right", "R")]:
    for _fi, _mname in enumerate(["Thumb", "Index", "Middle", "Ring", "Pinky"]):
        MIXAMO_TO_BIP01[f"mixamorig:{_smx}Hand{_mname}1"] = f"Bip01 {_srb} Finger{_fi}"
        MIXAMO_TO_BIP01[f"mixamorig:{_smx}Hand{_mname}2"] = f"Bip01 {_srb} Finger{_fi}1"
        MIXAMO_TO_BIP01[f"mixamorig:{_smx}Hand{_mname}3"] = f"Bip01 {_srb} Finger{_fi}2"

# Anatomical Child-Chain Bone Map for Mixamo FBX Optical Mocap -> Bip01 Retargeting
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


# 8 Distinct Photorealistic MPFB2 Seated VIP Opponents (Dealer strictly excluded!)
VIP_CAST_MPFB2 = {
    "viktor": {
        "glb": "vip_viktor.glb",
        "gender": "male",
        "macro": {
            "gender": 1.0,
            "age": 0.42,
            "muscle": 0.56,
            "weight": 0.42,
            "proportions": 0.54,
            "height": 0.60,
            "cupsize": 0.5,
            "firmness": 0.5,
            "race": {"caucasian": 0.96, "asian": 0.02, "african": 0.02},
        },
        "sculpt_targets": [
            ("head-rectangular", 0.42),
            ("l-cheek-bones-incr", 0.52),
            ("r-cheek-bones-incr", 0.52),
            ("l-cheek-volume-decr", 0.30),
            ("r-cheek-volume-decr", 0.30),
            ("chin-bones-incr", 0.40),
            ("nose-greek-incr", 0.38),
            ("eyebrows-angle-down", 0.22),
        ],
        "skin_mhmat": "young_caucasian_male2/young_caucasian_male2.mhmat",
        "skin_tint": [1.0, 0.96, 0.93],
        "pore_strength": 0.34,
        "eye_mhmat": "materials/ice.mhmat",
        "eyebrows": "mindfront_eyebrows_02/mindfront_eyebrows_02.mhclo",
        "brow_srgb": [0.13, 0.095, 0.065],
        "lash_srgb": [0.045, 0.035, 0.030],
        "eyelashes": "mindfront_eyelashes_01/mindfront_eyelashes_01.mhclo",
        "hair": "short04/short04.mhclo",
        "hair_alt_mat": "short04/toigo_short_04_brown/toigo_short_04_brown.mhmat",
        "hair_tint": [0.58, 0.44, 0.32],
        "suit": "male_elegantsuit01/male_elegantsuit01.mhclo",
        "suit_alt_mat": "male_elegantsuit01/male_elegantsuit01.mhmat",
        "shoes": "shoes03/shoes03.mhclo",
        "nails": "mindfront_nails_01_short/mindfront_nails_01_short.mhclo",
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
    "lorenzo": {
        "glb": "vip_lorenzo.glb",
        "gender": "male",
        "macro": {
            "gender": 1.0,
            "age": 0.46,
            "muscle": 0.62,
            "weight": 0.46,
            "proportions": 0.55,
            "height": 0.58,
            "cupsize": 0.5,
            "firmness": 0.5,
            "race": {"caucasian": 0.88, "asian": 0.06, "african": 0.06},
        },
        "sculpt_targets": [
            ("head-diamond", 0.36),
            ("chin-cleft-incr", 0.38),
            ("chin-prominent-incr", 0.32),
            ("nose-hump-incr", 0.24),
            ("mouth-angles-up", 0.18),
        ],
        "skin_mhmat": "jartur69_middleage_slavic_male_with_genitals_and_beard/jartur69_middleage_slavic_male_with_genitals_and_beard.mhmat",
        "skin_tint": [1.02, 0.95, 0.88],
        "pore_strength": 0.48,
        "eye_mhmat": "materials/bobby_03_diffuse_amber_eyes/bobby_03_diffuse_amber_eyes.mhmat",
        "eyebrows": "mindfront_eyebrows_05/mindfront_eyebrows_05.mhclo",
        "brow_srgb": [0.065, 0.048, 0.038],
        "lash_srgb": [0.035, 0.028, 0.025],
        "eyelashes": "mindfront_eyelashes_01/mindfront_eyelashes_01.mhclo",
        "hair": "short02/short02.mhclo",
        "hair_alt_mat": "short02/bogdan666_short_02_brown/bogdan666_short_02_brown.mhmat",
        "hair_tint": [0.42, 0.32, 0.25],
        "suit": "toigo_suit_with_dinner_jacket/toigo_suit_with_dinner_jacket.mhclo",
        "shoes": "shoes03/shoes03.mhclo",
        "nails": "mindfront_nails_01_short/mindfront_nails_01_short.mhclo",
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
        "macro": {
            "gender": 1.0,
            "age": 0.84,
            "muscle": 0.42,
            "weight": 0.56,
            "proportions": 0.50,
            "height": 0.56,
            "cupsize": 0.5,
            "firmness": 0.5,
            "race": {"caucasian": 0.98, "asian": 0.01, "african": 0.01},
        },
        "sculpt_targets": [
            ("head-age-incr", 0.55),
            ("head-oval", 0.35),
            ("l-eye-bag-incr", 0.38),
            ("r-eye-bag-incr", 0.38),
            ("mouth-laugh-lines-out", 0.45),
            ("nose-curve-convex", 0.25),
        ],
        "skin_mhmat": "old_caucasian_male/old_caucasian_male.mhmat",
        "skin_tint": [1.0, 0.96, 0.93],
        "pore_strength": 0.52,
        "eye_mhmat": "materials/bobby_03_diffuse_grey_eyes/bobby_03_diffuse_grey_eyes.mhmat",
        "eyebrows": "mindfront_eyebrows_08/mindfront_eyebrows_08.mhclo",
        "brow_srgb": [0.48, 0.48, 0.50],
        "lash_srgb": [0.16, 0.15, 0.15],
        "eyelashes": "mindfront_eyelashes_01/mindfront_eyelashes_01.mhclo",
        "hair": "short02/short02.mhclo",
        "hair_alt_mat": "short02/bogdan666_short_02_gray/bogdan666_short_02_gray.mhmat",
        "beard": "grinsegold_beard_sigmund_wip/grinsegold_beard_sigmund_wip.mhclo",
        "suit": "toigo_suit_with_jacket_and_bowtie/toigo_suit_with_jacket_and_bowtie.mhclo",
        "shoes": "shoes03/shoes03.mhclo",
        "nails": "mindfront_nails_01_short/mindfront_nails_01_short.mhclo",
        "clips": [
            ("Idle", "Sitting_Idle_3.fbx", 1, 129, 2),
            ("Idle_Alt", "Seated_Idle.fbx", 1, 125, 2),
            ("Talk", "Sitting_Talking_2.fbx", 100, 260, 2),
            ("Fold", "Sitting_Disapproval.fbx", 1, 115, 2),
            ("Disbelief", "Sitting_Disbelief.fbx", 1, 135, 2),
            ("Win", "Sitting_Clap.fbx", 1, 145, 2),
        ],
    },
    "celeste": {
        "glb": "vip_celeste.glb",
        "gender": "female",
        "macro": {
            "gender": 0.0,
            "age": 0.38,
            "muscle": 0.42,
            "weight": 0.40,
            "proportions": 0.54,
            "height": 0.54,
            "cupsize": 0.48,
            "firmness": 0.62,
            "race": {"caucasian": 0.94, "asian": 0.04, "african": 0.02},
        },
        "sculpt_targets": [
            ("head-invertedtriangular", 0.32),
            ("l-cheek-bones-incr", 0.45),
            ("r-cheek-bones-incr", 0.45),
            ("mouth-cupidsbow-incr", 0.34),
            ("nose-compression-compress", 0.22),
        ],
        "skin_mhmat": "toigo_light_skin_with_natural_makeup/toigo_light_skin_with_natural_makeup.mhmat",
        "skin_tint": [1.01, 0.96, 0.93],
        "pore_strength": 0.16,
        "eye_mhmat": "materials/green.mhmat",
        "eyebrows": "mindfront_eyebrows_03/mindfront_eyebrows_03.mhclo",
        "brow_srgb": [0.16, 0.095, 0.060],
        "lash_srgb": [0.030, 0.024, 0.022],
        "eyelashes": "mindfront_eyelashes_03/mindfront_eyelashes_03.mhclo",
        "hair": "elvs_50s_updo/elvs_50s_updo.mhclo",
        "hair_tint": [0.46, 0.28, 0.19],
        "suit": "elvs_simple_fashion_dress_2/elvs_simple_fashion_dress_2.mhclo",
        "is_gown": True,
        "shoes": "cortu_t-bar/cortu_t-bar.mhclo",
        "nails": "grinsegold_fingernails_female_natural/grinsegold_fingernails_female_natural.mhclo",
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
    "chen": {
        "glb": "vip_chen.glb",
        "gender": "male",
        "macro": {
            "gender": 1.0,
            "age": 0.62,
            "muscle": 0.48,
            "weight": 0.54,
            "proportions": 0.50,
            "height": 0.52,
            "cupsize": 0.5,
            "firmness": 0.5,
            "race": {"asian": 0.94, "caucasian": 0.05, "african": 0.01},
        },
        "sculpt_targets": [
            ("head-oval", 0.36),
            ("l-eye-epicanthus-in", 0.50),
            ("r-eye-epicanthus-in", 0.50),
            ("l-cheek-bones-incr", 0.36),
            ("r-cheek-bones-incr", 0.36),
            ("chin-prominent-incr", 0.22),
        ],
        "skin_mhmat": "middleage_asian_male/middleage_asian_male.mhmat",
        "skin_tint": [1.0, 0.96, 0.91],
        "pore_strength": 0.32,
        "eye_mhmat": "materials/mindfront_brown_eye_02/mindfront_brown_eye_02.mhmat",
        "eyebrows": "mindfront_eyebrows_06/mindfront_eyebrows_06.mhclo",
        "brow_srgb": [0.045, 0.040, 0.038],
        "lash_srgb": [0.030, 0.028, 0.028],
        "eyelashes": "mindfront_eyelashes_01/mindfront_eyelashes_01.mhclo",
        "hair": "short04/short04.mhclo",
        "hair_alt_mat": "short04/toigo_short_04_brown/toigo_short_04_brown.mhmat",
        "hair_tint": [0.22, 0.22, 0.25],
        "suit": "toigo_male_double-breasted_suit/toigo_male_double-breasted_suit.mhclo",
        "shoes": "shoes03/shoes03.mhclo",
        "nails": "mindfront_nails_01_short/mindfront_nails_01_short.mhclo",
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
    "elena": {
        "glb": "vip_elena.glb",
        "gender": "female",
        "macro": {
            "gender": 0.0,
            "age": 0.28,
            "muscle": 0.45,
            "weight": 0.36,
            "proportions": 0.56,
            "height": 0.58,
            "cupsize": 0.45,
            "firmness": 0.68,
            "race": {"caucasian": 0.95, "asian": 0.05, "african": 0.0},
        },
        "sculpt_targets": [
            ("head-diamond", 0.32),
            ("l-cheek-bones-incr", 0.52),
            ("r-cheek-bones-incr", 0.52),
            ("eyebrows-angle-up", 0.22),
            ("chin-height-decr", 0.16),
        ],
        "skin_mhmat": "skalldyrssuppe_creamy_female/skalldyrssuppe_creamy_female.mhmat",
        "skin_tint": [1.01, 0.97, 0.95],
        "pore_strength": 0.15,
        "eye_mhmat": "materials/nyloseth_sapphire_blue_eyes/nyloseth_sapphire_blue_eyes.mhmat",
        "eyebrows": "mindfront_eyebrows_01/mindfront_eyebrows_01.mhclo",
        "brow_srgb": [0.26, 0.20, 0.14],
        "lash_srgb": [0.040, 0.032, 0.028],
        "eyelashes": "mindfront_eyelashes_04/mindfront_eyelashes_04.mhclo",
        "hair": "elvs_short_daisy_hair/elvs_short_daisy_hair.mhclo",
        "hair_tint": [0.96, 0.88, 0.74],
        "suit": "elvs_halter_dress_knee_length/elvs_halter_dress_knee_length.mhclo",
        "suit_tint": [0.16, 0.26, 0.58],  # Midnight Sapphire Haute Couture Velvet
        "is_gown": True,
        "shoes": "cortu_t-bar/cortu_t-bar.mhclo",
        "nails": "grinsegold_fingernails_female_natural/grinsegold_fingernails_female_natural.mhclo",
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
    "marcus": {
        "glb": "vip_marcus.glb",
        "gender": "male",
        "macro": {
            "gender": 1.0,
            "age": 0.58,
            "muscle": 0.72,
            "weight": 0.66,
            "proportions": 0.52,
            "height": 0.66,
            "cupsize": 0.5,
            "firmness": 0.5,
            "race": {"caucasian": 0.95, "asian": 0.02, "african": 0.03},
        },
        "sculpt_targets": [
            ("head-rectangular", 0.50),
            ("chin-bones-incr", 0.52),
            ("chin-jaw-drop-incr", 0.22),
            ("forehead-temple-incr", 0.30),
        ],
        "skin_mhmat": "jartur69_middleage_slavic_male_with_genitals_and_beard/jartur69_middleage_slavic_male_with_genitals_and_beard.mhmat",
        "skin_tint": [1.02, 0.94, 0.87],
        "pore_strength": 0.48,
        "eye_mhmat": "materials/bobby_03_diffuse_hazel_eyes/bobby_03_diffuse_hazel_eyes.mhmat",
        "eyebrows": "mindfront_eyebrows_11/mindfront_eyebrows_11.mhclo",
        "brow_srgb": [0.15, 0.095, 0.055],
        "lash_srgb": [0.045, 0.035, 0.028],
        "eyelashes": "mindfront_eyelashes_01/mindfront_eyelashes_01.mhclo",
        "hair": "short02/short02.mhclo",
        "hair_alt_mat": "short02/bogdan666_short_02_brown/bogdan666_short_02_brown.mhmat",
        "hair_tint": [0.76, 0.56, 0.38],
        "suit": "male_elegantsuit01/male_elegantsuit01.mhclo",
        "suit_alt_mat": "male_elegantsuit01/toigo_male_elegant_suit_brown/toigo_male_elegant_suit_brown.mhmat",
        "shoes": "shoes03/shoes03.mhclo",
        "nails": "mindfront_nails_01_short/mindfront_nails_01_short.mhclo",
        "clips": [
            ("Idle", "Sitting_Idle_4.fbx", 1, 89, 2),
            ("Idle_Alt", "Sitting_Idle_3.fbx", 1, 129, 2),
            ("Talk", "Sitting_Talking.fbx", 180, 340, 2),
            ("Fold", "Sitting_Disapproval.fbx", 1, 115, 2),
            ("Disbelief", "Sitting_Disbelief.fbx", 1, 135, 2),
            ("Win", "Sitting_Victory.fbx", 1, 155, 2),
        ],
    },
    "sophia": {
        "glb": "vip_sophia.glb",
        "gender": "female",
        "macro": {
            "gender": 0.0,
            "age": 0.34,
            "muscle": 0.45,
            "weight": 0.38,
            "proportions": 0.54,
            "height": 0.53,
            "cupsize": 0.46,
            "firmness": 0.65,
            "race": {"asian": 0.93, "caucasian": 0.06, "african": 0.01},
        },
        "sculpt_targets": [
            ("head-oval", 0.42),
            ("l-eye-epicanthus-in", 0.45),
            ("r-eye-epicanthus-in", 0.45),
            ("l-cheek-bones-incr", 0.34),
            ("r-cheek-bones-incr", 0.34),
            ("mouth-cupidsbow-incr", 0.28),
        ],
        "skin_mhmat": "onlytheghosts_young_eurasian_female/onlytheghosts_young_eurasian_female.mhmat",
        "skin_tint": [1.02, 0.97, 0.94],
        "pore_strength": 0.14,
        "eye_mhmat": "materials/brown.mhmat",
        "eyebrows": "mindfront_eyebrows_04/mindfront_eyebrows_04.mhclo",
        "brow_srgb": [0.045, 0.038, 0.035],
        "lash_srgb": [0.025, 0.022, 0.022],
        "eyelashes": "mindfront_eyelashes_02/mindfront_eyelashes_02.mhclo",
        "hair": "elvs_adrienne_hair/elvs_adrienne_hair.mhclo",
        "hair_tint": [0.16, 0.13, 0.12],
        "suit": "elvs_halter_dress_knee_length/elvs_halter_dress_knee_length.mhclo",
        "is_gown": True,
        "shoes": "cortu_t-bar/cortu_t-bar.mhclo",
        "nails": "grinsegold_fingernails_female_natural/grinsegold_fingernails_female_natural.mhclo",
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


def build_solid_pbr_mat(name, base_srgb, roughness=0.45, metallic=0.0, alpha=1.0):
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    lin = [pow(c, 2.2) for c in base_srgb]
    bsdf.inputs["Base Color"].default_value = (lin[0], lin[1], lin[2], 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if alpha < 0.999:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
    return mat


def get_universal_skin_pore_maps():
    """
    Loads & caches 2048x2048 MakeHuman UV Dermal Pore Normal Map (`Aksel_Skin_NRM.png`)
    and converts `Aksel_Skin_SPEC.png` into a calibrated glTF Physical Roughness Map (`0.38..0.68`).
    """
    ud = LocationService.get_user_data()
    nrm_src = os.path.join(ud, "skins", "mindfront_aksel_skin", "Aksel_Skin_NRM.png")
    spc_src = os.path.join(ud, "skins", "mindfront_aksel_skin", "Aksel_Skin_SPEC.png")

    nrm_img = bpy.data.images.get("MPFB_Universal_Pore_NRM")
    if not nrm_img:
        nrm_img = bpy.data.images.load(nrm_src, check_existing=False)
        nrm_img.name = "MPFB_Universal_Pore_NRM"
        nrm_img.colorspace_settings.name = "Non-Color"
        nrm_img.pack()

    rgh_img = bpy.data.images.get("MPFB_Universal_Sebum_Roughness")
    if not rgh_img:
        tmp = bpy.data.images.load(spc_src, check_existing=False)
        w, h = tmp.size[0], tmp.size[1]
        arr = np.empty(w * h * 4, dtype=np.float32)
        tmp.pixels.foreach_get(arr)
        bpy.data.images.remove(tmp)
        arr = arr.reshape(h, w, 4)
        spec_lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
        # Convert specular intensity -> realistic human dermal roughness (T-zone ~0.38, cheeks/jaw ~0.58)
        rough = np.clip(0.64 - spec_lum * 0.34, 0.34, 0.72)
        out_arr = np.stack([rough, rough, rough, np.ones_like(rough)], axis=-1)
        out_p = os.path.join(BAKED_MPFB_DIR, "MPFB_Universal_Sebum_Roughness.png")
        rgh_img = bpy.data.images.new("MPFB_Universal_Sebum_Roughness", width=w, height=h, alpha=False, is_data=True)
        rgh_img.colorspace_settings.name = "Non-Color"
        rgh_img.pixels.foreach_set(out_arr.astype(np.float32).ravel())
        rgh_img.filepath_raw = out_p
        rgh_img.file_format = "PNG"
        rgh_img.save()
        rgh_img.pack()

    return nrm_img, rgh_img


def load_packed_image(filepath, is_data=False, tint_rgb=None, out_name=None, img_role="generic"):
    """Loads an image from disk (optionally grading skin/hair/garment RGB while preserving alpha & micro-detail) and packs it."""
    img = bpy.data.images.load(filepath, check_existing=False)
    if tint_rgb is not None or img_role in ("skin", "hair"):
        w, h = img.size[0], img.size[1]
        arr = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(arr)
        arr = arr.reshape(h, w, 4)

        if img_role == "skin":
            rgb = arr[..., :3]
            lum = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2])[..., None]
            # Boost natural dermal blood-flow saturation (+16%) and subtle warm midtone richness so skin never looks chalky
            rgb = np.clip(lum + (rgb - lum) * 1.18, 0.0, 1.0)
            rgb = np.power(np.clip(rgb, 0.0, 1.0), 1.05)
            if tint_rgb is not None:
                rgb[..., 0] *= tint_rgb[0]
                rgb[..., 1] *= tint_rgb[1]
                rgb[..., 2] *= tint_rgb[2]
            arr[..., :3] = np.clip(rgb, 0.0, 1.0)
        elif img_role == "hair" and tint_rgb is not None:
            lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
            # Enhance strand-to-strand micro-contrast so hair looks silky rather than clay-like
            c_lum = np.clip(np.power(np.clip(lum, 0.0, 1.0), 1.28) * 1.35, 0.0, 1.0)
            arr = np.stack([
                np.clip(c_lum * tint_rgb[0], 0.0, 1.0),
                np.clip(c_lum * tint_rgb[1], 0.0, 1.0),
                np.clip(c_lum * tint_rgb[2], 0.0, 1.0),
                arr[..., 3],
            ], axis=-1)
        elif tint_rgb is not None:
            if len(tint_rgb) == 3 and max(tint_rgb) < 0.85:
                lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
                arr = np.stack([
                    np.clip(lum * tint_rgb[0] * 2.15 + tint_rgb[0] * 0.10, 0.0, 1.0),
                    np.clip(lum * tint_rgb[1] * 2.15 + tint_rgb[1] * 0.10, 0.0, 1.0),
                    np.clip(lum * tint_rgb[2] * 2.15 + tint_rgb[2] * 0.10, 0.0, 1.0),
                    arr[..., 3],
                ], axis=-1)
            else:
                arr[..., 0] = np.clip(arr[..., 0] * tint_rgb[0], 0.0, 1.0)
                arr[..., 1] = np.clip(arr[..., 1] * tint_rgb[1], 0.0, 1.0)
                arr[..., 2] = np.clip(arr[..., 2] * tint_rgb[2], 0.0, 1.0)

        save_p = os.path.join(BAKED_MPFB_DIR, f"{out_name or os.path.basename(filepath)}.png")
        img.pixels.foreach_set(arr.astype(np.float32).ravel())
        img.filepath_raw = save_p
        img.file_format = "PNG"
        img.save()

    if out_name:
        old = bpy.data.images.get(out_name)
        if old and old != img:
            bpy.data.images.remove(old)
        img.name = out_name
    img.colorspace_settings.name = "Non-Color" if is_data else "sRGB"
    img.pack()
    return img


def parse_mhmat_textures(mhmat_full_path):
    """Parses diffuseTexture, normalmapTexture, bumpMapTexture, specularMapTexture, aomapTexture from an .mhmat file."""
    base_dir = os.path.dirname(mhmat_full_path)
    tex = {}
    if not os.path.exists(mhmat_full_path):
        return tex
    with open(mhmat_full_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            parts = s.split(None, 1)
            if len(parts) == 2 and parts[0].endswith("Texture"):
                cand = os.path.normpath(os.path.join(base_dir, parts[1].strip()))
                if os.path.exists(cand):
                    tex[parts[0]] = cand
    return tex


def build_clean_gltf_material(mat_name, mhmat_path, mode="cloth", tint_rgb=None, pore_maps=None, pore_strength=0.35, solid_srgb=None):
    """
    Creates a 100% clean, native glTF-exportable Principled BSDF material with packed 2K textures:
      - mode="skin": Photo-scanned 2K diffuse + 2K dermal pore normal map + 2K sebum roughness map (`HeadSkinMat`)
      - mode="eye": High-res iris/sclera diffuse (`EyeMat`)
      - mode="strand_solid": True 3D geometric eyebrow & eyelash hair fibers (`StrandMat`)
      - mode="hair_cutout": Multi-layered 3D scalp hair & trimmed beard (`CrownLocksMat` / `BeardLocksMat`)
      - mode="teeth": Glossy wet dental enamel & gums (`TeethMat`)
      - mode="cloth": Tailored Savile Row suit / Haute Couture evening dress (`SuitMat` / `GownMat`)
    """
    old = bpy.data.materials.get(mat_name)
    if old:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(name=mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_info = parse_mhmat_textures(mhmat_path) if mhmat_path else {}

    if mode == "strand_solid" and solid_srgb is not None:
        lin = [pow(c, 2.2) for c in solid_srgb]
        bsdf.inputs["Base Color"].default_value = (lin[0], lin[1], lin[2], 1.0)
        bsdf.inputs["Roughness"].default_value = 0.44
        bsdf.inputs["Metallic"].default_value = 0.0
        mat.use_backface_culling = False
        return mat

    # 1. Base Color / Alpha
    img_role = "skin" if mode == "skin" else ("hair" if "hair" in mode else "generic")
    if "diffuseTexture" in tex_info:
        d_img = load_packed_image(
            tex_info["diffuseTexture"], is_data=False, tint_rgb=tint_rgb,
            out_name=f"{mat_name}_Diff", img_role=img_role
        )
        n_diff = nt.nodes.new("ShaderNodeTexImage")
        n_diff.image = d_img
        nt.links.new(n_diff.outputs["Color"], bsdf.inputs["Base Color"])

        if mode in ("hair_alpha", "hair_cutout"):
            nt.links.new(n_diff.outputs["Alpha"], bsdf.inputs["Alpha"])
            if mode == "hair_cutout":
                if hasattr(mat, "surface_render_method"):
                    mat.surface_render_method = "DITHERED"
                mat.alpha_threshold = 0.20
                mat.use_backface_culling = False
            else:
                if hasattr(mat, "surface_render_method"):
                    mat.surface_render_method = "BLENDED"
                mat.use_backface_culling = False
    elif solid_srgb is not None:
        lin = [pow(c, 2.2) for c in solid_srgb]
        bsdf.inputs["Base Color"].default_value = (lin[0], lin[1], lin[2], 1.0)

    # 2. Normal & Roughness
    if mode == "skin" and pore_maps is not None:
        nrm_img, rgh_img = pore_maps
        n_nrm_tex = nt.nodes.new("ShaderNodeTexImage")
        n_nrm_tex.image = nrm_img
        n_nrm = nt.nodes.new("ShaderNodeNormalMap")
        n_nrm.inputs["Strength"].default_value = pore_strength
        nt.links.new(n_nrm_tex.outputs["Color"], n_nrm.inputs["Color"])
        nt.links.new(n_nrm.outputs["Normal"], bsdf.inputs["Normal"])

        n_rgh_tex = nt.nodes.new("ShaderNodeTexImage")
        n_rgh_tex.image = rgh_img
        nt.links.new(n_rgh_tex.outputs["Color"], bsdf.inputs["Roughness"])
        bsdf.inputs["Metallic"].default_value = 0.0
    elif mode == "eye":
        bsdf.inputs["Roughness"].default_value = 0.025
        bsdf.inputs["Metallic"].default_value = 0.0
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 1.0
            bsdf.inputs["Coat Roughness"].default_value = 0.012
    elif mode == "teeth":
        bsdf.inputs["Roughness"].default_value = 0.16
        bsdf.inputs["Metallic"].default_value = 0.0
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.75
            bsdf.inputs["Coat Roughness"].default_value = 0.05
    else:
        nrm_path = tex_info.get("normalmapTexture")
        if nrm_path:
            n_img = load_packed_image(nrm_path, is_data=True, out_name=f"{mat_name}_Nrm")
            n_tex = nt.nodes.new("ShaderNodeTexImage")
            n_tex.image = n_img
            n_map = nt.nodes.new("ShaderNodeNormalMap")
            n_map.inputs["Strength"].default_value = 0.78
            nt.links.new(n_tex.outputs["Color"], n_map.inputs["Color"])
            nt.links.new(n_map.outputs["Normal"], bsdf.inputs["Normal"])

        bsdf.inputs["Roughness"].default_value = 0.68 if "hair" in mode else (0.46 if "GownMat" in mat_name else 0.58)
        bsdf.inputs["Metallic"].default_value = 0.0

    return mat


def strip_outer_cornea_and_rig_eyeballs(cid, arm_obj, eyes_obj, eye_mhmat_rel):
    """
    1. Deletes the outer transparent-only cornea shell (`u > 0.86, v < 0.14`) on MPFB2 `high-poly` eyes
       so the 552-vertex high-res inner sclera+iris spheres render crisp and crystal-clear with wet Clearcoat!
    2. Creates `Bip01 LEye` (`x > 0`) and `Bip01 REye` (`x < 0`) child bones under `Bip01 Head` at the exact
       spherical centroids of the left and right eyeballs, and weights each eyeball 100% to its eye bone!
    """
    me = eyes_obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    uv_lay = bm.loops.layers.uv.active
    if uv_lay:
        cornea_faces = []
        for f in bm.faces:
            avg_u = sum(lp[uv_lay].uv.x for lp in f.loops) / len(f.loops)
            avg_v = sum(lp[uv_lay].uv.y for lp in f.loops) / len(f.loops)
            if avg_u > 0.85 and avg_v < 0.15:
                cornea_faces.append(f)
        if cornea_faces:
            bmesh.ops.delete(bm, geom=cornea_faces, context="FACES")
            loose_v = [v for v in bm.verts if not v.link_faces]
            if loose_v:
                bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
    bm.to_mesh(me)
    bm.free()
    me.update()

    # Compute exact world-space centroids of Left (x > 0) and Right (x < 0) eyeballs
    mw = eyes_obj.matrix_world
    l_pts = [mw @ v.co for v in me.vertices if (mw @ v.co).x > 0.0]
    r_pts = [mw @ v.co for v in me.vertices if (mw @ v.co).x < 0.0]
    l_center = sum(l_pts, Vector((0, 0, 0))) / max(1, len(l_pts))
    r_center = sum(r_pts, Vector((0, 0, 0))) / max(1, len(r_pts))

    # Add Bip01 LEye & Bip01 REye bones in Edit Mode on arm_obj
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    arm_inv = arm_obj.matrix_world.inverted()
    head_eb = arm_obj.data.edit_bones["Bip01 Head"]
    for bname, wc in [("Bip01 LEye", l_center), ("Bip01 REye", r_center)]:
        eb = arm_obj.data.edit_bones.get(bname) or arm_obj.data.edit_bones.new(bname)
        eb.parent = head_eb
        eb.use_connect = False
        eb.head = arm_inv @ wc
        eb.tail = arm_inv @ (wc + Vector((0.0, -0.025, 0.0)))
        eb.roll = 0.0
    bpy.ops.object.mode_set(mode="OBJECT")

    # Assign clean 1.0 weights on eyes_obj to Bip01 LEye / Bip01 REye
    eyes_obj.vertex_groups.clear()
    vg_l = eyes_obj.vertex_groups.new(name="Bip01 LEye")
    vg_r = eyes_obj.vertex_groups.new(name="Bip01 REye")
    l_idx = [v.index for v in me.vertices if (mw @ v.co).x >= 0.0]
    r_idx = [v.index for v in me.vertices if (mw @ v.co).x < 0.0]
    if l_idx:
        vg_l.add(l_idx, 1.0, "REPLACE")
    if r_idx:
        vg_r.add(r_idx, 1.0, "REPLACE")

    # Apply high-res iris texture (`EyeMat`)
    ud = LocationService.get_user_data()
    eye_mhmat_full = os.path.join(ud, "eyes", eye_mhmat_rel)
    eye_mat = build_clean_gltf_material(f"{cid}_EyeMat", eye_mhmat_full, mode="eye")
    me.materials.clear()
    me.materials.append(eye_mat)


def align_bip01_finger_rolls_for_curl(arm_obj):
    """
    Aligns finger bone rolls so that a positive `+Z` local Euler rotation in `Characters.tsx` (`curlFiveFingers`)
    curls all fingers naturally downward/inward toward the palm (matching Rocketbox `Bip01`!).
    """
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    for side in ("L", "R"):
        # In T-pose: L finger +Y points +X, palm is -Z -> z_axis = +Y makes +Z rot swing +X -> -Z!
        # R finger +Y points -X, palm is -Z -> z_axis = -Y makes +Z rot swing -X -> -Z!
        target_z = Vector((0.0, 1.0, 0.0)) if side == "L" else Vector((0.0, -1.0, 0.0))
        for f_idx in range(5):
            if f_idx == 0:
                # Thumb curls inward diagonally toward palm center
                t_z = Vector((0.0, 0.6, -0.8)).normalized() if side == "L" else Vector((0.0, -0.6, -0.8)).normalized()
            else:
                t_z = target_z
            for sfx in ("", "1", "2"):
                bname = f"Bip01 {side} Finger{f_idx}{sfx}"
                eb = arm_obj.data.edit_bones.get(bname)
                if eb:
                    eb.align_roll(t_z)
    bpy.ops.object.mode_set(mode="OBJECT")


def rename_and_prune_facial_shapekeys(meshes):
    """Renames MPFB2 viseme & ARKit shape keys to the 38 engine names and removes unused shape keys."""
    for obj in meshes:
        if obj.type != "MESH" or not obj.data.shape_keys or not obj.data.shape_keys.key_blocks:
            continue
        kb = obj.data.shape_keys.key_blocks
        # First rename any matching MPFB2 keys
        for k in list(kb):
            if k.name in MPFB_TO_ENGINE_SHAPES:
                k.name = MPFB_TO_ENGINE_SHAPES[k.name]
                k.value = 0.0
        # Remove any non-Basis shape keys not in KEEP_ENGINE_SHAPE_NAMES
        for k in list(kb):
            if k.name not in KEEP_ENGINE_SHAPE_NAMES:
                obj.shape_key_remove(k)
        # If only Basis survived on a non-face garment (like shoes), remove Basis too so it doesn't waste morph buffers
        if obj.data.shape_keys and len(obj.data.shape_keys.key_blocks) <= 1:
            if obj.data.shape_keys.key_blocks:
                obj.shape_key_remove(obj.data.shape_keys.key_blocks[0])


def prune_hidden_helpers_and_covered_skin(basemesh):
    """
    Permanently deletes:
      1. MPFB2 `HelperGeometry` & `JointCubes` (any vertex not in `"body"` group)
      2. Covered torso/arm/leg/foot skin inside `Delete.*` groups (except Head/Neck/Hands/Wrists so collars & cuffs never show gaps!)
    Preserves all 38 facial morph targets on the remaining visible skin vertices!
    """
    # Remove MPFB2 MASK modifiers since we are pruning hidden geometry directly
    for m in list(basemesh.modifiers):
        if m.type in ("MASK", "SUBSURF"):
            basemesh.modifiers.remove(m)

    vg_map = {vg.name: vg.index for vg in basemesh.vertex_groups}
    body_idx = vg_map.get("body")
    delete_indices = {vg.index for vg in basemesh.vertex_groups if vg.name.startswith("Delete.")}
    # Protect head, neck, ears, lips, hands, and fingers from accidental Delete.* holes near collar/cuffs
    protect_names = {
        "Bip01 Head", "Bip01 Neck", "ears", "lips", "fingernails",
        "Bip01 L Hand", "Bip01 R Hand",
    }
    for side in ("L", "R"):
        for fi in range(5):
            for sfx in ("", "1", "2"):
                protect_names.add(f"Bip01 {side} Finger{fi}{sfx}")
    protect_indices = {vg_map[n] for n in protect_names if n in vg_map}

    kill_vert_ids = set()
    for v in basemesh.data.vertices:
        g_weights = {g.group: g.weight for g in v.groups}
        if body_idx is not None and g_weights.get(body_idx, 0.0) < 0.5:
            kill_vert_ids.add(v.index)
            continue
        is_protected = any(g_weights.get(pi, 0.0) > 0.25 for pi in protect_indices)
        if not is_protected and any(g_weights.get(di, 0.0) > 0.5 for di in delete_indices):
            kill_vert_ids.add(v.index)

    if kill_vert_ids:
        bm = bmesh.new()
        bm.from_mesh(basemesh.data)
        bm.verts.ensure_lookup_table()
        to_del = [bm.verts[i] for i in kill_vert_ids if i < len(bm.verts)]
        bmesh.ops.delete(bm, geom=to_del, context="VERTS")
        bm.to_mesh(basemesh.data)
        bm.free()
        basemesh.data.update()

    # Clean up unused Helper/Delete vertex groups
    for vg in list(basemesh.vertex_groups):
        if vg.name.startswith("Delete.") or vg.name in ("HelperGeometry", "JointCubes", "genitals", "nipple", "nippleTip"):
            basemesh.vertex_groups.remove(vg)


def attach_bespoke_accessories(cid, spec, arm_obj, basemesh, col):
    """Attaches bespoke 24K Gold Spectacles (`viktor`, `chen`) & South Sea Pearl / Gold Drop Earrings (`celeste`, `elena`, `sophia`)."""
    acc_objs = []
    gold_mat = build_solid_pbr_mat(f"{cid}_Gold24KMat", [0.94, 0.77, 0.36], roughness=0.16, metallic=1.0)

    leye_w = arm_obj.matrix_world @ arm_obj.data.bones["Bip01 LEye"].head_local
    reye_w = arm_obj.matrix_world @ arm_obj.data.bones["Bip01 REye"].head_local
    eye_z = 0.5 * (leye_w.z + reye_w.z)
    eye_x = 0.5 * (abs(leye_w.x) + abs(reye_w.x))
    eye_y = 0.5 * (leye_w.y + reye_w.y)

    mw = basemesh.matrix_world
    head_verts = [mw @ v.co for v in basemesh.data.vertices if abs((mw @ v.co).z - eye_z) < 0.045]
    front_y_at_eye = min((p.y for p in head_verts if abs(p.x) < 0.022), default=eye_y - 0.018)

    if spec.get("glasses"):
        bm = bmesh.new()
        lens_mat = build_solid_pbr_mat(f"{cid}_SpecLensMat", [0.88, 0.92, 0.96], roughness=0.03, metallic=0.02, alpha=0.045)
        rim_y = front_y_at_eye - 0.0020
        rx = 0.0235
        rz = 0.0158 if spec["glasses"] == "exec_gold" else 0.0170

        # Measure actual temple skin surface right in front of ear root so temple arms glide cleanly outside skin!
        temple_pts_x = [abs(p.x) for p in head_verts if (eye_y + 0.040 < p.y < eye_y + 0.078) and (eye_z - 0.010 < p.z < eye_z + 0.022)]
        temple_x = (max(temple_pts_x) if temple_pts_x else 0.073) + 0.0015

        for side in (-1.0, 1.0):
            cx = side * (eye_x + 0.0015)
            cz = eye_z - 0.0005
            n_seg = 32
            ring_pts = [
                Vector((cx + math.cos(2 * math.pi * i / n_seg) * rx, rim_y + 0.0020 * (math.cos(2 * math.pi * i / n_seg) ** 2), cz + math.sin(2 * math.pi * i / n_seg) * rz))
                for i in range(n_seg)
            ]
            loops = []
            for i in range(n_seg):
                p = ring_pts[i]
                tan = (ring_pts[(i + 1) % n_seg] - ring_pts[(i - 1) % n_seg]).normalized()
                n1 = Vector((0, 1, 0))
                n2 = tan.cross(n1).normalized()
                n1 = n2.cross(tan).normalized()
                r_tube = 0.00105 if (spec["glasses"] != "exec_gold" or math.sin(2 * math.pi * i / n_seg) > -0.05) else 0.00050
                loops.append([bm.verts.new(p + (n1 * math.cos(k * math.pi / 3) + n2 * math.sin(k * math.pi / 3)) * r_tube) for k in range(6)])
            for i in range(n_seg):
                ni = (i + 1) % n_seg
                for k in range(6):
                    nk = (k + 1) % 6
                    f = bm.faces.new((loops[i][k], loops[ni][k], loops[ni][nk], loops[i][nk]))
                    f.material_index = 0

            fl = bm.faces.new([bm.verts.new(p + Vector((0, 0.0004, 0))) for p in ring_pts])
            fl.material_index = 1

            hinge = Vector((side * (eye_x + 0.0015 + rx), rim_y + 0.0020, cz + 0.0025))
            ear_p = Vector((side * temple_x, eye_y + 0.068, eye_z + 0.005))
            ear_end = Vector((side * (temple_x - 0.002), eye_y + 0.094, eye_z - 0.008))
            t_pts = [hinge, hinge.lerp(ear_p, 0.5), ear_p, ear_end]
            t_loops = []
            for pi, p in enumerate(t_pts):
                tan = (t_pts[min(len(t_pts) - 1, pi + 1)] - t_pts[max(0, pi - 1)]).normalized()
                n1 = Vector((1, 0, 0))
                n2 = tan.cross(n1).normalized()
                n1 = n2.cross(tan).normalized()
                t_loops.append([bm.verts.new(p + (n1 * math.cos(k * math.pi / 2) + n2 * math.sin(k * math.pi / 2)) * 0.00090) for k in range(4)])
            for pi in range(len(t_loops) - 1):
                for k in range(4):
                    nk = (k + 1) % 4
                    f = bm.faces.new((t_loops[pi][k], t_loops[pi + 1][k], t_loops[pi + 1][nk], t_loops[pi][nk]))
                    f.material_index = 0

        bx_max = max(0.0055, eye_x + 0.0015 - rx)
        b_pts = [
            Vector((-bx_max + 2 * bx_max * (i / 6.0), rim_y - 0.0022 * math.sin(math.pi * i / 6.0), cz + 0.0035 + 0.0024 * math.sin(math.pi * i / 6.0)))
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
        vg.add(list(range(len(me_g.vertices))), 1.0, "REPLACE")
        g_obj.parent = arm_obj
        g_obj.matrix_parent_inverse = arm_obj.matrix_world.inverted()
        am = g_obj.modifiers.new("Armature", "ARMATURE")
        am.object = arm_obj
        acc_objs.append(g_obj)

    if spec.get("earrings"):
        bm_e = bmesh.new()
        pearl_mat = build_solid_pbr_mat(f"{cid}_PearlMat", [0.96, 0.94, 0.90], roughness=0.14)
        is_pearl = spec["earrings"] == "pearl"
        for side in (-1.0, 1.0):
            ear_cands = [
                mw @ v.co
                for v in basemesh.data.vertices
                if (side * (mw @ v.co).x > 0.055) and abs((mw @ v.co).z - (eye_z - 0.030)) < 0.025
            ]
            if ear_cands:
                lobe = min(ear_cands, key=lambda p: p.z + abs(p.y - (eye_y + 0.068)) * 0.4)
            else:
                lobe = Vector((side * 0.070, eye_y + 0.068, eye_z - 0.032))
            r1 = bmesh.ops.create_uvsphere(bm_e, u_segments=10, v_segments=8, radius=0.0028, matrix=Matrix.Translation(lobe + Vector((side * 0.002, 0, -0.002))))
            for v in r1["verts"]:
                for f in v.link_faces:
                    f.material_index = 0
            r2 = bmesh.ops.create_uvsphere(bm_e, u_segments=12, v_segments=10, radius=0.0045, matrix=Matrix.Translation(lobe + Vector((side * 0.0025, 0, -0.010))))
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
        vg.add(list(range(len(me_e.vertices))), 1.0, "REPLACE")
        e_obj.parent = arm_obj
        e_obj.matrix_parent_inverse = arm_obj.matrix_world.inverted()
        am = e_obj.modifiers.new("Armature", "ARMATURE")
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
    e1 = tw - hw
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


def bake_seated_mocap_nla_tracks(cid, spec, dst_arm, eval_meshes):
    """
    Retargets all 6 Mixamo optical mocap seated clips (`Idle`, `Idle_Alt`, `Talk`, `Fold`, `Disbelief`, `Win`)
    onto the MPFB2 Bip01 armature, calibrates exact `vip_armchair.glb` SeatCushion contact (`z = 0.5225m`)
    and carpet sole contact (`z >= 0.000m`), and pushes each Action onto an NLA track!
    """
    if not dst_arm.animation_data:
        dst_arm.animation_data_create()
    for tr in list(dst_arm.animation_data.nla_tracks):
        dst_arm.animation_data.nla_tracks.remove(tr)
    dst_arm.animation_data.action = None

    is_female = spec["gender"] == "female"
    dst_mw_inv = dst_arm.matrix_world.inverted()
    dst_mw3_inv = dst_arm.matrix_world.to_3x3().normalized().inverted()
    dst_fwd_v = Vector((0.0, -1.0, 0.0))

    baked_names = []

    for clip_name, fbx_file, f_start, f_end, f_step in spec["clips"]:
        fbx_path = os.path.join(MOCAP_DIR, fbx_file)
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=fbx_path)
        src_objs = [o for o in bpy.data.objects if o not in before]
        src_arm = next(o for o in src_objs if o.type == "ARMATURE")

        f_mid = int((f_start + f_end) * 0.5)
        bpy.context.scene.frame_set(f_mid)
        bpy.context.view_layer.update()

        hip_p = (src_arm.matrix_world @ src_arm.pose.bones["mixamorig:LeftUpLeg"].matrix).translation
        knee_p = (src_arm.matrix_world @ src_arm.pose.bones["mixamorig:LeftLeg"].matrix).translation
        d_xy = Vector((knee_p.x - hip_p.x, knee_p.y - hip_p.y, 0.0))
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
            pb.rotation_mode = "QUATERNION"
            pb.matrix_basis.identity()
        bpy.context.view_layer.update()

        z_sole_shift = None
        out_frame = 1

        R_thigh_drop = Euler((math.radians(-6.5 if not is_female else -4.5), 0.0, 0.0), "XYZ").to_matrix()
        R_arm_clear_L = Euler((math.radians(3.0), math.radians(-3.5), 0.0), "XYZ").to_matrix()
        R_arm_clear_R = Euler((math.radians(3.0), math.radians(3.5), 0.0), "XYZ").to_matrix()
        R_head_gaze_lift = Euler((math.radians(-13.5), 0.0, 0.0), "XYZ").to_matrix() if fbx_file == "Seated_Idle.fbx" else Matrix.Identity(3)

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

            hip_cur_w = (src_arm.matrix_world @ src_arm.pose.bones["mixamorig:Hips"].matrix).translation
            hip_delta = (hip_cur_w - hip_ref_w) * 0.45

            pelvis_pb = dst_arm.pose.bones["Bip01 Pelvis"]
            pelvis_w = dst_arm.matrix_world @ pelvis_pb.matrix

            if z_sole_shift is None:
                base_pz = 0.538 if is_female else 0.548
                pelvis_w.translation = Vector((0.0, 0.025, base_pz))
                pelvis_pb.matrix = dst_mw_inv @ pelvis_w
                bpy.context.view_layer.update()
                deps = bpy.context.evaluated_depsgraph_get()
                z_min = 999.0
                for mo in eval_meshes:
                    em = mo.evaluated_get(deps).to_mesh()
                    mw = mo.matrix_world
                    if len(em.vertices) > 0:
                        z_min = min(z_min, min((mw @ v.co).z for v in em.vertices))
                    mo.evaluated_get(deps).to_mesh_clear()
                if z_min < 900.0:
                    z_sole_shift = max(base_pz, base_pz + (0.001 - z_min) if z_min < 0.0 else base_pz - min(0.020, z_min * 0.5))
                else:
                    z_sole_shift = base_pz

            pelvis_w.translation = Vector((
                max(-0.025, min(0.025, hip_delta.x)),
                0.025 + max(-0.020, min(0.020, hip_delta.y)),
                z_sole_shift + max(-0.015, min(0.018, hip_delta.z)),
            ))
            pelvis_pb.matrix = dst_mw_inv @ pelvis_w
            bpy.context.view_layer.update()

            for bn in keyed_bones:
                pb = dst_arm.pose.bones[bn]
                pb.keyframe_insert(data_path="rotation_quaternion", frame=out_frame)
                if bn == "Bip01 Pelvis":
                    pb.keyframe_insert(data_path="location", frame=out_frame)
            out_frame += 1

        track = dst_arm.animation_data.nla_tracks.new()
        track.name = clip_name
        strip = track.strips.new(clip_name, 1, new_act)
        strip.name = clip_name
        track.mute = False
        baked_names.append((clip_name, out_frame - 1))

        if src_arm.animation_data and src_arm.animation_data.action:
            bpy.data.actions.remove(src_arm.animation_data.action)
        for o in src_objs:
            bpy.data.objects.remove(o, do_unlink=True)

    dst_arm.animation_data.action = None
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    return baked_names


def build_and_export_mpfb2_vip(cid, render_preview_dir=None):
    assert cid in VIP_CAST_MPFB2 and cid != "dealer", f"Forbidden character id: {cid} (dealer.glb must NOT be replaced!)"
    spec = VIP_CAST_MPFB2[cid]
    assert spec["glb"] != "dealer.glb", "dealer.glb must NEVER be overwritten!"

    col = ensure_collection(f"MPFB2_{cid}")
    col.hide_viewport = False
    col.hide_render = False
    bpy.context.scene.render.fps = 24

    ud = LocationService.get_user_data()
    pore_maps = get_universal_skin_pore_maps()

    # 1. Create Parametric MPFB2 Human BaseMesh + Apply Persona Craniofacial Sculpting
    basemesh = HumanService.create_human(
        mask_helpers=False,
        detailed_helpers=True,
        extra_vertex_groups=True,
        feet_on_ground=True,
        scale=0.1,
        macro_detail_dict=spec["macro"],
    )
    basemesh.name = f"{cid}_Body"

    sculpt_stack = [{"target": t_name, "value": t_val} for t_name, t_val in spec.get("sculpt_targets", [])]
    if sculpt_stack:
        TargetService.bulk_load_targets(basemesh, sculpt_stack)
    TargetService.bake_targets(basemesh)

    # 2. Add MPFB2 Built-In `mixamo` Rig BEFORE clothes/bodyparts so MPFB2 interpolates exact skinning weights onto every garment!
    arm_obj = HumanService.add_builtin_rig(basemesh, "mixamo", import_weights=True)
    arm_obj.name = f"{cid}_Armature"

    all_char_objs = [arm_obj, basemesh]

    def add_asset(rel_mhclo, subdir, mat_mode, mat_suffix, alt_mhmat_rel=None, tint_rgb=None, solid_srgb=None):
        mhclo_path = AssetService.find_asset_absolute_path(rel_mhclo, asset_subdir=subdir)
        if not mhclo_path:
            raise FileNotFoundError(f"Missing MPFB2 asset: {subdir}/{rel_mhclo}")
        obj = HumanService.add_mhclo_asset(
            mhclo_path,
            basemesh,
            asset_type=subdir,
            subdiv_levels=0,
            material_type="NONE",
            set_up_rigging=True,
            interpolate_weights=True,
            import_subrig=False,
            import_weights=True,
        )
        # Remove extra multi-modifier Armature PV if present so glTF exports a single clean skinning modifier
        for m in list(obj.modifiers):
            if m.type == "ARMATURE" and m.use_multi_modifier:
                obj.modifiers.remove(m)
            elif m.type == "SUBSURF":
                obj.modifiers.remove(m)

        # Resolve .mhmat path
        if alt_mhmat_rel:
            mhmat_full = os.path.join(ud, subdir, alt_mhmat_rel)
        else:
            asset_dir = os.path.dirname(mhclo_path)
            mhmats = [os.path.join(asset_dir, fn) for fn in os.listdir(asset_dir) if fn.endswith(".mhmat")]
            mhmat_full = mhmats[0] if mhmats else None

        mat = build_clean_gltf_material(
            f"{cid}_{mat_suffix}", mhmat_full, mode=mat_mode,
            tint_rgb=tint_rgb, solid_srgb=solid_srgb
        )
        obj.data.materials.clear()
        obj.data.materials.append(mat)
        all_char_objs.append(obj)
        return obj

    # 3. Attach High-Poly Eyes, 3D Strand Eyebrows & Eyelashes, Glossy Enamel Teeth, Tongue, Hair, Formalwear, Shoes & Fingernails
    eyes_path = AssetService.find_asset_absolute_path("high-poly/high-poly.mhclo", asset_subdir="eyes")
    eyes_obj = HumanService.add_mhclo_asset(
        eyes_path, basemesh, asset_type="eyes", subdiv_levels=0, material_type="NONE",
        set_up_rigging=True, interpolate_weights=True, import_subrig=False, import_weights=True
    )
    for m in list(eyes_obj.modifiers):
        if m.type == "ARMATURE" and m.use_multi_modifier:
            eyes_obj.modifiers.remove(m)
    all_char_objs.append(eyes_obj)

    add_asset(spec["eyebrows"], "eyebrows", "strand_solid", "BrowStrandMat", solid_srgb=spec["brow_srgb"])
    add_asset(spec["eyelashes"], "eyelashes", "strand_solid", "LashStrandMat", solid_srgb=spec["lash_srgb"])
    add_asset("teeth_base/teeth_base.mhclo", "teeth", "teeth", "TeethMat")
    add_asset("tongue01/tongue01.mhclo", "tongue", "cloth", "TongueMat")
    hair_obj = add_asset(spec["hair"], "hair", "hair_cutout", "CrownLocksMat", alt_mhmat_rel=spec.get("hair_alt_mat"), tint_rgb=spec.get("hair_tint"))
    # Subtle +1.8mm outward normal offset on scalp hair prevents any temple/skull poke-through on sculpted heads!
    for hv in hair_obj.data.vertices:
        hv.co = hv.co + hv.normal * 0.0018
    hair_obj.data.update()

    if spec.get("beard"):
        add_asset(spec["beard"], "clothes", "hair_cutout", "BeardLocksMat")

    suit_mat_tag = "GownMat" if spec.get("is_gown") else "SuitMat"
    suit_obj = add_asset(
        spec["suit"], "clothes", "cloth", suit_mat_tag,
        alt_mhmat_rel=spec.get("suit_alt_mat"), tint_rgb=spec.get("suit_tint")
    )
    shoes_obj = add_asset(spec["shoes"], "clothes", "cloth", "ShoeMat")
    add_asset(spec["nails"], "clothes", "cloth", "NailMat")

    # Move all created objects cleanly into collection `col`
    for o in all_char_objs:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)

    # Remove multi-modifier Armature PV on basemesh too
    for m in list(basemesh.modifiers):
        if m.type == "ARMATURE" and m.use_multi_modifier:
            basemesh.modifiers.remove(m)

    # 4. Load 15 Meta/Oculus Lip-Sync Visemes + 52 Apple ARKit FaceUnits & Interpolate onto Eyelashes/Eyebrows/Teeth/Beard!
    FaceService.load_targets(
        basemesh,
        load_microsoft_visemes=False,
        load_meta_visemes=True,
        load_arkit_faceunits=True,
    )
    FaceService.interpolate_targets(basemesh)
    rename_and_prune_facial_shapekeys([o for o in all_char_objs if o.type == "MESH"])

    # 5. Rename Armature Bones `mixamorig:*` -> `Bip01 ...` (Blender automatically updates all child mesh vertex_groups!)
    for mx_name, bip_name in MIXAMO_TO_BIP01.items():
        if mx_name in arm_obj.data.bones:
            arm_obj.data.bones[mx_name].name = bip_name

    # 6. Strip Outer Transparent Cornea Shell & Rig Left/Right Eyeballs (`Bip01 LEye` / `Bip01 REye`)
    strip_outer_cornea_and_rig_eyeballs(cid, arm_obj, eyes_obj, spec["eye_mhmat"])

    # 7. Align Finger Bone Rolls for `+Z` Inward Palm Curl (`curlFiveFingers` in Characters.tsx)
    align_bip01_finger_rolls_for_curl(arm_obj)

    # 8. Prune Hidden `HelperGeometry` & Covered `Delete.*` Body Skin on BaseMesh + Apply 2K Photo-Scanned Skin + 2K Pore Maps!
    prune_hidden_helpers_and_covered_skin(basemesh)
    skin_mhmat_full = os.path.join(ud, "skins", spec["skin_mhmat"])
    skin_mat = build_clean_gltf_material(
        f"{cid}_HeadSkinMat", skin_mhmat_full, mode="skin",
        tint_rgb=spec.get("skin_tint"), pore_maps=pore_maps,
        pore_strength=spec.get("pore_strength", 0.35)
    )
    basemesh.data.materials.clear()
    basemesh.data.materials.append(skin_mat)

    # 9. Attach Bespoke 24K Gold Spectacles & South Sea Pearl / Gold Drop Earrings
    acc_objs = attach_bespoke_accessories(cid, spec, arm_obj, basemesh, col)
    all_char_objs.extend(acc_objs)

    # 10. Retarget & Bake All 6 Seated Mixamo Optical Mocap Clips onto NLA Tracks
    baked_clips = bake_seated_mocap_nla_tracks(cid, spec, arm_obj, [basemesh, suit_obj, shoes_obj])

    # 11. Export Self-Contained WebP + Multi-NLA + 38-Blendshape `.glb`!
    glb_path = os.path.join(EXPORT_GLB_DIR, spec["glb"])
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in col.objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj

    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        use_selection=True,
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_image_format="WEBP",
        export_image_quality=90,
        export_skins=True,
        export_all_influences=False,
        export_morph=True,
        export_morph_normal=True,
        export_morph_tangent=False,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_nla_strips=True,
        export_optimize_animation_size=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
    )

    preview_path = None
    if render_preview_dir:
        os.makedirs(render_preview_dir, exist_ok=True)
        if arm_obj.animation_data:
            for tr in arm_obj.animation_data.nla_tracks:
                tr.mute = tr.name != "Idle"
        bpy.context.scene.frame_set(12)
        bpy.context.view_layer.update()

        for c in bpy.data.collections:
            if c != col:
                c.hide_render = True
        col.hide_render = False

        # Ensure crisp 3-point portrait studio lighting + camera for close-up inspection
        cam = bpy.context.scene.camera
        if not cam:
            cd = bpy.data.cameras.new("MPFBPreviewCam")
            cam = bpy.data.objects.new("MPFBPreviewCam", cd)
            bpy.context.scene.collection.objects.link(cam)
            bpy.context.scene.camera = cam
        cam.hide_render = False
        cam.data.lens = 80
        head_w = (arm_obj.matrix_world @ arm_obj.pose.bones["Bip01 Head"].matrix).translation
        cam.location = Vector((0.22, head_w.y - 0.92, head_w.z + 0.04))
        look_t = Vector((0.0, head_w.y + 0.02, head_w.z - 0.05))
        cam.rotation_euler = (look_t - cam.location).to_track_quat("-Z", "Y").to_euler()

        bpy.context.scene.render.resolution_x = 900
        bpy.context.scene.render.resolution_y = 900
        preview_path = os.path.join(render_preview_dir, f"mpfb2_portrait_{cid}.png")
        bpy.context.scene.render.filepath = preview_path
        bpy.ops.render.render(write_still=True)

        # Unmute all NLA tracks back after preview still render
        if arm_obj.animation_data:
            for tr in arm_obj.animation_data.nla_tracks:
                tr.mute = False

    size_mb = round(os.path.getsize(glb_path) / (1024 * 1024), 2)
    sk_count = len(basemesh.data.shape_keys.key_blocks) if basemesh.data.shape_keys else 0
    return {
        "id": cid,
        "glb": glb_path,
        "size_mb": size_mb,
        "body_verts": len(basemesh.data.vertices),
        "shape_keys": sk_count,
        "clips": baked_clips,
        "preview": preview_path,
    }
