(function () {
  var root = document.getElementById('pp-build-hub');
  if (!root) return;

  // --- Part 1: Filterable Build & Entrance Ideas ---
  var searchInput = document.getElementById('build-idea-search');
  var stageSelect = document.getElementById('build-stage-select');
  var catBtns = Array.prototype.slice.call(root.querySelectorAll('[data-build-cat]'));
  var cards = Array.prototype.slice.call(root.querySelectorAll('[data-build-card="1"]'));
  var statusEl = document.getElementById('build-filter-status');
  var clearBtn = document.getElementById('build-filter-clear');
  var emptyEl = document.getElementById('build-empty-state');

  var activeCat = 'all';
  var validCats = ['all'];
  catBtns.forEach(function (b) {
    var c = (b.getAttribute('data-build-cat') || '').toLowerCase();
    if (c && validCats.indexOf(c) === -1) validCats.push(c);
  });

  function readSafeParam(name) {
    try {
      var params = new URLSearchParams(window.location.search || '');
      return (params.get(name) || '').trim().toLowerCase();
    } catch (e) {
      return '';
    }
  }

  var initCat = readSafeParam('cat');
  if (initCat && validCats.indexOf(initCat) !== -1) {
    activeCat = initCat;
  }
  var initStage = readSafeParam('stage');
  if (stageSelect && initStage) {
    var opts = Array.prototype.slice.call(stageSelect.options).map(function (o) { return o.value; });
    if (opts.indexOf(initStage) !== -1) stageSelect.value = initStage;
  }

  function applyFilter() {
    var q = (searchInput ? searchInput.value : '').trim().toLowerCase();
    var stage = stageSelect ? stageSelect.value : 'all';
    var shown = 0;

    cards.forEach(function (card) {
      var cCat = (card.getAttribute('data-cat') || '').toLowerCase();
      var cStage = (card.getAttribute('data-stage') || '').toLowerCase();
      var hay = (card.getAttribute('data-search') || '').toLowerCase();
      var okCat = activeCat === 'all' || cCat === activeCat;
      var okStage = stage === 'all' || cStage === stage;
      var okQ = !q || hay.indexOf(q) !== -1;
      var show = okCat && okStage && okQ;
      card.hidden = !show;
      if (show) shown += 1;
    });

    catBtns.forEach(function (btn) {
      var match = (btn.getAttribute('data-build-cat') || '').toLowerCase() === activeCat;
      btn.setAttribute('aria-pressed', match ? 'true' : 'false');
      btn.classList.toggle('active', match);
    });

    if (statusEl) {
      statusEl.textContent = 'Showing ' + shown + ' of ' + cards.length + ' build blueprints';
    }
    if (emptyEl) emptyEl.hidden = shown > 0;
    if (clearBtn) clearBtn.hidden = activeCat === 'all' && stage === 'all' && !q;
  }

  catBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      activeCat = (btn.getAttribute('data-build-cat') || 'all').toLowerCase();
      applyFilter();
    });
  });
  if (searchInput) searchInput.addEventListener('input', applyFilter);
  if (stageSelect) stageSelect.addEventListener('change', applyFilter);
  if (clearBtn) {
    clearBtn.addEventListener('click', function () {
      activeCat = 'all';
      if (searchInput) searchInput.value = '';
      if (stageSelect) stageSelect.value = 'all';
      applyFilter();
    });
  }
  applyFilter();

  // --- Part 2: House Upgrade Budget & Home Rating Calculator ---
  var calcRoot = document.getElementById('pp-house-calc');
  if (!calcRoot) return;
  var tiers;
  try {
    tiers = JSON.parse(calcRoot.getAttribute('data-tiers') || '[]');
  } catch (e) {
    return;
  }
  if (!tiers.length) return;

  var fromSel = document.getElementById('pp-house-from');
  var toSel = document.getElementById('pp-house-to');
  var ratingInput = document.getElementById('pp-current-rating');
  var outDough = document.getElementById('pp-house-dough');
  var outRating = document.getElementById('pp-house-rating');
  var outSpace = document.getElementById('pp-house-space');
  var outNote = document.getElementById('pp-house-note');

  function fmt(n) {
    return Number(n).toLocaleString('en-US');
  }

  function updateHouse() {
    var fromIdx = Math.max(0, Math.min(tiers.length - 1, parseInt(fromSel.value, 10) || 0));
    var toIdx = Math.max(0, Math.min(tiers.length - 1, parseInt(toSel.value, 10) || tiers.length - 1));
    var curRating = Math.max(0, Math.min(5000, parseInt(ratingInput.value, 10) || 0));

    if (toIdx <= fromIdx) {
      var cur = tiers[fromIdx];
      if (outDough) outDough.textContent = '0 Dough';
      if (outRating) outRating.textContent = 'Already reached';
      if (outSpace) outSpace.textContent = cur.indoor + ' indoor · ' + cur.outdoor + ' outdoor';
      if (outNote) outNote.textContent = 'Select a higher target tier than ' + cur.name + ' to calculate cumulative Dough and Home Rating requirements.';
      return;
    }

    var minSum = 0;
    var maxSum = 0;
    var reqRatingMin = 0;
    var reqRatingMax = 0;
    var stepNames = [];
    for (var i = fromIdx + 1; i <= toIdx; i++) {
      minSum += Number(tiers[i].dough_min || 0);
      maxSum += Number(tiers[i].dough_max || tiers[i].dough_min || 0);
      reqRatingMin = Math.max(reqRatingMin, Number(tiers[i].rating_min || 0));
      reqRatingMax = Math.max(reqRatingMax, Number(tiers[i].rating_max || tiers[i].rating_min || 0));
      stepNames.push(tiers[i].name);
    }

    var target = tiers[toIdx];
    var doughLabel = minSum === maxSum ? fmt(minSum) + ' Dough' : fmt(minSum) + '–' + fmt(maxSum) + ' Dough';
    var gapMin = Math.max(0, reqRatingMin - curRating);
    var gapMax = Math.max(0, reqRatingMax - curRating);
    var ratingLabel;
    if (reqRatingMax === 0) {
      ratingLabel = 'No Home Rating required';
    } else if (gapMax === 0) {
      ratingLabel = 'Met (' + fmt(curRating) + ' / ' + fmt(reqRatingMax) + ')';
    } else if (gapMin === gapMax) {
      ratingLabel = '+' + fmt(gapMin) + ' Rating needed (' + fmt(reqRatingMin) + ' req.)';
    } else {
      ratingLabel = '+' + fmt(gapMin) + '–' + fmt(gapMax) + ' needed (' + fmt(reqRatingMin) + '–' + fmt(reqRatingMax) + ' req.)';
    }

    if (outDough) outDough.textContent = doughLabel;
    if (outRating) outRating.textContent = ratingLabel;
    if (outSpace) outSpace.textContent = target.indoor + ' indoor · ' + target.outdoor + ' outdoor';
    if (outNote) {
      outNote.textContent = 'Path (' + stepNames.length + (stepNames.length === 1 ? ' upgrade): ' : ' upgrades): ') + stepNames.join(' -> ') + '. ' + target.unlocks;
    }
  }

  [fromSel, toSel, ratingInput].forEach(function (el) {
    if (!el) return;
    el.addEventListener('change', updateHouse);
    el.addEventListener('input', updateHouse);
  });
  updateHouse();
})();
