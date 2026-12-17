/* Market data · Asia-Pacific: prices, spreads, negative prices and spikes, records (and generation, fuel when their
   data files exist). Loaded by index.html the first time someone switches Market data to Asia-Pacific; it uses the
   page's shared helpers ($, esc, drawLines, periodBuckets, DL/downloadCSV, date helpers) and its own state, so the
   European Market data is untouched. Data: data/apac_prices.json (scripts/fetch_apac.py), data/apac-map.json. */
(function () {
  'use strict';
  const AP = {state: 'idle', D: null, MAP: null, el: null};
  const PRE = [['30d', 'Last 30 days'], ['90d', 'Last 90 days'], ['mtd', 'This month'], ['lm', 'Last month'], ['ytd', 'Year to date'], ['ly', 'Last year'], ['12m', 'Last 12 months'], ['all', 'All']];
  const TABS = [['prices', 'Prices'], ['spreads', 'Spreads'], ['neg', 'Negative prices & spikes'], ['records', 'Records'], ['gen', 'Generation'], ['fuel', 'Fuel & CO2']];
  const SYM = {JPY: '¥', AUD: 'A$', NZD: 'NZ$', SGD: 'S$', INR: '₹', CNY: 'CN¥', KRW: '₩', MYR: 'RM', PHP: '₱'};
  const GROUPS = [['Japan', ['JP-SYS', 'JP-HKD', 'JP-THK', 'JP-TKY', 'JP-CHB', 'JP-HKR', 'JP-KNS', 'JP-CGK', 'JP-SKK', 'JP-KYS']],
                  ['Australia', ['AU-QLD', 'AU-NSW', 'AU-VIC', 'AU-SA', 'AU-TAS', 'AU-WA']],
                  ['New Zealand', ['NZ-NI', 'NZ-SI', 'NZ-AVG']], ['Singapore', ['SG']], ['India', ['IN']], ['China', ['CN-GD']], ['South Korea', ['KR', 'KR-JJ']], ['Malaysia', ['MY']], ['Philippines', ['PH-LUZ', 'PH-VIS', 'PH-MIN', 'PH-SYS']]];
  const NEM = ['AU-QLD', 'AU-NSW', 'AU-VIC', 'AU-SA', 'AU-TAS'];
  const PAIRS = [   // [a, b, market, note]
    ['JP-HKD', 'JP-THK', 'JP', 'Hokkaido–Honshu link'], ['JP-THK', 'JP-TKY', 'JP', ''], ['JP-TKY', 'JP-CHB', 'JP', '50/60 Hz converters'],
    ['JP-CHB', 'JP-HKR', 'JP', ''], ['JP-CHB', 'JP-KNS', 'JP', ''], ['JP-HKR', 'JP-KNS', 'JP', ''], ['JP-KNS', 'JP-CGK', 'JP', ''],
    ['JP-KNS', 'JP-SKK', 'JP', ''], ['JP-CGK', 'JP-SKK', 'JP', ''], ['JP-CGK', 'JP-KYS', 'JP', ''], ['JP-TKY', 'JP-KNS', 'JP', 'east vs west, not neighbours'],
    ['AU-QLD', 'AU-NSW', 'AU', 'QNI and Terranora'], ['AU-NSW', 'AU-VIC', 'AU', 'VNI'], ['AU-VIC', 'AU-SA', 'AU', 'Heywood and Murraylink'],
    ['AU-VIC', 'AU-TAS', 'AU', 'Basslink'], ['AU-NSW', 'AU-SA', 'AU', 'Project EnergyConnect'], ['NZ-NI', 'NZ-SI', 'NZ', 'HVDC link'], ['KR', 'KR-JJ', 'KR', 'Jeju HVDC links'], ['PH-LUZ', 'PH-VIS', 'PH', 'Leyte–Luzon HVDC'], ['PH-VIS', 'PH-MIN', 'PH', 'Mindanao–Visayas link']];
  // a day counts as split when the daily averages differ by at least this much (local units): Japan's areas clear at
  // exactly the same price whenever they're coupled, so any gap means a split in at least one half-hour; NEM regions
  // and New Zealand's nodes always differ a little (losses), so they need a real gap
  const SPLIT = {JP: 0.005, AU: 10, NZ: 10, KR: 100, PH: 100};   // Korea: Jeju's SMP equals the mainland's whenever the HVDC links aren't binding
  const SPIKE = {JPY: 50, AUD: 1000, NZD: 1000, SGD: 1000, INR: 10000, CNY: 1000, KRW: 300000, MYR: 1000, PHP: 20000};   // India: a block at the ₹10,000/MWh ceiling   // local units (JPY per kWh, others per MWh)
  const RAMP9 = ['#1a9850', '#66bd63', '#a6d96a', '#d9ef8b', '#ffffbf', '#fee08b', '#fdae61', '#f46d43', '#d73027'];
  // the period-average map: six maps in a grid (data/apac-map.json, scripts/build_apac_map.py), each at its own scale, one
  // colour scale; rows line up on desktop, one map per row on phones. Singapore is a zoomed inset on Malaysia's map.
  const MAPS = [
    {key: 'IN', title: 'India', note: 'IEX day-ahead, one all-India price'},
    {key: 'CN', title: 'China (south)', note: 'Only Guangdong is priced'},
    {key: 'JPKR', title: 'Japan + South Korea', note: 'JEPX nine areas · KPX SMP, mainland and Jeju', chips: [['Japan system', 'JP-SYS']]},
    {key: 'MY', title: 'Malaysia + Singapore', note: 'Peninsular SMP · Singapore USEP (inset)', inset: 'SG'},
    {key: 'PH', title: 'Philippines', note: 'WESM, three regions', chips: [['System', 'PH-SYS']]},
    {key: 'AUNZ', title: 'Australia + New Zealand', note: 'NEM regions and WA · NZ North and South Island', chips: [['NEM average', 'NEM'], ['NZ average', 'NZ']]}];
  // one figure per country for the APAC and regional averages: its system price where it has one, else the mean of its zones
  const COUNTRY_FIG = [['Japan', ['JP-SYS']], ['South Korea', ['KR']], ['China', ['CN-GD']], ['India', ['IN']], ['Singapore', ['SG']], ['Malaysia', ['MY']],
    ['Philippines', ['PH-SYS']], ['Australia', ['AU-QLD', 'AU-NSW', 'AU-VIC', 'AU-SA', 'AU-TAS', 'AU-WA']], ['New Zealand', ['NZ-NI', 'NZ-SI']]];
  const REGIONS = [['South Asia', ['India']], ['East Asia', ['China', 'Japan', 'South Korea']], ['Southeast Asia', ['Malaysia', 'Singapore', 'Philippines']],
    ['Oceania', ['Australia', 'New Zealand']]];

  const S = Object.assign({tab: 'prices', unit: 'eur', preset: '90d', from: null, to: null, sel: null, pair: null, negSel: null,
    rcZone: 'ALL', rcMetric: 'avg', rcYear: 'all', rcMonth: 'all', rcMore: false, gArea: 'NEM', genUnit: 'share', fcCountry: 'JP'}, lsGet('ap', {}));
  const save = () => lsSet('ap', {tab: S.tab, unit: S.unit, preset: S.preset, from: S.from, to: S.to, sel: S.sel, pair: S.pair, negSel: S.negSel,
    rcZone: S.rcZone, rcMetric: S.rcMetric, rcYear: S.rcYear, rcMonth: S.rcMonth, gArea: S.gArea, genUnit: S.genUnit, fcCountry: S.fcCountry});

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
    for (const c of ['JPY', 'AUD', 'NZD', 'SGD', 'INR', 'CNY', 'KRW', 'MYR', 'PHP']) {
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
  const ctryOf = z => ({JP: 'Japan', AU: 'Australia', NZ: 'New Zealand', SG: 'Singapore', IN: 'India', CN: 'China', KR: 'South Korea', MY: 'Malaysia', PH: 'Philippines'})[D().meta[z].country];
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
    const t = e.target.closest('[data-ap-tab],[data-ap-unit],[data-ap-preset],[data-ap-zone],[data-ap-remove],[data-ap-pair],[data-ap-neg],[data-ap-more],[data-ap-gen-unit],[data-ap-fc-country]');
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
    else if (ds.apFcCountry) { S.fcCountry = ds.apFcCountry; }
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
    $('#ap-sub').textContent = 'Daily spot prices from JEPX, AEMO, the Electricity Authority (New Zealand), EMC (Singapore), IEX (India, from April 2022) and the Guangdong Power Exchange (China, day-ahead daily averages from 2024 via MEVR), KPX (South Korea, hourly SMP from 2022), Single Buyer (Peninsular Malaysia, half-hourly SMP from 2019) and IEMOP (Philippines, 5-minute load-weighted prices, from February 2026), ' + fmtShortDay(d.first) + ' to ' + fmtShortDay(d.last) +
      '. Each market\'s own local day; euro at the ECB rate of each day. The period applies to every tab.';
    document.querySelectorAll('[data-ap-unit]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.apUnit === S.unit)));
    $('#ap-presets').innerHTML = PRE.map(([k, l]) => `<button type="button" data-ap-preset="${k}" aria-pressed="${S.preset === k}">${l}</button>`).join('');
    const fi = $('#ap-from'), ti = $('#ap-to');
    fi.min = ti.min = d.first; fi.max = ti.max = d.last; fi.value = S.from; ti.value = S.to;
    const days = daysBetween(S.from, S.to) + 1;
    $('#ap-period').innerHTML = 'Period: <b>' + esc(fmtShortDay(S.from)) + ' – ' + esc(fmtShortDay(S.to)) + '</b> · ' + days + ' day' + (days === 1 ? '' : 's') + (AP.partial ? ' · <span class="muted">loading the years before ' + esc(D().first.slice(0, 4)) + '…</span>' : '');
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
    $('#ap-map').innerHTML = mapGrid(Object.fromEntries(Object.entries(pe).map(([z, a]) => [z, a.avg])), z => { const a = avgZ(z, S.from, S.to, 'loc'); return a ? fmtV(z, a.avg, 'loc') + ' average' : ''; });
    fitMap();
    // table
    const rows = d.zones.map(z => ({z, a: avgZ(z, S.from, S.to)})).filter(o => o.a);
    if (unit === 'eur') rows.sort((p, q) => p.a.avg - q.a.avg); else rows.sort((p, q) => d.zones.indexOf(p.z) - d.zones.indexOf(q.z));
    $('#ap-pt-sub').textContent = fmtShortDay(S.from) + ' – ' + fmtShortDay(S.to) + '. Mean of the daily prices' + (unit === 'eur' ? ', cheapest first' : ', by market, each in its own unit') + '; lowest and highest day in the period. Click a row to add or remove it from the chart.' + flagNote(S.from, S.to);
    $('#ap-table').innerHTML = `<thead><tr><th>#</th><th>Zone</th><th>Market</th><th class="num">Average ${unit === 'eur' ? '€/MWh' : ''}</th><th class="num">Lowest day</th><th class="num">Highest day</th><th class="num">Days</th></tr></thead><tbody>` +
      rows.map((o, k) => `<tr data-ap-zone="${o.z}"${used.has(o.z) ? ' class="mine"' : ''}><td>${k + 1}</td><td>${used.has(o.z) ? `<span style="display:inline-block;width:8px;height:8px;border-radius:2px;margin-right:6px;background:${color(used.get(o.z))}"></span>` : ''}${esc(nameOf(o.z))}</td><td>${esc(ctryOf(o.z))}</td>` +
        `<td class="num">${fmtV(o.z, o.a.avg)}</td><td class="num" title="${esc(fmtShortDay(o.a.dmin))}">${fmtV(o.z, o.a.min)}</td><td class="num" title="${esc(fmtShortDay(o.a.dmax))}">${fmtV(o.z, o.a.max)}</td><td class="num">${o.a.n}</td></tr>`).join('') + '</tbody>';
    DL.ap_period = {name: 'apac-period-average-' + unit + '-' + S.from + '-' + S.to, header: ['zone', 'name', 'market', 'unit', 'average', 'lowest_day', 'lowest_date', 'highest_day', 'highest_date', 'days'],
      rows: rows.map(o => [o.z, nameOf(o.z), ctryOf(o.z), unitLabel(o.z), R2(o.a.avg), R2(o.a.min), o.a.dmin, R2(o.a.max), o.a.dmax, o.a.n])};
  }
  // days still carrying a stand-in figure: Malaysia's forecast SMP until the actual is out, the Philippines' original LWAP until the final
  function flagNote(from, to) {
    const d = D(); let my = 0, ph = 0, myLast = '', phLast = '';
    for (const [day, st] of Object.entries(d.status)) {
      if (day < from || day > to) continue;
      if (st.SBMY === 'forecast') { my++; if (day > myLast) myLast = day; }
      if (st.WESM === 'interim') { ph++; if (day > phLast) phLast = day; }
    }
    const bits = [];
    if (my) bits.push(`Malaysia: ${my} day${my > 1 ? 's' : ''} up to ${fmtShortDay(myLast)} use Single Buyer's forecast SMP until the actual is published (about a month at a time)`);
    if (ph) bits.push(`Philippines: ${ph} day${ph > 1 ? 's' : ''} up to ${fmtShortDay(phLast)} use IEMOP's original (interim) prices until the final ones, about three weeks later`);
    return bits.length ? ' ' + bits.join('. ') + '.' : '';
  }
  // label sizes in screen pixels, whatever each map's drawn size
  function fitMap() {
    document.querySelectorAll('#ap-map svg.apm').forEach(svg => {
      const r = svg.getBoundingClientRect(), vb = svg.viewBox.baseVal; if (!r.width || !r.height) return;
      const u = Math.max(vb.width / r.width, vb.height / r.height);
      svg.querySelectorAll('g.ap-lab').forEach(g => { g.setAttribute('font-size', ((innerWidth < 760 ? 10.5 : 11.5) * u).toFixed(2)); });
      svg.querySelectorAll('.ap-lead').forEach(l => l.setAttribute('stroke-width', u.toFixed(2)));
      svg.querySelectorAll('.ap-dot').forEach(c => c.setAttribute('r', (2.2 * u).toFixed(2)));
    });
  }
  function nemAvg(pe) { const v = NEM.filter(z => pe[z] !== undefined).map(z => pe[z]); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; }
  const mean = v => v.length ? v.reduce((a, b) => a + b, 0) / v.length : null;
  // {country: €} from {zone: €}: a country counts only when all its zones have a price
  function countryFigs(values) {
    const out = {};
    for (const [c, zs] of COUNTRY_FIG) if (zs.every(z => values[z] !== undefined)) out[c] = mean(zs.map(z => values[z]));
    return out;
  }
  const eur0 = v => (v < 0 ? '−' : '') + '€' + Math.abs(v).toFixed(0);
  function avgBoxes(values) {
    const cf = countryFigs(values), n = Object.keys(cf).length; if (!n) return '';
    let s = `<div class="ap-avg"><div class="ap-all"><b>APAC AVERAGE</b><strong>${eur0(mean(Object.values(cf)))}</strong><span>simple mean of ${n} countries</span></div>`;
    for (const [r, cs] of REGIONS) {
      const have = cs.filter(c => cf[c] !== undefined); if (!have.length) continue;
      s += `<div><b>${r.toUpperCase()}</b><strong>${eur0(mean(have.map(c => cf[c])))}</strong><span>${esc(have.join(', '))}</span></div>`;
    }
    return s + '</div>';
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
  // one map: grey context, coloured zones, then labels (name over price); crowded zones get their label away from the zone with a leader line
  function oneMap(key, values, tip, sc, cls) {
    const p = AP.MAP.panels[key], vb = p.viewBox;
    let s = `<svg class="apm${cls ? ' ' + cls : ''}" viewBox="0 0 ${vb[2]} ${vb[3]}" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Average prices by zone">`;
    for (const c of p.context) s += `<path d="${c.d}" fill="var(--surface-2)" stroke="var(--line-strong)" stroke-width=".6" vector-effect="non-scaling-stroke"/>`;
    for (const [z, g] of Object.entries(p.zones)) {
      const v = values[z], fill = v === undefined ? 'var(--surface-2)' : sc.ramp[sc.bucket(v)];
      s += `<path d="${g.d}" fill="${fill}" stroke="#fff" stroke-width="1" vector-effect="non-scaling-stroke"><title>${esc(nameOf(z) + ': ' + (v === undefined ? 'no price' : '€' + v.toFixed(2) + '/MWh · ' + tip(z)))}</title></path>`;
    }
    for (const [z, g] of Object.entries(p.zones)) {
      const v = values[z]; if (v === undefined) continue;
      let fill = sc.ramp[sc.bucket(v)], X = g.x, Y = g.y;
      if (g.lx !== undefined) { X = g.lx; Y = g.ly; s += `<line class="ap-lead" x1="${X}" y1="${Y}" x2="${g.x}" y2="${g.y}" stroke="#3b4653" stroke-opacity=".6"/><circle class="ap-dot" cx="${g.x}" cy="${g.y}" r="2.2" fill="#3b4653"/>`; fill = '#ffffff'; }
      s += `<g class="ap-lab" font-size="12" fill="${ink(fill)}" stroke="${fill}" stroke-width=".27em" stroke-linejoin="round" paint-order="stroke" text-anchor="middle" pointer-events="none">` +
        `<text x="${X}" y="${Y}" dy="-.21em" font-size=".9em" opacity=".9">${esc(MAPNAME[z] || shortOf(z))}</text><text x="${X}" y="${Y}" dy=".86em" font-weight="700">${eur0(v)}</text></g>`;
    }
    return s + '</svg>';
  }
  const MAPNAME = {KR: 'South Korea', 'KR-JJ': 'Jeju', MY: 'Peninsular Malaysia', 'NZ-NI': 'NZ North', 'NZ-SI': 'NZ South', 'CN-GD': 'Guangdong'};
  function mapGrid(values, tip) {
    const M = AP.MAP; if (!M || !M.panels.JPKR || !Object.keys(values).length) return '<p class="map-msg">No prices for this period.</p>';
    const onMap = new Set(Object.values(M.panels).flatMap(p => Object.keys(p.zones))), sc = scale(Object.entries(values).filter(([z]) => onMap.has(z)).map(([, v]) => v));
    const extra = {NEM: nemAvg(values), NZ: values['NZ-NI'] !== undefined && values['NZ-SI'] !== undefined ? (values['NZ-NI'] + values['NZ-SI']) / 2 : null};
    let s = avgBoxes(values) + '<div class="apg">';
    for (const m of MAPS) {
      const ch = (m.chips || []).map(([t, z]) => [t, extra[z] !== undefined ? extra[z] : values[z]]).filter(([, v]) => v !== null && v !== undefined);
      s += `<div class="apc"><h4>${esc(m.title)}</h4><p>${esc(m.note)}</p><div class="apm-box">${oneMap(m.key, values, tip, sc)}` +
        (m.inset ? `<div class="apm-inset">${oneMap(m.inset, values, tip, sc)}</div>` : '') + '</div>' +
        (ch.length ? '<div class="apc-chips">' + ch.map(([t, v]) => `<span><b>${esc(t)}</b> ${eur0(v)}</span>`).join('') + '</div>' : '') + '</div>';
    }
    s += '</div><div class="legend-scale">';
    for (let k = 0; k < sc.nb; k++) { const lo = sc.b0 + k * sc.step; s += `<div class="sw"><i style="background:${sc.ramp[k]}"></i><span>${k === 0 ? '€' : ''}${k < sc.nb - 1 ? lo : lo + '–' + (lo + sc.step)}</span></div>`; }
    return s + '</div><p class="map-note" style="max-width:none;margin-left:0">Each map is drawn at its own scale; one colour scale for all. APAC and regional averages: a simple mean of one figure per country, its system price where it has one (Japan, the Philippines), South Korea’s mainland SMP, Guangdong for China, and for Australia and New Zealand the mean of their zones. Grey: no price.</p>';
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
      <section class="panel"><div class="lb-head"><div><h2 style="margin-bottom:4px">Negative prices</h2><p class="ph-sub">Share of each day's intervals with a price below zero (5 minutes in the NEM and the Philippines, 15 in India, hourly in Guangdong and Korea, 30 minutes elsewhere). Pick up to six zones for the chart.</p></div>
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
        <p class="map-note" style="max-width:none;margin-left:0">${metric === 'avg' ? 'Daily averages' : 'Single intervals: 5 minutes in the NEM and the Philippines, 15 in India, hourly in Guangdong and Korea, 30 minutes elsewhere'}${all ? ', in euro at each day\'s ECB rate so markets compare' : ''}.${S.rcZone === 'NZ-AVG' && metric === 'int' ? ' The New Zealand average has daily values only.' : ''} Recent: a day in the last 30 days.</p></section>`;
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
    'Net import/export': 'import', 'Import': 'import', 'Export': 'export', 'Other': 'unspec', 'PPA (outside the market)': 'unspec',
    'Thermal (coal and gas)': 'coal', 'Small hydro': 'ror', 'Bagasse': 'biogas', 'Other RE': 'otherres'};
  const fuelCol = f => getComputedStyle(document.documentElement).getPropertyValue('--t-' + (FUEL_TOK[f] || 'unspec')).trim() || '#9aa6b2';
  const RENEW = new Set(['Hydro', 'Small hydro', 'Bagasse', 'Other RE', 'Wind', 'Solar (utility)', 'Solar', 'Rooftop solar', 'Bioenergy', 'Biomass', 'Wood', 'Geothermal']);
  const JP_REGS = ['JP-HKD', 'JP-THK', 'JP-TKY', 'JP-CHB', 'JP-HKR', 'JP-KNS', 'JP-CGK', 'JP-SKK', 'JP-KYS'];
  const GEN_AREAS = [['JP', 'Japan (all areas)'], ['JP-HKD', 'Hokkaido'], ['JP-THK', 'Tohoku'], ['JP-TKY', 'Tokyo'], ['JP-CHB', 'Chubu'],
    ['JP-HKR', 'Hokuriku'], ['JP-KNS', 'Kansai'], ['JP-CGK', 'Chugoku'], ['JP-SKK', 'Shikoku'], ['JP-KYS', 'Kyushu'], ['NEM', 'NEM (all five regions)'], ['NEM-QLD', 'Queensland'], ['NEM-NSW', 'New South Wales'], ['NEM-VIC', 'Victoria'],
    ['NEM-SA', 'South Australia'], ['NEM-TAS', 'Tasmania'], ['WA', 'Western Australia'], ['NZ', 'New Zealand'], ['SG', 'Singapore'], ['KR', 'South Korea (monthly)'], ['IN', 'India (monthly)'], ['CN', 'China (monthly)']];
  // areas with no daily data: their whole mix comes by month from data/apac_gen_monthly.json (fuels, mix)
  const GEN_MONTHLY = new Set(['KR', 'IN', 'CN']);
  const monthlyMix = k => side.GENM && side.GENM.areas && side.GENM.areas[k] && side.GENM.areas[k].mix ? side.GENM.areas[k] : null;
  const side = {gen: 'idle', GEN: null, fuel: 'idle', FUEL: null, TTF: null, genm: 'idle', GENM: null, carbon: 'idle', CARBON: null, lng: 'idle', LNG: null};
  // generation by area: data/split/apac-gen-index.json (each area without its days) and one file per area, loaded
  // when the area is shown; without the split files, the whole data/apac_gen.json
  const genParts = {};
  function loadGen() {
    if (side.gen !== 'idle') return;
    side.gen = 'loading';
    const getJ = u => fetch(u, {cache: 'no-cache'}).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
    getJ('data/split/apac-gen-index.json').then(j => { side.GEN = j; side.genSplit = true; side.gen = 'ok'; render(); })
      .catch(() => getJ('data/apac_gen.json').then(j => { side.GEN = j; side.gen = 'ok'; render(); }).catch(() => { side.gen = 'none'; render(); }));
  }
  const genKeys = k => k === 'JP' ? [...new Set(JP_REGS.concat(['JP-HKD']))] : k === 'NEM' ? ['NEM-QLD', 'NEM-NSW', 'NEM-VIC', 'NEM-SA', 'NEM-TAS'] : [k];
  function genReady(k) {   // true once the days of the areas behind k are in; else starts loading them
    if (!side.genSplit) return true;
    const A = side.GEN.areas, need = genKeys(k).filter(x => A[x] && !A[x].days);
    if (!need.length) return true;
    const todo = need.filter(x => !genParts[x]);
    todo.forEach(x => { genParts[x] = fetch('data/split/apac-gen-' + x + '.json', {cache: 'no-cache'}).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(j => { A[x].days = j.days || {}; }).catch(() => { A[x].days = {}; }); });
    if (todo.length) Promise.all(need.map(x => genParts[x])).then(() => render());
    return false;
  }
  const genN = a => a ? (a.days ? Object.keys(a.days).length : a.n || 0) : 0;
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
    if (side.gen === 'idle') loadGen();
    if (side.gen !== 'ok') { body.innerHTML = '<section class="panel"><h2>Generation</h2><p class="mo-sum">' + (side.gen === 'none' ? 'The generation data isn\'t available yet.' : 'Loading…') + '</p></section>'; return; }
    if (side.genm === 'idle') loadSide('genm', 'data/apac_gen_monthly.json', j => { side.GENM = j; });
    const avail = GEN_AREAS.filter(([k]) => GEN_MONTHLY.has(k) ? monthlyMix(k) : k === 'NEM' ? side.GEN.areas['NEM-NSW'] : k === 'JP' ? side.GEN.areas['JP-TKY'] : genN(side.GEN.areas[k]));
    if (!avail.some(([k]) => k === S.gArea)) S.gArea = avail.length ? avail[0][0] : 'NEM';
    const sel = `<label class="mo-pick">Area <select id="ap-gen-area">${avail.map(([k, l]) => `<option value="${k}"${k === S.gArea ? ' selected' : ''}>${esc(l)}</option>`).join('')}</select></label>`;
    const seg = `<div class="seg seg-sm" role="group" aria-label="Show"><button type="button" data-ap-gen-unit="share" aria-pressed="${S.genUnit === 'share'}">Share</button><button type="button" data-ap-gen-unit="gwh" aria-pressed="${S.genUnit === 'gwh'}">GWh</button></div>`;
    if (GEN_MONTHLY.has(S.gArea)) { renderGenMonthly(body, monthlyMix(S.gArea), sel, seg); return; }
    if (!genReady(S.gArea)) { body.innerHTML = `<section class="panel"><h2>Generation</h2>${sel}<p class="mo-sum">Loading…</p></section>`; return; }
    const G = genArea(S.gArea);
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
    renderGasCoal($('#ap-gc-wrap'), G, ok);
  }

  // an area with monthly data only (South Korea, India, China): the mix month by month over the months the period touches; if it
  // touches none yet (the data comes about six weeks after the month), the last twelve months
  function renderGenMonthly(body, M, sel, seg) {
    const mixK = Object.keys(M.mix).sort(), firstK = mixK[0], lastK = mixK[mixK.length - 1];
    let ks = mixK.filter(k => k + '-01' <= S.to && k + '-' + String(daysInYM(k)).padStart(2, '0') >= S.from), fallback = false;
    if (!ks.length) { ks = mixK.slice(-12); fallback = true; }
    const F = M.fuels, tot = F.map((f, j) => ks.reduce((a, k) => a + (M.mix[k][j] || 0), 0)), sum = tot.reduce((a, b) => a + b, 0);
    const order = F.map((f, j) => j).filter(j => tot[j] > 0.0005 * sum), top = order.slice().sort((a, b) => tot[b] - tot[a])[0];
    const ren = order.filter(j => RENEW.has(F[j])).reduce((a, j) => a + tot[j], 0), nDays = ks.reduce((a, k) => a + daysInYM(k), 0);
    // KPX publishes the PPA figures (plants outside the market) about two months after the market's: months after the
    // first PPA month with none yet are flagged, so a lower total isn't read as a fall
    function ppaNote() {
      const j = F.indexOf('PPA (outside the market)'); if (j < 0) return '';
      const firstP = mixK.find(k => M.mix[k][j] > 0); if (!firstP) return '';
      const miss = ks.filter(k => k > firstP && !(M.mix[k][j] > 0)); if (!miss.length) return '';
      return ` <span class="ph-sub" style="display:inline">PPA plants (about 4–5% of supply) aren't published yet for ${esc(miss.map(ymLabel).join(', '))}, so ${miss.length === 1 ? 'that month reads' : 'those months read'} a little low and the market's shares a little high.</span>`;
    }
    body.innerHTML = `
      <section class="panel"><div class="lb-head"><div><h2 style="margin-bottom:4px">Generation mix · ${esc(M.name)}</h2><p class="ph-sub">What each fuel produced, by month (${esc(M.name)} publishes monthly figures only).</p></div>
        <div class="gm-ctrl">${sel}${seg}<button class="btn dl" type="button" data-dl="ap_gen">Download CSV</button></div></div>
        <p class="mo-sum" id="ap-gen-sum"></p><div class="chart-wrap" id="ap-gen-chart"></div><div class="ph-legend" id="ap-gen-key" style="margin-top:8px"></div>
        <div class="tbl-scroll" id="ap-gen-table"></div>
        <p class="map-note" style="max-width:none;margin-left:0">${esc(M.note || '')} Data from ${esc(ymLabel(firstK))} to ${esc(ymLabel(lastK))}. Source${M.url2 ? 's' : ''}: <a href="${esc(M.url)}" target="_blank" rel="noopener">${esc(M.source || '')}</a>${M.url2 ? `; <a href="${esc(M.url2)}" target="_blank" rel="noopener">${esc(M.source2 || '')}</a>` : ''}.</p></section><div id="ap-gc-wrap"></div>`;
    $('#ap-gen-sum').innerHTML = (fallback ? `<span class="ph-sub" style="display:inline">The monthly data runs to ${esc(ymLabel(lastK))}, before the period above, so this shows the last twelve months.</span> ` : '') +
      `${ks.length} month${ks.length === 1 ? '' : 's'} (${esc(ymLabel(ks[0]))}${ks.length > 1 ? ' to ' + esc(ymLabel(ks[ks.length - 1])) : ''}), <b>${(sum / 1000).toLocaleString('en', {maximumFractionDigits: 0})} GWh</b> in total. Largest source: <b>${esc(F[top])}</b> (${(tot[top] / sum * 100).toFixed(1)}%). Renewables (hydro, wind, solar, bioenergy): <b>${(ren / sum * 100).toFixed(1)}%</b>.` +
      ppaNote() +
      (!fallback && (S.from < firstK + '-01' || S.to.slice(0, 7) > lastK) ? ` <span class="ph-sub" style="display:inline">The data covers ${esc(ymLabel(ks[0]))} – ${esc(ymLabel(ks[ks.length - 1]))} of the period; whole months are shown.</span>` : '');
    const from = ks[0] + '-01', to = ks[ks.length - 1] + '-' + String(daysInYM(ks[ks.length - 1])).padStart(2, '0');
    const rows = ks.map(k => { const v = order.map(j => M.mix[k][j] || 0); return {bk: {x: daysBetween(from, k + '-15'), label: ymLabel(k)}, v, t: v.reduce((a, b) => a + b, 0), n: daysInYM(k)}; }).filter(r => r.t > 0);
    stacked($('#ap-gen-chart'), rows, order.map(j => ({name: F[j], color: fuelCol(F[j])})), from, to, S.genUnit);
    $('#ap-gen-key').innerHTML = order.map(j => `<span class="lg" style="padding:4px 10px"><i style="background:${fuelCol(F[j])};height:10px;width:10px"></i>${esc(F[j])}</span>`).join('');
    $('#ap-gen-table').innerHTML = '<table><thead><tr><th>Fuel or type</th><th class="num">GWh</th><th class="num">Share</th><th class="num">Average MW</th></tr></thead><tbody>' +
      order.slice().sort((a, b) => tot[b] - tot[a]).map(j => `<tr><td><span style="display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:7px;background:${fuelCol(F[j])}"></span>${esc(F[j])}</td><td class="num">${(tot[j] / 1000).toLocaleString('en', {maximumFractionDigits: 1, minimumFractionDigits: 1})}</td><td class="num">${(tot[j] / sum * 100).toFixed(1)}%</td><td class="num">${Math.round(tot[j] / nDays / 24).toLocaleString('en')}</td></tr>`).join('') + '</tbody></table>';
    DL.ap_gen = {name: 'apac-generation-' + S.gArea + '-monthly-' + ks[0] + '-' + ks[ks.length - 1], header: ['month'].concat(F.map(f => f.replace(/[^\w]+/g, '_').toLowerCase().replace(/^_|_$/g, '') + '_mwh')),
      rows: ks.map(k => [k].concat(M.mix[k].map(v => Math.round(v))))};
    renderGasCoal($('#ap-gc-wrap'), {meta: M, fuels: [], days: new Map()}, () => true);
  }

  /* ---------- Gas vs coal: gas and coal by month, for the months the period above touches ---------- */
  const GAS_F = new Set(['LNG', 'Gas']), COAL_F = new Set(['Coal', 'Black coal', 'Brown coal']);
  const MON3 = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const daysInYM = k => new Date(+k.slice(0, 4), +k.slice(5, 7), 0).getDate();
  const ymLabel = k => MON3[+k.slice(5, 7) - 1] + ' ' + k.slice(0, 4);
  function renderGasCoal(box, G, ok) {
    if (side.genm === 'idle') loadSide('genm', 'data/apac_gen_monthly.json', j => { side.GENM = j; });
    const gK = G.fuels.map((f, k) => GAS_F.has(f) ? k : -1).filter(k => k >= 0), cK = G.fuels.map((f, k) => COAL_F.has(f) ? k : -1).filter(k => k >= 0);
    const curt = new Set(G.meta.curtail || []);
    const dm = new Map();   // months from the daily data
    for (const d of [...G.days.keys()].sort().filter(ok)) {
      const v = G.days.get(d), k = d.slice(0, 7), o = dm.get(k) || {g: 0, c: 0, t: 0, n: 0};
      o.g += gK.reduce((a, j) => a + (v[j] || 0), 0); o.c += cK.reduce((a, j) => a + (v[j] || 0), 0);
      o.t += v.reduce((a, x, j) => a + (curt.has(G.fuels[j]) ? 0 : (x || 0)), 0); o.n++; dm.set(k, o);
    }
    const M = side.GENM && side.GENM.areas ? side.GENM.areas[S.gArea] : null, mm = M ? M.months : {};
    if (M && M.gc_note) { box.innerHTML = `<section class="panel"><h2 style="margin-bottom:4px">Gas vs coal · ${esc(M.name)}</h2><p class="mo-sum">${esc(M.gc_note)}</p></section>`; return; }
    const mKeys = Object.keys(mm).sort(), lastM = mKeys[mKeys.length - 1];
    const fromM = mKeys.map(k => ({k, g: mm[k][0], c: mm[k][1], t: mm[k][2], n: daysInYM(k), src: 'm', noroof: mm[k][3] === 0}));
    const fromD = [...dm.keys()].sort().map(k => Object.assign({k, src: 'd'}, dm.get(k)));
    // Japan: METI counts all licensed companies' generation (Okinawa included) at the generator, the grid companies' data
    // what each area's plants supplied, so the two are drawn side by side where they overlap rather than joined
    // Japan: METI only (its basis differs from the grid companies' data, so the two are not joined)
    const jpM = S.gArea === 'JP' && fromM.length > 0, sep = false;
    const allMonths = jpM ? fromM : fromM.concat(fromD.filter(o => !lastM || o.k > lastM));
    // the months the period touches (a month counts if any of its days is in the period); the year-earlier comparison
    // still looks across all the months there are
    const inPer = o => o.k + '-01' <= S.to && o.k + '-' + String(daysInYM(o.k)).padStart(2, '0') >= S.from;
    const months = allMonths.filter(inPer);
    if (allMonths.length && !months.length) {
      const a0 = allMonths[0].k, a1 = allMonths[allMonths.length - 1].k;
      box.innerHTML = `<section class="panel"><h2 style="margin-bottom:4px">Gas vs coal · ${esc(G.meta.name)}</h2><p class="mo-sum">${a1 < S.from.slice(0, 7) ? `The monthly figures run to ${esc(ymLabel(a1))}, before this period starts. Pick a longer period, such as Last 12 months, to see them.` : `No monthly figures in this period: they run from ${esc(ymLabel(a0))} to ${esc(ymLabel(a1))}.`}</p></section>`;
      return;
    }
    const gT = months.concat(sep ? fromD : []).reduce((a, o) => a + o.g, 0), cT = months.concat(sep ? fromD : []).reduce((a, o) => a + o.c, 0);
    if (!months.length || gT <= 0 || cT <= 0) { box.innerHTML = ''; return; }
    const gn = M ? M.gas : gK.length === 1 ? G.fuels[gK[0]] : 'Gas', gl = gn === 'LNG' ? 'LNG' : 'gas', gwh = S.genUnit === 'gwh';
    const keys = [...new Set(months.map(o => o.k).concat(sep ? fromD.map(o => o.k) : []))].sort();
    const byM = new Map(months.map(o => [o.k, o])), byD = new Map(fromD.map(o => [o.k, o]));
    const from = keys[0] + '-01', lastK = keys[keys.length - 1], to = lastK + '-' + String(daysInYM(lastK)).padStart(2, '0');
    const firstD = months.find(o => o.src === 'd');
    box.innerHTML = `<section class="panel"><div class="lb-head"><div><h2 style="margin-bottom:4px">Gas vs coal · ${esc(G.meta.name)}</h2>
        <p class="ph-sub">${esc(gn)} and coal by month, ${gwh ? 'in GWh per day' : 'as a share of all generation'}, for the period above (${esc(ymLabel(keys[0]))} to ${esc(ymLabel(lastK))}${keys.length < 3 ? '; pick a longer period to see the trend' : ''}). History available: ${esc(ymLabel(allMonths[0].k))} to ${esc(ymLabel(allMonths[allMonths.length - 1].k))}.</p></div>
        <button class="btn dl" type="button" data-dl="ap_gc">Download CSV</button></div>
        <p class="mo-sum" id="ap-gc-sum"></p>
        <div class="chart-wrap" id="ap-gc-a"></div><div class="ph-legend" id="ap-gc-key" style="margin-top:6px"></div>
        <p class="map-note" style="max-width:none;margin-left:0" id="ap-gc-note"></p></section>`;
    const gCol = 'var(--t-steam)', cCol = 'var(--t-coal)', gCol2 = 'var(--t-gas)', cCol2 = 'var(--t-unspec)';
    const val = (o, f) => o && o.t > 0 ? (gwh ? o[f] / 1000 / o.n : o[f] / o.t * 100) : null;
    const srcName = o => o.src === 'm' ? (S.gArea === 'JP' ? 'METI monthly statistics' : 'monthly history') : (S.gArea === 'JP' || S.gArea.indexOf('JP-') === 0 ? 'grid companies\' area data' : 'daily data');
    const series = sep ? [
      {name: gn + ' (METI)', color: gCol, vals: keys.map(k => val(byM.get(k), 'g')), width: 2.25}, {name: 'Coal (METI)', color: cCol, vals: keys.map(k => val(byM.get(k), 'c')), width: 2.25},
      {name: gn + ' (grid companies)', color: gCol2, vals: keys.map(k => val(byD.get(k), 'g')), width: 1.75}, {name: 'Coal (grid companies)', color: cCol2, vals: keys.map(k => val(byD.get(k), 'c')), width: 1.75}] : [
      {name: gn, color: gCol, vals: keys.map(k => val(byM.get(k), 'g')), width: 2.25}, {name: 'Coal', color: cCol, vals: keys.map(k => val(byM.get(k), 'c')), width: 2.25}];
    drawLines($('#ap-gc-a'), {from, to, xs: keys.map(k => daysBetween(from, k + '-15')), labels: keys.map(ymLabel), aria: gn + ' and coal by month', unit: gwh ? 'GWh/d' : '%', zeroBase: true,
      series, fmt: v => gwh ? v.toFixed(1) + ' GWh/d' : v.toFixed(1) + '%',
      extra: i => { const o = sep ? byD.get(keys[i]) : byM.get(keys[i]); if (!o) return ''; return sep ? (o.n < daysInYM(o.k) ? '<br><span style="color:var(--muted)">Grid companies: ' + o.n + ' days</span>' : '') :
        '<br><span style="color:var(--muted)">' + esc(srcName(o)) + (o.n < daysInYM(o.k) ? ', ' + o.n + ' days' : '') + (o.noroof ? ', no rooftop solar' : '') + '</span>'; }});
    $('#ap-gc-key').innerHTML = series.map(sr => `<span class="lg" style="padding:4px 10px"><i style="background:${sr.color};height:3px;width:14px;border-radius:2px"></i>${esc(sr.name)}</span>`).join('');
    // summary: the latest full month against the same month a year earlier
    const sh = (o, f) => o[f] / o.t * 100;
    const latest = (list, label) => {
      const full = list.filter(o => o.n >= daysInYM(o.k) - 1), L = full[full.length - 1]; if (!L) return '';
      const pk = (+L.k.slice(0, 4) - 1) + L.k.slice(4), P = allMonths.concat(fromD).find(o => o.k === pk);
      return `${esc(ymLabel(L.k))}${label}: ${esc(gl)} <b>${sh(L, 'g').toFixed(1)}%</b> of generation, coal <b>${sh(L, 'c').toFixed(1)}%</b>` + (P ? ` (a year earlier: ${sh(P, 'g').toFixed(1)}% and ${sh(P, 'c').toFixed(1)}%).` : '.');
    };
    const full = months.filter(o => o.n >= daysInYM(o.k) - 1);
    let sum = latest(months, sep ? ' (METI)' : '');
    if (sep) sum += ' ' + latest(fromD, ' (grid companies)');
    if (full.length) {
      const cMax = full.reduce((m, o) => !m || sh(o, 'c') > sh(m, 'c') ? o : m, null), gMin = full.reduce((m, o) => !m || sh(o, 'g') < sh(m, 'g') ? o : m, null);
      const over = full.filter(o => o.c > o.g);
      sum += ` ${sep ? 'In METI\'s series, coal' : 'Coal'}'s highest share: ${sh(cMax, 'c').toFixed(1)}% in ${esc(ymLabel(cMax.k))}; ${esc(gl)}'s lowest: ${sh(gMin, 'g').toFixed(1)}% in ${esc(ymLabel(gMin.k))}.` +
        (over.length ? ` Coal made more than ${esc(gl)} in ${over.length} of ${full.length} months${over.length <= 6 ? ' (' + over.map(o => esc(ymLabel(o.k))).join(', ') + ')' : ''}.` : ` Coal never made more than ${esc(gl)} in a month.`);
    }
    $('#ap-gc-sum').innerHTML = sum;
    const csvRows = sep ? fromM.concat(fromD) : months;
    DL.ap_gc = {name: 'apac-gas-vs-coal-monthly-' + S.gArea, header: ['month', 'gas_mwh', 'coal_mwh', 'all_generation_mwh', 'days', 'gas_share_pct', 'coal_share_pct', 'rooftop_solar_included', 'source'],
      rows: csvRows.map(o => [o.k, Math.round(o.g), Math.round(o.c), Math.round(o.t), o.n, R2(o.g / o.t * 100), R2(o.c / o.t * 100), o.noroof ? 'no' : 'yes', srcName(o)])};
    let note = '';
    if (jpM) note += `${esc(M.source)}, ${esc(ymLabel(mKeys[0]))} to ${esc(ymLabel(lastM))}: one source throughout. METI publishes about three months after the month ends; the daily update adds each new month. It counts the generation of licensed electricity companies at the generator, Okinawa and Hokkaido included, so its shares differ a little from the grid companies' area data in the generation mix above (coal about 5 points higher). `;
    else if (sep) note += `METI: ${esc(M.source)}, ${esc(ymLabel(mKeys[0]))} to ${esc(ymLabel(lastM))}. Grid companies: ${esc(G.meta.source || '')}, from ${esc(ymLabel(fromD[0].k))}. ` +
      `Both are drawn where they overlap: ${esc(gl)}'s shares agree within about a point, but METI's coal share runs about 5 points higher, because it counts Okinawa (outside the nine areas, mostly coal) and Hokkaido before December 2026, and measures at the generator, where coal plants use more of their own output than gas plants. `;
    else if (M) note += `${esc(ymLabel(mKeys[0]))} to ${esc(ymLabel(lastM))}: ${esc(M.source)}. ` + (firstD ? `From ${esc(ymLabel(firstD.k))}: ${esc(G.meta.source || '')}. ` : '') + (M.note ? esc(M.note) + ' ' : '');
    else note += `${esc(G.meta.source || '')}. ` + (S.gArea.indexOf('JP-') === 0 ? 'METI\'s monthly statistics have no area split, so the areas start in April 2024; the Japan total goes back to April 2016. ' : '');
    const nr = months.filter(o => o.noroof);
    if (nr.length) note += `${esc(ymLabel(nr[0].k))} to ${esc(ymLabel(nr[nr.length - 1].k))}: no rooftop solar estimate in the archive, so all generation leaves it out and the shares read higher than later. `;
    if (side.genm === 'loading') note += 'Loading the monthly history… ';
    note += ((S.gArea === 'NEM' || S.gArea.indexOf('NEM') === 0) && note.indexOf('black and brown') < 0 ? 'Coal: black and brown coal together. ' : '') + (S.gArea === 'IN' ? 'Coal includes lignite. ' : '') + 'The latest month can be part of a month.';
    $('#ap-gc-note').innerHTML = note;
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
  /* ---------- Fuel and CO2: running cost of a gas and a coal plant on imported fuel, with each country's carbon price ---------- */
  const FC_C = [['JP', 'Japan'], ['SG', 'Singapore'], ['NZ', 'New Zealand'], ['AU', 'Australia']];
  const FC_UNIT = {JPY: ['¥', '/kWh', 1000], SGD: ['S$', '/MWh', 1], NZD: ['NZ$', '/MWh', 1], AUD: ['A$', '/MWh', 1]};
  const FC_SYM = {JPY: '¥', SGD: 'S$', NZD: 'NZ$', AUD: 'A$'};
  function renderFuel(body) {
    if (side.fuel === 'idle') loadSide('fuel', 'data/apac_fuel.json', j => { side.FUEL = j; fetch('data/fuel_prices.json').then(r => r.json()).then(t => { side.TTF = t; render(); }).catch(() => {}); });
    if (side.carbon === 'idle') loadSide('carbon', 'data/apac_carbon.json', j => { side.CARBON = j; });
    if (side.fuel !== 'ok' || side.carbon === 'idle' || side.carbon === 'loading') { body.innerHTML = '<section class="panel"><h2>Fuel and CO2</h2><p class="mo-sum">' + (side.fuel === 'none' ? 'The fuel prices aren\'t available yet.' : 'Loading…') + '</p></section>'; return; }
    const F = side.FUEL, J = F.jkm.days, NC = (F.newc && F.newc.days) || {}, WB = (F.wb && F.wb.months) || {}, CB = (side.CARBON && side.CARBON.countries) || {};
    const usdD = Object.keys(F.usd).sort();
    const usdAt = d => { let lo = 0, hi = usdD.length - 1, r = null; while (lo <= hi) { const m = (lo + hi) >> 1; if (usdD[m] <= d) { r = F.usd[usdD[m]]; lo = m + 1; } else hi = m - 1; } return r || (usdD.length ? F.usd[usdD[0]] : null); };
    const MWH = F.jkm.mwh_per_mmbtu || 0.293071, eur = S.unit === 'eur';
    const As = (side.TTF && side.TTF.meta && side.TTF.meta.assumptions) || {gas_ccgt: {eff: 0.56, ef: 0.202, vom: 3}, coal: {eff: 0.4, ef: 0.341, vom: 4, mwh_per_t: 6.978}};
    const AG = As.gas_ccgt, AC = As.coal, A = AG;
    const cc = CB[S.fcCountry] ? S.fcCountry : 'JP', C = CB[cc] || {name: 'Japan', ccy: 'JPY', kind: 'none', steps: [['2000-01-01', 0]]};
    const DD = D();
    const fxAt = (ccy, d) => { let i = DD.idx.get(d); if (i === undefined) { let lo = 0, hi = DD.n - 1; i = -1; while (lo <= hi) { const m = (lo + hi) >> 1; if (DD.dates[m] <= d) { i = m; lo = m + 1; } else hi = m - 1; } if (i < 0) i = 0; } return DD.rate[ccy] ? DD.rate[ccy][i] : null; };
    const carbonLoc = (code, d) => {   // price in the country's currency per tonne on a day, or null before its first price
      const c = CB[code]; if (!c) return null;
      const list = c.steps || c.points || []; let v = null;
      for (const p of list) { if (p[0] <= d) v = p[1]; else break; }
      return v;
    };
    const carbonEur = (code, d) => { const v = carbonLoc(code, d); if (v === null) return null; if (!v) return 0; const r = fxAt(CB[code].ccy, d); return r ? v / r : null; };
    const U = FC_UNIT[C.ccy] || ['€', '/MWh', 1];
    const toOut = (vEur, d) => { if (vEur === null) return null; if (eur) return vEur; const r = fxAt(C.ccy, d); return r ? vEur * r / U[2] : null; };
    const unit = eur ? '€/MWh' : U[0] + U[1], fmtC = v => (eur ? '€' : U[0]) + (eur || U[2] === 1 ? v.toFixed(1) : v.toFixed(2));
    const gasCost = (g, e) => g / AG.eff + e * AG.ef / AG.eff + AG.vom;
    const coalCost = (c, e) => c / AC.mwh_per_t / AC.eff + e * AC.ef / AC.eff + AC.vom;
    const coalUsd = d => NC[d] ? [NC[d][0], 'ICE'] : (WB[d.slice(0, 7)] && WB[d.slice(0, 7)][0] !== null ? [WB[d.slice(0, 7)][0], 'WB'] : null);
    // daily values, carrying the last price over weekends and holidays (up to a week)
    const days = [], last = {}, lastAt = {};
    const from = S.from, to = S.to, nD = daysBetween(from, to);
    for (let i = -7; i <= nD; i++) {
      const d = isoLocal(addDays(parseISO(from), i)), r = usdAt(d);
      const jt = J[d] ? J[d][0] : null, cu = coalUsd(d);
      const gE = jt !== null && r ? jt / MWH / r : null, cE = cu && r ? cu[0] / r : null;
      for (const [f, v] of [['g', gE], ['c', cE]]) { if (v !== null) { last[f] = v; lastAt[f] = i; } else if (lastAt[f] !== undefined && i - lastAt[f] > 7) last[f] = null; }
      if (i < 0) continue;
      const e = carbonEur(cc, d), G_ = last.g === undefined ? null : last.g, K_ = last.c === undefined ? null : last.c;
      days.push({d, jt, cu, gE, cE, e, fg: G_, fc: K_,
        gc: G_ !== null && e !== null ? gasCost(G_, e) : null, kc: K_ !== null && e !== null ? coalCost(K_, e) : null, trade: jt !== null});
    }
    const {res, buckets} = periodBuckets(from, to), byDay = new Map(days.map(o => [o.d, o]));
    for (const bk of buckets) {
      const v = bk.days.map(d => byDay.get(d)).filter(Boolean), mid = bk.days[Math.floor(bk.days.length / 2)];
      bk.gc = avgOf(v.map(o => toOut(o.gc, o.d))); bk.kc = avgOf(v.map(o => toOut(o.kc, o.d)));
      bk.jk = avgOf(v.map(o => o.fg === null ? null : eur ? o.fg : o.fg * MWH * usdAt(o.d)));
      const w = WB[mid.slice(0, 7)], rr = usdAt(mid);
      bk.lng = w && w[1] !== null ? (eur ? (rr ? w[1] / MWH / rr : null) : w[1]) : null;
      bk.co = avgOf(v.map(o => o.fc === null ? null : eur ? o.fc : o.fc * usdAt(o.d)));
      bk.cb = {}; for (const [k] of FC_C) bk.cb[k] = avgOf(bk.days.map(d => eur ? carbonEur(k, d) : (k === cc ? carbonLoc(k, d) : null)));
    }
    const xs = buckets.map(bk => bk.x), labels = buckets.map(bk => bk.label), half = res === 'day' ? 0.5 : res === 'week' ? 3.5 : 15;
    const bands = [];
    for (const bk of buckets) if (bk.gc !== null && bk.kc !== null && bk.kc < bk.gc) {
      const a0 = bk.x - half, z = bk.x + half, lb = bands[bands.length - 1];
      if (lb && a0 - lb[1] < 1.01) lb[1] = z; else bands.push([a0, z]);
    }
    const seg = FC_C.map(([k, l]) => `<button type="button" data-ap-fc-country="${k}" aria-pressed="${k === cc}">${esc(l)}</button>`).join('');
    body.innerHTML = `
      <section class="panel"><div class="lb-head"><div><h2 style="margin-bottom:4px">Fuel and CO2</h2>
        <p class="ph-sub">Imported LNG (JKM) and coal (Newcastle), each country's carbon price, and what they mean for the running cost of a gas and a coal plant.</p></div>
        <button class="btn dl" type="button" data-dl="ap_fuel">Download CSV</button></div>
        <div class="lb-head" style="margin-top:4px"><h3 class="ph-h3" style="margin:0">Running cost: gas vs coal plant, ${esc(unit)}</h3>
          <div class="seg seg-sm" role="group" aria-label="Carbon price of">${seg}</div></div>
        <p class="mo-sum" id="ap-fc-sum"></p>
        <div class="chart-wrap" id="ap-fc-cost"></div><div class="key mo-key" id="ap-fc-key"></div>
        <div class="fu-grid">
          <div><h3 class="ph-h3">LNG, ${eur ? '€/MWh' : '$/MMBtu'}</h3><div class="chart-wrap" id="ap-fc-lng"></div><div class="ph-legend" id="ap-fc-lng-key" style="margin-top:4px"></div></div>
          <div><h3 class="ph-h3">Newcastle coal, ${eur ? '€/t' : '$/t'}</h3><div class="chart-wrap" id="ap-fc-coal"></div></div>
          <div><h3 class="ph-h3">Carbon price, ${eur ? '€/t' : esc((FC_SYM[C.ccy] || '') + '/t')}</h3><div class="chart-wrap" id="ap-fc-co2"></div><div class="ph-legend" id="ap-fc-co2-key" style="margin-top:4px"></div></div>
        </div>
        <p class="map-note" id="ap-fc-note" style="max-width:none;margin-left:0"></p></section>
      <section class="panel"><div class="lb-head"><div><h2 style="margin-bottom:4px">JKM and TTF</h2><p class="ph-sub">The Asian LNG benchmark next to Europe's${eur ? ', in €/MWh of gas' : ', in US dollars per MMBtu'}, and a gas plant's fuel cost on JKM against Japan's and Singapore's power prices.</p></div>
        <button class="btn dl" type="button" data-dl="ap_jkm">Download CSV</button></div>
        <p class="mo-sum" id="ap-jkm-sum"></p><div class="chart-wrap" id="ap-jkm-chart"></div><div class="ph-legend" id="ap-jkm-key" style="margin:8px 0 6px"></div>
        <div class="tbl-scroll" id="ap-gtp"></div>
        <p class="map-note" style="max-width:none;margin-left:0" id="ap-jkm-note"></p></section>`;
    const gCol = 'var(--fp-gas)', kCol = 'var(--fp-coal)';
    drawLines($('#ap-fc-cost'), {from, to, xs, labels, aria: 'Running cost of gas and coal plants', unit: eur ? unit : U[0] + (U[2] === 1 ? '' : '/kWh'), fmt: fmtC, bands, zeroBase: false,
      series: [{name: 'Gas CCGT', color: gCol, vals: buckets.map(bk => bk.gc)}, {name: 'Coal plant', color: kCol, vals: buckets.map(bk => bk.kc)}],
      extra: i => buckets[i].gc !== null && buckets[i].kc !== null ? '<br>' + (buckets[i].kc < buckets[i].gc ? 'Coal' : 'Gas') + ' cheaper by <b>' + fmtC(Math.abs(buckets[i].gc - buckets[i].kc)) + '</b>' : ''});
    $('#ap-fc-key').innerHTML = keyHtml([[gCol, 'Gas CCGT on JKM (' + Math.round(AG.eff * 100) + '% efficient)'], [kCol, 'Coal plant on Newcastle (' + Math.round(AC.eff * 100) + '%)'], ['var(--accent-soft)', 'Coal cheaper to run']]);
    const small = (id, name, unit_, series, dec) => drawLines($('#' + id), {from, to, xs, labels, H: 150, aria: name, unit: unit_, zeroBase: false, fmt: v => v.toFixed(dec), series});
    small('ap-fc-lng', 'LNG prices', eur ? '€/MWh' : '$', [{name: 'JKM (spot)', color: 'var(--s2)', vals: buckets.map(bk => bk.jk)}, {name: 'Japan\'s LNG imports (monthly)', color: 'var(--s1)', vals: buckets.map(bk => bk.lng)}], eur ? 1 : 2);
    $('#ap-fc-lng-key').innerHTML = [['var(--s2)', 'JKM, spot'], ['var(--s1)', 'Japan\'s LNG imports, monthly']].map(([c, t]) => `<span class="lg" style="padding:3px 8px"><i style="background:${c};height:3px;width:12px"></i>${esc(t)}</span>`).join('');
    small('ap-fc-coal', 'Newcastle coal', eur ? '€/t' : '$/t', [{name: 'Newcastle', color: 'var(--fp-coal)', vals: buckets.map(bk => bk.co)}], 1);
    const cCols = {JP: 'var(--s1)', SG: 'var(--s3)', NZ: 'var(--s4)', AU: 'var(--muted)'};
    const cSer = FC_C.filter(([k]) => eur ? CB[k] && CB[k].kind !== 'none' : k === cc).map(([k, l]) => ({name: l, color: cCols[k], vals: buckets.map(bk => bk.cb[k]), width: k === cc ? 2.5 : 1.5}));
    if (cSer.length && cSer.some(sr => sr.vals.some(v => v))) small('ap-fc-co2', 'Carbon prices', eur ? '€/t' : (FC_SYM[C.ccy] || ''), cSer, 1);
    else $('#ap-fc-co2').innerHTML = '<p class="map-msg" style="padding:24px 0">' + esc(C.name) + ': no carbon price on power.</p>';
    $('#ap-fc-co2-key').innerHTML = cSer.map(sr => `<span class="lg" style="padding:3px 8px"><i style="background:${sr.color};height:3px;width:12px"></i>${esc(sr.name)}</span>`).join('') + (eur ? '<span class="lg" style="padding:3px 8px;color:var(--muted)">Australia: none</span>' : '');
    // summary: how often coal was cheaper with this country's carbon price, the lasting switches, and the latest costs
    const sum = $('#ap-fc-sum'), td = days.filter(o => o.trade && o.gc !== null && o.kc !== null);
    if (td.length) {
      const coalDays = td.filter(o => o.kc < o.gc).length, flips = [];
      let cur = td[0].kc < td[0].gc ? 'coal' : 'gas';
      for (let i = 1; i < td.length; i++) {
        const now = td[i].kc < td[i].gc ? 'coal' : 'gas';
        if (now !== cur && td.slice(i, i + 10).every(o => (o.kc < o.gc ? 'coal' : 'gas') === now)) { flips.push({d: td[i].d, to: now}); cur = now; }
      }
      const L = td[td.length - 1], cl = carbonLoc(cc, L.d);
      sum.innerHTML = `With ${esc(C.name)}'s carbon price, coal was cheaper to run than gas on <b>${coalDays}</b> of ${td.length} trading days in this period (${Math.round(coalDays / td.length * 100)}%).` +
        (flips.length ? ' Lasting switches: ' + flips.slice(-4).map(f => '<b>' + f.to + '</b> became cheaper on ' + esc(fmtShortDay(f.d))).join('; ') + '.' : ' The cheaper fuel didn\'t switch for long in this period.') +
        ` On ${esc(fmtShortDay(L.d))}: gas <b>${fmtC(toOut(L.gc, L.d))}</b>, coal <b>${fmtC(toOut(L.kc, L.d))}</b>` +
        (cl ? `; carbon at ${esc(FC_SYM[C.ccy] || '')}${cl}/t adds ${fmtC(toOut(L.e * AG.ef / AG.eff, L.d))} to gas and ${fmtC(toOut(L.e * AC.ef / AC.eff, L.d))} to coal.` : `; ${esc(C.name)} has no carbon price on power.`);
    } else sum.textContent = 'No fuel prices in this period.';
    const ice0 = Object.keys(NC).sort()[0], wbLast = Object.keys(WB).sort().filter(k => WB[k][0] !== null).pop();
    const usedWB = days.some(o => o.cu && o.cu[1] === 'WB'), usedICE = days.some(o => o.cu && o.cu[1] === 'ICE');
    const cNote = C.kind === 'none' ? `${esc(C.name)}: ${esc(C.label)}. ${esc(C.note || '')}` :
      `${esc(C.name)}: ${esc(C.label)} — <a href="${esc(C.url)}" target="_blank" rel="noopener">${esc(C.source)}</a>. ${esc(C.note || '')}`;
    $('#ap-fc-note').innerHTML = (res === 'day' ? 'Daily values' : res === 'week' ? 'Weekly averages' : 'Monthly averages') + '. ' +
      `Running cost = fuel ÷ efficiency + carbon × emissions ÷ efficiency + operating cost (gas ${AG.ef} and coal ${AC.ef} t CO2 per MWh of fuel; coal ${AC.mwh_per_t} MWh per tonne; operating cost €${AG.vom} and €${AC.vom}/MWh), as in the European tab. ` +
      `Prices: JKM as in the chart below; Newcastle coal ` + [usedICE ? `ICE globalCOAL Newcastle futures, next month, daily from ${esc(fmtShortDay(ice0))}` : '', usedWB ? `the World Bank's monthly Australian coal price (Newcastle 6,000 kcal/kg) before that${wbLast ? ', to ' + esc(ymLabel(wbLast)) : ''}, so the line steps by month there` : ''].filter(Boolean).join('; ') +
      `; Japan's LNG import price: World Bank, monthly. Dollars at the ECB rate${eur ? '' : `; costs in ${esc(C.ccy)} at the ECB rate`}. Carbon: ${cNote}` +
      (eur ? ' Other countries\' carbon prices: ' + FC_C.filter(([k]) => k !== cc && CB[k]).map(([k]) => `${esc(CB[k].name)} — <a href="${esc(CB[k].url)}" target="_blank" rel="noopener">${esc(CB[k].label)}</a>`).join('; ') + '.' : '');
    DL.ap_fuel = {name: 'apac-fuel-co2-' + cc + '-' + from + '-' + to, header: ['date', 'jkm_usd_mmbtu', 'newcastle_usd_t', 'coal_source', 'carbon_' + C.ccy.toLowerCase() + '_t', 'carbon_eur_t',
        'gas_cost_' + unit.replace(/[^\w]+/g, '_'), 'coal_cost_' + unit.replace(/[^\w]+/g, '_'), 'cheaper'],
      rows: days.filter(o => o.jt !== null || (o.cu && o.cu[1] === 'ICE')).map(o => [o.d, o.jt, o.cu ? o.cu[0] : null, o.cu ? (o.cu[1] === 'ICE' ? 'ICE' : 'World Bank (monthly)') : '', carbonLoc(cc, o.d), R2(o.e),
        R2(toOut(o.gc, o.d)), R2(toOut(o.kc, o.d)), o.gc !== null && o.kc !== null ? (o.kc < o.gc ? 'coal' : 'gas') : ''])};
    // ---- JKM and TTF (the earlier Fuel tab) ----
    const jd = Object.keys(J).sort();
    const toE = (d, v) => { const r = usdAt(d); return r ? v / MWH / r : null; };   // €/MWh of gas
    const ttfAt = d => { const T = side.TTF; if (!T) return null; const i = daysBetween(T.start, d); return i >= 0 && i < T.ttf.length ? T.ttf[i] : null; };
    const inP = jd.filter(d => d >= S.from && d <= S.to);
    const lastD = jd[jd.length - 1];
    const srcNote = () => {
      const m = jd.filter(d => J[d][2] === 'm'), a2 = jd.filter(d => J[d][2] !== 'm');
      if (!m.length) return `The ICE series starts on ${jd.length ? esc(fmtShortDay(jd[0])) : '–'}.`;
      const lastM = m[m.length - 1], aAfter = a2.filter(d => d > lastM);
      return `${esc(fmtShortDay(m[0]))} – ${esc(fmtShortDay(lastM))}: ${esc(F.jkm.manual_source || 'manual file')}. ` +
        (aAfter.length ? `From ${esc(fmtShortDay(aAfter[0]))}: ICE, the first contract on its public chart, which is one month further out while the nearest month is in its pricing period, so the line can step at the switch.` :
          'Later days will come from ICE, the first contract on its public chart (one month further out while the nearest month is in its pricing period).');
    };
    const fmtJ = (d, v) => eur ? (toE(d, v) === null ? '–' : '€' + toE(d, v).toFixed(2) + '/MWh') : '$' + v.toFixed(3) + '/MMBtu';
    $('#ap-jkm-note').innerHTML = `Contract month shown where known; euro at the ECB rate (1 MMBtu = 0.293 MWh). TTF: the European Fuel &amp; CO2 data. ` +
      `Gas plant fuel cost = gas price ÷ ${A.eff} efficiency (a modern combined-cycle plant), before carbon and running costs. JKM: ${srcNote()}`;
    if (!inP.length) { $('#ap-jkm-sum').textContent = 'No JKM prices in this period. The series runs from ' + (jd.length ? fmtShortDay(jd[0]) + ' to ' + fmtShortDay(lastD) : '–') + '.'; }
    else {
      const lv = J[lastD], avg = avgOf(inP.map(d => eur ? toE(d, J[d][0]) : J[d][0]));
      $('#ap-jkm-sum').innerHTML = `Latest: <b>${fmtJ(lastD, lv[0])}</b> on ${esc(fmtShortDay(lastD))}${lv[1] ? ' (' + esc(lv[1]) + ' contract)' : ''}. Period average ${avg === null ? '–' : eur ? '€' + avg.toFixed(2) + '/MWh' : '$' + avg.toFixed(3) + '/MMBtu'} over ${inP.length} trading days.`;
    }
    // only buckets with a JKM settlement, so weekends and holidays don't break the line
    const jb = periodBuckets(S.from, S.to).buckets.filter(bk => bk.days.some(d => J[d]));
    const jv = jb.map(bk => avgOf(bk.days.filter(d => J[d]).map(d => eur ? toE(d, J[d][0]) : J[d][0])));
    const series = [{name: 'JKM', color: 'var(--s2)', vals: jv}];
    if (eur && side.TTF) series.push({name: 'TTF', color: 'var(--s1)', vals: jb.map(bk => avgOf(bk.days.filter(d => J[d]).map(ttfAt)))});
    $('#ap-jkm-key').innerHTML = series.map(sr => `<span class="lg" style="padding:4px 10px"><i style="background:${sr.color};height:10px;width:10px"></i>${sr.name === 'JKM' ? 'JKM (Asia LNG)' : 'TTF (Europe)'}</span>`).join('');
    drawLines($('#ap-jkm-chart'), {from: S.from, to: S.to, xs: jb.map(b => b.x), labels: jb.map(b => b.label), aria: 'JKM LNG price', unit: eur ? '€/MWh' : '$', zeroBase: false,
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
    renderLng(body, {J, usdAt, fxAt, MWH, eur});
  }

  /* ---------- LNG imports: Japan, South Korea, China by month; Japan's power companies' weekly LNG stocks ---------- */
  const MMBTU_PER_T = 52;   // a tonne of LNG, roughly (51-54 by origin)
  function renderLng(body, X) {
    if (side.lng === 'idle') loadSide('lng', 'data/apac_lng.json', j => { side.LNG = j; });
    body.insertAdjacentHTML('beforeend', '<section class="panel" id="ap-lng"></section>');
    const box = $('#ap-lng');
    if (side.lng !== 'ok') { box.innerHTML = '<h2>LNG imports</h2><p class="mo-sum">' + (side.lng === 'none' ? 'The LNG import figures aren\'t available yet.' : 'Loading…') + '</p>'; return; }
    const L = side.LNG, M = L.months || {}, MT = L.meta || {};
    const JP = M.JP || {}, KR = M.KR || {}, CN = M.CN || {}, CG = M.CN_gas || {};
    const all = [...new Set([].concat(Object.keys(JP), Object.keys(KR), Object.keys(CN), Object.keys(CG)))].sort();
    if (!all.length) { box.innerHTML = '<h2>LNG imports</h2><p class="mo-sum">No figures yet.</p>'; return; }
    const touches = k => k + '-01' <= S.to && k + '-' + String(daysInYM(k)).padStart(2, '0') >= S.from;
    let keys = all.filter(touches), wide = false;
    if (keys.length < 3) { keys = all.slice(-12); wide = true; }   // a short period: the last 12 months instead
    const from = keys[0] + '-01', lastK = keys[keys.length - 1], to = lastK + '-' + String(daysInYM(lastK)).padStart(2, '0');
    const mt = (o, k) => o[k] ? o[k][0] / 1000 : null;   // thousand tonnes -> million tonnes
    const series = [
      {name: 'Japan', color: 'var(--s1)', vals: keys.map(k => mt(JP, k))},
      {name: 'South Korea', color: 'var(--s2)', vals: keys.map(k => mt(KR, k))},
      {name: 'China (LNG)', color: 'var(--s3)', vals: keys.map(k => mt(CN, k))},
      {name: 'China (all gas imports)', color: 'var(--s4)', vals: keys.map(k => mt(CG, k)), width: 1.5}];
    const sh = series.filter(sr => sr.vals.some(v => v !== null));
    // import prices: Korea's dollars and Japan's yen per tonne, in $/MMBtu (or €/MWh), against the month's JKM average
    const mid = k => k + '-15';
    const toUnit = (usdMmbtu, k) => { if (usdMmbtu === null) return null; if (!X.eur) return usdMmbtu; const r = X.usdAt(mid(k)); return r ? usdMmbtu / r / X.MWH : null; };
    const krP = k => KR[k] && KR[k][0] > 0 ? KR[k][1] * 1000 / (KR[k][0] * 1000 * MMBTU_PER_T) : null;
    const jpP = k => { if (!JP[k] || !(JP[k][0] > 0)) return null; const jpy = X.fxAt('JPY', mid(k)), usd = X.usdAt(mid(k)); return jpy && usd ? JP[k][1] * 1e6 / jpy * usd / (JP[k][0] * 1000 * MMBTU_PER_T) : null; };
    const jkmM = k => { const v = Object.keys(X.J).filter(d => d.slice(0, 7) === k).map(d => X.J[d][0]); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; };
    const pu = X.eur ? '€/MWh' : '$/MMBtu', fp = v => v === null ? '–' : (X.eur ? '€' : '$') + v.toFixed(2);
    const latest = (o, name) => {
      const ks = Object.keys(o).sort(), k = ks[ks.length - 1]; if (!k) return '';
      const p = (+k.slice(0, 4) - 1) + k.slice(4), v = o[k][0] / 1000, pv = o[p] ? o[p][0] / 1000 : null;
      return `${esc(name)} <b>${v.toFixed(2)} Mt</b> in ${esc(ymLabel(k))}` + (pv ? ` (${v >= pv ? '+' : '−'}${Math.abs((v / pv - 1) * 100).toFixed(1)}% on a year earlier)` : '');
    };
    const pRows = keys.slice(-6).map(k => [k, toUnit(jpP(k), k), toUnit(krP(k), k), toUnit(jkmM(k), k)]).filter(r => r[1] !== null || r[2] !== null);
    const st = Object.keys(L.stocks || {}).sort();
    box.innerHTML = `<div class="lb-head"><div><h2 style="margin-bottom:4px">LNG imports</h2>
        <p class="ph-sub">Monthly LNG imports of Japan, South Korea and China, in million tonnes, ${wide ? 'over the last 12 months (the period above is shorter)' : `for the months the period above touches (${esc(ymLabel(keys[0]))} to ${esc(ymLabel(lastK))})`}.</p></div>
        <button class="btn dl" type="button" data-dl="ap_lng">Download CSV</button></div>
      <p class="mo-sum">Latest: ${[latest(JP, 'Japan'), latest(KR, 'South Korea'), latest(CN, 'China (LNG)'), latest(CG, 'China, all gas imports')].filter(Boolean).join('; ')}.</p>
      <div class="chart-wrap" id="ap-lng-chart"></div><div class="ph-legend" id="ap-lng-key" style="margin-top:6px"></div>
      ${pRows.length ? `<h3 class="ph-h3" style="margin-top:14px">Import price against JKM, ${pu}</h3>
      <div class="tbl-scroll"><table><thead><tr><th>Month</th><th class="num">Japan, imports</th><th class="num">South Korea, imports</th><th class="num">JKM, month average</th></tr></thead><tbody>${
        pRows.map(r => `<tr><td>${esc(ymLabel(r[0]))}</td><td class="num">${fp(r[1])}</td><td class="num">${fp(r[2])}</td><td class="num">${fp(r[3])}</td></tr>`).join('')}</tbody></table></div>` : ''}
      ${st.length ? `<h3 class="ph-h3" style="margin-top:14px">Japan: the large power companies' LNG stocks, end of week, million tonnes</h3><div class="chart-wrap" id="ap-lng-stock"></div>` : ''}
      <p class="map-note" style="max-width:none;margin-left:0" id="ap-lng-note"></p>`;
    drawLines($('#ap-lng-chart'), {from, to, xs: keys.map(k => daysBetween(from, k + '-15')), labels: keys.map(ymLabel), aria: 'LNG imports by month', unit: 'Mt', zeroBase: true,
      series: sh, fmt: v => v.toFixed(2) + ' Mt'});
    $('#ap-lng-key').innerHTML = sh.map(sr => `<span class="lg" style="padding:4px 10px"><i style="background:${sr.color};height:3px;width:14px;border-radius:2px"></i>${esc(sr.name)}</span>`).join('');
    if (st.length) {
      const sFrom = st[0], sTo = st[st.length - 1];
      drawLines($('#ap-lng-stock'), {from: sFrom, to: sTo, xs: st.map(d => daysBetween(sFrom, d)), labels: st.map(d => 'Week to ' + fmtShortDay(d)), H: 150, aria: 'Japan power companies LNG stocks', unit: 'Mt', zeroBase: false,
        series: [{name: 'LNG stocks', color: 'var(--s1)', vals: st.map(d => L.stocks[d] / 1000)}], fmt: v => v.toFixed(2) + ' Mt'});
    }
    const lnk = k => MT[k] ? `<a href="${esc(MT[k].url)}" target="_blank" rel="noopener">${esc(MT[k].source)}</a>` : '';
    const cnLast = Object.keys(CN).sort().pop(), cgKeys = Object.keys(CG).sort();
    $('#ap-lng-note').innerHTML = `Japan: ${lnk('JP')}, the LNG line of the imports table (the latest months provisional, replaced as the detailed and confirmed releases come out). ` +
      `South Korea: ${lnk('KR')}; Korea has no pipeline gas, so this is all its gas imports. ` +
      `China: LNG from the ${lnk('CN')}, which reports China's customs figures about three months late (latest ${cnLast ? esc(ymLabel(cnLast)) : '–'}); ` +
      `for later months only all gas imports (pipeline and LNG) are out, from ${lnk('CN_gas')}${cgKeys.length ? ', kept from ' + esc(ymLabel(cgKeys[0])) : ''}. ` +
      `Import prices: value ÷ tonnes, at ${MMBTU_PER_T} MMBtu per tonne (it varies by origin, about 51 to 54); Japan's yen and both in euro at the ECB rate of the 15th; CIF, so they include shipping. ` +
      (st.length ? `Stocks: ${lnk('stocks')}; METI's page shows only recent weeks, so the series builds up from ${esc(fmtShortDay(st[0]))}.` : '');
    const csvKeys = all.filter(k => !wide ? touches(k) : keys.includes(k));
    DL.ap_lng = {name: 'apac-lng-imports-' + csvKeys[0] + '-' + csvKeys[csvKeys.length - 1], header: ['month', 'japan_kt', 'japan_value_million_jpy', 'japan_status', 'korea_kt', 'korea_value_thousand_usd', 'china_lng_kt', 'china_all_gas_kt', 'japan_usd_mmbtu', 'korea_usd_mmbtu', 'jkm_usd_mmbtu'],
      rows: csvKeys.map(k => [k, JP[k] ? JP[k][0] : '', JP[k] ? JP[k][1] : '', JP[k] ? JP[k][2] || '' : '', KR[k] ? KR[k][0] : '', KR[k] ? KR[k][1] : '', CN[k] ? CN[k][0] : '', CG[k] ? CG[k][0] : '',
        jpP(k) === null ? '' : R2(jpP(k)), krP(k) === null ? '' : R2(krP(k)), jkmM(k) === null ? '' : R2(jkmM(k))])};
  }

  /* ---------- entry ---------- */
  function start(el) {
    AP.el = el;
    if (AP.state === 'ok') { render(); return; }
    if (AP.state === 'loading') return;
    AP.state = 'loading';
    el.innerHTML = '<section class="panel"><p class="map-msg">Loading Asia-Pacific prices…</p></section>';
    // the prices come split by year (data/split/, made at deploy): the last two years first, so the page can draw,
    // then the older years in the background; without the split files, the whole file
    const getJ = u => fetch(u, {cache: 'no-cache'}).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
    const merge = (ds, parts) => { for (const p of parts) for (const k of ['days', 'status', 'extra', 'fx']) ds[k] = Object.assign(ds[k] || {}, p[k] || {}); return ds; };
    const fail = e => { AP.state = 'idle'; el.innerHTML = '<section class="panel"><p class="map-msg">The Asia-Pacific prices couldn\'t be loaded (' + esc(e.message || e) + ').</p></section>'; };
    const mapP = fetch('data/apac-map.json').then(r => r.json()).catch(() => null);
    getJ('data/split/apac-prices-meta.json').then(meta => {
      const ys = meta.years || [], recent = ys.slice(-2), older = ys.slice(0, -2);
      return Promise.all([Promise.all(recent.map(y => getJ('data/split/apac-prices-' + y + '.json'))), mapP]).then(([parts, map]) => {
        const ds = merge(Object.assign({}, meta), parts);
        AP.D = prepare(ds); AP.MAP = map; AP.state = 'ok'; AP.partial = older.length > 0; shell(); render();
        if (!older.length) return;
        Promise.all(older.map(y => getJ('data/split/apac-prices-' + y + '.json'))).then(parts2 => {
          AP.D = prepare(merge(ds, parts2)); AP.partial = false;
          if (S.preset && S.preset !== 'custom') [S.from, S.to] = range(S.preset);
          render();
        }).catch(() => { AP.partial = false; render(); });
      });
    }).catch(() => Promise.all([getJ('data/apac_prices.json'), mapP])
      .then(([ds, map]) => { AP.D = prepare(ds); AP.MAP = map; AP.state = 'ok'; shell(); render(); }).catch(fail));
  }
  window.APAC = {start, render: () => { if (AP.state === 'ok') render(); }, data: () => AP.D, state: S, helpers: {val, fmtV, shortOf, nameOf, unitLabel, iRange, bucketed, color}};
})();
