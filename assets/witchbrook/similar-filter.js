(() => {
  const searchInput = document.getElementById('wb-sim-search');
  const sortSelect = document.getElementById('wb-sim-sort');
  const resetBtn = document.getElementById('wb-sim-reset');
  const statusOut = document.getElementById('wb-sim-count');
  const emptyBox = document.getElementById('wb-sim-empty');
  const emptyResetBtn = document.getElementById('wb-sim-empty-reset');
  const tbody = document.getElementById('wb-sim-tbody');
  const chipBtns = Array.from(document.querySelectorAll('[data-sim-filter]'));
  if (!searchInput || !tbody) return;

  const originalRows = Array.from(tbody.querySelectorAll('tr'));
  if (!originalRows.length) return;

  let activeFilter = 'all';

  const norm = (str) =>
    (str || '')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase()
      .trim();

  function rowSearchText(row) {
    const cells = Array.from(row.querySelectorAll('td')).map((td) => td.textContent || '');
    return norm(cells.join(' ') + ' ' + (row.dataset.tags || ''));
  }

  function matchesFilter(row, mode) {
    if (mode === 'all') return true;
    if (mode === 'upcoming') return row.dataset.status === 'upcoming';
    if (mode === 'playable') return row.dataset.status === 'playable';
    if (mode === 'coop') return row.dataset.coop === 'yes';
    if (mode === 'switch') return row.dataset.switch === 'yes';
    if (mode === 'demo') return row.dataset.demo === 'yes';
    return true;
  }

  function sortRows(rows) {
    const mode = sortSelect ? sortSelect.value : 'timeline';
    const sorted = rows.slice();
    if (mode === 'name') {
      sorted.sort((a, b) => (a.dataset.name || '').localeCompare(b.dataset.name || ''));
    } else if (mode === 'price-asc') {
      sorted.sort((a, b) => Number(a.dataset.priceSort || 999) - Number(b.dataset.priceSort || 999));
    } else if (mode === 'newest') {
      sorted.sort((a, b) => (b.dataset.dateSort || '').localeCompare(a.dataset.dateSort || ''));
    } else {
      sorted.sort((a, b) => Number(a.dataset.order || 0) - Number(b.dataset.order || 0));
    }
    for (const row of sorted) tbody.appendChild(row);
    return sorted;
  }

  function updateChips() {
    for (const btn of chipBtns) {
      const isActive = btn.dataset.simFilter === activeFilter;
      btn.setAttribute('aria-pressed', isActive ? 'true' : 'false');
      btn.classList.toggle('is-active', isActive);
    }
  }

  function applyFilter() {
    const q = norm(searchInput.value);
    const rows = sortRows(originalRows);
    let shown = 0;
    for (const row of rows) {
      const okQ = !q || rowSearchText(row).includes(q);
      const okF = matchesFilter(row, activeFilter);
      const visible = okQ && okF;
      row.hidden = !visible;
      if (visible) shown += 1;
    }
    if (statusOut) {
      statusOut.textContent = `Showing ${shown} of ${rows.length} verified games like Witchbrook.`;
    }
    if (emptyBox) {
      emptyBox.hidden = shown > 0;
    }
    updateChips();
  }

  function resetAll(focusSearch = true) {
    searchInput.value = '';
    activeFilter = 'all';
    if (sortSelect) sortSelect.value = 'timeline';
    applyFilter();
    if (focusSearch) searchInput.focus();
  }

  function revealHashTarget() {
    const rawHash = (window.location.hash || '').slice(1);
    if (!rawHash) return;
    const target = document.getElementById(rawHash);
    if (!target || !tbody.contains(target)) return;
    if (target.hidden) {
      resetAll(false);
    }
    target.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }

  for (const btn of chipBtns) {
    btn.addEventListener('click', () => {
      activeFilter = btn.dataset.simFilter || 'all';
      applyFilter();
    });
  }

  document.addEventListener('click', (ev) => {
    const link = ev.target && ev.target.closest ? ev.target.closest('a[href^="#game-"]') : null;
    if (!link) return;
    const id = link.getAttribute('href').slice(1);
    const target = document.getElementById(id);
    if (target && tbody.contains(target) && target.hidden) {
      resetAll(false);
    }
  });

  searchInput.addEventListener('input', applyFilter);
  if (sortSelect) sortSelect.addEventListener('change', applyFilter);
  if (resetBtn) resetBtn.addEventListener('click', () => resetAll(true));
  if (emptyResetBtn) emptyResetBtn.addEventListener('click', () => resetAll(true));
  window.addEventListener('hashchange', revealHashTarget);

  applyFilter();
  revealHashTarget();
})();
