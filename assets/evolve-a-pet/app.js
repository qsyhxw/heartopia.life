(function () {
  "use strict";

  /* 1. Mobile navigation toggle */
  var menuBtn = document.querySelector("[data-eap-menu-btn]");
  var nav = document.querySelector("[data-eap-nav]");
  if (menuBtn && nav) {
    menuBtn.addEventListener("click", function () {
      var open = nav.classList.toggle("is-open");
      menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && nav.classList.contains("is-open")) {
        nav.classList.remove("is-open");
        menuBtn.setAttribute("aria-expanded", "false");
        menuBtn.focus();
      }
    });
  }

  /* 2. Safe copy button (clipboard sync throw + Promise reject + strict execCommand === true) */
  function fallbackCopy(code) {
    var ta = document.createElement("textarea");
    ta.value = code;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.focus();
    ta.select();
    var ok = false;
    try {
      ok = document.execCommand("copy") === true;
    } catch (_) {
      ok = false;
    }
    document.body.removeChild(ta);
    return ok;
  }

  function selectCodeText(btn) {
    var row = btn.closest("tr");
    if (!row) return;
    var codeEl = row.querySelector("code");
    if (!codeEl || !window.getSelection) return;
    try {
      var range = document.createRange();
      range.selectNodeContents(codeEl);
      var sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
    } catch (_) {}
  }

  document.querySelectorAll("[data-copy-code]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var code = btn.getAttribute("data-copy-code") || "";
      if (!code) return;
      var orig = btn.getAttribute("data-orig-label") || btn.textContent || "Copy";
      btn.setAttribute("data-orig-label", orig);

      function mark(ok) {
        if (ok) {
          btn.textContent = "Copied";
          setTimeout(function () {
            btn.textContent = orig;
          }, 1800);
        } else {
          selectCodeText(btn);
          btn.textContent = "Copy manually";
          setTimeout(function () {
            btn.textContent = orig;
          }, 2600);
        }
      }

      if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
        try {
          var p = navigator.clipboard.writeText(code);
          if (p && typeof p.then === "function") {
            p.then(
              function () {
                mark(true);
              },
              function () {
                mark(fallbackCopy(code));
              }
            );
            return;
          }
        } catch (_) {
          mark(fallbackCopy(code));
          return;
        }
      }
      mark(fallbackCopy(code));
    });
  });

  /* 3. Catalog Filter & Sort (Zones / Pets / Mutations / Game Passes) */
  var catalogTable = document.getElementById("catalog-table");
  if (catalogTable) {
    var tbody = catalogTable.querySelector("tbody");
    var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr[data-slug]"));
    var emptyRow = document.getElementById("catalog-empty-row");
    var searchInput = document.getElementById("catalog-search");
    var catSelect = document.getElementById("catalog-category");
    var srcSelect = document.getElementById("catalog-source");
    var sortSelect = document.getElementById("catalog-sort");
    var resetBtn = document.getElementById("catalog-reset");
    var statusEl = document.getElementById("catalog-status");
    var activeSlug = "";

    function safeSelectByValue(selectEl, rawVal) {
      if (!selectEl || !rawVal) return false;
      var target = String(rawVal);
      for (var i = 0; i < selectEl.options.length; i++) {
        if (selectEl.options[i].value === target) {
          selectEl.selectedIndex = i;
          return true;
        }
      }
      return false;
    }

    function rowSearchText(tr) {
      var parts = [];
      var cells = tr.querySelectorAll("td");
      for (var i = 0; i < cells.length; i++) {
        parts.push((cells[i].textContent || "").trim());
      }
      parts.push(tr.getAttribute("data-slug") || "");
      return parts.join(" ").toLowerCase();
    }

    var rowMeta = rows.map(function (tr, idx) {
      return {
        el: tr,
        idx: idx,
        slug: tr.getAttribute("data-slug") || "",
        name: (tr.getAttribute("data-name") || "").toLowerCase(),
        cat: tr.getAttribute("data-category") || "",
        src: tr.getAttribute("data-source") || "",
        order: Number(tr.getAttribute("data-order") || idx),
        haystack: rowSearchText(tr),
      };
    });

    function applyFilter() {
      var q = (searchInput ? searchInput.value : "").trim().toLowerCase();
      var cat = catSelect ? catSelect.value : "all";
      var src = srcSelect ? srcSelect.value : "all";
      var sortBy = sortSelect ? sortSelect.value : "order";

      var sorted = rowMeta.slice().sort(function (a, b) {
        if (sortBy === "name-asc") return a.name.localeCompare(b.name);
        if (sortBy === "name-desc") return b.name.localeCompare(a.name);
        if (sortBy === "category") return a.cat.localeCompare(b.cat) || a.order - b.order;
        return a.order - b.order;
      });

      var shown = 0;
      sorted.forEach(function (item) {
        tbody.appendChild(item.el);
        var matchSlug = !activeSlug || item.slug === activeSlug;
        var matchCat = cat === "all" || item.cat === cat;
        var matchSrc = src === "all" || item.src === src;
        var matchQ = !q || item.haystack.indexOf(q) !== -1;
        var visible = matchSlug && matchCat && matchSrc && matchQ;
        item.el.hidden = !visible;
        if (visible) shown += 1;
      });

      if (emptyRow) {
        tbody.appendChild(emptyRow);
        emptyRow.hidden = shown > 0;
      }
      if (statusEl) {
        statusEl.textContent =
          "Showing " + shown + " of " + rowMeta.length + " Evolve A Pet entries.";
      }
    }

    function unlockHashTarget() {
      var hash = (window.location.hash || "").replace(/^#/, "");
      if (!hash) return;
      var target = document.getElementById(hash);
      if (!target) return;
      if (target.tagName === "TR" && target.hidden) {
        activeSlug = "";
        if (searchInput) searchInput.value = "";
        if (catSelect) catSelect.selectedIndex = 0;
        if (srcSelect) srcSelect.selectedIndex = 0;
        applyFilter();
      }
      if (target.tagName === "TR") {
        rows.forEach(function (r) {
          r.classList.remove("is-highlighted");
        });
        target.classList.add("is-highlighted");
        target.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    }

    /* Read query parameters safely without CSS attribute selector injection */
    try {
      var params = new URLSearchParams(window.location.search);
      var qCat = params.get("category");
      var qSrc = params.get("source");
      var qEntity = params.get("entity");
      var qText = params.get("q");
      if (qCat) safeSelectByValue(catSelect, qCat);
      if (qSrc) safeSelectByValue(srcSelect, qSrc);
      if (qEntity) {
        var found = rowMeta.some(function (m) {
          return m.slug === qEntity;
        });
        if (found) activeSlug = qEntity;
      }
      if (qText && searchInput) searchInput.value = qText;
    } catch (_) {}

    if (searchInput) {
      searchInput.addEventListener("input", function () {
        activeSlug = "";
        applyFilter();
      });
    }
    if (catSelect) catSelect.addEventListener("change", applyFilter);
    if (srcSelect) srcSelect.addEventListener("change", applyFilter);
    if (sortSelect) sortSelect.addEventListener("change", applyFilter);
    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        activeSlug = "";
        if (searchInput) searchInput.value = "";
        if (catSelect) catSelect.selectedIndex = 0;
        if (srcSelect) srcSelect.selectedIndex = 0;
        if (sortSelect) sortSelect.selectedIndex = 0;
        rows.forEach(function (r) {
          r.classList.remove("is-highlighted");
        });
        applyFilter();
      });
    }

    window.addEventListener("hashchange", unlockHashTarget);
    applyFilter();
    unlockHashTarget();
  }

  /* 4. Exact Integer Income & Upgrade Planner (zero IEEE-754 float drift) */
  var calcForm = document.getElementById("income-calculator-form");
  if (calcForm) {
    var elPetCash = document.getElementById("calc-pet-cash");
    var elSlots = document.getElementById("calc-slots");
    var elPassCash = document.getElementById("calc-x2-cash");
    var elGoal = document.getElementById("calc-goal");
    var elFruitXp = document.getElementById("calc-fruit-xp");
    var elEvoXp = document.getElementById("calc-evo-xp");
    var elPassXp = document.getElementById("calc-x10-xp");

    var outSec = document.getElementById("out-cash-sec");
    var outMin = document.getElementById("out-cash-min");
    var outTime = document.getElementById("out-goal-time");
    var outFuse = document.getElementById("out-fuse-xp");

    function clampInt(val, min, max, fallback) {
      var raw = String(val == null ? "" : val).trim().replace(/,/g, "");
      if (!raw) return fallback;
      var num = Number(raw);
      if (!isFinite(num)) return fallback;
      var n = Math.trunc(num);
      if (n < min) return min;
      if (n > max) return max;
      return n;
    }

    function fmtNum(n) {
      return Number(n).toLocaleString("en-US");
    }

    function fmtDuration(seconds) {
      if (seconds <= 0) return "Instant";
      if (seconds < 60) return seconds + "s";
      var mins = Math.floor(seconds / 60);
      var remS = seconds % 60;
      if (mins < 60) return mins + "m " + remS + "s";
      var hrs = Math.floor(seconds / 3600);
      var remAfterH = seconds % 3600;
      var remM = Math.floor(remAfterH / 60);
      var remSec = remAfterH % 60;
      return hrs + "h " + remM + "m " + remSec + "s";
    }

    function computePlanner() {
      var perPet = clampInt(elPetCash.value, 1, 10000000, 45);
      var slots = clampInt(elSlots.value, 1, 20, 5);
      var cashMult = elPassCash && elPassCash.checked ? 2 : 1;
      var goalCash = clampInt(elGoal.value, 100, 1000000000, 100000);
      var fruitXp = clampInt(elFruitXp.value, 10, 500000, 508);
      var evoXp = clampInt(elEvoXp.value, 100, 50000000, 500);
      var passiveXpMult = elPassXp && elPassXp.checked ? 10 : 1;

      var cashPerSec = perPet * slots * cashMult;
      var cashPerMin = cashPerSec * 60;
      /* Ceiling seconds using exact integer division */
      var secToGoal = Math.floor((goalCash + cashPerSec - 1) / cashPerSec);
      /* Exact fruit deliveries needed for 1 pet and for 3 identical Evo 6 pets */
      var fruitsOne = Math.floor((evoXp + fruitXp - 1) / fruitXp);
      var fruitsThree = fruitsOne * 3;

      if (outSec) outSec.textContent = "$" + fmtNum(cashPerSec) + "/s";
      if (outMin) outMin.textContent = "$" + fmtNum(cashPerMin) + "/min";
      if (outTime) outTime.textContent = fmtDuration(secToGoal);
      if (outFuse) {
        var unit = fruitsOne === 1 ? "fruit" : "fruits";
        outFuse.textContent =
          fmtNum(fruitsOne) +
          " " +
          unit +
          "/pet (" +
          fmtNum(fruitsThree) +
          " for 3 pets; " +
          passiveXpMult +
          "x passive XP/s)";
      }
    }

    calcForm.addEventListener("input", computePlanner);
    calcForm.addEventListener("change", computePlanner);
    computePlanner();
  }
})();
