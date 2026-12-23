(function () {
  "use strict";

  var tbody = document.getElementById("rm-ach-tbody");
  if (!tbody) return;

  var searchInput = document.getElementById("rm-ach-search");
  var catSelect = document.getElementById("rm-ach-category");
  var typeSelect = document.getElementById("rm-ach-type");
  var sortSelect = document.getElementById("rm-ach-sort");
  var resetBtn = document.getElementById("rm-ach-reset");
  var countEl = document.getElementById("rm-ach-count");

  var allRows = Array.prototype.slice.call(tbody.querySelectorAll("tr[data-slug]"));
  var totalCount = allRows.length;
  var hiddenTotal = allRows.filter(function (row) {
    return row.getAttribute("data-hidden") === "true";
  }).length;
  var activeSlug = "";

  var emptyRow = document.createElement("tr");
  emptyRow.className = "rm-empty-row";
  emptyRow.hidden = true;
  var emptyCell = document.createElement("td");
  emptyCell.colSpan = 5;
  emptyCell.textContent = "No matching achievements. Clear the search or reset the filters to view all entries.";
  emptyRow.appendChild(emptyCell);
  tbody.appendChild(emptyRow);

  function hasOptionValue(selectEl, val) {
    if (!selectEl || !val) return false;
    var opts = selectEl.options || selectEl.querySelectorAll("option");
    for (var i = 0; i < opts.length; i++) {
      if (opts[i].value === val) return true;
    }
    return false;
  }

  function rowText(row) {
    var cells = row.querySelectorAll("td");
    var parts = [];
    for (var i = 0; i < cells.length; i++) {
      parts.push((cells[i].textContent || "").trim());
    }
    parts.push(row.getAttribute("data-slug") || "");
    parts.push(row.getAttribute("data-api") || "");
    return parts.join(" ").toLowerCase();
  }

  function sortRows() {
    var mode = sortSelect ? sortSelect.value : "pct-desc";
    allRows.sort(function (a, b) {
      var pa = parseFloat(a.getAttribute("data-pct") || "0");
      var pb = parseFloat(b.getAttribute("data-pct") || "0");
      var na = (a.getAttribute("data-name") || "").toLowerCase();
      var nb = (b.getAttribute("data-name") || "").toLowerCase();

      if (mode === "pct-asc") {
        return pa !== pb ? pa - pb : na.localeCompare(nb);
      }
      if (mode === "name") {
        return na.localeCompare(nb);
      }
      return pb !== pa ? pb - pa : na.localeCompare(nb);
    });
    for (var i = 0; i < allRows.length; i++) {
      tbody.insertBefore(allRows[i], emptyRow);
    }
  }

  function applyFilters() {
    sortRows();
    var q = searchInput ? searchInput.value.trim().toLowerCase() : "";
    var cat = catSelect ? catSelect.value : "all";
    var kind = typeSelect ? typeSelect.value : "all";
    var shown = 0;

    for (var i = 0; i < allRows.length; i++) {
      var row = allRows[i];
      var slug = row.getAttribute("data-slug") || "";
      var rowCat = row.getAttribute("data-category") || "";
      var isHidden = row.getAttribute("data-hidden") === "true";
      var isFullOnly = row.getAttribute("data-full-only") === "true";
      var isEarlyDemoNote = row.getAttribute("data-early-demo-note") === "true";
      var pct = parseFloat(row.getAttribute("data-pct") || "0");

      var ok = true;
      if (activeSlug && slug !== activeSlug) ok = false;
      if (ok && q && rowText(row).indexOf(q) === -1) ok = false;
      if (ok && cat !== "all" && rowCat !== cat) ok = false;
      if (ok && kind !== "all") {
        if (kind === "hidden") {
          ok = isHidden;
        } else if (kind === "rare") {
          ok = pct < 10.0;
        } else if (kind === "full-only") {
          ok = isFullOnly;
        } else if (kind === "early-demo-note") {
          ok = isEarlyDemoNote;
        }
      }

      row.hidden = !ok;
      if (ok) shown++;
    }

    emptyRow.hidden = shown > 0;
    if (countEl) {
      var suffix = activeSlug ? " · filtered by deep link: " + activeSlug : "";
      countEl.textContent = "Showing " + shown + " of " + totalCount + " Steam achievements (" + hiddenTotal + " hidden endings)" + suffix;
    }
  }

  function resetAll() {
    activeSlug = "";
    if (searchInput) searchInput.value = "";
    if (catSelect) catSelect.value = "all";
    if (typeSelect) typeSelect.value = "all";
    if (sortSelect) sortSelect.value = "pct-desc";
    applyFilters();
  }

  function revealRowById(targetId) {
    if (!targetId) return;
    var el = document.getElementById(targetId);
    if (!el || el.tagName !== "TR") return;
    if (el.hidden) {
      resetAll();
    }
    el.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  if (searchInput) {
    searchInput.addEventListener("input", function () {
      activeSlug = "";
      applyFilters();
    });
  }
  if (catSelect) {
    catSelect.addEventListener("change", function () {
      activeSlug = "";
      applyFilters();
    });
  }
  if (typeSelect) {
    typeSelect.addEventListener("change", function () {
      activeSlug = "";
      applyFilters();
    });
  }
  if (sortSelect) sortSelect.addEventListener("change", applyFilters);
  if (resetBtn) resetBtn.addEventListener("click", resetAll);

  // Safe per-parameter validation (immune to quotes/CSS selector injection)
  try {
    var params = new URLSearchParams(window.location.search);
    var pCat = params.get("category");
    var pType = params.get("type");
    var pSlug = params.get("achievement");
    if (hasOptionValue(catSelect, pCat)) {
      catSelect.value = pCat;
    }
    if (hasOptionValue(typeSelect, pType)) {
      typeSelect.value = pType;
    }
    if (pSlug) {
      var clean = pSlug.trim().toLowerCase();
      var exists = allRows.some(function (r) {
        return (r.getAttribute("data-slug") || "") === clean;
      });
      if (exists) activeSlug = clean;
    }
  } catch (e) {
    // Ignore malformed query strings
  }

  // Unlock filtered rows when clicking external/table-jump anchor links
  document.addEventListener("click", function (ev) {
    var a = ev.target && ev.target.closest ? ev.target.closest('a[href^="#ach-"]') : null;
    if (!a) return;
    var id = a.getAttribute("href").slice(1);
    var el = document.getElementById(id);
    if (el && el.hidden) {
      resetAll();
    }
  });

  window.addEventListener("hashchange", function () {
    if (window.location.hash && window.location.hash.indexOf("#ach-") === 0) {
      revealRowById(window.location.hash.slice(1));
    }
  });

  applyFilters();
  if (window.location.hash && window.location.hash.indexOf("#ach-") === 0) {
    revealRowById(window.location.hash.slice(1));
  }
})();
