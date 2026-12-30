(function () {
  var root = document.getElementById('pp-review-fit');
  if (!root) return;

  var groups = Array.prototype.slice.call(root.querySelectorAll('[data-fit-group]'));
  var verdictEl = document.getElementById('pp-fit-verdict');
  var summaryEl = document.getElementById('pp-fit-summary');
  var tipsEl = document.getElementById('pp-fit-tips');

  var state = {
    priority: 'terraform',
    pacing: 'chill',
    platform: 'pc-mobile',
    ai: 'neutral'
  };

  function render() {
    var score = 0;
    var notes = [];

    if (state.priority === 'terraform') {
      score += 3;
      notes.push('Full 169x140 planet sculpting (up to Layer 10 at Luca Arbor Lv. 23) and 10 free animal Neighbors are Petit Planet\'s strongest selling points.');
    } else if (state.priority === 'interiors') {
      score += 1;
      notes.push('Petit Planet focuses on outdoor planet sculpting rather than multi-story mansions—compare with Heartopia if intricate house architecture is your #1 priority.');
    } else {
      score += 2;
      notes.push('All 10 Neighbors, flower crossbreeding, cooking, and Starsea voyages are 100% free without spending on Starsea Call gacha.');
    }

    if (state.pacing === 'chill') {
      score += 2;
      notes.push('Short 20–40 minute sessions fit the 06:00 daily reset, overnight construction timers, and daily Star Anchor caps naturally.');
    } else {
      score -= 2;
      notes.push('Expect friction if you binge for 6+ hours on Day 1: overnight house upgrades, Luca Arbor level gates, and daily Star Anchor caps slow marathon runs.');
    }

    if (state.platform === 'pc-mobile') {
      score += 2;
      notes.push('Windows PC (HoYoPlay/Epic/Google Play Games PC), iOS, and Android run natively with same-server cloud cross-save.');
    } else {
      score -= 3;
      notes.push('Wait or plan around hardware limits: Version 1.0 has no native controller support, no macOS/Steam build, and Switch 2 is scheduled for 2027.');
    }

    if (state.ai === 'off') {
      notes.push('You can disable generative-AI chat for Cafe Untamed barista Nalo directly in-game settings and use standard scripted interactions.');
    }

    var badge = 'Strong Fit — Worth Downloading Free';
    var cls = 'is-safe';
    if (score <= 1) {
      badge = 'Wait or Skip for Now';
      cls = 'is-over';
    } else if (score <= 4) {
      badge = 'Mixed Fit — Try Free With Expectations Set';
      cls = 'is-tight';
    }

    if (verdictEl) {
      verdictEl.textContent = badge;
      verdictEl.className = 'pp-load-pill ' + cls;
    }
    if (summaryEl) {
      summaryEl.textContent = notes[0] || '';
    }
    if (tipsEl) {
      tipsEl.innerHTML = '';
      for (var i = 1; i < notes.length; i++) {
        var li = document.createElement('li');
        li.textContent = notes[i];
        tipsEl.appendChild(li);
      }
    }

    groups.forEach(function (g) {
      var key = g.getAttribute('data-fit-group');
      var btns = Array.prototype.slice.call(g.querySelectorAll('[data-fit-val]'));
      btns.forEach(function (b) {
        var active = b.getAttribute('data-fit-val') === state[key];
        b.setAttribute('aria-pressed', active ? 'true' : 'false');
        b.classList.toggle('is-active', active);
      });
    });
  }

  groups.forEach(function (g) {
    var key = g.getAttribute('data-fit-group');
    g.addEventListener('click', function (ev) {
      var btn = ev.target.closest('[data-fit-val]');
      if (!btn || !key) return;
      state[key] = btn.getAttribute('data-fit-val') || state[key];
      render();
    });
  });

  render();
})();
