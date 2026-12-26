// The guided-benchmark card names the reasoning level and profile of the running set, and the batch roster
// names each model's level: an "Off" run and a "Low" run of the same model are different measurements.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('web/setup-wizard.js', 'utf8');

async function rendered(status) {
  const elements = new Map();
  function element(selector) {
    if (!elements.has(selector)) elements.set(selector, {
      innerHTML:'', value:'', listeners:{}, dataset:{}, hidden:false,
      addEventListener(event, fn) { this.listeners[event] = fn; },
      querySelector:element, querySelectorAll:() => [], contains:() => false,
    });
    return elements.get(selector);
  }
  const root = {WatteverUI:{browserMode:() => false, env:() => ({}), api:async path => path === '/api/activity' ? {busy:false} : status, showPanel() {}}};
  const context = vm.createContext({window:root, document:{querySelector:element, querySelectorAll:() => [], getElementById:() => null, activeElement:null}, setTimeout:() => 1, clearTimeout() {}});
  vm.runInContext(source, context);
  await root.WatteverWizard.poll();
  await Promise.resolve();
  return element('#wizard-progress').innerHTML;
}

(async () => {
  const set = {id:'set-1', model:'muse', reasoning_effort:'low', profile:'quick', status:'running', steps:[{kind:'speed', step:'speed', status:'completed'}]};
  const status = {running:true, set_id:'set-1', set_ids:['set-1', 'set-2'], position:0, batch_id:'set-1', evaluation_set:set,
    current_step:{kind:'speed', step:'speed', status:'running'}, progress:{model:{done:1, total:10}, batch:{done:1, total:20}},
    batch_models:[{set_id:'set-1', model:'muse', status:'running', reasoning_effort:'low', profile:'quick'},
                  {set_id:'set-2', model:'mistral', status:'queued', reasoning_effort:'none', profile:'quick'}]};
  let html = await rendered(status);
  assert.match(html, /wizard-set-badge/, 'the running card carries a set badge');
  assert.match(html, /Reasoning Low · Quick/, 'the badge names the reasoning level and the profile');
  assert.match(html, /muse<\/span><small>Reasoning low · In progress<\/small>/, 'the roster names the running model\'s level');
  assert.match(html, /mistral<\/span><small>Reasoning off · Queued<\/small>/, 'the roster names a queued model\'s level');
  assert.match(html, /title="1\. muse · reasoning low\n2\. mistral · reasoning off"/, 'the (i) tooltip lists the levels');

  html = await rendered({...status, evaluation_set:{...set, reasoning_effort:undefined, profile:'custom'}, batch_models:[{set_id:'set-1', model:'muse', status:'running'}]});
  assert.doesNotMatch(html, /wizard-set-badge/, 'no badge when the set records no level or profile');
  assert.match(html, /muse<\/span><small>In progress<\/small>/, 'the roster falls back to the status alone');
  console.log('setup wizard badge: ok');
})().catch(error => { console.error(error); process.exit(1); });
