// Pagefind's Component UI (<pagefind-results>) renders one result per
// page, linking to the page's bare URL -- never to the specific block
// that actually matched, even though the index already knows exactly
// which one (see below). That's a real regression for a site whose
// whole point is that every block is individually addressable, so
// this renders results itself, straight off Pagefind's lower-level
// search API, to build a real "jump to the matched block" link.
//
// The AKN document templates give every citation/recital/article/list
// item its own real DOM `id` (see blocks.njk's blockShell) -- Pagefind
// records each one as an "anchor" (id + word position) in its per-page
// index. A search result's `data.locations` gives the word positions
// of the actual matches, so pairing the first match position with the
// nearest anchor at or before it recovers the exact block to link to.
// `.block:target` (site.css) already highlights whichever block the
// resulting fragment lands on.

const DEBOUNCE_MS = 200;

const input = document.getElementById("search-input");
const summary = document.getElementById("search-summary");
const results = document.getElementById("search-results");

function anchorFor(data) {
  const firstMatch = data.locations[0];
  let best = null;
  for (const anchor of data.anchors || []) {
    if (anchor.location <= firstMatch) best = anchor;
    else break; // anchors are already in ascending location order
  }
  return best ? `#${best.id}` : "";
}

function renderResult(data) {
  const li = document.createElement("li");
  li.className = "search-result";
  const a = document.createElement("a");
  a.className = "search-result-title";
  a.href = data.url + anchorFor(data);
  a.textContent = data.meta.title || data.url;
  const excerpt = document.createElement("p");
  excerpt.className = "search-result-excerpt";
  excerpt.innerHTML = data.excerpt;
  li.append(a, excerpt);
  return li;
}

async function runSearch(term) {
  results.replaceChildren();
  if (!term) {
    summary.textContent = "";
    return;
  }
  const pagefind = await loadPagefind();
  const search = await pagefind.search(term);
  const items = await Promise.all(search.results.map((r) => r.data()));
  summary.textContent =
    items.length === 0
      ? `Aucun résultat pour « ${term} »`
      : `${items.length} résultat${items.length > 1 ? "s" : ""} pour « ${term} »`;
  results.append(...items.map(renderResult));
}

let pagefindPromise;
function loadPagefind() {
  // Dynamic, not a static top-level import: /pagefind/pagefind.js only
  // exists after `pagefind` has indexed the built site, so importing it
  // eagerly would break `bun run build:eleventy` on its own.
  pagefindPromise ??= import("/pagefind/pagefind.js").then(async (mod) => {
    await mod.init();
    return mod;
  });
  return pagefindPromise;
}

let debounceTimer;
input.addEventListener("input", () => {
  clearTimeout(debounceTimer);
  const term = input.value.trim();
  debounceTimer = setTimeout(() => runSearch(term), DEBOUNCE_MS);
});
