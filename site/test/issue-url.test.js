import { describe, expect, test } from "bun:test";
import { buildIssueUrl } from "../lib/issue-url.js";

describe("buildIssueUrl", () => {
  test("full case: label, sourceLines, and text all present", () => {
    const node = { label: "Art. 2, alinéa 3", sourceLines: [30], text: "listes :" };
    const url = buildIssueUrl(node, { slug: "2026-06-02-decret-etat-urgence", commitSha: "abc123" });
    const parsed = new URL(url);
    expect(parsed.origin + parsed.pathname).toBe(
      "https://github.com/sirksim/dwanou/issues/new"
    );
    const params = parsed.searchParams;
    expect(params.get("template")).toBe("erreur-transcription.yml");
    expect(params.get("document")).toBe("2026-06-02-decret-etat-urgence");
    expect(params.get("provision")).toBe("Art. 2, alinéa 3");
    expect(params.get("permalink")).toBe(
      "https://github.com/sirksim/dwanou/blob/abc123/documents/2026-06-02-decret-etat-urgence/transcription.txt#L30"
    );
    expect(params.get("texte-transcrit")).toBe("listes :");
    expect(params.has("texte-correct")).toBe(false);
    expect(params.has("capture")).toBe(false);
  });

  test("multi-line sourceLines becomes a start-end range", () => {
    const node = { label: "Art. 1er", sourceLines: [27, 28], text: "..." };
    const url = buildIssueUrl(node, { slug: "exemple", commitSha: "sha1" });
    expect(new URL(url).searchParams.get("permalink")).toContain("#L27-L28");
  });

  test("missing sourceLines omits permalink instead of erroring", () => {
    const node = { label: "Art. 3", sourceLines: null, text: "un cas particulier" };
    const url = buildIssueUrl(node, { slug: "exemple", commitSha: "sha1" });
    expect(new URL(url).searchParams.has("permalink")).toBe(false);
  });

  test("missing commitSha also omits permalink", () => {
    const node = { label: "Art. 3", sourceLines: [50], text: "..." };
    const url = buildIssueUrl(node, { slug: "exemple", commitSha: undefined });
    expect(new URL(url).searchParams.has("permalink")).toBe(false);
  });

  test("never pre-fills texte-correct or capture", () => {
    const node = { label: "Art. 3", sourceLines: [50], text: "..." };
    const url = buildIssueUrl(node, { slug: "exemple", commitSha: "sha1" });
    expect(url).not.toContain("texte-correct");
    expect(url).not.toContain("capture");
  });
});
