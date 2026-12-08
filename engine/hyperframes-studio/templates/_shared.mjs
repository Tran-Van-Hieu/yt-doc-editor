export function esc(val) {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export const FONT_CSS = `
  @font-face {
    font-family: 'Newsreader';
    src: url('assets/fonts/newsreader-vietnamese-normal.woff2') format('woff2');
    font-weight: 400 700;
    font-style: normal;
    unicode-range: U+0102-0103, U+0110-0111, U+0128-0129, U+0168-0169, U+01A0-01A1, U+01AF-01B0, U+0300-0301, U+0303-0304, U+0308-0309, U+0323, U+0329, U+1EA0-1EF9, U+20AB;
  }
  @font-face {
    font-family: 'Newsreader';
    src: url('assets/fonts/newsreader-latin-normal.woff2') format('woff2');
    font-weight: 400 700;
    font-style: normal;
    unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD;
  }
  @font-face {
    font-family: 'Newsreader';
    src: url('assets/fonts/newsreader-vietnamese-italic.woff2') format('woff2');
    font-weight: 400 700;
    font-style: italic;
    unicode-range: U+0102-0103, U+0110-0111, U+0128-0129, U+0168-0169, U+01A0-01A1, U+01AF-01B0, U+0300-0301, U+0303-0304, U+0308-0309, U+0323, U+0329, U+1EA0-1EF9, U+20AB;
  }
  @font-face {
    font-family: 'Newsreader';
    src: url('assets/fonts/newsreader-latin-italic.woff2') format('woff2');
    font-weight: 400 700;
    font-style: italic;
    unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD;
  }
  @font-face {
    font-family: 'Inter';
    src: url('assets/fonts/inter-vietnamese-normal.woff2') format('woff2');
    font-weight: 400 800;
    font-style: normal;
    unicode-range: U+0102-0103, U+0110-0111, U+0128-0129, U+0168-0169, U+01A0-01A1, U+01AF-01B0, U+0300-0301, U+0303-0304, U+0308-0309, U+0323, U+0329, U+1EA0-1EF9, U+20AB;
  }
  @font-face {
    font-family: 'Inter';
    src: url('assets/fonts/inter-latin-normal.woff2') format('woff2');
    font-weight: 400 800;
    font-style: normal;
    unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD;
  }
  @font-face {
    font-family: 'JetBrains Mono';
    src: url('assets/fonts/jetbrainsmono-vietnamese-normal.woff2') format('woff2');
    font-weight: 400 700;
    font-style: normal;
    unicode-range: U+0102-0103, U+0110-0111, U+0128-0129, U+0168-0169, U+01A0-01A1, U+01AF-01B0, U+0300-0301, U+0303-0304, U+0308-0309, U+0323, U+0329, U+1EA0-1EF9, U+20AB;
  }
  @font-face {
    font-family: 'JetBrains Mono';
    src: url('assets/fonts/jetbrainsmono-latin-normal.woff2') format('woff2');
    font-weight: 400 700;
    font-style: normal;
    unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD;
  }
`;

export function baseStyles(theme) {
  return `
    ${FONT_CSS}
    * { box-sizing: border-box; margin: 0; padding: 0; }
    html, body {
      width: 1920px;
      height: 1080px;
      overflow: hidden;
      background: ${theme.bgDeep};
      color: ${theme.text};
      font-family: 'Inter', sans-serif;
    }
    #root {
      position: relative;
      width: 1920px;
      height: 1080px;
      overflow: hidden;
      background: radial-gradient(ellipse 84% 72% at 50% 48%, rgba(${theme.glowRgb}, 0.14) 0%, ${theme.bg} 56%, ${theme.bgDeep} 100%);
    }
    .full-canvas {
      position: absolute;
      inset: 0;
      width: 1920px;
      height: 1080px;
    }
    #vignette {
      position: absolute;
      inset: 0;
      background: radial-gradient(ellipse 92% 86% at 50% 50%, transparent 52%, rgba(2, 4, 9, 0.86) 100%);
      pointer-events: none;
      z-index: 3;
    }
    .zone-headline {
      position: absolute;
      top: 76px;
      left: 120px;
      max-width: 1120px;
      z-index: 5;
    }
    .zone-readout {
      position: absolute;
      top: 72px;
      right: 120px;
      text-align: right;
      z-index: 5;
    }
    h1.editorial {
      font-family: 'Newsreader', serif;
      font-size: 54px;
      font-weight: 700;
      line-height: 1.08;
      color: ${theme.text};
      letter-spacing: -0.015em;
      text-shadow: 0 4px 28px rgba(0, 0, 0, 0.6);
    }
    .mono-figure {
      font-family: 'JetBrains Mono', monospace;
      font-variant-numeric: tabular-nums;
      line-height: 1.0;
    }
  `;
}

export const PRNG_JS = `
  function mulberry32(seed) {
    let a = seed >>> 0;
    return function() {
      a |= 0;
      a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
`;
