import React from "react";
import { AbsoluteFill, Img, OffthreadVideo, interpolate, staticFile, useCurrentFrame } from "remotion";
import { AtmosphereOverlay } from "../components/AtmosphereOverlay";
import { THEME } from "../theme";

interface DocumentarySplitProps {
  mediaFile?: string | null;
  mediaType?: "video" | "image" | null;
  secondaryMediaFile?: string | null;
  secondaryMediaType?: "video" | "image" | null;
  leftLabel?: string;
  rightLabel?: string;
  durationFrames: number;
}

export const DocumentarySplitScene: React.FC<DocumentarySplitProps> = ({
  mediaFile,
  mediaType,
  secondaryMediaFile,
  secondaryMediaType,
  leftLabel = "",
  rightLabel = "",
  durationFrames,
}) => {
  const frame = useCurrentFrame();
  const scaleLeft = interpolate(frame, [0, durationFrames], [1.01, 1.07], { extrapolateRight: "clamp" });
  const scaleRight = interpolate(frame, [0, durationFrames], [1.07, 1.01], { extrapolateRight: "clamp" });
  const labelOpacity = interpolate(frame, [10, 24, durationFrames - 8, durationFrames], [0, 1, 1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const leftSrc = mediaFile ? staticFile(mediaFile) : null;
  const rightSrc = secondaryMediaFile ? staticFile(secondaryMediaFile) : leftSrc;

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg, overflow: "hidden" }}>
      {/* Left Half */}
      <div style={{ position: "absolute", top: 0, bottom: 0, left: 0, width: "50%", overflow: "hidden" }}>
        {leftSrc && (
          <div
            style={{
              width: "100%",
              height: "100%",
              transform: `scale(${scaleLeft})`,
              filter: "brightness(0.68) contrast(1.14) saturate(0.55)",
            }}
          >
            {mediaType === "image" ? (
              <Img src={leftSrc} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
            ) : (
              <OffthreadVideo src={leftSrc} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
            )}
          </div>
        )}
      </div>

      {/* Right Half */}
      <div style={{ position: "absolute", top: 0, bottom: 0, right: 0, width: "50%", overflow: "hidden" }}>
        {rightSrc && (
          <div
            style={{
              width: "100%",
              height: "100%",
              transform: `scale(${scaleRight})`,
              filter: "brightness(0.66) contrast(1.16) saturate(0.42)",
            }}
          >
            {(secondaryMediaFile ? secondaryMediaType : mediaType) === "image" ? (
              <Img src={rightSrc} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
            ) : (
              <OffthreadVideo src={rightSrc} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
            )}
          </div>
        )}
      </div>

      {/* Gradient for crisp bottom labels */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(14,15,18,0.18) 0%, rgba(14,15,18,0.06) 55%, rgba(14,15,18,0.72) 100%)",
        }}
      />

      {/* Crisp vertical editorial divider */}
      <div
        style={{
          position: "absolute",
          top: 48,
          bottom: 48,
          left: "50%",
          width: 2,
          marginLeft: -1,
          backgroundColor: "rgba(235, 230, 220, 0.42)",
        }}
      />

      <AtmosphereOverlay vignetteOpacity={0.58} />

      {/* Cinema letterbox bars */}
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 48, backgroundColor: "#07080A" }} />
      <div style={{ position: "absolute", bottom: 0, left: 0, right: 0, height: 48, backgroundColor: "#07080A" }} />

      {leftLabel && (
        <div
          style={{
            position: "absolute",
            bottom: 84,
            left: 72,
            opacity: labelOpacity,
            borderLeft: `2px solid ${THEME.accent}`,
            paddingLeft: 14,
          }}
        >
          <div
            style={{
              fontFamily: THEME.fonts.serif,
              fontSize: 28,
              color: THEME.text,
              textShadow: "0 2px 12px rgba(0,0,0,0.85)",
            }}
          >
            {leftLabel}
          </div>
        </div>
      )}

      {rightLabel && (
        <div
          style={{
            position: "absolute",
            bottom: 84,
            left: "50%",
            marginLeft: 64,
            opacity: labelOpacity,
            borderLeft: `2px solid ${THEME.danger}`,
            paddingLeft: 14,
          }}
        >
          <div
            style={{
              fontFamily: THEME.fonts.serif,
              fontSize: 28,
              color: THEME.text,
              textShadow: "0 2px 12px rgba(0,0,0,0.85)",
            }}
          >
            {rightLabel}
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};
