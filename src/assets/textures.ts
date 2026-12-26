import * as THREE from 'three';
import { Card, Suit } from '../poker/types';

const textureCache = new Map<string, THREE.CanvasTexture>();

function makeCanvas(w: number, h: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext('2d')!;
  return [canvas, ctx];
}

function finalizeTexture(
  canvas: HTMLCanvasElement,
  options?: {
    repeat?: [number, number];
    srgb?: boolean;
    anisotropy?: number;
  }
): THREE.CanvasTexture {
  const tex = new THREE.CanvasTexture(canvas);
  if (options?.srgb !== false) {
    tex.colorSpace = THREE.SRGBColorSpace;
  }
  tex.anisotropy = options?.anisotropy ?? 8;
  if (options?.repeat) {
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(options.repeat[0], options.repeat[1]);
  }
  tex.needsUpdate = true;
  return tex;
}

// Deterministic pseudo-random for consistent procedural veining
function seededRand(seed: number) {
  let s = seed % 2147483647;
  if (s <= 0) s += 2147483646;
  return () => {
    s = (s * 16807) % 2147483647;
    return (s - 1) / 2147483646;
  };
}

/**
 * 1. Nero Portoro Black & Gold Polished Marble Floor Texture + Bump
 */
export function getBlackGoldMarbleTextures(): {
  map: THREE.CanvasTexture;
  bumpMap: THREE.CanvasTexture;
  roughnessMap: THREE.CanvasTexture;
} {
  if (textureCache.has('marble_map')) {
    return {
      map: textureCache.get('marble_map')!,
      bumpMap: textureCache.get('marble_bump')!,
      roughnessMap: textureCache.get('marble_rough')!,
    };
  }

  const size = 1024;
  const [canvas, ctx] = makeCanvas(size, size);
  const [bCanvas, bCtx] = makeCanvas(size, size);
  const [rCanvas, rCtx] = makeCanvas(size, size);
  const rng = seededRand(1089);

  // Obsidian base
  const grad = ctx.createLinearGradient(0, 0, size, size);
  grad.addColorStop(0, '#090A0E');
  grad.addColorStop(0.5, '#101218');
  grad.addColorStop(1, '#08090C');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, size, size);

  bCtx.fillStyle = '#808080';
  bCtx.fillRect(0, 0, size, size);

  rCtx.fillStyle = '#1E1E1E'; // Smooth polished stone (low roughness ~0.12)
  rCtx.fillRect(0, 0, size, size);

  // Subtle smoky mineral clouds
  for (let i = 0; i < 45; i++) {
    const x = rng() * size;
    const y = rng() * size;
    const rad = 80 + rng() * 220;
    const g = ctx.createRadialGradient(x, y, 5, x, y, rad);
    g.addColorStop(0, 'rgba(34, 37, 46, 0.16)');
    g.addColorStop(1, 'rgba(10, 11, 15, 0)');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, size, size);
  }

  // Organic Portoro golden & quartz veins
  const drawVein = (
    color: string,
    width: number,
    alpha: number,
    roughColor: string,
    seedOffset: number
  ) => {
    const localRng = seededRand(seedOffset);
    let x = localRng() * size * 0.3;
    let y = localRng() * size;
    let angle = -0.35 + localRng() * 0.7;

    ctx.save();
    ctx.strokeStyle = color;
    ctx.globalAlpha = alpha;
    ctx.lineCap = 'round';

    rCtx.save();
    rCtx.strokeStyle = roughColor;
    rCtx.globalAlpha = alpha;

    ctx.beginPath();
    rCtx.beginPath();
    ctx.moveTo(x, y);
    rCtx.moveTo(x, y);

    for (let step = 0; step < 90; step++) {
      angle += (localRng() - 0.5) * 0.42;
      const len = 14 + localRng() * 18;
      x += Math.cos(angle) * len;
      y += Math.sin(angle) * len;
      ctx.lineWidth = Math.max(0.6, width * (0.4 + localRng() * 0.9));
      rCtx.lineWidth = ctx.lineWidth;
      ctx.lineTo(x, y);
      rCtx.lineTo(x, y);

      // Occasional fine branch
      if (localRng() > 0.86) {
        let bx = x;
        let by = y;
        let bAngle = angle + (localRng() > 0.5 ? 0.5 : -0.5);
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(bx, by);
        for (let k = 0; k < 14; k++) {
          bAngle += (localRng() - 0.5) * 0.3;
          bx += Math.cos(bAngle) * 10;
          by += Math.sin(bAngle) * 10;
          ctx.lineWidth = width * 0.35;
          ctx.lineTo(bx, by);
        }
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(x, y);
      }
    }
    ctx.stroke();
    rCtx.stroke();
    ctx.restore();
    rCtx.restore();
  };

  for (let i = 0; i < 16; i++) {
    drawVein('#CFA038', 3.2, 0.45, '#4A4A4A', 300 + i * 17);
    drawVein('#F3D999', 1.3, 0.32, '#353535', 700 + i * 23);
    drawVein('#5C6270', 2.0, 0.22, '#2A2A2A', 1100 + i * 31);
  }

  // Brass inlay tile grid (2x2 large slabs per repeat)
  ctx.strokeStyle = 'rgba(212, 168, 67, 0.38)';
  ctx.lineWidth = 2;
  bCtx.strokeStyle = '#383838';
  bCtx.lineWidth = 3;
  for (const pos of [0, size / 2]) {
    ctx.beginPath();
    ctx.moveTo(pos, 0);
    ctx.lineTo(pos, size);
    ctx.moveTo(0, pos);
    ctx.lineTo(size, pos);
    ctx.stroke();

    bCtx.beginPath();
    bCtx.moveTo(pos, 0);
    bCtx.lineTo(pos, size);
    bCtx.moveTo(0, pos);
    bCtx.lineTo(size, pos);
    bCtx.stroke();
  }

  const map = finalizeTexture(canvas, { repeat: [9, 11] });
  const bumpMap = finalizeTexture(bCanvas, { repeat: [9, 11], srgb: false });
  const roughnessMap = finalizeTexture(rCanvas, { repeat: [9, 11], srgb: false });

  textureCache.set('marble_map', map);
  textureCache.set('marble_bump', bumpMap);
  textureCache.set('marble_rough', roughnessMap);
  return { map, bumpMap, roughnessMap };
}

