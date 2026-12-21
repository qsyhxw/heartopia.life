(function () {
  var root = document.getElementById('daily-reset-widget');
  if (!root) return;

  var material = root.getAttribute('data-material') || 'daily';
  var storeKey = 'heartopia.daily.sweep.' + material;
  var tzSelect = root.querySelector('[data-reset-tz]');
  var countdownEl = root.querySelector('[data-reset-countdown]');
  var serverDateEl = root.querySelector('[data-server-date]');
  var statusEl = root.querySelector('[data-sweep-status]');
  var resetBtn = root.querySelector('[data-sweep-reset]');
  var plotChecks = Array.prototype.slice.call(root.querySelectorAll('[data-plot-check]'));

  var TZ_OFFSETS = {
    'UTC+8': 8,
    'UTC+1': 1,
    'UTC-5': -5
  };

  function getServerClock(offsetHours) {
    var now = new Date();
    var shifted = new Date(now.getTime() + offsetHours * 3600000);
    var y = shifted.getUTCFullYear();
    var m = shifted.getUTCMonth();
    var d = shifted.getUTCDate();
    var h = shifted.getUTCHours();
    var mi = shifted.getUTCMinutes();
    var s = shifted.getUTCSeconds();

    var gameDayDate = new Date(Date.UTC(y, m, d));
    if (h < 6) {
      gameDayDate.setUTCDate(gameDayDate.getUTCDate() - 1);
    }
    var gameDateStr = gameDayDate.toISOString().slice(0, 10);

    var nextReset = new Date(Date.UTC(y, m, d, 6, 0, 0));
    if (h >= 6) {
      nextReset.setUTCDate(nextReset.getUTCDate() + 1);
    }
    var diffSec = Math.max(0, Math.floor((nextReset.getTime() - shifted.getTime()) / 1000));
    var remH = String(Math.floor(diffSec / 3600)).padStart(2, '0');
    var remM = String(Math.floor((diffSec % 3600) / 60)).padStart(2, '0');
    var remS = String(diffSec % 60).padStart(2, '0');
    return {
      gameDate: gameDateStr,
      countdown: remH + 'h ' + remM + 'm ' + remS + 's',
      clockStr: String(h).padStart(2, '0') + ':' + String(mi).padStart(2, '0')
    };
  }

  function loadState(gameDate) {
    try {
      var parsed = JSON.parse(localStorage.getItem(storeKey) || '{}');
      if (parsed && parsed.date === gameDate && Array.isArray(parsed.checked)) {
        return new Set(parsed.checked);
      }
    } catch (e) {}
    return new Set();
  }

  function saveState(gameDate, set) {
    try {
      localStorage.setItem(storeKey, JSON.stringify({ date: gameDate, checked: Array.from(set) }));
    } catch (e) {}
  }

  var activeOffset = TZ_OFFSETS[tzSelect ? tzSelect.value : 'UTC-5'] ?? -5;
  var currentClock = getServerClock(activeOffset);
  var checkedSet = loadState(currentClock.gameDate);

  function syncChecksUI() {
    var done = 0;
    plotChecks.forEach(function (cb) {
      var id = cb.getAttribute('data-plot-check');
      cb.checked = checkedSet.has(id);
      if (cb.checked) done += 1;
    });
    if (statusEl) {
      statusEl.textContent = done + ' / ' + plotChecks.length + ' stops checked today';
    }
  }

  function tick() {
    activeOffset = TZ_OFFSETS[tzSelect ? tzSelect.value : 'UTC-5'] ?? -5;
    var info = getServerClock(activeOffset);
    if (info.gameDate !== currentClock.gameDate) {
      currentClock = info;
      checkedSet = loadState(info.gameDate);
      syncChecksUI();
    } else {
      currentClock = info;
    }
    if (countdownEl) countdownEl.textContent = info.countdown;
    if (serverDateEl) serverDateEl.textContent = info.gameDate + ' (' + info.clockStr + ' server time)';
  }

  if (tzSelect) {
    tzSelect.addEventListener('change', function () {
      activeOffset = TZ_OFFSETS[tzSelect.value] ?? -5;
      currentClock = getServerClock(activeOffset);
      checkedSet = loadState(currentClock.gameDate);
      syncChecksUI();
      tick();
    });
  }

  plotChecks.forEach(function (cb) {
    cb.addEventListener('change', function () {
      var id = cb.getAttribute('data-plot-check');
      if (cb.checked) checkedSet.add(id);
      else checkedSet.delete(id);
      saveState(currentClock.gameDate, checkedSet);
      syncChecksUI();
    });
  });

  if (resetBtn) {
    resetBtn.addEventListener('click', function () {
      checkedSet.clear();
      saveState(currentClock.gameDate, checkedSet);
      syncChecksUI();
    });
  }

  syncChecksUI();
  tick();
  setInterval(tick, 1000);
})();
