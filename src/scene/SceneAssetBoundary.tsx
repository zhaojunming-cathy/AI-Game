import { Component, ReactNode } from 'react';
import { useCharacterStreamProgress } from '../assets/resilientGlbLoader';

interface BoundaryProps {
  children: ReactNode;
  fallback?: ReactNode;
}

interface BoundaryState {
  hasError: boolean;
  retryCount: number;
}

/**
 * Isolates individual async 3D assets and automatically retries up to 3 times if a load fails.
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
    console.warn('[SceneAssetBoundary] retrying 3D asset:', error);
    if (this.state.retryCount < 3 && typeof window !== 'undefined') {
      this.retryTimer = window.setTimeout(() => {
        this.setState((s) => ({ hasError: false, retryCount: s.retryCount + 1 }));
      }, 1200 * (this.state.retryCount + 1));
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
 * Sleek non-blocking luxury progress badge powered by chunk-level streaming progress.
 */
export function AssetStreamingBadge() {
  const { active, pct } = useCharacterStreamProgress();
  if (!active) return null;

  return (
    <div className="fixed top-16 right-4 z-[45] pointer-events-none flex items-center gap-2.5 px-3.5 py-1.5 rounded-xl bg-black/80 backdrop-blur-md border border-gold-400/40 shadow-lg text-xs text-gold-200">
      <span className="inline-block w-2 h-2 rounded-full bg-gold-400 animate-ping" />
      <span className="tracking-wide">
        3D 贵宾角色加载中 <span className="font-mono font-semibold text-gold-300">{pct}%</span>
      </span>
    </div>
  );
}
