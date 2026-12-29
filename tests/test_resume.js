const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const html = fs.readFileSync(path.join(__dirname, '../templates/index.html'), 'utf8');
const code = html.slice(html.indexOf('const uploadSessions'), html.indexOf("uploadBtn.addEventListener('click'"));

test('remove only the selected duplicate before uploading, then clear the queue', async () => {
  function element() {
    return {
      style: {}, children: [],
      set innerHTML(value) { this.children = []; },
      appendChild(child) { this.children.push(child); },
      setAttribute() {},
      addEventListener(type, fn) { this[type] = fn; }
    };
  }
  const queueList = element(), uploadBtn = element(), fileInput = element();
  const first = {name: 'movie.mkv', size: 10}, second = {...first};
  const selectedFiles = [first, second];
  const sent = [];
  const render = html.slice(html.indexOf('function renderQueue'), html.indexOf('const uploadSessions'));
  const submit = html.slice(html.indexOf("uploadBtn.addEventListener('click'"), html.indexOf('function setupQuickPreview'));
  const renderQueue = vm.runInNewContext(render + submit + '\nrenderQueue', {
    document: {createElement: element}, queueList, fileInput, uploadBtn, selectedFiles,
    progressWrap: element(), esc: s => s, toast() {}, scheduleFilesReload() {},
    uploadFile: async file => sent.push(file)
  });
  renderQueue();
  queueList.children[0].children[0].click();
  assert.equal(queueList.children.length, 1);
  await uploadBtn.click();
  assert.equal(sent.length, 1);
  assert.equal(sent[0], second);
  selectedFiles.push(first);
  renderQueue();
  queueList.children[0].children[0].click();
  assert.equal(uploadBtn.style.display, 'none');
  assert.equal(selectedFiles.length, 0);
});

test('resume partial chunk and recover a lost completion response', async () => {
  const calls = [];
  let offset = 0, complete = false;
  const upload = vm.runInNewContext(code + '\nuploadFile', {
    crypto: require('node:crypto').webcrypto, AbortController,
    localTransferIds: new Set(), progressLabel: {},
    rememberLocalTransfer() {}, makeTransferId: () => 'test',
    setTimeout(fn, delay) { if (delay < 45000) fn(); }, clearTimeout() {},
    async fetch(url, {body, headers}) {
      const action = url.split('/').pop();
      calls.push(action);
      if (action === 'chunk') {
        assert.equal(headers['X-Upload-Offset'], String(offset));
        if (!offset) {
          offset = 3;
          throw new Error('disconnected');
        }
        assert.equal(await body.text(), 'def');
        offset = 6;
      }
      if (action === 'complete') {
        complete = true;
        throw new Error('lost response');
      }
      return {ok: true, json: async () => ({upload_id: 'id', offset, complete})};
    }
  });
  await upload(new Blob(['abcdef']), () => {});
  assert.deepEqual(calls, ['init', 'chunk', 'status', 'chunk', 'complete', 'status']);
});
