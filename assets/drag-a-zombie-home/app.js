(function () {
  "use strict";

  // 1. Mobile Navigation Toggle (click + Escape + focus return)
  var menuBtn = document.getElementById("dzh-menu-btn");
  var nav = document.getElementById("dzh-primary-nav");
  if (menuBtn && nav) {
    menuBtn.addEventListener("click", function () {
      var expanded = menuBtn.getAttribute("aria-expanded") === "true";
      menuBtn.setAttribute("aria-expanded", expanded ? "false" : "true");
      nav.classList.toggle("is-open", !expanded);
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && nav.classList.contains("is-open")) {
        nav.classList.remove("is-open");
        menuBtn.setAttribute("aria-expanded", "false");
        menuBtn.focus();
      }
    });
  }

  // Safe option matcher (08 F4: never interpolate URL params into CSS selectors)
  function setSelectSafe(selectEl, value) {
    if (!selectEl || !value) return false;
    for (var i = 0; i < selectEl.options.length; i++) {
      if (selectEl.options[i].value === value) {
        selectEl.selectedIndex = i;
        return true;
      }
    }
    return false;
  }

  // Safe copy helper (08 F1: dual fallback, never fake "Copied")
  function copyTextSafe(text, btn, defaultLabel) {
    function markSuccess() {
      btn.textContent = "Link Copied";
      window.setTimeout(function () {
        btn.textContent = defaultLabel;
      }, 2200);
    }
    function markManual() {
      btn.textContent = "Copy manually";
      var temp = document.createElement("input");
      temp.type = "text";
      temp.value = text;
      temp.setAttribute("readonly", "readonly");
      temp.style.position = "fixed";
      temp.style.left = "12px";
      temp.style.bottom = "12px";
      temp.style.zIndex = "9999";
      document.body.appendChild(temp);
      temp.focus();
      temp.select();
      window.setTimeout(function () {
        if (temp.parentNode) temp.parentNode.removeChild(temp);
        btn.textContent = defaultLabel;
      }, 3500);
    }
    function tryExecCommand() {
      var ta = document.createElement("textarea");
      try {
        ta.value = text;
        ta.setAttribute("readonly", "readonly");
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.focus();
        ta.select();
        var ok = document.execCommand("copy") === true;
        if (ok) {
          markSuccess();
        } else {
          markManual();
        }
      } catch (_err) {
        markManual();
      } finally {
        if (ta.parentNode) ta.parentNode.removeChild(ta);
      }
    }
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      try {
        var p = navigator.clipboard.writeText(text);
        if (p && typeof p.then === "function") {
          p.then(markSuccess, tryExecCommand);
          return;
        }
      } catch (_err) {
        tryExecCommand();
        return;
      }
    }
    tryExecCommand();
  }

  // 2. Filterable Database Tables (Weapons & Perks / Zones & Zombies)
  function initFilterTable(config) {
    var table = document.getElementById(config.tableId);
    if (!table) return;
    var tbody = table.querySelector("tbody");
    if (!tbody) return;
    var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr[data-row]"));
    var searchEl = document.getElementById(config.searchId);
    var filterEl = document.getElementById(config.filterId);
    var sortEl = document.getElementById(config.sortId);
    var countEl = document.getElementById(config.countId);
    var emptyEl = document.getElementById(config.emptyId);
    var resetBtn = document.getElementById(config.resetId);
    var shareBtn = document.getElementById(config.shareId);

    var params = new URLSearchParams(window.location.search);
    if (filterEl && params.has(config.paramName)) {
      setSelectSafe(filterEl, params.get(config.paramName));
    }
    if (searchEl && params.has("q")) {
      searchEl.value = params.get("q") || "";
    }
    if (sortEl && params.has("sort")) {
      setSelectSafe(sortEl, params.get("sort"));
    }

    function rowSearchText(row) {
      var cells = row.querySelectorAll("td");
      var parts = [];
      for (var i = 0; i < cells.length; i++) {
        parts.push((cells[i].textContent || "").trim());
      }
      return parts.join(" ").toLowerCase();
    }

    function syncUrl() {
      var sp = new URLSearchParams();
      if (filterEl && filterEl.value && filterEl.value !== "all") {
        sp.set(config.paramName, filterEl.value);
      }
      if (searchEl && searchEl.value.trim()) {
        sp.set("q", searchEl.value.trim());
      }
      if (sortEl && sortEl.value && sortEl.value !== "default") {
        sp.set("sort", sortEl.value);
      }
      var qs = sp.toString();
      var nextUrl = window.location.pathname + (qs ? "?" + qs : "") + window.location.hash;
      try {
        window.history.replaceState(null, "", nextUrl);
      } catch (_e) {}
    }

    function apply(shouldSync) {
      var q = searchEl ? searchEl.value.trim().toLowerCase() : "";
      var cat = filterEl ? filterEl.value : "all";
      var sortMode = sortEl ? sortEl.value : "default";

      var sorted = rows.slice();
      sorted.sort(function (a, b) {
        if (sortMode === "num-asc") {
          return Number(a.getAttribute("data-num") || 0) - Number(b.getAttribute("data-num") || 0);
        }
        if (sortMode === "num-desc") {
          return Number(b.getAttribute("data-num") || 0) - Number(a.getAttribute("data-num") || 0);
        }
        return Number(a.getAttribute("data-idx") || 0) - Number(b.getAttribute("data-idx") || 0);
      });

      var shown = 0;
      for (var i = 0; i < sorted.length; i++) {
        var r = sorted[i];
        tbody.appendChild(r);
        var matchCat = cat === "all" || r.getAttribute("data-cat") === cat;
        var matchQ = !q || rowSearchText(r).indexOf(q) !== -1;
        var visible = matchCat && matchQ;
        r.hidden = !visible;
        if (visible) shown += 1;
      }

      if (countEl) {
        countEl.textContent = "Showing " + shown + " of " + rows.length + " entries";
      }
      if (emptyEl) {
        emptyEl.hidden = shown > 0;
      }
      if (shouldSync) syncUrl();
    }

    if (searchEl) searchEl.addEventListener("input", function () { apply(true); });
    if (filterEl) filterEl.addEventListener("change", function () { apply(true); });
    if (sortEl) sortEl.addEventListener("change", function () { apply(true); });
    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        if (searchEl) searchEl.value = "";
        if (filterEl) filterEl.selectedIndex = 0;
        if (sortEl) sortEl.selectedIndex = 0;
        apply(true);
      });
    }
    if (shareBtn) {
      var origLabel = shareBtn.textContent || "Copy Share Link";
      shareBtn.addEventListener("click", function () {
        syncUrl();
        copyTextSafe(window.location.href, shareBtn, origLabel);
      });
    }

    apply(false);
  }

  initFilterTable({
    tableId: "gear-table",
    searchId: "gear-search",
    filterId: "gear-cat",
    sortId: "gear-sort",
    countId: "gear-count",
    emptyId: "gear-empty",
    resetId: "gear-reset",
    shareId: "gear-share",
    paramName: "cat"
  });

  initFilterTable({
    tableId: "zone-table",
    searchId: "zone-search",
    filterId: "zone-filter",
    sortId: "zone-sort",
    countId: "zone-count",
    emptyId: "zone-empty",
    resetId: "zone-reset",
    shareId: "zone-share",
    paramName: "zone"
  });

  // 3. Zero-Storage URL-Shareable Rebirth & Income Calculator
  var calcRoot = document.getElementById("dzh-rebirth-calc");
  if (calcRoot) {
    var incomeEl = document.getElementById("calc-income");
    var cashEl = document.getElementById("calc-cash");
    var multEl = document.getElementById("calc-mult");
    var passEl = document.getElementById("calc-pass");
    var targetEl = document.getElementById("calc-target");
    var outRate = document.getElementById("out-effective-rate");
    var outHour = document.getElementById("out-hourly-cash");
    var outEta = document.getElementById("out-target-eta");
    var outVerdict = document.getElementById("out-rebirth-verdict");
    var outMilestones = document.getElementById("calc-milestone-body");
    var calcShareBtn = document.getElementById("calc-share");
    var presetBtns = calcRoot.querySelectorAll("[data-preset]");

    var PRESETS = {
      "starter-pen": { income: 18, cash: 500, mult: "1", pass: "1", target: "40000" },
      "misty-grind": { income: 220, cash: 45000, mult: "1", pass: "1", target: "1200000" },
      "rebirth-1-ready": { income: 620, cash: 350000, mult: "1", pass: "1", target: "1200000" },
      "lv13-push": { income: 1450, cash: 800000, mult: "2", pass: "1", target: "7000000" }
    };

    var MILESTONES = [
      { name: "Dagger (First Weapon)", cost: 40000 },
      { name: "Mid Pen Slot (8 -> 9)", cost: 120000 },
      { name: "Long Dash Perk", cost: 200000 },
      { name: "Rebirth 1 Cash Target", cost: 1200000 },
      { name: "Late Pen Slot (9 -> 10)", cost: 4000000 },
      { name: "Drag 2 Zombies Perk", cost: 5000000 },
      { name: "Greatsword Weapon", cost: 7000000 },
      { name: "Rebirth 2 Cash Estimate", cost: 15000000 }
    ];

    function fmtCash(n) {
      if (n >= 1000000) return "$" + (n / 1000000).toFixed(2) + "M";
      if (n >= 1000) return "$" + Math.round(n).toLocaleString("en-US");
      return "$" + n.toFixed(1);
    }

    function fmtDuration(sec) {
      if (sec <= 0) return "Ready now";
      if (!isFinite(sec)) return "Enter income > 0";
      var totalMin = Math.ceil(sec / 60);
      if (totalMin < 60) return totalMin + " min";
      var hrs = Math.floor(totalMin / 60);
      var mins = totalMin % 60;
      if (hrs < 48) return hrs + "h " + mins + "m";
      var days = (hrs / 24).toFixed(1);
      return days + " days";
    }

    function syncCalcUrl(activePreset) {
      var sp = new URLSearchParams();
      if (activePreset) sp.set("preset", activePreset);
      sp.set("inc", String(Math.max(0, Number(incomeEl.value) || 0)));
      sp.set("cash", String(Math.max(0, Number(cashEl.value) || 0)));
      sp.set("mult", multEl.value);
      sp.set("pass", passEl.value);
      sp.set("target", targetEl.value);
      var nextUrl = window.location.pathname + "?" + sp.toString() + window.location.hash;
      try {
        window.history.replaceState(null, "", nextUrl);
      } catch (_e) {}
    }

    function recalc(shouldSync, presetKey) {
      var baseIncome = Math.max(0, Number(incomeEl.value) || 0);
      var curCash = Math.max(0, Number(cashEl.value) || 0);
      var mult = Math.max(1, Number(multEl.value) || 1);
      var pass = Math.max(1, Number(passEl.value) || 1);
      var targetCost = Math.max(0, Number(targetEl.value) || 1200000);

      var effRate = baseIncome * mult * pass;
      var hourly = effRate * 3600;
      var remaining = Math.max(0, targetCost - curCash);
      var etaSec = remaining === 0 ? 0 : (effRate > 0 ? remaining / effRate : Infinity);

      outRate.textContent = fmtCash(effRate) + "/s";
      outHour.textContent = fmtCash(hourly) + "/hr";
      outEta.textContent = fmtDuration(etaSec);

      if (remaining === 0 && effRate <= 0) {
        outVerdict.textContent = "Your current banked cash already covers the selected target. Enter your pen $/s to estimate higher milestones.";
      } else if (effRate <= 0) {
        outVerdict.textContent = "Enter your current pen $/s above to estimate milestone wait times and Rebirth 1 payback.";
      } else if (mult === 1) {
        var r1Rem = Math.max(0, 1200000 - curCash);
        var r1Sec = r1Rem === 0 ? 0 : r1Rem / effRate;
        var postRate = effRate * 2;
        outVerdict.textContent =
          (r1Rem === 0
            ? "Your banked cash already covers $1.2M Rebirth 1. "
            : "At " + fmtCash(effRate) + "/s, $1.2M Rebirth 1 takes " + fmtDuration(r1Sec) + ". ") +
          "Rebirthing immediately doubles future base earnings to " + fmtCash(postRate) +
          "/s (plus +1 pen slot and 5x XP Rush to Lv. 22), beating a $4M pen slot purchase.";
      } else {
        outVerdict.textContent =
          "With your " + (mult * pass) + "x total multiplier active (" + fmtCash(effRate) +
          "/s), focus on Lv. 13 Gate Watchers/Brawlers ($690+/s) and $7M Greatsword or $5M Drag 2 Zombies.";
      }

      if (outMilestones) {
        while (outMilestones.firstChild) outMilestones.removeChild(outMilestones.firstChild);
        for (var i = 0; i < MILESTONES.length; i++) {
          var m = MILESTONES[i];
          var rem = Math.max(0, m.cost - curCash);
          var sec = rem === 0 ? 0 : (effRate > 0 ? rem / effRate : Infinity);
          var tr = document.createElement("tr");
          var td1 = document.createElement("td");
          td1.textContent = m.name;
          var td2 = document.createElement("td");
          td2.className = "col-nowrap";
          td2.textContent = fmtCash(m.cost);
          var td3 = document.createElement("td");
          td3.className = "col-nowrap";
          td3.textContent = rem === 0 ? "$0" : fmtCash(rem);
          var td4 = document.createElement("td");
          td4.className = "col-nowrap";
          td4.textContent = fmtDuration(sec);
          tr.appendChild(td1);
          tr.appendChild(td2);
          tr.appendChild(td3);
          tr.appendChild(td4);
          outMilestones.appendChild(tr);
        }
      }

      if (shouldSync) syncCalcUrl(presetKey || "");
    }

    function hasPreset(name) {
      return Boolean(name) && Object.prototype.hasOwnProperty.call(PRESETS, name);
    }

    function applyPreset(name, shouldSync) {
      if (!hasPreset(name)) return false;
      var p = PRESETS[name];
      incomeEl.value = String(p.income);
      cashEl.value = String(p.cash);
      setSelectSafe(multEl, p.mult);
      setSelectSafe(passEl, p.pass);
      setSelectSafe(targetEl, p.target);
      recalc(shouldSync, name);
      return true;
    }

    var qp = new URLSearchParams(window.location.search);
    var loadedPreset = qp.get("preset");
    if (hasPreset(loadedPreset)) {
      applyPreset(loadedPreset, false);
    } else {
      loadedPreset = "";
    }
    if (qp.has("inc")) {
      var incV = Number(qp.get("inc"));
      if (isFinite(incV) && incV >= 0) incomeEl.value = String(incV);
    }
    if (qp.has("cash")) {
      var cashV = Number(qp.get("cash"));
      if (isFinite(cashV) && cashV >= 0) cashEl.value = String(cashV);
    }
    if (qp.has("mult")) setSelectSafe(multEl, qp.get("mult"));
    if (qp.has("pass")) setSelectSafe(passEl, qp.get("pass"));
    if (qp.has("target")) setSelectSafe(targetEl, qp.get("target"));

    for (var b = 0; b < presetBtns.length; b++) {
      presetBtns[b].addEventListener("click", function (ev) {
        var key = ev.currentTarget.getAttribute("data-preset");
        applyPreset(key, true);
      });
    }

    [incomeEl, cashEl, multEl, passEl, targetEl].forEach(function (el) {
      el.addEventListener("input", function () { recalc(true, ""); });
      el.addEventListener("change", function () { recalc(true, ""); });
    });

    if (calcShareBtn) {
      var calcOrig = calcShareBtn.textContent || "Copy Share Link";
      calcShareBtn.addEventListener("click", function () {
        syncCalcUrl("");
        copyTextSafe(window.location.href, calcShareBtn, calcOrig);
      });
    }

    recalc(false, loadedPreset || "");
  }
})();
