/* Evaluation sets: one setup's speed benchmark and capability suites, listed, resumed, grouped and shared together. */
(function(root) {
  'use strict';
  const ui = root.WatteverUI;
  if (!ui) return;
  const $ = selector => document.querySelector(selector);
  const escape = value => String(value ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
  const post = (path, body) => ui.api(path, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
  const state = {sets:[], profiles:{}};
  const SHARE = [['speed','Speed'], ['capability','Capabilities'], ['speed,capability','Both']];

  function status(text) { const node=$('#eval-sets-status'); if (node) node.textContent=text || ''; }
  function score(step) {
    const result=step.result || {};
    if (step.kind==='speed') return result.cases!=null ? `${result.ok}/${result.cases} cases` : '';
    return Number.isFinite(result.accuracy) ? `${(100*result.accuracy).toFixed(1)}% (${result.scored}/${result.planned})` : '';
  }
  function stepTitle(step) {
    if (step.kind==='speed') return 'Speed benchmark';
    return root.WatteverCapabilityDashboard?.suiteTitle?.({id:step.suite_id || step.step}) || step.suite_id || step.step;
  }
  function render() {
    const list=$('#eval-sets'); if (!list) return;
    const helper=!ui.browserMode();
    ['#eval-group','#eval-import-label'].forEach(id=>{const node=$(id); if (node) node.hidden=!helper;});
    if (!state.sets.length) { list.innerHTML='<p class="hint">No evaluation sets yet. Start a Quick or Full evaluation in Capabilities, or group existing results.</p>'; return; }
    list.innerHTML=state.sets.map(set=>{
      const kinds=new Set(set.steps.filter(step=>step.run_id).map(step=>step.kind));
      const done=set.steps.filter(step=>step.status==='completed').length;
      const profile=set.profile==='custom' ? 'Grouped results' : (state.profiles[set.profile]?.title || set.profile);
      const resumable=helper && ['interrupted','partial','cancelled'].includes(set.status) && set.profile!=='custom';
      return `<details class="eval-set"><summary><strong>${escape(set.label || set.model || set.id)}</strong> <small>${escape(profile)} · reasoning ${escape(set.reasoning_effort || 'n/a')} · ${done}/${set.steps.length} steps · ${escape(set.status)}</small></summary>
        <table class="eval-set-steps"><tbody>${set.steps.map(step=>`<tr><td>${escape(stepTitle(step))}</td><td>${escape(step.status || '')}</td><td>${escape(score(step))}</td><td><code>${escape(step.run_id || '—')}</code></td></tr>`).join('')}</tbody></table>
        <div class="btn-row">${SHARE.map(([include,label])=>{
          const available=include.split(',').every(kind=>kinds.has(kind));
          return `<button type="button" class="btn-sm" data-eval-export="${escape(set.id)}" data-include="${include}" ${available?'':'disabled title="No saved results of this kind"'}>Download ${label}</button>`;
        }).join('')}${resumable?`<button type="button" class="btn-sm" data-eval-resume="${escape(set.id)}" title="Runs the unfinished steps with the current connection">Resume</button>`:''}</div></details>`;
    }).join('');
    list.querySelectorAll('[data-eval-export]').forEach(button=>button.addEventListener('click',()=>download(button.dataset.evalExport, button.dataset.include)));
    list.querySelectorAll('[data-eval-resume]').forEach(button=>button.addEventListener('click',()=>resume(button.dataset.evalResume)));
  }
  async function refresh() {
    if (ui.browserMode()) { state.sets=[]; render(); return; }
    try { const data=await ui.api('/api/evaluations'); state.sets=data.sets || []; state.profiles=data.profiles || {}; render(); }
    catch (error) { status(error.message); }
  }
  async function download(id, include) {
    try {
      const bundle=await ui.api('/api/evaluations/'+encodeURIComponent(id)+'/export?include='+encodeURIComponent(include));
      const blob=new Blob([JSON.stringify(bundle,null,2)],{type:'application/json'}), url=URL.createObjectURL(blob), anchor=document.createElement('a');
      anchor.href=url; anchor.download=id+'-'+include.replace(',','-')+'.json'; anchor.click(); setTimeout(()=>URL.revokeObjectURL(url),1000);
      status('');
    } catch (error) { status(error.message); }
  }
  async function resume(id) {
    try {
      if (!ui.ready()) throw new Error('Connect the same endpoint in Benchmarks first; connection details are not saved in results.');
      const set=state.sets.find(item=>item.id===id), cfg=root.WatteverCapabilities?.config?.() || ui.config();
      const {suite_id,sample_size,repeats,max_tokens,seed,send_seed,top_p,temperature,...base}=cfg;
      await post('/api/evaluations/start', {...base, model:set?.model || base.model, resume_set_id:id});
      status('Resumed '+id+'.'); refresh();
    } catch (error) { status(error.message); }
  }
  $('#eval-sets-refresh')?.addEventListener('click',refresh);
  $('#eval-group')?.addEventListener('click',async()=>{
    try {
      const benchmarks=ui.selectedBenchmarks?.() || [], evaluations=root.WatteverCapabilities?.selected?.() || [];
      if (!benchmarks.length && !evaluations.length) throw new Error('Select benchmarks in Results and/or evaluations in Capabilities first.');
      const label=(root.prompt?.('Label for this setup (public):','') || '').trim();
      const set=await post('/api/evaluations/group',{label, benchmark_run_ids:benchmarks, capability_run_ids:evaluations});
      status(`Grouped ${set.steps.length} results into ${set.id}.`); refresh();
    } catch (error) { status(error.message); }
  });
  $('#eval-import')?.addEventListener('change',async event=>{
    try { const file=event.target.files[0]; if (file) { const result=await post('/api/evaluations/import', JSON.parse(await file.text()));
      status(`Imported ${result.evaluation_set}: ${result.benchmark_runs.length} speed and ${result.capability_runs.length} capability results.`); refresh(); } }
    catch (error) { status(error.message); }
    finally { event.target.value=''; }
  });
  document.querySelector('[data-panel="share"]')?.addEventListener('click',refresh);
  root.WatteverEvaluationSets={refresh, render};
  if (document.querySelector('#panel-share')?.classList.contains('active')) refresh();  // otherwise when Share opens
})(window);
