// Run with node --test tests/test_preview.js. No browser dependencies required.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const html = fs.readFileSync(path.join(__dirname, '../templates/index.html'), 'utf8');
const code = html.slice(html.indexOf('function setupQuickPreview'), html.indexOf('setupQuickPreview(fileListEl);'));

function fixture(kind) {
  function element() {
    const events = {};
    return {
      open: false,
      showModal() { this.open = true; },
      close() { this.open = false; },
      contains(target) { return target === this || target === this.child; },
      addEventListener(type, cb) { events[type] = cb; },
      emit(type, extra = {}) {
        const e = { target: row, pointerId: 1, pointerType: 'touch', isPrimary: true,
          clientX: 0, clientY: 0, button: 0, detail: 1, preventDefault() { this.prevented = true; },
          stopImmediatePropagation() {}, ...extra };
        events[type](e);
        return e;
      },
      replaceChildren(child) { this.child = child; },
      appendChild(child) { this.child = child; },
      play() { return Promise.resolve(); },
      pause() { this.paused = true; },
      removeAttribute(name) { delete this[name]; },
      load() {}
    };
  }
  let timer;
  const list = element(), window = element(), document = element();
  const nodes = {}, calls = [];
  let fetchImpl = async url => {
    calls.push(url);
    return {ok: true, text: async () => '<i>literal</i>', blob: async () => new Blob(['x']),
      headers: { get: () => '2' }};
  };
  document.getElementById = id => nodes[id] ??= element();
  document.createElement = element;
  const row = {
    dataset: {file: 'a%20b', size: '1 KB', preview: kind},
    closest: selector => selector.startsWith('.file-item') ? row : null,
    querySelector: () => ({textContent: 'a b', click: () => calls.push('download')})
  };
  vm.runInNewContext(code + '\nsetupQuickPreview(list);', {
    list, window, document, AbortController, URL, Image: element,
    setTimeout(fn, delay) { assert.equal(delay, 500); timer = fn; },
    clearTimeout() { timer = null; },
    fetch: (...args) => fetchImpl(...args)
  });
  return {list, window, calls, nodes, hold: () => timer?.(), setFetch: fn => { fetchImpl = fn; }};
}

test('tap downloads, movement cancels and delete is excluded', () => {
  const {list, window, calls, hold, nodes} = fixture('image');
  list.emit('pointerdown');
  window.emit('pointerup');
  hold();
  list.emit('click');
  assert.deepEqual(calls, ['download']);
  list.emit('pointerdown');
  window.emit('pointermove', {clientY: 20});
  hold();
  list.emit('click');
  list.emit('pointerdown', {target: {closest: () => true}});
  hold();
  assert.equal(nodes.peek.open, false);
  assert.deepEqual(calls, ['download']);
});

test('hold shows literal text, release consumes click, next click works', async () => {
  const {list, window, calls, hold, nodes} = fixture('text');
  list.emit('pointerdown');
  await hold();
  assert.equal(nodes.peek.open, true);
  assert.equal(nodes['peek-body'].child.textContent, '<i>literal</i>');
  window.emit('pointerup');
  assert.equal(nodes.peek.open, true);
  assert.equal(list.emit('click').prevented, true);
  const overlay = nodes.peek;
  overlay.emit('click', {target: overlay});
  assert.equal(overlay.open, true);
  overlay.emit('pointerdown', {target: nodes['peek-body']});
  overlay.emit('click', {target: nodes['peek-body']});
  assert.equal(overlay.open, true);
  overlay.emit('pointerdown', {target: overlay});
  overlay.emit('click', {target: overlay});
  assert.equal(overlay.open, false);
  assert.deepEqual(calls, ['/preview/a%20b']);
  list.emit('pointerdown');
  window.emit('pointerup');
  list.emit('click');
  assert.equal(calls.at(-1), 'download');
});

