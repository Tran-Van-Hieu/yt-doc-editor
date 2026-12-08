import { PRNG_JS, baseStyles, esc } from "./_shared.mjs";

export function renderArchivalCallout(spec, theme) {
  const dur = Math.max(4.0, Number(spec.durationSec || 10.0));
  const props = spec.props || {};
  const excerpt = esc(props.excerpt || props.quote || props.text || "An archival milestone recorded in silence.");
  const focusPhrase = String(props.highlight || "").trim();
  const stamp = esc(props.stamp || props.caption || props.date || "ARCHIVE RECORD");
  const hasBg = Boolean(spec.hasBgImage);
  const seed = Number(spec.seed || 404);

  let renderedText = excerpt;
  if (focusPhrase) {
    const safeFocus = esc(focusPhrase);
    renderedText = excerpt.replace(
      safeFocus,
      `<span class="hl-wrap"><span class="hl-bar"></span><span class="hl-text">${safeFocus}</span></span>`
    );
  }

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>${stamp}</title>
  <style>
    ${baseStyles(theme)}
    #bg-plate {
      position: absolute;
      inset: 0;
      width: 1920px;
      height: 1080px;
      object-fit: cover;
      filter: brightness(0.36) contrast(1.08) saturate(0.72);
      z-index: 1;
    }
    #dark-wash {
      position: absolute;
      inset: 0;
      background: radial-gradient(ellipse 80% 72% at 50% 50%, rgba(5, 7, 12, 0.50) 0%, rgba(3, 5, 9, 0.88) 100%);
      z-index: 2;
    }
    #callout-frame {
      position: absolute;
      left: 180px;
      right: 180px;
      top: 50%;
      transform: translateY(-50%);
      border-left: 4px solid ${theme.accent};
      padding: 20px 0 20px 56px;
      z-index: 5;
    }
    #stamp-txt {
      font-family: 'JetBrains Mono', monospace;
      font-size: 30px;
      letter-spacing: 0.14em;
      text-transform: uppercase;
      color: ${theme.accent};
      margin-bottom: 26px;
    }
    #excerpt-txt {
      font-family: 'Newsreader', serif;
      font-size: 62px;
      font-weight: 500;
      line-height: 1.24;
      color: ${theme.text};
      text-shadow: 0 4px 28px rgba(0, 0, 0, 0.72);
    }
    .hl-wrap {
      position: relative;
      display: inline-block;
      padding: 0 8px;
    }
    .hl-bar {
      position: absolute;
      left: 0;
      right: 0;
      bottom: 4px;
      height: 82%;
      background: rgba(${theme.accentRgb}, 0.28);
      border-bottom: 3px solid ${theme.accent};
      transform-origin: left center;
      z-index: -1;
    }
    .hl-text {
      color: #FFF7E4;
    }
  </style>
  <script src="assets/gsap.min.js"></script>
</head>
<body>
  <div id="root" data-composition-id="main" data-width="1920" data-height="1080" data-duration="${dur.toFixed(2)}">
    ${hasBg ? `<img id="bg-plate" src="assets/bg.jpg" alt="" data-layout-allow-overflow="true" />` : `<canvas id="dust-canvas" class="full-canvas" width="1920" height="1080" data-layout-allow-overflow="true"></canvas>`}
    <div id="dark-wash"></div>
    <div id="vignette"></div>
    <div id="callout-frame">
      <div id="stamp-txt">${stamp}</div>
      <div id="excerpt-txt">${renderedText}</div>
    </div>
  </div>
  <script>
    ${PRNG_JS}
    const DUR = ${dur.toFixed(2)};
    const THEME = ${JSON.stringify(theme)};
    const HAS_BG = ${hasBg ? "true" : "false"};
    const rand = mulberry32(${seed});
    const tl = gsap.timeline({ paused: true });

    if (HAS_BG) {
      tl.fromTo("#bg-plate", { scale: 1.0 }, { scale: 1.07, duration: DUR, ease: "none" }, 0);
    } else {
      const specks = Array.from({ length: 70 }, () => ({
        x: rand() * 1920,
        y: rand() * 1080,
        r: 1 + rand() * 2.0,
        vy: -6 - rand() * 10,
        a: 0.1 + rand() * 0.3,
      }));
      const c = document.getElementById("dust-canvas").getContext("2d");
      const s = { t: 0 };
      function drawDust() {
        c.clearRect(0, 0, 1920, 1080);
        for (const p of specks) {
          const py = ((p.y + s.t * p.vy) % 1080 + 1080) % 1080;
          c.fillStyle = "rgba(" + THEME.accentRgb + ", " + p.a.toFixed(3) + ")";
          c.beginPath();
          c.arc(p.x, py, p.r, 0, Math.PI * 2);
          c.fill();
        }
      }
      drawDust();
      tl.fromTo(s, { t: 0 }, { t: DUR, duration: DUR, ease: "none", onUpdate: drawDust }, 0);
    }

    tl.fromTo("#callout-frame", { opacity: 0.88, x: -16 }, { opacity: 1, x: 0, duration: 0.9, ease: "power3.out" }, 0);
    if (document.querySelector(".hl-bar")) {
      tl.fromTo(".hl-bar", { scaleX: 0.08 }, { scaleX: 1, duration: 1.2, ease: "power2.out" }, 0.35);
    }

    window.__timelines = { main: tl };
  </script>
</body>
</html>`;
}
