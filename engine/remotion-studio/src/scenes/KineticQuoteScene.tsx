import React from "react";
import { AbsoluteFill, Img, OffthreadVideo, interpolate, staticFile, useCurrentFrame } from "remotion";
import { AtmosphereOverlay } from "../components/AtmosphereOverlay";
import { EASE_EDITORIAL, EditorialRule, MaskedReveal } from "../components/MotionPrimitives";
import { THEME, useGenreTheme } from "../theme";

interface KineticQuoteProps {
  mediaFile?: string | null;
  mediaType?: "video" | "image" | null;
  durationFrames: number;
  headline: string;
  sublabel?: string;
}

export const KineticQuoteScene: React.FC<KineticQuoteProps> = ({
  mediaFile,
  mediaType,
  durationFrames,
  headline,
  sublabel,
}) => {
  const frame = useCurrentFrame();
  const theme = useGenreTheme();
  const bgScale = interpolate(frame, [0, durationFrames], [1.03, 1.09], {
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
            filter: "brightness(0.36) contrast(1.14) saturate(0.45)",
          }}
        >
          {mediaType === "image" ? (
            <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          ) : (
            <OffthreadVideo src={src} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          )}
        </AbsoluteFill>
      )}

      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse 75% 65% at 50% 46%, rgba(5,8,14,0.68) 0%, rgba(4,6,11,0.82) 100%)",
        }}
      />
      <AtmosphereOverlay vignetteOpacity={0.72} ambientGlow={false} />

      <AbsoluteFill
        style={{
          justifyContent: "center",
          alignItems: "center",
          padding: "0 180px 60px",
        }}
      >
        <div style={{ textAlign: "center", maxWidth: 1180 }}>
          {sublabel && (
            <MaskedReveal delay={2} duration={18} distance={90} style={{ marginBottom: 20 }}>
              <div
                style={{
                  fontFamily: THEME.fonts.mono,
                  fontSize: 15,
                  fontWeight: 500,
                  letterSpacing: "0.24em",
                  color: theme.accent,
                  textTransform: "uppercase",
                }}
              >
                {sublabel}
              </div>
            </MaskedReveal>
          )}

          <MaskedReveal delay={6} duration={24} distance={105}>
            <div
              style={{
                fontFamily: THEME.fonts.serif,
                fontSize: 72,
                fontWeight: 400,
                letterSpacing: "-0.02em",
                lineHeight: 1.14,
                color: theme.text,
              }}
            >
              {headline}
            </div>
          </MaskedReveal>

          <div style={{ display: "flex", justifyContent: "center", marginTop: 32 }}>
            <EditorialRule delay={14} duration={26} width={110} color={theme.accent} height={1.5} origin="center" />
          </div>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