test('media stays interactive until dismissal', async () => {
  for (const kind of ['video', 'audio']) {
    const {list, window, hold, nodes} = fixture(kind);
    list.emit('pointerdown', {pointerType: 'mouse'});
    await hold();
    const media = nodes['peek-body'].child;
    window.emit('pointerup');
    window.emit('pointercancel');
    window.emit('blur');
    assert.equal(nodes.peek.open, true);
    assert.equal(media.controls, true);
    assert.equal(media.paused, undefined);
    nodes.peek.emit('cancel');
    assert.equal(media.paused, true);
    assert.equal(media.src, undefined);
    assert.equal(nodes.peek.open, false);
  }
});

test('unplayable movies offer a download and still dismiss', async () => {
  const {list, hold, nodes} = fixture('video');
  list.emit('pointerdown');
  await hold();
  const video = nodes['peek-body'].child;
  video.onerror();
  const link = nodes['peek-body'].child.child;
  assert.equal(link.href, '/download/a%20b');
  assert.equal(link.download, 'a b');
  nodes.peek.emit('cancel');
  assert.equal(video.paused, true);
});

test('PDF navigation and release', async () => {
  const {list, window, calls, hold, nodes} = fixture('pdf');
  list.emit('pointerdown');
  await hold();
  window.emit('pointerup');
  assert.equal(nodes.peek.open, true);
  nodes.peek.emit('pointerdown', {target: nodes['peek-body'].child, pointerId: 2});
  window.emit('pointerup', {pointerId: 2, clientX: -80});
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(calls, ['/preview/a%20b?page=1', '/preview/a%20b?page=2']);
  assert.equal(nodes.peek.open, true);
  nodes.peek.emit('cancel');
  assert.equal(nodes.peek.open, false);
});

test('failed PDF navigation does not advance the current page', async () => {
  const {list, window, calls, hold, nodes, setFetch} = fixture('pdf');
  let first = true;
  list.emit('pointerdown');
  await hold();
  window.emit('pointerup');
  await new Promise(resolve => setImmediate(resolve));

  // The fixture's fetch is replaced only for the next navigation request.
  // The initial page has already loaded and established page 1 as current.
  setFetch(async url => {
    calls.push(url);
    if (first) {
      first = false;
      return {ok: false, headers: {get: () => '2'}};
    }
    return {ok: true, blob: async () => new Blob(['x']), headers: {get: () => '2'}};
  });
  nodes.peek.emit('pointerdown', {target: nodes['peek-body'].child, pointerId: 2});
  window.emit('pointerup', {pointerId: 2, clientX: -80});
  await new Promise(resolve => setImmediate(resolve));
  nodes.peek.emit('pointerdown', {target: nodes['peek-body'].child, pointerId: 3});
  window.emit('pointerup', {pointerId: 3, clientX: -80});
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(calls, ['/preview/a%20b?page=1', '/preview/a%20b?page=2', '/preview/a%20b?page=2']);
});

test('release while loading and dragging from the image to the backdrop keep it open', async () => {
  const {list, window, hold, nodes} = fixture('image');
  list.emit('pointerdown', {pointerType: 'mouse'});
  hold();
  window.emit('pointerup');
  const dialog = nodes.peek;
  dialog.emit('pointerdown', {target: nodes['peek-body'].child});
  dialog.emit('click', {target: dialog});
  assert.equal(dialog.open, true);
  dialog.emit('pointerdown', {target: dialog});
  dialog.emit('click', {target: dialog});
  assert.equal(dialog.open, false);
});

test('keyboard release leaves preview open and Escape dismisses it', async () => {
  const {list, window, hold, nodes} = fixture('text');
  list.emit('keydown', {key: ' ', pointerId: undefined});
  const loading = hold();
  window.emit('keyup', {key: ' ', pointerId: undefined});
  await loading;
  assert.equal(nodes.peek.open, true);
  nodes.peek.emit('cancel');
  assert.equal(nodes.peek.open, false);
});
