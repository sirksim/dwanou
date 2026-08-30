// Two things need JS here, both kept as delegated listeners (not one per
// block) so this stays minimal regardless of how many blocks a document
// renders:
//  1. Copy / share-as-image -- the Clipboard API and the client-side card
//     generator (site/src/assets/js/card.js, lazy-loaded on first use) have
//     no HTML-only equivalent.
//  2. Positioning a block's "⋮" actions popover next to its own trigger
//     once it opens. Opening/closing/dismissing the popover itself is NOT
//     handled here -- `.block-meta` is a native `popover`, invoked by the
//     trigger's `command="toggle-popover"` (see blocks.njk); the browser
//     owns all of that (including light-dismiss and Escape) on its own.
//     Only *where it appears* needs a hand, since CSS anchor positioning
//     didn't hold up in practice (see site.css) -- the popover's own
//     native `toggle` event fires right after it opens, with the real
//     element already laid out, so its size can just be measured directly
//     instead of predicted.
(function () {
  function flash(button, label, revertDelay) {
    var original = button.textContent;
    button.textContent = label;
    button.disabled = true;
    window.setTimeout(function () {
      button.textContent = original;
      button.disabled = false;
    }, revertDelay || 1200);
  }

  async function copyToClipboard(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (err) {
      return false;
    }
  }

  // satori's font-shaping dependency, harfbuzzjs, is an Emscripten module
  // that locates its own .wasm binary via `document.currentScript?.src` --
  // always null for a dynamically-imported ES module, so left alone it
  // requests a nonsensical URL (resolved against whatever page happens to
  // be open) and fails with "both async and sync fetching of the wasm
  // failed". There's no public satori/harfbuzzjs hook to fix this
  // properly, so this redirects just that one request to where hb.wasm
  // actually lives. It has to happen here, before card.bundle.js is ever
  // imported -- harfbuzz starts fetching the moment that module is
  // evaluated, not when satori() is first called, so patching fetch
  // inside card.js itself would always be one step too late.
  var realFetch = window.fetch.bind(window);
  window.fetch = function (input, init) {
    var url = typeof input === "string" ? input : input && input.url;
    if (typeof url === "string" && url.indexOf("hb.wasm") !== -1) {
      return realFetch("/assets/wasm/hb.wasm", init);
    }
    return realFetch(input, init);
  };

  // Popovers' `toggle` event does not bubble (same as <details>'s), so a
  // plain listener on <body> would never see it -- a capture-phase
  // listener on `document` does, since capturing intercepts the event on
  // its way down to the target regardless of whether it bubbles back up.
  document.addEventListener(
    "toggle",
    function (event) {
      var popover = event.target;
      if (!popover.classList || !popover.classList.contains("block-meta")) return;
      if (event.newState !== "open") return;

      var block = popover.closest("[data-block]");
      var trigger = block && block.querySelector(":scope > .block-menu-trigger");
      if (!trigger) return;

      var triggerRect = trigger.getBoundingClientRect();
      var gap = 4;
      // Explicit "auto" (not "", which just removes the inline
      // declaration) on the two sides not being positioned -- popovers'
      // UA stylesheet default otherwise still contributes its own
      // left/bottom of 0, which an *absent* inline declaration doesn't
      // outrank, leaving `right`/`top` silently ignored.
      popover.style.left = "auto";
      popover.style.right = window.innerWidth - triggerRect.right + "px";
      if (block.classList.contains("menu-top")) {
        // Article menus: trigger sits at the block's own top-right, so
        // the popover opens downward, right below it.
        popover.style.top = triggerRect.bottom + gap + "px";
        popover.style.bottom = "auto";
      } else {
        // Leaf blocks: trigger sits at the block's own bottom-right, so
        // the popover opens upward, right above it.
        popover.style.top = "auto";
        popover.style.bottom = window.innerHeight - triggerRect.top + gap + "px";
      }
    },
    true
  );

  var shareBlockAsImage = null;
  function loadCardModule() {
    if (!shareBlockAsImage) {
      shareBlockAsImage = import("/assets/js/card.bundle.js").then(function (mod) {
        return mod.shareBlockAsImage;
      });
    }
    return shareBlockAsImage;
  }

  document.body.addEventListener("click", function (event) {
    var actionEl = event.target.closest("[data-action]");
    if (!actionEl) return;
    var action = actionEl.dataset.action;
    var block = actionEl.closest("[data-block]");
    if (!block) return;

    if (action === "copy" || action === "copy-text") {
      event.preventDefault();
      var link = window.location.origin + window.location.pathname + "#" + block.dataset.subid;
      var citation = block.dataset.citation || "";
      var text = block.dataset.text || "";

      // Alt/Option-click on the default "Copier" button copies bare text,
      // same as clicking the separate "Texte seul" button -- the second
      // button exists precisely because a WhatsApp-on-phone user has no
      // modifier key to hold.
      var copyBareText = action === "copy-text" || event.altKey;
      var payload = copyBareText ? text : citation + " — " + link;

      copyToClipboard(payload).then(function (ok) {
        flash(actionEl, ok ? "Copié !" : "Échec");
      });
      return;
    }

    if (action === "share-image") {
      event.preventDefault();
      var original = actionEl.textContent;
      actionEl.textContent = "Génération…";
      actionEl.disabled = true;
      loadCardModule()
        .then(function (fn) {
          // One silent retry: fetching several sizeable assets at once
          // (two fonts, resvg's and harfbuzz's wasm binaries) occasionally
          // trips a transient network hiccup on the first attempt --
          // exactly the kind of flaky-connection case this feature exists
          // for in the first place, so it's worth one automatic retry
          // before bothering the visitor with an error.
          return fn(block).catch(function () {
            return fn(block);
          });
        })
        .then(function () {
          actionEl.textContent = original;
          actionEl.disabled = false;
        })
        .catch(function (err) {
          console.error("share-image failed", err);
          actionEl.textContent = original;
          actionEl.disabled = false;
          flash(actionEl, "Échec", 2000);
        });
    }
  });
})();
