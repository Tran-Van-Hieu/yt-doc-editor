import React from "react";
import { Easing, interpolate, useCurrentFrame } from "remotion";
import { THEME, useGenreTheme } from "../theme";

export const EASE_EDITORIAL = Easing.bezier(0.16, 1, 0.3, 1);
export const EASE_SMOOTH = Easing.bezier(0.65, 0, 0.35, 1);

export const MaskedReveal: React.FC<{
  delay?: number;
  duration?: number;
  distance?: number;
  style?: React.CSSProperties;
  children: React.ReactNode;
}> = ({ delay = 0, duration = 20, distance = 110, style, children }) => {
  const frame = useCurrentFrame();
  const prog = interpolate(frame, [delay, delay + duration], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });
  const ty = interpolate(prog, [0, 1], [distance, 0]);
  const op = interpolate(frame, [delay, delay + Math.max(6, Math.round(duration * 0.45))], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div style={{ overflow: "hidden", ...style }}>
      <div style={{ transform: `translateY(${ty}%)`, opacity: op }}>{children}</div>
    </div>
  );
};

export const EditorialRule: React.FC<{
  delay?: number;
  duration?: number;
  width?: number | string;
  color?: string;
  height?: number;
  origin?: "left" | "center";
  style?: React.CSSProperties;
}> = ({
  delay = 4,
  duration = 22,
  width = "100%",
  color,
  height = 1,
  origin = "left",
  style,
}) => {
  const frame = useCurrentFrame();
  const theme = useGenreTheme();
  const scaleX = interpolate(frame, [delay, delay + duration], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });
  return (
    <div
      style={{
        width,
        height,
        backgroundColor: color || theme.rule,
        transform: `scaleX(${scaleX})`,
        transformOrigin: origin === "center" ? "50% 50%" : "0% 50%",
        ...style,
      }}
    />
  );
};

export const EditorialHeader: React.FC<{
  kicker?: string;
  headline: string;
  subtitle?: string;
  top?: number;
  left?: number;
  right?: number;
}> = ({ kicker, headline, subtitle, top = 74, left = 120, right = 120 }) => {
  const frame = useCurrentFrame();
  const theme = useGenreTheme();
  const kickerOp = interpolate(frame, [2, 16], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });

  return (
    <div style={{ position: "absolute", top, left, right, zIndex: 10 }}>
      {kicker && (
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 12,
            marginBottom: 10,
            opacity: kickerOp,
          }}
        >
          <span style={{ width: 22, height: 1.5, backgroundColor: theme.accent, display: "inline-block" }} />
          <span
            style={{
              fontFamily: THEME.fonts.mono,
              fontSize: 13,
              fontWeight: 500,
              letterSpacing: "0.22em",
              textTransform: "uppercase",
              color: theme.accent,
            }}
          >
            {kicker}
          </span>
        </div>
      )}

      <MaskedReveal delay={4} duration={22} distance={105}>
        <div
          style={{
            fontFamily: THEME.fonts.serif,
            fontSize: 48,
            fontWeight: 500,
            lineHeight: 1.12,
            letterSpacing: "-0.02em",
            color: theme.text,
          }}
        >
          {headline}
        </div>
      </MaskedReveal>

      {subtitle && (
        <MaskedReveal delay={9} duration={20} distance={90}>
          <div
            style={{
              fontFamily: THEME.fonts.sans,
              fontSize: 19,
              fontWeight: 400,
              lineHeight: 1.38,
              color: theme.muted,
              marginTop: 8,
            }}
          >
            {subtitle}
          </div>
        </MaskedReveal>
      )}

      <EditorialRule delay={10} duration={26} style={{ marginTop: 18 }} />
    </div>
  );
};

export const BroadcastTag: React.FC<{
  label: string;
  accentColor?: string;
  pulse?: boolean;
  style?: React.CSSProperties;
}> = ({ label, accentColor, pulse = false, style }) => {
  const frame = useCurrentFrame();
  const theme = useGenreTheme();
  const color = accentColor || theme.accent;
  const op = interpolate(frame, [4, 18], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE_EDITORIAL,
  });
  const dotOp = pulse ? 0.55 + 0.45 * Math.sin(frame * 0.24) : 1;

  return (
    <div
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 9,
        padding: "7px 14px",
        backgroundColor: "rgba(9, 13, 21, 0.80)",
        border: `1px solid ${THEME.glassBorder}`,
        borderRadius: 4,
        opacity: op,
        ...style,
      }}
    >
      <span
        style={{
          width: 6,
          height: 6,
          borderRadius: "50%",
          backgroundColor: color,
          opacity: dotOp,
          display: "inline-block",
        }}
      />
      <span
        style={{
          fontFamily: THEME.fonts.mono,
          fontSize: 12,
          fontWeight: 500,
          letterSpacing: "0.16em",
          color: "rgba(240, 236, 227, 0.86)",
          textTransform: "uppercase",
        }}
      >
        {label}
      </span>
    </div>
  );
};
