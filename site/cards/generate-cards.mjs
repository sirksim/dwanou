// Build-time "share as image" cards: one PNG per addressable block, via
// satori (layout + SVG) + @resvg/resvg-js (SVG -> PNG rasterization) --
// no headless browser. Imports the *same* lib/akn-parser.js + lib/subids.js
// + lib/citation-label.js the Eleventy data layer uses, so a card and the
// website's own block never drift into two different definitions of
// "what's shareable" (see the plan).
//
// Run standalone (`bun cards/generate-cards.mjs`) before the Eleventy
// build, since it writes into Eleventy's *input* tree
// (src/assets/cards/<slug>/<subId>.png) -- Eleventy's own passthrough copy
// is the one thing that decides final _site/ layout.

import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import satori from "satori";
import { Resvg } from "@resvg/resvg-js";
import QRCode from "qrcode";

import { parseAkn } from "../lib/akn-parser.js";
import { assignSubIds } from "../lib/subids.js";
import { assignLabels } from "../lib/citation-label.js";
import { DOCUMENTS, REPO_ROOT } from "../scripts/build-documents.mjs";

const CARDS_DIR = dirname(fileURLToPath(import.meta.url));
const SITE_DIR = dirname(CARDS_DIR);
const OUT_DIR = join(SITE_DIR, "src", "assets", "cards");
const SITE_BASE_URL = process.env.SITE_BASE_URL || "https://dwanou.ht";

const FONT_REGULAR = readFileSync(join(CARDS_DIR, "fonts", "PTSans-Regular.ttf"));
const FONT_BOLD = readFileSync(join(CARDS_DIR, "fonts", "PTSans-Bold.ttf"));
const FONTS = [
  { name: "PT Sans", data: FONT_REGULAR, weight: 400, style: "normal" },
  { name: "PT Sans", data: FONT_BOLD, weight: 700, style: "normal" },
];

const STATUS_STYLE = {
  brute: { bg: "#fdecea", fg: "#8a2c1d", label: "BRUTE — NON RELUE" },
  transcrite: { bg: "#eaf1fb", fg: "#0a4d8c", label: "TRANSCRITE" },
  verifiee: { bg: "#e9f7ef", fg: "#1e6b3a", label: "VÉRIFIÉE" },
};

// The addressable block kinds this site gives an actions row to (matches
// blocks.njk exactly) -- a hierarchy level, formula, or narrative block
// never gets a card, same as it never gets a "Partager en image" button.
const CARD_KINDS = new Set(["article", "paragraph", "item", "citation", "recital", "signature"]);

function truncate(text, max) {
  if (!text) return "";
  const clean = text.replace(/\s+/g, " ").trim();
  return clean.length > max ? `${clean.slice(0, max - 1).trimEnd()}…` : clean;
}

function collectCardBlocks(docModel) {
  const blocks = [];
  function walk(nodes) {
    for (const node of nodes || []) {
      if (CARD_KINDS.has(node.kind) && node.subId) blocks.push(node);
      if (node.children) walk(node.children);
    }
  }
  walk(docModel.preamble);
  walk(docModel.body);
  if (docModel.conclusions.signatures) walk(docModel.conclusions.signatures.children);
  return blocks;
}

function cardElement({ docLabel, status, label, text, qrDataUrl }) {
  const style = STATUS_STYLE[status] || STATUS_STYLE.brute;
  return {
    type: "div",
    props: {
      style: {
        display: "flex",
        flexDirection: "column",
        width: "1200px",
        height: "630px",
        padding: "64px",
        backgroundColor: "#ffffff",
        fontFamily: "PT Sans",
        color: "#1a1a1a",
      },
      children: [
        {
          type: "div",
          props: {
            style: { display: "flex", justifyContent: "space-between", alignItems: "center" },
            children: [
              { type: "div", props: { style: { display: "flex", fontSize: 28, color: "#5a5a5a" }, children: truncate(docLabel, 60) } },
              {
                type: "div",
                props: {
                  style: {
                    display: "flex",
                    fontSize: 22,
                    fontWeight: 700,
                    color: style.fg,
                    backgroundColor: style.bg,
                    padding: "8px 22px",
                    borderRadius: 999,
                  },
                  children: style.label,
                },
              },
            ],
          },
        },
        {
          type: "div",
          props: {
            style: { display: "flex", fontSize: 42, fontWeight: 700, marginTop: 44 },
            children: label,
          },
        },
        {
          type: "div",
          props: {
            style: { display: "flex", fontSize: 34, marginTop: 24, lineHeight: 1.4, flexGrow: 1 },
            children: truncate(text, 320),
          },
        },
        {
          type: "div",
          props: {
            style: { display: "flex", alignItems: "center", justifyContent: "space-between", marginTop: 24 },
            children: [
              { type: "div", props: { style: { display: "flex", fontSize: 24, color: "#5a5a5a" }, children: "dwanou.ht — transcription non officielle" } },
              { type: "img", props: { src: qrDataUrl, width: 110, height: 110 } },
            ],
          },
        },
      ],
    },
  };
}

async function renderCard(node, { docLabel, status, slug }) {
  const url = `${SITE_BASE_URL}/documents/${slug}/#${node.subId}`;
  const qrDataUrl = await QRCode.toDataURL(url, { margin: 1, width: 220 });
  const svg = await satori(
    cardElement({ docLabel, status, label: node.label || node.num || "", text: node.text || "", qrDataUrl }),
    { width: 1200, height: 630, fonts: FONTS }
  );
  return new Resvg(svg).render().asPng();
}

async function generateForDocument({ slug }) {
  const dir = join(REPO_ROOT, "documents", slug);
  const outputXmlPath = join(dir, "output.xml");
  const doc = assignLabels(assignSubIds(parseAkn(readFileSync(outputXmlPath, "utf-8"))));
  const status = doc.meta.transcription.status;
  const docLabel = `${doc.meta.publication?.name || ""} — ${doc.meta.publication?.number || slug}`;

  const outDir = join(OUT_DIR, slug);
  mkdirSync(outDir, { recursive: true });

  const blocks = collectCardBlocks(doc);
  console.log(`generate-cards: ${slug} — ${blocks.length} card(s)`);
  for (const node of blocks) {
    const png = await renderCard(node, { docLabel, status, slug });
    writeFileSync(join(outDir, `${node.subId}.png`), png);
  }
}

if (import.meta.main) {
  for (const doc of DOCUMENTS) {
    await generateForDocument(doc);
  }
}
