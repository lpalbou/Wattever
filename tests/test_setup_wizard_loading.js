const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const deferred = () => { let resolve, reject; const promise = new Promise((yes, no) => { resolve = yes; reject = no; }); return {promise, resolve, reject}; };
const profiles = deferred(), launch = deferred();
let connection = deferred();
const nodes = new Map(), timers = new Map();
let now = 0, timerID = 0, connections = 0;
function element(selector) {
  if (!nodes.has(selector)) nodes.set(selector, {hidden:true, dataset:{}, innerHTML:'', value:'', textContent:'', listeners:{},
    querySelector:element, querySelectorAll:() => [], setAttribute() {},
    addEventListener(event, fn) { this.listeners[event] = fn; },
    showModal() { this.open = true; }, close() { this.open = false; },
  });
  return nodes.get(selector);
}
const root = {WatteverUI:{browserMode:() => false, env:() => ({}), api:async (path) => {
  if (path === '/api/evaluations') return profiles.promise;
  if (path === '/api/env?provider=lmstudio') { connections++; return connection.promise; }
  if (path === '/api/evaluations/start') return launch.promise;
  return {busy:false, running:false};
}}};
const context = vm.createContext({window:root, document:{querySelector:element, querySelectorAll:() => []},
  performance:{now:() => now}, setTimeout:() => 1, clearTimeout() {},
  setInterval(fn) { timers.set(++timerID, fn); return timerID; }, clearInterval(id) { timers.delete(id); }});
for (const file of ['loading.js', 'setup-wizard.js']) vm.runInContext(fs.readFileSync('web/' + file, 'utf8'), context);
const tick = time => { now = time; for (const fn of timers.values()) fn(); };
const progressText = () => element('[data-wait-detail]').textContent;
const next = () => element('#wiz-next').listeners.click();
(async () => {
  const wizard = root.WatteverWizard;
  const opening = wizard.open();
  assert(element('#wizard').open, 'The dialog opens before its profile request finishes');
  assert(!element('#wiz-wait').hidden && element('#wiz-next').disabled);
  next(); assert.equal(wizard.state.step, 0);
  tick(8000); assert.match(progressText(), /first request can take longer/);
  const profile = {plans:{none:[], on:[]}, speed_sizes:[512]};
  profiles.resolve({profiles:{quick:profile, full:profile}}); await opening;
  assert(element('#wiz-wait').hidden && !element('#wiz-next').disabled);
  assert.equal(timers.size, 0);
  next(); assert.equal(wizard.state.step, 1);
  const connecting = element('#wiz-connect').listeners.click();
  assert(!element('#wiz-wait').hidden && element('#wiz-back').disabled && element('#wiz-next').disabled);
  await element('#wiz-connect').listeners.click(); assert.equal(connections, 1, 'A double click cannot start a second connection');
  tick(28000); assert.match(progressText(), /taking longer than expected/);
  connection.resolve({models:[{id:'test-model'}]}); await connecting;
  assert(element('#wiz-wait').hidden && !element('#wiz-back').disabled);
  assert.equal(timers.size, 0);
  next(); wizard.state.chosen.add('test-model'); next();
  assert.equal(wizard.state.step, 3);
  next(); assert(!element('#wiz-wait').hidden);
  launch.reject(Error('Cannot start this benchmark.'));
  for (let i = 0; i < 5; i++) await Promise.resolve();
  assert(element('#wiz-wait').hidden && !wizard.state.busy);
  assert.match(element('#wiz-error').textContent, /Cannot start/);
  assert.equal(timers.size, 0);
  element('#wiz-back').listeners.click(); element('#wiz-back').listeners.click();
  connection = deferred();
  const reconnecting = element('#wiz-connect').listeners.click();
  connection.reject(Error('Server unavailable.')); await reconnecting;
  assert(element('#wiz-wait').hidden && !wizard.state.busy && !wizard.state.connection);
  assert.match(element('#wiz-error').textContent, /Connection failed: Server unavailable/);
  assert(element('#wiz-next').disabled && !element('#wiz-back').disabled);
  assert.equal(timers.size, 0);
  console.log('Wizard loading: immediate dialog, pending profiles and connection, duplicate prevention and failure cleanup passed.');
})().catch(error => { console.error(error); process.exitCode = 1; });
