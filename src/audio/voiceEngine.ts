import { assetUrl } from '../assets/assetUrl';
import { PlayerActionType, PlayerState } from '../poker/types';
import { soundEngine } from './soundEngine';

/**
 * 8-Persona Hybrid 3D Spatial Voice & Real-Time 15-Viseme Lip-Sync Engine
 * - Plays studio-mastered persona voice MP3s (`/audio/voices/manifest.json`) directly through Web Audio's
 *   3D Seat Spatial Panner + Salon Convolution Reverb + real-time FFT `AnalyserNode`!
 * - Dynamically falls back to multi-speaker `window.speechSynthesis` (with 8 distinct pitch/rate/voice profiles)
 *   whenever DeepSeek LLM invents a brand-new custom `tableTalk` sentence live during a match!
 * - Computes 60fps smooth Oculus 15-Viseme (`AA_VI_00_Sil .. AA_VI_14_U`) + `AK_25_JawOpen` morph target weights
 *   combining syllable phoneme cadence and live audio RMS/spectral energy!
 */

export const VISEME_NAMES = [
  'AA_VI_00_Sil',
  'AA_VI_01_PP',
  'AA_VI_02_FF',
  'AA_VI_03_TH',
  'AA_VI_04_DD',
  'AA_VI_05_KK',
  'AA_VI_06_CH',
  'AA_VI_07_SS',
  'AA_VI_08_nn',
  'AA_VI_09_RR',
  'AA_VI_10_aa',
  'AA_VI_11_E',
  'AA_VI_12_I',
  'AA_VI_13_O',
  'AA_VI_14_U',
] as const;

export type VisemeName = (typeof VISEME_NAMES)[number];

interface PersonaVoiceSpec {
  preferredWebVoices: string[];
  pitch: number;
  rate: number;
  gender: 'male' | 'female';
  shortCalls: Record<PlayerActionType, string>;
}

const PERSONA_VOICE_SPECS: Record<string, PersonaVoiceSpec> = {
  viktor: {
    preferredWebVoices: ['Reed', 'Daniel', 'Eddy'],
    pitch: 0.94,
    rate: 1.02,
    gender: 'male',
    shortCalls: { check: '过牌。', call: '跟注。', raise: '加注。', all_in: '全下。', fold: '弃牌。' },
  },
  lorenzo: {
    preferredWebVoices: ['Eddy', 'Reed', 'Rocko'],
    pitch: 0.90,
    rate: 1.06,
    gender: 'male',
    shortCalls: { check: '过牌。', call: '跟注。', raise: '加注！', all_in: '全下！', fold: '弃牌。' },
  },
  arthur: {
    preferredWebVoices: ['Grandpa', 'Daniel', 'Rocko'],
    pitch: 0.82,
    rate: 0.90,
    gender: 'male',
    shortCalls: { check: '过牌。', call: '跟注。', raise: '加注。', all_in: '全下。', fold: '弃牌。' },
  },
  celeste: {
    preferredWebVoices: ['Tingting', 'Flo', 'Shelley'],
    pitch: 0.96,
    rate: 0.97,
    gender: 'female',
    shortCalls: { check: '过牌。', call: '跟注。', raise: '加注。', all_in: '全下。', fold: '弃牌。' },
  },
  chen: {
    preferredWebVoices: ['Rocko', 'Sinji', 'Eddy'],
    pitch: 0.88,
    rate: 0.98,
    gender: 'male',
    shortCalls: { check: '过牌。', call: '跟注。', raise: '加注！', all_in: '全下！', fold: '弃牌。' },
  },
  elena: {
    preferredWebVoices: ['Meijia', 'Shelley', 'Tingting'],
    pitch: 0.98,
    rate: 0.94,
    gender: 'female',
    shortCalls: { check: '过牌。', call: '跟注。', raise: '加注。', all_in: '全下。', fold: '弃牌。' },
  },
  marcus: {
    preferredWebVoices: ['Rocko', 'Grandpa', 'Reed'],
    pitch: 0.80,
    rate: 0.96,
    gender: 'male',
    shortCalls: { check: '过牌。', call: '跟注。', raise: '加注！', all_in: '全下！', fold: '弃牌。' },
  },
  sophia: {
    preferredWebVoices: ['Flo', 'Sandy', 'Tingting'],
    pitch: 1.04,
    rate: 1.04,
    gender: 'female',
    shortCalls: { check: '过牌。', call: '跟注。', raise: '加注。', all_in: '全下。', fold: '弃牌。' },
  },
};

