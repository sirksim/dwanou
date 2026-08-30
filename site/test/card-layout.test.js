import { describe, expect, test } from "bun:test";
import { truncateForCard, cardHeightFor, buildCardTree } from "../lib/card-layout.js";

describe("truncateForCard", () => {
  test("short text passes through untouched", () => {
    expect(truncateForCard("Un cas particulier.")).toEqual({ text: "Un cas particulier.", truncated: false });
  });

  test("long text is cut at a word boundary with an ellipsis, and flagged", () => {
    const long = "mot ".repeat(400).trim(); // 1600 chars, way over the 900 cap
    const { text, truncated } = truncateForCard(long);
    expect(truncated).toBe(true);
    expect(text.endsWith("…")).toBe(true);
    expect(text.length).toBeLessThanOrEqual(901);
    // never cuts mid-word
    expect(text.slice(0, -1).endsWith(" ")).toBe(false);
    expect(/\bmo…$|\bmot…$/.test(text) || text.endsWith("mot…")).toBe(true);
  });
});

describe("cardHeightFor", () => {
  test("buckets by rendered text length", () => {
    expect(cardHeightFor(50)).toBe(630);
    expect(cardHeightFor(200)).toBe(630);
    expect(cardHeightFor(201)).toBe(900);
    expect(cardHeightFor(500)).toBe(900);
    expect(cardHeightFor(501)).toBe(1300);
  });
});

describe("buildCardTree", () => {
  test("short block: no truncation note, smallest height", () => {
    const { height, tree } = buildCardTree({
      docLabel: "Le Moniteur — Spécial N° 27-A",
      status: "brute",
      label: "Art. 1er",
      text: "Un texte court.",
      qrDataUrl: "data:image/svg+xml;base64,AAAA",
    });
    expect(height).toBe(630);
    const json = JSON.stringify(tree);
    expect(json).toContain("Un texte court.");
    expect(json).not.toContain("texte complet sur le site");
    expect(json).toContain("BRUTE — NON RELUE");
  });

  test("long block: truncation note present, taller card", () => {
    const long = "Phrase assez longue pour dépasser la limite. ".repeat(30);
    const { height, tree } = buildCardTree({
      docLabel: "Le Moniteur — Spécial N° 27-A",
      status: "transcrite",
      label: "Art. 2",
      text: long,
      qrDataUrl: "data:image/svg+xml;base64,AAAA",
    });
    expect(height).toBeGreaterThan(630);
    expect(JSON.stringify(tree)).toContain("texte complet sur le site");
  });

  test("missing QR data URL omits the <img> node instead of breaking", () => {
    const { tree } = buildCardTree({ docLabel: "X", status: "brute", label: "Art. 1", text: "y" });
    expect(JSON.stringify(tree)).not.toContain('"type":"img"');
  });
});
