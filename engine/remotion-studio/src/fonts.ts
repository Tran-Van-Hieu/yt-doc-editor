import { useEffect, useState } from "react";
import { continueRender, delayRender, staticFile } from "remotion";

type FontSpec = {
  family: string;
  file: string;
  style: "normal" | "italic";
  weight: string;
  unicodeRange: string;
};

const LATIN_RANGE =
  "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD";
const VIETNAMESE_RANGE =
  "U+0102-0103, U+0110-0111, U+0128-0129, U+0168-0169, U+01A0-01A1, U+01AF-01B0, U+0300-0301, U+0303-0304, U+0308-0309, U+0323, U+0329, U+1EA0-1EF9, U+20AB";

const FONT_SPECS: FontSpec[] = [
  { family: "Newsreader", file: "fonts/newsreader-latin-normal.woff2", style: "normal", weight: "400 700", unicodeRange: LATIN_RANGE },
  { family: "Newsreader", file: "fonts/newsreader-vietnamese-normal.woff2", style: "normal", weight: "400 700", unicodeRange: VIETNAMESE_RANGE },
  { family: "Newsreader", file: "fonts/newsreader-latin-italic.woff2", style: "italic", weight: "400 600", unicodeRange: LATIN_RANGE },
  { family: "Newsreader", file: "fonts/newsreader-vietnamese-italic.woff2", style: "italic", weight: "400 600", unicodeRange: VIETNAMESE_RANGE },
  { family: "Inter", file: "fonts/inter-latin-normal.woff2", style: "normal", weight: "400 800", unicodeRange: LATIN_RANGE },
  { family: "Inter", file: "fonts/inter-vietnamese-normal.woff2", style: "normal", weight: "400 800", unicodeRange: VIETNAMESE_RANGE },
  { family: "JetBrains Mono", file: "fonts/jetbrainsmono-latin-normal.woff2", style: "normal", weight: "400 700", unicodeRange: LATIN_RANGE },
  { family: "JetBrains Mono", file: "fonts/jetbrainsmono-vietnamese-normal.woff2", style: "normal", weight: "400 700", unicodeRange: VIETNAMESE_RANGE },
];

let fontsLoadedOnce = false;

export const useEditorialFonts = (): boolean => {
  const [ready, setReady] = useState(fontsLoadedOnce);
  const [handle] = useState(() => (fontsLoadedOnce ? null : delayRender("Loading bundled editorial fonts")));

  useEffect(() => {
    if (fontsLoadedOnce) {
      if (handle !== null) continueRender(handle);
      return;
    }
    let cancelled = false;
    Promise.all(
      FONT_SPECS.map(async (spec) => {
        const face = new FontFace(spec.family, `url("${staticFile(spec.file)}") format("woff2")`, {
          style: spec.style,
          weight: spec.weight,
          unicodeRange: spec.unicodeRange,
        });
        const loaded = await face.load();
        document.fonts.add(loaded);
      })
    )
      .then(() => document.fonts.ready)
      .catch((err) => {
        console.warn("[fonts] fallback to system fonts:", err);
      })
      .finally(() => {
        fontsLoadedOnce = true;
        if (!cancelled) {
          setReady(true);
          if (handle !== null) continueRender(handle);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [handle]);

  return ready;
};
