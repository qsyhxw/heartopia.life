(() => {
  const searchInput = document.getElementById('wb-upd-search');
  const catSelect = document.getElementById('wb-upd-cat');
  const sortSelect = document.getElementById('wb-upd-sort');
  const resetBtn = document.getElementById('wb-upd-reset');
  const statusOut = document.getElementById('wb-upd-count');
  const emptyBox = document.getElementById('wb-upd-empty');
  const emptyResetBtn = document.getElementById('wb-upd-empty-reset');
  const tbody = document.getElementById('wb-upd-tbody');
  if (!searchInput || !catSelect || !tbody) return;

  const originalRows = Array.from(tbody.querySelectorAll('tr'));
  if (!originalRows.length) return;

  const norm = (str) =>
    (str || '')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase()
      .trim();

  function rowSearchText(row) {
    const cells = Array.from(row.querySelectorAll('td')).map((td) => td.textContent || '');
    return norm(cells.join(' '));
  }

  function sortRows(rows) {
    const mode = sortSelect ? sortSelect.value : 'newest';
    const sorted = rows.slice();
    if (mode === 'oldest') {
      sorted.sort((a, b) => (a.dataset.date || '').localeCompare(b.dataset.date || ''));
    } else {
      sorted.sort((a, b) => (b.dataset.date || '').localeCompare(a.dataset.date || ''));
    }
    for (const row of sorted) tbody.appendChild(row);
    return sorted;
  }

  function applyFilter() {
    const q = norm(searchInput.value);
    const cat = catSelect.value;
    const rows = sortRows(originalRows);
    let shown = 0;
    for (const row of rows) {
      const hay = rowSearchText(row);
      const rowCat = row.dataset.category || '';
      const okQ = !q || hay.includes(q);
      const okC = cat === 'all' || rowCat === cat;
      const visible = okQ && okC;
      row.hidden = !visible;
      if (visible) shown += 1;
    }
    if (statusOut) {
      statusOut.textContent = `Showing ${shown} of ${rows.length} official developer updates.`;
    }
    if (emptyBox) {
      emptyBox.hidden = shown > 0;
    }
  }

  function resetAll() {
    searchInput.value = '';
    catSelect.value = 'all';
    if (sortSelect) sortSelect.value = 'newest';
    applyFilter();
    searchInput.focus();
  }

  searchInput.addEventListener('input', applyFilter);
  catSelect.addEventListener('change', applyFilter);
  if (sortSelect) sortSelect.addEventListener('change', applyFilter);
  if (resetBtn) resetBtn.addEventListener('click', resetAll);
  if (emptyResetBtn) emptyResetBtn.addEventListener('click', resetAll);
  applyFilter();
})();
