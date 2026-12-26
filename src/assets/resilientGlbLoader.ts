import { useSyncExternalStore } from 'react';
import * as THREE from 'three';
import { GLTF, GLTFLoader } from 'three-stdlib';
import { assetUrl } from './assetUrl';

export type CharacterModelKey =
  | 'armchair'
  | 'dealer'
  | 'viktor'
  | 'lorenzo'
  | 'arthur'
  | 'celeste'
  | 'chen'
  | 'elena'
  | 'marcus'
  | 'sophia';

const MODEL_SPECS: Record<CharacterModelKey, { fileBase: string; chunks: number }> = {
  armchair: { fileBase: 'vip_armchair', chunks: 3 },
  dealer: { fileBase: 'dealer', chunks: 4 },
  viktor: { fileBase: 'vip_viktor', chunks: 9 },
  lorenzo: { fileBase: 'vip_lorenzo', chunks: 10 },
  arthur: { fileBase: 'vip_arthur', chunks: 12 },
  celeste: { fileBase: 'vip_celeste', chunks: 12 },
  chen: { fileBase: 'vip_chen', chunks: 10 },
  elena: { fileBase: 'vip_elena', chunks: 13 },
  marcus: { fileBase: 'vip_marcus', chunks: 10 },
  sophia: { fileBase: 'vip_sophia', chunks: 14 },
};

const CHUNK_VERSION = '24';
const MAX_CONCURRENT_CHUNKS = 4;

interface ChunkTask {
  priority: number;
  seq: number;
  run: () => Promise<void>;
}

let taskSeq = 0;
let activeWorkers = 0;
const taskQueue: ChunkTask[] = [];

// Live chunk-level streaming progress store for HUD badge
let totalChunksQueued = 0;
let totalChunksDone = 0;
const progressListeners = new Set<() => void>();
let progressSnapshot = { active: false, pct: 100, done: 0, total: 0 };

function emitProgress() {
  const active = totalChunksDone < totalChunksQueued;
  const pct =
    totalChunksQueued > 0
      ? Math.min(99, Math.max(6, Math.round((totalChunksDone / totalChunksQueued) * 100)))
      : 100;
  progressSnapshot = {
    active,
    pct: active ? pct : 100,
    done: totalChunksDone,
    total: totalChunksQueued,
  };
  progressListeners.forEach((fn) => fn());
}

export function useCharacterStreamProgress() {
  return useSyncExternalStore(
    (cb) => {
      progressListeners.add(cb);
      return () => progressListeners.delete(cb);
    },
    () => progressSnapshot
  );
}

function pumpQueue() {
  while (activeWorkers < MAX_CONCURRENT_CHUNKS && taskQueue.length > 0) {
    taskQueue.sort((a, b) => a.priority - b.priority || a.seq - b.seq);
    const next = taskQueue.shift()!;
    activeWorkers++;
    next
      .run()
      .catch(() => {})
      .finally(() => {
        activeWorkers--;
        pumpQueue();
      });
  }
}

function scheduleChunk<T>(priority: number, fn: () => Promise<T>): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    taskQueue.push({
      priority,
      seq: ++taskSeq,
      run: async () => {
        try {
          resolve(await fn());
        } catch (err) {
          reject(err);
        }
      },
    });
    pumpQueue();
  });
}

async function fetchSingleAttemptWithHardTimeout(
  url: string,
  cacheMode: RequestCache,
  timeoutMs: number
): Promise<ArrayBuffer> {
  const ctrl = new AbortController();
  let timer: ReturnType<typeof setTimeout> | null = null;

  const timeoutPromise = new Promise<never>((_, reject) => {
    timer = setTimeout(() => {
      try {
        ctrl.abort();
      } catch {
        // Ignore abort errors
      }
      reject(new Error(`Chunk timeout after ${timeoutMs}ms: ${url}`));
    }, timeoutMs);
  });

  const transferPromise = (async () => {
    const res = await fetch(url, { signal: ctrl.signal, cache: cacheMode });
    if (!res.ok) {
      throw new Error(`HTTP ${res.status} for ${url}`);
    }
    // Keep timeout active across ENTIRE body stream download (`res.arrayBuffer()`), not just headers!
    return await res.arrayBuffer();
  })();

  try {
    return await Promise.race([transferPromise, timeoutPromise]);
  } finally {
    if (timer !== null) {
      clearTimeout(timer);
    }
  }
}