/**
 * 2. Warm Cream & Gold Calacatta Marble for Grand Columns & Staircases
 */
export function getCreamMarbleTexture(): THREE.CanvasTexture {
  if (textureCache.has('cream_marble')) return textureCache.get('cream_marble')!;
  const [canvas, ctx] = makeCanvas(512, 512);
  const rng = seededRand(4242);

  const g = ctx.createLinearGradient(0, 0, 512, 512);
  g.addColorStop(0, '#EAE2D3');
  g.addColorStop(0.5, '#DFD4C0');
  g.addColorStop(1, '#CFC1A9');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 512, 512);

  for (let i = 0; i < 20; i++) {
    ctx.beginPath();
    let x = rng() * 512;
    let y = 0;
    ctx.moveTo(x, y);
    for (let s = 0; s < 32; s++) {
      x += (rng() - 0.48) * 26;
      y += 18;
      ctx.lineTo(x, y);
    }
    ctx.strokeStyle = i % 3 === 0 ? 'rgba(184, 146, 74, 0.28)' : 'rgba(120, 110, 98, 0.22)';
    ctx.lineWidth = 1 + rng() * 2.8;
    ctx.stroke();
  }

  const tex = finalizeTexture(canvas, { repeat: [2, 4] });
  textureCache.set('cream_marble', tex);
  return tex;
}

/**
 * 3. Hand-knotted Royal Monte Carlo Persian Carpet Texture + Wool Bump
 */
export function getPersianRugTextures(): {
  map: THREE.CanvasTexture;
  bumpMap: THREE.CanvasTexture;
} {
  if (textureCache.has('rug_map')) {
    return {
      map: textureCache.get('rug_map')!,
      bumpMap: textureCache.get('rug_bump')!,
    };
  }

  const w = 1024;
  const h = 1024;
  const [canvas, ctx] = makeCanvas(w, h);
  const [bCanvas, bCtx] = makeCanvas(512, 512);

  // Rich crimson-burgundy wool base
  const bg = ctx.createRadialGradient(w / 2, h / 2, 60, w / 2, h / 2, w * 0.7);
  bg.addColorStop(0, '#5E141E');
  bg.addColorStop(0.6, '#460E16');
  bg.addColorStop(1, '#2B080E');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, w, h);

  // Ornate concentric borders (Navy, Antique Gold, Crimson)
  const drawBorderRect = (pad: number, stroke: string, lw: number) => {
    ctx.strokeStyle = stroke;
    ctx.lineWidth = lw;
    ctx.strokeRect(pad, pad, w - pad * 2, h - pad * 2);
  };

  drawBorderRect(24, '#C89E46', 8);
  drawBorderRect(44, '#131D33', 24);
  drawBorderRect(66, '#E2BE6B', 4);
  drawBorderRect(96, '#7A1E29', 36);
  drawBorderRect(122, '#C89E46', 5);

  // Geometric floral motifs along outer border
  ctx.fillStyle = '#E3BC63';
  for (let i = 60; i <= w - 60; i += 40) {
    for (const pos of [
      [i, 44],
      [i, h - 44],
      [44, i],
      [w - 44, i],
    ]) {
      ctx.save();
      ctx.translate(pos[0], pos[1]);
      ctx.rotate(Math.PI / 4);
      ctx.fillRect(-6, -6, 12, 12);
      ctx.restore();
    }
  }

  // Central Royal Medallion
  ctx.save();
  ctx.translate(w / 2, h / 2);
  for (let petals = 0; petals < 16; petals++) {
    ctx.save();
    ctx.rotate((petals * Math.PI * 2) / 16);
    ctx.fillStyle = petals % 2 === 0 ? '#15223B' : '#852432';
    ctx.strokeStyle = '#DFB65B';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.quadraticCurveTo(55, -160, 0, -290);
    ctx.quadraticCurveTo(-55, -160, 0, 0);
    ctx.fill();
    ctx.stroke();
    ctx.restore();
  }

  // Inner rosette
  ctx.beginPath();
  ctx.arc(0, 0, 125, 0, Math.PI * 2);
  ctx.fillStyle = '#131E35';
  ctx.fill();
  ctx.lineWidth = 6;
  ctx.strokeStyle = '#E4BE66';
  ctx.stroke();

  ctx.beginPath();
  ctx.arc(0, 0, 72, 0, Math.PI * 2);
  ctx.fillStyle = '#6B1723';
  ctx.fill();
  ctx.stroke();
  ctx.restore();

  // Corner spandrels
  for (const [cx, cy] of [
    [130, 130],
    [w - 130, 130],
    [130, h - 130],
    [w - 130, h - 130],
  ]) {
    ctx.beginPath();
    ctx.arc(cx, cy, 78, 0, Math.PI * 2);
    ctx.strokeStyle = 'rgba(226, 190, 107, 0.55)';
    ctx.lineWidth = 4;
    ctx.stroke();
  }

  // Fine woven wool noise overlay
  const rng = seededRand(8812);
  for (let i = 0; i < 18000; i++) {
    const x = rng() * w;
    const y = rng() * h;
    ctx.fillStyle = rng() > 0.5 ? 'rgba(255,240,210,0.045)' : 'rgba(0,0,0,0.06)';
    ctx.fillRect(x, y, 2, 2);
  }

  // Woven bump map
  bCtx.fillStyle = '#808080';
  bCtx.fillRect(0, 0, 512, 512);
  for (let y = 0; y < 512; y += 3) {
    bCtx.fillStyle = y % 6 === 0 ? '#9E9E9E' : '#666666';
    bCtx.fillRect(0, y, 512, 1.5);
  }
  for (let x = 0; x < 512; x += 3) {
    bCtx.fillStyle = x % 6 === 0 ? 'rgba(210,210,210,0.35)' : 'rgba(60,60,60,0.35)';
    bCtx.fillRect(x, 0, 1.5, 512);
  }

  const map = finalizeTexture(canvas);
  const bumpMap = finalizeTexture(bCanvas, { repeat: [18, 14], srgb: false });
  textureCache.set('rug_map', map);
  textureCache.set('rug_bump', bumpMap);
  return { map, bumpMap };
}

