import { CasinoScene } from './scene/CasinoScene';
import { PokerHud } from './ui/PokerHud';
import { ReviewDrawer } from './ui/ReviewDrawer';
import { SetupModal } from './ui/SetupModal';

export function App() {
  return (
    <main className="relative w-screen h-screen overflow-hidden bg-[#07080A]">
      {/* Fullscreen 3D Monte Carlo Grand Salon & FPV Poker Table */}
      <CasinoScene />

      {/* Restrained Luxury Black-Gold HUD & Betting Console */}
      <PokerHud />

      {/* Collapsible Hand Log & Post-Hand DeepSeek Inner Thought Review Drawer */}
      <ReviewDrawer />

      {/* Pre-Match Glassmorphic Setup & DeepSeek API Configuration Modal */}
      <SetupModal />
    </main>
  );
}

export default App;
