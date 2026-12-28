/* Decorate a Cake — Local Interactive Controls (Zero External Dependencies) */
(function () {
  "use strict";

  // 1. Mobile navigation drawer with keyboard & Escape support
  var menuBtn = document.querySelector("[data-dac-menu-btn]");
  var nav = document.querySelector("[data-dac-nav]");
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

  // 2. Strict copy-to-clipboard with sync try/catch, rejection fallback, and execCommand boolean check (08 F1)
  function fallbackCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.focus();
    ta.select();
    var ok = false;
    try {
      ok = document.execCommand("copy") === true;
    } catch (_err) {
      ok = false;
    }
    document.body.removeChild(ta);
    return ok;
  }

  function setBtnLabel(btn, label, revertLabel) {
    btn.textContent = label;
    window.clearTimeout(btn._dacTimer);
    btn._dacTimer = window.setTimeout(function () {
      btn.textContent = revertLabel;
    }, 2200);
  }

  function selectCodeChip(btn) {
    var row = btn.closest("tr, .dac-hero-code-bar");
    var chip = row ? row.querySelector(".dac-code-chip, strong") : null;
    if (!chip || !window.getSelection) return;
    try {
      var range = document.createRange();
      range.selectNodeContents(chip);
      var sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
    } catch (_err) {
      // Ignore selection failure
    }
  }

  document.addEventListener("click", function (ev) {
    var btn = ev.target.closest("[data-copy-code]");
    if (!btn) return;
    var code = btn.getAttribute("data-copy-code") || "";
    var orig = btn.getAttribute("data-copy-label") || "Copy";
    if (!code) return;

    function onFailure() {
      if (fallbackCopy(code)) {
        setBtnLabel(btn, "Copied!", orig);
      } else {
        selectCodeChip(btn);
        setBtnLabel(btn, "Copy manually", orig);
      }
    }

    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      try {
        var p = navigator.clipboard.writeText(code);
        if (p && typeof p.then === "function") {
          p.then(
            function () {
              setBtnLabel(btn, "Copied!", orig);
            },
            onFailure
          );
        } else {
          onFailure();
        }
      } catch (_syncErr) {
        onFailure();
      }
    } else {
      onFailure();
    }
  });

  // 3. F4 Decorating Tools Database Filter (safe query-param option scan, aria-live, anchor unlock)
  var toolTable = document.getElementById("tools-table");
  if (toolTable) {
    var tbody = toolTable.querySelector("tbody");
    var rows = tbody ? Array.prototype.slice.call(tbody.querySelectorAll("tr[data-slug]")) : [];
        var searchInput = document.getElementById("dac-tool-search");
    var catSelect = document.getElementById("dac-tool-cat");
    var unlockSelect = document.getElementById("dac-tool-unlock");
    var sortSelect = document.getElementById("dac-tool-sort");
    var resetBtn = document.getElementById("dac-tool-reset");
    var statusEl = document.getElementById("dac-tool-count");
    var emptyRow = document.getElementById("dac-tool-empty");
    var activeSlug = "";

    function pickOptionSafe(selectEl, targetVal) {
      if (!selectEl || !targetVal) return;
      var norm = String(targetVal).trim().toLowerCase();
      for (var i = 0; i < selectEl.options.length; i += 1) {
        if (selectEl.options[i].value.toLowerCase() === norm) {
          selectEl.selectedIndex = i;
          return;
        }
      }
    }

    // Safe URL param hydration (never interpolates user input into CSS selectors)
    try {
      var params = new URLSearchParams(window.location.search);
      if (params.get("cat")) pickOptionSafe(catSelect, params.get("cat"));
      if (params.get("unlock")) pickOptionSafe(unlockSelect, params.get("unlock"));
      if (params.get("sort")) pickOptionSafe(sortSelect, params.get("sort"));
      if (params.get("q") && searchInput) searchInput.value = params.get("q");
      if (params.get("tool")) activeSlug = String(params.get("tool")).trim().toLowerCase();
    } catch (_err) {
      // Ignore malformed query string
    }

    function sortToolRows() {
      if (!tbody || !sortSelect) return;
      var mode = sortSelect.value || "default";
      rows.sort(function (a, b) {
        if (mode === "name-asc") {
          return (a.getAttribute("data-name") || "").localeCompare(b.getAttribute("data-name") || "");
        }
        if (mode === "free-first") {
          var fa = a.getAttribute("data-unlock-group") === "Free" ? 0 : 1;
          var fb = b.getAttribute("data-unlock-group") === "Free" ? 0 : 1;
          if (fa !== fb) return fa - fb;
          return (a.getAttribute("data-name") || "").localeCompare(b.getAttribute("data-name") || "");
        }
        return Number(a.getAttribute("data-order") || 0) - Number(b.getAttribute("data-order") || 0);
      });
      rows.forEach(function (tr) {
        tbody.appendChild(tr);
      });
      if (emptyRow) tbody.appendChild(emptyRow);
    }

    function applyToolFilters() {
      sortToolRows();
      var q = searchInput ? searchInput.value.trim().toLowerCase() : "";
      var cat = catSelect ? catSelect.value : "all";
      var unl = unlockSelect ? unlockSelect.value : "all";
      var shown = 0;

      rows.forEach(function (tr) {
        var rSlug = (tr.getAttribute("data-slug") || "").toLowerCase();
        var rCat = tr.getAttribute("data-cat") || "";
        var rUnlock = tr.getAttribute("data-unlock-group") || "";
        var cells = tr.querySelectorAll("td");
        var hay = [];
        for (var c = 0; c < cells.length; c += 1) {
          hay.push((cells[c].textContent || "").trim().toLowerCase());
        }
        var textJoined = hay.join(" ");

        var ok = true;
        if (activeSlug && rSlug !== activeSlug) ok = false;
        if (ok && cat !== "all" && rCat !== cat) ok = false;
        if (ok && unl !== "all" && rUnlock !== unl) ok = false;
        if (ok && q && textJoined.indexOf(q) === -1) ok = false;

        tr.hidden = !ok;
        if (ok) shown += 1;
      });

      if (emptyRow) emptyRow.hidden = shown > 0;
      if (statusEl) {
        statusEl.textContent = "Showing " + shown + " of " + rows.length + " workbench entries";
      }
    }

    if (searchInput) {
      searchInput.addEventListener("input", function () {
        activeSlug = "";
        applyToolFilters();
      });
    }
    if (catSelect) catSelect.addEventListener("change", applyToolFilters);
    if (unlockSelect) unlockSelect.addEventListener("change", applyToolFilters);
    if (sortSelect) sortSelect.addEventListener("change", applyToolFilters);
    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        activeSlug = "";
        if (searchInput) searchInput.value = "";
        if (catSelect) catSelect.value = "all";
        if (unlockSelect) unlockSelect.value = "all";
        if (sortSelect) sortSelect.value = "default";
        applyToolFilters();
      });
    }

    // Unlock filtered row when jumping to a #tool-... hash
    function unlockHashTarget() {
      if (!window.location.hash) return;
      var id = window.location.hash.slice(1);
      var el = document.getElementById(id);
      if (el && el.tagName === "TR" && el.hidden) {
        activeSlug = "";
        if (searchInput) searchInput.value = "";
        if (catSelect) catSelect.value = "all";
        if (unlockSelect) unlockSelect.value = "all";
        applyToolFilters();
        el.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    }

    window.addEventListener("hashchange", unlockHashTarget);
    applyToolFilters();
    unlockHashTarget();
  }

  // 3b. F4 Game Passes Table Sort & Filter (/cash-rebirth-gamepasses/)
  var passTable = document.getElementById("passes-table-grid");
  if (passTable) {
    var ptbody = passTable.querySelector("tbody");
    var prows = ptbody ? Array.prototype.slice.call(ptbody.querySelectorAll("tr[data-slug]")) : [];
    var passSort = document.getElementById("dac-pass-sort");
    var passSearch = document.getElementById("dac-pass-search");
    var passStatus = document.getElementById("dac-pass-count");
    var passEmpty = document.getElementById("dac-pass-empty");

    function updatePassTable() {
      var mode = passSort ? passSort.value : "value";
      var q = passSearch ? passSearch.value.trim().toLowerCase() : "";
      prows.sort(function (a, b) {
        if (mode === "price-asc") {
          return Number(a.getAttribute("data-price") || 0) - Number(b.getAttribute("data-price") || 0);
        }
        if (mode === "price-desc") {
          return Number(b.getAttribute("data-price") || 0) - Number(a.getAttribute("data-price") || 0);
        }
        return Number(a.getAttribute("data-rank") || 0) - Number(b.getAttribute("data-rank") || 0);
      });
      var shown = 0;
      prows.forEach(function (tr) {
        ptbody.appendChild(tr);
        var cells = tr.querySelectorAll("td");
        var hay = [];
        for (var i = 0; i < cells.length; i += 1) hay.push((cells[i].textContent || "").trim().toLowerCase());
        var ok = !q || hay.join(" ").indexOf(q) !== -1;
        tr.hidden = !ok;
        if (ok) shown += 1;
      });
      if (passEmpty) {
        ptbody.appendChild(passEmpty);
        passEmpty.hidden = shown > 0;
      }
      if (passStatus) passStatus.textContent = "Showing " + shown + " of " + prows.length + " on-sale Game Passes";
    }

    if (passSort) passSort.addEventListener("change", updatePassTable);
    if (passSearch) passSearch.addEventListener("input", updatePassTable);
    updatePassTable();
  }

  // 4. Cash Multiplier & Game Pass ROI Calculator (/cash-rebirth-gamepasses/)
  var calcForm = document.getElementById("dac-cash-calc");
  if (calcForm) {
    var baseInput = document.getElementById("calc-base");
    var floorChk = document.getElementById("calc-floor");
    var vipChk = document.getElementById("calc-vip");
    var greedyChk = document.getElementById("calc-greedy");
    var rebirthMasterChk = document.getElementById("calc-rebirth-master");
    var goldenChk = document.getElementById("calc-golden");
    var goldifyChk = document.getElementById("calc-goldify");
    var rebirthMultInput = document.getElementById("calc-rebirth-mult");
    var outSingle = document.getElementById("out-single");
    var outFifth = document.getElementById("out-fifth");
    var outAvg = document.getElementById("out-avg");
    var outMult = document.getElementById("out-mult");
    var outRobux = document.getElementById("out-robux");

    function fmtCash(num) {
      if (!isFinite(num) || num > 1e15) return "Overflow (lower input)";
      if (num < 0) return "$0";
      if (num >= 1e9) return "$" + (num / 1e9).toFixed(2) + "B";
      if (num >= 1e6) return "$" + (num / 1e6).toFixed(2) + "M";
      if (num >= 1e4) return "$" + (num / 1e3).toFixed(1) + "K";
      return "$" + Math.round(num).toLocaleString("en-US");
    }

    function updateCalc() {
      var rawBase = String(baseInput.value || "").trim();
      var rawRb = String(rebirthMultInput.value || "").trim();
      var base = rawBase === "" ? 0 : Number(rawBase);
      var rb = rawRb === "" ? 1 : Number(rawRb);

      var passRobux = 0;
      if (vipChk.checked) passRobux += 200;
      if (greedyChk.checked) passRobux += 140;
      if (rebirthMasterChk.checked) passRobux += 40;
      if (goldenChk.checked) passRobux += 240;

      if (passRobux === 0 && !goldifyChk.checked) {
        outRobux.textContent = "0 Robux (Free-to-play)";
      } else if (goldifyChk.checked) {
        outRobux.textContent = passRobux + " R$ permanent passes + 29 R$ x2 Goldify (per-capture stand cost)";
      } else {
        outRobux.textContent = passRobux + " Robux selected (permanent passes)";
      }

      if (!isFinite(base) || !isFinite(rb) || base > 1e12 || rb > 1e6) {
        outSingle.textContent = "Overflow (lower input)";
        outFifth.textContent = "Overflow (lower input)";
        outAvg.textContent = "Overflow (lower input)";
        outMult.textContent = "Overflow";
        return;
      }
      if (base < 0) base = 0;
      if (rb < 1) rb = 1;

      var floorMult = floorChk.checked ? 10.0 : 1.0; // +900% Cake Value = 10x
      var vipMult = vipChk.checked ? 1.5 : 1.0; // +50%
      var greedyMult = greedyChk.checked ? 1.25 : 1.0; // +25%
      var rmMult = rebirthMasterChk.checked ? 1.5 : 1.0; // 1.5x
      var goldifyMult = goldifyChk.checked ? 2.0 : 1.0; // x2 Goldify (29 R$ observed in capture)

      var totalStandardMult = floorMult * vipMult * greedyMult * rmMult * goldifyMult * rb;
      var singleCake = base * totalStandardMult;
      var fifthCake = goldenChk.checked ? singleCake * 3.0 : singleCake;
      var avgCake = goldenChk.checked ? (singleCake * 4 + fifthCake) / 5 : singleCake;
      var effMult = goldenChk.checked ? totalStandardMult * 1.4 : totalStandardMult;

      outSingle.textContent = fmtCash(singleCake);
      outFifth.textContent = fmtCash(fifthCake);
      outAvg.textContent = fmtCash(avgCake);
      outMult.textContent = (!isFinite(effMult) || effMult > 1e12)
        ? "Overflow"
        : effMult.toFixed(2).replace(/\.00$/, "") + "x";
    }

    calcForm.addEventListener("input", updateCalc);
    calcForm.addEventListener("change", updateCalc);
    updateCalc();
  }
})();
