(() => {
  const PRESETS = [
    { id: "1x1-1", label: "1:1 Square — 30x30 (1x Precision)", w: 30, h: 30 },
    { id: "1x1-2", label: "1:1 Square — 50x50 (2x Precision)", w: 50, h: 50 },
    { id: "1x1-3", label: "1:1 Square — 100x100 (3x Precision)", w: 100, h: 100 },
    { id: "1x1-4", label: "1:1 Square — 150x150 (4x Precision)", w: 150, h: 150 },
    { id: "16x9-1", label: "16:9 Landscape — 30x18 (1x Precision)", w: 30, h: 18 },
    { id: "16x9-2", label: "16:9 Landscape — 50x28 (2x Precision)", w: 50, h: 28 },
    { id: "16x9-3", label: "16:9 Landscape — 100x56 (3x Precision)", w: 100, h: 56 },
    { id: "16x9-4", label: "16:9 Landscape — 140x84 (4x Precision)", w: 140, h: 84 },
    { id: "4x3-1", label: "4:3 Landscape — 30x24 (1x Precision)", w: 30, h: 24 },
    { id: "4x3-2", label: "4:3 Landscape — 50x38 (2x Precision)", w: 50, h: 38 },
    { id: "4x3-3", label: "4:3 Landscape — 100x76 (3x Precision)", w: 100, h: 76 },
    { id: "4x3-4", label: "4:3 Landscape — 150x114 (4x Precision)", w: 150, h: 114 }
  ];

  const presetSelect = document.getElementById("ap-preset");
  const fileInput = document.getElementById("ap-image");
  const colorsInput = document.getElementById("ap-colors");
  const fitSelect = document.getElementById("ap-fit");
  const gridCheck = document.getElementById("ap-grid");
  const rulersCheck = document.getElementById("ap-rulers");
  const sampleBtn = document.getElementById("ap-sample");
  const downloadBtn = document.getElementById("ap-download");
  const canvas = document.getElementById("ap-canvas");
  const statusEl = document.getElementById("ap-status");
  const paletteBody = document.getElementById("ap-palette-body");
  const menuBtn = document.getElementById("ap-menu-toggle");
  const mobileMenu = document.getElementById("ap-mobile-menu");

  if (menuBtn && mobileMenu) {
    menuBtn.addEventListener("click", () => {
      const open = mobileMenu.classList.toggle("open");
      menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  if (!canvas || !presetSelect) return;
  const ctx = canvas.getContext("2d");

  let sourceImage = null;
  let lastGrid = null;

  function currentPreset() {
    return PRESETS.find((p) => p.id === presetSelect.value) || PRESETS[0];
  }

  function clampColors(val) {
    const n = Number(val);
    if (!Number.isFinite(n)) return 12;
    return Math.max(4, Math.min(24, Math.round(n)));
  }

  function buildSampleImage() {
    const off = document.createElement("canvas");
    off.width = 240;
    off.height = 240;
    const octx = off.getContext("2d");
    // Sky
    octx.fillStyle = "#8ecae6";
    octx.fillRect(0, 0, 240, 150);
    // Sun
    octx.fillStyle = "#ffb703";
    octx.beginPath();
    octx.arc(192, 46, 26, 0, Math.PI * 2);
    octx.fill();
    // Hills & grass
    octx.fillStyle = "#74a57f";
    octx.fillRect(0, 145, 240, 95);
    octx.fillStyle = "#52796f";
    octx.fillRect(0, 198, 240, 42);
    // Cottage walls
    octx.fillStyle = "#fff1e6";
    octx.fillRect(62, 112, 112, 82);
    // Cottage roof
    octx.fillStyle = "#c8553d";
    octx.beginPath();
    octx.moveTo(46, 116);
    octx.lineTo(118, 58);
    octx.lineTo(190, 116);
    octx.closePath();
    octx.fill();
    // Door & window
    octx.fillStyle = "#6f4e37";
    octx.fillRect(104, 148, 28, 46);
    octx.fillStyle = "#ffd166";
    octx.fillRect(74, 134, 20, 20);
    octx.fillRect(142, 134, 20, 20);
    // Flowers
    octx.fillStyle = "#ef476f";
    for (const [fx, fy] of [[28, 178], [46, 188], [198, 174], [214, 186]]) {
      octx.fillRect(fx, fy, 10, 10);
    }
    return off;
  }

  function quantize(data, maxColors) {
    const counts = new Map();
    for (let i = 0; i < data.length; i += 4) {
      const r = Math.min(255, Math.round(data[i] / 24) * 24);
      const g = Math.min(255, Math.round(data[i + 1] / 24) * 24);
      const b = Math.min(255, Math.round(data[i + 2] / 24) * 24);
      const key = `${r},${g},${b}`;
      counts.set(key, (counts.get(key) || 0) + 1);
    }
    const palette = [...counts.entries()]
      .sort((a, b) => b[1] - a[1])
      .slice(0, maxColors)
      .map(([k]) => k.split(",").map(Number));
    return palette.length ? palette : [[255, 255, 255]];
  }

  function nearestIndex(r, g, b, palette) {
    let bestIdx = 0;
    let bestDist = Infinity;
    for (let i = 0; i < palette.length; i++) {
      const dr = r - palette[i][0];
      const dg = g - palette[i][1];
      const db = b - palette[i][2];
      const d = dr * dr + dg * dg + db * db;
      if (d < bestDist) {
        bestDist = d;
        bestIdx = i;
      }
    }
    return bestIdx;
  }

  function toHex(rgb) {
    return "#" + rgb.map((v) => v.toString(16).padStart(2, "0")).join("").toUpperCase();
  }

  function drawGridCanvas(targetCanvas, grid, cellSize, showGrid, showRulers) {
    const margin = showRulers ? 28 : 0;
    targetCanvas.width = margin + grid.w * cellSize;
    targetCanvas.height = margin + grid.h * cellSize;
    const tctx = targetCanvas.getContext("2d");
    tctx.fillStyle = "#fff8f0";
    tctx.fillRect(0, 0, targetCanvas.width, targetCanvas.height);

    tctx.imageSmoothingEnabled = false;
    tctx.drawImage(grid.small, margin, margin, grid.w * cellSize, grid.h * cellSize);

    if (showGrid && cellSize >= 3) {
      for (let x = 0; x <= grid.w; x++) {
        tctx.strokeStyle = x % 10 === 0 ? "rgba(63, 51, 38, 0.55)" : "rgba(63, 51, 38, 0.16)";
        tctx.lineWidth = x % 10 === 0 ? 1.2 : 0.7;
        tctx.beginPath();
        tctx.moveTo(margin + x * cellSize + 0.5, margin);
        tctx.lineTo(margin + x * cellSize + 0.5, margin + grid.h * cellSize);
        tctx.stroke();
      }
      for (let y = 0; y <= grid.h; y++) {
        tctx.strokeStyle = y % 10 === 0 ? "rgba(63, 51, 38, 0.55)" : "rgba(63, 51, 38, 0.16)";
        tctx.lineWidth = y % 10 === 0 ? 1.2 : 0.7;
        tctx.beginPath();
        tctx.moveTo(margin, margin + y * cellSize + 0.5);
        tctx.lineTo(margin + grid.w * cellSize, margin + y * cellSize + 0.5);
        tctx.stroke();
      }
    }

    if (showRulers) {
      tctx.fillStyle = "#5d4e37";
      tctx.font = "bold 11px system-ui, sans-serif";
      tctx.textAlign = "center";
      tctx.textBaseline = "middle";
      const step = grid.w >= 100 ? 20 : 10;
      for (let x = 0; x <= grid.w; x += step) {
        if (x === 0) continue;
        tctx.fillText(String(x), margin + x * cellSize, margin / 2);
      }
      tctx.textAlign = "right";
      for (let y = 0; y <= grid.h; y += step) {
        if (y === 0) continue;
        tctx.fillText(String(y), margin - 5, margin + y * cellSize);
      }
    }
  }

  function renderPaletteTable(paletteCounts, totalPixels) {
    if (!paletteBody) return;
    paletteBody.textContent = "";
    paletteCounts.forEach((entry, idx) => {
      const tr = document.createElement("tr");
      const tdRank = document.createElement("td");
      tdRank.textContent = String(idx + 1);

      const tdColor = document.createElement("td");
      const chip = document.createElement("span");
      chip.className = "swatch-chip";
      chip.style.background = entry.hex;
      tdColor.appendChild(chip);
      tdColor.appendChild(document.createTextNode(entry.hex));

      const tdPixels = document.createElement("td");
      tdPixels.textContent = entry.count.toLocaleString("en-US");

      const tdShare = document.createElement("td");
      const pct = ((entry.count / totalPixels) * 100).toFixed(1);
      tdShare.textContent = `${pct}%`;

      const tdTip = document.createElement("td");
      tdTip.textContent = idx === 0 ? "Bucket-fill base first" : idx <= 2 ? "Large background fill" : "Detail pixels";

      tr.append(tdRank, tdColor, tdPixels, tdShare, tdTip);
      paletteBody.appendChild(tr);
    });
  }

  function render() {
    if (!sourceImage) return;
    const preset = currentPreset();
    const maxColors = clampColors(colorsInput.value);
    colorsInput.value = String(maxColors);

    const small = document.createElement("canvas");
    small.width = preset.w;
    small.height = preset.h;
    const sctx = small.getContext("2d");
    sctx.fillStyle = "#ffffff";
    sctx.fillRect(0, 0, preset.w, preset.h);

    const scale =
      fitSelect.value === "cover"
        ? Math.max(preset.w / sourceImage.width, preset.h / sourceImage.height)
        : Math.min(preset.w / sourceImage.width, preset.h / sourceImage.height);
    const dw = sourceImage.width * scale;
    const dh = sourceImage.height * scale;
    sctx.imageSmoothingEnabled = true;
    sctx.drawImage(sourceImage, (preset.w - dw) / 2, (preset.h - dh) / 2, dw, dh);

    const imgData = sctx.getImageData(0, 0, preset.w, preset.h);
    const palette = quantize(imgData.data, maxColors);
    const counts = new Array(palette.length).fill(0);

    for (let i = 0; i < imgData.data.length; i += 4) {
      const idx = nearestIndex(imgData.data[i], imgData.data[i + 1], imgData.data[i + 2], palette);
      counts[idx] += 1;
      imgData.data[i] = palette[idx][0];
      imgData.data[i + 1] = palette[idx][1];
      imgData.data[i + 2] = palette[idx][2];
      imgData.data[i + 3] = 255;
    }
    sctx.putImageData(imgData, 0, 0);

    const paletteCounts = palette
      .map((rgb, i) => ({ hex: toHex(rgb), count: counts[i] }))
      .filter((x) => x.count > 0)
      .sort((a, b) => b.count - a.count);

    lastGrid = { w: preset.w, h: preset.h, small, preset };
    const cellSize = Math.max(3, Math.floor(Math.min(540 / preset.w, 420 / preset.h)));
    drawGridCanvas(canvas, lastGrid, cellSize, gridCheck.checked, rulersCheck.checked);

    const totalPixels = preset.w * preset.h;
    if (statusEl) {
      statusEl.textContent = `Active grid: ${preset.w}x${preset.h} (${totalPixels.toLocaleString("en-US")} pixels) · ${paletteCounts.length} colors · Browser-only reference (no game input)`;
    }
    renderPaletteTable(paletteCounts, totalPixels);
  }

  fileInput.addEventListener("change", (ev) => {
    const file = ev.target.files && ev.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      const img = new Image();
      img.onload = () => {
        sourceImage = img;
        render();
      };
      img.src = reader.result;
    };
    reader.readAsDataURL(file);
  });

  sampleBtn.addEventListener("click", () => {
    sourceImage = buildSampleImage();
    render();
  });

  [presetSelect, colorsInput, fitSelect, gridCheck, rulersCheck].forEach((el) => {
    if (el) el.addEventListener("change", render);
  });

  downloadBtn.addEventListener("click", () => {
    if (!lastGrid) return;
    const exportCanvas = document.createElement("canvas");
    const exportCell = lastGrid.w >= 100 ? 8 : 14;
    drawGridCanvas(exportCanvas, lastGrid, exportCell, gridCheck.checked, rulersCheck.checked);
    const link = document.createElement("a");
    link.download = `heartopia-pixel-grid-${lastGrid.w}x${lastGrid.h}.png`;
    link.href = exportCanvas.toDataURL("image/png");
    link.click();
  });

  // Render sample grid immediately so visitors can test bucket-fill order & presets right away
  sourceImage = buildSampleImage();
  render();
})();
