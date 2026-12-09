import { PRNG_JS, baseStyles, esc } from "./_shared.mjs";

export function renderSignalCurve(spec, theme) {
  const dur = Math.max(4.0, Number(spec.durationSec || 12.0));
  const props = spec.props || {};
  const title = esc(props.title || "Telemetry Signal Trajectory");
  const startLabel = esc(props.startLabel || "START");
  const endLabel = esc(props.endLabel || "CURRENT");
  const startVal = Number(props.startValue ?? 470);
  const endVal = Number(props.endValue ?? 225);
  const unit = esc(props.unit || "W");
  const yTicks = Array.isArray(props.yTicks) && props.yTicks.length >= 2
    ? props.yTicks.slice(0, 4)
    : [Math.round(Math.max(startVal, endVal)), Math.round((startVal + endVal) * 0.5), Math.round(Math.min(startVal, endVal) * 0.8)];
  const rawPts = Array.isArray(props.points) && props.points.length >= 2
    ? props.points
    : [1.0, 0.88, 0.77, 0.66, 0.55, 0.48];
  const milestoneLabel = esc(props.milestoneLabel || "");
  const seed = Number(spec.seed || 303);

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>${title}</title>
  <style>
    ${baseStyles(theme)}
    #live-value {
      font-size: 86px;
      font-weight: 700;
      color: ${theme.accent};
      text-shadow: 0 0 36px rgba(${theme.accentRgb}, 0.38);
    }
    #live-unit {
      font-size: 38px;
      color: ${theme.muted};
      margin-left: 10px;
    }
    #axis-start {
      position: absolute;
      left: 250px;
      bottom: 84px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 30px;
      color: ${theme.muted};
      z-index: 5;
    }
    #axis-end {
      position: absolute;
      right: 140px;
      bottom: 84px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 30px;
      color: ${theme.accent};
      z-index: 5;
    }
  </style>
  <script src="assets/gsap.min.js"></script>
