import React, { createContext, useContext } from "react";

export const THEME = {
  bg: "#090B10",
  bgDeep: "#05070B",
  bgElevated: "#121620",
  surface: "#151923",
  glass: "rgba(10, 14, 22, 0.80)",
  glassBorder: "rgba(240, 236, 227, 0.16)",
  paper: "#EAE3D2",
  paperInk: "#181715",
  paperMuted: "#5E594F",
  rule: "rgba(240, 236, 227, 0.14)",
  ruleStrong: "rgba(240, 236, 227, 0.28)",
  text: "#F0ECE3",
  ivory: "#F0ECE3",
  muted: "#8E96A4",
  accent: "#E0A43A",
  amber: "#E0A43A",
  amberSoft: "rgba(224, 164, 58, 0.18)",
  cyan: "#4FD1E8",
  cyanSoft: "rgba(79, 209, 232, 0.18)",
  danger: "#D9534F",
  crimson: "#D9534F",
  crimsonSoft: "rgba(217, 83, 79, 0.18)",
  slateBar: "#5E6673",
  fonts: {
    serif: "'Newsreader', 'Georgia', serif",
    sans: "'Inter', 'Segoe UI', system-ui, sans-serif",
    mono: "'JetBrains Mono', 'Cascadia Mono', monospace",
  },
} as const;

export type GenreThemePalette = {
  genre: string;
  bg: string;
  bgDeep: string;
  ambientGlow: string;
  accent: string;
  secondaryAccent: string;
  danger: string;
  text: string;
  muted: string;
  rule: string;
  ruleStrong: string;
};