async function fetchBinaryWithRetry(baseUrl: string, maxAttempts = 6): Promise<ArrayBuffer> {
  let lastErr: unknown = new Error('Unknown fetch error');
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
      const sep = baseUrl.includes('?') ? '&' : '?';
      const url =
        attempt === 1
          ? `${baseUrl}${sep}v=${CHUNK_VERSION}`
          : `${baseUrl}${sep}v=${CHUNK_VERSION}&retry=${attempt}_${Date.now() % 100000}`;
      // 9s hard deadline for a 128KB chunk (~14 KB/s minimum floor); retries immediately on stalled H2 streams!
      return await fetchSingleAttemptWithHardTimeout(
        url,
        attempt === 1 ? 'default' : 'reload',
        9000 + attempt * 1500
      );
    } catch (err) {
      lastErr = err;
      if (attempt < maxAttempts) {
        await new Promise((r) => setTimeout(r, 300 * attempt));
      }
    }
  }
  throw lastErr;
}

async function decompressGzipChunks(chunks: ArrayBuffer[]): Promise<ArrayBuffer> {
  if (typeof DecompressionStream !== 'undefined') {
    const blob = new Blob(chunks, { type: 'application/gzip' });
    const ds = new DecompressionStream('gzip');
    const decompressedStream = blob.stream().pipeThrough(ds);
    return await new Response(decompressedStream).arrayBuffer();
  }
  throw new Error('DecompressionStream unavailable');
}

function parseGlbBuffer(buffer: ArrayBuffer, resourcePath: string): Promise<GLTF> {
  return new Promise((resolve, reject) => {
    const loader = new GLTFLoader();
    loader.parse(
      buffer,
      resourcePath,
      (gltf) => resolve(gltf),
      (err) => reject(err)
    );
  });
}

const resolvedCache = new Map<CharacterModelKey, GLTF>();
const pendingCache = new Map<
  CharacterModelKey,
  { promise: Promise<GLTF>; error?: unknown }
>();

async function loadCharacterModel(key: CharacterModelKey, priority: number): Promise<GLTF> {
  const spec = MODEL_SPECS[key];
  totalChunksQueued += spec.chunks;
  emitProgress();

  let accountedChunks = 0;
  try {
    let rawArrayBuffer: ArrayBuffer;
    if (typeof DecompressionStream !== 'undefined') {
      const chunkPromises = Array.from({ length: spec.chunks }, (_, idx) =>
        scheduleChunk(priority, async () => {
          const url = assetUrl(`/models/chunks/${spec.fileBase}.${idx}.bin`);
          const ab = await fetchBinaryWithRetry(url, 6);
          accountedChunks++;
          totalChunksDone++;
          emitProgress();
          return ab;
        })
      );
      const gzParts = await Promise.all(chunkPromises);
      rawArrayBuffer = await decompressGzipChunks(gzParts);
    } else {
      const ab = await scheduleChunk(priority, () =>
        fetchBinaryWithRetry(assetUrl(`/models/${spec.fileBase}.glb`), 5)
      );
      accountedChunks = spec.chunks;
      totalChunksDone += spec.chunks;
      emitProgress();
      rawArrayBuffer = ab;
    }

    const gltf = await parseGlbBuffer(rawArrayBuffer, assetUrl('/models/'));
    resolvedCache.set(key, gltf);
    pendingCache.delete(key);
    return gltf;
  } catch (err) {
    const remaining = spec.chunks - accountedChunks;
    if (remaining > 0) {
      totalChunksDone += remaining;
      emitProgress();
    }
    pendingCache.delete(key);
    throw err;
  }
}

export function useResilientGLTF(
  key: CharacterModelKey,
  priority = 5
): { scene: THREE.Group; animations: THREE.AnimationClip[] } {
  const hit = resolvedCache.get(key);
  if (hit) {
    return { scene: hit.scene, animations: hit.animations };
  }

  let entry = pendingCache.get(key);
  if (!entry) {
    const p = loadCharacterModel(key, priority).catch((err) => {
      if (entry) entry.error = err;
      throw err;
    });
    entry = { promise: p };
    pendingCache.set(key, entry);
  }

  if (entry.error) {
    pendingCache.delete(key);
    throw entry.error;
  }

  throw entry.promise;
}
