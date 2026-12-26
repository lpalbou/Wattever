/* Guided benchmark: choose what to measure, connect a server, pick models, review, start.
 * One evaluation set per model (speed, capabilities or both) runs on the helper's evaluation queue. */
(function(root) {
  'use strict';
  const ui = root.WatteverUI;
  if (!ui || ui.browserMode()) return;
  const $ = selector => document.querySelector(selector);
  const escape = value => String(value ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
  const post = (path, body) => ui.api(path, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
  const STEPS = ['Measure', 'Connect', 'Models', 'Review'];
  const WHAT = {
    speed: {title:'Speed', text:'Prefill and decode speed across prompt lengths, with one query and two queries together. Power is recorded where available.'},
    capabilities: {title:'Capabilities', text:'Six scored suites: instruction following, knowledge, long documents, maths, function calling and hard science.'},
    both: {title:'Speed + capabilities', text:'Both, saved together as one evaluation per model, ready to share as one file.', badge:'Recommended'},
  };
  const PRESETS = [['LM Studio', 'http://127.0.0.1:1234/v1'], ['Ollama', 'http://127.0.0.1:11434/v1'], ['llama.cpp', 'http://127.0.0.1:8080/v1'],
                   ['vLLM', 'http://127.0.0.1:8000/v1'], ['oMLX', 'http://127.0.0.1:8000/v1']];
  const EFFORTS = [['none', 'Off'], ['low', 'Low'], ['medium', 'Medium'], ['high', 'High']];
  const MAX_MODELS = 16;
  const SUITES = {
    'ifeval-v2': {name:'IFEval', subject:'Following instructions', tone:'instructions'},
    'mmlu-pro-direct-balanced1400-v2': {name:'MMLU-Pro', subject:'Knowledge across 14 subjects', tone:'knowledge'},
    'longbench-v2-le64k-v2': {name:'LongBench v2', subject:'Understanding long documents', tone:'documents'},
    'longbench-v2-le64k-v3': {name:'LongBench v2', subject:'Understanding long documents', tone:'documents'},
    'aime-2025-2026-v2': {name:'AIME', subject:'Competition maths', tone:'maths'},
    'bfcl-v4-ast600-v2': {name:'BFCL', subject:'Function calling', tone:'tools'},
    'supergpqa-hard600-v2': {name:'SuperGPQA', subject:'Advanced knowledge', tone:'science'},
  };
  const state = {step:0, what:'both', profile:'quick', effort:'none', provider:'lmstudio', url:'', key:'', local:true,
                 connection:null, models:[], chosen:new Set(), filter:'', label:'', profiles:null, busy:false, error:''};
  let timer = null, activityTimer = null, busy = null;

  const icon = {
    speed:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M4 17a8 8 0 1 1 16 0"/><path d="m12 17 4.5-6"/><circle cx="12" cy="17" r="1.2" fill="currentColor"/></svg>',
    capabilities:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M9 4h6M10 4v5l-5 9a2 2 0 0 0 1.8 3h10.4a2 2 0 0 0 1.8-3l-5-9V4"/><path d="M7.5 15h9"/></svg>',
    both:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="3" y="4" width="8" height="16" rx="2"/><rect x="13" y="4" width="8" height="16" rx="2"/><path d="M6 14l2-3 1.5 2M16 15h2M16 11h2"/></svg>',
    lmstudio:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/></svg>',
    openai:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="12" cy="12" r="8"/><path d="M4 12h16M12 4c2.5 2.5 2.5 13.5 0 16M12 4c-2.5 2.5-2.5 13.5 0 16"/></svg>',
  };

  const includeSpeed = () => state.what !== 'capabilities';
  const includeCaps = () => state.what !== 'speed';
  function speedPlan(name = state.profile) {
    const profile = state.profiles?.[name];
    if (!profile) return null;
    // Older helpers expose only speed_sizes. Describe their actual single-query plan.
    return profile.speed || {sizes:profile.speed_sizes, concurrency_levels:[1], repeats:1, max_tokens:256};
  }
  const concurrencyText = speed => speed.concurrency_levels.length === 1
    ? `${speed.concurrency_levels[0]} ${speed.concurrency_levels[0] === 1 ? 'query' : 'queries'} at a time`
    : `${speed.concurrency_levels.join(' & ')} queries at a time`;
  function plan() {
    const profile = state.profiles?.[state.profile];
    if (!profile) return {steps:[], questions:0, sizes:[], speed:null};
    const steps = includeCaps() ? profile.plans[state.effort === 'none' ? 'none' : 'on'] : [];
    const speed = includeSpeed() ? speedPlan() : null;
    return {steps, questions:steps.reduce((sum, step) => sum + step.questions * (step.repeats || 1), 0), sizes:speed?.sizes || [], speed};
  }
  const suiteTitle = id => SUITES[id]?.name || root.WatteverCapabilityDashboard?.suiteTitle?.({id}) || id;
  const tokens = n => n >= 1000 ? Math.round(n / 1000) + 'k' : String(n);
  function machineName() {
    const env = ui.env?.() || {}, hw = env.hardware || {};
    const inventory = hw.gpus?.length ? hw.gpus : env.gpus?.length ? env.gpus : env.gpu?.name ? [env.gpu] : [];
    const size = bytes => Number.isFinite(bytes) && bytes > 0 ? Number((bytes / 1073741824).toFixed(1)) + ' GiB' : '';
    const groups = new Map();
    for (const card of inventory) {
      // Match sensors by index; two identical cards can have different capacities.
      const index = card.sensor_index ?? card.index;
      const sensor = (env.gpus || []).find(gpu => index != null && gpu.index === index) || {};
      const legacy = inventory.length === 1 ? env.gpu || {} : {};
      const memory = size(card.memory_bytes || (card.vram_total_mb ?? sensor.vram_total_mb ?? legacy.vram_total_mb) * 1048576);
      const shared = (card.memory_architecture || sensor.memory_architecture || legacy.memory_architecture) === 'unified';
      const name = String(card.name || 'GPU').replace(/^NVIDIA (?:GeForce\s+)?/, '');
      const label = name + (memory ? ` (${memory} ${shared ? 'unified memory' : 'VRAM'})` : '');
      groups.set(label, (groups.get(label) || 0) + 1);
    }
    const gpus = [...groups].map(([label, count]) => (count > 1 ? count + ' × ' : '') + label).join(' + ');
    const cpu = String(hw.cpu?.name || env.host?.cpu || '').replace(/\(R\)|\(TM\)/gi, '')
      .replace(/\s+CPU\b/i, '').replace(/\s+@\s+.*$/, '').replace(/\s+/g, ' ').trim();
    const ram = size(hw.memory?.installed_capacity_bytes || hw.system?.memory_bytes || env.host?.ram_gb * 1073741824);
    return [gpus, cpu, ram && ram + ' RAM'].filter(Boolean).join(' · ') || 'This computer';
  }
  function connectionLabel() {
    if (state.provider === 'lmstudio') return 'LM Studio on this computer';
    return state.connection?.endpoint_label || state.url;
  }

  /* ---------- step views ---------- */
  function tile(name, selected, title, text, extra = '') {
    const tone = {speed:'speed', capabilities:'caps', both:'both', lmstudio:'lm', openai:'net'}[name] || '';
    return `<button type="button" class="wiz-tile tone-${tone}" data-pick="${name}" aria-pressed="${selected}"><span class="wiz-tile-icon" aria-hidden="true">${icon[name] || ''}</span><span class="wiz-tile-body"><strong>${escape(title)}</strong><small>${escape(text)}</small>${extra}</span></button>`;
  }
  function viewMeasure() {
    const quick = state.profiles?.quick, full = state.profiles?.full;
    const count = name => {
      const profile = state.profiles?.[name]; if (!profile) return '';
      const steps = profile.plans[state.effort === 'none' ? 'none' : 'on'];
      const n = steps.reduce((sum, step) => sum + step.questions * (step.repeats || 1), 0);
      return [includeCaps() ? n.toLocaleString() + ' scored answers' : '', includeSpeed() ? speedPlan(name).sizes.length + ' prompt lengths' : ''].filter(Boolean).join(' · ');
    };
    const speedDetails = name => {
      const speed = includeSpeed() && speedPlan(name);
      return speed ? `<span class="wiz-profile-speed"><span>${escape(concurrencyText(speed))}</span><b>${speed.repeats} ${speed.repeats === 1 ? 'repeat' : 'repeats'} per case</b></span>` : '';
    };
    return `<h3 class="wiz-q">What do you want to measure?</h3>
      <div class="wiz-tiles three">${Object.entries(WHAT).map(([name, item]) => tile(name, state.what === name, item.title, item.text, item.badge ? `<em class="wiz-badge">${item.badge}</em>` : '')).join('')}</div>
      <h3 class="wiz-q">How thorough?</h3>
      <div class="wiz-seg" role="radiogroup" aria-label="Evaluation depth">
        <button type="button" role="radio" data-profile="quick" aria-checked="${state.profile === 'quick'}"><strong>Quick</strong><small>${escape(count('quick'))}</small>${speedDetails('quick')}<small>${includeCaps() ? escape(quick?.description || '') : 'A shorter speed check across four prompt lengths.'}</small></button>
        <button type="button" role="radio" data-profile="full" aria-checked="${state.profile === 'full'}"><strong>Full</strong><small>${escape(count('full'))}</small>${speedDetails('full')}<small>${includeCaps() ? escape(full?.description || '') : 'A broader speed check across seven prompt lengths.'}</small></button>
      </div>
      ${includeCaps() ? `<h3 class="wiz-q">Reasoning</h3>
      <div class="wiz-pills" role="radiogroup" aria-label="Reasoning effort">${EFFORTS.map(([value, label]) => `<button type="button" role="radio" data-effort="${value}" aria-checked="${state.effort === value}">${label}</button>`).join('')}</div>
      <p class="hint">${state.effort === 'none' ? 'Answers directly. Fastest, and the fairest way to compare models.' : 'The model thinks before answering: larger answer budgets and recommended sampling are used. Expect several times longer runs.'}</p>` : ''}`;
  }
  function viewConnect() {
    const status = state.connection ? `<p class="wiz-ok">✓ Connected · ${escape(connectionLabel())} · ${state.models.length} model${state.models.length === 1 ? '' : 's'}</p>` : '';
    return `<h3 class="wiz-q">Where do your models run?</h3>
      <div class="wiz-tiles two">${tile('lmstudio', state.provider === 'lmstudio', 'LM Studio on this computer', 'Wattever loads each model itself and records context, GPU placement and quantization.')}${tile('openai', state.provider === 'openai', 'OpenAI-compatible server', 'llama.cpp, Ollama, vLLM, oMLX, LM Studio as a server, or a cloud API.')}</div>
      ${state.provider === 'openai' ? `<div class="wiz-form">
        <label for="wiz-url">Server address</label>
        <input id="wiz-url" type="url" placeholder="http://127.0.0.1:8080/v1" value="${escape(state.url)}" autocomplete="off" spellcheck="false">
        <div class="wiz-presets">${PRESETS.map(([name, url]) => `<button type="button" class="chip-btn" data-url="${escape(url)}">${escape(name)}</button>`).join('')}</div>
        <label for="wiz-key">API key <span class="dim">optional</span></label>
        <input id="wiz-key" type="password" autocomplete="off" value="${escape(state.key)}" placeholder="Only if the server asks for one">
        <p class="hint">The key stays in this helper's memory and is never written to results.</p>
        <label class="wiz-check"><input type="checkbox" id="wiz-local" ${state.local ? 'checked' : ''}> The server runs on this computer <span class="dim">— power and hardware are recorded for it</span></label>
      </div>` : ''}
      <div class="wiz-connect-row"><button type="button" class="btn-sm" id="wiz-connect" ${state.busy ? 'disabled' : ''}>${state.busy ? 'Connecting…' : state.connection ? 'Reconnect' : 'Connect'}</button>${status}</div>`;
  }
  function viewModels() {
    const filter = state.filter.toLowerCase();
    const shown = state.models.filter(model => !filter || model.id.toLowerCase().includes(filter));
    return `<h3 class="wiz-q">Which models?</h3>
      <div class="wiz-model-tools"><input id="wiz-filter" type="search" placeholder="Filter ${state.models.length} models" value="${escape(state.filter)}"><span class="dim">${state.chosen.size} selected · up to ${MAX_MODELS}</span></div>
      <ul class="wiz-models" role="listbox" aria-multiselectable="true">${shown.map(model => {
        const on = state.chosen.has(model.id);
        const meta = [model.quantization, model.arch, model.max_context_length ? tokens(model.max_context_length) + ' ctx' : '', model.state].filter(Boolean).join(' · ');
        return `<li><label class="wiz-model${on ? ' on' : ''}"><input type="checkbox" data-model="${escape(model.id)}" ${on ? 'checked' : ''}><span><strong>${escape(model.id)}</strong><small>${escape(meta)}</small></span></label></li>`;
      }).join('') || '<li class="hint">No model matches.</li>'}</ul>
      <p class="hint">Each model gets its own evaluation; they run one after another.</p>`;
  }
  function viewReview() {
    const p = plan(), models = [...state.chosen];
    const speed = p.speed;
    const cases = speed ? speed.sizes.length * speed.concurrency_levels.length * speed.repeats : 0;
    const workload = `${speed ? `<section class="wiz-speed-plan" aria-label="Speed tests per model">
      <header><span class="wiz-plan-icon" aria-hidden="true">${icon.speed}</span><div><h4>Speed & throughput</h4><p>${speed.warmup_target_tokens ? `Includes a separate warm-up at ${escape(speed.warmup_target_tokens)} tokens for each query count.` : 'Response speed and combined throughput across prompt lengths.'}</p></div><span class="wiz-repeat-badge">${speed.repeats} ${speed.repeats === 1 ? 'repeat' : 'repeats'}</span></header>
      <div class="wiz-speed-facts"><span><b>${escape(concurrencyText(speed))}</b></span><span>${cases} measured tests per model</span></div>
      <p class="wiz-contexts">${speed.sizes.map(tokens).join(' → ')} tokens</p>
      <p class="wiz-plan-note">${speed.repeats > 1 ? 'Each case is measured twice. ' : 'Each case is measured once. '}Warm-up first · up to ${speed.max_tokens} output tokens per query.</p>
    </section>` : ''}${p.steps.length ? `<section class="wiz-cap-plan" aria-label="Capability tests per model"><header><h4>Capabilities</h4><span>${p.questions.toLocaleString()} scored answers per model</span></header>
      <div class="wiz-suite-grid">${p.steps.map(step => {
        const suite = SUITES[step.suite_id] || {name:step.suite_name || suiteTitle(step.suite_id), subject:'Capability evaluation', tone:'knowledge'};
        return `<article class="wiz-suite" data-suite-tone="${suite.tone}"><h5>${escape(suite.name)}</h5><p>${escape(suite.subject)}</p><span><b>${step.questions.toLocaleString()}</b> questions${step.repeats > 1 ? ` · ${step.repeats} repeats` : ''}${Number.isFinite(step.max_tokens) ? ` · ${tokens(step.max_tokens)} output tokens` : ''}</span></article>`;
      }).join('')}</div></section>` : ''}`;
    const effort = EFFORTS.find(([value]) => value === state.effort)?.[1] || state.effort;
    return `<h3 class="wiz-q">Ready to start</h3>
      <dl class="wiz-summary">
        <dt>Machine</dt><dd>${escape(machineName())}</dd>
        <dt>Server</dt><dd>${escape(connectionLabel())}</dd>
        <dt>Measure</dt><dd>${escape(WHAT[state.what].title)} · ${escape(state.profiles?.[state.profile]?.title || state.profile)}${includeCaps() ? ' · reasoning ' + escape(effort) : ''}</dd>
        <dt>Models</dt><dd>${models.map(id => `<code>${escape(id)}</code>`).join(' ')}</dd>
      </dl>
      <div class="wiz-workload">${workload}</div>
      <label for="wiz-label">Name this setup <span class="dim">public, shown with the results</span></label>
      <input id="wiz-label" type="text" maxlength="160" value="${escape(state.label)}" placeholder="${escape(defaultLabel())}">
      <p class="hint">Keep this computer awake and the server running. Follow progress on System.${state.profiles?.[state.profile]?.version >= 3 ? ' You can pause there and resume while the helper stays open.' : ''} If you stop the run, open Share to resume unfinished steps.</p>`;
  }
  function defaultLabel() {
    return [machineName(), state.provider === 'lmstudio' ? 'LM Studio' : (state.connection?.endpoint_label || '')].filter(Boolean).join(' · ').slice(0, 160);
  }

  /* ---------- dialog ---------- */
  function canAdvance() {
    if (state.busy || !state.profiles) return false;
    if (state.step === 1) return !!state.connection && state.models.length > 0;
    if (state.step === 2) return state.chosen.size > 0 && state.chosen.size <= MAX_MODELS;
    if (state.step === STEPS.length - 1) return !busy;
    return true;
  }
  function render() {
    const dialog = $('#wizard'); if (!dialog) return;
    dialog.querySelector('.wiz-stepper').innerHTML = STEPS.map((name, index) =>
      `<li class="${index < state.step ? 'done' : index === state.step ? 'current' : ''}"><span>${index < state.step ? '✓' : index + 1}</span>${name}</li>`).join('');
    dialog.querySelector('.wiz-body').innerHTML = [viewMeasure, viewConnect, viewModels, viewReview][state.step]();
    $('#wiz-back').hidden = state.step === 0;
    $('#wiz-back').disabled = state.busy;
    dialog.querySelector('.wiz-body').setAttribute?.('aria-busy', String(state.busy));
    dialog.querySelectorAll('.wiz-body button, .wiz-body input, .wiz-body select').forEach(control => { control.disabled = control.disabled || state.busy; });
    const next = $('#wiz-next');
    next.textContent = state.step === STEPS.length - 1 ? (state.busy ? 'Starting…' : 'Start benchmark') : 'Continue';
    next.disabled = !canAdvance() || state.busy;
    $('#wiz-error').textContent = state.error || (state.step === STEPS.length - 1 && busy ? busyText(busy) + ' Start when it finishes.' : '');
    bind(dialog);
  }
  function bind(dialog) {
    dialog.querySelectorAll('[data-pick]').forEach(button => button.addEventListener('click', () => {
      const name = button.dataset.pick;
      if (WHAT[name]) state.what = name;
      else if (name !== state.provider) { state.provider = name; state.connection = null; state.models = []; state.chosen.clear(); }
      state.error = ''; render();
    }));
    dialog.querySelectorAll('[data-profile]').forEach(button => button.addEventListener('click', () => { state.profile = button.dataset.profile; render(); }));
    dialog.querySelectorAll('[data-effort]').forEach(button => button.addEventListener('click', () => { state.effort = button.dataset.effort; render(); }));
    dialog.querySelectorAll('[data-url]').forEach(button => button.addEventListener('click', () => { state.url = button.dataset.url; state.local = true; state.connection = null; render(); $('#wiz-url')?.focus(); }));
    const url = $('#wiz-url'); if (url) url.addEventListener('input', () => {
      state.url = url.value.trim(); state.connection = null;
      try { const host = new URL(state.url).hostname; state.local = ['localhost', '127.0.0.1', '::1', '[::1]'].includes(host); $('#wiz-local').checked = state.local; } catch (_) { /* typing */ }
      $('#wiz-next').disabled = true;
    });
    const key = $('#wiz-key'); if (key) key.addEventListener('input', () => { state.key = key.value.trim(); state.connection = null; $('#wiz-next').disabled = true; });
    const local = $('#wiz-local'); if (local) local.addEventListener('change', () => { state.local = local.checked; });
    $('#wiz-connect')?.addEventListener('click', connect);
    const filter = $('#wiz-filter'); if (filter) filter.addEventListener('input', () => {
      state.filter = filter.value; const at = filter.selectionStart; render(); const again = $('#wiz-filter'); again.focus(); again.setSelectionRange(at, at);
    });
    dialog.querySelectorAll('[data-model]').forEach(box => box.addEventListener('change', () => {
      if (box.checked) state.chosen.add(box.dataset.model); else state.chosen.delete(box.dataset.model);
      render();
    }));
    const label = $('#wiz-label'); if (label) label.addEventListener('input', () => { state.label = label.value; });
  }
  async function connect() {
    if (state.busy) return;
    state.busy = true; state.error = ''; render();
    const managed = state.provider === 'lmstudio';
    const waiting = root.WatteverLoading?.start($('#wiz-wait'), {
      title: managed ? 'Connecting to LM Studio…' : 'Connecting to your server…',
      detail: managed ? 'Asking the local helper for LM Studio’s model catalog and this computer’s hardware details.' : 'Contacting the server and checking which language models it serves.',
      slow: managed ? 'Still waiting for the helper to return the model catalog and hardware details. These checks can take several seconds.' : 'Still waiting for the server’s model list. The connection is being checked.',
      stalled: managed ? 'This is taking longer than expected. Check that LM Studio is open and its local server is enabled in the Developer tab. This will update when it answers.' : 'This is taking longer than expected. Check the server is running and the address is correct. This will update when it answers.',
    });
    try {
      if (state.provider === 'lmstudio') {
        const env = await ui.api('/api/env?provider=lmstudio');
        const models = (env.models || []).filter(model => model.type !== 'embeddings');
        if (!models.length) throw new Error('LM Studio has no chat models downloaded, or it is not running.');
        const identity = env.endpoint_identity || env.lms?.endpoint_identity || {id:'lmstudio', label:'LM Studio', source:'declared_provider'};
        state.connection = {provider:'lmstudio', endpoint_identity:identity, endpoint_label:identity.label || 'LM Studio', endpoint_inference_local:true};
        state.models = models;
      } else {
        if (!state.url) throw new Error('Enter the server address, for example http://127.0.0.1:8080/v1.');
        const body = {provider:'openai', endpoint_base_url:state.url, ...(state.key ? {endpoint_api_key:state.key} : {})};
        const found = await post('/api/endpoint/check', body);
        const models = (Array.isArray(found) ? found : found.models || found.data || []).filter(model => model.type !== 'embeddings');
        if (!models.length) throw new Error(found.error || 'The server answered but listed no models.');
        const identity = found.endpoint_identity || found.provider?.identity || null;
        state.connection = {...body, endpoint_identity:identity || undefined, endpoint_label:identity?.label || '', endpoint_inference_local:state.local};
        state.models = models;
        if (found.helper_lmstudio) state.error = 'This is the LM Studio on this computer. Choose "LM Studio on this computer" to let Wattever load models with recorded settings.';
      }
      const ids = new Set(state.models.map(model => model.id));
      state.chosen = new Set([...state.chosen].filter(id => ids.has(id)));
    } catch (error) {
      state.connection = null; state.models = []; state.error = 'Connection failed: ' + error.message;
    } finally { waiting?.stop(); state.busy = false; render(); }
  }
  async function start() {
    if (state.busy) return;
    state.busy = true; state.error = ''; render();
    const waiting = root.WatteverLoading?.start($('#wiz-wait'), {
      title:'Preparing your benchmark…', detail:'Validating the selected models and building the evaluation queue.',
      slow:'The helper is still preparing the evaluation queue. Progress will appear on System when it is ready.',
      stalled:'Preparation is taking longer than expected. Keep the helper and model server running while it finishes.',
    });
    try {
      const env = ui.env?.() || {};
      const {models, sizes, concurrency_levels, max_tokens, repeats, label, notes, endpoint_label, provider, ...defaults} = env.defaults || {};
      const body = {...defaults, ...state.connection, endpoint_reasoning_effort:state.effort, profile:state.profile,
                    include_speed:includeSpeed(), include_capabilities:includeCaps(), models:[...state.chosen],
                    label:(state.label.trim() || defaultLabel()).slice(0, 160)};
      const started = await post('/api/evaluations/start', body);
      $('#wizard').close();
      track(started.set_ids || [started.set_id]);
    } catch (error) {
      state.error = error.message;
    } finally { waiting?.stop(); state.busy = false; if ($('#wizard').open) render(); }
  }
  async function open(what) {
    if (state.busy) { if (!$('#wizard').open) $('#wizard').showModal(); return; }
    state.step = 0; state.error = '';
    if (WHAT[what]) state.what = what;
    state.busy = !state.profiles;
    render();
    if (!$('#wizard').open) $('#wizard').showModal();
    if (!state.profiles) {
      const waiting = root.WatteverLoading?.start($('#wiz-wait'), {
        title:'Preparing benchmark options…', detail:'Reading the Quick and Full profiles and their bundled question sets.',
        slow:'Still reading benchmark profiles. The first request can take longer while question sets are validated.',
        stalled:'The helper is taking longer than expected to prepare the profiles. Keep it running; the choices will appear when it answers.',
      });
      try {
        const profiles = (await ui.api('/api/evaluations')).profiles;
        if (!profiles?.quick || !profiles?.full) throw new Error('The helper returned no benchmark profiles. Close and reopen this setup to retry.');
        state.profiles = profiles;
      } catch (error) { state.error = error.message; }
      finally { waiting?.stop(); state.busy = false; }
    }
    render();
  }

  /* ---------- progress on System ---------- */
  function stepState(step) {
    const status = step.status || 'pending';
    return status === 'completed' ? 'done' : status === 'running' ? 'running' : ['error', 'cancelled', 'interrupted'].includes(status) ? 'failed' : 'pending';
  }
  const duration = seconds => {
    const s = Math.max(0, Math.round(seconds));
    const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60;
    return [h ? h + 'h' : '', h || m ? m + 'm' : '', !h ? s % 60 + 's' : ''].filter(Boolean).join(' ');
  };
  const stepUnits = step => step.kind === 'speed'
    ? (step.sizes?.length || 0) * (step.concurrency_levels?.length || 1) * (step.repeats || 1)
    : (step.questions || 0) * (step.repeats || 1);
  const settled = step => ['completed', 'error', 'cancelled', 'interrupted'].includes(step.status);
  const age = timestamp => timestamp ? Math.max(0, (Date.now() - Date.parse(timestamp)) / 1000) : null;
  let oldSetId, observedModelStart, oldSpeedRun;
  async function legacyProgress(status) {
    const set = status.evaluation_set;
    if (!set || !status.running) return;
    const step = status.current_step;
    const slot = status.position ?? 0;
    if (oldSetId !== set.id) {
      oldSetId = set.id; observedModelStart = Date.now(); oldSpeedRun = null;
    }
    const current = set.steps.find(item => item.run_id && item.run_id === step?.run_id);
    let live;
    if (current) {
      try {
        const source = await ui.api(current.kind === 'speed' ? '/api/status' : '/api/capabilities/status');
        if (source.run_id === current.run_id) {
          live = source;
          Object.assign(current, {done:source.live?.done, total:source.live?.total, phase:source.live?.phase});
          status.current_step = current;
        }
      } catch (_) { /* The guided status is still available. */ }
    }
    const total = set.steps.reduce((sum, item) => sum + stepUnits(item), 0);
    const done = set.steps.reduce((sum, item) => sum + (settled(item) ? stepUnits(item) : item.done || 0), 0);
    const speed = set.steps.find(item => item.kind === 'speed' && item.status === 'completed' && item.run_id);
    if (speed && !oldSpeedRun) {
      try { oldSpeedRun = await ui.api('/api/runs/' + encodeURIComponent(speed.run_id)); }
      catch (_) { /* The saved speed result may be unavailable. */ }
    }
    const sample = age(live?.run?.created_at), completed = current?.done || 0;
    const rates = {};
    if (sample > 0 && completed >= (current?.kind === 'speed' ? 1 : 3)) rates[current.kind] = sample / completed;
    const speedElapsed = (Date.parse(oldSpeedRun?.finished_at) - Date.parse(oldSpeedRun?.created_at)) / 1000;
    if (speedElapsed > 0 && stepUnits(speed)) rates.speed = speedElapsed / stepUnits(speed);
    const future = Math.max(0, (status.set_ids?.length || 1) - slot - 1);
    const estimate = (items, count) => {
      let seconds = 0;
      for (const item of items) {
        const units = Math.max(0, count(item));
        if (units && !rates[item.kind]) return null;
        seconds += units * (rates[item.kind] || 0);
      }
      return seconds;
    };
    const modelETA = estimate(set.steps.filter(item => !settled(item)), item => stepUnits(item) - (item.done || 0));
    const futureETA = future ? estimate(set.steps, item => future * stepUnits(item)) : 0;
    const modelStart = slot === 0 ? set.created_at : oldSpeedRun?.created_at;
    status.progress = {
      model: {elapsed_s: age(modelStart) ?? Math.max((Date.now() - observedModelStart) / 1000, sample || 0),
              elapsed_approximate:slot > 0 && !modelStart, done, total, remaining_s:modelETA},
      batch: {elapsed_s:age(set.created_at), done:slot * total + done, total:(slot + future + 1) * total,
              remaining_s:modelETA != null && futureETA != null ? modelETA + futureETA : null},
    };
  }
  let archivedBatch;
  async function loadArchivedBatch(ids) {
    const [sets, capabilities] = await Promise.all([
      ui.api('/api/evaluations').then(data => ids.map(id => (data.sets || []).find(set => set.id === id))),
      ui.api('/api/capabilities/runs').then(data => data.runs || []).catch(() => []),
    ]);
    const speed = sets.flatMap(set => set?.steps || []).find(step => step.kind === 'speed' && step.status === 'completed' && step.run_id);
    const speedRun = speed ? await ui.api('/api/runs/' + encodeURIComponent(speed.run_id)).catch(() => null) : null;
    return {sets, capabilities:new Map(capabilities.map(run => [run.id, run])), speed, speedRun};
  }
  function applyArchivedBatch(status, archive) {
    const sets = archive.sets.map(set => set && set.id === status.evaluation_set?.id ? status.evaluation_set : set);
    status.batch_models = sets.map((set, index) => ({set_id:status.set_ids[index], model:set?.model, status:set?.status}));
    if (!status.progress?.batch || Number.isFinite(status.progress.batch.remaining_s) || status.cancelling) return;
    const rates = new Map();
    const record = (key, run, count) => {
      const seconds = (Date.parse(run?.finished_at) - Date.parse(run?.created_at)) / 1000;
      if (!(seconds > 0 && count > 0)) return;
      const [time, units] = rates.get(key) || [0, 0];
      rates.set(key, [time + seconds, units + count]);
    };
    if (archive.speedRun) record('speed', archive.speedRun, stepUnits(archive.speed));
    for (const step of sets.flatMap(set => set?.steps || [])) {
      if (step.kind !== 'capability' || step.status !== 'completed') continue;
      const run = archive.capabilities.get(step.run_id);
      const count = (run?.summary?.attempts || stepUnits(step)) - (step.retained_answers || 0);
      record(step.suite_id, run, count);
      record('capability', run, count);
    }
    let remaining = status.progress.model?.remaining_s;
    if (!Number.isFinite(remaining)) return;
    for (const set of sets.slice((status.position ?? 0) + 1)) {
      if (!set) return;
      for (const step of set.steps.filter(step => !settled(step))) {
        const rate = rates.get(step.suite_id) || rates.get(step.kind);
        if (!rate) return;
        remaining += stepUnits(step) * rate[0] / rate[1];
      }
    }
    status.progress.batch.remaining_s = remaining;
  }
  let controlPending = false, controlError = '', progressStatus, pollGeneration = 0;
  function timingCard(title, metrics, status) {
    const elapsed = Number.isFinite(metrics?.elapsed_s)
      ? (metrics.elapsed_approximate ? '≥ ' : '') + duration(metrics.elapsed_s) : '—';
    const eta = Number.isFinite(metrics?.remaining_s) ? '~' + duration(metrics.remaining_s)
      : status.running && !status.cancelling ? 'Estimating…' : '—';
    const fraction = metrics?.total > 0 ? Math.min(1, metrics.done / metrics.total) : 0;
    return `<div class="wiz-clock"><h4>${title}</h4><dl>
      <div><dt>Elapsed</dt><dd>${elapsed}</dd></div>
      <div><dt>Estimated time left</dt><dd>${eta}</dd></div>
      </dl><div class="progress" role="progressbar" aria-label="${title} progress" aria-valuenow="${Math.round(100 * fraction)}"><div style="width:${100 * fraction}%"></div></div></div>`;
  }
  const EFFORT_TITLES = {none:'Off', minimal:'Minimal', low:'Low', medium:'Medium', high:'High', xhigh:'Extra high'};
  function effortLabel(effort) {
    if (effort == null || effort === '') return '';
    return EFFORT_TITLES[effort] || String(effort);
  }
  function setBadge(set) {
    // The reasoning level a set was requested with, and its profile: a run at "Off" and one at "Low" answer different
    // question subsets with different budgets, so the card says which one is being measured.
    if (!set) return '';
    const parts = [];
    const effort = effortLabel(set.reasoning_effort);
    if (effort) parts.push(`Reasoning ${effort}`);
    if (set.profile && set.profile !== 'custom') parts.push(set.profile === 'quick' ? 'Quick' : set.profile === 'full' ? 'Full' : set.profile);
    return parts.length ? `<span class="wiz-badge wiz-set-badge" id="wizard-set-badge">${escape(parts.join(' · '))}</span>` : '';
  }
  function modelList(status, wasOpen) {
    const models = status.batch_models || [];
    if (!models.some(item => item.model)) return '';
    const names = models.map((item, i) => `${i + 1}. ${item.model || 'Model name unavailable'}${effortLabel(item.reasoning_effort) ? ` · reasoning ${effortLabel(item.reasoning_effort).toLowerCase()}` : ''}`);
    return `<details class="wiz-model-roster" id="wizard-model-roster"${wasOpen ? ' open' : ''}>
      <summary id="wizard-model-roster-toggle" aria-label="Models in this batch" title="${escape(names.join('\n'))}">i</summary>
      <div class="wiz-model-roster-list"><strong>Models in this batch</strong><ol>${models.map((item, i) => {
        const active = status.running && i === status.position;
        const labels = {completed:'Completed',partial:'Finished with errors',cancelled:'Stopped',queued:'Queued'};
        const label = active ? (status.paused ? 'Paused' : 'In progress') : labels[item.status] || (i < status.position ? 'Finished' : '');
        const effort = effortLabel(item.reasoning_effort);
        const detail = [effort ? `Reasoning ${effort.toLowerCase()}` : '', label].filter(Boolean).join(' · ');
        return `<li${active ? ' aria-current="step"' : ''}><span>${escape(item.model || 'Model name unavailable')}</span>${detail ? `<small>${escape(detail)}</small>` : ''}</li>`;
      }).join('')}</ol></div></details>`;
  }
  function renderProgress(status) {
    const card = $('#wizard-progress'); if (!card) return;
    const set = status.evaluation_set;
    const launch = $('#launch-card');
    if (launch?.dataset) launch.dataset.guidedActive = String(!!status.running);
    if (!status.running && !set) { card.hidden = true; return; }
    card.hidden = false;
    const ids = status.set_ids || [], index = status.position ?? 0;
    const steps = set?.steps || [];
    const current = status.current_step || steps.find(step => step.status === 'running');
    const failure = steps.find(step => step.status === 'error' && step.diagnostic);
    const phaseDetail = current?.phase === 'warmup' ? 'Warming up' : current?.phase === 'preparing context' ? 'Preparing model context' : '';
    if (card.dataset) card.dataset.paused = String(!!status.paused);
    const phase = status.cancelling ? 'Stopping…' : status.paused ? 'Paused' : status.pausing ? 'Pausing after the current test' : status.running ? 'Running now' : 'Last run';
    const title = status.running ? escape(set?.model || '') : `Finished · ${escape(set?.status || '')}`;
    const focused = card.contains?.(document.activeElement) ? document.activeElement.id : null;
    const disabled = controlPending || status.cancelling ? 'disabled' : '';
    const canResume = status.paused || status.pausing;
    const showTimings = status.progress || status.running;
    const roster = modelList(status, $('#wizard-model-roster')?.open);
    card.innerHTML = `<header><div><div class="wiz-batch-heading"><span class="eyebrow" role="status">${phase}${ids.length ? ` · MODEL ${index + 1} OF ${ids.length}` : ''}</span>${roster}${setBadge(set)}</div><h3>${title}</h3></div>
      <div class="btn-row">${status.running ? `${status.batch_id ? `<button type="button" class="btn-sm" id="wizard-pause" ${disabled}>${status.paused ? 'Resume' : status.pausing ? 'Keep running' : 'Pause'}</button>` : ''}
        <button type="button" class="btn-sm btn-danger" id="wizard-stop" ${disabled}>${status.cancelling ? 'Stopping…' : 'Stop'}</button>` : `<button type="button" class="btn-sm" id="wizard-open-share">Open in Share</button>`}</div></header>
      ${controlError ? `<p class="wiz-error" role="alert">${escape(controlError)}</p>` : ''}
      ${showTimings ? `<div class="wiz-clocks">${timingCard('Current model', status.progress?.model, status)}${timingCard('Whole batch', status.progress?.batch, status)}</div>
      <p class="hint">Estimates use measured pace. Future suites and models can run at different speeds.${status.paused ? ' Elapsed time is frozen until you resume.' : ''}</p>` : ''}
      <ol class="wiz-track">${steps.map(step => `<li data-state="${stepState(step)}"><span></span>${escape(step.kind === 'speed' ? 'Speed' : suiteTitle(step.suite_id || step.step))}${step.result && Number.isFinite(step.result.accuracy) ? ` <b>${(100 * step.result.accuracy).toFixed(1)}%</b>` : ''}</li>`).join('')}</ol>
      ${current ? `<p class="hint">${escape(current.kind === 'speed' ? 'Speed' : suiteTitle(current.suite_id))}${phaseDetail && !status.paused ? ` · ${phaseDetail}` : ''}${Number.isFinite(current.done) && current.total ? ` · ${current.done.toLocaleString()} / ${current.total.toLocaleString()} ${current.kind === 'speed' ? 'tests' : 'answers'}` : ''} <button type="button" class="btn-sm" id="wizard-live-details">Live details</button></p>` : ''}
      ${failure ? `<p class="wiz-error">${escape(failure.kind === 'speed' ? 'Speed' : suiteTitle(failure.suite_id))} · ${escape(failure.diagnostic)}</p>` : ''}`;
    if (focused) document.getElementById?.(focused)?.focus({preventScroll:true});
    $('#wizard-pause')?.addEventListener('click', () => control(canResume ? 'resume' : 'pause', status));
    $('#wizard-stop')?.addEventListener('click', () => control('cancel', status));
    $('#wizard-live-details')?.addEventListener('click', () => ui.showPanel(current.kind === 'speed' ? 'run' : 'capabilities'));
    $('#wizard-open-share')?.addEventListener('click', () => ui.showPanel('share'));
  }
  async function control(action, status) {
    if (controlPending) return;
    controlPending = true;
    controlError = '';
    renderProgress(status);
    try { await post('/api/evaluations/' + action, {batch_id:status.batch_id}); }
    catch (error) { controlError = error.message; }
    finally { controlPending = false; poll(); }
  }
  async function poll() {
    const generation = ++pollGeneration;
    clearTimeout(timer);
    try {
      const status = await ui.api('/api/evaluations/status');
      if (!status.progress && status.running) await legacyProgress(status);
      if (generation !== pollGeneration) return;
      let archive;
      if (status.running && !status.batch_models && status.set_ids?.length) {
        const key = status.set_ids.join(',');
        if (archivedBatch?.key !== key) archivedBatch = {key, promise:loadArchivedBatch(status.set_ids)};
        archive = archivedBatch;
        if (archive.data) applyArchivedBatch(status, archive.data);
      }
      if (progressStatus?.set_ids?.[0] !== status.set_ids?.[0]) controlError = '';
      const wasRunning = progressStatus?.running;
      progressStatus = status;
      renderProgress(status);
      if (archive && !archive.data) archive.promise.then(data => {
        archive.data = data;
        if (generation === pollGeneration) { applyArchivedBatch(status, data); renderProgress(status); }
      }).catch(() => { if (archivedBatch === archive) archivedBatch = null; });
      if (wasRunning && !status.running) {
        root.WatteverEvaluationSets?.refresh?.();
        refreshActivity();
      }
      timer = setTimeout(poll, status.running ? 3000 : 10000);
    } catch (_) { if (generation === pollGeneration) timer = setTimeout(poll, 10000); }
  }
  function track() { clearTimeout(timer); poll(); refreshActivity(); }

  /* ---------- one run at a time on this computer ---------- */
  function busyText(activity) {
    if (!activity?.busy) return '';
    if (activity.here === 'evaluation') return 'A guided benchmark is running. Follow it below.';
    if (activity.here) return `A ${activity.here === 'speed' ? 'speed benchmark' : 'capability evaluation'} is running in this helper.`;
    const other = activity.other_helpers[0];
    const what = other.kind === 'speed' ? 'a speed benchmark' : other.kind === 'evaluation' ? 'a guided benchmark' : `${suiteTitle(other.suite_id)}${Number.isFinite(other.done) && other.total ? ` (${other.done}/${other.total})` : ''}`;
    return `Another Wattever helper (port ${other.port}) is running ${what}${other.model ? ' on ' + other.model : ''}.`;
  }
  function renderActivity(activity) {
    busy = activity?.busy ? activity : null;
    document.querySelectorAll('[data-wizard]').forEach(button => {
      button.disabled = !!busy;
      button.title = busy ? 'Wait for the current run to finish: two runs at once would skew both measurements.' : '';
    });
    const note = $('#launch-busy');
    if (note) { note.hidden = !busy; note.querySelector('span').textContent = busyText(activity) + ' New runs can start when it finishes; two at once would skew both measurements.'; }
    if ($('#wizard')?.open && state.step === STEPS.length - 1) render();
  }
  async function refreshActivity() {
    clearTimeout(activityTimer);
    try { renderActivity(await ui.api('/api/activity')); } catch (_) { /* older helper: no activity route */ }
    activityTimer = setTimeout(refreshActivity, 8000);
  }

  function init() {
    const dialog = $('#wizard'); if (!dialog) return;
    $('#wiz-back').addEventListener('click', () => { state.step = Math.max(0, state.step - 1); state.error = ''; render(); });
    $('#wiz-next').addEventListener('click', () => {
      if (!canAdvance()) return;
      if (state.step === STEPS.length - 1) { start(); return; }
      state.step += 1; state.error = state.step === 1 && state.connection ? '' : state.error; render();
    });
    $('#wiz-close').addEventListener('click', () => dialog.close());
    document.querySelectorAll('[data-wizard]').forEach(button => button.addEventListener('click', () => { if (!busy) open(button.dataset.wizard); }));
    poll();
    refreshActivity();
  }
  root.WatteverWizard = {open, poll, plan:() => plan(), state};
  init();
})(window);
