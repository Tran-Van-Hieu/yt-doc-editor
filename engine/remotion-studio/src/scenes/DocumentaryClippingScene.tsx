import React from "react";
import { AbsoluteFill, Easing, Img, OffthreadVideo, interpolate, staticFile, useCurrentFrame } from "remotion";
import { AtmosphereOverlay, EditorialFooter } from "../components/AtmosphereOverlay";
import { THEME } from "../theme";

interface DocumentaryClippingProps {
  mediaFile?: string | null;
  mediaType?: "video" | "image" | null;
  publication: string;
  author: string;
  docTitle: string;
  excerpt: string;
  highlightPhrase: string;
  durationFrames: number;
}

export const DocumentaryClippingScene: React.FC<DocumentaryClippingProps> = ({
  mediaFile,
  mediaType,
  publication,
  author,
  docTitle,
  excerpt,
  highlightPhrase,
  durationFrames,
}) => {
  const frame = useCurrentFrame();

  const opacity = interpolate(frame, [0, 14], [0, 1], { extrapolateRight: "clamp" });
  const scale = interpolate(frame, [0, durationFrames], [0.98, 1.02], { extrapolateRight: "clamp" });
  const tilt = interpolate(frame, [0, durationFrames], [-0.8, 0.25], { extrapolateRight: "clamp" });
  const bgScale = interpolate(frame, [0, durationFrames], [1.02, 1.08], { extrapolateRight: "clamp" });

  const highlightProgress = interpolate(frame, [28, 86], [0, 100], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.quad),
  });

  const idx = excerpt.toLowerCase().indexOf(highlightPhrase.toLowerCase());
  const before = idx >= 0 ? excerpt.slice(0, idx) : excerpt;
  const target = idx >= 0 ? excerpt.slice(idx, idx + highlightPhrase.length) : "";
  const after = idx >= 0 ? excerpt.slice(idx + highlightPhrase.length) : "";

  const src = mediaFile ? staticFile(mediaFile) : null;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg, overflow: "hidden" }}>
      {/* Live atmospheric background footage underneath the clipping */}
      {src && (
        <AbsoluteFill
          style={{
            transform: `scale(${bgScale})`,
            filter: "brightness(0.28) contrast(1.18) saturate(0.35) blur(3px)",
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

      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", padding: "60px 180px" }}>
        <div
          style={{
            width: "100%",
            maxWidth: 1120,
            backgroundColor: "#EAE1CE",
            color: THEME.paperInk,
            padding: "60px 76px",
            borderRadius: 2,
            boxShadow: "0 36px 95px rgba(0, 0, 0, 0.82), 0 4px 16px rgba(0,0,0,0.5)",
            opacity,
            transform: `scale(${scale}) rotate(${tilt}deg)`,
          }}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "baseline",
              borderBottom: "2px solid #2A2824",
              paddingBottom: 16,
              marginBottom: 24,
            }}
          >
            <span
              style={{
                fontFamily: THEME.fonts.serif,
                fontSize: 17,
                fontWeight: 700,
                letterSpacing: "0.05em",
                textTransform: "uppercase",
              }}
            >
              {publication}
            </span>
            <span style={{ fontFamily: THEME.fonts.sans, fontSize: 16, color: THEME.paperMuted }}>
              {author}
            </span>
          </div>

          <div
            style={{
              fontFamily: THEME.fonts.sans,
              fontSize: 17,
              fontWeight: 600,
              letterSpacing: "0.05em",
              color: THEME.paperMuted,
              marginBottom: 22,
              textTransform: "uppercase",
            }}
          >
            {docTitle}
          </div>

          <div
            style={{
              fontFamily: THEME.fonts.serif,
              fontSize: 38,
              lineHeight: 1.54,
              color: THEME.paperInk,
            }}
          >
            <span>{before}</span>
            {target && (
              <span
                style={{
                  background: `linear-gradient(90deg, rgba(226, 174, 48, 0.52) ${highlightProgress}%, transparent ${highlightProgress}%)`,
                  padding: "2px 4px",
                  borderRadius: 2,
                }}
              >
                {target}
              </span>
            )}
            <span>{after}</span>
          </div>
        </div>
      </AbsoluteFill>

      <EditorialFooter source={publication} />
    </AbsoluteFill>
  );
};
