import { Html, useGLTF } from '@react-three/drei';
import { useFrame } from '@react-three/fiber';
import { useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import { assetUrl } from '../assets/assetUrl';
import { soundEngine } from '../audio/soundEngine';
import { VISEME_NAMES, voiceEngine } from '../audio/voiceEngine';
import { PlayerActionType, PlayerState } from '../poker/types';
import { SEAT_TRANSFORMS, TABLE_HEIGHT } from './tableLayout';

const MODEL_PATHS: Record<string, string> = {
  armchair: assetUrl('/models/vip_armchair.glb?v=12'),
  dealer: assetUrl('/models/dealer.glb?v=15'),
  viktor: assetUrl('/models/vip_viktor.glb?v=13'),
  lorenzo: assetUrl('/models/vip_lorenzo.glb?v=13'),
  arthur: assetUrl('/models/vip_arthur.glb?v=13'),
  celeste: assetUrl('/models/vip_celeste.glb?v=13'),
  chen: assetUrl('/models/vip_chen.glb?v=13'),
  elena: assetUrl('/models/vip_elena.glb?v=13'),
  marcus: assetUrl('/models/vip_marcus.glb?v=13'),
  sophia: assetUrl('/models/vip_sophia.glb?v=13'),
};

Object.values(MODEL_PATHS).forEach((p) => useGLTF.preload(p));

interface MorphMeshBinding {
  mesh: THREE.SkinnedMesh;
  dict: Record<string, number>;
  influences: number[];
}

interface V11CharacterRig {
  root: THREE.Object3D;
  bones: Record<string, THREE.Bone>;
  morphMeshes: MorphMeshBinding[];
}

// Reusable scratch math objects (zero GC allocations inside 60fps useFrame!)
const _vA = new THREE.Vector3();
const _vB = new THREE.Vector3();
const _vC = new THREE.Vector3();
const _vShoulder = new THREE.Vector3();
const _vElbow = new THREE.Vector3();
const _vWrist = new THREE.Vector3();
const _vDirCur = new THREE.Vector3();
const _vDirDes = new THREE.Vector3();
const _vPole = new THREE.Vector3();
const _vTargetLocal = new THREE.Vector3();
const _vChipLocal = new THREE.Vector3();
const _vBetLocal = new THREE.Vector3();
const _vCardLocal = new THREE.Vector3();
const _qParentWorld = new THREE.Quaternion();
const _qParentWorldInv = new THREE.Quaternion();
const _qCharRootWorld = new THREE.Quaternion();
const _qDeltaWorld = new THREE.Quaternion();
const _qDeltaChar = new THREE.Quaternion();
const _qLocalCur = new THREE.Quaternion();
const _qLocalTarget = new THREE.Quaternion();
const _qFingerCurl = new THREE.Quaternion();
const _eulerTmp = new THREE.Euler();

/**
 * Upgrades glTF PBR materials into AAA Real-Time Character Shaders:
 * - `HeadSkinMat` / `BodySkinMat`: Dual-lobe sebum Clearcoat + Velvet Sheen + Pre-Integrated Dermal Subsurface Scattering (SSS)
 * - `EyeMat`: Mirror-wet refractive Clearcoat corneal reflection (`IOR 1.42`, zero red skin SSS on sclera!)
 * - `HairMat`: WebGL2 MSAA `alphaToCoverage` silky strand cutouts with zero translucent grey halo
 * - `SuitMat` / `GownMat`: Anisotropic Savile Row wool & Haute Couture velvet micro-sheen
 */
function upgradeCharacterMaterial(origMat: THREE.Material): THREE.Material {
  if (!(origMat instanceof THREE.MeshStandardMaterial)) {
    return origMat.clone();
  }
  const mName = origMat.name || '';

  // 1. Dermatological Human Skin with Pre-Integrated Subsurface Scattering (SSS)
  if (mName.includes('HeadSkinMat') || mName.includes('BodySkinMat')) {
    const skin = new THREE.MeshPhysicalMaterial({
      name: mName,
      color: origMat.color,
      map: origMat.map,
      roughness: origMat.roughnessMap ? 1.0 : origMat.roughness,
      roughnessMap: origMat.roughnessMap,
      normalMap: origMat.normalMap,
      normalScale: new THREE.Vector2(0.58, 0.58),
      metalness: 0.0,
      ior: 1.4,
      clearcoat: 0.13,
      clearcoatRoughness: 0.36,
      sheen: 0.24,
      sheenRoughness: 0.52,
      sheenColor: new THREE.Color('#E3735B'),
      envMapIntensity: 0.72,
    });

    skin.customProgramCacheKey = () => 'monte_carlo_preintegrated_sss_v11';
    skin.onBeforeCompile = (shader) => {
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <lights_fragment_end>',
        `#include <lights_fragment_end>
        vec3 sssDirect = reflectedLight.directDiffuse;
        float sssLum = dot(sssDirect, vec3(0.299, 0.587, 0.114));
        float sssWrap = smoothstep(0.004, 0.26, sssLum) * (1.0 - smoothstep(0.30, 0.92, sssLum));
        reflectedLight.directDiffuse += diffuseColor.rgb * vec3(0.42, 0.11, 0.062) * sssWrap;
        reflectedLight.indirectDiffuse *= vec3(1.06, 0.97, 0.94);
        `
      );
    };
    return skin;
  }

  // 2a. Multi-Layered MPFB2 3D Scalp Hair Locks & Trimmed Beards (WebGL2 MSAA alphaToCoverage + depthWrite so overlapping locks never invert!)
  if (mName.includes('LocksMat')) {
    return new THREE.MeshStandardMaterial({
      name: mName,
      color: origMat.color,
      map: origMat.map,
      normalMap: origMat.normalMap,
      roughness: 0.68,
      metalness: 0.0,
      alphaTest: 0.16,
      alphaToCoverage: true,
      depthWrite: true,
      side: THREE.DoubleSide,
      envMapIntensity: 0.34,
    });
  }

  // 2b. True 3D Geometric Eyebrow & Eyelash Fibers (MPFB2 Mindfront 3D cilia)
  if (mName.includes('StrandMat')) {
    return new THREE.MeshStandardMaterial({
      name: mName,
      color: origMat.color,
      roughness: 0.44,
      metalness: 0.0,
      side: THREE.DoubleSide,
      envMapIntensity: 0.32,
    });
  }

  // 2c. Feathered Outer Hair Wisp Layer (Untouched House Croupier `dealer.glb` HairMat)
  if (mName.includes('HairMat')) {
    return new THREE.MeshStandardMaterial({
      name: mName,
      color: origMat.color,
      map: origMat.map,
      roughness: 0.84,
      metalness: 0.0,
      transparent: true,
      alphaTest: 0.03,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -1,
      side: THREE.DoubleSide,
      envMapIntensity: 0.28,
    });
  }

  // 3. Mirror-Wet Refractive Eyeballs
  if (mName.includes('EyeMat')) {
    return new THREE.MeshPhysicalMaterial({
      name: mName,
      color: origMat.color,
      map: origMat.map,
      roughness: 0.025,
      metalness: 0.0,
      ior: 1.42,
      clearcoat: 1.0,
      clearcoatRoughness: 0.012,
      envMapIntensity: 1.75,
    });
  }

  // 3b. Glossy Wet Dental Enamel & Gums
  if (mName.includes('TeethMat')) {
    return new THREE.MeshPhysicalMaterial({
      name: mName,
      color: origMat.color,
      map: origMat.map,
      roughness: 0.16,
      metalness: 0.0,
      clearcoat: 0.8,
      clearcoatRoughness: 0.05,
      envMapIntensity: 0.9,
    });
  }

  // 4. 24K Gold Anti-Reflective Crystal Spectacle Lenses
  if (mName.includes('SpecLensMat')) {
    return new THREE.MeshPhysicalMaterial({
      name: mName,
      color: origMat.color,
      roughness: 0.03,
      metalness: 0.02,
      clearcoat: 1.0,
      transparent: true,
      opacity: 0.06,
      depthWrite: false,
      envMapIntensity: 1.35,
    });
  }

  // 5. Haute Couture Velvet Gowns & Savile Row Wool Suits
  if (mName.includes('GownMat') || mName.includes('SuitMat')) {
    const isGown = mName.includes('GownMat');
    return new THREE.MeshPhysicalMaterial({
      name: mName,
      color: origMat.color,
      map: origMat.map,
      roughness: origMat.roughnessMap ? 1.0 : origMat.roughness,
      roughnessMap: origMat.roughnessMap,
      normalMap: origMat.normalMap,
      normalScale: new THREE.Vector2(0.82, 0.82),
      metalness: 0.0,
      sheen: isGown ? 0.68 : 0.34,
      sheenRoughness: isGown ? 0.38 : 0.52,
      sheenColor: new THREE.Color('#FFF6E8'),
      envMapIntensity: 0.84,
    });
  }

  const m = origMat.clone();
  m.envMapIntensity = 0.9;
  return m;
}

