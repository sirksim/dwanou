// Turns one Akoma Ntoso `output.xml` (produced by ../../src/akn.py) into a
// plain JS document model that Eleventy templates and the card generator
// can both walk without knowing anything about XML.
//
// Two-step conversion, kept as two functions so each is independently
// testable: `parseGenericXml` turns the raw XML text into a tag-agnostic
// {tag, attrs, children}/{text} tree (no knowledge of Akoma Ntoso at all),
// then `parseAkn` interprets that generic tree into the semantic shape
// described in the plan (kind/eid/num/heading/children/runs).

import { XMLParser } from "fast-xml-parser";

const TEXT_KEY = "#text";
const ATTR_KEY = ":@";

const parser = new XMLParser({
  preserveOrder: true,
  ignoreAttributes: false,
  attributeNamePrefix: "",
  // The AKN default namespace and the `dwanou:` proprietary namespace never
  // define colliding tag names (transcription/source/illegibleCount/
  // disclaimer only ever appear once, under <proprietary>), so stripping
  // every namespace prefix keeps every tag match below a plain string
  // instead of a namespace-aware lookup.
  removeNSPrefix: true,
  // A <p> mixes plain text with <inline name="illisible"> runs -- trimming
  // per text-node would eat the space right before/after an inline element
  // (e.g. "les arrêtés " -> "les arrêtés"), silently gluing words together.
  // lxml's own pretty-printer never touches whitespace *inside* an element
  // that mixes text and children, so nothing here needs the library to trim.
  trimValues: false,
  // Without this, a purely-numeric text node (e.g. <illegibleCount>1</...>)
  // is coerced to a JS number instead of a string, which the generic-tree
  // step below would then silently drop as "not text". Every text node
  // should stay exactly the source string; callers convert types themselves.
  parseTagValue: false,
});

function tagOf(fxpNode) {
  for (const key of Object.keys(fxpNode)) {
    if (key !== ATTR_KEY) return key;
  }
  return null;
}

/** fast-xml-parser's preserveOrder array -> {tag, attrs, children}/{text} tree.
 *
 * Whitespace-only text nodes are dropped: lxml's pretty_print inserts pure
 * indentation between element-only siblings (e.g. between <content> and
 * <p>), but per lxml's own behaviour never touches whitespace inside mixed
 * content (a <p> with text next to <inline>), so real text is never at risk
 * of being mistaken for indentation here.
 */
function toGenericNodes(fxpArray) {
  const out = [];
  for (const fxpNode of fxpArray || []) {
    const tag = tagOf(fxpNode);
    if (tag === null) continue;
    if (tag === TEXT_KEY) {
      const text = fxpNode[TEXT_KEY];
      if (typeof text !== "string" || text.trim() === "") continue;
      out.push({ text });
      continue;
    }
    out.push({
      tag,
      attrs: fxpNode[ATTR_KEY] || {},
      children: toGenericNodes(fxpNode[tag]),
    });
  }
  return out;
}

export function parseGenericXml(xmlString) {
  return toGenericNodes(parser.parse(xmlString));
}

// --- generic-tree helpers ---------------------------------------------------

function child(node, tag) {
  return (node.children || []).find((c) => c.tag === tag) || null;
}

function children(node, tag) {
  return (node.children || []).filter((c) => c.tag === tag);
}

/** Text + <inline name="illisible"> runs directly under `node` (used both
 * for a <p> and for a <block>, which puts its runs straight under itself
 * with no <p> wrapper -- see src/akn.py's `_text_el`). */
function runsFromChildren(node) {
  const runs = [];
  for (const c of node.children || []) {
    if (c.text !== undefined) {
      runs.push({ type: "text", text: c.text });
    } else if (c.tag === "inline") {
      runs.push({
        type: "illegible",
        text: (c.children || []).map((g) => g.text ?? "").join(""),
      });
    }
  }
  return runs;
}

/** Runs for a node that may either carry text/inline runs directly
 * (<block>, <num>, <heading>, <illegibleCount>, <disclaimer>) or wrap them
 * in a single <p> (<citation>, <recital>, <formula>, <signature>,
 * <longTitle>) -- covers every leaf-text shape `src/akn.py` emits. */
