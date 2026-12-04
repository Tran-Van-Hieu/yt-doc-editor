import React from "react";
import { AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame } from "remotion";
import { AtmosphereOverlay } from "../components/AtmosphereOverlay";
import { BroadcastTag, EASE_EDITORIAL } from "../components/MotionPrimitives";
import { THEME, useGenreTheme } from "../theme";

interface SonarScanProps {
  mediaFile?: string | null;
  durationFrames: number;
  sourceLabel?: string;
}

export const SonarScanScene: React.FC<SonarScanProps> = ({
  mediaFile,
  durationFrames,
  sourceLabel = "SOURCE · NOAA · GEBCO",
}) => {
  const frame = useCurrentFrame();
  const theme = useGenreTheme();

  const bgScale = interpolate(frame, [0, durationFrames], [1.02, 1.09], {
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });
  const sweepProg = interpolate(frame, [10, Math.floor(durationFrames * 0.74)], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });
  const traceLen = 920;
  const traceOffset = interpolate(sweepProg, [0, 1], [traceLen, 0]);
  const panelIn = interpolate(frame, [0, 16], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });

  const src = mediaFile ? staticFile(mediaFile) : null;

  // Hydrographic Console Box (strictly above y=855 so CapCut bottom subtitles remain uncluttered)
  const boxX = 110;
  const boxY = 128;
  const boxW = 680;
  const boxH = 710;
  const shipX = boxX + boxW / 2;
  const surfaceY = boxY + 132;
  const beamAngle = Math.sin(frame * 0.085) * 14;
  const pingX = shipX + Math.tan((beamAngle * Math.PI) / 180) * 180;

  // Expanding concentric acoustic waves (two staggered rings)
  const ring1 = ((frame * 2.2) % 100) / 100;
  const ring2 = (((frame + 50) * 2.2) % 100) / 100;

  return (
    <AbsoluteFill style={{ backgroundColor: "#040A14", overflow: "hidden" }}>
      {src && (
        <AbsoluteFill
          style={{
            transform: `scale(${bgScale})`,
            filter: "brightness(0.45) contrast(1.16) saturate(0.86)",
          }}
        >
          <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        </AbsoluteFill>
      )}

      <AbsoluteFill
        style={{
          background:
            "linear-gradient(90deg, rgba(4,9,18,0.82) 0%, rgba(4,9,18,0.44) 55%, rgba(4,9,18,0.22) 100%)",
        }}
      />
      <AtmosphereOverlay vignetteOpacity={0.60} ambientGlow={false} />

      <svg width={1920} height={1080} viewBox="0 0 1920 1080" style={{ position: "absolute", inset: 0 }}>
        <defs>
          <linearGradient id="sonarCone" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={theme.secondaryAccent} stopOpacity="0.42" />
            <stop offset="65%" stopColor={theme.secondaryAccent} stopOpacity="0.14" />
            <stop offset="100%" stopColor={theme.secondaryAccent} stopOpacity="0.0" />
          </linearGradient>
          <linearGradient id="seabedFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#1E293B" stopOpacity="0.92" />
            <stop offset="100%" stopColor="#090D16" stopOpacity="0.98" />
          </linearGradient>
          <clipPath id="consoleClip">
            <rect x={boxX} y={boxY} width={boxW} height={boxH} rx={6} />
          </clipPath>
        </defs>

        {/* Left Hydrographic Console */}
        <g opacity={panelIn}>
          <rect
            x={boxX}
            y={boxY}
            width={boxW}
            height={boxH}
            rx={6}
            fill="rgba(7, 13, 24, 0.84)"
            stroke="rgba(240, 236, 227, 0.22)"
            strokeWidth="1.2"
          />

          {/* Subtle internal grid lines */}
          <g clipPath="url(#consoleClip)" opacity={0.14}>
            {[1, 2, 3, 4].map((i) => (
              <line
                key={`hg-${i}`}
                x1={boxX}
                y1={boxY + i * 140}
                x2={boxX + boxW}
                y2={boxY + i * 140}
                stroke="#94A3B8"
                strokeWidth="1"
              />
            ))}
            {[1, 2, 3].map((i) => (
              <line
                key={`vg-${i}`}
                x1={boxX + i * 170}
                y1={boxY + 46}
                x2={boxX + i * 170}
                y2={boxY + boxH - 48}
                stroke="#94A3B8"
                strokeWidth="1"
              />
            ))}
          </g>

          {/* Top Console Instrument Bar */}
          <line x1={boxX} y1={boxY + 46} x2={boxX + boxW} y2={boxY + 46} stroke="rgba(240,236,227,0.16)" strokeWidth="1" />
          <circle cx={boxX + 24} cy={boxY + 23} r="4.5" fill={theme.secondaryAccent} opacity={0.55 + 0.45 * Math.sin(frame * 0.25)} />
          <text
            x={boxX + 40}
            y={boxY + 28}
            fill="rgba(240, 236, 227, 0.86)"
            fontFamily={THEME.fonts.mono}
            fontSize="13"
            fontWeight="700"
            letterSpacing="2"
          >
            MULTIBEAM ECHO SOUNDER · 12 KHZ
          </text>
          <text
            x={boxX + boxW - 22}
            y={boxY + 28}
            textAnchor="end"
            fill={theme.accent}
            fontFamily={THEME.fonts.mono}
            fontSize="12"
            fontWeight="500"
          >
            SWATH 120°
          </text>

          {/* Animated Ocean Surface Line & Survey Vessel Silhouette */}
          <line x1={boxX + 20} y1={surfaceY} x2={boxX + boxW - 20} y2={surfaceY} stroke="rgba(147, 197, 253, 0.45)" strokeWidth="1.5" />
          <g transform={`translate(${shipX - 34}, ${surfaceY - 24})`}>
            <polygon points="2,18 66,18 58,26 10,26" fill={theme.text} />
            <rect x="20" y="7" width="22" height="11" rx="1" fill="#CBD5E1" />
            <line x1="32" y1="-2" x2="32" y2="7" stroke={theme.text} strokeWidth="2" />
          </g>

          {/* Smooth Sweeping Acoustic Fan Cone */}
          <g clipPath="url(#consoleClip)">
            <polygon
              points={`${shipX},${surfaceY + 4} ${shipX - 245 + beamAngle * 4},${boxY + 545} ${shipX + 245 + beamAngle * 4},${boxY + 545}`}
              fill="url(#sonarCone)"
            />

            {/* Expanding Concentric Acoustic Ping Waves */}
            {[ring1, ring2].map((rProg, idx) => (
              <path
                key={idx}
                d={`M ${shipX - rProg * 200} ${surfaceY + rProg * 360} Q ${shipX} ${surfaceY + rProg * 420} ${shipX + rProg * 200} ${surfaceY + rProg * 360}`}
                fill="none"
                stroke={theme.secondaryAccent}
                strokeWidth="1.5"
                strokeOpacity={Math.max(0, 0.55 * (1 - rProg))}
              />
            ))}

            {/* Individual Fan Vector Rays */}
            {[-28, -14, 0, 14, 28].map((deg, idx) => {
              const rad = ((deg + beamAngle * 0.35) * Math.PI) / 180;
              const len = 430;
              return (
                <line
                  key={idx}
                  x1={shipX}
                  y1={surfaceY + 4}
                  x2={shipX + Math.sin(rad) * len}
                  y2={surfaceY + Math.cos(rad) * len}
                  stroke={theme.secondaryAccent}
                  strokeWidth={deg === 0 ? 1.5 : 1}
                  strokeOpacity={deg === 0 ? 0.52 : 0.22}
                />
              );
            })}

            {/* Multi-strata Seabed Cross-Section Profile */}
            <path
              d={`M ${boxX} ${boxY + 495} L ${boxX + 165} ${boxY + 478} L ${boxX + 255} ${boxY + 518} L ${shipX} ${boxY + 618} L ${boxX + 425} ${boxY + 516} L ${boxX + 520} ${boxY + 482} L ${boxX + boxW} ${boxY + 502} L ${boxX + boxW} ${boxY + boxH} L ${boxX} ${boxY + boxH} Z`}
              fill="url(#seabedFill)"
            />
            <path
              d={`M ${boxX} ${boxY + 495} L ${boxX + 165} ${boxY + 478} L ${boxX + 255} ${boxY + 518} L ${shipX} ${boxY + 618} L ${boxX + 425} ${boxY + 516} L ${boxX + 520} ${boxY + 482} L ${boxX + boxW} ${boxY + 502}`}
              fill="none"
              stroke={theme.accent}
              strokeWidth="3"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
            {/* Acoustic return point dot */}
            <circle cx={Math.max(boxX + 80, Math.min(boxX + boxW - 80, pingX))} cy={boxY + 565} r="5" fill={theme.secondaryAccent} />
          </g>

          {/* Bottom Console Telemetry Readout Bar */}
          <line x1={boxX} y1={boxY + boxH - 46} x2={boxX + boxW} y2={boxY + boxH - 46} stroke="rgba(240,236,227,0.16)" strokeWidth="1" />
          <text
            x={boxX + 24}
            y={boxY + boxH - 18}
            fill={theme.muted}
            fontFamily={THEME.fonts.mono}
            fontSize="12.5"
            letterSpacing="1.6"
          >
            TARGET · ROMANCHE FRACTURE
          </text>
          <text
            x={boxX + boxW - 24}
            y={boxY + boxH - 18}
            textAnchor="end"
            fill={theme.text}
            fontFamily={THEME.fonts.mono}
            fontSize="12.5"
            fontWeight="700"
          >
            DEPTH 7,760 M
          </text>
        </g>

        {/* Right-Side Animated Seafloor Fracture Trace across Bathymetry */}
        <path
          d="M 885 555 Q 1190 505 1445 475 T 1795 398"
          fill="none"
          stroke={theme.accent}
          strokeWidth="12"
          strokeOpacity={0.24}
          strokeDasharray={traceLen}
          strokeDashoffset={traceOffset}
          strokeLinecap="round"
        />
        <path
          d="M 885 555 Q 1190 505 1445 475 T 1795 398"
          fill="none"
          stroke={theme.accent}
          strokeWidth="3.5"
          strokeDasharray={traceLen}
          strokeDashoffset={traceOffset}
          strokeLinecap="round"
        />
        {sweepProg > 0.92 && (
          <g>
            <circle cx="1795" cy="398" r="14" fill={theme.accent} opacity={0.25} />
            <circle cx="1795" cy="398" r="5" fill={theme.text} />
          </g>
        )}
      </svg>

      {sourceLabel && (
        <BroadcastTag
          label={sourceLabel.replace(/^SOURCE:\s*/i, "SOURCE · ")}
          accentColor={theme.secondaryAccent}
          pulse
          style={{ position: "absolute", top: 44, left: 110 }}
        />
      )}
    </AbsoluteFill>
  );
};
