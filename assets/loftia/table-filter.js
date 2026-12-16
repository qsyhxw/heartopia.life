(function () {
  function initFilter(box) {
    var tableId = box.getAttribute('data-table');
    var table = document.getElementById(tableId);
    if (!table) return;
    var tbody = table.querySelector('tbody');
    if (!tbody) return;
    var rows = Array.prototype.slice.call(tbody.querySelectorAll('tr'));
    var input = box.querySelector('input[type="search"]');
    var select = box.querySelector('select[data-sort]');
    var buttons = Array.prototype.slice.call(box.querySelectorAll('button[data-filter]'));
    var countEl = box.querySelector('[data-count]');
    var active = 'all';

    if (countEl && !countEl.getAttribute('aria-live')) {
      countEl.setAttribute('aria-live', 'polite');
    }

    var colCount = table.querySelectorAll('thead th').length || 1;
    var emptyRow = document.createElement('tr');
    emptyRow.className = 'lf-empty-row';
    emptyRow.hidden = true;
    var emptyCell = document.createElement('td');
    emptyCell.colSpan = colCount;
    emptyCell.textContent = 'No matching entries found. Clear the search box or switch the filter to All.';
    emptyRow.appendChild(emptyCell);
    tbody.appendChild(emptyRow);

    function rowSearchText(row) {
      return Array.prototype.map.call(row.cells, function (c) {
        return (c.textContent || '').trim();
      }).join(' ').toLowerCase();
    }

    function sortRows() {
      if (!select) return;
      var mode = select.value;
      var sorted = rows.slice().sort(function (a, b) {
        if (mode === 'default') {
          return Number(a.getAttribute('data-idx') || 0) - Number(b.getAttribute('data-idx') || 0);
        }
        if (mode === 'num-desc') {
          return Number(b.getAttribute('data-num') || 0) - Number(a.getAttribute('data-num') || 0);
        }
        var ta = (a.cells[0] ? a.cells[0].textContent : '').trim().toLowerCase();
        var tb = (b.cells[0] ? b.cells[0].textContent : '').trim().toLowerCase();
        return mode === 'za' ? tb.localeCompare(ta) : ta.localeCompare(tb);
      });
      sorted.forEach(function (r) { tbody.insertBefore(r, emptyRow); });
    }

    function apply() {
      var q = (input ? input.value : '').trim().toLowerCase();
      var shown = 0;
      rows.forEach(function (row) {
        var cat = (row.getAttribute('data-cat') || '').toLowerCase();
        var text = rowSearchText(row);
        var catOk = active === 'all' || cat.split('|').indexOf(active) !== -1;
        var qOk = !q || text.indexOf(q) !== -1;
        var vis = catOk && qOk;
        row.hidden = !vis;
        if (vis) shown++;
      });
      emptyRow.hidden = shown !== 0;
      if (countEl) countEl.textContent = shown + ' of ' + rows.length + ' entries';
    }

    if (input) input.addEventListener('input', apply);
    if (select) select.addEventListener('change', function () { sortRows(); apply(); });
    buttons.forEach(function (btn) {
      btn.addEventListener('click', function () {
        active = (btn.getAttribute('data-filter') || 'all').toLowerCase();
        buttons.forEach(function (b) {
          var isOn = b === btn;
          b.classList.toggle('is-active', isOn);
          b.setAttribute('aria-pressed', isOn ? 'true' : 'false');
        });
        apply();
      });
    });
    sortRows();
    apply();
  }

  document.querySelectorAll('.lf-filter-bar').forEach(initFilter);
})();
