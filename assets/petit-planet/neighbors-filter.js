(function () {
  var search = document.getElementById("neighbor-search");
  var sortSel = document.getElementById("neighbor-sort");
  var tbody = document.getElementById("neighbor-tbody");
  var chips = Array.prototype.slice.call(document.querySelectorAll("[data-neighbor-filter]"));
  var rows = Array.prototype.slice.call(document.querySelectorAll("[data-neighbor-row]"));
  var status = document.getElementById("neighbor-filter-status");
  var clearBtn = document.getElementById("neighbor-filter-clear");
  if (!rows.length) return;

  var activeGroup = "all";
  var validGroups = ["all"];
  chips.forEach(function (b) {
    var val = b.getAttribute("data-neighbor-filter");
    if (val && validGroups.indexOf(val) === -1) validGroups.push(val);
  });

  function syncChipState() {
    chips.forEach(function (b) {
      var on = (b.getAttribute("data-neighbor-filter") || "all") === activeGroup;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }

  function applySort() {
    if (!sortSel || !tbody) return;
    var mode = sortSel.value || "default";
    var ordered = rows.slice().sort(function (a, b) {
      if (mode === "name-asc") return (a.getAttribute("data-name") || "").localeCompare(b.getAttribute("data-name") || "");
      if (mode === "name-desc") return (b.getAttribute("data-name") || "").localeCompare(a.getAttribute("data-name") || "");
      if (mode === "group") return (a.getAttribute("data-group") || "").localeCompare(b.getAttribute("data-group") || "") || (a.getAttribute("data-name") || "").localeCompare(b.getAttribute("data-name") || "");
      return Number(a.getAttribute("data-order") || 0) - Number(b.getAttribute("data-order") || 0);
    });
    ordered.forEach(function (tr) { tbody.appendChild(tr); });
  }

  function applyFilter() {
    applySort();
    var q = (search ? search.value : "").trim().toLowerCase();
    var shown = 0;
    rows.forEach(function (tr) {
      var grp = tr.getAttribute("data-group") || "";
      var hay = (tr.getAttribute("data-search") || tr.textContent || "").toLowerCase();
      var okGroup = activeGroup === "all" || grp === activeGroup;
      var okQuery = !q || hay.indexOf(q) !== -1;
      var match = okGroup && okQuery;
      tr.hidden = !match;
      if (match) shown += 1;
    });
    if (status) {
      status.textContent = "Showing " + shown + " of " + rows.length + " movable Neighbors";
    }
    if (clearBtn) {
      clearBtn.hidden = activeGroup === "all" && !q && (!sortSel || sortSel.value === "default");
    }
  }

  function unlockHashTarget(hashStr) {
    if (!hashStr || hashStr.length < 2) return;
    var targetId = hashStr.slice(1);
    try { targetId = decodeURIComponent(targetId); } catch (e) {}
    var target = document.getElementById(targetId);
    if (!target || !target.hasAttribute("data-neighbor-row")) return;
    if (target.hidden) {
      activeGroup = "all";
      if (search) search.value = "";
      syncChipState();
      applyFilter();
    }
    target.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  // Optional query-string preselection (?group=starter|permanent|seasonal&q=...&sort=...)
  try {
    var params = new URLSearchParams(window.location.search);
    var initGrp = (params.get("group") || "").trim().toLowerCase();
    if (initGrp && validGroups.indexOf(initGrp) !== -1) {
      activeGroup = initGrp;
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
      activeGroup = btn.getAttribute("data-neighbor-filter") || "all";
      syncChipState();
      applyFilter();
    });
  });
  if (search) search.addEventListener("input", applyFilter);
  if (sortSel) sortSel.addEventListener("change", applyFilter);
  if (clearBtn) {
    clearBtn.addEventListener("click", function () {
      activeGroup = "all";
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
