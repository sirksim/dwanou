import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { parseAkn } from "../lib/akn-parser.js";
import { assignSubIds, paragraphIndexFromSubId } from "../lib/subids.js";

function loadFixture(relPath) {
  return assignSubIds(
    parseAkn(readFileSync(new URL(relPath, import.meta.url), "utf-8"))
  );
}

describe("assignSubIds against documents/exemple-decret/output.xml", () => {
  test("real eIds pass through as subId verbatim", () => {
    const doc = loadFixture("../../documents/exemple-decret/output.xml");
    const chpI = doc.body[0].children.find((c) => c.eid === "tit_1__chp_I");
    expect(chpI.subId).toBe("tit_1__chp_I");
    const art1 = chpI.children.find((c) => c.eid === "tit_1__chp_I__art_1");
    expect(art1.subId).toBe("tit_1__chp_I__art_1");
  });

  test("plain paragraphs get a positional sub-id scoped to their article", () => {
    const doc = loadFixture("../../documents/exemple-decret/output.xml");
    const chpI = doc.body[0].children.find((c) => c.eid === "tit_1__chp_I");
    const art1 = chpI.children.find((c) => c.eid === "tit_1__chp_I__art_1");
    // Article 1er has two transcription.txt lines that both become plain
    // <p> siblings with no eId of their own.
    const paragraphs = art1.children.filter((c) => c.kind === "paragraph");
    expect(paragraphs.map((p) => p.subId)).toEqual([
      "tit_1__chp_I__art_1__p1",
      "tit_1__chp_I__art_1__p2",
    ]);
  });

  test("paragraph counter resets per article and skips non-paragraph siblings", () => {
    const doc = loadFixture("../../documents/exemple-decret/output.xml");
    const chpI = doc.body[0].children.find((c) => c.eid === "tit_1__chp_I");
    const art2 = chpI.children.find((c) => c.eid === "tit_1__chp_I__art_2");
    // Article 2's children are: p, p, blockList, p -- the blockList must
    // not consume a paragraph-counter slot.
    const paragraphSubIds = art2.children.filter((c) => c.kind === "paragraph").map((p) => p.subId);
    expect(paragraphSubIds).toEqual([
      "tit_1__chp_I__art_2__p1",
      "tit_1__chp_I__art_2__p2",
      "tit_1__chp_I__art_2__p3",
    ]);
    const list = art2.children.find((c) => c.kind === "list");
    expect(list.subId).toBe("tit_1__chp_I__art_2__list_1");
  });

  test("an item's own text uses its real eId directly, no synthetic sub-id needed", () => {
    const doc = loadFixture("../../documents/exemple-decret/output.xml");
    const chpI = doc.body[0].children.find((c) => c.eid === "tit_1__chp_I");
    const art2 = chpI.children.find((c) => c.eid === "tit_1__chp_I__art_2");
    const list = art2.children.find((c) => c.kind === "list");
    const item1 = list.children[0];
    expect(item1.subId).toBe("tit_1__chp_I__art_2__list_1__item_1");
  });

  test("a nested list inside an item still gets sub-ids scoped correctly", () => {
    const doc = loadFixture("../../documents/exemple-decret/output.xml");
    const chpI = doc.body[0].children.find((c) => c.eid === "tit_1__chp_I");
    const art2 = chpI.children.find((c) => c.eid === "tit_1__chp_I__art_2");
    const list = art2.children.find((c) => c.kind === "list");
    const item2 = list.children[1];
    const nestedList = item2.children.find((c) => c.kind === "list");
    expect(nestedList.subId).toBe("tit_1__chp_I__art_2__list_1__item_2__list_1");
    expect(nestedList.children.map((i) => i.subId)).toEqual([
      "tit_1__chp_I__art_2__list_1__item_2__list_1__item_1",
      "tit_1__chp_I__art_2__list_1__item_2__list_1__item_2",
    ]);
  });

  test("paragraphIndexFromSubId reads back the same counter", () => {
    expect(paragraphIndexFromSubId("tit_1__chp_I__art_2__p3")).toBe(3);
    expect(paragraphIndexFromSubId("tit_1__chp_I__art_2")).toBeNull();
    expect(paragraphIndexFromSubId(null)).toBeNull();
  });
});

describe("assignSubIds against the flat real document (no title/chapter nesting)", () => {
  test("top-level articles get subId === eid, body paragraphs get positional ids", () => {
    const doc = loadFixture("../../documents/2026-06-02-decret-etat-urgence/output.xml");
    const art1 = doc.body.find((c) => c.eid === "art_1");
    expect(art1.subId).toBe("art_1");
    const firstParagraph = art1.children.find((c) => c.kind === "paragraph");
    expect(firstParagraph.subId).toBe("art_1__p1");
  });
});
