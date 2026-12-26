import { useFrame, useThree } from '@react-three/fiber';
import { useEffect, useRef } from 'react';
import * as THREE from 'three';
import { CameraFocusPreset, useGameStore } from '../store/gameStore';

/**
 * First-Person Seated VIP Camera Controller
 * - Seated adult human eye height (y = 1.46m, z = 1.78m) at South Master Seat.
 * - Frames hole cards, emerald table, all AI opponents, full standing Croupier, columns, staircase & chandelier.
 * - Smooth free head-turn via mouse drag, subtle cursor parallax, WASD/Arrow keys, and exact architectural gaze presets.
 */
export function FpvCameraRig() {
  const { camera, gl, size } = useThree();

  const cameraPreset = useGameStore((s) => s.cameraPreset);
  const setCameraPreset = useGameStore((s) => s.setCameraPreset);
  const isFocusedZoom = useGameStore((s) => s.isFocusedZoom);
  const isSetupModalOpen = useGameStore((s) => s.isSetupModalOpen);

  // Manual head-turn angles (radians): yaw = 0 faces straight North (-Z), pitch = -0.22 frames full dealer + foreground cards
  const dragYaw = useRef(0);
  const dragPitch = useRef(-0.22);
  const pointerParallax = useRef({ x: 0, y: 0 });
  const isDragging = useRef(false);
  const lastMouse = useRef({ x: 0, y: 0 });
  const keysPressed = useRef<Set<string>>(new Set());

  const currentYaw = useRef(0);
  const currentPitch = useRef(-0.22);
  const currentPos = useRef(new THREE.Vector3(0, 1.46, 1.78));
  const wheelFovOffset = useRef(0);

  // Apply exact architectural preset angles whenever user clicks a quick-gaze button
  useEffect(() => {
    const presets: Record<CameraFocusPreset, { yaw: number; pitch: number }> = {
      default: { yaw: 0, pitch: -0.22 },
      board: { yaw: 0, pitch: -0.32 },
      peek: { yaw: 0, pitch: -0.44 },
      // West roaring fireplace & Chesterfield sofas at (-14.8, y=1.6, -6.2) from (0, 1.46, 1.78) -> atan2(14.8, 7.98) = +1.076 rad
      left: { yaw: 1.07, pitch: -0.02 },
      // East backlit amber cocktail bar at (+14.8, y=2.0, -6.2) -> -1.07 rad
      right: { yaw: -1.07, pitch: 0.02 },
      // Soaring 16.8m Carved Coffered Dome & Empire Crystal Chandeliers overhead
      chandelier: { yaw: 0, pitch: 0.62 },
    };
    const p = presets[cameraPreset];
    if (p) {
      dragYaw.current = p.yaw;
      dragPitch.current = p.pitch;
    }
  }, [cameraPreset]);

  useEffect(() => {
    const dom = gl.domElement;

    const onPointerDown = (e: PointerEvent) => {
      if (e.button === 0 || e.button === 2) {
        isDragging.current = true;
        lastMouse.current = { x: e.clientX, y: e.clientY };
      }
    };

    const onPointerMove = (e: PointerEvent) => {
      pointerParallax.current = {
        x: (e.clientX / window.innerWidth) * 2 - 1,
        y: (e.clientY / window.innerHeight) * 2 - 1,
      };

      if (isDragging.current) {
        const dx = e.clientX - lastMouse.current.x;
        const dy = e.clientY - lastMouse.current.y;
        lastMouse.current = { x: e.clientX, y: e.clientY };

        if (Math.abs(dx) > 1 || Math.abs(dy) > 1) {
          dragYaw.current = THREE.MathUtils.clamp(
            dragYaw.current - dx * 0.0045,
            -2.15,
            2.15
          );
          dragPitch.current = THREE.MathUtils.clamp(
            dragPitch.current - dy * 0.0038,
            -0.8,
            0.88
          );
        }
      }
    };

    const onPointerUp = () => {
      isDragging.current = false;
    };

    const onContextMenu = (e: MouseEvent) => {
      e.preventDefault();
    };

    const onKeyDown = (e: KeyboardEvent) => {
      if (
        document.activeElement &&
        ['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName)
      ) {
        return;
      }
      keysPressed.current.add(e.code);

      if (e.code === 'Space' || e.code === 'KeyE') {
        useGameStore.getState().setPeekingCards(true);
      } else if (e.code === 'KeyF') {
        useGameStore.getState().toggleFocusedZoom();
      } else if (e.code === 'KeyR') {
        setCameraPreset('default');
        dragYaw.current = 0;
        dragPitch.current = -0.22;
        wheelFovOffset.current = 0;
        useGameStore.getState().toggleFocusedZoom(false);
      }
    };

    const onWheel = (e: WheelEvent) => {
      if (useGameStore.getState().isSetupModalOpen) return;
      wheelFovOffset.current = THREE.MathUtils.clamp(
        wheelFovOffset.current + e.deltaY * 0.022,
        -26,
        8
      );
    };

    const onKeyUp = (e: KeyboardEvent) => {
      keysPressed.current.delete(e.code);
      if (e.code === 'Space' || e.code === 'KeyE') {
        useGameStore.getState().setPeekingCards(false);
      }
    };

    dom.addEventListener('pointerdown', onPointerDown);
    dom.addEventListener('wheel', onWheel, { passive: true });
    window.addEventListener('pointermove', onPointerMove);
    window.addEventListener('pointerup', onPointerUp);
    dom.addEventListener('contextmenu', onContextMenu);
    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('keyup', onKeyUp);

    return () => {
      dom.removeEventListener('pointerdown', onPointerDown);
      dom.removeEventListener('wheel', onWheel);
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerup', onPointerUp);
      dom.removeEventListener('contextmenu', onContextMenu);
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('keyup', onKeyUp);
    };
  }, [gl, setCameraPreset]);

  useFrame(({ clock }, delta) => {
    const t = clock.getElapsedTime();

    const turnSpeed = 1.45 * delta;
    if (keysPressed.current.has('ArrowLeft') || keysPressed.current.has('KeyA')) {
      dragYaw.current = THREE.MathUtils.clamp(dragYaw.current + turnSpeed, -2.15, 2.15);
    }
    if (keysPressed.current.has('ArrowRight') || keysPressed.current.has('KeyD')) {
      dragYaw.current = THREE.MathUtils.clamp(dragYaw.current - turnSpeed, -2.15, 2.15);
    }
    if (keysPressed.current.has('ArrowUp') || keysPressed.current.has('KeyW')) {
      dragPitch.current = THREE.MathUtils.clamp(dragPitch.current + turnSpeed * 0.85, -0.8, 0.88);
    }
    if (keysPressed.current.has('ArrowDown') || keysPressed.current.has('KeyS')) {
      dragPitch.current = THREE.MathUtils.clamp(dragPitch.current - turnSpeed * 0.85, -0.8, 0.88);
    }

    // Never override dragPitch when peeking is locked, so player can freely look up at chandelier or around hall!
    let desiredYaw = dragYaw.current - pointerParallax.current.x * 0.055;
    let desiredPitch = dragPitch.current - pointerParallax.current.y * 0.038;

    if (isSetupModalOpen) {
      desiredYaw = Math.sin(t * 0.22) * 0.34;
      desiredPitch = -0.14 + Math.cos(t * 0.17) * 0.06;
    } else if (isFocusedZoom) {
      // Allow freely looking at any opponent's face or board cards while leaning in & zooming!
      desiredYaw = dragYaw.current - pointerParallax.current.x * 0.03;
      desiredPitch = dragPitch.current - pointerParallax.current.y * 0.025;
    }

    // Subtle seated human breathing motion
    const breathY = Math.sin(t * 1.45) * 0.0025;
    const breathPitch = Math.sin(t * 1.45) * 0.0014;

    // Aspect-adaptive framing: on narrow split-pane / portrait viewports (aspect < 1.45),
    // gently step back slightly and widen vertical FOV so the Dealer + front-row AI opponents stay inside frame!
    const aspect = size.height > 0 ? size.width / size.height : 1.6;
    const narrowFactor = THREE.MathUtils.clamp((1.48 - aspect) / 0.72, 0, 1);
    const zBackOffset = narrowFactor * 0.28;

    const targetEyePos = isSetupModalOpen
      ? new THREE.Vector3(0, 1.68 + breathY, 2.65 + zBackOffset)
      : isFocusedZoom
        ? new THREE.Vector3(0, 1.26 + breathY, 1.22 + zBackOffset * 0.4)
        : new THREE.Vector3(0, 1.47 + breathY, 1.82 + zBackOffset);

    const smooth = Math.min(1, delta * 7.5);
    currentPos.current.lerp(targetEyePos, smooth);
    currentYaw.current = THREE.MathUtils.lerp(currentYaw.current, desiredYaw, smooth);
    currentPitch.current = THREE.MathUtils.lerp(
      currentPitch.current,
      desiredPitch + breathPitch,
      smooth
    );

    camera.position.copy(currentPos.current);
    camera.rotation.order = 'YXZ';
    camera.rotation.y = currentYaw.current;
    camera.rotation.x = currentPitch.current;
    camera.rotation.z = 0;

    if (camera instanceof THREE.PerspectiveCamera) {
      const baseFov = isFocusedZoom ? 35 + narrowFactor * 10 : 58 + narrowFactor * 16;
      const targetFov = THREE.MathUtils.clamp(baseFov + wheelFovOffset.current, 24, 78);
      if (Math.abs(camera.fov - targetFov) > 0.05) {
        camera.fov = THREE.MathUtils.lerp(camera.fov, targetFov, smooth);
        camera.updateProjectionMatrix();
      }
    }
  });

  return null;
}
