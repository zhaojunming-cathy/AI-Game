import { useProgress } from '@react-three/drei';
import { Component, ReactNode } from 'react';

interface BoundaryProps {
  children: ReactNode;
  fallback?: ReactNode;
  onSettled?: () => void;
}

interface BoundaryState {
  hasError: boolean;
  retryCount: number;
}

/**
 * Isolates individual async 3D assets (HDRI environment, armchairs, dealer, each seated AI opponent)
 * so a slow or transient network failure on one model never blanks out the casino hall or poker table,
 * and automatically retries transient fetch hiccups up to 2 times.
 */
export class SceneAssetBoundary extends Component<BoundaryProps, BoundaryState> {
  private retryTimer: number | null = null;

  constructor(props: BoundaryProps) {
    super(props);
    this.state = { hasError: false, retryCount: 0 };
  }

  static getDerivedStateFromError(): Partial<BoundaryState> {
    return { hasError: true };
  }

  componentDidCatch(error: unknown) {
    console.warn('[SceneAssetBoundary] retrying 3D asset load:', error);
    if (this.state.retryCount < 2 && typeof window !== 'undefined') {
      this.retryTimer = window.setTimeout(() => {
        this.setState((s) => ({ hasError: false, retryCount: s.retryCount + 1 }));
      }, 1500);
    } else {
      this.props.onSettled?.();
    }
  }

  componentWillUnmount() {
    if (this.retryTimer !== null && typeof window !== 'undefined') {
      window.clearTimeout(this.retryTimer);
    }
  }

  render() {
    if (this.state.hasError) {
      return this.props.fallback ?? null;
    }
    return this.props.children;
  }
}

/**
 * Non-blocking luxury black-gold streaming indicator shown while 3D VIP characters stream into the already-lit hall.
 */
export function AssetStreamingBadge({
  pendingSeats = 0,
  totalSeats = 0,
}: {
  pendingSeats?: number;
  totalSeats?: number;
}) {
  const { active, progress } = useProgress();
  if (!active && pendingSeats <= 0) return null;

  const seatPct =
    totalSeats > 0
      ? Math.round(((totalSeats - pendingSeats) / totalSeats) * 85 + (active ? progress * 0.15 : 15))
      : Math.round(progress);
  const pct = Math.min(99, Math.max(8, seatPct));

  return (
    <div className="fixed top-16 right-4 z-[45] pointer-events-none flex items-center gap-2.5 px-3.5 py-1.5 rounded-xl bg-black/80 backdrop-blur-md border border-gold-400/40 shadow-lg text-xs text-gold-200">
      <span className="inline-block w-2 h-2 rounded-full bg-gold-400 animate-ping" />
      <span className="tracking-wide">
        3D 贵宾角色入座中 <span className="font-mono font-semibold text-gold-300">{pct}%</span>
      </span>
    </div>
  );
}
