/* Garden Horizons Calculator & Interactive Tables (Zero-dependency, BigInt exact rational math, v3.56/v3.89/v3.106) */
(function () {
  "use strict";

  /* Mobile navigation toggle */
  var navToggle = document.querySelector("[data-nav-toggle]");
  var navMenu = document.querySelector("[data-nav-menu]");
  if (navToggle && navMenu) {
    navToggle.addEventListener("click", function () {
      var open = navMenu.classList.toggle("is-open");
      navToggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && navMenu.classList.contains("is-open")) {
        navMenu.classList.remove("is-open");
        navToggle.setAttribute("aria-expanded", "false");
        navToggle.focus();
      }
    });
  }

  /* Safe clipboard copy helper (08 F1: catch sync throws, rejected promises, and strict execCommand === true) */
  function fallbackCopyText(text, btn, codeEl) {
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
    } catch (e) {
      ok = false;
    }
    if (ok) {
      btn.textContent = "Copied";
      setTimeout(function () { btn.textContent = "Copy"; }, 1800);
    } else {
      if (codeEl && window.getSelection) {
        try {
          var range = document.createRange();
          range.selectNodeContents(codeEl);
          var sel = window.getSelection();
          sel.removeAllRanges();
          sel.addRange(range);
        } catch (e2) {}
      }
      btn.textContent = "Copy manually";
      setTimeout(function () { btn.textContent = "Copy"; }, 2600);
    }
  }

  var copyBtns = document.querySelectorAll("[data-copy-code]");
  for (var ci = 0; ci < copyBtns.length; ci++) {
    (function (btn) {
      btn.addEventListener("click", function () {
        var code = btn.getAttribute("data-copy-code") || "";
        var row = btn.closest("tr");
        var codeEl = row ? row.querySelector("code") : null;
        if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
          try {
            var p = navigator.clipboard.writeText(code);
            if (p && typeof p.then === "function") {
              p.then(function () {
                btn.textContent = "Copied";
                setTimeout(function () { btn.textContent = "Copy"; }, 1800);
              }, function () {
                fallbackCopyText(code, btn, codeEl);
              });
              return;
            }
          } catch (err) {
            fallbackCopyText(code, btn, codeEl);
            return;
          }
        }
        fallbackCopyText(code, btn, codeEl);
      });
    })(copyBtns[ci]);
  }

  /* Safe URL parameter select helper (08 F4 v3.106: never interpolate query values into CSS selectors) */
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

  /* Exact BigInt decimal string parser & rational math (03 §8 v3.56, B02 hardened: zero float rounding drift) */
  function parseDecimalToScaledBigInt(raw, scaleDigits, minScaled, maxScaled) {
    var str = String(raw == null ? "" : raw).trim();
    if (!str) return minScaled;
    var m = /^([+-])?(?:(\d+)(?:\.(\d*))?|\.(\d+))(?:[eE]([+-]?\d+))?$/.exec(str);
    if (!m) return minScaled;
    if (m[1] === "-") return minScaled;
    var intPart = m[2] || "0";
    var fracPart = m[3] || m[4] || "";
    var exp = m[5] ? parseInt(m[5], 10) : 0;
    var digits = (intPart + fracPart).replace(/^0+/, "") || "0";
    var decPos = intPart.length + exp;
    // We want digits * 10^(scaleDigits - (digits.length - decPos))
    var shift = scaleDigits + decPos - (intPart.length + fracPart.length);
    var val;
    if (shift >= 0) {
      if (shift > 18) return maxScaled;
      val = BigInt(digits) * (10n ** BigInt(shift));
    } else {
      var cut = -shift;
      if (cut > digits.length + 1) {
        val = 0n;
      } else {
        var padded = digits.length < cut ? ("0".repeat(cut - digits.length) + digits) : digits;
        var splitAt = padded.length - cut;
        var head = padded.slice(0, splitAt) || "0";
        var firstDrop = padded.charAt(splitAt) || "0";
        val = BigInt(head) + (firstDrop >= "5" ? 1n : 0n);
      }
    }
    if (val < minScaled) return minScaled;
    if (val > maxScaled) return maxScaled;
    return val;
  }

  function formatScaledDecimal(scaledBig, scaleDigits, minDecimals) {
    var factor = 10n ** BigInt(scaleDigits);
    var whole = scaledBig / factor;
    var frac = (scaledBig % factor).toString().padStart(scaleDigits, "0");
    var trimmed = frac.replace(/0+$/, "");
    if (minDecimals && trimmed.length < minDecimals) {
      trimmed = frac.slice(0, minDecimals);
    }
    return trimmed ? (whole.toString() + "." + trimmed) : whole.toString();
  }

  function calcExactPriceFromMilli(basePriceInt, wMilli, bwMilli, ripenCenti, colorMultInt, mutMultList) {
    var baseP = BigInt(Math.max(0, Math.round(basePriceInt)));
    var colorB = BigInt(colorMultInt);

    // Exact additive mutation multiplier: 1.00 if empty, else sum(m_i) + 1 - n (in centi units, scale 100)
    var mutCenti = 100n;
    if (mutMultList && mutMultList.length > 0) {
      var sumCenti = 0n;
      for (var i = 0; i < mutMultList.length; i++) {
        sumCenti += parseDecimalToScaledBigInt(mutMultList[i], 2, 0n, 100000n);
      }
      mutCenti = sumCenti + 100n - BigInt(mutMultList.length) * 100n;
      if (mutCenti < 100n) mutCenti = 100n;
    }

    // floor( baseP * wMilli^2 * ripenCenti * colorB * mutCenti / (bwMilli^2 * 100 * 100) )
    var numerator = baseP * wMilli * wMilli * ripenCenti * colorB * mutCenti;
    var denominator = bwMilli * bwMilli * 10000n;
    var floored = denominator > 0n ? (numerator / denominator) : 0n;
    return {
      price: floored,
      mutCenti: mutCenti,
      ripenCenti: ripenCenti
    };
  }

  function calcExactPrice(basePriceInt, weightKgRaw, baseWeightKgRaw, ripenMultRaw, colorMultInt, mutMultList) {
    var wMilli = parseDecimalToScaledBigInt(weightKgRaw, 3, 1n, 5000000n);
    var bwMilli = parseDecimalToScaledBigInt(baseWeightKgRaw, 3, 1n, 5000000n);
    var ripenCenti = parseDecimalToScaledBigInt(ripenMultRaw, 2, 100n, 300n);
    return calcExactPriceFromMilli(basePriceInt, wMilli, bwMilli, ripenCenti, colorMultInt, mutMultList);
  }

  function formatMoney(bigVal, currency) {
    var sign = bigVal < 0n ? "-" : "";
    var absStr = (bigVal < 0n ? -bigVal : bigVal).toString();
    var withCommas = absStr.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
    if (currency === "Pearls") {
      return sign + withCommas + " Pearls";
    }
    return sign + "$" + withCommas;
  }

  /* ==================== INTERACTIVE WORKBENCH (HUB PAGE) ==================== */
  var dataNode = document.getElementById("gh-calc-data");
  var workbench = document.getElementById("workbench");
  if (dataNode && workbench) {
    var payload = JSON.parse(dataNode.textContent || "{}");
    var plants = payload.plants || [];
    var mutations = payload.mutations || [];
    var plantMap = {};
    for (var pi = 0; pi < plants.length; pi++) plantMap[plants[pi].id] = plants[pi];
    var mutMap = {};
    for (var mi = 0; mi < mutations.length; mi++) mutMap[mutations[mi].id] = mutations[mi];

    var defaultPlant = plantMap["cabbage"] || plants[0];
    var state = {
      cropId: defaultPlant ? defaultPlant.id : "carrot",
      weight: defaultPlant ? defaultPlant.base_weight : 0.07,
      ripenStage: "Lush",
      ripenMult: 3.0,
      colorMult: 1,
      qty: 1,
      selectedMuts: {},
      filterRarity: "all",
      filterHarvest: "all",
      filterCurrency: "all",
      search: ""
    };

    var elCrop = document.getElementById("calc-crop");
    var elSearch = document.getElementById("calc-search");
    var elRarity = document.getElementById("calc-rarity");
    var elHarvest = document.getElementById("calc-harvest");
    var elCurrency = document.getElementById("calc-currency");
    var elWeight = document.getElementById("calc-weight");
    var elQty = document.getElementById("calc-qty");
    var elRipenSlider = document.getElementById("calc-ripen-slider");
    var elRipenVal = document.getElementById("calc-ripen-val");
    var elIcon = document.getElementById("calc-crop-icon");
    var elMeta = document.getElementById("calc-crop-meta");
    var elMutGrid = document.getElementById("calc-mut-grid");
    var elOutPrice = document.getElementById("out-price");
    var elOutRange = document.getElementById("out-range");
    var elOutMult = document.getElementById("out-mult");
    var elOutMut = document.getElementById("out-mut");
    var elOutProfit = document.getElementById("out-profit");
    var elOutRoi = document.getElementById("out-roi");
    var elOutFormula = document.getElementById("out-formula");
    var elCountHint = document.getElementById("calc-crop-count");

    var elTabSingle = document.getElementById("tab-single");
    var elTabCompare = document.getElementById("tab-compare");
    var elPanelSingle = document.getElementById("single-panel");
    var elPanelCompare = document.getElementById("compare-panel");
    var elCmpA = document.getElementById("cmp-crop-a");
    var elCmpB = document.getElementById("cmp-crop-b");
    var elCmpQty = document.getElementById("cmp-qty");
    var elCmpOutA = document.getElementById("cmp-out-a");
    var elCmpOutB = document.getElementById("cmp-out-b");
    var elCmpVerdict = document.getElementById("cmp-verdict");

    function populateCropSelect(keepSelection) {
      var q = (state.search || "").trim().toLowerCase();
      var prev = state.cropId;
      elCrop.innerHTML = "";
      var matched = [];
      for (var i = 0; i < plants.length; i++) {
        var p = plants[i];
        if (state.filterRarity !== "all" && p.rarity !== state.filterRarity) continue;
        if (state.filterHarvest !== "all" && p.harvest_type !== state.filterHarvest) continue;
        if (state.filterCurrency !== "all" && p.currency !== state.filterCurrency) continue;
        if (q && p.name.toLowerCase().indexOf(q) === -1 && p.source.toLowerCase().indexOf(q) === -1) continue;
        matched.push(p);
      }
      if (matched.length === 0) {
        var optEmpty = document.createElement("option");
        optEmpty.value = "";
        optEmpty.textContent = "No matching crops (clear filters)";
        elCrop.appendChild(optEmpty);
        if (elCountHint) elCountHint.textContent = "0 of " + plants.length + " crops match";
        return;
      }
      for (var j = 0; j < matched.length; j++) {
        var m = matched[j];
        var opt = document.createElement("option");
        opt.value = m.id;
        opt.textContent = m.name + " (" + m.rarity.toUpperCase() + ", Base " + (m.currency === "Pearls" ? m.base_price + "P" : "$" + m.base_price.toLocaleString()) + ")";
        elCrop.appendChild(opt);
      }
      if (elCountHint) elCountHint.textContent = matched.length + " of " + plants.length + " crops";
      if (keepSelection && setSelectSafe(elCrop, prev)) {
        state.cropId = prev;
      } else {
        state.cropId = matched[0].id;
        elCrop.selectedIndex = 0;
        state.weight = matched[0].base_weight;
        elWeight.value = String(state.weight);
      }
    }

    function renderMutChips() {
      elMutGrid.innerHTML = "";
      for (var i = 0; i < mutations.length; i++) {
        var m = mutations[i];
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "gh-mut-chip";
        btn.setAttribute("data-mut-id", m.id);
        btn.setAttribute("aria-pressed", state.selectedMuts[m.id] ? "true" : "false");
        btn.textContent = m.name + " ";
        var sp = document.createElement("span");
        sp.textContent = m.multiplier + "x";
        btn.appendChild(sp);
        elMutGrid.appendChild(btn);
      }
    }

    function getSelectedMutList() {
      var list = [];
      for (var i = 0; i < mutations.length; i++) {
        if (state.selectedMuts[mutations[i].id]) list.push(mutations[i].multiplier);
      }
      return list;
    }

    function updateSingle() {
      var crop = plantMap[state.cropId];
      if (!crop) return;
      if (elIcon) {
        elIcon.src = crop.icon;
        elIcon.alt = "";
      }
      if (elMeta) {
        var seedTxt = crop.buy_price > 0 ? ("Seed: $" + crop.buy_price.toLocaleString()) : ("Source: " + crop.source);
        elMeta.textContent = crop.name + " · " + seedTxt + " · Base: " + (crop.currency === "Pearls" ? crop.base_price + " Pearls" : "$" + crop.base_price.toLocaleString()) + " · Avg " + crop.base_weight + " kg (" + (crop.harvest_type === "single" ? "Single" : "Multi") + ")";
      }

      var qtyNum = Math.max(1, Math.min(9999, parseInt(elQty.value, 10) || 1));
      state.qty = qtyNum;
      var bwMilli = parseDecimalToScaledBigInt(crop.base_weight, 3, 1n, 5000000n);
      var rawW = (elWeight.value || "").trim();
      var wMilli = rawW ? parseDecimalToScaledBigInt(rawW, 3, 1n, 5000000n) : bwMilli;
      var ripenCenti = parseDecimalToScaledBigInt(state.ripenMult, 2, 100n, 300n);
      state.weight = Number(wMilli) / 1000;

      var mutVals = getSelectedMutList();
      var res = calcExactPriceFromMilli(crop.base_price, wMilli, bwMilli, ripenCenti, state.colorMult, mutVals);
      var total = res.price * BigInt(qtyNum);

      // Weight rounding bounds (+/- 0.005 kg) driven by the exact same clamped BigInt milli bounds
      var lowMilli = wMilli > 5n ? (wMilli - 5n) : 1n;
      var highMilli = (wMilli + 5n) <= 5000000n ? (wMilli + 5n) : 5000000n;
      var resLow = calcExactPriceFromMilli(crop.base_price, lowMilli, bwMilli, ripenCenti, state.colorMult, mutVals);
      var resHigh = calcExactPriceFromMilli(crop.base_price, highMilli, bwMilli, ripenCenti, state.colorMult, mutVals);

      elOutPrice.textContent = formatMoney(total, crop.currency);
      elOutRange.textContent = "In-game 2-decimal weight range (" + formatScaledDecimal(lowMilli, 3, 3) + "-" + formatScaledDecimal(highMilli, 3, 3) + " kg): " + formatMoney(resLow.price * BigInt(qtyNum), crop.currency) + " to " + formatMoney(resHigh.price * BigInt(qtyNum), crop.currency);

      var mutFloat = Number(res.mutCenti) / 100;
      var wtRatio = Number(wMilli) / Number(bwMilli);
      var wtFactor = wtRatio * wtRatio;
      var totalMult = (Number(ripenCenti) / 100) * state.colorMult * mutFloat * wtFactor;

      elOutMult.textContent = totalMult.toFixed(2) + "x";
      elOutMut.textContent = mutFloat.toFixed(2) + "x (" + mutVals.length + " active)";

      if (crop.buy_price > 0 && crop.currency === "Shillings") {
        var totalCost = BigInt(crop.buy_price) * BigInt(crop.harvest_type === "single" ? qtyNum : 1);
        var net = total - totalCost;
        elOutProfit.textContent = formatMoney(net, "Shillings");
        var roi = Number(net * 1000n / totalCost) / 10;
        elOutRoi.textContent = (roi >= 0 ? "+" : "") + roi.toFixed(1) + "%";
      } else {
        elOutProfit.textContent = crop.currency === "Pearls" ? "Wild Node (0 seed cost)" : "Seed Pack / Event";
        elOutRoi.textContent = "No Shilling seed cost";
      }

      var wDisp = formatScaledDecimal(wMilli, 3, 2);
      var bwDisp = formatScaledDecimal(bwMilli, 3, 2);
      elOutFormula.textContent = "Formula: " + crop.base_price.toLocaleString() + " base x (" + wDisp + " / " + bwDisp + ")^2 x " + formatScaledDecimal(ripenCenti, 2, 2) + "x " + state.ripenStage + " x " + state.colorMult + "x variant x " + formatScaledDecimal(res.mutCenti, 2, 2) + "x mutations" + (qtyNum > 1 ? " x " + qtyNum + " qty" : "") + ".";
    }

    function updateCompare() {
      if (!elCmpA || !elCmpB) return;
      var a = plantMap[elCmpA.value] || plants[0];
      var b = plantMap[elCmpB.value] || plants[1] || plants[0];
      var qty = Math.max(1, Math.min(9999, parseInt(elCmpQty.value, 10) || 1));
      var mutVals = getSelectedMutList();
      var ra = calcExactPrice(a.base_price, a.base_weight, a.base_weight, state.ripenMult, state.colorMult, mutVals);
      var rb = calcExactPrice(b.base_price, b.base_weight, b.base_weight, state.ripenMult, state.colorMult, mutVals);
      var ta = ra.price * BigInt(qty);
      var tb = rb.price * BigInt(qty);

      elCmpOutA.textContent = a.name + ": " + formatMoney(ta, a.currency) + " (" + a.harvest_type + ", avg " + a.base_weight + " kg, " + (a.buy_price > 0 ? "seed $" + a.buy_price.toLocaleString() : a.source) + ")";
      elCmpOutB.textContent = b.name + ": " + formatMoney(tb, b.currency) + " (" + b.harvest_type + ", avg " + b.base_weight + " kg, " + (b.buy_price > 0 ? "seed $" + b.buy_price.toLocaleString() : b.source) + ")";

      if (a.currency !== b.currency) {
        elCmpVerdict.textContent = a.name + " pays in " + a.currency + " while " + b.name + " pays in " + b.currency + ". Compare them within the same economy (mainland Shillings vs Forgotten Isle Pearls).";
      } else if (ta > tb) {
        elCmpVerdict.textContent = a.name + " leads by " + formatMoney(ta - tb, a.currency) + " for " + qty + " avg-weight harvest(s) under current stage, variant, and mutations.";
      } else if (tb > ta) {
        elCmpVerdict.textContent = b.name + " leads by " + formatMoney(tb - ta, b.currency) + " for " + qty + " avg-weight harvest(s) under current stage, variant, and mutations.";
      } else {
        elCmpVerdict.textContent = a.name + " and " + b.name + " tie at " + formatMoney(ta, a.currency) + " under the current settings.";
      }
    }

    function syncAll() {
      updateSingle();
      updateCompare();
    }

    // Populate compare selects
    if (elCmpA && elCmpB) {
      for (var k = 0; k < plants.length; k++) {
        var o1 = document.createElement("option");
        o1.value = plants[k].id;
        o1.textContent = plants[k].name + " (" + plants[k].currency + ")";
        elCmpA.appendChild(o1);
        elCmpB.appendChild(o1.cloneNode(true));
      }
      setSelectSafe(elCmpA, "watermelon");
      setSelectSafe(elCmpB, "cabbage");
    }

    // Parse URL query params safely (?crop=... or ?plant=..., &mut=a,b or &mutation=a,b)
    var params = new URLSearchParams(window.location.search);
    var qCrop = params.get("crop") || params.get("plant");
    var qMut = params.get("mut") || params.get("mutation");
    if (qCrop && plantMap[qCrop]) {
      state.cropId = qCrop;
      state.weight = plantMap[qCrop].base_weight;
    }
    if (qMut) {
      var parts = qMut.split(",");
      for (var qi = 0; qi < parts.length; qi++) {
        var mid = parts[qi].trim().toLowerCase();
        if (mutMap[mid]) state.selectedMuts[mid] = true;
      }
    }

    populateCropSelect(true);
    elWeight.value = String(state.weight);
    renderMutChips();
    syncAll();

    elCrop.addEventListener("change", function () {
      if (!plantMap[elCrop.value]) return;
      state.cropId = elCrop.value;
      state.weight = plantMap[state.cropId].base_weight;
      elWeight.value = String(state.weight);
      syncAll();
    });
    elSearch.addEventListener("input", function () { state.search = elSearch.value; populateCropSelect(true); syncAll(); });
    elRarity.addEventListener("change", function () { state.filterRarity = elRarity.value; populateCropSelect(true); syncAll(); });
    elHarvest.addEventListener("change", function () { state.filterHarvest = elHarvest.value; populateCropSelect(true); syncAll(); });
    elCurrency.addEventListener("change", function () { state.filterCurrency = elCurrency.value; populateCropSelect(true); syncAll(); });
    elWeight.addEventListener("input", syncAll);
    elQty.addEventListener("input", syncAll);

    // Weight preset buttons
    var wtPresets = workbench.querySelectorAll("[data-wt-mult]");
    for (var wi = 0; wi < wtPresets.length; wi++) {
      wtPresets[wi].addEventListener("click", function () {
        var crop = plantMap[state.cropId];
        if (!crop) return;
        var mult = parseFloat(this.getAttribute("data-wt-mult")) || 1;
        state.weight = Number((crop.base_weight * mult).toFixed(3));
        elWeight.value = String(state.weight);
        syncAll();
      });
    }

    // Ripening stage buttons
    var stageBtns = workbench.querySelectorAll("[data-stage]");
    for (var si = 0; si < stageBtns.length; si++) {
      stageBtns[si].addEventListener("click", function () {
        var st = this.getAttribute("data-stage");
        var defMult = parseFloat(this.getAttribute("data-stage-mult")) || 3.0;
        state.ripenStage = st;
        state.ripenMult = defMult;
        elRipenSlider.value = String(defMult);
        elRipenVal.textContent = defMult.toFixed(2) + "x (" + st + ")";
        for (var j = 0; j < stageBtns.length; j++) {
          stageBtns[j].setAttribute("aria-pressed", stageBtns[j] === this ? "true" : "false");
        }
        syncAll();
      });
    }

    elRipenSlider.addEventListener("input", function () {
      var v = parseFloat(elRipenSlider.value) || 3.0;
      state.ripenMult = v;
      state.ripenStage = v >= 3.0 ? "Lush" : (v >= 2.0 ? "Ripened" : "Unripe");
      elRipenVal.textContent = v.toFixed(2) + "x (" + state.ripenStage + ")";
      for (var j = 0; j < stageBtns.length; j++) {
        stageBtns[j].setAttribute("aria-pressed", stageBtns[j].getAttribute("data-stage") === state.ripenStage ? "true" : "false");
      }
      syncAll();
    });

    // Color variant buttons
    var colorBtns = workbench.querySelectorAll("[data-color-mult]");
    for (var vi = 0; vi < colorBtns.length; vi++) {
      colorBtns[vi].addEventListener("click", function () {
        state.colorMult = parseInt(this.getAttribute("data-color-mult"), 10) || 1;
        for (var j = 0; j < colorBtns.length; j++) {
          colorBtns[j].setAttribute("aria-pressed", colorBtns[j] === this ? "true" : "false");
        }
        syncAll();
      });
    }

    // Mutation toggle chips
    elMutGrid.addEventListener("click", function (ev) {
      var btn = ev.target.closest("[data-mut-id]");
      if (!btn) return;
      var mid = btn.getAttribute("data-mut-id");
      if (state.selectedMuts[mid]) {
        delete state.selectedMuts[mid];
        btn.setAttribute("aria-pressed", "false");
      } else {
        state.selectedMuts[mid] = true;
        btn.setAttribute("aria-pressed", "true");
      }
      syncAll();
    });

    var btnClearMut = document.getElementById("btn-mut-clear");
    if (btnClearMut) {
      btnClearMut.addEventListener("click", function () {
        state.selectedMuts = {};
        renderMutChips();
        syncAll();
      });
    }

    var presetMutBtns = workbench.querySelectorAll("[data-mut-preset]");
    for (var pm = 0; pm < presetMutBtns.length; pm++) {
      presetMutBtns[pm].addEventListener("click", function () {
        state.selectedMuts = {};
        var ids = (this.getAttribute("data-mut-preset") || "").split(",");
        for (var x = 0; x < ids.length; x++) {
          if (mutMap[ids[x]]) state.selectedMuts[ids[x]] = true;
        }
        renderMutChips();
        syncAll();
      });
    }

    // Tabs switching
    function setMode(mode) {
      var isCompare = mode === "compare";
      elTabSingle.setAttribute("aria-selected", isCompare ? "false" : "true");
      elTabCompare.setAttribute("aria-selected", isCompare ? "true" : "false");
      elPanelSingle.hidden = isCompare;
      elPanelCompare.hidden = !isCompare;
      if (isCompare) updateCompare();
    }
    if (elTabSingle && elTabCompare) {
      elTabSingle.addEventListener("click", function () { setMode("single"); });
      elTabCompare.addEventListener("click", function () { setMode("compare"); });
      if (window.location.hash === "#compare-panel") setMode("compare");
      window.addEventListener("hashchange", function () {
        if (window.location.hash === "#compare-panel") setMode("compare");
      });
    }
    if (elCmpA) elCmpA.addEventListener("change", updateCompare);
    if (elCmpB) elCmpB.addEventListener("change", updateCompare);
    if (elCmpQty) elCmpQty.addEventListener("input", updateCompare);

    // Expose pure formula engine for automated truth-table verification
    window.__GH_CALC_MATH__ = {
      parseDecimalToScaledBigInt: parseDecimalToScaledBigInt,
      formatScaledDecimal: formatScaledDecimal,
      calcExactPriceFromMilli: calcExactPriceFromMilli,
      calcExactPrice: calcExactPrice,
      formatMoney: formatMoney
    };
  }

  /* ==================== FILTERABLE & SORTABLE TABLES (F3 / F4) ==================== */
  var filterTables = document.querySelectorAll("[data-filter-table]");
  for (var fi = 0; fi < filterTables.length; fi++) {
    (function (wrap) {
      var tableId = wrap.getAttribute("data-filter-table");
      var tbody = wrap.querySelector("tbody");
      var searchInput = wrap.querySelector("[data-table-search]");
      var sortSelect = wrap.querySelector("[data-table-sort]");
      var filterSelects = wrap.querySelectorAll("[data-table-filter]");
      var countEl = wrap.querySelector("[data-table-count]");
      var resetBtn = wrap.querySelector("[data-table-reset]");
      var emptyRow = wrap.querySelector("[data-empty-row]");
      if (!tbody) return;

      var allRows = [];
      var rawRows = tbody.querySelectorAll("tr[data-slug]");
      for (var r = 0; r < rawRows.length; r++) allRows.push(rawRows[r]);

      var activeSlug = "";

      function rowSearchText(tr) {
        var cells = tr.querySelectorAll("td");
        var parts = [];
        for (var c = 0; c < cells.length; c++) parts.push((cells[c].textContent || "").trim());
        return parts.join(" ").toLowerCase();
      }

      function applySort(rows) {
        if (!sortSelect) return rows;
        var mode = sortSelect.value || "default";
        var copy = rows.slice();
        copy.sort(function (a, b) {
          if (mode === "name-asc") return (a.getAttribute("data-name") || "").localeCompare(b.getAttribute("data-name") || "");
          if (mode === "name-desc") return (b.getAttribute("data-name") || "").localeCompare(a.getAttribute("data-name") || "");
          if (mode === "val-desc") return (parseFloat(b.getAttribute("data-val")) || 0) - (parseFloat(a.getAttribute("data-val")) || 0);
          if (mode === "val-asc") return (parseFloat(a.getAttribute("data-val")) || 0) - (parseFloat(b.getAttribute("data-val")) || 0);
          if (mode === "cost-desc") return (parseFloat(b.getAttribute("data-cost")) || 0) - (parseFloat(a.getAttribute("data-cost")) || 0);
          if (mode === "cost-asc") return (parseFloat(a.getAttribute("data-cost")) || 0) - (parseFloat(b.getAttribute("data-cost")) || 0);
          return (parseInt(a.getAttribute("data-order"), 10) || 0) - (parseInt(b.getAttribute("data-order"), 10) || 0);
        });
        return copy;
      }

      function render() {
        var q = searchInput ? (searchInput.value || "").trim().toLowerCase() : "";
        var sorted = applySort(allRows);
        var visible = 0;
        for (var i = 0; i < sorted.length; i++) {
          var tr = sorted[i];
          tbody.appendChild(tr);
          var ok = true;
          if (activeSlug && tr.getAttribute("data-slug") !== activeSlug) ok = false;
          if (ok && q && rowSearchText(tr).indexOf(q) === -1) ok = false;
          if (ok) {
            for (var s = 0; s < filterSelects.length; s++) {
              var fs = filterSelects[s];
              var fval = fs.value;
              if (fval && fval !== "all") {
                var attr = "data-" + fs.getAttribute("data-table-filter");
                if ((tr.getAttribute(attr) || "") !== fval) {
                  ok = false;
                  break;
                }
              }
            }
          }
          tr.hidden = !ok;
          if (ok) visible++;
        }
        if (emptyRow) {
          tbody.appendChild(emptyRow);
          emptyRow.hidden = visible > 0;
        }
        if (countEl) {
          countEl.textContent = "Showing " + visible + " of " + allRows.length + " " + (tableId === "mutations" ? "mutations" : "plants");
        }
      }

      function resetAll() {
        activeSlug = "";
        if (searchInput) searchInput.value = "";
        for (var s = 0; s < filterSelects.length; s++) filterSelects[s].selectedIndex = 0;
        if (sortSelect) sortSelect.selectedIndex = 0;
        render();
      }

      // Safe query params initialization (?rarity=...&harvest=...&currency=...&category=...&entity=...)
      var qp = new URLSearchParams(window.location.search);
      for (var s = 0; s < filterSelects.length; s++) {
        var key = filterSelects[s].getAttribute("data-table-filter");
        var v = qp.get(key);
        if (v) setSelectSafe(filterSelects[s], v);
      }
      var ent = qp.get("entity") || qp.get("crop");
      if (ent) activeSlug = ent.trim().toLowerCase();

      if (searchInput) searchInput.addEventListener("input", function () { activeSlug = ""; render(); });
      if (sortSelect) sortSelect.addEventListener("change", render);
      for (var s2 = 0; s2 < filterSelects.length; s2++) filterSelects[s2].addEventListener("change", render);
      if (resetBtn) resetBtn.addEventListener("click", resetAll);

      // Anchor auto-unlock (03 §8 v3.41: clicking Tier chip #crop-* resets conflicting filters if hidden)
      function unlockAnchor(hash) {
        if (!hash || hash.length < 2) return;
        var id = hash.slice(1);
        var target = document.getElementById(id);
        if (target && target.tagName === "TR" && tbody.contains(target)) {
          if (target.hidden) {
            resetAll();
          }
          target.scrollIntoView({ behavior: "smooth", block: "center" });
        }
      }
      window.addEventListener("hashchange", function () { unlockAnchor(window.location.hash); });
      document.addEventListener("click", function (ev) {
        var a = ev.target.closest('a[href^="#crop-"], a[href^="#mut-"]');
        if (!a) return;
        var h = a.getAttribute("href");
        if (h) setTimeout(function () { unlockAnchor(h); }, 0);
      });

      render();
      if (window.location.hash) unlockAnchor(window.location.hash);
    })(filterTables[fi]);
  }
})();
