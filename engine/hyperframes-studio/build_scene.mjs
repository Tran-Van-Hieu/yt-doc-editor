import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { renderArchivalCallout } from "./templates/archival_callout.mjs";
import { renderCleanComparison } from "./templates/clean_comparison.mjs";
import { renderHeroMetric } from "./templates/hero_metric.mjs";
import { renderMinimalThesisQuote } from "./templates/minimal_thesis_quote.mjs";
import { renderOrbitalTrajectory } from "./templates/orbital_trajectory.mjs";
import { renderSignalCurve } from "./templates/signal_curve.mjs";

const STUDIO_DIR = path.dirname(fileURLToPath(import.meta.url));
const PALETTES = JSON.parse(
  fs.readFileSync(path.join(STUDIO_DIR, "theme_palettes.json"), "utf-8")
);

const RENDERERS = {
  orbital_trajectory: renderOrbitalTrajectory,
  hero_metric: renderHeroMetric,
  clean_comparison: renderCleanComparison,
  signal_curve: renderSignalCurve,
  archival_callout: renderArchivalCallout,
  minimal_thesis_quote: renderMinimalThesisQuote,
};

function parseArgs(argv) {
  const out = {};
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--spec" && argv[i + 1]) {
      out.spec = argv[++i];
    } else if (argv[i] === "--out-dir" && argv[i + 1]) {
      out.outDir = argv[++i];
    }
  }
  if (!out.spec || !out.outDir) {
    throw new Error("Usage: node build_scene.mjs --spec <spec.json> --out-dir <scene_dir>");
  }
  return out;
}

function main() {
  const { spec: specPath, outDir } = parseArgs(process.argv.slice(2));
  const spec = JSON.parse(fs.readFileSync(specPath, "utf-8"));
  const tplName = String(spec.template || "minimal_thesis_quote");
  const renderer = RENDERERS[tplName];
  if (!renderer) {
    throw new Error(`Unknown HyperFrames template '${tplName}'. Valid: ${Object.keys(RENDERERS).join(", ")}`);
  }

  const genre = String(spec.genre || "science_nature");
  const theme = PALETTES[genre] || PALETTES.science_nature;

  const assetsDir = path.join(outDir, "assets");
  const fontsDst = path.join(assetsDir, "fonts");
  fs.mkdirSync(fontsDst, { recursive: true });

  const gsapSrc = path.join(STUDIO_DIR, "node_modules", "gsap", "dist", "gsap.min.js");
  if (!fs.existsSync(gsapSrc)) {
    throw new Error(`Missing gsap.min.js at ${gsapSrc}. Run npm install in hyperframes-studio.`);
  }
  fs.copyFileSync(gsapSrc, path.join(assetsDir, "gsap.min.js"));

  const fontsSrc = path.join(STUDIO_DIR, "shared_fonts");
  if (fs.existsSync(fontsSrc)) {
    for (const fname of fs.readdirSync(fontsSrc)) {
      if (fname.endsWith(".woff2")) {
        fs.copyFileSync(path.join(fontsSrc, fname), path.join(fontsDst, fname));
      }
    }
  }

  let hasBgImage = false;
  if (spec.bgImage && fs.existsSync(spec.bgImage)) {
    fs.copyFileSync(spec.bgImage, path.join(assetsDir, "bg.jpg"));
    hasBgImage = true;
  }

  const html = renderer({ ...spec, hasBgImage }, theme);
  fs.writeFileSync(path.join(outDir, "index.html"), html, "utf-8");
  console.log(JSON.stringify({ ok: true, template: tplName, outDir, hasBgImage }));
}

main();
