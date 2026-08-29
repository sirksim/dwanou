// Regenerates output.xml/eids.lock/tree.json for every document the site
// publishes, by shelling out to the same `python -m src.cli build` command
// documented in the repo's root README. Real documents never commit
// output.xml (see documents/README.md), so the site cannot assume a
// possibly-stale copy exists -- it always rebuilds fresh, right before
// Eleventy's global-data phase reads the result.
//
// The list below is hand-maintained on purpose (see the plan's "multi-
// document scaling" note): a glob over documents/* would let one folder
// with an unfinished/invalid meta.yaml silently break the whole site's
// build. Add a line here the day a document is ready to publish, and
// remember the matching maintenance step in
// .github/ISSUE_TEMPLATE/erreur-transcription.yml's `document` dropdown.

import { execFileSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const SITE_DIR = dirname(dirname(fileURLToPath(import.meta.url)));
export const REPO_ROOT = join(SITE_DIR, "..");

export const DOCUMENTS = [
  // The one real, public document this site is built around.
  { slug: "2026-06-02-decret-etat-urgence", published: true },
  // Not a real text (see documents/exemple-decret/README.md) -- built so
  // it stays available at /documents/exemple-decret/ for inspection, but
  // excluded from the site's own nav/search by `_data/documents.js`.
  { slug: "exemple-decret", published: false },
];

function buildOne(slug) {
  console.log(`build-documents: python -m src.cli build documents/${slug}`);
  execFileSync("python", ["-m", "src.cli", "build", `documents/${slug}`], {
    cwd: REPO_ROOT,
    stdio: "inherit",
  });
}

if (import.meta.main) {
  for (const { slug } of DOCUMENTS) buildOne(slug);
}
