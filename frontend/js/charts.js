function escHtml(v) {
  return String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}

function renderBarChartSvg(containerId, dataMap, color = "#0F2744") {
  const el = document.getElementById(containerId);
  if (!el) return;
  const entries = Object.entries(dataMap || {});
  if (!entries.length) {
    el.innerHTML = `<div class="muted small">No work order records yet.</div>`;
    return;
  }
  const maxVal = Math.max(1, ...entries.map(([, v]) => Number(v)));
  el.innerHTML = entries.map(([label, val]) => {
    const pct = Math.round((Number(val) / maxVal) * 100);
    return `
      <div class="progress-row">
        <div class="progress-head"><span>${escHtml(label.replaceAll("_", " "))}</span><span>${val}</span></div>
        <div class="progress-track"><div class="progress-fill" style="width:${pct}%;background:${color};"></div></div>
      </div>`;
  }).join("");
}

function renderScoreDonut(containerId, dist) {
  const el = document.getElementById(containerId);
  if (!el) return;
  const buckets = [
    ["90–100 (High)", Number(dist?.["90_100"] || 0), "#16A34A"],
    ["75–89 (Good)", Number(dist?.["75_89"] || 0), "#0D9488"],
    ["50–74 (Needs Improvement)", Number(dist?.["50_74"] || 0), "#D97706"],
    ["Below 50 (Rework)", Number(dist?.["below_50"] || 0), "#DC2626"],
  ];
  const total = buckets.reduce((a, b) => a + b[1], 0);
  if (!total) {
    el.innerHTML = `<div class="muted small">No scored work orders yet.</div>`;
    return;
  }
  let offset = 0;
  const radius = 44;
  const circ = 2 * Math.PI * radius;
  const segs = buckets.filter(b => b[1] > 0).map(([lbl, val, col]) => {
    const len = (val / total) * circ;
    const svg = `<circle cx="60" cy="60" r="${radius}" fill="transparent" stroke="${col}" stroke-width="18" stroke-dasharray="${len} ${circ - len}" stroke-dashoffset="${-offset}" />`;
    offset += len;
    return svg;
  }).join("");

  el.innerHTML = `
    <div style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;">
      <svg width="120" height="120" viewBox="0 0 120 120" style="transform:rotate(-90deg);">
        <circle cx="60" cy="60" r="${radius}" fill="transparent" stroke="#E2E8F0" stroke-width="18"/>
        ${segs}
      </svg>
      <div style="flex:1;min-width:150px;">
        ${buckets.map(([lbl, val, col]) => `
          <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:4px;">
            <span><span style="display:inline-block;width:10px;height:10px;border-radius:3px;background:${col};margin-right:6px;"></span>${lbl}</span>
            <strong>${val}</strong>
          </div>`).join("")}
      </div>
    </div>`;
}

function renderPerfList(containerId, rows, nameKey) {
  const el = document.getElementById(containerId);
  if (!el) return;
  if (!rows || !rows.length) {
    el.innerHTML = `<div class="muted small">No performance data yet.</div>`;
    return;
  }
  el.innerHTML = rows.map(r => {
    const avg = r.avg_quality_score;
    const pct = avg !== null && avg !== undefined ? Math.min(100, Math.max(0, Number(avg))) : 0;
    return `
      <div class="progress-row">
        <div class="progress-head">
          <span>${escHtml(r[nameKey])} (${r.total_work_orders} WOs)</span>
          <span>${avg !== null && avg !== undefined ? avg + "%" : "N/A"}</span>
        </div>
        <div class="progress-track"><div class="progress-fill" style="width:${pct}%;"></div></div>
      </div>`;
  }).join("");
}

function renderTrendSvg(containerId, points, color = "#0D9488") {
  const el = document.getElementById(containerId);
  if (!el) return;
  if (!points || !points.length) {
    el.innerHTML = `<div class="muted small">No trend history yet.</div>`;
    return;
  }
  const w = 320, h = 110, pad = 18;
  const maxY = Math.max(1, ...points.map(p => Number(p.count)));
  const coords = points.map((p, i) => {
    const x = points.length === 1 ? w / 2 : pad + (i / (points.length - 1)) * (w - pad * 2);
    const y = h - pad - (Number(p.count) / maxY) * (h - pad * 2);
    return { x, y, month: p.month, count: p.count };
  });
  const poly = coords.map(c => `${c.x},${c.y}`).join(" ");
  el.innerHTML = `
    <svg viewBox="0 0 ${w} ${h + 18}" style="width:100%;max-width:360px;">
      <line x1="${pad}" y1="${h - pad}" x2="${w - pad}" y2="${h - pad}" stroke="#CBD5E1" stroke-width="1"/>
      ${coords.length > 1 ? `<polyline fill="none" stroke="${color}" stroke-width="3" points="${poly}"/>` : ""}
      ${coords.map(c => `
        <circle cx="${c.x}" cy="${c.y}" r="4.5" fill="${color}"/>
        <text x="${c.x}" y="${c.y - 8}" text-anchor="middle" font-size="10" fill="#0F2744" font-weight="700">${c.count}</text>
        <text x="${c.x}" y="${h + 10}" text-anchor="middle" font-size="9.5" fill="#64748B">${escHtml(c.month)}</text>
      `).join("")}
    </svg>`;
}
