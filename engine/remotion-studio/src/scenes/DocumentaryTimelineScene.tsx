import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { AtmosphereOverlay, EditorialFooter } from "../components/AtmosphereOverlay";
import { EASE_EDITORIAL, EditorialHeader, MaskedReveal } from "../components/MotionPrimitives";
import { THEME, useGenreTheme } from "../theme";

interface Milestone {
  marker: string;
  value: string;
  note?: string;
}

interface DocumentaryTimelineProps {
  title: string;
  subtitle?: string;
  milestones: Milestone[];
  source?: string;
  durationFrames: number;
}

export const DocumentaryTimelineScene: React.FC<DocumentaryTimelineProps> = ({
  title,
  subtitle,
  milestones,
  source,
  durationFrames,
}) => {
  const frame = useCurrentFrame();
  const theme = useGenreTheme();

  const startX = 290;
  const endX = 1630;
  const lineY = 535;

  const axisProg = interpolate(frame, [10, Math.floor(durationFrames * 0.64)], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });

  const count = Math.max(2, milestones.length);
  const nodes = milestones.map((m, idx) => {
    const frac = idx / (count - 1);
    return {
      ...m,
      x: startX + frac * (endX - startX),
      revealFrac: frac * 0.82,
      isLast: idx === count - 1,
    };
  });

  const curLineX = interpolate(axisProg, [0, 1], [startX, endX]);

  // Architectural tick marks along axis
  const tickCount = 24;
  const rulerTicks = Array.from({ length: tickCount + 1 }, (_, i) => startX + (i / tickCount) * (endX - startX));

  return (
    <AbsoluteFill style={{ backgroundColor: theme.bgDeep, overflow: "hidden" }}>
      <AtmosphereOverlay vignetteOpacity={0.58} />

      <EditorialHeader
        kicker="HISTORICAL CHRONOLOGY · FIGURE 04"
        headline={title}
        subtitle={subtitle}
        top={72}
        left={120}
        right={120}
      />

      {/* Precision Chronology Spine */}
      <svg width="1920" height="1080" style={{ position: "absolute", inset: 0 }}>
        <defs>
          <linearGradient id="timelineSpine" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor={theme.accent} />
            <stop offset="72%" stopColor={theme.accent} />
            <stop offset="100%" stopColor={theme.danger} />
          </linearGradient>
        </defs>

        {/* Base subtle ruler & fine ticks */}
        <line x1={startX - 40} y1={lineY} x2={endX + 40} y2={lineY} stroke={theme.rule} strokeWidth="1.5" />
        {rulerTicks.map((tx, i) => (
          <line
            key={i}
            x1={tx}
            y1={lineY - (i % 4 === 0 ? 8 : 4)}
            x2={tx}
            y2={lineY + (i % 4 === 0 ? 8 : 4)}
            stroke="rgba(240, 236, 227, 0.16)"
            strokeWidth="1"
          />
        ))}

        {/* Active animated spine */}
        <line x1={startX} y1={lineY} x2={curLineX} y2={lineY} stroke="url(#timelineSpine)" strokeWidth="3.5" />

        {/* Node Stems & Circular Anchors */}
        {nodes.map((n) => {
          const active = axisProg >= n.revealFrac;
          if (!active) return null;
          const nodeColor = n.isLast ? theme.danger : theme.accent;
          return (
            <g key={n.marker}>
              <line x1={n.x} y1={lineY - 46} x2={n.x} y2={lineY + 34} stroke={nodeColor} strokeWidth="1.5" opacity={0.7} />
              {n.isLast && <circle cx={n.x} cy={lineY} r="18" fill={nodeColor} opacity={0.18} />}
              <circle
                cx={n.x}
                cy={lineY}
                r="8.5"
                fill={n.isLast ? theme.danger : theme.bgDeep}
                stroke={n.isLast ? theme.text : theme.accent}
                strokeWidth="3"
              />
            </g>
          );
        })}
      </svg>

      {/* Milestone Text Lockups & Glass Context Cards (y=360..710, zero collision with subtitles) */}
      {nodes.map((n) => {
        const triggerFrame = 10 + n.revealFrac * Math.floor(durationFrames * 0.64);
        const cardOp = interpolate(frame, [triggerFrame, triggerFrame + 16], [0, 1], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
          easing: EASE_EDITORIAL,
        });
        const cardY = interpolate(frame, [triggerFrame, triggerFrame + 18], [14, 0], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
          easing: EASE_EDITORIAL,
        });
        const nodeColor = n.isLast ? "#FCA5A5" : theme.accent;

        return (
          <React.Fragment key={n.marker}>
            {/* Year Pill + Milestone Serif Headline above Axis */}
            <div
              style={{
                position: "absolute",
                left: n.x - 195,
                top: lineY - 172,
                width: 390,
                textAlign: "center",
                opacity: cardOp,
                transform: `translateY(${cardY}px)`,
              }}
            >
              <div
                style={{
                  display: "inline-block",
                  padding: "4px 14px",
                  borderRadius: 4,
                  border: `1px solid ${n.isLast ? "rgba(217,83,79,0.5)" : "rgba(224,164,58,0.45)"}`,
                  backgroundColor: "rgba(12, 16, 26, 0.85)",
                  fontFamily: THEME.fonts.mono,
                  fontSize: 15,
                  fontWeight: 700,
                  letterSpacing: "0.22em",
                  color: nodeColor,
                  marginBottom: 14,
                }}
              >
                {n.marker}
              </div>

              <MaskedReveal delay={Math.round(triggerFrame)} duration={18} distance={95}>
                <div
                  style={{
                    fontFamily: THEME.fonts.serif,
                    fontSize: 42,
                    fontWeight: 600,
                    color: theme.text,
                    lineHeight: 1.12,
                    letterSpacing: "-0.015em",
                  }}
                >
                  {n.value}
                </div>
              </MaskedReveal>
            </div>

            {/* Clean Glass Note Card below Axis */}
            {n.note && (
              <div
                style={{
                  position: "absolute",
                  left: n.x - 165,
                  top: lineY + 42,
                  width: 330,
                  padding: "14px 18px",
                  backgroundColor: "rgba(11, 15, 24, 0.82)",
                  border: `1px solid ${THEME.glassBorder}`,
                  borderRadius: 6,
                  textAlign: "center",
                  fontFamily: THEME.fonts.sans,
                  fontSize: 18,
                  fontWeight: 500,
                  lineHeight: 1.38,
                  color: "rgba(240, 236, 227, 0.85)",
                  opacity: cardOp,
                  transform: `translateY(${cardY}px)`,
                }}
              >
                {n.note}
              </div>
            )}
          </React.Fragment>
        );
      })}

      <EditorialFooter source={source} />
    </AbsoluteFill>
  );
};
