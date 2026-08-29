// Recovers, for every block in a parsed AKN document, the exact
// transcription.txt line range that produced it -- without teaching this
// site anything about the Python parser's internals, and without needing
// eIds to line up between the two files (tree.json has none: it's written
// by `src/cli.py::cmd_build` *before* `eids.assign()` runs).
//
// The trick is that `tree.json` and `output.xml` are two different
// serializations of the exact same in-memory tree, written back-to-back in
// the same build, so walking both in the same recursive-descent order --
// tree.json's `root.children = [preface, preamble, body, conclusions]`,
// each node's own `children` array in document order -- lines them up
// node-for-node. This is deliberately positional, not eId-matched: it's
// presentation-layer plumbing for a "view the exact source lines" / a more
// precise GitHub-issue permalink, never a citable anchor in its own right.

/** Copies `treeNode.provenance.lines` onto `xmlNode.sourceLines`, then
 * recurses into both nodes' `children` arrays pairwise. A count mismatch
 * (the two serializations having drifted apart) is logged and zipped only
 * up to the shorter length -- this must never throw, since the worst case
 * is just a missing "exact line" permalink for the affected subtree. */
function zipNode(xmlNode, treeNode, warn) {
  if (!xmlNode || !treeNode) return;
  if (treeNode.provenance && treeNode.provenance.lines) {
    xmlNode.sourceLines = treeNode.provenance.lines;
  }
  zipArrays(xmlNode.children, treeNode.children, warn);
}

function zipArrays(xmlNodes, treeNodes, warn) {
  if (!xmlNodes && !treeNodes) return;
  const a = xmlNodes || [];
  const b = treeNodes || [];
  if (a.length !== b.length) {
    warn(
      `provenance-zip: shape mismatch (${a.length} XML node(s) vs ${b.length} tree.json node(s)) -- ` +
        `zipping only the first ${Math.min(a.length, b.length)}; the rest lose their exact-line permalink.`
    );
  }
  const n = Math.min(a.length, b.length);
  for (let i = 0; i < n; i++) {
    zipNode(a[i], b[i], warn);
  }
}

/** Mutates `docModel` in place, adding a `sourceLines` (number[] or
 * undefined) field wherever a corresponding `tree.json` node was found,
 * and returns it. `treeJson` is the parsed contents of that document's
 * `tree.json` (or `null`/`undefined` if it isn't available -- every block
 * then simply has no `sourceLines`, which callers must already handle
 * gracefully, e.g. `issue-url.js` omitting the `permalink` field). */
export function zipProvenance(docModel, treeJson, { onWarning = console.warn } = {}) {
  if (!treeJson) return docModel;
  const [, preamble, body, conclusions] = treeJson.children || [];
  zipArrays(docModel.preamble, preamble && preamble.children, onWarning);
  zipArrays(docModel.body, body && body.children, onWarning);
  if (conclusions) {
    const [closing, signatureContainer] = conclusions.children || [];
    if (docModel.conclusions.closing) zipNode(docModel.conclusions.closing, closing, onWarning);
    if (docModel.conclusions.signatures) zipNode(docModel.conclusions.signatures, signatureContainer, onWarning);
  }
  return docModel;
}
