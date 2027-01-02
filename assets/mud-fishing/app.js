/* Mud Fishing zero-storage interactive utilities (menu, safe copy, table filters, exact rational calculator) */
(function () {
  "use strict";

  /* 1. Mobile navigation toggle with keyboard support */
  var menuBtn = document.querySelector("[data-mf-menu-btn]");
  var nav = document.getElementById("mf-primary-nav");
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

  /* 2. Safe clipboard helper (strict error fallback, never fakes Copied) */
  function copyTextSafely(text, onDone) {
    function fallbackCopy() {
      var ok = false;
      try {
        var ta = document.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "");
        ta.style.position = "fixed";
        ta.style.left = "-9999px";
        document.body.appendChild(ta);
        ta.select();
        ok = document.execCommand("copy") === true;
        document.body.removeChild(ta);
      } catch (_err) {
        ok = false;
      }
      onDone(ok);
    }

    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      try {
        var p = navigator.clipboard.writeText(text);
        if (p && typeof p.then === "function") {
          p.then(function () { onDone(true); }, function () { fallbackCopy(); });
          return;
        }
      } catch (_err) {
        fallbackCopy();
        return;
      }
    }
    fallbackCopy();
  }

  document.addEventListener("click", function (e) {
    var btn = e.target.closest("[data-copy-code]");
    if (!btn) return;
    var code = btn.getAttribute("data-copy-code") || "";
    var orig = btn.getAttribute("data-orig-label") || btn.textContent;
    btn.setAttribute("data-orig-label", orig);
    copyTextSafely(code, function (ok) {
      btn.textContent = ok ? "Copied" : "Copy manually";
      if (!ok) {
        var row = btn.closest("tr, .mf-preview-code-row");
        var codeEl = row ? row.querySelector(".mf-code-pill") : null;
        if (codeEl && window.getSelection) {
          var range = document.createRange();
          range.selectNodeContents(codeEl);
          var sel = window.getSelection();
          sel.removeAllRanges();
          sel.addRange(range);
        }
      }
      window.setTimeout(function () {
        btn.textContent = orig;
      }, 2200);
    });
  });

  /* Helper: select option safely without CSS selector injection */
  function setSelectSafe(selectEl, value) {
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

  /* 3. Searchable / filterable / sortable database tables with URL share */
  var filterRoots = document.querySelectorAll("[data-mf-filter-root]");
  filterRoots.forEach(function (root) {
    var searchEl = root.querySelector("[data-mf-search]");
    var catEl = root.querySelector("[data-mf-cat]");
    var sortEl = root.querySelector("[data-mf-sort]");
    var resetBtn = root.querySelector("[data-mf-reset]");
    var shareBtn = root.querySelector("[data-mf-share]");
    var countEl = root.querySelector("[data-mf-count]");
    var tbody = root.querySelector("tbody[data-mf-tbody]");
    var emptyRow = root.querySelector("[data-mf-empty]");
    if (!tbody) return;

    var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr[data-mf-row]"));
    var activeSlug = "";

    function rowText(tr) {
      var cells = tr.querySelectorAll("td");
      var parts = [];
      for (var i = 0; i < cells.length; i++) {
        parts.push((cells[i].textContent || "").trim());
      }
      return parts.join(" ").toLowerCase();
    }

    function applyFilter(pushUrl) {
      var q = searchEl ? (searchEl.value || "").trim().toLowerCase() : "";
      var cat = catEl ? (catEl.value || "all") : "all";
      var sortMode = sortEl ? (sortEl.value || "default") : "default";

      var sorted = rows.slice().sort(function (a, b) {
        if (sortMode === "cost-asc") {
          return Number(a.getAttribute("data-num") || 0) - Number(b.getAttribute("data-num") || 0);
        }
        if (sortMode === "cost-desc") {
          return Number(b.getAttribute("data-num") || 0) - Number(a.getAttribute("data-num") || 0);
        }
        if (sortMode === "name-asc") {
          return (a.getAttribute("data-name") || "").localeCompare(b.getAttribute("data-name") || "");
        }
        return Number(a.getAttribute("data-order") || 0) - Number(b.getAttribute("data-order") || 0);
      });

      var shown = 0;
      sorted.forEach(function (tr) {
        tbody.appendChild(tr);
        var matchSlug = !activeSlug || tr.getAttribute("data-slug") === activeSlug;
        var matchCat = cat === "all" || tr.getAttribute("data-cat") === cat;
        var matchQ = !q || rowText(tr).indexOf(q) !== -1;
        var vis = matchSlug && matchCat && matchQ;
        tr.hidden = !vis;
        if (vis) shown++;
      });

      if (emptyRow) {
        tbody.appendChild(emptyRow);
        emptyRow.hidden = shown > 0;
      }
      if (countEl) {
        countEl.textContent = "Showing " + shown + " of " + rows.length + " entries";
      }

      if (pushUrl && window.history && window.history.replaceState) {
        var params = new URLSearchParams();
        if (cat && cat !== "all") params.set("cat", cat);
        if (q) params.set("q", q);
        if (sortMode && sortMode !== "default") params.set("sort", sortMode);
        if (activeSlug) params.set("item", activeSlug);
        var qs = params.toString();
        var nextUrl = window.location.pathname + (qs ? "?" + qs : "") + window.location.hash;
        window.history.replaceState(null, "", nextUrl);
      }
    }

    /* Read initial URL query params safely */
    var initParams = new URLSearchParams(window.location.search);
    var pCat = initParams.get("cat");
    var pQ = initParams.get("q");
    var pSort = initParams.get("sort");
    var pItem = initParams.get("item");
    if (pCat) setSelectSafe(catEl, pCat);
    if (pSort) setSelectSafe(sortEl, pSort);
    if (pQ && searchEl) searchEl.value = pQ.slice(0, 80);
    if (pItem && /^[a-z0-9-]+$/.test(pItem)) {
      var exists = rows.some(function (r) { return r.getAttribute("data-slug") === pItem; });
      if (exists) activeSlug = pItem;
    }

    if (searchEl) {
      searchEl.addEventListener("input", function () {
        activeSlug = "";
        applyFilter(true);
      });
    }
    if (catEl) {
      catEl.addEventListener("change", function () { applyFilter(true); });
    }
    if (sortEl) {
      sortEl.addEventListener("change", function () { applyFilter(true); });
    }
    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        activeSlug = "";
        if (searchEl) searchEl.value = "";
        if (catEl) catEl.value = "all";
        if (sortEl) sortEl.value = "default";
        applyFilter(true);
      });
    }
    if (shareBtn) {
      shareBtn.addEventListener("click", function () {
        applyFilter(true);
        var orig = shareBtn.getAttribute("data-orig-label") || shareBtn.textContent;
        shareBtn.setAttribute("data-orig-label", orig);
        copyTextSafely(window.location.href, function (ok) {
          shareBtn.textContent = ok ? "Link copied" : "Copy URL from bar";
          window.setTimeout(function () { shareBtn.textContent = orig; }, 2200);
        });
      });
    }

    /* Unlock filtered row when hash targets it */
    function unlockHashTarget() {
      var hash = window.location.hash ? window.location.hash.slice(1) : "";
      if (!hash) return;
      var target = document.getElementById(hash);
      if (target && target.hasAttribute("data-mf-row") && target.hidden) {
        activeSlug = "";
        if (searchEl) searchEl.value = "";
        if (catEl) catEl.value = "all";
        applyFilter(false);
        target.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    }
    window.addEventListener("hashchange", unlockHashTarget);
    applyFilter(false);
    unlockHashTarget();
  });

  /* 4. Zero-storage exact rational Aquarium Income & Zone Unlock Calculator */
  var calcRoot = document.getElementById("mf-income-calculator");
  if (calcRoot) {
    var dpsInput = document.getElementById("mf-dps");
    var bankInput = document.getElementById("mf-bank");
    var friendInput = document.getElementById("mf-friend");
    var zoneSelect = document.getElementById("mf-zone");
    var chkRelease = document.getElementById("mf-chk-release");
    var chkX2Cash = document.getElementById("mf-chk-x2cash");
    var chkVip = document.getElementById("mf-chk-vip");
    var shareCalcBtn = document.getElementById("mf-calc-share");
    var presetBtns = calcRoot.querySelectorAll("[data-calc-preset]");

    var outEffDps = document.getElementById("mf-out-dps");
    var outMin = document.getElementById("mf-out-min");
    var out30m = document.getElementById("mf-out-30m");
    var outHour = document.getElementById("mf-out-hour");
    var out8h = document.getElementById("mf-out-8h");
    var outReleaseGain = document.getElementById("mf-out-release-gain");
    var outMult = document.getElementById("mf-out-mult");
    var outEta = document.getElementById("mf-out-eta");
    var outZoneTable = document.getElementById("mf-zone-eta-body");

    var ZONES = [
      { id: "sunset-canyon", name: "Sunset Canyon", cost: 10000n },
      { id: "frozen-tundra", name: "Frozen Tundra", cost: 50000n },
      { id: "misty-swamp", name: "Misty Swamp", cost: 20000000n },
      { id: "candy-valley", name: "Candy Valley", cost: 150000000n },
      { id: "cosmic-abyss", name: "Cosmic Abyss", cost: 1000000000n }
    ];

    var PRESETS = {
      starter: { dps: 10, bank: 400, friend: 0, release: 0, x2cash: 0, vip: 0, zone: "sunset-canyon" },
      early: { dps: 320, bank: 4200, friend: 0, release: 1, x2cash: 0, vip: 0, zone: "frozen-tundra" },
      mid: { dps: 5000, bank: 25000, friend: 10, release: 1, x2cash: 1, vip: 0, zone: "misty-swamp" },
      mythical: { dps: 6100000, bank: 10000000, friend: 0, release: 1, x2cash: 1, vip: 1, zone: "cosmic-abyss" },
      x2cash: { dps: 320, bank: 0, friend: 0, release: 0, x2cash: 1, vip: 0, zone: "frozen-tundra" },
      vip: { dps: 320, bank: 0, friend: 0, release: 0, x2cash: 0, vip: 1, zone: "frozen-tundra" }
    };

    function clampInt(val, min, max, fallback) {
      var n = parseInt(String(val || "").replace(/[^0-9]/g, ""), 10);
      if (isNaN(n)) return fallback;
      if (n < min) return min;
      if (n > max) return max;
      return n;
    }

    function fmtCash(bigVal) {
      if (bigVal < 0n) bigVal = 0n;
      var s = bigVal.toString();
      if (bigVal >= 1000000000n) {
        var bScaled = (bigVal + 5000000n) / 10000000n;
        var whole = bScaled / 100n;
        var frac = bScaled % 100n;
        return "$" + whole.toString() + "." + String(frac).padStart(2, "0") + "B";
      }
      if (bigVal >= 10000000n) {
        var mScaled = (bigVal + 5000n) / 10000n;
        var wm = mScaled / 100n;
        var fm = mScaled % 100n;
        return "$" + wm.toString() + "." + String(fm).padStart(2, "0") + "M";
      }
      return "$" + s.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
    }

    function fmtDuration(secondsBig) {
      if (secondsBig <= 0n) return "Unlocked now";
      if (secondsBig > 315360000n) return ">10y (3,650d+)";
      var total = Number(secondsBig);
      var days = Math.floor(total / 86400);
      var hrs = Math.floor((total % 86400) / 3600);
      var mins = Math.floor((total % 3600) / 60);
      var secs = total % 60;
      if (days > 0) return days + "d " + hrs + "h " + mins + "m " + secs + "s";
      if (hrs > 0) return hrs + "h " + mins + "m " + secs + "s";
      if (mins > 0) return mins + "m " + secs + "s";
      return secs + "s";
    }

    /* Exact piecewise ETA: RELEASE 2x Cash applies ONLY for the first 1,800 seconds (30 min),
       then reverts to permanent multipliers (baseNum / baseDen). */
    function calcPiecewiseEta(rem, baseNum, baseDen, effNum, effDen, useRel) {
      if (rem <= 0n) return 0n;
      if (!useRel) {
        return baseNum > 0n ? ((rem * baseDen + baseNum - 1n) / baseNum) : 0n;
      }
      /* Check if target is reached within the 30-minute (1,800s) RELEASE window */
      if (rem * effDen <= effNum * 1800n) {
        return effNum > 0n ? ((rem * effDen + effNum - 1n) / effNum) : 0n;
      }
      /* effDen === baseDen here; subtract exact rational 30m earnings */
      var remAfterScaled = rem * baseDen - effNum * 1800n;
      var postSec = baseNum > 0n ? ((remAfterScaled + baseNum - 1n) / baseNum) : 0n;
      return 1800n + postSec;
    }

    function compute(pushUrl) {
      var dpsNum = clampInt(dpsInput.value, 1, 1000000000, 10);
      var bankNum = clampInt(bankInput.value, 0, 1000000000000, 0);
      var friendPct = clampInt(friendInput.value, 0, 100, 0);
      var useRel = chkRelease.checked ? 1 : 0;
      var useX2 = chkX2Cash.checked ? 1 : 0;
      var useVip = chkVip.checked ? 1 : 0;

      /* Exact BigInt rational arithmetic (zero IEEE-754 drift):
         permanent = (useX2 ? 2 : 1) * (useVip ? 3/2 : 1) * (100 + friendPct)/100
         active 30m = permanent * (useRel ? 2 : 1) */
      var baseNum = BigInt(dpsNum) * (useX2 ? 2n : 1n) * (useVip ? 3n : 1n) * BigInt(100 + friendPct);
      var baseDen = (useVip ? 2n : 1n) * 100n;

      var effNum = baseNum * (useRel ? 2n : 1n);
      var effDen = baseDen;

      var effDpsFloor = effNum / effDen;
      var perMin = (effNum * 60n) / effDen;
      var per30m = (effNum * 1800n) / effDen;
      /* 1-Hour active: first 30m with RELEASE (if toggled) + second 30m at permanent rate */
      var perHour = useRel ? ((effNum * 1800n + baseNum * 1800n) / baseDen) : ((baseNum * 3600n) / baseDen);
      var per8h = (baseNum * 28800n) / baseDen;
      /* Extra net cash from popping RELEASE (30m 2x on top of permanent multipliers) */
      var releaseExtra = (baseNum * 1800n) / baseDen;

      var multPct = ((useX2 ? 2n : 1n) * (useVip ? 3n : 1n) * BigInt(100 + friendPct) * (useRel ? 2n : 1n) * 100n) / effDen;
      var multWhole = multPct / 100n;
      var multFrac = multPct % 100n;

      outEffDps.textContent = fmtCash(effDpsFloor) + "/s";
      outMin.textContent = fmtCash(perMin);
      out30m.textContent = fmtCash(per30m);
      outHour.textContent = fmtCash(perHour);
      out8h.textContent = fmtCash(per8h);
      outReleaseGain.textContent = "+" + fmtCash(releaseExtra);
      outMult.textContent = multWhole.toString() + "." + String(multFrac).padStart(2, "0") + "x";

      var targetId = zoneSelect.value;
      var targetZone = ZONES[0];
      for (var z = 0; z < ZONES.length; z++) {
        if (ZONES[z].id === targetId) {
          targetZone = ZONES[z];
          break;
        }
      }

      var bankBig = BigInt(bankNum);
      var rem = targetZone.cost > bankBig ? targetZone.cost - bankBig : 0n;
      var etaSec = calcPiecewiseEta(rem, baseNum, baseDen, effNum, effDen, useRel);
      outEta.textContent = fmtDuration(etaSec) + " (" + targetZone.name + ")";

      if (outZoneTable) {
        outZoneTable.textContent = "";
        ZONES.forEach(function (zn) {
          var tr = document.createElement("tr");
          var need = zn.cost > bankBig ? zn.cost - bankBig : 0n;
          var secBase = calcPiecewiseEta(need, baseNum, baseDen, baseNum, baseDen, 0);
          var secEff = calcPiecewiseEta(need, baseNum, baseDen, effNum, effDen, useRel);

          var td1 = document.createElement("td");
          td1.textContent = zn.name;
          var td2 = document.createElement("td");
          td2.className = "col-nowrap";
          td2.textContent = fmtCash(zn.cost);
          var td3 = document.createElement("td");
          td3.className = "col-nowrap";
          td3.textContent = fmtDuration(secBase);
          var td4 = document.createElement("td");
          td4.className = "col-nowrap";
          td4.textContent = fmtDuration(secEff);
          tr.appendChild(td1);
          tr.appendChild(td2);
          tr.appendChild(td3);
          tr.appendChild(td4);
          outZoneTable.appendChild(tr);
        });
      }

      if (pushUrl && window.history && window.history.replaceState) {
        var qp = new URLSearchParams();
        qp.set("dps", String(dpsNum));
        if (bankNum > 0) qp.set("bank", String(bankNum));
        if (friendPct > 0) qp.set("friend", String(friendPct));
        if (useRel) qp.set("release", "1");
        if (useX2) qp.set("x2cash", "1");
        if (useVip) qp.set("vip", "1");
        qp.set("zone", targetZone.id);
        window.history.replaceState(null, "", window.location.pathname + "?" + qp.toString() + window.location.hash);
      }
    }

    function applyPreset(name, pushUrl) {
      var p = PRESETS[name];
      if (!p) return;
      dpsInput.value = String(p.dps);
      bankInput.value = String(p.bank);
      friendInput.value = String(p.friend);
      chkRelease.checked = Boolean(p.release);
      chkX2Cash.checked = Boolean(p.x2cash);
      chkVip.checked = Boolean(p.vip);
      setSelectSafe(zoneSelect, p.zone);
      presetBtns.forEach(function (b) {
        b.setAttribute("aria-pressed", b.getAttribute("data-calc-preset") === name ? "true" : "false");
      });
      compute(pushUrl);
    }

    /* Parse initial query params safely */
    var cp = new URLSearchParams(window.location.search);
    var initPreset = cp.get("preset");
    if (initPreset && Object.prototype.hasOwnProperty.call(PRESETS, initPreset)) {
      applyPreset(initPreset, false);
    } else {
      if (cp.has("dps")) dpsInput.value = String(clampInt(cp.get("dps"), 1, 1000000000, 320));
      if (cp.has("bank")) bankInput.value = String(clampInt(cp.get("bank"), 0, 1000000000000, 0));
      if (cp.has("friend")) friendInput.value = String(clampInt(cp.get("friend"), 0, 100, 0));
      if (cp.has("release")) chkRelease.checked = cp.get("release") === "1";
      if (cp.has("x2cash")) chkX2Cash.checked = cp.get("x2cash") === "1";
      if (cp.has("vip")) chkVip.checked = cp.get("vip") === "1";
      if (cp.has("zone")) setSelectSafe(zoneSelect, cp.get("zone"));
      compute(false);
    }

    [dpsInput, bankInput, friendInput].forEach(function (el) {
      el.addEventListener("input", function () { compute(true); });
    });
    [zoneSelect, chkRelease, chkX2Cash, chkVip].forEach(function (el) {
      el.addEventListener("change", function () { compute(true); });
    });
    presetBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        applyPreset(btn.getAttribute("data-calc-preset"), true);
      });
    });
    if (shareCalcBtn) {
      shareCalcBtn.addEventListener("click", function () {
        compute(true);
        var orig = shareCalcBtn.getAttribute("data-orig-label") || shareCalcBtn.textContent;
        shareCalcBtn.setAttribute("data-orig-label", orig);
        copyTextSafely(window.location.href, function (ok) {
          shareCalcBtn.textContent = ok ? "Share link copied" : "Copy URL from bar";
          window.setTimeout(function () { shareCalcBtn.textContent = orig; }, 2200);
        });
      });
    }
  }
})();
