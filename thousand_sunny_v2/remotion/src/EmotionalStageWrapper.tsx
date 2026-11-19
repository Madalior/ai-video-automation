import React from 'react';
import { useCurrentFrame, useVideoConfig, interpolate } from 'remotion';

export interface EmotionalStageProps {
  vacuumStartSec: number;
  dropSec: number;
  beatTimestampsSec: number[];
  children: React.ReactNode;
}

export const EmotionalStageWrapper: React.FC<EmotionalStageProps> = ({
  vacuumStartSec,
  dropSec,
  beatTimestampsSec,
  children,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentTime = frame / fps;

  // 1. Pre-Drop Vacuum Squeeze (Exponential Push-In during the sacred silence)
  const vacuumProgress = interpolate(
    currentTime,
    [vacuumStartSec, dropSec],
    [0, 1],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' }
  );
  const vacuumScale = 1 + Math.pow(vacuumProgress, 2) * 0.20; // Pushes to 1.20x

  // 2. Beat-Synced Impact Bounce in Act 3
  let beatBounce = 0;
  if (currentTime >= dropSec && beatTimestampsSec && beatTimestampsSec.length > 0) {
    const activeBeats = beatTimestampsSec.filter((b) => b <= currentTime);
    const lastBeatSec = activeBeats[activeBeats.length - 1] ?? dropSec;
    const framesSinceBeat = Math.max(0, frame - Math.round(lastBeatSec * fps));

    // Fast 6-frame decay punch on every Phonk cowbell / Drum hit
    beatBounce = interpolate(framesSinceBeat, [0, 1, 6], [0.10, 0.12, 0], {
      extrapolateRight: 'clamp',
    });
  }

  // 3. Dynamic Aspect-Ratio Frame Break (1:1 Square -> 3:4 or 9:16 Expanded Vertical Stage on Drop)
  const isPostDrop = currentTime >= dropSec;
  const stageHeightPx = isPostDrop ? 1440 : 1080; // Shatters 1080x1080 box into 1080x1440 at drop!

  // 4. Act 1 Desaturation & Act 2 Brightness Dimming during Sacred Vacuum
  let filterEffect = 'none';
  if (currentTime < vacuumStartSec * 0.35) {
    // Act 1: Cold desaturation
    filterEffect = 'saturate(0.82) contrast(1.08)';
  } else if (currentTime >= vacuumStartSec && currentTime < dropSec) {
    // Vacuum: 15% dimming before the explosion
    const dim = interpolate(currentTime, [vacuumStartSec, dropSec], [1.0, 0.85]);
    filterEffect = `brightness(${dim}) contrast(1.15)`;
  } else if (isPostDrop) {
    filterEffect = 'contrast(1.12) saturate(1.18)';
  }

  // 5. 2-Frame White Impact Flash on the exact Drop Frame
  const framesSinceDrop = frame - Math.round(dropSec * fps);
  const flashOpacity = framesSinceDrop >= 0 && framesSinceDrop <= 2 ? 0.90 : 0;

  return (
    <div
      style={{
        width: 1080,
        height: stageHeightPx,
        overflow: 'hidden',
        position: 'relative',
        transform: `scale(${currentTime < dropSec ? vacuumScale : 1 + beatBounce})`,
        filter: filterEffect,
        boxShadow: isPostDrop
          ? '0 0 60px rgba(255, 255, 255, 0.35)'
          : '0 20px 50px rgba(0, 0, 0, 0.85)',
        transition: 'height 0.05s ease-out',
      }}
    >
      {children}
      {flashOpacity > 0 && (
        <div
          style={{
            position: 'absolute',
            inset: 0,
            backgroundColor: 'white',
            opacity: flashOpacity,
            mixBlendMode: 'screen',
            pointerEvents: 'none',
            zIndex: 999,
          }}
        />
      )}
    </div>
  );
};
