/* My Ramen Factory interactive controls — stdlib vanilla JS, zero external dependencies */
(function () {
  "use strict";

  function safeSelectByValue(selectEl, value) {
    if (!selectEl || !value) return false;
    var opts = selectEl.options;
    for (var i = 0; i < opts.length; i++) {
      if (opts[i].value === value) {
        selectEl.value = value;
        return true;
      }
    }
    return false;
  }

  function getParam(name) {
    try {
      var sp = new URLSearchParams(window.location.search);
      return sp.get(name) || "";
    } catch (e) {
      return "";
    }
  }

  /* 1. Mobile navigation toggle with Escape & focus support */
  var navToggle = document.getElementById("mrf-nav-toggle");
  var navList = document.getElementById("mrf-nav-list");
  if (navToggle && navList) {
    navToggle.addEventListener("click", function () {
      var open = navList.classList.toggle("is-open");
      navToggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && navList.classList.contains("is-open")) {
        navList.classList.remove("is-open");
        navToggle.setAttribute("aria-expanded", "false");
        navToggle.focus();
      }
    });
  }

  /* 2. Strict copy buttons with clipboard + execCommand fallback */
  function fallbackCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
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

  function selectCodeTarget(btn) {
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
    } catch (e) {
      // ignore selection error
    }
  }

  var copyButtons = document.querySelectorAll("[data-copy-code]");
  for (var c = 0; c < copyButtons.length; c++) {
    (function (btn) {
      btn.addEventListener("click", function () {
        var val = btn.getAttribute("data-copy-code") || "";
        var orig = btn.getAttribute("data-orig-label") || btn.textContent;
        btn.setAttribute("data-orig-label", orig);
        function markCopied() {
          btn.textContent = "Copied";
          setTimeout(function () {
            btn.textContent = orig;
          }, 1600);
        }
        function markManual() {
          selectCodeTarget(btn);
          btn.textContent = "Copy manually";
          setTimeout(function () {
            btn.textContent = orig;
          }, 2200);
        }
        if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
          try {
            var p = navigator.clipboard.writeText(val);
            if (p && typeof p.then === "function") {
              p.then(markCopied, function () {
                if (fallbackCopy(val)) markCopied();
                else markManual();
              });
              return;
            }
          } catch (err) {
            // fall through to execCommand
          }
        }
        if (fallbackCopy(val)) markCopied();
        else markManual();
      });
    })(copyButtons[c]);
  }

  /* 3. Reusable Filter + Sort Controller (Pass Table & Upgrade Table) */
  function initTableFilter(cfg) {
    var table = document.getElementById(cfg.tableId);
    if (!table) return;
    var tbody = table.querySelector("tbody");
    if (!tbody) return;
    var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr[data-slug]"));
    var emptyRow = document.getElementById(cfg.emptyId);
    var searchEl = document.getElementById(cfg.searchId);
    var catEl = document.getElementById(cfg.catId);
    var sortEl = document.getElementById(cfg.sortId);
    var resetEl = document.getElementById(cfg.resetId);
    var countEl = document.getElementById(cfg.countId);

    var exactSlug = getParam("item") || getParam("pass") || "";
    var paramCat = getParam(cfg.catParam);
    if (paramCat && catEl) {
      safeSelectByValue(catEl, paramCat);
    }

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
      var sortKey = sortEl ? sortEl.value : cfg.defaultSort;

      rows.sort(function (a, b) {
        if (sortKey === "price-asc") {
          return Number(a.getAttribute("data-price")) - Number(b.getAttribute("data-price"));
        }
        if (sortKey === "price-desc") {
          return Number(b.getAttribute("data-price")) - Number(a.getAttribute("data-price"));
        }
        if (sortKey === "name-asc") {
          return (a.getAttribute("data-name") || "").localeCompare(b.getAttribute("data-name") || "");
        }
        return Number(a.getAttribute("data-order")) - Number(b.getAttribute("data-order"));
      });

      var shown = 0;
      for (var i = 0; i < rows.length; i++) {
        var tr = rows[i];
        tbody.appendChild(tr);
        var matchSlug = !exactSlug || tr.getAttribute("data-slug") === exactSlug;
        var matchCat = cat === "all" || tr.getAttribute("data-cat") === cat;
        var matchQ = !q || rowSearchText(tr).indexOf(q) !== -1;
        var visible = matchSlug && matchCat && matchQ;
        tr.hidden = !visible;
        if (visible) shown++;
      }
      if (emptyRow) {
        tbody.appendChild(emptyRow);
        emptyRow.hidden = shown > 0;
      }
      if (countEl) {
        countEl.textContent = "Showing " + shown + " of " + rows.length + " " + cfg.unitLabel;
      }
    }

    if (searchEl) {
      searchEl.addEventListener("input", function () {
        exactSlug = "";
        applyFilter();
      });
    }
    if (catEl) {
      catEl.addEventListener("change", applyFilter);
    }
    if (sortEl) {
      sortEl.addEventListener("change", applyFilter);
    }
    if (resetEl) {
      resetEl.addEventListener("click", function () {
        exactSlug = "";
        if (searchEl) searchEl.value = "";
        if (catEl) catEl.value = "all";
        if (sortEl) sortEl.value = cfg.defaultSort;
        applyFilter();
      });
    }

    // Unlock hidden target row when clicking in-page anchor links
    document.addEventListener("click", function (ev) {
      var link = ev.target && ev.target.closest ? ev.target.closest('a[href^="#"]') : null;
      if (!link) return;
      var targetId = link.getAttribute("href").slice(1);
      if (!targetId) return;
      var targetEl = document.getElementById(targetId);
      if (targetEl && targetEl.matches && targetEl.matches("tr[data-slug]") && targetEl.hidden) {
        exactSlug = "";
        if (searchEl) searchEl.value = "";
        if (catEl) catEl.value = "all";
        applyFilter();
      }
    });

    applyFilter();
  }

  initTableFilter({
    tableId: "mrf-pass-table",
    emptyId: "mrf-pass-empty",
    searchId: "mrf-pass-search",
    catId: "mrf-pass-group",
    sortId: "mrf-pass-sort",
    resetId: "mrf-pass-reset",
    countId: "mrf-pass-count",
    catParam: "group",
    defaultSort: "order",
    unitLabel: "official Game Passes"
  });

  initTableFilter({
    tableId: "mrf-upgrade-table",
    emptyId: "mrf-upgrade-empty",
    searchId: "mrf-upgrade-search",
    catId: "mrf-upgrade-cat",
    sortId: "mrf-upgrade-sort",
    resetId: "mrf-upgrade-reset",
    countId: "mrf-upgrade-count",
    catParam: "cat",
    defaultSort: "order",
    unitLabel: "kitchen upgrades & hires"
  });

  /* 4. Game Passes Robux Budget & Lobby Automation Planner */
  var plannerForm = document.getElementById("mrf-robux-planner");
  if (plannerForm) {
    var globalBoxes = plannerForm.querySelectorAll('input[name="global_pass"]');
    var autoSellCount = document.getElementById("mrf-autosell-rooms");
    var autoMgrCount = document.getElementById("mrf-automanager-rooms");
    var budgetInput = document.getElementById("mrf-robux-budget");
    var outTotal = document.getElementById("mrf-out-robux-total");
    var outCount = document.getElementById("mrf-out-pass-count");
    var outRemain = document.getElementById("mrf-out-budget-rem");
    var outSummary = document.getElementById("mrf-out-planner-note");

    function clampInt(el, min, max, fallback) {
      var n = parseInt(el ? el.value : fallback, 10);
      if (isNaN(n)) n = fallback;
      if (n < min) n = min;
      if (n > max) n = max;
      return n;
    }

    function updatePlanner() {
      var globalCost = 0;
      var globalPicked = 0;
      for (var i = 0; i < globalBoxes.length; i++) {
        if (globalBoxes[i].checked) {
          globalCost += Number(globalBoxes[i].getAttribute("data-price") || 0);
          globalPicked++;
        }
      }
      var sellRooms = clampInt(autoSellCount, 0, 8, 1);
      var mgrRooms = clampInt(autoMgrCount, 0, 8, 1);
      var budget = clampInt(budgetInput, 0, 10000, 150);

      var roomCost = sellRooms * 25 + mgrRooms * 45;
      var total = globalCost + roomCost;
      var passCount = globalPicked + sellRooms + mgrRooms;
      var diff = budget - total;

      if (outTotal) outTotal.textContent = total.toLocaleString("en-US") + " R$";
      if (outCount) outCount.textContent = passCount + " / 23 passes";
      if (outRemain) {
        outRemain.textContent = diff >= 0
          ? "+" + diff.toLocaleString("en-US") + " R$ left"
          : Math.abs(diff).toLocaleString("en-US") + " R$ over";
      }
      if (outSummary) {
        if (total === 0) {
          outSummary.textContent = "Zero Robux selected. In-game cash hires automate Dough ($20), Noodles ($60), Soup ($180), and Flour restocking ($300), leaving only plating and street-stall delivery manual.";
        } else if (diff >= 0) {
          outSummary.textContent = "Fits your " + budget + " R$ budget (" + globalCost + " R$ global + " + roomCost + " R$ across " + sellRooms + " AutoSell & " + mgrRooms + " AutoManager lobbies).";
        } else {
          outSummary.textContent = "Over budget by " + Math.abs(diff) + " R$. Trim unowned Lobby passes first—only buy AutoSell/AutoManager for rooms you have already unlocked.";
        }
      }
    }

    plannerForm.addEventListener("input", updatePlanner);
    plannerForm.addEventListener("change", updatePlanner);
    var presetBtns = plannerForm.querySelectorAll("[data-preset]");
    for (var p = 0; p < presetBtns.length; p++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          var mode = btn.getAttribute("data-preset");
          var pickMap = {
            starter: { budget: 100, sell: 1, mgr: 0, globals: ["speed", "billboard"] },
            lobby1: { budget: 150, sell: 1, mgr: 1, globals: ["speed", "billboard"] },
            full: { budget: 1414, sell: 8, mgr: 8, globals: ["speed", "rush", "billboard", "vip", "master-chef", "investor", "thief"] }
          };
          var cfg = pickMap[mode];
          if (!cfg) return;
          if (budgetInput) budgetInput.value = String(cfg.budget);
          if (autoSellCount) autoSellCount.value = String(cfg.sell);
          if (autoMgrCount) autoMgrCount.value = String(cfg.mgr);
          for (var k = 0; k < globalBoxes.length; k++) {
            globalBoxes[k].checked = cfg.globals.indexOf(globalBoxes[k].value) !== -1;
          }
          updatePlanner();
        });
      })(presetBtns[p]);
    }
    updatePlanner();
  }

  /* 5. Ramen Profit & Upgrade Payback Calculator */
  var profitForm = document.getElementById("mrf-profit-calc");
  if (profitForm) {
    var bowlValEl = document.getElementById("mrf-bowl-value");
    var stackEl = document.getElementById("mrf-stack-size");
    var multEl = document.getElementById("mrf-cash-mult");
    var targetEl = document.getElementById("mrf-target-cost");
    var outBowl = document.getElementById("mrf-out-bowl-net");
    var outTrip = document.getElementById("mrf-out-trip-cash");
    var outBowlsNeed = document.getElementById("mrf-out-bowls-needed");
    var outTripsNeed = document.getElementById("mrf-out-trips-needed");
    var outNote = document.getElementById("mrf-out-profit-note");

    function updateProfit() {
      var bowlVal = parseFloat(bowlValEl ? bowlValEl.value : "20");
      if (isNaN(bowlVal) || bowlVal <= 0) bowlVal = 20;
      var stack = parseInt(stackEl ? stackEl.value : "6", 10);
      if (isNaN(stack) || stack < 1) stack = 6;
      if (stack > 20) stack = 20;
      var mult = parseFloat(multEl ? multEl.value : "1");
      if (isNaN(mult) || mult <= 0) mult = 1;
      var target = parseFloat(targetEl ? targetEl.value : "60");
      if (isNaN(target) || target < 1) target = 60;

      var perBowl = bowlVal * mult;
      var perTrip = perBowl * stack;
      var bowlsNeeded = Math.ceil(target / perBowl);
      var tripsNeeded = Math.ceil(bowlsNeeded / stack);

      if (outBowl) outBowl.textContent = "$" + perBowl.toFixed(2).replace(/\.00$/, "");
      if (outTrip) outTrip.textContent = "$" + perTrip.toFixed(2).replace(/\.00$/, "");
      if (outBowlsNeed) outBowlsNeed.textContent = bowlsNeeded + " bowl" + (bowlsNeeded === 1 ? "" : "s");
      if (outTripsNeed) outTripsNeed.textContent = tripsNeeded + " trip" + (tripsNeeded === 1 ? "" : "s");
      if (outNote) {
        var partialHint = bowlsNeeded % stack !== 0 ? " (final trip partial)" : "";
        outNote.textContent = "Funding basis (full bowl revenue): at $" + perBowl.toFixed(2).replace(/\.00$/, "") + "/bowl and up to " + stack + " bowls/trip, funding $" + target.toLocaleString("en-US") + " takes " + bowlsNeeded + " sold bowl" + (bowlsNeeded === 1 ? "" : "s") + " across " + tripsNeeded + " street-stall trip" + (tripsNeeded === 1 ? "" : "s") + partialHint + ". Note: incremental payback for Ramen Value Lv.1 ($40 / +$2.50 gain) is 16 bowls.";
      }
    }

    profitForm.addEventListener("input", updateProfit);
    profitForm.addEventListener("change", updateProfit);
    updateProfit();
  }
})();
