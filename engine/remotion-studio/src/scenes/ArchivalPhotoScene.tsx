import React from "react";
import { AbsoluteFill, Img, OffthreadVideo, interpolate, staticFile, useCurrentFrame } from "remotion";
import { AtmosphereOverlay } from "../components/AtmosphereOverlay";
import { THEME } from "../theme";

interface ArchivalPhotoProps {
  mediaFile?: string | null;
  mediaType?: "video" | "image" | null;
  durationFrames: number;
  caption?: string;
  zoomDirection?: "in" | "out";
}

export const ArchivalPhotoScene: React.FC<ArchivalPhotoProps> = ({
  mediaFile,
  mediaType,
  durationFrames,
  caption,
  zoomDirection = "in",
}) => {
  const frame = useCurrentFrame();
  const scale =
    zoomDirection === "in"
      ? interpolate(frame, [0, durationFrames], [1.02, 1.11], { extrapolateRight: "clamp" })
      : interpolate(frame, [0, durationFrames], [1.11, 1.02], { extrapolateRight: "clamp" });

  const panY = interpolate(frame, [0, durationFrames], [8, -8], { extrapolateRight: "clamp" });
  const capOpacity = interpolate(frame, [10, 22, durationFrames - 8, durationFrames], [0, 0.92, 0.92, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const src = mediaFile ? staticFile(mediaFile) : null;

  return (
    <AbsoluteFill style={{ backgroundColor: "#0B0C0E", overflow: "hidden" }}>
      {src && (
        <AbsoluteFill
          style={{
            transform: `scale(${scale}) translateY(${panY}px)`,
            filter: "sepia(0.24) contrast(1.12) brightness(0.84) saturate(0.65)",
          }}
        >
          {mediaType === "video" ? (
            <OffthreadVideo src={src} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          ) : (
            <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          )}
        </AbsoluteFill>
      )}

      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(11,12,14,0.20) 0%, rgba(11,12,14,0.06) 55%, rgba(11,12,14,0.68) 100%)",
        }}
      />

      <AtmosphereOverlay vignetteOpacity={0.70} />

      {/* Cinema letterbox bars */}
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 48, backgroundColor: "#07080A" }} />
      <div style={{ position: "absolute", bottom: 0, left: 0, right: 0, height: 48, backgroundColor: "#07080A" }} />

      {caption && (
        <div
          style={{
            position: "absolute",
            bottom: 82,
            left: 96,
            opacity: capOpacity,
            borderLeft: `2px solid ${THEME.accent}`,
            paddingLeft: 14,
          }}
        >
          <div
            style={{
              fontFamily: THEME.fonts.serif,
              fontStyle: "italic",
              fontSize: 22,
              color: THEME.text,
              textShadow: "0 2px 12px rgba(0,0,0,0.85)",
            }}
          >
            {caption}
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};
