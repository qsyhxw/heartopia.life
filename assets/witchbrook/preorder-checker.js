(() => {
  const platformSelect = document.getElementById('wb-buy-platform');
  const regionSelect = document.getElementById('wb-buy-region');
  const shareBtn = document.getElementById('wb-buy-share');
  const resetBtn = document.getElementById('wb-buy-reset');
  const statusOut = document.getElementById('wb-buy-share-status');
  const outTitle = document.getElementById('wb-buy-out-title');
  const outPrice = document.getElementById('wb-buy-out-price');
  const outStatus = document.getElementById('wb-buy-out-status');
  const outSub = document.getElementById('wb-buy-out-sub');
  const outSize = document.getElementById('wb-buy-out-size');
  const outNote = document.getElementById('wb-buy-out-note');
  const storeTable = document.getElementById('storefronts-table');
  const regionTable = document.getElementById('regional-prices-table');

  if (!platformSelect || !regionSelect || !storeTable || !regionTable || !outTitle) return;

  const stores = {};
  for (const row of storeTable.querySelectorAll('tbody tr[data-platform]')) {
    const id = row.dataset.platform;
    if (!id) continue;
    stores[id] = {
      id,
      label: row.dataset.label || '',
      status: row.dataset.status || '',
      price: row.dataset.price || '',
      size: row.dataset.size || '',
      onlineSub: row.dataset.online || '',
      highlights: row.dataset.highlights || '',
    };
  }

  const regions = {};
  for (const row of regionTable.querySelectorAll('tbody tr[data-region]')) {
    const code = row.dataset.region;
    if (!code) continue;
    regions[code] = {
      code,
      label: row.dataset.label || code,
      currency: row.dataset.currency || '',
      eshopPrice: row.dataset.eshopPrice || '',
      notes: row.dataset.notes || '',
      live: true,
    };
  }

  for (const opt of Array.from(regionSelect.options)) {
    const code = opt.value;
    if (code && !regions[code]) {
      regions[code] = {
        code,
        label: opt.dataset.label || opt.textContent || code,
        currency: opt.dataset.currency || '',
        eshopPrice: '',
        notes: opt.dataset.notes || 'Official regional price not yet published.',
        live: false,
      };
    }
  }

  function pickOption(selectEl, rawVal, fallback) {
    if (typeof rawVal === 'string' && rawVal.trim()) {
      const wanted = rawVal.trim().toLowerCase();
      for (const opt of Array.from(selectEl.options)) {
        if (opt.value.toLowerCase() === wanted) {
          selectEl.value = opt.value;
          return opt.value;
        }
      }
    }
    selectEl.value = fallback;
    return fallback;
  }

  function buildShareUrl(platformId, regionCode) {
    const url = new URL(window.location.href);
    url.searchParams.set('platform', platformId);
    url.searchParams.set('region', regionCode);
    url.hash = 'buying-checker';
    return url.toString();
  }

  function syncUrl(platformId, regionCode, clearParams) {
    try {
      const url = new URL(window.location.href);
      if (clearParams) {
        url.searchParams.delete('platform');
        url.searchParams.delete('region');
      } else {
        url.searchParams.set('platform', platformId);
        url.searchParams.set('region', regionCode);
      }
      window.history.replaceState(null, '', url.pathname + url.search + url.hash);
    } catch (_) {
      // Ignore history restrictions in sandboxed/file contexts.
    }
  }

  function render(shouldSyncUrl) {
    const pId = platformSelect.value;
    const rCode = regionSelect.value;
    const store = stores[pId] || stores.switch2 || Object.values(stores)[0];
    const reg = regions[rCode] || regions.US || Object.values(regions)[0];
    if (!store || !reg) return;

    const isNintendo = store.id === 'switch2' || store.id === 'switch1';
    outTitle.textContent = `${store.label} — ${reg.label}`;
    outStatus.textContent = store.status;
    outSub.textContent = store.onlineSub;
    outSize.textContent = store.size;

    if (isNintendo && reg.live) {
      outPrice.textContent = `${reg.eshopPrice} ${reg.currency} (Live on Nintendo eShop; Switch 1 & 2 identical)`;
      outNote.textContent = `${reg.notes} ${store.highlights}`;
    } else if (isNintendo && !reg.live) {
      outPrice.textContent = `Not yet priced on Nintendo eShop (${reg.currency || 'local currency'} pending; $24.99 USD official baseline)`;
      outNote.textContent = `${reg.notes} ${store.highlights}`;
    } else if (store.id === 'xbox') {
      const ref = reg.live
        ? ` For reference only, Nintendo eShop in ${reg.label} lists ${reg.eshopPrice} ${reg.currency}, but Xbox Store has not published a standalone ${reg.currency} price yet.`
        : ` ${reg.notes}`;
      outPrice.textContent = `Coming to Game Pass (PC Game Pass & Ultimate) · Standalone ${reg.currency || 'regional'} price unpublished ($24.99 USD baseline)`;
      outNote.textContent = `${store.highlights}${ref}`;
    } else {
      const ref = reg.live
        ? ` For reference only, Nintendo eShop in ${reg.label} lists ${reg.eshopPrice} ${reg.currency}, while ${store.label} has not published a regional price yet.`
        : ` ${reg.notes}`;
      outPrice.textContent = `Not yet priced on ${store.label} ($24.99 USD official baseline; Wishlist only)`;
      outNote.textContent = `${store.highlights}${ref}`;
    }

    if (shouldSyncUrl) {
      syncUrl(store.id, reg.code, false);
    }
  }

  function fallbackCopy(text) {
    try {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.left = '-9999px';
      document.body.appendChild(ta);
      ta.select();
      const ok = document.execCommand('copy') === true;
      document.body.removeChild(ta);
      return ok;
    } catch (_) {
      return false;
    }
  }

  function setShareStatus(msg) {
    if (statusOut) statusOut.textContent = msg;
  }

  function handleShare() {
    const shareUrl = buildShareUrl(platformSelect.value, regionSelect.value);
    syncUrl(platformSelect.value, regionSelect.value, false);
    try {
      if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        const res = navigator.clipboard.writeText(shareUrl);
        if (res && typeof res.then === 'function') {
          res.then(
            () => setShareStatus('Shareable link copied to clipboard.'),
            () => {
              if (fallbackCopy(shareUrl)) {
                setShareStatus('Shareable link copied to clipboard.');
              } else {
                setShareStatus(`Copy manually: ${shareUrl}`);
              }
            }
          );
          return;
        }
      }
    } catch (_) {
      // Fall through to execCommand fallback.
    }
    if (fallbackCopy(shareUrl)) {
      setShareStatus('Shareable link copied to clipboard.');
    } else {
      setShareStatus(`Copy manually: ${shareUrl}`);
    }
  }

  const params = new URLSearchParams(window.location.search);
  const hadParams = params.has('platform') || params.has('region');
  pickOption(platformSelect, params.get('platform'), 'switch2');
  pickOption(regionSelect, params.get('region'), 'US');

  platformSelect.addEventListener('change', () => {
    setShareStatus('');
    render(true);
  });
  regionSelect.addEventListener('change', () => {
    setShareStatus('');
    render(true);
  });
  if (shareBtn) shareBtn.addEventListener('click', handleShare);
  if (resetBtn) {
    resetBtn.addEventListener('click', () => {
      platformSelect.value = 'switch2';
      regionSelect.value = 'US';
      setShareStatus('Reset to default (Nintendo Switch 2 · United States).');
      syncUrl('switch2', 'US', true);
      render(false);
    });
  }

  render(hadParams);
})();
