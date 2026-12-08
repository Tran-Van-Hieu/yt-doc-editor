import { PRNG_JS, baseStyles, esc } from "./_shared.mjs";

export function renderOrbitalTrajectory(spec, theme) {
  const dur = Math.max(4.0, Number(spec.durationSec || 12.0));
  const props = spec.props || {};
  const title = esc(props.title || spec.title || "Orbital Trajectory");
  const counterTarget = Number(props.counterTarget ?? 121.6);
  const counterDecimals = Number(props.counterDecimals ?? (Number.isInteger(counterTarget) ? 0 : 1));
  const counterUnit = esc(props.counterUnit || props.unit || "AU");
  const rings = Array.isArray(props.rings) && props.rings.length >= 2
    ? props.rings.slice(0, 3)
    : [
        { label: "EARTH", r: 95, tiltX: 0.42 },
        { label: "SATURN", r: 235, tiltX: 0.42 },
        { label: "HELIOPAUSE", r: 410, tiltX: 0.42, dash: true },
      ];
  const seed = Number(spec.seed || 42);

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>${title}</title>
  <style>
    ${baseStyles(theme)}
    #readout-val {
      font-size: 74px;
      font-weight: 700;
      color: ${theme.accent};
      text-shadow: 0 0 36px rgba(${theme.accentRgb}, 0.35);
    }
    #readout-unit {
      font-family: 'Inter', sans-serif;
      font-size: 32px;
      font-weight: 600;
      color: ${theme.muted};
      margin-left: 10px;
    }
  </style>
  <script src="assets/gsap.min.js"></script>
