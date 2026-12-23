(function () {
  var tbody = document.getElementById("cgr-ach-tbody");
  if (!tbody) return;
  var searchInput = document.getElementById("cgr-ach-search");
  var sortSelect = document.getElementById("cgr-ach-sort");
  var resetBtn = document.getElementById("cgr-ach-reset");
  var emptyBox = document.getElementById("cgr-ach-empty");
  var emptyResetBtn = document.getElementById("cgr-ach-empty-reset");
  var statusEl = document.getElementById("cgr-ach-count");
  var chips = Array.prototype.slice.call(document.querySelectorAll("[data-ach-filter]"));
  var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr"));
  var total = rows.length;
  var activeCategory = "all";
  var lockedSlug = "";

  function rowText(row) {
    var cells = Array.prototype.slice.call(row.querySelectorAll("td"));
    return cells
      .map(function (c) { return (c.textContent || "").trim(); })
      .join(" ")
      .toLowerCase();
  }

  function sortRows() {
    var mode = sortSelect ? sortSelect.value : "rate-desc";
    var sorted = rows.slice().sort(function (a, b) {
      var ra = parseFloat(a.getAttribute("data-rate") || "0");
      var rb = parseFloat(b.getAttribute("data-rate") || "0");
      var na = (a.getAttribute("data-name") || "").toLowerCase();
      var nb = (b.getAttribute("data-name") || "").toLowerCase();
      var oa = parseInt(a.getAttribute("data-order") || "0", 10);
      var ob = parseInt(b.getAttribute("data-order") || "0", 10);
      if (mode === "rate-asc") return ra - rb || oa - ob;
      if (mode === "name") return na.localeCompare(nb);
      if (mode === "order") return oa - ob;
      return rb - ra || oa - ob;
    });
    sorted.forEach(function (r) { tbody.appendChild(r); });
  }

  function applyFilters() {
    sortRows();
    var q = searchInput ? searchInput.value.trim().toLowerCase() : "";
    var shown = 0;
    rows.forEach(function (row) {
      var cat = row.getAttribute("data-category") || "";
      var slug = row.getAttribute("data-slug") || "";
      var matchCat = activeCategory === "all" || cat === activeCategory;
      var matchSlug = !lockedSlug || slug === lockedSlug;
      var matchQuery = !q || rowText(row).indexOf(q) !== -1;
      var visible = matchCat && matchSlug && matchQuery;
      row.hidden = !visible;
      if (visible) shown += 1;
    });
    if (statusEl) {
      statusEl.textContent = "Showing " + shown + " of " + total + " official Steam achievements.";
    }
    if (emptyBox) {
      emptyBox.hidden = shown > 0;
    }
  }

  function setCategory(cat) {
    activeCategory = cat || "all";
    chips.forEach(function (chip) {
      var on = chip.getAttribute("data-ach-filter") === activeCategory;
      chip.classList.toggle("is-active", on);
      chip.setAttribute("aria-pressed", on ? "true" : "false");
    });
    applyFilters();
  }

  function resetAll() {
    lockedSlug = "";
    if (searchInput) searchInput.value = "";
    if (sortSelect) sortSelect.value = "rate-desc";
    setCategory("all");
  }

  function unlockHashTarget() {
    var hash = window.location.hash ? window.location.hash.slice(1) : "";
    if (!hash) return;
    var target = document.getElementById(hash);
    if (!target || target.tagName !== "TR") return;
    if (target.hidden) {
      lockedSlug = "";
      if (searchInput) searchInput.value = "";
      setCategory("all");
    }
    target.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  chips.forEach(function (chip) {
    chip.addEventListener("click", function () {
      setCategory(chip.getAttribute("data-ach-filter") || "all");
    });
  });

  if (searchInput) {
    searchInput.addEventListener("input", function () {
      lockedSlug = "";
      applyFilters();
    });
  }
  if (sortSelect) {
    sortSelect.addEventListener("change", applyFilters);
  }
  if (resetBtn) {
    resetBtn.addEventListener("click", resetAll);
  }
  if (emptyResetBtn) {
    emptyResetBtn.addEventListener("click", resetAll);
  }

  var params = new URLSearchParams(window.location.search);
  var paramAch = (params.get("ach") || "").trim().toLowerCase();
  if (paramAch) {
    var exact = rows.some(function (r) { return (r.getAttribute("data-slug") || "") === paramAch; });
    if (exact) {
      lockedSlug = paramAch;
    } else if (searchInput) {
      searchInput.value = paramAch.replace(/-/g, " ");
    }
  }
  var paramCat = (params.get("category") || "").trim().toLowerCase();
  if (paramCat && chips.some(function (c) { return c.getAttribute("data-ach-filter") === paramCat; })) {
    activeCategory = paramCat;
  }

  setCategory(activeCategory);
  window.addEventListener("hashchange", unlockHashTarget);
  unlockHashTarget();
})();
