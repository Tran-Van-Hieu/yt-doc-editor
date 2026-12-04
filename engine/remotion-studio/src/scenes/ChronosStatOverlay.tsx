import React from "react";
import { AbsoluteFill, Img, OffthreadVideo, interpolate, staticFile, useCurrentFrame } from "remotion";
import { AtmosphereOverlay } from "../components/AtmosphereOverlay";
import { EASE_EDITORIAL, EditorialRule, MaskedReveal } from "../components/MotionPrimitives";
import { THEME, useGenreTheme } from "../theme";

interface ChronosStatProps {
  mediaFile?: string | null;
  mediaType?: "video" | "image" | null;
  durationFrames: number;
  topText: string;
  bigNumber: string;
  unit?: string;
}

export const ChronosStatOverlay: React.FC<ChronosStatProps> = ({
  mediaFile,
  mediaType,
  durationFrames,
  topText,
  bigNumber,
  unit = "",
}) => {
  const frame = useCurrentFrame();
  const theme = useGenreTheme();

  const bgScale = interpolate(frame, [0, durationFrames], [1.03, 1.095], {
    extrapolateRight: "clamp",
  });
  const bgPanX = interpolate(frame, [0, durationFrames], [-8, 8], {
    extrapolateRight: "clamp",
  });

  const countProg = interpolate(frame, [8, 40], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });
  const numOpacity = interpolate(frame, [4, 16], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });
  const unitOpacity = interpolate(frame, [14, 28], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });

  const cleanNum = parseInt(bigNumber.replace(/[^0-9]/g, ""), 10);
  const animatedDisplay = Number.isFinite(cleanNum)
    ? Math.round(cleanNum * countProg).toLocaleString("en-US")
    : bigNumber;

  const src = mediaFile ? staticFile(mediaFile) : null;

  return (
    <AbsoluteFill style={{ backgroundColor: theme.bgDeep, overflow: "hidden" }}>
      {/* Crisp live background with subtle cinema drift (zero artificial blur) */}
      {src && (
        <AbsoluteFill
          style={{
            transform: `translateX(${bgPanX}px) scale(${bgScale})`,
            filter: "brightness(0.54) contrast(1.10) saturate(0.88)",
          }}
        >
          {mediaType === "image" ? (
            <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          ) : (
            <OffthreadVideo src={src} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          )}
        </AbsoluteFill>
      )}

      {/* Dual-layer broadcast gradient scrim ensuring crystal-clear text legibility */}
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse 68% 58% at 50% 45%, rgba(6, 10, 18, 0.72) 0%, rgba(5, 8, 14, 0.34) 65%, rgba(4, 6, 11, 0.68) 100%)",
        }}
      />

      <AtmosphereOverlay vignetteOpacity={0.55} ambientGlow={false} />

      {/* Centered-elevated Data Plate (y=44% to stay clear of CapCut bottom subtitles) */}
      <AbsoluteFill
        style={{
          justifyContent: "center",
          alignItems: "center",
          padding: "0 140px 95px",
        }}
      >
        <div style={{ textAlign: "center", maxWidth: 1120 }}>
          {/* Kicker Tag */}
          <MaskedReveal delay={3} duration={18} distance={90}>
            <div
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 14,
                marginBottom: 18,
              }}
            >
              <span style={{ width: 20, height: 1.5, backgroundColor: theme.accent }} />
              <span
                style={{
                  fontFamily: THEME.fonts.mono,
                  fontSize: 16,
                  fontWeight: 500,
                  letterSpacing: "0.24em",
                  color: "rgba(240, 236, 227, 0.88)",
                  textTransform: "uppercase",
                  textShadow: "0 2px 12px rgba(0,0,0,0.8)",
                }}
              >
                {topText}
              </span>
              <span style={{ width: 20, height: 1.5, backgroundColor: theme.accent }} />
            </div>
          </MaskedReveal>

          {/* Hero Metric Lockup */}
          <div
            style={{
              display: "flex",
              justifyContent: "center",
              alignItems: "baseline",
              gap: 20,
              opacity: numOpacity,
            }}
          >
            <span
              style={{
                fontFamily: THEME.fonts.sans,
                fontSize: 148,
                fontWeight: 700,
                fontVariantNumeric: "tabular-nums",
                letterSpacing: "-0.035em",
                lineHeight: 0.96,
                color: theme.text,
                textShadow: "0 10px 36px rgba(0,0,0,0.75)",
              }}
            >
              {animatedDisplay}
            </span>
            {unit && (
              <span
                style={{
                  fontFamily: THEME.fonts.serif,
                  fontStyle: "italic",
                  fontSize: 52,
                  fontWeight: 500,
                  color: theme.accent,
                  opacity: unitOpacity,
                  textShadow: "0 6px 24px rgba(0,0,0,0.75)",
                }}
              >
                {unit}
              </span>
            )}
          </div>

          {/* Crisp underline flanking accent bar */}
          <div style={{ display: "flex", justifyContent: "center", marginTop: 22 }}>
            <EditorialRule delay={10} duration={26} width={220} color="rgba(240, 236, 227, 0.28)" height={1} origin="center" />
          </div>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