function cloneV11Rig(scene: THREE.Group): V11CharacterRig {
  const root = SkeletonUtils.clone(scene);
  const bones: Record<string, THREE.Bone> = {};
  const morphMeshes: MorphMeshBinding[] = [];

  root.traverse((obj) => {
    if (obj instanceof THREE.Mesh) {
      obj.castShadow = true;
      obj.receiveShadow = true;
      if (obj instanceof THREE.SkinnedMesh) {
        obj.frustumCulled = false;
        if (obj.morphTargetDictionary && obj.morphTargetInfluences) {
          morphMeshes.push({
            mesh: obj,
            dict: obj.morphTargetDictionary,
            influences: obj.morphTargetInfluences,
          });
        }
      }
      if (obj.material) {
        const rawMats = Array.isArray(obj.material) ? obj.material : [obj.material];
        const upgraded = rawMats.map(upgradeCharacterMaterial);
        obj.material = Array.isArray(obj.material) ? upgraded : upgraded[0];
      }
    }
    if (obj instanceof THREE.Bone) {
      bones[obj.name] = obj;
    }
  });

  return { root, bones, morphMeshes };
}

/**
 * Applies an additive rotation `(rx, ry, rz)` defined in Character-Root Space (`+Z` forward, `+Y` up, `+X` left)
 * cleanly on top of whatever animated pose `THREE.AnimationMixer` evaluated this frame!
 */
function applyAdditiveCharSpaceRot(
  charRoot: THREE.Object3D,
  bone: THREE.Bone | undefined,
  rx: number,
  ry: number,
  rz: number
) {
  if (!bone || !bone.parent) return;
  if (Math.abs(rx) < 1e-5 && Math.abs(ry) < 1e-5 && Math.abs(rz) < 1e-5) return;

  charRoot.getWorldQuaternion(_qCharRootWorld);
  bone.parent.getWorldQuaternion(_qParentWorld);
  _qParentWorldInv.copy(_qParentWorld).invert();

  _eulerTmp.set(rx, ry, rz, 'YXZ');
  _qDeltaChar.setFromEuler(_eulerTmp);
  // Convert character-space delta -> world-space delta: qRoot * qDeltaChar * qRoot^-1
  _qDeltaWorld
    .copy(_qCharRootWorld)
    .multiply(_qDeltaChar)
    .multiply(_qLocalTarget.copy(_qCharRootWorld).invert());

  // Apply world-space delta to bone's local quaternion: qParent^-1 * qDeltaWorld * qParent * qBoneLocal
  _qLocalCur.copy(bone.quaternion);
  bone.quaternion
    .copy(_qParentWorldInv)
    .multiply(_qDeltaWorld)
    .multiply(_qParentWorld)
    .multiply(_qLocalCur);
  bone.updateMatrixWorld(true);
}

/**
 * Analytical Two-Bone Limb IK Solver (Law of Cosines + Pole Vector + Smooth Blend Weight `weight in [0..1]`).
 * Moves `handBone` (Wrist) directly to `targetCharPos` (in `charRoot` local space!) while bending the elbow
 * naturally toward `poleCharPos`, seamlessly blending from the underlying Mixamo optical mocap pose!
 */
