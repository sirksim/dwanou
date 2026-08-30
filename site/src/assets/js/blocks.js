// Two things need JS here, both kept as delegated listeners on <body> (not
// one per block) so this stays minimal regardless of how many blocks a
// document renders:
//  1. Copy / share-as-image -- the Clipboard API and the client-side card
//     generator (site/src/assets/js/card.js, lazy-loaded on first use) have
//     no HTML-only equivalent.
//  2. Opening/closing a block's "⋮" actions popover on a click (a device
//     with a real hover input also gets it on hover/focus for free, pure
//     CSS, no JS involved -- see site.css's `@media (hover: hover)` rule).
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

  var shareBlockAsImage = null;
  function loadCardModule() {
    if (!shareBlockAsImage) {
      shareBlockAsImage = import("/assets/js/card.bundle.js").then(function (mod) {
        return mod.shareBlockAsImage;
      });
    }
    return shareBlockAsImage;
  }

  // --- "⋮" popover ---------------------------------------------------------

  function closeAllMenus() {
    var open = document.querySelectorAll(".block.menu-open");
    for (var i = 0; i < open.length; i++) {
      open[i].classList.remove("menu-open");
      var trigger = open[i].querySelector(".block-menu-trigger");
      if (trigger) trigger.setAttribute("aria-expanded", "false");
    }
  }

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") closeAllMenus();
  });

  document.body.addEventListener("click", function (event) {
    var trigger = event.target.closest(".block-menu-trigger");
    if (trigger) {
      event.preventDefault();
      event.stopPropagation();
      var block = trigger.closest("[data-block]");
      if (!block) return;
      var wasOpen = block.classList.contains("menu-open");
      closeAllMenus();
      if (!wasOpen) {
        block.classList.add("menu-open");
        trigger.setAttribute("aria-expanded", "true");
      }
      return;
    }

    var actionEl = event.target.closest("[data-action]");
    if (!actionEl) {
      // A click anywhere else -- outside any popover -- closes whichever
      // one happens to be open.
      if (!event.target.closest(".block-meta")) closeAllMenus();
      return;
    }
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
