import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { AtmosphereOverlay, EditorialFooter } from "../components/AtmosphereOverlay";
import { EASE_EDITORIAL, EditorialHeader } from "../components/MotionPrimitives";
import { THEME, useGenreTheme } from "../theme";

interface DepthCrossSectionProps {
  durationFrames: number;
  sourceLabel?: string;
  trenchName?: string;
  trenchDepthMeters?: number;
  compareName?: string;
  compareHeightMeters?: number;
}

export const DepthCrossSectionScene: React.FC<DepthCrossSectionProps> = ({
  durationFrames,
  sourceLabel = "SOURCE · GEBCO · NOAA",
  trenchName = "CHALLENGER DEEP",
  trenchDepthMeters = 10935,
  compareName = "MT. EVEREST",
  compareHeightMeters = 8849,
}) => {
  const frame = useCurrentFrame();
  const theme = useGenreTheme();

  // Sea level at y=250, floor 11,200 m mapped cleanly to y=855 (100% clear of CapCut subtitles)
  const seaY = 250;
  const maxAxisMeters = 11200;
  const pxPerMeter = (855 - seaY) / maxAxisMeters;
  const depthY = (m: number) => seaY + m * pxPerMeter;

  const trenchFloorY = depthY(trenchDepthMeters);
  const mountainH = compareHeightMeters * pxPerMeter;

  // Smooth descent of Himalayan silhouette until it rests on the trench floor
  const descProg = interpolate(frame, [24, Math.floor(durationFrames * 0.60)], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });
  const baseY = interpolate(descProg, [0, 1], [seaY + 55, trenchFloorY]);
  const peakY = baseY - mountainH;

  const trenchReveal = interpolate(frame, [4, 22], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });
  const bracketOp = interpolate(
    frame,
    [Math.floor(durationFrames * 0.56), Math.floor(durationFrames * 0.72)],
    [0, 1],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: EASE_EDITORIAL }
  );

  const depthTicks = [0, 2000, 4000, 6000, 8000, 10000];
  const submergedGap = Math.max(0, Math.round(trenchDepthMeters - compareHeightMeters));
  const peakDepthMeters = trenchDepthMeters - compareHeightMeters;

  // Jagged realistic Himalayan silhouette (centered around x=960, half-width 195)
  const cx = 960;
  const hw = 205;
  const mtnOutline = [
    [cx - hw, baseY],
    [cx - hw * 0.72, baseY - mountainH * 0.34],
    [cx - hw * 0.50, baseY - mountainH * 0.48],
    [cx - hw * 0.34, baseY - mountainH * 0.72],
    [cx - hw * 0.16, baseY - mountainH * 0.84],
    [cx, peakY],
    [cx + hw * 0.14, baseY - mountainH * 0.86],
    [cx + hw * 0.32, baseY - mountainH * 0.66],
    [cx + hw * 0.54, baseY - mountainH * 0.52],
    [cx + hw * 0.76, baseY - mountainH * 0.30],
    [cx + hw, baseY],
  ]
    .map(([x, y], i) => `${i === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`)
    .join(" ") + " Z";

  const mtnShadowFacet = [
    [cx - hw, baseY],
    [cx - hw * 0.72, baseY - mountainH * 0.34],
    [cx - hw * 0.50, baseY - mountainH * 0.48],
    [cx - hw * 0.34, baseY - mountainH * 0.72],
    [cx - hw * 0.16, baseY - mountainH * 0.84],
    [cx, peakY],
    [cx - 12, baseY - mountainH * 0.58],
    [cx + 6, baseY - mountainH * 0.28],
    [cx - 8, baseY],
  ]
    .map(([x, y], i) => `${i === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`)
    .join(" ") + " Z";

  const snowCap = [
    [cx - hw * 0.24, baseY - mountainH * 0.77],
    [cx - hw * 0.16, baseY - mountainH * 0.84],
    [cx, peakY],
    [cx + hw * 0.14, baseY - mountainH * 0.86],
    [cx + hw * 0.24, baseY - mountainH * 0.74],
    [cx + 12, baseY - mountainH * 0.80],
    [cx - 6, baseY - mountainH * 0.75],
  ]
    .map(([x, y], i) => `${i === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`)
    .join(" ") + " Z";

  return (
    <AbsoluteFill style={{ backgroundColor: theme.bgDeep, overflow: "hidden" }}>
      {/* Stratified Ocean Depth Gradient Backdrop inside Plot */}
      <div
        style={{
          position: "absolute",
          top: seaY,
          left: 120,
          right: 120,
          height: depthY(maxAxisMeters) - seaY,
          background:
            "linear-gradient(180deg, rgba(44, 128, 185, 0.28) 0%, rgba(16, 62, 114, 0.26) 24%, rgba(7, 25, 54, 0.34) 60%, rgba(3, 8, 18, 0.55) 100%)",
          borderLeft: `1px solid ${theme.rule}`,
          borderRight: `1px solid ${theme.rule}`,
        }}
      />

      <AtmosphereOverlay vignetteOpacity={0.58} />

      <EditorialHeader
        kicker="BATHYMETRIC SCALE COMPARISON · FIGURE 03"
        headline={`${compareName} Inside ${trenchName}`}
        subtitle={`Even the highest mountain on Earth (${compareHeightMeters.toLocaleString("en-US")} m) sinks over ${Math.floor(submergedGap / 100) / 10} km beneath the surface`}
        top={56}
        left={120}
        right={120}
      />

      <svg width={1920} height={1080} viewBox="0 0 1920 1080" style={{ position: "absolute", inset: 0 }}>
        <defs>
          <linearGradient id="crustWall" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#1A2230" />
            <stop offset="100%" stopColor="#090C12" />
          </linearGradient>
        </defs>

        {/* Horizontal Depth Gridlines & Left Tabular Scale */}
        {depthTicks.map((d) => {
          const y = depthY(d);
          return (
            <g key={d}>
              <line
                x1={230}
                y1={y}
                x2={1798}
                y2={y}
                stroke={d === 0 ? "rgba(147, 197, 253, 0.65)" : "rgba(240, 236, 227, 0.10)"}
                strokeWidth={d === 0 ? 2 : 1}
                strokeDasharray={d === 0 ? undefined : "4 7"}
              />
              <text
                x={212}
                y={y + 5}
                textAnchor="end"
                fill={d === 0 ? "#BAE6FD" : theme.muted}
                fontFamily={THEME.fonts.mono}
                fontSize="13.5"
                fontWeight={d === 0 ? "700" : "500"}
              >
                {d === 0 ? "0 m · SEA" : `${d.toLocaleString("en-US")} m`}
              </text>
            </g>
          );
        })}

        {/* Descending Multi-Faceted Himalayan Silhouette */}
        <g opacity={descProg > 0.02 ? 1 : 0}>
          <path d={mtnOutline} fill="#524D45" stroke="rgba(220, 212, 200, 0.45)" strokeWidth="1.2" />
          <path d={mtnShadowFacet} fill="#322F2B" />
          <path d={snowCap} fill="#EDEAE2" opacity={0.88} />
        </g>

        {/* Ocean Floor Basalt Strata flanking the V-shaped Hadal Trench */}
        <g opacity={trenchReveal}>
          <path
            d={`M 122 ${depthY(5200)} L 520 ${depthY(5050)} L 690 ${depthY(5950)} L 795 ${depthY(9650)} L 960 ${trenchFloorY} L 1125 ${depthY(9650)} L 1230 ${depthY(5900)} L 1420 ${depthY(5080)} L 1798 ${depthY(5250)} L 1798 890 L 122 890 Z`}
            fill="url(#crustWall)"
            stroke="rgba(148, 163, 184, 0.42)"
            strokeWidth="1.8"
          />
        </g>

        {/* Right Margin Ocean Zone Annotations */}
        {[
          { label: "TWILIGHT · 1,000 M", y: depthY(1000) },
          { label: "MIDNIGHT · 4,000 M", y: depthY(4000) },
          { label: "ABYSSAL · 6,000 M", y: depthY(6000) },
        ].map((z) => (
          <text
            key={z.label}
            x={1778}
            y={z.y - 8}
            textAnchor="end"
            fill="rgba(240, 236, 227, 0.42)"
            fontFamily={THEME.fonts.mono}
            fontSize="11.5"
            letterSpacing="1.6"
          >
            {z.label}
          </text>
        ))}

        {/* Illuminated Scale Dimension Callouts Once Settled */}
        <g opacity={bracketOp}>
          {/* Amber dimension bracket showing water depth above Everest's summit */}
          <line x1={1225} y1={seaY} x2={1225} y2={depthY(peakDepthMeters)} stroke={theme.accent} strokeWidth="2" />
          <line x1={1213} y1={seaY} x2={1237} y2={seaY} stroke={theme.accent} strokeWidth="2" />
          <line
            x1={1213}
            y1={depthY(peakDepthMeters)}
            x2={1237}
            y2={depthY(peakDepthMeters)}
            stroke={theme.accent}
            strokeWidth="2"
          />

          <rect
            x={1252}
            y={(seaY + depthY(peakDepthMeters)) / 2 - 28}
            width={315}
            height={58}
            rx={5}
            fill="rgba(10, 15, 24, 0.90)"
            stroke="rgba(224, 164, 58, 0.55)"
            strokeWidth="1.2"
          />
          <text
            x={1270}
            y={(seaY + depthY(peakDepthMeters)) / 2 - 4}
            fill="#FDE68A"
            fontFamily={THEME.fonts.mono}
            fontSize="12"
            fontWeight="700"
            letterSpacing="1.6"
          >
            SUBMERGED MARGIN
          </text>
          <text
            x={1270}
            y={(seaY + depthY(peakDepthMeters)) / 2 + 19}
            fill={theme.text}
            fontFamily={THEME.fonts.sans}
            fontSize="17"
            fontWeight="600"
          >
            {submergedGap.toLocaleString("en-US")} m of ocean above summit
          </text>

          {/* Summit label on left side */}
          <line x1={960} y1={depthY(peakDepthMeters)} x2={690} y2={depthY(peakDepthMeters)} stroke="rgba(240,236,227,0.45)" strokeWidth="1.2" strokeDasharray="3 4" />
          <text
            x={675}
            y={depthY(peakDepthMeters) + 5}
            textAnchor="end"
            fill={theme.text}
            fontFamily={THEME.fonts.mono}
            fontSize="14"
            fontWeight="700"
          >
            {compareName} · {compareHeightMeters.toLocaleString("en-US")} m
          </text>

          {/* Floor Trench Depth Callout Card */}
          <circle cx="960" cy={trenchFloorY} r="6.5" fill={theme.danger} stroke={theme.text} strokeWidth="2" />
          <line x1={968} y1={trenchFloorY} x2={1250} y2={trenchFloorY} stroke={theme.danger} strokeWidth="1.5" />
          <rect
            x={1250}
            y={trenchFloorY - 28}
            width={318}
            height={56}
            rx={5}
            fill="rgba(10, 15, 24, 0.92)"
            stroke="rgba(217, 83, 79, 0.60)"
            strokeWidth="1.2"
          />
          <text
            x={1268}
            y={trenchFloorY - 4}
            fill="#FCA5A5"
            fontFamily={THEME.fonts.mono}
            fontSize="12"
            fontWeight="700"
            letterSpacing="1.6"
          >
            HADAL FLOOR DEPTH
          </text>
          <text
            x={1268}
            y={trenchFloorY + 18}
            fill={theme.text}
            fontFamily={THEME.fonts.sans}
            fontSize="17"
            fontWeight="600"
          >
            {trenchName} · {trenchDepthMeters.toLocaleString("en-US")} m
          </text>
        </g>
      </svg>

      <EditorialFooter source={sourceLabel} />
    </AbsoluteFill>
  );
};
