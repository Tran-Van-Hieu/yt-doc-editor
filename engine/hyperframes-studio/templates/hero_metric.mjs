import { PRNG_JS, baseStyles, esc } from "./_shared.mjs";

export function renderHeroMetric(spec, theme) {
  const dur = Math.max(4.0, Number(spec.durationSec || 10.0));
  const props = spec.props || {};
  const rawNumber = String(props.value || props.stat || props.number || "50,000");
  const numMatch = rawNumber.replace(/,/g, "").match(/-?\d+(?:\.\d+)?/);
  const targetNum = numMatch ? Number(numMatch[0]) : 100;
  const decimals = numMatch && numMatch[0].includes(".") ? numMatch[0].split(".")[1].length : 0;
  const prefix = esc(props.prefix || (rawNumber.startsWith("$") ? "$" : ""));
  const unit = esc(props.unit || rawNumber.replace(/[\d.,\-$+\s]/g, "").trim());
  const label = esc(props.label || props.title || "CRITICAL THRESHOLD");
  const atmosphere = String(props.atmosphere || "cosmos");
  const seed = Number(spec.seed || 77);

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>${label}</title>
  <style>
    ${baseStyles(theme)}
    #center-lockup {
      position: absolute;
      left: 160px;
      right: 160px;
      top: 50%;
      transform: translateY(-52%);
      text-align: center;
      z-index: 5;
    }
    #hero-figure {
      font-family: 'JetBrains Mono', monospace;
      font-variant-numeric: tabular-nums;
      font-size: 156px;
      font-weight: 700;
      letter-spacing: -0.03em;
      line-height: 1.0;
      color: ${theme.text};
      text-shadow: 0 0 64px rgba(${theme.accentRgb}, 0.42);
    }
    #hero-unit {
      color: ${theme.accent};
      margin-left: 14px;
      font-size: 112px;
    }
    #accent-rule {
      position: absolute;
      left: 50%;
      top: calc(50% + 92px);
      width: 420px;
      height: 3px;
      transform: translateX(-50%);
      background: linear-gradient(90deg, transparent, ${theme.accent}, transparent);
      z-index: 5;
    }
    #hero-label {
      position: absolute;
      left: 180px;
      right: 180px;
      top: calc(50% + 122px);
      text-align: center;
      font-family: 'Newsreader', serif;
      font-size: 46px;
      font-weight: 500;
      color: ${theme.muted};
      letter-spacing: 0.01em;
      z-index: 5;
    }
  </style>
  <script src="assets/gsap.min.js"></script>
</head>
<body>
  <div id="root" data-composition-id="main" data-width="1920" data-height="1080" data-duration="${dur.toFixed(2)}">
    <canvas id="atmo-canvas" class="full-canvas" width="1920" height="1080" data-layout-allow-overflow="true"></canvas>
    <div id="vignette"></div>
    <div id="center-lockup">
      <span id="hero-figure">${prefix}<span id="num-val">0</span></span>${unit ? `<span id="hero-unit" class="mono-figure">${unit}</span>` : ""}
    </div>
    <div id="accent-rule"></div>
    <div id="hero-label">${label}</div>
  </div>
  <script>
    ${PRNG_JS}
    const DUR = ${dur.toFixed(2)};
    const THEME = ${JSON.stringify(theme)};
    const ATMO = ${JSON.stringify(atmosphere)};
    const TARGET = ${targetNum};
    const DECIMALS = ${decimals};
    const rand = mulberry32(${seed});

    const motes = Array.from({ length: 95 }, () => ({
      x: rand() * 1920,
      y: rand() * 1080,
      r: 1.0 + rand() * 3.0,
      vx: (rand() - 0.5) * 14,
      vy: -8 - rand() * 18,
      alpha: 0.14 + rand() * 0.45,
      phase: rand() * Math.PI * 2,
    }));

    const canvas = document.getElementById("atmo-canvas");
    const ctx = canvas.getContext("2d");
    const numEl = document.getElementById("num-val");
    const state = { val: TARGET * 0.15, time: 0.0 };

    function renderAtmo() {
      ctx.clearRect(0, 0, 1920, 1080);

      // Soft pulsing radial core behind figure
      const breath = 1 + 0.07 * Math.sin(state.time * 1.4);
      const rg = ctx.createRadialGradient(960, 510, 40, 960, 510, 640 * breath);
      rg.addColorStop(0, "rgba(" + (ATMO === "plasma" ? THEME.secondaryRgb : THEME.accentRgb) + ", 0.24)");
      rg.addColorStop(0.45, "rgba(" + THEME.glowRgb + ", 0.08)");
      rg.addColorStop(1, "rgba(0, 0, 0, 0)");
      ctx.fillStyle = rg;
      ctx.fillRect(0, 0, 1920, 1080);

      // Smooth atmospheric wave ribbons
      for (let layer = 0; layer < 3; layer++) {
        ctx.beginPath();
        const baseY = 540 + (layer - 1) * 115;
        for (let x = 0; x <= 1920; x += 24) {
          const y = baseY + Math.sin(x * 0.0038 + state.time * (0.65 + layer * 0.22) + layer * 1.4) * (28 + layer * 14);
          if (x === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = "rgba(" + (layer === 1 ? THEME.accentRgb : THEME.secondaryRgb) + ", " + (0.14 - layer * 0.03).toFixed(2) + ")";
        ctx.lineWidth = 2.0;
        ctx.stroke();
      }

      // Deterministic drifting atmospheric dust
      for (const m of motes) {
        const px = ((m.x + state.time * m.vx) % 1920 + 1920) % 1920;
        const py = ((m.y + state.time * m.vy) % 1080 + 1080) % 1080;
        const a = m.alpha * (0.65 + 0.35 * Math.sin(state.time * 1.8 + m.phase));
        ctx.fillStyle = "rgba(" + THEME.accentRgb + ", " + a.toFixed(3) + ")";
        ctx.beginPath();
        ctx.arc(px, py, m.r, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    function sync() {
      numEl.textContent = DECIMALS > 0
        ? state.val.toFixed(DECIMALS)
        : Math.round(state.val).toLocaleString("en-US");
      renderAtmo();
    }

    const tl = gsap.timeline({ paused: true });
    tl.fromTo("#center-lockup", { opacity: 0.88, scale: 0.96 }, { opacity: 1, scale: 1, duration: 1.0, ease: "power3.out" }, 0);
    tl.fromTo("#accent-rule", { opacity: 0.7, scaleX: 0.3 }, { opacity: 1, scaleX: 1, duration: 1.1, ease: "power3.out" }, 0.1);
    tl.fromTo("#hero-label", { opacity: 0.85, y: 14 }, { opacity: 1, y: 0, duration: 1.0, ease: "power3.out" }, 0.15);
    tl.fromTo(state, { val: TARGET * 0.15 }, { val: TARGET, duration: Math.min(3.4, DUR * 0.45), ease: "power2.out", onUpdate: sync }, 0);
    tl.fromTo(state, { time: 0 }, { time: DUR, duration: DUR, ease: "none", onUpdate: sync }, 0);

    sync();
    window.__timelines = { main: tl };
  </script>
</body>
</html>`;
}
