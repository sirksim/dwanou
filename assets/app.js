/*
  Recueil — comportements JS.
  Deux responsabilités seulement : le sélecteur de thème et le filtrage
  de la liste de résultats. Aucune dépendance externe.
*/

(function () {
  "use strict";

  var THEME_KEY = "recueil-theme";

  /* ---------- Sélecteur de thème ---------- */

  function initThemeSwitcher() {
    var buttons = document.querySelectorAll("[data-theme-choice]");
    if (!buttons.length) return;

    var current = "auto";
    try {
      current = localStorage.getItem(THEME_KEY) || "auto";
    } catch (e) {}

    function applyChoice(choice) {
      if (choice === "light" || choice === "dark") {
        document.documentElement.setAttribute("data-theme", choice);
      } else {
        document.documentElement.removeAttribute("data-theme");
      }
      buttons.forEach(function (btn) {
        btn.setAttribute(
          "aria-pressed",
          btn.getAttribute("data-theme-choice") === choice ? "true" : "false"
        );
      });
    }

    applyChoice(current);

    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var choice = btn.getAttribute("data-theme-choice");
        try {
          localStorage.setItem(THEME_KEY, choice);
        } catch (e) {}
        applyChoice(choice);
      });
    });
  }

  /* ---------- Filtrage de la liste de résultats ---------- */

  function initResultsFilter() {
    var list = document.getElementById("results-list");
    if (!list) return;

    var typeSelect = document.getElementById("filter-type");
    var decadeSelect = document.getElementById("filter-decade");
    var textInput = document.getElementById("filter-text");
    var countEl = document.getElementById("result-count");
    var noResultsEl = document.getElementById("no-results");
    var entries = Array.prototype.slice.call(
      list.querySelectorAll(".entry")
    );

    function normalise(str) {
      return (str || "")
        .toLowerCase()
        .normalize("NFD")
        .replace(new RegExp("[\\u0300-\\u036f]", "g"), "");
    }

    function applyFilters() {
      var type = typeSelect ? typeSelect.value : "all";
      var decade = decadeSelect ? decadeSelect.value : "all";
      var query = textInput ? normalise(textInput.value.trim()) : "";
      var visible = 0;

      entries.forEach(function (entry) {
        var matchesType = type === "all" || entry.dataset.type === type;
        var matchesDecade =
          decade === "all" || entry.dataset.decade === decade;
        var matchesText =
          !query || normalise(entry.dataset.searchText).indexOf(query) !== -1;

        var show = matchesType && matchesDecade && matchesText;
        entry.hidden = !show;
        if (show) visible += 1;
      });

      if (countEl) {
        countEl.textContent =
          visible + (visible > 1 ? " textes trouvés" : " texte trouvé");
      }

      if (noResultsEl) {
        noResultsEl.classList.toggle("is-visible", visible === 0);
      }
    }

    [typeSelect, decadeSelect].forEach(function (el) {
      if (el) el.addEventListener("change", applyFilters);
    });
    if (textInput) textInput.addEventListener("input", applyFilters);

    /* Reprend le terme saisi dans le champ de recherche de l'en-tête,
       transmis en paramètre d'URL, pour l'appliquer au filtre de titre. */
    try {
      var params = new URLSearchParams(window.location.search);
      var q = params.get("q");
      if (q) {
        var headerSearch = document.getElementById("q");
        if (headerSearch) headerSearch.value = q;
        if (textInput) textInput.value = q;
      }
    } catch (e) {}

    applyFilters();
  }

  document.addEventListener("DOMContentLoaded", function () {
    initThemeSwitcher();
    initResultsFilter();
  });
})();
