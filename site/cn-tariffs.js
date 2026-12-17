/* China tariffs: industrial & commercial time-of-use tariffs per region (data/cn_tariffs.json), with a map.
   Loaded by index.html on first visit to #china-tariffs; uses the page's helpers ($, esc, drawLines, DL, …). */
(function () {
  'use strict';
  const RAMP9 = ['#1a9850', '#66bd63', '#a6d96a', '#d9ef8b', '#ffffbf', '#fee08b', '#fdae61', '#f46d43', '#d73027'];
  const S = Object.assign({unit: 'eur', tMonth: null, tCust: 'ind', tCost: '12', tVolt: '19', tBasic: 'dem', tKva: 1.25, tHours: null, tDays: 'all'}, lsGet('cn', {}), {tSel: []});
  const save = () => { const {tSel, ...keep} = S; lsSet('cn', keep); };   // the chart selection isn't remembered: the page opens with none
  const ST = {tar: 'idle', TAR: null, fx: 'idle', FX: null, map: 'idle', MAP: null, msg: ''};
  let ROOT = null;
  const R4 = v => v === null || v === undefined || !isFinite(v) ? null : Math.round(v * 10000) / 10000;
  const color = k => 'var(--s' + (k + 1) + ')';
  const MON3 = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const ymLabel = k => MON3[+k.slice(5, 7) - 1] + ' ' + k.slice(0, 4);
  const T_PRESETS = {all: Array(24).fill(true), day: Array.from({length: 24}, (_, h) => h >= 8 && h < 18),
    night: Array.from({length: 24}, (_, h) => h >= 22 || h < 6), work: Array.from({length: 24}, (_, h) => h >= 8 && h < 20)};
  const T_NAMES = {anhui: 'Anhui', beijing: 'Beijing', chongqing: 'Chongqing', fujian: 'Fujian', gansu: 'Gansu',
    'guangdong-east-west-wings': 'Guangdong east & west wings', 'guangdong-huizhou': 'Guangdong Huizhou', 'guangdong-jiangmen': 'Guangdong Jiangmen',
    'guangdong-north-mountains': 'Guangdong northern mountains', 'guangdong-prd-5-cities': 'Guangdong PRD 5 cities', 'guangdong-prd-6-cities': 'Guangdong PRD 6 cities',
    guangxi: 'Guangxi', guizhou: 'Guizhou', hainan: 'Hainan', 'hebei-jibei': 'Jibei (northern Hebei)', 'hebei-south': 'Southern Hebei',
    heilongjiang: 'Heilongjiang', henan: 'Henan', hubei: 'Hubei', hunan: 'Hunan', jiangsu: 'Jiangsu', jiangxi: 'Jiangxi', jilin: 'Jilin',
    liaoning: 'Liaoning', 'mengdong-grid': 'Mengdong (eastern Inner Mongolia)', 'mengxi-grid': 'Mengxi (western Inner Mongolia)', ningxia: 'Ningxia',
    qinghai: 'Qinghai', 'shaanxi-excluding-yulin': 'Shaanxi (excl. Yulin)', 'shaanxi-yulin': 'Shaanxi Yulin', shandong: 'Shandong', shanghai: 'Shanghai',
    shanxi: 'Shanxi', 'shenshan-cooperation-zone': 'Shenzhen-Shanwei zone', sichuan: 'Sichuan', tianjin: 'Tianjin', xinjiang: 'Xinjiang',
    yunnan: 'Yunnan', zhejiang: 'Zhejiang'};
  const T_SHORT = {'guangdong-east-west-wings': 'GD wings', 'guangdong-huizhou': 'Huizhou', 'guangdong-jiangmen': 'Jiangmen', 'guangdong-north-mountains': 'GD north',
    'guangdong-prd-5-cities': 'GD PRD 5', 'guangdong-prd-6-cities': 'GD PRD 6', 'hebei-jibei': 'Jibei', 'hebei-south': 'S. Hebei', 'mengdong-grid': 'Mengdong',
    'mengxi-grid': 'Mengxi', 'shaanxi-excluding-yulin': 'Shaanxi', 'shaanxi-yulin': 'Yulin', 'shenshan-cooperation-zone': 'Shenshan'};
  function ink(hex) { const n = parseInt(hex.slice(1), 16), c = [n >> 16, (n >> 8) & 255, n & 255].map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }); return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2] > 0.3 ? '#0f1722' : '#ffffff'; }
  const T_PER = {T: 'Super-peak', P: 'Peak', N: 'Flat', V: 'Valley', D: 'Deep valley', '?': 'Not stated'};
  const T_VOLT = [['13', '<1 kV'], ['19', '1–10(20) kV'], ['15', '35 kV'], ['16', '110 kV'], ['17', '≥220 kV']];
  const T_GRID = {'国家电网': 'State Grid', '中国南方电网': 'China Southern Grid', '南方电网': 'China Southern Grid', '内蒙古电力集团': 'Inner Mongolia Power', '内蒙古电力': 'Inner Mongolia Power'};
  const tGrid = g => T_GRID[g] || g || '';
  const tName = r => T_NAMES[r] || (ST.TAR.regions[r] || {}).name || r;
  const tCn = r => (ST.TAR.regions[r] || {}).name || '';
  const tCities = r => { const c = (ST.TAR.regions[r] || {}).cities; return Array.isArray(c) ? c : []; };
  // a voltage choice also matches the region's equivalent level (10 kV or 1-10 kV for 1-10(20) kV; 35-110 kV for 35 or
  // 110 kV; 66 kV in the north-east; 220 (330) kV in the north-west); the first one the region has is used
  const T_VEQ = {'13': [['13', '']],
    '19': [['19', ''], ['20', '1–10 kV'], ['14', '10 kV'], ['52', '10 kV, high-side metering'], ['60', '20 kV']],
    '15': [['15', ''], ['49', '35 to below 110 kV'], ['32', '35 to below 110 kV'], ['21', '35–110 kV'], ['37', '66 kV'], ['29', '35 kV and above']],
    '16': [['16', ''], ['36', '110 (66) kV'], ['50', '110 to below 220 kV'], ['31', '110 to below 220 kV'], ['40', '110–220 kV'], ['21', '35–110 kV'], ['37', '66 kV'], ['22', '110 kV and above']],
    '17': [['17', ''], ['34', '220 (330) kV'], ['33', '220 kV'], ['61', '220 (330) kV and above']]};
  // industrial & commercial where the region has it; where it splits, large industrial (energydc's usage 10) or general
  // commercial (9)
  function tKey(R, cust, cost, volt) {
    for (const [v, vNote] of T_VEQ[volt] || [[volt, '']]) {
      const base = cost + '-' + v;
      if (R[base]) return [base, vNote];
      const alt = (cust === 'ind' ? '10:' : '9:') + base;
      if (R[alt]) return [alt, [cust === 'ind' ? 'large industrial' : 'general commercial', vNote].filter(Boolean).join(', ')];
    }
    return [null, ''];
  }
  function tCalc(ym, r) {
    const M = (ST.TAR.months[ym] || {})[r]; if (!M) return null;
    const [key, cat] = tKey(M, S.tCust, S.tCost, S.tVolt); if (!key) return null;
    const list = M[key], y = +ym.slice(0, 4), mo = +ym.slice(5, 7), N = new Date(y, mo, 0).getDate();
    const hrs = S.tHours.map((on, h) => on ? h : -1).filter(h => h >= 0), nh = hrs.length;
    const byDay = new Map(); list.forEach(s => s.days.forEach(d => byDay.set(d, s)));
    const wk = d => { const w = parseISO(d).getDay(); return w === 0 || w === 6 ? 'we' : 'wd'; };
    const typical = {};   // most-used schedule per day type, for days not collected
    for (const t of ['wd', 'we']) { let best = null, bn = 0; list.forEach(s => { const n = s.days.filter(d => wk(d) === t).length; if (n > bn) { bn = n; best = s; } }); typical[t] = best; }
    const hourPrice = (s, h) => { const q = s.q.slice(h * 4, h * 4 + 4).split('').map(c => s.pr[c]); return q.some(v => v === undefined || v === null) ? null : q.reduce((a, b) => a + b, 0) / 4; };
    let eSum = 0, nDays = 0, est = 0;
    for (let k = 1; k <= N; k++) {
      const d = ym + '-' + String(k).padStart(2, '0'), t = wk(d);
      if (S.tDays === 'wd' && t === 'we') continue;
      let s = byDay.get(d); if (!s) { s = typical[t] || typical.wd || typical.we || list[0]; est++; }
      const ps = hrs.map(h => hourPrice(s, h)); if (ps.some(v => v === null)) continue;
      eSum += ps.reduce((a, b) => a + b, 0) / nh; nDays++;
    }
    if (!nDays) return null;
    const energy = eSum / nDays, s0 = typical.wd || list[0], kwh = nh * nDays;
    let basic = 0, which = '';
    if (S.tCost === '12') {
      const dem = s0.dem !== null && s0.dem !== undefined ? s0.dem / kwh : null, cap = s0.cap !== null && s0.cap !== undefined ? s0.cap * S.tKva / kwh : null;
      if (S.tBasic === 'dem') { basic = dem; which = 'demand'; }
      else if (S.tBasic === 'cap') { basic = cap; which = 'capacity'; }
      else if (dem !== null && (cap === null || dem <= cap)) { basic = dem; which = 'demand'; } else { basic = cap; which = 'capacity'; }
    }
    const pv = Object.values(s0.pr).filter(v => v !== null), spread = pv.length ? Math.max(...pv) - Math.min(...pv) : null;
    return {energy, basic, which, total: basic === null ? null : energy + basic, spread, cat, est, collected: N - est,
      hours: Array.from({length: 24}, (_, h) => hourPrice(s0, h)), per: Array.from({length: 24}, (_, h) => s0.q[h * 4]), dem: s0.dem, cap: s0.cap};
  }
  function rateOf(ym) {   // ECB CNY per EUR, month average; the latest month before it when not out yet
    const M = (ST.FX && ST.FX.months) || {}, ks = Object.keys(M).sort();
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
    let step = niceStep((hi - lo) || 1, 7), b0 = Math.floor(lo / step) * step, nb = Math.ceil((hi - b0) / step) || 1;
    if (nb > 9) { step = niceStep((hi - lo) || 1, 5); b0 = Math.floor(lo / step) * step; nb = Math.ceil((hi - b0) / step) || 1; }
    nb = Math.max(1, Math.min(9, nb));
    const ramp = Array.from({length: nb}, (_, k) => RAMP9[(nb === 1 ? 5 : 1 + Math.floor(k * 8 / (nb - 1) + 0.5)) - 1]);
    return {ramp, b0, step, nb, bucket: v => Math.max(0, Math.min(nb - 1, Math.floor((v - b0) / step)))};
  }

  function render() {
    if (!ROOT) return;
    load('tar', 'data/cn_tariffs.json', j => { ST.TAR = j; });
    load('fx', 'data/cn_fx.json', j => { ST.FX = j; });
    load('map', 'data/cn_map.json', j => { ST.MAP = j; });
    if (ST.tar !== 'ok') { ROOT.innerHTML = '<section class="panel"><h2>China tariffs</h2><p class="mo-sum">' + (ST.tar === 'none' ? 'The tariff data couldn\'t be loaded.' : 'Loading…') + '</p></section>'; return; }
    const TD = ST.TAR, months = Object.keys(TD.months || {}).sort();
    if (!months.length) { ROOT.innerHTML = '<section class="panel"><h2>China tariffs</h2><p class="mo-sum">No tariffs collected yet.</p></section>'; return; }
    if (!S.tMonth || !months.includes(S.tMonth)) S.tMonth = months[months.length - 1];
    if (!Array.isArray(S.tHours) || S.tHours.length !== 24) S.tHours = T_PRESETS.all.slice();
    const regions = Object.keys(T_NAMES).filter(r => Object.values(TD.months).some(m => m[r]));
    if (!Array.isArray(S.tSel)) S.tSel = [];
    S.tSel = S.tSel.filter(r => regions.includes(r));
    const ym = S.tMonth, rate = rateOf(ym), eur = S.unit === 'eur' && !!rate;
    const cv = v => v === null || v === undefined ? null : eur ? v * 1000 / rate : v;   // CNY/kWh -> €/MWh
    const U = eur ? '€/MWh' : 'CNY/kWh', f = v => v === null || v === undefined || !isFinite(v) ? '–' : eur ? '€' + v.toFixed(1) : v.toFixed(4);
    const calc = new Map(regions.map(r => [r, tCalc(ym, r)]));
    const rows = regions.map(r => ({r, c: calc.get(r)})).filter(o => o.c && o.c.total !== null).sort((a, b) => a.c.total - b.c.total);
    const rank = new Map(rows.map((o, i) => [o.r, i + 1]));
    const nh = S.tHours.filter(Boolean).length, util = nh / 24 * (S.tDays === 'wd' ? 5 / 7 : 1);
    const seg = (k, opts) => `<div class="seg seg-sm" role="group">${opts.map(([v, l]) => `<button type="button" data-cn-seg="${k}:${v}" aria-pressed="${S[k] === v}">${l}</button>`).join('')}</div>`;
    const hourBtns = S.tHours.map((on, h) => `<button type="button" class="t-hr" data-cn-hour="${h}" aria-pressed="${on}" title="${String(h).padStart(2, '0')}:00–${String(h + 1).padStart(2, '0')}:00">${h}</button>`).join('');
    const regLabel = r => `${esc(tName(r))} <span class="cn-zh">${esc(tCn(r))}</span>`;
    const cityTip = r => { const c = tCities(r); return c.length ? `${tCn(r)}: ${c.join('、')}` : tCn(r); };
    ROOT.innerHTML = `
      <section class="panel"><div class="lb-head"><div><h2 style="margin-bottom:4px">China tariffs <span class="cn-zh" style="font-size:.7em">工商业分时电价</span></h2>
        <p class="ph-sub">Time-of-use electricity tariffs for business customers in every Chinese region, as the grid companies charge customers who buy through them (agency purchase): an energy price by hour plus, for two-part tariffs, a monthly demand or capacity charge. Pick when the plant runs; the all-in price assumes a constant 1 kW load in those hours. Regulated tariffs, not spot prices.</p></div>
        <button class="btn dl" type="button" data-dl="cn_tar">Download CSV</button></div>
        <div class="t-ctrl">
          <div class="seg seg-sm" role="group"><button type="button" data-cn-seg="unit:eur" aria-pressed="${S.unit === 'eur'}">€/MWh</button><button type="button" data-cn-seg="unit:loc" aria-pressed="${S.unit !== 'eur'}">CNY/kWh</button></div>
          <label>Month <select id="cn-month">${months.map(m => `<option value="${m}" ${m === ym ? 'selected' : ''}>${esc(ymLabel(m))}</option>`).join('')}</select></label>
          ${seg('tCust', [['ind', 'Industrial'], ['com', 'Commercial']])}
          ${seg('tCost', [['12', 'Two-part'], ['11', 'Single-part']])}
          <label>Voltage <select id="cn-volt">${T_VOLT.map(([v, l]) => `<option value="${v}" ${v === S.tVolt ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
          ${S.tCost === '12' ? seg('tBasic', [['dem', 'Demand charge'], ['cap', 'Capacity charge'], ['min', 'Cheaper of the two']]) : ''}
          ${S.tCost === '12' && S.tBasic !== 'dem' ? `<label>kVA per kW <input id="cn-kva" type="number" min="0.5" max="5" step="0.05" value="${S.tKva}" style="width:64px"></label>` : ''}
          ${seg('tDays', [['all', 'Every day'], ['wd', 'Mon–Fri']])}
        </div>
        <div class="t-hours"><span class="t-hl">Operating hours</span>${hourBtns}
          <span class="seg seg-sm">${[['all', '24 h'], ['work', '08–20'], ['day', '08–18'], ['night', '22–06']].map(([k, l]) => `<button type="button" data-cn-hours="${k}">${l}</button>`).join('')}</span>
          <span class="t-util">${nh} h a day${S.tDays === 'wd' ? ', Mon–Fri' : ''} · utilisation ${(util * 100).toFixed(0)}%</span></div>
        <p class="mo-sum" id="cn-sum"></p>
        <div class="cn-mapwrap" id="cn-map"></div>
        <p class="status-line" role="status">${esc(ST.msg || '')}</p>
      </section>
      <section class="panel"><div class="t-grid"><div><h3 class="ph-h3">Hourly energy price, ${esc(U)}</h3><div id="cn-prof"></div><div class="ph-legend" id="cn-prof-key" style="margin-top:4px"></div></div>
          <div><h3 class="ph-h3">All-in price by month, ${esc(U)}</h3><div class="chart-wrap" id="cn-hist"></div></div></div></section>
      <section class="panel"><div class="lb-head"><h2 style="margin:0">All regions, ${esc(ymLabel(ym))}</h2></div>
        <p class="hint" style="margin:0 0 6px">Click a row or a region on the map to add it to the charts (up to 6). Cheapest first; hover a region's name for the cities it covers.</p>
        <div class="tbl-scroll"><table class="click" id="cn-table"></table></div>
        <p class="map-note" style="max-width:none;margin-left:0" id="cn-note"></p></section>`;
    ST.msg = '';
    const c0 = rows[0], cN = rows[rows.length - 1];
    $('#cn-sum', ROOT).innerHTML = rows.length ? `${rows.length} regions. Cheapest: <b>${regLabel(c0.r)}</b> ${f(cv(c0.c.total))}; most expensive: <b>${regLabel(cN.r)}</b> ${f(cv(cN.c.total))}; median ${f(cv(rows[Math.floor(rows.length / 2)].c.total))}${eur ? '' : ' CNY/kWh'}.` : 'No region has a tariff for this choice.';
    // map
    const MP = ST.MAP;
    if (ST.map === 'ok' && MP && rows.length) {
      const vals = rows.map(o => cv(o.c.total)), sc = scale(vals);
      const pick = u => (u.regions || []).find(r => calc.get(r) && calc.get(r).total !== null);
      let s = `<svg class="cn-map" viewBox="0 0 ${MP.w} ${MP.h - 120}" role="img" aria-label="All-in tariff by region">`;
      for (const u of MP.units) {
        const r = pick(u), c = r && calc.get(r), v = c ? cv(c.total) : null, fill = v === null ? 'var(--surface-2)' : sc.ramp[sc.bucket(v)];
        const why = r ? '' : (u.regions && u.regions.length ? 'no tariff for this choice' : 'not covered by the source');
        const tip = `${u.prov ? u.prov + ' ' : ''}${u.name}${r ? ' · ' + tName(r) + ' ' + tCn(r) + ': ' + f(v) + (eur ? '/MWh' : ' CNY/kWh') + ' · #' + rank.get(r) + ' of ' + rows.length : ' · ' + why}`;
        s += `<path d="${u.d}" fill="${fill}" stroke="#fff" stroke-width=".7"${r ? ` data-cn-region="${r}" class="cn-hit"` : ''}><title>${esc(tip)}</title></path>`;
      }
      for (const u of MP.units) { const r = pick(u); if (r && S.tSel.includes(r)) s += `<path d="${u.d}" fill="none" stroke="var(--ink)" stroke-width="1.6" pointer-events="none"/>`; }
      // labels: each region once, at the centre of its largest shape, only where name and price fit inside it
      const best = new Map();
      for (const u of MP.units) { const r = pick(u); if (r && u.lp && (!best.has(r) || u.lr > best.get(r).lr)) best.set(r, u); }
      const FS = 12.5, tw = t => t.length * FS * 0.56;
      for (const [r, u] of best) {
        const c = calc.get(r), v = cv(c.total), fill = sc.ramp[sc.bucket(v)], nm = T_SHORT[r] || T_NAMES[r] || r, pr = eur ? '€' + v.toFixed(0) : v.toFixed(3);
        const hw = Math.max(tw(nm), tw(pr)) / 2, hh = FS * 1.15;   // the label's half box must fit around the shape's deepest point
        if (Math.hypot(hw, hh) > u.lr * 1.3) continue;
        s += `<g font-size="${FS}" fill="${ink(fill)}" stroke="${fill}" stroke-width="3" stroke-linejoin="round" paint-order="stroke" text-anchor="middle" pointer-events="none">` +
          `<text x="${u.lp[0]}" y="${u.lp[1]}" dy="-.2em" opacity=".85">${esc(nm)}</text><text x="${u.lp[0]}" y="${u.lp[1]}" dy=".95em" font-weight="700">${esc(pr)}</text></g>`;
      }
      for (const m of MP.markers || []) { const c = calc.get(m.slug), v = c && c.total !== null ? cv(c.total) : null;
        s += `<circle cx="${m.x}" cy="${m.y}" r="6" fill="${v === null ? 'var(--surface-2)' : sc.ramp[sc.bucket(v)]}" stroke="var(--ink)" stroke-width="1"${v !== null ? ` data-cn-region="${m.slug}" class="cn-hit"` : ''}><title>${esc(tName(m.slug) + ' ' + m.name + ': ' + (v === null ? 'no tariff for this choice' : f(v) + ' · #' + rank.get(m.slug) + ' of ' + rows.length))}</title></circle>`; }
      const avg = vals.reduce((a, b) => a + b, 0) / vals.length, med = rows.length ? cv(rows[Math.floor(rows.length / 2)].c.total) : null;
      s += '</svg>';
      s += `<div class="ap-chips cn-avg"><div title="Simple average of the ${rows.length} regions with a tariff for this choice, each region counted once"><b>CHINA AVERAGE</b><strong>${f(avg)}</strong><span>${rows.length} regions</span></div>` +
        `<div><b>CHEAPEST</b><strong>${f(vals[0])}</strong><span>${esc(T_SHORT[rows[0].r] || tName(rows[0].r))}</span></div><div><b>MOST EXPENSIVE</b><strong>${f(vals[vals.length - 1])}</strong><span>${esc(T_SHORT[rows[rows.length - 1].r] || tName(rows[rows.length - 1].r))}</span></div></div>`;
      s += '<div class="legend-scale">';
      for (let k = 0; k < sc.nb; k++) { const lo = sc.b0 + k * sc.step, fmt = x => eur ? Math.round(x) : x.toFixed(3); s += `<div class="sw"><i style="background:${sc.ramp[k]}"></i><span>${k === 0 ? (eur ? '€' : '¥') : ''}${k < sc.nb - 1 ? fmt(lo) : fmt(lo) + '–' + fmt(lo + sc.step)}</span></div>`; }
      s += `<div class="sw"><i style="background:var(--surface-2)"></i><span>no tariff</span></div></div>`;
      $('#cn-map', ROOT).innerHTML = s;
    } else $('#cn-map', ROOT).innerHTML = ST.map === 'none' ? '<p class="map-msg">The map couldn\'t be loaded.</p>' : '';
    // table
    $('#cn-table', ROOT).innerHTML = `<thead><tr><th class="num">#</th><th>Region</th><th class="num">All-in</th><th class="num">Energy</th><th class="num">Basic charge</th><th class="num">Peak–valley</th><th class="num">Demand CNY/kW·mo</th><th class="num">Capacity CNY/kVA·mo</th><th>Grid</th><th>Price notice</th><th class="num">Days collected</th></tr></thead><tbody>` +
      rows.map((o, i) => { const c = o.c, on = S.tSel.indexOf(o.r), R = TD.regions[o.r] || {}, dot = on >= 0 ? `<i class="sw" style="background:${color(on)}"></i>` : '';
        return `<tr data-cn-region="${o.r}" aria-selected="${on >= 0}"><td class="num">${i + 1}</td><td title="${esc(cityTip(o.r))}">${dot}${regLabel(o.r)}${c.cat ? ` <span class="hint">(${esc(c.cat)})</span>` : ''}</td>
          <td class="num"><b>${f(cv(c.total))}</b></td><td class="num">${f(cv(c.energy))}</td><td class="num">${S.tCost === '12' ? f(cv(c.basic)) + (S.tBasic === 'min' ? ` <span class="hint">${c.which}</span>` : '') : '–'}</td>
          <td class="num">${f(cv(c.spread))}</td><td class="num">${c.dem ?? '–'}</td><td class="num">${c.cap ?? '–'}</td><td>${esc(tGrid(R.grid))}</td>
          <td>${R.std ? `<a href="https://energydc.cn/policy/${o.r}" target="_blank" rel="noopener">${esc(R.std)}</a>` : ''}</td><td class="num">${c.collected}/${c.collected + c.est}</td></tr>`; }).join('') + '</tbody>';
    // 24-hour profile
    const sel = S.tSel.map((r, k) => ({r, k, c: calc.get(r)})).filter(o => o.c);
    const W = Math.max(320, ($('#cn-prof', ROOT).clientWidth || 560)), H = 230, L = 44, Rm = 8, Tp = 8, B = 26;
    const pv = sel.flatMap(o => o.c.hours.map(cv)).filter(v => v !== null), hi = pv.length ? Math.max(...pv) * 1.08 : 1;
    const x = h => L + h / 24 * (W - L - Rm), y = v => Tp + (hi - v) / hi * (H - Tp - B);
    let svg = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Hourly energy price by region">`;
    S.tHours.forEach((on, h) => { if (on) svg += `<rect x="${x(h)}" y="${Tp}" width="${x(h + 1) - x(h)}" height="${H - Tp - B}" fill="var(--accent-soft)"/>`; });
    for (let k = 0; k <= 4; k++) { const v = hi * k / 4; svg += `<line x1="${L}" x2="${W - Rm}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/><text x="${L - 4}" y="${y(v) + 4}" text-anchor="end" font-size="11" fill="var(--muted)">${eur ? v.toFixed(0) : v.toFixed(2)}</text>`; }
    for (let h = 0; h <= 24; h += 3) svg += `<text x="${x(h)}" y="${H - 8}" text-anchor="middle" font-size="11" fill="var(--muted)">${String(h).padStart(2, '0')}</text>`;
    sel.forEach(o => { let d = ''; o.c.hours.forEach((v, h) => { const vv = cv(v); if (vv === null) return; d += (d ? 'L' : 'M') + x(h).toFixed(1) + ',' + y(vv).toFixed(1) + 'L' + x(h + 1).toFixed(1) + ',' + y(vv).toFixed(1); });
      svg += `<path d="${d}" fill="none" stroke="${color(o.k)}" stroke-width="2"><title>${esc(tName(o.r) + ' ' + tCn(o.r))}</title></path>`; });
    $('#cn-prof', ROOT).innerHTML = sel.length ? svg + '</svg>' : '<p class="map-msg" style="padding:30px 0">Click regions in the table or on the map.</p>';
    $('#cn-prof-key', ROOT).innerHTML = sel.map(o => `<span class="lg" style="padding:4px 10px"><i style="background:${color(o.k)};height:3px;width:14px;border-radius:2px"></i>${regLabel(o.r)}</span>`).join('') +
      (sel[0] ? ' <span class="hint">Shaded: your operating hours. Periods in ' + esc(tName(sel[0].r)) + ': ' + Object.entries(T_PER).filter(([k]) => sel[0].c.per.includes(k)).map(([k, l]) => l + ' ' + sel[0].c.per.filter(p => p === k).length + ' h').join(', ') + '</span>' : '');
    // all-in by month (bars while there is one month)
    if (months.length === 1 && sel.length) {
      const vs = sel.map(o => cv(o.c.total)), mx = Math.max(...vs.filter(v => v !== null), 0.0001);
      $('#cn-hist', ROOT).innerHTML = '<div style="padding:8px 0">' + sel.map((o, i) => `<div style="display:flex;align-items:center;gap:8px;margin:6px 0"><span style="width:170px;font-size:13px">${regLabel(o.r)}</span><span style="flex:1;background:var(--surface-2);border-radius:4px"><span style="display:block;height:18px;border-radius:4px;width:${(vs[i] / mx * 100).toFixed(1)}%;background:${color(o.k)}"></span></span><b style="width:70px;text-align:right;font-size:13px">${f(vs[i])}</b></div>`).join('') +
        `<p class="hint">${esc(ymLabel(months[0]))} only so far; this becomes a month-by-month chart once the next month is collected.</p></div>`;
    } else if (months.length && sel.length) {
      const from = months[0] + '-01', lastM = months[months.length - 1], to = isoLocal(new Date(+lastM.slice(0, 4), +lastM.slice(5, 7), 0)), keep = S.tMonth;
      const series = sel.map(o => ({name: tName(o.r), color: color(o.k), vals: months.map(m => { const c = tCalc(m, o.r), rt = rateOf(m); return c && c.total !== null ? (eur ? (rt ? c.total * 1000 / rt : null) : c.total) : null; })}));
      S.tMonth = keep;
      drawLines($('#cn-hist', ROOT), {from, to, xs: months.map(m => daysBetween(from, m + '-15')), labels: months.map(ymLabel), aria: 'All-in tariff by month', unit: U, zeroBase: true, H: 230,
        series, fmt: v => eur ? '€' + v.toFixed(1) : v.toFixed(4)});
    } else $('#cn-hist', ROOT).innerHTML = '';
    $('#cn-note', ROOT).innerHTML = `All-in = average energy price over your operating hours and days + basic charge ÷ the month's operating kWh (1 kW load: ${nh} h × operating days). Capacity charge uses ${S.tKva} kVA of transformer per kW of load. Industrial = the region's industrial & commercial tariff, or large industrial (大工业) where the region splits it; Commercial = industrial & commercial, or general commercial (一般工商业). Energy prices include the agency purchase price, transmission and distribution, system operation charges and government funds as the grid companies publish them. "Days collected" counts the days of the month read from the source; other days use the tariff of a collected day of the same kind (weekday or weekend). On the map, Guangdong, Inner Mongolia, Hebei and Shaanxi are drawn by city in their tariff areas; Shenzhen and Zhaoqing are not covered by the source; the Shenzhen-Shanwei zone is the dot.${eur ? ` Euro at the ECB's average CNY rate for the month (${rate.toFixed(4)} CNY/€).` : ''} Source: <a href="https://energydc.cn/query" target="_blank" rel="noopener">energydc.cn</a> (智电DC), compiled from provincial price notices and State Grid, Southern Grid and Inner Mongolia Power announcements; collected daily from ${esc(fmtShortDay((TD.collected || [])[0] || ym + '-01'))}. Map: ECharts map data.`;
    DL.cn_tar = {name: 'china-tariffs-' + ym + '-' + S.tCust + '-' + S.tCost + '-' + S.tVolt + '-' + nh + 'h-' + S.tDays,
      header: ['rank', 'region', 'region_cn', 'cities', 'category', 'all_in_' + U.replace(/[^\w]+/g, '_'), 'energy', 'basic_charge', 'basic_type', 'peak_valley_spread', 'demand_cny_kw_month', 'capacity_cny_kva_month', 'grid', 'price_notice', 'days_collected', 'operating_hours', 'days'],
      rows: rows.map((o, i) => { const R = TD.regions[o.r] || {}; return [i + 1, tName(o.r), tCn(o.r), tCities(o.r).join(' '), o.c.cat || 'industrial & commercial', R4(cv(o.c.total)), R4(cv(o.c.energy)), R4(cv(o.c.basic)), o.c.which, R4(cv(o.c.spread)), o.c.dem, o.c.cap, tGrid(R.grid), R.std || '', o.c.collected, S.tHours.map((on, h) => on ? h : null).filter(h => h !== null).join(' '), S.tDays]; })};
  }

  function onClick(e) {
    const t = e.target.closest('[data-cn-seg],[data-cn-hour],[data-cn-hours],[data-cn-region]'); if (!t || !ROOT.contains(t)) return;
    const ds = t.dataset;
    if (ds.cnSeg) { const [k, v] = ds.cnSeg.split(':'); S[k] = v; }
    else if (ds.cnHour !== undefined) { const h = +ds.cnHour; S.tHours[h] = !S.tHours[h]; if (!S.tHours.some(Boolean)) S.tHours[h] = true; }
    else if (ds.cnHours) S.tHours = T_PRESETS[ds.cnHours].slice();
    else if (ds.cnRegion) { const r = ds.cnRegion, i = S.tSel.indexOf(r); if (i >= 0) S.tSel.splice(i, 1); else if (S.tSel.length < 6) S.tSel.push(r); else ST.msg = 'You can compare up to 6 regions. Remove one first.'; }
    save(); render();
  }
  function onChange(e) {
    const t = e.target;
    if (t.id === 'cn-month') S.tMonth = t.value;
    else if (t.id === 'cn-volt') S.tVolt = t.value;
    else if (t.id === 'cn-kva') { const v = parseFloat(t.value); if (v > 0 && v < 10) S.tKva = v; }
    else return;
    save(); render();
  }
  function start(el) {
    if (ROOT !== el) { ROOT = el; el.addEventListener('click', onClick); el.addEventListener('change', onChange); }
    render();
  }
  window.CNT = {start, render};
})();