/**
 * 4. Burr Walnut Wood Grain Texture + Bump
 */
export function getWalnutWoodTextures(): {
  map: THREE.CanvasTexture;
  bumpMap: THREE.CanvasTexture;
} {
  if (textureCache.has('walnut_map')) {
    return {
      map: textureCache.get('walnut_map')!,
      bumpMap: textureCache.get('walnut_bump')!,
    };
  }
  const [canvas, ctx] = makeCanvas(512, 512);
  const [bCanvas, bCtx] = makeCanvas(512, 512);
  const rng = seededRand(5150);

  const g = ctx.createLinearGradient(0, 0, 512, 0);
  g.addColorStop(0, '#361F13');
  g.addColorStop(0.35, '#4A2B1A');
  g.addColorStop(0.7, '#2F1B10');
  g.addColorStop(1, '#3D2315');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 512, 512);

  bCtx.fillStyle = '#808080';
  bCtx.fillRect(0, 0, 512, 512);

  for (let i = 0; i < 180; i++) {
    const yBase = (i / 180) * 512;
    ctx.beginPath();
    bCtx.beginPath();
    ctx.moveTo(0, yBase);
    bCtx.moveTo(0, yBase);
    for (let x = 0; x <= 512; x += 16) {
      const wave = Math.sin(x * 0.018 + i * 0.35) * 6 + (rng() - 0.5) * 2.2;
      ctx.lineTo(x, yBase + wave);
      bCtx.lineTo(x, yBase + wave);
    }
    ctx.strokeStyle = i % 2 === 0 ? 'rgba(22, 11, 5, 0.38)' : 'rgba(96, 58, 34, 0.22)';
    ctx.lineWidth = 1.2 + rng() * 1.6;
    ctx.stroke();

    bCtx.strokeStyle = i % 2 === 0 ? '#6A6A6A' : '#949494';
    bCtx.lineWidth = 1.2;
    bCtx.stroke();
  }

  const map = finalizeTexture(canvas, { repeat: [2, 2] });
  const bumpMap = finalizeTexture(bCanvas, { repeat: [2, 2], srgb: false });
  textureCache.set('walnut_map', map);
  textureCache.set('walnut_bump', bumpMap);
  return { map, bumpMap };
}

/**
 * 5. Black Calfskin Leather Bump Texture
 */
export function getLeatherBumpTexture(): THREE.CanvasTexture {
  if (textureCache.has('leather_bump')) return textureCache.get('leather_bump')!;
  const [canvas, ctx] = makeCanvas(256, 256);
  const rng = seededRand(9191);
  ctx.fillStyle = '#808080';
  ctx.fillRect(0, 0, 256, 256);

  for (let i = 0; i < 2200; i++) {
    const x = rng() * 256;
    const y = rng() * 256;
    const r = 1.5 + rng() * 2.5;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fillStyle = rng() > 0.4 ? 'rgba(168,168,168,0.45)' : 'rgba(90,90,90,0.45)';
    ctx.fill();
  }

  const tex = finalizeTexture(canvas, { repeat: [10, 10], srgb: false });
  textureCache.set('leather_bump', tex);
  return tex;
}

/**
 * 6. Deep Emerald Suede Poker Table Felt with Gold Betting Line & Monte Carlo Crest
 */
