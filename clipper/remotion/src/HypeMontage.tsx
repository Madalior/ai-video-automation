import React, { useMemo } from 'react';
import {
  AbsoluteFill,
  Audio,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import { HypeStoryboardManifest, StoryboardScene, WordToken } from './types/storyboard';

// Deterministic 2D noise generator for camera shake
const noise2D = (seed: string, x: number, y: number) => {
  const hash = Array.from(seed).reduce((acc, char) => (acc * 31 + char.charCodeAt(0)) | 0, 0);
  const val = Math.sin(x * 1.7 + y * 2.3 + (hash % 100)) * Math.cos(x * 2.9 - y * 1.3);
  return Math.max(-1, Math.min(1, val * 1.5));
};

/**
 * Sidechain audio ducking for master BGM
 */
const computeBgmVolume = (
  frame: number,
  fps: number,
  scenes: StoryboardScene[],
  baseVol: number,
  duckedVol: number
): number => {
  const currentMs = (frame / fps) * 1000;
  const attackMs = (4 / fps) * 1000;
  const releaseMs = (10 / fps) * 1000;

  let maxDuckFactor = 0;
  for (const scene of scenes) {
    for (const w of scene.words) {
      if (currentMs >= w.compStartMs - attackMs && currentMs <= w.compEndMs + releaseMs) {
        if (currentMs < w.compStartMs) {
          maxDuckFactor = Math.max(maxDuckFactor, (currentMs - (w.compStartMs - attackMs)) / attackMs);
        } else if (currentMs > w.compEndMs) {
          maxDuckFactor = Math.max(maxDuckFactor, 1 - (currentMs - w.compEndMs) / releaseMs);
        } else {
          maxDuckFactor = 1;
        }
      }
    }
  }
  return interpolate(maxDuckFactor, [0, 1], [baseVol, duckedVol], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
};

/**
 * 1:1 Square Anime Video Player (Native 1080x1080 Center Stage)
 * Zero pixel stretch, zero blurry macro-zoom, full character bodies visible!
 */
const SquareSceneLayer: React.FC<{
  scene: StoryboardScene;
  globalBeatFrames: number[];
}> = ({ scene, globalBeatFrames }) => {
  const localFrame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const globalFrame = scene.startFrame + localFrame;

  // Entry spring pop on cut boundary
  const cutSpring = spring({
    frame: localFrame,
    fps,
    config: { damping: 14, stiffness: 220, mass: 0.5 },
  });

  // Check beat proximity for subtle impact pulse
  let framesSinceBeat = 999;
  for (const bf of globalBeatFrames) {
    if (globalFrame >= bf && globalFrame - bf < framesSinceBeat) {
      framesSinceBeat = globalFrame - bf;
    }
  }

  const beatPulse =
    scene.act === 'CLIMAX' && framesSinceBeat < 8
      ? spring({ frame: framesSinceBeat, fps, config: { damping: 12, stiffness: 280, mass: 0.4 } })
      : 1;

  const isHeavyImpact = scene.impactEffect === 'flash_shake' || scene.impactEffect === 'inverted_impact';

  const isBreakout = scene.stageMode === 'fullscreen_vertical_break' || (typeof scene.act === 'string' && scene.act.includes('CLIMAX'));
  const isVacuumPush = scene.stageMode === '1:1_push_1.15x' || (typeof scene.act === 'string' && scene.act.includes('VACUUM'));

  const vacuumScale = isVacuumPush
    ? interpolate(localFrame, [0, scene.durationInFrames], [1.0, 1.15], { extrapolateRight: 'clamp' })
    : 1.0;

  const breakoutScale = isBreakout
    ? interpolate(localFrame, [0, Math.min(10, scene.durationInFrames)], [1.0, 1.22], { extrapolateRight: 'clamp' })
    : 1.0;

  // Smooth, organic entry scaling (zero jitter on normal narrative cuts)
  const entryScale = isHeavyImpact
    ? interpolate(cutSpring, [0, 1], [1.04, 1.0])
    : 1.0;

  const beatScale = (scene.act === 'CLIMAX' || (typeof scene.act === 'string' && scene.act.includes('CLIMAX'))) ? interpolate(beatPulse, [0, 1], [1.03, 1.0]) : 1.0;
  const totalScale = entryScale * beatScale * vacuumScale * breakoutScale;

  // Damped camera shake ONLY on heavy beat drop
  const shakeEnvelope = isHeavyImpact ? Math.max(1 - cutSpring, 0) : 0;
  const shakeX = isHeavyImpact ? noise2D(`shakeX-${scene.id}`, localFrame * 0.4, 0) * 8 * shakeEnvelope : 0;
  const shakeY = isHeavyImpact ? noise2D(`shakeY-${scene.id}`, 0, localFrame * 0.4) * 8 * shakeEnvelope : 0;

  // 1:1 Square positioning:
  // Source is 1920x1080. Container is 1080x1080.
  // Center horizontal offset: (1080 - 1920) / 2 = -420px.
  const baseLeft = -420 + shakeX;
  const baseTop = 0 + shakeY;

  // Soft crossfade on scene entry (eliminates irritating sudden jump cuts)
  const sceneOpacity = interpolate(localFrame, [0, 4], [0.4, 1.0], { extrapolateRight: 'clamp' });

  // 2-Frame White Exposure Impact Flash (Module 5)
  const isInvertedFrame = scene.impactEffect === 'inverted_impact' && (localFrame === 0 || localFrame === 1);
  const flashOpacity = isHeavyImpact
    ? (localFrame <= 1 ? 0.85 : interpolate(localFrame, [2, 5], [0.4, 0], { extrapolateRight: 'clamp' }))
    : 0;

  const linearVocalVolume = Math.pow(10, scene.vocalGainDb / 20);

  return (
    <AbsoluteFill style={{ overflow: 'hidden', backgroundColor: '#050505', opacity: sceneOpacity }}>
      {/* Native 1:1 Square Video Stage */}
      <div
        style={{
          width: 1920,
          height: 1080,
          position: 'absolute',
          left: baseLeft,
          top: baseTop,
          transformOrigin: '960px 540px',
          transform: `scale(${totalScale})`,
          filter: isInvertedFrame ? 'invert(1) contrast(1.6)' : 'contrast(1.08) saturate(1.12)',
        }}
      >
        <OffthreadVideo
          src={staticFile(scene.videoSrc)}
          playbackRate={scene.playbackRate}
          muted
          style={{ width: 1920, height: 1080, objectFit: 'cover' }}
        />
      </div>

      {/* Audio Stem */}
      {scene.vocalStemSrc && (
        <Audio src={staticFile(scene.vocalStemSrc)} volume={linearVocalVolume} />
      )}

      {/* Impact Exposure Flash */}
      {flashOpacity > 0.01 && !isInvertedFrame && (
        <AbsoluteFill
          style={{
            backgroundColor: '#FFFFFF',
            opacity: flashOpacity,
            mixBlendMode: 'screen',
            pointerEvents: 'none',
          }}
        />
      )}

      {/* Thin Gold Border for Comic/Manga Frame feel */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          borderTop: '2px solid rgba(255, 215, 0, 0.4)',
          borderBottom: '2px solid rgba(255, 215, 0, 0.4)',
          pointerEvents: 'none',
        }}
      />
    </AbsoluteFill>
  );
};

/**
 * Top Aesthetic Anime Header Banner (420px height)
 */
const AnimeHeader: React.FC = () => {
  const frame = useCurrentFrame();
  const pulse = Math.sin(frame * 0.15) * 0.3 + 0.7;

  return (
    <div
      style={{
        position: 'absolute',
        top: 0,
        left: 0,
        width: 1080,
        height: 420,
        background: 'linear-gradient(180deg, #0a0a0c 0%, #121218 80%, #1a1a24 100%)',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'center',
        alignItems: 'center',
        borderBottom: '2px solid rgba(255, 255, 255, 0.08)',
        zIndex: 10,
      }}
    >
      <div
        style={{
          fontFamily: "'KOMIKAX', sans-serif",
          fontSize: 24,
          letterSpacing: '8px',
          color: '#FFE600',
          textTransform: 'uppercase',
          marginBottom: 8,
          opacity: 0.9,
        }}
      >
        ONE PIECE // EPISODE 1071
      </div>
      <div
        style={{
          fontFamily: "'Impact', sans-serif",
          fontSize: 54,
          fontWeight: 900,
          letterSpacing: '3px',
          color: '#FFFFFF',
          textTransform: 'uppercase',
          textShadow: '0 0 20px rgba(255, 42, 84, 0.8), 0 4px 8px #000',
        }}
      >
        SUN GOD NIKA AWAKENING
      </div>
      <div
        style={{
          marginTop: 12,
          display: 'flex',
          alignItems: 'center',
          gap: 12,
        }}
      >
        <div
          style={{
            width: 12,
            height: 12,
            borderRadius: '50%',
            backgroundColor: '#FF2A54',
            opacity: pulse,
            boxShadow: '0 0 12px #FF2A54',
          }}
        />
        <span
          style={{
            fontFamily: "sans-serif",
            fontSize: 20,
            fontWeight: 700,
            letterSpacing: '4px',
            color: 'rgba(255, 255, 255, 0.7)',
            textTransform: 'uppercase',
          }}
        >
          DRUMS OF LIBERATION
        </span>
      </div>
    </div>
  );
};

/**
 * Bottom Pop Karaoke Subtitles Zone (420px height)
 * Never overlaps or covers the video!
 */
const BottomCaptionZone: React.FC<{ scenes: StoryboardScene[] }> = ({ scenes }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentMs = (frame / fps) * 1000;

  const allWords: WordToken[] = useMemo(() => scenes.flatMap((s) => s.words), [scenes]);

  // Group into 3-word chunks
  const chunks = useMemo(() => {
    const grouped: WordToken[][] = [];
    for (let i = 0; i < allWords.length; i += 3) {
      grouped.push(allWords.slice(i, i + 3));
    }
    return grouped;
  }, [allWords]);

  const activeChunk = chunks.find(
    (c) => currentMs >= c[0].compStartMs - 60 && currentMs <= c[c.length - 1].compEndMs + 140
  );

  return (
    <div
      style={{
        position: 'absolute',
        top: 1500,
        left: 0,
        width: 1080,
        height: 420,
        background: 'linear-gradient(180deg, #1a1a24 0%, #121218 20%, #0a0a0c 100%)',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'center',
        alignItems: 'center',
        borderTop: '2px solid rgba(255, 255, 255, 0.08)',
        zIndex: 10,
        padding: '0 40px',
      }}
    >
      {activeChunk ? (
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            justifyContent: 'center',
            gap: 16,
            maxWidth: 1000,
          }}
        >
          {activeChunk.map((w, idx) => {
            const isActive = currentMs >= w.compStartMs && currentMs <= w.compEndMs;
            const framesIntoWord = Math.max(0, frame - Math.round((w.compStartMs / 1000) * fps));
            const wordSpring = spring({
              frame: framesIntoWord,
              fps,
              config: { damping: 10, stiffness: 320, mass: 0.35 },
            });
            const scale = isActive
              ? interpolate(wordSpring, [0, 1], [0.75, w.isKeyword ? 1.25 : 1.12])
              : 1.0;
            // Emotion-Aware Palette: Blood Red for Death/Grief, Radiant Gold for God/Awakening
            const upper = w.word.toUpperCase();
            const isDarkNegative = ['DEAD', 'DIE', 'LOST', 'BATTLE', 'KILL', 'END'].some((k) => upper.includes(k));
            const isGodAwakening = ['JOYBOY', 'RETURNED', 'GEAR', 'FIVE', 'PEAK', 'DRUMS', 'LIBERATION'].some((k) => upper.includes(k));
            
            let activeColor = '#FFE600';
            let glowColor = 'rgba(255, 230, 0, 0.6)';
            if (isDarkNegative) {
              activeColor = '#FF1A2A';
              glowColor = 'rgba(255, 26, 42, 0.85)';
            } else if (isGodAwakening) {
              activeColor = '#FFD700';
              glowColor = 'rgba(255, 215, 0, 0.9)';
            } else if (w.isKeyword) {
              activeColor = '#00F0FF';
              glowColor = 'rgba(0, 240, 255, 0.8)';
            }

            return (
              <span
                key={`${w.compStartMs}-${idx}`}
                style={{
                  display: 'inline-block',
                  fontFamily: "'KOMIKAX', 'Impact', sans-serif",
                  fontWeight: 900,
                  fontSize: w.isKeyword ? '68px' : '56px',
                  textTransform: 'uppercase',
                  letterSpacing: '1.5px',
                  color: isActive ? activeColor : '#FFFFFF',
                  transform: `scale(${scale}) rotate(${isActive && w.isKeyword ? '-2deg' : '0deg'})`,
                  textShadow: isActive
                    ? `0 0 32px ${glowColor}, 0 5px 0px #000, -2px -2px 0 #000, 2px -2px 0 #000`
                    : '0 4px 0px #000, -2px -2px 0 #000, 2px -2px 0 #000',
                }}
              >
                {w.word}
              </span>
            );
          })}
        </div>
      ) : (
        <div
          style={{
            fontFamily: "'Impact', sans-serif",
            fontSize: 32,
            letterSpacing: '6px',
            color: 'rgba(255, 255, 255, 0.25)',
            textTransform: 'uppercase',
          }}
        >
          ★ JOYBOY HAS RETURNED ★
        </div>
      )}
    </div>
  );
};

