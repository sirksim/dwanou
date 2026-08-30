// Persists an explicit light/dark override across visits and updates
// <html data-theme="..."> plus this button's own label/aria-pressed.
// Avoiding a flash of the wrong theme on first paint is a separate,
// synchronous inline script in base.njk's <head> -- a deferred script
// like this one runs too late for that.

const STORAGE_KEY = "theme";
const button = document.getElementById("theme-toggle");

function effectiveTheme() {
  const explicit = document.documentElement.dataset.theme;
  if (explicit === "light" || explicit === "dark") return explicit;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function render() {
  const isDark = effectiveTheme() === "dark";
  button.textContent = isDark ? "Mode clair" : "Mode sombre";
  button.setAttribute("aria-pressed", String(isDark));
}

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  try {
    localStorage.setItem(STORAGE_KEY, theme);
  } catch (e) {
    // Private browsing / storage disabled -- the toggle still works for
    // this page load, it just won't persist across visits.
  }
  render();
}

if (button) {
  render();
  button.addEventListener("click", () => applyTheme(effectiveTheme() === "dark" ? "light" : "dark"));
}
