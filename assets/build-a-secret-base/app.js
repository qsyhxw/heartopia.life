/* Build a Secret Base — Zero-Storage Interactive Tools & UI (Heartopia.Life)
 * Strictly stateless URL-only client interactions.
 */
(function () {
  "use strict";

  function safeCopyText(text, onDone) {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      try {
        var p = navigator.clipboard.writeText(text);
        if (p && typeof p.then === "function") {
          p.then(
            function () { onDone(true); },
            function () { fallbackCopy(text, onDone); }
          );
          return;
        }
      } catch (_err) {
        // Fall through to execCommand fallback
      }
    }
    fallbackCopy(text, onDone);
  }

  function fallbackCopy(text, onDone) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.top = "-9999px";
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
    onDone(ok);
  }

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

  /* 1. Mobile Navigation Toggle */
  function initNav() {
    var btn = document.querySelector(".bsb-nav-toggle");
    var nav = document.getElementById("bsb-primary-nav");
    if (!btn || !nav) return;

    function setOpen(open) {
      nav.classList.toggle("is-open", open);
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    }

    btn.addEventListener("click", function () {
      setOpen(!nav.classList.contains("is-open"));
    });

    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && nav.classList.contains("is-open")) {
        setOpen(false);
        btn.focus();
      }
    });
  }

  /* 2. Code Copy Buttons (ready for future active codes) */
  function initCodeCopy() {
    var btns = document.querySelectorAll("[data-copy-code]");
    for (var i = 0; i < btns.length; i++) {
      btns[i].addEventListener("click", function (ev) {
        var b = ev.currentTarget;
        var code = b.getAttribute("data-copy-code") || "";
        safeCopyText(code, function (ok) {
          b.textContent = ok ? "Copied" : "Copy manually";
          window.setTimeout(function () {
            b.textContent = "Copy";
          }, 2200);
        });
      });
    }
  }

  /* 3. Filterable & Sortable F4 Database Tables (Game Passes) */
  function initDatabaseFilters() {
    var tables = document.querySelectorAll("table[data-filter-table]");
    for (var t = 0; t < tables.length; t++) {
      setupTableFilter(tables[t]);
    }
  }

  function setupTableFilter(table) {
    var tableId = table.getAttribute("data-filter-table");
    var tbody = table.querySelector("tbody");
    if (!tbody) return;
    var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr[data-slug]"));
    var searchEl = document.querySelector('[data-filter-search="' + tableId + '"]');
    var catEl = document.querySelector('[data-filter-cat="' + tableId + '"]');
    var statusEl = document.querySelector('[data-filter-status="' + tableId + '"]');
    var sortEl = document.querySelector('[data-filter-sort="' + tableId + '"]');
    var countEl = document.querySelector('[data-filter-count="' + tableId + '"]');
    var resetEl = document.querySelector('[data-filter-reset="' + tableId + '"]');
    var emptyRow = tbody.querySelector("tr[data-empty-row]");

    var params = new URLSearchParams(window.location.search);
    var activeSlug = params.get("pass") || params.get("item") || "";
    if (searchEl && params.get("q")) searchEl.value = params.get("q");
    if (catEl && params.get("cat")) selectOptionExact(catEl, params.get("cat"));
    if (statusEl && params.get("status")) selectOptionExact(statusEl, params.get("status"));
    if (sortEl && params.get("sort")) selectOptionExact(sortEl, params.get("sort"));

    function rowText(row) {
      var cells = row.querySelectorAll("td");
      var parts = [];
      for (var i = 0; i < cells.length; i++) {
        parts.push((cells[i].textContent || "").trim());
      }
      return parts.join(" ").toLowerCase();
    }

    function applySort() {
      if (!sortEl) return;
      var mode = sortEl.value;
      var sorted = rows.slice().sort(function (a, b) {
        var pa = parseInt(a.getAttribute("data-price") || "999999", 10);
        var pb = parseInt(b.getAttribute("data-price") || "999999", 10);
        var na = (a.getAttribute("data-name") || "").toLowerCase();
        var nb = (b.getAttribute("data-name") || "").toLowerCase();
        var sa = parseInt(a.getAttribute("data-rank") || "99", 10);
        var sb = parseInt(b.getAttribute("data-rank") || "99", 10);
        if (mode === "price-asc") return pa - pb || na.localeCompare(nb);
        if (mode === "price-desc") return pb - pa || na.localeCompare(nb);
        if (mode === "name-asc") return na.localeCompare(nb);
        return sa - sb || pa - pb;
      });
      for (var i = 0; i < sorted.length; i++) {
        tbody.appendChild(sorted[i]);
      }
      if (emptyRow) tbody.appendChild(emptyRow);
    }

    function applyFilter() {
      applySort();
      var q = searchEl ? searchEl.value.trim().toLowerCase() : "";
      var cat = catEl ? catEl.value : "all";
      var status = statusEl ? statusEl.value : "all";
      var shown = 0;

      for (var i = 0; i < rows.length; i++) {
        var r = rows[i];
        var slug = r.getAttribute("data-slug") || "";
        var rCat = r.getAttribute("data-cat") || "";
        var rStatus = r.getAttribute("data-status") || "";
        var matchSlug = activeSlug ? slug === activeSlug : true;
        var matchCat = cat === "all" || rCat === cat;
        var matchStatus = status === "all" || rStatus === status;
        var matchQ = !q || rowText(r).indexOf(q) !== -1;
        var vis = matchSlug && matchCat && matchStatus && matchQ;
        r.hidden = !vis;
        if (vis) shown++;
      }

      if (emptyRow) {
        emptyRow.hidden = shown > 0;
      }
      if (countEl) {
        countEl.textContent = "Showing " + shown + " of " + rows.length + " entries";
      }
    }

    if (searchEl) {
      searchEl.addEventListener("input", function () {
        activeSlug = "";
        applyFilter();
      });
    }
    if (catEl) catEl.addEventListener("change", applyFilter);
    if (statusEl) statusEl.addEventListener("change", applyFilter);
    if (sortEl) sortEl.addEventListener("change", applyFilter);
    if (resetEl) {
      resetEl.addEventListener("click", function () {
        activeSlug = "";
        if (searchEl) searchEl.value = "";
        if (catEl) catEl.selectedIndex = 0;
        if (statusEl) statusEl.selectedIndex = 0;
        if (sortEl) sortEl.selectedIndex = 0;
        applyFilter();
      });
    }

    function unlockAnchorRow(hash) {
      if (!hash || hash.length < 2) return;
      var targetId = hash.slice(1);
      var targetEl = document.getElementById(targetId);
      if (!targetEl || !table.contains(targetEl)) return;
      if (targetEl.hidden) {
        activeSlug = "";
        if (searchEl) searchEl.value = "";
        if (catEl) catEl.selectedIndex = 0;
        if (statusEl) statusEl.selectedIndex = 0;
        applyFilter();
      }
      for (var i = 0; i < rows.length; i++) {
        rows[i].classList.remove("bsb-row-highlight");
      }
      targetEl.classList.add("bsb-row-highlight");
      targetEl.scrollIntoView({ behavior: "smooth", block: "center" });
    }

    window.addEventListener("hashchange", function () {
      unlockAnchorRow(window.location.hash);
    });

    applyFilter();
    if (window.location.hash) {
      unlockAnchorRow(window.location.hash);
    }
  }

  /* 4. Zero-Storage Game Pass Savings & Overlap Calculator */
  function initPassCalculator() {
    var root = document.getElementById("pass-calculator");
    if (!root) return;

    var PASS_PRICES = {
      "speed": 29,
      "builder-bot": 49,
      "timber-pro": 49,
      "boat-dock": 49,
      "treasure-finder": 79,
      "fast-builder": 99,
      "vip": 99,
      "tile-pro": 99,
      "turbo-tools": 149,
      "2x-cash": 149,
      "infinite-storage": 199,
      "builder-bundle": 349
    };
    var BUNDLE_PARTS = ["turbo-tools", "infinite-storage", "timber-pro", "tile-pro"];
    var PRESETS = {
      "budget-starter": ["speed", "builder-bot"],
      "builder-bundle": ["builder-bundle"],
      "solo-max": ["builder-bundle", "speed", "builder-bot", "2x-cash"],
      "coop-sea": ["speed", "builder-bot", "boat-dock"]
    };

    var checkboxes = Array.prototype.slice.call(root.querySelectorAll('input[name="bsb-pass"]'));
    var presetBtns = Array.prototype.slice.call(root.querySelectorAll("[data-calc-preset]"));
    var totalEl = document.getElementById("calc-total-robux");
    var optEl = document.getElementById("calc-optimal-robux");
    var alertsEl = document.getElementById("calc-alerts");
    var basePayEl = document.getElementById("calc-base-payout");
    var actionsEl = document.getElementById("calc-actions-count");
    var roiOutEl = document.getElementById("calc-roi-output");
    var shareBtn = document.getElementById("calc-share-btn");
    var resetBtn = document.getElementById("calc-reset-btn");
    var shareStatus = document.getElementById("calc-share-status");

    function clampInt(val, min, max, fallback) {
      var trimmed = String(val === null || val === undefined ? "" : val).trim();
      if (!trimmed) return fallback;
      var n = parseInt(trimmed, 10);
      if (isNaN(n)) return fallback;
      if (n < min) return min;
      if (n > max) return max;
      return n;
    }

    function getSelected() {
      var out = [];
      for (var i = 0; i < checkboxes.length; i++) {
        if (checkboxes[i].checked && Object.prototype.hasOwnProperty.call(PASS_PRICES, checkboxes[i].value)) {
          out.push(checkboxes[i].value);
        }
      }
      return out;
    }

    function setSelected(list) {
      var allowed = Object.create(null);
      for (var i = 0; i < list.length; i++) {
        if (Object.prototype.hasOwnProperty.call(PASS_PRICES, list[i])) {
          allowed[list[i]] = true;
        }
      }
      for (var j = 0; j < checkboxes.length; j++) {
        checkboxes[j].checked = !!allowed[checkboxes[j].value];
      }
    }

    function highlightPreset(activeId) {
      for (var i = 0; i < presetBtns.length; i++) {
        presetBtns[i].classList.toggle("is-active", presetBtns[i].getAttribute("data-calc-preset") === activeId);
      }
    }

    function syncUrl(selected, presetId) {
      if (!window.history || typeof window.history.replaceState !== "function") return;
      var url = new URL(window.location.href);
      if (presetId) {
        url.searchParams.set("preset", presetId);
        url.searchParams.delete("passes");
      } else if (selected.length > 0) {
        url.searchParams.delete("preset");
        url.searchParams.set("passes", selected.join(","));
      } else {
        url.searchParams.delete("preset");
        url.searchParams.set("passes", "none");
      }
      var basePay = clampInt(basePayEl ? basePayEl.value : 14, 1, 500, 14);
      var actions = clampInt(actionsEl ? actionsEl.value : 100, 1, 10000, 100);
      if (basePay !== 14) url.searchParams.set("base", String(basePay)); else url.searchParams.delete("base");
      if (actions !== 100) url.searchParams.set("actions", String(actions)); else url.searchParams.delete("actions");
      window.history.replaceState(null, "", url.pathname + url.search + url.hash);
    }

    function computeOptimal(sel) {
      var selMap = Object.create(null);
      var rawTotal = 0;
      for (var i = 0; i < sel.length; i++) {
        selMap[sel[i]] = true;
        rawTotal += PASS_PRICES[sel[i]];
      }

      var hasBundle = !!selMap["builder-bundle"];
      var hasTurbo = hasBundle || !!selMap["turbo-tools"];
      var hasFast = !!selMap["fast-builder"];
      var otherCost = 0;
      var bundleCoveredCost = 0;
      var partCount = 0;
      var dupCost = 0;

      for (var j = 0; j < sel.length; j++) {
        var id = sel[j];
        var isPart = BUNDLE_PARTS.indexOf(id) !== -1;
        if (id === "builder-bundle") {
          continue;
        }
        if (isPart) {
          partCount++;
          bundleCoveredCost += PASS_PRICES[id];
          if (hasBundle) dupCost += PASS_PRICES[id];
        } else if (id === "fast-builder") {
          bundleCoveredCost += PASS_PRICES[id];
        } else {
          otherCost += PASS_PRICES[id];
        }
      }

      // Plan A: keep current bundle choice, only strip strictly redundant passes (dup bundle parts + fast-builder when 3x turbo active)
      var planA = rawTotal;
      if (hasBundle) planA -= dupCost;
      if (hasFast && hasTurbo) planA -= PASS_PRICES["fast-builder"];

      // Plan B: switch to Builder Bundle (349 R$), covering all 4 parts AND superseding Fast Builder (2x -> 3x)
      var planB = PASS_PRICES["builder-bundle"] + otherCost;

      var optimal = sel.length === 0 ? 0 : (hasBundle ? planA : Math.min(planA, planB));
      var switchToBundle = !hasBundle && sel.length > 0 && planB < planA;

      return {
        selMap: selMap,
        rawTotal: rawTotal,
        optimal: optimal,
        hasBundle: hasBundle,
        hasTurbo: hasTurbo,
        hasFast: hasFast,
        dupCost: dupCost,
        partCount: partCount,
        bundleCoveredCost: bundleCoveredCost,
        switchToBundle: switchToBundle
      };
    }

    function render(activePreset, commitInputs) {
      var sel = getSelected();
      var res = computeOptimal(sel);
      var alerts = [];

      if (sel.length === 0) {
        alerts.push({
          type: "ok",
          text: "No passes selected (R$ 0). Check live Game Passes on the left or pick a preset to inspect Robux totals and overlap traps."
        });
      } else if (res.hasBundle) {
        if (res.dupCost > 0) {
          alerts.push({
            type: "warn",
            text: "Duplicate bundle parts (-" + res.dupCost + " R$): Builder Bundle already includes Turbo Tools, Infinite Storage, Timber Pro, and Tile Pro, and official rules confirm benefits do not stack."
          });
        }
        if (res.hasFast) {
          alerts.push({
            type: "warn",
            text: "Overlap trap (-99 R$): Fast Builder (2x) does not stack with Builder Bundle's 3x Turbo Tools. Drop Fast Builder to save 99 Robux."
          });
        }
      } else if (res.switchToBundle) {
        var saveTotal = res.rawTotal - res.optimal;
        var extraNote = res.hasFast
          ? " (and supersedes Fast Builder's 2x speed with 3x Turbo Tools)"
          : "";
        alerts.push({
          type: "warn",
          text: "Switch to Builder Bundle (saves " + saveTotal + " R$): Replacing your selected bundle-covered speed/storage passes (" + res.bundleCoveredCost + " R$) with Builder Bundle (349 R$) lowers your total from R$ " + res.rawTotal + " to R$ " + res.optimal + extraNote + "."
        });
      } else {
        if (res.hasFast && res.hasTurbo) {
          alerts.push({
            type: "warn",
            text: "Overlap trap (-99 R$): Fast Builder (2x) does not stack with Turbo Tools (3x). Drop Fast Builder to save 99 Robux."
          });
        }
        var effectiveCovered = res.bundleCoveredCost - (res.hasFast && res.hasTurbo ? PASS_PRICES["fast-builder"] : 0);
        if (res.partCount >= 2 && effectiveCovered >= 248 && effectiveCovered < 349) {
          var diff = 349 - effectiveCovered;
          alerts.push({
            type: "ok",
            text: "Close to Builder Bundle: Your selected speed/storage passes cost " + effectiveCovered + " R$. For " + diff + " R$ more, Builder Bundle (349 R$) unlocks all 4 parts (496 R$ standalone value)."
          });
        }
      }

      if (sel.length > 0 && res.optimal === res.rawTotal && alerts.length === 0) {
        alerts.push({
          type: "ok",
          text: "Zero-waste selection: No overlapping speed perks, duplicated bundle parts, or cheaper Builder Bundle switch detected."
        });
      }

      if (totalEl) totalEl.textContent = "R$ " + res.rawTotal.toLocaleString("en-US");
      if (optEl) optEl.textContent = "R$ " + Math.max(0, res.optimal).toLocaleString("en-US");

      if (alertsEl) {
        alertsEl.textContent = "";
        for (var a = 0; a < alerts.length; a++) {
          var div = document.createElement("div");
          div.className = "bsb-alert " + (alerts[a].type === "warn" ? "bsb-alert-warn" : "bsb-alert-ok");
          div.textContent = alerts[a].text;
          alertsEl.appendChild(div);
        }
      }

      // Exact integer math for standalone Cash ROI comparisons (no unverified stacking assumptions)
      var basePay = clampInt(basePayEl ? basePayEl.value : 14, 1, 500, 14);
      var actions = clampInt(actionsEl ? actionsEl.value : 100, 1, 10000, 100);
      if (commitInputs) {
        if (basePayEl) basePayEl.value = String(basePay);
        if (actionsEl) actionsEl.value = String(actions);
      }

      var baseCash = basePay * actions;
      var vipBonus = Math.floor((baseCash * 20) / 100);
      var doubleBonus = baseCash; // +100%
      var treasureExpected = 2 * actions; // 10% of $20 = $2 expected per eligible manual action (flat $2 where restricted)

      var checkedCash = [];
      var additiveSum = 0;
      if (res.selMap["2x-cash"]) { checkedCash.push("2x Cash (+$" + doubleBonus.toLocaleString("en-US") + ")"); additiveSum += doubleBonus; }
      if (res.selMap["vip"]) { checkedCash.push("VIP (+$" + vipBonus.toLocaleString("en-US") + ")"); additiveSum += vipBonus; }
      if (res.selMap["treasure-finder"]) { checkedCash.push("Treasure Finder (+$" + treasureExpected.toLocaleString("en-US") + " avg)"); additiveSum += treasureExpected; }

      var tailText = "Check 2x Cash, VIP, or Treasure Finder to inspect individual bonus estimates.";
      if (checkedCash.length === 1) {
        tailText = "Selected cash pass standalone estimate: " + checkedCash[0] + ".";
      } else if (checkedCash.length > 1) {
        tailText = "Selected standalone estimates: " + checkedCash.join(" + ") + ". If all actions qualify and bonuses add on base payout (in-game multi-pass stacking order is unverified), the additive sum is +$" + additiveSum.toLocaleString("en-US") + ".";
      }

      if (roiOutEl) {
        roiOutEl.textContent =
          "Standalone estimates at $" + basePay + "/action x " + actions + " actions ($" + baseCash.toLocaleString("en-US") + " base): " +
          "Treasure Finder +$" + treasureExpected.toLocaleString("en-US") + " avg ($2/action), " +
          "VIP +$" + vipBonus.toLocaleString("en-US") + " (+20%), " +
          "2x Cash +$" + doubleBonus.toLocaleString("en-US") + " (+100%). " + tailText;
      }

      syncUrl(sel, activePreset || "");
    }

    for (var i = 0; i < checkboxes.length; i++) {
      checkboxes[i].addEventListener("change", function () {
        highlightPreset("");
        render("", false);
      });
    }
    for (var b = 0; b < presetBtns.length; b++) {
      presetBtns[b].addEventListener("click", function (ev) {
        var pid = ev.currentTarget.getAttribute("data-calc-preset");
        if (PRESETS[pid]) {
          setSelected(PRESETS[pid]);
          highlightPreset(pid);
          render(pid, false);
        }
      });
    }
    if (basePayEl) {
      basePayEl.addEventListener("input", function () { render("", false); });
      basePayEl.addEventListener("blur", function () { render("", true); });
      basePayEl.addEventListener("change", function () { render("", true); });
    }
    if (actionsEl) {
      actionsEl.addEventListener("input", function () { render("", false); });
      actionsEl.addEventListener("blur", function () { render("", true); });
      actionsEl.addEventListener("change", function () { render("", true); });
    }

    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        setSelected([]);
        highlightPreset("");
        if (basePayEl) basePayEl.value = "14";
        if (actionsEl) actionsEl.value = "100";
        render("", true);
        if (shareStatus) shareStatus.textContent = "Selection cleared (shareable R$ 0 URL).";
      });
    }

    if (shareBtn) {
      shareBtn.addEventListener("click", function () {
        var currentUrl = window.location.href;
        safeCopyText(currentUrl, function (ok) {
          if (shareStatus) {
            shareStatus.textContent = ok
              ? "Share link copied to clipboard (zero-storage URL)."
              : "Copy manually from your browser address bar.";
          }
        });
      });
    }

    // Initialize from URL query parameters
    var params = new URLSearchParams(window.location.search);
    if (basePayEl && params.get("base")) basePayEl.value = String(clampInt(params.get("base"), 1, 500, 14));
    if (actionsEl && params.get("actions")) actionsEl.value = String(clampInt(params.get("actions"), 1, 10000, 100));

    var initPreset = params.get("preset") || "";
    var initPasses = params.get("passes");
    if (initPreset && Object.prototype.hasOwnProperty.call(PRESETS, initPreset)) {
      setSelected(PRESETS[initPreset]);
      highlightPreset(initPreset);
      render(initPreset, true);
    } else if (initPasses === "none") {
      setSelected([]);
      highlightPreset("");
      render("", true);
    } else if (initPasses) {
      setSelected(initPasses.split(",").map(function (s) { return s.trim(); }));
      highlightPreset("");
      render("", true);
    } else {
      setSelected(PRESETS["builder-bundle"]);
      highlightPreset("builder-bundle");
      render("builder-bundle", true);
    }
  }

  /* 5. Zero-Storage Co-op Party Role & Carry Throughput Planner */
  function initPartyPlanner() {
    var root = document.getElementById("party-planner");
    if (!root) return;

    var sizeBtns = Array.prototype.slice.call(root.querySelectorAll("[data-party-size]"));
    var dockCb = document.getElementById("party-opt-dock");
    var infCb = document.getElementById("party-opt-inf");
    var carryEl = document.getElementById("party-carry-out");
    var robuxEl = document.getElementById("party-robux-out");
    var rolesEl = document.getElementById("party-roles-out");
    var shareBtn = document.getElementById("party-share-btn");
    var statusEl = document.getElementById("party-share-status");

    var ROLES = {
      1: "Solo loop: Use the yellow 1/1 pad -> Start Now. Combine 40 starting Gems with two +5 ticks for a Step 4 Bomb, and prioritize Speed (29 R$) or Builder Bot (49 R$) if spending.",
      2: "Duo split: 1 player stays underground mining green blocks and placing Lights/Frames; 1 runner hauls 8 units per trip from beach pallets (up to 16 units if both haul together) and drops 50-Gem Bombs.",
      3: "Trio split: 1 dedicated digger (Pickaxe + 50-Gem Bombs), 1 beach pallet runner (8 units per trip), and 1 interior fitter placing Timber and Tiles (up to 24 units if all three haul together).",
      4: "Full 4-player squad: 2 front-line diggers work green blocks together while 2 runners haul 16 units per trip from the beach (up to 32 units per wave if all four players haul at once)."
    };

    var currentSize = 4;

    function syncPartyUrl() {
      if (!window.history || typeof window.history.replaceState !== "function") return;
      var url = new URL(window.location.href);
      url.searchParams.set("party", String(currentSize));
      url.searchParams.set("dock", dockCb && dockCb.checked ? "1" : "0");
      url.searchParams.set("inf", infCb && infCb.checked ? "1" : "0");
      window.history.replaceState(null, "", url.pathname + url.search + url.hash);
    }

    function renderParty() {
      for (var i = 0; i < sizeBtns.length; i++) {
        var s = parseInt(sizeBtns[i].getAttribute("data-party-size") || "1", 10);
        sizeBtns[i].classList.toggle("is-active", s === currentSize);
        sizeBtns[i].setAttribute("aria-pressed", s === currentSize ? "true" : "false");
      }
      var hasDock = !!(dockCb && dockCb.checked);
      var hasInf = !!(infCb && infCb.checked);
      var carryText = hasInf
        ? "Full step in 1 trip (owner) + " + ((currentSize - 1) * 8) + " units (friends)"
        : String(currentSize * 8) + " units / wave (" + currentSize + " x 8 cap)";
      var minRobux = (hasDock ? 49 : 0) + (hasInf ? 199 : 0);
      var robuxLabel = " (F2P party)";
      if (hasDock && hasInf) {
        robuxLabel = " (Boat Dock + Infinite Storage)";
      } else if (hasDock) {
        robuxLabel = " (1 owner shares Boat Dock)";
      } else if (hasInf) {
        robuxLabel = " (1 owner has Infinite Storage)";
      }
      var robuxText = "R$ " + minRobux + robuxLabel;

      if (carryEl) carryEl.textContent = carryText;
      if (robuxEl) robuxEl.textContent = robuxText;
      if (rolesEl) {
        var extra = hasInf && currentSize > 1
          ? " Tip: Put the Infinite Storage owner on beach supply runs so teammates never leave the tunnel."
          : (hasDock ? " Boat Dock tip: Only one party member needs to buy Boat Dock (49 R$) for everyone to build and sail the boat." : "");
        rolesEl.textContent = (ROLES[currentSize] || ROLES[4]) + extra;
      }
      syncPartyUrl();
    }

    for (var b = 0; b < sizeBtns.length; b++) {
      sizeBtns[b].addEventListener("click", function (ev) {
        var s = parseInt(ev.currentTarget.getAttribute("data-party-size") || "4", 10);
        if (s >= 1 && s <= 4) {
          currentSize = s;
          renderParty();
        }
      });
    }
    if (dockCb) dockCb.addEventListener("change", renderParty);
    if (infCb) infCb.addEventListener("change", renderParty);
    if (shareBtn) {
      shareBtn.addEventListener("click", function () {
        safeCopyText(window.location.href, function (ok) {
          if (statusEl) {
            statusEl.textContent = ok
              ? "Co-op plan link copied (zero-storage URL)."
              : "Copy manually from your browser address bar.";
          }
        });
      });
    }

    var params = new URLSearchParams(window.location.search);
    var rawParty = (params.get("party") || "").trim();
    if (/^[1-4]$/.test(rawParty)) currentSize = parseInt(rawParty, 10);
    if (dockCb && params.get("dock") === "1") dockCb.checked = true;
    if (infCb && params.get("inf") === "1") infCb.checked = true;
    renderParty();
  }

  document.addEventListener("DOMContentLoaded", function () {
    initNav();
    initCodeCopy();
    initDatabaseFilters();
    initPassCalculator();
    initPartyPlanner();
  });
})();
