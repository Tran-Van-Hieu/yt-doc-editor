import React from "react";
import { AbsoluteFill, Img, OffthreadVideo, interpolate, staticFile, useCurrentFrame } from "remotion";
import { AtmosphereOverlay } from "../components/AtmosphereOverlay";
import { THEME } from "../theme";

interface DocumentaryLocationProps {
  mediaFile?: string | null;
  mediaType?: "video" | "image" | null;
  durationFrames: number;
  location: string;
  dateLabel?: string;
}

export const DocumentaryLocationScene: React.FC<DocumentaryLocationProps> = ({
  mediaFile,
  mediaType,
  durationFrames,
  location,
  dateLabel,
}) => {
  const frame = useCurrentFrame();
  const scale = interpolate(frame, [0, durationFrames], [1.0, 1.06], { extrapolateRight: "clamp" });
  const panX = interpolate(frame, [0, durationFrames], [-4, 4], { extrapolateRight: "clamp" });

  // Typewriter reveal over frames 10..42
  const visibleLocChars = Math.floor(
    interpolate(frame, [10, 34], [0, location.length], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })
  );
  const visibleDateChars = dateLabel
    ? Math.floor(interpolate(frame, [26, 46], [0, dateLabel.length], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }))
    : 0;
  const cursorVisible = frame < 60 && Math.floor(frame / 6) % 2 === 0;
  const stampOpacity = interpolate(frame, [8, 16, durationFrames - 8, durationFrames], [0, 1, 1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const src = mediaFile ? staticFile(mediaFile) : null;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg, overflow: "hidden" }}>
      {src && (
        <AbsoluteFill
          style={{
            transform: `scale(${scale}) translateX(${panX}px)`,
            filter: "brightness(0.72) contrast(1.14) saturate(0.62)",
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
            "linear-gradient(180deg, rgba(14,15,18,0.22) 0%, rgba(14,15,18,0.08) 55%, rgba(14,15,18,0.62) 100%)",
        }}
      />

      <AtmosphereOverlay vignetteOpacity={0.62} />

      {/* Subtle 2.35:1 cinema letterbox bars */}
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 48, backgroundColor: "#07080A" }} />
      <div style={{ position: "absolute", bottom: 0, left: 0, right: 0, height: 48, backgroundColor: "#07080A" }} />

      {/* Documentary Location & Date Chyron */}
      <div
        style={{
          position: "absolute",
          bottom: 86,
          left: 96,
          opacity: stampOpacity,
          borderLeft: `3px solid ${THEME.accent}`,
          paddingLeft: 18,
        }}
      >
        <div
          style={{
            fontFamily: THEME.fonts.mono,
            fontSize: 22,
            fontWeight: 700,
            letterSpacing: "0.22em",
            color: THEME.text,
            textShadow: "0 2px 12px rgba(0,0,0,0.85)",
          }}
        >
          {location.slice(0, visibleLocChars)}
          {visibleLocChars < location.length && cursorVisible ? "_" : ""}
        </div>
        {dateLabel && (
          <div
            style={{
              fontFamily: THEME.fonts.mono,
              fontSize: 16,
              letterSpacing: "0.18em",
              color: THEME.accent,
              marginTop: 6,
              textShadow: "0 2px 10px rgba(0,0,0,0.85)",
            }}
          >
            {dateLabel.slice(0, visibleDateChars)}
            {visibleLocChars >= location.length && cursorVisible ? "_" : ""}
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
