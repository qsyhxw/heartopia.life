(() => {
  const searchInput = document.getElementById('wb-char-search');
  const statusSelect = document.getElementById('wb-char-status');
  const sortSelect = document.getElementById('wb-char-sort');
  const resetBtn = document.getElementById('wb-char-reset');
  const statusOut = document.getElementById('wb-char-count');
  const emptyBox = document.getElementById('wb-char-empty');
  const emptyResetBtn = document.getElementById('wb-char-empty-reset');
  const tbody = document.getElementById('wb-char-tbody');
  if (!searchInput || !statusSelect || !tbody) return;

  const originalRows = Array.from(tbody.querySelectorAll('tr'));
  if (!originalRows.length) return;

  const norm = (str) =>
    (str || '')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase()
      .trim();

  function sortRows(rows) {
    const mode = sortSelect ? sortSelect.value : 'default';
    const sorted = rows.slice();
    if (mode === 'name-asc') {
      sorted.sort((a, b) => norm(a.dataset.name).localeCompare(norm(b.dataset.name)));
    } else if (mode === 'birthday-asc') {
      sorted.sort((a, b) => Number(a.dataset.season || 999) - Number(b.dataset.season || 999));
    } else if (mode === 'status') {
      sorted.sort((a, b) => (a.dataset.status || '').localeCompare(b.dataset.status || ''));
    } else {
      sorted.sort((a, b) => Number(a.dataset.order || 0) - Number(b.dataset.order || 0));
    }
    for (const row of sorted) tbody.appendChild(row);
    return sorted;
  }

  function applyFilter() {
    const q = norm(searchInput.value);
    const st = statusSelect.value;
    const rows = sortRows(originalRows);
    let shown = 0;
    for (const row of rows) {
      const hay = norm(row.dataset.search || row.textContent || '');
      const rowStatus = row.dataset.status || '';
      const okQ = !q || hay.includes(q);
      const okS = st === 'all' || rowStatus === st;
      const visible = okQ && okS;
      row.hidden = !visible;
      if (visible) shown += 1;
    }
    if (statusOut) {
      statusOut.textContent = `Showing ${shown} of ${rows.length} romanceable covenmate slots.`;
    }
    if (emptyBox) {
      emptyBox.hidden = shown > 0;
    }
  }

  function resetAll() {
    searchInput.value = '';
    statusSelect.value = 'all';
    if (sortSelect) sortSelect.value = 'default';
    applyFilter();
    searchInput.focus();
  }

  searchInput.addEventListener('input', applyFilter);
  statusSelect.addEventListener('change', applyFilter);
  if (sortSelect) sortSelect.addEventListener('change', applyFilter);
  if (resetBtn) resetBtn.addEventListener('click', resetAll);
  if (emptyResetBtn) emptyResetBtn.addEventListener('click', resetAll);
  applyFilter();
})();
