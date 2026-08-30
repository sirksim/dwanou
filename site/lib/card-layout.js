// The visual design of a "share as image" card, as a plain satori node
// tree (satori's own hyperscript-like object notation: {type, props:
// {style, children}} -- no JSX, no React). Pure JS, no Node APIs, so this
// one module is shared verbatim between `bun test` (Node) and the
// browser client (site/src/assets/js/card.js), which is the whole point:
// cards are generated on demand in the visitor's browser now (see the
// plan), never pre-rendered at build time, and the design must not drift
// between "what a test asserts" and "what a visitor actually downloads".

export const STATUS_STYLE = {
  brute: { bg: "#fdecea", fg: "#8a2c1d", label: "BRUTE — NON RELUE" },
  transcrite: { bg: "#eaf1fb", fg: "#0a4d8c", label: "TRANSCRITE" },
  verifiee: { bg: "#e9f7ef", fg: "#1e6b3a", label: "VÉRIFIÉE" },
};

const MAX_CHARS = 900;

/** Cuts at a word boundary rather than mid-word, and reports whether it
 * actually had to cut -- callers use that to decide whether to say so
 * out loud, rather than an unexplained trailing "…" (see the plan's
 * "Honest truncation"). */
export function truncateForCard(text, max = MAX_CHARS) {
  const clean = (text || "").replace(/\s+/g, " ").trim();
  if (clean.length <= max) return { text: clean, truncated: false };
  const cut = clean.slice(0, max);
  const lastSpace = cut.lastIndexOf(" ");
  const word = lastSpace > max * 0.6 ? cut.slice(0, lastSpace) : cut;
  return { text: `${word.trimEnd()}…`, truncated: true };
}

/** A short article renders small; a long one gets a taller card instead
 * of being crushed into the same fixed box every other card uses. */
export function cardHeightFor(renderedTextLength) {
  if (renderedTextLength <= 200) return 630;
  if (renderedTextLength <= 500) return 900;
  return 1300;
}

/** Builds the satori node tree for one block's card.
 *
 * `docLabel` — e.g. "Le Moniteur — Spécial N° 27-A".
 * `status` — one of "brute"/"transcrite"/"verifiee".
 * `label` — the citation label ("Art. 2, alinéa 3").
 * `text` — the block's own rendered text (untruncated; this function
 *   truncates it).
 * `qrDataUrl` — a data: URI image (SVG or PNG) satori can embed directly
 *   as an <img>; the caller decides how the QR was produced.
 */
export function buildCardTree({ docLabel, status, label, text, qrDataUrl }) {
  const style = STATUS_STYLE[status] || STATUS_STYLE.brute;
  const { text: shown, truncated } = truncateForCard(text);
  const height = cardHeightFor(shown.length);

  return {
    tree: {
      type: "div",
      props: {
        style: {
          display: "flex",
          flexDirection: "column",
          width: "1200px",
          height: `${height}px`,
          padding: "64px",
          backgroundColor: "#ffffff",
          fontFamily: "PT Sans",
          color: "#1a1a1a",
        },
        children: [
          {
            type: "div",
            props: {
              style: { display: "flex", justifyContent: "space-between", alignItems: "center" },
              children: [
                {
                  type: "div",
                  props: { style: { display: "flex", fontSize: 28, color: "#5a5a5a" }, children: docLabel || "" },
                },
                {
                  type: "div",
                  props: {
                    style: {
                      display: "flex",
                      fontSize: 22,
                      fontWeight: 700,
                      color: style.fg,
                      backgroundColor: style.bg,
                      padding: "8px 22px",
                      borderRadius: 999,
                    },
                    children: style.label,
                  },
                },
              ],
            },
          },
          {
            type: "div",
            props: { style: { display: "flex", fontSize: 42, fontWeight: 700, marginTop: 44 }, children: label || "" },
          },
          {
            type: "div",
            props: {
              style: { display: "flex", flexDirection: "column", marginTop: 24, flexGrow: 1 },
              children: [
                { type: "div", props: { style: { display: "flex", fontSize: 34, lineHeight: 1.4 }, children: shown } },
                ...(truncated
                  ? [
                      {
                        type: "div",
                        props: {
                          style: { display: "flex", fontSize: 22, color: "#5a5a5a", marginTop: 16, fontStyle: "italic" },
                          children: "… texte complet sur le site",
                        },
                      },
                    ]
                  : []),
              ],
            },
          },
          {
            type: "div",
            props: {
              style: { display: "flex", alignItems: "center", justifyContent: "space-between", marginTop: 24 },
              children: [
                {
                  type: "div",
                  props: {
                    style: { display: "flex", fontSize: 24, color: "#5a5a5a" },
                    children: "dwanou.ht — transcription non officielle",
                  },
                },
                ...(qrDataUrl ? [{ type: "img", props: { src: qrDataUrl, width: 110, height: 110 } }] : []),
              ],
            },
          },
        ],
      },
    },
    width: 1200,
    height,
  };
}
