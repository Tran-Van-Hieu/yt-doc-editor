import React from "react";
import { AbsoluteFill, Img, OffthreadVideo, interpolate, staticFile, useCurrentFrame } from "remotion";
import { AtmosphereOverlay } from "../components/AtmosphereOverlay";
import { EASE_EDITORIAL, EditorialRule, MaskedReveal } from "../components/MotionPrimitives";
import { THEME, useGenreTheme } from "../theme";

interface DocumentaryTitleCardProps {
  mediaFile?: string | null;
  mediaType?: "video" | "image" | null;
  durationFrames: number;
  partLabel: string;
  chapterTitle: string;
  subtitle?: string;
}

export const DocumentaryTitleCard: React.FC<DocumentaryTitleCardProps> = ({
  mediaFile,
  mediaType,
  durationFrames,
  partLabel,
  chapterTitle,
  subtitle,
}) => {
  const frame = useCurrentFrame();
  const theme = useGenreTheme();

  const bgScale = interpolate(frame, [0, durationFrames], [1.02, 1.09], {
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });
  const labelOp = interpolate(frame, [3, 16], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });

  const src = mediaFile ? staticFile(mediaFile) : null;

  return (
    <AbsoluteFill style={{ backgroundColor: theme.bgDeep, overflow: "hidden" }}>
      {src && (
        <AbsoluteFill
          style={{
            transform: `scale(${bgScale})`,
            filter: "brightness(0.28) contrast(1.16) saturate(0.45)",
          }}
        >
          {mediaType === "image" ? (
            <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          ) : (
            <OffthreadVideo src={src} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          )}
        </AbsoluteFill>
      )}

      <AtmosphereOverlay vignetteOpacity={0.76} />

      {/* Crisp Editorial Margin Hairlines */}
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

      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", padding: "0 170px", paddingBottom: 40 }}>
        <div style={{ textAlign: "center", maxWidth: 1220 }}>
          <div style={{ display: "inline-flex", alignItems: "center", gap: 14, opacity: labelOp }}>
            <span style={{ width: 24, height: 1, backgroundColor: theme.accent }} />
            <span
              style={{
                fontFamily: THEME.fonts.mono,
                fontSize: 15,
                fontWeight: 500,
                letterSpacing: "0.28em",
                color: theme.accent,
                textTransform: "uppercase",
              }}
            >
              {partLabel}
            </span>
            <span style={{ width: 24, height: 1, backgroundColor: theme.accent }} />
          </div>

          <div style={{ display: "flex", justifyContent: "center", margin: "20px 0 26px" }}>
            <EditorialRule delay={6} duration={24} width={110} color={theme.accent} height={1.5} origin="center" />
          </div>

          <MaskedReveal delay={9} duration={24} distance={105}>
            <div
              style={{
                fontFamily: THEME.fonts.serif,
                fontSize: 78,
                fontWeight: 500,
                lineHeight: 1.08,
                letterSpacing: "-0.02em",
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
                  fontSize: 15,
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
