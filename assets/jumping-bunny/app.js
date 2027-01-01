/* Jumping Bunny Pure-Frontend Zero-Storage Interactive Controller */
(function () {
  "use strict";

  function safeSetSelect(selectEl, value, fallback) {
    if (!selectEl) return fallback;
    var target = typeof value === "string" ? value : "";
    for (var i = 0; i < selectEl.options.length; i += 1) {
      if (selectEl.options[i].value === target) {
        selectEl.value = target;
        return target;
      }
    }
    selectEl.value = fallback;
    return fallback;
  }

  function copyTextSafely(text, statusEl, fallbackWrap, fallbackInput) {
    function showManual() {
      if (statusEl) statusEl.textContent = "Copy manually from the box below.";
      if (fallbackWrap && fallbackInput) {
        fallbackWrap.hidden = false;
        fallbackInput.value = text;
        fallbackInput.focus();
        fallbackInput.select();
      }
    }

    function showSuccess() {
      if (statusEl) statusEl.textContent = "Share link copied!";
      if (fallbackWrap) fallbackWrap.hidden = true;
    }

    function legacyCopy() {
      try {
        var ta = document.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "");
        ta.style.position = "fixed";
        ta.style.top = "-9999px";
        document.body.appendChild(ta);
        ta.select();
        var ok = document.execCommand("copy") === true;
        document.body.removeChild(ta);
        if (ok) {
          showSuccess();
        } else {
          showManual();
        }
      } catch (_err) {
        showManual();
      }
    }

    try {
      if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
        var p = navigator.clipboard.writeText(text);
        if (p && typeof p.then === "function") {
          p.then(showSuccess, legacyCopy);
          return;
        }
      }
      legacyCopy();
    } catch (_err) {
      legacyCopy();
    }
  }

  /* 1. Mobile Navigation Menu */
  function initNav() {
    var btn = document.getElementById("jb-menu-btn");
    var nav = document.getElementById("jb-nav");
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

    document.addEventListener("click", function (ev) {
      if (!nav.classList.contains("is-open")) return;
      if (!nav.contains(ev.target) && ev.target !== btn) {
        setOpen(false);
      }
    });
  }

  /* 2. All 15 Badges Database & Zero-Storage Shareable Progress Tracker */
  function initBadgeTracker() {
    var root = document.getElementById("jb-badge-tracker");
    if (!root) return;

    var searchEl = document.getElementById("jb-badge-search");
    var catEl = document.getElementById("jb-badge-cat");
    var sortEl = document.getElementById("jb-badge-sort");
    var tbody = document.getElementById("jb-badge-tbody");
    var emptyRow = document.getElementById("jb-badge-empty");
    var countEl = document.getElementById("jb-badge-count");
    var doneCountEl = document.getElementById("jb-progress-done");
    var pctEl = document.getElementById("jb-progress-pct");
    var nextEl = document.getElementById("jb-progress-next");
    var barEl = document.getElementById("jb-progress-fill");
    var shareBtn = document.getElementById("jb-badge-share");
    var resetBtn = document.getElementById("jb-badge-reset");
    var statusEl = document.getElementById("jb-badge-share-status");
    var fallbackWrap = document.getElementById("jb-badge-fallback-wrap");
    var fallbackInput = document.getElementById("jb-badge-fallback-input");

    if (!tbody) return;
    var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr[data-slug]"));
    var validSlugs = Object.create(null);
    var checkedSlugs = Object.create(null);

    rows.forEach(function (tr) {
      var slug = tr.getAttribute("data-slug") || "";
      if (slug) validSlugs[slug] = true;
    });

    function isValidSlug(s) {
      return Boolean(s && Object.prototype.hasOwnProperty.call(validSlugs, s));
    }

    function rowSearchText(tr) {
      var cells = tr.querySelectorAll("td");
      var parts = [];
      for (var i = 0; i < cells.length; i += 1) {
        parts.push((cells[i].textContent || "").trim());
      }
      return parts.join(" ").toLowerCase();
    }

    function applyHashUnlock() {
      var h = window.location.hash || "";
      if (!h || h.indexOf("#badge-") !== 0) return;
      var target = document.getElementById(h.slice(1));
      if (!target || !tbody.contains(target)) return;
      if (target.hidden) {
        if (searchEl) searchEl.value = "";
        safeSetSelect(catEl, "all", "all");
        render(false);
      }
      rows.forEach(function (r) { r.classList.remove("is-highlight"); });
      target.classList.add("is-highlight");
      target.scrollIntoView({ behavior: "smooth", block: "center" });
    }

    function updateProgressUI() {
      var total = rows.length;
      var doneCount = 0;
      var nextName = "All 15 badges complete!";
      for (var i = 0; i < rows.length; i += 1) {
        var tr = rows[i];
        var slug = tr.getAttribute("data-slug");
        var isDone = Boolean(slug && Object.prototype.hasOwnProperty.call(checkedSlugs, slug) && checkedSlugs[slug]);
        var cb = tr.querySelector('input[type="checkbox"]');
        if (cb) cb.checked = isDone;
        tr.classList.toggle("is-checked", isDone);
        if (isDone) {
          doneCount += 1;
        } else if (nextName === "All 15 badges complete!") {
          nextName = tr.getAttribute("data-name") || slug;
        }
      }
      var pct = total > 0 ? Math.round((doneCount * 100) / total) : 0;
      if (doneCountEl) doneCountEl.textContent = doneCount + " / " + total;
      if (pctEl) pctEl.textContent = pct + "%";
      if (nextEl) nextEl.textContent = nextName;
      if (barEl) barEl.style.width = pct + "%";
    }

    function syncUrl() {
      var params = new URLSearchParams();
      var q = searchEl ? searchEl.value.trim() : "";
      var cat = catEl ? catEl.value : "all";
      var sort = sortEl ? sortEl.value : "order";
      var doneList = Object.keys(checkedSlugs).filter(function (s) {
        return isValidSlug(s) && checkedSlugs[s] === true;
      });
      if (q) params.set("q", q);
      if (cat && cat !== "all") params.set("cat", cat);
      if (sort && sort !== "order") params.set("sort", sort);
      if (doneList.length > 0) params.set("done", doneList.join(","));
      var qs = params.toString();
      var nextUrl = window.location.pathname + (qs ? "?" + qs : "") + (window.location.hash || "");
      try {
        window.history.replaceState(null, "", nextUrl);
      } catch (_err) {
        /* ignore in restricted contexts */
      }
      return window.location.origin + window.location.pathname + (qs ? "?" + qs : "");
    }

    function render(shouldSyncUrl) {
      var q = (searchEl ? searchEl.value : "").trim().toLowerCase();
      var cat = catEl ? catEl.value : "all";
      var sortMode = sortEl ? sortEl.value : "order";

      var sorted = rows.slice().sort(function (a, b) {
        if (sortMode === "rarest") {
          return parseFloat(a.getAttribute("data-rate") || "0") - parseFloat(b.getAttribute("data-rate") || "0");
        }
        if (sortMode === "common") {
          return parseFloat(b.getAttribute("data-rate") || "0") - parseFloat(a.getAttribute("data-rate") || "0");
        }
        return parseInt(a.getAttribute("data-order") || "0", 10) - parseInt(b.getAttribute("data-order") || "0", 10);
      });

      var visible = 0;
      sorted.forEach(function (tr) {
        tbody.appendChild(tr);
        var matchCat = cat === "all" || tr.getAttribute("data-cat") === cat;
        var matchQ = !q || rowSearchText(tr).indexOf(q) !== -1;
        var show = matchCat && matchQ;
        tr.hidden = !show;
        if (show) visible += 1;
      });

      if (emptyRow) {
        tbody.appendChild(emptyRow);
        emptyRow.hidden = visible > 0;
      }
      if (countEl) {
        countEl.textContent = "Showing " + visible + " of " + rows.length + " official badges";
      }
      updateProgressUI();
      if (shouldSyncUrl) syncUrl();
    }

    /* Hydrate from URL params safely */
    var initParams = new URLSearchParams(window.location.search);
    if (searchEl && initParams.get("q")) {
      searchEl.value = initParams.get("q").slice(0, 60);
    }
    safeSetSelect(catEl, initParams.get("cat") || "all", "all");
    safeSetSelect(sortEl, initParams.get("sort") || "order", "order");
    var doneParam = initParams.get("done") || "";
    if (doneParam) {
      doneParam.split(",").forEach(function (raw) {
        var s = raw.trim();
        if (isValidSlug(s)) checkedSlugs[s] = true;
      });
    }

    tbody.addEventListener("change", function (ev) {
      var target = ev.target;
      if (!target || target.type !== "checkbox") return;
      var tr = target.closest("tr[data-slug]");
      if (!tr) return;
      var slug = tr.getAttribute("data-slug");
      if (isValidSlug(slug)) {
        checkedSlugs[slug] = target.checked;
        updateProgressUI();
        syncUrl();
      }
    });

    if (searchEl) searchEl.addEventListener("input", function () { render(true); });
    if (catEl) catEl.addEventListener("change", function () { render(true); });
    if (sortEl) sortEl.addEventListener("change", function () { render(true); });

    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        if (searchEl) searchEl.value = "";
        safeSetSelect(catEl, "all", "all");
        safeSetSelect(sortEl, "order", "order");
        checkedSlugs = Object.create(null);
        if (statusEl) statusEl.textContent = "";
        if (fallbackWrap) fallbackWrap.hidden = true;
        render(true);
      });
    }

    if (shareBtn) {
      shareBtn.addEventListener("click", function () {
        var url = syncUrl();
        copyTextSafely(url, statusEl, fallbackWrap, fallbackInput);
      });
    }

    window.addEventListener("hashchange", applyHashUnlock);
    render(false);
    applyHashUnlock();
  }

  /* 3. Party Mode & Power-Ups Filter */
  function initPartyFilter() {
    var root = document.getElementById("jb-party-filter");
    if (!root) return;

    var searchEl = document.getElementById("jb-party-search");
    var catEl = document.getElementById("jb-party-cat");
    var sortEl = document.getElementById("jb-party-sort");
    var tbody = document.getElementById("jb-party-tbody");
    var emptyRow = document.getElementById("jb-party-empty");
    var countEl = document.getElementById("jb-party-count");
    var shareBtn = document.getElementById("jb-party-share");
    var resetBtn = document.getElementById("jb-party-reset");
    var statusEl = document.getElementById("jb-party-share-status");
    var fallbackWrap = document.getElementById("jb-party-fallback-wrap");
    var fallbackInput = document.getElementById("jb-party-fallback-input");

    if (!tbody) return;
    var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr[data-cat]"));

    function rowSearchText(tr) {
      var cells = tr.querySelectorAll("td");
      var parts = [];
      for (var i = 0; i < cells.length; i += 1) {
        parts.push((cells[i].textContent || "").trim());
      }
      return parts.join(" ").toLowerCase();
    }

    function syncUrl() {
      var params = new URLSearchParams();
      var q = searchEl ? searchEl.value.trim() : "";
      var cat = catEl ? catEl.value : "all";
      var sort = sortEl ? sortEl.value : "order";
      if (q) params.set("q", q);
      if (cat && cat !== "all") params.set("cat", cat);
      if (sort && sort !== "order") params.set("sort", sort);
      var qs = params.toString();
      var nextUrl = window.location.pathname + (qs ? "?" + qs : "");
      try {
        window.history.replaceState(null, "", nextUrl);
      } catch (_err) {
        /* ignore */
      }
      return window.location.origin + nextUrl;
    }

    function render(shouldSync) {
      var q = (searchEl ? searchEl.value : "").trim().toLowerCase();
      var cat = catEl ? catEl.value : "all";
      var sortMode = sortEl ? sortEl.value : "order";
      var sorted = rows.slice().sort(function (a, b) {
        var na = (a.getAttribute("data-name") || "").toLowerCase();
        var nb = (b.getAttribute("data-name") || "").toLowerCase();
        if (sortMode === "az") return na < nb ? -1 : (na > nb ? 1 : 0);
        if (sortMode === "za") return na > nb ? -1 : (na < nb ? 1 : 0);
        return parseInt(a.getAttribute("data-order") || "0", 10) - parseInt(b.getAttribute("data-order") || "0", 10);
      });
      var visible = 0;
      sorted.forEach(function (tr) {
        tbody.appendChild(tr);
        var matchCat = cat === "all" || tr.getAttribute("data-cat") === cat;
        var matchQ = !q || rowSearchText(tr).indexOf(q) !== -1;
        var show = matchCat && matchQ;
        tr.hidden = !show;
        if (show) visible += 1;
      });
      if (emptyRow) {
        tbody.appendChild(emptyRow);
        emptyRow.hidden = visible > 0;
      }
      if (countEl) {
        countEl.textContent = "Showing " + visible + " of " + rows.length + " modes & power-ups";
      }
      if (shouldSync) syncUrl();
    }

    var initParams = new URLSearchParams(window.location.search);
    if (searchEl && initParams.get("q")) {
      searchEl.value = initParams.get("q").slice(0, 60);
    }
    safeSetSelect(catEl, initParams.get("cat") || "all", "all");
    safeSetSelect(sortEl, initParams.get("sort") || "order", "order");

    if (searchEl) searchEl.addEventListener("input", function () { render(true); });
    if (catEl) catEl.addEventListener("change", function () { render(true); });
    if (sortEl) sortEl.addEventListener("change", function () { render(true); });

    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        if (searchEl) searchEl.value = "";
        safeSetSelect(catEl, "all", "all");
        safeSetSelect(sortEl, "order", "order");
        if (statusEl) statusEl.textContent = "";
        if (fallbackWrap) fallbackWrap.hidden = true;
        render(true);
      });
    }

    if (shareBtn) {
      shareBtn.addEventListener("click", function () {
        var url = syncUrl();
        copyTextSafely(url, statusEl, fallbackWrap, fallbackInput);
      });
    }

    render(false);
  }

  document.addEventListener("DOMContentLoaded", function () {
    initNav();
    initBadgeTracker();
    initPartyFilter();
  });
})();
