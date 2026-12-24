(function () {
  "use strict";

  const payload = window.heartopiaSpreadsheetData;
  if (!payload || !Array.isArray(payload.sheets) || !payload.sheets.length) {
    return;
  }

  const sheetMap = new Map(payload.sheets.map(function (s) { return [s.id, s]; }));
  const state = {
    sheetId: payload.sheets[0].id,
    query: "",
    filterVal: "all",
    progressMode: "all",
    sortKey: payload.sheets[0].defaultSort.key,
    sortDir: payload.sheets[0].defaultSort.dir,
    showAll: false
  };

  const PAGE_LIMIT = 60;

  const tabsEl = document.getElementById("sheet-tabs");
  const searchEl = document.getElementById("sheet-search");
  const filterSelectEl = document.getElementById("sheet-filter");
  const filterLabelEl = document.getElementById("sheet-filter-label");
  const progressEl = document.getElementById("sheet-progress");
  const sortEl = document.getElementById("sheet-sort");
  const statusEl = document.getElementById("sheet-status");
  const feedbackEl = document.getElementById("copy-feedback");
  const manualBoxEl = document.getElementById("manual-copy-box");
  const manualAreaEl = document.getElementById("manual-copy-text");
  const theadEl = document.getElementById("sheet-thead");
  const tbodyEl = document.getElementById("sheet-tbody");
  const showAllBtn = document.getElementById("sheet-show-all");
  const sourceLinkEl = document.getElementById("sheet-source-link");
  const resetBtn = document.getElementById("sheet-reset");
  const dlCurrentBtn = document.getElementById("export-current-csv");
  const copyTsvBtn = document.getElementById("copy-sheets-tsv");
  const dlMasterBtn = document.getElementById("export-master-csv");
  const totalCollectedEl = document.getElementById("hero-collected-count");
  const menuBtn = document.getElementById("mobile-menu-toggle");
  const mobileMenu = document.getElementById("mobile-menu");

  if (menuBtn && mobileMenu) {
    menuBtn.addEventListener("click", function () {
      const open = !mobileMenu.hidden;
      mobileMenu.hidden = open;
      menuBtn.setAttribute("aria-expanded", String(!open));
    });
  }

  function normKey(val) {
    return String(val || "").replace(/\s+/g, " ").trim().toLowerCase();
  }

  function readSavedArray(storageKey) {
    try {
      const raw = window.localStorage.getItem(storageKey);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed.filter(Boolean) : [];
    } catch (e) {
      return [];
    }
  }

  function writeSavedArray(storageKey, list) {
    try {
      window.localStorage.setItem(storageKey, JSON.stringify(Array.from(new Set(list))));
      return true;
    } catch (e) {
      return false;
    }
  }

  function getSavedSet(sheet) {
    const arr = readSavedArray(sheet.storageKey);
    return new Set(arr.map(normKey));
  }

  function isRowCollected(sheet, row, savedSet) {
    return savedSet.has(normKey(row.progressId));
  }

  function toggleRowCollected(sheet, row, checked) {
    const arr = readSavedArray(sheet.storageKey);
    const targetNorm = normKey(row.progressId);
    const filtered = arr.filter(function (v) { return normKey(v) !== targetNorm; });
    if (checked) {
      filtered.push(row.progressId);
    }
    writeSavedArray(sheet.storageKey, filtered);
    updateCollectedHero();
  }

  function updateCollectedHero() {
    if (!totalCollectedEl) return;
    let totalDone = 0;
    let totalAll = 0;
    payload.sheets.forEach(function (sheet) {
      const savedSet = getSavedSet(sheet);
      totalAll += sheet.rows.length;
      sheet.rows.forEach(function (row) {
        if (isRowCollected(sheet, row, savedSet)) totalDone += 1;
      });
    });
    totalCollectedEl.textContent = totalDone + " / " + totalAll + " tracked";
  }

  function formatCellValue(col, value) {
    if (value === null || value === undefined || value === "") {
      return "-";
    }
    if (col.type === "number") {
      const num = Number(value);
      if (Number.isFinite(num)) {
        return num.toLocaleString("en-US");
      }
    }
    return String(value);
  }

  function safeSpreadsheetCell(val) {
    const text = val === null || val === undefined ? "" : String(val);
    if (/^[=+\-@\t\r]/.test(text)) {
      return "'" + text;
    }
    return text;
  }

  function csvEscape(val) {
    const text = safeSpreadsheetCell(val);
    if (/[",\r\n]/.test(text)) {
      return '"' + text.replace(/"/g, '""') + '"';
    }
    return text;
  }

  function tsvEscape(val) {
    return safeSpreadsheetCell(val).replace(/[\t\r\n]+/g, " ");
  }

  function buildSheetCsv(sheet, rows, savedSet) {
    const headers = ["Collected"].concat(sheet.columns.map(function (c) { return c.label; }));
    const lines = [headers.map(csvEscape).join(",")];
    rows.forEach(function (row) {
      const done = isRowCollected(sheet, row, savedSet) ? "Yes" : "No";
      const vals = [done].concat(sheet.columns.map(function (c) {
        const v = row.cells[c.key];
        return v === null || v === undefined ? "" : v;
      }));
      lines.push(vals.map(csvEscape).join(","));
    });
    return "\uFEFF" + lines.join("\r\n") + "\r\n";
  }

  function buildSheetTsv(sheet, rows, savedSet) {
    const headers = ["Collected"].concat(sheet.columns.map(function (c) { return c.label; }));
    const lines = [headers.map(tsvEscape).join("\t")];
    rows.forEach(function (row) {
      const done = isRowCollected(sheet, row, savedSet) ? "Yes" : "No";
      const vals = [done].concat(sheet.columns.map(function (c) {
        const v = row.cells[c.key];
        return v === null || v === undefined ? "" : v;
      }));
      lines.push(vals.map(tsvEscape).join("\t"));
    });
    return lines.join("\n");
  }

  function buildMasterCsv() {
    const headers = ["Sheet", "Name", "Category / Group", "Location / Source", "Level / Tier", "Price / Value", "Details", "Collected"];
    const lines = [headers.map(csvEscape).join(",")];
    payload.sheets.forEach(function (sheet) {
      const savedSet = getSavedSet(sheet);
      sheet.rows.forEach(function (row) {
        const done = isRowCollected(sheet, row, savedSet) ? "Yes" : "No";
        const vals = [
          sheet.title,
          row.master.name,
          row.master.group,
          row.master.location,
          row.master.level,
          row.master.value,
          row.master.details,
          done
        ];
        lines.push(vals.map(csvEscape).join(","));
      });
    });
    return "\uFEFF" + lines.join("\r\n") + "\r\n";
  }

  function triggerDownload(filename, content) {
    const blob = new Blob([content], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  function setFeedback(msg, isManual, manualContent) {
    if (feedbackEl) {
      feedbackEl.textContent = msg || "";
    }
    if (manualBoxEl && manualAreaEl) {
      if (isManual) {
        manualAreaEl.value = manualContent || "";
        manualBoxEl.hidden = false;
        manualAreaEl.focus();
        manualAreaEl.select();
      } else {
        manualBoxEl.hidden = true;
        manualAreaEl.value = "";
      }
    }
  }

  function copyTextStrict(text, label) {
    function fallbackCopy() {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.top = "-9999px";
      document.body.appendChild(ta);
      ta.select();
      let ok = false;
      try {
        ok = document.execCommand("copy") === true;
      } catch (e) {
        ok = false;
      }
      document.body.removeChild(ta);
      if (ok) {
        setFeedback("Copied " + label + " (paste directly into Google Sheets).", false);
      } else {
        setFeedback("Copy manually from the box below.", true, text);
      }
    }

    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      try {
        const p = navigator.clipboard.writeText(text);
        if (p && typeof p.then === "function") {
          p.then(function () {
            setFeedback("Copied " + label + " (paste directly into Google Sheets).", false);
          }, function () {
            fallbackCopy();
          });
          return;
        }
      } catch (e) {
        fallbackCopy();
        return;
      }
    }
    fallbackCopy();
  }

  function getActiveSheet() {
    return sheetMap.get(state.sheetId) || payload.sheets[0];
  }

  function getFilteredSortedRows(sheet, savedSet) {
    const q = state.query.trim().toLowerCase();
    const filterVal = state.filterVal;
    const progressMode = state.progressMode;

    const matched = sheet.rows.filter(function (row) {
      if (filterVal !== "all" && row.filterValue !== filterVal) {
        return false;
      }
      if (progressMode === "collected" && !isRowCollected(sheet, row, savedSet)) {
        return false;
      }
      if (progressMode === "missing" && isRowCollected(sheet, row, savedSet)) {
        return false;
      }
      if (q && row.searchText.indexOf(q) === -1) {
        return false;
      }
      return true;
    });

    const col = sheet.columns.find(function (c) { return c.key === state.sortKey; }) || sheet.columns[0];
    const dir = state.sortDir === "desc" ? -1 : 1;

    matched.sort(function (a, b) {
      const av = a.cells[col.key];
      const bv = b.cells[col.key];
      const aEmpty = av === null || av === undefined || av === "";
      const bEmpty = bv === null || bv === undefined || bv === "";
      if (aEmpty && bEmpty) return String(a.cells.name || "").localeCompare(String(b.cells.name || ""));
      if (aEmpty) return 1;
      if (bEmpty) return -1;
      if (col.type === "number") {
        const diff = Number(av) - Number(bv);
        if (diff !== 0) return diff * dir;
      } else {
        const cmp = String(av).localeCompare(String(bv), "en", { numeric: true, sensitivity: "base" });
        if (cmp !== 0) return cmp * dir;
      }
      return String(a.cells.name || "").localeCompare(String(b.cells.name || ""));
    });

    return matched;
  }

  function populateSheetControls(sheet) {
    if (filterLabelEl) {
      filterLabelEl.textContent = sheet.filterLabel;
    }
    if (filterSelectEl) {
      filterSelectEl.textContent = "";
      const allOpt = document.createElement("option");
      allOpt.value = "all";
      allOpt.textContent = "All " + sheet.filterLabel.toLowerCase() + " (" + sheet.filterOptions.length + ")";
      filterSelectEl.appendChild(allOpt);
      sheet.filterOptions.forEach(function (opt) {
        const el = document.createElement("option");
        el.value = opt;
        el.textContent = opt;
        filterSelectEl.appendChild(el);
      });
      filterSelectEl.value = sheet.filterOptions.includes(state.filterVal) ? state.filterVal : "all";
      state.filterVal = filterSelectEl.value;
    }
    if (sortEl) {
      sortEl.textContent = "";
      sheet.columns.forEach(function (col) {
        const optAsc = document.createElement("option");
        optAsc.value = col.key + ":asc";
        optAsc.textContent = col.label + " (A-Z / Low-High)";
        sortEl.appendChild(optAsc);
        const optDesc = document.createElement("option");
        optDesc.value = col.key + ":desc";
        optDesc.textContent = col.label + " (Z-A / High-Low)";
        sortEl.appendChild(optDesc);
      });
      sortEl.value = state.sortKey + ":" + state.sortDir;
    }
    if (sourceLinkEl) {
      sourceLinkEl.href = sheet.sourceUrl;
      sourceLinkEl.textContent = "Open full " + sheet.title + " page";
    }
  }

  function renderTabs() {
    if (!tabsEl) return;
    Array.from(tabsEl.querySelectorAll("[data-sheet-id]")).forEach(function (btn) {
      const active = btn.getAttribute("data-sheet-id") === state.sheetId;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
  }

  function renderTable() {
    const sheet = getActiveSheet();
    const savedSet = getSavedSet(sheet);
    const rows = getFilteredSortedRows(sheet, savedSet);
    const doneInSheet = sheet.rows.reduce(function (acc, r) {
      return acc + (isRowCollected(sheet, r, savedSet) ? 1 : 0);
    }, 0);

    // Header
    if (theadEl) {
      theadEl.textContent = "";
      const tr = document.createElement("tr");
      const thCheck = document.createElement("th");
      thCheck.className = "col-check";
      thCheck.textContent = "Done";
      tr.appendChild(thCheck);

      sheet.columns.forEach(function (col) {
        const th = document.createElement("th");
        if (col.type === "number") th.className = "col-num";
        const isSorted = state.sortKey === col.key;
        th.setAttribute("aria-sort", isSorted ? (state.sortDir === "asc" ? "ascending" : "descending") : "none");
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "sort-btn";
        btn.setAttribute("data-sort-col", col.key);
        const lbl = document.createElement("span");
        lbl.textContent = col.label;
        const ind = document.createElement("span");
        ind.className = "sort-indicator";
        ind.textContent = isSorted ? (state.sortDir === "asc" ? "▲" : "▼") : "↕";
        btn.appendChild(lbl);
        btn.appendChild(ind);
        btn.addEventListener("click", function () {
          if (state.sortKey === col.key) {
            state.sortDir = state.sortDir === "asc" ? "desc" : "asc";
          } else {
            state.sortKey = col.key;
            state.sortDir = col.type === "number" ? "desc" : "asc";
          }
          if (sortEl) sortEl.value = state.sortKey + ":" + state.sortDir;
          renderTable();
        });
        th.appendChild(btn);
        tr.appendChild(th);
      });
      theadEl.appendChild(tr);
    }

    // Body
    if (tbodyEl) {
      tbodyEl.textContent = "";
      if (!rows.length) {
        const tr = document.createElement("tr");
        tr.className = "empty-row";
        const td = document.createElement("td");
        td.colSpan = sheet.columns.length + 1;
        td.textContent = "No matching entries in " + sheet.title + ". Clear search or switch filters.";
        tr.appendChild(td);
        tbodyEl.appendChild(tr);
      } else {
        const limit = state.showAll ? rows.length : Math.min(rows.length, PAGE_LIMIT);
        const frag = document.createDocumentFragment();
        for (let i = 0; i < limit; i++) {
          const row = rows[i];
          const collected = isRowCollected(sheet, row, savedSet);
          const tr = document.createElement("tr");
          if (collected) tr.className = "is-collected";

          const tdCheck = document.createElement("td");
          tdCheck.className = "col-check";
          const cb = document.createElement("input");
          cb.type = "checkbox";
          cb.className = "row-check";
          cb.checked = collected;
          cb.setAttribute("aria-label", "Mark " + row.cells.name + " as collected");
          cb.addEventListener("change", function () {
            toggleRowCollected(sheet, row, cb.checked);
            tr.classList.toggle("is-collected", cb.checked);
            if (state.progressMode !== "all") {
              renderTable();
            } else {
              const refreshedSet = getSavedSet(sheet);
              const doneNow = sheet.rows.reduce(function (acc, r) {
                return acc + (isRowCollected(sheet, r, refreshedSet) ? 1 : 0);
              }, 0);
              if (statusEl) {
                statusEl.textContent = "Showing " + limit + " of " + rows.length + " matching " + sheet.title + " (" + doneNow + "/" + sheet.rows.length + " collected)";
              }
            }
          });
          tdCheck.appendChild(cb);
          tr.appendChild(tdCheck);

          sheet.columns.forEach(function (col, idx) {
            const td = document.createElement("td");
            if (col.type === "number") td.className = "col-num";
            if (idx === 0) {
              const wrap = document.createElement("div");
              wrap.className = "cell-entity";
              if (row.image) {
                const img = document.createElement("img");
                img.src = row.image;
                img.alt = "";
                img.width = 34;
                img.height = 34;
                img.loading = "lazy";
                img.className = "cell-icon";
                wrap.appendChild(img);
              }
              const span = document.createElement("span");
              span.textContent = formatCellValue(col, row.cells[col.key]);
              wrap.appendChild(span);
              td.appendChild(wrap);
            } else {
              td.textContent = formatCellValue(col, row.cells[col.key]);
            }
            tr.appendChild(td);
          });
          frag.appendChild(tr);
        }
        tbodyEl.appendChild(frag);
      }
    }

    const visibleCount = rows.length ? (state.showAll ? rows.length : Math.min(rows.length, PAGE_LIMIT)) : 0;
    if (statusEl) {
      statusEl.textContent = "Showing " + visibleCount + " of " + rows.length + " matching " + sheet.title + " (" + doneInSheet + "/" + sheet.rows.length + " collected)";
    }
    if (showAllBtn) {
      if (rows.length > PAGE_LIMIT && !state.showAll) {
        showAllBtn.hidden = false;
        showAllBtn.textContent = "Show all " + rows.length + " rows";
      } else {
        showAllBtn.hidden = true;
      }
    }
  }

  function selectSheet(sheetId, keepQuery) {
    const sheet = sheetMap.get(sheetId);
    if (!sheet) return;
    state.sheetId = sheet.id;
    state.filterVal = "all";
    state.sortKey = sheet.defaultSort.key;
    state.sortDir = sheet.defaultSort.dir;
    state.showAll = false;
    if (!keepQuery) {
      state.query = "";
      if (searchEl) searchEl.value = "";
    }
    setFeedback("", false);
    renderTabs();
    populateSheetControls(sheet);
    renderTable();
  }

  if (tabsEl) {
    tabsEl.addEventListener("click", function (ev) {
      const btn = ev.target.closest("[data-sheet-id]");
      if (!btn) return;
      selectSheet(btn.getAttribute("data-sheet-id"), false);
    });
  }

  if (searchEl) {
    searchEl.addEventListener("input", function () {
      state.query = searchEl.value || "";
      state.showAll = false;
      renderTable();
    });
  }

  if (filterSelectEl) {
    filterSelectEl.addEventListener("change", function () {
      state.filterVal = filterSelectEl.value || "all";
      state.showAll = false;
      renderTable();
    });
  }

  if (progressEl) {
    progressEl.addEventListener("change", function () {
      state.progressMode = progressEl.value || "all";
      state.showAll = false;
      renderTable();
    });
  }

  if (sortEl) {
    sortEl.addEventListener("change", function () {
      const parts = (sortEl.value || "").split(":");
      if (parts.length === 2) {
        state.sortKey = parts[0];
        state.sortDir = parts[1];
        renderTable();
      }
    });
  }

  if (showAllBtn) {
    showAllBtn.addEventListener("click", function () {
      state.showAll = true;
      renderTable();
    });
  }

  if (resetBtn) {
    resetBtn.addEventListener("click", function () {
      const sheet = getActiveSheet();
      state.query = "";
      state.filterVal = "all";
      state.progressMode = "all";
      state.sortKey = sheet.defaultSort.key;
      state.sortDir = sheet.defaultSort.dir;
      state.showAll = false;
      if (searchEl) searchEl.value = "";
      if (filterSelectEl) filterSelectEl.value = "all";
      if (progressEl) progressEl.value = "all";
      if (sortEl) sortEl.value = state.sortKey + ":" + state.sortDir;
      setFeedback("", false);
      renderTable();
    });
  }

  if (dlCurrentBtn) {
    dlCurrentBtn.addEventListener("click", function () {
      const sheet = getActiveSheet();
      const savedSet = getSavedSet(sheet);
      const rows = getFilteredSortedRows(sheet, savedSet);
      const csv = buildSheetCsv(sheet, rows, savedSet);
      triggerDownload("heartopia-" + sheet.id + "-sheet.csv", csv);
      setFeedback("Downloaded heartopia-" + sheet.id + "-sheet.csv (" + rows.length + " rows).", false);
    });
  }

  if (copyTsvBtn) {
    copyTsvBtn.addEventListener("click", function () {
      const sheet = getActiveSheet();
      const savedSet = getSavedSet(sheet);
      const rows = getFilteredSortedRows(sheet, savedSet);
      const tsv = buildSheetTsv(sheet, rows, savedSet);
      copyTextStrict(tsv, rows.length + " " + sheet.title + " rows");
    });
  }

  if (dlMasterBtn) {
    dlMasterBtn.addEventListener("click", function () {
      const csv = buildMasterCsv();
      triggerDownload("heartopia-master-guide-spreadsheet.csv", csv);
      setFeedback("Downloaded heartopia-master-guide-spreadsheet.csv (" + payload.totalEntries + " rows across " + payload.sheets.length + " sheets).", false);
    });
  }

  // Expose pure helpers for automated verification
  window.heartopiaSpreadsheetApi = {
    getState: function () { return Object.assign({}, state); },
    selectSheet: selectSheet,
    buildSheetCsv: function () {
      const sheet = getActiveSheet();
      const savedSet = getSavedSet(sheet);
      return buildSheetCsv(sheet, getFilteredSortedRows(sheet, savedSet), savedSet);
    },
    buildSheetTsv: function () {
      const sheet = getActiveSheet();
      const savedSet = getSavedSet(sheet);
      return buildSheetTsv(sheet, getFilteredSortedRows(sheet, savedSet), savedSet);
    },
    buildMasterCsv: buildMasterCsv
  };

  // Init from URL parameters (?sheet=fish&q=shark or #sheet-fish)
  const params = new URLSearchParams(window.location.search);
  const hashSheet = (window.location.hash || "").replace(/^#sheet-/, "");
  const initialSheet = params.get("sheet") || (sheetMap.has(hashSheet) ? hashSheet : payload.sheets[0].id);
  const initialQuery = params.get("q") || params.get("search") || "";

  window.addEventListener("hashchange", function () {
    const nextId = (window.location.hash || "").replace(/^#sheet-/, "");
    if (sheetMap.has(nextId)) {
      selectSheet(nextId, false);
    }
  });

  if (initialQuery && searchEl) {
    state.query = initialQuery;
    searchEl.value = initialQuery;
  }
  selectSheet(sheetMap.has(initialSheet) ? initialSheet : payload.sheets[0].id, Boolean(initialQuery));
  updateCollectedHero();
})();
