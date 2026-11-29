const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('web/setup-wizard.js', 'utf8');
const GiB = 1073741824;

async function review(env, options = {}) {
  const elements = new Map(), posts = [];
  function element(selector) {
    if (!elements.has(selector)) elements.set(selector, {
      innerHTML:'', value:'', listeners:{},
      addEventListener(event, fn) { this.listeners[event] = fn; },
      querySelector:element, querySelectorAll:() => [],
      showModal() { this.open = true; }, close() { this.open = false; },
    });
    return elements.get(selector);
  }
  const root = {WatteverUI:{browserMode:() => false, env:() => env, api:async (path, request) => {
    if (request) { posts.push({path, body:JSON.parse(request.body)}); return {set_ids:['fixture']}; }
    return path === '/api/activity' ? {busy:false} : {running:false, sets:[]};
  }}};
  const context = vm.createContext({window:root, document:{querySelector:element, querySelectorAll:() => []}, setTimeout:() => 1, clearTimeout() {}});
  vm.runInContext(source, context);
  const wizard = root.WatteverWizard;
  Object.assign(wizard.state, {profiles:{quick:{plans:{none:[], on:[]}, speed_sizes:[512]}}, ...options});
  await wizard.open();
  const measureHTML = element('.wiz-body').innerHTML;
  wizard.state.step = 2;
  wizard.state.chosen.add('fixture-model');
  element('#wiz-next').listeners.click();
  const html = element('.wiz-body').innerHTML;
  await element('#wiz-next').listeners.click();
  // The click handler starts asynchronously; flush its API continuation.
  await Promise.resolve();
  return {html, measureHTML, post:posts.find(post => post.path === '/api/evaluations/start')};
}

