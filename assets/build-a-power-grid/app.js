(function () {
  "use strict";

  function initMenu() {
    var btn = document.querySelector(".bapg-menu-btn");
    var nav = document.getElementById("bapg-primary-nav");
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

  function fallbackCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try {
      ok = document.execCommand("copy") === true;
    } catch (err) {
      ok = false;
    }
    document.body.removeChild(ta);
    return ok;
  }

  function selectCodeFallback(btn) {
    var row = btn.closest("tr");
    if (!row) return;
    var codeEl = row.querySelector(".bapg-code-str");
    if (!codeEl || !window.getSelection) return;
    var range = document.createRange();
    range.selectNodeContents(codeEl);
    var sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
  }

  function initCopyButtons() {
    var buttons = document.querySelectorAll("[data-copy-code]");
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var code = btn.getAttribute("data-copy-code") || "";
        if (!code) return;
        function done(ok) {
          if (ok) {
            btn.textContent = "Copied";
            window.setTimeout(function () {
              btn.textContent = "Copy";
            }, 1600);
          } else {
            selectCodeFallback(btn);
            btn.textContent = "Copy manually";
          }
        }
        try {
          if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
            navigator.clipboard.writeText(code).then(
              function () { done(true); },
              function () { done(fallbackCopy(code)); }
            );
            return;
          }
        } catch (err) {
          done(fallbackCopy(code));
          return;
        }
        done(fallbackCopy(code));
      });
    });
  }

  function selectOptionSafe(selectEl, value) {
    if (!selectEl || !value) return false;
    for (var i = 0; i < selectEl.options.length; i += 1) {
      if (selectEl.options[i].value === value) {
        selectEl.value = value;
        return true;
      }
    }
    return false;
  }

  function initFilterableTables() {
    var containers = document.querySelectorAll("[data-filter-table]");
    var params = new URLSearchParams(window.location.search);

    containers.forEach(function (box) {
      var tableId = box.getAttribute("data-filter-table");
      var table = document.getElementById(tableId);
      if (!table) return;
      var tbody = table.querySelector("tbody");
      if (!tbody) return;

      var searchEl = box.querySelector("[data-filter-search]");
      var catEl = box.querySelector("[data-filter-select]");
      var sortEl = box.querySelector("[data-filter-sort]");
      var resetEl = box.querySelector("[data-filter-reset]");
      var countEl = box.querySelector("[data-filter-count]");
      var emptyRow = tbody.querySelector("[data-empty-row]");
      var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr[data-slug]"));
      var paramName = box.getAttribute("data-param-name") || "cat";
      var entityParamName = box.getAttribute("data-entity-param") || "entity";
      var activeSlug = "";

      var qCat = params.get(paramName);
      if (qCat) {
        selectOptionSafe(catEl, qCat);
      }

      var qEntity = params.get(entityParamName);
      if (qEntity) {
        for (var j = 0; j < rows.length; j += 1) {
          if (rows[j].getAttribute("data-slug") === qEntity) {
            activeSlug = qEntity;
            break;
          }
        }
      }

      function sortRows() {
        if (!sortEl) return;
        var mode = sortEl.value;
        rows.sort(function (a, b) {
          if (mode === "awarded-desc") {
            return Number(b.getAttribute("data-awarded") || 0) - Number(a.getAttribute("data-awarded") || 0);
          }
          if (mode === "awarded-asc") {
            return Number(a.getAttribute("data-awarded") || 0) - Number(b.getAttribute("data-awarded") || 0);
          }
          if (mode === "price-asc") {
            return Number(a.getAttribute("data-price") || 0) - Number(b.getAttribute("data-price") || 0);
          }
          if (mode === "price-desc") {
            return Number(b.getAttribute("data-price") || 0) - Number(a.getAttribute("data-price") || 0);
          }
          if (mode === "rank-asc") {
            return Number(a.getAttribute("data-rank") || 99) - Number(b.getAttribute("data-rank") || 99);
          }
          var an = (a.getAttribute("data-name") || "").toLowerCase();
          var bn = (b.getAttribute("data-name") || "").toLowerCase();
          return an < bn ? -1 : an > bn ? 1 : 0;
        });
        rows.forEach(function (r) {
          tbody.appendChild(r);
        });
        if (emptyRow) tbody.appendChild(emptyRow);
      }

      function applyFilter() {
        sortRows();
        var term = searchEl ? searchEl.value.trim().toLowerCase() : "";
        var cat = catEl ? catEl.value : "all";
        var shown = 0;

        rows.forEach(function (row) {
          var rowSlug = row.getAttribute("data-slug") || "";
          var rowCat = row.getAttribute("data-category") || "";
          var cellsText = Array.prototype.slice.call(row.cells).map(function (c) {
            return (c.textContent || "").trim();
          }).join(" ").toLowerCase();

          var matchSlug = !activeSlug || rowSlug === activeSlug;
          var matchCat = cat === "all" || rowCat === cat;
          var matchTerm = !term || cellsText.indexOf(term) !== -1;
          var visible = matchSlug && matchCat && matchTerm;

          row.hidden = !visible;
          row.classList.toggle("is-highlight", Boolean(activeSlug && rowSlug === activeSlug));
          if (visible) shown += 1;
        });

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
      if (catEl) {
        catEl.addEventListener("change", function () {
          applyFilter();
        });
      }
      if (sortEl) {
        sortEl.addEventListener("change", function () {
          applyFilter();
        });
      }
      if (resetEl) {
        resetEl.addEventListener("click", function () {
          activeSlug = "";
          if (searchEl) searchEl.value = "";
          if (catEl) catEl.value = "all";
          if (sortEl && sortEl.options.length > 0) sortEl.selectedIndex = 0;
          applyFilter();
        });
      }

      // Unlock hidden target row when clicking in-page anchor chips
      document.addEventListener("click", function (ev) {
        var link = ev.target && ev.target.closest ? ev.target.closest("a[href^='#']") : null;
        if (!link) return;
        var hash = link.getAttribute("href").slice(1);
        if (!hash) return;
        var target = document.getElementById(hash);
        if (target && target.tagName === "TR" && tbody.contains(target) && target.hidden) {
          activeSlug = "";
          if (searchEl) searchEl.value = "";
          if (catEl) catEl.value = "all";
          applyFilter();
        }
      });

      applyFilter();
    });
  }

  function initGridCalculator() {
    var form = document.getElementById("bapg-profit-calc");
    if (!form) return;

    var genEl = document.getElementById("calc-gen-w");
    var loadEl = document.getElementById("calc-load-w");
    var battEl = document.getElementById("calc-batt-wh");
    var nightEl = document.getElementById("calc-night-min");
    var chargersEl = document.getElementById("calc-chargers");
    var rateEl = document.getElementById("calc-rate");
    var passBoxes = Array.prototype.slice.call(form.querySelectorAll("input[data-pass-price]"));

    var outNet = document.getElementById("out-net-w");
    var outNightNeed = document.getElementById("out-night-wh");
    var outRuntime = document.getElementById("out-night-status");
    var outRev = document.getElementById("out-hourly-rev");
    var outRobux = document.getElementById("out-robux-total");
    var outVerdict = document.getElementById("out-verdict");

    function numVal(el, fallback, minVal) {
      var v = parseFloat(el && el.value ? el.value : "");
      if (isNaN(v)) return fallback;
      return Math.max(minVal, v);
    }

    function compute() {
      var genW = numVal(genEl, 240, 0);
      var baseLoadW = numVal(loadEl, 60, 0);
      var battWh = numVal(battEl, 180, 0);
      var nightMin = numVal(nightEl, 5, 1);
      var chargers = Math.round(numVal(chargersEl, 1, 0));
      var rate = numVal(rateEl, 50, 1);

      var chargerLoadW = chargers * 120;
      var totalLoadW = baseLoadW + chargerLoadW;
      var netW = genW - totalLoadW;

      var has2x = false;
      var hasBot = false;
      var robuxTotal = 0;
      passBoxes.forEach(function (cb) {
        if (cb.checked) {
          robuxTotal += Number(cb.getAttribute("data-pass-price") || 0);
          var slug = cb.getAttribute("data-pass-slug");
          if (slug === "2x-cash") has2x = true;
          if (slug === "helper-bot") hasBot = true;
        }
      });

      var nightHours = nightMin / 60;
      var nightNeedWh = totalLoadW * nightHours;
      var isShortfall = nightNeedWh > 0 && battWh < nightNeedWh;
      var rawPct = nightNeedWh > 0 ? (battWh / nightNeedWh) * 100 : 100;
      var roundedPct = Math.floor(rawPct + 0.5);
      var coveragePct = isShortfall
        ? Math.min(99, roundedPct)
        : Math.min(999, roundedPct);
      var isSafeMargin = !isShortfall && (nightNeedWh === 0 || battWh >= nightNeedWh * 1.2);

      // Theoretical continuous 120 W charger output converted to kWh/hour * $/kWh * multiplier
      var kwhPerHour = chargerLoadW / 1000;
      var mult = has2x ? 2 : 1;
      var revPerHour = kwhPerHour * rate * mult;

      if (outNet) {
        outNet.textContent = (netW >= 0 ? "+" : "") + Math.floor(netW + 0.5) + " W";
      }
      if (outNightNeed) {
        outNightNeed.textContent = nightNeedWh.toFixed(1) + " Wh needed";
      }
      if (outRuntime) {
        if (isSafeMargin) {
          outRuntime.textContent = "Safe (" + coveragePct + "% reserve)";
        } else if (!isShortfall) {
          outRuntime.textContent = "Tight (" + coveragePct + "% reserve)";
        } else {
          outRuntime.textContent = "Blackout Risk (" + coveragePct + "% covered)";
        }
      }
      if (outRev) {
        outRev.textContent = "$" + revPerHour.toFixed(2) + " / hr" + (has2x ? " (2x Cash)" : " (Base)");
      }
      if (outRobux) {
        outRobux.textContent = robuxTotal.toLocaleString("en-US") + " R$";
      }
      if (outVerdict) {
        var advice = "";
        if (netW < 0) {
          advice = "Modeled daytime deficit (" + Math.round(netW) + " W): add Flex Panels or Helix Turbines before adding another 120 W charger.";
        } else if (isShortfall) {
          var deficitWh = Math.max(0.1, nightNeedWh - battWh);
          advice = "Modeled daytime surplus is positive, but overnight storage is short by " + deficitWh.toFixed(1) + " Wh under these inputs. Add Car Batteries before chasing S Streak 10.";
        } else if (!has2x) {
          advice = "Under these inputs, battery reserve covers the modeled night load. Adding 2x Cash (179 R$) doubles modeled charger payout to $" + (revPerHour * 2).toFixed(2) + "/hr.";
        } else if (!hasBot) {
          advice = "Under these inputs, battery reserve covers the modeled night load with 2x Cash active. Helper Bot (249 R$) is the next efficiency pick once cleaning Flex Panels slows down your day.";
        } else {
          advice = "Under these inputs, battery reserve covers the modeled night load with 2x Cash and Helper Bot selected: ready to scale into Medium Cable, Workshop upgrades, and City Grid exports.";
        }
        outVerdict.textContent = advice;
      }
    }

    form.addEventListener("input", compute);
    form.addEventListener("change", compute);
    compute();
  }

  document.addEventListener("DOMContentLoaded", function () {
    initMenu();
    initCopyButtons();
    initFilterableTables();
    initGridCalculator();
  });
})();
