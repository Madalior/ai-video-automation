export type ImpactEffectType = 'none' | 'subtle_zoom' | 'flash_shake' | 'inverted_impact';
export type ActType = 'HOOK' | 'CONFLICT' | 'CLIMAX' | string;
export type StageModeType = '1:1_box' | '1:1_push_1.15x' | 'fullscreen_vertical_break';

export interface WordToken {
  word: string;
  /** Composition-level start time in milliseconds */
  compStartMs: number;
  /** Composition-level end time in milliseconds */
  compEndMs: number;
  /** Highlight emphasis for scream/power words */
  isKeyword: boolean;
}

export interface CropKeyframe {
  /** Offset in ms relative to the start of THIS sliced clip */
  clipOffsetMs: number;
  /** Horizontal center X in the 1920x1080 source frame [304 .. 1616] */
  centerX: number;
  /** Dynamic zoom factor [1.0 .. 1.35] */
  zoom: number;
}

export interface StoryboardScene {
  id: string;
  act: ActType;
  /** Pre-sliced CFR all-intra MP4 path inside public/ */
  videoSrc: string;
  /** Isolated vocal stem path inside public/ */
  vocalStemSrc: string;
  sourceStartMs: number;
  sourceEndMs: number;
  startFrame: number;
  durationInFrames: number;
  playbackRate: number;
  vocalGainDb: number;
  impactEffect: ImpactEffectType;
  stageMode?: StageModeType;
  cropKeyframes: CropKeyframe[];
  words: WordToken[];
}

export interface HypeStoryboardManifest {
  [key: string]: unknown;
  projectId: string;
  fps: number; // 30 or 60
  width: number; // 1080
  height: number; // 1920
  totalDurationInFrames: number;
  bgmTrack: {
    src: string;
    baseVolume: number; // e.g. 0.85
    duckedVolume: number; // e.g. 0.22
    beatFrames: number[]; // Global frame indices of strong kick hits
    beatDropFrame: number; // Frame where Act 3 ignites
  };
  scenes: StoryboardScene[];
}
