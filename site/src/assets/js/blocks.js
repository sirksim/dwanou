// The one interaction the four block actions actually need JS for: the
// Clipboard API has no HTML-only equivalent. A single delegated listener
// on <body> (not one per block) keeps this genuinely minimal regardless of
// how many blocks a document renders -- see the plan's "Copy" action.
(function () {
  function flash(button, label) {
    var original = button.textContent;
    button.textContent = label;
    button.disabled = true;
    window.setTimeout(function () {
      button.textContent = original;
      button.disabled = false;
    }, 1200);
  }

  async function copyToClipboard(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (err) {
      return false;
    }
  }

  document.body.addEventListener("click", function (event) {
    var actionEl = event.target.closest("[data-action]");
    if (!actionEl) return;
    var action = actionEl.dataset.action;
    if (action !== "copy" && action !== "copy-text") return;

    var block = actionEl.closest("[data-block]");
    if (!block) return;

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
  });
})();
