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
  armchair: { fileBase: 'vip_armchair', chunks: 2 },
  dealer: { fileBase: 'dealer', chunks: 5 },
  viktor: { fileBase: 'vip_viktor', chunks: 11 },
  lorenzo: { fileBase: 'vip_lorenzo', chunks: 12 },
  arthur: { fileBase: 'vip_arthur', chunks: 14 },
  celeste: { fileBase: 'vip_celeste', chunks: 15 },
  chen: { fileBase: 'vip_chen', chunks: 11 },
  elena: { fileBase: 'vip_elena', chunks: 16 },
  marcus: { fileBase: 'vip_marcus', chunks: 11 },
  sophia: { fileBase: 'vip_sophia', chunks: 16 },
};

const CHUNK_VERSION = '26';
const MAX_CONCURRENT_CHUNKS = 3;

interface ChunkTask {
  priority: number;
  seq: number;
  run: () => Promise<void>;
}

let taskSeq = 0;
let activeWorkers = 0;
const taskQueue: ChunkTask[] = [];

// Permanent per-chunk RAM memoization: once a 64KB chunk downloads, it is NEVER re-downloaded!
const completedChunkCache = new Map<string, ArrayBuffer>();
const queuedModelKeys = new Set<CharacterModelKey>();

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

async function fetchBinarySingleAttempt(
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

async function fetchChunkWithRetry(baseUrl: string, maxAttempts = 8): Promise<ArrayBuffer> {
  let lastErr: unknown = new Error('Unknown chunk fetch error');
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
      const sep = baseUrl.includes('?') ? '&' : '?';
      const url =
        attempt === 1
          ? `${baseUrl}${sep}v=${CHUNK_VERSION}`
          : `${baseUrl}${sep}v=${CHUNK_VERSION}&retry=${attempt}_${Date.now() % 100000}`;
      // Generous 28s deadline for a tiny 64KB chunk: never prematurely aborts slow links, yet unsticks frozen H2 streams!
      return await fetchBinarySingleAttempt(
        url,
        attempt === 1 ? 'default' : 'reload',
        28000
      );
    } catch (err) {
      lastErr = err;
      if (attempt < maxAttempts) {
        await new Promise((r) => setTimeout(r, 350 * attempt));
      }
    }
  }
  throw lastErr;
}

async function decompressGzipChunks(chunks: ArrayBuffer[]): Promise<ArrayBuffer> {
  const blob = new Blob(chunks, { type: 'application/gzip' });
  const ds = new DecompressionStream('gzip');
  const decompressedStream = blob.stream().pipeThrough(ds);
  return await new Response(decompressedStream).arrayBuffer();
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
  if (!queuedModelKeys.has(key)) {
    queuedModelKeys.add(key);
    totalChunksQueued += spec.chunks;
    emitProgress();
  }

  try {
    const chunkPromises = Array.from({ length: spec.chunks }, (_, idx) => {
      const cacheKey = `${spec.fileBase}.${idx}`;
      const cached = completedChunkCache.get(cacheKey);
      if (cached) {
        return Promise.resolve(cached);
      }
      return scheduleChunk(priority, async () => {
        const hit = completedChunkCache.get(cacheKey);
        if (hit) return hit;
        const url = assetUrl(`/models/chunks/${cacheKey}.bin`);
        const ab = await fetchChunkWithRetry(url, 8);
        completedChunkCache.set(cacheKey, ab);
        totalChunksDone++;
        emitProgress();
        return ab;
      });
    });

    const gzParts = await Promise.all(chunkPromises);
    const rawArrayBuffer = await decompressGzipChunks(gzParts);
    const gltf = await parseGlbBuffer(rawArrayBuffer, assetUrl('/models/'));
    resolvedCache.set(key, gltf);
    pendingCache.delete(key);
    return gltf;
  } catch (err) {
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
