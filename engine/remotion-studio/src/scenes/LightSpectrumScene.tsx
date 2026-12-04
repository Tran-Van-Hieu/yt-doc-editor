import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { AtmosphereOverlay, EditorialFooter } from "../components/AtmosphereOverlay";
import { EASE_EDITORIAL, EditorialHeader } from "../components/MotionPrimitives";
import { THEME, useGenreTheme } from "../theme";

interface LightSpectrumProps {
  durationFrames: number;
  sourceLabel?: string;
}

export const LightSpectrumScene: React.FC<LightSpectrumProps> = ({
  durationFrames,
  sourceLabel = "OPTICAL ABSORPTION · NOAA",
}) => {
  const frame = useCurrentFrame();
  const theme = useGenreTheme();

  const surfaceY = 325;
  const maxDepthY = 855; // Safe above CapCut bottom subtitle track

  const incidentProg = interpolate(frame, [4, 22], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });
  const splitProg = interpolate(frame, [20, Math.floor(durationFrames * 0.72)], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });
  const calloutProg = interpolate(
    frame,
    [Math.floor(durationFrames * 0.48), Math.floor(durationFrames * 0.68)],
    [0, 1],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: EASE_EDITORIAL }
  );

  const originX = 1010;
  const rays = [
    { name: "RED", nm: "650 nm", depth: "15 m", color: "#EF4444", colX: 540, endY: 418 },
    { name: "ORANGE", nm: "600 nm", depth: "30 m", color: "#F97316", colX: 735, endY: 486 },
    { name: "YELLOW", nm: "580 nm", depth: "60 m", color: "#EAB308", colX: 930, endY: 576 },
    { name: "GREEN", nm: "520 nm", depth: "120 m", color: "#22C55E", colX: 1125, endY: 695 },
    { name: "BLUE", nm: "470 nm", depth: "200 m+", color: "#38BDF8", colX: 1320, endY: 838 },
  ];

  const depthTicks = [
    { label: "0 m", y: surfaceY },
    { label: "15 m", y: 418, highlight: true },
    { label: "50 m", y: 545 },
    { label: "100 m", y: 660 },
    { label: "200 m", y: 815 },
  ];

  // Subtle surface wave shimmer
  const waveShift = Math.sin(frame * 0.08) * 3;
  const wavePath = `M 120 ${surfaceY} Q 540 ${surfaceY - 4 + waveShift} 960 ${surfaceY} T 1800 ${surfaceY}`;

  return (
    <AbsoluteFill style={{ backgroundColor: theme.bgDeep, overflow: "hidden" }}>
      {/* Editorial Ocean Column Wash */}
      <div
        style={{
          position: "absolute",
          top: surfaceY,
          left: 120,
          right: 120,
          height: maxDepthY - surfaceY,
          background:
            "linear-gradient(180deg, rgba(28, 96, 152, 0.34) 0%, rgba(12, 48, 92, 0.24) 45%, rgba(5, 16, 36, 0.42) 100%)",
          borderLeft: `1px solid ${theme.rule}`,
          borderRight: `1px solid ${theme.rule}`,
        }}
      />

      <AtmosphereOverlay vignetteOpacity={0.62} />

      <EditorialHeader
        kicker="PHOTOPHYSICS · WATER COLUMN ATTENUATION"
        headline="Sunlight Extinction Beneath the Surface"
        subtitle="Long-wavelength red photons are absorbed in the top 15 meters; only blue wavelengths reach the twilight zone"
        top={58}
        left={120}
        right={120}
      />

      <svg width={1920} height={1080} viewBox="0 0 1920 1080" style={{ position: "absolute", inset: 0 }}>
        <defs>
          {rays.map((ray) => (
            <linearGradient key={`grad-${ray.name}`} id={`beam-${ray.name}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={ray.color} stopOpacity="0.62" />
              <stop offset="55%" stopColor={ray.color} stopOpacity="0.22" />
              <stop offset="100%" stopColor={ray.color} stopOpacity="0.0" />
            </linearGradient>
          ))}
          <linearGradient id="sunIncident" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#FFFBEB" stopOpacity="0.1" />
            <stop offset="100%" stopColor="#FFFBEB" stopOpacity="0.95" />
          </linearGradient>
        </defs>

        {/* Horizontal Depth Ruler Ticks */}
        {depthTicks.map((t) => (
          <g key={t.label}>
            <line
              x1={235}
              y1={t.y}
              x2={1798}
              y2={t.y}
              stroke={t.highlight ? "rgba(239, 68, 68, 0.35)" : "rgba(240, 236, 227, 0.10)"}
              strokeWidth={t.highlight ? 1.2 : 1}
              strokeDasharray={t.y === surfaceY ? undefined : "4 7"}
            />
            <text
              x={216}
              y={t.y + 5}
              textAnchor="end"
              fill={t.highlight ? "#FCA5A5" : theme.muted}
              fontFamily={THEME.fonts.mono}
              fontSize="14"
              fontWeight={t.highlight ? "700" : "500"}
            >
              {t.label}
            </text>
          </g>
        ))}

        {/* Air-Water Horizon Wave */}
        <path d={wavePath} fill="none" stroke="rgba(147, 197, 253, 0.72)" strokeWidth="2" />

        {/* Sunlight Source Indicator */}
        <g opacity={incidentProg}>
          <circle cx={originX - 80} cy={222} r="10" fill="#FFFBEB" />
          <line
            x1={originX - 80}
            y1={236}
            x2={originX - 80}
            y2={interpolate(incidentProg, [0, 1], [236, surfaceY])}
            stroke="url(#sunIncident)"
            strokeWidth="5"
            strokeLinecap="round"
          />
          <text
            x={originX - 58}
            y={264}
            fill="rgba(255, 251, 235, 0.85)"
            fontFamily={THEME.fonts.mono}
            fontSize="13"
            fontWeight="500"
            letterSpacing="2"
          >
            FULL SOLAR SPECTRUM
          </text>
        </g>

        {/* 5 Beer-Lambert Exponential Spectrum Columns */}
        {rays.map((ray) => {
          const curY = interpolate(splitProg, [0, 1], [surfaceY, ray.endY]);
          const shaftH = Math.max(0, curY - surfaceY);
          const pillOp = interpolate(splitProg, [0.1, 0.35], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          });
          const endOp = interpolate(splitProg, [0.7, 1], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          });

          return (
            <g key={ray.name}>
              {/* Luminous vertical beam column */}
              {shaftH > 4 && (
                <rect
                  x={ray.colX - 24}
                  y={surfaceY}
                  width={48}
                  height={shaftH}
                  fill={`url(#beam-${ray.name})`}
                  rx={3}
                />
              )}
              {/* Crisp core spine */}
              {shaftH > 2 && (
                <line
                  x1={ray.colX}
                  y1={surfaceY}
                  x2={ray.colX}
                  y2={curY}
                  stroke={ray.color}
                  strokeWidth="3.5"
                  strokeLinecap="round"
                  opacity={0.92}
                />
              )}

              {/* Above-water wavelength header pill */}
              <g opacity={pillOp}>
                <text
                  x={ray.colX}
                  y={surfaceY - 30}
                  textAnchor="middle"
                  fill={ray.color}
                  fontFamily={THEME.fonts.mono}
                  fontSize="13"
                  fontWeight="700"
                  letterSpacing="1.6"
                >
                  {ray.name}
                </text>
                <text
                  x={ray.colX}
                  y={surfaceY - 12}
                  textAnchor="middle"
                  fill={theme.muted}
                  fontFamily={THEME.fonts.mono}
                  fontSize="12"
                >
                  {ray.nm}
                </text>
              </g>

              {/* Extinction endpoint badge */}
              <g opacity={endOp}>
                <circle cx={ray.colX} cy={ray.endY} r="4.5" fill={theme.bgDeep} stroke={ray.color} strokeWidth="2.5" />
                <text
                  x={ray.colX}
                  y={ray.endY + 24}
                  textAnchor="middle"
                  fill="rgba(240, 236, 227, 0.85)"
                  fontFamily={THEME.fonts.mono}
                  fontSize="13"
                  fontWeight="500"
                >
                  {ray.depth}
                </text>
              </g>
            </g>
          );
        })}

        {/* Editorial Callout Box for 15 m Red Absorption */}
        <g opacity={calloutProg} transform={`translate(0, ${(1 - calloutProg) * 10})`}>
          <line x1={510} y1={418} x2={380} y2={418} stroke="#EF4444" strokeWidth="1.5" />
          <line x1={380} y1={418} x2={380} y2={530} stroke="#EF4444" strokeWidth="1.5" />
          <circle cx={510} cy={418} r="4" fill="#EF4444" />

          <rect
            x={250}
            y={530}
            width={245}
            height={112}
            rx={6}
            fill="rgba(12, 16, 26, 0.90)"
            stroke="rgba(239, 68, 68, 0.55)"
            strokeWidth="1.2"
          />
          <text
            x={270}
            y={562}
            fill="#FCA5A5"
            fontFamily={THEME.fonts.mono}
            fontSize="12"
            fontWeight="700"
            letterSpacing="1.6"
          >
            OPTICAL CUTOFF · 15 M
          </text>
          <text x={270} y={594} fill={theme.text} fontFamily={THEME.fonts.serif} fontSize="22" fontWeight="500">
            Red vanishes first
          </text>
          <text x={270} y={620} fill={theme.muted} fontFamily={THEME.fonts.sans} fontSize="14">
            Deep crimson skin turns pitch black
          </text>
        </g>
      </svg>

      <EditorialFooter source={sourceLabel} />
    </AbsoluteFill>
  );
};