(async () => {
  const machine = {
    gpu:{name:'NVIDIA GeForce RTX 5070 Ti', compute_cap:'12.0', vram_total_mb:16384},
    hardware:{cpu:{name:'Intel(R) Core(TM) i9-14900K CPU @ 3.20GHz'},
      memory:{installed_capacity_bytes:64 * GiB}, system:{memory_bytes:63.7 * GiB},
      gpus:[{name:'NVIDIA GeForce RTX 5070 Ti', memory_bytes:16 * GiB, sensor_index:0},
            {name:'NVIDIA GeForce RTX 5060 Ti', memory_bytes:16 * GiB, sensor_index:1}]},
  };
  const dual = await review(machine);
  const expected = 'RTX 5070 Ti (16 GiB VRAM) + RTX 5060 Ti (16 GiB VRAM) · Intel Core i9-14900K · 64 GiB RAM · LM Studio';
  assert.equal(dual.post.body.label, expected);
  assert(dual.html.includes(`placeholder="${expected}"`));
  assert(dual.html.includes(`<dt>Machine</dt><dd>${expected.replace(' · LM Studio', '')}</dd>`));
  assert(!dual.html.includes('12.0'), 'Compute capability must not stand in for capacity');
  assert.deepEqual(Array.from(dual.post.body.models), ['fixture-model']);

  const steps = ['ifeval-v2', 'mmlu-pro-direct-balanced1400-v2', 'longbench-v2-le64k-v3', 'aime-2025-2026-v2', 'bfcl-v4-ast600-v2', 'supergpqa-hard600-v2']
    .map((suite_id, index) => ({suite_id, questions:[200,400,191,60,300,200][index], repeats:1}));
  const profile = (sizes, repeats) => ({plans:{none:steps, on:steps}, speed_sizes:sizes,
    speed:{sizes, repeats, concurrency_levels:[1,2], max_tokens:256}});
  const profiles = {quick:profile([512,5000,20000,80000],1), full:profile([512,5000,10000,20000,40000,80000,120000],2)};
  const quickReview = await review(machine, {profiles});
  assert(quickReview.html.includes('1 &amp; 2 queries at a time') && quickReview.html.includes('8 measured tests per model'));
  assert(quickReview.html.includes('Each case is measured once.') && quickReview.html.includes('1,351 scored answers per model'));
  assert(quickReview.measureHTML.includes('1 repeat per case') && quickReview.measureHTML.includes('2 repeats per case'));
  const fullReview = await review(machine, {profiles, profile:'full'});
  assert(fullReview.html.includes('28 measured tests per model') && fullReview.html.includes('Each case is measured twice.'));
  assert(fullReview.html.includes('2 repeats') && fullReview.html.includes('120k tokens'));
  for (const name of ['IFEval', 'MMLU-Pro', 'LongBench v2', 'AIME', 'BFCL', 'SuperGPQA']) assert(fullReview.html.includes(`<h5>${name}</h5>`));
  assert.equal((fullReview.html.match(/class="wiz-suite"/g) || []).length, 6);
  assert(!fullReview.html.includes('mmlu-pro-direct-balanced1400-v2'), 'Review uses readable suite names');
  const speedOnly = await review(machine, {profiles, what:'speed'});
  assert(speedOnly.html.includes('wiz-speed-plan') && !speedOnly.html.includes('wiz-cap-plan'));
  const capsOnly = await review(machine, {profiles, what:'capabilities'});
  assert(!capsOnly.html.includes('wiz-speed-plan') && capsOnly.html.includes('wiz-cap-plan'));
  assert(dual.html.includes('1 query at a time'), 'An older helper is described using its actual legacy speed plan');

  const identical = await review({hardware:{gpus:[machine.hardware.gpus[0], machine.hardware.gpus[0]]}});
  assert.equal(identical.post.body.label, '2 × RTX 5070 Ti (16 GiB VRAM) · LM Studio');
  const sensors = await review({gpus:[{index:0, name:'GPU A', vram_total_mb:8192}, {index:1, name:'GPU B', vram_total_mb:16384}], host:{cpu:'CPU', ram_gb:32}});
  assert.equal(sensors.post.body.label, 'GPU A (8 GiB VRAM) + GPU B (16 GiB VRAM) · CPU · 32 GiB RAM · LM Studio');
  const matched = await review({gpu:machine.gpu, gpus:[{index:0, vram_total_mb:8192}, {index:1, vram_total_mb:16384}],
    hardware:{gpus:[{name:'GPU', sensor_index:1}, {name:'GPU', sensor_index:0}]}});
  assert.equal(matched.post.body.label, 'GPU (16 GiB VRAM) + GPU (8 GiB VRAM) · LM Studio');
  const unknown = await review({gpu:machine.gpu, hardware:{gpus:[{name:'GPU A'}, {name:'GPU B'}]}});
  assert.equal(unknown.post.body.label, 'GPU A + GPU B · LM Studio', 'Do not copy the selected GPU capacity onto other cards');
  const unified = await review({gpu:{name:'Apple M4', vram_total_mb:24576, memory_architecture:'unified'}, host:{cpu:'Apple M4', ram_gb:24}});
  assert.equal(unified.post.body.label, 'Apple M4 (24 GiB unified memory) · Apple M4 · 24 GiB RAM · LM Studio');
  assert(!unified.post.body.label.includes('VRAM'));
  const cpu = await review({host:{cpu:'AMD Ryzen 9 9950X', ram_gb:16}}, {provider:'openai', connection:{endpoint_label:'llama.cpp'}});
  assert.equal(cpu.post.body.label, 'AMD Ryzen 9 9950X · 16 GiB RAM · llama.cpp');
  const custom = await review(machine, {label:'My setup'});
  assert.equal(custom.post.body.label, 'My setup');
  const missing = await review({});
  assert.equal(missing.post.body.label, 'This computer · LM Studio');
  assert(!missing.html.includes('undefined') && !missing.html.includes('NaN'));
  const escaped = await review({host:{cpu:'CPU <test> "quoted"'}});
  assert(escaped.html.includes('CPU &lt;test&gt; &quot;quoted&quot;'));
  console.log('Guided benchmark review and submitted names include all GPUs, per-card VRAM, CPU and RAM.');
})().catch(error => { console.error(error); process.exitCode = 1; });
