(() => {
  const searchInput = document.getElementById('wb-char-search');
  const statusSelect = document.getElementById('wb-char-status');
  const resetBtn = document.getElementById('wb-char-reset');
  const statusOut = document.getElementById('wb-char-count');
  const rows = Array.from(document.querySelectorAll('#wb-char-tbody tr'));
  if (!searchInput || !statusSelect || !rows.length) return;

  function applyFilter() {
    const q = searchInput.value.trim().toLowerCase();
    const st = statusSelect.value;
    let shown = 0;
    for (const row of rows) {
      const text = (row.dataset.search || row.textContent || '').toLowerCase();
      const rowStatus = row.dataset.status || '';
      const okQ = !q || text.includes(q);
      const okS = st === 'all' || rowStatus === st;
      const visible = okQ && okS;
      row.hidden = !visible;
      if (visible) shown += 1;
    }
    if (statusOut) {
      statusOut.textContent = `Showing ${shown} of ${rows.length} romanceable covenmate slots.`;
    }
  }

  searchInput.addEventListener('input', applyFilter);
  statusSelect.addEventListener('change', applyFilter);
  if (resetBtn) {
    resetBtn.addEventListener('click', () => {
      searchInput.value = '';
      statusSelect.value = 'all';
      applyFilter();
      searchInput.focus();
    });
  }
  applyFilter();
})();