/**
 * Master Root HypeMontage Component (Pure 1:1 Layout)
 */
export const HypeMontage: React.FC<HypeStoryboardManifest> = (manifest) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const activeScene = manifest.scenes.find(
    (s) => frame >= s.startFrame && frame < s.startFrame + s.durationInFrames
  );
  const isBreakout = activeScene?.stageMode === 'fullscreen_vertical_break' || (typeof activeScene?.act === 'string' && activeScene.act.includes('CLIMAX'));

  return (
    <AbsoluteFill style={{ backgroundColor: '#08080a' }}>
      {/* Top 420px: Aesthetic Anime HUD Header */}
      <div style={{ opacity: isBreakout ? 0.35 : 1.0, transition: 'opacity 0.2s ease' }}>
        <AnimeHeader />
      </div>

      {/* Center 1080x1080: The Pure 1:1 Video Stage (Strictly Preserved) */}
      <div
        style={{
          position: 'absolute',
          top: 420,
          left: 0,
          width: 1080,
          height: 1080,
          overflow: 'hidden',
          backgroundColor: '#000',
          boxShadow: isBreakout ? '0 0 70px rgba(255, 215, 0, 0.45)' : '0 0 50px rgba(0, 0, 0, 0.9)',
          borderTop: '2px solid rgba(255, 215, 0, 0.5)',
          borderBottom: '2px solid rgba(255, 215, 0, 0.5)',
        }}
      >
        {manifest.scenes.map((scene) => (
          <Sequence
            key={scene.id}
            from={scene.startFrame}
            durationInFrames={scene.durationInFrames}
          >
            <SquareSceneLayer
              scene={scene}
              globalBeatFrames={manifest.bgmTrack.beatFrames}
            />
          </Sequence>
        ))}
      </div>

      {/* Master BGM with Dynamic Frame Ducking */}
      {manifest.bgmTrack?.src && (
        <Audio
          src={staticFile(manifest.bgmTrack.src)}
          volume={(f) =>
            computeBgmVolume(
              f,
              fps,
              manifest.scenes,
              manifest.bgmTrack.baseVolume,
              manifest.bgmTrack.duckedVolume
            )
          }
        />
      )}

      {/* Bottom 420px: Pop Subtitles Zone (Never covers the anime!) */}
      <div style={{ opacity: isBreakout ? 0.45 : 1.0, transition: 'opacity 0.2s ease' }}>
        <BottomCaptionZone scenes={manifest.scenes} />
      </div>
    </AbsoluteFill>
  );
};
