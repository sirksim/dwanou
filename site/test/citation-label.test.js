import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { parseAkn } from "../lib/akn-parser.js";
import { assignSubIds } from "../lib/subids.js";
import { assignLabels } from "../lib/citation-label.js";

function loadFixture(relPath) {
  return assignLabels(assignSubIds(parseAkn(readFileSync(new URL(relPath, import.meta.url), "utf-8"))));
}

describe("assignLabels against documents/exemple-decret/output.xml", () => {
  const doc = loadFixture("../../documents/exemple-decret/output.xml");
  const chpI = doc.body[0].children.find((c) => c.eid === "tit_1__chp_I");

  test("article label", () => {
    const art1 = chpI.children.find((c) => c.eid === "tit_1__chp_I__art_1");
    expect(art1.label).toBe("Art. 1er");
    const art2_1 = chpI.children.find((c) => c.eid === "tit_1__chp_I__art_2_1");
    expect(art2_1.label).toBe("Art. 2.1");
  });

  test("plain paragraph label includes alinéa number", () => {
    const art1 = chpI.children.find((c) => c.eid === "tit_1__chp_I__art_1");
    const p2 = art1.children.filter((c) => c.kind === "paragraph")[1];
    expect(p2.label).toBe("Art. 1er, alinéa 2");
  });

  test("nested item label chains article + item numbers", () => {
    const art2 = chpI.children.find((c) => c.eid === "tit_1__chp_I__art_2");
    const list = art2.children.find((c) => c.kind === "list");
    const item2 = list.children[1]; // "2° les lois, à savoir :"
    expect(item2.label).toBe("Art. 2, 2°");
    const nestedList = item2.children.find((c) => c.kind === "list");
    const subItemA = nestedList.children[0]; // "a) les lois ordinaires ;"
    expect(subItemA.label).toBe("Art. 2, 2°, a)");
  });

  test("citations and recitals get a plain ordinal label", () => {
    const citations = doc.preamble.find((n) => n.kind === "citations");
    expect(citations.children.map((c) => c.label)).toEqual(["Visa n°1", "Visa n°2"]);
    const recitals = doc.preamble.find((n) => n.kind === "recitals");
    expect(recitals.children.map((c) => c.label)).toEqual(["Considérant n°1", "Considérant n°2"]);
  });

  test("signatures get a plain ordinal label", () => {
    expect(doc.conclusions.signatures.children.map((s) => s.label)).toEqual([
      "Signature n°1",
      "Signature n°2",
    ]);
  });
});
