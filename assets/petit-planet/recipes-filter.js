(function () {
  var search = document.getElementById("recipe-search");
  var sortSel = document.getElementById("recipe-sort");
  var tbody = document.getElementById("recipe-tbody");
  var chips = Array.prototype.slice.call(document.querySelectorAll("[data-recipe-filter]"));
  var rows = Array.prototype.slice.call(document.querySelectorAll("[data-recipe-row]"));
  var status = document.getElementById("recipe-filter-status");
  var clearBtn = document.getElementById("recipe-filter-clear");
  var emptyRow = document.getElementById("recipe-empty-row");
  if (!rows.length) return;
  var activeCookware = "all";

  function applySort() {
    if (!sortSel || !tbody) return;
    var mode = sortSel.value || "default";
    var ordered = rows.slice().sort(function (a, b) {
      if (mode === "name-asc") {
        return (a.getAttribute("data-name") || "").localeCompare(b.getAttribute("data-name") || "");
      }
      if (mode === "level-asc") {
        var laRaw = a.getAttribute("data-level");
        var lbRaw = b.getAttribute("data-level");
        var la = laRaw ? Number(laRaw) : Number.POSITIVE_INFINITY;
        var lb = lbRaw ? Number(lbRaw) : Number.POSITIVE_INFINITY;
        if (isNaN(la)) la = Number.POSITIVE_INFINITY;
        if (isNaN(lb)) lb = Number.POSITIVE_INFINITY;
        return (la - lb) ||
          (a.getAttribute("data-name") || "").localeCompare(b.getAttribute("data-name") || "");
      }
      if (mode === "strength-desc") {
        return (Number(b.getAttribute("data-strength") || 0) - Number(a.getAttribute("data-strength") || 0)) ||
          (a.getAttribute("data-name") || "").localeCompare(b.getAttribute("data-name") || "");
      }
      return Number(a.getAttribute("data-order") || 0) - Number(b.getAttribute("data-order") || 0);
    });
    ordered.forEach(function (tr) { tbody.appendChild(tr); });
    if (emptyRow) tbody.appendChild(emptyRow);
  }

  function syncChipState() {
    chips.forEach(function (b) {
      var on = (b.getAttribute("data-recipe-filter") || "all") === activeCookware;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }

  function applyFilter() {
    applySort();
    var q = (search ? search.value : "").trim().toLowerCase();
    var shown = 0;
    rows.forEach(function (tr) {
      var cw = tr.getAttribute("data-cookware") || "";
      var cells = Array.prototype.slice.call(tr.querySelectorAll("td"));
      var cellText = cells.map(function (td) { return (td.textContent || "").trim(); }).join(" ");
      var hay = ((tr.getAttribute("data-search") || "") + " " + cellText).toLowerCase();
      var okCw = activeCookware === "all" || cw === activeCookware;
      var okQuery = !q || hay.indexOf(q) !== -1;
      var match = okCw && okQuery;
      tr.hidden = !match;
      if (match) shown += 1;
    });
    if (emptyRow) emptyRow.hidden = shown > 0;
    if (status) {
      status.textContent = "Showing " + shown + " of " + rows.length + " verified cooking recipes";
    }
    if (clearBtn) {
      clearBtn.hidden = activeCookware === "all" && !q && (!sortSel || sortSel.value === "default");
    }
  }

  function unlockHashTarget(hashStr) {
    if (!hashStr || hashStr.length < 2) return;
    var targetId = hashStr.slice(1);
    try { targetId = decodeURIComponent(targetId); } catch (e) {}
    var target = document.getElementById(targetId);
    if (!target || !target.hasAttribute("data-recipe-row")) return;
    if (target.hidden) {
      activeCookware = "all";
      if (search) search.value = "";
      syncChipState();
      applyFilter();
    }
    target.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  // Optional query-string preselection (?cookware=pot|oven|blender&q=...&sort=...)
  try {
    var params = new URLSearchParams(window.location.search);
    var initCw = (params.get("cookware") || "").trim().toLowerCase();
    if (initCw && chips.some(function (b) { return b.getAttribute("data-recipe-filter") === initCw; })) {
      activeCookware = initCw;
    }
    var initQ = params.get("q");
    if (initQ && search) search.value = initQ;
    var initSort = (params.get("sort") || "").trim().toLowerCase();
    if (initSort && sortSel) {
      for (var i = 0; i < sortSel.options.length; i++) {
        if (sortSel.options[i].value === initSort) {
          sortSel.selectedIndex = i;
          break;
        }
      }
    }
  } catch (e) {}

  chips.forEach(function (btn) {
    btn.addEventListener("click", function () {
      activeCookware = btn.getAttribute("data-recipe-filter") || "all";
      syncChipState();
      applyFilter();
    });
  });
  if (search) search.addEventListener("input", applyFilter);
  if (sortSel) sortSel.addEventListener("change", applyFilter);
  if (clearBtn) {
    clearBtn.addEventListener("click", function () {
      activeCookware = "all";
      if (search) search.value = "";
      if (sortSel) sortSel.value = "default";
      syncChipState();
      applyFilter();
    });
  }

  window.addEventListener("hashchange", function () {
    unlockHashTarget(window.location.hash);
  });

  syncChipState();
  applyFilter();
  if (window.location.hash) {
    unlockHashTarget(window.location.hash);
  }
})();
