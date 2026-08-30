import { buildIssueUrl } from "./lib/issue-url.js";
import { formatFrenchDate } from "./lib/french-date.js";

const STATUS_LABELS = {
  brute: "brute — non relue",
  transcrite: "transcrite — relue une fois",
  verifiee: "vérifiée — relue deux fois",
};

// The documents list shows the same three statuses more tersely than the
// document page's own banner (STATUS_LABELS above): only "brute" -- the
// one a reader most needs a caveat about before trusting the text --
// keeps its explanatory suffix.
const SHORT_STATUS_LABELS = {
  brute: "brute — non relue",
  transcrite: "transcrite",
  verifiee: "vérifiée",
};

// meta.yaml's own free-text `type` field (decret/loi/arrete/ordonnance),
// capitalized for display -- an unrecognized value still gets a
// reasonable capitalized fallback rather than showing raw and lowercase.
const TYPE_LABELS = {
  decret: "Décret",
  loi: "Loi",
  arrete: "Arrêté",
  ordonnance: "Ordonnance",
};

export default function (eleventyConfig) {
  // Hand-written assets, the client card bundle, resvg's WASM binary, and
  // the two embedded fonts all live under src/assets/ -- Eleventy's own
  // passthrough copy is the one thing that decides final _site/ layout.
  // Share-card *images* are never pre-generated here (see
  // src/assets/js/card.js): a QR code is the one small, genuinely
  // build-time-cheap per-block image this site still produces.
  eleventyConfig.addPassthroughCopy("src/assets");

  eleventyConfig.addFilter("json", (value) => JSON.stringify(value));
  eleventyConfig.addFilter("statusLabel", (status) => STATUS_LABELS[status] || status);
  eleventyConfig.addFilter("shortStatusLabel", (status) => SHORT_STATUS_LABELS[status] || status);
  eleventyConfig.addFilter(
    "docTypeLabel",
    (type) => TYPE_LABELS[type] || (type ? type[0].toUpperCase() + type.slice(1) : type)
  );
  eleventyConfig.addFilter("frenchDate", formatFrenchDate);
  // Reuses the exact, unit-tested URL builder from lib/issue-url.js rather
  // than re-implementing query-string construction inside a template.
  eleventyConfig.addFilter("issueUrl", (node, slug, commitSha) => buildIssueUrl(node, { slug, commitSha }));

  return {
    dir: {
      input: "src",
      includes: "_includes",
      data: "_data",
      output: "_site",
    },
    templateFormats: ["njk", "html"],
    htmlTemplateEngine: "njk",
    markdownTemplateEngine: "njk",
  };
}
