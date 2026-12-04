import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from "remotion";
import { AtmosphereOverlay, EditorialFooter } from "../components/AtmosphereOverlay";
import { THEME } from "../theme";

interface ResearchDocProps {
  caseId: string;
  author: string;
  docTitle: string;
  excerpt: string;
  highlightPhrase: string;
  durationFrames: number;
}

export const ResearchDocumentCard: React.FC<ResearchDocProps> = ({
  author,
  docTitle,
  excerpt,
  highlightPhrase,
  durationFrames,
}) => {
  const frame = useCurrentFrame();

  const opacity = interpolate(frame, [0, 14], [0, 1], { extrapolateRight: "clamp" });
  const scale = interpolate(frame, [0, durationFrames], [0.985, 1.02], { extrapolateRight: "clamp" });
  const tilt = interpolate(frame, [0, durationFrames], [-0.7, 0.25], { extrapolateRight: "clamp" });

  // Natural highlighter marker sweep
  const highlightProgress = interpolate(frame, [28, 86], [0, 100], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.quad),
  });

  const idx = excerpt.toLowerCase().indexOf(highlightPhrase.toLowerCase());
  const before = idx >= 0 ? excerpt.slice(0, idx) : excerpt;
  const target = idx >= 0 ? excerpt.slice(idx, idx + highlightPhrase.length) : "";
  const after = idx >= 0 ? excerpt.slice(idx + highlightPhrase.length) : "";

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg }}>
      <AtmosphereOverlay vignetteOpacity={0.72} />

      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", padding: "60px 180px" }}>
        {/* Authentic archival paper clipping on dark matte desk */}
        <div
          style={{
            width: "100%",
            maxWidth: 1120,
            backgroundColor: THEME.paper,
            color: THEME.paperInk,
            padding: "64px 78px",
            borderRadius: 2,
            boxShadow: "0 32px 80px rgba(0, 0, 0, 0.72), 0 4px 12px rgba(0,0,0,0.45)",
            opacity,
            transform: `scale(${scale}) rotate(${tilt}deg)`,
          }}
        >
          {/* Academic publication masthead */}
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "baseline",
              borderBottom: "2px solid #2A2824",
              paddingBottom: 16,
              marginBottom: 28,
            }}
          >
            <span
              style={{
                fontFamily: THEME.fonts.serif,
                fontSize: 18,
                fontWeight: 700,
                letterSpacing: "0.06em",
                textTransform: "uppercase",
                color: THEME.paperInk,
              }}
            >
              University of California, Irvine · Field Study
            </span>
            <span
              style={{
                fontFamily: THEME.fonts.sans,
                fontSize: 16,
                color: THEME.paperMuted,
              }}
            >
              {author}
            </span>
          </div>

          <div
            style={{
              fontFamily: THEME.fonts.sans,
              fontSize: 17,
              fontWeight: 600,
              letterSpacing: "0.06em",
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
              fontSize: 40,
              lineHeight: 1.54,
              color: THEME.paperInk,
            }}
          >
            <span>{before}</span>
            {target && (
              <span
                style={{
                  background: `linear-gradient(90deg, rgba(226, 174, 48, 0.48) ${highlightProgress}%, transparent ${highlightProgress}%)`,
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

      <EditorialFooter source="Gloria Mark, Department of Informatics, UC Irvine (2004–2023)" />
    </AbsoluteFill>
  );
};
