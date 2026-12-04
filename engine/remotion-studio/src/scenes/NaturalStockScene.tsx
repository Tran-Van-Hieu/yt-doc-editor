import React from "react";
import { AbsoluteFill, Img, OffthreadVideo, interpolate, staticFile, useCurrentFrame } from "remotion";
import { THEME } from "../theme";

interface NaturalStockProps {
  mediaFile?: string | null;
  mediaType?: "video" | "image" | null;
  durationFrames: number;
  sourceLabel?: string;
  bottomLabel?: string;
  zoomDirection?: "in" | "out";
}

export const NaturalStockScene: React.FC<NaturalStockProps> = ({
  mediaFile,
  mediaType,
  durationFrames,
  sourceLabel,
  bottomLabel,
  zoomDirection = "in",
}) => {
  const frame = useCurrentFrame();
  const scale =
    zoomDirection === "in"
      ? interpolate(frame, [0, durationFrames], [1.0, 1.045], { extrapolateRight: "clamp" })
      : interpolate(frame, [0, durationFrames], [1.05, 1.005], { extrapolateRight: "clamp" });

  const labelOpacity = interpolate(frame, [8, 20, durationFrames - 8, durationFrames], [0, 1, 1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const src = mediaFile ? staticFile(mediaFile) : null;

  return (
    <AbsoluteFill style={{ backgroundColor: "#06101B", overflow: "hidden" }}>
      {src && (
        <AbsoluteFill
          style={{
            transform: `scale(${scale})`,
            filter: "brightness(0.95) contrast(1.06) saturate(1.08)",
          }}
        >
          {mediaType === "image" ? (
            <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          ) : (
            <OffthreadVideo src={src} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          )}
        </AbsoluteFill>
      )}

      {/* Very gentle edge protection only when labels are shown */}
      {(sourceLabel || bottomLabel) && (
        <AbsoluteFill
          style={{
            background:
              "linear-gradient(180deg, rgba(4,10,18,0.34) 0%, rgba(4,10,18,0) 24%, rgba(4,10,18,0) 72%, rgba(4,10,18,0.58) 100%)",
          }}
        />
      )}

      {sourceLabel && (
        <div
          style={{
            position: "absolute",
            top: 42,
            left: 56,
            fontFamily: THEME.fonts.sans,
            fontSize: 14,
            fontWeight: 600,
            letterSpacing: "0.14em",
            color: "rgba(255, 255, 255, 0.68)",
            textTransform: "uppercase",
            textShadow: "0 2px 8px rgba(0,0,0,0.65)",
          }}
        >
          {sourceLabel}
        </div>
      )}

      {bottomLabel && (
        <div
          style={{
            position: "absolute",
            bottom: 54,
            left: 64,
            opacity: labelOpacity,
            fontFamily: THEME.fonts.sans,
            fontSize: 22,
            fontWeight: 700,
            letterSpacing: "0.14em",
            color: "#FFFFFF",
            textTransform: "uppercase",
            textShadow: "0 2px 14px rgba(0,0,0,0.8)",
          }}
        >
          {bottomLabel}
        </div>
      )}
    </AbsoluteFill>
  );
};
