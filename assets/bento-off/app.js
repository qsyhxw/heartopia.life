(function () {
  "use strict";

  /* 1. Mobile navigation toggle (click + Escape) */
  var menuBtn = document.querySelector("[data-bo-menu-btn]");
  var nav = document.querySelector("[data-bo-nav]");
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

  /* 2. Safe clipboard copy with strict 3-tier fallback (v3.43) */
  function fallbackCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.focus();
    ta.select();
    var ok = false;
    try {
      ok = document.execCommand("copy") === true;
    } catch (e) {
      ok = false;
    }
    document.body.removeChild(ta);
    return ok;
  }

  function selectTargetNode(selector) {
    if (!selector) return;
    var el = document.querySelector(selector);
    if (!el || !window.getSelection) return;
    var range = document.createRange();
    range.selectNodeContents(el);
    var sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
  }

  function writeTextStrict(text, onSuccess, onFail) {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      try {
        var p = navigator.clipboard.writeText(text);
        if (p && typeof p.then === "function") {
          p.then(onSuccess, function () {
            if (fallbackCopy(text)) onSuccess();
            else onFail();
          });
          return;
        }
      } catch (err) {
        if (fallbackCopy(text)) {
          onSuccess();
          return;
        }
        onFail();
        return;
      }
    }
    if (fallbackCopy(text)) onSuccess();
    else onFail();
  }

  document.querySelectorAll("[data-copy-code]").forEach(function (btn) {
    var defaultLabel = btn.textContent;
    btn.addEventListener("click", function () {
      var code = btn.getAttribute("data-copy-code") || "";
      var sel = btn.getAttribute("data-copy-select") || "";
      writeTextStrict(
        code,
        function () {
          btn.textContent = "Copied!";
          btn.classList.add("is-copied");
          setTimeout(function () {
            btn.textContent = defaultLabel;
            btn.classList.remove("is-copied");
          }, 1800);
        },
        function () {
          selectTargetNode(sel);
          btn.textContent = "Copy manually";
          setTimeout(function () {
            btn.textContent = defaultLabel;
          }, 2400);
        }
      );
    });
  });

  /* Helper: safe select value match without CSS attribute selector injection (v3.106) */
  function setSelectSafe(selectEl, value) {
    if (!selectEl || value === null || value === undefined) return false;
    var target = String(value);
    for (var i = 0; i < selectEl.options.length; i++) {
      if (selectEl.options[i].value === target) {
        selectEl.selectedIndex = i;
        return true;
      }
    }
    return false;
  }

  /* 3. F4 Filterable Tables (Themes table & Game Passes table) */
  function initFilterTable(root) {
    var searchEl = root.querySelector("[data-filter-search]");
    var catEl = root.querySelector("[data-filter-cat]");
    var subEl = root.querySelector("[data-filter-sub]");
    var sortEl = root.querySelector("[data-filter-sort]");
    var resetBtn = root.querySelector("[data-filter-reset]");
    var countEl = root.querySelector("[data-filter-count]");
    var emptyRow = root.querySelector("[data-filter-empty]");
    var tbody = root.querySelector("tbody");
    if (!tbody) return;

    var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr[data-row]"));
    var params = new URLSearchParams(window.location.search);

    if (catEl && params.has("cat")) setSelectSafe(catEl, params.get("cat"));
    if (subEl && params.has("status")) setSelectSafe(subEl, params.get("status"));
    if (searchEl && params.has("q")) searchEl.value = params.get("q");

    function rowSearchText(tr) {
      var cells = tr.querySelectorAll("td");
      var parts = [];
      for (var i = 0; i < cells.length; i++) {
        parts.push((cells[i].textContent || "").trim());
      }
      return parts.join(" ").toLowerCase();
    }

    function applyFilter() {
      var q = searchEl ? searchEl.value.trim().toLowerCase() : "";
      var cat = catEl ? catEl.value : "all";
      var sub = subEl ? subEl.value : "all";
      var sortBy = sortEl ? sortEl.value : "default";

      var sorted = rows.slice();
      sorted.sort(function (a, b) {
        if (sortBy === "price-asc") {
          return Number(a.getAttribute("data-price") || 99999) - Number(b.getAttribute("data-price") || 99999);
        }
        if (sortBy === "price-desc") {
          return Number(b.getAttribute("data-price") || -1) - Number(a.getAttribute("data-price") || -1);
        }
        if (sortBy === "name-asc") {
          return (a.getAttribute("data-name") || "").localeCompare(b.getAttribute("data-name") || "");
        }
        return Number(a.getAttribute("data-order") || 0) - Number(b.getAttribute("data-order") || 0);
      });

      var shown = 0;
      sorted.forEach(function (tr) {
        var rCat = tr.getAttribute("data-cat") || "";
        var rSub = tr.getAttribute("data-sub") || "";
        var okCat = cat === "all" || rCat === cat;
        var okSub = sub === "all" || rSub === sub;
        var okQ = !q || rowSearchText(tr).indexOf(q) !== -1;
        var visible = okCat && okSub && okQ;
        tr.hidden = !visible;
        if (visible) shown += 1;
        tbody.appendChild(tr);
      });
      if (emptyRow) {
        emptyRow.hidden = shown > 0;
        tbody.appendChild(emptyRow);
      }
      if (countEl) {
        countEl.textContent = "Showing " + shown + " of " + rows.length + " entries";
      }
    }

    [searchEl, catEl, subEl, sortEl].forEach(function (el) {
      if (!el) return;
      el.addEventListener("input", applyFilter);
      el.addEventListener("change", applyFilter);
    });
    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        if (searchEl) searchEl.value = "";
        if (catEl) catEl.selectedIndex = 0;
        if (subEl) subEl.selectedIndex = 0;
        if (sortEl) sortEl.selectedIndex = 0;
        applyFilter();
      });
    }
    applyFilter();
  }

  document.querySelectorAll("[data-filter-root]").forEach(initFilterTable);

  /* 4. Zero-Storage Shareable-URL Robux & Coin Multiplier Planner (v3.142) */
  var calcRoot = document.querySelector("[data-bo-calculator]");
  if (calcRoot) {
    var checkboxes = Array.prototype.slice.call(calcRoot.querySelectorAll("input[data-pass-slug]"));
    var serverSel = calcRoot.querySelector("[data-calc-server]");
    var friendsSel = calcRoot.querySelector("[data-calc-friends]");
    var roundsInput = calcRoot.querySelector("[data-calc-rounds]");
    var presetBtns = Array.prototype.slice.call(calcRoot.querySelectorAll("[data-calc-preset]"));
    var shareBtn = calcRoot.querySelector("[data-calc-share]");
    var resetCalcBtn = calcRoot.querySelector("[data-calc-reset]");

    var outRobux = calcRoot.querySelector("[data-out-robux]");
    var outCount = calcRoot.querySelector("[data-out-count]");
    var outExcl = calcRoot.querySelector("[data-out-excl]");
    var outMultAdd = calcRoot.querySelector("[data-out-mult-add]");
    var outMultMul = calcRoot.querySelector("[data-out-mult-mul]");
    var outWarnings = calcRoot.querySelector("[data-out-warnings]");
    var shareStatus = calcRoot.querySelector("[data-calc-share-status]");

    var PRESETS = {
      "starter-value": { picks: ["starter-bundle", "exclusives-pass"], server: "standard", friends: "yes", rounds: 20 },
      "budget-250": { picks: ["starter-bundle", "exclusives-pass", "custom-tint"], server: "pro", friends: "yes", rounds: 30 },
      "coin-grinder": { picks: ["2x-coins", "vip-pass"], server: "pro", friends: "yes", rounds: 40 },
      "living-tables": { picks: ["fluffy-friends-tables", "fairytale-tables"], server: "standard", friends: "no", rounds: 15 }
    };

    var FLUFFY = ["cat-cafe-table", "otter-beach-table", "sakura-picnic-table"];
    var FAIRYTALE = ["princess-vanity-table", "fairy-tea-garden-table", "cozy-melody-table"];

    function setPicks(slugList) {
      var map = {};
      slugList.forEach(function (s) { map[s] = true; });
      checkboxes.forEach(function (cb) {
        cb.checked = !!map[cb.getAttribute("data-pass-slug")];
      });
    }

    function hasPreset(key) {
      return typeof key === "string" && Object.prototype.hasOwnProperty.call(PRESETS, key);
    }

    function applyPreset(key) {
      if (!hasPreset(key)) return;
      var cfg = PRESETS[key];
      setPicks(cfg.picks);
      setSelectSafe(serverSel, cfg.server);
      setSelectSafe(friendsSel, cfg.friends);
      if (roundsInput) roundsInput.value = String(cfg.rounds);
      presetBtns.forEach(function (b) {
        b.classList.toggle("is-active", b.getAttribute("data-calc-preset") === key);
      });
      compute(false);
    }

    function buildShareUrl() {
      var sp = new URLSearchParams(window.location.search);
      var picked = checkboxes.filter(function (c) { return c.checked; }).map(function (c) { return c.getAttribute("data-pass-slug"); });
      sp.delete("preset");
      if (picked.length) sp.set("picks", picked.join(","));
      else sp.delete("picks");
      if (serverSel) sp.set("server", serverSel.value);
      if (friendsSel) sp.set("friends", friendsSel.value);
      if (roundsInput) sp.set("rounds", String(Math.max(1, Math.min(200, Number(roundsInput.value) || 20))));
      var qs = sp.toString();
      return window.location.origin + window.location.pathname + (qs ? "?" + qs : "") + "#robux-calculator";
    }

    function compute(syncHistory) {
      var pickedMap = {};
      var totalR = 0;
      var count = 0;
      checkboxes.forEach(function (cb) {
        if (cb.checked) {
          var slug = cb.getAttribute("data-pass-slug");
          pickedMap[slug] = true;
          totalR += Number(cb.getAttribute("data-pass-price") || 0);
          count += 1;
        }
      });

      var rounds = Math.max(1, Math.min(200, Number(roundsInput ? roundsInput.value : 20) || 20));
      var perRoundCost = rounds * 9;
      var exclDiff = perRoundCost - 99;

      var serverBonus = serverSel && serverSel.value === "pro" ? 0.5 : 0;
      var friendBonus = friendsSel && friendsSel.value === "yes" ? 0.1 : 0;
      var vipBonus = pickedMap["vip-pass"] ? 0.25 : 0;
      var dblCoins = !!pickedMap["2x-coins"];

      /* Official stacking formula is not published; show transparent additive vs multiplicative bounds */
      var addMult = (1 + serverBonus + friendBonus + vipBonus) * (dblCoins ? 2 : 1);
      var mulMult = (1 + serverBonus) * (1 + friendBonus) * (1 + vipBonus) * (dblCoins ? 2 : 1);

      var warnings = [];
      if (pickedMap["rainbow-steam"] && pickedMap["starter-bundle"]) {
        warnings.push("Overlap alert: Starter Bundle (49 R$) already includes Rainbow Steam (49 R$). Uncheck standalone Rainbow Steam to save 49 R$.");
      } else if (pickedMap["rainbow-steam"] && !pickedMap["starter-bundle"]) {
        warnings.push("Value tip: Swap standalone Rainbow Steam (49 R$) for Starter Bundle (49 R$) to get Rainbow Steam plus Picnic Basket, 1,000 Coins, and both Tickets at the same price.");
      }
      var fluffySingles = FLUFFY.filter(function (s) { return pickedMap[s]; }).length;
      if (pickedMap["fluffy-friends-tables"] && fluffySingles > 0) {
        warnings.push("Overlap alert: Fluffy Friends Tables (299 R$) already contains Cat Cafe, Otter Beach, and Sakura Picnic. Uncheck the individual tables to save " + (fluffySingles * 149) + " R$.");
      } else if (!pickedMap["fluffy-friends-tables"] && fluffySingles >= 2) {
        warnings.push("Bundle savings: Buying Fluffy Friends Tables (299 R$) gives all 3 tables for " + (fluffySingles === 3 ? "148 R$ less" : "only 1 R$ more") + " than " + fluffySingles + " single tables (" + (fluffySingles * 149) + " R$).");
      }
      var fairySingles = FAIRYTALE.filter(function (s) { return pickedMap[s]; }).length;
      if (pickedMap["fairytale-tables"] && fairySingles > 0) {
        warnings.push("Overlap alert: Fairytale Tables (299 R$) already contains Princess Vanity, Fairy Tea Garden, and Cozy Melody. Uncheck the single tables to save " + (fairySingles * 149) + " R$.");
      } else if (!pickedMap["fairytale-tables"] && fairySingles >= 2) {
        warnings.push("Bundle savings: Fairytale Tables (299 R$) covers all 3 tables for " + (fairySingles === 3 ? "148 R$ less" : "only 1 R$ more") + " than " + fairySingles + " single tables (" + (fairySingles * 149) + " R$).");
      }
      var kitsuneSingles = ["kitsune-bundle", "kitsune-shrine-table"].filter(function (s) { return pickedMap[s]; }).length;
      if (pickedMap["kitsune-set"] && kitsuneSingles > 0) {
        warnings.push("Overlap alert: Kitsune Set (249 R$) already includes Kitsune Bundle and Kitsune Shrine Table. Uncheck the separate Kitsune items to save " + (kitsuneSingles * 149) + " R$.");
      } else if (!pickedMap["kitsune-set"] && kitsuneSingles === 2) {
        warnings.push("Bundle savings: Buy Kitsune Set (249 R$) instead of Kitsune Bundle + Kitsune Shrine Table separately (298 R$) to save 49 R$.");
      }
      if (!warnings.length) {
        warnings.push("No bundle overlaps detected. Use Free Server first to test items in-game before spending Robux.");
      }

      if (outRobux) outRobux.textContent = totalR.toLocaleString("en-US") + " R$";
      if (outCount) outCount.textContent = count + " selected";
      if (outExcl) {
        outExcl.textContent =
          rounds + " rounds x 9 R$ = " + perRoundCost + " R$ (" +
          (exclDiff > 0 ? "Exclusives Pass saves " + exclDiff + " R$" : exclDiff === 0 ? "Breaks even at 11 rounds" : "Single rounds cheaper by " + Math.abs(exclDiff) + " R$") + ")";
      }
      if (outMultAdd) outMultAdd.textContent = addMult.toFixed(2) + "x";
      if (outMultMul) outMultMul.textContent = mulMult.toFixed(2) + "x";
      if (outWarnings) outWarnings.textContent = warnings.join(" ");

      if (syncHistory && window.history && typeof window.history.replaceState === "function") {
        window.history.replaceState(null, "", buildShareUrl());
      }
    }

    /* Hydrate from URL query params (URL-only state, zero browser storage) */
    var urlParams = new URLSearchParams(window.location.search);
    var presetParam = urlParams.get("preset");
    if (urlParams.has("preset") && hasPreset(presetParam)) {
      applyPreset(presetParam);
    } else if (urlParams.has("picks") || urlParams.has("server") || urlParams.has("friends") || urlParams.has("rounds")) {
      if (urlParams.has("picks")) {
        setPicks(urlParams.get("picks").split(",").map(function (s) { return s.trim(); }).filter(Boolean));
      }
      if (urlParams.has("server")) setSelectSafe(serverSel, urlParams.get("server"));
      if (urlParams.has("friends")) setSelectSafe(friendsSel, urlParams.get("friends"));
      if (urlParams.has("rounds") && roundsInput) {
        var r = parseInt(urlParams.get("rounds"), 10);
        if (!isNaN(r)) roundsInput.value = String(Math.max(1, Math.min(200, r)));
      }
      compute(false);
    } else {
      applyPreset("starter-value");
    }

    checkboxes.forEach(function (cb) {
      cb.addEventListener("change", function () {
        presetBtns.forEach(function (b) { b.classList.remove("is-active"); });
        compute(true);
      });
    });
    [serverSel, friendsSel, roundsInput].forEach(function (el) {
      if (!el) return;
      el.addEventListener("change", function () { compute(true); });
      el.addEventListener("input", function () { compute(true); });
    });
    presetBtns.forEach(function (b) {
      b.addEventListener("click", function () {
        applyPreset(b.getAttribute("data-calc-preset"));
        if (window.history && typeof window.history.replaceState === "function") {
          window.history.replaceState(null, "", buildShareUrl());
        }
      });
    });
    if (resetCalcBtn) {
      resetCalcBtn.addEventListener("click", function () {
        setPicks([]);
        setSelectSafe(serverSel, "standard");
        setSelectSafe(friendsSel, "no");
        if (roundsInput) roundsInput.value = "11";
        presetBtns.forEach(function (b) { b.classList.remove("is-active"); });
        compute(true);
      });
    }
    if (shareBtn) {
      shareBtn.addEventListener("click", function () {
        var shareUrl = buildShareUrl();
        if (window.history && typeof window.history.replaceState === "function") {
          window.history.replaceState(null, "", shareUrl);
        }
        writeTextStrict(
          shareUrl,
          function () {
            if (shareStatus) shareStatus.textContent = "Share link copied to clipboard (URL-only, zero cookies).";
          },
          function () {
            if (shareStatus) shareStatus.textContent = "Copy from address bar: " + shareUrl;
          }
        );
      });
    }
  }
})();