export function getEmeraldFeltTextures(): {
  map: THREE.CanvasTexture;
  bumpMap: THREE.CanvasTexture;
} {
  if (textureCache.has('felt_map')) {
    return {
      map: textureCache.get('felt_map')!,
      bumpMap: textureCache.get('felt_bump')!,
    };
  }

  const w = 2048;
  const h = 1365;
  const [canvas, ctx] = makeCanvas(w, h);
  const [bCanvas, bCtx] = makeCanvas(512, 512);

  // Rich emerald suede radial lighting sheen
  const g = ctx.createRadialGradient(w / 2, h / 2, 60, w / 2, h / 2, w * 0.55);
  g.addColorStop(0, '#136044');
  g.addColorStop(0.52, '#0C4832');
  g.addColorStop(1, '#06291C');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, w, h);

  // Microscopic suede nap texture
  const rng = seededRand(777);
  for (let i = 0; i < 42000; i++) {
    const x = rng() * w;
    const y = rng() * h;
    ctx.fillStyle = rng() > 0.5 ? 'rgba(255,255,255,0.025)' : 'rgba(0,0,0,0.04)';
    ctx.fillRect(x, y, 2, 2);
  }

  // Gold foil oval betting track line
  ctx.save();
  ctx.translate(w / 2, h / 2);
  ctx.strokeStyle = 'rgba(229, 189, 96, 0.72)';
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.ellipse(0, 0, w * 0.33, h * 0.32, 0, 0, Math.PI * 2);
  ctx.stroke();

  // Secondary delicate inner pinstripe
  ctx.strokeStyle = 'rgba(229, 189, 96, 0.34)';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.ellipse(0, 0, w * 0.318, h * 0.306, 0, 0, Math.PI * 2);
  ctx.stroke();

  // 5 subtle gold community card placement frames in table center
  const boxW = 92;
  const boxH = 132;
  const gap = 18;
  const totalW = 5 * boxW + 4 * gap;
  ctx.strokeStyle = 'rgba(229, 189, 96, 0.42)';
  ctx.lineWidth = 2.5;
  for (let i = 0; i < 5; i++) {
    const bx = -totalW / 2 + i * (boxW + gap);
    const by = -boxH / 2 + 10;
    ctx.strokeRect(bx, by, boxW, boxH);
  }

  // Royal Emblem & Typography above community cards
  ctx.fillStyle = 'rgba(236, 200, 112, 0.72)';
  ctx.font = '600 30px Didot, Georgia, serif';
  ctx.textAlign = 'center';
  ctx.fillText('✦  MONTE CARLO ROYAL SALON  ✦', 0, -118);

  ctx.fillStyle = 'rgba(236, 200, 112, 0.48)';
  ctx.font = '500 18px Georgia, serif';
  ctx.fillText('NO-LIMIT TEXAS HOLD’EM  •  WSOP INTERNATIONAL RULES', 0, 122);
  ctx.restore();

  // Suede fiber bump
  bCtx.fillStyle = '#808080';
  bCtx.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 25000; i++) {
    bCtx.fillStyle = rng() > 0.5 ? '#969696' : '#6B6B6B';
    bCtx.fillRect(rng() * 512, rng() * 512, 1.5, 1.5);
  }

  const map = finalizeTexture(canvas, { anisotropy: 16 });
  const bumpMap = finalizeTexture(bCanvas, { repeat: [14, 10], srgb: false });
  textureCache.set('felt_map', map);
  textureCache.set('felt_bump', bumpMap);
  return { map, bumpMap };
}

/**
 * Draw crisp vector suit icon on 2D canvas
 */
