// Builds the pre-filled GitHub "Erreur de transcription" issue URL for one
// block, against the exact field ids in
// .github/ISSUE_TEMPLATE/erreur-transcription.yml: document (dropdown),
// provision, permalink, texte-transcrit, texte-correct, capture.
//
// `texte-correct` and `capture` are deliberately never pre-filled -- that
// text is the reporter's own correction, prefilling it would put words in
// their mouth.

const REPO = "sirksim/dwanou";

/** `[27]` -> "L27"; `[27, 28]` -> "L27-L28" (GitHub's own blob line-anchor
 * syntax). */
function lineAnchor(lines) {
  if (!lines || lines.length === 0) return "";
  const start = Math.min(...lines);
  const end = Math.max(...lines);
  return start === end ? `L${start}` : `L${start}-L${end}`;
}

/** `node` must already have gone through `assignSubIds` (for `.label`,
 * from citation-label.js) and, ideally, `zipProvenance` (for
 * `.sourceLines` -- its absence just means the URL omits `permalink`,
 * never an error). `commitSha` is the deploying commit
 * (`SITE_COMMIT_SHA` in CI), so the permalink freezes exactly the way the
 * issue template's own instructions ask a human reporter to freeze one by
 * hand ("select the lines, press y"). */
export function buildIssueUrl(node, { slug, commitSha }) {
  const params = new URLSearchParams();
  params.set("template", "erreur-transcription.yml");
  params.set("document", slug);
  if (node.label) params.set("provision", node.label);
  if (node.sourceLines && node.sourceLines.length && commitSha) {
    params.set(
      "permalink",
      `https://github.com/${REPO}/blob/${commitSha}/documents/${slug}/transcription.txt#${lineAnchor(
        node.sourceLines
      )}`
    );
  }
  if (node.text) params.set("texte-transcrit", node.text);
  return `https://github.com/${REPO}/issues/new?${params.toString()}`;
}
