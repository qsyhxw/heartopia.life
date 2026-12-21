(function () {
  var root = document.getElementById('flower-crossbreed-calc');
  if (!root) return;

  var p1Sel = root.querySelector('#fc-parent-a');
  var p2Sel = root.querySelector('#fc-parent-b');
  var layoutSel = root.querySelector('#fc-layout-mode');
  var helpersSel = root.querySelector('#fc-water-helpers');
  var rainbowChk = root.querySelector('#fc-rainbow-bag');
  var resultBox = root.querySelector('#fc-result-box');
  var gridEl = root.querySelector('#fc-bed-grid');
  var boostNote = root.querySelector('#fc-boost-note');

  var PAIR_MAP = {
    '1-1': { ok: true, range: '1 to 2 stars', nextStar: 2, use: 'Starter bed for your first 2-star hybrid seeds (Pink / Orange forms).', img: '/img/flowers/Pink-Flower-2-Star.webp', alt: 'Two-star Pink Flower' },
    '1-2': { ok: true, range: '1 to 2 stars', nextStar: 2, use: 'Keeps a lower-tier 1-to-2-star hybrid loop active while you build more 2-star stock.', img: '/img/flowers/Orange-Flower-2-Star.webp', alt: 'Two-star Orange Flower' },
    '2-2': { ok: true, range: '2 to 3 stars', nextStar: 3, use: 'Primary pairing to push from 2-star into 3-star hybrids (Black / Peach forms).', img: '/img/flowers/Black-Flower-3-Star.webp', alt: 'Three-star Black Flower' },
    '2-3': { ok: true, range: '2 to 3 stars', nextStar: 3, use: 'Maintains a 2-to-3-star bed when you only have one 3-star flower so far.', img: '/img/flowers/Peach-Flower-3-Star.webp', alt: 'Three-star Peach Flower' },
    '3-3': { ok: true, range: '3 to 4 stars', nextStar: 4, use: 'Primary pairing to unlock 4-star hybrids (Blue / Green forms).', img: '/img/flowers/Blue-Flower-4-Star.webp', alt: 'Four-star Blue Flower' },
    '3-4': { ok: true, range: '3 to 4 stars', nextStar: 4, use: 'Bridges 3-star stock with a single 4-star parent until you grow a second 4-star flower.', img: '/img/flowers/Green-Flower-4-Star.webp', alt: 'Four-star Green Flower' },
    '4-4': { ok: true, range: '4 to 5 stars', nextStar: 5, use: 'Final breeding route to reach a 5-star Crystal Flower.', img: '/img/flowers/Crystal-Flower-5-Star.webp', alt: 'Five-star Crystal Flower' }
  };

  function starLabel(n) {
    return n + '-star';
  }

  function render() {
    var a = Number(p1Sel.value);
    var b = Number(p2Sel.value);
    var lo = Math.min(a, b);
    var hi = Math.max(a, b);
    var key = lo + '-' + hi;
    var pair = PAIR_MAP[key];

    if (a === 5 || b === 5) {
      resultBox.innerHTML =
        '<div class="rounded-xl border border-amber-300 bg-amber-50 p-4">' +
        '<p class="text-sm font-bold text-amber-900">Incompatible: 5-star endpoint</p>' +
        '<p class="mt-1 text-sm text-cozy-wood">5-star flowers do not produce new seeds. Harvest your 5-star Crystal Flower to reopen the tile, then breed two 4-star parents instead.</p>' +
        '</div>';
    } else if (!pair) {
      resultBox.innerHTML =
        '<div class="rounded-xl border border-red-300 bg-red-50 p-4">' +
        '<p class="text-sm font-bold text-red-900">Incompatible: ' + (hi - lo) + '-star gap (' + starLabel(a) + ' + ' + starLabel(b) + ')</p>' +
        '<p class="mt-1 text-sm text-cozy-wood">Parent flowers must be the same star tier or within 1 star of each other. Replace the ' + starLabel(lo) + ' flower with a ' + starLabel(hi - 1) + ' or ' + starLabel(hi) + ' parent of the same species.</p>' +
        '</div>';
    } else {
      resultBox.innerHTML =
        '<div class="rounded-xl border border-emerald-300 bg-emerald-50/70 p-4 flex items-center gap-4">' +
        '<img src="' + pair.img + '" width="72" height="72" alt="' + pair.alt + '" class="h-16 w-16 shrink-0 rounded-lg bg-white p-1 object-contain">' +
        '<div>' +
        '<p class="text-sm font-bold text-emerald-900">Compatible pair: ' + starLabel(lo) + ' + ' + starLabel(hi) + ' &rarr; ' + pair.range + '</p>' +
        '<p class="mt-1 text-sm text-cozy-wood">' + pair.use + '</p>' +
        '</div></div>';
    }

    var mode = layoutSel.value;
    var cells;
    if (mode === 'center') {
      cells = [
        ['A', lo + '★'], ['Open', 'Seed'], ['A', lo + '★'],
        ['Open', 'Seed'], ['Center', hi + '★'], ['Open', 'Seed'],
        ['A', lo + '★'], ['Open', 'Seed'], ['A', lo + '★']
      ];
    } else {
      cells = [
        ['P1', lo + '★'], ['Open', 'Seed'], ['P2', hi + '★'],
        ['Open', 'Seed'], ['P1', lo + '★'], ['Open', 'Seed'],
        ['P2', hi + '★'], ['Open', 'Seed'], ['P1', lo + '★']
      ];
    }

    gridEl.innerHTML = cells.map(function (c) {
      var isOpen = c[0] === 'Open';
      var isCenter = c[0] === 'Center';
      var cls = isOpen
        ? 'border-dashed border-cozy-wood/40 bg-cozy-cream/50 text-cozy-wood'
        : isCenter
          ? 'border-2 border-cozy-coral bg-rose-50 text-cozy-bark font-bold'
          : 'border border-cozy-sage bg-emerald-50/70 text-cozy-bark font-bold';
      return '<div class="rounded-xl p-2.5 text-center text-xs ' + cls + '"><span class="block">' + c[0] + '</span><span class="mt-0.5 block text-sm">' + c[1] + '</span></div>';
    }).join('');

    var helpers = Number(helpersSel.value);
    var hasRainbow = rainbowChk.checked;
    if (hasRainbow) {
      boostNote.textContent = 'Rainbow Bag active: guarantees a hybridization check after the 06:00 server reset on mature, same-species compatible flowers.';
    } else if (helpers >= 5) {
      boostNote.textContent = 'Max helper watering (5/5): highest daily natural hybrid odds after the 06:00 server reset; leave adjacent seed tiles empty.';
    } else {
      boostNote.textContent = 'Watering helpers: ' + helpers + '/5. Inviting up to 5 friends to water ready flowers before the 06:00 server reset improves hybrid seed chances.';
    }
  }

  [p1Sel, p2Sel, layoutSel, helpersSel, rainbowChk].forEach(function (el) {
    if (el) el.addEventListener('change', render);
  });
  render();
})();
