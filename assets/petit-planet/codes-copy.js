(function () {
  function markResult(btn, label, ok) {
    const orig = btn.getAttribute("data-orig-label") || btn.textContent || "Copy";
    btn.setAttribute("data-orig-label", orig);
    btn.textContent = label;
    btn.classList.toggle("copied", !!ok);
    clearTimeout(btn._copyTimer);
    btn._copyTimer = setTimeout(function () {
      btn.textContent = orig;
      btn.classList.remove("copied");
    }, 1800);
  }

  function fallbackCopy(code) {
    const ta = document.createElement("textarea");
    ta.value = code;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.focus();
    ta.select();
    let ok = false;
    try {
      ok = document.execCommand("copy") === true;
    } catch (e) {
      ok = false;
    }
    document.body.removeChild(ta);
    return ok;
  }

  function highlightCodeText(btn) {
    const row = btn.closest("tr");
    const pill = row ? row.querySelector(".code-pill") : null;
    if (!pill || !window.getSelection) return;
    try {
      const range = document.createRange();
      range.selectNodeContents(pill);
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
    } catch (e) {}
  }

  function runFallback(btn, code) {
    const copiedLabel = btn.getAttribute("data-copied-label") || "Copied";
    const manualLabel = btn.getAttribute("data-manual-label") || "Copy manually";
    const ok = fallbackCopy(code);
    if (ok) {
      markResult(btn, copiedLabel, true);
    } else {
      highlightCodeText(btn);
      markResult(btn, manualLabel, false);
    }
  }

  document.addEventListener("click", function (ev) {
    const btn = ev.target.closest("[data-copy-code]");
    if (!btn) return;
    const code = btn.getAttribute("data-copy-code");
    if (!code) return;
    const copiedLabel = btn.getAttribute("data-copied-label") || "Copied";

    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      try {
        const res = navigator.clipboard.writeText(code);
        if (res && typeof res.then === "function") {
          res.then(
            function () {
              markResult(btn, copiedLabel, true);
            },
            function () {
              runFallback(btn, code);
            }
          );
        } else {
          markResult(btn, copiedLabel, true);
        }
      } catch (e) {
        runFallback(btn, code);
      }
    } else {
      runFallback(btn, code);
    }
  });
})();
