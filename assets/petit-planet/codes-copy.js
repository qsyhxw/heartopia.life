(function () {
  document.addEventListener("click", function (ev) {
    var btn = ev.target.closest("[data-copy-code]");
    if (!btn) return;
    var code = btn.getAttribute("data-copy-code");
    if (!code) return;
    function markCopied() {
      var orig = btn.getAttribute("data-label") || "Copy";
      btn.setAttribute("data-label", orig);
      btn.textContent = "Copied";
      btn.classList.add("copied");
      setTimeout(function () {
        btn.textContent = orig;
        btn.classList.remove("copied");
      }, 1800);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(code).then(markCopied, function () {
        fallbackCopy(code);
        markCopied();
      });
    } else {
      fallbackCopy(code);
      markCopied();
    }
  });
  function fallbackCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); } catch (e) {}
    document.body.removeChild(ta);
  }
})();