</head>
<body>
  <div id="root" data-composition-id="main" data-width="1920" data-height="1080" data-duration="${dur.toFixed(2)}">
    <canvas id="scene-canvas" class="full-canvas" width="1920" height="1080" data-layout-allow-overflow="true"></canvas>
    <div id="vignette"></div>
    <div class="zone-headline">
      <h1 class="editorial">${title}</h1>
    </div>
    <div class="zone-readout">
      <span id="readout-val" class="mono-figure">0</span><span id="readout-unit">${counterUnit}</span>
    </div>
  </div>
  <script>
    ${PRNG_JS}
    const DUR = ${dur.toFixed(2)};
    const THEME = ${JSON.stringify(theme)};
    const RINGS = ${JSON.stringify(rings)};
    const TARGET = ${counterTarget};
    const DECIMALS = ${counterDecimals};
    const rand = mulberry32(${seed});

    const stars = Array.from({ length: 240 }, () => ({
      x: rand() * 1920,
      y: rand() * 1080,
      r: 0.5 + rand() * 1.9,
      alpha: 0.16 + rand() * 0.65,
      tw: rand() * Math.PI * 2,
      sp: 0.5 + rand() * 1.5,
    }));

    const dust = Array.from({ length: 48 }, () => ({
      ang: rand() * Math.PI * 2,
      rad: 80 + rand() * 380,
      speed: 0.04 + rand() * 0.08,
      size: 1.0 + rand() * 1.8,
      alpha: 0.15 + rand() * 0.45,
    }));

    const canvas = document.getElementById("scene-canvas");
    const ctx = canvas.getContext("2d");
    const state = { progress: 0.08, counter: TARGET * 0.05, time: 0.0 };
    const cx = 960;
    const cy = 610;
    const tilt = 0.42;

    function curvePoint(t) {
      const angle = -2.4 + t * 2.95;
      const rx = 50 + Math.pow(t, 0.92) * 530;
      return {
        x: cx + Math.cos(angle) * rx * 1.18,
        y: cy + Math.sin(angle) * rx * tilt - t * 38,
      };
    }

    function drawFrame() {
      ctx.clearRect(0, 0, 1920, 1080);

      for (const s of stars) {
        const tw = 0.72 + 0.28 * Math.sin(state.time * s.sp + s.tw);
        ctx.fillStyle = "rgba(235, 240, 255, " + (s.alpha * tw).toFixed(3) + ")";
        ctx.beginPath();
        ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
        ctx.fill();
      }

      // Outer faint halo around system center
      const halo = ctx.createRadialGradient(cx, cy, 40, cx, cy, 560);
      halo.addColorStop(0, "rgba(" + THEME.accentRgb + ", 0.14)");
      halo.addColorStop(0.55, "rgba(" + THEME.secondaryRgb + ", 0.06)");
      halo.addColorStop(1, "rgba(0, 0, 0, 0)");
      ctx.fillStyle = halo;
      ctx.fillRect(0, 0, 1920, 1080);

      // Orbital rings
      RINGS.forEach((ring, idx) => {
        const rx = Number(ring.r || 120) * 1.28;
        const ry = rx * tilt;
        ctx.save();
        ctx.beginPath();
        if (ring.dash) ctx.setLineDash([7, 9]);
        ctx.ellipse(cx, cy, rx, ry, -0.08, 0, Math.PI * 2);
        ctx.strokeStyle = idx === RINGS.length - 1
          ? "rgba(" + THEME.secondaryRgb + ", 0.55)"
          : "rgba(242, 239, 233, 0.20)";
        ctx.lineWidth = idx === RINGS.length - 1 ? 2.2 : 1.3;
        ctx.stroke();
        ctx.restore();

        // Crisp 28px landmark label neatly placed on bottom-right arc without clutter
        const lx = cx + Math.cos(0.45 + idx * 0.18) * rx;
        const ly = cy + Math.sin(0.45 + idx * 0.18) * ry + 34;
        ctx.font = "600 28px 'JetBrains Mono', monospace";
        ctx.fillStyle = idx === RINGS.length - 1 ? THEME.secondary : THEME.muted;
        ctx.fillText(String(ring.label || "").toUpperCase(), lx - 24, ly);
      });

      // Ambient drifting particles on ecliptic
      for (const d of dust) {
        const a = d.ang + state.time * d.speed;
        const px = cx + Math.cos(a) * d.rad * 1.25;
        const py = cy + Math.sin(a) * d.rad * tilt;
        ctx.fillStyle = "rgba(" + THEME.secondaryRgb + ", " + d.alpha.toFixed(3) + ")";
        ctx.beginPath();
        ctx.arc(px, py, d.size, 0, Math.PI * 2);
        ctx.fill();
      }

      // Central star glow
      const sunGlow = ctx.createRadialGradient(cx, cy, 4, cx, cy, 62);
      sunGlow.addColorStop(0, "#FFF6DE");
      sunGlow.addColorStop(0.28, THEME.accent);
      sunGlow.addColorStop(1, "rgba(" + THEME.accentRgb + ", 0)");
      ctx.fillStyle = sunGlow;
      ctx.beginPath();
      ctx.arc(cx, cy, 62, 0, Math.PI * 2);
      ctx.fill();

      // Trajectory sweep trail
      const steps = 140;
      ctx.save();
      ctx.beginPath();
      for (let i = 0; i <= steps; i++) {
        const pt = curvePoint((i / steps) * state.progress);
        if (i === 0) ctx.moveTo(pt.x, pt.y);
        else ctx.lineTo(pt.x, pt.y);
      }
      ctx.strokeStyle = "rgba(" + THEME.accentRgb + ", 0.25)";
      ctx.lineWidth = 10;
      ctx.lineCap = "round";
      ctx.stroke();

      ctx.strokeStyle = THEME.accent;
      ctx.lineWidth = 3.2;
      ctx.stroke();
      ctx.restore();

      // Active spacecraft probe head
      const head = curvePoint(state.progress);
      const pulse = 1 + 0.14 * Math.sin(state.time * 4.2);
      const pg = ctx.createRadialGradient(head.x, head.y, 2, head.x, head.y, 34 * pulse);
      pg.addColorStop(0, "#FFFFFF");
      pg.addColorStop(0.35, THEME.accent);
      pg.addColorStop(1, "rgba(" + THEME.accentRgb + ", 0)");
      ctx.fillStyle = pg;
      ctx.beginPath();
      ctx.arc(head.x, head.y, 34 * pulse, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = "#FFFFFF";
      ctx.beginPath();
      ctx.arc(head.x, head.y, 5.5, 0, Math.PI * 2);
      ctx.fill();
    }

    const valEl = document.getElementById("readout-val");
    function syncDom() {
      valEl.textContent = DECIMALS > 0 ? state.counter.toFixed(DECIMALS) : Math.round(state.counter).toLocaleString("en-US");
      drawFrame();
    }

    const tl = gsap.timeline({ paused: true });
    tl.fromTo(".zone-headline", { opacity: 0.88, y: 12 }, { opacity: 1, y: 0, duration: 0.9, ease: "power3.out" }, 0);
    tl.fromTo(".zone-readout", { opacity: 0.88, y: 12 }, { opacity: 1, y: 0, duration: 0.9, ease: "power3.out" }, 0);
    tl.fromTo(state, { progress: 0.08 }, { progress: 0.94, duration: DUR * 0.86, ease: "power2.inOut", onUpdate: syncDom }, 0);
    tl.fromTo(state, { counter: TARGET * 0.05 }, { counter: TARGET, duration: DUR * 0.84, ease: "power2.out", onUpdate: syncDom }, 0);
    tl.fromTo(state, { time: 0 }, { time: DUR, duration: DUR, ease: "none", onUpdate: syncDom }, 0);

    syncDom();
    window.__timelines = { main: tl };
  </script>
</body>
</html>`;
}