function runsOf(node) {
  const p = child(node, "p");
  return p ? runsFromChildren(p) : runsFromChildren(node);
}

function textFromRuns(runs) {
  return runs
    .map((r) => (r.type === "illegible" ? `[[*${r.text}*]]` : r.text))
    .join("");
}

function plainTextOf(node) {
  return node ? textFromRuns(runsOf(node)) : null;
}

// --- semantic conversion -----------------------------------------------------

const HIER_TAGS = new Set(["title", "chapter", "section", "subsection"]);

function convertBodyChild(node) {
  if (HIER_TAGS.has(node.tag)) {
    return {
      kind: "hier",
      level: node.tag,
      eid: node.attrs.eId,
      num: plainTextOf(child(node, "num")),
      heading: plainTextOf(child(node, "heading")),
      children: (node.children || [])
        .filter((c) => c.tag && c.tag !== "num" && c.tag !== "heading")
        .map(convertBodyChild),
    };
  }
  if (node.tag === "article") {
    const content = child(node, "content");
    const articleChildren = (content ? content.children : []).filter((c) => c.tag).map(convertContentChild);
    return {
      kind: "article",
      eid: node.attrs.eId,
      num: plainTextOf(child(node, "num")),
      children: articleChildren,
      // The whole article's own flat text, for its own "Texte seul" copy
      // action -- a plain paragraph has no eId of its own, so an article
      // has no single <p> to read this from the way a citation/item does.
      text: collectFlatText(articleChildren),
    };
  }
  return null;
}

/** Every paragraph's and list-item's own text, in document order, joined
 * with newlines -- used for an article's aggregate "Texte seul" action. */
function collectFlatText(nodes) {
  const parts = [];
  for (const n of nodes || []) {
    if (n.kind === "paragraph") {
      parts.push(n.text);
    } else if (n.kind === "list") {
      for (const item of n.children) {
        parts.push(item.text);
        const nested = collectFlatText(item.children);
        if (nested) parts.push(nested);
      }
    }
  }
  return parts.join("\n");
}

function convertContentChild(node) {
  if (node.tag === "p") {
    const runs = runsFromChildren(node);
    return { kind: "paragraph", eid: null, runs, text: textFromRuns(runs) };
  }
  if (node.tag === "blockList") {
    return {
      kind: "list",
      eid: node.attrs.eId,
      children: children(node, "item").map(convertItem),
    };
  }
  return null;
}

function convertItem(node) {
  // An item's own text sits directly on the Python `item` Node (`node.text`,
  // like a citation/recital/signature leaf) -- akn.py wraps it in a <p>
  // when rendering, but it is never a separate child node the way a plain
  // article paragraph is. `children` here holds only a nested <blockList>,
  // if the item has one (spec's "1 -> a),b) -> 3" style sub-lists).
  const runs = runsOf(node);
  return {
    kind: "item",
    eid: node.attrs.eId,
    num: plainTextOf(child(node, "num")),
    runs,
    text: textFromRuns(runs),
    children: children(node, "blockList").map(convertContentChild),
  };
}

function convertPreambleChild(node) {
  if (node.tag === "citations" || node.tag === "recitals") {
    const leafTag = node.tag === "citations" ? "citation" : "recital";
    return {
      kind: node.tag,
      eid: node.attrs.eId,
      children: children(node, leafTag).map((leaf) => {
        const runs = runsOf(leaf);
        return { kind: leafTag, eid: leaf.attrs.eId, runs, text: textFromRuns(runs) };
      }),
    };
  }
  if (node.tag === "formula") {
    const runs = runsOf(node);
    return { kind: "formula", name: node.attrs.name, eid: node.attrs.eId, runs, text: textFromRuns(runs) };
  }
  if (node.tag === "block") {
    const runs = runsFromChildren(node);
    return { kind: "block", name: node.attrs.name, eid: null, runs, text: textFromRuns(runs) };
  }
  return null;
}

