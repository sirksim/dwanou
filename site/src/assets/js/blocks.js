// Two things need JS here, both kept as delegated listeners on <body> (not
// one per block) so this stays minimal regardless of how many blocks a
// document renders:
//  1. Copy / share-as-image -- the Clipboard API and the client-side card
//     generator (site/src/assets/js/card.js, lazy-loaded on first use) have
//     no HTML-only equivalent.
//  2. On a touch device (no hover input), a long-press reveals a block's
//     actions -- see site.css's `@media (hover: hover)` rule, which covers
//     the hover-capable case in pure CSS with no JS involved at all.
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

  // --- long-press reveal on touch devices ---------------------------------

  var LONG_PRESS_MS = 500;
  var MOVE_CANCEL_PX = 10;
  var pressTimer = null;
  var pressStart = null;
  var revealedBlock = null;

  function reveal(block) {
    if (revealedBlock && revealedBlock !== block) {
      revealedBlock.classList.remove("actions-revealed");
    }
    block.classList.add("actions-revealed");
    revealedBlock = block;
  }

  function clearReveal() {
    if (revealedBlock) {
      revealedBlock.classList.remove("actions-revealed");
      revealedBlock = null;
    }
  }

  function cancelPress() {
    if (pressTimer) {
      window.clearTimeout(pressTimer);
      pressTimer = null;
    }
    pressStart = null;
  }

  document.body.addEventListener("pointerdown", function (event) {
    if (event.pointerType !== "touch") return;
    var block = event.target.closest("[data-block]");
    if (!block) {
      clearReveal();
      return;
    }
    pressStart = { x: event.clientX, y: event.clientY };
    pressTimer = window.setTimeout(function () {
      reveal(block);
      pressTimer = null;
    }, LONG_PRESS_MS);
  });

  document.body.addEventListener("pointermove", function (event) {
    if (event.pointerType !== "touch" || !pressStart) return;
    var dx = event.clientX - pressStart.x;
    var dy = event.clientY - pressStart.y;
    if (Math.sqrt(dx * dx + dy * dy) > MOVE_CANCEL_PX) cancelPress();
  });

  document.body.addEventListener("pointerup", cancelPress);
  document.body.addEventListener("pointercancel", cancelPress);

  // A plain tap outside any block (or on a block that isn't the currently
  // revealed one, and wasn't itself a long-press) hides the actions again.
  document.body.addEventListener(
    "pointerup",
    function (event) {
      if (event.pointerType !== "touch") return;
      var block = event.target.closest("[data-block]");
      if (revealedBlock && block !== revealedBlock) clearReveal();
    },
    true
  );
})();
