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

  chips.forEach(function (btn) {
    btn.addEventListener("click", function () {
      activeGroup = btn.getAttribute("data-neighbor-filter") || "all";
      chips.forEach(function (b) {
        var on = b === btn;
        b.classList.toggle("active", on);
        b.setAttribute("aria-pressed", on ? "true" : "false");
      });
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
      chips.forEach(function (b) {
        var on = b.getAttribute("data-neighbor-filter") === "all";
        b.classList.toggle("active", on);
        b.setAttribute("aria-pressed", on ? "true" : "false");
      });
      applyFilter();
    });
  }
  applyFilter();
})();
