import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { AtmosphereOverlay, EditorialFooter } from "../components/AtmosphereOverlay";
import { EASE_EDITORIAL, EditorialHeader } from "../components/MotionPrimitives";
import { THEME, useGenreTheme } from "../theme";

interface ChartPoint {
  year: string;
  value: number;
  label: string;
}

interface LineChartProps {
  title: string;
  headline?: string;
  subtitle?: string;
  annotation?: string;
  unit?: string;
  points: ChartPoint[];
  badge?: string;
  source?: string;
  durationFrames: number;
}

export const LineChartScene: React.FC<LineChartProps> = ({
  title,
  headline,
  subtitle,
  annotation,
  unit = "",
  points,
  source,
  durationFrames,
}) => {
  const frame = useCurrentFrame();
  const theme = useGenreTheme();

  const chartW = 1660;
  const chartH = 540;
  const axisX = 165;
  const plotL = 265;
  const plotR = 1225;
  const plotT = 72;
  const plotB = 450;

  const rawMax = Math.max(...points.map((p) => p.value), 10);
  let tickStep = 50;
  if (rawMax > 1000) tickStep = 500;
  else if (rawMax > 400) tickStep = 200;
  else if (rawMax > 160) tickStep = 100;
  const maxVal = Math.ceil(rawMax / tickStep) * tickStep;

  const ticks: number[] = [];
  for (let v = 0; v <= maxVal; v += tickStep) ticks.push(v);
  if (ticks.length > 6) {
    const step2 = tickStep * 2;
    ticks.length = 0;
    for (let v = 0; v <= maxVal; v += step2) ticks.push(v);
  }

  const coords = points.map((p, i) => {
    const x = plotL + (i / Math.max(1, points.length - 1)) * (plotR - plotL);
    const y = plotT + (1 - p.value / maxVal) * (plotB - plotT);
    return { ...p, x, y };
  });

  const numSegs = Math.max(1, coords.length - 1);
  const drawStart = 14;
  const drawEnd = Math.floor(durationFrames * 0.68);
  const totalDrawProg = interpolate(frame, [drawStart, drawEnd], [0, numSegs], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });

  const p0Op = interpolate(frame, [6, 18], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const noteProg = interpolate(frame, [drawEnd - 4, drawEnd + 14], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });

  // Active tip position along segmented polyline
  const segIdx = Math.min(numSegs - 1, Math.floor(totalDrawProg));
  const localT = Math.max(0, Math.min(1, totalDrawProg - segIdx));
  const tipX =
    coords.length > 1
      ? interpolate(localT, [0, 1], [coords[segIdx].x, coords[segIdx + 1].x])
      : coords[0]?.x || plotL;
  const tipY =
    coords.length > 1
      ? interpolate(localT, [0, 1], [coords[segIdx].y, coords[segIdx + 1].y])
      : coords[0]?.y || plotB;

  // Build SVG polyline & closed area polygon paths
  const linePath = coords.map((c, idx) => `${idx === 0 ? "M" : "L"} ${c.x} ${c.y}`).join(" ");
  const areaPath =
    coords.length > 0
      ? `${linePath} L ${coords[coords.length - 1].x} ${plotB} L ${coords[0].x} ${plotB} Z`
      : "";

  const displayHeadline = headline || title || "Observed Metric Progression";
  const displaySubtitle = subtitle || "";
  const displayAnnotation = annotation || "Peak threshold";
  const lastCoord = coords[coords.length - 1];

  return (
    <AbsoluteFill style={{ backgroundColor: theme.bgDeep, overflow: "hidden" }}>
      <AtmosphereOverlay vignetteOpacity={0.56} />

      <EditorialHeader
        kicker="EMPIRICAL DATA · FIGURE 02"
        headline={displayHeadline}
        subtitle={displaySubtitle}
        top={64}
        left={120}
        right={120}
      />

      {/* Plot centered cleanly between y=250 and y=790 (never clips header or bottom subtitles) */}
      <div style={{ position: "absolute", top: 248, left: 120, right: 120 }}>
        <svg width={chartW} height={chartH} viewBox={`0 0 ${chartW} ${chartH}`}>
          <defs>
            <linearGradient id="chartAreaGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={theme.danger} stopOpacity="0.34" />
              <stop offset="55%" stopColor={theme.accent} stopOpacity="0.14" />
              <stop offset="100%" stopColor={theme.accent} stopOpacity="0.01" />
            </linearGradient>
            <linearGradient id="chartStrokeGrad" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stopColor={theme.accent} />
              <stop offset="68%" stopColor={theme.accent} />
              <stop offset="100%" stopColor={theme.danger} />
            </linearGradient>
            <clipPath id="revealClip">
              <rect x={0} y={0} width={Math.max(plotL, tipX + 2)} height={chartH} />
            </clipPath>
          </defs>

          {/* Horizontal Gridlines & Tabular Y-Axis Ticks */}
          {ticks.map((tick) => {
            const y = plotT + (1 - tick / maxVal) * (plotB - plotT);
            return (
              <g key={tick}>
                <line
                  x1={axisX + 20}
                  y1={y}
                  x2={plotR + 70}
                  y2={y}
                  stroke={tick === 0 ? theme.ruleStrong : "rgba(240, 236, 227, 0.09)"}
                  strokeWidth={tick === 0 ? 1.5 : 1}
                />
                <text
                  x={axisX}
                  y={y + 5}
                  textAnchor="end"
                  fill={theme.muted}
                  fontFamily={THEME.fonts.mono}
                  fontSize="15"
                >
                  {tick.toLocaleString("en-US")}
                  {unit}
                </text>
              </g>
            );
          })}

          {/* Animated Gradient Area Fill under Curve */}
          {areaPath && totalDrawProg > 0.01 && (
            <path d={areaPath} fill="url(#chartAreaGrad)" clipPath="url(#revealClip)" />
          )}

          {/* Smooth Continuous Line */}
          {linePath && totalDrawProg > 0.01 && (
            <path
              d={linePath}
              fill="none"
              stroke="url(#chartStrokeGrad)"
              strokeWidth="4.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              clipPath="url(#revealClip)"
            />
          )}

          {/* Vertical Drop Hairlines & Revealed Data Nodes */}
          {coords.map((c, idx) => {
            const visible = idx === 0 ? p0Op > 0.05 : totalDrawProg >= idx - 0.03;
            if (!visible) return null;
            const isLast = idx === coords.length - 1;
            const isFirst = idx === 0;
            const labelY = c.y > plotT + 46 ? c.y - 22 : c.y + 38;
            return (
              <g key={`pt-${c.year}`} opacity={isFirst ? p0Op : 1}>
                <line
                  x1={c.x}
                  y1={c.y + 10}
                  x2={c.x}
                  y2={plotB}
                  stroke={isLast ? "rgba(217, 83, 79, 0.35)" : "rgba(240, 236, 227, 0.14)"}
                  strokeWidth="1"
                  strokeDasharray="3 5"
                />
                <circle
                  cx={c.x}
                  cy={c.y}
                  r={isLast ? 8.5 : 7}
                  fill={isLast ? theme.danger : theme.bgDeep}
                  stroke={isLast ? theme.text : theme.accent}
                  strokeWidth={isLast ? 2.5 : 3}
                />
                <text
                  x={isLast ? c.x - 16 : c.x}
                  y={labelY}
                  textAnchor="middle"
                  fill={isLast ? "#FCA5A5" : isFirst ? theme.text : theme.accent}
                  fontFamily={THEME.fonts.serif}
                  fontSize={isLast ? "34" : "28"}
                  fontWeight="600"
                >
                  {c.label}
                </text>
                <text
                  x={c.x}
                  y={plotB + 38}
                  textAnchor="middle"
                  fill={isLast ? theme.text : theme.muted}
                  fontFamily={THEME.fonts.mono}
                  fontSize="16"
                  fontWeight={isLast ? "700" : "500"}
                >
                  {c.year}
                </text>
              </g>
            );
          })}

          {/* Live Tracer Head during Drawing */}
          {totalDrawProg > 0.02 && totalDrawProg < numSegs - 0.01 && (
            <g>
              <circle cx={tipX} cy={tipY} r="13" fill={theme.accent} opacity={0.22} />
              <circle cx={tipX} cy={tipY} r="5.5" fill={theme.text} />
            </g>
          )}

          {/* Editorial Right-Side Callout Badge on Peak Point */}
          {lastCoord && totalDrawProg >= numSegs - 0.03 && (
            <g opacity={noteProg} transform={`translate(${(1 - noteProg) * 14}, 0)`}>
              <line
                x1={lastCoord.x + 14}
                y1={lastCoord.y + 4}
                x2={lastCoord.x + 76}
                y2={lastCoord.y + 18}
                stroke={theme.danger}
                strokeWidth="1.5"
              />
              <rect
                x={lastCoord.x + 76}
                y={lastCoord.y - 16}
                width={290}
                height={68}
                rx={6}
                fill="rgba(12, 16, 26, 0.92)"
                stroke="rgba(217, 83, 79, 0.55)"
                strokeWidth="1.2"
              />
              <text
                x={lastCoord.x + 94}
                y={lastCoord.y + 12}
                fill="#FCA5A5"
                fontFamily={THEME.fonts.mono}
                fontSize="12"
                fontWeight="700"
                letterSpacing="1.6"
              >
                EXTREME THRESHOLD
              </text>
              <text
                x={lastCoord.x + 94}
                y={lastCoord.y + 36}
                fill={theme.text}
                fontFamily={THEME.fonts.sans}
                fontSize="17"
                fontWeight="600"
              >
                {displayAnnotation}
              </text>
            </g>
          )}
        </svg>
      </div>

      <EditorialFooter source={source} />
    </AbsoluteFill>
  );
};
