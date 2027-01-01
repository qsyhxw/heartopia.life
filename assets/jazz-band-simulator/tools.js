/* Jazz Band Simulator Zero-Storage Client Tools (Songs Filter + Robux/VIP Calculator)
   Strict zero localStorage / zero cookies; URL query parameters sync via history.replaceState. */
(function () {
  "use strict";

  function selectExactOption(selectEl, value) {
    if (!selectEl || !value) return false;
    for (var i = 0; i < selectEl.options.length; i++) {
      if (selectEl.options[i].value === value) {
        selectEl.selectedIndex = i;
        return true;
      }
    }
    return false;
  }

  function safeCopyText(text, btnEl, statusEl) {
    function showResult(ok) {
      if (statusEl) {
        statusEl.textContent = ok ? "Share link copied to clipboard." : "Copy manually: " + text;
      }
      if (btnEl) {
        var orig = btnEl.getAttribute("data-orig-label") || btnEl.textContent;
        btnEl.setAttribute("data-orig-label", orig);
        btnEl.textContent = ok ? "Link Copied" : "Copy Manually";
        window.setTimeout(function () {
          btnEl.textContent = orig;
        }, 2200);
      }
    }

    function fallbackCopy() {
      var prevFocus = document.activeElement;
      var ta = null;
      var copied = false;
      try {
        ta = document.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "");
        ta.style.position = "fixed";
        ta.style.left = "-9999px";
        document.body.appendChild(ta);
        ta.select();
        copied = !!(document.execCommand && document.execCommand("copy") === true);
      } catch (e) {
        copied = false;
      } finally {
        if (ta && ta.parentNode) {
          ta.parentNode.removeChild(ta);
        }
        if (prevFocus && typeof prevFocus.focus === "function") {
          try { prevFocus.focus(); } catch (e2) {}
        }
      }
      showResult(copied);
    }

    try {
      if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
        var p = navigator.clipboard.writeText(text);
        if (p && typeof p.then === "function") {
          p.then(function () { showResult(true); }, function () { fallbackCopy(); });
          return;
        }
      }
    } catch (e) {
      fallbackCopy();
      return;
    }
    fallbackCopy();
  }

  /* ===========================================================
     Tool 1: Song List Filter (/jazz-band-simulator/songs/)
     =========================================================== */
  function initSongFilter() {
    var form = document.getElementById("jbs-song-filter");
    var tbody = document.getElementById("jbs-song-tbody");
    if (!form || !tbody) return;

    var qInput = document.getElementById("jbs-q");
    var catSelect = document.getElementById("jbs-cat");
    var tierSelect = document.getElementById("jbs-tier");
    var sortSelect = document.getElementById("jbs-sort");
    var countEl = document.getElementById("jbs-count");
    var emptyRow = document.getElementById("jbs-empty-row");
    var resetBtn = document.getElementById("jbs-reset");
    var shareBtn = document.getElementById("jbs-share");
    var statusEl = document.getElementById("jbs-share-status");

    var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr[data-slug]"));
    var tierRank = { "Extreme": 4, "Hard": 3, "Medium": 2, "Easy": 1 };
    var exactSlug = "";

    function rowSearchText(tr) {
      var cells = tr.querySelectorAll("td");
      var parts = [];
      for (var i = 0; i < cells.length; i++) {
        parts.push((cells[i].textContent || "").trim());
      }
      return parts.join(" ").toLowerCase();
    }

    function applyFilter(syncUrl) {
      var q = (qInput ? qInput.value : "").trim().toLowerCase();
      var cat = catSelect ? catSelect.value : "all";
      var tier = tierSelect ? tierSelect.value : "all";
      var sortBy = sortSelect ? sortSelect.value : "difficulty-desc";

      rows.sort(function (a, b) {
        var ta = tierRank[a.getAttribute("data-tier")] || 0;
        var tb = tierRank[b.getAttribute("data-tier")] || 0;
        var na = (a.getAttribute("data-title") || "").toLowerCase();
        var nb = (b.getAttribute("data-title") || "").toLowerCase();
        if (sortBy === "difficulty-asc") return ta !== tb ? ta - tb : na.localeCompare(nb);
        if (sortBy === "name-asc") return na.localeCompare(nb);
        return ta !== tb ? tb - ta : na.localeCompare(nb);
      });

      var visible = 0;
      for (var i = 0; i < rows.length; i++) {
        var tr = rows[i];
        tbody.appendChild(tr);
        var okSlug = !exactSlug || tr.getAttribute("data-slug") === exactSlug;
        var okCat = cat === "all" || tr.getAttribute("data-cat") === cat;
        var okTier = tier === "all" || tr.getAttribute("data-tier") === tier;
        var okQ = !q || rowSearchText(tr).indexOf(q) !== -1;
        var show = okSlug && okCat && okTier && okQ;
        tr.hidden = !show;
        if (show) visible++;
      }

      if (emptyRow) {
        tbody.appendChild(emptyRow);
        emptyRow.hidden = visible > 0;
      }
      if (countEl) {
        countEl.textContent = "Showing " + visible + " of " + rows.length + " documented tracks";
      }

      if (syncUrl && window.history && window.history.replaceState) {
        var params = new URLSearchParams();
        if (cat && cat !== "all") params.set("cat", cat);
        if (tier && tier !== "all") params.set("diff", tier);
        if (q) params.set("q", q);
        if (sortBy && sortBy !== "difficulty-desc") params.set("sort", sortBy);
        if (exactSlug) params.set("song", exactSlug);
        var qs = params.toString();
        var nextUrl = window.location.pathname + (qs ? "?" + qs : "") + window.location.hash;
        window.history.replaceState(null, "", nextUrl);
      }
    }

    function unlockHashTarget() {
      var hash = window.location.hash || "";
      if (hash.indexOf("#song-") !== 0) return;
      var target = document.getElementById(hash.slice(1));
      if (!target) return;
      if (target.hidden) {
        exactSlug = "";
        if (qInput) qInput.value = "";
        if (catSelect) catSelect.selectedIndex = 0;
        if (tierSelect) tierSelect.selectedIndex = 0;
        applyFilter(false);
      }
      target.scrollIntoView({ behavior: "smooth", block: "center" });
    }

    // Initialize from URL query parameters safely
    var initParams = new URLSearchParams(window.location.search);
    var pCat = initParams.get("cat") || "";
    var pDiff = initParams.get("diff") || "";
    var pSort = initParams.get("sort") || "";
    var pQ = initParams.get("q") || "";
    var pSong = initParams.get("song") || "";

    if (pCat) selectExactOption(catSelect, pCat);
    if (pDiff) selectExactOption(tierSelect, pDiff);
    if (pSort) selectExactOption(sortSelect, pSort);
    if (pQ && qInput) qInput.value = pQ.slice(0, 60);
    if (pSong && /^[a-z0-9-]+$/.test(pSong)) {
      for (var k = 0; k < rows.length; k++) {
        if (rows[k].getAttribute("data-slug") === pSong) {
          exactSlug = pSong;
          break;
        }
      }
    }

    if (qInput) {
      qInput.addEventListener("input", function () {
        exactSlug = "";
        applyFilter(true);
      });
    }
    if (catSelect) catSelect.addEventListener("change", function () { applyFilter(true); });
    if (tierSelect) tierSelect.addEventListener("change", function () { applyFilter(true); });
    if (sortSelect) sortSelect.addEventListener("change", function () { applyFilter(true); });

    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        exactSlug = "";
        if (qInput) qInput.value = "";
        if (catSelect) catSelect.selectedIndex = 0;
        if (tierSelect) tierSelect.selectedIndex = 0;
        if (sortSelect) sortSelect.selectedIndex = 0;
        if (statusEl) statusEl.textContent = "";
        applyFilter(true);
      });
    }
    if (shareBtn) {
      shareBtn.addEventListener("click", function () {
        applyFilter(true);
        safeCopyText(window.location.href, shareBtn, statusEl);
      });
    }

    window.addEventListener("hashchange", unlockHashTarget);
    applyFilter(false);
    unlockHashTarget();
  }

  /* ===========================================================
     Tool 2: Robux & VIP Jazz Cash Planner (/solos-and-encore/)
     Strict integer arithmetic (zero float drift: +50% = * 3 / 2)
     =========================================================== */
  function initPassCalculator() {
    var box = document.getElementById("jbs-pass-calc");
    if (!box) return;

    var passImprov = document.getElementById("calc-improv");
    var passVip = document.getElementById("calc-vip");
    var passThrow = document.getElementById("calc-throw");
    var solosInput = document.getElementById("calc-solos");
    var encoresInput = document.getElementById("calc-encores");
    var songsInput = document.getElementById("calc-songs");
    var baseCashInput = document.getElementById("calc-base");

    var outRobux = document.getElementById("out-robux");
    var outRobuxSub = document.getElementById("out-robux-sub");
    var outCash = document.getElementById("out-cash");
    var outCashSub = document.getElementById("out-cash-sub");
    var outTomato = document.getElementById("out-tomato");
    var outTomatoSub = document.getElementById("out-tomato-sub");

    var resetBtn = document.getElementById("calc-reset");
    var shareBtn = document.getElementById("calc-share");
    var statusEl = document.getElementById("calc-status");

    function clampInt(el, minVal, maxVal, fallback) {
      var n = parseInt(el ? el.value : "", 10);
      if (isNaN(n)) n = fallback;
      if (n < minVal) n = minVal;
      if (n > maxVal) n = maxVal;
      if (el) el.value = String(n);
      return n;
    }

    function updateCalc(syncUrl) {
      var hasImprov = !!(passImprov && passImprov.checked);
      var hasVip = !!(passVip && passVip.checked);
      var hasThrow = !!(passThrow && passThrow.checked);

      var nSolos = clampInt(solosInput, 0, 50, 0);
      var nEncores = clampInt(encoresInput, 0, 50, 0);
      var nSongs = clampInt(songsInput, 1, 500, 20);
      var basePerSong = clampInt(baseCashInput, 5, 500, 20);

      // Official exact integer prices: Improv 89, VIP 99, Throwables 119, Guaranteed Solo 15, Featured Encore 36
      var passRobux = (hasImprov ? 89 : 0) + (hasVip ? 99 : 0) + (hasThrow ? 119 : 0);
      var prodRobux = nSolos * 15 + nEncores * 36;
      var totalRobux = passRobux + prodRobux;

      // Exact integer math for VIP (+50% = floor(base * 3 / 2), plus 1,750 upfront)
      var stdTotalCash = nSongs * basePerSong;
      var vipSongCash = Math.floor((stdTotalCash * 3) / 2);
      var vipBonusOnly = (vipSongCash - stdTotalCash) + 1750;
      var finalCash = hasVip ? (vipSongCash + 1750) : stdTotalCash;
      var tomatoCount = Math.floor(finalCash / 10);

      if (outRobux) outRobux.textContent = totalRobux.toLocaleString("en-US") + " R$";
      if (outRobuxSub) {
        outRobuxSub.textContent = "Passes: " + passRobux + " R$ · Single-song triggers: " + prodRobux + " R$";
      }
      if (outCash) outCash.textContent = finalCash.toLocaleString("en-US") + " Cash";
      if (outCashSub) {
        outCashSub.textContent = hasVip
          ? "Includes 1,750 VIP grant + " + (vipSongCash - stdTotalCash).toLocaleString("en-US") + " (+50% bonus)"
          : "Add VIP (99 R$) for +" + vipBonusOnly.toLocaleString("en-US") + " extra Cash across " + nSongs + " songs";
      }
      if (outTomato) outTomato.textContent = tomatoCount.toLocaleString("en-US") + " throws";
      if (outTomatoSub) {
        outTomatoSub.textContent = "Tomatoes & Winter Snowballs cost 10 Jazz Cash each (Roses are free)";
      }

      if (syncUrl && window.history && window.history.replaceState) {
        var params = new URLSearchParams();
        var plist = [];
        if (hasImprov) plist.push("improv");
        if (hasVip) plist.push("vip");
        if (hasThrow) plist.push("throw");
        var passesVal = plist.length ? plist.join(",") : "none";
        if (passesVal !== "improv,vip") params.set("passes", passesVal);
        if (nSolos > 0) params.set("solos", String(nSolos));
        if (nEncores > 0) params.set("encores", String(nEncores));
        if (nSongs !== 20) params.set("songs", String(nSongs));
        if (basePerSong !== 20) params.set("base", String(basePerSong));
        var qs = params.toString();
        var nextUrl = window.location.pathname + (qs ? "?" + qs : "") + window.location.hash;
        window.history.replaceState(null, "", nextUrl);
      }
    }

    // Load URL params safely (supports explicit passes=none for zero-pass budgets)
    var p = new URLSearchParams(window.location.search);
    if (p.has("passes")) {
      var rawPasses = (p.get("passes") || "").trim().toLowerCase();
      var passesParam = (rawPasses === "" || rawPasses === "none") ? [] : rawPasses.split(",");
      if (passImprov) passImprov.checked = passesParam.indexOf("improv") !== -1;
      if (passVip) passVip.checked = passesParam.indexOf("vip") !== -1;
      if (passThrow) passThrow.checked = passesParam.indexOf("throw") !== -1;
    }
    if (p.has("solos") && solosInput) solosInput.value = p.get("solos");
    if (p.has("encores") && encoresInput) encoresInput.value = p.get("encores");
    if (p.has("songs") && songsInput) songsInput.value = p.get("songs");
    if (p.has("base") && baseCashInput) baseCashInput.value = p.get("base");

    [passImprov, passVip, passThrow, solosInput, encoresInput, songsInput, baseCashInput].forEach(function (el) {
      if (el) el.addEventListener("input", function () { updateCalc(true); });
      if (el) el.addEventListener("change", function () { updateCalc(true); });
    });

    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        if (passImprov) passImprov.checked = true;
        if (passVip) passVip.checked = true;
        if (passThrow) passThrow.checked = false;
        if (solosInput) solosInput.value = "0";
        if (encoresInput) encoresInput.value = "0";
        if (songsInput) songsInput.value = "20";
        if (baseCashInput) baseCashInput.value = "20";
        if (statusEl) statusEl.textContent = "";
        updateCalc(true);
      });
    }
    if (shareBtn) {
      shareBtn.addEventListener("click", function () {
        updateCalc(true);
        safeCopyText(window.location.href, shareBtn, statusEl);
      });
    }

    updateCalc(false);
  }

  document.addEventListener("DOMContentLoaded", function () {
    initSongFilter();
    initPassCalculator();
  });
})();
