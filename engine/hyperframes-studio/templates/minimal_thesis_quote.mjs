import { PRNG_JS, baseStyles, esc } from "./_shared.mjs";

export function renderMinimalThesisQuote(spec, theme) {
  const dur = Math.max(3.5, Number(spec.durationSec || 8.0));
  const props = spec.props || {};
  const label = esc(props.partLabel || props.kicker || "");
  const quote = esc(props.quote || props.chapterTitle || props.title || "What lies beyond the edge?");
  const author = esc(props.author || props.subtitle || "");
  const isItalic = props.italic !== false;
  const seed = Number(spec.seed || 515);

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>${quote}</title>
  <style>
    ${baseStyles(theme)}
    #center-stage {
      position: absolute;
      left: 200px;
      right: 200px;
      top: 50%;
      transform: translateY(-50%);
      text-align: center;
      z-index: 5;
    }
    #top-label {
      font-family: 'JetBrains Mono', monospace;
      font-size: 30px;
      font-weight: 600;
      letter-spacing: 0.22em;
      text-transform: uppercase;
      color: ${theme.accent};
      margin-bottom: 28px;
    }
    #main-quote {
      font-family: 'Newsreader', serif;
      font-style: ${isItalic ? "italic" : "normal"};
      font-size: 72px;
      font-weight: 500;
      line-height: 1.18;
      color: ${theme.text};
      letter-spacing: -0.015em;
      text-shadow: 0 6px 36px rgba(0, 0, 0, 0.7);
    }
    #hairline {
      width: 220px;
      height: 2px;
      margin: 40px auto 0;
      background: linear-gradient(90deg, transparent, ${theme.accent}, transparent);
    }
    #sub-author {
      margin-top: 28px;
      font-family: 'Inter', sans-serif;
      font-size: 32px;
      font-weight: 500;
      letter-spacing: 0.08em;
      color: ${theme.muted};
    }
  </style>
  <script src="assets/gsap.min.js"></script>
</head>
<body>
  <div id="root" data-composition-id="main" data-width="1920" data-height="1080" data-duration="${dur.toFixed(2)}">
    <canvas id="light-canvas" class="full-canvas" width="1920" height="1080" data-layout-allow-overflow="true"></canvas>
    <div id="vignette"></div>
    <div id="center-stage">
      ${label ? `<div id="top-label">${label}</div>` : ""}
      <div id="main-quote">${quote}</div>
      <div id="hairline"></div>
      ${author ? `<div id="sub-author">${author}</div>` : ""}
    </div>
  </div>
  <script>
    ${PRNG_JS}
    const DUR = ${dur.toFixed(2)};
    const THEME = ${JSON.stringify(theme)};
    const rand = mulberry32(${seed});
    const dust = Array.from({ length: 80 }, () => ({
      x: rand() * 1920,
      y: rand() * 1080,
      r: 0.9 + rand() * 2.2,
      vx: (rand() - 0.5) * 10,
      vy: -7 - rand() * 11,
      a: 0.12 + rand() * 0.36,
      ph: rand() * Math.PI * 2,
    }));
    const canvas = document.getElementById("light-canvas");
    const ctx = canvas.getContext("2d");
    const state = { t: 0 };

    function renderLight() {
      ctx.clearRect(0, 0, 1920, 1080);
      const shift = Math.sin(state.t * 0.5) * 80;
      const g = ctx.createRadialGradient(960 + shift, 460, 40, 960, 520, 720);
      g.addColorStop(0, "rgba(" + THEME.accentRgb + ", 0.14)");
      g.addColorStop(0.5, "rgba(" + THEME.glowRgb + ", 0.06)");
      g.addColorStop(1, "rgba(0, 0, 0, 0)");
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, 1920, 1080);

      for (const d of dust) {
        const px = ((d.x + state.t * d.vx) % 1920 + 1920) % 1920;
        const py = ((d.y + state.t * d.vy) % 1080 + 1080) % 1080;
        const a = d.a * (0.65 + 0.35 * Math.sin(state.t * 1.4 + d.ph));
        ctx.fillStyle = "rgba(" + THEME.accentRgb + ", " + a.toFixed(3) + ")";
        ctx.beginPath();
        ctx.arc(px, py, d.r, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    const tl = gsap.timeline({ paused: true });
    tl.fromTo("#center-stage", { opacity: 0.88, scale: 0.985 }, { opacity: 1, scale: 1.01, duration: DUR, ease: "none" }, 0);
    tl.fromTo("#hairline", { scaleX: 0.25 }, { scaleX: 1, duration: 1.3, ease: "power3.out" }, 0.05);
    tl.fromTo(state, { t: 0 }, { t: DUR, duration: DUR, ease: "none", onUpdate: renderLight }, 0);

    renderLight();
    window.__timelines = { main: tl };
  </script>
</body>
</html>`;
}
