/* Barber Empire Hub interactive tools — zero storage, zero external requests */
(function () {
  "use strict";

  function selectOptionExact(selectEl, value) {
    if (!selectEl || !value) return false;
    var opts = selectEl.options;
    for (var i = 0; i < opts.length; i++) {
      if (opts[i].value === value) {
        selectEl.selectedIndex = i;
        return true;
      }
    }
    return false;
  }

  function copyTextSafe(text, btn, statusEl) {
    function finish(ok) {
      if (statusEl) {
        statusEl.textContent = ok ? "Copied to clipboard." : "Copy manually: " + text;
      }
      if (btn) {
        var orig = btn.getAttribute("data-orig-label") || btn.textContent;
        btn.setAttribute("data-orig-label", orig);
        btn.textContent = ok ? "Copied!" : "Copy manually";
        window.setTimeout(function () {
          btn.textContent = orig;
        }, 2000);
      }
    }

    function fallbackCopy() {
      try {
        var ta = document.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "readonly");
        ta.style.position = "fixed";
        ta.style.left = "-9999px";
        document.body.appendChild(ta);
        ta.select();
        ta.setSelectionRange(0, text.length);
        var ok = document.execCommand && document.execCommand("copy") === true;
        document.body.removeChild(ta);
        finish(Boolean(ok));
      } catch (_e) {
        finish(false);
      }
    }

    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      try {
        var p = navigator.clipboard.writeText(text);
        if (p && typeof p.then === "function") {
          p.then(
            function () { finish(true); },
            function () { fallbackCopy(); }
          );
          return;
        }
      } catch (_err) {
        fallbackCopy();
        return;
      }
    }
    fallbackCopy();
  }

  /* 1. Mobile navigation toggle */
  var menuBtn = document.getElementById("be-menu-btn");
  var navEl = document.getElementById("be-primary-nav");
  if (menuBtn && navEl) {
    menuBtn.addEventListener("click", function () {
      var expanded = menuBtn.getAttribute("aria-expanded") === "true";
      menuBtn.setAttribute("aria-expanded", String(!expanded));
      navEl.classList.toggle("is-open", !expanded);
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && navEl.classList.contains("is-open")) {
        navEl.classList.remove("is-open");
        menuBtn.setAttribute("aria-expanded", "false");
        menuBtn.focus();
      }
    });
  }

  /* 2. Generic copy buttons */
  var copyBtns = document.querySelectorAll("[data-copy-text]");
  for (var c = 0; c < copyBtns.length; c++) {
    (function (btn) {
      btn.addEventListener("click", function () {
        var txt = btn.getAttribute("data-copy-text") || "";
        var sid = btn.getAttribute("data-status-id") || "";
        var st = sid ? document.getElementById(sid) : null;
        copyTextSafe(txt, btn, st);
      });
    })(copyBtns[c]);
  }

  /* 3. Searchable / filterable / sortable database tables + anchor unlock */
  var filterRoots = document.querySelectorAll("[data-be-table-root]");
  var tableControllers = [];

  for (var r = 0; r < filterRoots.length; r++) {
    (function (root) {
      var tableId = root.getAttribute("data-be-table-root");
      var table = document.getElementById(tableId);
      if (!table || !table.tBodies || !table.tBodies[0]) return;
      var tbody = table.tBodies[0];
      var rows = Array.prototype.slice.call(tbody.querySelectorAll('tr[data-row="1"]'));
      var emptyRow = tbody.querySelector('tr[data-empty-row="1"]');
      var searchInput = root.querySelector("[data-filter-search]");
      var selects = Array.prototype.slice.call(root.querySelectorAll("select[data-filter-attr]"));
      var sortSelect = root.querySelector("select[data-filter-sort]");
      var countEl = root.querySelector("[data-filter-count]");
      var resetBtn = root.querySelector("[data-filter-reset]");
      var shareBtn = root.querySelector("[data-filter-share]");
      var shareStatus = root.querySelector("[data-filter-share-status]");
      var activeSlug = "";

      function rowSearchText(tr) {
        var parts = [];
        for (var i = 0; i < tr.cells.length; i++) {
          parts.push((tr.cells[i].textContent || "").trim());
        }
        var extra = tr.getAttribute("data-search") || "";
        if (extra) parts.push(extra);
        return parts.join(" ").toLowerCase();
      }

      function sortRows() {
        if (!sortSelect) return;
        var mode = sortSelect.value || "";
        var sorted = rows.slice();
        sorted.sort(function (a, b) {
          if (mode === "mult-desc") {
            return (Number(b.getAttribute("data-mult")) || 0) - (Number(a.getAttribute("data-mult")) || 0) ||
              (Number(a.getAttribute("data-level")) || 0) - (Number(b.getAttribute("data-level")) || 0);
          }
          if (mode === "level-asc") {
            return (Number(a.getAttribute("data-level")) || 0) - (Number(b.getAttribute("data-level")) || 0) ||
              (Number(b.getAttribute("data-mult")) || 0) - (Number(a.getAttribute("data-mult")) || 0);
          }
          if (mode === "cash-desc") {
            return (Number(b.getAttribute("data-cash")) || 0) - (Number(a.getAttribute("data-cash")) || 0);
          }
          if (mode === "views-desc") {
            return (Number(b.getAttribute("data-views")) || 0) - (Number(a.getAttribute("data-views")) || 0);
          }
          if (mode === "price-asc") {
            return (Number(a.getAttribute("data-price")) || 0) - (Number(b.getAttribute("data-price")) || 0);
          }
          if (mode === "price-desc") {
            return (Number(b.getAttribute("data-price")) || 0) - (Number(a.getAttribute("data-price")) || 0);
          }
          if (mode === "name-asc") {
            return (a.getAttribute("data-name") || "").localeCompare(b.getAttribute("data-name") || "");
          }
          return (Number(a.getAttribute("data-order")) || 0) - (Number(b.getAttribute("data-order")) || 0);
        });
        for (var i = 0; i < sorted.length; i++) {
          tbody.appendChild(sorted[i]);
        }
        if (emptyRow) tbody.appendChild(emptyRow);
      }

      function applyFilter(syncUrl) {
        sortRows();
        var q = searchInput ? (searchInput.value || "").trim().toLowerCase() : "";
        var shown = 0;
        for (var i = 0; i < rows.length; i++) {
          var tr = rows[i];
          var ok = true;
          if (activeSlug) {
            ok = (tr.getAttribute("data-slug") || "") === activeSlug;
          }
          if (ok && q) {
            ok = rowSearchText(tr).indexOf(q) !== -1;
          }
          if (ok) {
            for (var s = 0; s < selects.length; s++) {
              var sel = selects[s];
              var val = sel.value;
              if (!val || val === "all") continue;
              var attr = sel.getAttribute("data-filter-attr");
              var rval = (tr.getAttribute("data-" + attr) || "").toLowerCase();
              if (rval.split(",").indexOf(val.toLowerCase()) === -1 && rval !== val.toLowerCase()) {
                ok = false;
                break;
              }
            }
          }
          tr.hidden = !ok;
          if (ok) shown++;
        }
        if (emptyRow) emptyRow.hidden = shown > 0;
        if (countEl) {
          countEl.textContent = "Showing " + shown + " of " + rows.length + " entries";
        }
        if (syncUrl && window.history && typeof window.history.replaceState === "function") {
          var params = new URLSearchParams(window.location.search);
          if (searchInput) {
            var sv = (searchInput.value || "").trim();
            if (sv) params.set("q", sv);
            else params.delete("q");
          }
          for (var k = 0; k < selects.length; k++) {
            var pKey = selects[k].getAttribute("data-param") || selects[k].getAttribute("data-filter-attr");
            if (selects[k].value && selects[k].value !== "all") params.set(pKey, selects[k].value);
            else params.delete(pKey);
          }
          if (sortSelect && sortSelect.value) params.set("sort", sortSelect.value);
          else if (sortSelect) params.delete("sort");
          if (activeSlug) params.set("item", activeSlug);
          else params.delete("item");
          var qs = params.toString();
          var nextUrl = window.location.pathname + (qs ? "?" + qs : "") + window.location.hash;
          window.history.replaceState(null, "", nextUrl);
        }
      }

      function resetAll(syncUrl) {
        activeSlug = "";
        if (searchInput) searchInput.value = "";
        for (var s = 0; s < selects.length; s++) {
          selects[s].selectedIndex = 0;
        }
        if (sortSelect) sortSelect.selectedIndex = 0;
        applyFilter(syncUrl);
      }

      // Initialize from URL query parameters safely (no CSS selector interpolation)
      var initParams = new URLSearchParams(window.location.search);
      if (searchInput && initParams.get("q")) {
        searchInput.value = initParams.get("q").slice(0, 80);
      }
      for (var s = 0; s < selects.length; s++) {
        var pk = selects[s].getAttribute("data-param") || selects[s].getAttribute("data-filter-attr");
        var pv = initParams.get(pk);
        if (pv) selectOptionExact(selects[s], pv);
      }
      if (sortSelect && initParams.get("sort")) {
        selectOptionExact(sortSelect, initParams.get("sort"));
      }
      var itemParam = initParams.get("item");
      if (itemParam) {
        for (var ri = 0; ri < rows.length; ri++) {
          if ((rows[ri].getAttribute("data-slug") || "") === itemParam) {
            activeSlug = itemParam;
            break;
          }
        }
      }

      if (searchInput) {
        searchInput.addEventListener("input", function () {
          activeSlug = "";
          applyFilter(true);
        });
      }
      for (var s2 = 0; s2 < selects.length; s2++) {
        selects[s2].addEventListener("change", function () {
          applyFilter(true);
        });
      }
      if (sortSelect) {
        sortSelect.addEventListener("change", function () {
          applyFilter(true);
        });
      }
      if (resetBtn) {
        resetBtn.addEventListener("click", function () {
          resetAll(true);
        });
      }
      if (shareBtn) {
        shareBtn.addEventListener("click", function () {
          applyFilter(true);
          copyTextSafe(window.location.href, shareBtn, shareStatus);
        });
      }

      applyFilter(false);
      tableControllers.push({ table: table, rows: rows, resetAll: resetAll });
    })(filterRoots[r]);
  }

  function unlockTargetHash(hashStr) {
    if (!hashStr || hashStr.length < 2) return;
    var targetId = hashStr.slice(1);
    var target = document.getElementById(targetId);
    if (!target) return;
    for (var i = 0; i < tableControllers.length; i++) {
      var ctrl = tableControllers[i];
      if (ctrl.table.contains(target) && target.hidden) {
        ctrl.resetAll(true);
      }
    }
    var prev = document.querySelectorAll(".be-row-highlight");
    for (var j = 0; j < prev.length; j++) prev[j].classList.remove("be-row-highlight");
    if (target.tagName === "TR") {
      target.classList.add("be-row-highlight");
    }
    if (typeof target.scrollIntoView === "function") {
      target.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }

  window.addEventListener("hashchange", function () {
    unlockTargetHash(window.location.hash);
  });
  var hashLinks = document.querySelectorAll('a[href^="#"]');
  for (var h = 0; h < hashLinks.length; h++) {
    hashLinks[h].addEventListener("click", function () {
      var href = this.getAttribute("href");
      window.setTimeout(function () { unlockTargetHash(href); }, 20);
    });
  }
  if (window.location.hash) {
    unlockTargetHash(window.location.hash);
  }

  /* 4. Barber Empire Profit & Hair Product Pairing Calculator (Exact integer math, zero storage) */
  var calcRoot = document.getElementById("be-profit-calc");
  if (calcRoot) {
    // Multipliers scaled x100 for exact rational arithmetic (03 §8 v3.56)
    var TOOL_MULTS = {
      clippers: { rusty: 100, rookie: 130, pro: 175, elite: 240, master: 330 },
      trimmer: { rusty: 100, rookie: 108, pro: 116, elite: 125, master: 135 },
      razor: { rusty: 100, rookie: 108, pro: 116, elite: 125, master: 135 },
      scissors: { rusty: 100, rookie: 108, pro: 116, elite: 125, master: 135 },
      sponge: { rusty: 100, rookie: 105, pro: 110, elite: 115, master: 120 }
    };

    var PRODUCTS = {
      "none": { name: "No Product", cashPct: 0, viewsPct: 0, cuts: [] },
      "gold-serum": { name: "Gold Serum", cashPct: 80, viewsPct: 120, cuts: ["all"] },
      "pomade": { name: "Pomade", cashPct: 35, viewsPct: 40, cuts: ["crew-cut", "low-fade", "side-part", "skin-fade", "slick-back", "taper"] },
      "aftershave": { name: "Aftershave", cashPct: 25, viewsPct: 35, cuts: ["clean-head-shave", "clean-shave"] },
      "beard-oil": { name: "Beard Oil", cashPct: 25, viewsPct: 25, cuts: ["beard-trim", "short-beard", "stubble"] },
      "hold-spray": { name: "Hold Spray", cashPct: 10, viewsPct: 50, cuts: ["high-top-fade", "low-fade", "twists", "mohawk", "sponge-twists", "taper"] },
      "hot-towel": { name: "Hot Towel", cashPct: 20, viewsPct: 20, cuts: ["clean-head-shave", "clean-shave", "stubble"] },
      "hair-wax": { name: "Hair Wax", cashPct: 15, viewsPct: 20, cuts: ["buzz-cut", "crew-cut", "number-2-buzz", "scissor-trim", "shape-up", "short-back-sides"] }
    };

    var CUT_BEST = {
      "low-fade": { label: "Low Fade", bestBudget: "Pomade (+35% Cash / +40% Views)", altViews: "Hold Spray (+10% Cash / +50% Views)" },
      "taper": { label: "Taper", bestBudget: "Pomade (+35% Cash / +40% Views)", altViews: "Hold Spray (+10% Cash / +50% Views)" },
      "crew-cut": { label: "Crew Cut", bestBudget: "Pomade (+35% Cash / +40% Views)", altViews: "Hair Wax (+15% Cash / +20% Views)" },
      "side-part": { label: "Side Part", bestBudget: "Pomade (+35% Cash / +40% Views)", altViews: "Gold Serum (+80% Cash / +120% Views)" },
      "skin-fade": { label: "Skin Fade", bestBudget: "Pomade (+35% Cash / +40% Views)", altViews: "Gold Serum (+80% Cash / +120% Views)" },
      "slick-back": { label: "Slick Back", bestBudget: "Pomade (+35% Cash / +40% Views)", altViews: "Gold Serum (+80% Cash / +120% Views)" },
      "clean-shave": { label: "Clean Shave", bestBudget: "Aftershave (+25% Cash / +35% Views)", altViews: "Hot Towel (+20% Cash / +20% Views)" },
      "clean-head-shave": { label: "Clean Head Shave", bestBudget: "Aftershave (+25% Cash / +35% Views)", altViews: "Hot Towel (+20% Cash / +20% Views)" },
      "beard-trim": { label: "Beard Trim", bestBudget: "Beard Oil (+25% Cash / +25% Views)", altViews: "Gold Serum (+80% Cash / +120% Views)" },
      "short-beard": { label: "Short Beard", bestBudget: "Beard Oil (+25% Cash / +25% Views)", altViews: "Gold Serum (+80% Cash / +120% Views)" },
      "stubble": { label: "Stubble", bestBudget: "Beard Oil (+25% Cash / +25% Views)", altViews: "Hot Towel (+20% Cash / +20% Views)" },
      "high-top-fade": { label: "High Top Fade", bestBudget: "Hold Spray (+10% Cash / +50% Views)", altViews: "Gold Serum (+80% Cash / +120% Views)" },
      "mohawk": { label: "Mohawk", bestBudget: "Hold Spray (+10% Cash / +50% Views)", altViews: "Gold Serum (+80% Cash / +120% Views)" },
      "twists": { label: "Twists", bestBudget: "Hold Spray (+10% Cash / +50% Views)", altViews: "Gold Serum (+80% Cash / +120% Views)" },
      "sponge-twists": { label: "Sponge Twists", bestBudget: "Hold Spray (+10% Cash / +50% Views)", altViews: "Gold Serum (+80% Cash / +120% Views)" },
      "buzz-cut": { label: "Buzz Cut", bestBudget: "Hair Wax (+15% Cash / +20% Views)", altViews: "Gold Serum (+80% Cash / +120% Views)" },
      "number-2-buzz": { label: "Number 2 Buzz", bestBudget: "Hair Wax (+15% Cash / +20% Views)", altViews: "Gold Serum (+80% Cash / +120% Views)" },
      "scissor-trim": { label: "Scissor Trim", bestBudget: "Hair Wax (+15% Cash / +20% Views)", altViews: "Gold Serum (+80% Cash / +120% Views)" },
      "shape-up": { label: "Shape Up", bestBudget: "Hair Wax (+15% Cash / +20% Views)", altViews: "Gold Serum (+80% Cash / +120% Views)" },
      "short-back-sides": { label: "Short Back & Sides", bestBudget: "Hair Wax (+15% Cash / +20% Views)", altViews: "Gold Serum (+80% Cash / +120% Views)" }
    };

    var PRESETS = {
      "starter-f2p": { base: 100, cut: "low-fade", clipper: "rookie", trimmer: "rookie", razor: "rusty", scissors: "rusty", sponge: "rusty", product: "hair-wax", group: true, fullDecor: false, pass2x: false, passGold: false, passPro: false, passVip: false, pass2xFol: false },
      "mid-shop-lv5": { base: 250, cut: "low-fade", clipper: "master", trimmer: "pro", razor: "pro", scissors: "pro", sponge: "pro", product: "pomade", group: true, fullDecor: false, pass2x: false, passGold: false, passPro: false, passVip: false, pass2xFol: false },
      "max-master-gold": { base: 500, cut: "skin-fade", clipper: "master", trimmer: "master", razor: "master", scissors: "master", sponge: "master", product: "gold-serum", group: true, fullDecor: true, pass2x: false, passGold: false, passPro: false, passVip: false, pass2xFol: false },
      "vip-viral-combo": { base: 500, cut: "skin-fade", clipper: "master", trimmer: "master", razor: "master", scissors: "master", sponge: "master", product: "gold-serum", group: true, fullDecor: true, pass2x: true, passGold: true, passPro: true, passVip: true, pass2xFol: true }
    };

    var elBase = document.getElementById("calc-base");
    var elCut = document.getElementById("calc-cut");
    var elClipper = document.getElementById("calc-clipper");
    var elTrimmer = document.getElementById("calc-trimmer");
    var elRazor = document.getElementById("calc-razor");
    var elScissors = document.getElementById("calc-scissors");
    var elSponge = document.getElementById("calc-sponge");
    var elProduct = document.getElementById("calc-product");
    var elGroup = document.getElementById("calc-group");
    var elFullDecor = document.getElementById("calc-full-decor");
    var el2xCash = document.getElementById("calc-2x-cash");
    var elGoldTools = document.getElementById("calc-golden-tools");
    var elProProd = document.getElementById("calc-pro-products");
    var elVip = document.getElementById("calc-vip");
    var el2xFol = document.getElementById("calc-2x-followers");

    var outCashMult = document.getElementById("out-cash-mult");
    var outPayout = document.getElementById("out-payout");
    var outViewsMult = document.getElementById("out-views-mult");
    var outTenCuts = document.getElementById("out-ten-cuts");
    var outMatch = document.getElementById("out-product-match");
    var outAdvice = document.getElementById("out-upgrade-advice");
    var shareBtnCalc = document.getElementById("calc-share-btn");
    var shareStatusCalc = document.getElementById("calc-share-status");
    var presetBtns = document.querySelectorAll("[data-calc-preset]");

    function formatDecimal2(scaled100) {
      var whole = Math.floor(scaled100 / 100);
      var frac = scaled100 % 100;
      return whole + "." + (frac < 10 ? "0" + frac : String(frac));
    }

    function formatMoney(n) {
      return "$" + Math.floor(n).toLocaleString("en-US");
    }

    function compute(syncUrl) {
      var rawBase = parseInt(elBase.value, 10);
      if (isNaN(rawBase) || rawBase < 1) rawBase = 100;
      if (rawBase > 10000000) rawBase = 10000000;

      var cutKey = elCut.value;
      var prodKey = elProduct.value;
      var prod = PRODUCTS[prodKey] || PRODUCTS.none;

      // Exact integer rational multiplication (denominator grows by 100 per factor)
      var num = BigInt(1);
      var den = BigInt(1);
      function mulPct100(val) {
        num *= BigInt(val);
        den *= BigInt(100);
      }

      var cMult = TOOL_MULTS.clippers[elClipper.value] || 100;
      var tMult = TOOL_MULTS.trimmer[elTrimmer.value] || 100;
      var rMult = TOOL_MULTS.razor[elRazor.value] || 100;
      var scMult = TOOL_MULTS.scissors[elScissors.value] || 100;
      var spMult = TOOL_MULTS.sponge[elSponge.value] || 100;

      // Tool product: stacked reference multiplier across equipped upgrades
      mulPct100(cMult);
      mulPct100(tMult);
      mulPct100(rMult);
      mulPct100(scMult);
      mulPct100(spMult);

      // Check product compatibility with chosen haircut (use tenths of a percent to preserve .5% exact math)
      var isPerfect = prod.cuts.indexOf("all") !== -1 || prod.cuts.indexOf(cutKey) !== -1;
      var effCashTenths = prod.cashPct * 10;
      var effViewsTenths = prod.viewsPct * 10;
      if (elProProd.checked) {
        // Pro Products: +50% -> exact integer x3/2 in tenths (e.g. 25% -> 250 -> 375 tenths = 37.5%)
        effCashTenths = (effCashTenths * 3) / 2;
        effViewsTenths = (effViewsTenths * 3) / 2;
      }
      if (prodKey !== "none" && isPerfect) {
        num *= BigInt(1000 + effCashTenths);
        den *= BigInt(1000);
      }

      if (elGroup.checked) mulPct100(110);
      if (elFullDecor.checked) mulPct100(300);
      if (el2xCash.checked) mulPct100(200);
      if (elGoldTools.checked) mulPct100(110);
      if (elVip.checked) mulPct100(125);

      var totalCashScaled100 = Number((num * BigInt(100)) / den);
      var singlePayout = Number((BigInt(rawBase) * num) / den);
      var tenPayout = Number((BigInt(rawBase) * BigInt(10) * num) / den);

      // Video views multiplier (scaled x100 using exact tenths arithmetic)
      var vNum = BigInt(prodKey !== "none" && isPerfect ? 1000 + effViewsTenths : 1000);
      var vDen = BigInt(1000);
      if (el2xFol.checked) {
        vNum *= BigInt(200);
        vDen *= BigInt(100);
      }
      var totalViewsScaled100 = Number((vNum * BigInt(100)) / vDen);

      outCashMult.textContent = formatDecimal2(totalCashScaled100) + "x";
      outPayout.textContent = formatMoney(singlePayout);
      outViewsMult.textContent = formatDecimal2(totalViewsScaled100) + "x";
      outTenCuts.textContent = formatMoney(tenPayout);

      function fmtTenthsPct(t) {
        return (t % 10 === 0) ? String(t / 10) : (Math.floor(t / 10) + "." + (t % 10));
      }

      var cutInfo = CUT_BEST[cutKey];
      if (prodKey === "none") {
        outMatch.textContent = "No finishing product selected. For " + cutInfo.label + ", use " + cutInfo.bestBudget + " or Gold Serum (+80% Cash / +120% Views).";
      } else if (isPerfect) {
        outMatch.textContent = "Perfect match on " + cutInfo.label + ": " + prod.name + " applies +" + fmtTenthsPct(effCashTenths) + "% Cash and +" + fmtTenthsPct(effViewsTenths) + "% ClipTok Views" + (elProProd.checked ? " (boosted +50% by Pro Products)." : ".");
      } else {
        outMatch.textContent = "Mismatch warning: " + prod.name + " is not listed as Perfect On for " + cutInfo.label + ", so its bonus is excluded above. Switch to " + cutInfo.bestBudget + " or Gold Serum.";
      }

      if (elClipper.value !== "master") {
        outAdvice.textContent = "Priority upgrade: Push to Shop Level 5 and buy Master Clippers (3.3x cash multiplier) before maxing Trimmer, Razor, Scissors, or Sponge.";
      } else if (prodKey !== "gold-serum") {
        outAdvice.textContent = "Next biggest spike: Equip Gold Serum (+80% Cash and +120% Views on every haircut) and join the had to get bro right group for a free +10% cash stack.";
      } else if (!elFullDecor.checked) {
        outAdvice.textContent = "Free scaling step: Buy remaining shop decorations (+12% each, 3x full-set bonus) and hire extra barbers for 8-hour offline earnings.";
      } else {
        outAdvice.textContent = "Endgame setup active: Your core multipliers are maxed. Focus on VIP / glowing-aura customers, 5-star ClipTok clips, and staff retraining.";
      }

      if (syncUrl && window.history && typeof window.history.replaceState === "function") {
        var p = new URLSearchParams();
        p.set("base", String(rawBase));
        p.set("cut", cutKey);
        p.set("clipper", elClipper.value);
        p.set("trimmer", elTrimmer.value);
        p.set("razor", elRazor.value);
        p.set("scissors", elScissors.value);
        p.set("sponge", elSponge.value);
        p.set("product", prodKey);
        p.set("group", elGroup.checked ? "1" : "0");
        p.set("decor", elFullDecor.checked ? "1" : "0");
        p.set("p2x", el2xCash.checked ? "1" : "0");
        p.set("pgold", elGoldTools.checked ? "1" : "0");
        p.set("ppro", elProProd.checked ? "1" : "0");
        p.set("pvip", elVip.checked ? "1" : "0");
        p.set("pfol", el2xFol.checked ? "1" : "0");
        window.history.replaceState(null, "", window.location.pathname + "?" + p.toString());
      }
    }

    function hasOwnPreset(name) {
      return Boolean(name) && Object.prototype.hasOwnProperty.call(PRESETS, name);
    }

    function applyPreset(name, syncUrl) {
      if (!hasOwnPreset(name)) return;
      var pr = PRESETS[name];
      elBase.value = String(pr.base);
      selectOptionExact(elCut, pr.cut);
      selectOptionExact(elClipper, pr.clipper);
      selectOptionExact(elTrimmer, pr.trimmer);
      selectOptionExact(elRazor, pr.razor);
      selectOptionExact(elScissors, pr.scissors);
      selectOptionExact(elSponge, pr.sponge);
      selectOptionExact(elProduct, pr.product);
      elGroup.checked = pr.group;
      elFullDecor.checked = pr.fullDecor;
      el2xCash.checked = pr.pass2x;
      elGoldTools.checked = pr.passGold;
      elProProd.checked = pr.passPro;
      elVip.checked = pr.passVip;
      el2xFol.checked = pr.pass2xFol;
      for (var i = 0; i < presetBtns.length; i++) {
        presetBtns[i].setAttribute("aria-pressed", String(presetBtns[i].getAttribute("data-calc-preset") === name));
      }
      compute(syncUrl);
    }

    // Load URL preset or individual parameters safely (own-property check blocks prototype keys)
    var cp = new URLSearchParams(window.location.search);
    if (hasOwnPreset(cp.get("preset"))) {
      applyPreset(cp.get("preset"), false);
    } else {
      if (cp.get("base")) elBase.value = String(Math.max(1, Math.min(10000000, parseInt(cp.get("base"), 10) || 100)));
      if (cp.get("cut")) selectOptionExact(elCut, cp.get("cut"));
      if (cp.get("clipper")) selectOptionExact(elClipper, cp.get("clipper"));
      if (cp.get("trimmer")) selectOptionExact(elTrimmer, cp.get("trimmer"));
      if (cp.get("razor")) selectOptionExact(elRazor, cp.get("razor"));
      if (cp.get("scissors")) selectOptionExact(elScissors, cp.get("scissors"));
      if (cp.get("sponge")) selectOptionExact(elSponge, cp.get("sponge"));
      if (cp.get("product")) selectOptionExact(elProduct, cp.get("product"));
      if (cp.has("group")) elGroup.checked = cp.get("group") === "1";
      if (cp.has("decor")) elFullDecor.checked = cp.get("decor") === "1";
      if (cp.has("p2x")) el2xCash.checked = cp.get("p2x") === "1";
      if (cp.has("pgold")) elGoldTools.checked = cp.get("pgold") === "1";
      if (cp.has("ppro")) elProProd.checked = cp.get("ppro") === "1";
      if (cp.has("pvip")) elVip.checked = cp.get("pvip") === "1";
      if (cp.has("pfol")) el2xFol.checked = cp.get("pfol") === "1";
      compute(false);
    }

    var inputs = calcRoot.querySelectorAll("input, select");
    for (var ii = 0; ii < inputs.length; ii++) {
      inputs[ii].addEventListener("input", function () { compute(true); });
      inputs[ii].addEventListener("change", function () { compute(true); });
    }
    for (var pb = 0; pb < presetBtns.length; pb++) {
      (function (b) {
        b.addEventListener("click", function () {
          applyPreset(b.getAttribute("data-calc-preset"), true);
        });
      })(presetBtns[pb]);
    }
    if (shareBtnCalc) {
      shareBtnCalc.addEventListener("click", function () {
        compute(true);
        copyTextSafe(window.location.href, shareBtnCalc, shareStatusCalc);
      });
    }
  }

  /* 5. Robux Game Pass Bundle Planner (on hair-dye-and-game-passes) */
  var gpRoot = document.getElementById("be-pass-planner");
  if (gpRoot) {
    var boxes = Array.prototype.slice.call(gpRoot.querySelectorAll('input[type="checkbox"][data-pass-price]'));
    var outTotal = document.getElementById("gp-selected-total");
    var outVerdict = document.getElementById("gp-bundle-verdict");
    var outCount = document.getElementById("gp-selected-count");
    var gpReset = document.getElementById("gp-reset-btn");
    var gpShare = document.getElementById("gp-share-btn");
    var gpStatus = document.getElementById("gp-share-status");

    function updateGp(syncUrl) {
      var nonBarberSum = 0;
      var barberSum = 0;
      var cnt = 0;
      var picked = [];
      for (var i = 0; i < boxes.length; i++) {
        if (boxes[i].checked) {
          var pr = parseInt(boxes[i].getAttribute("data-pass-price"), 10) || 0;
          var slug = boxes[i].getAttribute("data-pass-slug") || "";
          cnt++;
          picked.push(slug);
          if (slug === "barber-pass") barberSum += pr;
          else nonBarberSum += pr;
        }
      }
      var grand = nonBarberSum + barberSum;
      outCount.textContent = cnt + " pass" + (cnt === 1 ? "" : "es") + " selected";
      outTotal.textContent = grand.toLocaleString("en-US") + " Robux";
      if (nonBarberSum > 399) {
        var saved = nonBarberSum - 399;
        outVerdict.textContent = "Buy the Everything pass (399 Robux) instead: saves " + saved + " Robux on your non-Barber Pass picks and unlocks all 16 shop passes." + (barberSum ? " Add 149 Robux separately for Barber Pass." : "");
      } else if (nonBarberSum === 0 && barberSum === 0) {
        outVerdict.textContent = "Check any passes below to compare individual cost against the 399 Robux Everything bundle.";
      } else {
        outVerdict.textContent = "Buying individually is cheaper than the 399 Robux Everything bundle by " + (399 - nonBarberSum) + " Robux for this small list.";
      }
      if (syncUrl && window.history && typeof window.history.replaceState === "function") {
        var params = new URLSearchParams(window.location.search);
        if (picked.length) params.set("picks", picked.join(","));
        else params.delete("picks");
        var qs = params.toString();
        window.history.replaceState(null, "", window.location.pathname + (qs ? "?" + qs : "") + window.location.hash);
      }
    }

    var initPicks = (new URLSearchParams(window.location.search).get("picks") || "").split(",");
    for (var b = 0; b < boxes.length; b++) {
      if (initPicks.indexOf(boxes[b].getAttribute("data-pass-slug")) !== -1) {
        boxes[b].checked = true;
      }
      boxes[b].addEventListener("change", function () { updateGp(true); });
    }
    if (gpReset) {
      gpReset.addEventListener("click", function () {
        for (var b2 = 0; b2 < boxes.length; b2++) boxes[b2].checked = false;
        updateGp(true);
      });
    }
    if (gpShare) {
      gpShare.addEventListener("click", function () {
        updateGp(true);
        copyTextSafe(window.location.href, gpShare, gpStatus);
      });
    }
    updateGp(false);
  }
})();
