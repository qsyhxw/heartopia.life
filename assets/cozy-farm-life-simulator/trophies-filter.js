(function () {
  "use strict";

  var tbody = document.getElementById("cf-trophy-tbody");
  if (!tbody) return;

  var searchInput = document.getElementById("cf-trophy-search");
  var catSelect = document.getElementById("cf-trophy-category");
  var gradeSelect = document.getElementById("cf-trophy-grade");
  var sortSelect = document.getElementById("cf-trophy-sort");
  var resetBtn = document.getElementById("cf-trophy-reset");
  var countEl = document.getElementById("cf-trophy-count");

  var allRows = Array.prototype.slice.call(tbody.querySelectorAll("tr[data-slug]"));
  var totalCount = allRows.length;
  var steamTotal = allRows.filter(function (row) {
    return parseFloat(row.getAttribute("data-steam-pct") || "-1") >= 0;
  }).length;
  var activeSlug = "";

  var emptyRow = document.createElement("tr");
  emptyRow.className = "cf-empty-row";
  emptyRow.hidden = true;
  var emptyCell = document.createElement("td");
  emptyCell.colSpan = 6;
  emptyCell.textContent = "No matching trophies or achievements. Try clearing the search or filter controls.";
  emptyRow.appendChild(emptyCell);
  tbody.appendChild(emptyRow);

  function rowText(row) {
    var cells = row.querySelectorAll("td");
    var parts = [];
    for (var i = 0; i < cells.length; i++) {
      parts.push((cells[i].textContent || "").trim());
    }
    parts.push(row.getAttribute("data-slug") || "");
    return parts.join(" ").toLowerCase();
  }

  function sortRows() {
    var mode = sortSelect ? sortSelect.value : "steam-desc";
    var tierOrder = { platinum: 0, gold: 1, silver: 2, bronze: 3 };
    allRows.sort(function (a, b) {
      var pa = parseFloat(a.getAttribute("data-steam-pct") || "-1");
      var pb = parseFloat(b.getAttribute("data-steam-pct") || "-1");
      var na = (a.getAttribute("data-name") || "").toLowerCase();
      var nb = (b.getAttribute("data-name") || "").toLowerCase();
      var ta = tierOrder[a.getAttribute("data-grade") || "bronze"];
      var tb = tierOrder[b.getAttribute("data-grade") || "bronze"];

      if (mode === "steam-asc") {
        var va = pa < 0 ? 999 : pa;
        var vb = pb < 0 ? 999 : pb;
        return va !== vb ? va - vb : na.localeCompare(nb);
      }
      if (mode === "grade") {
        return ta !== tb ? ta - tb : pb - pa;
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
    var grade = gradeSelect ? gradeSelect.value : "all";
    var shown = 0;

    for (var i = 0; i < allRows.length; i++) {
      var row = allRows[i];
      var slug = row.getAttribute("data-slug") || "";
      var rowCat = row.getAttribute("data-category") || "";
      var rowGrade = row.getAttribute("data-grade") || "";
      var isRare = row.getAttribute("data-rare") === "true";

      var ok = true;
      if (activeSlug && slug !== activeSlug) ok = false;
      if (ok && q && rowText(row).indexOf(q) === -1) ok = false;
      if (ok && cat !== "all" && rowCat !== cat) ok = false;
      if (ok && grade !== "all") {
        if (grade === "rare") {
          ok = isRare;
        } else if (grade === "platinum-gold") {
          ok = rowGrade === "platinum" || rowGrade === "gold";
        } else {
          ok = rowGrade === grade;
        }
      }

      row.hidden = !ok;
      if (ok) shown++;
    }

    emptyRow.hidden = shown > 0;
    if (countEl) {
      countEl.textContent = "Showing " + shown + " of " + totalCount + " PS5 trophies (" + steamTotal + " matching Steam achievements)";
    }
  }

  function resetAll() {
    activeSlug = "";
    if (searchInput) searchInput.value = "";
    if (catSelect) catSelect.value = "all";
    if (gradeSelect) gradeSelect.value = "all";
    if (sortSelect) sortSelect.value = "steam-desc";
    applyFilters();
  }

  function revealRowById(targetId) {
    if (!targetId) return;
    var el = document.getElementById(targetId);
    if (!el || el.tagName !== "TR") return;
    if (el.hidden) {
      resetAll();
    }
    el.classList.remove("cf-row-flash");
    void el.offsetWidth;
    el.classList.add("cf-row-flash");
    el.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  function syncFromQuery() {
    var params = new URLSearchParams(window.location.search);
    var filter = params.get("filter");
    var cat = params.get("cat");
    var ach = params.get("ach");
    if (filter && gradeSelect) {
      for (var i = 0; i < gradeSelect.options.length; i++) {
        if (gradeSelect.options[i].value === filter) {
          gradeSelect.value = filter;
          break;
        }
      }
    }
    if (cat && catSelect) {
      for (var j = 0; j < catSelect.options.length; j++) {
        if (catSelect.options[j].value === cat) {
          catSelect.value = cat;
          break;
        }
      }
    }
    if (ach) {
      activeSlug = ach.toLowerCase();
    }
  }

  if (searchInput) {
    searchInput.addEventListener("input", function () {
      activeSlug = "";
      applyFilters();
    });
  }
  if (catSelect) catSelect.addEventListener("change", applyFilters);
  if (gradeSelect) gradeSelect.addEventListener("change", applyFilters);
  if (sortSelect) sortSelect.addEventListener("change", applyFilters);
  if (resetBtn) resetBtn.addEventListener("click", resetAll);

  document.addEventListener("click", function (ev) {
    var link = ev.target.closest("a[href^='#ach-']");
    if (!link) return;
    var id = link.getAttribute("href").slice(1);
    revealRowById(id);
  });

  window.addEventListener("hashchange", function () {
    var h = window.location.hash.replace(/^#/, "");
    if (h.indexOf("ach-") === 0) revealRowById(h);
  });

  syncFromQuery();
  applyFilters();
  if (window.location.hash && window.location.hash.indexOf("#ach-") === 0) {
    revealRowById(window.location.hash.slice(1));
  }
})();
