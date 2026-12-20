/* Japan tariffs: TEPCO Energy Partner's standard high- and extra-high-voltage menu (Basic plan) in its nine areas
   (data/jp_tariffs.json, built by scripts/build_jp_tariffs.py), with a map of the areas.
   Loaded by index.html on first visit to #japan-tariffs; uses the page's helpers ($, esc, drawLines, DL, …). */
(function () {
  'use strict';
  const RAMP9 = ['#1a9850', '#66bd63', '#a6d96a', '#d9ef8b', '#ffffbf', '#fee08b', '#fdae61', '#f46d43', '#d73027'];
  const S = Object.assign({unit: 'eur', month: null, volt: 'hv', hours: null, days: 'all', tax: 'ex', ren: 'on', sub: 'on', adjView: 'avg'}, lsGet('jpt', {}), {sel: []});
  const save = () => { const {sel, ...keep} = S; lsSet('jpt', keep); };   // like China, the chart selection isn't remembered
  const ST = {tar: 'idle', TAR: null, map: 'idle', MAP: null, msg: ''};
  let ROOT = null;
  const R4 = v => v === null || v === undefined || !isFinite(v) ? null : Math.round(v * 10000) / 10000;
  const color = k => 'var(--s' + (k + 1) + ')';
  const MON3 = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const ymLabel = k => MON3[+k.slice(5, 7) - 1] + ' ' + k.slice(0, 4);
  const PRESETS = {all: Array(24).fill(true), day: Array.from({length: 24}, (_, h) => h >= 8 && h < 18),
    night: Array.from({length: 24}, (_, h) => h >= 22 || h < 6), work: Array.from({length: 24}, (_, h) => h >= 8 && h < 20)};
  const AREA = {hokkaido: ['Hokkaido', '北海道', 'JP-HKD'], tohoku: ['Tohoku', '東北', 'JP-THK'], kanto: ['Tokyo', '関東', 'JP-TKY'],
    chubu: ['Chubu', '中部', 'JP-CHB'], hokuriku: ['Hokuriku', '北陸', 'JP-HKR'], kansai: ['Kansai', '関西', 'JP-KNS'],
    chugoku: ['Chugoku', '中国', 'JP-CGK'], shikoku: ['Shikoku', '四国', 'JP-SKK'], kyushu: ['Kyushu', '九州', 'JP-KYS']};
  const BANDS = [['morning', 'Morning'], ['daytime', 'Daytime'], ['evening', 'Evening'], ['night', 'Night']];
  const PARTS = [['energy', 'Energy charge', 'var(--s1)'], ['fuel', 'Fuel cost adjustment', 'var(--s2)'], ['market', 'Market price adjustment', 'var(--s3)'],
    ['basic', 'Basic charge', 'var(--s4)'], ['ren', 'Renewable surcharge', 'var(--s5)'], ['sub', 'Government support', 'var(--s6)']];
  function ink(hex) { const n = parseInt(hex.slice(1), 16), c = [n >> 16, (n >> 8) & 255, n & 255].map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }); return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2] > 0.3 ? '#0f1722' : '#ffffff'; }
  const aName = a => AREA[a][0], aJa = a => AREA[a][1];

  // the hours of the month in each time band, for the chosen operating hours and days
  function bandHours(ym) {
    const D = ST.TAR, hol = new Set(D.holidays || []), B = D.bands, allNight = new Set(B.allnight_days || []);
    const y = +ym.slice(0, 4), mo = +ym.slice(5, 7), N = new Date(y, mo, 0).getDate(), out = {morning: 0, daytime: 0, evening: 0, night: 0}, inB = (h, r) => h >= r[0] && h < r[1];
    for (let k = 1; k <= N; k++) {
      const d = ym + '-' + String(k).padStart(2, '0'), w = parseISO(d).getDay();
      if (S.days === 'wd' && (w === 0 || w === 6)) continue;
      const night = w === 0 || hol.has(d) || allNight.has(d.slice(5));
      S.hours.forEach((on, h) => { if (!on) return; out[night ? 'night' : inB(h, B.morning) ? 'morning' : inB(h, B.daytime) ? 'daytime' : inB(h, B.evening) ? 'evening' : 'night']++; });
    }
    return out;
  }
  const rateFor = ym => (ST.TAR.rates || []).find(r => r.from <= ym && (!r.to || ym <= r.to));
  const renFor = ym => { const F = (ST.TAR.renewable || {}).from || {}, k = Object.keys(F).filter(m => m <= ym).sort().pop(); return k ? F[k] : 0; };
  // yen/kWh, tax as chosen; null where the month or area has no data
  function calc(ym, a) {
    const M = (ST.TAR.months[ym] || {}).areas, R = rateFor(ym);
    if (!M || !M[a] || !R || !R[S.volt][a]) return null;
    const [fuel, mk] = M[a][S.volt], [base, en] = R[S.volt][a], bh = bandHours(ym), n = Object.values(bh).reduce((x, y) => x + y, 0);
    if (!n || fuel === null || !mk) return null;
    const market = BANDS.reduce((s, [b], i) => s + mk[i] * bh[b], 0) / n, basic = base * 0.85 / n;
    const sub = S.sub === 'on' ? -(((ST.TAR.subsidy || {})[S.volt] || {})[ym] || 0) : 0, ren = S.ren === 'on' ? renFor(ym) : 0;
    const t = S.tax === 'ex' ? 1 / (ST.TAR.tax || 1.1) : 1;
    const parts = {energy: en * t, fuel: fuel * t, market: market * t, basic: basic * t, ren: ren * t, sub: sub * t};
    return {parts, total: Object.values(parts).reduce((x, y) => x + y, 0), base, en, mk, bh, n, prov: !!ST.TAR.months[ym].provisional};
  }
  function rateOf(ym) {   // ECB JPY per EUR, month average; the latest month before it when not out yet
    const M = ((ST.TAR || {}).fx || {}).months || {}, ks = Object.keys(M).sort();
    if (M[ym]) return M[ym];
    const p = ks.filter(k => k <= ym); return p.length ? M[p[p.length - 1]] : (ks.length ? M[ks[ks.length - 1]] : null);
  }
  function load(kind, url, after) {
    if (ST[kind] !== 'idle') return;
    ST[kind] = 'loading';
    fetch(url, {cache: 'no-cache'}).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(j => { after(j); ST[kind] = 'ok'; render(); }).catch(() => { ST[kind] = 'none'; render(); });
  }
  function scale(vals) {
    const lo = Math.min(...vals), hi = Math.max(...vals);
    let step = niceStep((hi - lo) || 1, 6), b0 = Math.floor(lo / step) * step, nb = Math.ceil((hi - b0) / step) || 1;
    if (nb > 9) { step = niceStep((hi - lo) || 1, 4); b0 = Math.floor(lo / step) * step; nb = Math.ceil((hi - b0) / step) || 1; }
    nb = Math.max(1, Math.min(9, nb));
    const ramp = Array.from({length: nb}, (_, k) => RAMP9[(nb === 1 ? 5 : 1 + Math.floor(k * 8 / (nb - 1) + 0.5)) - 1]);
    return {ramp, b0, step, nb, bucket: v => Math.max(0, Math.min(nb - 1, Math.floor((v - b0) / step)))};
  }

  function render() {
    if (!ROOT) return;
    load('tar', 'data/jp_tariffs.json', j => { ST.TAR = j; });
    load('map', 'data/apac-map.json', j => { ST.MAP = j; });
    if (ST.tar !== 'ok') { ROOT.innerHTML = '<section class="panel"><h2>Japan tariffs</h2><p class="mo-sum">' + (ST.tar === 'none' ? 'The tariff data couldn\'t be loaded.' : 'Loading…') + '</p></section>'; return; }
    const TD = ST.TAR, months = Object.keys(TD.months || {}).sort(), areas = TD.areas.filter(a => AREA[a]);
    if (!S.month || !months.includes(S.month)) S.month = months.filter(m => !TD.months[m].provisional).pop() || months[months.length - 1];
    if (!Array.isArray(S.hours) || S.hours.length !== 24) S.hours = PRESETS.all.slice();
    S.sel = S.sel.filter(a => areas.includes(a));
    const ym = S.month, rate = rateOf(ym), eur = S.unit === 'eur' && !!rate;
    const cv = v => v === null || v === undefined ? null : eur ? v * 1000 / rate : v;   // yen/kWh -> €/MWh
    const U = eur ? '€/MWh' : 'JPY/kWh', f = v => v === null || v === undefined || !isFinite(v) ? '–' : eur ? '€' + v.toFixed(1) : v.toFixed(2);
    const calcs = new Map(areas.map(a => [a, calc(ym, a)]));
    const rows = areas.map(a => ({a, c: calcs.get(a)})).filter(o => o.c).sort((x, y) => x.c.total - y.c.total);
    const rank = new Map(rows.map((o, i) => [o.a, i + 1]));
    const bh = bandHours(ym), nh = S.hours.filter(Boolean).length, nTot = Object.values(bh).reduce((x, y) => x + y, 0);
    const util = nh / 24 * (S.days === 'wd' ? 5 / 7 : 1), prov = !!(TD.months[ym] || {}).provisional;
    const seg = (k, opts) => `<div class="seg seg-sm" role="group">${opts.map(([v, l]) => `<button type="button" data-jp-seg="${k}:${v}" aria-pressed="${S[k] === v}">${l}</button>`).join('')}</div>`;
    const hourBtns = S.hours.map((on, h) => `<button type="button" class="t-hr" data-jp-hour="${h}" aria-pressed="${on}" title="${String(h).padStart(2, '0')}:00–${String(h + 1).padStart(2, '0')}:00">${h}</button>`).join('');
    const lab = a => `${esc(aName(a))} <span class="cn-zh">${esc(aJa(a))}</span>`;
    ROOT.innerHTML = `
      <section class="panel"><div class="lb-head"><div><h2 style="margin-bottom:4px">Japan tariffs <span class="cn-zh" style="font-size:.7em">特別高圧・高圧 標準メニュー</span></h2>
        <p class="ph-sub">What a business pays for high-voltage (6 kV) or extra-high-voltage (20 kV and up) supply on TEPCO Energy Partner's standard menu, the Basic plan, in the nine areas TEPCO serves: the energy charge plus the month's fuel cost adjustment and market price adjustment (by time of day), a monthly basic charge per kW, the national renewable surcharge and, at high voltage, the government's price support. Pick when the plant runs; the all-in price assumes a constant 1 kW load in those hours. One supplier's published menu, not each area's former monopoly and not spot prices.</p></div>
        <button class="btn dl" type="button" data-dl="jp_tar">Download CSV</button></div>
        <div class="t-ctrl">
          ${seg('unit', [['eur', '€/MWh'], ['loc', 'JPY/kWh']])}
          <label>Month <select id="jp-month">${months.map(m => `<option value="${m}" ${m === ym ? 'selected' : ''}>${esc(ymLabel(m))}${TD.months[m].provisional ? ' (provisional)' : ''}</option>`).join('')}</select></label>
          ${seg('volt', [['hv', 'High voltage (6 kV)'], ['ehv', 'Extra-high voltage']])}
          ${seg('days', [['all', 'Every day'], ['wd', 'Mon–Fri']])}
          ${seg('tax', [['ex', 'Excl. 10% tax'], ['in', 'Incl. tax']])}
          ${seg('ren', [['on', 'With renewable surcharge'], ['off', 'Without']])}
          ${S.volt === 'hv' ? seg('sub', [['on', 'With price support'], ['off', 'Without']]) : ''}
        </div>
        <div class="t-hours"><span class="t-hl">Operating hours</span>${hourBtns}
          <span class="seg seg-sm">${[['all', '24 h'], ['work', '08–20'], ['day', '08–18'], ['night', '22–06']].map(([k, l]) => `<button type="button" data-jp-hours="${k}">${l}</button>`).join('')}</span>
          <span class="t-util">${nh} h a day${S.days === 'wd' ? ', Mon–Fri' : ''} · utilisation ${(util * 100).toFixed(0)}% · ${BANDS.map(([b, l]) => l.toLowerCase() + ' ' + (nTot ? Math.round(bh[b] / nTot * 100) : 0) + '%').join(', ')}</span></div>
        ${prov ? `<p class="hint" style="margin:6px 0 0">${esc(ymLabel(ym))} is provisional: TEPCO publishes the adjustments for a calendar month in the first days of the next; until then these are the ones for metering periods that don't start on the 1st.</p>` : ''}
        <p class="mo-sum" id="jp-sum"></p>
        <div class="cn-mapwrap" id="jp-map"></div>
        <p class="status-line" role="status">${esc(ST.msg || '')}</p>
      </section>
      <section class="panel"><div class="t-grid"><div><h3 class="ph-h3">What makes up the price, ${esc(ymLabel(ym))}, ${esc(U)}</h3><div id="jp-parts"></div><div class="ph-legend" id="jp-parts-key" style="margin-top:4px"></div></div>
          <div><h3 class="ph-h3">All-in price by month, ${esc(U)}</h3><div class="chart-wrap" id="jp-hist"></div><div class="ph-legend" id="jp-hist-key" style="margin-top:4px"></div></div></div></section>
      <section class="panel"><div class="lb-head"><div><h2 style="margin:0">Adjustments month by month</h2>
          <p class="hint" style="margin:4px 0 0" id="jp-adj-sub"></p></div>
          ${seg('adjView', [['avg', 'Market adj. for your hours'], ['band', 'Market adj. by time band']])}</div>
        <div class="t-grid"><div><h3 class="ph-h3">Fuel cost adjustment, ${esc(U)}</h3><div class="chart-wrap" id="jp-fuel"></div></div>
          <div><h3 class="ph-h3" id="jp-mkt-h"></h3><div class="chart-wrap" id="jp-mkt"></div></div></div>
        <div class="ph-legend" id="jp-adj-key" style="margin-top:4px"></div></section>
      <section class="panel"><div class="lb-head"><h2 style="margin:0">All areas, ${esc(ymLabel(ym))}</h2></div>
        <p class="hint" style="margin:0 0 6px">Click a row or an area on the map to add it to the month-by-month chart (up to 6). Cheapest first.</p>
        <div class="tbl-scroll"><table class="click" id="jp-table"></table></div>
        <p class="map-note" style="max-width:none;margin-left:0" id="jp-note"></p></section>`;
    ST.msg = '';
    const vals = rows.map(o => cv(o.c.total)), avg = vals.length ? vals.reduce((x, y) => x + y, 0) / vals.length : null;
    $('#jp-sum', ROOT).innerHTML = rows.length ? `Cheapest: <b>${lab(rows[0].a)}</b> ${f(vals[0])}; most expensive: <b>${lab(rows[rows.length - 1].a)}</b> ${f(vals[vals.length - 1])}; average of the nine ${f(avg)}${eur ? '' : ' JPY/kWh'}.` : 'No area has a tariff for this choice.';
    // map: the nine JEPX areas from the Asia-Pacific map, Korea and the mainland left out
    const P = ST.map === 'ok' && ST.MAP && ST.MAP.panels && ST.MAP.panels.JPKR;
    if (P && rows.length) {
      const sc = scale(vals), X0 = 120, W0 = 600 - X0, H0 = P.viewBox[3];
      let s = `<svg class="cn-map jp-map" viewBox="${X0} 0 ${W0} ${H0}" role="img" aria-label="All-in tariff by area">`;
      for (const a of areas) {
        const z = P.zones[AREA[a][2]]; if (!z) continue;
        const c = calcs.get(a), v = c ? cv(c.total) : null, fill = v === null ? 'var(--surface-2)' : sc.ramp[sc.bucket(v)];
        const tip = `${aName(a)} ${aJa(a)}: ${v === null ? 'no tariff' : f(v) + (eur ? '/MWh' : ' JPY/kWh') + ' · #' + rank.get(a) + ' of ' + rows.length}`;
        s += `<path d="${z.d}" fill="${fill}" stroke="#fff" stroke-width=".7"${v !== null ? ` data-jp-area="${a}" class="cn-hit"` : ''}><title>${esc(tip)}</title></path>`;
      }
      for (const a of S.sel) { const z = P.zones[AREA[a][2]]; if (z) s += `<path d="${z.d}" fill="none" stroke="var(--ink)" stroke-width="1.6" pointer-events="none"/>`; }
      const FS = 12.5;
      for (const a of areas) {
        const z = P.zones[AREA[a][2]], c = calcs.get(a); if (!z || !c) continue;
        const v = cv(c.total), fill = sc.ramp[sc.bucket(v)], lx = Math.max(X0 + 33, Math.min(X0 + W0 - 33, z.lx ?? z.x)), ly = z.ly ?? z.y, pr = eur ? '€' + v.toFixed(0) : v.toFixed(1);
        if (z.lx !== undefined) s += `<line x1="${z.x}" y1="${z.y}" x2="${lx}" y2="${ly}" stroke="var(--ink-2)" stroke-width=".8" pointer-events="none"/>`;
        s += `<g font-size="${FS}" text-anchor="middle" pointer-events="none"><rect x="${lx - 31}" y="${ly - 15}" width="62" height="29" rx="4" fill="${fill}" stroke="var(--line-strong)" stroke-width=".6"/>` +
          `<text x="${lx}" y="${ly}" dy="-.25em" fill="${ink(fill)}" opacity=".85" font-size="11">${esc(aName(a))}</text><text x="${lx}" y="${ly}" dy=".95em" fill="${ink(fill)}" font-weight="700">${esc(pr)}</text></g>`;
      }
      s += '</svg>';
      s += `<div class="ap-chips cn-avg"><div title="Simple average of the nine areas"><b>JAPAN AVERAGE</b><strong>${f(avg)}</strong><span>${rows.length} areas</span></div>` +
        `<div><b>CHEAPEST</b><strong>${f(vals[0])}</strong><span>${esc(aName(rows[0].a))}</span></div><div><b>MOST EXPENSIVE</b><strong>${f(vals[vals.length - 1])}</strong><span>${esc(aName(rows[rows.length - 1].a))}</span></div></div>`;
      s += '<div class="legend-scale">';
      for (let k = 0; k < sc.nb; k++) { const lo = sc.b0 + k * sc.step, fmt = x => eur ? Math.round(x) : x.toFixed(1); s += `<div class="sw"><i style="background:${sc.ramp[k]}"></i><span>${k === 0 ? (eur ? '€' : '¥') : ''}${k < sc.nb - 1 ? fmt(lo) : fmt(lo) + '–' + fmt(lo + sc.step)}</span></div>`; }
      s += `<div class="sw"><i style="background:var(--surface-2)"></i><span title="Okinawa is not covered">n/a</span></div></div>`;
      $('#jp-map', ROOT).innerHTML = s;
    } else $('#jp-map', ROOT).innerHTML = ST.map === 'none' ? '<p class="map-msg">The map couldn\'t be loaded.</p>' : '';
    // what makes up the price: one stacked bar per area, negatives (support, a negative adjustment) to the left of zero
    if (rows.length) {
      const W = Math.max(320, ($('#jp-parts', ROOT).clientWidth || 560)), rh = 24, L = 78, Rm = 54, H = rows.length * rh + 26;
      const pos = rows.map(o => PARTS.reduce((s, [k]) => s + Math.max(0, cv(o.c.parts[k])), 0)), neg = rows.map(o => PARTS.reduce((s, [k]) => s + Math.min(0, cv(o.c.parts[k])), 0));
      const lo = Math.min(0, ...neg), hi = Math.max(...pos) * 1.02, x = v => L + (v - lo) / (hi - lo) * (W - L - Rm);
      let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Price components by area">`;
      const step = niceStep(hi - lo, 5);
      for (let t = Math.ceil(lo / step) * step; t <= hi; t += step) s += `<line x1="${x(t)}" x2="${x(t)}" y1="0" y2="${H - 20}" stroke="${Math.abs(t) < 1e-9 ? 'var(--line-strong)' : 'var(--line)'}"/><text x="${x(t)}" y="${H - 6}" text-anchor="middle" font-size="11" fill="var(--muted)">${eur ? Math.round(t) : +t.toFixed(1)}</text>`;
      rows.forEach((o, i) => {
        const y = i * rh + 4; let p = 0, n = 0;
        s += `<text x="${L - 6}" y="${y + rh / 2 + 1}" text-anchor="end" font-size="12" fill="var(--ink)" dominant-baseline="middle">${esc(aName(o.a))}</text>`;
        for (const [k, l, col] of PARTS) {
          const v = cv(o.c.parts[k]); if (!v) continue;
          const a0 = v > 0 ? p : n + v; if (v > 0) p += v; else n += v;
          s += `<rect x="${x(a0)}" y="${y + 2}" width="${Math.max(0.5, x(a0 + Math.abs(v)) - x(a0))}" height="${rh - 6}" fill="${col}"><title>${esc(aName(o.a) + ' · ' + l + ': ' + f(v))}</title></rect>`;
        }
        s += `<text x="${x(p) + 4}" y="${y + rh / 2 + 1}" font-size="12" font-weight="700" fill="var(--ink)" dominant-baseline="middle">${esc(f(cv(o.c.total)))}</text>`;
      });
      $('#jp-parts', ROOT).innerHTML = s + '</svg>';
      $('#jp-parts-key', ROOT).innerHTML = PARTS.filter(([k]) => rows.some(o => o.c.parts[k])).map(([, l, col]) => `<span class="lg" style="padding:4px 10px"><i style="background:${col}"></i>${esc(l)}</span>`).join('') + ' <span class="hint">Bar end: the all-in price.</span>';
    } else { $('#jp-parts', ROOT).innerHTML = ''; $('#jp-parts-key', ROOT).innerHTML = ''; }
    // all-in by month for the chosen areas
    const sel = S.sel.map((a, k) => ({a, k}));
    if (sel.length && months.length > 1) {
      const from = months[0] + '-01', lastM = months[months.length - 1], to = isoLocal(new Date(+lastM.slice(0, 4), +lastM.slice(5, 7), 0));
      const series = sel.map(o => ({name: aName(o.a), color: color(o.k), vals: months.map(m => { const c = calc(m, o.a), rt = rateOf(m); return c ? (eur ? (rt ? c.total * 1000 / rt : null) : c.total) : null; })}));
      drawLines($('#jp-hist', ROOT), {from, to, xs: months.map(m => daysBetween(from, m + '-15')), labels: months.map(ymLabel), aria: 'All-in tariff by month', unit: U, zeroBase: true, H: 250,
        series, fmt: v => eur ? '€' + v.toFixed(1) : v.toFixed(2)});
      $('#jp-hist-key', ROOT).innerHTML = sel.map(o => `<span class="lg" style="padding:4px 10px"><i style="background:${color(o.k)};height:3px;width:14px;border-radius:2px"></i>${lab(o.a)}</span>`).join('') +
        (months.some(m => TD.months[m].provisional) ? ' <span class="hint">The last month is provisional.</span>' : '');
    } else { $('#jp-hist', ROOT).innerHTML = '<p class="map-msg" style="padding:30px 0">Click areas in the table or on the map.</p>'; $('#jp-hist-key', ROOT).innerHTML = ''; }
    // fuel and market adjustments by month: the chosen areas, or the nine areas' average when none is chosen
    {
      const from = months[0] + '-01', lastM = months[months.length - 1], to = isoLocal(new Date(+lastM.slice(0, 4), +lastM.slice(5, 7), 0));
      const xs = months.map(m => daysBetween(from, m + '-15')), t = S.tax === 'ex' ? 1 / (TD.tax || 1.1) : 1;
      const toU = (m, v) => { if (v === null || v === undefined) return null; if (!eur) return v; const rt = rateOf(m); return rt ? v * 1000 / rt : null; };
      const avgOf = (m, fn) => { const vs = areas.map(a => calc(m, a)).filter(Boolean).map(fn); return vs.length ? vs.reduce((x, y) => x + y, 0) / vs.length : null; };
      const who = sel.length ? sel : [{a: null, k: -1}], nm = o => o.a ? aName(o.a) : 'Average of the nine areas', col = o => o.a ? color(o.k) : 'var(--ink-2)';
      const fm = v => eur ? '€' + v.toFixed(1) : v.toFixed(2), opt = {from, to, xs, labels: months.map(ymLabel), unit: U, zeroBase: true, H: 230, fmt: fm};
      drawLines($('#jp-fuel', ROOT), Object.assign({}, opt, {aria: 'Fuel cost adjustment by month', series: who.map(o => ({name: nm(o), color: col(o),
        vals: months.map(m => toU(m, o.a ? (calc(m, o.a) || {parts: {}}).parts.fuel : avgOf(m, c => c.parts.fuel)))}))}));
      const BCOL = ['#c39be8', '#9b59b6', '#7d3cb0', '#8a94a6'];   // purples for the day's bands, grey for night: apart from the area colours
      if (S.adjView === 'band') {
        const o = who[0], mkOf = (m, i) => { if (o.a) { const M = (TD.months[m].areas || {})[o.a]; return M ? M[S.volt][1][i] * t : null; } const vs = areas.map(a => TD.months[m].areas[a]).filter(Boolean).map(M => M[S.volt][1][i] * t); return vs.length ? vs.reduce((x, y) => x + y, 0) / vs.length : null; };
        $('#jp-mkt-h', ROOT).textContent = 'Market price adjustment by time band, ' + nm(o) + ', ' + U;
        drawLines($('#jp-mkt', ROOT), Object.assign({}, opt, {aria: 'Market price adjustment by time band', series: BANDS.map(([, l], i) => ({name: l, color: BCOL[i], vals: months.map(m => toU(m, mkOf(m, i)))}))}));
        $('#jp-adj-key', ROOT).innerHTML = '<span class="hint">Fuel: </span>' + who.map(o => `<span class="lg" style="padding:4px 10px"><i style="background:${col(o)};height:3px;width:14px;border-radius:2px"></i>${o.a ? lab(o.a) : esc(nm(o))}</span>`).join('') +
          ' <span class="hint">Time bands: </span>' + BANDS.map(([, l], i) => `<span class="lg" style="padding:4px 10px"><i style="background:${BCOL[i]};height:3px;width:14px;border-radius:2px"></i>${esc(l)}</span>`).join('') +
          (sel.length > 1 ? ` <span class="hint">The time bands are for ${esc(nm(who[0]))}, the first area you picked.</span>` : '');
      } else {
        $('#jp-mkt-h', ROOT).textContent = 'Market price adjustment for your hours, ' + U;
        drawLines($('#jp-mkt', ROOT), Object.assign({}, opt, {aria: 'Market price adjustment by month', series: who.map(o => ({name: nm(o), color: col(o),
          vals: months.map(m => toU(m, o.a ? (calc(m, o.a) || {parts: {}}).parts.market : avgOf(m, c => c.parts.market)))}))}));
        $('#jp-adj-key', ROOT).innerHTML = who.map(o => `<span class="lg" style="padding:4px 10px"><i style="background:${col(o)};height:3px;width:14px;border-radius:2px"></i>${o.a ? lab(o.a) : esc(nm(o))}</span>`).join('');
      }
      $('#jp-adj-sub', ROOT).innerHTML = `${sel.length ? 'The areas you picked.' : 'The average of the nine areas; pick areas in the table or on the map to see them one by one.'} Fuel cost adjustment before the government support; it follows import prices of oil, LNG and coal and is nearly the same in every area. The market price adjustment follows the area's JEPX spot price${S.adjView === 'band' ? ', shown per time band as TEPCO publishes it' : ', weighted by the hours you run in each time band'}. ${S.volt === 'hv' ? 'High voltage' : 'Extra-high voltage'}, ${S.tax === 'ex' ? 'without' : 'with'} the 10% tax${months.some(m => TD.months[m].provisional) ? '; the last month is provisional' : ''}.`;
    }
    // table
    $('#jp-table', ROOT).innerHTML = `<thead><tr><th class="num">#</th><th>Area</th><th class="num">All-in</th><th class="num">Energy charge</th><th class="num">Fuel adj.</th><th class="num">Market adj.</th><th class="num">Basic charge</th><th class="num">Renewable</th><th class="num">Support</th><th class="num">Basic JPY/kW·mo</th><th class="num">Market adj. by band, JPY/kWh</th></tr></thead><tbody>` +
      rows.map((o, i) => { const c = o.c, on = S.sel.indexOf(o.a), dot = on >= 0 ? `<i class="sw" style="background:${color(on)}"></i>` : '';
        return `<tr data-jp-area="${o.a}" aria-selected="${on >= 0}"><td class="num">${i + 1}</td><td>${dot}${lab(o.a)}</td><td class="num"><b>${f(cv(c.total))}</b></td>
          <td class="num">${f(cv(c.parts.energy))}</td><td class="num">${f(cv(c.parts.fuel))}</td><td class="num">${f(cv(c.parts.market))}</td><td class="num">${f(cv(c.parts.basic))}</td>
          <td class="num">${f(cv(c.parts.ren))}</td><td class="num">${c.parts.sub ? f(cv(c.parts.sub)) : '–'}</td><td class="num">${c.base.toLocaleString('en', {maximumFractionDigits: 2})}</td>
          <td class="num" title="Morning / daytime / evening / night, as published (tax included)">${c.mk.map(v => v.toFixed(2)).join(' / ')}</td></tr>`; }).join('') + '</tbody>';
    const R = rateFor(ym) || {}, sub = ((TD.subsidy || {}).hv || {})[ym];
    $('#jp-note', ROOT).innerHTML = `All-in = energy charge + fuel cost adjustment + market price adjustment (each time band's unit price weighted by the hours you run in it) + basic charge ÷ the month's operating kWh (1 kW load: ${nTot} h this month) + renewable surcharge − government support. The basic charge assumes a power factor of 100%, i.e. 85% of the listed charge per kW (it is the listed charge × (185 − power factor) ÷ 100). Time bands: morning 08–13, daytime 13–16 and evening 16–22 on weekdays including Saturday; every other hour is night, and Sundays, national holidays, 2–3 January, 30 April, 1–2 May and 30–31 December are night all day. ${S.tax === 'ex' ? 'Shown without the 10% consumption tax (TEPCO publishes every figure with it).' : 'Including the 10% consumption tax, as TEPCO publishes.'} Rates: ${esc(R.terms || '')}. Renewable surcharge ${renFor(ym).toFixed(2)} JPY/kWh (tax incl.), the same for every supplier; energy-intensive users can get it reduced. ${S.volt === 'hv' ? (sub ? `Government support for ${esc(ymLabel(ym))}: ${sub.toFixed(2)} JPY/kWh off at high voltage.` : `No government support at high voltage in ${esc(ymLabel(ym))}.`) : 'No government support at extra-high voltage.'} Months follow metering periods starting on the 1st. Basic plan only: TEPCO also offers a plan without the market adjustment and one priced fully on the spot market, and many customers hold negotiated contracts.${eur ? ` Euro at the ECB's average yen rate for the month (${rate.toFixed(2)} JPY/€).` : ''} Sources: TEPCO Energy Partner, <a href="${esc(TD.rates_doc)}" target="_blank" rel="noopener">rate table (特別高圧・高圧)</a>, <a href="https://www.tepco.co.jp/ep/corporate/adjust2/pdf/${ym.replace('-', '')}tanka.pdf" target="_blank" rel="noopener">fuel and market adjustments outside Kanto</a> and <a href="https://www.tepco.co.jp/ep/corporate/adjust2/backnumber/${ym.slice(2, 4)}${ym.slice(5, 7)}.html" target="_blank" rel="noopener">in Kanto</a> (${esc(ymLabel(ym))}), <a href="${esc((TD.renewable || {}).doc || '')}" target="_blank" rel="noopener">renewable surcharge</a>. Map: Natural Earth, Japan's areas drawn as groups of prefectures (approximate); Okinawa is not covered.`;
    DL.jp_tar = {name: 'japan-tariffs-tepco-basic-' + ym + '-' + S.volt + '-' + nh + 'h-' + S.days + '-' + S.tax,
      header: ['rank', 'area', 'area_ja', 'all_in_' + U.replace(/[^\w]+/g, '_'), 'energy_charge', 'fuel_adjustment', 'market_adjustment', 'basic_charge', 'renewable_surcharge', 'government_support',
        'basic_jpy_kw_month', 'market_adj_morning_jpy_kwh', 'market_adj_daytime_jpy_kwh', 'market_adj_evening_jpy_kwh', 'market_adj_night_jpy_kwh', 'operating_hours', 'days', 'tax', 'provisional'],
      rows: rows.map((o, i) => [i + 1, aName(o.a), aJa(o.a), R4(cv(o.c.total)), ...['energy', 'fuel', 'market', 'basic', 'ren', 'sub'].map(k => R4(cv(o.c.parts[k]))), o.c.base, ...o.c.mk,
        S.hours.map((on, h) => on ? h : null).filter(h => h !== null).join(' '), S.days, S.tax === 'ex' ? 'excluded' : 'included', o.c.prov ? 'yes' : 'no'])};
  }

  function onClick(e) {
    const t = e.target.closest('[data-jp-seg],[data-jp-hour],[data-jp-hours],[data-jp-area]'); if (!t || !ROOT.contains(t)) return;
    const ds = t.dataset;
    if (ds.jpSeg) { const [k, v] = ds.jpSeg.split(':'); S[k] = v; }
    else if (ds.jpHour !== undefined) { const h = +ds.jpHour; S.hours[h] = !S.hours[h]; if (!S.hours.some(Boolean)) S.hours[h] = true; }
    else if (ds.jpHours) S.hours = PRESETS[ds.jpHours].slice();
    else if (ds.jpArea) { const a = ds.jpArea, i = S.sel.indexOf(a); if (i >= 0) S.sel.splice(i, 1); else if (S.sel.length < 6) S.sel.push(a); else ST.msg = 'You can compare up to 6 areas. Remove one first.'; }
    save(); render();
  }
  function onChange(e) {
    if (e.target.id !== 'jp-month') return;
    S.month = e.target.value; save(); render();
  }
  function start(el) {
    if (ROOT !== el) { ROOT = el; el.addEventListener('click', onClick); el.addEventListener('change', onChange); }
    render();
  }
  window.JPT = {start, render};
})();
