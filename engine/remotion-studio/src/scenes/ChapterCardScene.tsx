import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { AtmosphereOverlay } from "../components/AtmosphereOverlay";
import { EASE_EDITORIAL, EditorialRule, MaskedReveal } from "../components/MotionPrimitives";
import { THEME, useGenreTheme } from "../theme";

interface ChapterCardProps {
  partLabel: string;
  chapterTitle: string;
  subtitle?: string;
  durationFrames?: number;
}

export const ChapterCardScene: React.FC<ChapterCardProps> = ({
  partLabel,
  chapterTitle,
  subtitle,
  durationFrames = 102,
}) => {
  const frame = useCurrentFrame();
  const theme = useGenreTheme();

  const camScale = interpolate(frame, [0, durationFrames], [1.0, 1.032], {
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });
  const watermarkX = interpolate(frame, [0, durationFrames], [-16, 14], {
    extrapolateRight: "clamp",
  });
  const labelOp = interpolate(frame, [2, 16], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });

  // Extract chapter number (e.g., "PART 01" -> "01") for editorial background watermark
  const numMatch = partLabel.match(/(\d+|I{1,4}V?|V)/i);
  const watermarkNum = numMatch ? numMatch[1] : "";

  return (
    <AbsoluteFill style={{ backgroundColor: theme.bgDeep, overflow: "hidden" }}>
      <AtmosphereOverlay vignetteOpacity={0.72} ambientGlow />

      {/* Subtle architectural editorial frame lines */}
      <div
        style={{
          position: "absolute",
          top: 52,
          left: 88,
          right: 88,
          bottom: 52,
          borderTop: `1px solid ${theme.rule}`,
          borderBottom: `1px solid ${theme.rule}`,
          opacity: 0.45,
          pointerEvents: "none",
        }}
      />

      {/* Oversized italic editorial numeral watermark */}
      {watermarkNum && (
        <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", pointerEvents: "none" }}>
          <div
            style={{
              fontFamily: THEME.fonts.serif,
              fontStyle: "italic",
              fontSize: 470,
              fontWeight: 400,
              lineHeight: 0.9,
              color: theme.text,
              opacity: 0.036,
              transform: `translate(${watermarkX}px, -18px)`,
              userSelect: "none",
            }}
          >
            {watermarkNum}
          </div>
        </AbsoluteFill>
      )}

      {/* Main Centered Lockup with continuous optical drift */}
      <AbsoluteFill
        style={{
          justifyContent: "center",
          alignItems: "center",
          padding: "0 180px",
          paddingBottom: 30,
          transform: `scale(${camScale})`,
        }}
      >
        <div style={{ textAlign: "center", maxWidth: 1220 }}>
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 16,
              opacity: labelOp,
            }}
          >
            <span style={{ width: 28, height: 1, backgroundColor: theme.accent, opacity: 0.75 }} />
            <span
              style={{
                fontFamily: THEME.fonts.mono,
                fontSize: 15,
                fontWeight: 500,
                letterSpacing: "0.30em",
                color: theme.accent,
                textTransform: "uppercase",
              }}
            >
              {partLabel}
            </span>
            <span style={{ width: 28, height: 1, backgroundColor: theme.accent, opacity: 0.75 }} />
          </div>

          <div style={{ display: "flex", justifyContent: "center", margin: "20px 0 26px" }}>
            <EditorialRule delay={6} duration={24} width={110} color={theme.accent} height={1.5} origin="center" />
          </div>

          <MaskedReveal delay={9} duration={24} distance={105}>
            <div
              style={{
                fontFamily: THEME.fonts.serif,
                fontSize: 84,
                fontWeight: 500,
                lineHeight: 1.08,
                letterSpacing: "-0.025em",
                color: theme.text,
              }}
            >
              {chapterTitle}
            </div>
          </MaskedReveal>

          {subtitle && (
            <MaskedReveal delay={18} duration={22} distance={85} style={{ marginTop: 22 }}>
              <div
                style={{
                  fontFamily: THEME.fonts.mono,
                  fontSize: 16,
                  fontWeight: 400,
                  letterSpacing: "0.20em",
                  color: theme.muted,
                  textTransform: "uppercase",
                }}
              >
                {subtitle}
              </div>
            </MaskedReveal>
          )}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
