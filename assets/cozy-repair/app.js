/* Cozy Repair — Zero-Storage Filter, URL Share & Anchor Unlock Script */
(function () {
  "use strict";

  function safeSelectOption(selectEl, value) {
    if (!selectEl || !value) return false;
    for (var i = 0; i < selectEl.options.length; i++) {
      if (selectEl.options[i].value === value) {
        selectEl.value = value;
        return true;
      }
    }
    return false;
  }

  function copyTextWithFallback(text, btn, defaultLabel) {
    function finish(ok) {
      if (!btn) return;
      btn.textContent = ok ? "Link Copied" : "Copy Manually";
      setTimeout(function () {
        btn.textContent = defaultLabel;
      }, 2200);
    }

    function execFallback() {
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
        finish(ok);
      } catch (_err) {
        finish(false);
      }
    }

    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      try {
        navigator.clipboard
          .writeText(text)
          .then(function () {
            finish(true);
          })
          .catch(function () {
            execFallback();
          });
      } catch (_err) {
        execFallback();
      }
    } else {
      execFallback();
    }
  }

  function initDeviceDatabase() {
    var table = document.getElementById("crp-device-table");
    if (!table) return;
    var tbody = table.querySelector("tbody");
    var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr[data-slug]"));
    var emptyRow = tbody.querySelector("tr.crp-empty-row");
    var searchInput = document.getElementById("crp-filter-search");
    var stageSelect = document.getElementById("crp-filter-stage");
    var catSelect = document.getElementById("crp-filter-cat");
    var fixSelect = document.getElementById("crp-filter-fix");
    var sortSelect = document.getElementById("crp-filter-sort");
    var countEl = document.getElementById("crp-filter-count");
    var resetBtn = document.getElementById("crp-filter-reset");
    var shareBtn = document.getElementById("crp-filter-share");
    var exactSlug = "";

    function rowText(tr) {
      var parts = [];
      for (var i = 0; i < tr.cells.length; i++) {
        parts.push((tr.cells[i].textContent || "").trim());
      }
      return parts.join(" ").toLowerCase();
    }

    function applySort() {
      var mode = sortSelect ? sortSelect.value : "day-asc";
      rows.sort(function (a, b) {
        var da = parseInt(a.getAttribute("data-day") || "99", 10);
        var db = parseInt(b.getAttribute("data-day") || "99", 10);
        var oa = parseInt(a.getAttribute("data-order") || "999", 10);
        var ob = parseInt(b.getAttribute("data-order") || "999", 10);
        var na = (a.getAttribute("data-name") || "").toLowerCase();
        var nb = (b.getAttribute("data-name") || "").toLowerCase();
        if (mode === "day-desc") return db - da || ob - oa || na.localeCompare(nb);
        if (mode === "name-asc") return na.localeCompare(nb);
        return da - db || oa - ob || na.localeCompare(nb);
      });
      for (var i = 0; i < rows.length; i++) {
        tbody.appendChild(rows[i]);
      }
      if (emptyRow) tbody.appendChild(emptyRow);
    }

    function buildShareUrl() {
      var params = new URLSearchParams();
      if (stageSelect && stageSelect.value && stageSelect.value !== "all") params.set("stage", stageSelect.value);
      if (catSelect && catSelect.value && catSelect.value !== "all") params.set("cat", catSelect.value);
      if (fixSelect && fixSelect.value && fixSelect.value !== "all") params.set("fix", fixSelect.value);
      if (sortSelect && sortSelect.value && sortSelect.value !== "day-asc") params.set("sort", sortSelect.value);
      if (searchInput && searchInput.value.trim()) params.set("q", searchInput.value.trim());
      if (exactSlug) params.set("item", exactSlug);
      var qs = params.toString();
      var base = window.location.origin + window.location.pathname;
      return qs ? base + "?" + qs + "#device-database" : base + "#device-database";
    }

    function applyFilter() {
      applySort();
      var q = searchInput ? searchInput.value.trim().toLowerCase() : "";
      var st = stageSelect ? stageSelect.value : "all";
      var cat = catSelect ? catSelect.value : "all";
      var fix = fixSelect ? fixSelect.value : "all";
      var shown = 0;

      for (var i = 0; i < rows.length; i++) {
        var tr = rows[i];
        var matchSlug = !exactSlug || tr.getAttribute("data-slug") === exactSlug;
        var matchStage = st === "all" || tr.getAttribute("data-stage") === st;
        var matchCat = cat === "all" || tr.getAttribute("data-cat") === cat;
        var matchFix = fix === "all" || tr.getAttribute("data-fix") === fix;
        var matchQ = !q || rowText(tr).indexOf(q) !== -1;
        var vis = matchSlug && matchStage && matchCat && matchFix && matchQ;
        tr.hidden = !vis;
        if (vis) shown++;
      }
      if (emptyRow) emptyRow.hidden = shown > 0;
      if (countEl) {
        countEl.textContent = "Showing " + shown + " of " + rows.length + " verified orders";
      }
    }

    function resetAll() {
      exactSlug = "";
      if (searchInput) searchInput.value = "";
      if (stageSelect) stageSelect.value = "all";
      if (catSelect) catSelect.value = "all";
      if (fixSelect) fixSelect.value = "all";
      if (sortSelect) sortSelect.value = "day-asc";
      applyFilter();
    }

    // Parse URL query params safely without CSS selector injection
    var params = new URLSearchParams(window.location.search);
    safeSelectOption(stageSelect, params.get("stage"));
    safeSelectOption(catSelect, params.get("cat"));
    safeSelectOption(fixSelect, params.get("fix"));
    safeSelectOption(sortSelect, params.get("sort"));
    var qParam = params.get("q");
    if (searchInput && qParam) searchInput.value = qParam.slice(0, 80);
    var itemParam = params.get("item");
    if (itemParam) {
      for (var j = 0; j < rows.length; j++) {
        if (rows[j].getAttribute("data-slug") === itemParam) {
          exactSlug = itemParam;
          break;
        }
      }
    }

    if (searchInput) {
      searchInput.addEventListener("input", function () {
        exactSlug = "";
        applyFilter();
      });
    }
    [stageSelect, catSelect, fixSelect, sortSelect].forEach(function (el) {
      if (el) el.addEventListener("change", applyFilter);
    });
    if (resetBtn) resetBtn.addEventListener("click", resetAll);
    if (shareBtn) {
      shareBtn.addEventListener("click", function () {
        copyTextWithFallback(buildShareUrl(), shareBtn, "Copy Share Link");
      });
    }

    // Unlock hidden target row when clicking in-page #dev-... anchor
    window.addEventListener("hashchange", function () {
      if (window.location.hash && window.location.hash.indexOf("#dev-") === 0) {
        var target = document.getElementById(window.location.hash.slice(1));
        if (target && target.hidden) {
          resetAll();
          target.scrollIntoView({ behavior: "smooth", block: "center" });
        }
      }
    });

    applyFilter();
  }

  function initCharacterFilter() {
    var table = document.getElementById("crp-char-table");
    if (!table) return;
    var tbody = table.querySelector("tbody");
    var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr[data-group]"));
    var emptyRow = tbody.querySelector("tr.crp-empty-row");
    var groupSelect = document.getElementById("crp-char-group");
    var sortSelect = document.getElementById("crp-char-sort");
    var searchInput = document.getElementById("crp-char-search");
    var countEl = document.getElementById("crp-char-count");
    var resetBtn = document.getElementById("crp-char-reset");

    function applySort() {
      var mode = sortSelect ? sortSelect.value : "story-asc";
      rows.sort(function (a, b) {
        var ia = parseInt(a.getAttribute("data-order") || "99", 10);
        var ib = parseInt(b.getAttribute("data-order") || "99", 10);
        var na = (a.getAttribute("data-name") || "").toLowerCase();
        var nb = (b.getAttribute("data-name") || "").toLowerCase();
        if (mode === "name-asc") return na.localeCompare(nb);
        if (mode === "name-desc") return nb.localeCompare(na);
        return ia - ib;
      });
      for (var i = 0; i < rows.length; i++) tbody.appendChild(rows[i]);
      if (emptyRow) tbody.appendChild(emptyRow);
    }

    function apply() {
      applySort();
      var g = groupSelect ? groupSelect.value : "all";
      var q = searchInput ? searchInput.value.trim().toLowerCase() : "";
      var shown = 0;
      for (var i = 0; i < rows.length; i++) {
        var tr = rows[i];
        var txt = [];
        for (var c = 0; c < tr.cells.length; c++) txt.push((tr.cells[c].textContent || "").trim());
        var vis = (g === "all" || tr.getAttribute("data-group") === g) && (!q || txt.join(" ").toLowerCase().indexOf(q) !== -1);
        tr.hidden = !vis;
        if (vis) shown++;
      }
      if (emptyRow) emptyRow.hidden = shown > 0;
      if (countEl) countEl.textContent = "Showing " + shown + " of " + rows.length + " verified characters";
    }

    var params = new URLSearchParams(window.location.search);
    safeSelectOption(groupSelect, params.get("group"));
    safeSelectOption(sortSelect, params.get("sort"));
    if (groupSelect) groupSelect.addEventListener("change", apply);
    if (sortSelect) sortSelect.addEventListener("change", apply);
    if (searchInput) searchInput.addEventListener("input", apply);
    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        if (groupSelect) groupSelect.value = "all";
        if (sortSelect) sortSelect.value = "story-asc";
        if (searchInput) searchInput.value = "";
        apply();
      });
    }
    apply();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      initDeviceDatabase();
      initCharacterFilter();
    });
  } else {
    initDeviceDatabase();
    initCharacterFilter();
  }
})();
