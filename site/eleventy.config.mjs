import { buildIssueUrl } from "./lib/issue-url.js";

const STATUS_LABELS = {
  brute: "brute — non relue",
  transcrite: "transcrite — relue une fois",
  verifiee: "vérifiée — relue deux fois",
};

export default function (eleventyConfig) {
  // Cards (satori output) and hand-written assets both live under
  // src/assets/ -- Eleventy's own passthrough copy is the one thing that
  // decides final _site/ layout, per the plan (cards/generate-cards.mjs
  // only ever writes into the *input* tree, never touches _site directly).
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
