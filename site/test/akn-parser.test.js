import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { parseAkn } from "../lib/akn-parser.js";

const FIXTURE_PATH = fileURLToPath(
  new URL("../../documents/exemple-decret/output.xml", import.meta.url)
);

function loadFixture() {
  return parseAkn(readFileSync(FIXTURE_PATH, "utf-8"));
}

describe("parseAkn against documents/exemple-decret/output.xml", () => {
  test("top-level shape", () => {
    const doc = loadFixture();
    expect(doc.type).toBe("decret");
    expect(doc.meta.transcription.status).toBe("transcrite");
    expect(doc.meta.transcription.by).toBe("Exemple Dupont");
    expect(doc.meta.illegibleCount).toBe(1);
    expect(doc.title).toContain("DÉCRET EXEMPLE");
  });

  test("preamble citations and recitals", () => {
    const doc = loadFixture();
    const citations = doc.preamble.find((n) => n.kind === "citations");
    expect(citations.children).toHaveLength(2);
    expect(citations.children[0].eid).toBe("cits_1__cit_1");
    expect(citations.children[0].text).toContain("Vu les articles 136");

    const recitals = doc.preamble.find((n) => n.kind === "recitals");
    expect(recitals.children).toHaveLength(2);
  });

  test("nested title/chapter/article hierarchy", () => {
    const doc = loadFixture();
    expect(doc.body).toHaveLength(1);
    const titre = doc.body[0];
    expect(titre.kind).toBe("hier");
    expect(titre.level).toBe("title");
    expect(titre.heading).toBe("DISPOSITIONS GÉNÉRALES");

    const chapters = titre.children.filter((c) => c.kind === "hier");
    expect(chapters).toHaveLength(2);
    expect(chapters[0].eid).toBe("tit_1__chp_I");
    expect(chapters[1].eid).toBe("tit_1__chp_II");

    const articlesInChapterI = chapters[0].children.filter((c) => c.kind === "article");
    expect(articlesInChapterI.map((a) => a.eid)).toEqual([
      "tit_1__chp_I__art_1",
      "tit_1__chp_I__art_2",
      "tit_1__chp_I__art_2_1",
    ]);
  });

  test("two-level nested blockList", () => {
    const doc = loadFixture();
    const art2 = doc.body[0].children
      .find((c) => c.eid === "tit_1__chp_I")
      .children.find((c) => c.eid === "tit_1__chp_I__art_2");
    const list = art2.children.find((c) => c.kind === "list");
    expect(list.eid).toBe("tit_1__chp_I__art_2__list_1");
    expect(list.children).toHaveLength(3);

    const item2 = list.children[1];
    expect(item2.num).toBe("2°");
    // An item's own text sits directly on it (like a citation/recital
    // leaf), never as a separate nested paragraph -- only a genuinely
    // nested <blockList> becomes a child.
    expect(item2.text).toBe("les lois, à savoir :");
    const nestedList = item2.children.find((c) => c.kind === "list");
    expect(nestedList.children.map((i) => i.num)).toEqual(["a)", "b)"]);
  });

  test("illegible marker becomes a run, not literal brackets", () => {
    const doc = loadFixture();
    const art2 = doc.body[0].children
      .find((c) => c.eid === "tit_1__chp_I")
      .children.find((c) => c.eid === "tit_1__chp_I__art_2");
    const list = art2.children.find((c) => c.kind === "list");
    const item3 = list.children[2];
    expect(item3.runs.some((r) => r.type === "illegible" && r.text === "peut-être « ministériels »")).toBe(
      true
    );
    // `.text` is the flat, transcription.txt-equivalent string (used e.g. to
    // prefill the GitHub issue report), so it deliberately keeps the
    // [[*...*]] notation rather than hiding it -- `.runs` is what templates
    // use to render an interactive <mark> for the illegible span instead.
    expect(item3.text).toContain("[[*peut-être « ministériels »*]]");
    expect(item3.text.startsWith("les arrêtés ")).toBe(true);
  });

  test("an article's own aggregate text covers its paragraphs and list items", () => {
    const doc = loadFixture();
    const chpI = doc.body[0].children.find((c) => c.eid === "tit_1__chp_I");
    const art2 = chpI.children.find((c) => c.eid === "tit_1__chp_I__art_2");
    expect(art2.text).toContain("Les catégories suivantes illustrent l'imbrication des");
    expect(art2.text).toContain("les décrets ;");
    expect(art2.text).toContain("les lois ordinaires ;");
    expect(art2.text).toContain("Toutefois, les dispositions ci-dessus");
  });

  test("signatures", () => {
    const doc = loadFixture();
    const sigs = doc.conclusions.signatures;
    expect(sigs.children).toHaveLength(2);
    expect(sigs.children[0].text).toContain("Jean Exemple");
  });
});
