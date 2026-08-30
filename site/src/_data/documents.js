// Eleventy global data: `documents` -- one entry per document declared in
// scripts/build-documents.mjs, each already parsed, sub-id'd, labeled, and
// (when a tree.json is available) provenance-zipped, ready for templates
// to render and paginate over.
//
// This file only *reads* documents/<slug>/{output.xml,tree.json} -- it
// never invokes Python itself, so the data layer stays pure JS and
// independently testable (see ../../lib/*). `bun run build` always runs
// scripts/build-documents.mjs first to make sure those files are fresh.

import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { parseAkn } from "../../lib/akn-parser.js";
import { assignSubIds } from "../../lib/subids.js";
import { assignLabels } from "../../lib/citation-label.js";
import { zipProvenance } from "../../lib/provenance-zip.js";
import { assignQrCodes } from "../../lib/qr.js";
import { DOCUMENTS, REPO_ROOT } from "../../scripts/build-documents.mjs";
import site from "./site.js";

async function loadDocument({ slug, published }) {
  const dir = join(REPO_ROOT, "documents", slug);
  const outputXmlPath = join(dir, "output.xml");
  if (!existsSync(outputXmlPath)) {
    throw new Error(
      `_data/documents.js: ${outputXmlPath} is missing -- run \`bun run build:documents\` ` +
        `(or \`python -m src.cli build documents/${slug}\`) before building the site.`
    );
  }

  const doc = assignLabels(assignSubIds(parseAkn(readFileSync(outputXmlPath, "utf-8"))));

  const treeJsonPath = join(dir, "tree.json");
  const treeJson = existsSync(treeJsonPath) ? JSON.parse(readFileSync(treeJsonPath, "utf-8")) : null;
  zipProvenance(doc, treeJson, {
    onWarning: (message) => console.warn(`_data/documents.js (${slug}): ${message}`),
  });

  await assignQrCodes(doc, `${site.baseUrl}/documents/${slug}/`);

  return { slug, published, doc };
}

export default async function () {
  return Promise.all(DOCUMENTS.map(loadDocument));
}
