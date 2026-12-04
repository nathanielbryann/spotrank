/* Market data · Asia-Pacific: prices, spreads, negative prices and spikes, records (and generation, fuel when their
   data files exist). Loaded by index.html the first time someone switches Market data to Asia-Pacific; it uses the
   page's shared helpers ($, esc, drawLines, periodBuckets, DL/downloadCSV, date helpers) and its own state, so the
   European Market data is untouched. Data: data/apac_prices.json (scripts/fetch_apac.py), data/apac-map.json. */
(function () {
  'use strict';
  const AP = {state: 'idle', D: null, MAP: null, el: null};
  const PRE = [['30d', 'Last 30 days'], ['90d', 'Last 90 days'], ['mtd', 'This month'], ['lm', 'Last month'], ['ytd', 'Year to date'], ['ly', 'Last year'], ['12m', 'Last 12 months'], ['all', 'All']];
  const TABS = [['prices', 'Prices'], ['spreads', 'Spreads'], ['neg', 'Negative prices & spikes'], ['records', 'Records'], ['gen', 'Generation'], ['fuel', 'Fuel']];
  const SYM = {JPY: '¥', AUD: 'A$', NZD: 'NZ$', SGD: 'S$'};
  const GROUPS = [['Japan', ['JP-SYS', 'JP-HKD', 'JP-THK', 'JP-TKY', 'JP-CHB', 'JP-HKR', 'JP-KNS', 'JP-CGK', 'JP-SKK', 'JP-KYS']],
                  ['Australia', ['AU-QLD', 'AU-NSW', 'AU-VIC', 'AU-SA', 'AU-TAS', 'AU-WA']],
                  ['New Zealand', ['NZ-NI', 'NZ-SI', 'NZ-AVG']], ['Singapore', ['SG']]];
  const NEM = ['AU-QLD', 'AU-NSW', 'AU-VIC', 'AU-SA', 'AU-TAS'];
  const PAIRS = [   // [a, b, market, note]
    ['JP-HKD', 'JP-THK', 'JP', 'Hokkaido–Honshu link'], ['JP-THK', 'JP-TKY', 'JP', ''], ['JP-TKY', 'JP-CHB', 'JP', '50/60 Hz converters'],
    ['JP-CHB', 'JP-HKR', 'JP', ''], ['JP-CHB', 'JP-KNS', 'JP', ''], ['JP-HKR', 'JP-KNS', 'JP', ''], ['JP-KNS', 'JP-CGK', 'JP', ''],
    ['JP-KNS', 'JP-SKK', 'JP', ''], ['JP-CGK', 'JP-SKK', 'JP', ''], ['JP-CGK', 'JP-KYS', 'JP', ''], ['JP-TKY', 'JP-KNS', 'JP', 'east vs west, not neighbours'],
    ['AU-QLD', 'AU-NSW', 'AU', 'QNI and Terranora'], ['AU-NSW', 'AU-VIC', 'AU', 'VNI'], ['AU-VIC', 'AU-SA', 'AU', 'Heywood and Murraylink'],
    ['AU-VIC', 'AU-TAS', 'AU', 'Basslink'], ['AU-NSW', 'AU-SA', 'AU', 'Project EnergyConnect'], ['NZ-NI', 'NZ-SI', 'NZ', 'HVDC link']];
  // a day counts as split when the daily averages differ by at least this much (local units): Japan's areas clear at
  // exactly the same price whenever they're coupled, so any gap means a split in at least one half-hour; NEM regions
  // and New Zealand's nodes always differ a little (losses), so they need a real gap
  const SPLIT = {JP: 0.005, AU: 10, NZ: 10};
  const SPIKE = {JPY: 50, AUD: 1000, NZD: 1000, SGD: 1000};   // local units (JPY per kWh, others per MWh)
  const RAMP9 = ['#1a9850', '#66bd63', '#a6d96a', '#d9ef8b', '#ffffbf', '#fee08b', '#fdae61', '#f46d43', '#d73027'];
  // the newsletter's map layout: canvas units, panels placed at their own scale
  const CANVAS = [1270, 640];   // Singapore above Australia and New Zealand
  const PLACE = {JP: [0, 20, 0.955], AU: [600, 192, 0.86], NZ: [1120, 420, 0.44], SG: [640, 28, 0.72]};
  const INSETS = {NZ: 'NEW ZEALAND', SG: 'SINGAPORE'};
  const LABEL_AT = {'JP-HKR': [232, 352], 'JP-KNS': [250, 535], 'JP-SKK': [175, 590], 'JP-CGK': [165, 412], 'JP-KYS': [62, 572],
    'JP-CHB': [330, 486], 'JP-TKY': [450, 425], 'AU-TAS': [506, 455], 'AU-VIC': [395, 425], 'AU-SA': [325, 260], 'AU-NSW': [478, 330],
    'NZ-NI': [252, 140], 'NZ-SI': [60, 300]};

  const S = Object.assign({tab: 'prices', unit: 'eur', preset: '90d', from: null, to: null, sel: null, pair: null, negSel: null,
    rcZone: 'ALL', rcMetric: 'avg', rcYear: 'all', rcMonth: 'all', rcMore: false, gArea: 'NEM', genUnit: 'share', gcMode: 'period'}, lsGet('ap', {}));
  const save = () => lsSet('ap', {tab: S.tab, unit: S.unit, preset: S.preset, from: S.from, to: S.to, sel: S.sel, pair: S.pair, negSel: S.negSel,
    rcZone: S.rcZone, rcMetric: S.rcMetric, rcYear: S.rcYear, rcMonth: S.rcMonth, gArea: S.gArea, genUnit: S.genUnit, gcMode: S.gcMode});

  /* ---------- data ---------- */
  function prepare(ds) {
    const zones = ds.zones.map(z => z.id), meta = {};
    ds.zones.forEach(z => { meta[z.id] = z; });
    meta['NZ-AVG'] = {id: 'NZ-AVG', name: 'New Zealand average (all nodes)', short: 'NZ average', market: 'NZEM', ccy: 'NZD', unit: 'NZD/MWh', country: 'NZ'};
    const dates = Object.keys(ds.days).sort(), n = dates.length, idx = new Map(dates.map((d, i) => [d, i]));
    const arr = () => new Array(n).fill(null);
    const loc = {}, lo = {}, hi = {}, neg = {};
    zones.concat(['NZ-AVG']).forEach(z => { loc[z] = arr(); lo[z] = arr(); hi[z] = arr(); neg[z] = arr(); });
    dates.forEach((d, i) => {
      const r = ds.days[d];
      zones.forEach((z, k) => { if (r.a[k] !== null) { loc[z][i] = r.a[k]; lo[z][i] = r.lo[k]; hi[z][i] = r.hi[k]; neg[z][i] = r.neg[k]; } });
      const e = (ds.extra || {})[d];
      if (e && e.NZ_all !== undefined) loc['NZ-AVG'][i] = e.NZ_all;
    });
    // ECB rate per day: the latest on or before it (before the first, the first)
    const fxd = Object.keys(ds.fx || {}).sort(), rate = {};
    for (const c of ['JPY', 'AUD', 'NZD', 'SGD']) {
      const a = arr(); let k = 0, cur = null;
      const first = fxd.find(d => ds.fx[d][c] !== undefined); if (first) cur = ds.fx[first][c];
      dates.forEach((d, i) => { while (k < fxd.length && fxd[k] <= d) { if (ds.fx[fxd[k]][c] !== undefined) cur = ds.fx[fxd[k]][c]; k++; } a[i] = cur; });
      rate[c] = a;
    }
    return {zones: zones.concat(['NZ-AVG']), real: zones, meta, dates, idx, n, loc, lo, hi, neg, rate, status: ds.status || {}, extra: ds.extra || {},
      markets: ds.markets || {}, updated: ds.updated, first: dates[0], last: dates[n - 1]};
  }
  const D = () => AP.D;
  const mult = z => (D().meta[z].unit === 'JPY/kWh' ? 1000 : 1);
  function eurAt(z, v, i) { const r = D().rate[D().meta[z].ccy][i]; return v === null || v === undefined || !r ? null : v * mult(z) / r; }
  function val(z, i, unit, kind = 'loc') { const v = D()[kind][z][i]; return (unit || S.unit) === 'eur' ? eurAt(z, v, i) : v; }
  const shortOf = z => D().meta[z].short;
  const nameOf = z => (z === 'JP-SYS' ? 'Japan system price' : D().meta[z].name);
  const ctryOf = z => ({JP: 'Japan', AU: 'Australia', NZ: 'New Zealand', SG: 'Singapore'})[D().meta[z].country];
  function unitLabel(z, unit) { unit = unit || S.unit; if (unit === 'eur') return '€/MWh'; const m = D().meta[z]; return SYM[m.ccy] + (m.unit === 'JPY/kWh' ? '/kWh' : '/MWh'); }
  function fmtV(z, v, unit, dp) {
    unit = unit || S.unit;
    if (v === null || v === undefined || !isFinite(v)) return '–';
    const num = (x, k) => Math.abs(x).toLocaleString('en', {minimumFractionDigits: k, maximumFractionDigits: k});
    if (unit === 'eur') return (v < 0 ? '−' : '') + '€' + num(v, dp === undefined ? 2 : dp);
    const jp = D().meta[z].unit === 'JPY/kWh';
    return (v < 0 ? '−' : '') + SYM[D().meta[z].ccy] + num(v, dp === undefined ? 2 : jp ? Math.max(dp, 2) : dp);
  }
  function range(preset) {
    const first = D().first, last = D().last, L = parseISO(last), y = L.getFullYear(), m = L.getMonth();
    const c = d => (d < first ? first : d);
    switch (preset) {
      case '30d': return [c(isoLocal(addDays(L, -29))), last];
      case '90d': return [c(isoLocal(addDays(L, -89))), last];
      case 'mtd': return [c(isoLocal(new Date(y, m, 1))), last];
      case 'lm': return [c(isoLocal(new Date(y, m - 1, 1))), isoLocal(new Date(y, m, 0))];
      case 'ytd': return [c(isoLocal(new Date(y, 0, 1))), last];
      case 'ly': return [c(isoLocal(new Date(y - 1, 0, 1))), isoLocal(new Date(y - 1, 11, 31))];
      case '12m': return [c(isoLocal(addDays(L, -364))), last];
      default: return [first, last];
    }
  }
  function iRange(from, to) { const a = D().idx.get(from), b = D().idx.get(to); return [a === undefined ? 0 : a, b === undefined ? D().n - 1 : b]; }
  function avgZ(z, from, to, unit, kind = 'loc') {
    const [a, b] = iRange(from, to); let s = 0, n = 0, mn = null, mx = null, dmn = null, dmx = null;
    for (let i = a; i <= b; i++) { const v = val(z, i, unit, kind); if (v === null) continue; s += v; n++; if (mn === null || v < mn) { mn = v; dmn = D().dates[i]; } if (mx === null || v > mx) { mx = v; dmx = D().dates[i]; } }
    return n ? {avg: s / n, n, min: mn, max: mx, dmin: dmn, dmax: dmx, days: b - a + 1} : null;
  }
  const color = slot => 'var(--s' + (slot + 1) + ')';

  /* ---------- shell ---------- */
  function shell() {
    const el = AP.el;
    el.innerHTML = `
      <section class="panel md-bar" aria-labelledby="ap-title">
        <div class="ph-head"><div>
          <h2 id="ap-title" style="margin-bottom:4px">Market data · Asia-Pacific</h2>
          <p class="ph-sub" id="ap-sub"></p></div>
          <div class="seg seg-sm" role="group" aria-label="Unit"><button type="button" data-ap-unit="eur">€/MWh</button><button type="button" data-ap-unit="loc">Local currency</button></div>
        </div>
        <div class="ph-controls">
          <div class="presets" id="ap-presets" role="group" aria-label="Period presets"></div>
          <div class="dates"><label for="ap-from">From</label><input type="date" id="ap-from"><label for="ap-to">To</label><input type="date" id="ap-to"></div>
        </div>
        <p class="ph-period" id="ap-period"></p>
        <div class="ph-overview-wrap"><div id="ap-overview"></div>
          <p class="hint" style="margin:6px 0 0">Drag across this strip to pick a period. The shaded part is the period every tab uses.</p></div>
        <div class="md-tabs" role="tablist" aria-label="Asia-Pacific market data views">${TABS.map(([k, l]) => `<button type="button" role="tab" data-ap-tab="${k}">${l}</button>`).join('')}</div>
      </section>
      <div id="ap-body"></div>`;
    el.addEventListener('click', onClick);
    el.addEventListener('change', onChange);
  }
  function onClick(e) {
    const t = e.target.closest('[data-ap-tab],[data-ap-unit],[data-ap-preset],[data-ap-zone],[data-ap-remove],[data-ap-pair],[data-ap-neg],[data-ap-more],[data-ap-gen-unit],[data-ap-gc-mode]');
    if (!t) return;
    const ds = t.dataset;
    if (ds.apTab) { S.tab = ds.apTab; }
    else if (ds.apUnit) { S.unit = ds.apUnit; }
    else if (ds.apPreset) { S.preset = ds.apPreset; [S.from, S.to] = range(S.preset); }
    else if (ds.apZone) toggleZone(ds.apZone);
    else if (ds.apRemove) toggleZone(ds.apRemove);
    else if (ds.apPair) { S.pair = ds.apPair; }
    else if (ds.apNeg) { const z = ds.apNeg, i = S.negSel.indexOf(z); if (i >= 0) S.negSel.splice(i, 1); else if (S.negSel.length < 6) S.negSel.push(z); }
    else if (ds.apMore !== undefined) { S.rcMore = !S.rcMore; }
    else if (ds.apGenUnit) { S.genUnit = ds.apGenUnit; }
    else if (ds.apGcMode) { S.gcMode = ds.apGcMode; }
    save(); render();
  }
  function onChange(e) {
    const t = e.target;
    if (t.id === 'ap-from' && t.value) { S.from = t.value; if (S.from > S.to) S.to = S.from; S.preset = 'custom'; }
    else if (t.id === 'ap-to' && t.value) { S.to = t.value; if (S.to < S.from) S.from = S.to; S.preset = 'custom'; }
    else if (t.id === 'ap-pair') S.pair = t.value;
    else if (t.id === 'ap-rc-zone') S.rcZone = t.value;
    else if (t.id === 'ap-rc-metric') S.rcMetric = t.value;
    else if (t.id === 'ap-rc-year') S.rcYear = t.value;
    else if (t.id === 'ap-rc-month') S.rcMonth = t.value;
    else if (t.id === 'ap-gen-area') S.gArea = t.value;
    else return;
    save(); render();
  }
  function toggleZone(z) {
    const i = S.sel.findIndex(o => o.z === z);
    if (i >= 0) S.sel.splice(i, 1);
    else if (S.sel.length >= 6) { AP.msg = 'You can compare up to 6 zones. Remove one first.'; return; }
    else { const free = [0, 1, 2, 3, 4, 5].find(k => !S.sel.some(o => o.slot === k)); S.sel.push({z, slot: free}); }
    AP.msg = '';
  }

  /* ---------- render ---------- */
  function render() {
    if (AP.state !== 'ok') return;
    const d = D();
    if (!S.sel || !S.sel.length) S.sel = ['JP-SYS', 'AU-NSW', 'NZ-AVG', 'SG'].map((z, i) => ({z, slot: i}));
    S.sel = S.sel.filter(o => d.zones.includes(o.z));
    if (!S.negSel || !S.negSel.length) S.negSel = NEM.slice();
    if (!S.from || !S.to || S.preset !== 'custom' || S.from < d.first || S.to > d.last) {
      if (S.preset === 'custom' && S.from && S.to && S.from >= d.first && S.to <= d.last && S.from <= S.to) { /* keep */ }
      else { if (S.preset === 'custom') S.preset = '90d'; [S.from, S.to] = range(S.preset); }
    }
    $('#ap-sub').textContent = 'Daily spot prices from JEPX, AEMO, the Electricity Authority (New Zealand) and EMC (Singapore), ' + fmtShortDay(d.first) + ' to ' + fmtShortDay(d.last) +
      '. Each market\'s own local day; euro at the ECB rate of each day. The period applies to every tab.';
    document.querySelectorAll('[data-ap-unit]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.apUnit === S.unit)));
    $('#ap-presets').innerHTML = PRE.map(([k, l]) => `<button type="button" data-ap-preset="${k}" aria-pressed="${S.preset === k}">${l}</button>`).join('');
    const fi = $('#ap-from'), ti = $('#ap-to');
    fi.min = ti.min = d.first; fi.max = ti.max = d.last; fi.value = S.from; ti.value = S.to;
    const days = daysBetween(S.from, S.to) + 1;
    $('#ap-period').innerHTML = 'Period: <b>' + esc(fmtShortDay(S.from)) + ' – ' + esc(fmtShortDay(S.to)) + '</b> · ' + days + ' day' + (days === 1 ? '' : 's');
    document.querySelectorAll('[data-ap-tab]').forEach(b => b.setAttribute('aria-selected', String(b.dataset.apTab === S.tab)));
    overview();
    const body = $('#ap-body');
    ({prices: renderPrices, spreads: renderSpreads, neg: renderNeg, records: renderRecords, gen: renderGen, fuel: renderFuel}[S.tab] || renderPrices)(body);
  }

  function overview() {
    const box = $('#ap-overview'), d = D();
    const W = Math.max(300, box.clientWidth || 800), H = 56, pad = 4, n = Math.max(1, d.n - 1);
    const x = i => pad + i / n * (W - 2 * pad);
    const vals = [];
    const lines = S.sel.map(o => { const pts = []; for (let i = 0; i < d.n; i += 3) { const v = val(o.z, i, 'eur'); pts.push([i, v]); if (v !== null) vals.push(v); } return {o, pts}; });
    vals.sort((a, b) => a - b);
    const lo = Math.min(0, vals[0] ?? 0), hi = Math.max(1, vals[Math.floor(vals.length * 0.99)] ?? 1);
    const y = v => Math.max(1, pad + (hi - Math.min(v, hi)) / (hi - lo) * (H - 2 * pad));
    const [a, b] = iRange(S.from, S.to);
    let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" aria-label="Whole archive; drag to choose a period"><rect x="0" y="0" width="${W}" height="${H}" rx="6" fill="var(--surface-2)" stroke="var(--line)"/>`;
    s += `<rect id="ap-band" x="${x(a).toFixed(1)}" y="1" width="${Math.max(2, x(b) - x(a)).toFixed(1)}" height="${H - 2}" fill="var(--accent-soft)" stroke="var(--accent)"/>`;
    for (const {o, pts} of lines) {
      let p = '', pen = false;
      for (const [i, v] of pts) { if (v === null) { pen = false; continue; } p += (pen ? 'L' : 'M') + x(i).toFixed(1) + ',' + y(v).toFixed(1); pen = true; }
      s += `<path d="${p}" fill="none" stroke="${color(o.slot)}" stroke-width="1" opacity=".8"/>`;
    }
    for (let yr = +d.first.slice(0, 4) + 1; yr <= +d.last.slice(0, 4); yr++) {
      const i = d.idx.get(yr + '-01-01'); if (i === undefined) continue;
      s += `<line x1="${x(i)}" x2="${x(i)}" y1="0" y2="${H}" stroke="var(--line-strong)"/><text x="${x(i) + 4}" y="12" font-size="10" fill="var(--muted)">${yr}</text>`;
    }
    box.innerHTML = s + '</svg>';
    const svg = box.querySelector('svg'), band = $('#ap-band');
    const toI = cx => { const r = svg.getBoundingClientRect(); return Math.round(Math.max(0, Math.min(1, (cx - r.left - pad) / (r.width - 2 * pad))) * n); };
    let start = null, sx = 0;
    svg.addEventListener('pointerdown', e => { start = toI(e.clientX); sx = e.clientX; try { svg.setPointerCapture(e.pointerId); } catch (_) {} e.preventDefault(); });
    svg.addEventListener('pointermove', e => { if (start === null) return; const c = toI(e.clientX), p = Math.min(start, c), q = Math.max(start, c); band.setAttribute('x', x(p).toFixed(1)); band.setAttribute('width', Math.max(2, x(q) - x(p)).toFixed(1)); });
    svg.addEventListener('pointerup', e => { if (start === null) return; const c = toI(e.clientX); if (Math.abs(e.clientX - sx) > 4) { S.from = d.dates[Math.min(start, c)]; S.to = d.dates[Math.max(start, c)]; S.preset = 'custom'; save(); } start = null; render(); });
    svg.addEventListener('pointercancel', () => { start = null; render(); });
  }

  // a series over the period, bucketed like the European tabs (daily up to ~13 months, then weekly, then monthly)
  function bucketed(fn) {
    const {buckets} = periodBuckets(S.from, S.to);
    const vals = buckets.map(bk => avgOf(bk.days.map(dd => { const i = D().idx.get(dd); return i === undefined ? null : fn(i); })));
    return {buckets, vals};
  }

  /* ---------- Prices ---------- */
  function renderPrices(body) {
    const d = D(), unit = S.unit;
    body.innerHTML = `
      <section class="panel"><div class="lb-head"><h2 style="margin:0">Price history</h2><button class="btn dl" type="button" data-dl="ap_prices">Download CSV</button></div>
        <div class="ph-legend" id="ap-legend"></div><div class="chart-wrap" id="ap-chart"></div>
        <h3 class="ph-h3">Zones <span>${S.sel.length} of 6 selected</span></h3><div class="zone-picker" id="ap-zones"></div>
        <p class="status-line" role="status">${esc(AP.msg || '')}</p></section>
      <section class="panel"><div class="lb-head"><div><h2 style="margin-bottom:4px">Period average</h2><p class="ph-sub" id="ap-map-sub"></p></div></div>
        <div id="ap-map"></div></section>
      <section class="panel"><div class="lb-head"><div><h2 style="margin-bottom:4px">Period average, all zones</h2><p class="ph-sub" id="ap-pt-sub"></p></div>
        <button class="btn dl" type="button" data-dl="ap_period">Download CSV</button></div><div class="tbl-scroll"><table class="click" id="ap-table"></table></div></section>`;
    // legend
    $('#ap-legend').innerHTML = S.sel.map(({z, slot}) => { const a = avgZ(z, S.from, S.to); return `<span class="lg"><i style="background:${color(slot)}"></i><b>${esc(shortOf(z))}</b><span class="nm">${esc(ctryOf(z))}</span><span class="avg">${a ? fmtV(z, a.avg) : 'no data'}</span><button type="button" data-ap-remove="${esc(z)}" aria-label="Remove ${esc(shortOf(z))}">×</button></span>`; }).join('') || '<span class="ph-sub">Pick up to 6 zones below.</span>';
    // chart
    const series = S.sel.map(o => ({o, ...bucketed(i => val(o.z, i))}));
    const mixed = unit === 'loc' && new Set(S.sel.map(o => unitLabel(o.z))).size > 1;
    if (series.length) {
      const {buckets} = series[0];
      drawLines($('#ap-chart'), {from: S.from, to: S.to, xs: buckets.map(b => b.x), labels: buckets.map(b => b.label), aria: 'Daily prices for the selected zones', zeroBase: false,
        unit: mixed ? 'mixed' : unitLabel(S.sel[0].z), H: 300,
        series: series.map(sr => ({name: shortOf(sr.o.z), color: color(sr.o.slot), vals: sr.vals})),
        fmt: v => (v < 0 ? '−' : '') + Math.abs(v).toFixed(unit === 'loc' && v !== null && Math.abs(v) < 100 ? 2 : 1)});
      DL.ap_prices = {name: 'apac-prices-' + unit + '-' + S.from + '-' + S.to, header: ['date'].concat(S.sel.map(o => o.z + '_' + unitLabel(o.z).replace(/[^\w]+/g, '_'))),
        rows: (() => { const [a, b] = iRange(S.from, S.to), r = []; for (let i = a; i <= b; i++) r.push([d.dates[i]].concat(S.sel.map(o => R2(val(o.z, i))))); return r; })()};
    } else { $('#ap-chart').innerHTML = '<p class="map-msg" style="padding:30px 0">Pick zones below.</p>'; DL.ap_prices = null; }
    // picker
    const used = new Map(S.sel.map(o => [o.z, o.slot]));
    $('#ap-zones').innerHTML = GROUPS.map(([g, zs]) => `<div class="zp-row"><span class="rg">${g}</span><span class="chips">` +
      zs.map(z => `<button type="button" class="zp" data-ap-zone="${z}" aria-pressed="${used.has(z)}" title="${esc(nameOf(z))}" style="font-family:var(--f-body)"><i${used.has(z) ? ` style="background:${color(used.get(z))}"` : ''}></i>${esc(shortOf(z))}</button>`).join('') + '</span></div>').join('');
    // map (always €, so the markets compare)
    const pe = {}; d.real.forEach(z => { const a = avgZ(z, S.from, S.to, 'eur'); if (a) pe[z] = a; });
    $('#ap-map-sub').textContent = fmtShortDay(S.from) + ' – ' + fmtShortDay(S.to) + ', average €/MWh (each day at its own ECB rate). Hover a zone for its local price.';
    $('#ap-map').innerHTML = mapSvg(Object.fromEntries(Object.entries(pe).map(([z, a]) => [z, a.avg])), z => { const a = avgZ(z, S.from, S.to, 'loc'); return a ? fmtV(z, a.avg, 'loc') + ' average' : ''; }) +
      chips([['JAPAN · SYSTEM PRICE', pe['JP-SYS']], ['NEM AVERAGE', nemAvg(pe)], ['NZ AVERAGE', avgZ('NZ-AVG', S.from, S.to, 'eur')], ['SINGAPORE · USEP', pe['SG']]]);
    fitMap();
    // table
    const rows = d.zones.map(z => ({z, a: avgZ(z, S.from, S.to)})).filter(o => o.a);
    if (unit === 'eur') rows.sort((p, q) => p.a.avg - q.a.avg); else rows.sort((p, q) => d.zones.indexOf(p.z) - d.zones.indexOf(q.z));
    $('#ap-pt-sub').textContent = fmtShortDay(S.from) + ' – ' + fmtShortDay(S.to) + '. Mean of the daily prices' + (unit === 'eur' ? ', cheapest first' : ', by market, each in its own unit') + '; lowest and highest day in the period. Click a row to add or remove it from the chart.';
    $('#ap-table').innerHTML = `<thead><tr><th>#</th><th>Zone</th><th>Market</th><th class="num">Average ${unit === 'eur' ? '€/MWh' : ''}</th><th class="num">Lowest day</th><th class="num">Highest day</th><th class="num">Days</th></tr></thead><tbody>` +
      rows.map((o, k) => `<tr data-ap-zone="${o.z}"${used.has(o.z) ? ' class="mine"' : ''}><td>${k + 1}</td><td>${used.has(o.z) ? `<span style="display:inline-block;width:8px;height:8px;border-radius:2px;margin-right:6px;background:${color(used.get(o.z))}"></span>` : ''}${esc(nameOf(o.z))}</td><td>${esc(ctryOf(o.z))}</td>` +
        `<td class="num">${fmtV(o.z, o.a.avg)}</td><td class="num" title="${esc(fmtShortDay(o.a.dmin))}">${fmtV(o.z, o.a.min)}</td><td class="num" title="${esc(fmtShortDay(o.a.dmax))}">${fmtV(o.z, o.a.max)}</td><td class="num">${o.a.n}</td></tr>`).join('') + '</tbody>';
    DL.ap_period = {name: 'apac-period-average-' + unit + '-' + S.from + '-' + S.to, header: ['zone', 'name', 'market', 'unit', 'average', 'lowest_day', 'lowest_date', 'highest_day', 'highest_date', 'days'],
      rows: rows.map(o => [o.z, nameOf(o.z), ctryOf(o.z), unitLabel(o.z), R2(o.a.avg), R2(o.a.min), o.a.dmin, R2(o.a.max), o.a.dmax, o.a.n])};
  }
  // label sizes in screen pixels whatever the map's width; names hide on narrow screens
  function fitMap() {
    const svg = document.querySelector('#ap-map svg.ap-map'); if (!svg) return;
    const w = svg.getBoundingClientRect().width || 900, u = CANVAS[0] / w, small = w < 560;
    svg.querySelectorAll('g.ap-lab').forEach(g => { g.setAttribute('font-size', ((small ? 9 : 11.5) * u).toFixed(2)); g.firstChild.style.display = small ? 'none' : ''; g.lastChild.setAttribute('dy', small ? '.33em' : '.86em'); });
  }
  function nemAvg(pe) { const v = NEM.filter(z => pe[z]).map(z => pe[z].avg); return v.length ? {avg: v.reduce((a, b) => a + b, 0) / v.length} : null; }
  function chips(items) {
    return '<div class="ap-chips">' + items.filter(([, a]) => a).map(([t, a]) => `<div><b>${esc(t)}</b><strong>${(a.avg < 0 ? '−' : '') + '€' + Math.abs(a.avg).toFixed(0)}</strong></div>`).join('') + '</div>';
  }
  function scale(vals) {
    const lo = Math.min(...vals), hi = Math.max(...vals);
    let step = niceStep((hi - lo) || 1, 7), b0 = Math.floor(lo / step) * step, nb = Math.ceil((hi - b0) / step) || 1;
    if (nb > 9) { step = niceStep((hi - lo) || 1, 5); b0 = Math.floor(lo / step) * step; nb = Math.ceil((hi - b0) / step) || 1; }
    nb = Math.max(1, Math.min(9, nb));
    const ramp = Array.from({length: nb}, (_, k) => RAMP9[(nb === 1 ? 5 : 1 + Math.floor(k * 8 / (nb - 1) + 0.5)) - 1]);
    return {ramp, b0, step, nb, bucket: v => Math.max(0, Math.min(nb - 1, Math.floor((v - b0) / step)))};
  }
  function ink(hex) { const n = parseInt(hex.slice(1), 16), c = [n >> 16, (n >> 8) & 255, n & 255].map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }); return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2] > 0.3 ? '#0f1722' : '#ffffff'; }
  function mapSvg(values, tip) {
    const M = AP.MAP; if (!M || !Object.keys(values).length) return '<p class="map-msg">No prices for this period.</p>';
    const sc = scale(Object.values(values)), P = M.panels;
    let s = `<svg class="ap-map" viewBox="0 0 ${CANVAS[0]} ${CANVAS[1]}" role="img" aria-label="Average prices by zone">`;
    for (const key of ['JP', 'AU', 'NZ', 'SG']) {
      const [x0, y0, k] = PLACE[key], vb = P[key].viewBox;
      if (INSETS[key]) s += `<rect x="${x0 - 6}" y="${y0 - 6}" width="${(vb[2] * k + 12).toFixed(1)}" height="${(vb[3] * k + 12).toFixed(1)}" rx="8" fill="var(--surface)" stroke="var(--line-strong)" stroke-dasharray="4 3" vector-effect="non-scaling-stroke"/><text x="${(x0 + vb[2] * k / 2).toFixed(1)}" y="${y0 - 12}" font-size="13" text-anchor="middle" fill="var(--muted)" font-weight="600">${INSETS[key]}</text>`;
      s += `<g transform="translate(${x0} ${y0}) scale(${k})">`;
      for (const c of P[key].context) s += `<path d="${c.d}" fill="var(--surface-2)" stroke="var(--line-strong)" stroke-width=".6" vector-effect="non-scaling-stroke"/>`;
      for (const [z, g] of Object.entries(P[key].zones)) {
        const v = values[z], fill = v === undefined ? 'var(--surface-2)' : sc.ramp[sc.bucket(v)];
        s += `<path d="${g.d}" fill="${fill}" stroke="#fff" stroke-width="1" vector-effect="non-scaling-stroke"><title>${esc(nameOf(z) + ': ' + (v === undefined ? 'no price' : '€' + v.toFixed(2) + '/MWh · ' + tip(z)))}</title></path>`;
      }
      s += '</g>';
    }
    for (const key of ['JP', 'AU', 'NZ', 'SG']) {
      const [x0, y0, k] = PLACE[key];
      for (const [z, g] of Object.entries(P[key].zones)) {
        const v = values[z]; if (v === undefined) continue;
        let fill = sc.ramp[sc.bucket(v)];
        const [lx, ly] = LABEL_AT[z] || [g.x, g.y], X = x0 + lx * k, Y = y0 + ly * k;
        if (LABEL_AT[z]) { const cx = x0 + g.x * k, cy = y0 + g.y * k; if ((cx - X) ** 2 + (cy - Y) ** 2 > 900) { s += `<line x1="${X.toFixed(1)}" y1="${Y.toFixed(1)}" x2="${cx.toFixed(1)}" y2="${cy.toFixed(1)}" stroke="#3b4653" stroke-opacity=".6"/><circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="2.2" fill="#3b4653"/>`; fill = '#ffffff'; } }
        s += `<g class="ap-lab" font-size="16" fill="${ink(fill)}" stroke="${fill}" stroke-width=".27em" stroke-linejoin="round" paint-order="stroke" text-anchor="middle" pointer-events="none">` +
          `<text x="${X.toFixed(1)}" y="${Y.toFixed(1)}" dy="-.21em" font-size=".86em" opacity=".85">${esc(shortOf(z))}</text><text x="${X.toFixed(1)}" y="${Y.toFixed(1)}" dy=".86em" font-weight="700">${(v < 0 ? '−' : '') + '€' + Math.abs(v).toFixed(0)}</text></g>`;
      }
    }
    s += '</svg><div class="legend-scale">';
    for (let k = 0; k < sc.nb; k++) { const lo = sc.b0 + k * sc.step; s += `<div class="sw"><i style="background:${sc.ramp[k]}"></i><span>${k === 0 ? '€' : ''}${k < sc.nb - 1 ? lo : lo + '–' + (lo + sc.step)}</span></div>`; }
    return s + '</div>';
  }

  /* ---------- Spreads ---------- */
  const pairKey = p => p[0] + '|' + p[1];
  function pairStats(p, unit) {
    const [za, zb, mk] = p, [a, b] = iRange(S.from, S.to), d = D(), out = [];
    for (let i = a; i <= b; i++) {
      const la = d.loc[za][i], lb = d.loc[zb][i];
      if (la === null || lb === null) continue;
      const gl = la - lb;
      out.push({d: d.dates[i], pa: val(za, i, unit), pb: val(zb, i, unit), g: unit === 'eur' ? eurAt(za, gl, i) : gl, split: Math.abs(gl) >= SPLIT[mk]});
    }
    const n = out.length, sp = out.filter(o => o.split), aD = sp.filter(o => o.g > 0).length;
    const max = out.reduce((m, o) => (!m || Math.abs(o.g) > Math.abs(m.g) ? o : m), null);
    return {p, days: out, n, split: sp.length, aD, bD: sp.length - aD, meanAbs: n ? out.reduce((s, o) => s + Math.abs(o.g), 0) / n : null, mean: n ? out.reduce((s, o) => s + o.g, 0) / n : null, max};
  }
  function renderSpreads(body) {
    const unit = S.unit;
    if (!S.pair || !PAIRS.some(p => pairKey(p) === S.pair)) S.pair = pairKey(PAIRS[2]);
    const p = PAIRS.find(q => pairKey(q) === S.pair), [za, zb, mk, note] = p, st = pairStats(p, unit);
    const u = unitLabel(za), f = v => fmtV(za, v);
    const thr = mk === 'JP' ? 'any difference in the daily average (Japan\'s areas clear at exactly the same price whenever they\'re coupled, so any gap means at least one half-hour was split)'
      : `a gap of ${SYM[D().meta[za].ccy]}${SPLIT[mk]}/MWh or more (${mk === 'AU' ? 'NEM regions' : 'the two nodes'} always differ a little because of losses)`;
    body.innerHTML = `
      <section class="panel"><div class="lb-head"><div><h2 style="margin-bottom:4px">Price spreads</h2><p class="ph-sub">The gap between linked zones: Japan's areas, the NEM's interconnected regions, and New Zealand's two islands. Western Australia and Singapore have no links to these markets.</p></div>
        <button class="btn dl" type="button" data-dl="ap_spread">Download CSV</button></div>
        <div class="gm-ctrl" style="margin:2px 0 4px"><label class="mo-pick">Link <select id="ap-pair">${PAIRS.map(q => `<option value="${pairKey(q)}"${pairKey(q) === S.pair ? ' selected' : ''}>${esc(shortOf(q[0]) + ' – ' + shortOf(q[1]) + (q[3] ? ' (' + q[3] + ')' : ''))}</option>`).join('')}</select></label></div>
        <p class="mo-sum" id="ap-sp-sum"></p><div class="chart-wrap" id="ap-sp-chart"></div>
        <p class="map-note" style="max-width:none;margin-left:0">A day counts as split on ${esc(thr)}. Gap = ${esc(shortOf(za))} minus ${esc(shortOf(zb))}${unit === 'eur' ? ', in euro at each day\'s rate' : ''}.</p></section>
      <section class="panel"><div class="lb-head"><h2 style="margin:0">All links in this period</h2><button class="btn dl" type="button" data-dl="ap_spreads">Download CSV</button></div>
        <div class="tbl-scroll" id="ap-sp-table"></div></section>`;
    if (!st.n) $('#ap-sp-sum').textContent = 'No days with prices on both sides in this period.';
    else {
      const dear = st.aD === st.bD ? null : st.aD > st.bD ? za : zb;
      $('#ap-sp-sum').innerHTML = `<b>${esc(shortOf(za))}</b> and <b>${esc(shortOf(zb))}</b> were split on <b>${st.split}</b> of ${st.n} days (${pct0(st.split / st.n)}). ` +
        (st.split ? (dear ? `<b>${esc(shortOf(dear))}</b> was the dearer side on ${Math.max(st.aD, st.bD)} of them. ` : 'Each side was dearer equally often. ') : '') +
        `Average gap ${f(st.meanAbs)}; on average ${esc(shortOf(st.mean >= 0 ? za : zb))} was ${f(Math.abs(st.mean))} dearer.` +
        (st.max && Math.abs(st.max.g) > 0 ? ` Largest gap: ${f(Math.abs(st.max.g))} on ${esc(fmtShortDay(st.max.d))}, when ${esc(shortOf(st.max.g > 0 ? za : zb))} was dearer.` : '');
      const {buckets} = periodBuckets(S.from, S.to), by = new Map(st.days.map(o => [o.d, o]));
      for (const bk of buckets) { const v = bk.days.map(dd => by.get(dd)).filter(Boolean); bk.g = avgOf(v.map(o => o.g)); bk.s = v.length ? v.filter(o => o.split).length / v.length : null; }
      drawLines($('#ap-sp-chart'), {from: S.from, to: S.to, xs: buckets.map(b => b.x), labels: buckets.map(b => b.label), aria: 'Price gap', unit: u, zeroBase: true,
        fmt: v => (v < 0 ? '−' : '') + Math.abs(v).toFixed(u.indexOf('kWh') >= 0 ? 2 : 1),
        series: [{name: shortOf(za) + ' − ' + shortOf(zb), color: 'var(--s1)', vals: buckets.map(b => b.g)}],
        extra: i => buckets[i].s === null || buckets[i].days.length < 2 ? '' : '<br>Split on <b>' + pct0(buckets[i].s) + '</b> of days'});
    }
    DL.ap_spread = {name: 'apac-spread-' + za + '-' + zb + '-' + unit + '-' + S.from + '-' + S.to, header: ['date', za, zb, 'gap_' + za + '_minus_' + zb, 'split', 'unit'],
      rows: st.days.map(o => [o.d, R2(o.pa), R2(o.pb), R2(o.g), o.split ? 1 : 0, u])};
    const rows = PAIRS.map(q => pairStats(q, unit)).filter(r => r.n);
    $('#ap-sp-table').innerHTML = '<table class="click"><thead><tr><th>Link</th><th>Market</th><th class="num">Days split</th><th class="num">Average gap</th><th>Dearer side when split</th><th class="num">Largest gap</th></tr></thead><tbody>' +
      rows.map(r => { const [a, b] = r.p, dear = r.aD === r.bD ? '–' : shortOf(r.aD > r.bD ? a : b) + ' (' + pct0(Math.max(r.aD, r.bD) / Math.max(1, r.split)) + ')';
        return `<tr data-ap-pair="${pairKey(r.p)}"${pairKey(r.p) === S.pair ? ' class="mine"' : ''}><td>${esc(shortOf(a) + ' – ' + shortOf(b))}${r.p[3] ? ` <span class="ph-sub" style="display:inline">${esc(r.p[3])}</span>` : ''}</td><td>${esc(ctryOf(a))}</td><td class="num">${pct0(r.split / r.n)}</td><td class="num">${fmtV(a, r.meanAbs)}</td><td>${esc(r.split ? dear : '–')}</td><td class="num">${r.max ? fmtV(a, Math.abs(r.max.g)) + ' · ' + esc(fmtShortDay(r.max.d)) : '–'}</td></tr>`; }).join('') + '</tbody></table>';
    DL.ap_spreads = {name: 'apac-spreads-' + unit + '-' + S.from + '-' + S.to, header: ['link', 'market', 'days', 'days_split', 'share_split', 'average_gap', 'unit', 'dearer_side', 'largest_gap', 'largest_gap_date'],
      rows: rows.map(r => [r.p[0] + '-' + r.p[1], ctryOf(r.p[0]), r.n, r.split, R2(r.split / r.n), R2(r.meanAbs), unitLabel(r.p[0]), r.aD === r.bD ? '' : r.aD > r.bD ? r.p[0] : r.p[1], r.max ? R2(Math.abs(r.max.g)) : null, r.max ? r.max.d : ''])};
  }

  /* ---------- Negative prices and spikes ---------- */
  function renderNeg(body) {
    const d = D(), [a, b] = iRange(S.from, S.to), real = d.real;
    const rows = real.map(z => {
      let n = 0, share = 0, negDays = 0, spikes = 0, lo = null, dlo = null, hi = null, dhi = null;
      const thr = SPIKE[d.meta[z].ccy];
      for (let i = a; i <= b; i++) {
        if (d.neg[z][i] === null) continue;
        n++; share += d.neg[z][i]; if (d.neg[z][i] > 0) negDays++;
        if (d.hi[z][i] >= thr) spikes++;
        if (lo === null || d.lo[z][i] < lo) { lo = d.lo[z][i]; dlo = d.dates[i]; }
        if (hi === null || d.hi[z][i] > hi) { hi = d.hi[z][i]; dhi = d.dates[i]; }
      }
      return n ? {z, n, share: share / n, negDays, spikes, lo, dlo, hi, dhi, thr} : null;
    }).filter(Boolean);
    let tpcDays = 0, tpcPeriods = 0, sgDays = 0;
    for (let i = a; i <= b; i++) { const e = d.extra[d.dates[i]]; if (e && e.SG_tpc !== undefined) { sgDays++; if (e.SG_tpc > 0) { tpcDays++; tpcPeriods += e.SG_tpc; } } }
    const top = rows.slice().sort((p, q) => q.share - p.share)[0];
    body.innerHTML = `
      <section class="panel"><div class="lb-head"><div><h2 style="margin-bottom:4px">Negative prices</h2><p class="ph-sub">Share of each day's intervals with a price below zero (5 minutes in the NEM, 30 minutes elsewhere). Pick up to six zones for the chart.</p></div>
        <button class="btn dl" type="button" data-dl="ap_neg">Download CSV</button></div>
        <p class="mo-sum">${top && top.share > 0 ? `Most often negative in this period: <b>${esc(nameOf(top.z))}</b>, in ${(top.share * 100).toFixed(1)}% of its intervals, on ${top.negDays} of ${top.n} days.` : 'No negative prices in this period.'}</p>
        <div class="chart-wrap" id="ap-neg-chart"></div>
        <div class="zone-picker" style="margin-top:10px">${GROUPS.map(([g, zs]) => { const z2 = zs.filter(z => real.includes(z)); return z2.length ? `<div class="zp-row"><span class="rg">${g}</span><span class="chips">` + z2.map(z => { const k = S.negSel.indexOf(z); return `<button type="button" class="zp" data-ap-neg="${z}" aria-pressed="${k >= 0}" style="font-family:var(--f-body)"><i${k >= 0 ? ` style="background:${color(k)}"` : ''}></i>${esc(shortOf(z))}</button>`; }).join('') + '</span></div>' : ''; }).join('')}</div></section>
      <section class="panel"><div class="lb-head"><div><h2 style="margin-bottom:4px">Every zone in this period</h2><p class="ph-sub">Lowest and highest single interval in local currency; a spike is an interval at or above the threshold shown.</p></div>
        <button class="btn dl" type="button" data-dl="ap_negall">Download CSV</button></div>
        <div class="tbl-scroll"><table><thead><tr><th>Zone</th><th class="num">Intervals &lt;0</th><th class="num">Days with &lt;0</th><th class="num">Lowest interval</th><th class="num">Highest interval</th><th class="num">Spike days</th><th class="num">Spike threshold</th></tr></thead><tbody>
        ${rows.map(r => `<tr><td>${esc(nameOf(r.z))}</td><td class="num">${(r.share * 100).toFixed(1)}%</td><td class="num">${r.negDays} of ${r.n}</td><td class="num" title="${esc(fmtShortDay(r.dlo))}">${fmtV(r.z, r.lo, 'loc', 0)}</td><td class="num" title="${esc(fmtShortDay(r.dhi))}">${fmtV(r.z, r.hi, 'loc', 0)}</td><td class="num">${r.spikes}</td><td class="num">${fmtV(r.z, r.thr, 'loc', 0)}</td></tr>`).join('')}
        </tbody></table></div>
        <p class="map-note" style="max-width:none;margin-left:0">Singapore: EMA's Temporary Price Cap applied ${tpcDays ? `on <b>${tpcDays}</b> of ${sgDays} days (${tpcPeriods} half-hours)` : `on none of the ${sgDays} days`} in this period. Japan's prices can't go below ¥0.01/kWh.</p></section>`;
    const series = S.negSel.map((z, k) => ({z, k, ...bucketed(i => d.neg[z][i] === null ? null : d.neg[z][i] * 100)}));
    if (series.length) drawLines($('#ap-neg-chart'), {from: S.from, to: S.to, xs: series[0].buckets.map(bk => bk.x), labels: series[0].buckets.map(bk => bk.label), aria: 'Share of intervals with a negative price', unit: '%', zeroBase: true,
      series: series.map(sr => ({name: shortOf(sr.z), color: color(sr.k), vals: sr.vals})), fmt: v => v.toFixed(1) + '%'});
    else $('#ap-neg-chart').innerHTML = '<p class="map-msg" style="padding:30px 0">Pick zones below.</p>';
    DL.ap_neg = {name: 'apac-negative-share-' + S.from + '-' + S.to, header: ['date'].concat(S.negSel.map(z => z + '_share_negative')),
      rows: (() => { const r = []; for (let i = a; i <= b; i++) r.push([d.dates[i]].concat(S.negSel.map(z => d.neg[z][i] === null ? null : Math.round(d.neg[z][i] * 10000) / 10000))); return r; })()};
    DL.ap_negall = {name: 'apac-negative-and-spikes-' + S.from + '-' + S.to, header: ['zone', 'name', 'days', 'share_negative', 'days_with_negative', 'lowest_interval', 'lowest_date', 'highest_interval', 'highest_date', 'spike_days', 'spike_threshold', 'unit'],
      rows: rows.map(r => [r.z, nameOf(r.z), r.n, Math.round(r.share * 10000) / 10000, r.negDays, R2(r.lo), r.dlo, R2(r.hi), r.dhi, r.spikes, r.thr, unitLabel(r.z, 'loc')])};
  }

  /* ---------- Records ---------- */
  function renderRecords(body) {
    const d = D(), all = S.rcZone === 'ALL', zones = all ? d.real : [S.rcZone], metric = S.rcMetric;
    const unit = all ? 'eur' : S.unit;
    const y0 = +d.first.slice(0, 4), y1 = +d.last.slice(0, 4), years = []; for (let y = y1; y >= y0; y--) years.push(String(y));
    const keep = dd => (S.rcYear === 'all' || dd.slice(0, 4) === S.rcYear) && (S.rcMonth === 'all' || dd.slice(5, 7) === S.rcMonth);
    const kindHi = metric === 'avg' ? 'loc' : 'hi', kindLo = metric === 'avg' ? 'loc' : 'lo';
    const hiRows = [], loRows = [];
    d.dates.forEach((dd, i) => { if (!keep(dd)) return; for (const z of zones) {
      const h = val(z, i, unit, kindHi), l = val(z, i, unit, kindLo);
      if (h !== null) hiRows.push({d: dd, z, v: h}); if (l !== null) loRows.push({d: dd, z, v: l}); } });
    hiRows.sort((p, q) => q.v - p.v); loRows.sort((p, q) => p.v - q.v);
    const top = S.rcMore ? 50 : 10, MF = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
    const tbl = list => '<table><thead><tr><th class="num">#</th><th>Day</th>' + (all ? '<th>Zone</th>' : '') + `<th class="num">${unit === 'eur' ? '€/MWh' : esc(unitLabel(zones[0]))}</th></tr></thead><tbody>` +
      list.slice(0, top).map((r, k) => { const recent = daysBetween(r.d, isoLocal(new Date())) < 30;
        return `<tr${recent ? ' class="rc-new"' : ''}><td class="num">${k + 1}</td><td>${esc(WDAYS[parseISO(r.d).getDay()] + ' ' + fmtShortDay(r.d))}${recent ? '<span class="tag-new">recent</span>' : ''}</td>${all ? `<td>${esc(nameOf(r.z))}</td>` : ''}<td class="num">${fmtV(r.z, r.v, unit)}</td></tr>`; }).join('') + '</tbody></table>';
    body.innerHTML = `
      <section class="panel"><div class="lb-head"><div><h2 style="margin-bottom:4px">Records</h2><p class="ph-sub">The highest and lowest prices, for one zone or all of them. Records use the whole history, not the period above.</p></div>
        <button class="btn dl" type="button" data-dl="ap_records">Download CSV</button></div>
        <div class="gm-ctrl" style="margin:2px 0 4px;flex-wrap:wrap;gap:8px 14px">
          <label class="mo-pick">Zone <select id="ap-rc-zone"><option value="ALL">All zones</option>${d.real.map(z => `<option value="${z}"${z === S.rcZone ? ' selected' : ''}>${esc(nameOf(z))}</option>`).join('')}<option value="NZ-AVG"${S.rcZone === 'NZ-AVG' ? ' selected' : ''}>New Zealand average</option></select></label>
          <label class="mo-pick">Price <select id="ap-rc-metric"><option value="avg"${metric === 'avg' ? ' selected' : ''}>Daily average</option><option value="int"${metric === 'int' ? ' selected' : ''}>Single interval</option></select></label>
          <label class="mo-pick">Year <select id="ap-rc-year"><option value="all">All years</option>${years.map(y => `<option${y === S.rcYear ? ' selected' : ''}>${y}</option>`).join('')}</select></label>
          <label class="mo-pick">Month <select id="ap-rc-month"><option value="all">All months</option>${MF.map((m, i) => { const v = String(i + 1).padStart(2, '0'); return `<option value="${v}"${v === S.rcMonth ? ' selected' : ''}>${m}</option>`; }).join('')}</select></label></div>
        <p class="mo-sum">${hiRows.length ? `Highest <b>${fmtV(hiRows[0].z, hiRows[0].v, unit)}</b>${all ? ' (' + esc(nameOf(hiRows[0].z)) + ')' : ''} on ${esc(fmtShortDay(hiRows[0].d))}; lowest <b>${fmtV(loRows[0].z, loRows[0].v, unit)}</b>${all ? ' (' + esc(nameOf(loRows[0].z)) + ')' : ''} on ${esc(fmtShortDay(loRows[0].d))}.` : 'No prices for this choice.'}</p>
        <div class="rc-grid"><div><h3 class="ph-h3">Highest</h3><div class="tbl-scroll">${tbl(hiRows)}</div></div><div><h3 class="ph-h3">Lowest</h3><div class="tbl-scroll">${tbl(loRows)}</div></div></div>
        ${hiRows.length > 10 ? `<button class="btn" type="button" data-ap-more style="margin-top:12px">${S.rcMore ? 'Show top 10' : 'Show top 50'}</button>` : ''}
        <p class="map-note" style="max-width:none;margin-left:0">${metric === 'avg' ? 'Daily averages' : 'Single intervals: 5 minutes in the NEM, 30 minutes elsewhere'}${all ? ', in euro at each day\'s ECB rate so markets compare' : ''}.${S.rcZone === 'NZ-AVG' && metric === 'int' ? ' The New Zealand average has daily values only.' : ''} Recent: a day in the last 30 days.</p></section>`;
    DL.ap_records = {name: 'apac-records-' + (all ? 'all-zones' : S.rcZone) + '-' + metric + '-' + unit + '-' + S.rcYear + '-' + S.rcMonth, header: ['list', 'rank', 'date', 'zone', 'value', 'unit'],
      rows: [].concat(hiRows.slice(0, 50).map((r, k) => ['highest', k + 1, r.d, r.z, R2(r.v), unitLabel(r.z, unit)]), loRows.slice(0, 50).map((r, k) => ['lowest', k + 1, r.d, r.z, R2(r.v), unitLabel(r.z, unit)]))};
  }

  /* ---------- Generation ---------- */
  // every name maps to a colour token in index.html (one palette for all generation charts)
  const FUEL_TOK = {'Coal': 'coal', 'Black coal': 'coal', 'Brown coal': 'lignite', 'Lignite': 'lignite',
    'Gas': 'gas', 'LNG': 'gas', 'CCGT/cogen/trigen': 'gas', 'Steam turbine': 'steam', 'Gas turbine': 'gt',
    'Oil': 'oil', 'Diesel': 'oil', 'Other thermal': 'other', 'Other non-RES': 'other', 'Nuclear': 'nuclear',
    'Wind': 'wind', 'Wind onshore': 'wind', 'Wind offshore': 'windoff', 'Solar': 'solar', 'Solar (utility)': 'solar', 'Rooftop solar': 'rooftop',
    'Geothermal': 'geo', 'Biomass': 'bio', 'Bioenergy': 'bio', 'Wood': 'bio', 'Biogas': 'biogas', 'Other RES': 'otherres',
    'Hydro': 'hydro', 'Pumped storage': 'pumped', 'Battery': 'battery', 'Storage (net)': 'battery',
    'Net import/export': 'import', 'Import': 'import', 'Export': 'export', 'Other': 'unspec'};
  const fuelCol = f => getComputedStyle(document.documentElement).getPropertyValue('--t-' + (FUEL_TOK[f] || 'unspec')).trim() || '#9aa6b2';
  const RENEW = new Set(['Hydro', 'Wind', 'Solar (utility)', 'Solar', 'Rooftop solar', 'Bioenergy', 'Biomass', 'Wood', 'Geothermal']);
  const JP_REGS = ['JP-HKD', 'JP-THK', 'JP-TKY', 'JP-CHB', 'JP-HKR', 'JP-KNS', 'JP-CGK', 'JP-SKK', 'JP-KYS'];
  const GEN_AREAS = [['JP', 'Japan (all areas)'], ['JP-HKD', 'Hokkaido'], ['JP-THK', 'Tohoku'], ['JP-TKY', 'Tokyo'], ['JP-CHB', 'Chubu'],
    ['JP-HKR', 'Hokuriku'], ['JP-KNS', 'Kansai'], ['JP-CGK', 'Chugoku'], ['JP-SKK', 'Shikoku'], ['JP-KYS', 'Kyushu'], ['NEM', 'NEM (all five regions)'], ['NEM-QLD', 'Queensland'], ['NEM-NSW', 'New South Wales'], ['NEM-VIC', 'Victoria'],
    ['NEM-SA', 'South Australia'], ['NEM-TAS', 'Tasmania'], ['WA', 'Western Australia'], ['NZ', 'New Zealand'], ['SG', 'Singapore']];
  const side = {gen: 'idle', GEN: null, fuel: 'idle', FUEL: null, TTF: null};
  function loadSide(kind, url, after) {
    if (side[kind] !== 'idle') return;
    side[kind] = 'loading';
    fetch(url, {cache: 'no-cache'}).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(j => { after(j); side[kind] = 'ok'; render(); })
      .catch(() => { side[kind] = 'none'; render(); });
  }
  function genArea(area) {   // {fuels, days: Map(date -> [MWh per fuel]), meta}
    const A = side.GEN.areas;
    if (area === 'JP') {   // Japan: the nine areas; Hokkaido's data starts later, so earlier days cover eight
      const regs = JP_REGS.map(k => A[k]).filter(Boolean), core = regs.filter(r => r.name !== 'Hokkaido'), hk = A['JP-HKD'];
      if (core.length < 8) return null;
      const fuels = core[0].fuels, days = new Map();
      let eight = 0;
      for (const d of Object.keys(core[0].days)) {
        if (!core.every(r => r.days[d])) continue;
        const rs = hk && hk.days[d] ? core.concat([hk]) : (eight++, core);
        days.set(d, fuels.map((f, k) => rs.reduce((a, r) => a + (r.days[d][k] || 0), 0)));
      }
      const hkFirst = hk && hk.first;
      return {meta: Object.assign({}, core[0], {name: 'Japan', source: 'The nine grid companies, area supply-demand actuals (エリア需給実績)',
        note: core[0].note.replace(/ Data from April 2024.*$/, '') + (hkFirst ? ` Hokkaido keeps only the last two days online, so the total covers eight areas before ${fmtShortDay(hkFirst)}.` : ' Hokkaido isn\'t in the total yet (its data starts when this site began collecting it).')}), fuels, days};
    }
    if (area !== 'NEM') { const a = A[area]; return a ? {meta: a, fuels: a.fuels, days: new Map(Object.entries(a.days))} : null; }
    const regs = ['NEM-QLD', 'NEM-NSW', 'NEM-VIC', 'NEM-SA', 'NEM-TAS'].map(k => A[k]).filter(Boolean);
    if (!regs.length) return null;
    const fuels = regs[0].fuels, days = new Map();
    for (const d of Object.keys(regs[0].days)) {
      if (!regs.every(r => r.days[d])) continue;
      days.set(d, fuels.map((f, k) => { const v = regs.map(r => r.days[d][k]); return v.some(x => x === null) ? null : v.reduce((a, b) => a + b, 0); }));
    }
    return {meta: Object.assign({}, regs[0], {name: 'NEM'}), fuels, days};
  }
  function renderGen(body) {
    if (side.gen === 'idle') loadSide('gen', 'data/apac_gen.json', j => { side.GEN = j; });
    if (side.gen !== 'ok') { body.innerHTML = '<section class="panel"><h2>Generation</h2><p class="mo-sum">' + (side.gen === 'none' ? 'The generation data isn\'t available yet.' : 'Loading…') + '</p></section>'; return; }
    const avail = GEN_AREAS.filter(([k]) => k === 'NEM' ? side.GEN.areas['NEM-NSW'] : k === 'JP' ? side.GEN.areas['JP-TKY'] : side.GEN.areas[k] && Object.keys(side.GEN.areas[k].days).length);
    if (!avail.some(([k]) => k === S.gArea)) S.gArea = avail.length ? avail[0][0] : 'NEM';
    const G = genArea(S.gArea);
    const sel = `<label class="mo-pick">Area <select id="ap-gen-area">${avail.map(([k, l]) => `<option value="${k}"${k === S.gArea ? ' selected' : ''}>${esc(l)}</option>`).join('')}</select></label>`;
    const seg = `<div class="seg seg-sm" role="group" aria-label="Show"><button type="button" data-ap-gen-unit="share" aria-pressed="${S.genUnit === 'share'}">Share</button><button type="button" data-ap-gen-unit="gwh" aria-pressed="${S.genUnit === 'gwh'}">GWh</button></div>`;
    if (!G) { body.innerHTML = `<section class="panel"><h2>Generation</h2>${sel}<p class="mo-sum">No data for this area.</p></section>`; return; }
    const ds = [...G.days.keys()].sort(), first = ds[0], last = ds[ds.length - 1];
    const from = S.from < first ? first : S.from, to = S.to > last ? last : S.to;
    const roofK = G.fuels.indexOf('Rooftop solar');
    body.innerHTML = `
      <section class="panel"><div class="lb-head"><div><h2 style="margin-bottom:4px">Generation mix · ${esc(G.meta.name)}</h2><p class="ph-sub">What each fuel or plant type produced, for the period above.</p></div>
        <div class="gm-ctrl">${sel}${seg}<button class="btn dl" type="button" data-dl="ap_gen">Download CSV</button></div></div>
        <p class="mo-sum" id="ap-gen-sum"></p><div class="chart-wrap" id="ap-gen-chart"></div><div class="ph-legend" id="ap-gen-key" style="margin-top:8px"></div>
        <div class="tbl-scroll" id="ap-gen-table"></div>
        <p class="map-note" style="max-width:none;margin-left:0">${esc(G.meta.note || '')} Data from ${esc(fmtShortDay(first))} to ${esc(fmtShortDay(last))}. Source: ${esc(G.meta.source || '')}.</p></section><div id="ap-gc-wrap"></div>`;
    if (from > to) { $('#ap-gen-sum').textContent = 'No generation data in this period: the data runs from ' + fmtShortDay(first) + ' to ' + fmtShortDay(last) + '.'; return; }
    // a NEM day counts once AEMO's rooftop solar estimate is in (it comes weekly); until then it is left out
    const ok = d => roofK < 0 || G.days.get(d)[roofK] !== null;
    const inP = ds.filter(d => d >= from && d <= to), days = inP.filter(ok), roofMissing = inP.length - days.length;
    if (!days.length) { $('#ap-gen-sum').textContent = 'No complete days in this period yet: rooftop solar for these days hasn\'t been published.'; return; }
    // curtailed solar and wind (Japan) aren't generation: kept out of the mix, reported in the summary
    const curt = new Set(G.meta.curtail || []);
    const tot = G.fuels.map((f, k) => curt.has(f) ? 0 : days.reduce((a, d) => a + (G.days.get(d)[k] || 0), 0));
    const sum = tot.reduce((a, b) => a + b, 0);
    const order = G.fuels.map((f, k) => k).filter(k => !curt.has(G.fuels[k]) && tot[k] > 0.0005 * sum);
    const cTot = f => { const k = G.fuels.indexOf(f); return k < 0 ? 0 : days.reduce((a, d) => a + (G.days.get(d)[k] || 0), 0); };
    const cS = cTot('Solar curtailed'), cW = cTot('Wind curtailed'), oS = tot[G.fuels.indexOf('Solar')] || 0, oW = tot[G.fuels.indexOf('Wind')] || 0;
    const curtTxt = curt.size && (cS + cW) > 0 ? ` Curtailed: solar <b>${(cS / 1000).toLocaleString('en', {maximumFractionDigits: 1})} GWh</b> (${(cS / (oS + cS || 1) * 100).toFixed(1)}% of its potential), wind ${(cW / 1000).toLocaleString('en', {maximumFractionDigits: 1})} GWh (${(cW / (oW + cW || 1) * 100).toFixed(1)}%).` :
      curt.size ? ' No solar or wind was curtailed.' : '';
    const ren = order.filter(k => RENEW.has(G.fuels[k])).reduce((a, k) => a + tot[k], 0);
    const top = order.slice().sort((a, b) => tot[b] - tot[a])[0];
    $('#ap-gen-sum').innerHTML = `${days.length} day${days.length === 1 ? '' : 's'}, <b>${(sum / 1000).toLocaleString('en', {maximumFractionDigits: 0})} GWh</b> in total. Largest source: <b>${esc(G.fuels[top])}</b> (${(tot[top] / sum * 100).toFixed(1)}%). ` +
      (S.gArea === 'SG' ? '' : `Renewables: <b>${(ren / sum * 100).toFixed(1)}%</b>.`) + curtTxt + (S.from < first || S.to > last ? ` <span class="ph-sub" style="display:inline">The data covers ${esc(fmtShortDay(from))} – ${esc(fmtShortDay(to))} of the period.</span>` : '') +
      (roofMissing ? ` <span class="ph-sub" style="display:inline">${roofMissing === 1 ? 'The last day is' : 'The last ' + roofMissing + ' days are'} left out until AEMO publishes the rooftop solar estimate (weekly).</span>` : '');
    // stacked chart by bucket
    const {buckets} = periodBuckets(from, to);
    const rows = buckets.map(bk => { const dd = bk.days.filter(d => G.days.has(d) && ok(d)); const v = order.map(k => dd.reduce((a, d) => a + (G.days.get(d)[k] || 0), 0)); const t = v.reduce((a, b) => a + b, 0); return {bk, v, t, n: dd.length}; }).filter(r => r.t > 0);
    stacked($('#ap-gen-chart'), rows, order.map(k => ({name: G.fuels[k], color: fuelCol(G.fuels[k])})), from, to, S.genUnit);
    $('#ap-gen-key').innerHTML = order.map(k => `<span class="lg" style="padding:4px 10px"><i style="background:${fuelCol(G.fuels[k])};height:10px;width:10px"></i>${esc(G.fuels[k])}</span>`).join('');
    $('#ap-gen-table').innerHTML = '<table><thead><tr><th>Fuel or type</th><th class="num">GWh</th><th class="num">Share</th><th class="num">Average MW</th></tr></thead><tbody>' +
      order.slice().sort((a, b) => tot[b] - tot[a]).map(k => `<tr><td><span style="display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:7px;background:${fuelCol(G.fuels[k])}"></span>${esc(G.fuels[k])}</td><td class="num">${(tot[k] / 1000).toLocaleString('en', {maximumFractionDigits: 1, minimumFractionDigits: 1})}</td><td class="num">${(tot[k] / sum * 100).toFixed(1)}%</td><td class="num">${Math.round(tot[k] / days.length / 24).toLocaleString('en')}</td></tr>`).join('') + '</tbody></table>';
    DL.ap_gen = {name: 'apac-generation-' + S.gArea + '-' + from + '-' + to, header: ['date'].concat(G.fuels.map(f => f.replace(/[^\w]+/g, '_').toLowerCase() + '_mwh')),
      rows: days.map(d => [d].concat(G.days.get(d).map(v => v === null ? null : Math.round(v * 10) / 10)))};
    renderGasCoal($('#ap-gc-wrap'), G, ok, from, to);
  }

  /* ---------- Gas vs coal: areas with both (Japan, the NEM, WA, New Zealand); fuel costs for Japan ---------- */
  const GAS_F = new Set(['LNG', 'Gas']), COAL_F = new Set(['Coal', 'Black coal', 'Brown coal']);
  const MON3 = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const pct1 = v => v === null || v === undefined ? '–' : v.toFixed(1) + '%';
  function renderGasCoal(box, G, ok, from, to) {
    const gK = G.fuels.map((f, k) => GAS_F.has(f) ? k : -1).filter(k => k >= 0), cK = G.fuels.map((f, k) => COAL_F.has(f) ? k : -1).filter(k => k >= 0);
    const curt = new Set(G.meta.curtail || []);
    const all = [...G.days.keys()].sort().filter(ok);
    const dv = new Map(all.map(d => { const v = G.days.get(d); return [d, {g: gK.reduce((a, k) => a + (v[k] || 0), 0), c: cK.reduce((a, k) => a + (v[k] || 0), 0),
      t: v.reduce((a, x, k) => a + (curt.has(G.fuels[k]) ? 0 : (x || 0)), 0)}]; }));
    const agg = ds => { let g = 0, c = 0, t = 0, n = 0; for (const d of ds) { const r = dv.get(d); if (!r) continue; g += r.g; c += r.c; t += r.t; n++; } return {g, c, t, n}; };
    const tot = agg(all);
    if (!gK.length || !cK.length || tot.g <= 0 || tot.c <= 0) { box.innerHTML = ''; return; }
    const jp = S.gArea === 'JP' || S.gArea.indexOf('JP-') === 0, gn = gK.length === 1 ? G.fuels[gK[0]] : 'Gas', gl = gn === 'LNG' ? 'LNG' : 'gas', mode = S.gcMode === 'years' ? 'years' : 'period';
    const fyStart = jp ? 4 : 1, fyName = y => jp ? 'FY' + y : String(y);
    if (jp && side.fuel === 'idle') loadSide('fuel', 'data/apac_fuel.json', j => { side.FUEL = j; fetch('data/fuel_prices.json').then(r => r.json()).then(t => { side.TTF = t; render(); }).catch(() => {}); });
    const h3 = t => `<h3 class="ph-h3" style="font-size:15px;margin:18px 0 6px">${t}</h3>`;
    box.innerHTML = `<section class="panel"><div class="lb-head"><div><h2 style="margin-bottom:4px">Gas vs coal · ${esc(G.meta.name)}</h2>
        <p class="ph-sub">How the work of the gas and coal plants was split${jp ? ', and what the fuel for a MWh cost on each' : ''}. ${jp ? 'Charts 1 and 3 follow' : 'Chart 1 follows'} the period above.</p></div>
        <div class="gm-ctrl"><button class="btn dl" type="button" data-dl="ap_gc">Download CSV</button></div></div>
        <p class="mo-sum" id="ap-gc-sum"></p>
        ${h3(`1 · ${esc(gn)} and coal, ${S.genUnit === 'gwh' ? 'GWh per day' : '% of all generation'}`)}<div class="chart-wrap" id="ap-gc-a"></div><div class="ph-legend" id="ap-gc-a-key" style="margin-top:6px"></div>
        <div class="lb-head" style="margin-top:6px">${h3(`2 · ${esc(gn)} share of ${esc(gl)} + coal`)}<div class="seg seg-sm" role="group" aria-label="View"><button type="button" data-ap-gc-mode="period" aria-pressed="${mode === 'period'}">Over the period</button><button type="button" data-ap-gc-mode="years" aria-pressed="${mode === 'years'}">Compare years</button></div></div>
        <div class="chart-wrap" id="ap-gc-b"></div><div class="ph-legend" id="ap-gc-b-key" style="margin-top:6px"></div>
        ${jp ? `<div class="lb-head" style="margin-top:6px">${h3('3 · Fuel cost of a MWh, by month')}<button class="btn dl" type="button" data-dl="ap_gc_cost">Download CSV</button></div><div class="chart-wrap" id="ap-gc-c"></div><div class="ph-legend" id="ap-gc-c-key" style="margin-top:6px"></div>` : ''}
        <p class="map-note" style="max-width:none;margin-left:0" id="ap-gc-note"></p></section>`;
    const key = (id, items) => { $(id).innerHTML = items.map(([c, t, w]) => `<span class="lg" style="padding:4px 10px"><i style="background:${c};height:${w || 3}px;width:14px;border-radius:2px"></i>${esc(t)}</span>`).join(''); };
    const gCol = 'var(--t-steam)', cCol = 'var(--t-coal)';
    // 1: both fuels over the period
    const inP = all.filter(d => d >= from && d <= to), P = agg(inP);
    const {buckets} = periodBuckets(from, to);
    const bk = buckets.map(b => ({b, a: agg(b.days.filter(d => dv.has(d)))}));
    const val = (a, f) => !a.n ? null : S.genUnit === 'gwh' ? a[f] / 1000 / a.n : a[f] / a.t * 100;
    drawLines($('#ap-gc-a'), {from, to, xs: bk.map(o => o.b.x), labels: bk.map(o => o.b.label), aria: gn + ' and coal generation', unit: S.genUnit === 'gwh' ? 'GWh/d' : '%', zeroBase: false,
      series: [{name: gn, color: gCol, vals: bk.map(o => val(o.a, 'g'))}, {name: 'Coal', color: cCol, vals: bk.map(o => val(o.a, 'c'))}],
      fmt: v => S.genUnit === 'gwh' ? v.toFixed(1) + ' GWh/d' : v.toFixed(1) + '%'});
    key('#ap-gc-a-key', [[gCol, gn], [cCol, 'Coal']]);
    // 2: gas ÷ (gas + coal), over the period (with the same days a year earlier) or one line per year
    const ratio = a => a.g + a.c > 0 ? a.g / (a.g + a.c) * 100 : null;
    const yAgo = d => (+d.slice(0, 4) - 1) + d.slice(4);
    if (mode === 'period') {
      const prev = bk.map(o => { const ds = o.b.days.map(yAgo).filter(d => dv.has(d)); return ds.length >= o.b.days.length / 2 ? ratio(agg(ds)) : null; });
      const ser = [{name: gn + ' share of ' + gl + ' + coal', color: 'var(--t-import)', vals: bk.map(o => o.a.n ? ratio(o.a) : null), width: 2.5}];
      if (prev.some(v => v !== null)) ser.push({name: 'Same days a year earlier', color: 'var(--muted)', vals: prev, width: 1.5});
      drawLines($('#ap-gc-b'), {from, to, xs: bk.map(o => o.b.x), labels: bk.map(o => o.b.label), aria: gn + ' share of ' + gn + ' and coal', unit: '%', zeroBase: false, series: ser, fmt: v => v.toFixed(1) + '%'});
      key('#ap-gc-b-key', ser.map(s_ => [s_.color, s_.name]));
    } else {
      const months = jp ? [3, 4, 5, 6, 7, 8, 9, 10, 11, 0, 1, 2] : [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11];
      const byYM = new Map();
      for (const d of all) { const k = d.slice(0, 7); if (!byYM.has(k)) byYM.set(k, []); byYM.get(k).push(d); }
      const fyOf = d => { const y = +d.slice(0, 4), m = +d.slice(5, 7); return m >= fyStart ? y : y - 1; };
      const years = [...new Set(all.map(fyOf))].sort();
      const cols = ['var(--s4)', 'var(--s3)', 'var(--s5)', 'var(--s1)', gCol, 'var(--s2)'];
      const ser = years.map((fy, i) => ({name: fyName(fy), color: i === years.length - 1 ? 'var(--t-import)' : cols[(years.length - 1 - i) % cols.length], width: i === years.length - 1 ? 2.5 : 1.75,
        vals: months.map(m => { const y = m + 1 >= fyStart ? fy : fy + 1, ds = byYM.get(y + '-' + String(m + 1).padStart(2, '0')) || []; return ds.length >= 7 ? ratio(agg(ds)) : null; }),
        days: months.map(m => { const y = m + 1 >= fyStart ? fy : fy + 1; return (byYM.get(y + '-' + String(m + 1).padStart(2, '0')) || []).length; })}));
      catLines($('#ap-gc-b'), {cats: months.map(m => MON3[m]), series: ser, unit: '%', fmt: v => v.toFixed(1) + '%', aria: gn + ' share of ' + gn + ' and coal by ' + (jp ? 'fiscal year' : 'year')});
      key('#ap-gc-b-key', ser.map(s_ => [s_.color, s_.name + (jp ? ' (Apr–Mar)' : '')]));
    }
    // summary
    const PY = agg(inP.map(yAgo).filter(d => dv.has(d)));
    let sum = !P.n ? 'No days with data in this period.' :
      `Over the period, ${esc(gl)} made <b>${pct1(P.g / P.t * 100)}</b> of generation and coal <b>${pct1(P.c / P.t * 100)}</b>. ${esc(gn)} share of ${esc(gl)} + coal: <b>${pct1(ratio(P))}</b>` +
      (PY.n >= P.n * 0.8 ? ` (same days a year earlier: ${pct1(ratio(PY))}, ${(ratio(P) - ratio(PY) >= 0 ? '+' : '−') + Math.abs(ratio(P) - ratio(PY)).toFixed(1)} points).` : '.');
    $('#ap-gc-sum').innerHTML = sum;
    DL.ap_gc = {name: 'apac-gas-vs-coal-' + S.gArea + '-' + from + '-' + to, header: ['date', 'gas_mwh', 'coal_mwh', 'all_generation_mwh', 'gas_share_of_gas_and_coal_pct'],
      rows: inP.map(d => { const r = dv.get(d); return [d, Math.round(r.g), Math.round(r.c), Math.round(r.t), R2(ratio(r))]; })};
    let note = `${esc(gn)} share of ${esc(gl)} + coal = ${esc(gl)} generation ÷ (${esc(gl)} + coal generation): demand, nuclear, hydro, solar and wind drop out, so what is left is the split between the two fuels. ` +
      (mode === 'years' ? `Compare years uses all the data, month by month${jp ? ', by fiscal year (April to March)' : ''}; months with fewer than 7 days of data are left out. ` : '') +
      (S.gArea === 'NEM' || S.gArea.indexOf('NEM') === 0 ? 'Coal: black and brown coal together. ' : '');
    // 3: fuel cost of a MWh (Japan): gas plant on JKM and on Japan's LNG import price, coal plant on Newcastle
    if (jp) {
      if (side.fuel !== 'ok') { $('#ap-gc-c').innerHTML = '<p class="map-msg" style="padding:24px 0">' + (side.fuel === 'none' ? 'The fuel prices aren\'t available.' : 'Loading…') + '</p>'; }
      else {
        const F = side.FUEL, J = F.jkm.days, WB = (F.wb && F.wb.months) || {}, NC = (F.newc && F.newc.days) || {}, eur = S.unit === 'eur';
        const As = side.TTF && side.TTF.meta && side.TTF.meta.assumptions ? side.TTF.meta.assumptions : {gas_ccgt: {eff: 0.56}, coal: {eff: 0.4, mwh_per_t: 6.978}};
        const eG = As.gas_ccgt.eff, eC = As.coal.eff, mwhT = As.coal.mwh_per_t || 6.978, MW = F.jkm.mwh_per_mmbtu || 0.293071;
        const usdK = Object.keys(F.usd || {});
        const mAvg = (obj, ym, f) => avgOf(Object.keys(obj).filter(d => d.slice(0, 7) === ym).map(d => f(obj[d])));
        const ms = [];
        for (let y = +from.slice(0, 4), m = +from.slice(5, 7); y * 100 + m <= +to.slice(0, 4) * 100 + +to.slice(5, 7); m === 12 ? (y++, m = 1) : m++) {
          const ym = y + '-' + String(m).padStart(2, '0'), a = ym + '-01' < from ? from : ym + '-01', last = isoLocal(new Date(y, m, 0)), b = last > to ? to : last;
          const rate = avgOf(usdK.filter(d => d.slice(0, 7) === ym).map(d => F.usd[d]));
          const jk = mAvg(J, ym, v => v[0]), w = WB[ym] || [null, null], ncI = mAvg(NC, ym, v => v[0]);
          const coalUsd = w[0] !== null ? w[0] : ncI, coalSrc = w[0] !== null ? 'World Bank' : ncI !== null ? 'ICE, month to date' : null;
          const cv = (usd, f) => usd === null ? null : (eur ? (rate ? f(usd) / rate : null) : f(usd));
          ms.push({ym, x: daysBetween(from, a) + daysBetween(a, b) / 2, label: MON3[m - 1] + ' ' + y, jk, lng: w[1], coal: coalUsd, coalSrc,
            gJ: cv(jk, v => v / MW / eG), gL: cv(w[1], v => v / MW / eG), cN: cv(coalUsd, v => v / mwhT / eC)});
        }
        const ser = [{name: 'Gas plant on JKM (spot LNG)', color: 'var(--s2)', vals: ms.map(o => o.gJ)},
          {name: 'Gas plant on Japan\'s LNG import price', color: 'var(--s1)', vals: ms.map(o => o.gL)},
          {name: 'Coal plant on Newcastle coal', color: cCol, vals: ms.map(o => o.cN), width: 2.5}];
        const u = eur ? '€/MWh' : '$/MWh', fm = v => (eur ? '€' : '$') + v.toFixed(1);
        drawLines($('#ap-gc-c'), {from, to, xs: ms.map(o => o.x), labels: ms.map(o => o.label), aria: 'Fuel cost of a MWh from gas and coal plants', unit: u, zeroBase: true, series: ser, fmt: fm,
          extra: i => ms[i].coalSrc === 'ICE, month to date' ? '<br><span style="color:var(--muted)">Coal: ICE, month to date</span>' : ''});
        key('#ap-gc-c-key', ser.map(s_ => [s_.color, s_.name]));
        const lastW = Object.keys(WB).sort().filter(k => WB[k][0] !== null).pop(), lastN = Object.keys(NC).sort().pop();
        const lm = ms.filter(o => o.gL !== null && o.cN !== null).pop();
        if (lm) $('#ap-gc-sum').innerHTML += ` Fuel for a MWh in ${esc(lm.label)}: gas <b>${fm(lm.gL)}</b> on Japan's LNG import price${lm.gJ !== null ? ' (' + fm(lm.gJ) + ' on JKM)' : ''}, coal <b>${fm(lm.cN)}</b>.`;
        note += `Fuel cost = fuel price ÷ plant efficiency (gas ${Math.round(eG * 100)}%, coal ${Math.round(eC * 100)}%; coal at 6,000 kcal/kg = ${mwhT} MWh per tonne; 1 MMBtu = 0.293 MWh), before carbon and running costs` +
          (eur ? '; euro at the ECB rate, averaged over the month' : '') + `. Japan buys most of its LNG on long-term contracts linked to oil, so its import price moves slower than JKM, which prices spot cargoes. ` +
          `Sources: World Bank Pink Sheet, monthly (Coal, Australian: Newcastle 6,000 kcal/kg; Liquefied natural gas, Japan)${lastW ? ', to ' + esc(MON3[+lastW.slice(5) - 1] + ' ' + lastW.slice(0, 4)) : ''}; ` +
          `for later months, ICE globalCOAL Newcastle Coal Futures, next-month contract, month to date${lastN ? ' (latest ' + esc(fmtShortDay(lastN)) + ': $' + NC[lastN][0].toFixed(2) + '/t, ' + esc(NC[lastN][1]) + ')' : ''}; JKM as in the Fuel tab. `;
        DL.ap_gc_cost = {name: 'apac-fuel-cost-japan-' + from + '-' + to, header: ['month', 'jkm_usd_mmbtu', 'lng_japan_import_usd_mmbtu', 'newcastle_usd_t', 'coal_source',
          'gas_on_jkm_' + (eur ? 'eur' : 'usd') + '_mwh', 'gas_on_lng_import_' + (eur ? 'eur' : 'usd') + '_mwh', 'coal_' + (eur ? 'eur' : 'usd') + '_mwh'],
          rows: ms.map(o => [o.ym, R2(o.jk), o.lng, R2(o.coal), o.coalSrc, R2(o.gJ), R2(o.gL), R2(o.cN)])};
      }
    }
    $('#ap-gc-note').innerHTML = note + `Data: ${esc(G.meta.source || '')}.`;
  }
  // a line chart over categories (months of the year), one line per series
  function catLines(box, o) {
    const W = Math.max(300, box.clientWidth || 600), H = W < 520 ? 200 : 260, padL = 46, padR = 12, padT = 18, padB = 26, n = o.cats.length;
    const vals = o.series.flatMap(s_ => s_.vals).filter(v => v !== null && isFinite(v));
    if (!vals.length) { box.innerHTML = '<p class="map-msg" style="padding:24px 0">No data.</p>'; return; }
    let lo = Math.min(...vals), hi = Math.max(...vals); if (hi - lo < 1e-9) hi = lo + 1;
    const step = niceStep(hi - lo, 5); lo = Math.floor(lo / step) * step; hi = Math.ceil(hi / step) * step;
    const x = i => padL + (i + 0.5) / n * (W - padL - padR), y = v => padT + (hi - v) / (hi - lo) * (H - padT - padB);
    let s_ = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.aria || 'Chart')}">`;
    for (let t = lo; t <= hi + 1e-9; t += step) { const yy = y(t).toFixed(1); s_ += `<line x1="${padL}" x2="${W - padR}" y1="${yy}" y2="${yy}" stroke="var(--line)"/><text x="${padL - 8}" y="${+yy + 4}" text-anchor="end" font-size="11" fill="var(--muted)">${+t.toFixed(step < 1 ? 1 : 0)}</text>`; }
    if (o.unit) s_ += `<text x="${padL - 8}" y="${padT - 6}" text-anchor="end" font-size="11" fill="var(--muted)">${esc(o.unit)}</text>`;
    o.cats.forEach((c, i) => { s_ += `<text x="${x(i).toFixed(1)}" y="${H - 8}" text-anchor="middle" font-size="11" fill="var(--muted)">${esc(c)}</text>`; });
    for (const sr of o.series) {
      let d = '', pen = false;
      sr.vals.forEach((v, i) => { if (v === null || !isFinite(v)) { pen = false; return; } d += (pen ? 'L' : 'M') + x(i).toFixed(1) + ',' + y(v).toFixed(1); pen = true; });
      s_ += `<path d="${d}" fill="none" stroke="${sr.color}" stroke-width="${sr.width || 2}" stroke-linejoin="round" stroke-linecap="round"/>`;
      sr.vals.forEach((v, i) => { if (v !== null && isFinite(v) && (i === 0 || sr.vals[i - 1] === null) && (i === n - 1 || sr.vals[i + 1] === null)) s_ += `<circle cx="${x(i).toFixed(1)}" cy="${y(v).toFixed(1)}" r="2.5" fill="${sr.color}"/>`; });
    }
    s_ += `<line class="xh" x1="0" x2="0" y1="${padT}" y2="${H - padB}" stroke="var(--ink-2)" visibility="hidden" pointer-events="none"/><rect class="hit" x="${padL}" y="${padT}" width="${W - padL - padR}" height="${H - padT - padB}" fill="transparent"/></svg><div class="tip"></div>`;
    box.innerHTML = s_;
    const hit = box.querySelector('.hit'), xh = box.querySelector('.xh'), tip = box.querySelector('.tip');
    hit.addEventListener('pointermove', e => {
      const px = e.clientX - box.getBoundingClientRect().left, i = Math.max(0, Math.min(n - 1, Math.round((px - padL) / ((W - padL - padR) / n) - 0.5))), xx = x(i);
      xh.setAttribute('x1', xx); xh.setAttribute('x2', xx); xh.setAttribute('visibility', 'visible');
      tip.innerHTML = '<b>' + esc(o.cats[i]) + '</b>' + o.series.slice().reverse().map(sr => sr.vals[i] === null ? '' : `<br><span style="display:inline-block;width:8px;height:8px;border-radius:2px;margin-right:6px;background:${sr.color}"></span>${esc(sr.name)} <b>${o.fmt ? o.fmt(sr.vals[i]) : sr.vals[i]}</b>${sr.days && sr.days[i] < 28 ? ' <span style="color:var(--muted)">(' + sr.days[i] + ' days)</span>' : ''}`).join('');
      tip.style.display = 'block'; tip.style.left = Math.min(Math.max(xx, 100), W - 100) + 'px'; tip.style.top = (padT + 4) + 'px'; tip.style.transform = 'translate(-50%, 0)';
    });
    hit.addEventListener('pointerleave', () => { tip.style.display = 'none'; xh.setAttribute('visibility', 'hidden'); });
  }
  function stacked(box, rows, series, from, to, mode) {
    const W = Math.max(300, box.clientWidth || 700), H = W < 520 ? 220 : 280, padL = 46, padR = 12, padT = 18, padB = 26, n = Math.max(1, daysBetween(from, to));
    if (!rows.length) { box.innerHTML = '<p class="map-msg" style="padding:24px 0">No data for this period.</p>'; return; }
    const val = r => mode === 'share' ? r.v.map(v => v / r.t * 100) : r.v.map(v => v / 1000 / r.n);   // share %, or GWh per day
    const vals = rows.map(val), hi0 = mode === 'share' ? 100 : Math.max(...vals.map(v => v.reduce((a, b) => a + b, 0)));
    const step = niceStep(hi0 || 1, 5), hi = mode === 'share' ? 100 : Math.ceil(hi0 / step) * step;
    const x = k => padL + k / n * (W - padL - padR), y = v => padT + (hi - v) / hi * (H - padT - padB);
    const bw = Math.min(48, Math.max(1, (W - padL - padR) / Math.max(1, rows.length) * 0.92));
    let s = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Generation mix">`;
    for (let t = 0; t <= hi + 1e-9; t += (mode === 'share' ? 20 : step)) { const yy = y(t).toFixed(1); s += `<line x1="${padL}" x2="${W - padR}" y1="${yy}" y2="${yy}" stroke="var(--line)"/><text x="${padL - 8}" y="${+yy + 4}" text-anchor="end" font-size="11" fill="var(--muted)">${+t.toFixed(1)}</text>`; }
    s += `<text x="${padL - 8}" y="${padT - 6}" text-anchor="end" font-size="11" fill="var(--muted)">${mode === 'share' ? '%' : 'GWh/d'}</text>`;
    rows.forEach((r, i) => {
      let acc = 0; const cx = Math.min(Math.max(x(r.bk.x), padL + bw / 2), W - padR - bw / 2);
      vals[i].forEach((v, k) => { if (v <= 0) return; s += `<rect x="${(cx - bw / 2).toFixed(1)}" y="${y(acc + v).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(0, y(acc) - y(acc + v)).toFixed(1)}" fill="${series[k].color}"/>`; acc += v; });
    });
    { let lastX = -Infinity; for (const [d, lab] of phTicks(from, to)) { const tx = x(daysBetween(from, d)), need = lab.length * 6.6 + 10; if (tx - lastX < need || tx > W - padR - need / 2 + 6) continue; lastX = tx; s += `<text x="${tx.toFixed(1)}" y="${H - 8}" text-anchor="middle" font-size="11" fill="var(--muted)">${esc(lab)}</text>`; } }
    s += `<rect class="hit" x="${padL}" y="${padT}" width="${W - padL - padR}" height="${H - padT - padB}" fill="transparent"/></svg><div class="tip"></div>`;
    box.innerHTML = s;
    const hit = box.querySelector('.hit'), tip = box.querySelector('.tip');
    hit.addEventListener('pointermove', e => {
      const px = e.clientX - box.getBoundingClientRect().left; let bi = 0, bd = Infinity;
      rows.forEach((r, i) => { const dd = Math.abs(x(r.bk.x) - px); if (dd < bd) { bd = dd; bi = i; } });
      const r = rows[bi], v = vals[bi];
      tip.innerHTML = '<b>' + esc(r.bk.label) + '</b>' + series.map((sr, k) => v[k] > 0 ? `<br><span style="display:inline-block;width:8px;height:8px;border-radius:2px;margin-right:6px;background:${sr.color}"></span>${esc(sr.name)} <b>${mode === 'share' ? v[k].toFixed(1) + '%' : v[k].toFixed(1) + ' GWh/d'}</b>` : '').reverse().join('');
      tip.style.display = 'block'; tip.style.left = Math.min(Math.max(x(r.bk.x), 110), W - 110) + 'px'; tip.style.top = padT + 'px'; tip.style.transform = 'translate(-50%, 0)';
    });
    hit.addEventListener('pointerleave', () => { tip.style.display = 'none'; });
  }

  /* ---------- Fuel ---------- */
  function renderFuel(body) {
    if (side.fuel === 'idle') loadSide('fuel', 'data/apac_fuel.json', j => { side.FUEL = j; fetch('data/fuel_prices.json').then(r => r.json()).then(t => { side.TTF = t; render(); }).catch(() => {}); });
    if (side.fuel !== 'ok') { body.innerHTML = '<section class="panel"><h2>Fuel</h2><p class="mo-sum">' + (side.fuel === 'none' ? 'The JKM prices aren\'t available yet.' : 'Loading…') + '</p></section>'; return; }
    const F = side.FUEL, J = F.jkm.days, usdD = Object.keys(F.usd).sort();
    const usdAt = d => { let v = null; for (const x of usdD) { if (x > d) break; v = F.usd[x]; } return v || (usdD.length ? F.usd[usdD[0]] : null); };
    const MWH = F.jkm.mwh_per_mmbtu || 0.293071, eur = S.unit === 'eur';
    const jd = Object.keys(J).sort();
    const toE = (d, v) => { const r = usdAt(d); return r ? v / MWH / r : null; };   // €/MWh of gas
    const ttfAt = d => { const T = side.TTF; if (!T) return null; const i = daysBetween(T.start, d); return i >= 0 && i < T.ttf.length ? T.ttf[i] : null; };
    const A = side.TTF && side.TTF.meta && side.TTF.meta.assumptions ? side.TTF.meta.assumptions.gas_ccgt : {eff: 0.56};
    const inP = jd.filter(d => d >= S.from && d <= S.to);
    const lastD = jd[jd.length - 1];
    // which days come from where: the manual history (Investing.com) and ICE after it
    const srcNote = () => {
      const m = jd.filter(d => J[d][2] === 'm'), a = jd.filter(d => J[d][2] !== 'm');
      if (!m.length) return `The ICE series starts on ${jd.length ? esc(fmtShortDay(jd[0])) : '–'}.`;
      const lastM = m[m.length - 1], aAfter = a.filter(d => d > lastM);
      return `${esc(fmtShortDay(m[0]))} – ${esc(fmtShortDay(lastM))}: ${esc(F.jkm.manual_source || 'manual file')}. ` +
        (aAfter.length ? `From ${esc(fmtShortDay(aAfter[0]))}: ICE, the first contract on its public chart, which is one month further out while the nearest month is in its pricing period, so the line can step at the switch.` :
          'Later days will come from ICE, the first contract on its public chart (one month further out while the nearest month is in its pricing period).');
    };
    const fmtJ = (d, v) => eur ? (toE(d, v) === null ? '–' : '€' + toE(d, v).toFixed(2) + '/MWh') : '$' + v.toFixed(3) + '/MMBtu';
    body.innerHTML = `
      <section class="panel"><div class="lb-head"><div><h2 style="margin-bottom:4px">JKM LNG</h2><p class="ph-sub">The Asian LNG benchmark (Japan/Korea Marker): daily futures settlements of the nearest contract (sources in the note below)${eur ? ', in €/MWh of gas next to Europe\'s TTF' : ', in US dollars per MMBtu'}.</p></div>
        <button class="btn dl" type="button" data-dl="ap_jkm">Download CSV</button></div>
        <p class="mo-sum" id="ap-jkm-sum"></p><div class="chart-wrap" id="ap-jkm-chart"></div><div class="ph-legend" id="ap-jkm-key" style="margin:8px 0 6px"></div>
        <div class="tbl-scroll" id="ap-gtp"></div>
        <p class="map-note" style="max-width:none;margin-left:0">Contract month shown where known; euro at the ECB rate (1 MMBtu = 0.293 MWh). TTF: the European Fuel &amp; CO2 data. ` +
        `Gas plant fuel cost = gas price ÷ ${A.eff} efficiency (a modern combined-cycle plant), before carbon and running costs. ${srcNote()}</p></section>`;
    if (!inP.length) { $('#ap-jkm-sum').textContent = 'No JKM prices in this period. The series runs from ' + (jd.length ? fmtShortDay(jd[0]) + ' to ' + fmtShortDay(lastD) : '–') + '.'; }
    else {
      const lv = J[lastD], avg = avgOf(inP.map(d => eur ? toE(d, J[d][0]) : J[d][0]));
      $('#ap-jkm-sum').innerHTML = `Latest: <b>${fmtJ(lastD, lv[0])}</b> on ${esc(fmtShortDay(lastD))}${lv[1] ? ' (' + esc(lv[1]) + ' contract)' : ''}. Period average ${avg === null ? '–' : eur ? '€' + avg.toFixed(2) + '/MWh' : '$' + avg.toFixed(3) + '/MMBtu'} over ${inP.length} trading days.`;
    }
    // only buckets with a JKM settlement, so weekends and holidays don't break the line
    const buckets = periodBuckets(S.from, S.to).buckets.filter(bk => bk.days.some(d => J[d]));
    const jv = buckets.map(bk => avgOf(bk.days.filter(d => J[d]).map(d => eur ? toE(d, J[d][0]) : J[d][0])));
    const series = [{name: 'JKM', color: 'var(--s2)', vals: jv}];
    if (eur && side.TTF) series.push({name: 'TTF', color: 'var(--s1)', vals: buckets.map(bk => avgOf(bk.days.filter(d => J[d]).map(ttfAt)))});
    $('#ap-jkm-key').innerHTML = series.map(sr => `<span class="lg" style="padding:4px 10px"><i style="background:${sr.color};height:10px;width:10px"></i>${sr.name === 'JKM' ? 'JKM (Asia LNG)' : 'TTF (Europe)'}</span>`).join('');
    drawLines($('#ap-jkm-chart'), {from: S.from, to: S.to, xs: buckets.map(b => b.x), labels: buckets.map(b => b.label), aria: 'JKM LNG price', unit: eur ? '€/MWh' : '$', zeroBase: false,
      series, fmt: v => (eur ? '€' + v.toFixed(2) : '$' + v.toFixed(3))});
    // gas-to-power: a gas plant's fuel cost on JKM against Japan's and Singapore's power prices, over the same days
    const rows = [['Japan system price', 'JP-SYS'], ['Tokyo', 'JP-TKY'], ['Kansai', 'JP-KNS'], ['Singapore USEP', 'SG']].map(([lab, z]) => {
      const both = inP.map(d => { const p = avgZ(z, d, d, 'eur'), g = toE(d, J[d][0]); return p && g !== null ? [p.avg, g / A.eff] : null; }).filter(Boolean);
      return both.length ? [lab, avgOf(both.map(b => b[0])), avgOf(both.map(b => b[1])), both.length] : null;
    }).filter(Boolean);
    if (rows.length) {
      $('#ap-gtp').innerHTML = '<table><thead><tr><th>€/MWh, average of the days with a JKM price</th><th class="num">Power price</th><th class="num">Gas plant fuel cost</th><th class="num">Spread</th><th class="num">Days</th></tr></thead><tbody>' +
        rows.map(([lab, p, c, n]) => `<tr><td>${esc(lab)}</td><td class="num">€${p.toFixed(2)}</td><td class="num">€${c.toFixed(2)}</td><td class="num">${(p - c < 0 ? '−€' : '€') + Math.abs(p - c).toFixed(2)}</td><td class="num">${n}</td></tr>`).join('') + '</tbody></table>';
    }
    DL.ap_jkm = {name: 'apac-jkm-' + S.from + '-' + S.to, header: ['date', 'jkm_usd_mmbtu', 'contract', 'jkm_eur_mwh', 'ttf_eur_mwh', 'source'],
      rows: inP.map(x => [x, J[x][0], J[x][1], R2(toE(x, J[x][0])), ttfAt(x), J[x][2] === 'm' ? 'Investing.com (manual)' : 'ICE'])};
  }

  /* ---------- entry ---------- */
  function start(el) {
    AP.el = el;
    if (AP.state === 'ok') { render(); return; }
    if (AP.state === 'loading') return;
    AP.state = 'loading';
    el.innerHTML = '<section class="panel"><p class="map-msg">Loading Asia-Pacific prices…</p></section>';
    Promise.all([fetch('data/apac_prices.json', {cache: 'no-cache'}).then(r => r.json()), fetch('data/apac-map.json').then(r => r.json()).catch(() => null)])
      .then(([ds, map]) => { AP.D = prepare(ds); AP.MAP = map; AP.state = 'ok'; shell(); render(); })
      .catch(e => { AP.state = 'idle'; el.innerHTML = '<section class="panel"><p class="map-msg">The Asia-Pacific prices couldn\'t be loaded (' + esc(e.message || e) + ').</p></section>'; });
  }
  window.APAC = {start, render: () => { if (AP.state === 'ok') render(); }, data: () => AP.D, state: S, helpers: {val, fmtV, shortOf, nameOf, unitLabel, iRange, bucketed, color}};
})();