function drawSuitShape(
  ctx: CanvasRenderingContext2D,
  suit: Suit,
  cx: number,
  cy: number,
  size: number
) {
  ctx.save();
  ctx.translate(cx, cy);
  const s = size;
  ctx.fillStyle = suit === 'hearts' || suit === 'diamonds' ? '#B81D28' : '#15171C';

  if (suit === 'diamonds') {
    ctx.beginPath();
    ctx.moveTo(0, -s);
    ctx.quadraticCurveTo(s * 0.25, -s * 0.25, s * 0.78, 0);
    ctx.quadraticCurveTo(s * 0.25, s * 0.25, 0, s);
    ctx.quadraticCurveTo(-s * 0.25, s * 0.25, -s * 0.78, 0);
    ctx.quadraticCurveTo(-s * 0.25, -s * 0.25, 0, -s);
    ctx.closePath();
    ctx.fill();
  } else if (suit === 'hearts') {
    ctx.beginPath();
    ctx.moveTo(0, s * 0.88);
    ctx.bezierCurveTo(-s * 1.05, s * 0.15, -s * 0.95, -s * 0.85, -s * 0.42, -s * 0.85);
    ctx.bezierCurveTo(-s * 0.12, -s * 0.85, 0, -s * 0.52, 0, -s * 0.42);
    ctx.bezierCurveTo(0, -s * 0.52, s * 0.12, -s * 0.85, s * 0.42, -s * 0.85);
    ctx.bezierCurveTo(s * 0.95, -s * 0.85, s * 1.05, s * 0.15, 0, s * 0.88);
    ctx.closePath();
    ctx.fill();
  } else if (suit === 'spades') {
    ctx.beginPath();
    ctx.moveTo(0, -s * 0.95);
    ctx.bezierCurveTo(s * 0.98, -s * 0.08, s * 0.9, s * 0.65, s * 0.38, s * 0.62);
    ctx.bezierCurveTo(s * 0.18, s * 0.6, s * 0.07, s * 0.46, 0, s * 0.32);
    ctx.bezierCurveTo(-s * 0.07, s * 0.46, -s * 0.18, s * 0.6, -s * 0.38, s * 0.62);
    ctx.bezierCurveTo(-s * 0.9, s * 0.65, -s * 0.98, -s * 0.08, 0, -s * 0.95);
    ctx.closePath();
    ctx.fill();
    // Stem
    ctx.beginPath();
    ctx.moveTo(0, s * 0.25);
    ctx.quadraticCurveTo(s * 0.08, s * 0.75, s * 0.3, s * 0.95);
    ctx.lineTo(-s * 0.3, s * 0.95);
    ctx.quadraticCurveTo(-s * 0.08, s * 0.75, 0, s * 0.25);
    ctx.fill();
  } else {
    // clubs
    const r = s * 0.36;
    for (const [ox, oy] of [
      [0, -s * 0.44],
      [-s * 0.42, s * 0.14],
      [s * 0.42, s * 0.14],
    ]) {
      ctx.beginPath();
      ctx.arc(ox, oy, r, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.beginPath();
    ctx.arc(0, -s * 0.02, r * 0.55, 0, Math.PI * 2);
    ctx.fill();
    ctx.beginPath();
    ctx.moveTo(0, s * 0.12);
    ctx.quadraticCurveTo(s * 0.08, s * 0.75, s * 0.32, s * 0.95);
    ctx.lineTo(-s * 0.32, s * 0.95);
    ctx.quadraticCurveTo(-s * 0.08, s * 0.75, 0, s * 0.12);
    ctx.fill();
  }
  ctx.restore();
}

/**
 * 7. High-Resolution Playing Card Face Texture (512 x 736)
 */
export function getCardFaceTexture(card: Card): THREE.CanvasTexture {
  const key = `card_face_${card.id}`;
  if (textureCache.has(key)) return textureCache.get(key)!;

  const w = 512;
  const h = 736;
  const [canvas, ctx] = makeCanvas(w, h);

  // Warm casino linen ivory cardstock
  const bg = ctx.createLinearGradient(0, 0, w, h);
  bg.addColorStop(0, '#FDFBF5');
  bg.addColorStop(0.5, '#FAF6EC');
  bg.addColorStop(1, '#F3ECDC');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, w, h);

  // Delicate outer gold hairline border
  ctx.strokeStyle = 'rgba(196, 158, 78, 0.45)';
  ctx.lineWidth = 3;
  ctx.strokeRect(18, 18, w - 36, h - 36);

  const isRed = card.suit === 'hearts' || card.suit === 'diamonds';
  const mainColor = isRed ? '#B81D28' : '#15171C';

  // Draw top-left & bottom-right corner indices
  const drawCornerIndex = () => {
    ctx.fillStyle = mainColor;
    ctx.font =
      card.rank === 10
        ? 'bold 64px "Didot", "Georgia", serif'
        : 'bold 72px "Didot", "Georgia", serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(card.rankLabel, 64, 72);
    drawSuitShape(ctx, card.suit, 64, 138, 26);
  };

  drawCornerIndex();
  ctx.save();
  ctx.translate(w, h);
  ctx.rotate(Math.PI);
  drawCornerIndex();
  ctx.restore();

  // Center pip / court artwork area
  const leftX = 166;
  const midX = w / 2;
  const rightX = w - 166;
  const topY = 175;
  const midTopY = 278;
  const midY = h / 2;
  const midBotY = h - 278;
  const botY = h - 175;

  const pipLayouts: Record<number, [number, number, boolean][]> = {
    2: [
      [midX, topY, false],
      [midX, botY, true],
    ],
    3: [
      [midX, topY, false],
      [midX, midY, false],
      [midX, botY, true],
    ],
    4: [
      [leftX, topY, false],
      [rightX, topY, false],
      [leftX, botY, true],
      [rightX, botY, true],
    ],
    5: [
      [leftX, topY, false],
      [rightX, topY, false],
      [midX, midY, false],
      [leftX, botY, true],
      [rightX, botY, true],
    ],
    6: [
      [leftX, topY, false],
      [rightX, topY, false],
      [leftX, midY, false],
      [rightX, midY, false],
      [leftX, botY, true],
      [rightX, botY, true],
    ],
    7: [
      [leftX, topY, false],
      [rightX, topY, false],
      [midX, (topY + midY) / 2, false],
      [leftX, midY, false],
      [rightX, midY, false],
      [leftX, botY, true],
      [rightX, botY, true],
    ],
    8: [
      [leftX, topY, false],
      [rightX, topY, false],
      [midX, (topY + midY) / 2, false],
      [leftX, midY, false],
      [rightX, midY, false],
      [midX, (botY + midY) / 2, true],
      [leftX, botY, true],
      [rightX, botY, true],
    ],
    9: [
      [leftX, topY, false],
      [rightX, topY, false],
      [leftX, midTopY, false],
      [rightX, midTopY, false],
      [midX, midY, false],
      [leftX, midBotY, true],
      [rightX, midBotY, true],
      [leftX, botY, true],
      [rightX, botY, true],
    ],
    10: [
      [leftX, topY, false],
      [rightX, topY, false],
      [midX, 224, false],
      [leftX, midTopY, false],
      [rightX, midTopY, false],
      [leftX, midBotY, true],
      [rightX, midBotY, true],
      [midX, h - 224, true],
      [leftX, botY, true],
      [rightX, botY, true],
    ],
  };

  if (card.rank >= 2 && card.rank <= 10) {
    for (const [px, py, flip] of pipLayouts[card.rank]) {
      ctx.save();
      ctx.translate(px, py);
      if (flip) ctx.rotate(Math.PI);
      drawSuitShape(ctx, card.suit, 0, 0, 42);
      ctx.restore();
    }
  } else if (card.rank === 14) {
    // Ornate Gilded Ace Centerpiece
    ctx.save();
    ctx.translate(midX, midY);
    ctx.beginPath();
    ctx.arc(0, 0, 128, 0, Math.PI * 2);
    ctx.strokeStyle = '#CFA032';
    ctx.lineWidth = 4;
    ctx.stroke();

    ctx.beginPath();
    ctx.arc(0, 0, 114, 0, Math.PI * 2);
    ctx.strokeStyle = 'rgba(207, 160, 50, 0.45)';
    ctx.lineWidth = 2;
    ctx.stroke();
    ctx.restore();

    drawSuitShape(ctx, card.suit, midX, midY, 96);
  } else {
    // Royal Court Cards (J, Q, K) ornate heraldic medallion frame
    ctx.save();
    ctx.strokeStyle = '#C99B3B';
    ctx.lineWidth = 5;
    ctx.strokeRect(116, 130, w - 232, h - 260);
    ctx.fillStyle = isRed ? 'rgba(184, 29, 40, 0.06)' : 'rgba(21, 23, 28, 0.06)';
    ctx.fillRect(122, 136, w - 244, h - 272);

    // Royal Crown motif
    const drawCrown = (cy: number, flip: boolean) => {
      ctx.save();
      ctx.translate(midX, cy);
      if (flip) ctx.rotate(Math.PI);
      ctx.fillStyle = '#CFA032';
      ctx.strokeStyle = mainColor;
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(-58, 26);
      ctx.lineTo(-70, -28);
      ctx.lineTo(-28, 2);
      ctx.lineTo(0, -42);
      ctx.lineTo(28, 2);
      ctx.lineTo(70, -28);
      ctx.lineTo(58, 26);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.restore();
    };

    drawCrown(215, false);
    drawCrown(h - 215, true);

    // Central Royal Monogram & Dual Suit Pips
    ctx.beginPath();
    ctx.arc(midX, midY, 95, 0, Math.PI * 2);
    ctx.fillStyle = '#FAF5E8';
    ctx.fill();
    ctx.lineWidth = 5;
    ctx.strokeStyle = '#C99B3B';
    ctx.stroke();

    ctx.fillStyle = mainColor;
    ctx.font = 'bold 116px "Didot", "Georgia", serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(card.rankLabel, midX, midY + 4);

    drawSuitShape(ctx, card.suit, 154, 174, 26);
    drawSuitShape(ctx, card.suit, w - 154, h - 174, 26);
    ctx.restore();
  }

  const tex = finalizeTexture(canvas, { anisotropy: 16 });
  textureCache.set(key, tex);
  return tex;
}

/**
 * 8. Royal Monte Carlo Black-Gold Guilloché Playing Card Back Texture
 */
export function getCardBackTexture(): THREE.CanvasTexture {
  if (textureCache.has('card_back')) return textureCache.get('card_back')!;

  const w = 512;
  const h = 736;
  const [canvas, ctx] = makeCanvas(w, h);

  // Outer ivory border
  ctx.fillStyle = '#F7F1E3';
  ctx.fillRect(0, 0, w, h);

  // Obsidian-burgundy royal core
  const g = ctx.createRadialGradient(w / 2, h / 2, 30, w / 2, h / 2, h * 0.55);
  g.addColorStop(0, '#1C1418');
  g.addColorStop(0.6, '#11131A');
  g.addColorStop(1, '#08090D');
  ctx.fillStyle = g;
  ctx.fillRect(24, 24, w - 48, h - 48);

  // Gold filigree double border
  ctx.strokeStyle = '#DCAC46';
  ctx.lineWidth = 5;
  ctx.strokeRect(34, 34, w - 68, h - 68);
  ctx.strokeStyle = 'rgba(220, 172, 70, 0.55)';
  ctx.lineWidth = 2;
  ctx.strokeRect(46, 46, w - 92, h - 92);

  // Guilloché diamond lattice
  ctx.save();
  ctx.beginPath();
  ctx.rect(50, 50, w - 100, h - 100);
  ctx.clip();

  ctx.strokeStyle = 'rgba(220, 172, 70, 0.22)';
  ctx.lineWidth = 1.5;
  for (let offset = -h; offset < w + h; offset += 24) {
    ctx.beginPath();
    ctx.moveTo(offset, 0);
    ctx.lineTo(offset + h, h);
    ctx.stroke();

    ctx.beginPath();
    ctx.moveTo(offset, h);
    ctx.lineTo(offset + h, 0);
    ctx.stroke();
  }
  ctx.restore();

  // Central Royal Sunburst Crest
  ctx.save();
  ctx.translate(w / 2, h / 2);
  for (let i = 0; i < 24; i++) {
    ctx.save();
    ctx.rotate((i * Math.PI * 2) / 24);
    ctx.strokeStyle = '#E0B452';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.ellipse(0, -68, 16, 68, 0, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  }

  ctx.beginPath();
  ctx.arc(0, 0, 62, 0, Math.PI * 2);
  ctx.fillStyle = '#0F1117';
  ctx.fill();
  ctx.lineWidth = 4;
  ctx.strokeStyle = '#E5BC5F';
  ctx.stroke();

  ctx.fillStyle = '#E5BC5F';
  ctx.font = 'bold 38px "Didot", "Georgia", serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText('MC', 0, 2);
  ctx.restore();

  const tex = finalizeTexture(canvas, { anisotropy: 16 });
  textureCache.set('card_back', tex);
  return tex;
}

export interface ChipSpec {
  value: number;
  label: string;
  bodyColor: string;
  stripeColor: string;
  centerBg: string;
  textColor: string;
}

export const CHIP_SPECS: ChipSpec[] = [
  {
    value: 25000,
    label: '25K',
    bodyColor: '#0E4C49',
    stripeColor: '#E5BC5F',
    centerBg: '#092B29',
    textColor: '#F6DC97',
  },
  {
    value: 5000,
    label: '5K',
    bodyColor: '#6E1727',
    stripeColor: '#F1CA6E',
    centerBg: '#3D0B15',
    textColor: '#F9E3A6',
  },
  {
    value: 1000,
    label: '1K',
    bodyColor: '#D49E2A',
    stripeColor: '#191B22',
    centerBg: '#FFF8E6',
    textColor: '#1A1712',
  },
  {
    value: 500,
    label: '500',
    bodyColor: '#4B256D',
    stripeColor: '#F1D48A',
    centerBg: '#27113B',
    textColor: '#F7DF9E',
  },
  {
    value: 100,
    label: '100',
    bodyColor: '#171920',
    stripeColor: '#DDA938',
    centerBg: '#0E1015',
    textColor: '#F2CA6B',
  },
  {
    value: 25,
    label: '25',
    bodyColor: '#185A37',
    stripeColor: '#F0ECE1',
    centerBg: '#0E3822',
    textColor: '#F5E6B8',
  },
  {
    value: 5,
    label: '5',
    bodyColor: '#A81F27',
    stripeColor: '#F5F2EA',
    centerBg: '#6E1117',
    textColor: '#FFFFFF',
  },
  {
    value: 1,
    label: '1',
    bodyColor: '#EAE6DC',
    stripeColor: '#1F4B8E',
    centerBg: '#FFFFFF',
    textColor: '#16284C',
  },
];

/**
 * Decompose any integer dollar amount into realistic multi-denomination chip stacks.
 */
export function decomposeChips(
  amount: number,
  maxTotalChips = 34
): { spec: ChipSpec; count: number }[] {
  if (amount <= 0) return [];
  let remaining = Math.floor(amount);
  const raw: { spec: ChipSpec; count: number }[] = [];

  for (const spec of CHIP_SPECS) {
    if (remaining >= spec.value) {
      const count = Math.floor(remaining / spec.value);
      raw.push({ spec, count });
      remaining -= count * spec.value;
    }
  }

  // Cap visual chip count per stack so huge stacks stay crisp & fast at 60fps
  const totalCount = raw.reduce((s, r) => s + r.count, 0);
  if (totalCount <= maxTotalChips) return raw;

  return raw.map((r) => ({
    spec: r.spec,
    count: Math.max(1, Math.round((r.count / totalCount) * maxTotalChips)),
  }));
}

/**
 * 9. Casino Ceramic Chip Top & Side Edge Textures
 */
export function getChipTextures(spec: ChipSpec): {
  topMap: THREE.CanvasTexture;
  sideMap: THREE.CanvasTexture;
} {
  const topKey = `chip_top_${spec.value}`;
  const sideKey = `chip_side_${spec.value}`;
  if (textureCache.has(topKey)) {
    return {
      topMap: textureCache.get(topKey)!,
      sideMap: textureCache.get(sideKey)!,
    };
  }

  // Top face
  const [tCanvas, tCtx] = makeCanvas(256, 256);
  const cx = 128;
  const cy = 128;
  tCtx.fillStyle = spec.bodyColor;
  tCtx.fillRect(0, 0, 256, 256);

  // 6 radial edge inlays
  for (let i = 0; i < 6; i++) {
    const a = (i * Math.PI * 2) / 6;
    tCtx.save();
    tCtx.translate(cx, cy);
    tCtx.rotate(a);
    tCtx.fillStyle = spec.stripeColor;
    tCtx.fillRect(-16, -128, 32, 34);
    tCtx.restore();
  }

  // Recessed brass dashed ring
  tCtx.beginPath();
  tCtx.arc(cx, cy, 86, 0, Math.PI * 2);
  tCtx.fillStyle = spec.bodyColor;
  tCtx.fill();
  tCtx.lineWidth = 4;
  tCtx.strokeStyle = '#DFB65B';
  tCtx.stroke();

  // Inner inlay medallion
  tCtx.beginPath();
  tCtx.arc(cx, cy, 68, 0, Math.PI * 2);
  tCtx.fillStyle = spec.centerBg;
  tCtx.fill();
  tCtx.lineWidth = 2.5;
  tCtx.strokeStyle = '#CFA032';
  tCtx.stroke();

  tCtx.fillStyle = spec.textColor;
  tCtx.font = 'bold 42px "Didot", "Georgia", serif';
  tCtx.textAlign = 'center';
  tCtx.textBaseline = 'middle';
  tCtx.fillText(`$${spec.label}`, cx, cy + 4);

  tCtx.font = '600 13px Georgia, serif';
  tCtx.fillText('MONTE CARLO', cx, cy - 34);

  // Side cylinder edge stripe texture
  const [sCanvas, sCtx] = makeCanvas(256, 32);
  sCtx.fillStyle = spec.bodyColor;
  sCtx.fillRect(0, 0, 256, 32);
  const seg = 256 / 6;
  sCtx.fillStyle = spec.stripeColor;
  for (let i = 0; i < 6; i++) {
    sCtx.fillRect(i * seg + seg * 0.34, 0, seg * 0.32, 32);
  }

  const topMap = finalizeTexture(tCanvas);
  const sideMap = finalizeTexture(sCanvas);
  textureCache.set(topKey, topMap);
  textureCache.set(sideKey, sideMap);
  return { topMap, sideMap };
}

/**
 * 10. Monte Carlo Harbor & City Night Skyline Panorama (for Distant Arched Windows)
 */
export function getCitySkylineTexture(): THREE.CanvasTexture {
  if (textureCache.has('skyline')) return textureCache.get('skyline')!;
  const w = 2048;
  const h = 1024;
  const [canvas, ctx] = makeCanvas(w, h);
  const rng = seededRand(2026);

  // Deep Mediterranean night sky gradient
  const sky = ctx.createLinearGradient(0, 0, 0, h);
  sky.addColorStop(0, '#040711');
  sky.addColorStop(0.45, '#0A1228');
  sky.addColorStop(0.68, '#172342');
  sky.addColorStop(0.75, '#25263A');
  sky.addColorStop(1, '#060A14');
  ctx.fillStyle = sky;
  ctx.fillRect(0, 0, w, h);

  // Stars
  for (let i = 0; i < 240; i++) {
    const sx = rng() * w;
    const sy = rng() * h * 0.5;
    const sr = 0.6 + rng() * 1.4;
    ctx.fillStyle = `rgba(255, 248, 230, ${0.25 + rng() * 0.65})`;
    ctx.beginPath();
    ctx.arc(sx, sy, sr, 0, Math.PI * 2);
    ctx.fill();
  }

  // Distant coastal hills silhouette
  ctx.fillStyle = '#0B1020';
  ctx.beginPath();
  ctx.moveTo(0, h * 0.72);
  for (let x = 0; x <= w; x += 80) {
    const hillY = h * 0.58 + Math.sin(x * 0.003) * 55 + Math.cos(x * 0.007) * 28;
    ctx.lineTo(x, hillY);
  }
  ctx.lineTo(w, h);
  ctx.lineTo(0, h);
  ctx.closePath();
  ctx.fill();

  // Monte Carlo terraced Belle Époque palaces & towers with warm glowing windows
  const horizonY = h * 0.73;
  for (let i = 0; i < 95; i++) {
    const bx = (i / 95) * w + (rng() - 0.5) * 18;
    const bw = 20 + rng() * 44;
    const bh = 45 + rng() * 210;
    const by = horizonY - bh;

    ctx.fillStyle = i % 2 === 0 ? '#0D1322' : '#12192B';
    ctx.fillRect(bx, by, bw, bh);

    // Lit golden windows
    for (let wy = by + 8; wy < horizonY - 8; wy += 9) {
      for (let wx = bx + 4; wx < bx + bw - 6; wx += 7) {
        if (rng() > 0.36) {
          ctx.fillStyle =
            rng() > 0.2
              ? `rgba(255, 214, 132, ${0.45 + rng() * 0.5})`
              : `rgba(185, 218, 255, ${0.35 + rng() * 0.4})`;
          ctx.fillRect(wx, wy, 3.5, 5);
        }
      }
    }
  }

  // Harbor golden promenade lights & water reflections
  for (let x = 20; x < w; x += 26) {
    const glow = ctx.createRadialGradient(x, horizonY, 1, x, horizonY, 22);
    glow.addColorStop(0, 'rgba(255, 222, 145, 0.95)');
    glow.addColorStop(1, 'rgba(255, 185, 80, 0)');
    ctx.fillStyle = glow;
    ctx.fillRect(x - 22, horizonY - 22, 44, 44);

    // Shimmering reflection on harbor water below horizon
    ctx.fillStyle = 'rgba(245, 196, 98, 0.22)';
    for (let ry = horizonY + 6; ry < horizonY + 120; ry += 7) {
      const rw = 4 + rng() * 14;
      ctx.fillRect(x - rw / 2, ry, rw, 2.5);
    }
  }

  const tex = finalizeTexture(canvas);
  textureCache.set('skyline', tex);
  return tex;
}
