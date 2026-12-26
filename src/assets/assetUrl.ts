let cachedBaseUrl: string | null = null;

function getDeploymentRootUrl(): string {
  if (cachedBaseUrl !== null) return cachedBaseUrl;
  if (typeof window === 'undefined' || typeof document === 'undefined') {
    return './';
  }
  const modScript = document.querySelector<HTMLScriptElement>(
    'script[type="module"][src*="assets/"]'
  );
  if (modScript && modScript.src) {
    cachedBaseUrl = modScript.src.replace(/\/assets\/[^/?#]+.*$/, '/');
    return cachedBaseUrl;
  }
  const { origin, pathname } = window.location;
  const cleanDir = pathname.endsWith('.html')
    ? pathname.replace(/\/[^/]+\.html$/, '/')
    : pathname.endsWith('/')
      ? pathname
      : `${pathname}/`;
  cachedBaseUrl = `${origin}${cleanDir}`;
  return cachedBaseUrl;
}

/**
 * Resolves a public static asset path (`/models/...`, `/hdri/...`, `/audio/...`)
 * to an unambiguous full URL across local Vite dev, preview, and GitHub Pages (`/AI-Game/`).
 */
export function assetUrl(path: string): string {
  if (/^(https?:|data:|blob:)/i.test(path)) return path;
  const clean = path.replace(/^(\.\/|\/)+/, '');
  if (import.meta.env.DEV) {
    return `/${clean}`;
  }
  return `${getDeploymentRootUrl()}${clean}`;
}
