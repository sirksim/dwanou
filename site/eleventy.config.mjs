import { buildIssueUrl } from "./lib/issue-url.js";

const STATUS_LABELS = {
  brute: "brute — non relue",
  transcrite: "transcrite — relue une fois",
  verifiee: "vérifiée — relue deux fois",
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