interface ActiveSpeechSession {
  playerId: string;
  personaId: string;
  text: string;
  startedAt: number; // performance.now() * 0.001
  durationSec: number;
  syllableVisemes: { onset: VisemeName; nucleus: VisemeName }[];
  analyser?: AnalyserNode;
  freqBins?: Uint8Array<ArrayBuffer>;
  sourceNode?: AudioBufferSourceNode;
}

/**
 * Deterministic Character-Hash -> Realistic Consonant-Onset + Vowel-Nucleus Viseme Pair
 * Ensures every Chinese character or English word produces authentic bilabial closures (PP),
 * dental sibilants (SS/DD/CH), and varied rounded/open vowels (aa/O/E/I/U)!
 */
const COMMON_CHAR_VISEMES: Record<string, [VisemeName, VisemeName]> = {
  过: ['AA_VI_05_KK', 'AA_VI_13_O'],
  牌: ['AA_VI_01_PP', 'AA_VI_10_aa'],
  跟: ['AA_VI_05_KK', 'AA_VI_11_E'],
  注: ['AA_VI_06_CH', 'AA_VI_14_U'],
  加: ['AA_VI_06_CH', 'AA_VI_10_aa'],
  全: ['AA_VI_06_CH', 'AA_VI_14_U'],
  下: ['AA_VI_07_SS', 'AA_VI_10_aa'],
  弃: ['AA_VI_06_CH', 'AA_VI_12_I'],
  推: ['AA_VI_04_DD', 'AA_VI_14_U'],
  我: ['AA_VI_14_U', 'AA_VI_13_O'],
  你: ['AA_VI_08_nn', 'AA_VI_12_I'],
  的: ['AA_VI_04_DD', 'AA_VI_11_E'],
  赔: ['AA_VI_01_PP', 'AA_VI_11_E'],
  率: ['AA_VI_08_nn', 'AA_VI_14_U'],
  底: ['AA_VI_04_DD', 'AA_VI_12_I'],
  池: ['AA_VI_06_CH', 'AA_VI_12_I'],
  筹: ['AA_VI_06_CH', 'AA_VI_13_O'],
  码: ['AA_VI_01_PP', 'AA_VI_10_aa'],
  不: ['AA_VI_01_PP', 'AA_VI_14_U'],
  是: ['AA_VI_06_CH', 'AA_VI_12_I'],
  看: ['AA_VI_05_KK', 'AA_VI_10_aa'],
  把: ['AA_VI_01_PP', 'AA_VI_10_aa'],
  好: ['AA_VI_05_KK', 'AA_VI_10_aa'],
  算: ['AA_VI_07_SS', 'AA_VI_14_U'],
  这: ['AA_VI_06_CH', 'AA_VI_11_E'],
  局: ['AA_VI_06_CH', 'AA_VI_14_U'],
};

const ONSET_POOL: VisemeName[] = [
  'AA_VI_01_PP',
  'AA_VI_02_FF',
  'AA_VI_04_DD',
  'AA_VI_05_KK',
  'AA_VI_06_CH',
  'AA_VI_07_SS',
  'AA_VI_08_nn',
  'AA_VI_09_RR',
];

const VOWEL_POOL: VisemeName[] = [
  'AA_VI_10_aa',
  'AA_VI_11_E',
  'AA_VI_12_I',
  'AA_VI_13_O',
  'AA_VI_14_U',
];

