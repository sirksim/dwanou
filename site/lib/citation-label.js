// Human-readable "provision" labels ("Art. 2, alinéa 3") for every
// addressable block, matching the exact style the GitHub issue template
// asks reporters for (its `provision` field's placeholder is literally
// "Art. 14, alinéa 2"). Built from the same `num`/`num_norm`-derived text
// already rendered into <num>, plus -- for a paragraph -- the very counter
// `subids.js` used to build its subId, so a label and the subId it
// describes can never silently disagree.

import { paragraphIndexFromSubId } from "./subids.js";

const ORDINAL_NAMES = { citation: "Visa", recital: "Considérant", signature: "Signature" };

/** "Article 2.1.-" -> "Art. 2.1"; "Article 1er.-" -> "Art. 1er". */
export function shortArticleLabel(article) {
  const cleaned = (article.num || "")
    .replace(/^Article\s*/i, "")
    .replace(/^Art\.?\s*/i, "")
    .replace(/[.\-–—:\s]+$/, "")
    .trim();
  return cleaned ? `Art. ${cleaned}` : "Article";
}

function hierLabel(node) {
  return (node.num || node.heading || node.eid || "").trim();
}

function walk(nodes, ctx) {
  let ordinal = 0;
  for (const node of nodes || []) {
    switch (node.kind) {
      case "hier":
        node.label = hierLabel(node);
        walk(node.children, ctx);
        break;
      case "article": {
        const label = shortArticleLabel(node);
        node.label = label;
        walk(node.children, { articleLabel: label, itemChain: [] });
        break;
      }
      case "list":
        walk(node.children, ctx);
        break;
      case "item": {
        const chain = [...ctx.itemChain, (node.num || "").trim()];
        node.label = ctx.articleLabel ? `${ctx.articleLabel}, ${chain.join(", ")}` : chain.join(", ");
        walk(node.children, { ...ctx, itemChain: chain });
        break;
      }
      case "paragraph": {
        const base = ctx.articleLabel
          ? ctx.itemChain.length
            ? `${ctx.articleLabel}, ${ctx.itemChain.join(", ")}`
            : ctx.articleLabel
          : null;
        const n = paragraphIndexFromSubId(node.subId);
        node.label = base && n ? `${base}, alinéa ${n}` : base;
        break;
      }
      case "citations":
      case "recitals":
        walk(node.children, ctx);
        break;
      case "citation":
      case "recital":
      case "signature":
        ordinal += 1;
        node.label = `${ORDINAL_NAMES[node.kind]} n°${ordinal}`;
        break;
      case "formula":
        node.label = node.name === "enactingAuthority" ? "Autorité promulgatrice" : "Formule de promulgation";
        break;
      case "block":
        // Connective narrative text (rapport/deliberation/closing) -- not
        // an individually reportable provision, see subids.js.
        node.label = null;
        break;
      default:
        node.label = null;
    }
  }
}

/** Mutates `docModel` in place, adding a `label` field to every node
 * reachable from `preamble`, `body`, and `conclusions`, and returns it.
 * Must run after `assignSubIds` (paragraph labels read `node.subId`). */
export function assignLabels(docModel) {
  walk(docModel.preamble, { articleLabel: null, itemChain: [] });
  walk(docModel.body, { articleLabel: null, itemChain: [] });
  if (docModel.conclusions.closing) {
    docModel.conclusions.closing.label = null;
  }
  if (docModel.conclusions.signatures) {
    docModel.conclusions.signatures.label = null;
    walk(docModel.conclusions.signatures.children, { articleLabel: null, itemChain: [] });
  }
  return docModel;
}
