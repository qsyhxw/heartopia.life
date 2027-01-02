/* Pull a Seed — Zero-dependency interactive client helpers (exact BigInt rational math) */
(function () {
  "use strict";

  /* 1. Exact rational BigInt speed math (no IEEE-754 truncation drift, 03 §8 v3.56) */
  function clampBaseMinutes(raw) {
    var s = String(raw == null ? "" : raw).trim();
    if (!/^\d+$/.test(s)) return 60n;
    var n = BigInt(s);
    if (n < 1n) return 1n;
    if (n > 10080n) return 10080n;
    return n;
  }

  function calcEffectiveSeconds(baseMinutesBig, multNumBig, multDenBig) {
    // baseMinutes * 60 * den / num, rounded half-up via pure BigInt integer division
    var totalSecNum = baseMinutesBig * 60n * multDenBig;
    var half = multNumBig / 2n;
    return (totalSecNum + half) / multNumBig;
  }

  function formatDurationSeconds(secBig) {
    if (secBig < 60n) {
      return secBig.toString() + "s";
    }
    var mins = secBig / 60n;
    var remSec = secBig % 60n;
    if (mins < 60n) {
      return remSec > 0n ? mins.toString() + "m " + remSec.toString() + "s" : mins.toString() + "m";
    }
    var hrs = mins / 60n;
    var remMin = mins % 60n;
    return remMin > 0n ? hrs.toString() + "h " + remMin.toString() + "m" : hrs.toString() + "h";
  }

  function computeMultiplierFraction(opts) {
    // opts: { activeBucketMult: 1|5|40|70|100, hasGreenThumb: bool, hasSprinkler: bool, afkSprinklerMult?: 1|5|15|35 }
    // Official rules: Green Thumb = +25% (5/4). Manual water = 5x. Buckets replace manual water (40x/70x/100x).
    // Sprinklers provide permanent offline watering (5x Sprinkler, 15x Gold Sprinkler, 35x Diamond Sprinkler).
    var afkBase = opts.afkSprinklerMult != null ? Number(opts.afkSprinklerMult) : (opts.hasSprinkler ? 5 : 1);
    if (!afkBase || afkBase < 1) afkBase = 1;
    var activeBase = Number(opts.activeBucketMult || 5);
    if (afkBase > activeBase) activeBase = afkBase;
    var activeNum = BigInt(activeBase);
    var activeDen = 1n;
    var afkNum = BigInt(afkBase);
    var afkDen = 1n;
    if (opts.hasGreenThumb) {
      activeNum *= 5n;
      activeDen *= 4n;
      afkNum *= 5n;
      afkDen *= 4n;
    }
    return {
      activeNum: activeNum,
      activeDen: activeDen,
      afkNum: afkNum,
      afkDen: afkDen
    };
  }

  function formatMultRatio(numBig, denBig) {
    var hundredths = (numBig * 100n) / denBig;
    var whole = hundredths / 100n;
    var frac = hundredths % 100n;
    if (frac === 0n) return whole.toString() + "x";
    var fracStr = frac.toString().padStart(2, "0").replace(/0+$/, "");
    return whole.toString() + "." + fracStr + "x";
  }

  if (typeof window !== "undefined") {
    window.__PAS_MATH__ = {
      clampBaseMinutes: clampBaseMinutes,
      calcEffectiveSeconds: calcEffectiveSeconds,
      formatDurationSeconds: formatDurationSeconds,
      computeMultiplierFraction: computeMultiplierFraction,
      formatMultRatio: formatMultRatio
    };
  }

  /* 2. Mobile navigation menu toggle + Escape support */
  function initNav() {
    var btn = document.querySelector("[data-nav-toggle]");
    var menu = document.querySelector("[data-nav-menu]");
    if (!btn || !menu) return;
    btn.addEventListener("click", function () {
      var open = menu.classList.toggle("is-open");
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && menu.classList.contains("is-open")) {
        menu.classList.remove("is-open");
        btn.setAttribute("aria-expanded", "false");
        btn.focus();
      }
    });
  }

  /* 3. Safe clipboard copy with sync/async fallback & strict execCommand boolean check (08 F1 v3.43) */
  function selectElementText(el) {
    if (!el || !window.getSelection) return;
    try {
      var range = document.createRange();
      range.selectNodeContents(el);
      var sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
    } catch (_) {
      /* ignore selection errors */
    }
  }

  function legacyCopy(text) {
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
    } catch (_) {
      ok = false;
    }
    document.body.removeChild(ta);
    return ok;
  }

  function initCopyButtons() {
    var buttons = document.querySelectorAll("[data-copy-code]");
    buttons.forEach(function (btn) {
      var defaultLabel = btn.textContent;
      btn.addEventListener("click", function () {
        var code = btn.getAttribute("data-copy-code") || "";
        var targetId = btn.getAttribute("data-copy-target");
        var codeEl = targetId ? document.getElementById(targetId) : null;

        function markCopied() {
          btn.textContent = "Copied";
          btn.classList.add("is-copied");
          setTimeout(function () {
            btn.textContent = defaultLabel;
            btn.classList.remove("is-copied");
          }, 1800);
        }

        function markManual() {
          if (codeEl) selectElementText(codeEl);
          btn.textContent = "Copy manually";
          btn.classList.remove("is-copied");
          setTimeout(function () {
            btn.textContent = defaultLabel;
          }, 2600);
        }

        var usedAsync = false;
        try {
          if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
            var p = navigator.clipboard.writeText(code);
            if (p && typeof p.then === "function") {
              usedAsync = true;
              p.then(markCopied).catch(function () {
                if (legacyCopy(code)) markCopied();
                else markManual();
              });
            }
          }
        } catch (_) {
          usedAsync = false;
        }
        if (!usedAsync) {
          if (legacyCopy(code)) markCopied();
          else markManual();
        }
      });
    });
  }

  /* 4. Hub Hero Quick Growth Speed Checker */
  function initHubSpeedChecker() {
    var minInput = document.getElementById("pas-hub-minutes");
    var modeSelect = document.getElementById("pas-hub-mode");
    var outEl = document.getElementById("pas-hub-speed-out");
    if (!minInput || !modeSelect || !outEl) return;

    var modes = {
      "f2p-afk": { label: "Offline F2P (1x)", num: 1n, den: 1n },
      "f2p-water": { label: "Free Manual Watering (5x)", num: 5n, den: 1n },
      "sprinkler-afk": { label: "Sprinkler Offline (5x)", num: 5n, den: 1n },
      "sprinkler-gt": { label: "Sprinkler + Green Thumb (6.25x)", num: 25n, den: 4n },
      "gold-sprinkler-afk": { label: "Gold Sprinkler Offline (15x)", num: 15n, den: 1n },
      "gold-sprinkler-gt": { label: "Gold Sprinkler + Green Thumb (18.75x)", num: 75n, den: 4n },
      "diamond-sprinkler-afk": { label: "Diamond Sprinkler Offline (35x)", num: 35n, den: 1n },
      "diamond-sprinkler-gt": { label: "Diamond Sprinkler + Green Thumb (43.75x)", num: 175n, den: 4n },
      "gold-bucket": { label: "Gold Bucket Active (40x)", num: 40n, den: 1n },
      "gold-gt": { label: "Gold Bucket + Green Thumb (50x)", num: 50n, den: 1n },
      "diamond-bucket": { label: "Diamond Bucket Active (70x)", num: 70n, den: 1n },
      "rainbow-bucket": { label: "Rainbow Bucket Active (100x)", num: 100n, den: 1n },
      "rainbow-gt": { label: "Rainbow Bucket + Green Thumb (125x)", num: 125n, den: 1n }
    };

    function update() {
      var mins = clampBaseMinutes(minInput.value);
      var key = Object.prototype.hasOwnProperty.call(modes, modeSelect.value) ? modeSelect.value : "f2p-water";
      var m = modes[key];
      var sec = calcEffectiveSeconds(mins, m.num, m.den);
      var multText = formatMultRatio(m.num, m.den);
      outEl.textContent = "";
      var strong1 = document.createElement("strong");
      strong1.textContent = formatDurationSeconds(sec);
      outEl.appendChild(document.createTextNode("Effective time: "));
      outEl.appendChild(strong1);
      outEl.appendChild(document.createTextNode(" (" + multText + " vs. " + mins.toString() + "m base growth)"));
    }

    minInput.addEventListener("input", update);
    modeSelect.addEventListener("change", update);
    update();
  }

  /* 5. Game Passes Database Filter + Safe URL Query Params + Robux Budget Planner */
  function initPassesDatabase() {
    var table = document.getElementById("pas-passes-table");
    if (!table) return;
    var tbody = table.querySelector("tbody");
    var searchInput = document.getElementById("pas-pass-search");
    var catSelect = document.getElementById("pas-pass-category");
    var sortSelect = document.getElementById("pas-pass-sort");
    var countEl = document.getElementById("pas-pass-count");
    var emptyRow = document.getElementById("pas-pass-empty");
    var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr[data-pass-row]"));

    // Safely apply ?category= by iterating select.options (no CSS attribute selector injection, v3.106)
    try {
      var params = new URLSearchParams(window.location.search);
      var reqCat = params.get("category");
      if (reqCat && catSelect) {
        for (var i = 0; i < catSelect.options.length; i++) {
          if (catSelect.options[i].value === reqCat) {
            catSelect.selectedIndex = i;
            break;
          }
        }
      }
      var reqQ = params.get("q");
      if (reqQ && searchInput) {
        searchInput.value = reqQ;
      }
    } catch (_) {
      /* ignore malformed URL params */
    }

    function applyFilterAndSort() {
      var q = searchInput ? searchInput.value.trim().toLowerCase() : "";
      var cat = catSelect ? catSelect.value : "all";
      var sortBy = sortSelect ? sortSelect.value : "price-asc";

      rows.sort(function (a, b) {
        var pa = parseInt(a.getAttribute("data-price") || "0", 10);
        var pb = parseInt(b.getAttribute("data-price") || "0", 10);
        var ta = parseInt(a.getAttribute("data-tier-rank") || "9", 10);
        var tb = parseInt(b.getAttribute("data-tier-rank") || "9", 10);
        var na = (a.getAttribute("data-name") || "").toLowerCase();
        var nb = (b.getAttribute("data-name") || "").toLowerCase();
        if (sortBy === "price-desc") return pb - pa || na.localeCompare(nb);
        if (sortBy === "tier-asc") return ta - tb || pa - pb;
        return pa - pb || na.localeCompare(nb);
      });

      var visible = 0;
      rows.forEach(function (row) {
        tbody.appendChild(row);
        var rowCat = row.getAttribute("data-category") || "";
        // Join cells with spaces so adjacent columns never stick together (08 F4)
        var text = Array.prototype.map.call(row.cells, function (c) {
          return (c.textContent || "").trim();
        }).join(" ").toLowerCase();
        var matchCat = cat === "all" || rowCat === cat;
        var matchQ = !q || text.indexOf(q) !== -1;
        var show = matchCat && matchQ;
        row.hidden = !show;
        if (show) visible += 1;
      });

      if (emptyRow) {
        tbody.appendChild(emptyRow);
        emptyRow.hidden = visible > 0;
      }
      if (countEl) {
        countEl.textContent = "Showing " + visible + " of " + rows.length + " official game passes";
      }
    }

    if (searchInput) searchInput.addEventListener("input", applyFilterAndSort);
    if (catSelect) catSelect.addEventListener("change", applyFilterAndSort);
    if (sortSelect) sortSelect.addEventListener("change", applyFilterAndSort);
    applyFilterAndSort();

    // Auto-unlock hidden target row when navigating via hash anchor (03 §8 v3.41)
    function unlockHashTarget() {
      var h = window.location.hash;
      if (!h || h.length < 2) return;
      var target = document.getElementById(h.slice(1));
      if (target && target.hasAttribute("data-pass-row") && target.hidden) {
        if (searchInput) searchInput.value = "";
        if (catSelect) catSelect.value = "all";
        applyFilterAndSort();
        target.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    }
    window.addEventListener("hashchange", unlockHashTarget);
    unlockHashTarget();
  }

  /* 6. Interactive Robux Budget & Bucket Overlap Planner */
  function initBudgetPlanner() {
    var box = document.getElementById("pas-planner-widget");
    if (!box) return;
    var checks = Array.prototype.slice.call(box.querySelectorAll("input[type='checkbox'][data-pass-id]"));
    var minutesEl = document.getElementById("pas-planner-minutes");
    var costOut = document.getElementById("pas-out-robux");
    var activeOut = document.getElementById("pas-out-active");
    var afkOut = document.getElementById("pas-out-afk");
    var warnOut = document.getElementById("pas-out-warn");
    var clearBtn = document.getElementById("pas-planner-clear");

    function recalc() {
      var totalRobux = 0;
      var buckets = [];
      var sprinklers = [];
      var hasGreenThumb = false;
      checks.forEach(function (cb) {
        if (!cb.checked) return;
        var price = parseInt(cb.getAttribute("data-price") || "0", 10);
        totalRobux += price;
        var pid = cb.getAttribute("data-pass-id");
        if (pid === "green-thumb") hasGreenThumb = true;
        var bMult = parseInt(cb.getAttribute("data-bucket-mult") || "0", 10);
        if (bMult > 0) {
          buckets.push({ name: cb.getAttribute("data-name") || pid, mult: bMult, price: price });
        }
        var sMult = parseInt(cb.getAttribute("data-sprinkler-mult") || "0", 10);
        if (sMult > 0) {
          sprinklers.push({ name: cb.getAttribute("data-name") || pid, mult: sMult, price: price });
        }
      });

      var bestBucket = 5;
      buckets.forEach(function (b) {
        if (b.mult > bestBucket) bestBucket = b.mult;
      });
      var bestSprinkler = 1;
      sprinklers.forEach(function (s) {
        if (s.mult > bestSprinkler) bestSprinkler = s.mult;
      });
      var fr = computeMultiplierFraction({
        activeBucketMult: bestBucket,
        hasGreenThumb: hasGreenThumb,
        afkSprinklerMult: bestSprinkler
      });
      var baseMins = clampBaseMinutes(minutesEl ? minutesEl.value : "60");
      var activeSec = calcEffectiveSeconds(baseMins, fr.activeNum, fr.activeDen);
      var afkSec = calcEffectiveSeconds(baseMins, fr.afkNum, fr.afkDen);

      if (costOut) costOut.textContent = "R$" + totalRobux.toLocaleString("en-US");
      if (activeOut) activeOut.textContent = formatMultRatio(fr.activeNum, fr.activeDen) + " (" + formatDurationSeconds(activeSec) + ")";
      if (afkOut) afkOut.textContent = formatMultRatio(fr.afkNum, fr.afkDen) + " (" + formatDurationSeconds(afkSec) + ")";

      if (warnOut) {
        var warns = [];
        if (buckets.length > 1) {
          buckets.sort(function (a, b) { return b.mult - a.mult; });
          var extraBucketR = buckets.slice(1).reduce(function (s, b) { return s + b.price; }, 0);
          warns.push("Bucket overlap warning: You only water with one bucket at a time. Keeping only " + buckets[0].name + " (" + buckets[0].mult + "x) saves R$" + extraBucketR.toLocaleString("en-US") + ".");
        }
        if (sprinklers.length > 1) {
          sprinklers.sort(function (a, b) { return b.mult - a.mult; });
          var extraSprinklerR = sprinklers.slice(1).reduce(function (s, b) { return s + b.price; }, 0);
          warns.push("Sprinkler overlap warning: Higher Sprinklers replace lower offline rates in our model. Buying only " + sprinklers[0].name + " (" + sprinklers[0].mult + "x AFK) saves R$" + extraSprinklerR.toLocaleString("en-US") + ".");
        }
        if (warns.length > 0) {
          warnOut.hidden = false;
          warnOut.textContent = warns.join(" ");
        } else {
          warnOut.hidden = true;
          warnOut.textContent = "";
        }
      }
    }

    checks.forEach(function (cb) {
      cb.addEventListener("change", recalc);
    });
    if (minutesEl) minutesEl.addEventListener("input", recalc);
    if (clearBtn) {
      clearBtn.addEventListener("click", function () {
        checks.forEach(function (cb) { cb.checked = false; });
        recalc();
      });
    }
    recalc();
  }

  document.addEventListener("DOMContentLoaded", function () {
    initNav();
    initCopyButtons();
    initHubSpeedChecker();
    initPassesDatabase();
    initBudgetPlanner();
  });
})();
