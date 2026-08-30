// Attaches a small embedded QR-code SVG data-URI to every addressable
// block, pointing at that block's own canonical deep link. This stays a
// normal build-time step (unlike the share-card PNGs, see card.js) since
// a QR code is a few KB of markup, nothing like the disk cost of a
// rasterized card -- no reason to also port the `qrcode` package into the
// browser bundle for it.
//
// Lives in the JS data layer (called from _data/documents.js) rather than
// as a Nunjucks filter: an async filter used inside a macro that also
// uses `caller()` (blockShell does both) doesn't compose in Nunjucks --
// computing this once per node, ahead of time, sidesteps that entirely
// and matches how subids.js/citation-label.js already work.

import QRCode from "qrcode";

// Exactly the block kinds blocks.njk wraps in blockShell (and therefore
// the only ones that ever render a "Partager en image" button) -- a
// hierarchy level, for instance, gets an id but no actions row, so a QR
// code for it would just be unused work.
const ADDRESSABLE_KINDS = new Set(["article", "paragraph", "item", "citation", "recital", "signature"]);

async function walk(nodes, canonicalUrl) {
  for (const node of nodes || []) {
    if (node.subId && ADDRESSABLE_KINDS.has(node.kind)) {
      const svg = await QRCode.toString(`${canonicalUrl}#${node.subId}`, { type: "svg", margin: 1, width: 220 });
      node.qrDataUrl = `data:image/svg+xml;base64,${Buffer.from(svg).toString("base64")}`;
    }
    if (node.children) await walk(node.children, canonicalUrl);
  }
}

/** Mutates `docModel` in place, adding `qrDataUrl` to every node with a
 * `subId`, and returns it. Must run after `assignSubIds`. */
export async function assignQrCodes(docModel, canonicalUrl) {
  await walk(docModel.preamble, canonicalUrl);
  await walk(docModel.body, canonicalUrl);
  if (docModel.conclusions.signatures) await walk(docModel.conclusions.signatures.children, canonicalUrl);
  return docModel;
}
