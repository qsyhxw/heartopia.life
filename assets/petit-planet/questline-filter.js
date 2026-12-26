(function () {
  var search = document.getElementById("quest-search");
  var chapterSel = document.getElementById("quest-chapter-select");
  var chips = Array.prototype.slice.call(document.querySelectorAll("[data-quest-chapter]"));
  var rows = Array.prototype.slice.call(document.querySelectorAll("[data-quest-row]"));
  var status = document.getElementById("quest-filter-status");
  var clearBtn = document.getElementById("quest-filter-clear");
  var emptyRow = document.getElementById("quest-empty-row");
  if (!rows.length) return;

  var activeChapter = "all";
  var validChapters = ["all"];
  chips.forEach(function (b) {
    var val = b.getAttribute("data-quest-chapter");
    if (val && validChapters.indexOf(val) === -1) validChapters.push(val);
  });

  function syncControls() {
    chips.forEach(function (b) {
      var on = (b.getAttribute("data-quest-chapter") || "all") === activeChapter;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    if (chapterSel) {
      var matched = false;
      for (var i = 0; i < chapterSel.options.length; i++) {
        if (chapterSel.options[i].value === activeChapter) {
          chapterSel.selectedIndex = i;
          matched = true;
          break;
        }
      }
      if (!matched) chapterSel.selectedIndex = 0;
    }
  }

  function applyFilter() {
    var q = (search ? search.value : "").trim().toLowerCase();
    var shown = 0;
    rows.forEach(function (tr) {
      var ch = tr.getAttribute("data-chapter") || "";
      var cells = Array.prototype.slice.call(tr.querySelectorAll("td"));
      var cellText = cells.map(function (td) { return (td.textContent || "").trim(); }).join(" ");
      var hay = ((tr.getAttribute("data-search") || "") + " " + cellText).toLowerCase();
      var okCh = activeChapter === "all" || ch === activeChapter;
      var okQ = !q || hay.indexOf(q) !== -1;
      var match = okCh && okQ;
      tr.hidden = !match;
      if (match) shown += 1;
    });
    if (emptyRow) emptyRow.hidden = shown > 0;
    if (status) {
      status.textContent = "Showing " + shown + " of " + rows.length + " Story Memo quests";
    }
    if (clearBtn) {
      clearBtn.hidden = activeChapter === "all" && !q;
    }
  }

  function unlockHashTarget(hashStr) {
    if (!hashStr || hashStr.length < 2) return;
    var targetId = hashStr.slice(1);
    var target = document.getElementById(targetId);
    if (!target || !target.hasAttribute("data-quest-row")) return;
    if (target.hidden) {
      activeChapter = "all";
      if (search) search.value = "";
      syncControls();
      applyFilter();
    }
    target.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  try {
    var params = new URLSearchParams(window.location.search);
    var initCh = (params.get("chapter") || "").toLowerCase();
    if (initCh && validChapters.indexOf(initCh) !== -1) {
      activeChapter = initCh;
    }
    var initQ = params.get("q");
    if (initQ && search) search.value = initQ;
  } catch (e) {}

  chips.forEach(function (btn) {
    btn.addEventListener("click", function () {
      activeChapter = btn.getAttribute("data-quest-chapter") || "all";
      syncControls();
      applyFilter();
    });
  });

  if (chapterSel) {
    chapterSel.addEventListener("change", function () {
      var val = chapterSel.value || "all";
      activeChapter = validChapters.indexOf(val) !== -1 ? val : "all";
      syncControls();
      applyFilter();
    });
  }

  if (search) search.addEventListener("input", applyFilter);

  if (clearBtn) {
    clearBtn.addEventListener("click", function () {
      activeChapter = "all";
      if (search) search.value = "";
      syncControls();
      applyFilter();
    });
  }

  window.addEventListener("hashchange", function () {
    unlockHashTarget(window.location.hash);
  });

  syncControls();
  applyFilter();
  if (window.location.hash) {
    unlockHashTarget(window.location.hash);
  }
})();
