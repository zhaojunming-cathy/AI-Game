export const TABLE_HEIGHT = 0.78;
export const FELT_RX = 1.92; // Inner emerald felt X semi-axis
export const FELT_RZ = 1.12; // Inner emerald felt Z semi-axis
export const RAIL_RX = 2.18; // Outer padded leather rail X semi-axis
export const RAIL_RZ = 1.38; // Outer padded leather rail Z semi-axis

export interface SeatTransform {
  slot: number;
  angleRad: number; // angle around oval table (PI/2 is South = Human FPV; -PI/2 is North = Croupier)
  chairPos: [number, number, number];
  characterPos: [number, number, number];
  facingYaw: number; // rotation.y facing table center
  holeCardsPos: [number, number, number];
  chipStackPos: [number, number, number];
  betPos: [number, number, number];
  dealerButtonPos: [number, number, number];
  cupHolderPos: [number, number, number];
}

/**
 * 9 balanced physical player slots around the oval table in strict clockwise order starting at Slot 0 (South = Human FPV).
 * North (-PI/2) is reserved for the standing House Croupier & inlaid brass chip rack.
 */
const SLOT_ANGLES_DEG = [
  90, // Slot 0: South Center (Human FPV Master Seat)
  134, // Slot 1: Front-Left
  168, // Slot 2: Mid-Left
  -156, // Slot 3: Upper-Left
  -122, // Slot 4: Far-Left (next to Croupier)
  -58, // Slot 5: Far-Right (next to Croupier)
  -24, // Slot 6: Upper-Right
  12, // Slot 7: Mid-Right
  46, // Slot 8: Front-Right
];

export const SEAT_TRANSFORMS: SeatTransform[] = SLOT_ANGLES_DEG.map((deg, slot) => {
  const rad = (deg * Math.PI) / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);

  // Facing inward toward table center (0, 0, 0) — aligned with Blender GLB armchair cushion & armrests
  const chairDistX = RAIL_RX + 0.52;
  const chairDistZ = RAIL_RZ + 0.52;
  const chairX = cos * chairDistX;
  const chairZ = sin * chairDistZ;

  const charDistX = RAIL_RX + 0.50;
  const charDistZ = RAIL_RZ + 0.50;
  const charX = cos * charDistX;
  const charZ = sin * charDistZ;

  // Yaw so local +Z faces inward toward (0, 0, 0)
  const facingYaw = Math.atan2(-charX, -charZ);

  // Tangent vector clockwise/rightward for offsetting chips & button beside hole cards
  const inwardLen = Math.hypot(-cos, -sin) || 1;
  const inX = -cos / inwardLen;
  const inZ = -sin / inwardLen;
  // Right-hand side vector from the player's own perspective looking inward:
  const rightX = -inZ;
  const rightZ = inX;

  // Hole cards sit cleanly inside the leather rail on the emerald suede felt
  const cardFactor = slot === 0 ? 0.77 : 0.76;
  const cardBaseX = cos * FELT_RX * cardFactor;
  const cardBaseZ = sin * FELT_RZ * cardFactor;

  // Player's main chip stack sits slightly to their right of their hole cards
  const chipX = cardBaseX + rightX * 0.24 + inX * -0.02;
  const chipZ = cardBaseZ + rightZ * 0.24 + inZ * -0.02;

  // Current street wager sits forward inside the golden betting track
  const betX = cos * FELT_RX * 0.51;
  const betZ = sin * FELT_RZ * 0.51;

  // Dealer puck sits forward-left of the player's hole cards
  const btnX = cardBaseX - rightX * 0.21 + inX * 0.08;
  const btnZ = cardBaseZ - rightZ * 0.21 + inZ * 0.08;

  // Brass cup holder inlaid in the walnut rail arc
  const cupX = cos * (RAIL_RX - 0.1) + rightX * 0.34;
  const cupZ = sin * (RAIL_RZ - 0.1) + rightZ * 0.34;

  return {
    slot,
    angleRad: rad,
    chairPos: [chairX, 0, chairZ],
    characterPos: [charX, 0, charZ],
    facingYaw,
    holeCardsPos: [cardBaseX, TABLE_HEIGHT + 0.003, cardBaseZ],
    chipStackPos: [chipX, TABLE_HEIGHT + 0.002, chipZ],
    betPos: [betX, TABLE_HEIGHT + 0.002, betZ],
    dealerButtonPos: [btnX, TABLE_HEIGHT + 0.008, btnZ],
    cupHolderPos: [cupX, TABLE_HEIGHT + 0.036, cupZ],
  };
});

export const DEALER_SHOE_POS: [number, number, number] = [0.42, TABLE_HEIGHT + 0.025, -0.96];
export const BURN_PILE_POS: [number, number, number] = [-0.44, TABLE_HEIGHT + 0.004, -0.92];
export const MUCK_PILE_POS: [number, number, number] = [-0.22, TABLE_HEIGHT + 0.003, -0.68];
