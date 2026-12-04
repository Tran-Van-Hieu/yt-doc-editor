import React from "react";
import { AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame } from "remotion";
import { AtmosphereOverlay } from "../components/AtmosphereOverlay";
import { BroadcastTag, EASE_EDITORIAL } from "../components/MotionPrimitives";
import { THEME, useGenreTheme } from "../theme";

interface SatelliteMapProps {
  mediaFile?: string | null;
  durationFrames: number;
  zoomMode?: "wide" | "close";
  showLine?: boolean;
  showCurrentArrow?: boolean;
  sourceLabel?: string;
}

export const SatelliteMapScene: React.FC<SatelliteMapProps> = ({
  mediaFile,
  durationFrames,
  zoomMode = "wide",
  showLine = true,
  showCurrentArrow = false,
  sourceLabel = "SOURCE · NASA BLUE MARBLE · NOAA",
}) => {
  const frame = useCurrentFrame();
  const theme = useGenreTheme();

  const startScale = zoomMode === "close" ? 2.58 : 1.78;
  const endScale = zoomMode === "close" ? 3.12 : 2.16;
  const s = interpolate(frame, [0, durationFrames], [startScale, endScale], {
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });

  // Equatorial Atlantic focus inside 3600x1800 equirectangular map
  const focusX = 1620;
  const focusY = 910;
  const tx = 960 - focusX * s;
  const ty = 515 - focusY * s;

  const lineLen = 155;
  const lineDraw = interpolate(frame, [14, 52], [lineLen, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });
  const labelOp = interpolate(frame, [8, 24], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });
  const calloutOp = interpolate(frame, [38, 56], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });

  const src = mediaFile ? staticFile(mediaFile) : null;
  const tagScale = 1 / s; // Keep callout card sharp & consistent size in screen pixels

  return (
    <AbsoluteFill style={{ backgroundColor: "#040812", overflow: "hidden" }}>
      <div
        style={{
          position: "absolute",
          left: 0,
          top: 0,
          width: 3600,
          height: 1800,
          transformOrigin: "0 0",
          transform: `translate(${tx}px, ${ty}px) scale(${s})`,
        }}
      >
        {src && (
          <Img
            src={src}
            style={{
              width: 3600,
              height: 1800,
              objectFit: "fill",
              filter: "brightness(0.88) contrast(1.12) saturate(1.06)",
            }}
          />
        )}

        <svg width={3600} height={1800} viewBox="0 0 3600 1800" style={{ position: "absolute", left: 0, top: 0 }}>
          <defs>
            <marker id="currentArrow" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
              <path d="M0,0.8 L5.5,3 L0,5.2 Z" fill={theme.secondaryAccent} />
            </marker>
          </defs>

          {/* Delicate cartographic graticule grid (Equator + Meridian) */}
          <g opacity={0.22}>
            <line x1="900" y1="900" x2="2500" y2="900" stroke="#CBD5E1" strokeWidth={0.8 * tagScale} strokeDasharray={`${6 * tagScale} ${6 * tagScale}`} />
            <line x1="1600" y1="500" x2="1600" y2="1300" stroke="#CBD5E1" strokeWidth={0.8 * tagScale} strokeDasharray={`${6 * tagScale} ${6 * tagScale}`} />
            <text
              x={1600 - 220 * tagScale}
              y={900 - 8 * tagScale}
              fill="#CBD5E1"
              fontFamily={THEME.fonts.mono}
              fontSize={11 * tagScale}
              letterSpacing={2 * tagScale}
            >
              0° EQUATOR
            </text>
          </g>

          {/* Romanche Fracture Zone Trace (Multi-layer glow + crisp core) */}
          {showLine && (
            <g>
              <path
                d="M 1545 916 L 1612 905 L 1676 890"
                fill="none"
                stroke={theme.accent}
                strokeWidth={11 * tagScale}
                strokeOpacity={0.28}
                strokeLinecap="round"
                strokeDasharray={lineLen}
                strokeDashoffset={lineDraw}
              />
              <path
                d="M 1545 916 L 1612 905 L 1676 890"
                fill="none"
                stroke={theme.accent}
                strokeWidth={3.5 * tagScale}
                strokeLinecap="round"
                strokeDasharray={lineLen}
                strokeDashoffset={lineDraw}
              />

              {calloutOp > 0.05 && (
                <g opacity={calloutOp}>
                  <circle cx="1545" cy="916" r={4.5 * tagScale} fill={theme.accent} />
                  <circle cx="1676" cy="890" r={4.5 * tagScale} fill={theme.accent} />
                  <line
                    x1="1612"
                    y1="905"
                    x2="1612"
                    y2={905 - 38 * tagScale}
                    stroke={theme.accent}
                    strokeWidth={1.4 * tagScale}
                  />
                  <g transform={`translate(1612, ${905 - 38 * tagScale}) scale(${tagScale})`}>
                    <rect
                      x={-152}
                      y={-42}
                      width={304}
                      height={40}
                      rx={4}
                      fill="rgba(7, 11, 18, 0.88)"
                      stroke="rgba(224, 164, 58, 0.55)"
                      strokeWidth="1.2"
                    />
                    <text
                      x={0}
                      y={-17}
                      textAnchor="middle"
                      fill="#FDE68A"
                      fontFamily={THEME.fonts.mono}
                      fontSize="13"
                      fontWeight="700"
                      letterSpacing="2"
                    >
                      ROMANCHE TRENCH · 950 KM
                    </text>
                  </g>
                </g>
              )}
            </g>
          )}

          {/* Multi-streamline Antarctic Bottom Water Deep Current Flow */}
          {showCurrentArrow && (
            <g opacity={calloutOp}>
              {[-9, 0, 9].map((dy, idx) => (
                <path
                  key={idx}
                  d={`M 1490 ${948 + dy} Q 1605 ${929 + dy} 1730 ${904 + dy}`}
                  fill="none"
                  stroke={theme.secondaryAccent}
                  strokeWidth={(idx === 1 ? 2.8 : 1.5) * tagScale}
                  strokeOpacity={idx === 1 ? 0.95 : 0.45}
                  strokeDasharray={`${14 * tagScale} ${9 * tagScale}`}
                  strokeDashoffset={-(frame + idx * 8) * 1.45 * tagScale}
                  markerEnd={idx === 1 ? "url(#currentArrow)" : undefined}
                />
              ))}
              <g transform={`translate(1615, ${958 + 26 * tagScale}) scale(${tagScale})`}>
                <rect
                  x={-168}
                  y={-16}
                  width={336}
                  height={36}
                  rx={4}
                  fill="rgba(7, 11, 18, 0.88)"
                  stroke="rgba(79, 209, 232, 0.50)"
                  strokeWidth="1.2"
                />
                <text
                  x={0}
                  y={7}
                  textAnchor="middle"
                  fill="#A5F3FC"
                  fontFamily={THEME.fonts.mono}
                  fontSize="12.5"
                  fontWeight="700"
                  letterSpacing="1.8"
                >
                  ANTARCTIC BOTTOM WATER · ~0.5°C
                </text>
              </g>
            </g>
          )}

          {/* Geographic Region Labels with Clean Dark Halo */}
          <g opacity={labelOp}>
            <text
              x="1335"
              y="995"
              textAnchor="middle"
              fill={theme.text}
              stroke="rgba(4, 8, 16, 0.88)"
              strokeWidth={6 * tagScale}
              paintOrder="stroke"
              fontFamily={THEME.fonts.sans}
              fontSize={22 * tagScale}
              fontWeight="700"
              letterSpacing={5 * tagScale}
            >
              BRAZIL
            </text>
            <text
              x="1945"
              y="812"
              textAnchor="middle"
              fill={theme.text}
              stroke="rgba(4, 8, 16, 0.88)"
              strokeWidth={6 * tagScale}
              paintOrder="stroke"
              fontFamily={THEME.fonts.sans}
              fontSize={22 * tagScale}
              fontWeight="700"
              letterSpacing={5 * tagScale}
            >
              AFRICA
            </text>
            <text
              x="1615"
              y="775"
              textAnchor="middle"
              fill="rgba(240, 236, 227, 0.58)"
              stroke="rgba(4, 8, 16, 0.78)"
              strokeWidth={4 * tagScale}
              paintOrder="stroke"
              fontFamily={THEME.fonts.mono}
              fontSize={12 * tagScale}
              letterSpacing={4 * tagScale}
            >
              MID-ATLANTIC RIDGE
            </text>
          </g>
        </svg>
      </div>

      <AtmosphereOverlay vignetteOpacity={0.58} ambientGlow={false} />

      {/* Top-left Broadcast Source Tag */}
      {sourceLabel && (
        <BroadcastTag
          label={sourceLabel.replace(/^SOURCE:\s*/i, "SOURCE · ")}
          accentColor={theme.secondaryAccent}
          style={{ position: "absolute", top: 44, left: 64 }}
        />
      )}

      {/* Subtle Bottom-Left Cartographic Scale Bar (kept well clear of bottom-center subtitles) */}
      <div
        style={{
          position: "absolute",
          bottom: 42,
          left: 64,
          display: "flex",
          flexDirection: "column",
          gap: 6,
          opacity: 0.78,
        }}
      >
        <div style={{ display: "flex", alignItems: "center" }}>
          <div style={{ width: 64, height: 3, backgroundColor: theme.text }} />
          <div style={{ width: 64, height: 3, backgroundColor: "rgba(240,236,227,0.35)" }} />
        </div>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            width: 132,
            fontFamily: THEME.fonts.mono,
            fontSize: 11,
            color: theme.text,
            letterSpacing: "0.08em",
          }}
        >
          <span>0</span>
          <span>500</span>
          <span>1,000 KM</span>
        </div>
      </div>
    </AbsoluteFill>
  );
};
