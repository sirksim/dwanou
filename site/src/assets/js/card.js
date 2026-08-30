// Client-side "share as image" card generation -- the whole reason this
// file exists separately from blocks.js is so it's never fetched until
// someone actually clicks "Partager en image" (see build-card-bundle.mjs
// and blocks.js's dynamic import()). Nothing here is pre-rendered or
// stored anywhere; site/lib/card-layout.js is the single shared source of
// the card's design, so this can never silently drift from what
// test/card-layout.test.js asserts.
//
// blocks.js installs a small fetch redirect (for satori's harfbuzzjs
// dependency's own .wasm binary) *before* dynamically importing this
// module -- see its comment for why that has to happen there and not
// here: harfbuzz's Emscripten wrapper starts trying to fetch it the
// moment this module is evaluated, not when satori() is first called.

import satori from "satori";
import { Resvg, initWasm } from "@resvg/resvg-wasm";
import { buildCardTree } from "../../../lib/card-layout.js";

const WASM_URL = "/assets/wasm/resvg.wasm";
const FONT_URLS = {
  regular: "/assets/fonts/PTSans-Regular.ttf",
  bold: "/assets/fonts/PTSans-Bold.ttf",
};

let wasmReady = null;
function ensureWasm() {
  if (!wasmReady) wasmReady = initWasm(fetch(WASM_URL));
  return wasmReady;
}

let fontsReady = null;
function loadFonts() {
  if (!fontsReady) {
    fontsReady = Promise.all([
      fetch(FONT_URLS.regular).then((r) => r.arrayBuffer()),
      fetch(FONT_URLS.bold).then((r) => r.arrayBuffer()),
    ]);
  }
  return fontsReady;
}

/** Reads the block's own data-* attributes (already server-rendered --
 * this never re-parses the AKN XML), builds the card, and triggers a
 * browser download. Throws on failure; the caller (blocks.js) is
 * responsible for surfacing that to the user. */
export async function shareBlockAsImage(block) {
  const [[regular, bold]] = await Promise.all([loadFonts(), ensureWasm()]);

  const { tree, width, height } = buildCardTree({
    docLabel: block.dataset.doclabel,
    status: block.dataset.status,
    label: block.dataset.label,
    text: block.dataset.text,
    qrDataUrl: block.dataset.qr,
  });

  const fonts = [
    { name: "PT Sans", data: regular, weight: 400, style: "normal" },
    { name: "PT Sans", data: bold, weight: 700, style: "normal" },
  ];
  const svg = await satori(tree, { width, height, fonts });

  const png = new Resvg(svg, {
    font: { fontBuffers: [new Uint8Array(regular), new Uint8Array(bold)], defaultFontFamily: "PT Sans" },
  })
    .render()
    .asPng();

  const url = URL.createObjectURL(new Blob([png], { type: "image/png" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = `${block.dataset.subid || "dwanou"}.png`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
