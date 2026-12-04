import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { AtmosphereOverlay, EditorialFooter } from "../components/AtmosphereOverlay";
import { THEME } from "../theme";

interface PsychDiagramProps {
  title: string;
  centerLabel: string;
  remainingPct: number;
  nodes: string[];
  durationFrames: number;
}

const toCleanLabel = (s: string) =>
  s.toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase());

export const PsychDiagramScene: React.FC<PsychDiagramProps> = ({
  nodes,
}) => {
  const frame = useCurrentFrame();

  const headerOpacity = interpolate(frame, [0, 14], [0, 1], { extrapolateRight: "clamp" });

  const cx = 960;
  const cy = 535;
  const centerR = 135;
  const outerRx = 470;
  const outerRy = 245;

  const nodePositions = nodes.map((label, i) => {
    const angle = -Math.PI / 2 + (i / nodes.length) * Math.PI * 2;
    const x = cx + Math.cos(angle) * outerRx;
    const y = cy + Math.sin(angle) * outerRy;
    // Arrow start/end along the radial vector
    const dx = x - cx;
    const dy = y - cy;
    const dist = Math.hypot(dx, dy);
    const ux = dx / dist;
    const uy = dy / dist;
    return {
      label: toCleanLabel(label),
      x,
      y,
      angle,
      startX: x - ux * 115,
      startY: y - uy * 36,
      endX: cx + ux * (centerR + 18),
      endY: cy + uy * (centerR + 18),
    };
  });

  return (
    <AbsoluteFill style={{ backgroundColor: THEME.bg }}>
      <AtmosphereOverlay vignetteOpacity={0.58} />

      <div
        style={{
          position: "absolute",
          top: 90,
          left: 140,
          right: 140,
          opacity: headerOpacity,
        }}
      >
        <div
          style={{
            fontFamily: THEME.fonts.serif,
            fontSize: 48,
            fontWeight: 400,
            color: THEME.text,
            marginBottom: 8,
          }}
        >
          Why Background Tasks Drain Your Focus
        </div>
        <div style={{ fontFamily: THEME.fonts.sans, fontSize: 20, color: THEME.muted }}>
          Unfinished items remain active in working memory even after you move on
        </div>
        <div style={{ width: "100%", height: 1, backgroundColor: THEME.rule, marginTop: 22 }} />
      </div>

      {/* Delicate ink lines and arrowheads */}
      <svg width="1920" height="1080" style={{ position: "absolute", inset: 0 }}>
        <defs>
          <marker
            id="editorialArrow"
            markerWidth="8"
            markerHeight="8"
            refX="7"
            refY="4"
            orient="auto"
          >
            <path d="M0,1 L7,4 L0,7 Z" fill={THEME.accent} />
          </marker>
        </defs>

        {/* Central minimal editorial circle */}
        <circle
          cx={cx}
          cy={cy}
          r={centerR}
          fill={THEME.surface}
          stroke={THEME.accent}
          strokeWidth="2"
        />

        {nodePositions.map((n, idx) => {
          const lineProg = interpolate(frame, [14 + idx * 12, 28 + idx * 12], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          });
          if (lineProg <= 0.02) return null;
          const curX = interpolate(lineProg, [0, 1], [n.startX, n.endX]);
          const curY = interpolate(lineProg, [0, 1], [n.startY, n.endY]);
          return (
            <line
              key={n.label}
              x1={n.startX}
              y1={n.startY}
              x2={curX}
              y2={curY}
              stroke={THEME.accent}
              strokeWidth="1.75"
              strokeOpacity="0.72"
              markerEnd={lineProg > 0.85 ? "url(#editorialArrow)" : undefined}
            />
          );
        })}
      </svg>

      {/* Center Circle Label */}
      <div
        style={{
          position: "absolute",
          left: cx - centerR,
          top: cy - 42,
          width: centerR * 2,
          textAlign: "center",
        }}
      >
        <div
          style={{
            fontFamily: THEME.fonts.serif,
            fontSize: 30,
            fontWeight: 700,
            lineHeight: 1.2,
            color: THEME.text,
          }}
        >
          Working
          <br />
          Memory
        </div>
      </div>

      {/* Editorial floating note labels (no heavy SaaS cards or status pills) */}
      {nodePositions.map((n, idx) => {
        const op = interpolate(frame, [10 + idx * 12, 22 + idx * 12], [0, 1], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        });
        const yOff = interpolate(frame, [10 + idx * 12, 24 + idx * 12], [8, 0], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        });
        return (
          <div
            key={n.label}
            style={{
              position: "absolute",
              left: n.x - 140,
              top: n.y - 24,
              width: 280,
              textAlign: "center",
              opacity: op,
              transform: `translateY(${yOff}px)`,
              borderBottom: `1px solid ${THEME.ruleStrong}`,
              paddingBottom: 8,
            }}
          >
            <span
              style={{
                fontFamily: THEME.fonts.serif,
                fontSize: 25,
                color: THEME.text,
              }}
            >
              {n.label}
            </span>
          </div>
        );
      })}

      <EditorialFooter source="Bluma Zeigarnik (1927); Sophie Leroy, Attention Residue (2009)" />
    </AbsoluteFill>
  );
};
