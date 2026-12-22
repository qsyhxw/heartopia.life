(function () {
  var app = document.getElementById("pp-countdown-app");
  if (!app) return;

  var SERVER_OFFSETS = {
    america: -5,
    europe: 1,
    asia: 8,
    "tw-hk-mo": 8
  };

  var SERVER_LABELS = {
    america: "America (UTC-5)",
    europe: "Europe (UTC+1)",
    asia: "Asia (UTC+8)",
    "tw-hk-mo": "TW,HK,MO (UTC+8)"
  };

  var buttons = Array.prototype.slice.call(app.querySelectorAll("[data-server-btn]"));
  var rows = Array.prototype.slice.call(app.querySelectorAll("[data-milestone-row]"));
  var resetValueEl = document.getElementById("pp-cd-reset-value");
  var resetSubEl = document.getElementById("pp-cd-reset-sub");
  var nextTitleEl = document.getElementById("pp-cd-next-title");
  var nextValueEl = document.getElementById("pp-cd-next-value");
  var nextSubEl = document.getElementById("pp-cd-next-sub");
  var serverClockEl = document.getElementById("pp-cd-server-clock");

  function pad2(n) {
    return n < 10 ? "0" + n : String(n);
  }

  function parseParams() {
    var out = {};
    var qs = window.location && window.location.search ? window.location.search.slice(1) : "";
    if (!qs) return out;
    qs.split("&").forEach(function (pair) {
      if (!pair) return;
      var idx = pair.indexOf("=");
      var k = decodeURIComponent(idx >= 0 ? pair.slice(0, idx) : pair);
      var v = decodeURIComponent(idx >= 0 ? pair.slice(idx + 1) : "");
      out[k] = v;
    });
    return out;
  }

  function detectDefaultServer(params) {
    if (params.server && Object.prototype.hasOwnProperty.call(SERVER_OFFSETS, params.server)) {
      return params.server;
    }
    try {
      var saved = window.localStorage.getItem("pp_countdown_server");
      if (saved && Object.prototype.hasOwnProperty.call(SERVER_OFFSETS, saved)) {
        return saved;
      }
    } catch (e) {}
    var tzHours = -new Date().getTimezoneOffset() / 60;
    if (tzHours >= 5) return "asia";
    if (tzHours >= -1 && tzHours < 5) return "europe";
    return "america";
  }

  function computeTargetEpochMs(clockMode, targetLocal, targetIso, offsetHours) {
    if (clockMode === "fixed_utc8" && targetIso) {
      return Date.parse(targetIso);
    }
    if (!targetLocal) return NaN;
    var m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})$/.exec(targetLocal);
    if (!m) return NaN;
    var utcWallMs = Date.UTC(
      parseInt(m[1], 10),
      parseInt(m[2], 10) - 1,
      parseInt(m[3], 10),
      parseInt(m[4], 10),
      parseInt(m[5], 10),
      parseInt(m[6], 10)
    );
    return utcWallMs - offsetHours * 3600000;
  }

  function computeNextDailyResetMs(nowMs, offsetHours, resetHour) {
    var shifted = new Date(nowMs + offsetHours * 3600000);
    var y = shifted.getUTCFullYear();
    var mo = shifted.getUTCMonth();
    var d = shifted.getUTCDate();
    var candidateUtcWall = Date.UTC(y, mo, d, resetHour, 0, 0);
    var candidateEpoch = candidateUtcWall - offsetHours * 3600000;
    if (candidateEpoch <= nowMs) {
      candidateEpoch += 86400000;
    }
    return candidateEpoch;
  }

  function formatDuration(diffMs) {
    if (diffMs <= 0) return "00h 00m 00s";
    var totalSec = Math.floor(diffMs / 1000);
    var days = Math.floor(totalSec / 86400);
    var hours = Math.floor((totalSec % 86400) / 3600);
    var mins = Math.floor((totalSec % 3600) / 60);
    var secs = totalSec % 60;
    if (days > 0) {
      return days + "d " + pad2(hours) + "h " + pad2(mins) + "m " + pad2(secs) + "s";
    }
    return pad2(hours) + "h " + pad2(mins) + "m " + pad2(secs) + "s";
  }

  function formatServerWallClock(nowMs, offsetHours) {
    var shifted = new Date(nowMs + offsetHours * 3600000);
    var months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    return (
      months[shifted.getUTCMonth()] +
      " " +
      shifted.getUTCDate() +
      ", " +
      pad2(shifted.getUTCHours()) +
      ":" +
      pad2(shifted.getUTCMinutes()) +
      ":" +
      pad2(shifted.getUTCSeconds())
    );
  }

  function formatLocalTime(epochMs) {
    try {
      return new Intl.DateTimeFormat("en-US", {
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        timeZoneName: "short"
      }).format(new Date(epochMs));
    } catch (e) {
      return new Date(epochMs).toUTCString();
    }
  }

  var params = parseParams();
  var fixedAsOfMs = params.asof ? Date.parse(params.asof) : NaN;
  var activeServer = detectDefaultServer(params);

  function getNowMs() {
    return isNaN(fixedAsOfMs) ? Date.now() : fixedAsOfMs;
  }

  function setActiveServer(serverId, persist) {
    if (!Object.prototype.hasOwnProperty.call(SERVER_OFFSETS, serverId)) return;
    activeServer = serverId;
    if (persist) {
      try {
        window.localStorage.setItem("pp_countdown_server", serverId);
      } catch (e) {}
    }
    buttons.forEach(function (btn) {
      var isCurrent = btn.getAttribute("data-server-btn") === serverId;
      btn.setAttribute("aria-pressed", isCurrent ? "true" : "false");
      btn.classList.toggle("is-active", isCurrent);
    });
    render();
  }

  function render() {
    var nowMs = getNowMs();
    var offsetHours = SERVER_OFFSETS[activeServer];
    var nextResetMs = computeNextDailyResetMs(nowMs, offsetHours, 6);

    if (serverClockEl) {
      serverClockEl.textContent =
        SERVER_LABELS[activeServer] + " · " + formatServerWallClock(nowMs, offsetHours);
    }
    if (resetValueEl) {
      resetValueEl.textContent = formatDuration(nextResetMs - nowMs);
    }
    if (resetSubEl) {
      resetSubEl.textContent =
        "06:00 " + SERVER_LABELS[activeServer] + " · Local: " + formatLocalTime(nextResetMs);
    }

    var nextMilestone = null;

    rows.forEach(function (row) {
      var mode = row.getAttribute("data-clock-mode") || "server";
      var targetLocal = row.getAttribute("data-target-local") || "";
      var targetIso = row.getAttribute("data-target-iso") || "";
      var title = row.getAttribute("data-title") || "";
      var endedLabel = row.getAttribute("data-ended-label") || "Ended";
      var targetMs = computeTargetEpochMs(mode, targetLocal, targetIso, offsetHours);
      var timerCell = row.querySelector("[data-row-timer]");
      var localCell = row.querySelector("[data-row-local]");

      if (isNaN(targetMs)) return;

      var diff = targetMs - nowMs;
      if (diff > 0) {
        if (timerCell) {
          timerCell.textContent = formatDuration(diff);
          timerCell.className = "cd-pill cd-live";
        }
        if (!nextMilestone || targetMs < nextMilestone.targetMs) {
          nextMilestone = { title: title, targetMs: targetMs, diff: diff };
        }
      } else {
        if (timerCell) {
          timerCell.textContent = endedLabel;
          timerCell.className = "cd-pill cd-ended";
        }
      }

      if (localCell) {
        localCell.textContent = formatLocalTime(targetMs);
      }
    });

    if (nextTitleEl && nextValueEl && nextSubEl) {
      if (nextMilestone) {
        nextTitleEl.textContent = nextMilestone.title;
        nextValueEl.textContent = formatDuration(nextMilestone.diff);
        nextSubEl.textContent = "Local: " + formatLocalTime(nextMilestone.targetMs);
      } else {
        nextTitleEl.textContent = "Version 1.0 Season Complete";
        nextValueEl.textContent = "Awaiting Official Notice";
        nextSubEl.textContent = "Check official HoYoverse notices for next seasonal schedule.";
      }
    }
  }

  buttons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      setActiveServer(btn.getAttribute("data-server-btn"), true);
    });
  });

  window.__ppCountdown = {
    getState: function () {
      var nowMs = getNowMs();
      var offset = SERVER_OFFSETS[activeServer];
      var nextResetMs = computeNextDailyResetMs(nowMs, offset, 6);
      return {
        server: activeServer,
        offsetHours: offset,
        nowMs: nowMs,
        nextResetMs: nextResetMs,
        nextResetText: resetValueEl ? resetValueEl.textContent : "",
        nextMilestoneTitle: nextTitleEl ? nextTitleEl.textContent : "",
        nextMilestoneText: nextValueEl ? nextValueEl.textContent : ""
      };
    },
    setServer: function (id) {
      setActiveServer(id, false);
    },
    computeTargetEpochMs: computeTargetEpochMs,
    computeNextDailyResetMs: computeNextDailyResetMs,
    formatDuration: formatDuration
  };

  setActiveServer(activeServer, false);
  if (isNaN(fixedAsOfMs)) {
    window.setInterval(render, 1000);
  }
})();
