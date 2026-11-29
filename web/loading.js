/* Honest feedback for requests with no server-reported progress. */
(function(root) {
  'use strict';
  const owners = new WeakMap();
  function start(node, options) {
    if (!node) return {update() {}, stop() {}, fail() {}};
    owners.get(node)?.stop();
    const now = () => performance.now(), started = now();
    let stageStarted = started, current = options, timer, ended = false;
    node.innerHTML = '<div class="wait-heading"><span class="spinner" aria-hidden="true"></span><strong data-wait-title></strong><span class="wait-elapsed" data-wait-elapsed aria-hidden="true"></span></div><p data-wait-detail role="status" aria-live="polite" aria-atomic="true"></p><div class="wait-track" aria-hidden="true"><span></span></div>';
    node.hidden = false;
    node.dataset.waitState = 'loading';
    const title = node.querySelector('[data-wait-title]'), detail = node.querySelector('[data-wait-detail]');
    const elapsed = node.querySelector('[data-wait-elapsed]');
    const text = (target, value) => { if (target.textContent !== value) target.textContent = value; };
    function paint() {
      const age = (now() - stageStarted) / 1000;
      text(title, current.title);
      text(detail, (age >= 20 && current.stalled) || (age >= 8 && current.slow) || current.detail);
      text(elapsed, Math.floor((now() - started) / 1000) + ' s elapsed');
    }
    const handle = {
      update(next) {
        if (ended) return;
        current = next; stageStarted = now(); paint();
      },
      stop() {
        ended = true; clearInterval(timer);
        if (owners.get(node) === handle) { node.hidden = true; owners.delete(node); }
      },
      fail(message) {
        if (ended) return;
        paint(); ended = true; clearInterval(timer);
        node.dataset.waitState = 'error';
        text(title, 'Loading failed'); text(detail, message);
      },
    };
    owners.set(node, handle);
    paint(); timer = setInterval(paint, 1000);
    return handle;
  }
  root.WatteverLoading = {start};
})(typeof window !== 'undefined' ? window : globalThis);
