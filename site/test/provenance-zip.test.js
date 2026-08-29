import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { parseAkn } from "../lib/akn-parser.js";
import { zipProvenance } from "../lib/provenance-zip.js";

// tree.json is a build artifact (gitignored even for exemple-decret), so
// this test regenerates it itself rather than assuming a committed copy --
// see site/README.md's "requires a working Python environment" note.
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const REPO_ROOT = fileURLToPath(new URL("../..", import.meta.url));
const DOC_DIR = "documents/exemple-decret";

execFileSync("python", ["-m", "src.cli", "build", DOC_DIR], { cwd: REPO_ROOT, stdio: "inherit" });

function load() {
  const outputXml = readFileSync(new URL(`../../${DOC_DIR}/output.xml`, import.meta.url), "utf-8");
  const treeJson = JSON.parse(readFileSync(new URL(`../../${DOC_DIR}/tree.json`, import.meta.url), "utf-8"));
  const warnings = [];
  const doc = zipProvenance(parseAkn(outputXml), treeJson, { onWarning: (m) => warnings.push(m) });
  return { doc, warnings };
}

describe("zipProvenance against documents/exemple-decret/", () => {
  test("no shape-mismatch warnings for a document that builds cleanly", () => {
    const { warnings } = load();
    expect(warnings).toEqual([]);
  });

  test("citation sourceLines match transcription.txt", () => {
    const { doc } = load();
    const citations = doc.preamble.find((n) => n.kind === "citations");
    expect(citations.children[0].sourceLines).toEqual([7]);
    expect(citations.children[1].sourceLines).toEqual([8]);
  });

  test("article and plain-paragraph sourceLines", () => {
    const { doc } = load();
    const chpI = doc.body[0].children.find((c) => c.eid === "tit_1__chp_I");
    const art1 = chpI.children.find((c) => c.eid === "tit_1__chp_I__art_1");
    // The article node's own provenance is only its "Article 1er.-" header
    // line; each paragraph child then carries its own line individually.
    expect(art1.sourceLines).toEqual([27]);
    const [p1, p2] = art1.children.filter((c) => c.kind === "paragraph");
    expect(p1.sourceLines).toEqual([27]);
    expect(p2.sourceLines).toEqual([28]);
  });

  test("nested list item sourceLines", () => {
    const { doc } = load();
    const chpI = doc.body[0].children.find((c) => c.eid === "tit_1__chp_I");
    const art2 = chpI.children.find((c) => c.eid === "tit_1__chp_I__art_2");
    const list = art2.children.find((c) => c.kind === "list");
    expect(list.children[0].sourceLines).toEqual([33]);
  });

  test("signature sourceLines", () => {
    const { doc } = load();
    const sigs = doc.conclusions.signatures.children;
    expect(sigs[0].sourceLines).toEqual([54, 55]);
  });
});
