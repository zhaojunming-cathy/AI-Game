/**
 * Resolves a public static asset path against Vite's configured `BASE_URL`
 * so assets under `public/` (`/models/...`, `/hdri/...`, `/audio/...`) load
 * reliably on root (`/`), local preview, and GitHub Pages subpaths (`/AI-Game/`).
 */
export function assetUrl(path: string): string {
  if (/^(https?:|data:|blob:)/i.test(path)) return path;
  const clean = path.replace(/^(\.\/|\/)+/, '');
  const base = import.meta.env.BASE_URL || './';
  const normalizedBase = base.endsWith('/') ? base : `${base}/`;
  return `${normalizedBase}${clean}`;
}