function buildSyllableVisemeTrack(text: string): { onset: VisemeName; nucleus: VisemeName }[] {
  const track: { onset: VisemeName; nucleus: VisemeName }[] = [];
  for (const ch of text) {
    if (/[，。！？、；：,.!?;:\s“”"()（）—-]/.test(ch)) {
      track.push({ onset: 'AA_VI_00_Sil', nucleus: 'AA_VI_00_Sil' });
      continue;
    }
    const known = COMMON_CHAR_VISEMES[ch];
    if (known) {
      track.push({ onset: known[0], nucleus: known[1] });
    } else {
      const code = ch.charCodeAt(0);
      track.push({
        onset: ONSET_POOL[code % ONSET_POOL.length],
        nucleus: VOWEL_POOL[(code >> 3) % VOWEL_POOL.length],
      });
    }
  }
  return track.length > 0 ? track : [{ onset: 'AA_VI_01_PP', nucleus: 'AA_VI_10_aa' }];
}

export interface LiveVisemeFrame {
  isSpeaking: boolean;
  jawOpen: number;
  visemes: Partial<Record<VisemeName, number>>;
  browAccent: number;
}

class PersonaVoiceEngine {
  private manifest: Record<string, Record<string, string>> | null = null;
  private manifestLoading = false;
  private audioCache = new Map<string, AudioBuffer>();
  private sessions = new Map<string, ActiveSpeechSession>();
  private voiceEnabled = true;

  public setVoiceEnabled(enabled: boolean) {
    this.voiceEnabled = enabled;
    if (!enabled) {
      this.stopAll();
    }
  }

  public isVoiceEnabled(): boolean {
    return this.voiceEnabled;
  }

  public stopAll() {
    this.sessions.forEach((s) => {
      try {
        s.sourceNode?.stop();
      } catch {}
    });
    this.sessions.clear();
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      try {
        window.speechSynthesis.cancel();
      } catch {}
    }
  }

  private async ensureManifest() {
    if (this.manifest || this.manifestLoading || typeof fetch === 'undefined') return;
    this.manifestLoading = true;
    try {
      const res = await fetch(assetUrl('/audio/voices/manifest.json'));
      if (res.ok) {
        this.manifest = await res.json();
      }
    } catch {
      this.manifest = {};
    } finally {
      this.manifestLoading = false;
    }
  }

  /**
   * Triggers 3D spatial voice playback + live 15-Viseme lip-sync session for an AI character's turn!
   */
  public async speakCharacterTurn(
    player: PlayerState,
    action: PlayerActionType,
    tableTalk?: string,
    isNotablePot = false
  ) {
    if (!this.voiceEnabled || soundEngine.isMuted() || player.isHuman) return;
    await this.ensureManifest();

    const personaId = player.persona?.id ?? 'viktor';
    const spec = PERSONA_VOICE_SPECS[personaId] ?? PERSONA_VOICE_SPECS.viktor;

    // Decide what line to vocalize:
    // 1. Always vocalize explicit tableTalk!
    // 2. Otherwise, vocalize natural casino verbal declaration on all_in (100%), raise (78%), call/check (42%), fold (22%)
    let spokenLine = tableTalk?.trim();
    if (!spokenLine) {
      const prob =
        action === 'all_in'
          ? 1.0
          : action === 'raise'
            ? 0.8
            : action === 'call'
              ? isNotablePot
                ? 0.65
                : 0.38
              : action === 'check'
                ? 0.35
                : 0.20;
      if (Math.random() < prob) {
        spokenLine = spec.shortCalls[action];
      }
    }
    if (!spokenLine) return;

    // Stop any previous utterance from this seat
    const prev = this.sessions.get(player.id);
    if (prev?.sourceNode) {
      try {
        prev.sourceNode.stop();
      } catch {}
    }

    const rawStudioUrl = this.manifest?.[personaId]?.[spokenLine];
    const studioUrl = rawStudioUrl ? assetUrl(rawStudioUrl) : undefined;
    const ctx = soundEngine.getContext();

    if (studioUrl && ctx) {
      try {
        let buf = this.audioCache.get(studioUrl);
        if (!buf) {
          const res = await fetch(studioUrl);
          if (res.ok) {
            const ab = await res.arrayBuffer();
            buf = await ctx.decodeAudioData(ab);
            this.audioCache.set(studioUrl, buf);
          }
        }
        if (buf && !soundEngine.isMuted() && this.voiceEnabled) {
          const bus = soundEngine.createSpatialInput(player.totalSeatSlot, 0.92);
          if (bus) {
            const analyser = ctx.createAnalyser();
            analyser.fftSize = 256;
            analyser.smoothingTimeConstant = 0.55;

            const src = ctx.createBufferSource();
            src.buffer = buf;
            src.connect(analyser);
            analyser.connect(bus);

            const nowSec = performance.now() * 0.001;
            const session: ActiveSpeechSession = {
              playerId: player.id,
              personaId,
              text: spokenLine,
              startedAt: nowSec,
              durationSec: Math.max(0.45, buf.duration),
              syllableVisemes: buildSyllableVisemeTrack(spokenLine),
              analyser,
              freqBins: new Uint8Array(analyser.frequencyBinCount),
              sourceNode: src,
            };
            this.sessions.set(player.id, session);
            src.onended = () => {
              if (this.sessions.get(player.id) === session) {
                this.sessions.delete(player.id);
              }
            };
            src.start();
            return;
          }
        }
      } catch {
        // Fall through cleanly to dynamic Web Speech synthesis
      }
    }

    // Dynamic DeepSeek LLM custom dialogue -> Live Multi-Voice Web Speech Synthesis + Syllable Lip-Sync!
    this.speakViaWebSpeech(player.id, personaId, spec, spokenLine);
  }

  private speakViaWebSpeech(
    playerId: string,
    personaId: string,
    spec: PersonaVoiceSpec,
    text: string
  ) {
    const cleanText = text.replace(/（All-in）/gi, ' All in ');
    const syllables = buildSyllableVisemeTrack(cleanText);
    const estDuration = Math.max(0.75, (syllables.length * 0.185) / spec.rate);
    const nowSec = performance.now() * 0.001;

    const session: ActiveSpeechSession = {
      playerId,
      personaId,
      text: cleanText,
      startedAt: nowSec,
      durationSec: estDuration,
      syllableVisemes: syllables,
    };
    this.sessions.set(playerId, session);

    if (typeof window === 'undefined' || !('speechSynthesis' in window)) {
      return;
    }

    try {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(cleanText);
      utter.lang = 'zh-CN';
      utter.pitch = spec.pitch;
      utter.rate = spec.rate;
      utter.volume = 0.88;

      const voices = window.speechSynthesis.getVoices();
      const zhVoices = voices.filter((v) => v.lang.toLowerCase().startsWith('zh'));
      let matched: SpeechSynthesisVoice | undefined;
      for (const pref of spec.preferredWebVoices) {
        matched = zhVoices.find((v) => v.name.toLowerCase().includes(pref.toLowerCase()));
        if (matched) break;
      }
      if (!matched && zhVoices.length > 0) {
        matched = zhVoices[0];
      }
      if (matched) {
        utter.voice = matched;
      }

      utter.onend = () => {
        if (this.sessions.get(playerId) === session) {
          this.sessions.delete(playerId);
        }
      };
      utter.onerror = () => {
        if (this.sessions.get(playerId) === session) {
          this.sessions.delete(playerId);
        }
      };
      window.speechSynthesis.speak(utter);
    } catch {
      // Keep timed viseme session active even if browser blocks speechSynthesis
    }
  }

  /**
   * Sampled at 60fps in `Characters.tsx` `useFrame` to drive all 15 Oculus Visemes + JawOpen!
   */
  public sampleVisemeFrame(playerId: string): LiveVisemeFrame {
    const s = this.sessions.get(playerId);
    if (!s) {
      return { isSpeaking: false, jawOpen: 0, visemes: {}, browAccent: 0 };
    }

    const nowSec = performance.now() * 0.001;
    const elapsed = nowSec - s.startedAt;
    if (elapsed < 0 || elapsed > s.durationSec + 0.15) {
      if (elapsed > s.durationSec + 0.15) {
        this.sessions.delete(playerId);
      }
      return { isSpeaking: false, jawOpen: 0, visemes: {}, browAccent: 0 };
    }

    // 1. Measure real-time acoustic energy from Web Audio FFT AnalyserNode when available!
    let energy = 0.72;
    let highFreqRatio = 0.35;
    if (s.analyser && s.freqBins) {
      s.analyser.getByteFrequencyData(s.freqBins);
      let lowSum = 0;
      let highSum = 0;
      const n = s.freqBins.length;
      for (let i = 1; i < n; i++) {
        const val = s.freqBins[i] / 255;
        if (i < 18) lowSum += val;
        else if (i < 64) highSum += val;
      }
      const lowAvg = lowSum / 17;
      const highAvg = highSum / 46;
      energy = Math.min(1.0, Math.max(0.04, lowAvg * 2.15 + highAvg * 1.1));
      highFreqRatio = highAvg / (lowAvg + highAvg + 1e-4);
    } else {
      // Organic syllable envelope for Web Speech fallback
      const pulse = 0.58 + 0.32 * Math.sin(elapsed * 19.5) + 0.18 * Math.cos(elapsed * 11.3);
      energy = Math.max(0.08, Math.min(1.0, pulse));
    }

    // 2. Map normalized progress into the utterance's syllable viseme sequence
    const u = Math.max(0, Math.min(0.999, elapsed / s.durationSec));
    const sylFloat = u * s.syllableVisemes.length;
    const sylIdx = Math.floor(sylFloat);
    const localP = sylFloat - sylIdx; // 0..0.32 = consonant onset, 0.32..1.0 = vowel nucleus
    const pair = s.syllableVisemes[sylIdx] ?? { onset: 'AA_VI_01_PP', nucleus: 'AA_VI_10_aa' };

    const visemes: Partial<Record<VisemeName, number>> = {};

    if (pair.nucleus === 'AA_VI_00_Sil' || energy < 0.07) {
      visemes.AA_VI_00_Sil = 0.35;
      return {
        isSpeaking: true,
        jawOpen: 0.02,
        visemes,
        browAccent: 0.08,
      };
    }

    // Smooth consonant-to-vowel coarticulation curve within each syllable!
    const onsetWeight = localP < 0.34 ? Math.sin((localP / 0.34) * Math.PI) : 0;
    const vowelWeight = localP >= 0.18 ? Math.sin(((localP - 0.18) / 0.82) * Math.PI) : 0;

    visemes[pair.onset] = Math.min(0.78, onsetWeight * (0.45 + energy * 0.45));
    visemes[pair.nucleus] = Math.min(0.85, (visemes[pair.nucleus] ?? 0) + vowelWeight * energy * 0.88);

    // Boost sibilants slightly when live FFT detects high-frequency fricative energy
    if (highFreqRatio > 0.48) {
      visemes.AA_VI_07_SS = Math.max(visemes.AA_VI_07_SS ?? 0, energy * 0.42);
    }

    const isOpenVowel = pair.nucleus === 'AA_VI_10_aa' || pair.nucleus === 'AA_VI_13_O';
    const isClosedOnset = pair.onset === 'AA_VI_01_PP' || pair.onset === 'AA_VI_02_FF';
    const rawJaw =
      vowelWeight * energy * (isOpenVowel ? 0.34 : 0.21) * (1 - (isClosedOnset ? onsetWeight * 0.75 : 0));

    return {
      isSpeaking: true,
      jawOpen: Math.max(0.01, Math.min(0.36, rawJaw)),
      visemes,
      browAccent: Math.min(0.32, energy * 0.26),
    };
  }
}

export const voiceEngine = new PersonaVoiceEngine();
