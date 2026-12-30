(function () {
  var root = document.getElementById('pp-map-planner');
  if (!root) return;

  var cfg;
  try {
    cfg = JSON.parse(root.getAttribute('data-config') || '{}');
  } catch (e) {
    return;
  }

  var levelInput = document.getElementById('pp-arbor-level');
  var cropsInput = document.getElementById('pp-plan-crops');
  var treesInput = document.getElementById('pp-plan-trees');
  var fencesInput = document.getElementById('pp-plan-fences');
  var decorInput = document.getElementById('pp-plan-decor');
  var chunksSelect = document.getElementById('pp-plan-chunks');

  var outMaxPlots = document.getElementById('pp-out-max-plots');
  var outToolTier = document.getElementById('pp-out-tool-tier');
  var outNeighborSlots = document.getElementById('pp-out-neighbor-slots');
  var outTotalLoad = document.getElementById('pp-out-total-load');
  var outPerChunk = document.getElementById('pp-out-per-chunk');
  var outStatus = document.getElementById('pp-out-status');
  var outAdvice = document.getElementById('pp-out-advice');
  var outMeterBar = document.getElementById('pp-out-meter-bar');
  var presetTitle = document.getElementById('pp-preset-summary');
  var chunkGrid = document.getElementById('pp-chunk-grid');

  var levelBtns = Array.prototype.slice.call(root.querySelectorAll('[data-level-btn]'));
  var presetBtns = Array.prototype.slice.call(root.querySelectorAll('[data-preset-btn]'));

  var farmCfg = cfg.farm_plots || { base: 35, step: 5, step_levels: [3, 6, 8, 11, 16, 18, 21, 22, 26, 27, 29], max_level: 40 };
  var chunkCap = Number(cfg.chunk_load_limit || 10000);
  var weights = cfg.load_weights || { crop: 200, tree: 385, fence: 80, decor: 30 };
  var presets = cfg.presets || [];
  var activePresetId = presets.length ? presets[0].id : '';

  function clampInt(val, min, max, fallback) {
    var n = parseInt(val, 10);
    if (isNaN(n)) return fallback;
    return Math.max(min, Math.min(max, n));
  }

  function farmPlotsAt(level) {
    var steps = farmCfg.step_levels || [];
    var extra = 0;
    for (var i = 0; i < steps.length; i++) {
      if (steps[i] <= level) extra += Number(farmCfg.step || 5);
    }
    return Number(farmCfg.base || 35) + extra;
  }

  function toolTierFor(level) {
    if (level >= 23) return 'Full Terraforming (Cliff Layer 10 + Water)';
    if (level >= 13) return 'Highland Area + Inclines (Item Mode)';
    return 'Item Mode Only (Move Buildings & Paths)';
  }

  function neighborTierFor(level) {
    if (level >= 28) return 'All housing upgrades unlocked (Lv. 17/24/28)';
    if (level >= 24) return 'Lv. 17 & Lv. 24 unlocked (next: Lv. 28)';
    if (level >= 17) return 'Lv. 17 unlocked (next: Lv. 24 & Lv. 28)';
    return 'Starter housing slots (first expansion: Lv. 17)';
  }

  function fmt(n) {
    return Number(n).toLocaleString('en-US');
  }

  function setPressed(btns, attr, activeVal) {
    for (var i = 0; i < btns.length; i++) {
      var match = btns[i].getAttribute(attr) === String(activeVal);
      btns[i].setAttribute('aria-pressed', match ? 'true' : 'false');
      btns[i].classList.toggle('is-active', match);
    }
  }

  function renderChunkGrid(perChunk, spanned) {
    if (!chunkGrid) return;
    var cells = Array.prototype.slice.call(chunkGrid.querySelectorAll('[data-chunk-cell]'));
    var pct = Math.round((perChunk / chunkCap) * 100);
    var stateCls = perChunk > chunkCap ? 'is-over' : (perChunk >= chunkCap * 0.75 ? 'is-tight' : 'is-safe');

    for (var i = 0; i < cells.length; i++) {
      var idx = i + 1;
      var active = idx <= spanned;
      cells[i].classList.remove('is-active', 'is-safe', 'is-tight', 'is-over', 'is-idle');
      var loadEl = cells[i].querySelector('.pp-chunk-load');
      var tagEl = cells[i].querySelector('.pp-chunk-tag');
      if (active) {
        cells[i].classList.add('is-active', stateCls);
        if (loadEl) loadEl.textContent = fmt(perChunk) + ' / ' + fmt(chunkCap);
        if (tagEl) tagEl.textContent = pct + '% used';
      } else {
        cells[i].classList.add('is-idle');
        if (loadEl) loadEl.textContent = '0 / ' + fmt(chunkCap);
        if (tagEl) tagEl.textContent = 'Reserve chunk';
      }
    }
  }

  function getState() {
    var level = clampInt(levelInput.value, 1, Number(farmCfg.max_level || 40), 23);
    var maxPlots = farmPlotsAt(level);
    var crops = clampInt(cropsInput.value, 0, 90, 0);
    var trees = clampInt(treesInput.value, 0, 60, 0);
    var fences = clampInt(fencesInput.value, 0, 120, 0);
    var decor = clampInt(decorInput.value, 0, 150, 0);
    var spanned = clampInt(chunksSelect.value, 1, 4, 1);
    var totalLoad = crops * Number(weights.crop) + trees * Number(weights.tree) + fences * Number(weights.fence) + decor * Number(weights.decor);
    var perChunk = Math.ceil(totalLoad / spanned);
    var pct = Math.round((perChunk / chunkCap) * 100);
    return {
      preset: activePresetId,
      level: level,
      maxPlots: maxPlots,
      crops: crops,
      trees: trees,
      fences: fences,
      decor: decor,
      chunks: spanned,
      totalLoad: totalLoad,
      perChunk: perChunk,
      pct: pct
    };
  }

  function update() {
    var st = getState();
    var minChunks = Math.max(1, Math.ceil(st.totalLoad / chunkCap));

    if (outMaxPlots) outMaxPlots.textContent = st.maxPlots + ' plots (Lv. ' + st.level + ')';
    if (outToolTier) outToolTier.textContent = toolTierFor(st.level);
    if (outNeighborSlots) outNeighborSlots.textContent = neighborTierFor(st.level);
    if (outTotalLoad) outTotalLoad.textContent = fmt(st.totalLoad) + ' est. load';
    if (outPerChunk) outPerChunk.textContent = fmt(st.perChunk) + ' / ' + fmt(chunkCap) + ' (' + st.pct + '%)';

    if (outMeterBar) {
      outMeterBar.style.width = Math.min(100, st.pct) + '%';
      outMeterBar.classList.remove('is-safe', 'is-tight', 'is-over');
      outMeterBar.classList.add(st.perChunk > chunkCap ? 'is-over' : (st.perChunk >= chunkCap * 0.75 ? 'is-tight' : 'is-safe'));
    }

    var notes = [];
    if (st.crops > st.maxPlots) {
      notes.push('Planned crops (' + st.crops + ') exceed your Lv. ' + st.level + ' planet limit (' + st.maxPlots + ' plots)—raise Luca Arbor or trim ' + (st.crops - st.maxPlots) + ' plots.');
    }
    if (st.perChunk > chunkCap) {
      if (outStatus) {
        outStatus.textContent = 'Over 10,000 Chunk Limit';
        outStatus.className = 'pp-load-pill is-over';
      }
      notes.push('Exceeds 10,000 load per 16x16 chunk. Straddle at least ' + minChunks + ' chunks (e.g., a 4-chunk cross intersection) or spread trees and crops out.');
    } else if (st.perChunk >= chunkCap * 0.75) {
      if (outStatus) {
        outStatus.textContent = 'Tight Budget (' + st.pct + '%)';
        outStatus.className = 'pp-load-pill is-tight';
      }
      notes.push('Fits inside ' + st.chunks + (st.chunks === 1 ? ' chunk' : ' chunks') + ', leaving ' + fmt(chunkCap - st.perChunk) + ' load headroom per chunk for paths or extra furniture.');
    } else {
      if (outStatus) {
        outStatus.textContent = 'Safe Budget (' + st.pct + '%)';
        outStatus.className = 'pp-load-pill is-safe';
      }
      notes.push('Fits comfortably across ' + st.chunks + (st.chunks === 1 ? ' chunk' : ' chunks') + ' with ' + fmt(chunkCap - st.perChunk) + ' load headroom per chunk.');
    }

    if (outAdvice) outAdvice.textContent = notes.join(' ');
    setPressed(levelBtns, 'data-level-btn', st.level);
    setPressed(presetBtns, 'data-preset-btn', activePresetId);
    renderChunkGrid(st.perChunk, st.chunks);
  }

  function applyPreset(id) {
    var cleanId = String(id || '').trim().toLowerCase();
    var found = null;
    for (var i = 0; i < presets.length; i++) {
      if (presets[i].id === cleanId) {
        found = presets[i];
        break;
      }
    }
    if (!found) return false;
    activePresetId = found.id;
    levelInput.value = String(found.recommended_level);
    cropsInput.value = String(found.crops);
    treesInput.value = String(found.trees);
    fencesInput.value = String(found.fences);
    decorInput.value = String(found.decor);
    chunksSelect.value = String(found.chunks);
    if (presetTitle) presetTitle.textContent = found.name + ': ' + found.summary;
    update();
    return true;
  }

  function applyQueryParams() {
    var appliedPreset = false;
    var hasCustom = false;
    try {
      var params = new URLSearchParams(window.location.search);
      var initPreset = (params.get('preset') || '').trim().toLowerCase();
      if (initPreset && applyPreset(initPreset)) {
        appliedPreset = true;
      } else if (presets.length) {
        applyPreset(presets[0].id);
      }

      var maxLv = Number(farmCfg.max_level || 40);
      var overrides = [
        ['level', levelInput, 1, maxLv],
        ['crops', cropsInput, 0, 90],
        ['trees', treesInput, 0, 60],
        ['fences', fencesInput, 0, 120],
        ['decor', decorInput, 0, 150],
        ['chunks', chunksSelect, 1, 4]
      ];
      for (var i = 0; i < overrides.length; i++) {
        var key = overrides[i][0];
        var el = overrides[i][1];
        var minV = overrides[i][2];
        var maxV = overrides[i][3];
        var raw = params.get(key);
        if (raw !== null && raw !== '' && el) {
          var parsed = parseInt(raw, 10);
          if (!isNaN(parsed)) {
            el.value = String(Math.max(minV, Math.min(maxV, parsed)));
            hasCustom = true;
          }
        }
      }
      if (hasCustom) {
        activePresetId = '';
        if (presetTitle) {
          presetTitle.textContent = appliedPreset
            ? 'Custom layout starting from preset URL parameters (community-reported Area Load estimates).'
            : 'Custom layout preloaded from URL parameters (community-reported Area Load estimates).';
        }
        update();
      } else if (!appliedPreset && !presets.length) {
        update();
      }
    } catch (e) {
      if (presets.length) {
        applyPreset(presets[0].id);
      } else {
        update();
      }
    }
  }

  levelBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      activePresetId = '';
      levelInput.value = btn.getAttribute('data-level-btn') || '23';
      update();
    });
  });

  presetBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      applyPreset(btn.getAttribute('data-preset-btn') || '');
    });
  });

  [levelInput, cropsInput, treesInput, fencesInput, decorInput, chunksSelect].forEach(function (el) {
    if (!el) return;
    el.addEventListener('input', function () {
      activePresetId = '';
      if (presetTitle) presetTitle.textContent = 'Custom layout calculation (using community-reported Area Load estimates).';
      update();
    });
    el.addEventListener('change', function () {
      activePresetId = '';
      if (presetTitle) presetTitle.textContent = 'Custom layout calculation (using community-reported Area Load estimates).';
      update();
    });
  });

  var copyShareBtn = document.getElementById('pp-copy-share');
  var shareStatus = document.getElementById('pp-share-status');

  function matchesPreset(st) {
    if (!st.preset) return false;
    for (var i = 0; i < presets.length; i++) {
      var pr = presets[i];
      if (pr.id === st.preset) {
        return Number(pr.recommended_level) === st.level &&
          Number(pr.crops) === st.crops &&
          Number(pr.trees) === st.trees &&
          Number(pr.fences) === st.fences &&
          Number(pr.decor) === st.decor &&
          Number(pr.chunks) === st.chunks;
      }
    }
    return false;
  }

  function buildShareUrl() {
    var st = getState();
    var sp = new URLSearchParams();
    if (matchesPreset(st)) {
      sp.set('preset', st.preset);
    } else {
      sp.set('level', String(st.level));
      sp.set('crops', String(st.crops));
      sp.set('trees', String(st.trees));
      sp.set('fences', String(st.fences));
      sp.set('decor', String(st.decor));
      sp.set('chunks', String(st.chunks));
    }
    var base = window.location.origin + window.location.pathname;
    return base + '?' + sp.toString() + '#planner-tool';
  }

  function syncHistoryUrl() {
    try {
      if (window.history && typeof window.history.replaceState === 'function') {
        var url = buildShareUrl();
        window.history.replaceState(null, '', url.slice(window.location.origin.length));
      }
    } catch (e) {}
  }

  if (copyShareBtn) {
    copyShareBtn.addEventListener('click', function () {
      var shareUrl = buildShareUrl();
      syncHistoryUrl();
      var onCopied = function () {
        copyShareBtn.textContent = 'Link Copied';
        if (shareStatus) shareStatus.textContent = 'Share link copied: ' + shareUrl;
        window.setTimeout(function () {
          copyShareBtn.textContent = 'Copy Share Link';
        }, 2000);
      };
      if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        navigator.clipboard.writeText(shareUrl).then(onCopied, function () {
          if (shareStatus) shareStatus.textContent = 'Share URL ready in address bar: ' + shareUrl;
        });
      } else {
        try {
          var ta = document.createElement('textarea');
          ta.value = shareUrl;
          ta.setAttribute('readonly', '');
          ta.style.position = 'fixed';
          ta.style.opacity = '0';
          document.body.appendChild(ta);
          ta.select();
          var copied = document.execCommand('copy');
          document.body.removeChild(ta);
          if (copied) {
            onCopied();
          } else if (shareStatus) {
            shareStatus.textContent = 'Share URL ready in address bar: ' + shareUrl;
          }
        } catch (e) {
          if (shareStatus) shareStatus.textContent = 'Share URL ready in address bar: ' + shareUrl;
        }
      }
    });
  }

  window.__ppMapPlanner = {
    getState: getState,
    applyPreset: applyPreset,
    buildShareUrl: buildShareUrl
  };

  applyQueryParams();
})();
