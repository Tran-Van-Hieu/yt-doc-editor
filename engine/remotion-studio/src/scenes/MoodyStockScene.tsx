import React from "react";
import { AbsoluteFill, Img, OffthreadVideo, interpolate, staticFile, useCurrentFrame } from "remotion";
import { AtmosphereOverlay } from "../components/AtmosphereOverlay";
import { THEME } from "../theme";

interface MoodyStockProps {
  mediaFile?: string | null;
  mediaType?: "video" | "image" | null;
  durationFrames: number;
  cornerTag?: string;
  zoomDirection?: "in" | "out";
}

export const MoodyStockScene: React.FC<MoodyStockProps> = ({
  mediaFile,
  mediaType,
  durationFrames,
  cornerTag,
  zoomDirection = "in",
}) => {
  const frame = useCurrentFrame();
  const scale =
    zoomDirection === "in"
      ? interpolate(frame, [0, durationFrames], [1.0, 1.065], { extrapolateRight: "clamp" })
      : interpolate(frame, [0, durationFrames], [1.07, 1.005], { extrapolateRight: "clamp" });

  const panX = interpolate(frame, [0, durationFrames], zoomDirection === "in" ? [-5, 5] : [5, -5], {
    extrapolateRight: "clamp",
  });

  const tagOpacity = interpolate(frame, [8, 20, durationFrames - 8, durationFrames], [0, 0.88, 0.88, 0], {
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
            filter: "brightness(0.68) contrast(1.12) saturate(0.58)",
          }}
        >
          {mediaType === "image" ? (
            <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          ) : (
            <OffthreadVideo
              src={src}
              muted
              style={{ width: "100%", height: "100%", objectFit: "cover" }}
            />
          )}
        </AbsoluteFill>
      )}

      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(17,18,21,0.28) 0%, rgba(17,18,21,0.10) 50%, rgba(17,18,21,0.42) 100%)",
        }}
      />

      <AtmosphereOverlay vignetteOpacity={0.62} />

      {cornerTag && (
        <div
          style={{
            position: "absolute",
            top: 56,
            left: 84,
            opacity: tagOpacity,
            borderLeft: `2px solid ${THEME.accent}`,
            paddingLeft: 14,
            fontFamily: THEME.fonts.sans,
            fontSize: 15,
            fontWeight: 500,
            letterSpacing: "0.14em",
            color: THEME.text,
            textShadow: "0 2px 10px rgba(0,0,0,0.75)",
          }}
        >
          {cornerTag}
        </div>
      )}
    </AbsoluteFill>
  );
};