function solveTwoBoneArmIK(
  charRoot: THREE.Object3D,
  upperArm: THREE.Bone | undefined,
  forearm: THREE.Bone | undefined,
  hand: THREE.Bone | undefined,
  targetCharPos: THREE.Vector3,
  poleCharPos: THREE.Vector3,
  weight: number,
  wristPitchDown = 0,
  wristYawIn = 0
) {
  if (!upperArm || !forearm || !hand || !upperArm.parent || weight <= 0.001) return;

  upperArm.parent.updateMatrixWorld(true);
  upperArm.updateMatrixWorld(true);

  // Convert target & elbow pole from character-root space -> Three.js World Space
  const targetWorld = _vA.copy(targetCharPos).applyMatrix4(charRoot.matrixWorld);
  const poleWorld = _vPole.copy(poleCharPos).applyMatrix4(charRoot.matrixWorld);

  upperArm.getWorldPosition(_vShoulder);
  forearm.getWorldPosition(_vElbow);
  hand.getWorldPosition(_vWrist);

  const L1 = _vShoulder.distanceTo(_vElbow);
  const L2 = _vElbow.distanceTo(_vWrist);
  if (L1 < 0.05 || L2 < 0.05) return;

  const toTarget = _vB.subVectors(targetWorld, _vShoulder);
  const rawDist = toTarget.length();
  const maxReach = (L1 + L2) * 0.992;
  const minReach = Math.abs(L1 - L2) + 0.03;
  const d = THREE.MathUtils.clamp(rawDist, minReach, maxReach);

  const uDir = toTarget.normalize();

  // Law of cosines at shoulder angle alpha
  const cosAlpha = THREE.MathUtils.clamp((L1 * L1 + d * d - L2 * L2) / (2 * L1 * d), -1, 1);
  const sinAlpha = Math.sqrt(Math.max(0, 1 - cosAlpha * cosAlpha));

  // Orthonormal pole direction perpendicular to uDir
  const poleDir = _vC.subVectors(poleWorld, _vShoulder);
  poleDir.addScaledVector(uDir, -poleDir.dot(uDir));
  if (poleDir.lengthSq() < 1e-6) {
    poleDir.set(0, -1, 0);
  } else {
    poleDir.normalize();
  }

  // Desired IK elbow world position
  const desiredElbowWorld = _vC
    .copy(_vShoulder)
    .addScaledVector(uDir, L1 * cosAlpha)
    .addScaledVector(poleDir, L1 * sinAlpha);

  // 1. Swing UpperArm toward desiredElbowWorld blended by `weight`
  _vDirCur.subVectors(_vElbow, _vShoulder).normalize();
  _vDirDes.subVectors(desiredElbowWorld, _vShoulder).normalize();
  _qDeltaWorld.setFromUnitVectors(_vDirCur, _vDirDes);

  upperArm.parent.getWorldQuaternion(_qParentWorld);
  _qParentWorldInv.copy(_qParentWorld).invert();
  _qLocalCur.copy(upperArm.quaternion);
  _qLocalTarget
    .copy(_qParentWorldInv)
    .multiply(_qDeltaWorld)
    .multiply(_qParentWorld)
    .multiply(_qLocalCur);
  upperArm.quaternion.slerp(_qLocalTarget, weight);
  upperArm.updateMatrixWorld(true);

  // 2. Re-read updated Elbow & Wrist, swing Forearm toward targetWorld blended by `weight`
  forearm.getWorldPosition(_vElbow);
  hand.getWorldPosition(_vWrist);

  _vDirCur.subVectors(_vWrist, _vElbow).normalize();
  _vDirDes.subVectors(targetWorld, _vElbow).normalize();
  _qDeltaWorld.setFromUnitVectors(_vDirCur, _vDirDes);

  forearm.parent!.getWorldQuaternion(_qParentWorld);
  _qParentWorldInv.copy(_qParentWorld).invert();
  _qLocalCur.copy(forearm.quaternion);
  _qLocalTarget
    .copy(_qParentWorldInv)
    .multiply(_qDeltaWorld)
    .multiply(_qParentWorld)
    .multiply(_qLocalCur);
  forearm.quaternion.slerp(_qLocalTarget, weight);
  forearm.updateMatrixWorld(true);

  // 3. Subtle wrist pitch/yaw articulation
  if (Math.abs(wristPitchDown) > 1e-4 || Math.abs(wristYawIn) > 1e-4) {
    applyAdditiveCharSpaceRot(charRoot, hand, wristPitchDown * weight, wristYawIn * weight, 0);
  }
}

/**
 * Articulates all 15 phalanges (`Finger0..4`, `Finger01..42`) on Right or Left 5-Finger Hand!
 * In Rocketbox Bip01, local `+Z` rotation curls fingers smoothly inward toward the palm!
 */
function curlFiveFingers(
  bones: Record<string, THREE.Bone>,
  side: 'L' | 'R',
  indexMiddleCurl: number,
  ringPinkyCurl: number,
  thumbCurl: number
) {
  const specs: [number, number][] = [
    [0, thumbCurl * 0.55],
    [1, indexMiddleCurl],
    [2, indexMiddleCurl * 1.04],
    [3, ringPinkyCurl * 1.08],
    [4, ringPinkyCurl * 1.15],
  ];

  for (const [fIdx, amt] of specs) {
    if (Math.abs(amt) < 1e-4) continue;
    for (const [sfx, scale] of [
      ['', 0.42],
      ['1', 0.55],
      ['2', 0.38],
    ] as const) {
      const b = bones[`Bip01 ${side} Finger${fIdx}${sfx}`];
      if (!b) continue;
      _eulerTmp.set(0, 0, amt * scale);
      _qFingerCurl.setFromEuler(_eulerTmp);
      b.quaternion.multiply(_qFingerCurl);
    }
  }
}

function setMorphTargetSmooth(
  morphMeshes: MorphMeshBinding[],
  name: string,
  targetVal: number,
  alpha: number
) {
  const clamped = THREE.MathUtils.clamp(targetVal, 0, 1);
  for (const mm of morphMeshes) {
    const idx = mm.dict[name];
    if (idx !== undefined) {
      mm.influences[idx] = THREE.MathUtils.lerp(mm.influences[idx] ?? 0, clamped, alpha);
    }
  }
}

function smoothEnvelope(p: number, attack = 0.24, hold = 0.56): number {
  if (p <= 0 || p >= 1) return 0;
  if (p < attack) {
    const u = p / attack;
    return u * u * (3 - 2 * u);
  }
  if (p < hold) return 1;
  const u = (p - hold) / (1 - hold);
  return 1 - u * u * (3 - 2 * u);
}

function smoothStep(e0: number, e1: number, x: number): number {
  const t = THREE.MathUtils.clamp((x - e0) / (e1 - e0 + 1e-6), 0, 1);
  return t * t * (3 - 2 * t);
}

export function LuxuryArmchair({
  position,
  rotationY,
}: {
  position: [number, number, number];
  rotationY: number;
  occupied?: boolean;
}) {
  const { scene } = useGLTF(MODEL_PATHS.armchair);
  const cloned = useMemo(() => {
    const c = scene.clone(true);
    c.traverse((o) => {
      if (o instanceof THREE.Mesh) {
        o.castShadow = true;
        o.receiveShadow = true;
      }
    });
    return c;
  }, [scene]);

  return (
    <group position={position} rotation={[0, rotationY, 0]}>
      <primitive object={cloned} />
    </group>
  );
}

/**
 * V11 Photorealistic 80-Bone + 40-Blendshape + Optical-Mocap Seated VIP AI Opponent:
 * - Plays authentic Mixamo optical motion-captured NLA clips (`Idle`, `Idle_Alt`, `Talk`, `Fold`, `Disbelief`, `Win`)
 *   with smooth `AnimationMixer` cross-fading and desynchronized per-seat phase/speed.
 * - Layers post-mocap analytical Two-Bone Arm IK + 15-joint 5-Finger articulation directly onto exact 3D table coordinates
 *   (`check` double-taps the calfskin rail firing frame-exact knuckle thuds; `call`/`raise` pinches own chip stack & sweeps
 *   across the betting line; `all_in` shoves with both hands; `fold` flicks hole cards into muck; `isThinking` touches 24K glasses/chin).
 * - Drives all 15 Oculus Lip-Sync Visemes + 23 Apple ARKit facial micro-expressions (blinks, squints, brow furrows, smirks, frowns) at 60fps!
 */
