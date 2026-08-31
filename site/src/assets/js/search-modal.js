// Pagefind's <pagefind-modal> only closes itself on Escape or a click on
// its own backdrop -- clicking a result link that jumps to an in-page
// anchor never navigates away (same pathname, hash-only), so the modal
// is left sitting open on top of the very block it just scrolled to.
// Close it as soon as any result link is activated, regardless of
// whether that ends up being a same-page jump or a full navigation.
//
// A same-page jump needs one more step: dialog.close() hands focus
// back to the trigger button up in the header, and that restored focus
// scrolls the button into view -- undoing a fragment jump made around
// the same time, however that jump is triggered (the browser's own
// default action, or done here manually) and regardless of exactly
// when the restore happens (confirmed directly: it isn't reliably
// synchronous with the close() call, so racing it with a same-tick or
// even a next-frame correction doesn't hold up every time). The only
// reliable fix is denying the trigger focus altogether for a moment:
// a disabled button can't receive focus at all, scripted or not, so
// Pagefind's own focus() call on it becomes a genuine no-op no matter
// when it lands, instead of a race to win.
//
// Capture phase, not bubble: Pagefind's own result-link handling stops
// the click's propagation before it would otherwise reach a plain
// bubble-phase listener on document.
document.addEventListener(
  "click",
  function (event) {
    var link = event.target.closest("pagefind-modal a");
    if (!link) return;
    var dialog = link.closest("dialog");
    if (!dialog) return;
    var url = new URL(link.href, location.href);
    var samePageJump = url.pathname === location.pathname && url.hash;

    if (samePageJump) event.preventDefault();

    var trigger = document.querySelector("pagefind-modal-trigger button");
    if (trigger) trigger.disabled = true;
    dialog.close();

    if (samePageJump) location.hash = url.hash;

    if (trigger) {
      setTimeout(function () {
        trigger.disabled = false;
      }, 500);
    }
  },
  true
);
