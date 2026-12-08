import { PRNG_JS, baseStyles, esc } from "./_shared.mjs";

export function renderCleanComparison(spec, theme) {
  const dur = Math.max(4.0, Number(spec.durationSec || 12.0));
  const props = spec.props || {};
  const title = esc(props.title || "Comparative Scale");
  const rawItems = Array.isArray(props.items) && props.items.length > 0
    ? props.items.slice(0, 4)
    : [
        { label: "Baseline Metric", value: 42, display: "42", highlight: false },
        { label: "Target Threshold", value: 94, display: "94", highlight: true },
      ];
  const maxVal = Math.max(1e-6, ...rawItems.map((it) => Number(it.value || 1)));

  const startTop = rawItems.length <= 2 ? 360 : (rawItems.length === 3 ? 310 : 270);
  const rowStep = rawItems.length <= 2 ? 230 : (rawItems.length === 3 ? 190 : 165);

  const rowsHtml = rawItems.map((it, i) => {
    const topPx = startTop + i * rowStep;
    const isHi = Boolean(it.highlight);
    const barColor = isHi
      ? `linear-gradient(90deg, ${theme.accent}, #FFE19C)`
      : `linear-gradient(90deg, rgba(${theme.secondaryRgb}, 0.45), rgba(${theme.secondaryRgb}, 0.85))`;
    return `
      <div class="bar-row" id="row-${i}" style="top: ${topPx}px;">
        <div class="row-label" style="color: ${isHi ? theme.text : theme.muted}; font-weight: ${isHi ? 700 : 500};">${esc(it.label)}</div>
        <div class="row-val mono-figure" id="val-${i}" style="color: ${isHi ? theme.accent : theme.text};">${esc(it.display || it.value)}</div>
        <div class="track-bg">
          <div class="track-fill" id="fill-${i}" style="background: ${barColor}; ${isHi ? `box-shadow: 0 0 32px rgba(${theme.accentRgb}, 0.45);` : ""}"></div>
        </div>
      </div>
    `;
  }).join("\n");

  const seed = Number(spec.seed || 108);

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>${title}</title>
  <style>
    ${baseStyles(theme)}
    .bar-row {
      position: absolute;
      left: 140px;
      right: 140px;
      height: 120px;
      z-index: 5;
    }
    .row-label {
      position: absolute;
      left: 0;
      top: 0;
      font-family: 'Inter', sans-serif;
      font-size: 34px;
      letter-spacing: -0.01em;
    }
    .row-val {
      position: absolute;
      right: 0;
      top: -4px;
      font-size: 42px;
      font-weight: 700;
    }
    .track-bg {
      position: absolute;
      left: 0;
      right: 0;
      top: 56px;
      height: 36px;
      border-radius: 6px;
      background: rgba(255, 255, 255, 0.06);
      border: 1px solid rgba(255, 255, 255, 0.10);
      overflow: hidden;
    }
    .track-fill {
      height: 100%;
      width: 12%;
      border-radius: 5px;
    }
  </style>
  <script src="assets/gsap.min.js"></script>
</head>
<body>
  <div id="root" data-composition-id="main" data-width="1920" data-height="1080" data-duration="${dur.toFixed(2)}">
    <canvas id="bg-canvas" class="full-canvas" width="1920" height="1080" data-layout-allow-overflow="true"></canvas>
    <div id="vignette"></div>
    <div class="zone-headline">
      <h1 class="editorial">${title}</h1>
    </div>
    ${rowsHtml}
  </div>
  <script>
    ${PRNG_JS}
    const DUR = ${dur.toFixed(2)};
    const THEME = ${JSON.stringify(theme)};
    const ITEMS = ${JSON.stringify(rawItems.map((it) => ({
      pct: Math.max(8, Math.round((Number(it.value || 0) / maxVal) * 1000) / 10),
    })))};
    const rand = mulberry32(${seed});
    const specks = Array.from({ length: 55 }, () => ({
      x: rand() * 1920,
      y: rand() * 1080,
      r: 1 + rand() * 2.2,
      vy: -5 - rand() * 10,
      a: 0.08 + rand() * 0.25,
    }));
    const canvas = document.getElementById("bg-canvas");
    const ctx = canvas.getContext("2d");
    const clock = { t: 0 };

    function renderBg() {
      ctx.clearRect(0, 0, 1920, 1080);
      for (const s of specks) {
        const py = ((s.y + clock.t * s.vy) % 1080 + 1080) % 1080;
        ctx.fillStyle = "rgba(" + THEME.secondaryRgb + ", " + s.a.toFixed(3) + ")";
        ctx.beginPath();
        ctx.arc(s.x, py, s.r, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    const tl = gsap.timeline({ paused: true });
    tl.fromTo(".zone-headline", { opacity: 0.88, y: 10 }, { opacity: 1, y: 0, duration: 0.8, ease: "power3.out" }, 0);
    ITEMS.forEach((it, idx) => {
      const startAt = idx * 0.22;
      tl.fromTo("#row-" + idx, { opacity: 0.88, y: 16 }, { opacity: 1, y: 0, duration: 0.85, ease: "power3.out" }, startAt);
      tl.fromTo("#fill-" + idx, { width: "6%" }, { width: it.pct + "%", duration: 1.45, ease: "power3.out" }, startAt + 0.08);
    });
    tl.fromTo(clock, { t: 0 }, { t: DUR, duration: DUR, ease: "none", onUpdate: renderBg }, 0);

    renderBg();
    window.__timelines = { main: tl };
  </script>
</body>
</html>`;
}
