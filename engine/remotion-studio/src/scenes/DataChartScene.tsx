import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { AtmosphereOverlay, EditorialFooter } from "../components/AtmosphereOverlay";
import { EASE_EDITORIAL, EditorialHeader, MaskedReveal } from "../components/MotionPrimitives";
import { THEME, useGenreTheme } from "../theme";

interface BarItem {
  label: string;
  value: number;
  max: number;
  unit?: string;
  highlight?: boolean;
}

interface DataChartProps {
  variant: "comparison_bars" | "energy_meter" | "big_stat";
  title: string;
  source?: string;
  subtitle?: string;
  bigNumber?: string;
  data?: any;
  durationFrames: number;
}

const toTitleCase = (s: string) =>
  s
    .toLowerCase()
    .replace(/\b\w/g, (c) => c.toUpperCase())
    .replace(/\bOf\b/g, "of")
    .replace(/\bIn\b/g, "in");

export const DataChartScene: React.FC<DataChartProps> = ({
  variant,
  title,
  source,
  subtitle,
  bigNumber,
  data,
  durationFrames,
}) => {
  const frame = useCurrentFrame();
  const theme = useGenreTheme();

  const renderEditorialTitle = (headline: string, deck: string) => (
    <EditorialHeader
      kicker="DATA BRIEFING"
      headline={headline}
      subtitle={deck}
      top={84}
      left={140}
      right={140}
    />
  );

  return (
    <AbsoluteFill style={{ backgroundColor: theme.bgDeep }}>
      <AtmosphereOverlay vignetteOpacity={0.58} />

      {variant === "comparison_bars" &&
        renderEditorialTitle(
          title || "The Brain’s Energy Share",
          subtitle || "Percentage of total human body weight compared against daily metabolic energy consumed"
        )}

      {variant === "energy_meter" &&
        renderEditorialTitle(
          title || "Active Focus vs. Doing Nothing",
          subtitle || "Resting-state brain energy consumption drops only marginally when switching to idle mode"
        )}

      {variant === "big_stat" &&
        renderEditorialTitle(
          title || "The Hidden Cost of One Interruption",
          subtitle || toTitleCase(title || "Cognitive recovery time")
        )}

      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", padding: "180px 140px 90px" }}>
        {variant === "comparison_bars" && Array.isArray(data) && (
          <div
            style={{
              width: "100%",
              borderLeft: `1px solid ${THEME.ruleStrong}`,
              paddingLeft: 32,
              display: "flex",
              flexDirection: "column",
              gap: 54,
            }}
          >
            {(data as BarItem[]).map((item, idx) => {
              const t = interpolate(frame, [10 + idx * 14, 42 + idx * 14], [0, 1], {
                extrapolateLeft: "clamp",
                extrapolateRight: "clamp",
                easing: EASE_EDITORIAL,
              });
              const pct = (item.value / item.max) * 84 * t;
              const numDisplay = Math.round(item.value * t);
              const barColor = item.highlight ? THEME.accent : THEME.slateBar;
              const cleanLabel = item.label || (idx === 0 ? "Share of Body Weight" : "Share of Total Energy Consumed");

              return (
                <div key={item.label}>
                  <div
                    style={{
                      fontFamily: THEME.fonts.sans,
                      fontSize: 23,
                      fontWeight: item.highlight ? 600 : 400,
                      color: item.highlight ? THEME.text : THEME.muted,
                      marginBottom: 14,
                    }}
                  >
                    {cleanLabel}
                  </div>
                  <div style={{ display: "flex", alignItems: "center", gap: 24 }}>
                    <div
                      style={{
                        width: `${Math.max(1.5, pct)}%`,
                        height: 44,
                        backgroundColor: barColor,
                        borderRadius: 2,
                      }}
                    />
                    <span
                      style={{
                        fontFamily: THEME.fonts.serif,
                        fontSize: 42,
                        fontWeight: 700,
                        fontVariantNumeric: "tabular-nums",
                        color: item.highlight ? THEME.accent : THEME.text,
                        opacity: t > 0.08 ? 1 : 0,
                      }}
                    >
                      {numDisplay}
                      {item.unit || "%"}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {variant === "energy_meter" && data && (
          <div style={{ width: "100%", position: "relative" }}>
            <div
              style={{
                borderLeft: `1px solid ${THEME.ruleStrong}`,
                paddingLeft: 32,
                display: "flex",
                flexDirection: "column",
                gap: 52,
                position: "relative",
              }}
            >
              {[
                { label: "Active Problem Solving", target: data.active, color: THEME.slateBar, delay: 8 },
                { label: "Doing Nothing (Default Mode)", target: data.idle, color: THEME.danger, delay: 24 },
              ].map((row) => {
                const t = interpolate(frame, [row.delay, row.delay + 34], [0, 1], {
                  extrapolateLeft: "clamp",
                  extrapolateRight: "clamp",
                  easing: EASE_EDITORIAL,
                });
                const val = Math.round(row.target * t);
                const isIdle = row.color === THEME.danger;
                return (
                  <div key={row.label}>
                    <div
                      style={{
                        fontFamily: THEME.fonts.sans,
                        fontSize: 23,
                        fontWeight: isIdle ? 600 : 400,
                        color: isIdle ? THEME.text : THEME.muted,
                        marginBottom: 14,
                      }}
                    >
                      {row.label}
                    </div>
                    <div style={{ display: "flex", alignItems: "center", gap: 22 }}>
                      <div style={{ width: "78%", height: 46, backgroundColor: "rgba(255,255,255,0.04)", position: "relative" }}>
                        <div
                          style={{
                            width: `${val}%`,
                            height: "100%",
                            backgroundColor: row.color,
                            borderRadius: 2,
                          }}
                        />
                        {/* Reference line at 100% */}
                        <div
                          style={{
                            position: "absolute",
                            right: 0,
                            top: -12,
                            bottom: -12,
                            width: 1,
                            borderRight: `1px dashed ${THEME.ruleStrong}`,
                          }}
                        />
                      </div>
                      <span
                        style={{
                          fontFamily: THEME.fonts.serif,
                          fontSize: 40,
                          fontWeight: 700,
                          fontVariantNumeric: "tabular-nums",
                          color: isIdle ? THEME.text : THEME.muted,
                        }}
                      >
                        {val}%
                      </span>
                    </div>
                  </div>
                );
              })}

              {/* Clean editorial annotation for the 5% drop */}
              <div
                style={{
                  marginTop: 6,
                  fontFamily: THEME.fonts.serif,
                  fontStyle: "italic",
                  fontSize: 26,
                  color: THEME.accent,
                  opacity: interpolate(frame, [52, 68], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
                }}
              >
                — Only a 5% drop in total energy demand when you stop working.
              </div>
            </div>
          </div>
        )}

        {variant === "big_stat" && (
          <div
            style={{
              textAlign: "center",
              maxWidth: 960,
              borderTop: `1px solid ${THEME.ruleStrong}`,
              borderBottom: `1px solid ${THEME.ruleStrong}`,
              padding: "64px 40px",
              transform: `scale(${interpolate(frame, [0, durationFrames], [0.985, 1.015], { extrapolateRight: "clamp" })})`,
            }}
          >
            <div
              style={{
                fontFamily: THEME.fonts.serif,
                fontSize: 132,
                fontWeight: 700,
                fontVariantNumeric: "tabular-nums",
                letterSpacing: "-0.02em",
                color: THEME.accent,
                lineHeight: 1.05,
                marginBottom: 24,
              }}
            >
              {bigNumber === "25m 26s" ? "25 min 26 sec" : bigNumber}
            </div>
            <div
              style={{
                fontFamily: THEME.fonts.sans,
                fontSize: 24,
                fontWeight: 400,
                lineHeight: 1.45,
                color: THEME.text,
                maxWidth: 740,
                margin: "0 auto",
              }}
            >
              {subtitle ? toTitleCase(subtitle) : ""}
            </div>
          </div>
        )}
      </AbsoluteFill>

      <EditorialFooter source={source} />
    </AbsoluteFill>
  );
};
