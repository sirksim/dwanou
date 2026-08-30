// Bundles src/assets/js/card.js -- the one place this site needs
// satori/@resvg/resvg-wasm on the client -- into a single self-contained
// ES module, and copies resvg's WASM binary alongside it. Both land in
// Eleventy's *input* tree (src/assets/), so its own passthrough copy is
// still the one thing that decides final _site/ layout, same as every
// other static asset.
//
// A real bundler is only needed for this one lazy-loaded chunk because
// satori's own dist build still has bare-specifier imports for its font-
// shaping dependencies (opentype.js, harfbuzzjs, fflate, ...) -- copying
// satori's file alone is not enough to make it load directly in a
// browser with no import map. The rest of the site stays plain,
// unbundled HTML/CSS/JS.

import { copyFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import esbuild from "esbuild";

const SITE_DIR = dirname(dirname(fileURLToPath(import.meta.url)));
const SRC_JS = join(SITE_DIR, "src", "assets", "js", "card.js");
const OUT_JS = join(SITE_DIR, "src", "assets", "js", "card.bundle.js");
const WASM_OUT_DIR = join(SITE_DIR, "src", "assets", "wasm");

async function main() {
  mkdirSync(WASM_OUT_DIR, { recursive: true });
  copyFileSync(
    join(SITE_DIR, "node_modules", "@resvg", "resvg-wasm", "index_bg.wasm"),
    join(WASM_OUT_DIR, "resvg.wasm")
  );
  // satori's font-shaping dependency, harfbuzzjs, is itself an Emscripten
  // module that locates its own .wasm binary via `document.currentScript`
  // -- always null for a dynamically-imported ES module, so it ends up
  // requesting a nonsensical URL (relative to whatever page happens to be
  // open) instead of a real one. card.js works around this by redirecting
  // that one fetch to this file -- see its comment for the full story.
  copyFileSync(join(SITE_DIR, "node_modules", "harfbuzzjs", "hb.wasm"), join(WASM_OUT_DIR, "hb.wasm"));

  await esbuild.build({
    entryPoints: [SRC_JS],
    outfile: OUT_JS,
    bundle: true,
    format: "esm",
    minify: true,
    target: "es2020",
    platform: "browser",
    // satori's font-shaping dependency (harfbuzzjs) ships an Emscripten
    // UMD wrapper with a dead `if (ENVIRONMENT_IS_NODE) require("fs")`
    // branch for its own Node fallback path -- never reached in a
    // browser (that check is false there), but esbuild still needs to be
    // told not to try to bundle Node builtins it will never actually run.
    external: ["fs", "path", "crypto"],
  });

  console.log(`build-card-bundle: ${OUT_JS}`);
}

await main();