</head>
<body>
  <div id="root" data-composition-id="main" data-width="1920" data-height="1080" data-duration="${dur.toFixed(2)}">
    <canvas id="curve-canvas" class="full-canvas" width="1920" height="1080" data-layout-allow-overflow="true"></canvas>
    <div id="vignette"></div>
    <div class="zone-headline">
      <h1 class="editorial">${title}</h1>
    </div>
    <div class="zone-readout">
      <span id="live-value" class="mono-figure">${Math.round(startVal)}</span><span id="live-unit" class="mono-figure">${unit}</span>
    </div>
    <div id="axis-start">${startLabel}</div>
    <div id="axis-end">${endLabel}</div>
  </div>
  <script>
    ${PRNG_JS}
    const DUR = ${dur.toFixed(2)};
    const THEME = ${JSON.stringify(theme)};
    const START_VAL = ${startVal};
    const END_VAL = ${endVal};
    const UNIT = ${JSON.stringify(unit)};
    const Y_TICKS = ${JSON.stringify(yTicks)};
    const NORM_PTS = ${JSON.stringify(rawPts)};
    const MILESTONE = ${JSON.stringify(milestoneLabel)};
    const rand = mulberry32(${seed});

    const bgStars = Array.from({ length: 60 }, () => ({
      x: rand() * 1920,
      y: rand() * 1080,
      r: 0.8 + rand() * 1.4,
      a: 0.1 + rand() * 0.28,
    }));

    const canvas = document.getElementById("curve-canvas");
    const ctx = canvas.getContext("2d");
    const valEl = document.getElementById("live-value");
    const state = { progress: 0.08, readout: START_VAL, time: 0 };

    // Strictly separated plot margins so top readout (top=72) & Y ticks (x<=225) NEVER collide
    const plotL = 250;
    const plotR = 1780;
    const plotT = 270;
    const plotB = 910;
    const plotW = plotR - plotL;
    const plotH = plotB - plotT;

    const minTick = Math.min(...Y_TICKS, START_VAL, END_VAL);
    const maxTick = Math.max(...Y_TICKS, START_VAL, END_VAL);
    const span = Math.max(1e-6, maxTick - minTick);

    function sampleNorm(u) {
      const scaled = u * (NORM_PTS.length - 1);
      const i0 = Math.min(NORM_PTS.length - 2, Math.floor(scaled));
      const frac = scaled - i0;
      const v = NORM_PTS[i0] * (1 - frac) + NORM_PTS[i0 + 1] * frac;
      return plotB - Math.max(0.06, Math.min(0.94, v)) * plotH;
    }

    function drawCurve() {
      ctx.clearRect(0, 0, 1920, 1080);

      for (const s of bgStars) {
        ctx.fillStyle = "rgba(255, 255, 255, " + s.a.toFixed(3) + ")";
        ctx.beginPath();
        ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
        ctx.fill();
      }

      // Clean horizontal gridlines + 28px right-aligned Y labels at x = 225
      ctx.font = "500 28px 'JetBrains Mono', monospace";
      ctx.textAlign = "right";
      ctx.textBaseline = "middle";
      Y_TICKS.forEach((tick) => {
        const norm = (Number(tick) - minTick) / span;
        const y = plotB - (0.08 + norm * 0.84) * plotH;
        ctx.strokeStyle = "rgba(255, 255, 255, 0.08)";
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.moveTo(plotL, y);
        ctx.lineTo(plotR, y);
        ctx.stroke();

        ctx.fillStyle = THEME.muted;
        ctx.fillText(String(tick) + " " + UNIT, plotL - 26, y);
      });

      // Baseline axis
      ctx.strokeStyle = "rgba(255, 255, 255, 0.22)";
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      ctx.moveTo(plotL, plotB);
      ctx.lineTo(plotR, plotB);
      ctx.stroke();

      const steps = 160;
      const headX = plotL + state.progress * plotW;
      const headY = sampleNorm(state.progress);

      // Soft translucent gradient fill under active curve
      ctx.beginPath();
      ctx.moveTo(plotL, plotB);
      for (let i = 0; i <= steps; i++) {
        const u = (i / steps) * state.progress;
        ctx.lineTo(plotL + u * plotW, sampleNorm(u));
      }
      ctx.lineTo(headX, plotB);
      ctx.closePath();
      const fillGrad = ctx.createLinearGradient(0, plotT, 0, plotB);
      fillGrad.addColorStop(0, "rgba(" + THEME.accentRgb + ", 0.28)");
      fillGrad.addColorStop(1, "rgba(" + THEME.accentRgb + ", 0.0)");
      ctx.fillStyle = fillGrad;
      ctx.fill();

      // Main glowing curve
      ctx.beginPath();
      for (let i = 0; i <= steps; i++) {
        const u = (i / steps) * state.progress;
        const x = plotL + u * plotW;
        const y = sampleNorm(u);
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.strokeStyle = THEME.accent;
      ctx.lineWidth = 4.5;
      ctx.lineCap = "round";
      ctx.stroke();

      if (MILESTONE && state.progress > 0.72) {
        const mx = plotL + 0.72 * plotW;
        const my = sampleNorm(0.72);
        ctx.save();
        ctx.setLineDash([6, 6]);
        ctx.strokeStyle = "rgba(" + THEME.secondaryRgb + ", 0.55)";
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.moveTo(mx, plotT + 20);
        ctx.lineTo(mx, plotB);
        ctx.stroke();
        ctx.restore();
        ctx.font = "600 28px 'Inter', sans-serif";
        ctx.textAlign = "center";
        ctx.fillStyle = THEME.secondary;
        ctx.fillText(MILESTONE, mx, Math.max(plotT + 22, my - 56));
      }

      // Live pulsing beacon at curve tip
      const pulse = 1 + 0.14 * Math.sin(state.time * 4.5);
      const glow = ctx.createRadialGradient(headX, headY, 3, headX, headY, 36 * pulse);
      glow.addColorStop(0, "#FFFFFF");
      glow.addColorStop(0.35, THEME.accent);
      glow.addColorStop(1, "rgba(" + THEME.accentRgb + ", 0)");
      ctx.fillStyle = glow;
      ctx.beginPath();
      ctx.arc(headX, headY, 36 * pulse, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = "#FFFFFF";
      ctx.beginPath();
      ctx.arc(headX, headY, 6, 0, Math.PI * 2);
      ctx.fill();
    }

    function sync() {
      valEl.textContent = Math.round(state.readout).toLocaleString("en-US");
      drawCurve();
    }

    const tl = gsap.timeline({ paused: true });
    tl.fromTo(".zone-headline", { opacity: 0.88, y: 10 }, { opacity: 1, y: 0, duration: 0.8, ease: "power3.out" }, 0);
    tl.fromTo(".zone-readout", { opacity: 0.88, y: 10 }, { opacity: 1, y: 0, duration: 0.8, ease: "power3.out" }, 0);
    tl.fromTo(state, { progress: 0.08, readout: START_VAL }, { progress: 1.0, readout: END_VAL, duration: DUR * 0.85, ease: "power2.inOut", onUpdate: sync }, 0);
    tl.fromTo(state, { time: 0 }, { time: DUR, duration: DUR, ease: "none", onUpdate: sync }, 0);

    sync();
    window.__timelines = { main: tl };
  </script>
</body>
</html>`;
}