export function SeatedAiCharacter({
  player,
  isActing,
  isDealer,
  actingSeatSlot,
  streetKey,
  isWinner = false,
}: {
  player: PlayerState;
  isActing: boolean;
  isDealer: boolean;
  actingSeatSlot: number | null;
  streetKey: string;
  isWinner?: boolean;
}) {
  const seat = SEAT_TRANSFORMS[player.totalSeatSlot];
  const personaId = player.persona?.id ?? 'viktor';
  const modelUrl = MODEL_PATHS[personaId] ?? MODEL_PATHS.viktor;
  const hasGlasses = personaId === 'viktor' || personaId === 'chen';

  const { scene, animations } = useGLTF(modelUrl);
  const rig = useMemo(() => cloneV11Rig(scene), [scene]);

  // Setup THREE.AnimationMixer & bind all baked optical mocap clips
  const mixerData = useMemo(() => {
    const mixer = new THREE.AnimationMixer(rig.root);
    const actions: Record<string, THREE.AnimationAction> = {};
    for (const clip of animations) {
      const act = mixer.clipAction(clip);
      actions[clip.name] = act;
    }
    const idleAct = actions.Idle ?? Object.values(actions)[0];
    if (idleAct) {
      idleAct.timeScale = 0.92 + (player.seatIndex % 5) * 0.035;
      idleAct.time = (player.seatIndex * 1.37) % Math.max(0.5, idleAct.getClip().duration);
      idleAct.play();
    }
    return { mixer, actions, initialName: idleAct ? 'Idle' : '' };
  }, [rig.root, animations, player.seatIndex]);

  useEffect(() => {
    return () => {
      mixerData.mixer.stopAllAction();
    };
  }, [mixerData]);

  const stRef = useRef({
    activeClipName: 'Idle',
    nextIdleSwapAt: 8 + player.seatIndex * 2.3,
    // Gaze & torso channels
    headYaw: 0,
    headPitch: 0,
    eyeYaw: 0,
    eyePitch: 0,
    torsoLean: 0,
    thinkBlend: 0,
    lookAtBoardUntil: 0,
    // Autonomous ARKit Blinking
    nextBlinkAt: 1.1 + (player.seatIndex % 4) * 0.8,
    blinkStart: -10,
    blinkDur: 0.15,
    isDoubleBlink: false,
    // Eye micro-saccades
    nextSaccadeAt: 0.7,
    saccadeYaw: 0,
    saccadePitch: 0,
    // Synchronized discrete poker gesture timeline (triggered immediately on `pendingGesture` OR human/blind `lastAction`!)
    gestureType: null as PlayerActionType | 'sb' | 'bb' | null,
    gestureStartAt: -10,
    lastGestureToken: '',
    tap1Fired: false,
    tap2Fired: false,
  });

  const crossFadeMocap = (targetName: string, fadeSec = 0.38, loopOnce = false) => {
    const curName = stRef.current.activeClipName;
    if (curName === targetName) return;
    const nextAct = mixerData.actions[targetName];
    if (!nextAct) return;
    const prevAct = mixerData.actions[curName];

    nextAct.reset();
    if (loopOnce) {
      nextAct.setLoop(THREE.LoopOnce, 1);
      nextAct.clampWhenFinished = true;
    } else {
      nextAct.setLoop(THREE.LoopRepeat, Infinity);
      nextAct.clampWhenFinished = false;
    }
    nextAct.play();
    if (prevAct) {
      prevAct.crossFadeTo(nextAct, fadeSec, false);
    }
    stRef.current.activeClipName = targetName;
  };

  // Glance at community cards whenever a new street is dealt
  useEffect(() => {
    stRef.current.lookAtBoardUntil = performance.now() * 0.001 + 2.1;
  }, [streetKey]);

  // Start physical arm/hand gesture immediately when `pendingGesture` begins (anticipation BEFORE chips fly!),
  // and avoid double-firing when `applyPlayerAction` commits `lastAction` 420ms later!
  const activeActionType = player.pendingGesture ?? player.lastAction ?? null;
  const gestureToken = player.pendingGesture
    ? `pending_${player.pendingGesture}_${player.pendingGestureAt ?? 0}`
    : player.lastAction
      ? `committed_${player.lastAction}_${player.lastActionLabel ?? ''}_${player.chips}`
      : '';

  useEffect(() => {
    const st = stRef.current;
    if (!activeActionType) {
      st.lastGestureToken = '';
      return;
    }
    // If transitioning from `pending_X` -> `committed_X` for the same gesture within 1.4s, keep the smooth gesture flowing!
    const nowSec = performance.now() * 0.001;
    if (
      gestureToken.startsWith('committed_') &&
      st.gestureType === activeActionType &&
      nowSec - st.gestureStartAt < 1.35
    ) {
      st.lastGestureToken = gestureToken;
      return;
    }

    if (gestureToken !== st.lastGestureToken) {
      st.lastGestureToken = gestureToken;
      st.gestureType = activeActionType;
      st.gestureStartAt = nowSec;
      st.tap1Fired = false;
      st.tap2Fired = false;

      if (activeActionType === 'fold') {
        crossFadeMocap('Fold', 0.25, true);
      }
    }
  }, [activeActionType, gestureToken]);

  const showTalk =
    Boolean(player.tableTalk) &&
    player.tableTalkAt !== undefined &&
    Date.now() - player.tableTalkAt < 7200;

  useFrame(({ clock }, delta) => {
    const dt = Math.min(0.05, delta);
    const now = performance.now() * 0.001;
    const t = clock.getElapsedTime() + player.seatIndex * 1.67;
    const st = stRef.current;
    const b = rig.bones;

    // 1. Sample Real-Time 15-Viseme Voice Lip-Sync Frame
    const voiceFrame = voiceEngine.sampleVisemeFrame(player.id);

    // 2. Drive Optical Mocap State Machine (`Idle` <-> `Idle_Alt` <-> `Talk` <-> `Win` <-> `Fold`)
    const gAge = st.gestureType ? now - st.gestureStartAt : 999;
    if (isWinner) {
      crossFadeMocap('Win', 0.35, false);
    } else if (st.gestureType === 'fold' && gAge < 1.8) {
      // Let one-shot Fold disapproval mocap play out
    } else if (voiceFrame.isSpeaking || showTalk) {
      crossFadeMocap('Talk', 0.32, false);
    } else {
      if (st.activeClipName !== 'Idle' && st.activeClipName !== 'Idle_Alt') {
        crossFadeMocap('Idle', 0.45, false);
      } else if (now >= st.nextIdleSwapAt) {
        st.nextIdleSwapAt = now + 7.5 + ((player.seatIndex * 3.1 + t) % 5.5);
        const nextIdle =
          st.activeClipName === 'Idle' && mixerData.actions.Idle_Alt ? 'Idle_Alt' : 'Idle';
        crossFadeMocap(nextIdle, 0.85, false);
      }
    }

    // Advance underlying 80-bone optical motion capture!
    mixerData.mixer.update(dt);
    rig.root.updateMatrixWorld(true);

    const smoothBody = 1 - Math.exp(-dt * 7.0);
    const smoothEye = 1 - Math.exp(-dt * 18.0);
    const smoothMorph = 1 - Math.exp(-dt * 16.0);

    const isFolded = player.status === 'folded';
    const isThinking = Boolean(player.isThinking && !player.pendingGesture);
    st.thinkBlend = THREE.MathUtils.lerp(st.thinkBlend, isThinking ? 1.0 : 0.0, smoothBody);

    // 3. World-Space Gaze Solver -> Additive Neck, Head & Eyeball Tracking
    let lookWorldX = 0;
    let lookWorldY = TABLE_HEIGHT + 0.05;
    let lookWorldZ = 0;

    if (isThinking) {
      const cyc = t % 5.4;
      if (cyc < 1.55) {
        // Peek down at own hole cards
        lookWorldX = seat.holeCardsPos[0];
        lookWorldY = TABLE_HEIGHT + 0.01;
        lookWorldZ = seat.holeCardsPos[2];
      } else if (cyc > 3.55) {
        // Size up Human VIP across the table at South Master Seat
        lookWorldX = 0;
        lookWorldY = 1.38;
        lookWorldZ = 1.65;
      } else {
        // Scan community cards
        lookWorldX = 0;
        lookWorldY = TABLE_HEIGHT + 0.02;
        lookWorldZ = 0;
      }
    } else if (now < st.lookAtBoardUntil) {
      lookWorldX = 0;
      lookWorldY = TABLE_HEIGHT + 0.02;
      lookWorldZ = 0;
    } else if (
      actingSeatSlot !== null &&
      actingSeatSlot !== player.totalSeatSlot &&
      SEAT_TRANSFORMS[actingSeatSlot]
    ) {
      const actSeat = SEAT_TRANSFORMS[actingSeatSlot];
      lookWorldX = actSeat.characterPos[0] * 0.85;
      lookWorldY = 1.18;
      lookWorldZ = actSeat.characterPos[2] * 0.85;
    }

    _vTargetLocal.set(lookWorldX, lookWorldY, lookWorldZ);
    rig.root.worldToLocal(_vTargetLocal);

    // Periodic biological eye micro-saccades
    if (now >= st.nextSaccadeAt) {
      st.nextSaccadeAt = now + 0.6 + Math.abs(Math.sin(t * 17.3)) * 1.1;
      st.saccadeYaw = Math.sin(t * 73.1) * 0.038;
      st.saccadePitch = Math.cos(t * 41.7) * 0.022;
    }

    const horizDist = Math.max(0.35, Math.hypot(_vTargetLocal.x, _vTargetLocal.z));
    const rawYaw = THREE.MathUtils.clamp(Math.atan2(_vTargetLocal.x, _vTargetLocal.z), -0.82, 0.82);
    const rawPitchDown = THREE.MathUtils.clamp(
      Math.atan2(1.21 - _vTargetLocal.y, horizDist),
      -0.25,
      0.42
    );

    const targetHeadYaw = isFolded ? Math.sin(t * 0.25) * 0.06 : rawYaw * 0.56;
    const targetHeadPitch = isFolded ? -0.05 : rawPitchDown * 0.52 - 0.06;
    const targetEyeYaw = (isFolded ? 0 : rawYaw * 0.34) + st.saccadeYaw;
    const targetEyePitch = (isFolded ? 0 : rawPitchDown * 0.28) + st.saccadePitch;

    st.headYaw = THREE.MathUtils.lerp(st.headYaw, targetHeadYaw, smoothBody);
    st.headPitch = THREE.MathUtils.lerp(st.headPitch, targetHeadPitch, smoothBody);
    st.eyeYaw = THREE.MathUtils.lerp(st.eyeYaw, targetEyeYaw, smoothEye);
    st.eyePitch = THREE.MathUtils.lerp(st.eyePitch, targetEyePitch, smoothEye);

    // 4. Torso Forward Lean + Analytical Two-Bone Table IK & 5-Finger Articulation!
    let desiredTorsoLean = isFolded ? -0.06 : isThinking ? 0.075 : 0.015;
    let rIkWeight = 0;
    let lIkWeight = 0;
    const rIkTarget = _vChipLocal.set(-0.22, 0.82, 0.32);
    const lIkTarget = _vBetLocal.set(0.22, 0.82, 0.32);
    let rWristPitch = 0;
    let rWristYaw = 0;
    let rIndexCurl = 0;
    let rRingCurl = 0;
    let rThumbCurl = 0;
    let lFingerCurl = 0;

    // Convert seat's exact 3D chipStackPos, betPos & holeCardsPos into character local coordinates!
    const chipLocal = _vChipLocal.set(...seat.chipStackPos);
    rig.root.worldToLocal(chipLocal);
    const betLocal = _vBetLocal.set(...seat.betPos);
    rig.root.worldToLocal(betLocal);
    const cardLocal = _vCardLocal.set(...seat.holeCardsPos);
    rig.root.worldToLocal(cardLocal);

    // Clamp comfortable ergonomic table reach on felt so jacket shoulders stay crisp
    const reachChipZ = THREE.MathUtils.clamp(chipLocal.z, 0.46, 0.56);
    const reachChipX = THREE.MathUtils.clamp(chipLocal.x, -0.26, -0.06);
    const reachPushZ = THREE.MathUtils.clamp(betLocal.z, 0.58, 0.67);

    if (st.gestureType) {
      if (st.gestureType === 'check' && gAge < 0.96) {
        // Double Knuckle-Tap directly on top of the Padded Black Calfskin Leather Rail (z=0.45m, y=0.915m)!
        const p = gAge / 0.96;
        const env = smoothEnvelope(p, 0.22, 0.78);
        const tap1 = Math.exp(-Math.pow((p - 0.35) / 0.065, 2));
        const tap2 = Math.exp(-Math.pow((p - 0.57) / 0.065, 2));
        const tapDrop = (tap1 + tap2 * 1.15) * 0.036;

        // Fire frame-exact spatial knuckle tap thuds at the exact two downward troughs!
        if (p >= 0.34 && !st.tap1Fired) {
          st.tap1Fired = true;
          soundEngine.playSingleKnuckleTap(player.totalSeatSlot, false);
        }
        if (p >= 0.56 && !st.tap2Fired) {
          st.tap2Fired = true;
          soundEngine.playSingleKnuckleTap(player.totalSeatSlot, true);
        }

        desiredTorsoLean += 0.08 * env;
        rIkWeight = env * 0.92;
        rIkTarget.set(-0.13, 0.945 - tapDrop, 0.45);
        rWristPitch = (tap1 + tap2) * 0.28;
        rIndexCurl = 0.25;
        rRingCurl = 0.85;
        rThumbCurl = 0.65;
      } else if (
        (st.gestureType === 'call' ||
          st.gestureType === 'raise' ||
          st.gestureType === 'sb' ||
          st.gestureType === 'bb') &&
        gAge < 1.24
      ) {
        // Reach to Own 3D Chip Stack -> Pinch Ceramic Chips -> Glide Forward Across Betting Line -> Open Fingers to Release!
        const p = gAge / 1.24;
        const env = smoothEnvelope(p, 0.22, 0.74);
        const pushSlide = smoothStep(0.26, 0.64, p);
        const liftArc = Math.sin(pushSlide * Math.PI) * 0.028;
        const pinch = smoothStep(0.12, 0.28, p) * (1 - smoothStep(0.46, 0.66, p));

        desiredTorsoLean += 0.13 * env;
        rIkWeight = env * 0.95;
        rIkTarget.set(
          THREE.MathUtils.lerp(reachChipX, reachChipX * 0.45, pushSlide),
          0.855 + liftArc,
          THREE.MathUtils.lerp(reachChipZ, reachPushZ, pushSlide)
        );
        rWristPitch = 0.12 - smoothStep(0.45, 0.68, p) * 0.22;
        rIndexCurl = 0.15 + pinch * 0.68;
        rRingCurl = 0.35 + pinch * 0.55;
        rThumbCurl = 0.2 + pinch * 0.65;
      } else if (st.gestureType === 'all_in' && gAge < 1.62) {
        // Commanding Two-Handed All-In Stack Shove!
        const p = gAge / 1.62;
        const env = smoothEnvelope(p, 0.2, 0.76);
        const shove = smoothStep(0.24, 0.66, p);
        const releaseSpread = smoothStep(0.54, 0.76, p);

        desiredTorsoLean += 0.19 * env;
        rIkWeight = env * 0.96;
        lIkWeight = env * 0.96;
        const curZ = THREE.MathUtils.lerp(0.47, 0.66, shove);
        const curY = 0.855 - shove * 0.015;
        rIkTarget.set(THREE.MathUtils.lerp(-0.15, -0.09, shove), curY, curZ);
        lIkTarget.set(THREE.MathUtils.lerp(0.15, 0.09, shove), curY, curZ);
        rWristPitch = -0.18 * releaseSpread;
        const grip = (1 - releaseSpread) * 0.55;
        rIndexCurl = grip;
        rRingCurl = grip;
        rThumbCurl = grip;
        lFingerCurl = grip;
      } else if (st.gestureType === 'fold' && gAge < 1.08) {
        // Crisp Hole-Card Pickup & Forward-Inward Wrist-Flick Muck!
        const p = gAge / 1.08;
        const env = smoothEnvelope(p, 0.2, 0.68);
        const flick = smoothStep(0.22, 0.58, p);

        desiredTorsoLean += 0.09 * env;
        rIkWeight = env * 0.9;
        const startX = THREE.MathUtils.clamp(cardLocal.x - 0.03, -0.14, 0.04);
        const startZ = THREE.MathUtils.clamp(cardLocal.z, 0.46, 0.54);
        rIkTarget.set(
          THREE.MathUtils.lerp(startX, startX + 0.09, flick),
          0.845 + Math.sin(flick * Math.PI) * 0.025,
          THREE.MathUtils.lerp(startZ, 0.62, flick)
        );
        rWristPitch = Math.sin(flick * Math.PI) * 0.34;
        rWristYaw = flick * 0.28;
        rIndexCurl = (1 - flick) * 0.48;
        rRingCurl = 0.65;
        rThumbCurl = (1 - flick) * 0.5;
      } else {
        st.gestureType = null;
      }
    }

    // DeepSeek Thinking Contemplation IK: 24K Spectacles Temple Adjustment (`viktor`/`chen`) or Classic Chin-Rest!
    if (st.thinkBlend > 0.015 && rIkWeight < 0.5) {
      const tb = st.thinkBlend * (1 - rIkWeight);
      const microWave = Math.sin(t * 2.1) * 0.008;
      rIkWeight = Math.max(rIkWeight, tb * 0.88);
      if (hasGlasses && (t % 6.0) < 2.6) {
        // Delicately touch 24K gold spectacle frame temple!
        rIkTarget.set(-0.088, 1.215 + microWave, 0.215);
        rIndexCurl = 0.32;
        rRingCurl = 0.92;
        rThumbCurl = 0.55;
      } else {
        // Contemplative poker chin/jawline rest
        rIkTarget.set(-0.048, 1.105 + microWave, 0.215);
        rIndexCurl = 0.45;
        rRingCurl = 0.88;
        rThumbCurl = 0.6;
      }
    }

    // Apply Torso Lean + Gaze Additive Rotations BEFORE Arm IK so shoulder positions include live torso lean!
    st.torsoLean = THREE.MathUtils.lerp(st.torsoLean, desiredTorsoLean, smoothBody);
    applyAdditiveCharSpaceRot(rig.root, b['Bip01 Spine1'], st.torsoLean * 0.45, 0, 0);
    applyAdditiveCharSpaceRot(rig.root, b['Bip01 Spine2'], st.torsoLean * 0.55, st.headYaw * 0.14, 0);
    applyAdditiveCharSpaceRot(rig.root, b['Bip01 Neck'], st.headPitch * 0.38, st.headYaw * 0.38, 0);
    applyAdditiveCharSpaceRot(
      rig.root,
      b['Bip01 Head'],
      st.headPitch * 0.62,
      st.headYaw * 0.62,
      isThinking ? -0.05 : 0
    );
    applyAdditiveCharSpaceRot(rig.root, b['Bip01 LEye'], st.eyePitch, st.eyeYaw, 0);
    applyAdditiveCharSpaceRot(rig.root, b['Bip01 REye'], st.eyePitch, st.eyeYaw, 0);

    // Solve Analytical Two-Bone Right & Left Arm IK + 15-Phalanx Finger Curl!
    if (rIkWeight > 0.002) {
      solveTwoBoneArmIK(
        rig.root,
        b['Bip01 R UpperArm'],
        b['Bip01 R Forearm'],
        b['Bip01 R Hand'],
        rIkTarget,
        _vC.set(-0.38, 0.76, -0.06),
        rIkWeight,
        rWristPitch,
        rWristYaw
      );
      curlFiveFingers(b, 'R', rIndexCurl * rIkWeight, rRingCurl * rIkWeight, rThumbCurl * rIkWeight);
    }
    if (lIkWeight > 0.002) {
      solveTwoBoneArmIK(
        rig.root,
        b['Bip01 L UpperArm'],
        b['Bip01 L Forearm'],
        b['Bip01 L Hand'],
        lIkTarget,
        _vC.set(0.38, 0.76, -0.06),
        lIkWeight,
        rWristPitch,
        0
      );
      curlFiveFingers(b, 'L', lFingerCurl * lIkWeight, lFingerCurl * lIkWeight, lFingerCurl * lIkWeight);
    }

    // 5. Drive All 40 Facial Morph Targets (15 Oculus Lip-Sync Visemes + ARKit Blinking & Poker Tells)!
    if (rig.morphMeshes.length > 0) {
      // A. Autonomous ARKit Eyelid Blinking & Double-Blinks
      if (now >= st.nextBlinkAt) {
        st.blinkStart = now;
        st.isDoubleBlink = Math.sin(t * 89.3) > 0.64;
        st.blinkDur = st.isDoubleBlink ? 0.30 : 0.145;
        st.nextBlinkAt = now + 2.2 + Math.abs(Math.sin(t * 31.7 + player.seatIndex)) * 3.4;
      }
      let blinkVal = 0;
      const bEl = now - st.blinkStart;
      if (bEl >= 0 && bEl <= st.blinkDur) {
        if (st.isDoubleBlink) {
          const sub = (bEl / st.blinkDur) * 2.0;
          blinkVal = Math.sin((sub < 1.0 ? sub : sub - 1.0) * Math.PI);
        } else {
          blinkVal = Math.sin((bEl / st.blinkDur) * Math.PI);
        }
      }
      setMorphTargetSmooth(rig.morphMeshes, 'AK_09_EyeBlinkLeft', blinkVal, 0.75);
      setMorphTargetSmooth(rig.morphMeshes, 'AK_10_EyeBlinkRight', blinkVal, 0.75);

      // B. 15 Oculus Lip-Sync Visemes + JawOpen
      for (const vName of VISEME_NAMES) {
        const targetV = voiceFrame.visemes[vName] ?? 0;
        setMorphTargetSmooth(rig.morphMeshes, vName, targetV, 0.55);
      }
      setMorphTargetSmooth(rig.morphMeshes, 'AK_25_JawOpen', voiceFrame.jawOpen, 0.52);

      // C. Contextual Poker Micro-Expressions (Tells)
      const isAllIn = player.lastAction === 'all_in' || player.pendingGesture === 'all_in';
      const isRaise = player.lastAction === 'raise' || player.pendingGesture === 'raise';

      const squintTarget = isThinking ? 0.32 : isAllIn ? 0.38 : isRaise ? 0.18 : 0.04;
      const browDownTarget = isThinking ? 0.28 : isAllIn ? 0.34 : 0.0;
      const browUpTarget = voiceFrame.browAccent + (isWinner ? 0.24 : 0);
      const smileLTarget = isWinner ? 0.56 : isRaise && (player.persona?.aggression ?? 0.5) > 0.7 ? 0.22 : 0.03;
      const smileRTarget = isWinner ? 0.56 : 0.03;
      const frownTarget = isFolded ? 0.26 : 0.0;
      const lipPressTarget = isThinking && !voiceFrame.isSpeaking ? 0.28 : 0.0;

      setMorphTargetSmooth(rig.morphMeshes, 'AK_19_EyeSquintLeft', squintTarget, smoothMorph);
      setMorphTargetSmooth(rig.morphMeshes, 'AK_20_EyeSquintRight', squintTarget, smoothMorph);
      setMorphTargetSmooth(rig.morphMeshes, 'AK_01_BrowDownLeft', browDownTarget, smoothMorph);
      setMorphTargetSmooth(rig.morphMeshes, 'AK_02_BrowDownRight', browDownTarget, smoothMorph);
      setMorphTargetSmooth(rig.morphMeshes, 'AK_03_BrowInnerUp', browUpTarget, smoothMorph);
      setMorphTargetSmooth(rig.morphMeshes, 'AK_44_MouthSmileLeft', smileLTarget, smoothMorph);
      setMorphTargetSmooth(rig.morphMeshes, 'AK_45_MouthSmileRight', smileRTarget, smoothMorph);
      setMorphTargetSmooth(rig.morphMeshes, 'AK_07_CheekSquintLeft', smileLTarget * 0.55, smoothMorph);
      setMorphTargetSmooth(rig.morphMeshes, 'AK_08_CheekSquintRight', smileRTarget * 0.55, smoothMorph);
      setMorphTargetSmooth(rig.morphMeshes, 'AK_30_MouthFrownLeft', frownTarget, smoothMorph);
      setMorphTargetSmooth(rig.morphMeshes, 'AK_31_MouthFrownRight', frownTarget, smoothMorph);
      setMorphTargetSmooth(rig.morphMeshes, 'AK_36_MouthPressLeft', lipPressTarget, smoothMorph);
      setMorphTargetSmooth(rig.morphMeshes, 'AK_37_MouthPressRight', lipPressTarget, smoothMorph);
    }
  });

  return (
    <group position={seat.characterPos} rotation={[0, seat.facingYaw, 0]}>
      <primitive object={rig.root} />

      {/* Warm Three-Point Portrait Key + Subsurface Rim Fill */}
      <pointLight
        position={[0.18, 1.38, 0.54]}
        intensity={isActing ? 1.35 : 0.46}
        distance={isActing ? 2.35 : 1.6}
        color={isActing ? '#F8D889' : '#FFEAD2'}
      />

      {/* Compact Luxury Black-Gold Nameplate & Table Talk Bubble */}
      <Html
        position={[0, player.totalSeatSlot % 2 === 0 ? 1.62 : 1.54, 0.04]}
        center
        distanceFactor={2.15}
        zIndexRange={[18, 0]}
        style={{ pointerEvents: 'none' }}
      >
        <div className="flex flex-col items-center gap-1 select-none whitespace-nowrap">
          {showTalk && (
            <div
              style={{ background: 'rgba(11, 13, 19, 0.96)' }}
              className="max-w-[215px] whitespace-normal text-center px-3 py-1.5 rounded-xl border border-gold-400/80 text-gold-100 text-[11px] font-serif shadow-gold-strong"
            >
              “{player.tableTalk}”
            </div>
          )}

          <div
            style={{
              background: isActing ? 'rgba(18, 20, 29, 0.96)' : 'rgba(10, 12, 17, 0.92)',
            }}
            className={`px-2.5 py-1 rounded-xl transition-all duration-300 border ${
              isActing
                ? 'border-gold-400 shadow-gold-strong scale-105'
                : player.status === 'folded'
                  ? 'border-white/10 opacity-50'
                  : 'border-gold-500/40 shadow-lg'
            }`}
          >
            <div className="flex items-center gap-1.5">
              {isDealer && (
                <span className="w-3.5 h-3.5 rounded-full bg-gradient-to-br from-gold-200 to-gold-600 text-obsidian-950 font-bold text-[9px] flex items-center justify-center shadow">
                  D
                </span>
              )}
              <span className="text-[11px] font-semibold text-gold-100 tracking-wide">
                {player.name}
              </span>
              <span className="text-[9px] px-1.5 py-0.2 rounded bg-gold-500/20 text-gold-300 border border-gold-500/30">
                {player.persona?.tag}
              </span>
            </div>

            <div className="mt-0.5 flex items-center justify-between gap-2.5 text-[10px]">
              <span className="font-mono font-semibold text-gold-300">
                ${player.chips.toLocaleString()}
              </span>
              {player.isThinking ? (
                <span className="text-amber-300 animate-pulse font-medium flex items-center gap-1">
                  <span className="inline-block w-1.5 h-1.5 rounded-full bg-amber-300 animate-ping" />
                  DeepSeek 思考中...
                </span>
              ) : player.lastActionLabel ? (
                <span
                  className={`font-medium ${
                    player.lastAction === 'fold'
                      ? 'text-zinc-400'
                      : player.lastAction === 'all_in'
                        ? 'text-rose-400 font-bold'
                        : player.lastAction === 'raise'
                          ? 'text-amber-300'
                          : 'text-emerald-300'
                  }`}
                >
                  {player.lastActionLabel}
                </span>
              ) : (
                <span className="text-zinc-400">待命</span>
              )}
            </div>
          </div>
        </div>
      </Html>
    </group>
  );
}

