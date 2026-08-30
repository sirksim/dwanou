// Derives a stable, deterministic "block id" for every node in a parsed
// AKN document -- real pipeline eIds pass through untouched, and the one
// node kind with no pipeline eId (a plain paragraph inside an article's or
// item's content) gets a synthetic, positional sub-id instead.
//
// This is a site-only, presentation-layer concern: it never writes back to
// the Python pipeline or `eids.lock`, and can be recomputed freely on every
// build. See the plan's "two id systems stay deliberately separate" note.

/** Walk one `children` array, assigning `subId` to each node.
 *
 * `parentEid` is the nearest ancestor's real eId, used only to build a
 * paragraph's synthetic id (`${parentEid}__p${n}`). A node that carries its
 * own real eId (article, item, list, citation, ...) becomes the new
 * `parentEid` for its own children -- so paragraph numbering always resets
 * per article/item, matching the "alinéa 1, alinéa 2, ..." a human reader
 * would count by hand.
 */
function assignChildren(children, parentEid) {
  let paragraphCount = 0;
  for (const node of children || []) {
    if (node.kind === "paragraph") {
      paragraphCount += 1;
      node.subId = parentEid ? `${parentEid}__p${paragraphCount}` : null;
    } else if (node.eid) {
      node.subId = node.eid;
    } else {
      // e.g. a preamble/conclusions `block` (rapport/deliberation/closing):
      // connective narrative text, not one of the addressable block kinds.
      node.subId = null;
    }
    if (node.children) {
      assignChildren(node.children, node.eid || parentEid);
    }
  }
}

/** Mutates `docModel` in place, adding a `subId` field to every node
 * reachable from `preamble`, `body`, and `conclusions`, and returns it. */
export function assignSubIds(docModel) {
  assignChildren(docModel.preamble, null);
  assignChildren(docModel.body, null);
  if (docModel.conclusions.closing) {
    docModel.conclusions.closing.subId = null;
  }
  if (docModel.conclusions.signatures) {
    docModel.conclusions.signatures.subId = docModel.conclusions.signatures.eid;
    assignChildren(docModel.conclusions.signatures.children, docModel.conclusions.signatures.eid);
  }
  return docModel;
}

/** Extract the 1-based "alinéa N" position from a paragraph's own subId
 * (e.g. "art_2__content__p3" -> 3). Deliberately reuses the exact counter
 * `assignSubIds` already produced instead of re-counting independently, so
 * a citation label (see citation-label.js) can never disagree with the
 * subId it's labeling. Returns null for anything that isn't a synthetic
 * paragraph sub-id. */
export function paragraphIndexFromSubId(subId) {
  if (!subId) return null;
  const m = /__p(\d+)$/.exec(subId);
  return m ? Number(m[1]) : null;
}
