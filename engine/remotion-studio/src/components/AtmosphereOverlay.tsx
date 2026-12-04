import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { THEME, useGenreTheme } from "../theme";

export const AtmosphereOverlay: React.FC<{
  vignetteOpacity?: number;
  ambientGlow?: boolean;
}> = ({ vignetteOpacity = 0.62, ambientGlow = true }) => {
  const frame = useCurrentFrame();
  const theme = useGenreTheme();
  const grainSeed = Math.floor(frame / 3) % 24;

  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      {ambientGlow && (
        <AbsoluteFill
          style={{
            background: `radial-gradient(ellipse 80% 60% at 50% 38%, ${theme.ambientGlow} 0%, rgba(0,0,0,0) 72%)`,
          }}
        />
      )}

      {/* Subtle optical edge vignette */}
      <AbsoluteFill
        style={{
          background: `radial-gradient(ellipse at center, rgba(7,10,16,0) 52%, rgba(4,6,10,${vignetteOpacity}) 100%)`,
        }}
      />

      {/* Fine 12fps 35mm-style luminance grain */}
      <svg
        width="100%"
        height="100%"
        style={{
          position: "absolute",
          inset: 0,
          opacity: 0.032,
          mixBlendMode: "overlay",
        }}
      >
        <filter id={`filmGrain-${grainSeed}`}>
          <feTurbulence
            type="fractalNoise"
            baseFrequency="0.88"
            numOctaves="2"
            seed={grainSeed + 1}
            stitchTiles="stitch"
          />
          <feColorMatrix type="saturate" values="0" />
        </filter>
        <rect width="100%" height="100%" filter={`url(#filmGrain-${grainSeed})`} />
      </svg>
    </AbsoluteFill>
  );
};

export const EditorialFooter: React.FC<{ source?: string }> = ({ source }) => {
  if (!source) return null;
  const theme = useGenreTheme();
  const cleanSource = source.replace(/^SOURCE:\s*/i, "").trim();
  return (
    <div
      style={{
        position: "absolute",
        bottom: 34,
        left: 120,
        display: "flex",
        alignItems: "center",
        gap: 10,
        zIndex: 10,
        pointerEvents: "none",
      }}
    >
      <span
        style={{
          width: 14,
          height: 1,
          backgroundColor: theme.ruleStrong,
          display: "inline-block",
        }}
      />
      <span
        style={{
          fontFamily: THEME.fonts.mono,
          fontSize: 12,
          fontWeight: 500,
          letterSpacing: "0.14em",
          textTransform: "uppercase",
          color: theme.muted,
          opacity: 0.78,
        }}
      >
        SOURCE · {cleanSource}
      </span>
    </div>
  );
};