export const GENRE_THEMES: Record<string, GenreThemePalette> = {
  science_nature: {
    genre: "science_nature",
    bg: "#070B12",
    bgDeep: "#04070D",
    ambientGlow: "rgba(32, 92, 148, 0.22)",
    accent: "#E0A43A",
    secondaryAccent: "#4FD1E8",
    danger: "#D9534F",
    text: "#F0ECE3",
    muted: "#8C97A8",
    rule: "rgba(240, 236, 227, 0.14)",
    ruleStrong: "rgba(240, 236, 227, 0.28)",
  },
  history_geopolitics: {
    genre: "history_geopolitics",
    bg: "#0E0C0A",
    bgDeep: "#070605",
    ambientGlow: "rgba(176, 128, 64, 0.18)",
    accent: "#D6A14A",
    secondaryAccent: "#B8A88E",
    danger: "#C94A3F",
    text: "#EFE9DC",
    muted: "#9B9284",
    rule: "rgba(239, 233, 220, 0.14)",
    ruleStrong: "rgba(239, 233, 220, 0.28)",
  },
  finance_economy: {
    genre: "finance_economy",
    bg: "#080C11",
    bgDeep: "#040609",
    ambientGlow: "rgba(42, 132, 108, 0.16)",
    accent: "#38B889",
    secondaryAccent: "#E0A43A",
    danger: "#D9534F",
    text: "#EEF1F4",
    muted: "#8A94A3",
    rule: "rgba(238, 241, 244, 0.14)",
    ruleStrong: "rgba(238, 241, 244, 0.28)",
  },
  psychology_behavior: {
    genre: "psychology_behavior",
    bg: "#0B0A10",
    bgDeep: "#060509",
    ambientGlow: "rgba(130, 88, 168, 0.18)",
    accent: "#D99B43",
    secondaryAccent: "#9D88D9",
    danger: "#D9534F",
    text: "#F0ECE3",
    muted: "#948FA3",
    rule: "rgba(240, 236, 227, 0.14)",
    ruleStrong: "rgba(240, 236, 227, 0.28)",
  },
  space_cosmos: {
    genre: "space_cosmos",
    bg: "#05070E",
    bgDeep: "#020307",
    ambientGlow: "rgba(68, 114, 196, 0.22)",
    accent: "#E5AA42",
    secondaryAccent: "#67C8FF",
    danger: "#E05A52",
    text: "#F2EFE9",
    muted: "#8B95AA",
    rule: "rgba(242, 239, 233, 0.14)",
    ruleStrong: "rgba(242, 239, 233, 0.28)",
  },
  space_sleep: {
    genre: "space_sleep",
    bg: "#03050A",
    bgDeep: "#010205",
    ambientGlow: "rgba(44, 78, 138, 0.16)",
    accent: "#B89A67",
    secondaryAccent: "#5A8BB5",
    danger: "#B35B55",
    text: "#E4E1DA",
    muted: "#768196",
    rule: "rgba(228, 225, 218, 0.11)",
    ruleStrong: "rgba(228, 225, 218, 0.22)",
  },
  wildlife_nature: {
    genre: "wildlife_nature",
    bg: "#070D0A",
    bgDeep: "#040705",
    ambientGlow: "rgba(44, 118, 86, 0.20)",
    accent: "#D9A441",
    secondaryAccent: "#56B894",
    danger: "#C9554A",
    text: "#EFECE4",
    muted: "#8D9992",
    rule: "rgba(239, 236, 228, 0.14)",
    ruleStrong: "rgba(239, 236, 228, 0.28)",
  },
  war_history: {
    genre: "war_history",
    bg: "#0D0B09",
    bgDeep: "#060504",
    ambientGlow: "rgba(148, 88, 54, 0.18)",
    accent: "#C98D3E",
    secondaryAccent: "#9BA3AE",
    danger: "#C2463B",
    text: "#ECE7DD",
    muted: "#958E85",
    rule: "rgba(236, 231, 221, 0.14)",
    ruleStrong: "rgba(236, 231, 221, 0.28)",
  },
  biography_history: {
    genre: "biography_history",
    bg: "#0E0C0A",
    bgDeep: "#070605",
    ambientGlow: "rgba(176, 128, 64, 0.18)",
    accent: "#D6A14A",
    secondaryAccent: "#B8A88E",
    danger: "#C94A3F",
    text: "#EFE9DC",
    muted: "#9B9284",
    rule: "rgba(239, 233, 220, 0.14)",
    ruleStrong: "rgba(239, 233, 220, 0.28)",
  },
  stoic_philosophy: {
    genre: "stoic_philosophy",
    bg: "#0C0B0A",
    bgDeep: "#060605",
    ambientGlow: "rgba(154, 134, 102, 0.15)",
    accent: "#C9AD7D",
    secondaryAccent: "#8F99A3",
    danger: "#B3564C",
    text: "#ECE7DE",
    muted: "#918B82",
    rule: "rgba(236, 231, 222, 0.13)",
    ruleStrong: "rgba(236, 231, 222, 0.26)",
  },
};

const GenreThemeContext = createContext<GenreThemePalette>(GENRE_THEMES.science_nature);

export const ThemeProvider: React.FC<{ genre?: string; children: React.ReactNode }> = ({
  genre = "science_nature",
  children,
}) => {
  const key = (genre || "science_nature").trim().toLowerCase();
  const palette = GENRE_THEMES[key] || GENRE_THEMES.science_nature;
  return React.createElement(GenreThemeContext.Provider, { value: palette }, children);
};

export const useGenreTheme = (): GenreThemePalette => useContext(GenreThemeContext);

export type BeatTimelineItem = {
  id: number;
  scene: string;
  text: string;
  speech_dur: number;
  pause_after: number;
  start_sec: number;
  end_sec: number;
  duration_sec: number;
  start_frame: number;
  duration_frames: number;
  sfx?: string | null;
  mediaFile?: string | null;
  mediaType?: "video" | "image" | null;
  secondaryMediaFile?: string | null;
  secondaryMediaType?: "video" | "image" | null;
  props: Record<string, any>;
};

export type DocumentaryProps = {
  episodeId: string;
  genre?: string;
  title: string;
  fps: number;
  width: number;
  height: number;
  totalFrames: number;
  beats: BeatTimelineItem[];
};