/**
 * V11 Photorealistic 80-Bone Optical-Mocap Standing Monte Carlo House Croupier:
 * - Cross-fades smoothly between optical mocap `Idle` (`Breathing_Idle`) and authentic card-dealing clips (`Deal_1` / `Deal_2`)
 *   whenever a new hand or Flop/Turn/River street is dealt.
 * - Tracks the active seat with natural head & eyeball gaze + ARKit eyelid blinking!
 */
export function StandingHouseDealer({
  actingSeatSlot,
  dealTriggerKey,
}: {
  actingSeatSlot: number | null;
  dealTriggerKey: string;
}) {
  const { scene, animations } = useGLTF(MODEL_PATHS.dealer);
  const rig = useMemo(() => cloneV11Rig(scene), [scene]);

  const mixerData = useMemo(() => {
    const mixer = new THREE.AnimationMixer(rig.root);
    const actions: Record<string, THREE.AnimationAction> = {};
    for (const clip of animations) {
      actions[clip.name] = mixer.clipAction(clip);
    }
    if (actions.Idle) {
      actions.Idle.play();
    }
    return { mixer, actions };
  }, [rig.root, animations]);

  useEffect(() => {
    return () => {
      mixerData.mixer.stopAllAction();
    };
  }, [mixerData]);

  const st = useRef({
    activeClip: 'Idle',
    dealUntil: -10,
    dealToggle: 0,
    headYaw: 0,
    eyeYaw: 0,
    nextBlinkAt: 1.8,
    blinkStart: -10,
  });

  useEffect(() => {
    if (dealTriggerKey === 'lobby') return;
    const nowSec = performance.now() * 0.001;
    st.current.dealUntil = nowSec + 1.85;
    st.current.dealToggle = (st.current.dealToggle + 1) % 2;
    const clipName = st.current.dealToggle === 0 ? 'Deal_1' : 'Deal_2';
    const nextAct = mixerData.actions[clipName];
    const prevAct = mixerData.actions[st.current.activeClip];
    if (nextAct && st.current.activeClip !== clipName) {
      nextAct.reset();
      nextAct.timeScale = 1.35;
      nextAct.play();
      prevAct?.crossFadeTo(nextAct, 0.22, false);
      st.current.activeClip = clipName;
    }
  }, [dealTriggerKey, mixerData]);

  useFrame(({ clock }, delta) => {
    const dt = Math.min(0.05, delta);
    const now = performance.now() * 0.001;
    const t = clock.getElapsedTime();

    if (now > st.current.dealUntil && st.current.activeClip !== 'Idle' && mixerData.actions.Idle) {
      const prevAct = mixerData.actions[st.current.activeClip];
      const idleAct = mixerData.actions.Idle;
      idleAct.reset().play();
      prevAct?.crossFadeTo(idleAct, 0.42, false);
      st.current.activeClip = 'Idle';
    }

    mixerData.mixer.update(dt);
    rig.root.updateMatrixWorld(true);

    let targetYaw = Math.sin(t * 0.36) * 0.06;
    if (actingSeatSlot !== null && SEAT_TRANSFORMS[actingSeatSlot]) {
      const seatPos = SEAT_TRANSFORMS[actingSeatSlot].holeCardsPos;
      targetYaw = THREE.MathUtils.clamp(
        Math.atan2(seatPos[0], seatPos[2] + 1.72) * 0.58,
        -0.52,
        0.52
      );
    }

    const smooth = 1 - Math.exp(-dt * 7.5);
    st.current.headYaw = THREE.MathUtils.lerp(st.current.headYaw, targetYaw, smooth);
    st.current.eyeYaw = THREE.MathUtils.lerp(
      st.current.eyeYaw,
      targetYaw * 0.5,
      1 - Math.exp(-dt * 16)
    );

    const b = rig.bones;
    applyAdditiveCharSpaceRot(rig.root, b['Bip01 Neck'], 0.02, st.current.headYaw * 0.38, 0);
    applyAdditiveCharSpaceRot(rig.root, b['Bip01 Head'], 0.04, st.current.headYaw * 0.62, 0);
    applyAdditiveCharSpaceRot(rig.root, b['Bip01 LEye'], 0.03, st.current.eyeYaw, 0);
    applyAdditiveCharSpaceRot(rig.root, b['Bip01 REye'], 0.03, st.current.eyeYaw, 0);

    // Natural ARKit Blinking
    if (rig.morphMeshes.length > 0) {
      if (now >= st.current.nextBlinkAt) {
        st.current.blinkStart = now;
        st.current.nextBlinkAt = now + 2.5 + Math.abs(Math.sin(t * 27.9)) * 3.0;
      }
      const bEl = now - st.current.blinkStart;
      const blinkVal = bEl >= 0 && bEl <= 0.145 ? Math.sin((bEl / 0.145) * Math.PI) : 0;
      setMorphTargetSmooth(rig.morphMeshes, 'AK_09_EyeBlinkLeft', blinkVal, 0.75);
      setMorphTargetSmooth(rig.morphMeshes, 'AK_10_EyeBlinkRight', blinkVal, 0.75);
    }
  });

  return (
    <group position={[0, 0, -1.72]}>
      <primitive object={rig.root} />
      <pointLight position={[0.15, 1.66, 0.58]} intensity={0.52} distance={1.85} color="#FFEAD2" />
    </group>
  );
}
