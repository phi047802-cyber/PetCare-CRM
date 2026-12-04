/* PetCare CRM 2.0 - Offline Visual Widgets (QR Passport SVG & KPI SVG Charts) */
(function (global) {
  function fmtShortVND(n) {
    const val = Number(n || 0);
    if (val >= 1000000) return (val / 1000000).toFixed(1).replace(/\.0$/, '') + 'tr';
    if (val >= 1000) return Math.round(val / 1000) + 'k';
    return String(val);
  }

  function escapeHtml(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  /**
   * Generates a crisp offline 21x21 QR-style SVG verification matrix with standard 7x7 finder patterns.
   */
  function renderQRCodeSVG(seedText, size = 120) {
    const N = 21;
    const grid = Array.from({ length: N }, () => Array(N).fill(false));

    function drawFinder(r0, c0) {
      for (let r = 0; r < 7; r++) {
        for (let c = 0; c < 7; c++) {
          const border = r === 0 || r === 6 || c === 0 || c === 6;
          const inner = r >= 2 && r <= 4 && c >= 2 && c <= 4;
          grid[r0 + r][c0 + c] = border || inner;
        }
      }
    }
    drawFinder(0, 0);
    drawFinder(0, N - 7);
    drawFinder(N - 7, 0);

    for (let i = 8; i < N - 8; i++) {
      grid[6][i] = i % 2 === 0;
      grid[i][6] = i % 2 === 0;
    }

    // Deterministic bit stream from seedText
    let h = 2166136261;
    const txt = String(seedText || 'PETCARE');
    for (let i = 0; i < txt.length; i++) {
      h ^= txt.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }

    const inReserved = (r, c) =>
      (r < 8 && c < 8) || (r < 8 && c >= N - 8) || (r >= N - 8 && c < 8) || r === 6 || c === 6;

    for (let r = 0; r < N; r++) {
      for (let c = 0; c < N; c++) {
        if (inReserved(r, c)) continue;
        h ^= (r * 31 + c * 17 + 7);
        h = Math.imul(h, 16777619) >>> 0;
        grid[r][c] = (h & 3) !== 0 && (h & 1) === 1;
      }
    }

    let rects = '';
    for (let r = 0; r < N; r++) {
      for (let c = 0; c < N; c++) {
        if (grid[r][c]) {
          rects += `<rect x="${c + 1}" y="${r + 1}" width="1" height="1" rx="0.12" fill="#1C1917"/>`;
        }
      }
    }
    const vb = N + 2;
    return `<svg width="${size}" height="${size}" viewBox="0 0 ${vb} ${vb}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="QR Code" class="rounded-lg border border-[#EAE6DF] bg-white">${rects}</svg>`;
  }

  /**
   * Pure SVG Bar Chart of Service Revenue & Visit Volume by Category.
   */
  function renderRevenueBarChartSVG(visits) {
    const groups = [
      { key: 'Grooming', match: s => /groom/i.test(s), color: '#0D9488' },
      { key: 'Spa', match: s => /spa|tắm/i.test(s), color: '#10B981' },
      { key: 'Nail & Ear', match: s => /nail|móng|tai/i.test(s), color: '#D97706' },
      { key: 'Vaccine', match: s => /vac|tiêm/i.test(s), color: '#0284C7' },
      { key: 'Khác', match: () => true, color: '#78716C' },
    ];
    const agg = groups.map(g => ({ label: g.key, color: g.color, revenue: 0, orig: 0, count: 0 }));

    (visits || []).forEach(v => {
      const name = String(v.serviceName || v.service_type || '');
      const idx = groups.findIndex(g => g.match(name));
      const target = agg[idx >= 0 ? idx : agg.length - 1];
      target.revenue += Number(v.final ?? v.final_price ?? 0);
      target.orig += Number(v.orig ?? v.original_price ?? 0);
      target.count += 1;
    });

    const maxVal = Math.max(1, ...agg.map(a => Math.max(a.revenue, a.orig)));
    const W = 440, H = 190, padL = 18, padR = 18, padT = 26, padB = 38;
    const chartW = W - padL - padR;
    const chartH = H - padT - padB;
    const slotW = chartW / agg.length;
    const barW = Math.min(38, slotW * 0.56);

    let svgBody = `<line x1="${padL}" y1="${padT + chartH}" x2="${W - padR}" y2="${padT + chartH}" stroke="#EAE6DF" stroke-width="1"/>`;
    agg.forEach((item, i) => {
      const cx = padL + i * slotW + slotW / 2;
      const val = item.orig > 0 ? item.orig : item.revenue;
      const bh = Math.max(val > 0 ? 6 : 2, (val / maxVal) * chartH);
      const y = padT + chartH - bh;
      const netBh = item.revenue > 0 ? Math.max(4, (item.revenue / maxVal) * chartH) : 0;
      const netY = padT + chartH - netBh;

      svgBody += `
        <g class="pc-chart-bar">
          <rect x="${(cx - barW / 2).toFixed(1)}" y="${y.toFixed(1)}" width="${barW}" height="${bh.toFixed(1)}" rx="5" fill="#F4F1EA" stroke="#E7E2D8"/>
          ${netBh > 0 ? `<rect x="${(cx - barW / 2).toFixed(1)}" y="${netY.toFixed(1)}" width="${barW}" height="${netBh.toFixed(1)}" rx="5" fill="${item.color}"/>` : ''}
          <text x="${cx.toFixed(1)}" y="${(y - 6).toFixed(1)}" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="10" font-weight="600" fill="#1C1917">${val > 0 ? fmtShortVND(val) : '0'}</text>
          <text x="${cx.toFixed(1)}" y="${H - 18}" text-anchor="middle" font-family="Inter, sans-serif" font-size="10.5" font-weight="600" fill="#1C1917">${escapeHtml(item.label)}</text>
          <text x="${cx.toFixed(1)}" y="${H - 5}" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="9.5" fill="#57534E">${item.count} lượt</text>
        </g>
      `;
    });

    return `
      <div class="space-y-2">
        <svg viewBox="0 0 ${W} ${H}" class="w-full h-auto" xmlns="http://www.w3.org/2000/svg">${svgBody}</svg>
        <div class="flex items-center justify-end gap-4 text-[11px] text-[#57534E] px-1">
          <span class="inline-flex items-center gap-1.5"><span class="w-2.5 h-2.5 rounded-xs bg-[#F4F1EA] border border-[#D6D0C4] inline-block"></span>Giá niêm yết</span>
          <span class="inline-flex items-center gap-1.5"><span class="w-2.5 h-2.5 rounded-xs bg-[#0D9488] inline-block"></span>Thực thu sau gói</span>
        </div>
      </div>
    `;
  }

  /**
   * Pure SVG Donut Chart of Care Intelligence Recommendation Breakdown.
   */
  function renderCareDonutSVG(telemetry) {
    const counts = {
      AT_RISK: 0,
      DUE_SOON: 0,
      CONVERTED: 0,
      NOMINAL: 0,
    };
    (telemetry || []).forEach(t => {
      const st = String(t.status || '').toUpperCase();
      const tp = String(t.recommendation_type || t.type || '').toUpperCase();
      if (st === 'CONVERTED') counts.CONVERTED += 1;
      else if (tp === 'AT_RISK') counts.AT_RISK += 1;
      else if (tp === 'DUE_SOON' || tp === 'RENEWAL') counts.DUE_SOON += 1;
      else counts.NOMINAL += 1;
    });

    const segments = [
      { label: 'Nguy cơ rời bỏ', count: counts.AT_RISK, color: '#EF4444' },
      { label: 'Sắp đến hạn / Gia hạn', count: counts.DUE_SOON, color: '#F59E0B' },
      { label: 'Đã chuyển đổi', count: counts.CONVERTED, color: '#0D9488' },
      { label: 'Ổn định', count: counts.NOMINAL, color: '#10B981' },
    ];
    const total = Math.max(1, segments.reduce((s, x) => s + x.count, 0));
    const r = 42, cx = 56, cy = 56, circ = 2 * Math.PI * r;
    let offset = 0;

    let arcs = '';
    const hasData = segments.some(s => s.count > 0);
    if (!hasData) {
      arcs = `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="#F4F1EA" stroke-width="12"/>`;
    } else {
      segments.forEach(seg => {
        if (!seg.count) return;
        const len = (seg.count / total) * circ;
        arcs += `<circle class="pc-donut-arc" cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${seg.color}" stroke-width="12" stroke-dasharray="${len.toFixed(2)} ${circ.toFixed(2)}" stroke-dashoffset="${(-offset).toFixed(2)}"/>`;
        offset += len;
      });
    }

    const totalDisplay = segments.reduce((s, x) => s + x.count, 0);
    return `
      <div class="flex flex-col sm:flex-row items-center gap-6">
        <div class="relative w-28 h-28 shrink-0">
          <svg viewBox="0 0 112 112" class="w-28 h-28 -rotate-90" xmlns="http://www.w3.org/2000/svg">${arcs}</svg>
          <div class="absolute inset-0 flex flex-col items-center justify-center">
            <span class="mono text-xl font-bold text-[#1C1917]">${totalDisplay}</span>
            <span class="text-[10px] text-[#57534E]">Hồ sơ</span>
          </div>
        </div>
        <div class="flex-1 w-full space-y-2 text-xs">
          ${segments.map(s => `
            <div class="flex items-center justify-between gap-3">
              <div class="flex items-center gap-2 text-[#57534E]">
                <span class="w-2.5 h-2.5 rounded-full shrink-0" style="background:${s.color}"></span>
                <span>${s.label}</span>
              </div>
              <span class="mono font-bold text-[#1C1917]">${s.count}</span>
            </div>
          `).join('')}
        </div>
      </div>
    `;
  }

  global.PetCareWidgets = {
    renderQRCodeSVG,
    renderRevenueBarChartSVG,
    renderCareDonutSVG,
  };
})(window);