function convertConclusions(node) {
  if (!node) return { closing: null, signatures: null };
  const closingBlock = (node.children || []).find((c) => c.tag === "block" && c.attrs.name === "closing");
  const signaturesContainer = (node.children || []).find(
    (c) => c.tag === "container" && c.attrs.name === "signatures"
  );
  return {
    closing: closingBlock ? convertPreambleChild(closingBlock) : null,
    signatures: signaturesContainer
      ? {
          kind: "signatures",
          eid: signaturesContainer.attrs.eId,
          children: children(signaturesContainer, "container")
            .filter((c) => c.attrs.name === "signature")
            .map((sig) => {
              const runs = runsOf(sig);
              return { kind: "signature", eid: sig.attrs.eId, runs, text: textFromRuns(runs) };
            }),
        }
      : null,
  };
}

function attrsOf(node, tag) {
  const el = child(node, tag);
  return el ? el.attrs : {};
}

function convertMeta(metaNode) {
  const identification = child(metaNode, "identification") || { children: [] };
  const work = attrsOf(identification, "FRBRWork");
  const workDetail = child(identification, "FRBRWork") || { children: [] };
  const expression = child(identification, "FRBRExpression") || { children: [] };
  const manifestation = child(identification, "FRBRManifestation") || { children: [] };
  const publication = child(metaNode, "publication");
  const proprietary = child(metaNode, "proprietary") || { children: [] };
  const transcription = child(proprietary, "transcription");
  const source = child(proprietary, "source");
  const illegibleCount = child(proprietary, "illegibleCount");
  const disclaimer = child(proprietary, "disclaimer");
  const colophon = child(proprietary, "colophon");

  return {
    uri: attrsOf(workDetail, "FRBRuri").value || null,
    date: attrsOf(workDetail, "FRBRdate").date || null,
    expressionDate: attrsOf(expression, "FRBRdate").date || null,
    manifestationDate: attrsOf(manifestation, "FRBRdate").date || null,
    publication: publication
      ? {
          date: publication.attrs.date || null,
          name: publication.attrs.showAs || null,
          number: publication.attrs.number || null,
        }
      : null,
    transcription: transcription
      ? {
          status: transcription.attrs.status || "brute",
          by: transcription.attrs.by || null,
          date: transcription.attrs.date || null,
        }
      : { status: "brute", by: null, date: null },
    source: source ? { url: source.attrs.url || null, sha256: source.attrs.sha256 || null } : null,
    illegibleCount: illegibleCount ? Number(plainTextOf(illegibleCount) || "0") : 0,
    disclaimer: disclaimer ? plainTextOf(disclaimer) : null,
    colophon: colophon
      ? children(colophon, "field").map((f) => {
          const runs = runsFromChildren(f);
          return { name: f.attrs.name, runs, text: textFromRuns(runs) };
        })
      : [],
  };
}

/** Parse one AKN `output.xml` document into the plain JS model consumed by
 * Eleventy templates, `subids.js`, `provenance-zip.js`, and the card
 * generator. */
export function parseAkn(xmlString) {
  const generic = parseGenericXml(xmlString);
  const akomaNtoso = generic.find((n) => n.tag === "akomaNtoso");
  const act = akomaNtoso ? child(akomaNtoso, "act") : null;
  if (!act) {
    throw new Error("akn-parser: no <akomaNtoso><act> root found");
  }

  const metaNode = child(act, "meta");
  const preface = child(act, "preface");
  const preambleNode = child(act, "preamble");
  const bodyNode = child(act, "body");
  const conclusionsNode = child(act, "conclusions");

  return {
    type: act.attrs.name || "decret",
    meta: metaNode ? convertMeta(metaNode) : null,
    title: preface ? plainTextOf(child(preface, "longTitle")) : null,
    masthead: preface ? children(preface, "block").map(convertPreambleChild) : [],
    preamble: preambleNode
      ? (preambleNode.children || []).filter((c) => c.tag).map(convertPreambleChild)
      : [],
    body: bodyNode ? (bodyNode.children || []).filter((c) => c.tag).map(convertBodyChild) : [],
    conclusions: convertConclusions(conclusionsNode),
  };
}
