/**
 * Bulletproof static asset URL resolver for `public/` files (`/models/...`, `/hdri/...`, `/audio/...`).
 * - In local Vite dev (`import.meta.env.DEV`), returns root-relative `/${clean}`.
 * - In production builds (`dist/assets/index-*.js`), resolves `../${clean}` directly against `import.meta.url`
 *   so assets ALWAYS point to the exact `<deploymentRoot>/<clean>` URL (e.g. `https://zhaojunming-cathy.github.io/AI-Game/models/...`)
 *   even if the user visits `/AI-Game` without a trailing slash or inside an embedded webview!
 */
export function assetUrl(path: string): string {
  if (/^(https?:|data:|blob:)/i.test(path)) return path;
  const clean = path.replace(/^(\.\/|\/)+/, '');
  if (import.meta.env.DEV) {
    return `/${clean}`;
  }
  try {
    return new URL(`../${clean}`, import.meta.url).href;
  } catch {
    const base = import.meta.env.BASE_URL || './';
    const normalizedBase = base.endsWith('/') ? base : `${base}/`;
    return `${normalizedBase}${clean}`;
  }
}
