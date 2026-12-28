(function () {
  "use strict";

  /* ==================== EXACT BIGINT / INTEGER MATH ENGINE (03 §8) ==================== */
  var DEFAULT_PASS_CATALOG = {
    "2x-money": { price: 199n, bonusPct: 100n, multNum: 2n, multDen: 1n, control: false },
    "head-teacher": { price: 249n, bonusPct: 0n, multNum: 1n, multDen: 1n, control: true },
    "megaphone": { price: 149n, bonusPct: 0n, multNum: 1n, multDen: 1n, control: true },
    "vip-principal": { price: 299n, bonusPct: 20n, multNum: 6n, multDen: 5n, control: false },
    "brain-o-meter": { price: 99n, bonusPct: 0n, multNum: 1n, multDen: 1n, control: false }
  };

  function readCatalogFromInputs(inputs) {
    var cat = {};
    for (var i = 0; i < inputs.length; i++) {
      var el = inputs[i];
      var slug = el.getAttribute("data-wb-pass") || el.getAttribute("data-plan-pass") || "";
      if (!slug) continue;
      cat[slug] = {
        price: BigInt(el.getAttribute("data-price") || "0"),
        bonusPct: BigInt(el.getAttribute("data-bonus-pct") || "0"),
        multNum: BigInt(el.getAttribute("data-mult-num") || "1"),
        multDen: BigInt(el.getAttribute("data-mult-den") || "1"),
        control: el.getAttribute("data-control") === "1"
      };
    }
    return cat;
  }

  function clampBaseIncome(raw) {
    var s = String(raw == null ? "" : raw).trim();
    if (!/^\d+$/.test(s)) return 100n;
    var v = BigInt(s);
    if (v < 1n) return 1n;
    if (v > 10000000n) return 10000000n;
    return v;
  }

  function formatFixed2(scaledInt) {
    var neg = scaledInt < 0n;
    var abs = neg ? -scaledInt : scaledInt;
    var whole = abs / 100n;
    var frac = abs % 100n;
    var fracStr = frac < 10n ? "0" + frac.toString() : frac.toString();
    return (neg ? "-" : "") + whole.toString() + "." + fracStr;
  }

  function formatWithCommas(n) {
    var s = n.toString();
    var out = "";
    var len = s.length;
    for (var i = 0; i < len; i++) {
      if (i > 0 && (len - i) % 3 === 0) out += ",";
      out += s[i];
    }
    return out;
  }

  /* Exact rational evaluation for selected Build A School passes (accepts dynamic catalog) */
  function evaluateSelection(slugs, baseIncomeRaw, customCatalog) {
    var catalog = customCatalog || DEFAULT_PASS_CATALOG;
    var seen = {};
    var unique = [];
    for (var i = 0; i < slugs.length; i++) {
      var slug = String(slugs[i] || "");
      if (Object.prototype.hasOwnProperty.call(catalog, slug) && !seen[slug]) {
        seen[slug] = true;
        unique.push(slug);
      }
    }

    var totalRobux = 0n;
    var addPct = 100n;
    var mulNum = 1n;
    var mulDen = 1n;
    var controlCount = 0;

    for (var j = 0; j < unique.length; j++) {
      var p = catalog[unique[j]];
      totalRobux += p.price;
      addPct += p.bonusPct;
      mulNum *= p.multNum;
      mulDen *= p.multDen;
      if (p.control) controlCount += 1;
    }

    // Additive scenario scaled by 100 (e.g., 220 => 2.20x)
    var addMultScaled = addPct;
    // Multiplicative scenario scaled by 100 (exact integer half-up)
    var mulMultScaled = (mulNum * 200n + mulDen) / (2n * mulDen);

    var base = clampBaseIncome(baseIncomeRaw);
    var addIncomePerSec = (base * addPct * 2n + 100n) / 200n;
    var mulIncomePerSec = (base * mulNum * 2n + mulDen) / (2n * mulDen);

    var addBonusPct = addPct - 100n;
    var bonusPer100R = 0n;
    if (totalRobux > 0n && addBonusPct > 0n) {
      bonusPer100R = (addBonusPct * 20000n + totalRobux) / (2n * totalRobux);
    }

    return {
      selected: unique,
      totalRobux: totalRobux,
      addMultText: formatFixed2(addMultScaled) + "x",
      mulMultText: formatFixed2(mulMultScaled) + "x",
      sameModel: addMultScaled === mulMultScaled,
      addIncomePerSec: addIncomePerSec,
      mulIncomePerSec: mulIncomePerSec,
      bonusPer100RText: "+" + formatFixed2(bonusPer100R) + "% / 100 R$",
      hasControlOverlap: controlCount >= 2
    };
  }

  window.__BAS_MATH__ = {
    PASS_CATALOG: DEFAULT_PASS_CATALOG,
    readCatalogFromInputs: readCatalogFromInputs,
    clampBaseIncome: clampBaseIncome,
    formatFixed2: formatFixed2,
    formatWithCommas: formatWithCommas,
    evaluateSelection: evaluateSelection
  };

  /* ==================== MOBILE NAVIGATION ==================== */
  function initNav() {
    var btn = document.getElementById("bas-menu-btn");
    var nav = document.getElementById("bas-nav");
    if (!btn || !nav) return;

    function closeNav() {
      nav.classList.remove("is-open");
      btn.setAttribute("aria-expanded", "false");
    }

    btn.addEventListener("click", function () {
      var open = nav.classList.toggle("is-open");
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    });

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && nav.classList.contains("is-open")) {
        closeNav();
        btn.focus();
      }
    });
  }

  /* ==================== SAFE COPY BUTTONS (08 F1) ==================== */
  function fallbackCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text;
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

  function initCopyButtons() {
    var buttons = document.querySelectorAll("[data-copy-code]");
    for (var i = 0; i < buttons.length; i++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          var code = btn.getAttribute("data-copy-code") || "";
          if (!code) return;
          var orig = btn.getAttribute("data-orig-label") || btn.textContent || "Copy";
          btn.setAttribute("data-orig-label", orig);

          function done(ok) {
            btn.textContent = ok ? "Copied" : "Copy manually";
            if (!ok) {
              var codeEl = btn.closest("tr, .bas-code-card") && btn.closest("tr, .bas-code-card").querySelector("code");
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
          }

          if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
            try {
              var p = navigator.clipboard.writeText(code);
              if (p && typeof p.then === "function") {
                p.then(
                  function () { done(true); },
                  function () { done(fallbackCopy(code)); }
                );
              } else {
                done(fallbackCopy(code));
              }
            } catch (_) {
              done(fallbackCopy(code));
            }
          } else {
            done(fallbackCopy(code));
          }
        });
      })(buttons[i]);
    }
  }

  /* ==================== HUB MINI WORKBENCH ==================== */
  function initHubWorkbench() {
    var box = document.getElementById("bas-hub-workbench");
    if (!box) return;
    var checks = box.querySelectorAll("input[data-wb-pass]");
    var catalog = readCatalogFromInputs(checks);
    var outCost = document.getElementById("bas-wb-cost");
    var outMult = document.getElementById("bas-wb-mult");
    var outNote = document.getElementById("bas-wb-note");

    function update() {
      var slugs = [];
      for (var i = 0; i < checks.length; i++) {
        if (checks[i].checked) slugs.push(checks[i].getAttribute("data-wb-pass"));
      }
      var res = evaluateSelection(slugs, "100", catalog);
      if (outCost) outCost.textContent = "R$" + formatWithCommas(res.totalRobux);
      if (outMult) {
        outMult.textContent = res.sameModel
          ? res.addMultText
          : res.addMultText + " / " + res.mulMultText + " (hyp.)";
      }
      if (outNote) {
        var msgs = [];
        if (!res.sameModel) {
          msgs.push("Illustrative scenarios: " + res.addMultText + " (additive) or " + res.mulMultText + " (multiplicative); actual in-game stacking is not confirmed by the Roblox Store.");
        }
        if (res.hasControlOverlap) {
          msgs.push("Overlap alert: Head Teacher and Megaphone both handle noisy classrooms. Pick one first to avoid paying for overlapping control.");
        } else if (slugs.indexOf("vip-principal") >= 0 && slugs.indexOf("2x-money") < 0 && Object.prototype.hasOwnProperty.call(catalog, "2x-money")) {
          msgs.push("Value tip: 2x Money gives +100% cash for less than VIP Principal (+20%). Buy 2x Money first.");
        }
        if (msgs.length > 0) {
          outNote.textContent = msgs.join(" ");
          outNote.hidden = false;
        } else {
          outNote.hidden = true;
        }
      }
    }

    for (var i = 0; i < checks.length; i++) {
      checks[i].addEventListener("change", update);
    }
    update();
  }

  /* ==================== F4 GAME PASS TABLE FILTER & FULL PLANNER ==================== */
  function setSelectSafe(selectEl, targetVal) {
    if (!selectEl || !targetVal) return false;
    for (var i = 0; i < selectEl.options.length; i++) {
      if (selectEl.options[i].value === targetVal) {
        selectEl.selectedIndex = i;
        return true;
      }
    }
    selectEl.selectedIndex = 0;
    return false;
  }

  function initGamePassesPage() {
    var table = document.getElementById("bas-passes-table");
    if (table) {
      var tbody = table.querySelector("tbody");
      var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr[data-slug]"));
      var emptyRow = document.getElementById("bas-pass-empty");
      var searchInput = document.getElementById("bas-pass-search");
      var catSelect = document.getElementById("bas-pass-category");
      var sortSelect = document.getElementById("bas-pass-sort");
      var countEl = document.getElementById("bas-pass-count");
      var totalCount = rows.length;

      try {
        var params = new URLSearchParams(window.location.search);
        if (params.has("category")) setSelectSafe(catSelect, params.get("category"));
        if (params.has("sort")) setSelectSafe(sortSelect, params.get("sort"));
        if (params.has("q") && searchInput) searchInput.value = params.get("q").slice(0, 80);
      } catch (_) {}

      function applyFilterAndSort() {
        var q = searchInput ? searchInput.value.trim().toLowerCase() : "";
        var cat = catSelect ? catSelect.value : "all";
        var sortBy = sortSelect ? sortSelect.value : "tier-asc";

        var tierRank = { S: 1, A: 2, B: 3 };
        rows.sort(function (a, b) {
          var pa = parseInt(a.getAttribute("data-price") || "0", 10);
          var pb = parseInt(b.getAttribute("data-price") || "0", 10);
          var ta = tierRank[a.getAttribute("data-tier") || "B"] || 9;
          var tb = tierRank[b.getAttribute("data-tier") || "B"] || 9;
          if (sortBy === "price-asc") return pa - pb || ta - tb;
          if (sortBy === "price-desc") return pb - pa || ta - tb;
          return ta - tb || pa - pb;
        });

        var visible = 0;
        for (var i = 0; i < rows.length; i++) {
          var r = rows[i];
          tbody.appendChild(r);
          var rowCat = r.getAttribute("data-category") || "";
          var cells = r.querySelectorAll("td");
          var parts = [];
          for (var c = 0; c < cells.length; c++) parts.push((cells[c].textContent || "").trim());
          var hay = parts.join(" ").toLowerCase();

          var matchCat = cat === "all" || rowCat === cat;
          var matchQ = !q || hay.indexOf(q) !== -1;
          var show = matchCat && matchQ;
          r.hidden = !show;
          if (show) visible += 1;
        }
        if (emptyRow) {
          tbody.appendChild(emptyRow);
          emptyRow.hidden = visible > 0;
        }
        if (countEl) {
          countEl.textContent = "Showing " + visible + " of " + totalCount + " official game passes";
        }
      }

      function revealHashTarget() {
        var h = window.location.hash || "";
        if (h.indexOf("#pass-") !== 0) return;
        var targetId = h.slice(1);
        for (var i = 0; i < rows.length; i++) {
          if (rows[i].id === targetId) {
            if (rows[i].hidden) {
              if (searchInput) searchInput.value = "";
              if (catSelect) catSelect.selectedIndex = 0;
              applyFilterAndSort();
            }
            for (var k = 0; k < rows.length; k++) rows[k].classList.remove("bas-row-highlight");
            rows[i].classList.add("bas-row-highlight");
            rows[i].scrollIntoView({ behavior: "smooth", block: "center" });
            break;
          }
        }
      }

      if (searchInput) searchInput.addEventListener("input", applyFilterAndSort);
      if (catSelect) catSelect.addEventListener("change", applyFilterAndSort);
      if (sortSelect) sortSelect.addEventListener("change", applyFilterAndSort);
      window.addEventListener("hashchange", revealHashTarget);

      applyFilterAndSort();
      revealHashTarget();
    }

    /* Full Interactive Planner Widget */
    var planner = document.getElementById("bas-planner-widget");
    if (!planner) return;

    var baseInput = document.getElementById("bas-base-income");
    var clearBtn = document.getElementById("bas-planner-clear");
    var presetBtns = planner.querySelectorAll("[data-preset]");
    var checks = planner.querySelectorAll("input[data-plan-pass]");
    var catalog = readCatalogFromInputs(checks);
    var allActiveSlugs = Object.keys(catalog);
    var outRobux = document.getElementById("bas-out-robux");
    var outMult = document.getElementById("bas-out-mult");
    var outIncome = document.getElementById("bas-out-income");
    var outEff = document.getElementById("bas-out-eff");
    var outWarn = document.getElementById("bas-out-warn");

    var PRESETS = {
      f2p: [],
      starter: ["2x-money"],
      active: ["2x-money", "megaphone"],
      handsoff: ["2x-money", "head-teacher"],
      maxcash: ["2x-money", "vip-principal"],
      all: allActiveSlugs
    };

    function updatePlanner() {
      var slugs = [];
      for (var i = 0; i < checks.length; i++) {
        if (checks[i].checked) slugs.push(checks[i].getAttribute("data-plan-pass"));
      }
      var baseVal = baseInput ? baseInput.value : "100";
      var res = evaluateSelection(slugs, baseVal, catalog);

      if (outRobux) outRobux.textContent = "R$" + formatWithCommas(res.totalRobux);
      if (outMult) {
        outMult.textContent = res.sameModel
          ? res.addMultText
          : res.addMultText + " (add.) / " + res.mulMultText + " (mult.)";
      }
      if (outIncome) {
        outIncome.textContent = res.sameModel
          ? "$" + formatWithCommas(res.addIncomePerSec) + "/s"
          : "$" + formatWithCommas(res.addIncomePerSec) + " or $" + formatWithCommas(res.mulIncomePerSec) + "/s";
      }
      if (outEff) outEff.textContent = res.bonusPer100RText;

      if (outWarn) {
        var msgs = [];
        if (!res.sameModel) {
          msgs.push("Unconfirmed stacking note: The Roblox Store does not publish how 2x Money and VIP Principal stack together, so " + res.addMultText + " (additive) and " + res.mulMultText + " (multiplicative) are illustrative planning hypotheses rather than verified in-game bounds.");
        }
        if (res.hasControlOverlap) {
          msgs.push("Classroom control overlap: You selected both Head Teacher and Megaphone. Both solve noisy classrooms—most players save Robux by choosing Megaphone for active play or Head Teacher for automated calming.");
        }
        if (slugs.indexOf("vip-principal") >= 0 && slugs.indexOf("2x-money") < 0 && Object.prototype.hasOwnProperty.call(catalog, "2x-money")) {
          msgs.push("Better income order: 2x Money gives +100% cash (+50.25% per 100 R$), whereas VIP Principal gives +20% cash (+6.69% per 100 R$). Buy 2x Money before VIP Principal.");
        }
        if (msgs.length > 0) {
          outWarn.textContent = msgs.join(" ");
          outWarn.hidden = false;
        } else {
          outWarn.hidden = true;
        }
      }
    }

    for (var i = 0; i < checks.length; i++) {
      checks[i].addEventListener("change", function () {
        for (var p = 0; p < presetBtns.length; p++) presetBtns[p].classList.remove("is-active");
        updatePlanner();
      });
    }
    if (baseInput) baseInput.addEventListener("input", updatePlanner);
    if (clearBtn) {
      clearBtn.addEventListener("click", function () {
        for (var i = 0; i < checks.length; i++) checks[i].checked = false;
        for (var p = 0; p < presetBtns.length; p++) presetBtns[p].classList.remove("is-active");
        if (baseInput) baseInput.value = "100";
        updatePlanner();
      });
    }
    for (var b = 0; b < presetBtns.length; b++) {
      (function (btn) {
        btn.addEventListener("click", function () {
          var key = btn.getAttribute("data-preset");
          var target = PRESETS[key] || [];
          for (var i = 0; i < checks.length; i++) {
            checks[i].checked = target.indexOf(checks[i].getAttribute("data-plan-pass")) >= 0;
          }
          for (var p = 0; p < presetBtns.length; p++) presetBtns[p].classList.remove("is-active");
          btn.classList.add("is-active");
          updatePlanner();
        });
      })(presetBtns[b]);
    }

    updatePlanner();
  }

  document.addEventListener("DOMContentLoaded", function () {
    initNav();
    initCopyButtons();
    initHubWorkbench();
    initGamePassesPage();
  });
})();
