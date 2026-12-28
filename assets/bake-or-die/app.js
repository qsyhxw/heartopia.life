/* Bake or Die — Zero-dependency client interactions (nav, filters, anchor unlock, copy fallback) */
(function () {
  "use strict";

  /* 1. Mobile Navigation Drawer */
  var menuBtn = document.querySelector("[data-bod-menu]");
  var nav = document.getElementById("bod-primary-nav");
  if (menuBtn && nav) {
    menuBtn.addEventListener("click", function () {
      var open = nav.classList.toggle("is-open");
      menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && nav.classList.contains("is-open")) {
        nav.classList.remove("is-open");
        menuBtn.setAttribute("aria-expanded", "false");
        menuBtn.focus();
      }
    });
  }

  /* Helper: safe select option assignment (08 F4 — never inject query string into CSS selector) */
  function safeSetSelect(selectEl, rawVal) {
    if (!selectEl || !rawVal) return false;
    var target = String(rawVal).trim();
    for (var i = 0; i < selectEl.options.length; i++) {
      if (selectEl.options[i].value === target) {
        selectEl.value = target;
        return true;
      }
    }
    return false;
  }

  /* Helper: build clean space-separated searchable text per table row */
  function rowSearchText(row) {
    var cells = row.querySelectorAll("td, th");
    var parts = [];
    for (var i = 0; i < cells.length; i++) {
      var t = (cells[i].textContent || "").replace(/\s+/g, " ").trim();
      if (t) parts.push(t);
    }
    return parts.join(" ").toLowerCase();
  }

  /* 2. Classes Tier List & All 28 Classes Filter + Anchor Auto-Unlock (03 §8) */
  var classTable = document.getElementById("class-table");
  if (classTable) {
    var cSearch = document.getElementById("class-search");
    var cTier = document.getElementById("class-tier-filter");
    var cUnlock = document.getElementById("class-unlock-filter");
    var cReset = document.getElementById("class-reset");
    var cCount = document.getElementById("class-count");
    var cEmpty = document.getElementById("class-empty-row");
    var cRows = Array.prototype.slice.call(classTable.querySelectorAll("tbody tr[data-slug]"));
    var exactSlug = "";

    var params = new URLSearchParams(window.location.search);
    if (params.get("tier")) safeSetSelect(cTier, params.get("tier"));
    if (params.get("unlock")) safeSetSelect(cUnlock, params.get("unlock"));
    if (params.get("class")) {
      var want = params.get("class").trim().toLowerCase();
      for (var k = 0; k < cRows.length; k++) {
        if ((cRows[k].getAttribute("data-slug") || "").toLowerCase() === want) {
          exactSlug = want;
          break;
        }
      }
    }

    function applyClassFilter() {
      var q = cSearch ? cSearch.value.trim().toLowerCase() : "";
      var tier = cTier ? cTier.value : "ALL";
      var unlock = cUnlock ? cUnlock.value : "ALL";
      var shown = 0;
      for (var i = 0; i < cRows.length; i++) {
        var r = cRows[i];
        var matchSlug = !exactSlug || (r.getAttribute("data-slug") || "").toLowerCase() === exactSlug;
        var matchTier = tier === "ALL" || r.getAttribute("data-tier") === tier;
        var matchUnlock = unlock === "ALL" || r.getAttribute("data-unlock") === unlock;
        var matchQ = !q || rowSearchText(r).indexOf(q) !== -1;
        var ok = matchSlug && matchTier && matchUnlock && matchQ;
        r.hidden = !ok;
        if (ok) shown++;
      }
      if (cEmpty) cEmpty.hidden = shown > 0;
      if (cCount) {
        cCount.textContent = "Showing " + shown + " of " + cRows.length + " classes";
      }
    }

    if (cSearch) {
      cSearch.addEventListener("input", function () {
        exactSlug = "";
        applyClassFilter();
      });
    }
    if (cTier) cTier.addEventListener("change", applyClassFilter);
    if (cUnlock) cUnlock.addEventListener("change", applyClassFilter);
    if (cReset) {
      cReset.addEventListener("click", function () {
        exactSlug = "";
        if (cSearch) cSearch.value = "";
        if (cTier) cTier.value = "ALL";
        if (cUnlock) cUnlock.value = "ALL";
        applyClassFilter();
      });
    }

    /* Tier-grid chip click: auto-unlock filters if target row is hidden */
    var chips = document.querySelectorAll(".bod-tier-chip[href^='#class-']");
    for (var j = 0; j < chips.length; j++) {
      chips[j].addEventListener("click", function (ev) {
        var href = this.getAttribute("href") || "";
        var targetId = href.slice(1);
        var row = document.getElementById(targetId);
        if (!row) return;
        if (row.hidden) {
          exactSlug = "";
          if (cSearch) cSearch.value = "";
          if (cTier) cTier.value = "ALL";
          if (cUnlock) cUnlock.value = "ALL";
          applyClassFilter();
        }
        for (var m = 0; m < cRows.length; m++) cRows[m].classList.remove("bod-highlight-row");
        row.classList.add("bod-highlight-row");
      });
    }

    applyClassFilter();
  }

  /* 3. Pie Recipes & Ingredients Filter + Sort (08 F4) */
  var recipeTable = document.getElementById("recipe-table");
  if (recipeTable) {
    var rBody = recipeTable.querySelector("tbody");
    var rSearch = document.getElementById("recipe-search");
    var rCat = document.getElementById("recipe-cat-filter");
    var rSort = document.getElementById("recipe-sort");
    var rReset = document.getElementById("recipe-reset");
    var rCount = document.getElementById("recipe-count");
    var rEmpty = document.getElementById("recipe-empty-row");
    var rRows = Array.prototype.slice.call(recipeTable.querySelectorAll("tbody tr[data-slug]"));

    var rParams = new URLSearchParams(window.location.search);
    if (rParams.get("cat")) safeSetSelect(rCat, rParams.get("cat"));
    if (rParams.get("sort")) safeSetSelect(rSort, rParams.get("sort"));

    function applyRecipeFilter() {
      var q = rSearch ? rSearch.value.trim().toLowerCase() : "";
      var cat = rCat ? rCat.value : "ALL";
      var sortBy = rSort ? rSort.value : "default";
      var sorted = rRows.slice().sort(function (a, b) {
        if (sortBy === "name") {
          return (a.getAttribute("data-name") || "").localeCompare(b.getAttribute("data-name") || "");
        }
        if (sortBy === "category") {
          var c = (a.getAttribute("data-cat") || "").localeCompare(b.getAttribute("data-cat") || "");
          return c !== 0 ? c : (a.getAttribute("data-name") || "").localeCompare(b.getAttribute("data-name") || "");
        }
        return Number(a.getAttribute("data-order") || "0") - Number(b.getAttribute("data-order") || "0");
      });
      var shown = 0;
      for (var i = 0; i < sorted.length; i++) {
        var r = sorted[i];
        var matchCat = cat === "ALL" || r.getAttribute("data-cat") === cat;
        var matchQ = !q || rowSearchText(r).indexOf(q) !== -1;
        var ok = matchCat && matchQ;
        r.hidden = !ok;
        if (ok) shown++;
        if (rBody && rEmpty) rBody.insertBefore(r, rEmpty);
      }
      if (rEmpty) rEmpty.hidden = shown > 0;
      if (rCount) {
        rCount.textContent = "Showing " + shown + " of " + rRows.length + " pies & ingredients";
      }
    }

    if (rSearch) rSearch.addEventListener("input", applyRecipeFilter);
    if (rCat) rCat.addEventListener("change", applyRecipeFilter);
    if (rSort) rSort.addEventListener("change", applyRecipeFilter);
    if (rReset) {
      rReset.addEventListener("click", function () {
        if (rSearch) rSearch.value = "";
        if (rCat) rCat.value = "ALL";
        if (rSort) rSort.value = "default";
        applyRecipeFilter();
      });
    }
    applyRecipeFilter();
  }

  /* 4. Copy Code Button with Strict Fallback (08 F1) */
  function fallbackCopy(text) {
    try {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.select();
      var ok = document.execCommand("copy") === true;
      document.body.removeChild(ta);
      return ok;
    } catch (_) {
      return false;
    }
  }

  var copyBtns = document.querySelectorAll("[data-copy-code]");
  for (var b = 0; b < copyBtns.length; b++) {
    copyBtns[b].addEventListener("click", function () {
      var btn = this;
      var code = btn.getAttribute("data-copy-code") || "";
      if (!code) return;
      function setStatus(ok) {
        btn.textContent = ok ? "Copied" : "Copy manually";
        if (ok) {
          setTimeout(function () {
            btn.textContent = "Copy";
          }, 1800);
        }
      }
      try {
        if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
          navigator.clipboard.writeText(code).then(
            function () { setStatus(true); },
            function () { setStatus(fallbackCopy(code)); }
          );
          return;
        }
      } catch (_) {
        /* fall through */
      }
      setStatus(fallbackCopy(code));
    });
  }
})();
