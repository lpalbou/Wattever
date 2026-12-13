/* Overview of every evaluation card: one row per configuration, six suites, time and speed.
 * Numbers come from /api/capabilities/overview (cached summaries); a click opens the existing
 * result dashboard. Per-question codes allow common-item means and paired comparisons without
 * downloading any result file. */
(function(root, factory) {
  'use strict';
  const api = factory(root);
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (root) root.WatteverCapabilityOverview = api;
})(typeof window !== 'undefined' ? window : typeof globalThis !== 'undefined' ? globalThis : this, function(root) {
  'use strict';
  const M = root?.WatteverCapabilityMetrics || (typeof require === 'function' ? require('./capability-metrics.js') : null);
  const finite = value => typeof value === 'number' && Number.isFinite(value);
  const esc = value => String(value ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
  const SPEED = [['prefill_5k','Prefill<small>5k</small>','tok/s'],['prefill_80k','Prefill<small>80k</small>','tok/s'],['decode_5k','Decode<small>5k</small>','tok/s'],['decode_80k','Decode<small>80k</small>','tok/s'],['ttft_80k','TTFT<small>80k</small>','s']];
  const noneReasoning = value => !value || value === 'none';

  /* ---------- pure model (tested in Node) ---------- */
  function filterCards(cards, filters) {
    filters = filters || {};
    const terms = String(filters.query || '').toLowerCase().split(/\s+/).filter(Boolean);
    return (cards || []).filter(card => {
      if (filters.machine && card.machine !== filters.machine) return false;
      if (filters.engine && card.engine !== filters.engine) return false;
      if (filters.location === 'local' && card.cloud) return false;
      if (filters.location === 'cloud' && !card.cloud) return false;
      if (filters.reasoning === 'none' && !noneReasoning(card.reasoning)) return false;
      if (filters.reasoning === 'on' && noneReasoning(card.reasoning)) return false;
      if (filters.completeOnly && !card.complete) return false;
      const text = [card.label,card.model,card.quant,card.engine,card.machine,card.reasoning].join(' ').toLowerCase();
      return terms.every(term => text.includes(term));
    });
  }
  // Each suite is scored on the questions every visible, complete card answered, then averaged.
  function commonMeans(cards, suites) {
    const ranked = cards.filter(card => card.complete), counts = {}, means = new Map();
    const positions = {};
    for (const suite of suites) {
      positions[suite.key] = M.commonPositions(ranked.map(card => card.suites[suite.key]?.codes));
      counts[suite.key] = positions[suite.key].length;
    }
    for (const card of ranked) {
      const scores = suites.map(suite => M.scoreOn(card.suites[suite.key]?.codes, positions[suite.key]));
      means.set(card.id, scores.every(finite) ? {mean:scores.reduce((a,b) => a+b,0)/scores.length,
        suites:Object.fromEntries(suites.map((suite,index) => [suite.key,scores[index]]))} : null);
    }
    return {counts,means,positions};
  }
  function sortValue(card, key, common) {
    if (key === 'config') return card.label;
    if (key === 'mean_common') return common.means.get(card.id)?.mean ?? null;
    if (key === 'mean_own') return card.mean;
    if (key === 'time') return card.eval_time_s;
    if (SPEED.some(([name]) => name === key)) return card.speed?.[key] ?? null;
    return card.suites?.[key]?.accuracy ?? null;
  }
  function sortCards(cards, sort, common) {
    const key = sort?.key || 'mean_common', direction = sort?.dir === 'asc' ? 1 : -1;
    const meanSort = key === 'mean_common' || key === 'mean_own';
    return [...cards].sort((a,b) => {
      if (meanSort && a.complete !== b.complete) return a.complete ? -1 : 1;  // k/6 cards always sort last
      const va = sortValue(a,key,common), vb = sortValue(b,key,common);
      if (va === null || va === undefined || vb === null || vb === undefined) return (va === null || va === undefined) - (vb === null || vb === undefined) || a.label.localeCompare(b.label);
      if (typeof va === 'string') return direction*va.localeCompare(vb);
      return direction*(va-vb) || a.label.localeCompare(b.label);
    });
  }
  function groupByModel(cards) {
    const groups = new Map();
    cards.forEach(card => { if (!groups.has(card.model)) groups.set(card.model,[]); groups.get(card.model).push(card); });
    return [...groups].map(([model,members]) => ({model,members}));
  }
  const sameSetup = (a,b) => !!a && !!b && a.machine === b.machine && a.engine === b.engine && a.cloud === b.cloud;
  // Same model at reasoning none on the same machine and engine, else the first ticked card.
  function defaultBaseline(selected) {
    if (!selected.length) return null;
    const first = selected[0];
    return selected.find(card => card.model === first.model && noneReasoning(card.reasoning) && sameSetup(card,first)) || first;
  }
  function compareCards(baseline, candidate, suites) {
    const rows = suites.map(suite => {
      const base = baseline.suites[suite.key], cell = candidate.suites[suite.key];
      if (!base || !cell) return {key:suite.key,title:suite.title,missing:true};
      const comparable = base.suite_id === cell.suite_id;
      const pair = comparable ? M.pairCodes(cell.codes,base.codes) : null;
      const truncation = item => item.scored ? item.truncated/Math.max(1,item.planned || item.scored) : null;
      return {key:suite.key,title:suite.title,comparable,pair,base,cell,
        delta_summary_pp:finite(cell.accuracy) && finite(base.accuracy) ? 100*(cell.accuracy-base.accuracy) : null,
        delta_truncation_pp:finite(truncation(cell)) && finite(truncation(base)) ? 100*(truncation(cell)-truncation(base)) : null,
        time:timeDelta(cell.duration_s,base.duration_s,sameSetup(candidate,baseline))};
    });
    return {rows,total_time:timeDelta(candidate.eval_time_s,baseline.eval_time_s,sameSetup(candidate,baseline))};
  }
  function timeDelta(value, base, comparable) {
    if (!comparable || !finite(value) || !finite(base) || base <= 0) return null;
    return {ratio:value/base,minutes:(value-base)/60};
  }

  /* ---------- formatting ---------- */
  const pct = value => finite(value) ? (100*value).toFixed(1) : '—';
  function duration(seconds) {
    if (!finite(seconds)) return '—';
    if (seconds < 3600) return Math.max(1,Math.round(seconds/60))+' min';
    return (seconds/3600).toFixed(seconds < 36000 ? 1 : 0)+' h';
  }
  const signed = (value, digits=1) => finite(value) ? (value > 0 ? '+' : value < 0 ? '−' : '±')+Math.abs(value).toFixed(digits) : '—';
  const rate = value => !finite(value) ? '—' : value >= 1000 ? Math.round(value).toLocaleString('en-US') : value >= 100 ? Math.round(value) : value.toFixed(1);
  const pValue = value => !finite(value) ? '—' : value < 0.001 ? '&lt;0.001' : value.toFixed(3);
  const shortQuant = value => { const text = String(value || 'unknown'); return text.length > 26 ? text.slice(0,25)+'…' : text; };

  const model = {filterCards,commonMeans,sortCards,groupByModel,defaultBaseline,compareCards,timeDelta,sameSetup,duration};
  if (typeof document === 'undefined' || !root?.document) return model;

  /* ---------- UI ---------- */
  const $ = selector => document.querySelector(selector);
  const state = {data:null,loading:null,filters:{query:'',machine:'',engine:'',location:'',reasoning:'',completeOnly:true},
    sort:{key:'mean_common',dir:'desc'},grouped:false,selected:[],baseline:'',error:null};
  const cards = () => state.data?.cards || [];
  const suites = () => state.data?.suites || [];
  const byId = id => cards().find(card => card.id === id);

  async function load(force=false) {
    if (state.data && !force) return state.data;
    if (state.loading) return state.loading;
    const ui = root.WatteverUI, section = $('#cap-overview');
    const done = ui?.setBusy?.(section,'Reading the evaluation summaries…') || (() => {});
    state.loading = (async () => {
      try { state.data = await ui.api('/api/capabilities/overview'); state.error = null; }
      catch (error) { state.error = error.message || String(error); }
      finally { done(); state.loading = null; }
      return state.data;
    })();
    return state.loading;
  }
  async function activate() {
    if (!$('#cap-overview')) return;
    await load();
    render();
    route();
  }
  function route() {
    const hash = location.hash.slice(1);
    if (state.view === 'classic') return;  // no evaluation cards: the classic explorer handles its own links
    if (hash.startsWith('cap/run/')) return void openRun(decodeURIComponent(hash.slice('cap/run/'.length)),false);
    if (hash === 'cap/compare') return setView('compare',false);
    if (hash === 'cap/models') return void openCard(null,null,false);
    setView(state.view || 'overview',false);
  }
  function options(values, current, label) {
    return `<option value="">${esc(label)}</option>`+[...new Set(values)].sort().map(value => `<option value="${esc(value)}" ${value===current?'selected':''}>${esc(value)}</option>`).join('');
  }
  /* ---------- display helpers ---------- */
  const LEVELS = ['none','minimal','low','medium','high','xhigh','max'];
  function displayName(id) {
    let name = String(id || '').replace(/^[^/]*\//,'').replace(/^.*?--/,'');
    for (let i = 0; i < 3; i++) name = name.replace(/-(mtp|MLX(?:-\d+bit)?|OptiQ-\d+bit|oQ\d(?:\.\d)?e?|\d+bit)$/i,'');
    return name;
  }
  function quantShort(quant) {
    const text = String(quant || '');
    if (!text || /hosted|unknown/i.test(text)) return '';
    const patterns = [/oQ\d(?:\.\d)?e?/, /MXFP4|NVFP4/, /UD-IQ\d_\w+|IQ\d_\w+|Q\d_K_\w+|Q\d_\d/, /OptiQ/];
    for (const pattern of patterns) { const match = text.match(pattern); if (match) return match[0] === 'OptiQ' ? 'OptiQ 4-bit' : match[0]; }
    const mlx = text.match(/MLX (\d)-bit/); if (mlx) return `MLX ${mlx[1]}-bit`;
    return text.split(/[ (,]/)[0];
  }
  const engineShort = engine => String(engine || 'unknown').split(' (')[0];
  const reasoningPill = level => `<span class="ov-pill ov-r-${esc(LEVELS.includes(level) ? level : 'none')}" title="Requested reasoning effort">${noneReasoning(level) ? 'no reasoning' : esc(level)}</span>`;
  function subtitle(card) {
    const quant = quantShort(card.quant);
    return card.cloud ? `Cloud · ${esc(engineShort(card.engine))}` : [quant, card.machine, engineShort(card.engine)].filter(Boolean).map(esc).join(' · ');
  }
  function header(key, title, extra='', cls='') {
    const active = state.sort.key === key, arrow = active ? `<i class="ov-arrow">${state.sort.dir === 'asc' ? '▲' : '▼'}</i>` : '';
    return `<th scope="col" class="${cls} ${active ? 'ov-sorted' : ''}" aria-sort="${active ? (state.sort.dir === 'asc' ? 'ascending' : 'descending') : 'none'}"${extra}><button type="button" class="ov-sort" data-sort="${key}">${title}${arrow}</button></th>`;
  }
  function ranges(visible) {
    const out = {};
    for (const suite of suites()) {
      const values = visible.map(card => card.suites[suite.key]?.accuracy).filter(finite);
      out[suite.key] = values.length ? [Math.min(...values), Math.max(...values)] : [0,1];
    }
    return out;
  }
  function tint(value, range) {
    if (!finite(value)) return '';
    const [low, high] = range, t = high > low ? (value-low)/(high-low) : 1;
    return `--ov-t:${(3+27*t*t).toFixed(0)}%`;
  }
  function suiteCell(card, suite, common, baseline, range) {
    const cell = card.suites[suite.key];
    if (!cell) return '<td class="ov-score ov-missing" title="Not evaluated">·</td>';
    const truncatedShare = cell.planned ? cell.truncated/cell.planned : 0;
    const ci = Array.isArray(cell.ci) && cell.ci.every(finite) ? cell.ci : null;
    const marks = (cell.provisional ? '<sup title="AIME re-scored by blind answer review">†</sup>' : '') +
      (cell.legacy_grading ? '<sup title="LongBench v2 legacy grading">‡</sup>' : '') +
      (cell.status !== 'completed' ? '<sup title="Partial run">p</sup>' : '');
    const tip = [`${suite.title} · ${pct(cell.accuracy)}%`, `${cell.correct}/${cell.scored} correct · ${cell.n_items} questions`,
      ci ? `95% interval ${pct(ci[0])}–${pct(ci[1])}%` : '', `output budget ${finite(cell.max_tokens) ? cell.max_tokens.toLocaleString('en-US') : '?'} tokens`,
      cell.truncated ? `${cell.truncated} answers hit the output limit (${(100*truncatedShare).toFixed(1)}%)` : 'no answer hit the output limit',
      cell.errors ? `${cell.errors} request errors` : '', `took ${duration(cell.duration_s)}`,
      common?.suites && finite(common.suites[suite.key]) ? `on the common questions: ${pct(common.suites[suite.key])}%` : '',
      cell.status !== 'completed' ? 'partial run ('+cell.status+')' : '', 'Click to inspect the questions and answers'].filter(Boolean).join('\n');
    let delta = '', style = tint(cell.accuracy, range);
    if (baseline && baseline.id !== card.id) {
      const base = baseline.suites[suite.key];
      if (base && finite(base.accuracy) && finite(cell.accuracy)) {
        const pair = base.suite_id === cell.suite_id ? M.pairCodes(cell.codes,base.codes) : null;
        const d = pair ? pair.delta_pp : 100*(cell.accuracy-base.accuracy);
        delta = `<span class="ov-delta ${d >= 0 ? 'up' : 'down'} ${pair?.significant ? 'sig' : ''}">${signed(d)}</span>`;
        style = '';
      }
    }
    return `<td class="ov-score ${truncatedShare > 0.02 ? 'ov-trunc' : ''} ${cell.status !== 'completed' ? 'ov-partial-cell' : ''}" style="${style}" title="${esc(tip)}"><button type="button" data-open-run="${esc(cell.run_id)}" data-card="${esc(card.id)}">${pct(cell.accuracy)}${marks}</button>${cell.errors ? '<i class="ov-err" aria-label="request errors"></i>' : ''}${delta}</td>`;
  }
  function timeCell(card, maximum) {
    const total = card.eval_time_s;
    if (!finite(total)) return '<td class="ov-time ov-faint">—</td>';
    const width = maximum > 0 ? Math.max(8,100*Math.log1p(total/60)/Math.log1p(maximum/60)) : 0;
    const parts = suites().map((suite,index) => ({suite,index,seconds:card.suites[suite.key]?.duration_s})).filter(part => finite(part.seconds));
    const tip = ['Evaluation time (sum of request durations)'].concat(parts.map(part => `${part.suite.title}: ${duration(part.seconds)}`)).join('\n');
    return `<td class="ov-time" title="${esc(tip)}"><span>${duration(total)}</span><span class="ov-timebar"><span style="width:${width.toFixed(1)}%">${parts.map(part => `<i class="s${part.index+1}" style="flex:${part.seconds}"></i>`).join('')}</span></span></td>`;
  }
  function speedCells(card) {
    const speed = card.speed || {};
    if (!speed.match || speed.match === 'none') return SPEED.map((_,i) => `<td class="ov-speed ov-faint ${i ? '' : 'ov-first-speed'}" title="${esc(speed.reason || 'No speed benchmark for this configuration')}">—</td>`).join('');
    const tip = [`From ${speed.source_label || speed.source_run_id}`, speed.match === 'model_only' ? 'Engine not recorded on one side (same model and machine).' : 'Same model, machine and engine.',
      speed.cloud ? 'Cloud API: measured from this computer, includes network time. Prefill is not observable through an API.' : ''].filter(Boolean).join('\n');
    return SPEED.map(([key,,unit],i) => { const value = speed.cloud && key.startsWith('prefill') ? null : speed[key];
      return `<td class="ov-speed ${i ? '' : 'ov-first-speed'} ${speed.cloud ? 'ov-cloudspeed' : ''}" title="${esc(tip)}">${finite(value) ? (unit === 's' ? value.toFixed(1) : rate(value)) : '<span class="ov-faint">—</span>'}${speed.match === 'model_only' && finite(value) ? '<sup title="Engine not recorded on one side">≈</sup>' : ''}</td>`; }).join('');
  }
  function configCell(card, rank) {
    return `<td class="ov-rank">${rank ?? ''}</td><th scope="row" class="ov-config"><label class="ov-pick" title="Select for comparison"><input type="checkbox" data-pick="${esc(card.id)}" ${state.selected.includes(card.id) ? 'checked' : ''} aria-label="Select ${esc(card.model)}"></label>
      <div class="ov-name"><div class="ov-line"><b title="${esc(card.model)}">${esc(displayName(card.model))}</b>${reasoningPill(card.reasoning)}${card.id === state.baseline ? '<span class="ov-pill ov-base">baseline</span>' : ''}</div><small title="${esc(card.label)}">${subtitle(card)}</small></div></th>`;
  }
  function meanCell(card, common, baseline, meanRange) {
    const value = common.means.get(card.id)?.mean;
    if (!card.complete || !finite(value)) return `<td class="ov-mean"><span class="ov-faint" title="Only ${card.suite_count} of 6 suites completed: no mean">${card.suite_count}/6</span></td>`;
    const [low,high] = meanRange, width = high > low ? 15+85*(value-low)/(high-low) : 100;
    let delta = '';
    const base = baseline && baseline.id !== card.id ? common.means.get(baseline.id)?.mean : null;
    if (finite(base)) delta = `<span class="ov-delta ${value >= base ? 'up' : 'down'}">${signed(100*(value-base))}</span>`;
    return `<td class="ov-mean" title="${esc(`Mean on the common questions: ${pct(value)}%\nMean on its own questions: ${pct(card.mean)}% ± ${(196*card.mean_se).toFixed(1)}`)}"><b>${pct(value)}</b>${delta}<span class="ov-meanbar"><i style="width:${width.toFixed(0)}%"></i></span></td>`;
  }
  function highlights(visible, common) {
    const ranked = visible.filter(card => card.complete && finite(common.means.get(card.id)?.mean));
    const best = list => list.slice().sort((a,b) => common.means.get(b.id).mean-common.means.get(a.id).mean)[0];
    const local = ranked.filter(card => !card.cloud);
    const top = best(ranked), topLocal = best(local);
    const quick = local.filter(card => finite(card.eval_time_s) && topLocal && common.means.get(card.id).mean >= common.means.get(topLocal.id).mean-0.03)
      .sort((a,b) => a.eval_time_s-b.eval_time_s)[0];
    const fast = local.filter(card => finite(card.speed?.decode_5k)).sort((a,b) => b.speed.decode_5k-a.speed.decode_5k)[0];
    const tile = (label, card, value, note) => card ? `<button type="button" class="ov-tile" data-focus-card="${esc(card.id)}"><span class="ov-tile-label">${label}</span><strong>${value}</strong><span class="ov-tile-model">${esc(displayName(card.model))} ${reasoningPill(card.reasoning)}</span><small>${note}</small></button>` : '';
    return `<div class="ov-tiles">${tile('Best overall',top,top ? pct(common.means.get(top.id).mean) : '',top ? subtitle(top) : '')}
      ${tile('Best local',topLocal,topLocal ? pct(common.means.get(topLocal.id).mean) : '',topLocal ? subtitle(topLocal) : '')}
      ${tile('Quickest near the top',quick,quick ? duration(quick.eval_time_s) : '',quick ? `${pct(common.means.get(quick.id).mean)} mean · within 3 points of the best local` : '')}
      ${tile('Fastest local decode',fast,fast ? `${rate(fast.speed.decode_5k)} <small>tok/s</small>` : '',fast ? `at 5k tokens · ${pct(common.means.get(fast.id).mean)} mean` : '')}</div>`;
  }
  function seg(name, current, choices) {
    return `<div class="ov-seg" role="group">${choices.map(([value,label]) => `<button type="button" data-seg="${name}" data-value="${value}" aria-pressed="${current === value}">${label}</button>`).join('')}</div>`;
  }
  function render() {
    const section = $('#cap-overview');
    if (!section) return;
    // Without evaluation cards (no overview, or only individual results), keep the classic explorer: the
    // library of saved results beside the result dashboard.
    if ((state.error && !state.data) || (state.data && !cards().length)) {
      state.view = 'classic';
      section.hidden = true;
      const tabs = $('#cap-subtabs'), explorer = $('#cap-explorer'), compare = $('#cap-compare');
      if (tabs) tabs.hidden = true;
      if (compare) compare.hidden = true;
      if (explorer) { explorer.hidden = false; explorer.classList.add('ov-browsing'); }
      renderDock();
      return;
    }
    if (!state.data) return;
    if (state.view === 'classic') {  // cards appeared (for example after a refresh)
      state.view = 'overview';
      const tabs = $('#cap-subtabs'); if (tabs) tabs.hidden = false;
      $('#cap-explorer')?.classList.remove('ov-browsing');
      setView('overview',false);
    }
    const visible = filterCards(cards(),state.filters), common = commonMeans(visible,suites()), sorted = sortCards(visible,state.sort,common);
    const baseline = state.baseline ? byId(state.baseline) : null;
    const maximum = Math.max(0,...visible.map(card => card.eval_time_s || 0));
    const scoreRanges = ranges(visible);
    const means = visible.map(card => common.means.get(card.id)?.mean).filter(finite), meanRange = means.length ? [Math.min(...means),Math.max(...means)] : [0,1];
    const counts = suites().map(suite => `${suite.title}: ${common.counts[suite.key]} questions`).join('\n');
    const rankOf = new Map(sortCards(visible,{key:'mean_common',dir:'desc'},common).filter(card => card.complete).map((card,index) => [card.id,index+1]));
    const rowsFor = list => list.map(card => `<tr class="${card.id === state.baseline ? 'ov-baseline' : ''} ${card.complete ? '' : 'ov-partial'} ${state.selected.includes(card.id) ? 'ov-selected' : ''}" data-row="${esc(card.id)}">${configCell(card,rankOf.get(card.id))}${suites().map(suite => suiteCell(card,suite,common.means.get(card.id),baseline,scoreRanges[suite.key])).join('')}${meanCell(card,common,baseline,meanRange)}${timeCell(card,maximum)}${speedCells(card)}</tr>`).join('');
    const columns = 2+suites().length+2+SPEED.length;
    const body = state.grouped ? groupByModel(sorted).map(group => `<tr class="ov-group"><th colspan="${columns}" scope="rowgroup">${esc(displayName(group.model))} <span>${group.members.length} configuration${group.members.length === 1 ? '' : 's'}</span></th></tr>${rowsFor(group.members)}`).join('') : rowsFor(sorted);
    const f = state.filters, all = cards(), n = state.selected.length;
    section.innerHTML = `<header class="ov-head"><div><span class="eyebrow">CAPABILITY LEADERBOARD</span><h3>How every configuration scores</h3><p class="ov-sub">${visible.length} of ${all.length} configurations · six suites · click any score to see its questions and answers</p></div>
      <div class="ov-actions"><span class="ov-hint">Tick rows to compare them</span><button type="button" class="btn-sm ov-icon" data-ov-action="refresh" title="Reload the results" aria-label="Reload the results">↻</button></div></header>
      ${highlights(visible,common)}
      <div class="ov-toolbar"><label class="ov-search"><span aria-hidden="true">⌕</span><input type="search" data-filter="query" placeholder="Search model, quant, engine" value="${esc(f.query)}" aria-label="Search configurations"></label>
      ${seg('location',f.location,[['','All'],['local','Local'],['cloud','Cloud']])}
      ${seg('reasoning',f.reasoning,[['','Any reasoning'],['none','Off'],['on','On']])}
      <select data-filter="machine" aria-label="Machine">${options(all.map(card => card.machine),f.machine,'Every machine')}</select>
      <label class="ov-toggle"><input type="checkbox" data-filter="completeOnly" ${f.completeOnly?'checked':''}><span>Complete only</span></label>
      <label class="ov-toggle"><input type="checkbox" data-ov-group ${state.grouped?'checked':''}><span>Group by model</span></label>
      <select data-ov-baseline aria-label="Baseline" class="ov-baseline-select"><option value="">No baseline</option>${sortCards(all,{key:'config',dir:'asc'},common).map(card => `<option value="${esc(card.id)}" ${card.id===state.baseline?'selected':''}>Δ vs ${esc(displayName(card.model))} · ${esc(noneReasoning(card.reasoning) ? 'no reasoning' : card.reasoning)}${card.cloud ? '' : ' · '+esc(card.machine)}</option>`).join('')}</select></div>
      <div class="ov-wrap table-scroll"><table class="ov-table"><caption class="sr-only">Capability scores, evaluation time and speed per configuration.</caption>
      <colgroup><col class="c-rank"><col class="c-config">${suites().map(() => '<col class="c-score">').join('')}<col class="c-mean"><col class="c-time">${SPEED.map(() => '<col class="c-speed">').join('')}</colgroup>
      <thead><tr class="ov-groups"><th colspan="2"></th><th colspan="${suites().length}" class="ov-gh">Capabilities <small>% correct</small></th><th class="ov-gh ov-gh-mean">Overall</th><th class="ov-gh">Cost</th><th colspan="${SPEED.length}" class="ov-gh ov-first-speed">Speed <small>tokens/s · TTFT in s</small></th></tr>
      <tr><th scope="col" class="ov-rank" title="Rank by mean">#</th>${header('config','Configuration')}${suites().map(suite => header(suite.key,esc(suite.title),'','ov-num')).join('')}${header('mean_common','Mean',` title="${esc('Each suite scored on the questions every visible complete configuration answered, then averaged.\n'+counts)}"`,'ov-num')}${header('time','Eval time','','ov-num')}${SPEED.map(([key,title],i) => header(key,title,'','ov-num'+(i ? '' : ' ov-first-speed'))).join('')}</tr></thead>
      <tbody>${body || `<tr><td colspan="${columns}" class="ov-empty">No configuration matches these filters.</td></tr>`}</tbody></table></div>
      ${f.completeOnly && all.length > visible.length && filterCards(all,{...f,completeOnly:false}).length > visible.length ? `<button type="button" class="ov-more" data-ov-action="show-incomplete">Show ${filterCards(all,{...f,completeOnly:false}).length-visible.length} incomplete configurations (fewer than six suites)</button>` : ''}
      <div class="ov-legend"><span class="ov-scale"><i></i>lower → higher score in each column</span><span><i class="ov-key-trunc"></i>some answers hit the output limit</span><span><i class="ov-key-err"></i>request errors</span><span>† AIME re-scored by review</span><span>‡ LongBench legacy grading</span><span>k/6 incomplete, not ranked</span>
      <details><summary>How to read this</summary><p>Scores are the share of questions answered correctly, on each configuration's own questions; hover a score for its sample size, 95% interval, output budget and time. <b>Mean</b> re-scores every suite on the questions all visible complete configurations share (${esc(suites().map(suite => `${suite.title} ${common.counts[suite.key]}`).join(', '))}), so rows are compared on identical questions. <b>Eval time</b> is the sum of request durations; its bar splits it by suite. <b>Speed</b> comes from the speed benchmark of the same model, machine and engine; cloud speed is measured from this computer and includes network time. Pick a baseline to see every cell as a difference; bold differences are statistically significant on paired questions.</p></details></div>
`;
    renderSubtabs();
    renderDock();
    if (state.view === 'compare') renderComparison();
  }
  function renderComparison() {
    const target = $('#cap-compare');
    if (!target) return;
    const chosen = state.selected.map(byId).filter(Boolean);
    if (chosen.length < 2) {
      target.innerHTML = `<div class="ov-empty-page"><span class="eyebrow">COMPARE</span><h3>Pick the configurations to compare</h3><p>Tick two or more rows in the Overview, for example the same model at different reasoning levels or quantizations. They are compared suite by suite on the questions they share, with eval time.</p>${chosen.length ? `<p class="ov-sub">${chosen.length} selected so far: ${chosen.map(card => esc(displayName(card.model))+' '+reasoningPill(card.reasoning)).join(', ')}</p>` : ''}<button type="button" class="ov-primary ov-dock-go" data-subtab="overview">Go to the overview</button></div>`;
      return;
    }
    const baseline = (state.baseline && chosen.find(card => card.id === state.baseline)) || defaultBaseline(chosen);
    const blocks = chosen.filter(card => card.id !== baseline.id).map(card => {
      const result = compareCards(baseline,card,suites());
      const extreme = Math.max(0,...result.rows.filter(row => !row.missing).map(row => Math.max(Math.abs(row.pair?.ci_pp?.[0] ?? 0),Math.abs(row.pair?.ci_pp?.[1] ?? 0),Math.abs(row.pair?.delta_pp ?? row.delta_summary_pp ?? 0))));
      const scale = Math.max(10,Math.ceil(extreme/10)*10);
      const rows = result.rows.map(row => {
        if (row.missing) return `<div class="ov-cmp-row ov-faint"><span class="ov-cmp-suite">${esc(row.title)}</span><span class="ov-cmp-na">not run by both</span></div>`;
        const pair = row.pair, d = pair ? pair.delta_pp : row.delta_summary_pp;
        const clamp = v => Math.max(-scale,Math.min(scale,v)), pos = v => 50+50*clamp(v)/scale;
        const lo = pair?.ci_pp?.[0], hi = pair?.ci_pp?.[1];
        const bar = finite(d) ? `<span class="ov-div"><i class="ov-zero"></i>${finite(lo) && finite(hi) ? `<i class="ov-ci" style="left:${pos(lo).toFixed(1)}%;width:${(pos(hi)-pos(lo)).toFixed(1)}%"></i>` : ''}<i class="ov-dot ${d >= 0 ? 'up' : 'down'} ${pair?.significant ? 'sig' : ''}" style="left:${pos(d).toFixed(1)}%"></i></span>` : '';
        const verdict = !pair ? 'not paired (different suite versions)' : pair.significant ? (d > 0 ? 'better' : 'worse') : 'no detectable change';
        const time = row.time ? `${row.time.ratio.toFixed(1)}× time` : '';
        return `<div class="ov-cmp-row"><span class="ov-cmp-suite">${esc(row.title)}</span>${bar}<span class="ov-cmp-num ${pair?.significant ? (d > 0 ? 'up' : 'down') : ''}"><b>${signed(d)}</b> pts</span>
          <span class="ov-cmp-meta">${verdict}${pair ? ` · ${pair.n} shared questions · <span class="up">+${pair.gained}</span> gained <span class="down">−${pair.lost}</span> lost` : ''}${finite(row.delta_truncation_pp) && Math.abs(row.delta_truncation_pp) >= 0.5 ? ` · output limit ${signed(row.delta_truncation_pp)} pts` : ''}${time ? ' · '+time : ''}</span>
          <button type="button" class="cap-link-button" data-ov-pair="${esc(row.cell.run_id)}" data-ov-base="${esc(row.base.run_id)}">Questions →</button></div>`;
      }).join('');
      const tt = result.total_time;
      return `<article class="ov-cmp-card"><header><div><b>${esc(displayName(card.model))}</b> ${reasoningPill(card.reasoning)} <small>${subtitle(card)}</small></div>${tt ? `<span class="ov-cmp-time">${tt.ratio.toFixed(1)}× the baseline's eval time <small>(${signed(tt.minutes,0)} min)</small></span>` : '<span class="ov-cmp-time ov-faint">time not comparable (different setup)</span>'}</header>
        <div class="ov-cmp-axis"><span></span><span>−${scale}</span><span>0</span><span>+${scale} pts</span></div>${rows}</article>`;
    }).join('');
    target.innerHTML = `<section class="ov-compare"><header class="ov-head"><div><span class="eyebrow">COMPARISON</span><h3>Against ${esc(displayName(baseline.model))} ${reasoningPill(baseline.reasoning)}</h3><p class="ov-sub">${subtitle(baseline)} · each suite is compared on the questions both answered; the line is the 95% interval, a filled dot is a significant change</p></div><div class="ov-modal-tools"><label>Baseline <select data-ov-compare-baseline>${chosen.map(card => `<option value="${esc(card.id)}" ${card.id === baseline.id ? 'selected' : ''}>${esc(displayName(card.model))} · ${esc(noneReasoning(card.reasoning) ? 'no reasoning' : card.reasoning)}</option>`).join('')}</select></label><button type="button" class="btn-sm" data-subtab="overview">Edit the selection</button></div></header>
      ${snapshot(chosen,baseline)}${blocks}</section>`;
  }

  function renderDock() {
    let dock = document.getElementById('ov-dock');
    if (!dock) {
      dock = document.createElement('div');
      dock.id = 'ov-dock'; dock.className = 'ov-dock'; dock.hidden = true;
      (document.getElementById('panel-capabilities') || document.body).appendChild(dock);
      dock.addEventListener('click', onClick);
    }
    const chosen = state.selected.map(byId).filter(Boolean);
    const visible = chosen.length && (state.view || 'overview') === 'overview';
    dock.hidden = !visible;
    if (!visible) return;
    dock.innerHTML = `<div class="ov-dock-inner"><span class="ov-dock-count">${chosen.length} selected</span><div class="ov-dock-chips">${chosen.map(card => `<span class="ov-chip">${esc(displayName(card.model))} ${reasoningPill(card.reasoning)}<button type="button" data-unpick="${esc(card.id)}" aria-label="Remove ${esc(card.model)}">×</button></span>`).join('')}</div>
      <button type="button" class="btn-sm" data-ov-action="clear">Clear</button><button type="button" class="ov-primary ov-dock-go" data-ov-action="compare" ${chosen.length < 2 ? 'disabled' : ''}>${chosen.length < 2 ? 'Select one more to compare' : `Compare ${chosen.length} →`}</button></div>`;
  }
  // Side-by-side scores of the chosen configurations, best per suite highlighted.
  function snapshot(chosen, baseline) {
    const order = [baseline, ...chosen.filter(card => card.id !== baseline.id)];
    const common = commonMeans(order, suites());
    const rows = suites().map(suite => {
      const values = order.map(card => card.suites[suite.key]?.accuracy);
      const best = Math.max(...values.filter(finite));
      return `<tr><th scope="row">${esc(suite.title)}</th>${order.map((card,i) => { const v = values[i];
        return `<td class="${finite(v) && v === best && order.length > 1 ? 'ov-best' : ''}">${finite(v) ? pct(v) : '—'}<small>${duration(card.suites[suite.key]?.duration_s)}</small></td>`; }).join('')}</tr>`;
    }).join('');
    const means = order.map(card => common.means.get(card.id)?.mean), bestMean = Math.max(...means.filter(finite));
    const times = order.map(card => card.eval_time_s);
    return `<div class="ov-snap-wrap table-scroll"><table class="ov-snap"><thead><tr><th></th>${order.map((card,i) => `<th scope="col"><b>${esc(displayName(card.model))}</b> ${reasoningPill(card.reasoning)}${i === 0 ? '<span class="ov-pill ov-base">baseline</span>' : ''}<small>${subtitle(card)}</small></th>`).join('')}</tr></thead>
      <tbody>${rows}<tr class="ov-snap-mean"><th scope="row">Mean <small>common questions</small></th>${means.map(v => `<td class="${finite(v) && v === bestMean ? 'ov-best' : ''}">${finite(v) ? pct(v) : '—'}</td>`).join('')}</tr>
      <tr class="ov-snap-time"><th scope="row">Eval time</th>${times.map((v,i) => `<td>${duration(v)}${i && finite(v) && finite(times[0]) && sameSetup(order[i],order[0]) ? `<small>${(v/times[0]).toFixed(1)}× baseline</small>` : ''}</td>`).join('')}</tr>
      <tr><th scope="row">Decode 5k</th>${order.map(card => `<td>${finite(card.speed?.decode_5k) ? rate(card.speed.decode_5k)+' <small>tok/s</small>' : '—'}</td>`).join('')}</tr></tbody></table></div>
      <h4 class="ov-modal-h">What changed against the baseline, suite by suite</h4>`;
  }
  // The tab bar is sticky, so its own position is not its place in the page: anchor on the visible view instead.
  function scrollToView() {
    const view = [$('#cap-overview'),$('#cap-explorer'),$('#cap-compare')].find(node => node && !node.hidden);
    const bar = $('#cap-subtabs');
    if (!view || !root.scrollTo) return;
    const offset = 82 + (bar ? bar.offsetHeight + 16 : 0);
    root.scrollTo({top: Math.max(0, view.getBoundingClientRect().top + root.scrollY - offset)});
  }
  const VIEWS = [['overview','Overview'],['model','Models'],['compare','Compare']];
  function renderSubtabs() {
    const nav = $('#cap-subtabs');
    if (!nav) return;
    const card = state.modelCard ? byId(state.modelCard) : null, n = state.selected.length;
    nav.innerHTML = VIEWS.map(([key,label]) => {
      const extra = key === 'model' && card ? `<small>${esc(displayName(card.model))} · ${esc(noneReasoning(card.reasoning) ? 'no reasoning' : card.reasoning)}</small>`
        : key === 'compare' && n ? `<span class="ov-count">${n}</span>` : key === 'overview' && state.data ? `<span class="ov-count ov-count-muted">${cards().length}</span>` : '';
      return `<button type="button" role="tab" data-subtab="${key}" aria-selected="${(state.view || 'overview') === key}">${label}${extra}</button>`;
    }).join('');
  }
  function setView(view, push=true) {
    state.view = view;
    const overview = $('#cap-overview'), explorer = $('#cap-explorer'), compare = $('#cap-compare');
    if (overview) overview.hidden = view !== 'overview';
    if (explorer) explorer.hidden = view !== 'model';
    if (compare) compare.hidden = view !== 'compare';
    if (view === 'compare') renderComparison();
    renderSubtabs();
    renderDock();
    if (push) history.replaceState(null,'',view === 'compare' ? '#cap/compare' : view === 'model' ? (state.modelRun ? '#cap/run/'+encodeURIComponent(state.modelRun) : '#cap/models') : '#cap/overview');
    if (push) scrollToView();
  }
  function bestCard() {
    const visible = cards().filter(card => card.complete);
    const common = commonMeans(visible,suites());
    return sortCards(visible,{key:'mean_common',dir:'desc'},common)[0] || cards()[0];
  }
  // Models tab: a configuration, then a suite, then the existing question and answer dashboard.
  async function openCard(cardId, suiteKey, push=true) {
    const card = (cardId && byId(cardId)) || (state.modelCard && byId(state.modelCard)) || bestCard();
    if (!card) return setView('model',push);
    const key = (suiteKey && card.suites[suiteKey]) ? suiteKey : (suites().find(item => card.suites[item.key])?.key);
    if (!key) { state.modelCard = card.id; state.modelRun = null; renderModelHeader(card,null); return setView('model',push); }
    return openRun(card.suites[key].run_id, push);
  }
  async function openRun(runId, push=true) {
    const capabilities = root.WatteverCapabilities;
    const card = cards().find(item => Object.values(item.suites).some(cell => cell.run_id === runId));
    state.modelCard = card?.id || state.modelCard; state.modelRun = runId;
    renderModelHeader(card, runId);
    setView('model', push);
    if (capabilities?.open) await capabilities.open(runId);
    scrollToView();  // the dashboard scrolls itself; keep the model header in view
  }
  async function openPair(baseRunId, runId) {
    const capabilities = root.WatteverCapabilities;
    if (!capabilities?.compareRuns) return;
    const card = cards().find(item => Object.values(item.suites).some(cell => cell.run_id === runId));
    state.modelCard = card?.id || state.modelCard; state.modelRun = runId;
    renderModelHeader(card, runId, baseRunId);
    setView('model', true);
    await capabilities.compareRuns([baseRunId,runId],baseRunId);
    scrollToView();
  }
  function renderModelHeader(card, runId, baseRunId) {
    const crumb = $('#cap-breadcrumb');
    if (!crumb) return;
    crumb.hidden = false;
    const sorted = sortCards(cards(),{key:'config',dir:'asc'},{means:new Map()});
    const picker = `<label class="ov-model-pick"><span>Configuration</span><select data-ov-model>${groupByModel(sorted).map(group => `<optgroup label="${esc(displayName(group.model))}">${group.members.map(item => `<option value="${esc(item.id)}" ${item.id === card?.id ? 'selected' : ''}>${esc(displayName(item.model))} · ${esc(noneReasoning(item.reasoning) ? 'no reasoning' : item.reasoning)} · ${esc(item.cloud ? 'cloud' : (quantShort(item.quant) || item.machine))}${item.complete ? '' : ` · ${item.suite_count}/6`}</option>`).join('')}</optgroup>`).join('')}</select></label>`;
    const tabs = card ? suites().map(item => { const cell = card.suites[item.key];
      return cell ? `<button type="button" class="ov-tab" data-open-run="${esc(cell.run_id)}" aria-current="${cell.run_id === runId}">${esc(item.title)} <b>${pct(cell.accuracy)}</b></button>` : `<span class="ov-tab ov-tab-off" title="Not evaluated">${esc(item.title)} <b>—</b></span>`; }).join('') : '';
    const baseCard = baseRunId && cards().find(item => Object.values(item.suites).some(cell => cell.run_id === baseRunId));
    crumb.innerHTML = `<div class="ov-crumb-top">${picker}${card ? `<div class="ov-crumb-name"><b>${esc(displayName(card.model))}</b> ${reasoningPill(card.reasoning)} <small>${subtitle(card)}</small></div>
      <div class="ov-crumb-stats">${card.complete ? `<span>Mean <b>${pct(card.mean)}</b></span>` : `<span>${card.suite_count}/6 suites</span>`}<span>Eval time <b>${duration(card.eval_time_s)}</b></span>${finite(card.speed?.decode_5k) ? `<span>Decode <b>${rate(card.speed.decode_5k)}</b> tok/s</span>` : ''}</div>` : ''}
      <button type="button" class="ov-browse" data-ov-browse>All saved results</button></div>
      ${tabs ? `<div class="ov-tabs" role="tablist" aria-label="Suites">${tabs}</div>` : ''}
      ${baseCard ? `<p class="ov-crumb-note">Question by question against ${esc(displayName(baseCard.model))} ${reasoningPill(baseCard.reasoning)}</p>` : ''}`;
  }
  function back() { setView('overview'); }
  function bind() {
    const section = $('#cap-overview');
    if (!section || section.dataset.bound) return;
    section.dataset.bound = '1';
    section.addEventListener('click', onClick);
    section.addEventListener('change', onChange);
    section.addEventListener('input', onInput);
    $('#cap-breadcrumb')?.addEventListener('click', event => {
      if (event.target.closest?.('[data-ov-browse]')) return void $('#cap-explorer')?.classList.toggle('ov-browsing');
      const tab = event.target.closest?.('[data-open-run]');
      if (tab) openRun(tab.dataset.openRun);
    });
    $('#cap-breadcrumb')?.addEventListener('change', event => {
      if (event.target.hasAttribute('data-ov-model')) {
        const current = state.modelCard && byId(state.modelCard), run = state.modelRun;
        const suiteKey = current && Object.entries(current.suites).find(([,cell]) => cell.run_id === run)?.[0];
        openCard(event.target.value, suiteKey);
      }
    });
    $('#cap-subtabs')?.addEventListener('click', event => {
      const tab = event.target.closest?.('[data-subtab]');
      if (!tab) return;
      if (tab.dataset.subtab === 'model') return void openCard(state.modelCard, null);
      setView(tab.dataset.subtab);
    });
    const comparePage = $('#cap-compare');
    comparePage?.addEventListener('click', onClick);
    comparePage?.addEventListener('change', event => {
      if (event.target.hasAttribute('data-ov-compare-baseline')) { state.baseline = event.target.value; render(); renderComparison(); }
    });
  }
  function onClick(event) {
      const section = $('#cap-overview');
      const target = event.target.closest?.('button,[data-ov-action]');
      if (!target) return;
      if (target.dataset.unpick) { state.selected = state.selected.filter(item => item !== target.dataset.unpick); return render(); }
      if (target.dataset.sort) {
        const key = target.dataset.sort;
        state.sort = state.sort.key === key ? {key,dir:state.sort.dir === 'asc' ? 'desc' : 'asc'} : {key,dir:key === 'config' || key === 'time' || key === 'ttft_80k' ? 'asc' : 'desc'};
        return render();
      }
      if (target.dataset.openRun) return void openRun(target.dataset.openRun);
      if (target.dataset.ovPair) return void openPair(target.dataset.ovBase,target.dataset.ovPair);
      const action = target.dataset.ovAction;
      if (target.dataset.subtab) return setView(target.dataset.subtab);
      if (action === 'compare') return setView('compare');
      if (action === 'clear') { state.selected = []; render(); return; }
      if (action === 'refresh') { load(true).then(render); return; }
      if (action === 'show-incomplete') { state.filters.completeOnly = false; return render(); }
      if (target.dataset.seg) { state.filters[target.dataset.seg] = target.dataset.value; return render(); }
      if (target.dataset.focusCard && section) { const row = section.querySelector(`[data-row="${CSS.escape(target.dataset.focusCard)}"]`); row?.scrollIntoView?.({block:'center'}); row?.classList.add('ov-flash'); setTimeout(() => row?.classList.remove('ov-flash'),1600); }
  }
  function onChange(event) {
      const target = event.target;
      if (target.dataset.pick !== undefined) {
        const id = target.dataset.pick;
        state.selected = target.checked ? [...state.selected.filter(item => item !== id),id] : state.selected.filter(item => item !== id);
        return render();
      }
      if (target.dataset.filter) { state.filters[target.dataset.filter] = target.type === 'checkbox' ? target.checked : target.value; return render(); }
      if (target.hasAttribute('data-ov-group')) { state.grouped = target.checked; return render(); }
      if (target.hasAttribute('data-ov-baseline')) { state.baseline = target.value; return render(); }
  }
  function onInput(event) {
      const section = $('#cap-overview');
      if (event.target.dataset.filter !== 'query') return;
      state.filters.query = event.target.value;
      const position = event.target.selectionStart;
      render();
      const input = section.querySelector('[data-filter="query"]');
      input?.focus(); input?.setSelectionRange?.(position,position);
  }
  bind();
  return {...model,activate,render,openRun,openPair,back,state};
});
